/* =============================================================================
   AUTONUITY™ · HQ home page · v1 · Mon Dec 7, 2026
   Renders the eight HQ areas from Interface/hq-data.js. It re-reads that file
   every minute, so the page follows your Chief of Staff's updates with no
   reload.
   Honesty: every state, number and event comes from the data file, and
   nothing is simulated. An agent shows as working only while the data is
   under 30 minutes old.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  const root = document.documentElement;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const esc = UI.esc;
  const FRESH_MIN = 30;   // "working" is shown only while the snapshot is this fresh
  const STALE_DAYS = 2;   // after this, the page asks for a refresh
  const TICKS_KEY = 'eai-hq-week0-ticks';
  const VIEWS = {
    today: ['01', 'Today'], focus: ['02', 'Focus'], approvals: ['03', 'Approvals'], team: ['04', 'Team'], inbox: ['05', 'Inbox'],
    pipeline: ['06', 'Pipeline'], library: ['07', 'Library'], finance: ['08', 'Finance'], governance: ['09', 'Governance'],
    sponsorships: ['10', 'Sponsorships & Partnerships'],   // Wed Dec 16, 2026: the Sponsorship Strategy 2027
    drafts: ['11', 'Drafts'],   // Thu Dec 17, 2026: your Drafts section (Interface/hq-drafts.js)
    boardroom: ['12', 'Boardroom'],   // Thu Dec 17, 2026: the Boardroom, your meetings with the team (Interface/hq-boardroom.js)
    launch: ['13', 'Launch Readiness'],   // Fri Dec 18, 2026: the Launch Readiness Tracker (Interface/hq-launch.js)
    health: ['14', 'System Health'],   // Fri Dec 18, 2026: System Health and business continuity (Interface/hq-health.js)
  };
  const ALIAS = { workforce: 'team', sponsorship: 'sponsorships', partnerships: 'sponsorships', draft: 'drafts', readiness: 'launch', 'system-health': 'health' };   // Mon Dec 14: Workforce is now Team; old #workforce links still open it
  let D = window.HQ_DATA;

  if (!D || !Array.isArray(D.agents)) {
    const launch = $('#launch');
    if (launch) launch.remove();
    const main = $('#main');
    if (main) main.innerHTML = '<div class="glass card" style="margin-top:28px"><p class="eyebrow">HQ data</p><h1 class="next-t">The data file did not load</h1><p>This page expects <code>Interface/hq-data.js</code> next to it. Ask your Chief of Staff to check it.</p></div>';
    return;
  }

  /* ---------- Icons ---------- */
  const ICON = {
    copy: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="5.5" y="5.5" width="8" height="8" rx="2"/><path d="M10.5 3.5V3A1.5 1.5 0 0 0 9 1.5H4A1.5 1.5 0 0 0 2.5 3v5A1.5 1.5 0 0 0 4 9.5h.5"/></svg>',
    done: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5l3.2 3L13 4.5"/></svg>',
    check: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8.5l3.2 3L13 4.5"/></svg>',
    go: '<svg class="go" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4"/></svg>',
  };

  /* ---------- Time ---------- */
  const F = o => new Intl.DateTimeFormat('en-CA', o);
  const fTime = F({ hour: 'numeric', minute: '2-digit' });
  const fClock = F({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
  const fDay = F({ weekday: 'short', month: 'short', day: 'numeric' });
  const fMD = F({ month: 'short', day: 'numeric' });
  const fLong = F({ weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' });
  const fFull = F({ weekday: 'long', month: 'long', day: 'numeric' });
  const day = s => { const [y, m, d] = String(s).slice(0, 10).split('-').map(Number); return new Date(y, m - 1, d); };
  const today0 = () => { const n = new Date(); return new Date(n.getFullYear(), n.getMonth(), n.getDate()); };
  const daysTo = s => Math.round((day(s) - today0()) / 864e5);
  const sameDay = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
  const when = iso => { const d = new Date(iso); return sameDay(d, new Date()) ? fTime.format(d) : `${fDay.format(d)}, ${fTime.format(d)}`; };
  function ago(iso) {
    const m = Math.floor((Date.now() - Date.parse(iso)) / 6e4);
    if (m < 1) return 'just now';
    if (m < 60) return `${m} min ago`;
    const h = Math.floor(m / 60);
    if (h < 24) return h === 1 ? '1 hour ago' : `${h} hours ago`;
    const d = Math.floor(h / 24);
    return d === 1 ? 'yesterday' : `${d} days ago`;
  }
  function dueText(s) {
    const n = daysTo(s), base = fDay.format(day(s));
    if (n < -1) return `${base} · ${-n} days ago`;
    if (n === -1) return `${base} · yesterday`;
    if (n === 0) return `${base} · today`;
    if (n === 1) return `${base} · tomorrow`;
    return `${base} · in ${n} days`;
  }
  const ageMin = () => (Date.now() - Date.parse(D.updated)) / 6e4;
  const isFresh = () => ageMin() <= FRESH_MIN;

  /* ---------- Real states ---------- */
  const sig = (k, label) => (label
    ? `<span class="sig sig-${k}" role="img" aria-label="${esc(label)}"></span>`
    : `<span class="sig sig-${k}" aria-hidden="true"></span>`);
  const byId = id => D.agents.find(a => a.id === id);
  const waitingCount = () => D.approvals.waiting.length + (window.HQTeam ? window.HQTeam.waiting() : 0) + (window.HQDecide ? window.HQDecide.waiting() : 0);
  function agentView(a) {
    switch (a.state) {
      case 'human': return { k: 'human', label: a.note || 'Final authority', short: a.role };
      case 'working':
        if (isFresh()) return { k: 'working', label: a.now ? `Working now: ${a.now}` : 'Working now', short: 'Working now' };
        return { k: 'ready', label: `Last active ${when(D.updated)}`, short: `Last active ${when(D.updated)}` };
      case 'awaiting':
        if (!waitingCount()) return { k: 'ready', label: 'Ready', short: 'Ready' };
        return { k: 'awaiting', label: `Waiting for you · ${waitingCount()}`, short: `Waiting for you · ${waitingCount()}` };
      case 'setup': return { k: 'setup', label: `Being set up · ${a.starts}`, short: `Set up ${a.starts}` };
      case 'later': return { k: 'later', label: `Later · earliest ${a.earliest}`, short: `Later · ${a.earliest}` };
      default: return { k: 'ready', label: 'Ready', short: 'Ready' };
    }
  }
  function linkKind(a) {
    const p = byId(a.reportsTo);
    const k = agentView(a).k;
    if (k === 'working' && p && (p.state === 'human' || agentView(p).k === 'working')) return 'active';
    if (k === 'awaiting' && p && p.state === 'human') return 'awaiting';
    if (k === 'setup') return 'setup';
    if (k === 'later') return 'later';
    return 'idle';
  }

  /* ---------- Header, greeting and freshness ---------- */
  function phaseLabel() {
    const n = Math.floor((today0() - day(D.day1)) / 864e5);
    if (n < 0) return 'Week 0';
    if (n < 90) return `Week ${Math.floor(n / 7) + 1} of the 90 days`;
    return 'Beyond Day 90';
  }
  function renderMeta() {
    const now = new Date(), h = now.getHours();
    const greet = h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
    $$('[data-greeting]').forEach(el => { el.textContent = greet; });
    $$('[data-founder]').forEach(el => { el.textContent = D.founder.first; });
    $$('[data-today-date]').forEach(el => { el.textContent = fLong.format(now); });
    const n = daysTo(D.launch), launchDay = fFull.format(day(D.launch));
    const lede = $('[data-launch-lede]');
    if (lede) {
      lede.innerHTML = n > 0
        ? `${esc(phaseLabel())} of building a globally recognized company. The public launch is <strong>${n}&nbsp;${n === 1 ? 'day' : 'days'} away</strong>, on ${esc(launchDay)}.`
        : n === 0 ? `<strong>Today is the public launch.</strong> ${esc(phaseLabel())} of building a globally recognized company.`
        : `${esc(phaseLabel())} of building a globally recognized company. You launched publicly on ${esc(launchDay)}.`;
    }
    $$('[data-days-word]').forEach(el => { el.textContent = n === 1 ? 'day' : 'days'; });
    updateFresh();
  }
  function updateFresh() {
    const t = when(D.updated), a = ago(D.updated);
    $$('[data-updated]').forEach(el => { el.textContent = t; });
    $$('[data-fresh]').forEach(el => { el.textContent = `Updated ${t} · ${a}`; });
    const s = $('[data-stale]');
    if (s) {
      const days = Math.floor(ageMin() / 1440);
      s.hidden = days < STALE_DAYS;
      if (!s.hidden) s.textContent = `This snapshot is ${days} days old. Ask your Chief of Staff to refresh it, so that every state here is current.`;
    }
  }

  /* ---------- Key figures ---------- */
  function figures() {
    const initial = D.agents.filter(a => a.group === 'initial');
    return {
      days: Math.max(0, daysTo(D.launch)),
      waiting: waitingCount(),
      spend: D.finance.newMonthly,
      agents: window.HQTeam ? window.HQTeam.inService() : initial.filter(a => ['working', 'awaiting', 'ready'].includes(a.state)).length,
      agentsOf: window.HQTeam ? window.HQTeam.total() : initial.length,
    };
  }
  function renderFigures(animate) {
    const c = figures();
    $$('[data-count]').forEach(el => {
      const k = el.dataset.count;
      if (!(k in c)) return;
      el.dataset.target = String(c[k]);
      if (animate) UI.countTo(el, c[k]);
      else if (el.dataset.shown == null) el.textContent = UI.fmtNum.format(c[k]);
    });
    $$('[data-of="agents"]').forEach(el => { el.textContent = `of ${c.agentsOf}`; });
    $$('[data-waiting-count]').forEach(el => { el.textContent = String(c.waiting); });
    $$('[data-waiting-badge]').forEach(el => { el.hidden = c.waiting === 0; });
  }

  /* ---------- Approvals ---------- */
  function apprHtml(a, rich, isNew) {
    const timing = a.due ? `Due ${dueText(a.due)}` : `Requested ${when(a.requested)}`;
    return `<li class="appr${isNew ? ' is-new' : ''}">
      ${sig('awaiting', 'Waiting for you')}
      <div>
        <p class="appr-t">${esc(a.title)}</p>
        ${rich && a.detail ? `<p class="appr-d">${esc(a.detail)}</p>` : ''}
        <p class="appr-meta"><span>${esc(timing)}</span><span>Reply <q>${esc(a.reply)}</q></span></p>
      </div>
      <div class="appr-actions">
        <button class="btn" type="button" data-copy="${esc(a.reply)}">${ICON.copy}<span>Copy reply</span></button>
        ${rich && a.doc ? `<a class="btn btn-ghost" href="${esc(a.doc)}">Read it</a>` : ''}
      </div>
    </li>`;
  }
  function renderApprovals(ctx) {
    const seen = ctx && ctx.seenApprovals;
    const w = D.approvals.waiting;
    $$('[data-approvals]').forEach(host => {
      const rich = host.dataset.approvals === 'full';
      const gate = window.HQTeam ? window.HQTeam.gateHtml(rich) : '';
      const cards = window.HQDecide ? window.HQDecide.html(rich) : '';   // decision cards: Confirm, Not confirm, Change (Thu Dec 17)
      host.innerHTML = (w.length || gate || cards) ? cards + gate + w.map(a => apprHtml(a, rich, !!seen && !seen.has(a.id))).join('') : '<li class="empty">Nothing is waiting for you.</li>';
    });
    $$('[data-decided]').forEach(host => {
      host.innerHTML = (window.HQDecide ? window.HQDecide.decidedRows() : '') + D.approvals.decided.map(d => {
        const at = new Date(d.at);
        return `<li class="row">${sig('done')}<span class="row-body"><span class="row-t">${esc(d.title)}</span><span class="row-m"><q>${esc(d.words)}</q> · ${esc(fDay.format(at))}, ${esc(fTime.format(at))}</span></span><span class="ops-st ops-st--done">${esc(d.outcome)}</span></li>`;   // the legend (Dec 18, section 13)
      }).join('');
    });
  }

  /* ---------- Focus ---------- */
  function renderFocus() {
    $$('[data-priorities]').forEach(host => { host.innerHTML = D.priorities.map(p => `<li><span><b>${esc(p.title)}</b>${esc(p.detail)}</span></li>`).join(''); });
    const next = $('[data-next]');
    if (next) {
      const p = D.priorities[0];
      next.innerHTML = p ? `<h2 class="next-t">${esc(p.title)}</h2><p>${esc(p.detail)}</p>` : '<h2 class="next-t">Nothing urgent</h2><p>Your Chief of Staff adds the next action here.</p>';
    }
    const order = $('[data-order]');
    if (order) order.innerHTML = D.order.map((t, i) => `<li><span>${i + 1}</span>${esc(t)}</li>`).join('');
    const rhythm = $('[data-rhythm]');
    if (rhythm) {
      const total = D.rhythm.reduce((s, r) => s + r.mins, 0) || 1;
      rhythm.innerHTML = D.rhythm.map(r => `<div class="meter"><div class="meter-top"><span>${esc(r.label)}</span><b>${r.mins} <small>min</small></b></div><div class="meter-bar" aria-hidden="true"><i data-v="${(r.mins / total).toFixed(4)}"></i></div></div>`).join('');
    }
  }
  const ticks = () => { try { return new Set(JSON.parse(localStorage.getItem(TICKS_KEY) || '[]')); } catch (e) { return new Set(); } };
  const saveTicks = s => { try { localStorage.setItem(TICKS_KEY, JSON.stringify(Array.from(s))); } catch (e) { /* storage blocked */ } };
  function week0Meta(t, m) {
    const official = !!t.done, mine = !official && m.has(t.n);
    const parts = [`By ${esc(t.byText || fDay.format(day(t.by)))}`];
    if (t.note) parts.push(esc(t.note));
    // Fri Dec 18, 2026 (master upgrade, section 13): the founder's seven-colour legend (hq-ops.css), with the same words.
    let tags = t.needs ? `<span class="ops-st ops-st--attention">Needs ${esc(t.needs)}</span>` : '';
    if (official) tags += ' <span class="ops-st ops-st--done">Recorded</span>';
    else if (mine) tags += ' <span class="ops-st ops-st--in_progress">Ticked on this Mac</span>';
    return parts.join(' · ') + (tags ? ` · ${tags.trim()}` : '');
  }
  function renderWeek0() {
    const host = $('[data-week0]');
    if (!host) return;
    const m = ticks();
    host.innerHTML = D.week0.map(t => {
      const done = !!t.done || m.has(t.n);
      return `<li class="check${done ? ' is-done' : ''}" data-n="${t.n}">
        <button class="cbox" type="button" role="checkbox" aria-checked="${done}"${t.done ? ' aria-disabled="true"' : ''} aria-label="${esc(t.task)}">${ICON.check}</button>
        <span><span class="check-t">${esc(t.task)}</span><span class="check-m">${week0Meta(t, m)}</span></span>
        <span class="check-time">${t.mins} min</span></li>`;
    }).join('');
    week0Progress();
  }
  function week0Progress() {
    const el = $('[data-week0-progress]');
    if (!el) return;
    const m = ticks(), total = D.week0.length;
    const isDone = t => !!t.done || m.has(t.n);
    const done = D.week0.filter(isDone).length;
    const left = D.week0.filter(t => !isDone(t)).reduce((s, t) => s + t.mins, 0);
    $('[data-w0-left]', el).textContent = left ? `About ${left} min left` : 'All done';
    $('[data-w0-done]', el).textContent = String(done);
    $('[data-w0-total]', el).textContent = String(total);
    const bar = $('.meter-bar', el);
    bar.setAttribute('aria-valuenow', String(done));
    bar.setAttribute('aria-valuemax', String(total));
    const i = $('i', bar);
    i.dataset.v = String(total ? done / total : 0);
    if (!el.closest('.view[hidden]') && !el.closest('.is-pre')) i.style.setProperty('--v', i.dataset.v);
  }

  /* ---------- Workforce ---------- */
  const SLOT = { founder: [1, 2], cos: [2, 2], ethics: [2, 3], research: [3, 1], technology: [3, 2], marketing: [3, 3] };
  // Each person's name, from the registry (Interface/hq-workforce.js), so a rename shows here too (Thu Dec 17, 2026: “also
  // name the rest of the agents who do not have a name please”). Areas with no one named keep their title.
  const person = a => { const r = ((window.HQ_WORKFORCE || {}).roles || []).find(x => x.hq_id === a.id && x.name); return r ? r.name : ''; };
  const shown = a => { const p = a.state === 'human' ? '' : person(a); return p ? `${p} · ${a.name}` : a.name; };
  let selected = 'cos';
  function nodeHtml(a) {
    const v = agentView(a);
    const slot = SLOT[a.id] ? ` style="grid-row:${SLOT[a.id][0]};grid-column:${SLOT[a.id][1]}"` : '';
    return `<button class="node is-${v.k}${a.state === 'human' ? ' is-human' : ''}${a.state === 'later' ? ' is-later' : ''}" type="button" data-agent="${esc(a.id)}" aria-pressed="${a.id === selected}"${slot}>
      ${sig(v.k)}<span class="node-name">${esc(shown(a))}</span><span class="node-state">${esc(v.short)}</span></button>`;
  }
  function renderGlance() {
    const host = $('[data-glance]');
    if (!host) return;
    const initial = D.agents.filter(a => a.group === 'initial');
    const later = D.agents.filter(a => a.group === 'later');
    host.innerHTML = initial.map(a => {
      const v = agentView(a);
      return `<li class="row">${sig(v.k)}<span class="row-body"><span class="row-t">${esc(shown(a))}</span><span class="row-m">${esc(v.label)}</span></span></li>`;
    }).join('') + (later.length ? `<li class="row">${sig('later')}<span class="row-body"><span class="row-t">Later, each on a proven need</span><span class="row-m">${esc(later.map(a => shown(a)).join(' · '))}</span></span></li>` : '');
  }
  function renderOrg() {
    const host = $('[data-org]');
    if (!host) return;
    const placed = D.agents.filter(a => SLOT[a.id]);
    const lane = D.agents.filter(a => !SLOT[a.id]);
    host.innerHTML = '<svg class="org-links" aria-hidden="true"></svg>' + placed.map(nodeHtml).join('') +
      (lane.length ? `<div class="org-lane" style="grid-row:4"><p class="org-lane-t">Later · each on a proven need, coordinated by your Chief of Staff</p>${lane.map(nodeHtml).join('')}</div>` : '');
    renderDetail(false);
    requestAnimationFrame(drawLinks);
  }
  function renderDetail(animate) {
    const host = $('[data-agent-detail]');
    if (!host) return;
    const a = byId(selected) || byId('cos');
    const v = agentView(a);
    const rows = [];
    if (a.state === 'human') {
      rows.push(['Role', a.role], ['Authority', a.note], ['Decides', 'Everything external: publishing, contacting anyone, spending, accounts, contracts, agents and permissions']);
    } else {
      rows.push(['Status', v.label]);
      if (a.now && v.k !== 'ready') rows.push(['Now', a.now]);
      rows.push(['Delivers', a.delivers]);
      if (a.first) rows.push(['First task', a.first]);
      if (a.trigger) rows.push(['Starts when', a.trigger]);
      rows.push(['Reports to', a.reportsTo === 'founder' ? 'You, directly' : 'The Chief of Staff, and through it to you']);
      rows.push(['May do', D.agentRules]);
    }
    host.innerHTML = `<div class="ad${animate ? ' is-swap' : ''}"><p class="eyebrow">${a.state === 'human' ? 'Human' : 'Agent'} · selected</p>
      <h2 class="ad-name">${sig(v.k)}${esc(shown(a))}</h2>
      <dl>${rows.map(([k, val]) => `<div><dt>${esc(k)}</dt><dd>${esc(val)}</dd></div>`).join('')}</dl></div>`;
  }
  function drawLinks() {
    const org = $('[data-org]');
    const svg = org && $('.org-links', org);
    if (!svg || !org.offsetWidth || getComputedStyle(svg).display === 'none') return;
    const box = org.getBoundingClientRect();
    const at = id => {
      const n = $(`.node[data-agent="${id}"]`, org);
      if (!n || n.closest('.org-lane')) return null;
      const r = n.getBoundingClientRect();
      return { cx: r.left - box.left + r.width / 2, top: r.top - box.top, bottom: r.bottom - box.top };
    };
    svg.setAttribute('viewBox', `0 0 ${Math.round(box.width)} ${Math.round(box.height)}`);
    const out = [];
    D.agents.forEach(a => {
      if (!a.reportsTo) return;
      const p = at(a.reportsTo), c = at(a.id);
      if (!p || !c) return;
      const y1 = p.bottom + 1, y2 = c.top - 1, my = (y1 + y2) / 2;
      const d = Math.abs(p.cx - c.cx) < 1 ? `M${p.cx},${y1} L${c.cx},${y2}` : `M${p.cx},${y1} C${p.cx},${my} ${c.cx},${my} ${c.cx},${y2}`;
      const hot = (a.id === selected || a.reportsTo === selected) ? ' is-hot' : '';
      out.push(`<path class="l-${linkKind(a)}${hot}" d="${d}"/>`);
    });
    svg.innerHTML = out.join('');
  }
  function renderDepts() {
    const host = $('[data-depts]');
    if (!host) return;
    host.innerHTML = D.departments.map(d => {
      // Fri Dec 18, 2026 (master upgrade, section 13): a department's mode uses the founder's seven-colour legend, same word.
      const chip = d.mode === 'Active' ? 'ops-st ops-st--done' : d.mode === 'Light' ? 'ops-st ops-st--in_progress' : 'ops-st ops-st--scheduled';
      const folder = d.folder === 'live' ? `${sig('ready')}In use · ${esc(d.inside)}` : `Folder from ${esc(d.opens)}`;
      return `<li class="dept${d.folder === 'live' ? ' is-live' : ''}"><span class="dept-code">${esc(d.code)}</span><span class="dept-name">${esc(d.name)}</span><span class="dept-owner">${esc(d.owner)}</span>
        <span class="dept-foot"><span class="${chip}">${esc(d.mode)}</span><span>${folder}</span></span></li>`;
    }).join('');
  }
  function renderAgents() { renderGlance(); renderOrg(); }

  /* ---------- Activity ---------- */
  function renderFeed(ctx) {
    const seen = ctx && ctx.seenActivity;
    const sorted = D.activity.slice().sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
    $$('[data-feed]').forEach(host => {
      const limit = Number(host.dataset.limit || 0);
      let lastDay = '';
      host.innerHTML = (limit ? sorted.slice(0, limit) : sorted).map(e => {
        const d = new Date(e.at), dk = d.toDateString();
        let head = '';
        if (dk !== lastDay) { lastDay = dk; head = `<li class="feed-day">${esc(sameDay(d, new Date()) ? 'Today' : fFull.format(d))}</li>`; }
        const you = e.who === 'you';
        return `${head}<li class="feed-i${you ? ' is-you' : ''}${seen && !seen.has(e.id) ? ' is-new' : ''}">
          <time datetime="${esc(e.at)}">${esc(fClock.format(d))}</time><span class="feed-dot" aria-hidden="true"></span>
          <span class="feed-body"><span class="feed-t">${esc(e.what)}</span><span class="feed-m"><span class="feed-who">${you ? 'You' : 'Chief of Staff'}</span>${e.detail ? ` · ${esc(e.detail)}` : ''} · <span data-ago="${esc(e.at)}">${esc(ago(e.at))}</span></span></span></li>`;
      }).join('');
    });
  }

  /* ---------- Roads: real dates and real states ---------- */
  function progressAlong(items) {
    const ts = items.map(m => day(m.date).getTime()), now = Date.now();
    if (ts.length < 2 || now <= ts[0]) return 0;
    if (now >= ts[ts.length - 1]) return 1;
    for (let i = 0; i < ts.length - 1; i++) if (now < ts[i + 1]) return (i + (now - ts[i]) / (ts[i + 1] - ts[i])) / (ts.length - 1);
    return 1;
  }
  function renderRoads() {
    const t0 = today0();
    $$('[data-road]').forEach(host => {
      const items = host.dataset.road === 'today' ? D.milestones.filter(m => m.today) : D.milestones;
      const nextIdx = items.findIndex(m => m.state !== 'done' && day(m.date) >= t0);
      host.style.setProperty('--n', String(items.length));
      host.dataset.p = progressAlong(items).toFixed(4);
      host.innerHTML = `<div class="road-track" aria-hidden="true"><i class="road-fill"></i><i class="road-now"><span>Today</span></i></div>
        <ol class="road-stops">${items.map((m, i) => {
          const st = m.state === 'done' ? 'is-done' : m.state === 'waiting' ? 'is-waiting' : 'is-upcoming';
          const status = m.state === 'done' ? 'Done' : m.state === 'waiting' ? 'Waiting for you' : 'Planned';
          return `<li class="stop ${st}${m.key ? ' is-key' : ''}"><span class="stop-dot" aria-hidden="true"></span>
            <time datetime="${esc(m.date)}">${esc(m.dateText || fMD.format(day(m.date)))}</time><b>${esc(m.label)}</b>${m.note ? `<span class="stop-note">${esc(m.note)}</span>` : ''}<span class="vh">${status}</span>${i === nextIdx ? '<span class="stop-next">Next</span>' : ''}</li>`;
        }).join('')}</ol>`;
    });
  }

  /* ---------- Pipeline, library, finance and governance ---------- */
  function meterHtml(m) {
    const v = m.target ? Math.min(1, m.now / m.target) : 0;
    return `<div class="meter"><div class="meter-top"><span>${esc(m.label)}</span><b>${UI.fmtNum.format(m.now)} <small>/ ${UI.fmtNum.format(m.target)}</small></b></div>
      <div class="meter-bar" role="progressbar" aria-label="${esc(m.label)}" aria-valuemin="0" aria-valuemax="${m.target}" aria-valuenow="${m.now}"><i data-v="${v.toFixed(4)}"></i></div>${m.note ? `<span class="meter-note">${esc(m.note)}</span>` : ''}</div>`;
  }
  function renderPipeline() {
    const host = $('[data-scorecard]');
    if (host) host.innerHTML = D.scorecard.map(meterHtml).join('');
    const s = $('[data-safety]');
    if (s) {
      s.innerHTML = `<div class="fig"><dt>External actions without your approval</dt><dd>${D.safety.externalWithoutApproval}<small>Target: 0</small></dd></div>
        <div class="fig"><dt>Privacy incidents</dt><dd>${D.safety.privacyIncidents}<small>Target: 0</small></dd></div>`;
    }
  }
  function renderLibrary() {
    const host = $('[data-library]');
    if (!host) return;
    host.innerHTML = D.library.map(d => `<li><a href="${esc(d.href)}"><span class="ftype">${esc(d.type)}</span><span class="t">${esc(d.title)}</span><span class="p">${esc(d.note || '')}</span>${ICON.go}</a></li>`).join('');
  }
  function renderFinance() {
    const f = D.finance, n = x => UI.fmtNum.format(x);
    const figs = $('[data-figs]');
    if (figs) {
      figs.innerHTML = `<div class="fig"><dt>Revenue to date</dt><dd>C$${n(f.revenue)}<small>${f.revenue ? 'Company money, kept separate' : 'Before the launch'}</small></dd></div>
        <div class="fig"><dt>New monthly spending</dt><dd>C$${n(f.newMonthly)}<small>${f.newMonthly ? 'Each purchase approved by you' : 'Nothing bought'}</small></dd></div>
        <div class="fig"><dt>${f.capApproved ? 'Monthly cap (D3)' : 'Proposed cap (D3)'}</dt><dd>C$${n(f.cap)}<small>a month, plus up to C$${n(f.capOnce)} once</small></dd></div>
        <div class="fig"><dt>${f.capApproved ? 'Expected spending' : 'Expected if approved'}</dt><dd>${esc(f.expected)}<small>a month · estimates, not quotes</small></dd></div>`;
    }
    const g = $('[data-gauge]');
    if (g) {
      g.dataset.v = String(f.cap ? Math.min(1, f.newMonthly / f.cap) : 0);
      $('[data-gauge-cap]', g).textContent = n(f.cap);
      $('[data-gauge-status]', g).textContent = f.capStatus;
      const w = $('[data-gauge-word]', g);
      if (w) w.textContent = f.capApproved ? 'your' : 'a proposed';
    }
    $$('[data-cap-kpi]').forEach(el => { el.textContent = f.capApproved ? `of your C$${n(f.cap)} cap` : 'cap pending D3'; });
  }
  function renderGovernance() {
    const a = $('[data-archive]');
    if (a) a.innerHTML = `<b>Archive:</b> ${esc(D.archive.status)} Re-checked ${esc(fDay.format(new Date(D.archive.checked)))} at ${esc(fClock.format(new Date(D.archive.checked)))}.`;
  }

  function renderAll(ctx) {
    renderMeta();
    renderFigures(!!ctx);
    renderApprovals(ctx);
    renderFocus();
    renderWeek0();
    renderAgents();
    renderDepts();
    renderFeed(ctx);
    renderRoads();
    renderPipeline();
    renderLibrary();
    renderFinance();
    renderGovernance();
  }

  /* ---------- Views and transitions ---------- */
  let current = null;
  const entered = new Set();
  const viewEl = id => document.getElementById(`view-${id}`);
  function fill(scope) {
    $$('.meter-bar i', scope).forEach(i => i.style.setProperty('--v', i.dataset.v || '0'));
    $$('[data-road]', scope).forEach(r => r.style.setProperty('--pv', r.dataset.p || '0'));
    $$('[data-gauge]', scope).forEach(g => { const c = $('.g-val', g); if (c) c.style.setProperty('--v', g.dataset.v || '0'); });
  }
  function enter(v, id) {
    if (!v) return;
    if (root.classList.contains('is-launching')) { v.classList.add('is-pre'); return; }
    v.classList.remove('is-pre', 'is-entering');
    $$('.glass, .reveal', v).forEach((el, i) => el.style.setProperty('--i', String(Math.min(i, 14))));
    void v.offsetWidth;
    v.classList.add('is-entering');
    clearTimeout(v._enterTimer);
    v._enterTimer = setTimeout(() => { v.classList.remove('is-entering'); if (id === 'team') drawLinks(); }, 1700);
    const first = !entered.has(id);
    entered.add(id);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (first) $$('[data-count]', v).forEach(el => UI.countTo(el, Number(el.dataset.target || 0), { from: 0 }));
      fill(v);
      if (id === 'team') drawLinks();
    }));
  }
  function moveIndicator() {
    const ind = $('.nav-ind'), a = $('.nav a[aria-current="page"]');
    if (!ind || !a) return;
    ind.style.setProperty('--y', `${a.offsetTop}px`);
    ind.style.height = `${a.offsetHeight}px`;
  }
  function show(id, initial) {
    if (id === current) return;
    const prev = current ? viewEl(current) : null, next = viewEl(id);
    if (!next) return;
    current = id;
    $$('.nav a').forEach(a => (a.getAttribute('href') === `#${id}` ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current')));
    moveIndicator();
    const [code, name] = VIEWS[id];
    $('#crumb-code').textContent = code;
    $('#crumb-name').textContent = name;
    document.title = `${name} · AUTONUITY™ HQ`;
    const go = () => {
      $$('.view').forEach(v => { if (v !== next) { v.hidden = true; v.classList.remove('is-leaving', 'is-entering', 'is-pre'); } });
      next.hidden = false;
      if (!initial) window.scrollTo(0, 0);
      enter(next, id);
      if (!initial) { const h = $('h1', next); if (h) h.focus({ preventScroll: true }); }
    };
    if (prev && !UI.reducedMotion()) { prev.classList.add('is-leaving'); setTimeout(go, 170); } else go();
  }
  function route(initial) {
    const hash = decodeURIComponent(location.hash.slice(1)), raw = ALIAS[hash] || hash;
    if (raw && !VIEWS[raw]) {
      const target = document.getElementById(raw);
      if (!current) show('today', true);
      if (target) target.focus({ preventScroll: false });
      return;
    }
    show(VIEWS[raw] ? raw : 'today', initial);
  }

  /* ---------- Launch sequence: once per browser session ---------- */
  // Add ?launch to the address to see it again, or ?launch=hold to keep it on screen.
  function startLaunch() {
    const el = $('#launch');
    if (!el) return;
    const q = new URLSearchParams(location.search);
    const force = q.has('launch'), hold = q.get('launch') === 'hold';
    let seen = false;
    try { seen = sessionStorage.getItem('eai-hq-launch') === '1'; sessionStorage.setItem('eai-hq-launch', '1'); } catch (e) { /* storage blocked */ }
    if (seen && !force) { el.remove(); return; }
    root.classList.add('is-launching');
    const close = () => {
      if (!el.isConnected || el.classList.contains('is-out')) return;
      el.classList.add('is-out');
      root.classList.remove('is-launching');
      removeEventListener('keydown', close);
      if (current) enter(viewEl(current), current);
      setTimeout(() => el.remove(), UI.reducedMotion() ? 0 : 800);
    };
    if (!hold) setTimeout(close, UI.reducedMotion() ? 700 : 2900);
    el.addEventListener('click', close);
    addEventListener('keydown', close);
  }

  /* ---------- Interactions ---------- */
  document.addEventListener('click', async e => {
    const t = e.target instanceof Element ? e.target : null;
    if (!t) return;

    const copyBtn = t.closest('[data-copy]');
    if (copyBtn) {
      const text = copyBtn.dataset.copy, label = $('span', copyBtn);
      const ok = await UI.copy(text);
      if (ok) {
        copyBtn.classList.add('is-copied');
        label.textContent = 'Copied';
        UI.toast(`Copied “${text}”. Nothing is decided until you send it to your Chief of Staff.`);
        setTimeout(() => { copyBtn.classList.remove('is-copied'); label.textContent = copyBtn.dataset.label || 'Copy reply'; }, 2400);
      } else UI.toast(`To decide, reply: “${text}”`);
      return;
    }

    const box = t.closest('.cbox');
    if (box) {
      if (box.getAttribute('aria-disabled') === 'true') { UI.toast('Already recorded by your Chief of Staff.'); return; }
      const li = box.closest('.check'), n = Number(li.dataset.n), m = ticks();
      const on = !m.has(n);
      if (on) m.add(n); else m.delete(n);
      saveTicks(m);
      const task = D.week0.find(x => x.n === n);
      box.setAttribute('aria-checked', String(on));
      li.classList.toggle('is-done', on);
      if (task) $('.check-m', li).innerHTML = week0Meta(task, m);
      if (on) {
        li.classList.remove('just-done');
        void li.offsetWidth;
        li.classList.add('just-done');
        UI.toast('Ticked on this Mac. Tell me in our next session and I’ll record it.');
      }
      week0Progress();
      return;
    }

    const node = t.closest('.node[data-agent]');
    if (node) {
      selected = node.dataset.agent;
      $$('.node[data-agent]').forEach(x => x.setAttribute('aria-pressed', String(x.dataset.agent === selected)));
      renderDetail(true);
      drawLinks();
    }
  });

  /* ---------- Follow the data file: re-read it every minute ---------- */
  function apply(next) {
    const prev = D;
    D = next;
    renderAll({ seenActivity: new Set(prev.activity.map(a => a.id)), seenApprovals: new Set(prev.approvals.waiting.map(a => a.id)) });
    if (current) {
      const v = viewEl(current);
      requestAnimationFrame(() => requestAnimationFrame(() => { fill(v); if (current === 'team') drawLinks(); }));
    }
    const t = fTime.format(new Date(D.updated));
    UI.toast(`Your Chief of Staff updated the HQ at ${t}${t.endsWith('.') ? '' : '.'}`);
  }
  function refresh() {
    const s = document.createElement('script');
    s.src = `Interface/hq-data.js?r=${Date.now()}`;
    s.onload = () => {
      s.remove();
      const next = window.HQ_DATA;
      if (next && Array.isArray(next.agents) && next.updated !== D.updated) apply(next);
      else updateFresh();
    };
    s.onerror = () => s.remove();
    document.head.appendChild(s);
  }

  /* ---------- Start ---------- */
  startLaunch();
  renderAll(null);
  route(true);
  addEventListener('hashchange', () => route(false));
  addEventListener('resize', () => requestAnimationFrame(() => { moveIndicator(); drawLinks(); }), { passive: true });
  const org = $('[data-org]');
  if (org && 'ResizeObserver' in window) new ResizeObserver(() => requestAnimationFrame(drawLinks)).observe(org);
  let wasFresh = isFresh();
  setInterval(() => {
    $$('[data-ago]').forEach(el => { el.textContent = ago(el.dataset.ago); });
    renderMeta();
    renderFigures(true);
    const f = isFresh();
    if (f !== wasFresh) { wasFresh = f; renderAgents(); }
  }, 30000);
  setInterval(() => { if (!document.hidden) refresh(); }, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
  document.addEventListener('hq:workforce', () => { renderApprovals(null); renderFigures(false); });
})();
