// Offers: live offers Bucky can quote. Data = Bucky's offers API (via /api/offers). Admin-only writes.
// Layout follows the Bucketlistt CRM Offers screen; colours come from the console theme.
import { $, esc, can, api, pill, ago, drawer, errNotice } from '../lib.js'

const STAT = { running: 'Running', starts_later: 'Starts later', ended: 'Ended', switched_off: 'Switched off' }
const TONE = { running: 'live', starts_later: 'planned', ended: 'resolved', switched_off: 'draft' }
const EMOJI = ['🔥', '🎉', '✅', '⭐', '🏔️', '🪂', '🚣', '⛺', '💸', '📞']

// WhatsApp-style preview: *bold* _italic_ ~strike~ ```mono``` "- " bullets, "> " quote. Input is escaped first.
export const wa = (t) => esc(t).replace(/```([\s\S]+?)```/g, '<code>$1</code>').replace(/\*([^*\n]+)\*/g, '<b>$1</b>').replace(/_([^_\n]+)_/g, '<i>$1</i>').replace(/~([^~\n]+)~/g, '<s>$1</s>')
  .split('\n').map((l) => (/^- /.test(l) ? `• ${l.slice(2)}` : /^&gt; /.test(l) ? `<span class="q">${l.slice(5)}</span>` : l)).join('<br>')

// One rich box: toolbar + Write/Preview + counter. name = form field name.
function editor(name, label, v = '', ph = '', max = 4000, help = '') {
  const wrap = (a, b = a) => `data-w="${esc(a)}|${esc(b)}"`
  return `<div class="ed" data-ed="${name}"><label class="lbl">${label}</label><div class="edbox"><div class="tb">
    <button type="button" ${wrap('*')} title="Bold"><b>B</b></button><button type="button" ${wrap('_')} title="Italic"><i>I</i></button><button type="button" ${wrap('~')} title="Strikethrough"><s>S</s></button><button type="button" ${wrap('```')} title="Code">&lt;/&gt;</button>
    <span class="sep"></span><button type="button" data-l="- " title="Bullet list">•≡</button><button type="button" data-l="1. " title="Numbered list">1≡</button><button type="button" data-l="> " title="Quote">❝</button><span class="sep"></span>
    <span class="emo"><button type="button" data-emo title="Emoji">☺</button><div class="emopop" hidden>${EMOJI.map((e) => `<button type="button" data-e="${e}">${e}</button>`).join('')}</div></span>
    <span class="grow"></span><span class="seg"><button type="button" data-m="w" class="on">Write</button><button type="button" data-m="p">Preview</button></span></div>
    <textarea name="${name}" rows="6" maxlength="${max}" placeholder="${esc(ph)}">${esc(v)}</textarea><div class="pv" hidden></div><div class="cnt mute"><span>0</span> / ${max}</div></div>${help ? `<div class="mute help">${help}</div>` : ''}</div>`
}

function wireEditors(root) {
  root.querySelectorAll('.ed').forEach((ed) => {
    const ta = $('textarea', ed), pv = $('.pv', ed), cnt = $('.cnt span', ed)
    const upd = () => { cnt.textContent = ta.value.length; root.dispatchEvent(new Event('input')) }
    const put = (s, e, text, selStart, selEnd) => { ta.setRangeText(text, s, e, 'end'); ta.focus(); ta.setSelectionRange(selStart, selEnd); upd() }
    ed.onclick = (ev) => {
      const b = ev.target.closest('button'); if (!b) return
      const s = ta.selectionStart, e = ta.selectionEnd, sel = ta.value.slice(s, e)
      if (b.dataset.w) { const [a, z] = b.dataset.w.split('|'); put(s, e, a + sel + z, s + a.length, s + a.length + sel.length) }
      else if (b.dataset.l) { const text = (sel || 'item').split('\n').map((l, i) => b.dataset.l.replace('1.', i + 1 + '.') + l).join('\n'); put(s, e, text, s, s + text.length) }
      else if (b.dataset.e) { put(s, e, b.dataset.e, s + 2, s + 2); $('.emopop', ed).hidden = true }
      else if (b.dataset.emo !== undefined) { const p = $('.emopop', ed); p.hidden = !p.hidden }
      else if (b.dataset.m) { const p = b.dataset.m === 'p'; ta.hidden = p; pv.hidden = !p; if (p) pv.innerHTML = wa(ta.value) || '<span class="mute">Nothing to preview.</span>'; ed.querySelectorAll('[data-m]').forEach((x) => x.classList.toggle('on', x === b)) }
    }
    ta.addEventListener('input', upd); upd()
  })
}

export async function pOffers(el, tab = '', q = '') {
  const adm = can('offers.manage')
  let all
  try { all = await api('/offers') } catch (e) { el.innerHTML = errNotice(e); return }
  const needle = q.toLowerCase()
  const rows = all.filter((o) => (!tab || o.status === tab) && (!needle || [o.name, o.destination, o.id, ...(o.tags || [])].join(' ').toLowerCase().includes(needle)))
  const count = (s) => all.filter((o) => !s || o.status === s).length
  const dates = (o) => (o.starts_at || o.ends_at ? `${esc(o.starts_at || 'Now')} → ${esc(o.ends_at || 'No end')}` : 'Always on')
  const dests = [...new Set(all.map((o) => o.destination).filter(Boolean))]
  el.innerHTML = `<div class="row between" style="align-items:flex-start"><p class="mute" style="margin:0">Offers running in our ads: what they include, the price, and how to book. A change goes live on Bucky immediately.</p>${adm ? '<button class="btn" id="new">+ New offer</button>' : ''}</div>
    <div class="card" style="margin-top:14px"><div class="row"><div class="seg" id="tabs">${[['', 'All'], ...Object.entries(STAT)].map(([k, l]) => `<button data-t="${k}" class="${k === tab ? 'on' : ''}">${l} <span class="mute">${count(k)}</span></button>`).join('')}</div><input id="oq" placeholder="Name, activity, destination or id" value="${esc(q)}" style="max-width:300px"></div>
    <table style="margin-top:12px"><tr><th>Offer</th><th>Dates</th><th>Booking</th><th>Activities</th><th>On</th><th></th></tr>${rows.map((o) => `<tr class="click" data-edit="${esc(o.id)}"><td><b>${esc(o.name)}</b><div class="mute">${esc(o.price_text || 'No price')} · ${esc(o.destination || 'Any destination')}</div></td><td>${dates(o)}<div>${pill(TONE[o.status], STAT[o.status] || o.status)}</div></td>
      <td class="mute">${esc((o.booking_info || '—').slice(0, 60))}</td><td>${(o.tags || []).length ? o.tags.map((t) => `<span class="pill">${esc(t)}</span>`).join(' ') : '<span class="mute">All</span>'}</td>
      <td>${adm ? `<label class="sw"><input type="checkbox" data-tog="${esc(o.id)}" ${o.active ? 'checked' : ''}><i></i></label>` : pill(o.active ? 'live' : 'draft', o.active ? 'On' : 'Off')}</td><td><button class="btn ghost" data-hist="${esc(o.id)}">History</button></td></tr>`).join('') || `<tr><td colspan="6" class="mute" style="padding:36px;text-align:center">${all.length ? 'No offers match.' : 'No offers yet.' + (adm ? ' Click “New offer” to add the first one.' : '')}</td></tr>`}</table></div>`
  const again = () => pOffers(el, tab, $('#oq')?.value ?? q)
  $('#tabs').onclick = (e) => { const t = e.target.closest('[data-t]'); if (t) pOffers(el, t.dataset.t, $('#oq').value) }
  $('#oq').oninput = (e) => { clearTimeout(again.t); again.t = setTimeout(() => pOffers(el, tab, e.target.value).then(() => { const i = $('#oq'); i.focus(); i.setSelectionRange(i.value.length, i.value.length) }), 250) }

  const inp = (n, l, v = '', ph = '', type = 'text', help = '', extra = '') => `<label class="lbl">${l}</label><input name="${n}" type="${type}" value="${esc(v)}" placeholder="${esc(ph)}" ${extra}>${help ? `<div class="mute help">${help}</div>` : ''}`
  const form = (o = {}) => `<form id="of" class="stack">${inp('name', 'Name', o.name, '₹2,500 Bungee Combo', 'text', 'What customers and agents call it, as it appears in the ad.', 'maxlength="200"')}
    ${editor('body', 'What the customer gets', o.body, '*54M or 85M Bungee* + *12 km River Rafting FREE*\n- Bungee video included\n- Transport from Rishikesh', 4000, 'Select text and use the toolbar. It looks the same on WhatsApp.')}
    <div class="row"><div style="flex:1">${inp('price_text', 'Price', o.price_text, '₹2,500 per person', 'text', '', 'maxlength="200"')}</div><div style="flex:1">${inp('destination', 'Destination (optional)', o.destination, 'Any', 'text', '', 'list="dl" maxlength="200"')}<datalist id="dl">${dests.map((d) => `<option value="${esc(d)}">`).join('')}</datalist></div></div>
    ${inp('tags', 'Activities this applies to (optional)', (o.tags || []).join(', '), 'bungee, rafting', 'text', 'Comma separated. Bucky mentions the offer when a customer asks about one of these. Empty = applies to everything.')}
    <label class="lbl">Runs from – to</label><div class="row"><input name="starts_at" type="date" value="${esc(o.starts_at || '')}" style="flex:1"><span class="mute">→</span><input name="ends_at" type="date" value="${esc(o.ends_at || '')}" style="flex:1"></div><div class="mute help">Both days included, India time. Leave empty for always on. Outside these dates it isn't running.</div>
    ${editor('terms', 'Terms (optional)', o.terms, '- Weekdays only\n- Book 24 hours ahead\n- Not valid with other offers', 2000)}${editor('booking_info', 'How it is booked (optional)', o.booking_info, 'Reply BOOK or call …', 2000)}<div class="err" id="fe"></div></form>`
  const open = (o) => {
    const edit = !!o
    const close = drawer(edit ? 'Edit offer' : 'New offer', form(o), `<span class="mute grow" id="need"></span><button class="btn ghost" id="cx">Cancel</button><button class="btn" id="sv">${edit ? 'Save' : 'Add offer'}</button>`)
    const f = $('#of'); wireEditors(f)
    const check = () => {
      const d = new FormData(f), miss = []
      if (!d.get('name').trim()) miss.push('a name'); if (!d.get('body').trim()) miss.push('what the customer gets')
      if (d.get('starts_at') && d.get('ends_at') && d.get('starts_at') > d.get('ends_at')) miss.push('start date before end date')
      $('#need').textContent = miss.length ? 'Still needed: ' + miss.join(', ') : ''; $('#sv').disabled = !!miss.length
    }
    f.addEventListener('input', check); f.addEventListener('change', check); check()
    $('#cx').onclick = close
    $('#sv').onclick = async () => {
      const d = Object.fromEntries(new FormData(f)); d.tags = d.tags.split(',').map((t) => t.trim()).filter(Boolean); d.starts_at ||= null; d.ends_at ||= null
      $('#sv').disabled = true
      try { await api(edit ? '/offers/' + encodeURIComponent(o.id) : '/offers', { method: edit ? 'PUT' : 'POST', body: d }); close(); again() } catch (e) { $('#fe').textContent = e.message; $('#sv').disabled = false }
    }
  }
  if (adm) $('#new').onclick = () => open(null)
  el.onchange = async (e) => {
    const id = e.target.dataset.tog; if (!id) return
    try { await api(`/offers/${encodeURIComponent(id)}/active`, { method: 'POST', body: { active: e.target.checked } }); again() } catch (x) { alert(x.message); again() }
  }
  el.onclick = async (e) => {
    const t = e.target.closest('[data-hist],[data-edit]'); if (!t || e.target.closest('.sw')) return
    try {
      if (t.dataset.hist) {
        const id = t.dataset.hist, h = await api(`/offers/${encodeURIComponent(id)}/history`)
        const close = drawer('Earlier versions', h.length ? h.map((v) => `<div class="sug"><div><b>${esc(v.name)}</b><div class="mute">replaced ${ago(v.retired_at)} · kept ${v.days_left} more days</div></div>${adm ? `<button class="btn ghost" data-rb="${v.id}">Restore</button>` : ''}</div>`).join('') : '<p class="mute">No earlier versions yet. They appear after the first edit.</p>')
        $('.drawer').onclick = async (ev) => { if (ev.target.dataset.rb && confirm('Restore this version? It goes live on Bucky immediately.')) { try { await api(`/offers/${encodeURIComponent(id)}/rollback/${ev.target.dataset.rb}`, { method: 'POST' }); close(); again() } catch (x) { alert(x.message) } } }
      } else if (adm) open(all.find((x) => x.id === t.dataset.edit))
    } catch (x) { alert(x.message) }
  }
}
