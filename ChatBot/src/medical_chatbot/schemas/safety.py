from typing import Literal

from pydantic import Field
from .base import NonEmpty, Schema


class SafetyCheckResult(Schema):
    decision: Literal["PASS", "FAIL"]
    reason: NonEmpty
    failed_checks: list[NonEmpty] = Field(default_factory=list)
    evidence_ids: list[NonEmpty] = Field(default_factory=list)
    requires_doctor: bool = False
