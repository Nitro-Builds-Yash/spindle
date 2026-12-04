"""Request bodies for the API."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class NewCall(BaseModel):
    prospect_name: str = Field(..., min_length=1, max_length=120)
    prospect_role: str = Field("", max_length=120)
    company_name: str = Field(..., min_length=1, max_length=160)
    company_kind: str = Field("mid-size private company", max_length=80)
    call_type: str = Field("first call", max_length=40)


class StageLog(BaseModel):
    stage_number: int = Field(..., ge=1, le=8)
    what_happened: str = Field(..., min_length=1, max_length=80)
    prospect_words: str = Field("", max_length=4000)
    ai_suggestion: str = Field("", max_length=300)


class CloseBody(BaseModel):
    outcome: str = Field(..., max_length=60)
    next_step: str = Field("", max_length=300)
    note: str = Field("", max_length=2000)
    # When to call back, ISO 8601 with timezone (e.g. 2026-11-27T15:00:00+05:30).
    follow_up_at: Optional[datetime] = None


class AuditBody(BaseModel):
    outcome: str = Field(..., max_length=60)
    next_step: str = Field("", max_length=300)


class CueBody(BaseModel):
    stage_number: int = Field(1, ge=1, le=8)
    prospect_words: str = Field("", max_length=4000)
    call_id: Optional[str] = None


class SimulateBody(BaseModel):
    stage_number: int = Field(1, ge=1, le=8)
    caller_message: str = Field(..., max_length=2000)
    prospect_name: str = Field("Ramesh Varma", max_length=120)
    company_name: str = Field("Sri Balaji Precision", max_length=160)
    call_id: Optional[str] = None
