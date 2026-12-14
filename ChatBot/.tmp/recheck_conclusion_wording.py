import json
import os
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from fastapi.testclient import TestClient

from medical_chatbot.api import create_app
from medical_chatbot.graph.state import IntakeSession
from medical_chatbot.storage import LocalStore


load_dotenv(".env", override=False)
os.environ.update(LLM_PROVIDER="gemini", GEMINI_MIN_INTERVAL_MS="15000", GEMINI_TIMEOUT_MS="45000")
prior = Path("docs/backend_agent_acceptance_20261212.json")
record = json.loads(prior.read_text(encoding="utf-8"))
snapshot = next(row["response"]["session"] for row in reversed(record["requests"])
                if row["method"] == "POST" and row["path"].endswith("/messages"))
session = IntakeSession.model_validate(snapshot)
cid = "conv_backend_release_" + uuid4().hex

store = LocalStore(":memory:")
with TestClient(create_app(storage=store)) as client:
    account = client.post("/auth/register", json={"name": "Synthetic Patient",
        "email": "replay@example.invalid", "password": "SyntheticPatient123!"})
    account.raise_for_status()
    patient_id = account.json()["user"]["id"]
    session.conversation.conversation_id = cid
    session.conversation.patient_id = patient_id
    with store.transaction():
        store.put("sessions", cid, session.model_dump(mode="json"))
        store.put("conversation_owners", (cid,), patient_id)
    response = client.post(f"/conversations/{cid}/consultation")
    response.raise_for_status()
    result = response.json()
    report = {"fixture": prior.name, "scope": "Real authenticated Agent 2/3 replay of the completed live intake.",
              "http_status": response.status_code, "response": result}
    Path("docs/backend_agent_wording_recheck_20261212.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": result["status"], "diagnosis_status": result.get("diagnosis_status"),
        "safety": (result.get("safety_check") or {}).get("decision"), "error": result.get("error")},
        ensure_ascii=False), flush=True)
