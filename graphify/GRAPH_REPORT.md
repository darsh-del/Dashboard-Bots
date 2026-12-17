# Graph Report - Dashboard-Bots  (2026-12-17)

## Corpus Check
- 30 files · ~25,241 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 368 nodes · 809 edges · 17 communities
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 28 edges (avg confidence: 0.54)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `da300ca8`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- esc
- test_dashboard.py
- golden_tests.py
- bucky_routes.py
- dashboard.py
- users.py
- logs.py
- data.py
- Connecting the Okghumo Vendor Assistant to the Agent Console dashboard
- Deploy webhook — what to send from the chatbot's CI/CD
- Server access & deployment — Dashboard-Bots on EC2
- package.json
- CLAUDE.md — Agent Console (Dashboard-Bots)
- Graphify — codebase knowledge graph

## God Nodes (most connected - your core abstractions)
1. `esc()` - 38 edges
2. `api()` - 27 edges
3. `run()` - 25 edges
4. `login()` - 24 edges
5. `call()` - 20 edges
6. `pill()` - 19 edges
7. `api_deploy_webhook()` - 14 edges
8. `can()` - 14 edges
9. `notice()` - 14 edges
10. `ago()` - 13 edges

## Surprising Connections (you probably didn't know these)
- `fake_ai()` --indirect_call--> `get_client()`  [INFERRED]
  tests/test_dashboard.py → app/anthropic_client.py
- `test_password_not_stored_plain()` --calls--> `run()`  [EXTRACTED]
  tests/test_dashboard.py → app/db.py
- `seed()` --calls--> `run()`  [EXTRACTED]
  tests/test_dashboard.py → app/db.py
- `test_deploy_webhook_is_idempotent_and_takes_a_branch()` --calls--> `run()`  [EXTRACTED]
  tests/test_dashboard.py → app/db.py
- `seed()` --calls--> `ensure_superadmin()`  [EXTRACTED]
  tests/test_dashboard.py → app/users.py

## Import Cycles
- None detected.

## Communities (17 total, 0 thin omitted)

### Community 0 - "esc"
Cohesion: 0.13
Nodes (54): ago(), api(), can(), drawer(), errNotice(), esc(), inr(), md() (+46 more)

### Community 1 - "test_dashboard.py"
Cohesion: 0.08
Nodes (49): _admin(), bk(), client(), fake_ai(), fake_bucky(), fake_okghumo(), FakeAnthropic, login() (+41 more)

### Community 2 - "golden_tests.py"
Cohesion: 0.11
Nodes (38): connect(), This app's OWN sqlite DB: dashboard logins, golden test cases/runs/results,…, run(), _agent(), api_audit(), api_create(), api_delete(), api_deploy_webhook() (+30 more)

### Community 3 - "bucky_routes.py"
Cohesion: 0.14
Nodes (33): call(), configured(), _detail(), Server-side client for the Bucky chatbot (Bucketlistt's WhatsApp bot). Browser…, key = 'dashboard' | 'admin' | 'chat' | None (public, e.g. /api/health).…, Session summaries ended in the last `days` days. Cached 60 s (Bucky loads its…, ActiveIn, add_offer() (+25 more)

### Community 4 - "dashboard.py"
Cohesion: 0.09
Nodes (30): get_client(), Anthropic, Thin Anthropic client factory, used as a FastAPI dependency so tests can…, ask(), AskIn, Msg, Anthropic, BaseModel (+22 more)

### Community 5 - "users.py"
Cohesion: 0.11
Nodes (31): event(), perms_for(), Dashboard RBAC (people who log into the console). Separate from app/rbac.py,…, check_pw(), create_user(), current(), ensure_superadmin(), hash_pw() (+23 more)

### Community 6 - "logs.py"
Cohesion: 0.10
Nodes (22): esc(), kv(), mask_id(), mask_phone(), Logging for the whole app: structured `event=name key=value` lines, safe…, Make any string single-line and printable: CR/LF/TAB and other control…, Vendor / session / task owner ids: keep just enough to correlate (first 2 +…, `a=1 b="two words"`: values escaped, strings with spaces/quotes JSON-quoted.… (+14 more)

### Community 7 - "data.py"
Cohesion: 0.15
Nodes (18): Aggregates only. Rebuilt per question (summaries are cached 60 s in…, snapshot(), activity(), chats(), conversation(), conversations(), _day(), _handoff() (+10 more)

### Community 8 - "Connecting the Okghumo Vendor Assistant to the Agent Console dashboard"
Cohesion: 0.14
Nodes (13): Connecting the Okghumo Vendor Assistant to the Agent Console dashboard, Credential / env var naming (proposed, mirrors Bucky's pattern), No PII beyond what's listed above, Open questions (need an answer from you before Piece 2/3 can be built on our side), Piece 1 — Deploy webhook (already built, your side has nothing to write), Piece 2 — Chat API (for golden tests and the Test tab), Piece 3 — Session summaries (for Inbox / Results / Activity), The question only you can answer: multi-vendor scope (+5 more)

### Community 9 - "Deploy webhook — what to send from the chatbot's CI/CD"
Cohesion: 0.15
Nodes (12): Deploy webhook — what to send from the chatbot's CI/CD, Example (GitHub Actions), Idempotency, If you're adding a new agent later, If your server can run any branch, Request body, Responses, The call (+4 more)

### Community 10 - "Server access & deployment — Dashboard-Bots on EC2"
Cohesion: 0.18
Nodes (10): Admin accounts, AWS account, CI/CD (already set up — see `.github/workflows/deploy.yml`), Debugging, Live URL, Manual redeploy (if you ever need to bypass CI/CD), Server access & deployment — Dashboard-Bots on EC2, SSH in (+2 more)

### Community 11 - "package.json"
Cohesion: 0.20
Nodes (9): devDependencies, vite, name, private, scripts, build, dev, type (+1 more)

### Community 12 - "CLAUDE.md — Agent Console (Dashboard-Bots)"
Cohesion: 0.22
Nodes (8): CLAUDE.md — Agent Console (Dashboard-Bots), Commands, Deployment & server access, Git workflow & pushing, Graphify: run it EVERY time you change code, Layout, Secrets, What we are building

### Community 13 - "Graphify — codebase knowledge graph"
Cohesion: 0.29
Nodes (6): Contents, Graphify — codebase knowledge graph, Notes, Query the graph, Refresh after code changes (no LLM, no API cost), Tool location

## Knowledge Gaps
- **52 isolated node(s):** `name`, `private`, `type`, `dev`, `build` (+47 more)
  These have ≤1 connection - possible missing edges or undocumented components.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `run()` connect `golden_tests.py` to `test_dashboard.py`, `users.py`?**
  _High betweenness centrality (0.046) - this node is a cross-community bridge._
- **Why does `event()` connect `users.py` to `golden_tests.py`, `bucky_routes.py`, `dashboard.py`, `logs.py`, `data.py`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Why does `call()` connect `bucky_routes.py` to `golden_tests.py`, `users.py`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **What connects `name`, `private`, `type` to the rest of the system?**
  _52 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `esc` be split into smaller, more focused modules?**
  _Cohesion score 0.13325540619520748 - nodes in this community are weakly interconnected._
- **Should `test_dashboard.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08295625942684766 - nodes in this community are weakly interconnected._
- **Should `golden_tests.py` be split into smaller, more focused modules?**
  _Cohesion score 0.11282051282051282 - nodes in this community are weakly interconnected._