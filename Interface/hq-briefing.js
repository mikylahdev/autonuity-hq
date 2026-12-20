/* =============================================================================
   AUTONUITY™ HQ · Since your last visit · v1 · Thu Dec 17, 2026
   Your words: "Every time I open HQ, show me: • Work completed since my last visit • Work currently underway • New revenue
   opportunities • Decisions requiring my approval • Next priorities. Keep updates brief, organized and visually clear.
   Show actual deliverables and measurable progress. Never simulate activity."
   Five short rows at the top of Today, each with View Details. It reads only what the page already has:
     HQ_BRIEFING   finished work whose file exists in the HQ (02_Workforce/tools/hq_briefing.py), the next team session
     HQ_WORKFORCE  tasks, decision cards, the review queue, the opportunity pipeline and deadlines
     HQ_INCOME     today's priorities; HQ_DATA, HQTeam and HQDecide for the same waiting count as the rest of the page
   It keeps one thing on this Mac: when you last had HQ open (localStorage), so it knows what is new. Nothing else.
   It sends nothing, changes no record and never makes up an item: a row with nothing real in it says so.
   With ?test=fictional it shows fictional test data, clearly marked, and keeps its own visit record.
   ============================================================================= */
(() => {
  'use strict';
  const card = document.querySelector('[data-briefing]');
  if (!card) return;
  const esc = (window.HQUI && window.HQUI.esc) || (s => String(s == null ? '' : s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`));
  const TEST = /[?&]test=fictional(&|$)/.test(location.search);
  const SRC = TEST ? '02_Workforce/Test_Sandbox/hq-briefing-test.js' : 'Interface/hq-briefing-data.js';
  const KEY = TEST ? 'autonuity.hq.visit.test.v1' : 'autonuity.hq.visit.v1';
  const GAP = 20 * 60 * 1000, DAY = 24 * 60 * 60 * 1000, TZ = 'America/Toronto';
  const fT = new Intl.DateTimeFormat('en-US', { timeZone: TZ, hour: 'numeric', minute: '2-digit' });
  const fDay = new Intl.DateTimeFormat('en-US', { timeZone: TZ, weekday: 'short', month: 'short', day: 'numeric' });
  const fDate = new Intl.DateTimeFormat('en-US', { timeZone: 'UTC', weekday: 'short', month: 'short', day: 'numeric' });
  const dayKey = ms => new Intl.DateTimeFormat('en-CA', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ms));
  const ms = s => { const x = Date.parse(s); return Number.isFinite(x) ? x : null; };
  const plural = (n, one, many) => `${n} ${n === 1 ? one : (many || one + 's')}`;

  /* ---------- When you last had HQ open ---------- */
  const visit = { since: Date.now() - DAY, first: true };
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { return null; } };
  const write = v => { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* a view record only */ } };
  function arrive() {   // a new visit after 20 minutes away; a reload within a visit keeps the same "since"
    const now = Date.now(), v = read(), forced = TEST && (location.search.match(/[?&]since=([^&]+)/) || [])[1];
    if (forced && ms(decodeURIComponent(forced))) { visit.since = ms(decodeURIComponent(forced)); visit.first = false; return; }
    if (!v || typeof v.seen !== 'number') { visit.since = now - DAY; visit.first = true; write({ start: now, seen: now, prev: null }); return; }
    if (now - v.seen > GAP) { visit.since = v.seen; visit.first = false; write({ start: now, seen: now, prev: v.seen }); return; }
    visit.since = typeof v.prev === 'number' ? v.prev : now - DAY;
    visit.first = typeof v.prev !== 'number';
    v.seen = now;
    write(v);
  }
  const touch = () => { const v = read(); if (v) { v.seen = Date.now(); write(v); } };

  /* ---------- Words for times ---------- */
  function ago(t) {
    const d = dayKey(t), today = dayKey(Date.now());
    if (d === today) return `${fT.format(t)} today`;
    if (d === dayKey(Date.now() - DAY)) return `yesterday at ${fT.format(t)}`;
    return `${fDay.format(t)} at ${fT.format(t)}`;
  }
  function ahead(t) {
    const d = dayKey(t);
    if (d === dayKey(Date.now())) return `today at ${fT.format(t)}`;
    if (d === dayKey(Date.now() + DAY)) return `tomorrow at ${fT.format(t)}`;
    return `${fDay.format(t)} at ${fT.format(t)}`;
  }
  const onDate = iso => { const [y, m, d] = String(iso).split('-').map(Number); return y && m && d ? fDate.format(new Date(Date.UTC(y, m - 1, d))) : String(iso); };

  /* ---------- What the records say ---------- */
  const W = () => window.HQ_WORKFORCE || {};
  const B = () => window.HQ_BRIEFING || null;
  const roles = () => Array.isArray(W().roles) ? W().roles : [];
  const who = id => { if (!id || id === 'founder') return 'you'; const r = roles().find(x => x.id === id); return r ? r.name || r.title : 'your team'; };
  const real = x => x && (TEST || !x.test);   // the fictional test shows its own test items
  const after = (s, since) => { const t = ms(s); return t !== null && t >= since && t <= Date.now() + 5 * 60 * 1000; };

  function gather() {
    const since = visit.since, w = W(), b = B();
    const tasks = (Array.isArray(w.tasks) ? w.tasks : []).filter(real);
    const cards = (Array.isArray(w.decisions) ? w.decisions : []).filter(real);
    const queue = (Array.isArray(w.queue) ? w.queue : []).filter(real);
    const pipe = (Array.isArray(w.pipeline) ? w.pipeline : []).filter(real);
    const done = {
      files: b ? (b.deliverables || []).filter(x => after(x.at, since)) : [],
      tasks: tasks.filter(x => x.state === 'done' && after(x.updated, since)),
      cards: cards.filter(x => x.state === 'done' && x.result && x.result.ok && after(x.result.at, since)),
      replies: b ? (b.replies || []).filter(x => after(x.at, since)) : [],
    };
    const busy = {
      doing: tasks.filter(x => x.state === 'doing'),
      waiting: tasks.filter(x => x.state === 'waiting'),
      finishing: cards.filter(x => ['confirmed', 'working'].includes(x.state)),
      review: queue.filter(x => x.state === 'awaiting_rules' || x.state === 'awaiting_judge'),
      todo: tasks.filter(x => x.state === 'todo').length,
      next: b && Array.isArray(b.upcoming) ? b.upcoming.find(u => ms(u.at) > Date.now()) || null : null,
    };
    const newPipe = pipe.filter(x => x.stage !== 'lost' && after(x.created, since));
    const opps = {
      fresh: (b ? (b.opportunities || []).filter(x => after(x.at, since)) : []).map(x => ({ org: x.org, what: [x.segment, x.area].filter(Boolean).join(' · '), stage: x.stage, at: x.at }))
        .concat(newPipe.map(x => ({ org: x.org, what: x.type || '', stage: x.stage, at: x.created }))),
      open: pipe.filter(x => !['lost', 'won', 'closed'].includes(x.stage)).length + (b && b.pipeline_open ? b.pipeline_open : 0),
    };
    const D = window.HQ_DATA || {};
    const waitingCards = cards.filter(x => x.state === 'waiting');
    const decide = {
      n: (((D.approvals || {}).waiting) || []).length + (window.HQTeam ? window.HQTeam.waiting() : 0) + (window.HQDecide ? window.HQDecide.waiting() : 0),
      cards: waitingCards,
      queue: queue.filter(x => x.state === 'awaiting_founder'),
    };
    const I = window.HQ_INCOME || null, T = I && I.today;
    const today = dayKey(Date.now()), week = dayKey(Date.now() + 7 * DAY);
    const next = {
      priorities: T && Array.isArray(T.priorities) ? T.priorities.filter(p => p && p.state === 'open').slice(0, 3) : [],
      dates: (Array.isArray(w.deadlines) ? w.deadlines : []).filter(x => x && x.date >= today && x.date <= week)
        .sort((a, c) => (a.date < c.date ? -1 : a.date > c.date ? 1 : 0)).slice(0, 4),
    };
    const weekAgo = Date.now() - 7 * DAY;
    const lastWeek = {
      files: b ? (b.deliverables || []).filter(x => after(x.at, weekAgo)).length : 0,
      tasks: tasks.filter(x => x.state === 'done' && after(x.updated, weekAgo)).length,
    };
    return { done, busy, opps, decide, next, lastWeek };
  }

  /* ---------- Drawing ---------- */
  const ICON = {
    done: '<path d="M5 10.5l3.2 3.2L15 7"/>',
    busy: '<circle cx="10" cy="10" r="6.5"/><path d="M10 6.2V10l2.6 1.6"/>',
    opps: '<path d="M4 14.5l4-4 3 3 5-6"/><path d="M12.5 7.5H16V11"/>',
    decide: '<path d="M6 3.5h8v13l-4-2.6-4 2.6z"/>',
    next: '<path d="M4 10h11"/><path d="M11 5.5L15.5 10 11 14.5"/>',
  };
  const icon = k => `<span class="bf-ic" aria-hidden="true"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${ICON[k]}</svg></span>`;
  const more = (inner, label) => inner ? `<details class="td-more bf-more"><summary>${esc(label || 'View Details')}</summary>${inner}</details>` : '';
  const list = items => items.length ? `<ul class="bf-list">${items.join('')}</ul>` : '';
  const cut = (s, n) => { s = String(s == null ? '' : s).replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1).replace(/[\s,;:·-]+$/, '') + '…' : s; };
  const item = (title, meta, href) => {   // short on screen; the whole text shows when you point at it
    const t = cut(title, 140), m = cut(meta, 150), full = esc(String(title || '') + (meta ? ` · ${meta}` : ''));
    return `<li title="${full}">${href ? `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(t)}</a>` : `<span class="bf-t">${esc(t)}</span>`}${m ? `<span class="bf-m">${esc(m)}</span>` : ''}</li>`;
  };
  function row(k, label, summary, details, isNew, go) {
    return `<li class="bf-row${isNew ? ' is-new' : ''}">${icon(k)}<div class="bf-main"><p class="bf-l">${esc(label)}</p>
      <p class="bf-s">${summary}</p>${details}</div>${go || ''}</li>`;
  }

  function render() {
    const g = gather(), b = B(), fic = !!(b && b.fictional) || TEST;
    const { done, busy, opps, decide, next } = g;
    const since = ago(visit.since);

    // 1. Completed since your last visit: deliverables with a file, tasks finished, cards finished after your decision
    const doneParts = [done.files.length && plural(done.files.length, 'deliverable'), done.tasks.length && plural(done.tasks.length, 'task') + ' finished',
      done.cards.length && plural(done.cards.length, 'card') + ' finished after your decision', done.replies.length && plural(done.replies.length, 'Inbox reply', 'Inbox replies')].filter(Boolean);
    const doneDetails = list(done.files.map(x => item(x.title, `${who(x.who)} · ${ago(ms(x.at))}${x.more ? ` · and ${plural(x.more, 'more file')}` : ''}`, fic ? null : x.path))
      .concat(done.tasks.map(x => item(x.title, `Task ${x.id} · ${who(x.owner)}${x.outcome ? ` · ${x.outcome}` : ''}`)))
      .concat(done.cards.map(x => item(x.title, `${x.id} · ${x.result.text || 'Finished'}`))))
      + (done.replies.length ? `<p class="bf-note">${esc(plural(done.replies.length, 'automatic Inbox reply', 'automatic Inbox replies'))}. They are in your Inbox.</p>` : '')
      + (b ? '' : '<p class="bf-note">The list of finished files has not been built yet. Tasks and cards are shown.</p>');

    // 2. Underway now
    const busyParts = [busy.doing.length && plural(busy.doing.length, 'task') + ' in progress', busy.finishing.length && plural(busy.finishing.length, 'card') + ' being finished',
      busy.review.length && plural(busy.review.length, 'item') + ' in review', busy.waiting.length && plural(busy.waiting.length, 'task') + ' waiting on someone'].filter(Boolean);
    const nextRun = busy.next ? `Next: ${busy.next.title || 'a team session'}, ${ahead(ms(busy.next.at)).replace(' at ', ' around ')}.` : '';
    const busySummary = (busyParts.length ? esc(busyParts.join(' · ') + '.') : '<span class="bf-quiet">Nothing is marked in progress.</span>') + (nextRun ? ` <span class="bf-quiet">${esc(nextRun)}</span>` : '');
    const busyDetails = list(busy.doing.map(x => item(x.title, `In progress · ${who(x.owner)}${x.due ? ` · due ${onDate(x.due)}` : ''}`))
      .concat(busy.finishing.map(x => item(x.title, `${x.id} · being finished after your decision`)))
      .concat(busy.review.map(x => item(x.title, `${x.id} · in its two reviews before it reaches you`)))
      .concat(busy.waiting.map(x => item(x.title, `Waiting · ${who(x.owner)}`))))
      + (busy.todo ? `<p class="bf-note">${esc(plural(busy.todo, 'more task'))} on the team list. <a href="#team">See the team</a></p>` : '');

    // 3. New revenue opportunities
    const oppSummary = opps.fresh.length ? esc(`${plural(opps.fresh.length, 'new opportunity', 'new opportunities')} · ${opps.fresh[0].org}${opps.fresh.length > 1 ? ' and more' : ''}`)
      : `<span class="bf-quiet">None new since then.</span>${opps.open ? ` ${esc(plural(opps.open, 'opportunity', 'opportunities'))} open.` : ''}`;
    const oppDetails = list(opps.fresh.map(x => item(x.org, [x.what, x.stage, ago(ms(x.at))].filter(Boolean).join(' · '))))
      + '<p class="bf-note">Nothing is contacted without your Confirm in Approvals. <a href="#pipeline">Open the pipeline</a></p>';

    // 4. Decisions waiting for you
    const decSummary = decide.n ? esc(`${plural(decide.n, 'decision')} waiting for you.`) : '<span class="bf-quiet">Nothing is waiting for you.</span>';
    const decDetails = decide.n ? list(decide.cards.map(x => item(x.title, `${x.id}${x.due ? ` · due ${onDate(x.due)}` : ''}`))
      .concat(decide.queue.map(x => item(x.title, `${x.id} · reviewed twice, ready for you`)))) : '';
    const goDecide = decide.n ? '<a class="btn btn-primary bf-go" href="#approvals">Open Approvals</a>' : '';

    // 5. Next priorities: one at a time, the rest behind View Details
    const first = next.priorities[0] || null, firstDate = !first && next.dates[0] ? next.dates[0] : null;
    const nextSummary = first ? esc(first.title) + (first.deadline ? ` <span class="bf-quiet">· due ${esc(onDate(first.deadline))}</span>` : '')
      : firstDate ? esc(firstDate.what) + ` <span class="bf-quiet">· ${esc(onDate(firstDate.date))}</span>` : '<span class="bf-quiet">No priority or date in the next week.</span>';
    const nextDetails = list(next.priorities.slice(first ? 1 : 0).map(p => item(p.title, [p.deadline ? `due ${onDate(p.deadline)}` : '', p.owner && p.owner !== 'founder' ? who(p.owner) : ''].filter(Boolean).join(' · ')))
      .concat(next.dates.filter(x => x !== firstDate).map(x => item(x.what, `${onDate(x.date)}${x.owner ? ` · ${x.owner}` : ''}`))));

    const any = done.files.length + done.tasks.length + done.cards.length + opps.fresh.length;
    card.querySelector('[data-bf-say]').textContent = visit.first ? 'Here’s the last day at HQ.'
      : any ? `Here’s what moved since ${since}.` : `Quiet since ${since}. Here’s where things stand.`;
    card.querySelector('[data-bf-rows]').innerHTML = [
      row('done', 'Completed', doneParts.length ? esc(doneParts.join(' · ')) : '<span class="bf-quiet">Nothing finished since then.</span>', more(doneDetails), doneParts.length > 0),
      row('busy', 'Underway', busySummary, more(busyDetails), busyParts.length > 0),
      row('opps', 'New revenue opportunities', oppSummary, more(oppDetails), opps.fresh.length > 0),
      row('decide', 'Your decisions', decSummary, more(decDetails), decide.n > 0, goDecide),
      row('next', 'Next priority', nextSummary, more(nextDetails, 'View the rest'), false),
    ].join('');
    const readAt = b && ms(b.generated) ? `Finished work read from your HQ records at ${ago(ms(b.generated))}.` : 'Finished work: not read yet.';
    card.querySelector('[data-bf-foot]').innerHTML = `${esc(`Last 7 days: ${plural(g.lastWeek.files, 'deliverable')}, ${plural(g.lastWeek.tasks, 'task')} finished. ${readAt} Only work with a file you can open is counted.`)}`
      + (fic ? ' <span class="tag">Fictional test</span>' : '');
  }

  /* ---------- Fresh records every minute; a new visit after time away ---------- */
  function reload() {
    const s = document.createElement('script');
    s.src = `${SRC}?r=${Date.now()}`;
    s.onload = () => { s.remove(); render(); };
    s.onerror = () => s.remove();
    document.head.appendChild(s);
  }
  arrive();
  render();
  setInterval(() => { if (!document.hidden) { touch(); reload(); } }, 60000);
  document.addEventListener('hq:workforce', render);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { touch(); return; }
    arrive();
    reload();
  });
  window.addEventListener('pagehide', touch);
})();
