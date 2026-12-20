/* =============================================================================
   AUTONUITY™ HQ · Today, simply · v1 · Wed Dec 16, 2026 · v2 · Thu Dec 17, 2026 (the next milestone, at the end)
   Your executive communication standard on the Today page: a simple daily overview, one recommended next action at a
   time, and the complete business overview whenever you choose (the full Today page, unchanged, one click away).
   Reads only what the page already has: today's priorities from Interface/hq-income-data.js (income.py build). The
   decisions waiting for you and your unread messages are filled in by hq-home.js and hq-inbox.js.
   It changes nothing in the HQ, sends nothing and saves nothing.
   ============================================================================= */
(() => {
  'use strict';
  const view = document.getElementById('view-today'), card = document.querySelector('[data-today-simple]');
  if (!view || !card) return;
  const esc = (window.HQUI && window.HQUI.esc) || (s => String(s == null ? '' : s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`));
  const $ = (s, el = card) => el.querySelector(s);
  const NUM = ['no', 'one', 'two', 'three'];
  const I = window.HQ_INCOME || null, T = (I && I.today) || null;
  const list = T && Array.isArray(T.priorities) ? T.priorities.filter(p => p && p.state === 'open').slice(0, 3) : [];
  const todayToronto = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Toronto', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
  const stale = !!(T && !I.fictional && T.date && T.date < todayToronto);
  const fromDay = T && T.prepared_for_utc ? new Intl.DateTimeFormat('en-CA', { weekday: 'long', month: 'short', day: 'numeric' }).format(new Date(T.prepared_for_utc)) : '';
  const st = { show: 'none', i: 0, full: false };
  const who = id => { const r = (((window.HQ_WORKFORCE || {}).roles) || []).find(x => x.id === id); return r ? `${r.name}, ${r.title}` : 'your team'; };

  function say() {
    if (!T) return 'Today’s list isn’t ready yet. Your full business overview is one click away.';
    const n = list.length, of = stale ? ` on your latest list, from ${fromDay}` : ' today';
    if (!n) return stale ? `Your latest list, from ${fromDay}, is clear.` : 'Your list for today is clear. Nice work.';
    return n === 1 ? `You have one priority${of}. Shall we start with it?`
      : `You have ${NUM[n]} priorities${of}. Shall we start with the most important one?`;
  }
  function itemHtml(p, k, n, one) {
    const meta = [n > 1 ? `${k + 1} of ${n}` : '', p.deadline ? `Due ${p.deadline}` : 'No date set', p.owner && p.owner !== 'founder' ? `With ${who(p.owner)}` : ''].filter(Boolean).join(' · ');
    return `<li class="td-item"><p class="td-meta">${esc(meta)}</p><h3 class="td-title">${esc(p.title)}</h3>
      ${p.reason ? `<p class="td-why">${esc(p.reason)}</p>` : ''}
      ${p.action ? `<details class="td-more"><summary>View Details</summary><p>${esc(p.action)}</p></details>` : ''}
      ${one && n > 1 ? `<div class="td-acts"><button class="btn" type="button" data-td-next>${k + 1 < n ? 'Next one' : 'Back to the first'}</button></div>` : ''}</li>`;
  }
  function render() {
    const n = list.length;
    const opts = n ? `<div class="td-acts" role="group" aria-label="Quick answers">
        <button class="btn btn-primary" type="button" data-td-show="one" aria-pressed="${st.show === 'one'}">${n === 1 ? 'Show me' : 'Let’s start'}</button>
        ${n > 1 ? `<button class="btn" type="button" data-td-show="all" aria-pressed="${st.show === 'all'}">Show me all ${esc(NUM[n])}</button>` : ''}</div>` : '';
    const body = st.show === 'one' && n ? `<ol class="td-list">${itemHtml(list[st.i], st.i, n, true)}</ol>`
      : st.show === 'all' && n ? `<ol class="td-list">${list.map((p, k) => itemHtml(p, k, n, false)).join('')}</ol>` : '';
    const overdue = T && T.lists && Array.isArray(T.lists.money_overdue) ? T.lists.money_overdue.length : 0;
    $('[data-td-say]').textContent = say();
    $('[data-td-body]').innerHTML = opts + (body ? `<div class="td-show" aria-live="polite">${body}</div>` : '')
      + (stale ? `<p class="td-note">This list was prepared for ${esc(fromDay)}. Ask your Chief of Staff for today’s.</p>` : '')
      // Fri Dec 18, 2026 (master upgrade, section 13): the founder's status legend (hq-ops.css), 🟠 Delayed / At risk, same words.
      + (overdue ? `<p class="td-note td-risk"><span class="ops-st ops-st--at_risk">Money overdue</span> ${overdue} payment${overdue === 1 ? '' : 's'}. <a href="#pipeline">See them</a></p>` : '')
      + (I && I.fictional ? '<p class="td-note"><span class="tag">Fictional test</span></p>' : '');
  }
  function setFull(on) {
    st.full = on;
    view.classList.toggle('is-simple', !on);
    const b = $('[data-td-full]');
    b.setAttribute('aria-expanded', String(on));
    b.querySelector('span').textContent = on ? 'Back to the simple view' : 'View the full business overview';
  }
  card.addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.tdShow) { st.show = st.show === b.dataset.tdShow ? 'none' : b.dataset.tdShow; st.i = 0; render(); return; }
    if (b.hasAttribute('data-td-next')) { st.i = (st.i + 1) % list.length; render(); const f = $('[data-td-next]'); if (f) f.focus(); return; }
    if (b.hasAttribute('data-td-full')) { setFull(!st.full); if (st.full) { const k = view.querySelector('.kpis'); if (k) k.scrollIntoView({ block: 'start', behavior: 'smooth' }); } }
  });
  render();
  setFull(false);
})();

/* -----------------------------------------------------------------------------
   v2 · Thu Dec 17, 2026 · The next milestone under your greeting (your request: “Keep milestone information dynamically
   updated as business plans evolve”). Reads HQ_DATA.heroMilestones from Interface/hq-data.js, which the page re-reads every
   minute. Shows the first milestone whose date has not passed (Toronto time); hides the line when none is left.
   It changes nothing in the HQ, sends nothing and saves nothing.
   ----------------------------------------------------------------------------- */
(() => {
  'use strict';
  const box = document.querySelector('[data-milestone]');
  if (!box) return;
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  const dayToronto = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Toronto', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
  const fDay = new Intl.DateTimeFormat('en-US', { timeZone: 'UTC', month: 'long', day: 'numeric', year: 'numeric' });
  let shown = '';
  function next() {
    const D = window.HQ_DATA || {}, today = dayToronto();
    return (Array.isArray(D.heroMilestones) ? D.heroMilestones : [])
      .map(m => (m && typeof m === 'object' ? Object.assign({}, m, { date: m.date === 'launch' ? D.launch : m.date }) : null))
      .filter(m => m && typeof m.date === 'string' && ISO.test(m.date) && m.what && m.date >= today)
      .sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0))[0] || null;
  }
  function render() {
    const m = next(), key = m ? JSON.stringify([m.date, m.what, m.detail]) : '';
    if (key === shown) return;
    shown = key;
    box.hidden = !m;
    if (!m) return;
    const [y, mo, d] = m.date.split('-').map(Number), t = box.querySelector('[data-ms-date]');
    t.dateTime = m.date;
    t.textContent = fDay.format(new Date(Date.UTC(y, mo - 1, d)));
    box.querySelector('[data-ms-what]').textContent = String(m.what);
    const parts = (Array.isArray(m.detail) ? m.detail : [m.detail]).filter(Boolean).map(String), det = box.querySelector('[data-ms-detail]');
    det.textContent = parts.join(' · ');
    det.hidden = !parts.length;
  }
  render();
  setInterval(render, 30000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) setTimeout(render, 1500); });
})();
