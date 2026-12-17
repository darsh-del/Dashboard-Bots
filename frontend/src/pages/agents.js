// Agents: the list, and one page per agent with tabs. To add a tab, add one entry to TABS and one function.
import { $, esc, can, api, pill, inr, rangeBar, notice, errNotice, ago, drawer, S } from '../lib.js'

export async function pAgents(el, _route, days = 7) {
  const [s, agents] = await Promise.all([api(`/stats?days=${days}`), api('/agents')])
  const k = (v, l) => `<div class="kpi"><b>${v}</b><span>${l}</span></div>`
  el.innerHTML = `<div class="row between"><div class="row"><span class="mute">Numbers you track (Bucky)</span>${rangeBar(days)}</div></div>
    ${s.note ? `<p class="err">${esc(s.note)}</p>` : ''}<div class="kpis">${k(`${s.agents_live} of ${s.agents_total}`, 'Agents live')}${k(s.conversations, 'Conversations')}${k(s.handled_pct == null ? '—' : s.handled_pct + '%', 'Handled without a person')}${k(s.cost == null ? '—' : inr(s.cost), 'Cost')}${k(s.handoffs, 'Passed to a person')}${k(s.first_reply_s == null ? '—' : s.first_reply_s + 's', 'Time to first reply')}</div>
    <div class="grid">${agents.map((a) => `<a class="card agent" href="#/agents/${esc(a.id)}"><div class="row"><span class="av" style="width:48px;height:48px">${a.kind === 'voice' ? '☎' : '✦'}</span><div><b style="font-size:17px">${esc(a.name)}</b><div class="row"><span class="pill">${esc(a.company)}</span>${a.channels.map((c) => `<span class="pill">${esc(c)}</span>`).join('')}</div></div></div>
      <p class="mute">${esc(a.description)}</p><hr style="border:0;border-top:1px solid var(--line)"><div class="mute">Last 7 days</div><b style="font-size:24px">${a.chats_7d}</b> <span class="mute">chats</span>
      <div class="mute">Next: ${esc(a.next)} →</div><div class="row between" style="margin-top:12px">${pill(a.status)}<span class="btn ghost">Open</span></div></a>`).join('')}</div>`
  $('#rng').onclick = (e) => e.target.dataset.d && pAgents(el, _route, +e.target.dataset.d)
}

// ---------- one agent ----------
const TABS = [['overview', 'Overview', tOverview], ['who', 'Who it is', tWho], ['says', 'What it says', tSays], ['knows', 'What it knows', tKnows],
  ['can', 'What it can do', tCan], ['answers', 'Where it answers', tAnswers], ['tests', 'Golden test cases', tGoldenTests], ['test', 'Test', tTest], ['versions', 'Versions', tVersions]]

export async function pAgent(el, route) {
  const [, id, tab = 'overview'] = route.split('/')
  let d
  try { d = await api('/agents/' + encodeURIComponent(id)) } catch (e) { el.innerHTML = errNotice(e); return }
  const visible = TABS.filter(([k]) => k !== 'versions' || S.me.is_super)  // Versions: super admins only
  const cur = visible.find((t) => t[0] === tab) || visible[0]
  const live = d.status === 'live'
  el.innerHTML = `<div class="row" style="margin-bottom:6px"><span class="av" style="width:44px;height:44px">${d.kind === 'voice' ? '☎' : '✦'}</span><div><b style="font-size:20px">${esc(d.name)}</b><div class="row">${pill(d.status, live ? 'Live' : d.status === 'building' ? 'In build' : d.status)}<span class="pill">${esc(d.company)}</span></div></div></div>
    <nav class="tabs">${visible.map(([k, l]) => `<a href="#/agents/${esc(id)}/${k}" class="${k === cur[0] ? 'on' : ''}">${l}</a>`).join('')}</nav><div id="tab" style="margin-top:20px"><p class="mute">Loading…</p></div>`
  try { await cur[2]($('#tab'), d, id) } catch (e) { $('#tab').innerHTML = errNotice(e) }
}

const list = (a) => (a || []).map((x) => `<li>${esc(x)}</li>`).join('')
const card = (title, inner) => `<div class="card"><b>${esc(title)}</b><div style="margin-top:8px">${inner}</div></div>`

async function tOverview(el, d, id, days = 30) {
  const s = id === 'bucky' ? await api(`/stats?days=${days}`) : null
  const k = (v, l) => `<div class="kpi"><b>${v}</b><span>${l}</span></div>`
  const done = d.live.setup.filter((x) => x.done).length, total = d.live.setup.length
  const banner = d.live.connected ? `<b>${esc(d.name)} is live${d.live.health ? ` · model ${esc(d.live.health.model)}` : ''}</b><div class="mute">Answering customers. Pausing it or changing channels is done on the Bucky side.</div>`
    : d.status === 'building' ? `<b>Still being built</b><div class="mute">${esc(d.description)}</div>` : `<b>Not connected to this console</b><div class="mute">Finish the steps below to see live data.</div>`
  el.innerHTML = `<div class="card" style="margin-bottom:18px">${banner}</div>
    ${s ? `<div class="row" style="margin-bottom:6px"><span class="mute">Numbers you track</span>${rangeBar(days, [[7, '7 days'], [14, '14 days'], [30, '30 days'], [90, '90 days']])}</div>${s.note ? `<p class="err">${esc(s.note)}</p>` : ''}
      <div class="kpis" style="grid-template-columns:repeat(4,1fr)">${k(s.conversations, 'Chats')}${k(s.handled_pct == null ? '—' : s.handled_pct + '%', 'Handled on its own')}${k(s.handoffs, 'Passed to a person')}${k(s.first_reply_s == null ? '—' : s.first_reply_s + 's', 'Time to first reply')}</div>` : ''}
    <div class="grid" style="grid-template-columns:2fr 1fr"><div class="card"><div class="row between"><b>${done === total ? 'All set up' : `What's left (${done} of ${total} done)`}</b><span class="mute">${total ? Math.round((100 * done) / total) : 0}%</span></div><div class="bar"><i style="width:${total ? (100 * done) / total : 0}%"></i></div>
      ${d.live.setup.map((x) => `<div class="step ${x.done ? 'ok' : ''}"><span class="tick">${x.done ? '✓' : '○'}</span><div><div>${esc(x.label)}</div>${x.done ? '' : `<div class="mute">${esc(x.hint)}</div>`}</div></div>`).join('')}</div>
      ${card('Where people can reach it', d.channels.map((c) => `<div class="row between" style="padding:6px 0"><span>${esc(c)}</span>${d.live.channels && c in d.live.channels ? pill(d.live.channels[c] ? 'live' : 'draft', d.live.channels[c] ? `${d.live.channels[c]} chats (30d)` : 'no chats seen') : pill('draft', 'not tracked')}</div>`).join(''))}</div>`
  $('#rng') && ($('#rng').onclick = (e) => e.target.dataset.d && tOverview(el, d, id, +e.target.dataset.d))
}

function tWho(el, d) {
  const p = d.profile
  el.innerHTML = `<div class="grid" style="grid-template-columns:1fr 1fr">${card('What it is for', `<p style="margin:0">${esc(p.job)}</p>`)}${card('How it behaves', `<ul>${list(p.style)}</ul>`)}${card('Limits', `<ul>${list(p.limits)}</ul>`)}
    ${card('Details', `<div class="kv"><span>Name</span><b>${esc(d.name)}</b><span>Company</span><b>${esc(d.company)}</b><span>Channels</span><b>${esc(d.channels.join(', '))}</b>${d.live.health ? `<span>Model</span><b>${esc(d.live.health.model)}</b>` : ''}</div>`)}</div>
    ${notice('Read-only here', "This page describes the agent from its documentation. Bucky doesn't have an API for editing its name or purpose, and its instructions change only through reviewed feedback drafts (see Bucky feedback).")}`
}

async function tSays(el, d, id) {
  if (id !== 'bucky') { el.innerHTML = notice('Nothing to show yet', 'This agent has no instruction history connected to the console.'); return }
  if (!can('feedback.view')) { el.innerHTML = notice('Admins only', 'Bucky\'s instructions are visible to admins.'); return }
  const [prompts, st] = await Promise.all([api('/bucky-feedback/prompts'), api('/bucky-feedback/stats')])
  el.innerHTML = `<div class="row between" style="margin-bottom:12px"><p class="mute" style="margin:0">Bucky's instructions are three prompts: its persona, its WhatsApp style and its knowledge base. They change only when a reviewer approves a draft.</p><a class="btn" href="#/bucky-feedback">${st.pending_drafts ? `Review ${st.pending_drafts} pending` : 'Open feedback'}</a></div>
    <div class="card" style="padding:0;overflow:auto"><table><tr><th>Prompt</th><th>Live version</th><th>Source</th><th>Last changed</th><th>Earlier versions</th></tr>${prompts.map((p) => `<tr><td><b>${esc(p.name)}</b></td><td>${p.live ? 'v' + esc(p.live.version) : '—'}</td><td>${esc(p.live?.source || '—')}</td><td>${p.live ? `${esc(p.live.updated_by || '')} · ${ago(p.live.updated_at)}` : '—'}</td><td>${(p.history || []).length}</td></tr>`).join('')}</table></div>
    ${notice("Why you can't read the text here", "Bucky's API shows versions and diffs of proposed changes, not the full prompt text. This is deliberate: it stops anyone free-typing new instructions into a live bot.")}`
}

function tKnows(el, d) {
  el.innerHTML = `<div class="grid">${d.knows.map((x) => card(x.name, `<span class="mute">${esc(x.what)}</span>`)).join('')}</div>
    ${d.id === 'bucky' ? notice('Live list of sources: not available yet', "Bucky doesn't expose what's inside its knowledge base (a “knowledge sources” endpoint is on its plan). When it ships this tab can list pages and counts and trigger a re-index.") : ''}`
}

function tCan(el, d) {
  const tone = { 'read-only': 'live', action: 'planned', 'never loaded': 'draft' }
  el.innerHTML = d.tools.length ? `<p class="mute" style="margin-top:0">What this agent is allowed to do. Tools marked “never loaded” are not available to it at all, so no request can make it use them.</p>${`<div class="card" style="padding:0;overflow:auto"><table><tr><th>Tool</th><th>What it does</th><th>Type</th></tr>${d.tools.map((t) => `<tr><td><code>${esc(t.name)}</code></td><td>${esc(t.what)}</td><td>${pill(tone[t.tag] || 'draft', t.tag)}</td></tr>`).join('')}</table></div>`}`
    : notice('Nothing built yet', 'This agent has no tools yet.')
}

function tAnswers(el, d) {
  const seen = d.live.channels || {}
  const rows = [['WhatsApp', 'Customers chat with Bucky through the Bucketlistt CRM.'], ['Web', 'The chat widget on the website.']]
  el.innerHTML = `<div class="grid">${rows.map(([c, w]) => { const on = d.channels.includes(c); return card(c, `<div class="mute" style="margin-bottom:8px">${w}</div>${on ? (c in seen ? pill(seen[c] ? 'live' : 'draft', seen[c] ? `${seen[c]} chats in the last 30 days` : 'no chats seen lately') : pill('live', 'enabled')) : pill('draft', 'not connected')}`) }).join('')}</div>
    ${notice('Connecting a channel', 'Channels are wired on the Bucky and CRM side (environment keys and the CRM), not from this console.')}`
}

// A fixed set of questions checked against the agent's real chat API, re-run after every deploy (manually here, or
// via the deploy webhook in CLAUDE.md). Admins (tests.manage) add/edit/remove and run them; everyone else just reads.
async function tGoldenTests(el, d, id) {
  if (d.kind !== 'chat') { el.innerHTML = notice('Not applicable', 'Golden test cases are for chat agents only.'); return }
  const manage = can('tests.manage')
  const [cases, latest] = await Promise.all([api(`/agents/${id}/tests`), api(`/agents/${id}/tests/runs/latest`)])
  const resultFor = (tid) => latest.results.find((r) => r.test_id === tid)
  el.innerHTML = `<div class="row between" style="align-items:flex-start"><p class="mute" style="margin:0">Questions this agent should answer well. ${manage ? 'Add, edit or remove them, then run them against the live chat API.' : 'Admins manage this list; the latest run’s answers are shown below.'}</p>
      <div class="row">${latest.id ? `<span class="mute">Last run ${ago(latest.created_at)} · ${esc(latest.trigger)}</span>` : ''}${manage ? `<button class="btn ghost" id="run">Run now</button><button class="btn" id="add">+ Add test case</button>` : ''}</div></div>
    <div class="card" style="margin-top:14px;padding:0;overflow:auto"><table><tr><th>Question</th><th>Expected answer</th><th>Latest answer</th><th>Previous answer</th>${manage ? '<th></th>' : ''}</tr>
      ${cases.map((c) => { const r = resultFor(c.id); return `<tr><td>${esc(c.question)}</td><td class="mute">${esc(c.expected) || '—'}</td><td>${!r ? '<span class="mute">not run yet</span>' : r.error ? `<span class="err">${esc(r.error)}</span>` : `${esc(r.answer)}${r.handoff ? ` <span class="pill">handed to a person${r.handoff_reason ? ': ' + esc(r.handoff_reason) : ''}</span>` : ''}`}</td><td class="mute">${r?.previous_answer ? esc(r.previous_answer) : '—'}</td>${manage ? `<td class="row"><button class="btn ghost" data-edit="${c.id}">Edit</button><button class="btn ghost" data-del="${c.id}">Remove</button></td>` : ''}</tr>` }).join('') ||
        `<tr><td colspan="${manage ? 5 : 4}" class="mute" style="padding:28px;text-align:center">No golden test cases yet.${manage ? ' Click “Add test case” to add the first one.' : ''}</td></tr>`}
    </table></div>`
  if (!manage) return
  const again = () => tGoldenTests(el, d, id)
  const open = (c) => {
    const close = drawer(c ? 'Edit test case' : 'Add test case',
      `<label class="lbl">Question</label><textarea id="gq" rows="3" maxlength="2000" placeholder="e.g. “bungee prices in Rishikesh?”">${esc(c?.question || '')}</textarea>
       <label class="lbl">Expected answer (optional)</label><textarea id="ge" rows="4" maxlength="4000" placeholder="What a correct answer should say">${esc(c?.expected || '')}</textarea><div class="err" id="gerr"></div>`,
      `<button class="btn ghost" id="gx">Cancel</button><button class="btn" id="gsv">${c ? 'Save' : 'Add test case'}</button>`)
    $('#gx').onclick = close
    $('#gsv').onclick = async () => {
      const body = { question: $('#gq').value.trim(), expected: $('#ge').value.trim() }
      if (!body.question) { $('#gerr').textContent = 'A question is required.'; return }
      $('#gsv').disabled = true
      try { await api(c ? `/agents/${id}/tests/${c.id}` : `/agents/${id}/tests`, { method: c ? 'PUT' : 'POST', body }); close(); again() }
      catch (e) { $('#gerr').textContent = e.message; $('#gsv').disabled = false }
    }
  }
  $('#add').onclick = () => open(null)
  $('#run').onclick = async () => { $('#run').disabled = true; try { await api(`/agents/${id}/tests/run`, { method: 'POST' }) } catch (e) { alert(e.message) } again() }
  el.onclick = (e) => {
    const ed = e.target.closest('[data-edit]'), rm = e.target.closest('[data-del]')
    if (ed) open(cases.find((c) => c.id === +ed.dataset.edit))
    else if (rm && confirm('Remove this test case?')) api(`/agents/${id}/tests/${rm.dataset.del}`, { method: 'DELETE' }).then(again).catch((x) => alert(x.message))
  }
}

async function tTest(el, d, id) {
  if (id !== 'bucky') { el.innerHTML = notice('Testing not available', 'Only Bucky has a test chat.'); return }
  if (!can('agents.test')) { el.innerHTML = notice('Admins only', 'Test chats are limited to admins.'); return }
  if (!d.live.keys?.chat) { el.innerHTML = notice('Test chat is switched off', 'Add <code>BUCKY_CHAT_API_KEY</code> (Bucky’s CRM chat key) to the console’s .env and restart.'); return }
  const thread = [], tid = [...crypto.getRandomValues(new Uint8Array(8))].map((b) => b.toString(16).padStart(2, '0')).join('')
  el.innerHTML = `<div class="card note mute" style="margin-bottom:12px">This sends <b>real</b> chats to the live Bucky (they cost a little and appear in its logs as <code>dashboard-test-…</code>). No customer is contacted.</div>
    <div class="card"><div id="log" style="min-height:160px"></div><form class="composer" id="tf" style="margin-top:12px"><input id="tq" placeholder="Type like a customer, e.g. “bungee prices in Rishikesh?”" maxlength="2000" autocomplete="off"><button class="btn" id="tg" style="border-radius:50%;width:40px;height:40px;padding:0">↑</button></form></div>`
  const draw = (busy, extra = '') => { $('#log').innerHTML = thread.map((m) => `<div class="msg ${m.role}">${esc(m.content)}</div>`).join('') + (busy ? '<div class="msg assistant mute">Bucky is typing…</div>' : '') + extra; $('#log').lastElementChild?.scrollIntoView({ block: 'nearest' }) }
  draw(false, '<p class="mute">Try a customer question.</p>')
  $('#tf').onsubmit = async (e) => {
    e.preventDefault(); const q = $('#tq').value.trim(); if (!q) return
    thread.push({ role: 'user', content: q }); $('#tq').value = ''; $('#tg').disabled = true; draw(true)
    try {
      const r = await api('/agents/bucky/test', { method: 'POST', body: { thread: tid, messages: thread.slice(-20) } })
      if (r.error) { thread.pop(); draw(false, `<p class="err">Bucky returned an error: ${esc(r.error)}</p>`) } else { thread.push({ role: 'assistant', content: r.reply }); draw(false, r.handoff ? `<p>${pill('draft', 'Handed to a person')} <span class="mute">${esc(r.handoff_reason || '')}</span></p>` : r.session_capped ? '<p class="mute">Session limit reached, reload to start again.</p>' : '') }
    } catch (x) { thread.pop(); draw(false, `<p class="err">${esc(x.message)}</p>`) }
    $('#tg').disabled = false
  }
}

async function tVersions(el, d, id) {
  if (!S.me.is_super) { el.innerHTML = notice('Super admins only', 'Deployment and prompt version history is visible to super admins only.'); return }
  const runnable = id === 'bucky'  // only Bucky has a live chat API wired up to run golden tests against (app/golden_tests.py RUNNABLE)
  const [dep, latest] = await Promise.all([api(`/agents/${encodeURIComponent(id)}/deployment`), runnable ? api(`/agents/${id}/tests/runs/latest`) : null])
  const depCard = card('Deployed code', dep
    ? `<div class="row between"><span>${dep.branch ? `<span class="pill">${esc(dep.branch)}</span> ` : ''}<b>v${esc(dep.version)}</b>${dep.commit_sha ? ` · ${esc(dep.commit_sha.slice(0, 12))}` : ''} · ${ago(dep.created_at)}</span></div>${dep.notes ? `<div class="mute" style="margin-top:4px">${esc(dep.notes)}</div>` : ''}`
    : '<span class="mute">No deploy has reported in yet. See DEPLOY_WEBHOOK.md for the chatbot developer.</span>')
  const canRun = runnable && can('tests.manage')
  const testCard = !runnable ? '' : card('Golden tests',
    `<div class="row between"><span>${latest.id ? `${latest.ok}/${latest.total} answered without error · last run ${ago(latest.created_at)} · ${esc(latest.trigger)}` : 'No run yet'}</span>
      <div class="row">${canRun ? '<button class="btn ghost" id="rerun">Run golden tests now</button>' : ''}<a class="btn ghost" href="#/agents/${esc(id)}/tests">Open golden test cases</a></div></div>`)
  if (id !== 'bucky') { el.innerHTML = depCard + testCard; return }
  const prompts = await api('/agents/bucky/versions')
  el.innerHTML = `${depCard}${testCard}<div class="row between" style="margin:18px 0 12px"><p class="mute" style="margin:0">Every approved change keeps the previous version so it can be undone.</p><div class="row"><a class="btn ghost" href="#/offers">Offer history</a><a class="btn" href="#/bucky-feedback">Roll back a prompt</a></div></div>
    ${prompts.map((p) => card(p.name, `<div class="row between"><span>Live: ${p.live ? `v${esc(p.live.version)} · ${esc(p.live.source)} · ${esc(p.live.updated_by || '')} · ${ago(p.live.updated_at)}` : '—'}</span><span class="mute">${(p.history || []).length} earlier</span></div>${(p.history || []).map((h) => `<div class="mute" style="padding:4px 0">v${esc(h.version)} · ${esc(h.updated_by || '')} · ${h.days_left ?? '?'} days left</div>`).join('')}`)).join('')}`
  if (canRun) $('#rerun').onclick = async () => { $('#rerun').disabled = true; try { await api(`/agents/${id}/tests/run`, { method: 'POST' }) } catch (e) { alert(e.message) } tVersions(el, d, id) }
}
