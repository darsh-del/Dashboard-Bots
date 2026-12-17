"""Golden test cases: a fixed set of questions per agent (admins only edit them; everyone with tests.view can read
them and the latest run's answers). "Run" sends each question to the agent's real chat API and records the reply.

Only Bucky has a live chat API we can call from here (app/bucky.py's BUCKY_CHAT_API_KEY -> Bucky's partner
POST /api/v2/chat, the same endpoint the agent "Test" tab uses; session ids are prefixed partner-golden- (a fresh
one per call, never reused) per Bucky's confirmed contract: that exact prefix is what skips their session-summary
accounting, "partner-dashboard-golden-" does NOT match it. Okghumo's /chat needs a specific vendor's own
credential, so running it isn't wired up yet -> 501, same "not connected" pattern as the rest of the console.

Deploy webhook: POST /api/webhooks/deploy/{agent_id} with header X-Webhook-Secret == DEPLOY_WEBHOOK_SECRET and a
JSON body carrying the version that just went live (see DEPLOY_WEBHOOK.md for the full contract aimed at the
other developer). It records that version in `deployments` (shown on the agent's Versions tab; optional `branch`
field, since a server can be running any branch, not just `version`/`commit_sha`) and returns 202 right away;
if the agent is RUNNABLE and has cases, the golden tests then run in the background (per Bucky's team: don't make
their retry-on-timeout double up a run) -- best-effort, never fails the request (a bad run shows up as an error
on the test results, not a webhook failure). A repeat call with the same version+commit_sha as the last one,
within REPEAT_WINDOW_S, is a no-op (safe to retry blindly); unknown agent id -> 404; no DEPLOY_WEBHOOK_SECRET
set -> 503 "not connected", same as Bucky's keys.
"""
import logging
import os
import uuid
from datetime import datetime, timezone
from hmac import compare_digest

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app import bucky, data, logs
from app.db import run
from app.users import require, require_super

log = logging.getLogger("golden_tests")
router = APIRouter(prefix="/api")

AGENT_IDS = {a["id"] for a in data.AGENTS}
RUNNABLE = {"bucky"}  # agents with a live chat API wired up here; add okghumo once it has a credential to test with


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _agent(aid: str) -> None:
    if aid not in AGENT_IDS:
        raise HTTPException(404, "no such agent")


def list_tests(aid: str) -> list[dict]:
    _agent(aid)
    return [dict(r) for r in run("SELECT * FROM golden_tests WHERE agent_id=? ORDER BY id", (aid,))]


def create_test(aid: str, question: str, expected: str, by: str) -> dict:
    _agent(aid)
    now = _now()
    run("INSERT INTO golden_tests(agent_id,question,expected,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?)",
        (aid, question, expected, by, now, now))
    return dict(run("SELECT * FROM golden_tests WHERE agent_id=? ORDER BY id DESC LIMIT 1", (aid,))[0])


def _owned(aid: str, tid: int):
    rows = run("SELECT * FROM golden_tests WHERE id=? AND agent_id=?", (tid, aid))
    if not rows:
        raise HTTPException(404, "no such test case")
    return rows[0]


def update_test(aid: str, tid: int, question: str, expected: str) -> dict:
    _owned(aid, tid)
    run("UPDATE golden_tests SET question=?, expected=?, updated_at=? WHERE id=?", (question, expected, _now(), tid))
    return dict(_owned(aid, tid))


def delete_test(aid: str, tid: int) -> None:
    _owned(aid, tid)
    run("DELETE FROM golden_tests WHERE id=?", (tid,))


def audit_log(limit: int = 100) -> list[dict]:
    """Cross-agent activity feed for super admins: every recorded deployment + every golden-test run, newest
    first. Both tables already exist and are written by code already in production (the deploy webhook and
    "Run now"); this just merges and sorts what's already there -- no new writes, no schema change."""
    deploys = [dict(r) | {"kind": "deploy"} for r in run(
        "SELECT agent_id, version, branch, commit_sha, notes, created_at FROM deployments ORDER BY id DESC LIMIT ?", (limit,))]
    for r in run("SELECT agent_id, trigger, created_at, id FROM golden_test_runs ORDER BY id DESC LIMIT ?", (limit,)):
        counts = run("SELECT COUNT(*) AS total, SUM(CASE WHEN error IS NULL THEN 1 ELSE 0 END) AS ok FROM golden_test_results WHERE run_id=?", (r["id"],))[0]
        deploys.append({"kind": "test_run", "agent_id": r["agent_id"], "trigger": r["trigger"], "created_at": r["created_at"],
                         "ok": counts["ok"] or 0, "total": counts["total"] or 0})
    return sorted(deploys, key=lambda x: x["created_at"], reverse=True)[:limit]


def latest_deployment(aid: str) -> dict | None:
    _agent(aid)
    rows = run("SELECT * FROM deployments WHERE agent_id=? ORDER BY id DESC LIMIT 1", (aid,))
    return dict(rows[0]) if rows else None


def latest_run(aid: str) -> dict | None:
    _agent(aid)
    runs = run("SELECT * FROM golden_test_runs WHERE agent_id=? ORDER BY id DESC LIMIT 2", (aid,))
    if not runs:
        return None
    r = dict(runs[0])
    prev_answers = {}
    if len(runs) > 1:  # so staff can compare wording against the previous run (Bucky's phrasing varies a little each time)
        prev_answers = {x["test_id"]: x["answer"] for x in run("SELECT test_id, answer FROM golden_test_results WHERE run_id=?", (runs[1]["id"],))}
    r["results"] = [dict(x) | {"previous_answer": prev_answers.get(x["test_id"])}
                     for x in run("SELECT * FROM golden_test_results WHERE run_id=? ORDER BY id", (r["id"],))]
    r["ok"] = sum(1 for x in r["results"] if not x["error"])  # answered without error (not a judgement of correctness vs `expected`)
    r["total"] = len(r["results"])
    return r


def run_tests(aid: str, trigger: str) -> dict:
    _agent(aid)
    if aid not in RUNNABLE:
        raise HTTPException(501, f"No live chat API wired up to run tests against {aid} yet")
    cases = run("SELECT * FROM golden_tests WHERE agent_id=? ORDER BY id", (aid,))
    if not cases:
        raise HTTPException(409, "no golden test cases to run yet")
    run("INSERT INTO golden_test_runs(agent_id,trigger,created_at) VALUES(?,?,?)", (aid, trigger, _now()))
    run_id = run("SELECT id FROM golden_test_runs WHERE agent_id=? ORDER BY id DESC LIMIT 1", (aid,))[0]["id"]
    for c in cases:
        answer, error, handoff, handoff_reason, capped = None, None, False, None, False
        try:
            reply = bucky.call("POST", "/api/v2/chat", "chat", body={
                "session_id": f"partner-golden-{uuid.uuid4().hex}", "request_id": uuid.uuid4().hex,
                "channel": "whatsapp", "messages": [{"role": "user", "content": c["question"]}]})
            error = reply.get("error")  # can arrive with HTTP 200: Bucky's contract says don't show a reply then
            handoff, handoff_reason, capped = bool(reply.get("handoff")), reply.get("handoff_reason"), bool(reply.get("session_capped"))
            if capped and not error:
                error = "session hit its message cap (not a real answer)"
            answer = None if error else reply.get("reply")
        except HTTPException as e:
            error = str(e.detail)
        run("INSERT INTO golden_test_results(run_id,test_id,question,expected,answer,error,handoff,handoff_reason,session_capped,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (run_id, c["id"], c["question"], c["expected"], answer, error, int(handoff), handoff_reason, int(capped), _now()))
    logs.event(log, "golden_tests_run", agent=aid, trigger=trigger, n=len(cases))
    return latest_run(aid)


class TestCaseIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    expected: str = Field(default="", max_length=4000)


def _by(u: dict) -> str:
    return (u["name"] or u["username"])[:100]


@router.get("/agents/{aid}/tests")
def api_list(aid: str, _=Depends(require("tests.view"))):
    return list_tests(aid)


@router.post("/agents/{aid}/tests", status_code=201)
def api_create(aid: str, body: TestCaseIn, u=Depends(require("tests.manage"))):
    return create_test(aid, body.question, body.expected, _by(u))


@router.put("/agents/{aid}/tests/{tid}")
def api_update(aid: str, tid: int, body: TestCaseIn, _=Depends(require("tests.manage"))):
    return update_test(aid, tid, body.question, body.expected)


@router.delete("/agents/{aid}/tests/{tid}", status_code=204)
def api_delete(aid: str, tid: int, _=Depends(require("tests.manage"))):
    delete_test(aid, tid)


@router.get("/agents/{aid}/deployment")
def api_deployment(aid: str, _=Depends(require_super)):
    return latest_deployment(aid)


@router.get("/audit")
def api_audit(_=Depends(require_super)):
    return audit_log()


@router.get("/agents/{aid}/tests/runs/latest")
def api_latest(aid: str, _=Depends(require("tests.view"))):
    return latest_run(aid) or {"id": None, "results": []}


@router.post("/agents/{aid}/tests/run")
def api_run(aid: str, _=Depends(require("tests.manage"))):
    return run_tests(aid, "manual")


class DeployIn(BaseModel):
    version: str = Field(min_length=1, max_length=100)  # e.g. a git short SHA or a semver tag; shown on the Versions tab
    branch: str | None = Field(default=None, max_length=100)
    commit_sha: str | None = Field(default=None, max_length=100)
    notes: str = Field(default="", max_length=500)


REPEAT_WINDOW_S = 120  # a same-version call within this long of the last one is treated as a retry, not a fresh request


@router.post("/webhooks/deploy/{aid}", status_code=202)
def api_deploy_webhook(aid: str, body: DeployIn, request: Request, background: BackgroundTasks):
    """Called by CI/CD, or a deploy script run by hand on the server, right after a deploy finishes. No session
    cookie: a shared secret header instead. Safe to retry blindly on a network error or timeout: a call with the
    SAME version+commit_sha as the last one, made within REPEAT_WINDOW_S of it, is a no-op (no new deployment
    row, no re-running golden tests). Past that window, the same version+commit_sha is taken as a deliberate
    re-check (e.g. after publishing a knowledge-base change with no new code deploy) and runs again. Recording
    the deployment is synchronous (one local insert); running the golden tests against Bucky is NOT -- the
    response always comes back right away, and tests run in the background afterwards (so a slow/retried
    webhook call never blocks or double-triggers them)."""
    secret = os.environ.get("DEPLOY_WEBHOOK_SECRET", "")
    if not secret:
        raise HTTPException(503, "deploy webhook not configured (set DEPLOY_WEBHOOK_SECRET)")
    if not compare_digest(request.headers.get("x-webhook-secret", ""), secret):
        raise HTTPException(401, "bad webhook secret")
    _agent(aid)
    prior = latest_deployment(aid)
    same = bool(prior and prior["version"] == body.version and prior["commit_sha"] == body.commit_sha)
    age_s = (datetime.now(timezone.utc) - datetime.fromisoformat(prior["created_at"])).total_seconds() if same else None
    repeat = same and age_s < REPEAT_WINDOW_S
    if not repeat:
        run("INSERT INTO deployments(agent_id,version,branch,commit_sha,notes,created_at) VALUES(?,?,?,?,?,?)",
            (aid, body.version, body.branch, body.commit_sha, body.notes, _now()))
        logs.event(log, "deployment_recorded", agent=aid, version=body.version)
    out = {"deployment": latest_deployment(aid), "golden_tests": None, "repeat": repeat}
    if repeat:
        out["golden_tests"] = latest_run(aid)  # don't re-run; hand back whatever already ran for this version
    elif aid in RUNNABLE and run("SELECT 1 FROM golden_tests WHERE agent_id=?", (aid,)):
        background.add_task(run_tests, aid, "deploy")
        out["golden_tests"] = {"status": "running"}
    return out
