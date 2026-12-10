from typing import TypedDict
import logging
import os
import time

from langgraph.graph import END, START, StateGraph

from medical_chatbot.rag import RagResult
from medical_chatbot.schemas.consultation import ConsultationInput, ConsultationOutput
from .evaluator import doctor_summary_fallback, evaluate_consultation, failed_consultation

logger = logging.getLogger(__name__)


def _pause_after_rag() -> None:
    try:
        delay = max(0.0, float(os.getenv("MEDCARE_RAG_TO_AGENT2_DELAY", "0")))
    except ValueError:
        delay = 0.0
    if delay:
        logger.info("Waiting %.1f seconds between RAG and Agent 2", delay)
        time.sleep(delay)


class ConsultationGraphState(TypedDict, total=False):
    input: ConsultationInput
    rag: RagResult | None
    output: ConsultationOutput


def build_consultation_graph(*, generate_json=None):
    def evaluate(state):
        try:
            return {"output": evaluate_consultation(state["input"], rag=state.get("rag"),
                                                     generate_json=generate_json)}
        except Exception as error:
            logger.exception("Agent 2 consultation failed type=%s", type(error).__name__)
            if state["input"].purpose == "DOCTOR_SUMMARY":
                return {"output": doctor_summary_fallback(state["input"])}
            return {"output": failed_consultation(error, purpose=state["input"].purpose)}

    graph = StateGraph(ConsultationGraphState)
    graph.add_node("evaluate", evaluate)
    graph.add_edge(START, "evaluate")
    graph.add_edge("evaluate", END)
    return graph.compile()


def run_consultation(input_data: ConsultationInput, *, rag=None, rag_service=None,
                     generate_json=None) -> ConsultationOutput:
    user_message = next((m for m in reversed(input_data.conversation.messages)
                         if m.role == "USER"), None)
    if rag is None and rag_service is not None and input_data.clinical_state.current_case_id:
        if user_message is not None:
            rag = rag_service.assess(input_data.conversation, user_message,
                                     input_data.clinical_state.current_case_id,
                                     purpose="CONSULTATION")
            _pause_after_rag()
    graph = build_consultation_graph(generate_json=generate_json)
    result = graph.invoke({"input": input_data, "rag": rag})["output"]
    if (result.search_web_required and input_data.purpose == "USER_CONCLUSION"
            and input_data.risk.result != "DANGEROUS" and rag is not None
            and rag.status == "READY" and rag.retrieval_source != "WEB" and result.evidence_ids
            and rag_service is not None and user_message is not None):
        web_rag = rag_service.assess(
            input_data.conversation, user_message,
            input_data.clinical_state.current_case_id,
            purpose="CONSULTATION", force_web=True,
            query_override=(result.evidence_review.web_query
                            if result.evidence_review else None))
        _pause_after_rag()
        result = graph.invoke({"input": input_data, "rag": web_rag})["output"]
    return result
