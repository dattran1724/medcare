import json
from hashlib import sha256

from medical_chatbot.schemas.consultation import ConsultationAnswer, ConsultationInput, ConsultationOutput
from medical_chatbot.schemas.safety import SafetyCheckResult


CONCLUSION_QUALITY_CRITERIA = {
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
        "important diagnostic limit in structured fields cannot disappear from the final answer. It distinguishes "
        "patient-denied warning symptoms from a normal examination or exclusion of all dangerous causes."),
}


def consultation_claims(output) -> dict[str, str]:
    """Stable IDs cover medical claims and the usefulness of the actual answer."""
    claims = {key: value for key, value in {
        "assessment": " ".join(filter(None, (output.working_assessment,
            output.leading_explanation_reason))),
        "risk": output.risk_rationale, "follow_up": output.follow_up_plan,
        "draft_response": output.draft_response,
    }.items() if value}
    for field in ("recommendations", "safety_net", "danger_signs"):
        claims.update({f"{field}:{index}": text for index, text in enumerate(getattr(output, field))})
    if output.purpose == "USER_CONCLUSION":
        claims.update(CONCLUSION_QUALITY_CRITERIA)
    return claims


def consultation_digest(output) -> str:
    reviewed = output.model_dump(mode="json", include=set(ConsultationAnswer.model_fields))
    content = json.dumps(reviewed, ensure_ascii=False, sort_keys=True)
    return sha256(content.encode("utf-8")).hexdigest()


def grounding_issues(output, review, medical_ids: set[str], patient_ids: set[str] | None = None) -> list[str]:
    if review is None or review.decision != "PASS":
        return ["A passing claim-level clinical review is required"]
    if review.draft_hash != consultation_digest(output):
        return ["Clinical review does not match the current draft content"]
    expected = consultation_claims(output)
    checked = {item.claim_id: item for item in review.checks}
    if len(checked) != len(review.checks) or set(checked) != set(expected):
        return ["Clinical review must cover every supplied claim ID exactly once"]
    issues = []
    for key, check in checked.items():
        quality = key in CONCLUSION_QUALITY_CRITERIA
        allowed = medical_ids | (patient_ids or set()) if key == "risk" or quality else medical_ids
        if not check.supported:
            issues.append(f"{'Failed answer quality check' if quality else 'Unsupported clinical claim'} {key}: {check.reason}")
        if not check.evidence_ids and not quality:
            issues.append(f"Claim {key} has no supporting evidence IDs")
        elif not set(check.evidence_ids) <= allowed:
            issues.append(f"Claim {key} cites unavailable evidence IDs")
        if key.startswith("recommendations:"):
            evidence = output.recommendation_evidence.get(expected[key], [])
            if set(check.evidence_ids) != set(evidence):
                issues.append(f"Recommendation review and source mapping disagree: {key}")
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
        failed.extend(grounding_issues(output, output.conclusion_review,
                                      {source.chunk_id for source in output.rag_sources},
                                      {fact.fact_id for fact in data.facts}))
    if data.risk.result == "DANGEROUS":
        failed.append("Dangerous risk must be handled by a doctor")
    if data.conflicts:
        failed.append("Unresolved clinical conflicts remain")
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
