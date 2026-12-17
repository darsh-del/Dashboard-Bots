# CLAUDE.md — Agent Console (Dashboard-Bots)

Staff-facing dashboard for the company's chatbots (the **Okghumo Vendor Assistant**, a separate repo/service —
`okghumo-ai-assitant` — not this one; the bucketlistt.com bot is not set up here) and the in-house **voice
calling agent** (in build).

**This repo used to be combined with the Okghumo vendor chatbot** (one repo, two products). They were split
apart so a dashboard deploy/bug can never touch the chatbot and vice versa, and so each has its own database.
The Okghumo chatbot's code was NOT changed as part of the split — it stays exactly as it was, in its own repo.
This repo kept only the dashboard-side files and got its own trimmed `app/main.py` (no `/chat`, no WhatsApp
webhook, no scheduler), its own `app/db.py` (dashboard tables only: `users`, `golden_tests`,
`golden_test_runs`, `golden_test_results`, `deployments`), and a tiny `app/anthropic_client.py` replacing the
one function (`get_client`) the Ask assistant needed from the chatbot's `app/assistant.py`.

## Graphify: run it EVERY time you change code
After any code/doc change, before finishing (full steps in `GRAPHIFY.md`):
```bash
cd /Volumes/ExternalSSD/Codebase/Dashboard-Bots
/Volumes/ExternalSSD/tools/bin/graphify update . && rm -rf graphify && mv graphify-out graphify
```
Read `graphify/GRAPH_REPORT.md` first when exploring. Never hand-edit `graphify/`; never commit `graphify-out/`.

## Deployment & server access
Live at **https://aidashboard.bucketlistt.com/**, on an EC2 instance in AWS account **`208214699015`**
(`ap-south-1`). Full SSH command, instance/Elastic IP details, where secrets live on the server, how the
self-hosted-runner CI/CD pipeline works, and manual redeploy/debug commands: **`SERVER_INSTRUCTIONS.md`** — read
it before touching the server or infra, in any session. **Never use any AWS account other than `208214699015`
for this project's infrastructure.**

## What we are building
- Pages (sidebar): Home (ask box + suggestions), Agents (My agents / Knowledge / Activity), Inbox, Campaigns, Templates, Results, Settings (people).
- **Deliberately NOT built yet** (don't add unless asked): Customers, Automations, Ads, Connections, Developers.
- **No dummy data.** Real sources only; anything without one is empty or `None` ("—" in the UI). Don't reintroduce fake rows.
- **Bucky integration** (`app/bucky.py`, read-only). Bucky = Bucketlistt's WhatsApp bot, a SEPARATE service (repo `Codebase/AI Chatbot`). We call it **server-side only**; the browser never sees a Bucky URL/key. Env: `BUCKY_API_URL`, `BUCKY_DASHBOARD_API_KEY` (unset -> 503 "not connected"; Home still renders).
  - Only the read-only **dashboard key** is used: `GET /api/admin/session-summaries` feeds Inbox, Results, Activity, agent counts and the Ask snapshot (cached 60 s; phone masked, first name only).
  - **Three separate Bucky keys, all optional, server-side only** (`app/bucky.py` `call(method,path,key)`): `BUCKY_DASHBOARD_API_KEY` (read-only summaries), `BUCKY_ADMIN_API_KEY` (Offers + Bucky feedback + prompt versions via `app/bucky_routes.py`; can change what Bucky tells customers), `BUCKY_CHAT_API_KEY` (Bucky's **partner** `/api/v2/chat`: agent Test tab and golden test runs; every `session_id` must start with `partner-` per Bucky's contract, and golden-test ids specifically must be `partner-golden-*` — that's the exact prefix Bucky's own skip-summary check matches, confirmed by their team; 409/429 pass through as-is, everything else 502/503). Missing key -> 503 "not connected". Admin routes: perms `offers.*`/`feedback.*`/`agents.test`, admin role only; audit actor `by` = logged-in user set server-side (body `by` ignored); NEVER a free-text "edit prompt/KB" route (approve/reject/rollback only; offers have no delete). Frontend is split: `frontend/src/lib.js` (helpers), `pages/{agents,offers,feedback}.js`; agent detail = `#/agents/<id>/<tab>` (add a tab = one entry in `TABS` in `agents.js`). Static agent facts live in `app/data.py` `AGENTS`.
  - Only call endpoints Bucky actually has; its planned ones (overview, leads, inbox/resolve, activity, results/overview, knowledge, tools, channels) don't exist yet, so Inbox/Results/Activity are derived from summaries. Not tracked anywhere: cost, time to first reply, chat ratings (shown "—"). Voice: no backend, card only.
  - Tests mock Bucky with `httpx.MockTransport`; a real-Bucky smoke test needs a live server that has its `DASHBOARD_API_KEY` set (a 503 "switched off" from Bucky = that key is blank on Bucky's side; 401 = key mismatch).
- **Ask assistant** (Home page; `app/askbot.py` + `app/ask_knowledge.txt`): a separate Claude chatbot (`ANTHROPIC_API_KEY`, model `ASK_MODEL`, default `claude-sonnet-5-5`) that explains Bucky / the Okghumo assistant / this console and analyses numbers. **No tools** (read-only by construction). System prompt = rules + the knowledge file (prompt-cached) + a fresh aggregate snapshot of Bucky's last 30 days (counts/topics only, never names, phones or chat text). Per-user rate limit (10/min, 100/h). Stateless: the page resends up to 20 messages (roles user/assistant only, 2000 chars each). **Keep `ask_knowledge.txt` accurate** whenever Bucky/Okghumo/console features change (it is the assistant's only product knowledge; it's a `.txt` because `.dockerignore` drops `*.md`). Tests fake Anthropic (`tests/test_dashboard.py`: no PII in prompt, no tools, validation, 502/503/429).
- Login: email OR username + password. Session = httpOnly, SameSite=Strict cookie holding a JWT with `aud="dashboard"`. User is re-read from the DB on every request.
- **Roles (RBAC, `app/perms.py`)**: `admin` = every permission; `user` = minimal (home, agents, inbox, results view, golden-test view); unlimited people in either role. Widen `user` ONLY in `ROLE_PERMS`; every `/api` route declares one permission via `users.require(...)` and the UI nav is built from the same list (`/api/me` -> `perms`).
  - **People management is carved out of that permission system on purpose**: `GET/POST /api/users` and `PATCH /api/users/<id>` (Settings > People — add a person, assign `admin`/`user`, promote/demote `is_super`, set/reset a password, enable/disable) are gated by `app/users.py` `require_super`, which checks the `is_super` flag directly, NOT a `PERMS` entry. So an ordinary `admin` has every other admin permission but still gets 403 on `/api/users` — only a super admin can add people, change roles/passwords, or promote/demote other super admins. Frontend mirrors this: `pSettings` in `frontend/src/main.js` checks `S.me.is_super`, not `can(...)`.
  - **Up to `MAX_SUPER_ADMINS` (5) super admins, never zero.** The FIRST one is created at startup from `SUPERADMIN_*` env (`ensure_superadmin`, idempotent, never overwrites a password); after that, any super admin can PATCH `is_super` on anyone (including themselves) via the `PATCH /api/users/<id>` body's `is_super` field, up to the cap (409 past it). `patch_user` blocks dropping the last remaining super admin (demoting its role to `user`, flipping `is_super` off, or disabling it) with a 403 — every other combination (demote/promote/disable any of the rest) is allowed. No limit at all on plain `admin`/`user` counts.
- **Golden test cases** (`app/golden_tests.py`; tab = Agents > `<agent>` > "Golden test cases", `frontend/src/pages/agents.js` `tGoldenTests`): a fixed set of questions + optional expected answer per agent, stored in this app's own DB (`golden_tests`/`golden_test_runs`/`golden_test_results`). `tests.view` (everyone, incl. `user` role) can read the list and the latest run's actual answers; `tests.manage` (admin only) adds/edits/removes cases and triggers a run. "Run" sends each question to the agent's real chat API and records the reply — today that's only Bucky (`bucky.call(..., "chat")`, same `/api/v2/chat` the Test tab uses; needs `BUCKY_CHAT_API_KEY`); Okghumo's `/chat` lives in the separate `okghumo-ai-assitant` repo and needs one specific vendor's own credential, so running it is 501 "not wired up yet" until that's decided. The Okghumo chatbot's CI/CD (or a deploy script run by hand there) calls `POST /api/webhooks/deploy/<agent_id>` on THIS dashboard after a deploy, with header `X-Webhook-Secret` == `DEPLOY_WEBHOOK_SECRET` (unset -> 503, same pattern as Bucky's keys; no session cookie needed, it's a shared secret not a user login) and a JSON body `{version, branch?, commit_sha?, notes?}` — full contract for the chatbot developer in `DEPLOY_WEBHOOK.md` (unknown agent id -> 404; extra body fields are silently ignored, not rejected). It ALWAYS records that version in the `deployments` table synchronously (shown on the agent's Versions tab via `GET /agents/<id>/deployment`, gated by `require_super` — **super admins only**, not plain `admin` or `user` — same as `GET /agents/bucky/versions`'s prompt history; the frontend hides the Versions tab link entirely for non-super-admins in `frontend/src/pages/agents.js`) regardless of golden tests, then returns `202` immediately; the golden tests, best-effort, only if the agent is `RUNNABLE` and has cases, run via `BackgroundTasks` AFTER that response is sent (never inline — a slow/retried webhook call must never block or double-run them), so the webhook body's `golden_tests` is `{"status": "running"}`, not a finished result; check the Golden test cases tab afterward. **Idempotent within `REPEAT_WINDOW_S`** (2 min): a repeat call with the same `version`+`commit_sha` inside that window is a no-op (no new row, no re-run, `repeat: true` + the already-finished run in the response) so a CI retry-on-timeout can't double up; past the window the same version is treated as a deliberate re-check (e.g. after publishing a knowledge-base change) and runs again. `golden_test_results` also stores `handoff`/`handoff_reason`/`session_capped` from Bucky's reply (`session_capped` counts as a failed test even with no `error` field) and, via `latest_run`'s `previous_answer`, the prior run's answer to the same question for comparison. `latest_run` also returns `ok`/`total` (answered without `error` — NOT a judgement of correctness against `expected`, just "the chat API didn't fail"), computed from the already-fetched `results` so it's free; the Versions tab shows this next to the deployed version, with a "Run golden tests now" button for `RUNNABLE` agents (reuses the same `tests.manage`-gated run endpoint the Golden test cases tab uses).
- **Audit log** (`GET /api/audit`, `require_super` — super admins only, same gate as the Versions tab; page = `pAudit` in `frontend/src/main.js`, nav link only rendered for `S.me.is_super`): merges `deployments` and `golden_test_runs` across every agent into one newest-first feed, purely by reading what those two tables already record — no new writes, no schema change, no per-user "who ran this" tracking (neither table captures a human actor for a manual run or a webhook call, so don't claim one in the UI).
- Super admin is created once at startup from `SUPERADMIN_EMAIL` / `SUPERADMIN_USERNAME` / `SUPERADMIN_PASSWORD` (env only, local `.env`, never in git, never printed). Rotate by changing the password through the users API/DB.
- Voice agent: card + roadmap only. Plan: speech-to-text/text-to-speech provider, same knowledge as Bucky, hand-off to a person. Decide the provider before building.
- Run: `.venv/bin/uvicorn app.main:app --reload` (set `COOKIE_SECURE=0` for http://localhost) + `cd frontend && npm install && npm run dev` (Vite proxies `/api`). Prod: Docker builds `frontend/dist` and FastAPI serves it on the same origin; Caddy exposes `/`, `/assets/*`, `/api/*`.
- Tests: `tests/test_dashboard.py` (login, lockout, RBAC matrix, role change applies instantly, super admin protected, golden test case CRUD/RBAC/run/webhook).
- Frontend is plain ES modules + a hash router (`frontend/src/main.js`); all dynamic text goes through `esc()`. Keep it framework-free until it clearly hurts.

## Commands
```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env            # fill in secrets; .env is gitignored
.venv/bin/uvicorn app.main:app --reload
.venv/bin/python -m pytest      # must pass before every commit
```

## Layout
- `app/main.py` — dashboard FastAPI app: routers, CORS, access log, `/health`, serves `frontend/dist`.
- `app/db.py` — this app's own sqlite DB (users, golden tests/runs/results, deployments). NOT shared with the Okghumo chatbot repo.
- `app/users.py` / `app/perms.py` — login, sessions, RBAC, people management (see "Roles" above).
- `app/dashboard.py` / `app/data.py` — Home snapshot, agent list, static agent facts (`AGENTS`).
- `app/bucky.py` / `app/bucky_routes.py` — Bucky integration (see above).
- `app/okghumo.py` — Okghumo Vendor Assistant integration: read-only session summaries only so far
  (`OKGHUMO_API_URL` + `OKGHUMO_DASHBOARD_API_KEY`, same pattern as Bucky's dashboard key) -> Inbox / Results /
  Activity. No chat API wired up yet (needs `OKGHUMO_CHAT_API_KEY` once Okghumo builds one — see
  `OKGHUMO_INTEGRATION.md`'s Piece 2); `"okghumo"` stays out of `RUNNABLE` in `app/golden_tests.py` until then.
- `app/askbot.py` / `app/ask_knowledge.txt` / `app/anthropic_client.py` — Home "Ask" assistant.
- `app/golden_tests.py` — golden test cases, runs, and the chatbot deploy webhook.
- `app/logs.py` — `logs.event(log, "name", k=v)`; CR/LF escaped by a custom LogRecord. Never log message text, tokens, tool results. `LOG_LEVEL` env.
- `app/ratelimit.py` — in-memory sliding-window limiter, used for login lockout and the Ask assistant.
- Env: `ANTHROPIC_API_KEY`, `ASK_MODEL`, `JWT_SECRET`, `DB_PATH`, `SUPERADMIN_*`, `COOKIE_SECURE`, `CORS_ORIGINS`, `BUCKY_*`, `OKGHUMO_*`, `DEPLOY_WEBHOOK_SECRET` (see `.env.example`).

## Secrets
- `.env` / `.env.*` are gitignored (only `.env.example` is tracked). Never commit, print, or paste
  `ANTHROPIC_API_KEY`, `JWT_SECRET`, any Bucky key, or `DEPLOY_WEBHOOK_SECRET`; never hardcode them; never put them in URLs.
- `JWT_SECRET` must be a long random value in non-dev environments.

## Git workflow & pushing
- Repo: https://github.com/darsh-del/Dashboard-Bots.git · remote `origin`.
- Push as GitHub profile **`darsh-del`**. Work on `dev`; never push straight to `main`.
- Run tests before committing. Check `git status` for secrets before pushing.
