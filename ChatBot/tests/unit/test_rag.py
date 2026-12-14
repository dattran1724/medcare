"""RAG tests using synthetic search results."""
from io import BytesIO
import json

import pytest

from medical_chatbot.agents.intake.graph import IntakeSession, build_intake_graph, run_turn
from medical_chatbot.rag import (IntakeRag, _is_intake_only_chunk, _is_pediatric_chunk,
                                 build_search_query, extract_search_keywords,
                                 generate_search_query, tavily_search)
from medical_chatbot.schemas.clinical_state import ClinicalCase, ClinicalState
from medical_chatbot.schemas.conversation import Conversation, Message

TEXT = "Synthetic source passage for testing citation grounding only."


def chunk():
    return {"chunk_id": "c1", "text": TEXT, "source": "guide.md", "pages": [3],
            "heading_path": ["Section A"]}


def context(age=None):
    case = ClinicalCase(case_id="case1", chief_complaint="headache")
    state = ClinicalState(current_case_id="case1", cases=[case], **(
        {"patient_info": {"age": age}} if age is not None else {}))
    conversation = Conversation(conversation_id="conv", patient_id="synthetic",
        clinical_state=state)
    message = Message(message_id="u1", role="USER", content="headache",
                      timestamp="2026-11-08T10:00:00+07:00")
    return conversation, message


def rag_answer(**changes):
    return {"requirements": [{
        "key": "symptom_context", "target": "present_illness.associated_symptoms",
        "priority": "HIGH", "reason": "Synthetic question support",
        "evidence_ids": ["c1"]}],
        "red_flags_to_check": [],
        "evidence": [{"chunk_id": "c1"}]} | changes


def test_atlas_fields_are_passed_to_gemini_and_citation_is_checked():
    conversation, message = context()
    captured = {}
    def generate(payload):
        captured.update(payload)
        return json.dumps(rag_answer())
    result = IntakeRag(search_fn=lambda query: [chunk()], generate_json=generate).assess(
        conversation, message, "case1")
    assert result.status == "READY"
    assert set(captured["documents"][0]) == {
        "chunk_id", "text", "source", "pages", "heading_path"}
    assert result.sources[0].source == "guide.md"
    assert result.requirements[0].key == "symptom_context"


def test_tavily_fallback_is_used_after_empty_atlas_result():
    conversation, message = context()
    web_chunk = chunk() | {"chunk_id": "web_c1", "source": "https://www.who.int/headache"}
    answer = rag_answer()
    answer["evidence"] = [{"chunk_id": "web_c1"}]
    answer["requirements"][0]["evidence_ids"] = ["web_c1"]
    result = IntakeRag(search_fn=lambda _: [], web_search_fn=lambda _: [web_chunk],
        generate_json=lambda _: json.dumps(answer)).assess(conversation, message, "case1")
    assert result.status == "READY"
    assert result.retrieval_source == "WEB"
    assert result.sources[0].source.startswith("https://")


def test_consultation_skips_atlas_question_bank_for_web_guidance():
    conversation, message = context()
    atlas_chunk = chunk() | {
        "heading_path": ["Questions box 31.3. headache questions"],
        "text": "Questions box\n1. Is the pain sudden?\n2. Is there vomiting?",
    }
    web_chunk = chunk() | {"chunk_id": "web_c1", "source": "https://www.who.int/headache"}
    answer = rag_answer()
    answer["evidence"] = [{"chunk_id": "web_c1"}]
    answer["requirements"][0]["evidence_ids"] = ["web_c1"]
    called = []
    result = IntakeRag(
        search_fn=lambda _: [atlas_chunk],
        web_search_fn=lambda _: called.append(True) or [web_chunk],
        generate_json=lambda _: json.dumps(answer),
    ).assess(conversation, message, "case1", purpose="CONSULTATION")
    assert result.status == "READY"
    assert result.retrieval_source == "WEB"
    assert called == [True]
    assert result.sources[0].chunk_id == "web_c1"


def test_consultation_keeps_retrieved_chunks_for_agent2_review():
    conversation, message = context()
    first = chunk()
    second = first | {"chunk_id": "c2", "text": "Complementary risk guidance."}
    result = IntakeRag(
        search_fn=lambda _: [first, second],
        generate_json=lambda _: json.dumps(rag_answer()),
    ).assess(conversation, message, "case1", purpose="CONSULTATION")
    assert result.status == "READY"
    assert [item.chunk_id for item in result.sources] == ["c1", "c2"]
    assert [item.chunk_id for item in result.evidence] == ["c1", "c2"]


def test_consultation_web_uses_reviewers_targeted_query():
    conversation, message = context()
    queries = []
    def redundant_keyword_extraction(_query):
        raise AssertionError("The reviewer's prepared query must not be rewritten")
    result = IntakeRag(web_search_fn=lambda query: queries.append(query) or [chunk()],
                      keyword_fn=redundant_keyword_extraction).assess(
        conversation, message, "case1", purpose="CONSULTATION", force_web=True,
        query_override="adult headache self care guideline")
    assert result.status == "READY"
    assert queries == ["adult headache self care guideline"]


def test_mixed_question_box_chunk_is_kept_for_consultation():
    clinical_chunk = chunk() | {
        "heading_path": ["Headache", "Questions box 31.3"],
        "text": "Questions box\n1. Is the pain sudden?\n2. Is there vomiting?\n"
                "Sudden severe headache with neck stiffness can suggest subarachnoid hemorrhage.",
    }
    assert not _is_intake_only_chunk(clinical_chunk)


def test_question_list_chunk_is_filtered_for_consultation():
    question_chunk = chunk() | {
        "heading_path": ["Questions box 31.3"],
        "text": "Questions box\n1. Where is the pain?\n2. How severe is it?",
    }
    assert _is_intake_only_chunk(question_chunk)


def test_adult_consultation_filters_pediatric_chunks():
    conversation, message = context(age=30)
    adult = chunk() | {"chunk_id": "adult", "source": "adult-guide.md"}
    pediatric = chunk() | {
        "chunk_id": "child", "source": "Sach-huong-dan-chan-doan-va-dieu-tri-benh-tre-em-cap-nhat-nam-2020.md",
        "heading_path": ["3. CHẨN ĐOÁN", "3.2. Biểu hiện lâm sàng"],
    }
    captured = {}
    def generate(payload):
        captured["documents"] = payload["documents"]
        return json.dumps(rag_answer() | {
            "evidence": [{"chunk_id": "adult"}],
            "requirements": [{
                "key": "symptom_context", "target": "present_illness.associated_symptoms",
                "priority": "HIGH", "reason": "Synthetic question support",
                "evidence_ids": ["adult"],
            }],
        })
    result = IntakeRag(search_fn=lambda _: [pediatric, adult], generate_json=generate).assess(
        conversation, message, "case1", purpose="CONSULTATION")
    assert result.status == "READY"
    assert [item.chunk_id for item in result.sources] == ["adult"]
    assert not captured  # Agent 2, not the retrieval adapter, interprets these chunks.


def test_pediatric_marker_detection_is_conservative():
    assert _is_pediatric_chunk({"source": "pediatric-guide.md", "heading_path": [], "text": ""})
    assert not _is_pediatric_chunk({
        "source": "guideline.md", "heading_path": ["Management in adults and children"],
        "text": "There are separate instructions for children and adults.",
    })
    assert not _is_pediatric_chunk({
        "source": "adult-guide.md", "heading_path": ["Adult headache"],
        "text": "This section does not apply to children.",
    })


@pytest.mark.parametrize("allow_web", [True, False])
def test_adult_consultation_never_reuses_pediatric_sources_on_fallback(allow_web):
    conversation, message = context(age=30)
    pediatric = chunk() | {"source": "Sach-huong-dan-benh-tre-em.md"}
    calls = []
    result = IntakeRag(search_fn=lambda _: [pediatric],
                      web_search_fn=lambda query: calls.append(query) or [pediatric],
                      allow_web_search=allow_web).assess(
                          conversation, message, "case1", purpose="CONSULTATION")
    assert len(calls) == int(allow_web)
    assert result.status == "UNAVAILABLE" and not result.sources


def test_tavily_requires_explicit_configuration(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert tavily_search("headache") == []


@pytest.mark.parametrize("domains", [None, "www.who.int,KCB.VN"])
def test_tavily_restricts_request_and_checks_the_result_host(monkeypatch, domains):
    monkeypatch.setenv("TAVILY_API_KEY", "synthetic")
    if domains is None:
        monkeypatch.delenv("TAVILY_SEARCH_DOMAINS", raising=False)
    else:
        monkeypatch.setenv("TAVILY_SEARCH_DOMAINS", domains)

    def respond(request, **_kwargs):
        sent = json.loads(request.data)
        allowed = set(sent["include_domains"])
        assert sent["include_domains_mode"] == "restrict"
        assert {"archive.cdc.gov", "stacks.cdc.gov"} <= set(sent["exclude_domains"])
        assert {"who.int", "kcb.vn"} <= allowed and "ho.int" not in allowed
        if domains is None:
            assert {"health.gov.au", "idsociety.org", "nice.org.uk", "medlineplus.gov"} <= allowed
        else:
            assert allowed == {"who.int", "kcb.vn"}
        urls = ["https://ho.int/unapproved", "https://who.int.example.org/fake",
                "https://stacks.cdc.gov/view/cdc/118364",
                "https://archive.cdc.gov/www_cdc_gov/outpatient-treatment-overview.html",
                "https://www.who.int/guide", "https://icd10.kcb.vn/guide"]
        return BytesIO(json.dumps({"results": [{"url": url, "content": TEXT} for url in urls]}).encode())

    monkeypatch.setattr("medical_chatbot.rag.urlopen", respond)
    assert [result["source"] for result in tavily_search("clinical guidance")] == [
        "https://www.who.int/guide", "https://icd10.kcb.vn/guide",
    ]


def test_search_query_uses_case_context_without_full_history():
    conversation, message = context()
    query = build_search_query(conversation.clinical_state.cases[0], message)
    assert query.startswith("clinical guideline headache")
    assert "headache" in query


def test_consultation_query_prioritizes_clinical_guidance():
    conversation, message = context()
    query = build_search_query(conversation.clinical_state.cases[0], message,
                               purpose="CONSULTATION")
    assert "dấu hiệu nguy hiểm" in query
    assert "chẩn đoán phân biệt" not in query
    assert "ngÆ°" not in query
    assert "information to assess" not in query


def test_consultation_query_uses_known_patient_group():
    conversation, message = context(age=30)
    conversation.clinical_state.cases[0].present_illness.location = "vùng trán"
    query = build_search_query(conversation.clinical_state.cases[0], message,
                               purpose="CONSULTATION", patient_group="người lớn")
    assert "người lớn" in query
    assert "vùng trán" in query


def test_search_keywords_are_structured_and_limited():
    raw = json.dumps({"keywords": ["chóng mặt", "dấu hiệu nguy hiểm"]}, ensure_ascii=False)
    assert extract_search_keywords("long user message", generate_json=lambda *_args, **_kwargs: raw) == [
        "chóng mặt", "dấu hiệu nguy hiểm"
    ]


def test_search_query_is_rewritten_from_keywords():
    raw = json.dumps({"search_query": "hướng dẫn đánh giá chóng mặt từng cơn ở người lớn"},
                     ensure_ascii=False)
    assert generate_search_query(["chóng mặt từng cơn", "người lớn"],
                                 generate_json=lambda *_args, **_kwargs: raw) == \
        "hướng dẫn đánh giá chóng mặt từng cơn ở người lớn"


def test_web_search_receives_extracted_keywords():
    conversation, message = context()
    captured = {}
    def web(query):
        captured["query"] = query
        return []
    IntakeRag(search_fn=lambda _: [], web_search_fn=web,
              keyword_fn=lambda _: ["chóng mặt", "dấu hiệu nguy hiểm"]).assess(
                  conversation, message, "case1")
    assert captured["query"] == "chóng mặt dấu hiệu nguy hiểm"


def test_web_search_receives_llm_query_from_keywords():
    conversation, message = context()
    captured = {}
    def web(query):
        captured["query"] = query
        return []
    IntakeRag(search_fn=lambda _: [], web_search_fn=web,
              keyword_fn=lambda _: ["chóng mặt từng cơn", "người lớn"],
              query_fn=lambda keys: "hướng dẫn đánh giá chóng mặt từng cơn ở người lớn").assess(
                  conversation, message, "case1")
    assert captured["query"] == "hướng dẫn đánh giá chóng mặt từng cơn ở người lớn"


def test_atlas_only_mode_does_not_call_web_fallback():
    conversation, message = context()
    result = IntakeRag(search_fn=lambda _: [], web_search_fn=lambda _: pytest.fail("web search called"),
                       allow_web_search=False).assess(conversation, message, "case1")
    assert result.status == "UNAVAILABLE"


def test_force_web_bypasses_atlas_for_consultation_retry():
    conversation, message = context()
    called = {"atlas": False, "web": False}

    def atlas(_):
        called["atlas"] = True
        pytest.fail("Atlas must be bypassed")

    def web(_):
        called["web"] = True
        return [chunk()]

    result = IntakeRag(search_fn=atlas, web_search_fn=web,
                       generate_json=lambda _: json.dumps(rag_answer())).assess(
                           conversation, message, "case1", purpose="CONSULTATION",
                           force_web=True)
    assert result.status == "READY"
    assert called == {"atlas": False, "web": True}


@pytest.mark.parametrize("search_fn", [lambda _: [], lambda _: (_ for _ in ()).throw(ConnectionError())])
def test_no_atlas_evidence_or_search_error_does_not_call_gemini(search_fn):
    conversation, message = context()
    def fail(_):
        pytest.fail("Gemini must not run without retrieved Atlas evidence")
    result = IntakeRag(search_fn=search_fn, generate_json=fail).assess(conversation, message, "case1")
    assert result.status in {"UNAVAILABLE", "FAILED"}


@pytest.mark.parametrize("answer,expected_status,expected_stage", [
    ({"requirements": [], "red_flags_to_check": [],
      "evidence": [{"chunk_id": "c1"}]}, "READY", "rag"),
    ({"requirements": [{"key": "x", "target": "present_illness.associated_symptoms",
       "priority": "HIGH", "reason": "Unsupported", "evidence_ids": ["missing"]}],
      "red_flags_to_check": [], "evidence": [{"chunk_id": "c1"}]},
     "FAILED", "requirement_evidence_validation"),
    ({"requirements": [{"key": "x", "target": "present_illness.associated_symptoms",
       "priority": "HIGH", "reason": "Unsupported", "evidence_ids": ["c1"]}],
      "red_flags_to_check": [], "evidence": [{"chunk_id": "unknown"}]},
     "FAILED", "citation_chunk_validation"),
])
def test_invalid_or_insufficient_evidence_is_classified(answer, expected_status, expected_stage):
    conversation, message = context()
    result = IntakeRag(search_fn=lambda _: [chunk()],
        generate_json=lambda _: json.dumps(answer)).assess(conversation, message, "case1")
    assert result.status == expected_status
    if result.error:
        assert result.error.stage == expected_stage
        assert result.error.code == "VALIDATION"


def graph_with(service):
    def extract(payload):
        return json.dumps({"case_result": {"resolution": "NEW_CASE", "new_problem": "headache"},
                           "need_medical_rag": True, "rag_reason": "Specialist question support"})
    def screen(payload):
        msg = payload["new_message"]
        return json.dumps({"result": "SAFE", "reason": "Synthetic screening",
            "evidence": [{"message_id": msg["message_id"], "source_text": msg["content"]}]})
    return build_intake_graph(extract_json=extract, risk_json=screen,
                              question_json=lambda _: "{}", rag_service=service)


def test_agent1_continues_when_rag_returns_ready_without_risk_assessment():
    service = IntakeRag(search_fn=lambda _: [chunk()],
        generate_json=lambda _: json.dumps(rag_answer()))
    def extract(payload):
        return json.dumps({"case_result":{"resolution":"NEW_CASE","new_problem":"headache"},
            "need_medical_rag":True,"rag_reason":"Specialist question support"})
    def screen(payload):
        message=payload["new_message"]
        return json.dumps({"result":"SAFE","reason":"Synthetic screening",
            "evidence":[{"message_id":message["message_id"],"source_text":message["content"]}]})
    def ask(payload):
        return json.dumps({"question":"Could you describe the other symptoms?",
            "scope_ids":[scope["id"] for scope in payload["approved_scopes"]]})
    graph=build_intake_graph(extract_json=extract,risk_json=screen,question_json=ask,rag_service=service)
    conversation, _ = context()
    result=run_turn(graph,IntakeSession(conversation=conversation),
        Message(message_id="u2",role="USER",content="headache detail",
                timestamp="2026-11-08T11:00:00+07:00"))
    assert result.rag.status == "READY"
    assert result.output.next_action == "ASK_MORE"
    assert result.output.response_text


@pytest.mark.parametrize("search_fn,expected", [
    (lambda _: [], "HANDOFF_DOCTOR"),
    (lambda _: (_ for _ in ()).throw(ConnectionError()), "HANDOFF_DOCTOR"),
])
def test_agent1_hands_off_when_atlas_has_no_evidence_or_fails(search_fn, expected):
    service = IntakeRag(search_fn=search_fn)
    conversation, _ = context()
    result = run_turn(graph_with(service), IntakeSession(conversation=conversation),
        Message(message_id="u2", role="USER", content="headache detail",
                timestamp="2026-11-08T11:00:00+07:00"))
    assert result.output.next_action == expected
    assert result.session.conversation.messages[-1].role == "AI"
    assert result.rag.status in {"UNAVAILABLE", "FAILED"}


def test_agent1_keeps_rag_conditions_and_skips_atlas_when_not_requested():
    class NoSearch:
        def assess(self, *args):
            pytest.fail("RAG must be skipped when screening and extraction do not request it")
    def extract(payload):
        return json.dumps({"case_result": {"resolution": "NEW_CASE", "new_problem": "headache"}})
    def screen(payload):
        msg = payload["new_message"]
        return json.dumps({"result": "SAFE", "reason": "Synthetic screening",
            "evidence": [{"message_id": msg["message_id"], "source_text": msg["content"]}]})
    graph = build_intake_graph(extract_json=extract, risk_json=screen,
        question_json=lambda _: "{}", rag_service=NoSearch())
    conversation, _ = context()
    result = run_turn(graph, IntakeSession(conversation=conversation),
        Message(message_id="u2", role="USER", content="headache detail",
                timestamp="2026-11-08T11:00:00+07:00"))
    assert result.rag is None and result.rag_skip_reason == "not_requested"
