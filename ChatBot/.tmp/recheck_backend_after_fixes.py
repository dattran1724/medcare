import json
import os
import sys
import time
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from fastapi.testclient import TestClient

from medical_chatbot import rag
from medical_chatbot.agents.intake.graph import IntakeSession
from medical_chatbot.api import create_app
from medical_chatbot.storage import LocalStore


load_dotenv(".env", override=False)
os.environ.update(LLM_PROVIDER="gemini", GEMINI_MIN_INTERVAL_MS="20000", GEMINI_TIMEOUT_MS="45000")
root = Path("docs/gemini_live_flow_20261212")
names = sys.argv[1:] or ["headache", "covid_web"]
output = Path(os.getenv("MEDCARE_SMOKE_REPORT", "docs/backend_smoke_after_fixes_20261212.json"))
report = {
    "model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite"),
    "provider_interval_seconds": 20,
    "api": "FastAPI TestClient with actual agents, local in-memory SQLite",
    "retrieval": "Live Atlas and Tavily when requested",
    "cases": {},
}


def save():
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def observe(search, provider, events):
    def run(query):
        event = {"provider": provider, "query": query}
        events.append(event)
        save()
        print(json.dumps(event, ensure_ascii=False), flush=True)
        try:
            hits = search(query)
        except Exception as error:
            event["error_type"] = type(error).__name__
            save()
            raise
        event["hits"] = [
            {key: hit.get(key) for key in ("chunk_id", "source", "pages", "heading_path")}
            for hit in hits[:5]
        ]
        save()
        return hits
    return run


atlas_search, tavily_search = rag.atlas_search, rag.tavily_search
store = LocalStore(":memory:")
with TestClient(create_app(storage=store)) as client:
    for name in names:
        old = json.loads((root / f"{name}.json").read_text(encoding="utf-8"))
        snapshot = old.get("final_session") or next(
            row["response"] for row in reversed(old["requests"])
            if row["method"] == "GET" and isinstance(row["response"], dict)
            and "conversation" in row["response"]
        )
        cid = "conv_backend_smoke_" + uuid4().hex
        session = IntakeSession.model_validate(snapshot)
        session.conversation.conversation_id = cid
        with store.transaction():
            store.put("sessions", cid, session.model_dump(mode="json"))
        events = []
        record = {
            "fixture": name,
            "conversation_id": cid,
            "inputs_from_prior_synthetic_session": [
                m.content for m in session.conversation.messages if m.role == "USER"
            ],
            "searches": events, "state": "RUNNING",
        }
        report["cases"][name] = record
        save()
        rag.atlas_search = observe(atlas_search, "ATLAS", events)
        rag.tavily_search = observe(tavily_search, "WEB", events)
        start = time.monotonic()
        response = client.post(f"/conversations/{cid}/consultation")
        result = response.json()
        record.update(state="DONE", elapsed_seconds=round(time.monotonic() - start, 2),
                      http_status=response.status_code, response=result)
        save()
        detail = {
            "case": name, "http": response.status_code, "status": result.get("status"),
            "error": result.get("error"), "safety": (result.get("safety_check") or {}).get("decision"),
            "requirements": [r["key"] for r in result.get("requirements", [])],
            "sources": [c["source"] for c in result.get("rag_sources", [])],
        }
        print(json.dumps(detail, ensure_ascii=False), flush=True)
