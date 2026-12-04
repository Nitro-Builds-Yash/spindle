"""Spindle's API.

Run locally:  uvicorn app.main:app --reload --port 8000
Health check: GET /health

Routes live in app/routes/; the call store and shared helpers in app/calls.py.
"""

from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from . import llm  # noqa: E402
from .calls import store, store_kind  # noqa: E402
from .content import OUTCOMES, STAGES  # noqa: E402
from .db import now_iso  # noqa: E402
from .routes import ai, calls, follow_ups  # noqa: E402

# Error tracking is optional: set SENTRY_DSN to turn it on.
if os.getenv("SENTRY_DSN", "").strip():
    import sentry_sdk

    sentry_sdk.init(
        dsn=os.environ["SENTRY_DSN"].strip(),
        traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0") or 0),
        send_default_pii=False,
    )

app = FastAPI(title="Spindle Call API", version="2.1.0")

# CORS: never default to "*". Locally the Vite dev server is allowed; in
# production ALLOWED_ORIGINS must name the deployed frontend.
DEV_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"
_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", DEV_ORIGINS).split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(calls.router)
app.include_router(ai.router)
app.include_router(follow_ups.router)


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "service": "Spindle Call API",
        "status": "online",
        "health_check": "/health",
        "docs": "/docs",
        "stages": 8
    }

@app.get("/health")
def health() -> dict[str, Any]:
    provider, _, model = llm._provider()
    return {
        "status": "ok",
        "service": "spindle",
        "storage": store_kind,
        "llm": f"{provider}:{model or 'default'}" if provider else "rules-fallback",
        "llm_last_error": llm.last_error,
        "auth": bool(os.getenv("SPINDLE_ACCESS_TOKEN", "").strip()),
        "warnings": _health_warnings(),
        "stages": len(STAGES),
        "time": now_iso(),
    }


def _health_warnings() -> list[str]:
    w = []
    if store_kind == "sqlite" and os.getenv("RENDER"):
        w.append("SQLite on Render is wiped on every restart; set SUPABASE_URL and SUPABASE_KEY.")
    if not os.getenv("SPINDLE_ACCESS_TOKEN", "").strip():
        w.append("SPINDLE_ACCESS_TOKEN is not set; the API is open to anyone with the URL.")
    if llm.last_error:
        w.append("Last LLM call failed; cues are coming from the rules fallback.")
    if not store.has_follow_ups:
        w.append("Follow-ups are off: run db/migrations/002_follow_ups.sql in Supabase.")
    return w


@app.get("/api/content")
def content() -> dict[str, Any]:
    return {"stages": STAGES, "outcomes": OUTCOMES}
