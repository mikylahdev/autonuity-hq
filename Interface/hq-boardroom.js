/* =============================================================================
   AUTONUITY™ HQ · Boardroom · v1 · Thu Dec 17, 2026
   In your words: “Now, Implement a dedicated Boardroom section within AUTONUITY HQ. I want my team members to be able to
   communicate, collaborate and strategize with one another independently, proactively and on my command.” … “My objective
   is to enter the Boardroom as Founder & CEO and have my team present what they have accomplished, what they have
   collectively strategized, how we can increase profitability and what decisions they need from me.”
   The meetings come from Interface/hq-workforce.js (workforce.py render, from 13_Human_Approval_Centre/Boardroom). Every
   contribution is the member's own read-only run, named by its run record. Your Call, your words, Assign, Start, End and
   your availability go through the HQ app (its Boardroom bridge files them with workforce.py and starts the meeting runs);
   in a browser this page only shows. Nothing here approves anything: decisions stay cards in Approvals.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  if (!UI) return;
  const esc = UI.esc;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const TEST = /[?&]test=fictional(&|$)/.test(location.search);
  let W = window.HQ_WORKFORCE || null;

  const bridge = () => window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqBoardroom;
  const meetings = () => ((W && W.meetings) || []).filter(m => TEST || !m.test);
  const B = () => (W && W.boardroom) || { enabled: false, limits: {}, availability: { windows: [] }, members: [] };
  const role = id => ((W && W.roles) || []).find(r => r.id === id) || null;
  const nameOf = id => id === 'founder' ? 'You' : id === 'hq' ? 'HQ' : ((role(id) || {}).name || (role(id) || {}).title || id);
  const titleOf = id => ((role(id) || {}).title || '');
  const F = o => new Intl.DateTimeFormat('en-CA', o);
  const fWhen = F({ weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
  const fTime = F({ hour: 'numeric', minute: '2-digit' });
  const fDay = F({ weekday: 'short', month: 'short', day: 'numeric' });
  const when = iso => { const d = new Date(iso); return isNaN(d) ? '' : fWhen.format(d); };
  const time = iso => { const d = new Date(iso); return isNaN(d) ? '' : fTime.format(d); };
  const dayOf = s => { if (!s) return ''; const [y, m, d] = String(s).split('-').map(Number); const x = new Date(y, m - 1, d); return isNaN(x) ? s : fDay.format(x); };
  const OPEN = ['proposed', 'called', 'in_session', 'waiting_for_you', 'answering', 'closing'];
  const RUNNING = ['called', 'in_session', 'answering', 'closing'];
  const STATE = {
    proposed: ['Proposed', 'Waits to start'], called: ['Starting', 'The chair is preparing the agenda'], in_session: ['In session', 'The team is meeting'],
    waiting_for_you: ['Ready for you', 'The team has presented'], answering: ['Answering you', 'The team is answering'],
    closing: ['Writing minutes', 'The chair is writing the minutes'], closed: ['Closed', 'Minutes filed'], cancelled: ['Cancelled', 'Cancelled'],
  };
  const KIND = { internal: 'Team strategy meeting', executive: 'Meeting with you' };
  const ENTRY = { presentation: 'Presentation', response: 'Second round', answer: 'Answer to you', agenda: 'Agenda', minutes: 'Minutes',
    discussion: 'Discussion', position: 'Position', summary: 'Summary' };
  // Live Boardroom Discussions (Fri Dec 18, 2026): how a member spoke, and your own presses
  const STANCE = { question: 'Question', challenge: 'Challenge', disagree: 'Disagrees', proposal: 'Proposal', build: 'Builds on it', agree: 'Agrees',
    answer: 'Answer', concern: 'Concern', new_point: 'New point' };
  const POS = { support: 'Supports', oppose: 'Opposes', abstain: 'Abstains' };
  const LIVE = { discuss: 'You opened a discussion', topic: 'Next topic', motion: 'Your motion', summarize: 'You asked the chair to sum up',
    observe: 'You chose to observe', join: 'You joined the conversation', pause: 'You paused the discussion', resume: 'You resumed the discussion' };
  const toNames = to => (to || []).map(x => x === 'all' ? 'everyone' : x === 'founder' ? 'you' : nameOf(x)).join(', ');
  const EST = 0.60;   // a typical meeting run's usage, as the runs report it (the first real meeting, MT-0001, Dec 17, 2026: US$0.32 to 0.89); an estimate only
  const runsFor = n => { const L = B().limits || {}; const p = Number(n) || 0; return 1 + p + (p >= 2 && p <= (L.second_round_max || 4) ? p : 0) + 1; };
  const SVG = p => `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
  const I = {
    enter: SVG('<path d="M6 3h6.5v10H6"/><path d="M2.5 8h7M7 5.5L9.5 8 7 10.5"/>'),
    call: SVG('<circle cx="8" cy="8" r="5.5"/><path d="M8 5.5v5M5.5 8h5"/>'),
    back: SVG('<path d="M10 3L5 8l5 5"/>'),
    done: SVG('<path d="M3 8.5l3.2 3L13 4.5"/>'),
    present: SVG('<rect x="2" y="2.5" width="12" height="8.5" rx="1.2"/><path d="M8 11v2.5M5.5 13.5h5M6.6 5.2v3.1l2.6-1.55z"/>'),
  };
  /* Presentation Mode (hq-presentation.js): a meeting's slides, if the team has presented */
  const P = () => window.HQPresentation || null;
  const presentBtn = (m, primary) => {
    if (!P() || !P().has(m.id)) return '';
    const at = P().placeOf(m.id);
    return `<button class="btn${primary ? ' btn-primary' : ''}" type="button" data-pm-open="${esc(m.id)}">${I.present}<span>${at ? `Resume presentation · slide ${at + 1}` : 'Start presentation'}</span></button>`;
  };

  /* ---------- What you are looking at ---------- */
  const st = { tab: 'upcoming', open: null, calling: false, editingAvail: false, busy: false };
  const KEY = TEST ? 'autonuity-hq-boardroom-test-v1' : 'autonuity-hq-boardroom-v1';
  const seen = (() => { try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { return {}; } })();
  const saveSeen = () => { try { localStorage.setItem(KEY, JSON.stringify(seen)); } catch (e) { /* private mode */ } };

  const byNew = (a, b) => Date.parse(b.updated || b.created) - Date.parse(a.updated || a.created);
  const openMeetings = () => meetings().filter(m => OPEN.includes(m.state));
  const pastMeetings = () => meetings().filter(m => !OPEN.includes(m.state)).sort(byNew);
  const minutesOf = m => m.minutes ? (m.entries || []).find(e => e.run === m.minutes.run) || null : null;
  const agendaOf = m => m.agenda ? (m.entries || []).find(e => e.run === m.agenda.run) || null : null;
  const decisionsOf = m => {
    const mins = minutesOf(m);
    if (mins) return (mins.decisions_required || []).map((d, i) => Object.assign({ from: 'minutes' }, d, { card: (((m.outcomes || {}).card_queue || []).find(q => q.decision === d.decision) || {}).card, wait: (((m.outcomes || {}).card_queue || []).find(q => q.decision === d.decision) || {}).waits_until }));
    const out = [];
    (m.entries || []).forEach(e => (e.decisions_needed || []).forEach(d => out.push(Object.assign({ by: e.by, from: 'said' }, d))));
    return out;
  };
  const card = id => ((W && W.decisions) || []).find(d => d.id === id) || null;
  const task = id => ((W && W.tasks) || []).find(t => t.id === id) || null;
  const soon = m => m.schedule && m.schedule.at ? Date.parse(m.schedule.at) : Date.parse(m.updated || m.created);   // ready now first, then by time
  const nextUp = () => {
    const o = openMeetings();
    return o.filter(m => m.state === 'waiting_for_you').sort((a, b) => soon(a) - soon(b))[0] || o.find(m => RUNNING.includes(m.state)) ||
      o.filter(m => m.schedule && m.schedule.at).sort((a, b) => Date.parse(a.schedule.at) - Date.parse(b.schedule.at))[0] || o.find(m => m.state === 'proposed') || null;
  };

  /* ---------- Small parts ---------- */
  // Fri Dec 18, 2026 (master upgrade, section 13): a meeting's state uses the founder's seven-colour legend (hq-ops.css), same words.
  const LEGEND = { proposed: 'scheduled', called: 'in_progress', in_session: 'in_progress', waiting_for_you: 'awaiting_founder',
    answering: 'in_progress', closing: 'in_progress', closed: 'done', cancelled: 'scheduled' };
  const stateChip = m => `<span class="ops-st ops-st--${LEGEND[m.state] || 'scheduled'}" data-br-state="${esc(m.state)}">${esc((STATE[m.state] || [m.state])[0])}</span>`;
  const who = ids => (ids || []).map(id => esc(nameOf(id))).join(', ');
  const people = m => `<span class="br-people" title="${esc((m.participants || []).map(id => `${nameOf(id)} · ${titleOf(id)}`).join('\n'))}">Chair ${esc(nameOf(m.chair))} · ${m.whole_team ? 'the whole team' : who(m.participants)}</span>`;
  const sched = m => m.schedule && m.schedule.at ? `${when(m.schedule.at)} · ${m.schedule.minutes || 45} min` : (m.kind === 'executive' ? 'Ready when you are' : 'Runs when started');
  const speaking = m => m.working && RUNNING.concat(['waiting_for_you']).includes(m.state)
    ? `<p class="br-live" role="status"><span class="br-pulse" aria-hidden="true"></span>${esc(m.working.whos ? m.working.name : nameOf(m.working.who))} ${m.working.whos ? 'are' : 'is'} ${esc(m.working.doing || 'speaking')}…</p>` : '';
  const runLine = e => e.run ? `<p class="br-run" title="${esc(`Run record: 02_Workforce/Boardroom/Runs/${e.run}${e.model ? `\nModel: ${e.model}` : ''}${(e.files_read || []).length ? `\nRead: ${e.files_read.join(', ')}` : ''}`)}">Own run · ${esc(time(e.run_at || e.at))} · read ${esc((e.files_read || []).length)} file${(e.files_read || []).length === 1 ? '' : 's'}${e.refused ? ` · ${esc(e.refused)} refused` : ''}</p>` : '';
  const list = (label, items, fmt, cls = '') => items && items.length ? `<div class="br-sec ${cls}"><h4>${esc(label)}</h4><ul>${items.map(x => `<li>${fmt(x)}</li>`).join('')}</ul></div>` : '';
  const para = (label, text, cls = '') => text ? `<div class="br-sec ${cls}"><h4>${esc(label)}</h4><p>${esc(text)}</p></div>` : '';
  const recHtml = r => `<b>${esc(r.what)}</b>${r.why ? ` <span>${esc(r.why)}</span>` : ''}${r.evidence ? `<small>Evidence: ${esc(r.evidence)}</small>` : ''}${r.profit ? `<small class="br-money">Revenue or profit: ${esc(r.profit)}</small>` : ''}${r.support ? `<small>${esc(r.support)}</small>` : ''}${r.by ? `<small>From ${esc(nameOf(r.by))}</small>` : ''}`;
  const decHtml = d => `<b>${esc(d.decision)}</b>${d.recommended ? ` <span>Recommended: ${esc(d.recommended)}</span>` : ''}${d.why ? `<small>${esc(d.why)}</small>` : ''}`;
  const actHtml = a => `${esc(a.what)} <small>${esc(nameOf(a.owner))}${a.due ? ` · due ${esc(dayOf(a.due))}` : ''}</small>`;

  function entryHtml(m, e) {
    if (e.by === 'hq' || e.kind === 'hq') return `<li class="br-e is-hq"><p><span>HQ · ${esc(time(e.at))}</span> ${esc(e.body)}</p></li>`;
    if (e.by === 'founder') {
      const what = e.kind === 'call' ? 'You called this meeting' : e.kind === 'assign' ? 'You assigned work' : e.kind === 'founder' ? `You · ${e.says || 'question'}` : LIVE[e.kind] || e.body;
      return `<li class="br-e is-you"><header><b>${esc(what)}</b><span>${esc(when(e.at))}</span></header>
        ${['founder', 'call', 'discuss', 'topic', 'motion'].includes(e.kind) ? `<p class="br-say">${esc(e.body)}</p>` : ''}
        ${e.to && e.to.length ? `<p class="br-to">Asked: ${esc(toNames(e.to))}</p>` : ''}
        ${e.about ? `<p class="br-to">About: ${esc(e.about)}</p>` : ''}
        ${e.kind === 'assign' ? `<p class="br-say">${esc(e.body)}</p><p class="br-to">${esc(nameOf(e.owner))} · task ${esc(e.task)}${e.due ? ` · due ${esc(dayOf(e.due))}` : ''}</p>` : ''}</li>`;
    }
    if (e.kind === 'agenda') {
      return `<li class="br-e is-agenda"><header><b>${esc(nameOf(e.by))} · Agenda</b><span>${esc(when(e.at))}</span></header>${runLine(e)}
        <p class="br-say">${esc(e.purpose)}</p><ol class="br-agenda">${(e.items || []).map(x => `<li><b>${esc(x.title)}</b> <small>${esc(nameOf(x.owner))}</small>${x.aim ? `<span>${esc(x.aim)}</span>` : ''}</li>`).join('')}</ol>
        ${e.note ? `<p class="br-note">${esc(e.note)}</p>` : ''}</li>`;
    }
    if (e.kind === 'minutes') return `<li class="br-e is-minutes"><header><b>${esc(nameOf(e.by))} · Minutes</b><span>${esc(when(e.at))}</span></header>${runLine(e)}${minutesBody(m, e)}</li>`;
    if (e.kind === 'discussion' && e.speak === 'pass') {
      return `<li class="br-e is-pass"><p><span>${esc(nameOf(e.by))} · ${esc(time(e.at))}</span> passed${e.reason ? `: ${esc(e.reason)}` : '.'}</p></li>`;
    }
    if (e.kind === 'discussion') {
      return `<li class="br-e is-talk"><header><b>${esc(nameOf(e.by))}</b> <i>${esc(titleOf(e.by))}</i><span>${esc(STANCE[e.stance] || 'Discussion')}${(e.to || []).length ? ` · to ${esc(toNames(e.to))}` : ''}${e.builds_on ? ` · on [${esc(e.builds_on)}]` : ''} · ${esc(when(e.at))}</span></header>${runLine(e)}
        <p class="br-say">${esc(e.say)}</p>${list('Evidence', e.evidence, x => esc(x))}${para('Wants to discuss next', e.raise)}</li>`;
    }
    if (e.kind === 'position') {
      return `<li class="br-e is-position"><header><b>${esc(nameOf(e.by))}</b> <i>${esc(titleOf(e.by))}</i><span>${esc(POS[e.position] || e.position)} the motion [${esc(e.trigger)}] · ${esc(when(e.at))}</span></header>${runLine(e)}
        <p class="br-say">${esc(e.reason)}</p>${para('Condition', e.condition)}</li>`;
    }
    if (e.kind === 'summary') {
      return `<li class="br-e is-summary"><header><b>${esc(nameOf(e.by))} · Summary of the discussion</b><span>${esc(when(e.at))}</span></header>${runLine(e)}
        <p class="br-say">${esc(e.summary)}</p>${list('Agreed', e.agreed, x => esc(x), 'is-done')}
        ${list('Disagreements', e.disputes, x => `<b>${esc(x.between || '')}</b> <span>${esc(x.about || '')}</span>`, 'is-challenge')}
        ${list('Open questions', e.open_questions, x => esc(x))}${list('Proposals', e.proposals, x => `<b>${esc(nameOf(x.by))}</b> <span>${esc(x.what || '')}</span>`)}
        ${para('Not yet heard', e.unheard)}${para('Suggested next step', e.next)}</li>`;
    }
    return `<li class="br-e"><header><b>${esc(nameOf(e.by))}</b> <i>${esc(titleOf(e.by))}</i><span>${esc(ENTRY[e.kind] || e.kind)}${e.answering ? ` · to your [${esc(e.answering)}]` : ''} · ${esc(when(e.at))}</span></header>${runLine(e)}
      <p class="br-say">${esc(e.summary)}</p>
      ${list('Completed', e.completed, x => esc(x), 'is-done')}
      ${list('Recommendations', e.recommendations, recHtml)}
      ${para('Challenge', e.challenge, 'is-challenge')}${para('Changed my mind', e.changed_mind)}
      ${list('Concerns', e.concerns, x => esc(x), 'is-concern')}
      ${list('Decisions needed from you', e.decisions_needed, decHtml, 'is-decide')}
      ${list('Next steps proposed', e.action_items, actHtml)}
      ${para('Could not check', e.could_not_check, 'is-limit')}</li>`;
  }

  function minutesBody(m, e) {
    const decs = decisionsOf(m);
    return `<p class="br-head">${esc(e.headline)}</p>
      ${list('Completed work', e.completed_work, x => `${esc(x.what)} <small>${esc(nameOf(x.who))}</small>`, 'is-done')}
      ${para('What we worked out together', e.strategy)}${para('How this raises profit', e.profit_path, 'is-money')}
      ${list('Recommendations', e.recommendations, recHtml)}
      ${list('Concerns', e.concerns_raised, x => `${esc(x.what)} <small>${esc(nameOf(x.by))}</small>`, 'is-concern')}
      ${decs.length ? `<div class="br-sec is-decide"><h4>Decisions required from you</h4><ul>${decs.map(d => `<li>${decHtml(d)}${cardLink(d)}</li>`).join('')}</ul></div>` : ''}
      ${list('Next steps', e.next_steps, x => esc(x))}
      ${list('Action items', e.action_items, actHtml)}
      ${para('Still disputed', e.disagreements, 'is-challenge')}${para('What this meeting could not check', e.limitations, 'is-limit')}`;
  }
  /* ---------- Before the minutes: what the team prepared, and their own words grouped so the most important comes first ---------- */
  function originHtml(m) {
    return (m.origin || []).filter(id => /^MT-\d{4}$/.test(id)).map(id => {
      const o = meetings().find(x => x.id === id), mins = o && minutesOf(o);
      if (!mins) return '';
      return `<section class="br-origin" aria-label="Prepared in ${esc(id)}"><p class="eyebrow">Prepared in the team meeting ${esc(id)} · ${esc(when(mins.at))}</p>
        <p class="br-head">${esc(mins.headline)}</p>${para('What the team worked out together', mins.strategy)}${para('How this raises profit', mins.profit_path, 'is-money')}
        <button class="btn btn-ghost" type="button" data-br-open="${esc(id)}">${I.enter}<span>Its minutes and transcript</span></button></section>`;
    }).join('');
  }
  function briefHtml(m) {
    const es = (m.entries || []).filter(e => ['presentation', 'response', 'answer'].includes(e.kind));
    if (!es.length) return '';
    const by = e => ` <small>${esc(nameOf(e.by))}</small>`;
    const pick = (key, fmt) => es.flatMap(e => (e[key] || []).map(x => fmt(x, e)));
    const sec = (label, items, cls = '') => items.length ? `<div class="br-sec ${cls}"><h4>${esc(label)}</h4><ul>${items.map(x => `<li>${x}</li>`).join('')}</ul></div>` : '';
    return `<section class="br-brief" aria-label="Briefing"><p class="eyebrow">Briefing · each member's own words, grouped</p>
      ${sec('Decisions they need from you', pick('decisions_needed', (d, e) => decHtml(d) + by(e)), 'is-decide')}
      ${sec('Completed work', pick('completed', (x, e) => esc(x) + by(e)), 'is-done')}
      ${sec('Recommendations', pick('recommendations', (r, e) => recHtml(Object.assign({ by: e.by }, r))))}
      ${sec('Concerns', pick('concerns', (x, e) => esc(x) + by(e)), 'is-concern')}
      ${sec('Next steps they propose', pick('action_items', a => actHtml(a)))}
      <p class="br-hint">The chair writes the minutes, with every decision as a card in Approvals, when you end the meeting.</p></section>`;
  }
  const cardLink = d => {
    if (d.card) { const c = card(d.card); return `<a class="br-card" href="#approvals" data-br-card="${esc(d.card)}">${esc(d.card)}${c ? ` · ${esc(c.state === 'waiting' ? 'waiting for you' : (c.state || '').replace(/_/g, ' '))}` : ''}</a>`; }
    if (d.wait) return `<span class="br-card is-wait">Card on ${esc(dayOf(d.wait))} · three new cards a day</span>`;
    return '';
  };

  /* ---------- The dashboard ---------- */
  const TABS = [['upcoming', 'Upcoming meetings'], ['agendas', 'Agendas'], ['minutes', 'Minutes & transcripts'], ['recs', 'Strategic recommendations'],
    ['approvals', 'Pending approvals'], ['actions', 'Action items'], ['previous', 'Previous meetings'], ['library', 'Presentation Library']];

  function heroHtml() {
    const m = nextUp(), b = B();
    const call = `<button class="btn" type="button" data-br-call>${I.call}<span>Call a meeting</span></button>`;
    if (!m) {
      return `<section class="glass br-hero"><div><p class="eyebrow">Next</p><h2>No meeting is waiting for you</h2>
        <p class="br-sub">Call one with chosen members or the whole team. Your team also meets on its own and leaves you the minutes.</p></div>
        <div class="br-hero-acts">${call.replace('class="btn"', 'class="btn btn-primary"')}</div></section>`;
    }
    const grouped = P() && P().decisions ? P().decisions(m.id) : null;   // the presentation counts a decision raised twice once
    const decs = grouped != null ? grouped : decisionsOf(m).length;
    const lead = m.state === 'waiting_for_you' ? `The team has presented.${decs ? ` ${decs} decision${decs === 1 ? '' : 's'} they need from you.` : ''}` : (STATE[m.state] || ['', ''])[1] + '.';
    return `<section class="glass br-hero${m.state === 'waiting_for_you' ? ' is-ready' : ''}"><div><p class="eyebrow">${esc(KIND[m.kind] || 'Meeting')} · ${esc(sched(m))}</p>
      <h2>${esc(m.subject)}</h2><p class="br-sub">${stateChip(m)} ${esc(lead)}</p>${speaking(m)}<p class="br-sub">${people(m)}</p></div>
      <div class="br-hero-acts">${presentBtn(m, true)}<button class="btn${presentBtn(m) ? '' : ' btn-primary'}" type="button" data-br-open="${esc(m.id)}">${I.enter}<span>Enter meeting</span></button>${call}</div></section>`;
  }

  function rowHtml(m) {
    const mins = minutesOf(m);
    return `<li><button class="br-row" type="button" data-br-open="${esc(m.id)}">
      <span class="br-row-t">${esc(m.subject)}</span>
      <span class="br-row-m">${stateChip(m)}<span>${esc(KIND[m.kind])}</span><span>${esc(m.id)}</span><span>${esc(m.state === 'closed' ? 'closed ' + when(m.updated) : sched(m))}</span></span>
      ${mins ? `<span class="br-row-h">${esc(mins.headline)}</span>` : `<span class="br-row-h">${people(m)}</span>`}</button></li>`;
  }

  function tabHtml() {
    const o = openMeetings().sort(byNew), p = pastMeetings();
    if (st.tab === 'upcoming') return o.length ? `<ul class="br-rows">${o.map(rowHtml).join('')}</ul>` : '<p class="empty">No meeting is open. Call one above.</p>';
    if (st.tab === 'library') return P() ? P().libraryHtml() : '<p class="empty">The Presentation Library did not load. Reload the HQ (Command-R).</p>';
    if (st.tab === 'previous') return p.length ? `<ul class="br-rows">${p.map(rowHtml).join('')}</ul>` : '<p class="empty">No meeting has closed yet.</p>';
    if (st.tab === 'agendas') {
      const a = meetings().filter(m => agendaOf(m)).sort(byNew);
      return a.length ? a.map(m => { const e = agendaOf(m); return `<article class="br-block"><header><h3>${esc(m.subject)}</h3><span>${stateChip(m)} ${esc(m.id)} · ${esc(when(e.at))}</span></header>
        <p class="br-say">${esc(e.purpose)}</p><ol class="br-agenda">${(e.items || []).map(x => `<li><b>${esc(x.title)}</b> <small>${esc(nameOf(x.owner))}</small>${x.aim ? `<span>${esc(x.aim)}</span>` : ''}</li>`).join('')}</ol>
        <button class="btn btn-ghost" type="button" data-br-open="${esc(m.id)}">${I.enter}<span>Enter</span></button></article>`; }).join('') : '<p class="empty">No agenda yet. The chair prepares one before every meeting.</p>';
    }
    if (st.tab === 'minutes') {
      const a = meetings().filter(m => minutesOf(m)).sort(byNew);
      return a.length ? a.map(m => `<article class="br-block"><header><h3>${esc(m.subject)}</h3><span>${esc(m.id)} · ${esc(when(minutesOf(m).at))} · ${esc((m.runs || []).length)} runs</span></header>
        <p class="br-head">${esc(minutesOf(m).headline)}</p><button class="btn btn-ghost" type="button" data-br-open="${esc(m.id)}">${I.enter}<span>Minutes and transcript</span></button></article>`).join('')
        : '<p class="empty">No minutes yet. The chair writes them when a meeting ends.</p>';
    }
    if (st.tab === 'recs') {
      const rows = [];
      meetings().slice().sort(byNew).forEach(m => {
        const mins = minutesOf(m);
        const recs = mins ? (mins.recommendations || []) : (m.entries || []).flatMap(e => (e.recommendations || []).map(r => Object.assign({ by: e.by }, r)));
        if (recs.length) rows.push(`<article class="br-block"><header><h3>${esc(m.subject)}</h3><span>${esc(m.id)} · ${mins ? 'agreed in the minutes' : 'as presented'}</span></header><ul class="br-list">${recs.map(r => `<li>${recHtml(r)}</li>`).join('')}</ul></article>`);
      });
      return rows.join('') || '<p class="empty">No recommendations yet.</p>';
    }
    if (st.tab === 'approvals') {
      const waiting = ((W && W.decisions) || []).filter(d => d.state === 'waiting' && (TEST || !d.test));
      const fromMeetings = meetings().flatMap(m => (((m.outcomes || {}).card_queue) || []).filter(q => !q.card).map(q => Object.assign({ mid: m.id, subject: m.subject }, q)));
      const said = openMeetings().flatMap(m => minutesOf(m) ? [] : decisionsOf(m).map(d => Object.assign({ mid: m.id }, d)));
      return `<p class="br-sub">Decisions stay yours: Confirm, Not confirm or Change on each card in Approvals.</p>
        ${waiting.length ? `<ul class="br-list">${waiting.map(d => `<li><a class="br-card" href="#approvals" data-br-card="${esc(d.id)}">${esc(d.id)}</a> <b>${esc(d.title)}</b></li>`).join('')}</ul>` : '<p class="empty">No card is waiting in Approvals.</p>'}
        ${fromMeetings.length ? `<h4 class="br-h4">Coming to Approvals from meetings</h4><ul class="br-list">${fromMeetings.map(q => `<li>${decHtml(q)}<small>${esc(q.mid)} · card on ${esc(dayOf(q.waits_until))} (three new cards a day)</small></li>`).join('')}</ul>` : ''}
        ${said.length ? `<h4 class="br-h4">Raised in meetings still in session</h4><ul class="br-list">${said.map(d => `<li>${decHtml(d)}<small>${esc(d.mid)} · ${esc(nameOf(d.by))}</small></li>`).join('')}</ul>` : ''}`;
    }
    if (st.tab === 'actions') {
      const ts = ((W && W.tasks) || []).filter(t => (TEST || !t.test) && (t.links || []).some(l => /^MT-\d{4}$/.test(l)));
      if (!ts.length) return '<p class="empty">No action items yet. Meetings turn theirs into Team tasks.</p>';
      const today = new Date().toISOString().slice(0, 10);
      const late = t => t.state !== 'done' && t.due && t.due < today;
      return `<table class="br-table"><thead><tr><th>Action</th><th>Owner</th><th>Due</th><th>State</th><th>Meeting</th></tr></thead><tbody>${ts.sort((a, b) => (a.state === 'done') - (b.state === 'done') || String(a.due || '9').localeCompare(String(b.due || '9'))).map(t => `<tr class="${late(t) ? 'is-late' : ''}${t.state === 'done' ? ' is-done' : ''}">
        <td>${esc(t.title)}</td><td>${esc(nameOf(t.owner))}</td><td>${t.due ? esc(dayOf(t.due)) : '—'}${late(t) ? ' <b>late</b>' : ''}</td><td>${esc(t.state)}</td>
        <td>${(t.links || []).filter(l => /^MT-/.test(l)).map(l => `<button class="br-link" type="button" data-br-open="${esc(l)}">${esc(l)}</button>`).join(' ')}</td></tr>`).join('')}</tbody></table>`;
    }
    return '';
  }

  function availHtml() {
    const av = B().availability || { windows: [] }, wins = av.windows || [];
    const D = { mon: 'Mon', tue: 'Tue', wed: 'Wed', thu: 'Thu', fri: 'Fri', sat: 'Sat', sun: 'Sun' };
    if (st.editingAvail) {
      return `<section class="glass br-avail" aria-labelledby="br-av-h"><h3 id="br-av-h">When you are free for meetings</h3>
        <p class="br-sub">The team schedules meetings with you only inside these times. Leave it empty and meetings wait until you enter.</p>
        <div class="br-av-rows" data-br-av-rows>${(wins.length ? wins : [{ day: 'tue', from: '10:00', to: '11:30' }]).map(avRow).join('')}</div>
        <div class="br-acts"><button class="btn btn-ghost" type="button" data-br-av-add>Add a time</button>
        <button class="btn btn-primary" type="button" data-br-av-save>Save</button><button class="btn btn-ghost" type="button" data-br-av-cancel>Cancel</button></div></section>`;
    }
    return `<section class="glass br-avail" aria-labelledby="br-av-h"><h3 id="br-av-h">When you are free for meetings</h3>
      ${wins.length ? `<p class="br-sub">${wins.map(w => `${esc(D[w.day] || w.day)} ${esc(w.from)}–${esc(w.to)}`).join(' · ')}</p>${B().next_slot ? `<p class="br-sub">Next free time: ${esc(when(B().next_slot))}</p>` : ''}`
        : '<p class="br-sub">Not set. The team never guesses: until you set times, meetings with you are “ready when you are”.</p>'}
      <button class="btn btn-ghost" type="button" data-br-av-edit${bridge() ? '' : ' disabled title="Set your times in the HQ app."'}>Set times</button></section>`;
  }
  const avRow = w => `<div class="br-av-row"><select aria-label="Day">${['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'].map(d => `<option value="${d}"${d === w.day ? ' selected' : ''}>${{ mon: 'Monday', tue: 'Tuesday', wed: 'Wednesday', thu: 'Thursday', fri: 'Friday', sat: 'Saturday', sun: 'Sunday' }[d]}</option>`).join('')}</select>
    <input type="time" aria-label="From" value="${esc(w.from)}" step="900"><span>to</span><input type="time" aria-label="To" value="${esc(w.to)}" step="900">
    <button class="btn btn-ghost" type="button" data-br-av-del aria-label="Remove this time">Remove</button></div>`;

  function dashHtml() {
    const b = B();
    return `${heroHtml()}
      <div class="br-grid"><section class="glass br-board" aria-label="Boardroom dashboard">
        <div class="br-tabs" role="tablist">${TABS.map(([k, t]) => `<button class="br-tab" type="button" role="tab" aria-selected="${st.tab === k}" data-br-tab="${k}">${esc(t)}${k === 'upcoming' && openMeetings().length ? ` <span class="br-n">${openMeetings().length}</span>` : ''}${k === 'actions' ? ` <span class="br-n">${((W && W.tasks) || []).filter(t => (TEST || !t.test) && t.state !== 'done' && (t.links || []).some(l => /^MT-/.test(l))).length}</span>` : ''}</button>`).join('')}</div>
        <div class="br-tabbody" role="tabpanel">${tabHtml()}</div></section>
        <aside class="br-side">${availHtml()}
          <section class="glass br-about"><h3>How the Boardroom works</h3>
            <p>Each contribution is that member's own run of Claude: it reads HQ files only, and in a meeting only what every participant may read. Nothing is sent, paid, published or decided here.</p>
            <p>Members speak only while a meeting runs: when you call one or speak in it, or when the team calls one. ${b.enabled ? `Today: ${esc(b.runs_today || 0)} of ${esc((b.limits || {}).runs_per_day || 0)} meeting runs.` : '<b>Meeting runs are switched off.</b>'}</p>
            <p>Runs stop if Claude's sign-in on this Mac ends; the meeting keeps its place.</p></section></aside></div>`;
  }

  /* ---------- A meeting ---------- */
  function roomHtml(m) {
    const mins = minutesOf(m), open = OPEN.includes(m.state), app = !!bridge();
    const canSpeak = open && !['proposed', 'closing'].includes(m.state);
    const members = [m.chair].concat(m.participants || []);
    return `<section class="glass br-room" aria-labelledby="br-room-h">
      <header class="br-room-head"><button class="btn btn-ghost br-back" type="button" data-br-close>${I.back}<span>Boardroom</span></button>
        <p class="eyebrow">${esc(KIND[m.kind])} · ${esc(m.id)} · ${esc(sched(m))}</p>
        <h2 id="br-room-h" tabindex="-1">${esc(m.subject)}</h2>
        <p class="br-sub">${stateChip(m)} ${esc((STATE[m.state] || ['', ''])[1])} · called by ${esc(m.called_by === 'founder' ? 'you' : m.called_by_name)}, ${esc(when(m.created))}</p>
        ${speaking(m)}
        <p class="br-sub">${people(m)} · ${esc((m.runs || []).length)} runs · about US$${esc(Number(m.cost_usd || 0).toFixed(2))} of plan usage, as the runs reported it</p>
        ${m.purpose ? `<p class="br-purpose">${esc(m.purpose)}</p>` : ''}
        <div class="br-acts">${presentBtn(m, m.state !== 'proposed')}${P() && P().has(m.id) ? `<button class="btn" type="button" data-pm-open="${esc(m.id)}" data-pm-talk-open>Discussion</button>` : ''}${m.state === 'proposed' ? `<button class="btn btn-primary" type="button" data-br-act="start"${app ? '' : ' disabled'}>Start meeting</button>` : ''}
          ${open && m.agenda && !['proposed', 'called', 'closing'].includes(m.state) ? `<button class="btn" type="button" data-br-act="end"${app ? '' : ' disabled'}>End meeting</button>` : ''}
          ${open && m.state !== 'closing' ? `<button class="btn btn-ghost" type="button" data-br-act="cancel"${app ? '' : ' disabled'}>Cancel meeting</button>` : ''}</div></header>
      ${mins ? `<section class="br-minutes" aria-label="Minutes"><p class="eyebrow">Minutes · ${esc(when(mins.at))}</p>${minutesBody(m, mins)}${outcomesHtml(m)}</section>` : originHtml(m) + briefHtml(m)}
      <h3 class="br-h3">Transcript</h3>
      <ol class="br-entries">${(m.entries || []).map(e => entryHtml(m, e)).join('') || '<li class="br-e is-hq"><p>Nothing said yet.</p></li>'}</ol>
      ${canSpeak ? `<form class="br-say-form" data-br-say>
        <label class="br-l" for="br-words">Speak in the meeting</label>
        <textarea id="br-words" rows="3" maxlength="6000" placeholder="Ask a question, challenge a recommendation, or add your view…"${app ? '' : ' disabled'}></textarea>
        <div class="br-say-row"><select aria-label="What you are doing" data-br-says><option value="question">Ask</option><option value="challenge">Challenge</option><option value="comment">Comment</option></select>
          <div class="br-ask" role="group" aria-label="Who should answer (everyone, or up to three)"><label><input type="checkbox" value="all"><span>Everyone</span></label>${members.map(id => `<label><input type="checkbox" value="${esc(id)}"><span>${esc(nameOf(id))}</span></label>`).join('')}</div>
          <button class="btn btn-primary" type="submit"${app ? '' : ' disabled title="Speak from the HQ app."'}>Send</button></div>
        <p class="br-hint">${app ? 'Tick who should answer, Everyone for the whole room, or leave it to the chair. Each answer is that member\'s own run.' : 'Open HQ in the app to speak, assign work or end the meeting.'}</p></form>
      <form class="br-assign" data-br-assign><label class="br-l" for="br-task">Assign work</label>
        <div class="br-say-row"><input id="br-task" type="text" maxlength="600" placeholder="What needs doing" ${app ? '' : 'disabled'}>
          <select aria-label="Who" data-br-owner>${members.map(id => `<option value="${esc(id)}">${esc(nameOf(id))}</option>`).join('')}</select>
          <input type="date" aria-label="Due" data-br-due><button class="btn" type="submit"${app ? '' : ' disabled'}>Assign</button></div></form>` : ''}
    </section>`;
  }
  function outcomesHtml(m) {
    const o = m.outcomes || {}, out = [];
    (o.tasks || []).forEach(id => { const t = task(id); out.push(`<li>Task ${esc(id)}${t ? ` · ${esc(nameOf(t.owner))} · ${esc(t.title)}${t.state === 'done' ? ' · done' : ''}` : ''}</li>`); });
    (o.cards || []).forEach(id => { const c = card(id); out.push(`<li><a class="br-card" href="#approvals" data-br-card="${esc(id)}">${esc(id)}</a>${c ? ` ${esc(c.title)}` : ''}</li>`); });
    if (o.inbox) out.push(`<li>My Inbox · <a href="#inbox" data-br-thread="${esc(o.inbox)}">${esc(o.inbox)}</a></li>`);
    if (o.staff) out.push(`<li>Staff Inbox · <a href="#inbox" data-br-thread="${esc(o.staff)}">${esc(o.staff)}</a></li>`);
    if (o.calendar) out.push(`<li>Calendar · ${esc(dayOf(o.calendar))}</li>`);
    (o.proposed || []).forEach(id => out.push(`<li>Next meeting proposed · <button class="br-link" type="button" data-br-open="${esc(id)}">${esc(id)}</button></li>`));
    const drafts = ((W && W.drafts) || []).filter(d => (d.links || []).includes(m.id));
    drafts.forEach(d => out.push(`<li>Draft · <a href="#drafts" data-br-draft="${esc(d.id)}">${esc(d.title)}</a></li>`));
    return out.length ? `<div class="br-sec is-out"><h4>Where it went</h4><ul>${out.join('')}</ul></div>` : '';
  }

  /* ---------- Call a meeting ---------- */
  function callHtml() {
    const ids = (B().members || []).slice().sort((a, b) => String((role(a) || {}).dept || '').localeCompare(String((role(b) || {}).dept || '')) || nameOf(a).localeCompare(nameOf(b)));
    return `<section class="glass br-call" aria-labelledby="br-call-h"><form data-br-callform>
      <header><button class="btn btn-ghost br-back" type="button" data-br-close>${I.back}<span>Boardroom</span></button><h2 id="br-call-h" tabindex="-1">Call a meeting</h2></header>
      <fieldset class="br-kind"><legend class="br-l">Who meets</legend>
        <label><input type="radio" name="br-kind" value="executive" checked><span><b>With me</b> The team presents to you; you ask, challenge and assign.</span></label>
        <label><input type="radio" name="br-kind" value="internal"><span><b>The team, without me</b> They debate and leave you the minutes.</span></label></fieldset>
      <label class="br-l" for="br-subj">Subject</label><input id="br-subj" type="text" maxlength="160" required placeholder="What the meeting is about">
      <label class="br-l" for="br-purp">What you want from it <small>(optional)</small></label><textarea id="br-purp" rows="3" maxlength="3000"></textarea>
      <label class="br-l" for="br-items">Agenda points <small>(optional, one per line)</small></label><textarea id="br-items" rows="3" maxlength="1600"></textarea>
      <fieldset class="br-who"><legend class="br-l">Members <small>(Timothée chairs every meeting)</small></legend>
        <label class="br-all"><input type="checkbox" data-br-all><span>The whole team</span></label>
        <div class="br-members">${ids.map(id => `<label><input type="checkbox" value="${esc(id)}"><span>${esc(nameOf(id))}<small>${esc(titleOf(id))}</small></span></label>`).join('')}</div></fieldset>
      <div class="br-when" data-br-when><label class="br-l" for="br-at">When <small>(optional: leave empty to meet now)</small></label><input id="br-at" type="datetime-local" step="900"></div>
      <p class="br-est" data-br-est aria-live="polite"></p>
      <div class="br-acts"><button class="btn btn-primary" type="submit"${bridge() ? '' : ' disabled title="Call a meeting from the HQ app."'}>Call meeting</button>
        <button class="btn btn-ghost" type="button" data-br-close>Cancel</button></div>
      ${bridge() ? '' : '<p class="br-hint">Open HQ in the app to call a meeting. This page only shows them.</p>'}</form></section>`;
  }
  function updateEstimate() {
    const f = $('[data-br-callform]');
    if (!f) return;
    const all = $('[data-br-all]', f).checked, picked = $$('.br-members input:checked', f).length;
    $$('.br-members input', f).forEach(x => { x.disabled = all; });
    const n = all ? (B().members || []).length : picked;
    const exec = ($('input[name=br-kind]:checked', f) || {}).value === 'executive';
    $('[data-br-when]', f).hidden = !exec;
    const max = (B().limits || {}).max_participants || 8;
    const runs = runsFor(n);
    $('[data-br-est]', f).innerHTML = !n ? 'Choose who takes part.'
      : !all && n > max ? `At most ${esc(max)} members, or choose the whole team.`
      : `About ${esc(runs)} runs before you speak, roughly US$${esc((runs * EST).toFixed(2))} of your Claude plan's usage (an estimate).`
        + (all ? ' With the whole team, everyone can check only the files all members share: the rules, job cards and brand files.' : ' Each run reads only what everyone in the meeting may read.');
  }

  /* ---------- Drawing ---------- */
  function render() {
    W = window.HQ_WORKFORCE || W;
    const host = $('[data-boardroom]');
    if (!host) return;
    badge();
    if (!W) { host.innerHTML = '<p class="empty">The Boardroom did not load. Ask your Chief of Staff to refresh the HQ.</p>'; return; }
    const typing = document.activeElement && host.contains(document.activeElement) && /^(TEXTAREA|INPUT|SELECT)$/.test(document.activeElement.tagName);
    if (typing && (st.calling || st.editingAvail || st.open)) {   // a refresh never wipes words you are typing
      const m = st.open && meetings().find(x => x.id === st.open);
      const list = $('.br-entries', host), live = $('.br-room .br-live', host);
      if (m && list) { list.innerHTML = (m.entries || []).map(e => entryHtml(m, e)).join(''); if (live) live.outerHTML = speaking(m) || '<span></span>'; }
      return;
    }
    if (st.calling) { host.innerHTML = callHtml(); updateEstimate(); return; }
    const m = st.open && meetings().find(x => x.id === st.open);
    if (m) {
      host.innerHTML = roomHtml(m);
      seen[m.id] = (m.entries || []).length; saveSeen();
      return;
    }
    st.open = null;
    host.innerHTML = dashHtml();
  }
  function badge() {
    const n = meetings().filter(m => m.state === 'waiting_for_you').length;
    $$('[data-br-badge]').forEach(el => { el.hidden = n === 0; });
    $$('[data-br-count]').forEach(el => { el.textContent = String(n); });
  }
  function open(id) {
    if (!meetings().some(m => m.id === id)) return;
    st.open = id; st.calling = false;
    if (location.hash !== '#boardroom') location.hash = '#boardroom';
    render();
    const h = $('#br-room-h');
    if (h) { h.focus({ preventScroll: true }); h.scrollIntoView({ block: 'start' }); }
  }
  const reload = () => { if (window.HQTeam && window.HQTeam.reload) window.HQTeam.reload(); };
  const ref = () => { const d = new Date(), p = n => String(n).padStart(2, '0'); return `M-${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}-${Math.floor(Math.random() * 65536).toString(16).padStart(4, '0')}`; };
  async function send(msg, okText) {
    if (!bridge()) { UI.toast('Open HQ in the app to do this. This page only shows the Boardroom.', 6000); return null; }
    if (st.busy) return null;
    st.busy = true;
    let r = null;
    try { r = await bridge().postMessage(Object.assign({ ref: ref() }, msg)); } catch (e) { r = { ok: false, error: 'The app did not answer.' }; }
    st.busy = false;
    if (r && r.ok) {
      const s = String(r.started || '');
      const extra = s === 'off' ? ' Meeting runs are switched off, so no one speaks until they are on.'
        : /^not started: /.test(s) ? ` The team could not start: ${s.slice(13)}.` : '';
      UI.toast(okText + extra, extra ? 9000 : 7000);
      reload();
    }
    else UI.toast(`Not done: ${String((r && r.error) || 'the app could not file it.')}`, 9000);
    return r;
  }

  /* ---------- Your clicks ---------- */
  document.addEventListener('click', async e => {
    const t = e.target.closest && e.target.closest('[data-br-open],[data-br-call],[data-br-close],[data-br-tab],[data-br-act],[data-br-card],[data-br-thread],[data-br-draft],[data-br-av-edit],[data-br-av-add],[data-br-av-del],[data-br-av-save],[data-br-av-cancel]');
    if (!t || !$('[data-boardroom]') || !$('#view-boardroom').contains(t)) return;
    if (t.hasAttribute('data-br-open')) { open(t.getAttribute('data-br-open')); return; }
    if (t.hasAttribute('data-br-call')) { st.calling = true; st.open = null; render(); const h = $('#br-call-h'); if (h) h.focus(); return; }
    if (t.hasAttribute('data-br-close')) { st.calling = false; st.open = null; render(); return; }
    if (t.hasAttribute('data-br-tab')) { st.tab = t.getAttribute('data-br-tab'); render(); return; }
    if (t.hasAttribute('data-br-card')) { location.hash = '#approvals'; return; }
    if (t.hasAttribute('data-br-thread')) { e.preventDefault(); location.hash = '#inbox'; setTimeout(() => { const b = document.querySelector(`[data-ib-open="${t.getAttribute('data-br-thread')}"]`); if (b) b.click(); }, 150); return; }
    if (t.hasAttribute('data-br-draft')) { e.preventDefault(); if (window.HQDrafts && window.HQDrafts.open) window.HQDrafts.open(t.getAttribute('data-br-draft')); return; }
    if (t.hasAttribute('data-br-av-edit')) { st.editingAvail = true; render(); return; }
    if (t.hasAttribute('data-br-av-cancel')) { st.editingAvail = false; render(); return; }
    if (t.hasAttribute('data-br-av-add')) { const rows = $('[data-br-av-rows]'); if (rows && rows.children.length < 21) rows.insertAdjacentHTML('beforeend', avRow({ day: 'thu', from: '14:00', to: '15:00' })); return; }
    if (t.hasAttribute('data-br-av-del')) { const row = t.closest('.br-av-row'); if (row) row.remove(); return; }
    if (t.hasAttribute('data-br-av-save')) {
      const wins = $$('.br-av-row').map(r => { const [from, to] = $$('input[type=time]', r).map(x => x.value); return { day: $('select', r).value, from, to }; });
      const r = await send({ action: 'availability', windows: wins }, 'Saved. The team schedules meetings with you only inside these times.');
      if (r && r.ok) { st.editingAvail = false; render(); }
      return;
    }
    if (t.hasAttribute('data-br-act')) {
      const act = t.getAttribute('data-br-act'), m = meetings().find(x => x.id === st.open);
      if (!m) return;
      const ask = { end: 'End this meeting? The chair then writes the minutes, and the outcomes go to Tasks, Approvals and your Inbox.', cancel: 'Cancel this meeting? Nothing more is said in it.', start: 'Start this meeting now? The team begins with the agenda.' }[act];
      if (ask && !window.confirm(ask)) return;
      await send({ action: act, meeting: m.id }, { end: 'Ended. The chair is writing the minutes.', cancel: 'Cancelled.', start: 'Started. The chair is preparing the agenda.' }[act]);
    }
  });
  document.addEventListener('change', e => {
    if (e.target.closest && e.target.closest('[data-br-callform]')) updateEstimate();
    if (e.target.closest && e.target.closest('.br-ask')) {
      const boxes = $$('.br-ask input'), max = (B().limits || {}).answerers_max || 3;
      if (e.target.checked && e.target.value === 'all') boxes.forEach(x => { if (x !== e.target) x.checked = false; });   // Everyone, or named members
      else if (e.target.checked) boxes.forEach(x => { if (x.value === 'all') x.checked = false; });
      if (boxes.filter(x => x.checked && x.value !== 'all').length > max) { e.target.checked = false; UI.toast(`Ask at most ${max} members at once, or tick Everyone.`); }
    }
  });
  document.addEventListener('submit', async e => {
    const f = e.target;
    if (f.matches('[data-br-callform]')) {
      e.preventDefault();
      const all = $('[data-br-all]', f).checked, ids = $$('.br-members input:checked', f).map(x => x.value);
      const kind = ($('input[name=br-kind]:checked', f) || {}).value || 'executive';
      const subject = $('#br-subj', f).value.trim(), at = $('#br-at', f).value;
      if (!subject) { UI.toast('Give the meeting a subject.'); return; }
      if (!all && !ids.length) { UI.toast('Choose who takes part.'); return; }
      const msg = { action: 'call', kind, subject, purpose: $('#br-purp', f).value.trim(), with: all ? 'all' : ids,
        agenda: $('#br-items', f).value.split('\n').map(x => x.trim()).filter(Boolean).slice(0, 8) };
      if (kind === 'executive' && at) msg.at = at;   // your own clock's time; the app writes its zone out
      const r = await send(msg, kind === 'executive' ? 'Called. The chair prepares the agenda, then the team presents. Enter when you are ready.' : 'Called. The team is meeting; the minutes come to you.');
      if (r && r.ok) { st.calling = false; st.open = r.meeting || null; render(); }
      return;
    }
    if (f.matches('[data-br-say]')) {
      e.preventDefault();
      const m = meetings().find(x => x.id === st.open), ta = $('textarea', f);
      if (!m || !ta.value.trim()) return;
      const picked = $$('.br-ask input:checked', f).map(x => x.value), to = picked.includes('all') ? ['all'] : picked;
      const r = await send({ action: 'say', meeting: m.id, body: ta.value.trim(), says: $('[data-br-says]', f).value, to }, to[0] === 'all' ? 'Sent to everyone. Members answer when they have something new; it appears here as each one speaks.' : 'Sent. The team is answering; it appears here as each member speaks.');
      if (r && r.ok) { ta.value = ''; ta.blur(); render(); }
      return;
    }
    if (f.matches('[data-br-assign]')) {
      e.preventDefault();
      const m = meetings().find(x => x.id === st.open), what = $('#br-task', f);
      if (!m || !what.value.trim()) return;
      const r = await send({ action: 'assign', meeting: m.id, owner: $('[data-br-owner]', f).value, body: what.value.trim(), due: $('[data-br-due]', f).value || '' }, 'Assigned. It is a Team task now, linked to this meeting.');
      if (r && r.ok) { what.value = ''; what.blur(); render(); }
    }
  });

  /* ---------- Live while the team is speaking ---------- */
  setInterval(() => {
    if (document.hidden || !location.hash.startsWith('#boardroom')) return;
    if (meetings().some(m => RUNNING.includes(m.state) || m.working)) reload();
  }, 8000);
  document.addEventListener('hq:workforce', () => { W = window.HQ_WORKFORCE || W; render(); });
  window.HQBoardroom = { open, send, render, waiting: () => meetings().filter(m => m.state === 'waiting_for_you').length };
  render();
})();
