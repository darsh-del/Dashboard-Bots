"""Server-side client for the Bucky chatbot (Bucketlistt's WhatsApp bot). Browser never sees a Bucky URL or key.

Three keys, kept apart on purpose (Bucky's own design). Each is optional; missing key -> that feature shows "not connected".
  BUCKY_DASHBOARD_API_KEY  read-only session summaries            -> Inbox / Results / Activity / agent numbers / Ask snapshot
  BUCKY_ADMIN_API_KEY      offers, prompt drafts/versions/rollback -> CAN CHANGE WHAT BUCKY SAYS: writes need admin role + *.manage
  BUCKY_CHAT_API_KEY       Bucky's CRM chat endpoint               -> the "Test" tab (sends real, billable test chats)
All paths are fixed strings + validated ids (no SSRF). Unset URL/key -> 503; Bucky 401 -> 502 "rejected our key".
"""
import logging
import os
import re
import time

import httpx
from fastapi import HTTPException

from app import logs

log = logging.getLogger("bucky")
SLUG = re.compile(r"^[A-Za-z0-9._-]{1,200}$")
_transport = None  # tests inject httpx.MockTransport here


KEYS = ("dashboard", "admin", "chat")


def configured() -> dict:
    return {"url": bool(os.environ.get("BUCKY_API_URL"))} | {k: bool(os.environ.get(f"BUCKY_{k.upper()}_API_KEY")) for k in KEYS}


def slug(v: str) -> str:
    if not SLUG.match(v):
        raise HTTPException(422, "bad id")
    return v


def call(method: str, path: str, key: str | None = "dashboard", params: dict | None = None, body: dict | None = None):
    """key = 'dashboard' | 'admin' | 'chat' | None (public, e.g. /api/health). Upstream 404/409/422/429 pass
    through as-is (409 = same request_id still processing, 429 = Bucky's partner chat key is rate-limited to
    120/min); everything else is normalised to a 502/503 so one error style covers every Bucky call."""
    base = os.environ.get("BUCKY_API_URL", "").rstrip("/")
    token = os.environ.get(f"BUCKY_{key.upper()}_API_KEY", "") if key else "-"
    if not base or not token:
        raise HTTPException(503, f"Bucky is not connected (set BUCKY_API_URL and BUCKY_{(key or '').upper()}_API_KEY)")
    try:
        with httpx.Client(timeout=60 if key == "chat" else 15, transport=_transport) as c:
            r = c.request(method, base + path, params=params, json=body, headers={"Authorization": f"Bearer {token}"} if key else {})
    except httpx.HTTPError as e:
        logs.event(log, "bucky_unreachable", logging.WARNING, path=path, error=type(e).__name__)
        raise HTTPException(502, "Bucky is unreachable")
    if r.status_code in (404, 409, 422, 429):
        raise HTTPException(r.status_code, _detail(r))
    if r.status_code == 401:
        raise HTTPException(502, f"Bucky rejected our {key} key (check BUCKY_{key.upper()}_API_KEY)")
    if r.status_code == 503:
        raise HTTPException(503, "Bucky has this feature switched off (its key is not set on the server)")
    if r.status_code >= 400:
        logs.event(log, "bucky_error", logging.WARNING, path=path, status=r.status_code)
        raise HTTPException(502, f"Bucky returned {r.status_code}")
    return r.json() if r.content else None


def _detail(r) -> str:
    try:
        d = r.json()
        return str(d.get("detail") or d.get("error") or r.status_code)
    except ValueError:
        return str(r.status_code)


_cache: dict = {}


def summaries(days: int) -> list[dict]:
    """Session summaries ended in the last `days` days. Cached 60 s (Bucky loads its whole file per call).
    ponytail: Bucky has no pagination yet (see its API plan); add limit/cursor here when it does."""
    hit = _cache.get(days)
    if hit and hit[0] > time.time():
        return hit[1]
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - days * 86400))
    rows = call("GET", "/api/admin/session-summaries", "dashboard", {"since": since}).get("summaries", [])
    _cache[days] = (time.time() + 60, rows)
    return rows
