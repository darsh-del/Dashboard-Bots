// Bucky feedback. Layout follows the CRM screen (Pending review / History / Chat ratings), colours are the console's.
// Data = Bucky's prompt DRAFTS (what agent feedback turned into). Reviewers only approve / reject / roll back; nobody types prompts here, by design.
import { $, esc, can, api, pill, ago, errNotice, notice } from '../lib.js'

const TONE = { pending: 'planned', approved: 'live', rejected: 'draft', stale: 'draft' }
const diffHtml = (d) => esc(d || '(no changes)').split('\n').map((l) => `<span class="${l[0] === '+' ? 'add' : l[0] === '-' ? 'del' : ''}">${l}</span>`).join('\n')
// First changed line, so a row shows "was -> should be" like the CRM does.
const gist = (d) => { const ls = (d || '').split('\n'); const f = (c) => (ls.find((l) => l[0] === c && !l.startsWith(c + c)) || '').slice(1).trim(); return [f('-'), f('+')] }

export async function pFeedback(el, tab = 'pending', f = 'all', from = '', to = '') {
  const adm = can('feedback.manage')
  let stats, drafts = [], prompts = []
  try {
    stats = await api('/bucky-feedback/stats')
    if (tab === 'prompts') prompts = await api('/bucky-feedback/prompts')
    else if (tab === 'pending') drafts = await api('/bucky-feedback/drafts?status=pending')
    else if (tab === 'history') drafts = (await Promise.all(['approved', 'rejected', 'stale'].map((s) => api('/bucky-feedback/drafts?status=' + s)))).flat().sort((a, b) => b.id - a.id)
  } catch (e) { el.innerHTML = errNotice(e); return }
  const inRange = (d) => (!from || (d.created_at || '') >= from) && (!to || (d.created_at || '').slice(0, 10) <= to)
  const shown = drafts.filter((d) => inRange(d) && (tab !== 'history' || f === 'all' || d.status === f))
  const n = (s) => drafts.filter((d) => d.status === s).length
  const tabs = [['pending', 'Pending review', stats.pending_drafts ?? ''], ['history', 'History', ''], ['ratings', 'Chat ratings', ''], ['prompts', 'Prompt versions', '']]
  const row = (d) => { const [was, now] = gist(d.diff); return `<tr class="click" data-d="${d.id}"><td>${ago(d.created_at)}</td><td><b>${esc(d.name)}</b>${d.stale ? ' <span class="pill">out of date</span>' : ''}</td><td class="mute">${esc(d.reason || 'Agent feedback')}</td>
    <td style="max-width:420px">${was ? `<div class="del-t">${esc(was.slice(0, 110))}</div>` : ''}<div>${esc((now || '(see details)').slice(0, 110))}</div></td><td>${pill(TONE[d.status] || 'draft', d.status)}</td>${tab === 'history' ? `<td>${esc(d.decided_by || '—')}<div class="mute">${d.decided_at ? ago(d.decided_at) : ''}</div></td>` : ''}</tr>` }
  const head = `<tr><th>Sent</th><th>Prompt</th><th>Why</th><th>Bucky says → should be</th><th>Status</th>${tab === 'history' ? '<th>Decided</th>' : ''}</tr>`
  let body
  if (tab === 'ratings') body = notice('Chat ratings are not available yet', 'Customer ratings of Bucky chats are not recorded by Bucky or sent to this console. When they are, they will appear here.')
  else if (tab === 'prompts') body = prompts.map((p) => `<div class="card" style="margin-bottom:14px"><div class="row between"><b>${esc(p.name)}</b><span class="mute">${p.live ? `live: v${p.live.version} · ${esc(p.live.source)} · ${esc(p.live.updated_by || '')} · ${ago(p.live.updated_at)}` : 'not set up yet'}</span></div>
    ${(p.history || []).map((h) => `<div class="row between" style="padding:8px 0;border-top:1px solid var(--line)"><span class="mute">earlier: v${esc(h.version)} · ${esc(h.updated_by || '')} · ${h.days_left ?? '?'} days left</span>${adm ? `<button class="btn ghost" data-rb="${esc(p.name)}|${h.id}">Roll back to this</button>` : ''}</div>`).join('') || '<p class="mute" style="margin:8px 0 0">No earlier versions kept.</p>'}</div>`).join('') || '<p class="mute">No prompts found.</p>'
  else body = `<div class="row" style="margin:12px 0">${tab === 'history' ? `<div class="seg" id="st">${[['all', 'All', drafts.length], ['approved', 'Approved', n('approved')], ['rejected', 'Rejected', n('rejected')], ['stale', 'Out of date', n('stale')]].map(([k, l, c]) => `<button data-f="${k}" class="${k === f ? 'on' : ''}">${l} <span class="mute">${c}</span></button>`).join('')}</div>` : ''}
    <span class="mute">From</span><input type="date" id="df" value="${esc(from)}" style="max-width:150px"><span class="mute">to</span><input type="date" id="dt" value="${esc(to)}" style="max-width:150px"></div>
    <table>${head}${shown.map(row).join('') || `<tr><td colspan="6" class="mute" style="padding:36px;text-align:center">${tab === 'pending' ? 'Nothing waiting for review.' : 'No decisions yet.'}</td></tr>`}</table>`
  el.innerHTML = `<div class="row between"><p class="mute" style="margin:0">Agents' corrections to Bucky's replies become <b>draft</b> changes to its instructions. Approve or reject them here. <b>Nothing changes how Bucky answers until a draft is approved.</b></p><button class="btn ghost" id="rf" title="Refresh">↻</button></div>
    <div class="card" style="margin-top:14px"><div class="tabs">${tabs.map(([k, l, c]) => `<a href="#/bucky-feedback" data-t="${k}" class="${k === tab ? 'on' : ''}">${l}${c !== '' ? ` · ${c}` : ''}</a>`).join('')}</div>${body}</div>`
  const go = (t = tab, ff = f) => pFeedback(el, t, ff, $('#df')?.value ?? from, $('#dt')?.value ?? to)
  $('#rf').onclick = () => go()
  el.onclick = async (e) => {
    const a = e.target.closest('[data-t]'); if (a) { e.preventDefault(); return pFeedback(el, a.dataset.t) }
    const s = e.target.closest('[data-f]'); if (s) return go(tab, s.dataset.f)
    const rb = e.target.dataset.rb
    try {
      if (rb) { if (!confirm('Roll this prompt back to that version? It goes live on Bucky immediately.')) return; const [nm, id] = rb.split('|'); await api(`/bucky-feedback/prompts/${encodeURIComponent(nm)}/rollback/${id}`, { method: 'POST' }); return go() }
      const r = e.target.closest('[data-d]'); if (!r) return
      const d = drafts.find((x) => x.id == r.dataset.d)
      const { drawer } = await import('../lib.js')
      const can_ = adm && d.status === 'pending'
      const close = drawer('Draft change', `<p><b>${esc(d.name)}</b> ${pill(TONE[d.status] || 'draft', d.status)}</p><p class="mute">${esc(d.reason || 'Proposed from agent feedback')} · ${ago(d.created_at)}${d.decided_by ? ` · ${esc(d.status)} by ${esc(d.decided_by)}` : ''}</p><p class="mute help">Green lines are added to Bucky's instructions, red lines are removed.</p><pre class="diff" style="max-height:none">${diffHtml(d.diff)}</pre>`,
        can_ ? '<button class="btn ghost" id="rj">Reject</button><button class="btn" id="ap">Approve and go live</button>' : '<button class="btn ghost" id="cl">Close</button>')
      const act = (a, q) => async () => { if (!confirm(q)) return; try { await api(`/bucky-feedback/drafts/${d.id}/${a}`, { method: 'POST' }); close(); go() } catch (x) { alert(x.message) } }
      if (can_) { $('#ap').onclick = act('approve', 'Approve this draft? It goes live on Bucky immediately.'); $('#rj').onclick = act('reject', 'Reject this draft?') } else $('#cl').onclick = close
    } catch (x) { alert(x.message) }
  }
  el.onchange = (e) => { if (e.target.id === 'df' || e.target.id === 'dt') go() }
}
