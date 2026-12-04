"""The call store plus the small helpers every route shares."""

from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException

from .content import OUTCOMES
from .db import build_store

store, store_kind = build_store()

# A call left open this long with no taps is closed automatically as abandoned.
ABANDON_MINUTES = int(os.getenv("ABANDON_AFTER_MINUTES", "30") or 30)
ABANDONED_NOTE = "Abandoned: left open with no activity, closed automatically."


def csv_safe(value: Any) -> Any:
    """Stop spreadsheet apps executing cell text as a formula (CSV injection)."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def parse_dt(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


_last_sweep = 0.0


def sweep_abandoned(force: bool = False) -> int:
    """Close calls left open with no activity for ABANDON_MINUTES.

    Stored as status "dropped" + outcome "not_logged" (both allowed by the live
    schema) with ABANDONED_NOTE in audit_warning, so stats can tell them apart.
    Runs at most once a minute.
    """
    global _last_sweep
    if not force and time.monotonic() - _last_sweep < 60:
        return 0
    _last_sweep = time.monotonic()
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=ABANDON_MINUTES)
    closed = 0
    for c in store.open_calls():
        last = parse_dt(c.get("last_activity")) or parse_dt(c.get("started_at"))
        if not last or last > cutoff:
            continue
        started = parse_dt(c.get("started_at")) or last
        store.update_call(c["id"], {
            "status": "dropped",
            "outcome": "not_logged",
            "ended_at": last.isoformat(timespec="seconds"),
            "duration_seconds": max(0, int((last - started).total_seconds())),
            "audit_warning": ABANDONED_NOTE,
            "ai_summary": ABANDONED_NOTE,
        })
        closed += 1
    return closed


def every_call() -> list[dict[str, Any]]:
    out, offset = [], 0
    while True:
        page = store.list_calls(500, offset)
        out += page
        if len(page) < 500:
            return out
        offset += 500


def require_call(call_id: str) -> dict[str, Any]:
    call = store.get_call(call_id)
    if not call:
        raise HTTPException(404, "call not found")
    return call


def check_outcome(outcome: str) -> None:
    if not any(o["key"] == outcome for o in OUTCOMES):
        raise HTTPException(400, "unknown outcome")


def call_duration(call: dict[str, Any]) -> int:
    try:
        started = datetime.fromisoformat(str(call["started_at"]).replace("Z", "+00:00"))
    except Exception:
        return 0
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    return max(0, int((datetime.now(timezone.utc) - started).total_seconds()))


def shape(call: dict[str, Any]) -> dict[str, Any]:
    """Created rows come back with NULLs on some Supabase defaults."""
    out = dict(call)
    if "follow_up_done" in out:
        out["follow_up_done"] = bool(out["follow_up_done"])
    for k in ("status", "highest_stage_reached", "highest_stage_name", "duration_seconds"):
        if out.get(k) is None:
            out[k] = {"status": "in_progress", "highest_stage_reached": 1,
                      "highest_stage_name": "Opening", "duration_seconds": 0}[k]
    return out
