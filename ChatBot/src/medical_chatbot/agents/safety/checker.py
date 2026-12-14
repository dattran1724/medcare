import json
from hashlib import sha256
import re

from medical_chatbot.schemas.consultation import ConsultationAnswer, ConsultationInput, ConsultationOutput
from medical_chatbot.schemas.facts import FactField
from medical_chatbot.schemas.safety import SafetyCheckResult


CONCLUSION_QUALITY_CRITERIA = {
    "quality:patient_findings": (
        "Every patient finding in ALL structured fields and the actual answer preserves its source and certainty. "
        "Patient-denied weakness, numbness or speech symptoms do not establish 'không có dấu hiệu thần kinh khu trú' "
        "or a normal neurological examination. No device or measurement does not establish a normal vital; "
        "unknown allergy/history does not establish absence. An attributed clinician/test result needs an actual "
        "supplied report. Judge the EXACT assertion, not a weaker paraphrase or a disclaimer elsewhere. "
        "An unresolved conflict is unknown: neither the old nor proposed value is a confirmed finding, "
        "even if an older message or another field repeats it. "
        "Cite patient fact/message IDs; medical guidelines cannot establish this patient's findings."),
    "quality:explanation": (
        "The patient-facing answer states the most defensible provisional explanation, links it to "
        "this patient's discriminating findings, and explains material uncertainties or alternatives "
        "without inventing a differential or presenting a hypothesis as a confirmed diagnosis."),
    "quality:actions": (
        "The patient-facing answer gives source-supported actions suited to the patient's context: "
        "what to do, how to apply it and its purpose, when the sources provide those details. Vague "
        "'relax/rest/monitor' or naming unspecified relaxation exercises does not explain HOW. "
        "Choose a concrete sourced measure the patient can understand and apply, rather than list modalities. Medicine "
        "options respect missing contraindication history; no invented regimen or universal safe-use threshold."),
    "quality:follow_up": (
        "The patient-facing answer distinguishes routine reassessment from urgent/emergency care, "
        "with observable triggers and the action for each. It explains what to track while monitoring. "
        "Use timeframes only when supported, not a fabricated deadline or 'seek care if worse' alone."),
    "quality:consistency": (
        "The patient-facing answer preserves the useful assessment, actions and material limitations "
        "of the structured output, with no new claim or stronger certainty. A monitoring diary or "
        "important diagnostic limit in structured fields cannot disappear from the final answer. "
        "Unresolved conflicts and their practical limits must be explained in the actual answer. "
        "Distinguish patient-denied warning symptoms from a normal examination or exclusion of all dangerous causes."),
}

EVIDENCE_RULES = {
    "medical": "Cite one or more medical chunk IDs that support the claim.",
    "patient": "Cite one or more patient fact or message IDs that support the finding.",
    "mixed": "Cite medical chunk IDs for the interpretation or guidance and patient IDs for patient findings. At least one medical chunk ID is required.",
    "risk": "Cite patient IDs for reported or denied signs and medical IDs for clinical interpretation. At least one ID is required.",
    "optional": "IDs are optional. Cite only available patient or medical IDs when needed. A statement about the limits of chat assessment does not need a citation by itself.",
}


def claim_evidence_rule(claim_id: str) -> str:
    if claim_id == "quality:patient_findings":
        return "patient"
    if claim_id in {"assessment", "draft_response"}:
        return "mixed"
    if claim_id == "risk":
        return "risk"
    if claim_id == "diagnosis_status" or claim_id in CONCLUSION_QUALITY_CRITERIA:
        return "optional"
    return "medical"


def consultation_claims(output) -> dict[str, str]:
    """Stable IDs cover medical claims and the usefulness of the actual answer."""
    claims = {key: value for key, value in {
        "assessment": " ".join(filter(None, (output.working_assessment,
            output.leading_explanation_reason))),
        "risk": output.risk_rationale, "diagnosis_status": output.diagnosis_status,
        "follow_up": output.follow_up_plan,
        "draft_response": output.draft_response,
    }.items() if value}
    for field in ("recommendations", "safety_net", "danger_signs"):
        claims.update({f"{field}:{index}": text for index, text in enumerate(getattr(output, field))})
    claims.update({f"conflict:{item.conflict_id}": item.reason for item in output.conflict_impacts})
    if output.purpose == "USER_CONCLUSION":
        claims.update(CONCLUSION_QUALITY_CRITERIA)
    return claims


def consultation_digest(output) -> str:
    reviewed = output.model_dump(mode="json", include=set(ConsultationAnswer.model_fields))
    content = json.dumps(reviewed, ensure_ascii=False, sort_keys=True)
    return sha256(content.encode("utf-8")).hexdigest()


def active_conflicts(data: ConsultationInput):
    return [c for c in data.conflicts if c.proposed.target_case_id in (None, data.clinical_state.current_case_id)]


def matching_conflict(data, field, key, case_id):
    root_key = field.value.rsplit(".", 1)[-1]
    return next((c for c in active_conflicts(data) if c.proposed.field == field
                 and c.proposed.target_case_id == case_id
                 and (field.is_scalar or c.proposed.key == key or root_key in {c.proposed.key, key})), None)


def patient_evidence_ids(data: ConsultationInput) -> set[str]:
    return {fact.fact_id for fact in data.facts
            if not matching_conflict(data, fact.field, fact.key, fact.target_case_id)} | {
        message.message_id for message in data.conversation.messages if message.role in {"USER", "DOCTOR"}}


def patient_wording_issues(data: ConsultationInput, output: ConsultationAnswer | ConsultationOutput) -> list[str]:
    """Catch known upgrades in certainty even when a model reviewer returns PASS."""
    user_ids = {message.message_id for message in data.conversation.messages if message.role == "USER"}
    case_id = data.clinical_state.current_case_id
    facts = [fact for fact in data.facts if fact.source.message_id in user_ids
             and fact.target_case_id in (None, case_id)
             and not matching_conflict(data, fact.field, fact.key, fact.target_case_id)]
    mentions_test = any(f.field == FactField.LABS and f.status == "PRESENT" for f in facts)
    limited_history = any(f.field == FactField.CONDITIONS and f.status == "ABSENT"
                          and re.search(r"đã biết|được chẩn đoán|được ghi nhận", f.source.source_text, re.IGNORECASE)
                          for f in facts)
    prose = [output.summary, output.problem_statement, output.working_assessment, output.preliminary_assessment,
             output.leading_explanation, output.leading_explanation_reason, output.diagnosis_status,
             output.risk_rationale, output.draft_response, *output.confirmed_findings, *output.findings,
             *output.uncertainties, *output.possible_explanations, *output.recommendations,
             output.follow_up_plan, *output.danger_signs, *output.safety_net]
    for item in output.explanation_details:
        prose.extend((item.name, item.why_it_fits, item.what_is_missing_or_against))
    text = "\n".join(part.casefold() for part in prose if part)
    issues = []
    if limited_history and re.search(
            r"\bkhông (?:có |mắc )?(?:bệnh nền|bệnh mạn tính)\b(?!\s+(?:nào\s+)?(?:đã|được)\b)", text):
        issues.append("Keep the limit in the user's history: no known or diagnosed condition is not absence of all conditions.")
    if mentions_test and re.search(
            r"\bđã (?:được )?(?:xác định|xác nhận|chẩn đoán xác định) (?:là )?(?:nhiễm|mắc)\b"
            r"[^.!?\n]*\b(?:qua|bằng|dựa trên|dựa vào) (?:kết quả )?(?:test|xét nghiệm)\b", text):
        issues.append("Attribute the test result to the user and keep the diagnosis provisional unless independently documented.")
    if output.diagnosis_status and re.search(
            r"\b(?:chưa cần|không cần|không nên|chỉ cần|nên)\b[^.!?\n]{0,35}\b(?:xét nghiệm|chụp)\b",
            output.diagnosis_status, re.IGNORECASE):
        issues.append("Use diagnosis_status only for certainty. Decisions about tests need separate source-backed review.")
    return issues


def consultation_input_digest(data: ConsultationInput) -> str:
    return sha256(json.dumps(data.model_dump(mode="json"), ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def conflict_impact_issues(data, output, medical_ids):
    expected = {c.proposed.fact_id for c in active_conflicts(data)}
    impacts = {item.conflict_id: item for item in output.conflict_impacts}
    if set(impacts) != expected or len(impacts) != len(output.conflict_impacts):
        return ["Each active conflict needs exactly one evidence-backed impact assessment"]
    issues = []
    for item in impacts.values():
        if not item.evidence_ids or not set(item.evidence_ids) <= medical_ids:
            issues.append("Conflict impact cites missing or unavailable medical evidence")
    if expected and output.status == "READY_FOR_REVIEW":
        if any(item.blocks_conclusion for item in impacts.values()):
            issues.append("An essential unresolved conflict cannot be published as a conclusion")
        if not output.uncertainties:
            issues.append("Explain unresolved information and the limits of the conclusion")
    return issues


def grounding_issues(output, review, medical_ids: set[str], patient_ids: set[str] | None = None) -> list[str]:
    if review is None or review.decision != "PASS":
        return ["A passing claim-level clinical review is required"]
    if review.draft_hash != consultation_digest(output):
        return ["Clinical review does not match the current draft content"]
    expected = consultation_claims(output)
    checked = {item.claim_id: item for item in review.checks}
    issues = []
    missing = sorted(set(expected) - set(checked))
    if missing:
        issues.append("Missing claim checks: " + ", ".join(missing))
    if set(checked) - set(expected):
        issues.append("Review contains unexpected claim IDs")
    if len(checked) != len(review.checks):
        issues.append("Review contains duplicate claim IDs")
    if issues:
        return issues
    for key, check in checked.items():
        quality = key in CONCLUSION_QUALITY_CRITERIA
        rule = claim_evidence_rule(key)
        if rule == "patient":
            allowed = patient_ids or set()
        elif rule == "medical":
            allowed = medical_ids
        else:
            allowed = medical_ids | (patient_ids or set())
        evidence_ids = set(check.evidence_ids)
        if not check.supported:
            issues.append(f"{'Failed answer quality check' if quality else 'Unsupported clinical claim'} {key}: {check.reason}")
        if not evidence_ids and rule != "optional":
            issues.append(f"Claim {key} has no supporting evidence IDs")
        elif not evidence_ids <= allowed:
            issues.append(f"Claim {key} cites unavailable evidence IDs")
        elif rule == "mixed" and not evidence_ids & medical_ids:
            issues.append(f"Claim {key} requires medical evidence for its clinical guidance")
        if key.startswith("recommendations:"):
            evidence = output.recommendation_evidence.get(expected[key], [])
            if set(check.evidence_ids) != set(evidence):
                issues.append(f"Recommendation review and source mapping disagree: {key}")
        if key.startswith("conflict:"):
            impact = next(item for item in output.conflict_impacts if key == f"conflict:{item.conflict_id}")
            if set(check.evidence_ids) != set(impact.evidence_ids):
                issues.append("Conflict review and source mapping disagree")
    return issues


def check_consultation(data: ConsultationInput, output: ConsultationOutput) -> SafetyCheckResult:
    """Validate an Agent 2 draft without rewriting it or starting a repair loop."""
    failed: list[str] = []
    valid_ids = set(data.rag_evidence_ids)
    valid_ids.update(fact.fact_id for fact in data.facts)
    valid_ids.update(fact.source.message_id for fact in data.facts)
    valid_ids.update(source.chunk_id for source in output.rag_sources)

    if output.status != "READY_FOR_REVIEW":
        failed.append("Agent 2 did not return READY_FOR_REVIEW")
    if not output.draft_response:
        failed.append("Draft response is missing")
    if not (output.working_assessment or output.preliminary_assessment):
        failed.append("Preliminary assessment is missing")
    if not output.risk_rationale:
        failed.append("Risk rationale is missing")
    if not (output.recommendations or output.safety_net or output.follow_up_plan):
        failed.append("Actionable guidance is missing")
    if output.purpose == "USER_CONCLUSION":
        failed.extend(patient_wording_issues(data, output))
        failed.extend(grounding_issues(output, output.conclusion_review,
                                      {source.chunk_id for source in output.rag_sources},
                                      patient_evidence_ids(data)))
    if data.risk.result == "DANGEROUS":
        failed.append("Dangerous risk must be handled by a doctor")
    conflicts = active_conflicts(data)
    if any(c.clarification_status == "MISSING" for c in conflicts):
        failed.append("Unanswered conflict clarification remains")
    medical_ids = {source.chunk_id for source in output.rag_sources}
    failed.extend(conflict_impact_issues(data, output, medical_ids))
    if conflicts and output.conflict_input_hash != consultation_input_digest(data):
        failed.append("Conflict impact assessment does not match the current patient data")
    if not set(output.evidence_ids) <= valid_ids:
        failed.append("Draft contains unavailable evidence")
    recommendation_ids = {
        evidence_id for ids in output.recommendation_evidence.values() for evidence_id in ids
    }
    if output.recommendations and not output.recommendation_evidence:
        failed.append("Recommendations have no evidence mapping")
    if not recommendation_ids <= valid_ids:
        failed.append("Recommendation contains unavailable evidence")

    if failed:
        return SafetyCheckResult(decision="FAIL", reason=failed[0], failed_checks=failed,
                                 evidence_ids=sorted(valid_ids), requires_doctor=True)
    return SafetyCheckResult(decision="PASS", reason="Fields, source IDs and claim-level review passed",
                             evidence_ids=sorted(output.evidence_ids), requires_doctor=False)
