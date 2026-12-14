"""Pure intake updates. Callers retain the returned facts/conflicts between turns."""

from collections.abc import Sequence
from datetime import timedelta
from uuid import uuid4
import re
from typing import Literal

from pydantic import Field, JsonValue, model_validator
from pydantic_core import PydanticCustomError

from medical_chatbot.schemas.base import NonEmpty, Schema
from medical_chatbot.schemas.clinical_state import ClinicalCase, ClinicalState, ProgressEvent
from medical_chatbot.schemas.conversation import Message
from medical_chatbot.schemas.facts import Fact, FactField, FactStatus, FactSource
from medical_chatbot.schemas.outputs import FactProposal, InputProcessorOutput


class RejectedFact(Schema):
    proposal: FactProposal
    reason: NonEmpty


class PendingConflict(Schema):
    proposed: Fact
    old_value: JsonValue
    reason: NonEmpty
    clarification_status: Literal["MISSING", "UNKNOWN", "DECLINED", "UNAVAILABLE"] = "MISSING"
    answer_source: FactSource | None = None

    @model_validator(mode="after")
    def check_clarification_source(self):
        if (self.clarification_status == "MISSING") != (self.answer_source is None):
            raise ValueError("Unavailable clarification requires an answer source; unasked conflict has none")
        return self


class UpdateResult(Schema):
    state: ClinicalState
    facts: list[Fact] = Field(default_factory=list)
    conflicts: list[PendingConflict] = Field(default_factory=list)
    pending: list[FactProposal] = Field(default_factory=list)
    rejected: list[RejectedFact] = Field(default_factory=list)


def _location(state: ClinicalState, fact: Fact):
    root = state
    if fact.target_case_id is not None:
        root = next(c for c in state.cases if c.case_id == fact.target_case_id)
    parts = fact.field.value.split(".")
    for part in parts[:-1]:
        root = getattr(root, part)
    return root, parts[-1]


def _identity(fact: Fact, collection: bool):
    return fact.target_case_id, fact.field, fact.key if collection else None


def _stored_vital(values: dict, fact: Fact):
    if fact.key in values:
        return values[fact.key]
    return next((value for key, value in values.items() if fact.field.canonical_key(key) == fact.key), None)


def _has_change_evidence(proposal: FactProposal) -> bool:
    """Conservative explicit cues, not an inference from arrival order."""
    text = proposal.source.source_text.casefold()
    cues = {
        "CORRECTION": ("correction", "i meant", "nhầm", "sửa lại", "tôi đính chính", "xin đính chính"),
        "TEMPORAL_CHANGE": ("now", "today", "earlier", "bây giờ", "giờ", "hiện tại", "hôm nay", "đã hết"),
    }
    return any(re.search(r"(?<!\w)" + re.escape(cue) + r"(?!\w)", text)
               for cue in cues.get(proposal.change_type, ()))


_UNCHANGED_COURSE = re.compile(
    r"(?:(?:nhìn chung|tình trạng|diễn tiến) )?(?:hiện )?(?:không|chưa) thay đổi"
    r"(?: sau khi bác sĩ trao đổi)?"
)
_DENIAL_OF_WORST_PAIN = re.compile(
    r"không phải (?:là )?(?:cơn )?đau (?:nặng|dữ dội) nhất(?: (?:mà )?(?:tôi )?từng (?:có|gặp|trải qua))?"
)


def _normalized_text(value: str) -> str:
    return " ".join(value.casefold().split()).rstrip(".!?")

def reported_location_change(old, new, text: str) -> bool:
    """Require the same sites and an explicit before/after statement."""
    if not isinstance(old, str) or not isinstance(new, str):
        return False
    old, new = map(_normalized_text, (old, new))
    if not old or not new or old == new:
        return False
    timeline = re.search(
        rf"\b(?:ban đầu|lúc đầu|trước đó) (?:tôi )?đau(?P<before>[^.!?]{{0,45}}?)\b{re.escape(old)}\b"
        rf".{{0,100}}?\b(?:bây giờ|giờ|hiện tại|sau đó) (?:tôi )?(?:chỉ )?đau"
        rf"(?P<after>[^.!?]{{0,60}}?)\b{re.escape(new)}\b",
        _normalized_text(text),
    )
    return bool(timeline and not any(re.search(r"\b(?:không|chưa|hết)\b", timeline[part])
                                     for part in ("before", "after")))


def _refines_recent_onset(previous: Fact, fact: Fact) -> bool:
    """Resolve a vague recent onset only when both turns refer to the same time window."""
    if not previous.observed_at or not fact.observed_at or not isinstance(previous.value, str):
        return False
    if _normalized_text(previous.value) not in {"vừa bị", "mới bị", "vừa bắt đầu", "mới bắt đầu"}:
        return False
    value = _normalized_text(fact.value)
    if value not in _normalized_text(fact.source.source_text):
        return False
    match = re.fullmatch(r"cách đây (?:khoảng )?(\d{1,2}|mười) phút", value)
    if not match:
        return False
    minutes = 10 if match[1] == "mười" else int(match[1])
    onset = fact.observed_at - timedelta(minutes=minutes)
    return previous.observed_at - timedelta(minutes=15) <= onset <= previous.observed_at


def validate_conflict_answers(extracted, message, conflicts, asked_conflicts):
    """Only a current, explicitly asked conflict can authorize a clarification."""
    known = {conflict.proposed.fact_id: conflict for conflict in conflicts}
    seen = set()
    proposals = extracted.patient_facts + extracted.case_facts
    for answer in extracted.conflict_answers:
        conflict = known.get(answer.conflict_id)
        if answer.conflict_id in seen or answer.conflict_id not in asked_conflicts or conflict is None:
            raise PydanticCustomError("unasked_conflict_answer", "Answer must identify one currently asked conflict")
        fact = conflict.proposed
        if (extracted.case_result.resolution != "OLD_CASE"
                or fact.target_case_id not in (None, extracted.case_result.target_case_id)):
            raise PydanticCustomError("conflict_answer_case_mismatch", "Conflict answer belongs to another case")
        if (answer.source.message_id != message.message_id or answer.source.source_text not in message.content
                or fact.observed_at and message.timestamp < fact.observed_at):
            raise PydanticCustomError("conflict_answer_invalid_source", "Conflict answer needs a current exact source")
        matching = [p for p in proposals if p.field == fact.field and (p.field.is_scalar or p.key == fact.key)]
        if answer.action in {"CORRECTION", "TEMPORAL_CHANGE"}:
            if (len(matching) != 1 or matching[0].status == "UNCERTAIN"
                    or matching[0].change_type != answer.action or matching[0].source != answer.source):
                raise PydanticCustomError("conflict_answer_fact_mismatch",
                    "A correction/change needs exactly one definite fact for that field with the same source and change_type")
        elif matching:
            raise PydanticCustomError("conflict_answer_fact_mismatch",
                "Keep-existing or unavailable clarification cannot also replace the disputed field")
        seen.add(answer.conflict_id)


def update_clinical_state(
    state: ClinicalState,
    message: Message,
    extracted: InputProcessorOutput,
    *,
    facts: Sequence[Fact] = (),
    conflicts: Sequence[PendingConflict] = (),
    asked_conflicts: Sequence[str] = (),
) -> UpdateResult:
    """Return a new state; never mutate input. No extraction, storage or risk assessment.

    ``facts`` and ``conflicts`` must be the metadata returned by the previous call.
    Raw untrusted data must first pass Message/InputProcessorOutput.model_validate.
    Source matching validates provenance, not the medical meaning of the text.
    """
    state = ClinicalState.model_validate(state.model_dump())
    message = Message.model_validate(message.model_dump())
    extracted = InputProcessorOutput.model_validate(extracted.model_dump())
    if message.role != "USER":
        raise ValueError("Intake updates require a USER message")
    result = UpdateResult(state=state, facts=[f.model_copy(deep=True) for f in facts],
                          conflicts=[c.model_copy(deep=True) for c in conflicts])
    validate_conflict_answers(extracted, message, result.conflicts, asked_conflicts)
    confirmed_changes = set()
    for answer in extracted.conflict_answers:
        conflict = next(c for c in result.conflicts if c.proposed.fact_id == answer.conflict_id)
        parent, name = _location(state, conflict.proposed)
        current = getattr(parent, name)
        if isinstance(current, dict):
            current = _stored_vital(current, conflict.proposed)
        elif isinstance(current, list):
            previous = next((f for f in reversed(result.facts)
                if _identity(f, True) == _identity(conflict.proposed, True)), None)
            current = previous.value if previous else current
        if current != conflict.old_value:
            raise ValueError("Conflict question is stale; accepted value has changed")
        if answer.action == "KEEP_EXISTING":
            result.conflicts.remove(conflict)
        elif answer.action in {"UNKNOWN", "DECLINED", "UNAVAILABLE"}:
            conflict.clarification_status = answer.action
            conflict.answer_source = answer.source
        else:
            confirmed_changes.add(_identity(conflict.proposed, not conflict.proposed.field.is_scalar))
    resolution = extracted.case_result
    target = None
    if resolution.resolution == "OLD_CASE":
        target = next((c for c in state.cases if c.case_id == resolution.target_case_id), None)
        if target is None:
            raise ValueError("Target case does not belong to this state")
    if set(message.case_ids) - {c.case_id for c in state.cases}:
        raise ValueError("Message refers to an unknown case")
    unavailable = []
    for answer in extracted.unavailable_answers:
        if (target is None or answer.target_case_id not in (None, target.case_id)
                or answer.source.message_id != message.message_id
                or answer.source.source_text not in message.content):
            raise ValueError("Unavailable answer has an invalid source or case")
        matches = [r for r in target.missing_information if r.key == answer.key
                   and r.target_case_id == answer.target_case_id]
        if len(matches) != 1:
            raise ValueError("Unavailable answer must identify a missing requirement")
        if any(p.field == matches[0].target and p.key == answer.key
               for p in extracted.patient_facts + extracted.case_facts):
            raise ValueError("Cannot supply a fact and an unavailable answer for the same requirement")
        if answer.key in {a.key for a in unavailable}:
            raise ValueError("Duplicate unavailable answer")
        unavailable.append(answer)

    # Check sources before creating a case or changing any patient data.
    valid = []
    for proposal in extracted.patient_facts + extracted.case_facts:
        if (proposal.source.message_id != message.message_id
                or proposal.source.source_text not in message.content):
            result.rejected.append(RejectedFact(proposal=proposal, reason="Source does not match this message"))
        else:
            valid.append(proposal)
    if resolution.resolution == "NEW_CASE" and any(p.field.is_case_field for p in valid):
        if resolution.new_problem not in message.content:
            raise ValueError("New problem must be an excerpt of the message")
        target = ClinicalCase(case_id=f"case_{uuid4().hex}")
        state.cases.append(target)
        if not any(p.field.value == "chief_complaint" for p in valid):
            valid.insert(0, FactProposal(field="chief_complaint", key="chief_complaint",
                value=resolution.new_problem, status="PRESENT",
                source={"message_id": message.message_id, "source_text": resolution.new_problem}))
    if target is not None:
        state.current_case_id = target.case_id

    for proposal in valid:
        if proposal.field.is_case_field and target is None:
            result.pending.append(proposal)
            continue
        fact = Fact(fact_id=f"fact_{uuid4().hex}", field=proposal.field, key=proposal.key,
                    value=proposal.value, status=proposal.status, source=proposal.source,
                    target_case_id=target.case_id if proposal.field.is_case_field else None,
                    observed_at=message.timestamp)
        if fact.status == FactStatus.UNCERTAIN:
            result.pending.append(proposal)
            continue
        if fact.field == FactField.VITALS and fact.key == "temperature" and fact.status == FactStatus.ABSENT:
            continue  # A missing reading cannot erase an observed temperature.
        if fact.field == FactField.SEVERITY and any(
                _DENIAL_OF_WORST_PAIN.fullmatch(_normalized_text(text))
                for text in (fact.value, fact.source.source_text) if isinstance(text, str)):
            continue  # Denying the worst-ever pain does not supply a general severity.
        parent, name = _location(state, fact)
        current = getattr(parent, name)
        collection = isinstance(current, (list, dict))
        identity = _identity(fact, collection)
        change_confirmed = identity in confirmed_changes
        previous = next((f for f in reversed(result.facts) if _identity(f, collection) == identity), None)
        pending_conflicts = [c for c in result.conflicts if _identity(c.proposed, collection) == identity]
        # Reject non-scalar vitals and nested control fields hidden in open data.
        if isinstance(current, dict) and fact.status == FactStatus.PRESENT:
            if fact.key in {"workflow", "response_mode", "active_doctor_id", "risk_assessment", "case_id", "status", "doctor_handoff"}:
                result.rejected.append(RejectedFact(proposal=proposal, reason="Control keys are not clinical data"))
                continue
            if not isinstance(fact.value, (str, int, float)) or isinstance(fact.value, bool):
                result.rejected.append(RejectedFact(proposal=proposal, reason="A vital must be one scalar value"))
                continue
        if isinstance(fact.value, (list, dict)):
            result.rejected.append(RejectedFact(proposal=proposal, reason="Open clinical entries must be scalar; nested patches are not allowed"))
            continue
        old = (_stored_vital(current, fact) if isinstance(current, dict) else
               previous.value if isinstance(current, list) and previous else
               None if isinstance(current, list) else current)
        change_type = proposal.change_type
        temporal_location = fact.field == FactField.LOCATION and reported_location_change(old, fact.value, message.content)
        if temporal_location:
            change_type = "TEMPORAL_CHANGE"
            fact.source = fact.source.model_copy(update={"source_text": message.content})
        change_supported = temporal_location or _has_change_evidence(proposal)
        if pending_conflicts and not (change_confirmed or change_supported):
            result.pending.append(proposal)
            continue
        changed = previous is not None and (previous.status != fact.status or previous.value != fact.value)
        changed = changed or (old is not None and old != fact.value)
        refinement = False
        if (changed and isinstance(old, str) and isinstance(fact.value, str)
                and fact.status == "PRESENT" and not pending_conflicts and proposal.change_type == "NONE"):
            if fact.field == FactField.COURSE and all(
                    _UNCHANGED_COURSE.fullmatch(_normalized_text(value)) for value in (old, fact.value)):
                continue  # Keep the accepted statement and its original source.
            refinement = (fact.field == FactField.ONSET and previous is not None
                          and previous.value == old and _refines_recent_onset(previous, fact))
        if changed and previous and previous.observed_at and fact.observed_at < previous.observed_at:
            result.conflicts.append(PendingConflict(proposed=fact, old_value=old,
                reason="Older message cannot overwrite the latest accepted value"))
            continue
        if isinstance(current, list) and fact.status == FactStatus.ABSENT and previous is None and current:
            tracked = [f.value for f in result.facts if f.field == fact.field
                       and f.target_case_id == fact.target_case_id and f.status == FactStatus.PRESENT]
            # A new item denial leaves other tracked items intact. A blanket
            # denial or a legacy list without metadata still needs clarification.
            if fact.key == name or any(value not in tracked for value in current):
                result.conflicts.append(PendingConflict(proposed=fact, old_value=list(current),
                    reason="Denial contradicts existing list data or lacks original fact metadata"))
                continue
        if changed and not (refinement or change_confirmed or change_supported):
            result.conflicts.append(PendingConflict(proposed=fact, old_value=old,
                                                    reason="Change requires explicit correction or temporal evidence"))
            continue
        if isinstance(current, list):
            updated = list(current)
            if changed and previous and previous.value in updated:
                updated.remove(previous.value)
            if fact.status == FactStatus.PRESENT and fact.value not in updated:
                updated.append(fact.value)
        elif isinstance(current, dict):
            updated = {key: value for key, value in current.items()
                       if fact.field.canonical_key(key) != fact.key}
            if fact.status != FactStatus.ABSENT:
                updated[fact.key] = fact.value
        else:
            updated = fact.value if fact.status == FactStatus.PRESENT else None
        # Validate on a candidate before accepting any field or metadata update.
        candidate = state.model_copy(deep=True)
        candidate_parent, candidate_name = _location(candidate, fact)
        setattr(candidate_parent, candidate_name, updated)
        candidate = ClinicalState.model_validate(candidate.model_dump())
        state = candidate
        result.state = state
        if fact.target_case_id:
            case = next(c for c in state.cases if c.case_id == fact.target_case_id)
            case.status = "ACTIVE"
            if changed and not refinement:
                case.progress_history.append(ProgressEvent(
                    field=fact.field.value, key=fact.key, old_value=old, new_value=fact.value,
                    time=message.timestamp, type=change_type))
        # New medical input invalidates an earlier SAFE conclusion, including
        # patient-level updates. Never downgrade DANGEROUS or change doctor mode.
        for case in state.cases:
            if case.risk_assessment.level == "SAFE":
                case.risk_assessment.level = "NOT_ASSESSED"
        result.facts.append(fact)
        result.conflicts = [c for c in result.conflicts if _identity(c.proposed, collection) != identity]
    for answer in unavailable:
        case = next(c for c in state.cases if c.case_id == resolution.target_case_id)
        requirement = next(r for r in case.missing_information if r.key == answer.key
                           and r.target_case_id == answer.target_case_id)
        requirement.status = answer.status
    result.state = ClinicalState.model_validate(state.model_dump())
    return result
