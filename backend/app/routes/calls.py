"""Starting, logging, closing and exporting calls."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from .. import llm
from ..calls import (
    ABANDONED_NOTE,
    check_outcome,
    csv_safe,
    call_duration,
    every_call,
    parse_dt,
    require_call,
    shape,
    store,
    sweep_abandoned,
)
from ..content import STAGES_BY_NUMBER, WRONG_PERSON_OUTCOMES
from ..db import now_iso
from ..schemas import AuditBody, CloseBody, NewCall, StageLog
from ..security import ai_protected, protected

router = APIRouter()


@router.post("/api/calls", status_code=201, dependencies=protected)
def start_call(body: NewCall) -> dict[str, Any]:
    call = store.create_call(body.model_dump())
    return {"call": shape(call), "stage_logs": []}
@router.get("/api/calls", dependencies=protected)
def list_calls(limit: int = 100, offset: int = 0) -> dict[str, Any]:
    sweep_abandoned()
    calls = store.list_calls(max(1, min(limit, 500)), max(0, offset))
    for c in calls:
        c.setdefault("stage_logs", [])
    return {"calls": calls}
@router.get("/api/calls/export.csv", dependencies=protected)
def export_calls_csv() -> Response:
    """Enterprise CSV export for CRM synchronization."""
    calls = every_call()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "started_at", "prospect_name", "company_name", "prospect_role",
        "company_kind", "call_type", "status", "highest_stage_reached",
        "highest_stage_name", "duration_seconds", "outcome", "next_step",
        "stage5_need_quote", "ai_summary", "audit_warning", "follow_up_at"
    ])
    for c in calls:
        writer.writerow([csv_safe(v) for v in [
            c.get("id"), c.get("started_at"), c.get("prospect_name"),
            c.get("company_name"), c.get("prospect_role"), c.get("company_kind"),
            c.get("call_type"), c.get("status"), c.get("highest_stage_reached"),
            c.get("highest_stage_name"), c.get("duration_seconds"), c.get("outcome"),
            c.get("next_step"), c.get("stage5_need_quote"), c.get("ai_summary"),
            c.get("audit_warning"), c.get("follow_up_at")
        ]])
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=spindle-calls.csv"}
    )
@router.get("/api/calls/{call_id}", dependencies=protected)
def get_call(call_id: str) -> dict[str, Any]:
    call = require_call(call_id)
    return {"call": call, "stage_logs": store.logs_for(call_id)}
@router.post("/api/calls/{call_id}/stage-log", dependencies=protected)
def save_stage(call_id: str, body: StageLog) -> dict[str, Any]:
    call = require_call(call_id)
    if call["status"] != "in_progress":
        raise HTTPException(409, "call already closed")

    stage = STAGES_BY_NUMBER[body.stage_number]
    log = store.upsert_stage_log(
        call_id,
        {
            "stage_number": body.stage_number,
            "stage_name": stage["name"],
            "what_happened": body.what_happened,
            "prospect_words": body.prospect_words,
            "ai_suggestion": body.ai_suggestion,
        },
    )

    patch: dict[str, Any] = {}
    if body.stage_number > int(call["highest_stage_reached"]):
        patch["highest_stage_reached"] = body.stage_number
        patch["highest_stage_name"] = stage["name"]
    if body.stage_number == 5 and body.prospect_words.strip():
        patch["stage5_need_quote"] = body.prospect_words.strip()
    if patch:
        store.update_call(call_id, patch)

    return {
        "log": log,
        "call": require_call(call_id),
        "stage_logs": store.logs_for(call_id),
    }
@router.post("/api/calls/{call_id}/audit", dependencies=ai_protected)
def audit_before_close(call_id: str, body: AuditBody) -> dict[str, Any]:
    """Run the consistency check without closing. The modal calls this first."""
    call = require_call(call_id)
    check_outcome(body.outcome)
    preview = dict(call)
    preview["next_step"] = body.next_step
    # The call is still open, so its stored duration is 0: use time so far.
    started = parse_dt(call.get("started_at"))
    if started:
        preview["duration_seconds"] = max(0, int((datetime.now(timezone.utc) - started).total_seconds()))
    logs = store.logs_for(call_id)
    result = llm.audit(preview, logs, body.outcome)
    return result
@router.post("/api/calls/{call_id}/close", dependencies=protected)
def close_call(call_id: str, body: CloseBody) -> dict[str, Any]:
    call = require_call(call_id)
    if call["status"] != "in_progress":
        raise HTTPException(409, "call already closed")
    check_outcome(body.outcome)

    duration = call_duration(call)
    logs = store.logs_for(call_id)
    stage5 = call.get("stage5_need_quote") or ""
    if not stage5:
        five = next((l for l in logs if int(l["stage_number"]) == 5), None)
        stage5 = (five or {}).get("prospect_words") or ""

    shaped = dict(call)
    shaped["duration_seconds"] = duration
    shaped["next_step"] = body.next_step
    shaped["stage5_need_quote"] = stage5

    result = llm.audit(shaped, logs, body.outcome)

    status = "completed"
    if int(call["highest_stage_reached"]) <= 1 and (
        body.outcome in WRONG_PERSON_OUTCOMES or body.outcome == "not_logged"
    ):
        status = "dropped"

    patch = {
        "status": status,
        "ended_at": now_iso(),
        "duration_seconds": duration,
        "outcome": body.outcome,
        "next_step": body.next_step or None,
        "stage5_need_quote": stage5 or None,
        "ai_summary": result["summary"],
        "audit_warning": result["warning"],
    }
    if body.note.strip():
        patch["next_step"] = (body.next_step + " | " + body.note.strip())[:300]
    if body.follow_up_at:
        when = body.follow_up_at
        if when.tzinfo is None:
            raise HTTPException(422, "follow_up_at needs a timezone, e.g. +05:30")
        patch["follow_up_at"] = when.isoformat()
        patch["follow_up_done"] = False
    store.update_call(call_id, patch)

    return {
        "call": store.get_call(call_id),
        "stage_logs": logs,
        "audit": result,
    }
@router.get("/api/stats", dependencies=protected)
def stats() -> dict[str, Any]:
    """Aggregates over every call (light columns only), not just the latest page.

    Abandoned calls are counted but kept out of the drop-off chart and the
    connect rate: nobody decided how they ended.
    """
    sweep_abandoned()
    calls = store.all_calls_light()
    counted = [c for c in calls if c.get("audit_warning") != ABANDONED_NOTE]
    closed = [c for c in counted if c["status"] != "in_progress"]
    taps = store.stage1_taps()
    by_stage = {n: 0 for n in range(1, 9)}
    outcomes: dict[str, int] = {}
    for c in closed:
        n = int(c["highest_stage_reached"] or 1)
        by_stage[n] = by_stage.get(n, 0) + 1
        if c.get("outcome"):
            outcomes[c["outcome"]] = outcomes.get(c["outcome"], 0) + 1
    reached = sum(1 for c in counted if taps.get(c["id"]) == "right_person")
    return {
        "calls": len(calls),
        "closed": len(closed),
        "abandoned": len(calls) - len(counted),
        "ended_by_stage": by_stage,
        "outcomes": outcomes,
        "connect_rate": round(reached / len(counted), 2) if counted else 0,
        "audit_warnings": sum(1 for c in closed if c.get("audit_warning")),
    }
