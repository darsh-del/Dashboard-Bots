# Graph Report - Dashboard-Bots  (2026-12-17)

## Corpus Check
- 28 files · ~22,763 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 343 nodes · 776 edges · 16 communities
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 27 edges (avg confidence: 0.54)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `f1861d09`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- esc
- askbot.py
- test_dashboard.py
- users.py
- golden_tests.py
- bucky_routes.py
- data.py
- dashboard.py
- Deploy webhook — what to send from the chatbot's CI/CD
- Server access & deployment — Dashboard-Bots on EC2
- package.json
- CLAUDE.md — Agent Console (Dashboard-Bots)
- Graphify — codebase knowledge graph

## God Nodes (most connected - your core abstractions)
1. `esc()` - 38 edges
2. `api()` - 27 edges
3. `run()` - 25 edges
4. `login()` - 22 edges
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
- `test_deploy_webhook_is_idempotent_and_takes_a_branch()` --calls--> `run()`  [EXTRACTED]
  tests/test_dashboard.py → app/db.py
- `seed()` --calls--> `run()`  [EXTRACTED]
  tests/test_dashboard.py → app/db.py
- `seed()` --calls--> `ensure_superadmin()`  [EXTRACTED]
  tests/test_dashboard.py → app/users.py

## Import Cycles
- None detected.

## Communities (16 total, 0 thin omitted)

### Community 0 - "esc"
Cohesion: 0.13
Nodes (54): ago(), api(), can(), drawer(), errNotice(), esc(), inr(), md() (+46 more)

### Community 1 - "askbot.py"
Cohesion: 0.06
Nodes (39): get_client(), Anthropic, Thin Anthropic client factory, used as a FastAPI dependency so tests can…, ask(), AskIn, Msg, Anthropic, BaseModel (+31 more)

### Community 2 - "test_dashboard.py"
Cohesion: 0.11
Nodes (39): _admin(), client(), fake_ai(), FakeAnthropic, login(), make_user(), q(), Deployment history (Versions tab) is hidden from plain `admin` too, not just… (+31 more)

### Community 3 - "users.py"
Cohesion: 0.09
Nodes (38): connect(), This app's OWN sqlite DB: dashboard logins, golden test cases/runs/results,…, run(), perms_for(), Dashboard RBAC (people who log into the console). Separate from app/rbac.py,…, check_pw(), create_user(), current() (+30 more)

### Community 4 - "golden_tests.py"
Cohesion: 0.12
Nodes (35): _agent(), api_audit(), api_create(), api_delete(), api_deploy_webhook(), api_deployment(), api_latest(), api_list() (+27 more)

### Community 5 - "bucky_routes.py"
Cohesion: 0.13
Nodes (33): call(), configured(), _detail(), Server-side client for the Bucky chatbot (Bucketlistt's WhatsApp bot). Browser…, key = 'dashboard' | 'admin' | 'chat' | None (public, e.g. /api/health).…, ActiveIn, add_offer(), agent_detail() (+25 more)

### Community 6 - "data.py"
Cohesion: 0.21
Nodes (15): Aggregates only. Rebuilt per question (summaries are cached 60 s in…, snapshot(), Session summaries ended in the last `days` days. Cached 60 s (Bucky loads its…, summaries(), activity(), chats(), conversation(), conversations() (+7 more)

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

- **Why does `run()` connect `users.py` to `test_dashboard.py`, `golden_tests.py`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
- **Why does `call()` connect `bucky_routes.py` to `golden_tests.py`, `data.py`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Why does `event()` connect `golden_tests.py` to `askbot.py`, `users.py`, `bucky_routes.py`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **What connects `name`, `private`, `type` to the rest of the system?**
  _42 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `esc` be split into smaller, more focused modules?**
  _Cohesion score 0.13325540619520748 - nodes in this community are weakly interconnected._
- **Should `askbot.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06183574879227053 - nodes in this community are weakly interconnected._
- **Should `test_dashboard.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10569105691056911 - nodes in this community are weakly interconnected._