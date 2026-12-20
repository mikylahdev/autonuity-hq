/* =============================================================================
   AUTONUITY™ HQ · your decisions, decided here · v1 · Thu Dec 17, 2026
   Your words: "for the approvals i simply want to be able to press a button confirm or not confirm or change within HQ
   i do not want to have to come here to tell you to approve things, I want the entire workflow to happen within the HQ
   Interface".
   Draws the decision cards (13_Human_Approval_Centre/Decisions, through Interface/hq-workforce.js) with three buttons:
   Confirm, Not confirm and Change. It also gives the approval-queue cards on the Team page the same buttons.
   This page script records nothing. In the AUTONUITY HQ app, the app's own script (a separate script world the page
   cannot reach) takes your real click on a visible button, and the app records it with the HQ's own tool, bound to the
   card's exact version and code. Then the HQ finishes the work the card describes. In a browser the buttons stay off.
   Fri Dec 18, 2026 (the founder's master upgrade, section 10, the Decision Centre): each card shows the team's
   recommendation, evidence, benefits, risks, costs, other options, financial impact, urgency and what waiting costs;
   cards are split into "Needs you now" and "Can wait"; Defer and Discuss in Boardroom are your presses in the app (they
   decide nothing); Ask a question opens your conversation with the card's author; the history is searchable. The labels
   Approve, Decline and Request revision appear once the app build that checks them is installed; until then the
   buttons keep their earlier names, so every press still records.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  const esc = UI.esc;
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const TEST = /[?&]test=fictional(&|$)/.test(location.search);
  const W = () => window.HQ_WORKFORCE || {};
  const inApp = () => !TEST && document.documentElement.dataset.hqDecide === 'app';
  const F = o => new Intl.DateTimeFormat('en-CA', o);
  const fDay = F({ weekday: 'short', month: 'short', day: 'numeric' }), fTime = F({ hour: 'numeric', minute: '2-digit' });
  const when = iso => { if (!iso) return ''; const d = new Date(iso); return `${fDay.format(d)}, ${fTime.format(d)}`; };
  const sig = (k, label) => `<span class="sig sig-${k}" ${label ? `role="img" aria-label="${esc(label)}"` : 'aria-hidden="true"'}></span>`;
  const para = s => String(s || '').trim().split(/\n{2,}/).map(p => `<p>${esc(p).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/\n/g, '<br>')}</p>`).join('');

  const cards = () => (W().decisions || []).filter(d => TEST || !d.test);
  const waiting = () => cards().filter(d => d.state === 'waiting');
  const OPEN = ['waiting', 'confirmed', 'working', 'change_requested', 'failed'];
  const STATE = {
    waiting: 'Waiting for you', confirmed: 'Confirmed · being finished', working: 'Confirmed · being finished',
    change_requested: 'You asked for a change', failed: 'With your Chief of Staff', done: 'Done', not_confirmed: 'Not confirmed', withdrawn: 'Withdrawn'
  };
  const CHOICE = { confirm: 'Confirmed', not_confirm: 'Not confirmed', change: 'Change asked' };
  // Fri Dec 18, 2026 (master upgrade, section 13): a card's state uses the founder's seven-colour legend (hq-ops.css), same words.
  const STATE_ST = { waiting: 'awaiting_founder', confirmed: 'in_progress', working: 'in_progress', change_requested: 'in_progress',
    failed: 'attention', done: 'done', not_confirmed: 'scheduled', withdrawn: 'scheduled' };
  const V2 = () => document.documentElement.dataset.hqDecideV === '2';   // the app build that knows the Decision Centre's labels
  const L = () => (V2() ? { confirm: 'Approve', not_confirm: 'Decline', change: 'Request revision', send: 'Send revision request', on: 'If you approve' }
    : { confirm: 'Confirm', not_confirm: 'Not confirm', change: 'Change', send: 'Send change', on: 'Confirm' });
  const acts = () => (!TEST && window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqActions) || null;
  const BRIEF = [['recommendation', 'Our recommendation'], ['evidence', 'Evidence'], ['benefits', 'Benefits'], ['risks', 'Risks'], ['costs', 'Costs'],
    ['alternatives', 'Other options'], ['impact', 'Expected financial impact'], ['delay', 'If you wait']];
  const URG = { immediate: ['critical', 'Needs you now'], soon: ['attention', 'This week'], can_wait: ['scheduled', 'Can wait'], later: ['scheduled', 'Deferred'] };
  const todayIso = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Toronto' }).format(new Date());
  function urgency(d) {
    const b = d.brief || {};
    if (d.deferred && d.deferred.until > todayIso()) return 'later';
    if (b.urgency) return b.urgency;
    if (!d.due) return 'can_wait';
    const days = (Date.parse(`${d.due}T12:00:00`) - Date.now()) / 864e5;
    return days <= 2 ? 'immediate' : days <= 7 ? 'soon' : 'can_wait';
  }
  const fDate = iso => fDay.format(new Date(`${iso}T12:00:00`));

  /* ---------- the three buttons (shared with the approval-queue cards) ---------- */
  function buttons(kind, id, v, code, host) {
    const off = inApp() ? '' : ' disabled';
    const at = `data-kind="${esc(kind)}" data-id="${esc(id)}" data-v="${esc(v)}" data-code="${esc(code)}"`;
    const key = `${host || 'x'}-${id}`;
    return `<div class="dc-acts" role="group" aria-label="Your decision on ${esc(id)}">
        <button class="btn btn-primary" type="button" data-hq-decide="confirm" ${at}${off}>${L().confirm}</button>
        <button class="btn" type="button" data-hq-decide="not_confirm" ${at}${off}>${L().not_confirm}</button>
        <button class="btn btn-ghost" type="button" data-dc-change aria-expanded="false" aria-controls="dc-c-${esc(key)}"${off}>${L().change}</button>
      </div>
      <div class="dc-change" id="dc-c-${esc(key)}" hidden>
        <label class="dc-l" for="dc-w-${esc(key)}">What would you like changed?</label>
        <textarea id="dc-w-${esc(key)}" rows="3" maxlength="4000" data-dc-words placeholder="Say it in your own words."></textarea>
        <div class="dc-acts"><button class="btn btn-primary" type="button" data-hq-decide="change" ${at}${off}>${L().send}</button>
          <button class="btn btn-ghost" type="button" data-dc-cancel>Cancel</button></div>
      </div>
      <p class="dc-note" data-dc-note aria-live="polite">${inApp() ? '' : TEST ? 'Fictional test: decisions are made only in your HQ app.' : 'Open your AUTONUITY HQ app to decide. In a browser this page only shows the cards.'}</p>`;
  }

  /* ---------- what a card prepared, and what changed ---------- */
  function diffHtml(rows) {
    if (!rows || !rows.length) return '<p class="dc-n">No text changes to show.</p>';
    return `<div class="dc-diff">${rows.map(([op, t]) => op === '@' ? `<p class="dc-gap">${esc(t)}</p>`
      : `<p class="dc-${op === '+' ? 'add' : 'del'}"><span aria-hidden="true">${op === '+' ? '+' : '−'}</span><span class="vh">${op === '+' ? 'Added: ' : 'Removed: '}</span>${esc(t)}</p>`).join('')}</div>`;
  }
  function filesHtml(d) {
    if (!d.files || !d.files.length) return '';
    return `<details class="tm-draft"><summary>View Details: the ${d.files.length === 1 ? 'document' : `${d.files.length} documents`} a Confirm puts in</summary>
      ${d.files.map(f => `<div class="dc-file"><p class="dc-n"><b>${esc(f.target.split('/').pop())}</b> · ${esc(f.target)}${f.new ? ' · new' : ''}</p>
        ${f.diff ? diffHtml(f.diff) : `<p class="dc-n">Not text, so not shown here: <a href="${esc(f.staged)}">open the prepared copy</a>.</p>`}</div>`).join('')}
      <p class="dc-n">${d.build && d.build.length ? 'The PDF is rebuilt from the text with the HQ’s own builder. ' : ''}A Confirm puts in exactly these copies, only if nothing changed since, and keeps each earlier copy in a Previous folder.</p>
    </details>`;
  }
  function changesHtml(d) {
    const c = d.changes;
    if (!c) return '';
    const fields = Object.entries(c.fields || {}).map(([k, x]) => `<div><dt>${esc({ title: 'Title', detail: 'Detail', on_confirm: 'What a Confirm does' }[k] || k)}</dt>
      <dd><del>${esc(x.before || '')}</del> <ins>${esc(x.after || '')}</ins></dd></div>`).join('');
    return `<details class="tm-draft tm-earlier"><summary>What changed since v${esc(c.from_v)}</summary>
      ${c.asked ? `<p class="tm-earlier-n"><b>You asked:</b> “${esc(c.asked)}”</p>` : ''}${c.note ? `<p class="tm-earlier-n"><b>Changed:</b> ${esc(c.note)}</p>` : ''}
      ${fields ? `<dl class="tm-facts">${fields}</dl>` : ''}
      ${(c.files || []).map(f => `<p class="dc-n"><b>${esc(f.target.split('/').pop())}</b></p>${diffHtml(f.diff)}`).join('')}
      <p class="tm-earlier-n">Version ${esc(c.from_v)} (code ${esc(c.from_code)}) can no longer be decided.</p>
    </details>`;
  }

  /* ---------- one card ---------- */
  function briefHtml(d) {
    const b = d.brief || {};
    const given = BRIEF.filter(([k]) => b[k]).length;
    const rows = BRIEF.map(([k, l]) => `<div><dt>${esc(l)}</dt><dd>${b[k] ? esc(b[k]) : '<span class="dc-miss">Not given</span>'}</dd></div>`).join('');
    const act = b.action_owner || b.action_due || b.action_outcome
      ? `<p class="dc-n"><b>After you approve:</b> ${esc(d.action_owner_name || 'the team')}${b.action_due ? ` by ${esc(fDate(b.action_due))}` : ''}${b.action_outcome ? `: ${esc(b.action_outcome)}` : ''}.</p>` : '';
    return `<details class="tm-draft dc-brief"><summary>View Details: evidence, benefits, risks, costs and options (${given} of ${BRIEF.length} given)</summary><dl class="tm-facts">${rows}</dl>${act}</details>`;
  }
  function moreHtml(d) {
    const a = acts(), why = inApp() ? 'This needs the latest HQ app.' : 'Open your AUTONUITY HQ app to use this.';
    const off = a ? '' : ` disabled title="${esc(why)}"`;
    return `<div class="dc-more" role="group" aria-label="More for ${esc(d.id)}">
        <button class="btn btn-ghost" type="button" data-dc-defer aria-expanded="false"${off}>Defer</button>
        <button class="btn btn-ghost" type="button" data-dc-ask>Ask a question</button>
        <button class="btn btn-ghost" type="button" data-dc-discuss${off}${d.discuss && !d.discuss.meeting ? ' disabled' : ''}>Discuss in Boardroom</button>
      </div>
      <div class="dc-defer" hidden>
        <p class="dc-l">Wait until</p>
        <div class="dc-acts"><button class="btn btn-ghost" type="button" data-dc-until="1">Tomorrow</button><button class="btn btn-ghost" type="button" data-dc-until="3">In 3 days</button><button class="btn btn-ghost" type="button" data-dc-until="7">Next week</button>
          <input type="date" data-dc-date aria-label="Another date" min="${esc(todayIso())}"><button class="btn btn-primary" type="button" data-dc-until="date">Defer</button></div>
      </div>`;
  }
  function cardHtml(d, rich, host) {
    const live = d.state === 'waiting';
    const k = live ? 'awaiting' : d.state === 'failed' ? 'setup' : 'working';
    const u = urgency(d);
    const meta = [`From ${d.by_name}`, `Version ${d.v} · code ${d.code}`, d.due ? `Due ${fDay.format(new Date(d.due + 'T12:00:00'))}` : '',
      d.deferred && u === 'later' ? `Deferred until ${fDate(d.deferred.until)}` : '',
      d.discuss ? (d.discuss.meeting ? `On the agenda of ${d.discuss.meeting}` : 'Waiting for the next Boardroom meeting') : ''].filter(Boolean);
    const rec = (d.brief || {}).recommendation;
    return `<li class="appr dc-card" data-hq-card="${esc(d.id)}">${sig(k, STATE[d.state] || d.state)}
      <div>
        <p class="appr-t">${esc(d.title)}${d.test ? ' <span class="tag">Fictional test</span>' : ''}${live ? ` <span class="ops-st ops-st--${URG[u][0]}">${esc(URG[u][1])}</span>` : ''}</p>
        ${rich && d.detail ? `<div class="appr-d dc-detail">${para(d.detail)}</div>` : ''}
        ${rich && rec ? `<p class="dc-rec"><b>Recommendation:</b> ${esc(rec)}</p>` : ''}
        <p class="dc-do"><b>${esc(L().on)}:</b> ${esc(d.on_confirm)}</p>
        ${rich ? briefHtml(d) + filesHtml(d) + changesHtml(d) : ''}
        ${rich && d.doc ? `<p class="appr-meta"><a href="${esc(d.doc)}">Read the document</a></p>` : ''}
        <p class="appr-meta">${meta.map(m => `<span>${esc(m)}</span>`).join('')}</p>
        ${live ? '' : `<p class="dc-state"><span class="ops-st ops-st--${STATE_ST[d.state] || 'scheduled'}">${esc(STATE[d.state] || d.state)}</span> ${esc(d.state_why || '')}</p>`}
      </div>
      <div class="appr-actions dc-side">${live ? buttons('d', d.id, d.v, d.code, host) + (rich ? moreHtml(d) : '') : ''}</div>
    </li>`;
  }
  const RANK = { immediate: 0, soon: 1, can_wait: 2, later: 3 };
  function html(rich) {
    const host = rich ? 'full' : 'mini';
    const live = cards().filter(d => d.state === 'waiting').sort((a, b) => RANK[urgency(a)] - RANK[urgency(b)] || String(a.due || '9').localeCompare(String(b.due || '9')));
    if (!rich) return live.map(d => cardHtml(d, false, host)).join('');
    const now = live.filter(d => RANK[urgency(d)] <= 1), later = live.filter(d => RANK[urgency(d)] > 1);
    const rest = cards().filter(d => OPEN.includes(d.state) && d.state !== 'waiting');
    const head = (t, n) => `<li class="dc-group"><span>${esc(t)}</span> <span class="dc-group-n">${n}</span></li>`;
    return (now.length ? head('Needs you now', now.length) + now.map(d => cardHtml(d, true, host)).join('') : '')
      + (later.length ? head('Can wait', later.length) + later.map(d => cardHtml(d, true, host)).join('') : '')
      + (rest.length ? head('Being finished', rest.length) + rest.map(d => cardHtml(d, true, host)).join('') : '');
  }

  /* ---------- actions from your approved decisions (Fri Dec 18, 2026; 02_Workforce/tools/actions.py) ---------- */
  const ACTS = () => (W().actions || []);
  function actRow(a) {
    const p = a.late ? ['critical', 'Late'] : [a.status || 'scheduled', a.progress || 'Not started'];
    return `<li class="row"><span class="row-body"><span class="row-t"><span class="ops-st ops-st--${esc(p[0])}">${esc(p[1])}</span> <span class="cm-mono">${esc(a.decision)}</span> ${esc(a.title)}</span>
      <span class="row-m">${esc(a.owner_name)} · ${esc(a.task)} · due ${esc(fDate(a.due))}${a.due_default ? ' (the five-day default)' : ''} · follow-up ${esc(fDate(a.follow_up))}${a.follow_up_due ? ' (now)' : ''}</span>
      <span class="row-m">Outcome: ${a.outcome ? esc(a.outcome) : '<span class="dc-miss">not set yet: the owner proposes a measurable one</span>'}${a.result ? ` · Result: ${esc(a.result)}` : ''}</span>
      <span class="dc-prog" role="img" aria-label="${esc(p[1])}: ${Number(a.percent) || 0} percent"><i style="width:${Number(a.percent) || 0}%"></i></span></span></li>`;
  }
  function drawActions() {
    const box = document.querySelector('[data-actions]');
    if (!box) return;
    const all = ACTS(), open = all.filter(a => a.state !== 'done').sort((x, y) => (y.late - x.late) || String(x.due).localeCompare(String(y.due)));
    const done = all.filter(a => a.state === 'done');
    box.innerHTML = !all.length
      ? '<p class="dc-n">Nothing approved since Fri Dec 18 yet. Each decision you approve gets its action here: an owner, a deadline, a measurable outcome, its progress and a follow-up date.</p>'
      : (open.length ? `<ul class="rows">${open.map(actRow).join('')}</ul>` : '<p class="dc-n">Every action is done.</p>')
        + (done.length ? `<details class="tm-draft"><summary>Done (${done.length})</summary><ul class="rows">${done.map(actRow).join('')}</ul></details>` : '');
  }

  /* ---------- the searchable history (Fri Dec 18, 2026) ---------- */
  const EVENT = { created: 'Filed', revised: 'Revised', deferred: 'Deferred', discuss: 'Sent to the Boardroom', on_agenda: 'On a meeting agenda',
    decided: 'Decided', confirm: 'Confirmed', not_confirm: 'Not confirmed', change: 'Revision asked', installed: 'Installed', withdrawn: 'Withdrawn',
    done: 'Finished', failed: 'Needs your Chief of Staff' };
  const hist = { q: '' };
  function historyHtml() {
    const q = hist.q.trim().toLowerCase();
    const all = cards().slice().sort((a, b) => String(b.updated || b.created).localeCompare(String(a.updated || a.created)));
    const text = d => [d.id, d.title, d.detail, d.on_confirm, d.result && d.result.text, Object.values(d.brief || {}).join(' ')].join(' ').toLowerCase();
    const hits = q ? all.filter(d => text(d).includes(q)) : all;
    if (!hits.length) return `<p class="dc-n">${q ? 'No decision matches those words.' : 'No decisions yet.'}</p>`;
    return `<ul class="rows dc-hist">${hits.slice(0, 60).map(d => `<li class="row"><span class="row-body"><span class="row-t"><span class="cm-mono">${esc(d.id)}</span> ${esc(d.title)}</span>
      <span class="row-m">${esc(STATE[d.state] || d.state)} · filed ${esc(when(d.created))}${d.decision && d.decision.at ? ` · ${esc(CHOICE[d.decision.choice] || d.decision.choice)} ${esc(when(d.decision.at))}` : ''}${d.result && d.result.text ? ` · ${esc(d.result.text)}` : ''}${d.doc ? ` · <a href="${esc(d.doc)}">document</a>` : ''}</span>
      ${(a => a ? `<span class="row-m">Action: ${esc(a.task)} · ${esc(a.owner_name)} · due ${esc(fDate(a.due))} · ${esc(a.late ? 'Late' : a.progress)}</span>` : '')(ACTS().find(a => a.decision === d.id))}
      ${(d.history || []).length ? `<span class="row-m">${(d.history || []).slice(-4).map(h => `${esc(EVENT[h.event] || h.event)} ${esc(when(h.at))}${h.until ? ` (until ${esc(fDate(h.until))})` : ''}${h.meeting ? ` (${esc(h.meeting)})` : ''}`).join(' · ')}</span>` : ''}</span></li>`).join('')}</ul>
      ${hits.length > 60 ? `<p class="dc-n">Showing 60 of ${hits.length}. Search to narrow them.</p>` : ''}`;
  }
  function drawHistory() {
    const box = document.querySelector('[data-dc-history]');
    if (!box) return;
    if (!box.querySelector('[data-dc-q]')) {
      box.innerHTML = `<label class="dc-l" for="dc-q">Search every decision: words, card number or outcome</label>
        <input id="dc-q" type="search" data-dc-q autocomplete="off" placeholder="For example D-0005, sponsor or installed"><div data-dc-hits></div>`;
      box.querySelector('[data-dc-q]').addEventListener('input', e => { hist.q = e.target.value; box.querySelector('[data-dc-hits]').innerHTML = historyHtml(); });
    }
    box.querySelector('[data-dc-hits]').innerHTML = historyHtml();
  }
  const drawExtra = () => { drawHistory(); drawActions(); };
  setInterval(drawExtra, 5000);
  document.addEventListener('DOMContentLoaded', drawExtra);
  setTimeout(drawExtra, 600);
  function decidedRows() {
    return cards().filter(d => d.decision && ['done', 'not_confirmed', 'failed', 'confirmed', 'working', 'waiting'].includes(d.state) && d.decision.at)
      .sort((a, b) => String(b.decision.at).localeCompare(String(a.decision.at))).slice(0, 12)
      .map(d => `<li class="row">${sig(d.state === 'done' ? 'done' : 'setup')}<span class="row-body"><span class="row-t">${esc(d.title)}</span>
        <span class="row-m">${esc(CHOICE[d.decision.choice] || d.decision.choice)} in your HQ app · ${esc(when(d.decision.at))} · v${esc(d.decision.v)}${d.result && d.result.text ? ` · ${esc(d.result.text)}` : ''}</span></span>
        <span class="ops-st ops-st--${STATE_ST[d.state] || 'scheduled'}">${esc(CHOICE[d.decision.choice] || '')}</span></li>`).join('');
  }

  /* ---------- Defer, Ask a question, Discuss in Boardroom (Fri Dec 18, 2026) ---------- */
  async function act(card, msg, said) {
    const a = acts(), note = card.querySelector('[data-dc-note]');
    if (!a) { UI.toast(inApp() ? 'This needs the latest HQ app.' : 'Open your AUTONUITY HQ app to use this.'); return; }
    let r;
    try { r = await a.postMessage(msg); } catch (e) { r = { ok: false, error: String((e && e.message) || e) }; }
    if (r && r.ok) {
      UI.toast(said, 6000);
      if (note) note.textContent = said;
      if (window.HQTeam && window.HQTeam.reload) [0, 1500, 6000].forEach(ms => setTimeout(() => window.HQTeam.reload(), ms));
    } else {
      const why = String((r && r.error) || 'The app could not record it.');
      if (note) note.textContent = `Not recorded: ${why}`;
      UI.toast(`Not recorded: ${why}`, 8000);
    }
  }
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-dc-defer], [data-dc-until], [data-dc-ask], [data-dc-discuss]');
    if (!b || b.disabled) return;
    const card = b.closest('[data-hq-card]'), id = card && card.getAttribute('data-hq-card');
    const d = id && cards().find(x => x.id === id);
    if (!d) return;
    if (b.hasAttribute('data-dc-defer')) {
      const box = card.querySelector('.dc-defer'); if (!box) return;
      box.hidden = !box.hidden; b.setAttribute('aria-expanded', String(!box.hidden));
    } else if (b.hasAttribute('data-dc-until')) {
      let until;
      if (b.getAttribute('data-dc-until') === 'date') until = (card.querySelector('[data-dc-date]') || {}).value;
      else { const t = new Date(`${todayIso()}T12:00:00`); t.setDate(t.getDate() + Number(b.getAttribute('data-dc-until'))); until = t.toISOString().slice(0, 10); }
      if (!until) { UI.toast('Choose a date first.'); return; }
      act(card, { action: 'decision-defer', id: d.id, until }, `Deferred until ${fDate(until)}. It waits with the cards that can wait, then comes back.`);
    } else if (b.hasAttribute('data-dc-discuss')) {
      act(card, { action: 'decision-discuss', id: d.id }, 'On the agenda for the next Boardroom meeting. The card keeps waiting for your own press.');
    } else if (b.hasAttribute('data-dc-ask')) {
      if (!window.HQInbox || !window.HQInbox.openWith) { UI.toast('Your Inbox is not ready yet. Try again in a moment.'); return; }
      window.HQInbox.openWith(d.by, { text: `About ${d.id} (version ${d.v}, “${d.title}”): ` });
      location.hash = '#inbox';
    }
  });

  /* ---------- your press: shown here, recorded by the app ---------- */
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-dc-change], [data-dc-cancel]');
    if (!b) return;
    const card = b.closest('[data-hq-card]'), box = card && card.querySelector('.dc-change');
    if (!box) return;
    const open = b.hasAttribute('data-dc-change') ? box.hidden : false;
    box.hidden = !open;
    const t = card.querySelector('[data-dc-change]');
    if (t) t.setAttribute('aria-expanded', String(open));
    if (open) { const ta = box.querySelector('textarea'); if (ta) ta.focus(); }
  });
  const SAID = { confirm: 'Confirmed. Your team is finishing it now.', not_confirm: 'Not confirmed. Nothing will be done.',
    change: 'Change sent. Your Chief of Staff is revising it; the new version comes back here.' };
  document.addEventListener('hq-decided', e => {
    const b = e.target, card = b.closest && b.closest('[data-hq-card]');
    let r = {};
    try { r = JSON.parse(b.getAttribute('data-hq-result') || '{}'); } catch (err) { r = {}; }
    b.removeAttribute('data-hq-result');
    const note = card && card.querySelector('[data-dc-note]');
    const choice = b.getAttribute('data-hq-decide');
    if (r.ok) {
      UI.toast(SAID[choice] || 'Recorded.', 6000);
      if (note) note.textContent = SAID[choice] || 'Recorded.';
      if (window.HQTeam && window.HQTeam.reload) window.HQTeam.reload();
      [1500, 6000, 15000].forEach(ms => setTimeout(() => window.HQTeam && window.HQTeam.reload && window.HQTeam.reload(), ms));
    } else {
      const why = String(r.error || 'The app could not record it.');
      if (note) note.textContent = `Not recorded: ${why}`;
      UI.toast(`Not recorded: ${why}`, 8000);
    }
  });

  window.HQDecide = { html, waiting: () => waiting().length, decidedRows, buttons, inApp, history: drawHistory };
})();
