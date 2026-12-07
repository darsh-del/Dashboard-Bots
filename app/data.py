"""Dashboard data. Real sources only; anything without one is empty/None (never made up).

- Bucky (Bucketlistt WhatsApp bot): Inbox / Results / Activity / agent counts come from its session summaries (app/bucky.py).
- Okghumo assistant, voice agent, knowledge, campaigns, templates: no source wired yet -> empty.
Not tracked anywhere yet (shown as "—"): cost, time to first reply, chat ratings.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from app import bucky

READ, BLOCKED = "read-only", "never loaded"
AGENTS = [
    {"id": "bucky", "name": "Bucky", "company": "Bucketlistt", "kind": "chat", "status": "live",
     "channels": ["WhatsApp", "Web"], "owner": "Owner", "next": "Connect more of its analytics",
     "description": "Bucketlistt's WhatsApp concierge for adventure experiences. Answers questions, quotes prices and live offers, captures leads and hands over to a person.",
     "profile": {"job": "Customer-facing adventure concierge: helps people choose and book bungee, rafting, paragliding, camping and more, mostly in Rishikesh.",
                 "style": ["Sounds human: contractions, short answers, varied openings, mirrors the customer's energy",
                           "Replies in English, Hindi or Gujarati (roman letters)", "At most one emoji; never in a complaint or safety moment",
                           "Gentle upselling: max 1 per reply, 2 per chat, never during a complaint or cancellation",
                           "Greets first, shows every option with prices, then asks group size and date"],
                 "limits": ["Cannot log customers in, use carts or take payment (those tools are never loaded)", "Refuses anything outside Bucketlistt adventures",
                            "Hands over to a person for complaints, payment issues, group bookings, discounts or when asked"]},
     "knows": [{"name": "Knowledge base", "what": "Persona, tone, upsell rules, contact details, policies and price overview. Lives in Bucky's database; changes only via approved feedback drafts."},
               {"name": "Live catalog", "what": "Real destinations, providers, prices, open time slots and add-ons from Bucketlistt's production catalog (MCP)."},
               {"name": "Website search", "what": "Semantic search over scraped bucketlistt.com pages (Weaviate). Re-scraping is manual, not scheduled."}],
     "tools": [{"name": "get_destinations", "what": "List active cities", "tag": READ}, {"name": "get_experiences", "what": "List providers in a destination", "tag": READ},
               {"name": "get_experience", "what": "Look up one provider", "tag": READ}, {"name": "get_activities", "what": "List activities for a provider/destination", "tag": READ},
               {"name": "get_activity", "what": "One activity's details", "tag": READ},
               {"name": "search_activities_by_destination_and_tag", "what": "Find activities by keyword in a city", "tag": READ},
               {"name": "get_activity_slots", "what": "Real open time slots for a date", "tag": READ}, {"name": "get_activity_addons", "what": "Paid extras (video, photo, drone)", "tag": READ},
               {"name": "request_human_handoff", "what": "Pass the chat to a person, with a reason", "tag": "action"},
               {"name": "escalate_and_capture_lead", "what": "Web chat only: save a lead and ticket", "tag": "action"},
               {"name": "send_otp / verify_otp / carts / create_payment_link / create_booking_order …", "what": "Login, cart and payment tools (9 in total)", "tag": BLOCKED}],
     "voice": "Bucky has no voice or phone integration. The in-house Voice Concierge is the planned way to take calls."},
    {"id": "okghumo", "name": "Okghumo Vendor Assistant", "company": "Okghumo", "kind": "chat", "status": "live",
     "channels": ["Web", "WhatsApp"], "owner": "Owner", "next": "Connect its conversation log",
     "description": "Read-only analytics assistant for Okghumo vendors: sales, bookings, collections, agent outstandings and scheduled reports. Each vendor sees only their own data.",
     "profile": {"job": "Lets each Okghumo vendor ask about their own business: sales, bookings, collections, agent balances, plus scheduled reminders and reports.",
                 "style": ["Answers from live data only; says so when it can't", "English, Hindi or Gujarati (roman letters)", "Reports as short text or a PDF with charts"],
                 "limits": ["Strictly read-only: 9 allowed read tools, everything else off", "Each vendor sees only their own data", "Schedules are created only after the vendor's own yes"]},
     "knows": [{"name": "Live Okghumo data", "what": "Sales, bookings, collections and agent ledgers through Okghumo's read-only MCP server, with a per-vendor token."}],
     "tools": [{"name": n, "what": w, "tag": READ} for n, w in [("get_analysis_summary", "Sales totals"), ("get_booking_trends", "Day/week/month trend"), ("get_booking_source_breakdown", "Agent vs online vs offline"),
               ("get_collection_summary", "Cash vs online collections"), ("get_agent_outstandings", "Who owes the vendor"), ("get_agent_ledger", "One agent's statement"),
               ("get_bookings", "List bookings (no phone/email)"), ("get_booking_details", "One booking"), ("get_analysis_capabilities", "Available filters")]],
     "voice": "Voice notes on WhatsApp are transcribed to text (speech-to-text). No phone calls."},
    {"id": "voice", "name": "Voice Concierge (in-house)", "company": "Bucketlistt", "kind": "voice", "status": "building",
     "channels": ["Phone"], "owner": "Owner", "next": "Pick a speech provider",
     "description": "In-house voice calling agent for booking enquiries and follow-up calls: speech-to-text, shared knowledge, and a hand-off to a person.",
     "profile": {"job": "Take and make phone calls for Bucketlistt: booking enquiries, follow-ups on unpaid carts.", "style": ["Not designed yet"], "limits": ["Nothing is built; no telephony provider chosen"]},
     "knows": [{"name": "Shared with Bucky (planned)", "what": "Same catalog and policies as Bucky."}], "tools": [],
     "voice": "Planned: speech-to-text and text-to-speech, the same knowledge as Bucky, and a hand-off to a person. Next step: choose a telephony and speech provider."},
]
SCOPES = {"bucky"}  # agents whose conversations come from Bucky


def _day(r):
    try:
        return datetime.fromisoformat(str(r.get("ended_at", "")).replace("Z", "+00:00"))
    except ValueError:
        return None


def _handoff(r) -> bool:
    return r.get("outcome") == "handed_off" or r.get("handoff_reason") not in (None, "", "none")


def _row(r) -> dict:
    info = r.get("user_info") if isinstance(r.get("user_info"), dict) else {}
    sid = str(r.get("session_id", ""))
    return {"id": sid, "agent": "Bucky", "agent_id": "bucky", "customer": str(info.get("name") or "Visitor"),
            "channel": "WhatsApp" if sid.startswith("wa-") else "Web", "started": r.get("ended_at"),
            "status": "handoff" if _handoff(r) else "open" if r.get("requires_followup") else "resolved",
            "preview": str(r.get("summary", ""))[:160], "outcome": r.get("outcome"), "sentiment": r.get("sentiment")}


def conversations(agent=None, status=None):
    if agent and agent not in SCOPES:
        return []
    rows = [_row(r) for r in sorted(bucky.summaries(30), key=lambda r: str(r.get("ended_at")), reverse=True)]
    return [r for r in rows if not status or r["status"] == status]


def conversation(cid):
    r = next((r for r in bucky.summaries(90) if r.get("session_id") == cid), None)
    if not r:
        return None
    phone = str(r.get("verified_phone") or "")
    return _row(r) | {"summary": r.get("summary"), "topics": r.get("topics", []), "questions_asked": r.get("questions_asked", []),
                      "requires_followup": r.get("requires_followup"), "had_unanswered_question": r.get("had_unanswered_question"),
                      "handoff_reason": r.get("handoff_reason"), "tool_issues": r.get("tool_issues", []),
                      "message_count": r.get("message_count"), "phone": ("*" * max(0, len(phone) - 2) + phone[-2:]) if phone else None}


def _safe(days):
    try:
        return bucky.summaries(days), None
    except HTTPException as e:
        return [], e.detail


def stats(days):
    rows, note = _safe(days)
    n, ho = len(rows), sum(_handoff(r) for r in rows)
    return {"agents_live": sum(a["status"] == "live" for a in AGENTS), "agents_total": len(AGENTS), "conversations": n,
            "handled_pct": round(100 * (n - ho) / n) if n else None, "cost": None, "handoffs": ho, "first_reply_s": None, "note": note}


def chats(agent_id, days=None):
    return len(_safe(days or 90)[0]) if agent_id in SCOPES else 0


def results(days):
    rows = bucky.summaries(days)
    today = datetime.now(timezone.utc).date()
    per_day = Counter(d.date() for d in map(_day, rows) if d)
    series = [{"date": (today - timedelta(days=i)).isoformat(), "conversations": per_day.get(today - timedelta(days=i), 0)}
              for i in range(min(days, 30) - 1, -1, -1)]
    n = len(rows)
    qs = Counter(q.strip().lower() for r in rows for q in r.get("questions_asked", []) if isinstance(q, str))
    return {"series": series, "by_agent": {a["name"]: (n if a["id"] == "bucky" else 0) for a in AGENTS},
            "by_channel": dict(Counter(_row(r)["channel"] for r in rows)),
            "outcomes": dict(Counter(r.get("outcome") or "unknown" for r in rows)),
            "sentiment": dict(Counter(r.get("sentiment") or "unknown" for r in rows)),
            "handoff_reasons": dict(Counter(r["handoff_reason"] for r in rows if r.get("handoff_reason") not in (None, "", "none"))),
            "unanswered_pct": round(100 * sum(bool(r.get("had_unanswered_question")) for r in rows) / n) if n else None,
            "avg_messages": round(sum(r.get("message_count", 0) for r in rows) / n, 1) if n else None,
            "csat": None, "top_questions": [{"q": q, "n": c} for q, c in qs.most_common(8)]}


def activity():
    out = [{"at": r.get("ended_at"), "actor": "Bucky", "event": f"Chat ended ({r.get('outcome')}): {str(r.get('summary', ''))[:120]}"}
           for r in bucky.summaries(30)]
    return sorted(out, key=lambda e: str(e["at"]), reverse=True)[:100]


KNOWLEDGE: list = []
CAMPAIGNS: list = []
TEMPLATES: list = []


def suggestions():
    return [{"id": "s1", "title": "Review Bucky's hand-offs", "detail": "Chats passed to a person. See what Bucky couldn't handle.", "cta": "Open inbox", "to": "inbox"},
            {"id": "s2", "title": "Finish the voice agent", "detail": "Voice Concierge is still being built. Pick a speech provider and add call scripts.", "cta": "Open agents", "to": "agents"}]

