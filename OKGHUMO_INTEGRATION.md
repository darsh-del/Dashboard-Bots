# Connecting the Okghumo Vendor Assistant to the Agent Console dashboard

This is for whoever works on the Okghumo chatbot (repo `okghumo-ai-assitant`). The Agent Console dashboard
(this repo) is a separate, staff-facing app with its own database and its own deploy — it never touches your
code or your database. Today Okghumo is listed in the dashboard as a static card only: a hardcoded description,
tool list and persona blurb in `app/data.py`. **Nothing about it is live.** This doc says exactly what needs to
exist on your side, with what shape of data, for each piece of "live" to actually turn on. Nothing here is
required all at once — the three pieces below are independent and can land one at a time.

Bucky (Bucketlistt's WhatsApp bot, a different repo) already does all three. Everywhere below, "like Bucky's"
means "copy that contract" — `app/bucky.py` in this repo is the reference implementation of the dashboard side,
if you want to read real code instead of just this doc.

## The three pieces, independently

| # | Piece | Unlocks | Needs from you |
|---|-------|---------|-----------------|
| 1 | Deploy webhook | Versions tab (who deployed what, when) + auto-run of golden tests after a deploy | Nothing new to build — call an endpoint **we** already have. |
| 2 | Chat API | Golden test runs + the agent's "Test" tab (staff can send a live test question and see the real reply) | A new authenticated HTTP endpoint on your side: one chat turn in, one reply out. |
| 3 | Session summaries | Inbox / Results / Activity pages show real Okghumo conversations instead of nothing | A new authenticated **read-only** HTTP endpoint on your side: a list of past-session summaries. |

You can ship #1 alone and get the Versions tab working with zero new endpoints. #2 and #3 are the real
integration work, and they need a decision from you first (see "Open questions" below) before we can wire
either one up on the dashboard side.

---

## Piece 1 — Deploy webhook (already built, your side has nothing to write)

Full contract: **`DEPLOY_WEBHOOK.md`** in this repo. Short version: after every deploy, your CI/CD (or a manual
deploy script) does one `POST` to `https://<dashboard-host>/api/webhooks/deploy/okghumo` with a shared secret
header and a small JSON body (`version`, optional `branch`/`commit_sha`/`notes`). No login, no API key of
yours needed — it's a separate shared secret you'll get from whoever administers this dashboard's `.env`.

This already works for the `okghumo` agent id today (the endpoint is agent-generic) — it just records the
version. The second half of what it does (re-running golden test questions against your live chat API after a
deploy) only starts happening once Piece 2 below exists and the dashboard owner flips `okghumo` into
`RUNNABLE` in `app/golden_tests.py` — that's a one-line change on our side, not yours.

Read `DEPLOY_WEBHOOK.md` end to end before wiring this up — it covers idempotency (safe retries), timing
(call it *after* the new version is actually serving traffic), and a ready-to-copy GitHub Actions example.

---

## Piece 2 — Chat API (for golden tests and the Test tab)

### What we need

One HTTP endpoint we can call with a single user message and get back one reply, analogous to Bucky's
`POST /api/v2/chat`. Minimum viable contract:

**Request**
```
POST <your base URL>/chat
Authorization: Bearer <a key you issue us>
Content-Type: application/json

{
  "session_id": "partner-golden-<random>",   // we generate this, always a fresh one per call
  "request_id": "<random uuid>",             // we generate this, for your own dedup/logging
  "messages": [{"role": "user", "content": "<the test question>"}]
}
```

**Response (200)**
```json
{
  "reply": "<the assistant's answer as plain text>",
  "error": null,
  "handoff": false,
  "handoff_reason": null
}
```

| Field            | Type         | Meaning |
|------------------|--------------|---------|
| `reply`          | string\|null | The answer. `null` (and `error` set) if something went wrong but you still want a 200. |
| `error`          | string\|null | Non-null means "don't show `reply`, show this message as the failure instead" — used for things like "this question needs a signed-in vendor" that aren't HTTP-level failures. |
| `handoff`        | bool         | Did this question get handed off to a human / outside the bot's scope? Shown to staff next to the answer, not treated as a failure — some golden questions are *supposed* to hand off. |
| `handoff_reason` | string\|null | Free text, shown as-is if `handoff` is true. |

Non-2xx, a timeout (we'll allow up to 60s same as Bucky), or a connection failure all count as a failed test —
you don't need a special "ok" status code, just respond within 2xx for a normal answer.

### The question only you can answer: which vendor's data does a test question see?

Okghumo's assistant is explicitly **per-vendor** — "each vendor sees only their own data" (per the existing
`app/data.py` description). A golden test question like "what were my sales last week?" is meaningless without
a vendor context. Before this can be wired up, you need to tell the dashboard owner:

- Is there a dedicated **test/dummy vendor account** we always test against (recommended — mirrors Bucky's
  `partner-golden-*` session prefix convention, which exists specifically so test traffic never pollutes real
  analytics)? If so, what credential or vendor-id scopes a call to it?
- Or does the key itself encode the vendor (i.e. one `OKGHUMO_CHAT_API_KEY` = one specific vendor, chosen by
  whoever sets up the dashboard's `.env`)?

Whichever you pick, the credential needs to be something that can live in this dashboard's server-side `.env`
(never sent to a browser) and that you're comfortable being used for repeated automated test questions — plan
for at least one call per golden test case, on every deploy plus whenever staff click "Run now."

### Credential / env var naming (proposed, mirrors Bucky's pattern)

```
OKGHUMO_API_URL=https://...
OKGHUMO_CHAT_API_KEY=...
```
Bucky uses `Authorization: Bearer <token>`; happy to match that or whatever's idiomatic for your service — just
needs to be a single static bearer-style credential the dashboard can hold server-side, not a login flow.

---

## Piece 3 — Session summaries (for Inbox / Results / Activity)

### What we need

A **read-only** endpoint, analogous to Bucky's `GET /api/admin/session-summaries`, that returns past
conversations as summaries — never raw chat transcripts. Shape we currently consume (Bucky's):

```json
{
  "summaries": [
    {
      "session_id": "wa-abc123",
      "ended_at": "2026-12-15T09:30:00Z",
      "user_info": {"name": "Priya"},
      "verified_phone": "9198XXXXXXX",
      "summary": "Asked about rafting prices in Rishikesh for a group of 6.",
      "topics": ["pricing", "rafting"],
      "questions_asked": ["how much for 6 people rafting"],
      "outcome": "resolved",
      "sentiment": "positive",
      "requires_followup": false,
      "had_unanswered_question": false,
      "handoff_reason": null,
      "tool_issues": [],
      "message_count": 8
    }
  ]
}
```

| Field                      | Required | Notes |
|----------------------------|----------|-------|
| `session_id`               | yes      | Used as the row id; we never invent our own. |
| `ended_at`                 | yes      | ISO 8601, used for "last N days" filtering and the Results time series. |
| `user_info.name`           | no       | First name only — we never show a full name or any other field from this object. |
| `verified_phone`           | no       | We mask everything except the last 2 digits before it's shown to staff — send it if you have it, don't invent it if you don't. |
| `summary`                  | yes      | One or two sentences, plain text. This *is* shown to staff, so it must already be scrubbed of anything you wouldn't want a dashboard screen to display. |
| `topics` / `questions_asked` | no     | Arrays of short strings; power the "top questions" chart on Results. Omit or send empty arrays if you don't track these. |
| `outcome`                  | no       | Free string (we bucket by whatever values show up — "resolved", "handed_off", etc.). |
| `sentiment`                 | no       | Free string, same deal. |
| `requires_followup` / `had_unanswered_question` | no | Booleans; drive the Inbox "open" vs "resolved" status and the Results unanswered-question %. |
| `handoff_reason`           | no       | Non-empty/non-"none" string means this session got escalated to a person. |
| `tool_issues`              | no       | Array of strings — anything that went wrong calling your own tools mid-conversation, shown to staff as a reliability signal. |
| `message_count`            | no       | Int, used for the "avg messages per chat" stat. |

A `since=<ISO timestamp>` query param, same as Bucky, lets us ask for "everything that ended after this time" —
we cache the result for 60s on our side regardless, so this doesn't need to be fast on every single call.

### The question only you can answer: multi-vendor scope

Is this one feed across **all** vendors, or does each vendor need its own key/scope? Okghumo staff presumably
want to see everything in one dashboard, but if there's no "see across all vendors" credential in your system
today, that's new work on your side, not just an endpoint to expose.

### No PII beyond what's listed above

Whatever you send here is cached in memory and rendered directly to dashboard staff. Full phone numbers, email
addresses, payment details, or full chat transcripts don't belong in this feed — summarize first, same as
Bucky does.

---

## Open questions (need an answer from you before Piece 2/3 can be built on our side)

1. **Test vendor / vendor scoping for golden tests** (Piece 2) — dedicated test account, or does the API key
   itself pick the vendor?
2. **Multi-vendor scope for session summaries** (Piece 3) — one feed for all vendors, or per-vendor?
3. **Auth scheme** — bearer token like Bucky, or something else your service already uses?
4. **Rate limits** — Bucky's partner chat key is capped at 120/min on their side; tell us your number so we
   don't trip it (today's only caller would be golden test runs — one call per test case per deploy/manual run).
5. **Pagination** — Bucky doesn't paginate session-summaries yet (loads everything matching `since` in one
   response); fine for now, but flag if your volume means this needs a `limit`/`cursor` from day one.

## What happens on our side once you have answers

Once Piece 2's endpoint and credential exist: add `OKGHUMO_API_URL` / `OKGHUMO_CHAT_API_KEY` to this
dashboard's `.env`, add an `okghumo.call(...)` client module mirroring `app/bucky.py`, and add `"okghumo"` to
`RUNNABLE` in `app/golden_tests.py`. Once Piece 3's endpoint exists: add an `okghumo.summaries(...)` client
function and add `"okghumo"` to `SCOPES` in `app/data.py`, then extend the row-shaping helpers there
(`_row`, `conversations`, `results`, `activity`) to merge Okghumo rows in alongside Bucky's. None of that is
your work to do — it's listed here so you know what unblocks once your endpoints exist.
