"""Mid-call help: the next line to say, and the practice phone."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from .. import llm
from ..calls import store
from ..schemas import CueBody, SimulateBody
from ..security import ai_protected

router = APIRouter()


@router.post("/api/ai/cue", dependencies=ai_protected)
def ai_cue(body: CueBody) -> dict[str, Any]:
    context = ""
    if body.call_id:
        logs = store.logs_for(body.call_id)
        context = "; ".join(
            f'stage {l["stage_number"]}: {l["what_happened"]}' for l in logs[-4:]
        )
    return llm.cue(body.stage_number, body.prospect_words, context)
@router.post("/api/ai/simulate", dependencies=ai_protected)
def simulate_reply(body: SimulateBody) -> dict[str, Any]:
    return llm.simulate_prospect_reply(
        stage_number=body.stage_number,
        caller_message=body.caller_message,
        prospect_name=body.prospect_name,
        company_name=body.company_name,
    )
