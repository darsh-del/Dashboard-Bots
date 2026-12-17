import json
import os

import jwt
import pytest
from fastapi.testclient import TestClient

from app import users
from app.db import run
from app.main import app

os.environ.update(SUPERADMIN_EMAIL="boss@example.com", SUPERADMIN_USERNAME="boss", SUPERADMIN_PASSWORD="correct-horse-1", COOKIE_SECURE="0")


# ---- Bucky proxy (httpx MockTransport stands in for Bucky; contract from Bucky's OFFERS_API.md / FEEDBACK_API.md) ----
import httpx  # noqa: E402

from app import bucky  # noqa: E402

CALLS = []


def fake_bucky(req: httpx.Request) -> httpx.Response:
    CALLS.append((req.method, req.url.path, req.headers.get("authorization", ""), req.read().decode()))
    p = req.url.path
    if p == "/api/admin/session-summaries":
        return httpx.Response(200, json={"summaries": [
            {"session_id": "wa-1", "ended_at": "2099-01-01T00:00:00Z", "message_count": 6, "summary": "Asked bungee price", "outcome": "answered",
             "sentiment": "positive", "requires_followup": False, "had_unanswered_question": False, "handoff_reason": "none",
             "topics": ["bungee"], "questions_asked": ["Price?"], "tool_issues": [], "user_info": {"name": "Manish"}, "verified_phone": "918860270303"},
            {"session_id": "web-2", "ended_at": "2099-01-01T00:00:00Z", "message_count": 3, "summary": "Wants human", "outcome": "handed_off",
             "sentiment": "frustrated", "requires_followup": True, "had_unanswered_question": True, "handoff_reason": "complaint"}]})
    if p == "/api/admin/offers" and req.method == "GET":
        return httpx.Response(200, json={"offers": [{"id": "o1", "name": "Monsoon"}]})
    if p.startswith("/api/admin/offers"):
        return httpx.Response(200, json={"ok": True})
    if p == "/api/v2/chat":
        return httpx.Response(200, json={"reply": "Hi!", "handoff": False})
    if p == "/api/health":
        return httpx.Response(200, json={"model": "m"})
    return httpx.Response(404, json={"detail": "not found"})


@pytest.fixture
def bk(monkeypatch):
    CALLS.clear()
    monkeypatch.setattr(bucky, "_transport", httpx.MockTransport(fake_bucky))
    monkeypatch.setattr(bucky, "_cache", {})
    monkeypatch.setenv("BUCKY_API_URL", "http://bucky.test")
    monkeypatch.setenv("BUCKY_DASHBOARD_API_KEY", "dash-k")
    monkeypatch.setenv("BUCKY_ADMIN_API_KEY", "admin-k")
    monkeypatch.setenv("BUCKY_CHAT_API_KEY", "chat-k")
    monkeypatch.delenv("OKGHUMO_API_URL", raising=False)  # off unless the `ok` fixture is also used


from app import okghumo  # noqa: E402


def fake_okghumo(req: httpx.Request) -> httpx.Response:
    CALLS.append((req.method, req.url.path, req.headers.get("authorization", "")))
    if req.url.path == "/admin/session-summaries":
        return httpx.Response(200, json={"summaries": [
            {"session_id": "okg-1", "ended_at": "2099-01-01T00:00:00Z", "message_count": 4, "summary": "Asked for sales report",
             "outcome": "answered", "sentiment": "positive", "requires_followup": False, "had_unanswered_question": False,
             "handoff_reason": "none", "topics": ["sales"], "questions_asked": ["Sales last week?"], "user_info": {"name": "Ravi"}}]})
    return httpx.Response(404, json={"detail": "not found"})


@pytest.fixture
def ok(monkeypatch):
    monkeypatch.setattr(okghumo, "_transport", httpx.MockTransport(fake_okghumo))
    monkeypatch.setattr(okghumo, "_cache", {})
    monkeypatch.setenv("OKGHUMO_API_URL", "http://okghumo.test")
    monkeypatch.setenv("OKGHUMO_DASHBOARD_API_KEY", "okg-dash-k")


@pytest.fixture(autouse=True)
def seed():
    run("DELETE FROM users")
    for t in ("golden_tests", "golden_test_runs", "golden_test_results", "deployments"):
        run(f"DELETE FROM {t}")
    users._fails.clear()
    users.ensure_superadmin()


def client():
    return TestClient(app, base_url="http://localhost")


def login(who="boss", pw="correct-horse-1"):
    c = client()
    return c, c.post("/api/auth/login", json={"login": who, "password": pw})


def make_user(admin, role="user", name="bob"):
    return admin.post("/api/users", json={"email": f"{name}@example.com", "username": name, "password": "long-enough-pw", "role": role})


def test_login_by_email_or_username_and_wrong_password():
    assert login("boss")[1].status_code == 200
    assert login("BOSS@example.com")[1].json()["is_super"] is True
    assert login("boss", "nope")[1].status_code == 401
    assert login("ghost", "x")[1].status_code == 401


def test_lockout_after_5_failures():
    for _ in range(5):
        login("boss", "bad")
    assert login("boss")[1].status_code == 429


def test_no_cookie_no_access():
    assert client().get("/api/me").status_code == 401
    assert client().get("/api/agents").status_code == 401


def test_user_is_limited_admin_is_not(bk):
    admin, _ = login()  # boss = the super admin
    assert make_user(admin).status_code == 201
    u, r = login("bob", "long-enough-pw")
    assert r.json()["role"] == "user"
    for ok in ("/api/agents", "/api/stats", "/api/conversations", "/api/results"):
        assert u.get(ok).status_code == 200, ok
    for no in ("/api/knowledge", "/api/activity", "/api/campaigns", "/api/templates", "/api/users"):
        assert u.get(no).status_code == 403, no
    assert u.post("/api/users", json={}).status_code == 403
    for yes in ("/api/knowledge", "/api/activity", "/api/campaigns", "/api/templates"):
        assert admin.get(yes).status_code == 200, yes


def test_user_management_is_super_admin_only(bk):
    admin, _ = login()  # boss = the super admin
    assert make_user(admin, role="admin", name="deputy").status_code == 201
    dep, r = login("deputy", "long-enough-pw")
    assert r.json()["role"] == "admin" and r.json()["is_super"] is False
    assert dep.get("/api/knowledge").status_code == 200  # deputy has every ordinary admin permission...
    assert dep.get("/api/users").status_code == 403      # ...but not people management
    assert dep.post("/api/users", json={}).status_code == 403
    assert dep.patch("/api/users/1", json={"role": "user"}).status_code == 403
    assert admin.get("/api/users").status_code == 200    # only the super admin can


def test_no_dummy_data_and_aanya_gone():
    admin, _ = login()
    assert [a["id"] for a in admin.get("/api/agents").json()] == ["bucky", "okghumo", "voice"]
    for p in ("knowledge", "campaigns", "templates"):
        assert admin.get(f"/api/{p}").json() == [], p


def test_role_change_applies_immediately():
    admin, _ = login()
    uid = make_user(admin).json()["id"]
    u, _ = login("bob", "long-enough-pw")
    assert u.get("/api/knowledge").status_code == 403
    admin.patch(f"/api/users/{uid}", json={"role": "admin"})
    assert u.get("/api/knowledge").status_code == 200
    admin.patch(f"/api/users/{uid}", json={"active": False})
    assert u.get("/api/me").status_code == 401


def test_super_admin_is_protected():
    admin, r = login()
    sid = r.json()["id"]
    assert admin.patch(f"/api/users/{sid}", json={"role": "user"}).status_code == 403
    assert admin.patch(f"/api/users/{sid}", json={"active": False}).status_code == 403


def test_can_have_up_to_5_super_admins_but_not_more_and_never_zero():
    admin, r = login()  # boss, the original super admin
    sid = r.json()["id"]
    others = [make_user(admin, role="admin", name=f"deputy{i}").json()["id"] for i in range(5)]
    for uid in others[:4]:  # promote 4 more -> 5 total with boss
        assert admin.patch(f"/api/users/{uid}", json={"is_super": True}).status_code == 200
    assert admin.patch(f"/api/users/{others[4]}", json={"is_super": True}).status_code == 409  # 6th refused
    # any of the 5 can demote/disable another, since more than one remains
    deputy0, _ = login("deputy0", "long-enough-pw")
    assert deputy0.patch(f"/api/users/{sid}", json={"is_super": False}).status_code == 200  # demote boss
    assert admin.get("/api/users").status_code == 403  # boss just lost super access, stays a regular admin otherwise
    # now only 4 supers remain (deputy0..3); demoting down to the last one is blocked
    for uid in others[1:4]:
        assert deputy0.patch(f"/api/users/{uid}", json={"is_super": False}).status_code == 200
    assert deputy0.patch(f"/api/users/{others[0]}", json={"is_super": False}).status_code == 403  # deputy0 is the last one
    assert deputy0.patch(f"/api/users/{others[0]}", json={"active": False}).status_code == 403  # can't disable the last one either


def test_demoting_role_to_user_also_strips_super(bk):
    admin, _ = login()
    uid = make_user(admin, role="admin", name="deputy").json()["id"]
    admin.patch(f"/api/users/{uid}", json={"is_super": True})
    r = admin.patch(f"/api/users/{uid}", json={"role": "user"})
    assert r.status_code == 200 and r.json()["is_super"] is False and r.json()["role"] == "user"


def test_a_vendor_shaped_token_cannot_open_the_dashboard():
    # the Okghumo chatbot's own vendor JWTs (no aud claim) live in the separate okghumo-ai-assitant repo;
    # this only checks that this dashboard's session check still rejects anything without aud="dashboard"
    vendor = jwt.encode({"sub": "1", "role": "admin"}, "s", algorithm="HS256")
    c = client()
    c.cookies.set("session", vendor)
    assert c.get("/api/me").status_code == 401


def test_password_not_stored_plain():
    assert "correct-horse-1" not in run("SELECT pw_hash FROM users")[0]["pw_hash"]


def test_bucky_not_configured_is_503_not_a_crash(monkeypatch):
    monkeypatch.delenv("BUCKY_API_URL", raising=False)
    monkeypatch.delenv("OKGHUMO_API_URL", raising=False)
    admin, _ = login()
    assert admin.get("/api/conversations").json() == []  # neither source configured -> empty, not a crash
    assert "Bucky is not connected" in admin.get("/api/stats").json()["note"]  # home still renders











def test_summaries_drive_inbox_results_and_mask_phone(bk):
    admin, _ = login()
    inbox = admin.get("/api/conversations").json()
    assert {c["status"] for c in inbox} == {"resolved", "handoff"} and {c["channel"] for c in inbox} == {"WhatsApp", "Web"}
    d = admin.get("/api/conversations/wa-1").json()
    assert d["phone"].endswith("03") and "88602" not in d["phone"]
    assert CALLS[-1][2] == "Bearer dash-k"  # read-only key for summaries
    r = admin.get("/api/results?days=90").json()
    assert r["outcomes"] == {"answered": 1, "handed_off": 1} and r["unanswered_pct"] == 50 and r["csat"] is None
    assert admin.get("/api/stats?days=90").json()["handoffs"] == 1


def test_okghumo_unconfigured_degrades_gracefully_when_only_bucky_is_up(bk):
    admin, _ = login()
    inbox = admin.get("/api/conversations").json()
    assert {c["agent_id"] for c in inbox} == {"bucky"}  # okghumo contributes nothing but doesn't 503 the whole page
    stats = admin.get("/api/stats").json()
    assert stats["conversations"] == 2 and "Okghumo is not connected" in stats["note"]  # bucky's rows still count; the gap is surfaced, not hidden


def test_okghumo_summaries_merge_into_inbox_results_and_activity(bk, ok):
    admin, _ = login()
    inbox = admin.get("/api/conversations").json()
    assert {c["agent_id"] for c in inbox} == {"bucky", "okghumo"}
    okg = next(c for c in inbox if c["agent_id"] == "okghumo")
    assert okg["agent"] == "Okghumo Vendor Assistant" and okg["customer"] == "Ravi"
    assert any(call[1] == "/admin/session-summaries" and call[2] == "Bearer okg-dash-k" for call in CALLS)
    r = admin.get("/api/results?days=90").json()
    assert r["by_agent"]["Okghumo Vendor Assistant"] == 1 and r["by_agent"]["Bucky"] == 2
    acts = admin.get("/api/activity").json()
    assert any(a["actor"] == "Okghumo Vendor Assistant" for a in acts)


# ---- Ask assistant (Anthropic is faked; no network) ----
import anthropic  # noqa: E402

from app.main import get_client  # noqa: E402


class FakeAnthropic:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        if self.fail:
            raise anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
        blk = type("B", (), {"type": "text", "text": "Bucky is a WhatsApp concierge."})()
        return type("R", (), {"content": [blk], "stop_reason": "end_turn"})()


@pytest.fixture
def fake_ai(monkeypatch):
    f = FakeAnthropic()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    app.dependency_overrides[get_client] = lambda: f
    yield f
    app.dependency_overrides.pop(get_client, None)


def q(text="What does Bucky do?"):
    return {"messages": [{"role": "user", "content": text}]}


def test_ask_answers_with_knowledge_and_snapshot_but_no_pii(bk, fake_ai):
    admin, _ = login()
    assert admin.post("/api/ask", json=q()).json()["reply"].startswith("Bucky is")
    call = fake_ai.calls[0]
    system = " ".join(b["text"] for b in call["system"])
    assert "request_human_handoff" in system and "Chats summarised: 2" in system  # knowledge + live aggregates
    assert "Manish" not in system and "918860270303" not in system and "88602" not in system  # no names/phones/chat text
    assert call["system"][0]["cache_control"] == {"type": "ephemeral"} and "tools" not in call  # cached knowledge; NO tools = read-only
    assert call["messages"] == [{"role": "user", "content": "What does Bucky do?"}]


def test_ask_when_bucky_down_still_answers_product_questions(fake_ai, monkeypatch):
    monkeypatch.delenv("BUCKY_API_URL", raising=False)
    admin, _ = login()
    assert admin.post("/api/ask", json=q()).status_code == 200
    assert "UNAVAILABLE" in fake_ai.calls[0]["system"][1]["text"]


def test_ask_input_validation_and_access(bk, fake_ai):
    admin, _ = login()
    bad = [{"messages": [{"role": "system", "content": "x"}]},                                   # no forged system role
           {"messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]},  # must end on the user
           {"messages": [{"role": "user", "content": "x" * 2001}]},
           {"messages": [{"role": "user", "content": "x"}] * 21}, {"messages": []}]
    for b in bad:
        assert admin.post("/api/ask", json=b).status_code == 422, b
    assert client().post("/api/ask", json=q()).status_code == 401
    make_user(admin)
    u, _ = login("bob", "long-enough-pw")
    assert u.post("/api/ask", json=q()).status_code == 200  # the limited user role can use it


def test_ask_failures_and_rate_limit(bk, fake_ai, monkeypatch):
    admin, _ = login()
    fake_ai.fail = True
    assert admin.post("/api/ask", json=q()).status_code == 502
    fake_ai.fail = False
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert admin.post("/api/ask", json=q()).status_code == 503
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    from app import ratelimit
    ratelimit._hits.clear()
    codes = [admin.post("/api/ask", json=q()).status_code for _ in range(12)]
    assert codes[:10] == [200] * 10 and codes[10] == 429


def _admin():
    c, _ = login()
    return c


def test_agent_detail_and_user_role_limits(bk):
    c = _admin()
    d = c.get("/api/agents/bucky").json()
    assert d["id"] == "bucky" and d["live"]["setup"]
    assert c.get("/api/agents/nope").status_code == 404
    make_user(c)
    u, _ = login("bob", "long-enough-pw")
    assert u.get("/api/agents/bucky").status_code == 200
    for path in ("/api/offers", "/api/bucky-feedback/stats", "/api/agents/bucky/versions"):
        assert u.get(path).status_code == 403
    assert u.post("/api/agents/bucky/test", json={"thread": "a" * 8, "messages": [{"role": "user", "content": "x"}]}).status_code == 403


def test_versions_tab_is_super_admin_only(bk):
    """Deployment history (Versions tab) is hidden from plain `admin` too, not just `user` — super admins only."""
    c = _admin()
    assert c.get("/api/agents/bucky/deployment").status_code == 200  # boss is a super admin
    make_user(c, role="admin", name="plainadmin")
    pa, _ = login("plainadmin", "long-enough-pw")
    assert pa.get("/api/agents/bucky/deployment").status_code == 403
    assert pa.get("/api/agents/bucky/versions").status_code == 403
    make_user(c, role="user", name="plainuser")
    pu, _ = login("plainuser", "long-enough-pw")
    assert pu.get("/api/agents/bucky/deployment").status_code == 403
    assert pu.get("/api/agents/bucky/versions").status_code == 403


def test_offer_uses_admin_key_and_server_side_actor(bk):
    c = _admin()
    assert c.get("/api/offers").json()[0]["id"] == "o1"
    r = c.post("/api/offers", json={"name": "N", "body": "B", "by": "spoof"})
    assert r.status_code == 200
    m, path, auth, body = CALLS[-1]
    assert auth == "Bearer admin-k" and json.loads(body)["by"] == "Super Admin"


def test_offers_not_connected_without_admin_key(bk, monkeypatch):
    monkeypatch.delenv("BUCKY_ADMIN_API_KEY")
    assert _admin().get("/api/offers").status_code == 503


def test_test_chat_prefix_and_validation(bk):
    c = _admin()
    ok = {"thread": "ab" * 8, "messages": [{"role": "user", "content": "hi"}]}
    assert c.post("/api/agents/bucky/test", json=ok).json()["reply"] == "Hi!"
    sent = json.loads(CALLS[-1][3])
    assert sent["session_id"].startswith("partner-dashboard-test-") and CALLS[-1][2] == "Bearer chat-k"
    assert c.post("/api/agents/bucky/test", json=ok | {"thread": "../x"}).status_code == 422
    assert c.post("/api/agents/bucky/test", json={"thread": "ab" * 8, "messages": [{"role": "system", "content": "x"}]}).status_code == 422


# ---------------- golden test cases (app/golden_tests.py) ----------------
def test_golden_tests_view_vs_manage(bk):
    admin = _admin()
    make_user(admin)
    user, _ = login("bob", "long-enough-pw")
    assert "tests.manage" not in login("bob", "long-enough-pw")[1].json()["perms"]
    assert admin.post("/api/agents/bucky/tests", json={"question": "Bungee prices?"}).status_code == 201
    tid = admin.get("/api/agents/bucky/tests").json()[0]["id"]
    assert user.get("/api/agents/bucky/tests").status_code == 200  # view: ok for both roles
    for blocked in (
        user.post("/api/agents/bucky/tests", json={"question": "x"}),
        user.put(f"/api/agents/bucky/tests/{tid}", json={"question": "x"}),
        user.delete(f"/api/agents/bucky/tests/{tid}"),
        user.post("/api/agents/bucky/tests/run"),
    ):
        assert blocked.status_code == 403


def test_golden_tests_crud_and_agent_scoping(bk):
    c = _admin()
    assert c.post("/api/agents/nope/tests", json={"question": "x"}).status_code == 404
    r = c.post("/api/agents/bucky/tests", json={"question": "Bungee prices in Rishikesh?", "expected": "Lists prices"})
    assert r.status_code == 201 and r.json()["created_by"] == "Super Admin"
    tid = r.json()["id"]
    assert [t["id"] for t in c.get("/api/agents/okghumo/tests").json()] == []  # scoped per agent
    edited = c.put(f"/api/agents/bucky/tests/{tid}", json={"question": "Rafting prices?", "expected": ""}).json()
    assert edited["question"] == "Rafting prices?"
    assert c.delete(f"/api/agents/bucky/tests/{tid}").status_code == 204
    assert c.get("/api/agents/bucky/tests").json() == []
    assert c.put(f"/api/agents/bucky/tests/{tid}", json={"question": "x"}).status_code == 404


def test_golden_tests_run_against_bucky_and_okghumo_not_wired(bk):
    c = _admin()
    assert c.post("/api/agents/bucky/tests/run").status_code == 409  # nothing to run yet
    c.post("/api/agents/bucky/tests", json={"question": "Bungee prices?"})
    run = c.post("/api/agents/bucky/tests/run").json()
    assert run["trigger"] == "manual" and run["results"][0]["answer"] == "Hi!"
    sent = json.loads(CALLS[-1][3])
    assert sent["session_id"].startswith("partner-golden-") and CALLS[-1][2] == "Bearer chat-k"
    latest = c.get("/api/agents/bucky/tests/runs/latest").json()
    assert latest["id"] == run["id"]
    c.post("/api/agents/okghumo/tests", json={"question": "Any bookings today?"})
    assert c.post("/api/agents/okghumo/tests/run").status_code == 501  # no live chat API wired up yet


def test_golden_tests_run_handles_bucky_error_field_and_rate_limit(bk, monkeypatch):
    """Per Bucky's partner API contract: `error` can arrive with HTTP 200 (don't show a reply), and 429/409 are
    meaningful statuses Bucky returns on purpose, not generic failures. handoff/session_capped are recorded too."""
    c = _admin()
    c.post("/api/agents/bucky/tests", json={"question": "Q1"})
    c.post("/api/agents/bucky/tests", json={"question": "Q2"})
    c.post("/api/agents/bucky/tests", json={"question": "Q3"})

    def flaky(req):
        body = json.loads(req.read())
        assert body["session_id"].startswith("partner-golden-")  # Bucky's confirmed skip-summary prefix, exactly
        question = body["messages"][0]["content"]
        if question == "Q1":
            return httpx.Response(200, json={"reply": "should not be shown", "error": "upstream model timeout"})
        if question == "Q2":
            return httpx.Response(200, json={"reply": "Let me get someone to help.", "handoff": True, "handoff_reason": "complaint"})
        return httpx.Response(429, json={"detail": "too many requests"})

    monkeypatch.setattr(bucky, "_transport", httpx.MockTransport(flaky))
    results = c.post("/api/agents/bucky/tests/run").json()["results"]
    assert results[0]["answer"] is None and results[0]["error"] == "upstream model timeout"
    assert results[1]["answer"] == "Let me get someone to help." and results[1]["handoff"] and results[1]["handoff_reason"] == "complaint"
    assert results[2]["answer"] is None and "too many requests" in results[2]["error"]


def test_deploy_webhook_needs_secret_and_records_version(bk, monkeypatch):
    c = _admin()
    c.post("/api/agents/bucky/tests", json={"question": "Bungee prices?"})
    body = {"version": "1.4.2", "commit_sha": "a1b2c3d4e5f6", "notes": "add bungee copy"}
    assert c.post("/api/webhooks/deploy/bucky", json={}).status_code == 422  # missing version
    assert c.post("/api/webhooks/deploy/bucky", json=body).status_code == 503  # DEPLOY_WEBHOOK_SECRET unset
    monkeypatch.setenv("DEPLOY_WEBHOOK_SECRET", "s3cret")
    assert c.post("/api/webhooks/deploy/bucky", json=body, headers={"X-Webhook-Secret": "wrong"}).status_code == 401
    r = c.post("/api/webhooks/deploy/bucky", json=body, headers={"X-Webhook-Secret": "s3cret"})
    assert r.status_code == 202
    # tests run in the background, not inline, so the response just says one was scheduled
    assert r.json()["deployment"]["version"] == "1.4.2" and r.json()["golden_tests"] == {"status": "running"}
    assert c.get("/api/agents/bucky/tests/runs/latest").json()["trigger"] == "deploy"  # background task already ran
    dep = c.get("/api/agents/bucky/deployment").json()
    assert dep["version"] == "1.4.2" and dep["commit_sha"] == "a1b2c3d4e5f6"
    # a deploy with no golden tests yet still records the version (best-effort test run, never blocks it)
    assert c.get("/api/agents/okghumo/deployment").json() is None
    r2 = c.post("/api/webhooks/deploy/okghumo", json={"version": "0.9.0"}, headers={"X-Webhook-Secret": "s3cret"})
    assert r2.status_code == 202 and r2.json()["golden_tests"] is None
    # latest_run carries pass counts (answered without error, not a correctness judgement) for the Versions tab
    latest = c.get("/api/agents/bucky/tests/runs/latest").json()
    assert latest["ok"] == 1 and latest["total"] == 1
    # the audit log merges deployments + test runs across every agent, super-admin only
    make_user(c, role="admin", name="plainadmin2")
    pa, _ = login("plainadmin2", "long-enough-pw")
    assert pa.get("/api/audit").status_code == 403
    events = c.get("/api/audit").json()
    assert {"bucky", "okghumo"} <= {e["agent_id"] for e in events if e["kind"] == "deploy"}
    assert any(e["kind"] == "test_run" and e["agent_id"] == "bucky" and e["ok"] == 1 and e["total"] == 1 for e in events)
    assert events == sorted(events, key=lambda e: e["created_at"], reverse=True)  # newest first


def test_deploy_webhook_is_idempotent_and_takes_a_branch(bk, monkeypatch):
    """Safe to retry blindly: a repeat call with the same version+commit_sha doesn't add a row or re-run tests."""
    monkeypatch.setenv("DEPLOY_WEBHOOK_SECRET", "s3cret")
    c = _admin()
    c.post("/api/agents/bucky/tests", json={"question": "Bungee prices?"})
    body = {"version": "feat/x@a1b2c3d", "branch": "feat/x", "commit_sha": "a1b2c3d4e5f6"}
    hdr = {"X-Webhook-Secret": "s3cret"}
    r1 = c.post("/api/webhooks/deploy/bucky", json=body, headers=hdr)
    assert r1.status_code == 202 and r1.json()["repeat"] is False and r1.json()["golden_tests"] == {"status": "running"}
    run1 = c.get("/api/agents/bucky/tests/runs/latest").json()["id"]
    r2 = c.post("/api/webhooks/deploy/bucky", json=body, headers=hdr)
    assert r2.status_code == 202 and r2.json()["repeat"] is True
    assert r2.json()["golden_tests"]["id"] == run1  # repeat: handed back the run that already happened, not a fresh one
    assert len(run("SELECT * FROM deployments WHERE agent_id='bucky'")) == 1
    dep = c.get("/api/agents/bucky/deployment").json()
    assert dep["branch"] == "feat/x"
    # a genuinely new version/commit is not a repeat
    r3 = c.post("/api/webhooks/deploy/bucky", json={"version": "feat/x@9999999", "commit_sha": "9999999"}, headers=hdr)
    assert r3.status_code == 202 and r3.json()["repeat"] is False
