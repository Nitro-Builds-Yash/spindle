"""Callbacks promised at the end of a call."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from ..calls import parse_dt, require_call, shape, store
from ..security import protected

router = APIRouter()


@router.get("/api/follow-ups", dependencies=protected)
def follow_ups() -> dict[str, Any]:
    """Open callbacks, soonest first, flagged overdue / today / later (IST)."""
    ist = timezone(timedelta(hours=5, minutes=30))
    today = datetime.now(ist).date()
    now = datetime.now(timezone.utc)
    out = []
    for c in store.follow_ups():
        when = parse_dt(c["follow_up_at"])
        if not when:
            continue
        due = "overdue" if when < now else "today" if when.astimezone(ist).date() == today else "later"
        out.append({**shape(c), "due": due})
    return {"follow_ups": out, "enabled": store.has_follow_ups}
@router.post("/api/calls/{call_id}/follow-up/done", dependencies=protected)
def follow_up_done(call_id: str) -> dict[str, Any]:
    require_call(call_id)
    return {"call": shape(store.update_call(call_id, {"follow_up_done": True}))}
@router.get("/api/calls/{call_id}/follow-up.ics", dependencies=protected)
def follow_up_ics(call_id: str) -> Response:
    """Calendar file for the callback, so it lands in Google / Outlook / iOS."""
    call = require_call(call_id)
    when = parse_dt(call.get("follow_up_at"))
    if not when:
        raise HTTPException(404, "this call has no follow-up time")

    def esc(t: str) -> str:
        return (t or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    stamp = lambda d: d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    who = ", ".join(x for x in [call.get("prospect_name"), call.get("company_name")] if x)
    body = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Spindle//Call follow-up//EN",
        "BEGIN:VEVENT",
        f"UID:{call_id}@spindle",
        f"DTSTAMP:{stamp(datetime.now(timezone.utc))}",
        f"DTSTART:{stamp(when)}",
        f"DTEND:{stamp(when + timedelta(minutes=15))}",
        f"SUMMARY:{esc('Call back ' + who)}",
        f"DESCRIPTION:{esc(call.get('next_step') or call.get('ai_summary') or '')}",
        "BEGIN:VALARM", "TRIGGER:-PT10M", "ACTION:DISPLAY", "DESCRIPTION:Call back", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", "",
    ])
    return Response(
        content=body,
        media_type="text/calendar",
        headers={"Content-Disposition": f"attachment; filename=spindle-follow-up-{call_id[:8]}.ics"},
    )
