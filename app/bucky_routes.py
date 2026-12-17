"""Dashboard routes that talk to Bucky: agent detail, offers, feedback drafts, prompt versions, test chat.
Each route declares ONE permission (app/perms.py). Writes are admin-only and audited with the logged-in user's name
(`by` is set here, never taken from the browser). NEVER add a free-text "edit prompt / knowledge base" route:
Bucky's design is that prompts change only by approving a draft (or rolling back a version)."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app import bucky, data
from app.users import require, require_super

router = APIRouter(prefix="/api")


def _by(u: dict) -> str:
    return (u["name"] or u["username"])[:100]


def _safe(fn, default=None):
    try:
        return fn()
    except HTTPException:
        return default


# ---------------- agent detail ----------------
@router.get("/agents/{aid}")
def agent_detail(aid: str, _=Depends(require("agents.view"))):
    a = next((x for x in data.AGENTS if x["id"] == aid), None)
    if not a:
        raise HTTPException(404, "no such agent")
    live = {"connected": False, "health": None, "channels": None, "setup": []}
    if aid == "bucky":
        k = bucky.configured()
        health = _safe(lambda: bucky.call("GET", "/api/health", None))
        rows = _safe(lambda: bucky.summaries(30))
        ch = None if rows is None else {"WhatsApp": sum(str(r.get("session_id", "")).startswith("wa-") for r in rows),
                                        "Web": sum(not str(r.get("session_id", "")).startswith("wa-") for r in rows)}
        live = {"connected": bool(health), "health": health, "channels": ch, "keys": k, "setup": [
            {"label": "Bucky is reachable", "done": bool(health), "hint": "Set BUCKY_API_URL"},
            {"label": "Chat analytics connected", "done": rows is not None, "hint": "Set BUCKY_DASHBOARD_API_KEY (same value as DASHBOARD_API_KEY on Bucky's server)"},
            {"label": "Has chats to analyse", "done": bool(rows), "hint": "Bucky writes a summary once a chat has been idle for a while"},
            {"label": "Offers and prompt tools connected", "done": k["admin"], "hint": "Set BUCKY_ADMIN_API_KEY (can change what Bucky says; admin role only)"},
            {"label": "Test chat enabled", "done": k["chat"], "hint": "Set BUCKY_CHAT_API_KEY (Bucky's CRM chat key)"}]}
    elif aid == "okghumo":
        live["setup"] = [{"label": "Conversation log connected", "done": False, "hint": "Not wired into this console yet"}]
    else:
        live["setup"] = [{"label": "Telephony and speech provider chosen", "done": False, "hint": "Decide the provider first"},
                         {"label": "Call flows written", "done": False, "hint": "Not started"}]
    return a | {"live": live}


@router.get("/agents/{aid}/versions")
def agent_versions(aid: str, _=Depends(require_super)):
    if aid != "bucky":
        return []
    return bucky.call("GET", "/api/admin/prompts", "admin").get("prompts", [])


class TestIn(BaseModel):
    thread: str = Field(pattern=r"^[a-f0-9]{8,32}$")  # random id from the page; becomes part of a "partner-dashboard-test-" session id
    messages: list[dict] = Field(min_length=1, max_length=40)  # Bucky's /api/v2/chat allows up to 40


@router.post("/agents/bucky/test")
def bucky_test(body: TestIn, u=Depends(require("agents.test"))):
    """Send a TEST chat to Bucky's partner /api/v2/chat. Session ids are prefixed partner-dashboard-test- (Bucky
    requires "partner-"; the extra "dashboard-test-" tells our own test chats apart from real customers)."""
    msgs = []
    for m in body.messages:
        if set(m) != {"role", "content"} or m["role"] not in ("user", "assistant") or not isinstance(m["content"], str) or not 0 < len(m["content"]) <= 8000:
            raise HTTPException(422, "bad message")
        msgs.append(m)
    if msgs[-1]["role"] != "user":
        raise HTTPException(422, "last message must be from the user")
    r = bucky.call("POST", "/api/v2/chat", "chat", body={"session_id": f"partner-dashboard-test-{body.thread}", "request_id": uuid.uuid4().hex,
                                                         "channel": "whatsapp", "messages": msgs})
    return {k: r.get(k) for k in ("reply", "handoff", "handoff_reason", "error", "session_capped")}


# ---------------- offers (Bucky's OFFERS_API.md) ----------------
class OfferIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=4000)
    price_text: str = Field(default="", max_length=200)
    destination: str = Field(default="", max_length=200)
    tags: list[str] = Field(default_factory=list, max_length=20)
    starts_at: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    ends_at: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    terms: str = Field(default="", max_length=2000)
    booking_info: str = Field(default="", max_length=2000)


class ActiveIn(BaseModel):
    active: bool


@router.get("/offers")
def offers(status: str | None = Query(None, pattern="^(running|starts_later|ended|switched_off)$"), _=Depends(require("offers.view"))):
    return bucky.call("GET", "/api/admin/offers", "admin", {"status": status} if status else None).get("offers", [])


@router.post("/offers")
def add_offer(body: OfferIn, u=Depends(require("offers.manage"))):
    return bucky.call("POST", "/api/admin/offers", "admin", body=body.model_dump() | {"by": _by(u)})


@router.put("/offers/{oid}")
def edit_offer(oid: str, body: OfferIn, u=Depends(require("offers.manage"))):
    return bucky.call("PUT", f"/api/admin/offers/{bucky.slug(oid)}", "admin", body=body.model_dump() | {"by": _by(u)})


@router.post("/offers/{oid}/active")
def offer_active(oid: str, body: ActiveIn, u=Depends(require("offers.manage"))):
    return bucky.call("POST", f"/api/admin/offers/{bucky.slug(oid)}/active", "admin", body={"active": body.active, "by": _by(u)})


@router.get("/offers/{oid}/history")
def offer_history(oid: str, _=Depends(require("offers.view"))):
    return bucky.call("GET", f"/api/admin/offers/{bucky.slug(oid)}/history", "admin").get("history", [])


@router.post("/offers/{oid}/rollback/{hid}")
def offer_rollback(oid: str, hid: int, u=Depends(require("offers.manage"))):
    return bucky.call("POST", f"/api/admin/offers/{bucky.slug(oid)}/rollback/{hid}", "admin", body={"by": _by(u)})


# ---------------- feedback drafts + prompt versions (Bucky's FEEDBACK_API.md / admin_prompts.py) ----------------
@router.get("/bucky-feedback/stats")
def fb_stats(_=Depends(require("feedback.view"))):
    return bucky.call("GET", "/api/admin/feedback/stats", "admin")


@router.get("/bucky-feedback/drafts")
def fb_drafts(status: str = Query("pending", pattern="^(pending|approved|rejected|stale)$"), _=Depends(require("feedback.view"))):
    return bucky.call("GET", "/api/admin/prompts/drafts", "admin", {"status": status}).get("drafts", [])


@router.post("/bucky-feedback/drafts/{did}/{action}")
def fb_decide(did: int, action: str, u=Depends(require("feedback.manage"))):
    if action not in ("approve", "reject"):
        raise HTTPException(404, "no such action")
    return bucky.call("POST", f"/api/admin/prompts/drafts/{did}/{action}", "admin", body={"by": _by(u)})


@router.get("/bucky-feedback/prompts")
def fb_prompts(_=Depends(require("feedback.view"))):
    return bucky.call("GET", "/api/admin/prompts", "admin").get("prompts", [])


@router.post("/bucky-feedback/prompts/{name}/rollback/{hid}")
def fb_rollback(name: str, hid: int, u=Depends(require("feedback.manage"))):
    return bucky.call("POST", f"/api/admin/prompts/{bucky.slug(name)}/rollback/{hid}", "admin", body={"by": _by(u)})
