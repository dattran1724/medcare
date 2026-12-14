"""Match the requested fact/key, not just a nonempty target collection."""
from collections.abc import Sequence
from medical_chatbot.schemas.clinical_state import ClinicalState
from medical_chatbot.schemas.facts import Fact
from medical_chatbot.schemas.requirements import Requirement

CORE_FIELDS = {
    "chief_complaint": "chief_complaint",
    "onset": "present_illness.onset",
    "duration": "present_illness.duration",
    "course": "present_illness.course",
    "location": "present_illness.location",
    "associated_symptoms": "present_illness.associated_symptoms",
    "aggravating_factors": "present_illness.aggravating_factors",
    "relieving_factors": "present_illness.relieving_factors",
}


def is_satisfied(state: ClinicalState, requirement: Requirement, facts: Sequence[Fact]) -> bool:
    value = state
    if requirement.target_case_id:
        value = next(c for c in state.cases if c.case_id == requirement.target_case_id)
    for part in requirement.target.value.split("."):
        value = getattr(value, part)
    match = next((f for f in reversed(facts)
                  if f.field == requirement.target and (f.field.is_scalar or f.key == requirement.key)
                  and f.target_case_id == requirement.target_case_id), None)
    if match:
        if match.status == "UNCERTAIN":
            return False
        if match.status == "ABSENT":
            return isinstance(value, (list, dict))
        if isinstance(value, list):
            return match.value in value
        if isinstance(value, dict):
            readings = [v for k, v in value.items() if requirement.target.canonical_key(k) == requirement.key]
            return bool(readings) and all(reading == match.value for reading in readings)
        return value is not None and value == match.value
    # A general list question is answered by a known item. This does not answer
    # a specific question such as fever just because cough is already recorded.
    if isinstance(value, list) and requirement.key == requirement.target.value.rsplit(".", 1)[-1]:
        return bool(value)
    if isinstance(value, (list, dict)):
        return False
    return value is not None
