// Shared helpers for every page. Keep this tiny: escaping, API calls, permission check, small UI bits.
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
export const $ = (s, r = document) => r.querySelector(s)
export const S = { me: null, onSignedOut: () => {} } // S.me = logged-in user (set by main.js)
export const can = (p) => S.me?.perms.includes(p)

export async function api(path, opt = {}) {
  const r = await fetch('/api' + path, { credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, ...opt, body: opt.body && JSON.stringify(opt.body) })
  if (r.status === 401 && path !== '/auth/login' && path !== '/me') { S.me = null; S.onSignedOut(); throw new Error('signed out') }
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `HTTP ${r.status}`)
  return r.status === 204 ? null : r.json()
}

export const pill = (s, label = s) => `<span class="pill ${esc(s)}"><i class="dot"></i>${esc(label)}</span>`
export const ago = (iso) => { if (!iso) return '—'; const m = Math.max(1, Math.round((Date.now() - new Date(iso)) / 60000)); return m < 60 ? `${m}m ago` : m < 1440 ? `${Math.round(m / 60)}h ago` : `${Math.round(m / 1440)}d ago` }
export const inr = (n) => '₹' + Number(n).toLocaleString('en-IN')
export const rangeBar = (cur, opts = [[1, 'Today'], [7, '7 days'], [30, '30 days']]) => `<div class="seg" id="rng">${opts.map(([d, l]) => `<button data-d="${d}" class="${d === cur ? 'on' : ''}">${l}</button>`).join('')}</div>`
export const table = (head, rows) => `<div class="card" style="padding:0;overflow:auto"><table><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr>${rows || `<tr><td colspan="${head.length}" class="mute" style="padding:28px;text-align:center">Nothing here yet.</td></tr>`}</table></div>`

// A friendly "this isn't available" panel: say what is missing and what to do about it.
export const notice = (title, body) => `<div class="card note"><b>${esc(title)}</b><div class="mute">${body}</div></div>`
export const errNotice = (e) => notice(/not connected|switched off|rejected/i.test(e.message) ? 'Not connected yet' : 'Something went wrong', esc(e.message))

// Slide-in panel. Returns close(). Pass footer buttons as HTML; wire them after the call.
export function drawer(title, body, foot = '') {
  document.body.insertAdjacentHTML('beforeend', `<div class="veil" id="veil"><aside class="drawer"><div class="row between dh"><b>${esc(title)}</b><button class="icon" id="dx">✕</button></div><div class="db">${body}</div><div class="df">${foot}</div></aside></div>`)
  const close = () => $('#veil')?.remove()
  $('#dx').onclick = close; $('#veil').onclick = (e) => e.target.id === 'veil' && close()
  return close
}

// Tiny safe markdown for assistant replies: text is escaped first, then **bold**, `code`, "- " bullets and blank-line paragraphs.
export const md = (t) => esc(t).replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>').replace(/`([^`\n]+)`/g, '<code>$1</code>')
  .split(/\n{2,}/).map((p) => { const ls = p.split('\n'); return ls.every((l) => /^\s*[-•] /.test(l)) ? `<ul>${ls.map((l) => `<li>${l.replace(/^\s*[-•] /, '')}</li>`).join('')}</ul>` : `<p>${ls.map((l) => (/^\s*[-•] /.test(l) ? '• ' + l.replace(/^\s*[-•] /, '') : l)).join('<br>')}</p>` }).join('')
