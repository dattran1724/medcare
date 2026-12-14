"""Opt-in HTTP test: real Agent 1 -> Agent 2 -> Agent 3, synthetic Vietnamese patient.

Start uvicorn first. This script never replaces providers or edits clinical state.
The JSON report contains every HTTP input/output and final persisted history.
"""
import argparse
import json
import os
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

sys.stdout.reconfigure(encoding="utf-8")

ANSWERS = {
    "age": "Tôi 30 tuổi.",
    "sex": "Tôi là nam.",
    "onset": "Cơn đau hiện tại bắt đầu từ sáng hôm qua.",
    "duration": "Cơn đau hiện tại kéo dài khoảng một ngày.",
    "course": "Từ lúc bắt đầu đến nay mức độ đau nhìn chung không thay đổi.",
    "location": "Đau ở cả hai bên vùng trán, không lan ra nơi khác.",
    "character": "Đau âm ỉ kiểu siết nhẹ hai bên trán, không giật theo nhịp mạch.",
    "severity": "Đau nhẹ, khoảng 3 trên 10, tôi vẫn sinh hoạt bình thường.",
    "frequency": "Khoảng một đến hai đợt mỗi tháng trong một năm qua.",
    "episode_duration": "Những lần trước mỗi đợt kéo dài khoảng 4 đến 6 giờ; đợt hiện tại khoảng một ngày.",
    "associated_symptoms": (
        "Ngoài đau đầu tôi không có triệu chứng nào khác kèm theo. "
        "Tôi không sốt, không cứng cổ, không yếu liệt hoặc tê, không nói khó, không lú lẫn hay co giật. "
        "Không nhìn mờ, nhìn đôi, buồn nôn, nôn, sợ ánh sáng hoặc tiếng động. Không nghẹt mũi hay chảy mũi."
    ),
    "aggravating_factors": (
        "Thường xuất hiện sau khi làm việc căng thẳng và ngủ ít. "
        "Không tăng đau khi đi lại, ho, gắng sức, cúi người hoặc đổi tư thế."
    ),
    "relieving_factors": "Nghỉ ngơi và ngủ giúp giảm đau phần nào; tôi chưa dùng thuốc giảm đau.",
    "onset_pattern": "Đau tăng từ từ trong khoảng 20 phút, không đột ngột dữ dội, không phải cơn đau nặng nhất từng có.",
    "previous_similar_episodes": "Tôi từng đau giống như vậy một đến hai lần mỗi tháng trong một năm qua.",
    "conditions": "Tôi không có bệnh nền đã được chẩn đoán, không mắc bệnh gan thận hay loét dạ dày.",
    "current_medications": "Tôi không dùng thuốc thường xuyên và chưa uống thuốc giảm đau cho cơn này.",
    "allergies": "Tôi chưa từng có dị ứng thuốc hay thức ăn nào đã biết.",
    "surgical_history": "Tôi chưa từng phẫu thuật.",
    "family_history": "Tôi không biết trong gia đình có ai mắc bệnh đau đầu hay bệnh thần kinh hay không.",
}


def response_to(scopes):
    """Answer from one fixed synthetic profile; unknown details stay unknown."""
    pieces = []
    for scope in scopes:
        key = scope.get("key", "").rsplit(".", 1)[-1]
        target = scope.get("target", "").rsplit(".", 1)[-1]
        reason = scope.get("reason", "").casefold()
        answer = ANSWERS.get(key)
        if answer is None and target != "other":
            answer = ANSWERS.get(target)
        if answer is None:
            if "căng thẳng" in reason or "thiếu ngủ" in reason:
                answer = ("Căng thẳng và thiếu ngủ có làm cơn đau tăng nhẹ. Các hoạt động "
                          "như đi lại, ho, gắng sức, cúi người hay đổi tư thế thì không làm tăng đau.")
            elif any(term in reason for term in ("đột ngột", "khởi phát", "sudden")):
                answer = ANSWERS["onset_pattern"]
            elif any(term in reason for term in ("trước đây", "tiền sử đau", "từng đau", "lần đầu")):
                answer = ANSWERS["previous_similar_episodes"]
            elif any(term in reason for term in ("sốt", "cứng", "thị giác", "thần kinh", "dấu hiệu cảnh báo")):
                answer = ANSWERS["associated_symptoms"]
            elif any(term in reason for term in ("chấn thương", "va đập")):
                answer = "Tôi không bị chấn thương hoặc va đập đầu gần đây."
            else:
                answer = "Tôi không biết thông tin này."
        if answer not in pieces:
            pieces.append(answer)
    return " ".join(pieces) or "Tôi không biết thông tin này."


def run(base_url, output, *, delay=5, max_turns=18, conversation_id=None, inspect_only=False,
        next_message=None, start_consultation=False):
    report = (json.loads(output.read_text(encoding="utf-8"))
              if conversation_id and output.exists() else
              {"patient_profile": ANSWERS, "requests": [], "completed": False})
    if not inspect_only:
        report["completed"] = False
        report.pop("final_agent2", None)
    next_post_at = 0.0
    opener = build_opener(HTTPCookieProcessor())

    def request(method, path, body=None, *, record=True):
        nonlocal next_post_at
        wait = next_post_at - time.monotonic() if method == "POST" else 0
        if wait > 0:
            time.sleep(wait)
        started_at = datetime.now(timezone.utc).isoformat()
        started = time.monotonic()
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = Request(base_url.rstrip("/") + path, data=raw, method=method,
                      headers={"Content-Type": "application/json"})
        try:
            with opener.open(req, timeout=900) as response:
                status, data = response.status, json.load(response)
        except HTTPError as error:
            status = error.code
            text = error.read().decode("utf-8", errors="replace")
            try:
                data = json.loads(text)
            except ValueError:
                data = {"detail": text}
        if method == "POST":
            result = data.get("output", data)
            error = result.get("error") or {}
            limited = status == 429 or "429" in error.get("message", "")
            next_post_at = time.monotonic() + max(delay, 90 if limited else 0)
        if not record:
            return status, data
        entry = {"method": method, "path": path, "input": body, "http_status": status,
                 "started_at": started_at, "elapsed_seconds": round(time.monotonic() - started, 2),
                 "response": data}
        report["requests"].append(entry)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        if method == "POST":
            result = data.get("output", data)
            print(json.dumps({"request": body, "endpoint": path, "http_status": status,
                "status": result.get("status"), "next_action": result.get("next_action"),
                "ai": result.get("response_text") or result.get("draft_response"),
                "notice": data.get("user_notice") or result.get("summary"),
                "requirements": result.get("requirements"), "safety_check": result.get("safety_check"),
                "sources": result.get("rag_sources"), "error": result.get("error")},
                ensure_ascii=False), flush=True)
        return status, data

    code, health = request("GET", "/health")
    report["health"] = health
    if code != 200:
        return report
    email = os.getenv("MEDCARE_TEST_PATIENT_EMAIL")
    password = os.getenv("MEDCARE_TEST_PATIENT_PASSWORD")
    if bool(email) != bool(password) or (conversation_id and not email):
        raise RuntimeError("Set MEDCARE_TEST_PATIENT_EMAIL and MEDCARE_TEST_PATIENT_PASSWORD to reuse a conversation.")
    if email:
        auth = {"email": email, "password": password}
        code, _ = request("POST", "/auth/login", auth, record=False)
    else:
        auth = {"name": "Synthetic API Patient", "email": f"live_{uuid4().hex}@example.invalid",
                "password": secrets.token_urlsafe(24)}
        code, _ = request("POST", "/auth/register", auth, record=False)
    if code not in {200, 201}:
        raise RuntimeError(f"Could not authenticate the test patient (HTTP {code}).")
    if conversation_id:
        code, session = request("GET", f"/conversations/{conversation_id}")
        if code != 200:
            return report
        cid = conversation_id
        last_ai = next(m for m in reversed(session["conversation"]["messages"]) if m["role"] == "AI")
        content = response_to(last_ai.get("asked_requirements") or [{"reason": last_ai["content"]}])
        start_turn = sum(m["role"] == "USER" for m in session["conversation"]["messages"]) + (0 if start_consultation else 1)
        report.pop("stop_reason", None)
    else:
        code, session = request("POST", "/conversations")
        if code != 201:
            return report
        cid = session["conversation"]["conversation_id"]
        content, start_turn = "Tôi 30 tuổi, bị đau đầu.", 1
    report["conversation_id"] = cid
    path = f"/conversations/{cid}"
    if next_message:
        content = next_message
    if inspect_only:
        max_turns = 0
        report["stop_reason"] = "Stopped after repeated unresolved clarification; see persisted conflicts."
    for turn in range(start_turn, max_turns + 1):
        if start_consultation:
            action = "PASS_TO_AGENT_2"
            start_consultation = False
        else:
            mid = f"msg_{turn:03d}"
            code, reply = request("POST", path + "/messages", {"message_id": mid, "content": content})
            if code != 200:
                break
            for attempt in range(2):
                if reply.get("output", {}).get("status") != "FAILED":
                    break
                if not reply.get("output", {}).get("error", {}).get("retryable"):
                    break
                code, retried = request("POST", path + f"/messages/{mid}/retry",
                                        {"retry_id": f"retry_{turn}_{attempt}"})
                if code != 200:
                    break
                reply = retried
            result = reply.get("output", {})
            if code != 200 or result.get("status") == "FAILED":
                break
            action = result.get("next_action")
        if action == "PASS_TO_AGENT_2":
            for attempt in range(3):
                code, conclusion = request("POST", path + "/consultation")
                if code != 200 or conclusion.get("status") != "FAILED":
                    break
                if not conclusion.get("error", {}).get("retryable"):
                    break
            report["final_agent2"] = conclusion
            if conclusion.get("status") == "READY_FOR_REVIEW":
                report["completed"] = conclusion.get("safety_check", {}).get("decision") == "PASS"
                break
            if code != 200 or conclusion.get("status") != "NEED_MORE_INFO":
                break
        elif action != "ASK_MORE":
            break
        code, current = request("GET", path)
        if code != 200:
            break
        last_ai = next((m for m in reversed(current["conversation"]["messages"])
                        if m["role"] == "AI"), {})
        scopes = last_ai.get("asked_requirements") or [{"reason": last_ai.get("content", "")}]
        if not last_ai.get("content"):
            report["stop_reason"] = "No delivered AI question available"
            break
        content = response_to(scopes)
    _, report["final_session"] = request("GET", path)
    _, report["saved_history"] = request("GET", path + "/messages?limit=200")
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"completed": report["completed"], "conversation_id": cid,
                      "report": str(output.resolve())}, ensure_ascii=False), flush=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8767")
    parser.add_argument("--output", type=Path, default=Path("docs/agent2_api_live_result.json"))
    parser.add_argument("--delay", type=float, default=5)
    parser.add_argument("--conversation-id", help="Continue an existing synthetic test conversation")
    parser.add_argument("--inspect-only", action="store_true", help="Read history without sending another message")
    parser.add_argument("--no-aggravating-factor", action="store_true", help="Use a second synthetic profile with no aggravating factor")
    parser.add_argument("--next-message", help="Explicit answer when resuming the test conversation")
    parser.add_argument("--start-consultation", action="store_true", help="Resume Agent 2 before sending another user message")
    args = parser.parse_args()
    if args.inspect_only and not args.conversation_id:
        parser.error("--inspect-only requires --conversation-id")
    if args.start_consultation and (not args.conversation_id or args.inspect_only):
        parser.error("--start-consultation requires --conversation-id and cannot inspect only")
    if args.no_aggravating_factor:
        ANSWERS["aggravating_factors"] = "Không có yếu tố nào làm đau tăng rõ rệt. Đi lại, ho, gắng sức, cúi người hoặc đổi tư thế đều không làm đau tăng."
    result = run(args.base_url, args.output, delay=args.delay, max_turns=args.max_turns,
                 conversation_id=args.conversation_id, inspect_only=args.inspect_only,
                 next_message=args.next_message, start_consultation=args.start_consultation)
    raise SystemExit(0 if result["completed"] else 1)
