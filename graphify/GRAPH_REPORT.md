# Graph Report - Dashboard-Bots  (2026-12-17)

## Corpus Check
- 28 files · ~22,108 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 338 nodes · 758 edges · 16 communities
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 26 edges (avg confidence: 0.55)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `3b94629c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- esc
- test_dashboard.py
- data.py
- golden_tests.py
- bucky_routes.py
- users.py
- logs.py
- dashboard.py
- Deploy webhook — what to send from the chatbot's CI/CD
- Server access & deployment — Dashboard-Bots on EC2
- package.json
- CLAUDE.md — Agent Console (Dashboard-Bots)
- Graphify — codebase knowledge graph

## God Nodes (most connected - your core abstractions)
1. `esc()` - 37 edges
2. `api()` - 26 edges
3. `run()` - 24 edges
4. `login()` - 21 edges
5. `call()` - 20 edges
6. `pill()` - 19 edges
7. `api_deploy_webhook()` - 14 edges
8. `notice()` - 14 edges
9. `pFeedback()` - 13 edges
10. `_admin()` - 13 edges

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

## Communities (16 total, 0 thin omitted)

### Community 0 - "esc"
Cohesion: 0.14
Nodes (52): ago(), api(), can(), drawer(), errNotice(), esc(), inr(), md() (+44 more)

### Community 1 - "test_dashboard.py"
Cohesion: 0.09
Nodes (45): _admin(), bk(), client(), fake_ai(), fake_bucky(), FakeAnthropic, login(), make_user() (+37 more)

### Community 2 - "data.py"
Cohesion: 0.09
Nodes (32): get_client(), Anthropic, Thin Anthropic client factory, used as a FastAPI dependency so tests can…, ask(), AskIn, Msg, Anthropic, BaseModel (+24 more)

### Community 3 - "golden_tests.py"
Cohesion: 0.12
Nodes (35): connect(), This app's OWN sqlite DB: dashboard logins, golden test cases/runs/results,…, run(), _agent(), api_create(), api_delete(), api_deploy_webhook(), api_deployment() (+27 more)

### Community 4 - "bucky_routes.py"
Cohesion: 0.15
Nodes (31): call(), configured(), _detail(), Server-side client for the Bucky chatbot (Bucketlistt's WhatsApp bot). Browser…, key = 'dashboard' | 'admin' | 'chat' | None (public, e.g. /api/health).…, ActiveIn, add_offer(), agent_detail() (+23 more)

### Community 5 - "users.py"
Cohesion: 0.11
Nodes (31): event(), perms_for(), Dashboard RBAC (people who log into the console). Separate from app/rbac.py,…, check_pw(), create_user(), current(), ensure_superadmin(), hash_pw() (+23 more)

### Community 6 - "logs.py"
Cohesion: 0.10
Nodes (22): esc(), kv(), mask_id(), mask_phone(), Logging for the whole app: structured `event=name key=value` lines, safe…, Make any string single-line and printable: CR/LF/TAB and other control…, Vendor / session / task owner ids: keep just enough to correlate (first 2 +…, `a=1 b="two words"`: values escaped, strings with spaces/quotes JSON-quoted.… (+14 more)

### Community 7 - "dashboard.py"
Cohesion: 0.25
Nodes (13): activity(), agents(), bucky_status(), campaigns(), conversation(), conversations(), knowledge(), get (+5 more)

### Community 8 - "Deploy webhook — what to send from the chatbot's CI/CD"
Cohesion: 0.15
Nodes (12): Deploy webhook — what to send from the chatbot's CI/CD, Example (GitHub Actions), Idempotency, If you're adding a new agent later, If your server can run any branch, Request body, Responses, The call (+4 more)

### Community 9 - "Server access & deployment — Dashboard-Bots on EC2"
Cohesion: 0.18
Nodes (10): Admin accounts, AWS account, CI/CD (already set up — see `.github/workflows/deploy.yml`), Debugging, Live URL, Manual redeploy (if you ever need to bypass CI/CD), Server access & deployment — Dashboard-Bots on EC2, SSH in (+2 more)

### Community 10 - "package.json"
Cohesion: 0.20
Nodes (9): devDependencies, vite, name, private, scripts, build, dev, type (+1 more)

### Community 11 - "CLAUDE.md — Agent Console (Dashboard-Bots)"
Cohesion: 0.22
Nodes (8): CLAUDE.md — Agent Console (Dashboard-Bots), Commands, Deployment & server access, Git workflow & pushing, Graphify: run it EVERY time you change code, Layout, Secrets, What we are building

### Community 12 - "Graphify — codebase knowledge graph"
Cohesion: 0.29
Nodes (6): Contents, Graphify — codebase knowledge graph, Notes, Query the graph, Refresh after code changes (no LLM, no API cost), Tool location

## Knowledge Gaps
- **42 isolated node(s):** `name`, `private`, `type`, `dev`, `build` (+37 more)
  These have ≤1 connection - possible missing edges or undocumented components.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `run()` connect `golden_tests.py` to `test_dashboard.py`, `users.py`?**
  _High betweenness centrality (0.048) - this node is a cross-community bridge._
- **Why does `call()` connect `bucky_routes.py` to `data.py`, `golden_tests.py`, `users.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Why does `event()` connect `users.py` to `data.py`, `golden_tests.py`, `bucky_routes.py`, `logs.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **What connects `name`, `private`, `type` to the rest of the system?**
  _42 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `esc` be split into smaller, more focused modules?**
  _Cohesion score 0.13659147869674185 - nodes in this community are weakly interconnected._
- **Should `test_dashboard.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08687943262411348 - nodes in this community are weakly interconnected._
- **Should `data.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08708708708708708 - nodes in this community are weakly interconnected._