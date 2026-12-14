"""Run the existing project models on preprocessed research inputs supplied by an administrator."""
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field, FiniteFloat

from medcare_backend.auth import require_role
from medical_chatbot.schemas.base import Schema

Disease = Literal["t2d", "cvd"]
Tier = Literal["single", "longitudinal"]


class ModelInput(Schema):
    features: dict[str, FiniteFloat] = Field(min_length=1, max_length=150)


def _run_model(disease, tier, features=None):
    ml = Path(__file__).resolve().parents[3] / "ML"
    environment = ml / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python = os.getenv("MEDCARE_ML_PYTHON") or str(environment if environment.is_file() else sys.executable)
    directory = Path(os.getenv("MEDCARE_ML_MODEL_DIR") or ml / "models").resolve()
    suffix = "_ft" if tier == "longitudinal" else ""
    artifact = directory / f"{disease}{suffix}_xgboost.pkl"
    if not artifact.is_file():
        raise HTTPException(503, "Chưa có tệp mô hình nghiên cứu được cấu hình.")
    try:
        result = subprocess.run([python, str(Path(__file__).with_name("research_worker.py")), str(artifact)],
                                input=json.dumps(features, allow_nan=False), encoding="utf-8",
                                capture_output=True, timeout=20, check=True)
        value = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise HTTPException(503, "Không chạy được môi trường mô hình nghiên cứu.") from None
    if "missing" in value:
        details = "; ".join(f"{name}: {', '.join(value[key])}"
                            for key, name in (("missing", "Thiếu trường"), ("extra", "Thừa trường")) if value[key])
        raise HTTPException(422, details)
    return value


def build_research_router(store):
    router = APIRouter(prefix="/research/models", tags=["Research"])

    def authorize(request, response):
        response.headers["Cache-Control"] = "no-store"
        with store.transaction():
            require_role(store, request, "ADMIN")

    @router.get("/{disease}/{tier}")
    def schema(disease: Disease, tier: Tier, request: Request, response: Response):
        authorize(request, response)
        return _run_model(disease, tier)

    @router.post("/{disease}/{tier}")
    def predict(disease: Disease, tier: Tier, body: ModelInput, request: Request, response: Response):
        authorize(request, response)
        return _run_model(disease, tier, body.features)

    return router
