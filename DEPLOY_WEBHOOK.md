# Deploy webhook — what to send from the chatbot's CI/CD

This is for whoever owns the chatbot's deploy pipeline (Bucky today; any other agent later). It documents the
**one** call your deploy process needs to make to the Agent Console dashboard after a deploy finishes. You do
not need dashboard credentials, a login, or any Bucky API key for this — it is a separate shared secret. (The
dashboard itself does need a working Bucky chat key on its side — `BUCKY_CHAT_API_KEY` — to run step 2 below;
that's the dashboard owner's problem, not yours, but if golden tests keep coming back 503 "not connected", that's why.)

It doesn't matter whether the call comes from a CI/CD pipeline or a script run by hand on the deploy server
right after a manual deploy — the endpoint only checks the secret header, not who's calling. If your releases
are deployed by hand today rather than through CI, call this as the last step of that manual process instead.

## What it's for

Two things happen, in this order, every time you call it:

1. **The dashboard records the version you just deployed.** Staff see it on the agent's **Versions** tab
   ("Deployed code: v1.4.2 · a1b2c3d4e5f6 · 3 minutes ago"). This always happens if the secret is right, with
   no other precondition.
2. **The dashboard re-runs its saved "golden" test questions against your live chat API** and shows the
   questions + fresh answers to staff, so they can eyeball whether the deploy broke anything a customer would
   notice. This only happens if (a) the agent has a live chat API wired up in the dashboard (Bucky does;
   Okghumo doesn't yet) and (b) at least one golden test case exists for it. **It never blocks or fails the
   webhook call** — if a test question errors out, that shows up as an error on that one result, not as a
   failure of your deploy hook.

So: call this once, right after your deploy finishes and the new code is actually serving traffic (not before —
see "Timing" below).

## The call

```
POST https://<dashboard-host>/api/webhooks/deploy/bucky
X-Webhook-Secret: <DEPLOY_WEBHOOK_SECRET>
Content-Type: application/json

{
  "version": "1.4.2",
  "branch": "main",
  "commit_sha": "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0",
  "notes": "Add bungee office location to knowledge base"
}
```

Note on that last example: if "bungee office location" lives in a knowledge-base *file* that's edited and
published separately from a code deploy, sending the webhook at deploy time doesn't reflect that change — the
golden-test run only sees what's actually live right now. If your knowledge base / persona / offers can change
independently of a code deploy, and you want staff to see fresh answers after one of those changes too, call
this same webhook again after publishing it — more than `REPEAT_WINDOW_S` (2 minutes) after the matching deploy
call, it's treated as a deliberate re-check and runs the tests again even with the same `version`/`commit_sha`
(see "Idempotency" below).

- The URL's last path segment is the agent id. Use `bucky` for the WhatsApp bot. (There's no other live agent
  to deploy yet — don't guess a different id.)
- `X-Webhook-Secret` must equal `DEPLOY_WEBHOOK_SECRET` exactly (byte-for-byte, it's compared with a
  constant-time check). Get the actual value from whoever administers the dashboard's `.env` / deploy secrets —
  **never commit it, never put it in a URL, never log it**. Store it as a CI secret, not a plain pipeline
  variable.
- No session cookie, no login, no Bucky API key. This is a different, narrower credential than any of those.

### Request body

| Field        | Required | Type   | Limit        | Notes |
|--------------|----------|--------|--------------|-------|
| `version`    | **yes**  | string | 1–100 chars  | Whatever you call a release: a semver tag (`1.4.2`), a short git SHA, a CI build number. If your server can run any branch (not just `main`), see "If your server can run any branch" below for what to put here. Shown as-is on the Versions tab, prefixed with `v`. |
| `branch`     | no       | string | ≤100 chars   | Optional; shown as its own pill next to the version on the Versions tab. Added specifically so you don't have to cram `branch@commit` into `version`. |
| `commit_sha` | no       | string | ≤100 chars   | Full or short SHA, if you have one. Shown truncated. |
| `notes`      | no       | string | ≤500 chars   | One line is plenty — e.g. the PR title or a one-line changelog. **Free text shown verbatim to dashboard staff; don't put anything sensitive in it.** |

An unrecognized extra field in the body is silently ignored, not rejected — you won't get a `422` for sending
something we don't (yet) have a column for.

#### If your server can run any branch

This endpoint has no idea what "the main branch" means for you — it just records whatever you send. If a
non-`main` branch can be live in production (a hand-built release, a hotfix branch, etc.), **don't rely on your
repo's git state to know what's actually running** — a deploy script, a rollback, or another process overwriting
the image can all leave git and the live service disagreeing. Read the running service's own account of itself
(e.g. a `/health` endpoint that reports its own build's commit/branch, baked in at build time) and send *that*,
not whatever the deploy script's working directory happens to show. There's no ordering assumption on `version`
either — a rollback or a branch switch just shows up as "the current one," there's no "older version" check.

### What NOT to send

- **No secrets.** Not the Bucky API keys, not database credentials, not internal URLs that aren't meant for
  staff eyes — `notes` is rendered as plain text on a page people will screenshot and share.
- **No customer data.** Nothing from a real conversation, no phone numbers, no names. This endpoint has nothing
  to do with customer chats; it is purely "a deploy happened, here's its label."
- **No huge payloads.** The field limits above are enforced (422 if you go over) — don't try to cram a full
  changelog or diff into `notes`.
- **Don't retry blindly forever on every response.** See "Responses" below for which codes are worth retrying —
  but note the idempotency behavior right below: a retry within 2 minutes of the same version is now explicitly
  safe and expected, not just "harmless."
- **Testing against production is still a bad idea**, but this is meant to be called by an ordinary deploy
  process, whether that's CI/CD or a script run by hand on your server — see the note at the top of this
  document. If you want to test the call itself without touching production, ask for a short-lived test value
  of `DEPLOY_WEBHOOK_SECRET` or a staging dashboard URL.

## Responses

| Status | Meaning | What to do |
|--------|---------|------------|
| `202`  | Recorded. Body is `{"deployment": {...}, "golden_tests": {...} \| null, "repeat": bool}`. | Nothing — this always returns immediately, before the golden tests run. `golden_tests` is `null` (no live chat API or no test cases yet), `{"status": "running"}` (just kicked off in the background — check the dashboard's Golden test cases tab a bit later for results, there's no separate "is it done" endpoint yet), or the previous run's full result (`repeat: true`, see "Idempotency"). |
| `401`  | Wrong secret. | Fix the secret in your CI config. Retrying with the same value will keep failing — this is a config error, not a transient one. |
| `404`  | Unknown agent id in the URL. | Check the id (`bucky` is the only live one right now) — this isn't created on the fly. |
| `422`  | Bad body (missing `version`, or a field over its length limit). | Fix the payload. Don't retry unchanged. |
| `503`  | The dashboard doesn't have `DEPLOY_WEBHOOK_SECRET` configured at all. | Tell the dashboard owner — this means the feature isn't switched on there yet, not that you're doing anything wrong. |

A timeout, connection error, or `5xx` from the dashboard is the case worth retrying — and per "Idempotency"
below, retrying with the exact same `version`+`commit_sha` within 2 minutes is explicitly safe: it won't
duplicate the deployment row or re-run the golden tests a second time.

### Idempotency

A call with the same `version` **and** `commit_sha` as the immediately-previous call for that agent, made
within 2 minutes of it, is treated as a retry of that same call: no new row in the dashboard's deployment
history, and golden tests are not re-run — you get back the same `golden_tests` result as the first call. This
is specifically to make "my CI step timed out, did it actually land?" safe to retry without doubling up on test
chats or cluttering the Versions tab. Outside that 2-minute window, the same `version`+`commit_sha` is treated
as a fresh, deliberate call (e.g. you want golden tests re-run after a knowledge-base publish with no new code
deploy) and runs again normally.

## Timing

Call it **after** the new version is actually live and serving, not right when the deploy script starts. If you
call it before the new process is up (or before any dependency it needs, e.g. a vector search service, is back
up after a restart), the golden tests will record real but stale (pre-deploy) answers, or connection errors if
the service is still restarting. Poll your own health check in a retry loop right before this call, rather than
a single check — right after a restart it can take a few seconds before it answers at all.

The call itself is fast: recording the deployment is one local database write, so the `202` comes back right
away (this used to run the golden tests synchronously inside the request — it no longer does, see "Responses").
The golden tests then run in the background, one at a time, up to 60 seconds each — give **several minutes**
before you'd expect them to all be done, and expect that to grow as more test cases get added. Since the HTTP
call itself is now fast, a normal CI timeout (e.g. 30s) is plenty; you don't need a long `--max-time` for this
reason anymore, though keeping one is still sensible in case the dashboard itself is slow/down.

Make this step **non-blocking in your pipeline** anyway: a dashboard outage is not a reason to mark an
otherwise-good deploy as failed. Log the response but don't fail the job on it (e.g. GitHub Actions'
`continue-on-error: true`, or just don't `set -e` on this one curl).

## Example (GitHub Actions)

```yaml
- name: Notify dashboard of deploy
  continue-on-error: true   # a dashboard/notification problem should never fail a good deploy
  env:
    WEBHOOK_SECRET: ${{ secrets.DASHBOARD_DEPLOY_WEBHOOK_SECRET }}
    DASHBOARD_URL: ${{ vars.DASHBOARD_URL }}
    GIT_SHA: ${{ github.sha }}
    GIT_REF: ${{ github.ref_name }}
    COMMIT_MSG: ${{ github.event.head_commit.message }}
  run: |
    # Build the JSON body with jq, never by interpolating variables straight into the curl command —
    # a crafted commit message (quotes, backticks, `$(...)`, newlines) run through shell string
    # interpolation can execute arbitrary commands on the runner or just break the request.
    body=$(jq -n --arg v "$GIT_SHA" --arg b "$GIT_REF" --arg s "$GIT_SHA" --arg n "$COMMIT_MSG" \
      '{version: $v, branch: $b, commit_sha: $s, notes: ($n | split("\n")[0] | .[0:500])}')
    curl -sS --fail-with-body --max-time 600 -X POST "$DASHBOARD_URL/api/webhooks/deploy/bucky" \
      -H "X-Webhook-Secret: $WEBHOOK_SECRET" -H "Content-Type: application/json" -d "$body"
```

Notes on this example: `jq` builds the JSON safely from the environment (never substitute a variable directly
into the `-d` string); only the first line of the commit message is sent, truncated to 500 chars, since the
field is capped and `notes` is shown verbatim to dashboard staff; `--max-time 600` matches the "give it several
minutes" guidance above, scaled up further if the golden test list grows; `continue-on-error: true` plus not
piping through anything that would otherwise fail the job keeps a dashboard hiccup from failing a real deploy.

## What the golden test chats actually send, and how we grade them

Each golden test question is sent as its own single-turn chat to `POST /api/v2/chat`, using the partner chat
key only (never the admin or dashboard key): `channel: "whatsapp"`, one
`{"role": "user", "content": "<the question>"}` message, a brand-new `request_id` and a brand-new
`session_id: "partner-golden-<random hex>"` every single call — never reused across questions or runs, and
confirmed to use the exact prefix your skip-summary check matches (your earlier note that `partner-dashboard-
golden-` wouldn't match is now fixed on our side).

What we treat as a failed test (shown with a red error, not the answer):

- Any non-2xx response, or a request that times out (we allow 60s) or can't connect.
- A `200` response where `error` is non-null (we never show `reply` in that case, per your contract).
- `session_capped: true` (not a real answer to the question).

What we show but don't currently treat as a failure: `handoff: true` — we display it next to the answer along
with `handoff_reason`, since getting handed off might be the *correct* behavior for some questions (e.g. a
complaint-flavored golden question) and wrong for others; staff read it themselves rather than the dashboard
guessing pass/fail. We also now show the previous run's answer for each question next to the latest one, since
wording varies a little run to run.

Today these are single-turn only (no conversation history sent), run strictly one at a time (never in
parallel), and we don't tag questions by language or branch — happy to add either if useful, not built yet.
There's a manual "Run now" button on the Golden test cases tab for admins, for whenever you change the
knowledge base, persona or offers without a code deploy (those don't call this webhook).

## If you're adding a new agent later

The agent id in the URL must already exist in the dashboard's agent list (`app/data.py` `AGENTS`) — this
endpoint returns `404` for an unknown id, it won't create one. And the golden-test-run half only fires for
agents the dashboard has wired a real chat API call for (`RUNNABLE` in `app/golden_tests.py`) — ask the
dashboard owner to add yours there once your chat endpoint and its credential are ready.
