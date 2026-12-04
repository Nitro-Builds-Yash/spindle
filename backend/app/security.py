"""Access token and the AI rate limit."""

from __future__ import annotations

import hmac
import os
import time
from collections import defaultdict, deque

from fastapi import Depends, Header, HTTPException, Request


def require_token(authorization: str = Header("")) -> None:
    """Shared access token. Off when SPINDLE_ACCESS_TOKEN is unset (local dev).

    The token is typed in by the caller and kept in the browser, never built into
    the frontend bundle, so a public Vercel URL does not leak it.
    """
    expected = os.getenv("SPINDLE_ACCESS_TOKEN", "").strip()
    if not expected:
        return
    given = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="access token required")


protected = [Depends(require_token)]

# AI routes cost money per request: cap each client at AI_RATE_PER_MINUTE.
_ai_hits: dict[str, deque] = defaultdict(deque)


def ai_rate_limit(request: Request) -> None:
    limit = int(os.getenv("AI_RATE_PER_MINUTE", "30") or 30)
    who = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
        request.client.host if request.client else "unknown"
    )
    now = time.monotonic()
    hits = _ai_hits[who]
    while hits and now - hits[0] > 60:
        hits.popleft()
    if len(hits) >= limit:
        raise HTTPException(429, "Too many AI requests. Wait a minute and try again.")
    hits.append(now)


ai_protected = [Depends(require_token), Depends(ai_rate_limit)]

