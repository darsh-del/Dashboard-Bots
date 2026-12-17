"""Server-side client for the Okghumo Vendor Assistant's read-only summaries API. Browser never sees its URL/key.

Mirrors app/bucky.py's pattern, trimmed to the one key that exists so far: OKGHUMO_DASHBOARD_API_KEY ->
Inbox / Results / Activity. No chat key yet (golden tests stay 501 until the chat API from
OKGHUMO_INTEGRATION.md's Piece 2 is built; see RUNNABLE in app/golden_tests.py).
"""
import logging
import os
import time

import httpx
from fastapi import HTTPException

from app import logs

log = logging.getLogger("okghumo")
_transport = None  # tests inject httpx.MockTransport here


def configured() -> dict:
    return {"url": bool(os.environ.get("OKGHUMO_API_URL")), "dashboard": bool(os.environ.get("OKGHUMO_DASHBOARD_API_KEY"))}


def call(method: str, path: str, params: dict | None = None):
    base = os.environ.get("OKGHUMO_API_URL", "").rstrip("/")
    token = os.environ.get("OKGHUMO_DASHBOARD_API_KEY", "")
    if not base or not token:
        raise HTTPException(503, "Okghumo is not connected (set OKGHUMO_API_URL and OKGHUMO_DASHBOARD_API_KEY)")
    try:
        with httpx.Client(timeout=15, transport=_transport) as c:
            r = c.request(method, base + path, params=params, headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError as e:
        logs.event(log, "okghumo_unreachable", logging.WARNING, path=path, error=type(e).__name__)
        raise HTTPException(502, "Okghumo is unreachable")
    if r.status_code == 401:
        raise HTTPException(502, "Okghumo rejected our key (check OKGHUMO_DASHBOARD_API_KEY)")
    if r.status_code >= 400:
        logs.event(log, "okghumo_error", logging.WARNING, path=path, status=r.status_code)
        raise HTTPException(502, f"Okghumo returned {r.status_code}")
    return r.json() if r.content else None


_cache: dict = {}


def summaries(days: int) -> list[dict]:
    """Session summaries ended in the last `days` days. Cached 60s, same convention as bucky.summaries."""
    hit = _cache.get(days)
    if hit and hit[0] > time.time():
        return hit[1]
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - days * 86400))
    rows = call("GET", "/admin/session-summaries", {"since": since}).get("summaries", [])
    _cache[days] = (time.time() + 60, rows)
    return rows
