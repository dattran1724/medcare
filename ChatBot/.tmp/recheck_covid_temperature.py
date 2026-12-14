"""Replay a synthetic COVID conversation through the real FastAPI endpoints."""
import json
import os
from pathlib import Path
import time

from dotenv import load_dotenv
from fastapi.testclient import TestClient

from medical_chatbot import rag
from medical_chatbot.api import create_app
from medical_chatbot.schemas.facts import FactField


OPENING = (
    "Tôi 30 tuổi, nam, test nhanh COVID-19 dương tính sáng nay. "
    "Từ sáng hôm qua tôi ho khan và hơi rát vùng cổ họng khoảng một ngày, "
    "mức độ chưa thay đổi, nhiệt độ đo 37,8 độ C. "
    "Nói nhiều làm ho tăng nhẹ, uống nước làm dịu họng. Tôi hơi mệt. "
    "Hiện tôi vẫn sinh hoạt được, không khó thở, không đau ngực, không lú lẫn, "
    "vẫn uống được nước và tiểu bình thường. Tôi không có bệnh nền đã biết, "
    "không dùng thuốc thường xuyên, chưa dùng thuốc cho đợt này và chưa biết có dị ứng thuốc. "
    "Tôi muốn biết cách chăm sóc theo hướng dẫn y khoa cập nhật."
)
ANSWERS = {
    "onset": "Ho và rát họng bắt đầu từ sáng hôm qua.",
    "duration": "Ho và rát họng kéo dài khoảng một ngày.",
    "course": "Từ lúc bắt đầu tới giờ mức độ ho và rát họng chưa thay đổi.",
    "location": "Tôi hơi rát ở vùng cổ họng.",
    "associated_symptoms": ("Tôi hơi mệt. Tôi không khó thở, không đau ngực, không tím tái, không lú lẫn, "
                            "không nôn hay tiêu chảy. Tôi vẫn uống được nước và tiểu bình thường."),
    "aggravating_factors": "Nói nhiều làm ho tăng nhẹ.",
    "relieving_factors": "Uống nước làm dịu họng.",
    "character": "Tôi ho khan lác đác, không khạc đờm hoặc máu.",
    "severity": "Cơn ho nhẹ, tôi vẫn đi lại và sinh hoạt bình thường.",
    "frequency": "Tôi ho lác đác vài lần trong ngày.",
    "episode_duration": "Mỗi tràng ho kéo dài vài giây.",
    "conditions": "Tôi không có bệnh nền đã được chẩn đoán và không bị suy giảm miễn dịch đã biết.",
    "current_medications": "Tôi không dùng thuốc thường xuyên và chưa dùng thuốc cho đợt này.",
    "allergies": "Tôi chưa biết mình có dị ứng với thuốc nào.",
    "onset_pattern": "Ho và rát họng bắt đầu từ từ, không đột ngột.",
    "test nhanh covid-19": "Test nhanh COVID-19 dương tính sáng nay.",
}
SIGNS = {
    "khó thở": "Tôi không khó thở.",
    "dyspnea": "Tôi không khó thở.",
    "đau ngực": "Tôi không đau ngực.",
    "lú lẫn": "Tôi không lú lẫn.",
    "tím tái": "Tôi không tím tái.",
    "vaccination": "Tôi không nhớ lịch tiêm gần nhất.",
    "tiêm": "Tôi không nhớ lịch tiêm gần nhất.",
    "spo2": "Tôi chưa đo SpO2 vì không có máy đo.",
    "oxygen": "Tôi chưa đo SpO2 vì không có máy đo.",
}


def answer(asked):
    parts = []
    for item in asked:
        key, field = item["key"].casefold(), item["target"]
        if field == FactField.VITALS and FactField.VITALS.canonical_key(key) == "temperature":
            parts.append("Lần đo gần nhất là 37,8 độ C. Tôi chưa đo lại.")
            continue
        if key in ANSWERS:
            parts.append(ANSWERS[key])
            continue
        match = next((value for label, value in SIGNS.items()
                      if label in key or label in item["reason"].casefold()), None)
        parts.append(match or ANSWERS.get(field.rsplit(".", 1)[-1]) or "Tôi chưa rõ thông tin đó.")
    return " ".join(dict.fromkeys(parts))


load_dotenv(".env", override=False)
os.environ.update(LLM_PROVIDER="gemini", GEMINI_MIN_INTERVAL_MS="15000", GEMINI_TIMEOUT_MS="45000")
output = Path(os.getenv("MEDCARE_SMOKE_REPORT", "docs/api_live_covid_temperature_20261212.json"))
report = {"model": os.getenv("GEMINI_MODEL"), "storage": "SQLite memory",
          "requests": [], "searches": [], "first_vitals": {}, "temperature_questions": [],
          "state": "RUNNING"}


def save():
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def observe(search, source):
    def run(query):
        rows = search(query)
        report["searches"].append({"source": source, "query": query,
                                   "hits": [x["source"] for x in rows]})
        save()
        return rows
    return run


rag.atlas_search = observe(rag.atlas_search, "ATLAS")
rag.tavily_search = observe(rag.tavily_search, "WEB")

with TestClient(create_app(database_path=":memory:")) as client:
    client.post("/auth/register", json={"name": "Synthetic Patient", "email": "covid@example.invalid",
        "password": "SyntheticPatient123!"}).raise_for_status()

    def request(method, path, payload=None):
        started = time.monotonic()
        reply = client.request(method, path, json=payload)
        body = reply.json()
        report["requests"].append({"method": method, "path": path, "input": payload,
                                   "http_status": reply.status_code, "response": body,
                                   "seconds": round(time.monotonic() - started, 2)})
        save()
        out = body.get("output", body)
        print(json.dumps({"path": path, "input": payload, "status": out.get("status"),
                          "next_action": out.get("next_action"), "error": out.get("error"),
                          "ai": out.get("response_text") or out.get("draft_response")},
                         ensure_ascii=False), flush=True)
        return body

    cid = request("POST", "/conversations")["conversation"]["conversation_id"]
    path = f"/conversations/{cid}"
    content, retries = OPENING, 1
    for turn in range(1, 8):
        mid = f"msg_{turn:03}"
        reply = request("POST", path + "/messages", {"message_id": mid, "content": content})
        out = reply["output"]
        if out["status"] == "FAILED" and (out.get("error") or {}).get("retryable") and retries:
            retries -= 1
            reply = request("POST", path + f"/messages/{mid}/retry", {"retry_id": "smoke_retry"})
            out = reply["output"]
        if turn == 1:
            case = next((c for c in reply["session"]["conversation"]["clinical_state"]["cases"]), None)
            report["first_vitals"] = case["clinical_data"]["vitals"] if case else {}
            save()
        if out["next_action"] == "PASS_TO_AGENT_2":
            out = request("POST", path + "/consultation")
            if out["status"] == "FAILED" and (out.get("error") or {}).get("retryable") and retries:
                retries -= 1
                out = request("POST", path + "/consultation")
            report["last_consultation"] = out
            save()
            if out["status"] != "NEED_MORE_INFO":
                break
        elif out["next_action"] != "ASK_MORE":
            break
        session = request("GET", path)
        last = session["conversation"]["messages"][-1]
        asked = last["asked_requirements"]
        report["temperature_questions"].extend(item for item in asked
            if item["target"] == FactField.VITALS
            and FactField.VITALS.canonical_key(item["key"]) == "temperature")
        if not asked:
            break
        content = answer(asked)
    report["state"] = "DONE"
    save()
