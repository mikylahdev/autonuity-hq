/* =============================================================================
   AUTONUITY™ HQ · Boardroom · Presentation Mode · v1 · Thu Dec 17, 2026
   The founder's words: "I want to enter a meeting, sit back and have my executive team walk me through everything I need to
   know, one slide at a time, at my own pace."
   The slides come from the page data (window.HQ_WORKFORCE.presentations), built by 02_Workforce/tools/boardroom_deck.py
   from the meeting's own record: a member's slide shows that member's own words; HQ's slides say they come from HQ records.
   This file adds no words to any slide. It decides, sends and approves nothing: a question goes into the meeting through the
   HQ app (the same bridge as the Boardroom), and decisions stay on their cards in Approvals.
   Voices are off unless you turn them on; they use only this Mac's own voices (no audio leaves the Mac).
   v2 · Fri Dec 18, 2026 · Live Boardroom Discussions. The founder's words: "Create a shared live conversation alongside the
   presentation." The Discussion panel shows the meeting's own record as it grows: every message in it is a member's own run,
   your own words or a line from HQ. This file writes none of them. Your controls (join or observe, open a discussion, ask
   everyone, speak to one member, pause, summarize, a motion, the next topic, end) go through the HQ app like everything else,
   and a motion only records where the team stands: decisions stay cards in Approvals.
   ============================================================================= */
(function () {
  'use strict';
  const UI = window.HQUI;
  if (!UI) return;
  const esc = UI.esc;
  const $ = (s, el = document) => el.querySelector(s);
  const TEST = /[?&]test=fictional(&|$)/.test(location.search);
  const W = () => window.HQ_WORKFORCE || {};
  const decks = () => (W().presentations || []).filter(d => TEST || !d.test);
  const deckOf = id => decks().find(d => d.meeting === id) || null;
  const meetingOf = id => (W().meetings || []).find(m => m.id === id) || null;
  const roleOf = id => (W().roles || []).find(r => r.id === id) || null;
  const nameOf = id => ((roleOf(id) || {}).name || id);
  const bridge = () => window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqBoardroom;
  const STATUS = { done: ['Completed / on track', 'done'], progress: ['In progress', 'progress'], attention: ['Requires attention', 'attention'],
    urgent: ['Urgent / at risk', 'urgent'], approval: ['Awaiting your approval', 'approval'] };
  const BASIS = { actual: 'Actual result', projection: 'Projection', proposal: 'Proposed', record: 'HQ record' };
  const EMBLEM = '01_Company_Brain/Brand_Assets/Originals/Luminous%20Cyan%20Star%20Compass%20Emblem.png';
  const EMBLEM_SMALL = '01_Company_Brain/Brand_Assets/Icons/icon-192x192.png';   // the same symbol, scaled only (Brand_Assets/README.md): for the PDF
  const OPEN = ['called', 'in_session', 'waiting_for_you', 'answering'];
  const fmt = n => Number(n || 0).toLocaleString('en-CA');
  const F = o => new Intl.DateTimeFormat('en-CA', o);
  const fDay = F({ weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
  const fMonth = F({ month: 'long', year: 'numeric' });
  const dayOf = iso => { const d = new Date(iso); return isNaN(d) ? '' : fDay.format(d); };
  const SVG = p => `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
  const I = {
    prev: SVG('<path d="M10 3L5 8l5 5"/>'), next: SVG('<path d="M6 3l5 5-5 5"/>'), play: SVG('<path d="M5 3.5v9l7-4.5z"/>'),
    pause: SVG('<path d="M5.5 3.5v9M10.5 3.5v9"/>'), full: SVG('<path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10"/>'),
    close: SVG('<path d="M4 4l8 8M12 4l-8 8"/>'), down: SVG('<path d="M8 2.5v8M4.5 7.5L8 11l3.5-3.5M3 13.5h10"/>'),
    ask: SVG('<path d="M2.5 3.5h11v7H7l-3 2.5v-2.5H2.5z"/>'), simple: SVG('<path d="M3 4.5h10M3 8h7M3 11.5h4"/>'),
    evidence: SVG('<circle cx="7" cy="7" r="4"/><path d="M10 10l3.5 3.5"/>'), work: SVG('<path d="M3 8.5l3.2 3L13 4.5"/>'),
    cards: SVG('<rect x="2.5" y="3.5" width="11" height="9" rx="1.5"/><path d="M5 7h6M5 9.5h4"/>'), voice: SVG('<path d="M3 6v4h2.5L9 13V3L5.5 6z"/><path d="M11.5 5.5a3.5 3.5 0 010 5"/>'),
    talk: SVG('<path d="M2.5 3.5h8v5.5H6l-2.5 2v-2h-1z"/><path d="M10.5 6h3v5.5h-1v2l-2.5-2H7.5"/>'),
  };

  /* ---------- Where you are ---------- */
  const st = { id: null, i: 0, more: null, ask: false, playing: false, timer: null, min: false, menu: false, from: null,
    notes: false, form: null, topic: null, words: '', q: '', to: 'all', says: 'comment', reply: null };
  const PLACE = TEST ? 'autonuity-hq-pm-test-v1' : 'autonuity-hq-pm-v1';
  const VOICE = 'autonuity-hq-pm-voice-v1';
  const store = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private mode */ } };
  const load = (k, d) => { try { const v = JSON.parse(localStorage.getItem(k) || 'null'); return v == null ? d : v; } catch (e) { return d; } };
  const places = load(PLACE, {});
  const keyOf = s => s ? `${s.section}|${s.title}` : '';
  const deck = () => st.id && deckOf(st.id);
  const slides = () => ((deck() || {}).slides || []);
  const cur = () => slides()[st.i] || null;
  const savePlace = () => { const s = cur(); if (st.id && s) { places[st.id] = { key: keyOf(s), i: st.i, at: Date.now() }; store(PLACE, places); } };
  const placeOf = id => { const p = places[id], d = deckOf(id); if (!p || !d) return null; const k = d.slides.findIndex(s => keyOf(s) === p.key); return k >= 0 ? k : Math.min(p.i || 0, d.slides.length - 1); };

  /* ---------- Charts: drawn from the slide's own figures ---------- */
  function chartHtml(c) {
    if (!c) return '';
    const items = c.items || [];
    if (c.type === 'timeline') {
      return `<ol class="pm-timeline">${items.map(x => `<li><span class="pm-tl-dot" aria-hidden="true"></span><b>${esc(x.due_label || 'No date')}</b>
        <span><strong>${esc(x.owner_name || x.owner || '')}</strong> ${esc(x.what || '')}</span></li>`).join('')}</ol>`;
    }
    const W0 = 480, H0 = 300, top = 34, base = 248, span = base - top - 26;
    const vals = items.map(x => Math.max(Number(x.value) || 0, Number(x.actual) || 0)).concat([Number(c.line) || 0]);
    const max = Math.max(1, ...vals);
    const bw = (W0 - 40) / Math.max(items.length, 1);
    const h = v => span * (Number(v) || 0) / max;
    let g = '';
    items.forEach((x, k) => {
      const x0 = 20 + k * bw;
      if (c.type === 'compare') {
        const h1 = h(x.value), h2 = h(x.actual);
        g += `<rect class="pm-bar is-plan" x="${x0 + bw * .14}" y="${base - h1}" width="${bw * .34}" height="${h1}" rx="3"/>`;
        g += `<rect class="pm-bar is-actual" x="${x0 + bw * .52}" y="${base - Math.max(h2, 1.5)}" width="${bw * .34}" height="${Math.max(h2, 1.5)}" rx="3"/>`;
        g += `<text class="pm-val" x="${x0 + bw * .31}" y="${base - h1 - 8}" text-anchor="middle">${esc(fmt(x.value))}</text>`;
        g += `<text class="pm-val is-actual" x="${x0 + bw * .69}" y="${base - Math.max(h2, 1.5) - 8}" text-anchor="middle">${esc(fmt(x.actual))}</text>`;
      } else {
        const hv = h(x.value), cls = c.type === 'status' ? ` is-${x.status}` : '';
        g += `<rect class="pm-bar${cls}" x="${x0 + bw * .17}" y="${base - Math.max(hv, 1.5)}" width="${bw * .66}" height="${Math.max(hv, 1.5)}" rx="4"/>`;
        g += `<text class="pm-val" x="${x0 + bw / 2}" y="${base - Math.max(hv, 1.5) - 9}" text-anchor="middle">${esc(fmt(x.value))}</text>`;
      }
      g += `<text class="pm-lab" x="${x0 + bw / 2}" y="${base + 22}" text-anchor="middle">${esc(x.short || x.label || '')}</text>`;
    });
    if (c.line) {
      const y = base - h(c.line);
      g += `<line class="pm-line" x1="14" x2="${W0 - 14}" y1="${y}" y2="${y}"/><text class="pm-line-lab" x="18" y="${y - 8}">${esc(c.line_label || '')}</text>`;
    }
    const note = c.note || (c.legend || []).join(' · ');
    const aria = items.map(x => `${x.label}: ${fmt(x.value)}${x.actual != null ? `, actual ${fmt(x.actual)}` : ''}`).join('; ');
    return `<svg class="pm-svg" viewBox="0 0 ${W0} ${H0}" role="img" aria-label="${esc(aria)}">
      ${note ? `<text class="pm-note" x="18" y="20">${esc(note)}</text>` : ''}${c.type === 'compare' ? `<g class="pm-legend"><rect class="pm-bar is-plan" x="${W0 - 176}" y="10" width="11" height="11" rx="2"/><text x="${W0 - 160}" y="20">Target</text><rect class="pm-bar is-actual" x="${W0 - 98}" y="10" width="11" height="11" rx="2"/><text x="${W0 - 82}" y="20">Signed</text></g>` : ''}${g}</svg>`;
  }

  /* ---------- One slide ---------- */
  function slideHtml(d, s, k, n, small) {
    const status = s.status && STATUS[s.status];
    const pts = (s.points || []).map(p => `<li${p.q ? '' : ' class="is-hq"'}>${p.label ? `<b>${esc(p.label)}</b> ` : ''}<span>${esc(p.text)}</span></li>`).join('');
    const by = s.by_name ? `<strong>${esc(s.by_name)}</strong><span>${esc(s.by_title || '')}</span>${(s.also || []).length ? `<em>Also raised by ${esc(s.also.join(' and '))}</em>` : ''}` : '<span>From HQ records</span>';
    return `<article class="pm-slide is-${esc(s.section)}${s.chart ? ' has-chart' : ''}" aria-roledescription="slide" aria-label="Slide ${k + 1} of ${n}">
      <header class="pm-sh"><img class="pm-emblem" src="${small ? EMBLEM_SMALL : EMBLEM}" alt="" width="64" height="64"><span class="pm-sec">${esc(s.section_label || '')}</span><span class="pm-num">${k + 1} / ${n}</span></header>
      <div class="pm-meta">${status ? `<span class="pm-status is-${status[1]}"><i aria-hidden="true"></i>${esc(status[0])}</span>` : '<span></span>'}
        ${s.basis ? `<span class="pm-basis is-${esc(s.basis)}">${esc(BASIS[s.basis] || s.basis)}</span>` : ''}</div>
      <div class="pm-body"><div class="pm-words"><h2 class="pm-title">${esc(s.title)}</h2>${pts ? `<ul class="pm-points">${pts}</ul>` : ''}</div>
        ${s.chart ? `<figure class="pm-chart">${chartHtml(s.chart)}</figure>` : ''}</div>
      <footer class="pm-by">${by}<span class="pm-mt">${esc(d.meeting)} · Private</span></footer></article>`;
  }

  /* ---------- More: the detail behind a slide ---------- */
  const para = (label, t) => t ? `<section><h4>${esc(label)}</h4><p>${esc(t)}</p></section>` : '';
  const files = f => (f || []).length ? `<section><h4>Files read for this</h4><ul class="pm-files">${f.map(x => `<li><code>${esc(x)}</code></li>`).join('')}</ul></section>` : '';
  const found = ok => ok === true ? '<span class="pm-ok">File found in the HQ</span>' : ok === false ? '<span class="pm-miss">File not found in the HQ</span>' : '<span class="pm-none">No file named</span>';
  function moreHtml(d, s, mode) {
    const m = s.more || {};
    if (mode === 'work') {
      const items = [];
      d.slides.filter(x => x.section === 'done').forEach(x => ((x.more || {}).items || []).forEach(it => items.push(Object.assign({ by: x.by_name }, it))));
      return `<h3>Completed work</h3><p class="pm-hint">As the members showed it in this meeting. HQ checks that each named file exists.</p>
        ${items.length ? `<ul class="pm-work">${items.map(it => `<li><b>${esc(it.by || '')}</b> ${esc(it.text)}${it.path ? `<code>${esc(it.path)}</code>` : ''}${found(it.found)}</li>`).join('')}</ul>` : '<p class="pm-hint">No completed work was shown in this meeting.</p>'}`;
    }
    if (mode === 'approvals') {
      const dec = d.slides.filter(x => x.section === 'decide');
      const cards = (W().decisions || []).filter(c => c.state === 'waiting' && (TEST || !c.test) && (c.links || []).includes(d.meeting));
      return `<h3>Decisions for you</h3><p class="pm-hint">Raised in this meeting. Each becomes a card in Approvals when the meeting ends. Only your press there decides.</p>
        ${dec.length ? `<ol class="pm-dec">${dec.map(x => `<li><button type="button" class="pm-link" data-pm-go="${x.n - 1}">${esc(x.title)}</button><small>${esc(x.by_name || 'HQ')}</small></li>`).join('')}</ol>` : '<p class="pm-hint">No decision was raised.</p>'}
        ${cards.length ? `<h4>Cards already waiting from this meeting</h4><ul class="pm-dec">${cards.map(c => `<li>${esc(c.id)} · ${esc(c.title || c.summary || '')}</li>`).join('')}</ul>` : ''}
        <button class="btn btn-primary" type="button" data-pm-approvals>${I.cards}<span>Open Approvals</span></button>`;
    }
    let body = '';
    if (s.section === 'summary') {
      body += para('Purpose', m.text);
      if ((m.agenda || []).length) body += `<section><h4>Agenda</h4><ol class="pm-ag">${m.agenda.map(x => `<li><b>${esc(x.title)}</b> <small>${esc(nameOf(x.owner))}</small>${x.aim ? `<span>${esc(x.aim)}</span>` : ''}</li>`).join('')}</ol></section>`;
      if ((m.members || []).length) body += `<section><h4>In the room</h4><p>${esc(m.members.join(' · '))}</p></section>`;
      if (s.chart && s.chart.type === 'status') body += `<section><h4>The counts</h4><ul class="pm-counts">${s.chart.items.map(x => `<li><span class="pm-status is-${esc(x.status)}"><i aria-hidden="true"></i>${esc(x.label)}</span><b>${esc(x.value)}</b></li>`).join('')}</ul></section>`;
      if (m.text && s.chart) body = para('How these are counted', m.text) + body.replace(para('Purpose', m.text), '');
    } else if (s.section === 'done') {
      body += `<section><h4>Completed, in ${esc(s.by_name || '')}'s words</h4><ul class="pm-work">${(m.items || []).map(it => `<li>${esc(it.text)}${it.path ? `<code>${esc(it.path)}</code>` : ''}${found(it.found)}</li>`).join('')}</ul></section>`;
    } else if (s.section === 'recs') {
      body += (m.recs || []).map((r, k) => `<section class="pm-rec"><h4>Recommendation ${k + 1}</h4><p class="pm-what">${esc(r.what)}</p>${r.why ? `<p><b>Why</b> ${esc(r.why)}</p>` : ''}${r.evidence ? `<p><b>Evidence</b> ${esc(r.evidence)}</p>` : ''}${r.profit ? `<p><b>Effect on revenue or profit</b> ${esc(r.profit)}</p>` : ''}</section>`).join('');
      if ((m.later || []).length) body += `<section><h4>In the second round</h4>${m.later.map(r => `<p class="pm-what">${esc(r.what)}</p>${r.why ? `<p>${esc(r.why)}</p>` : ''}`).join('')}</section>`;
    } else if (s.section === 'decide') {
      body += (m.items || []).map(x => `<section><h4>${esc(x.by_name || x.by)}${x.round > 1 ? ' · second round' : ''}</h4><p class="pm-what">${esc(x.decision)}</p>${x.recommended ? `<p><b>Recommended</b> ${esc(x.recommended)}</p>` : ''}${x.why ? `<p><b>Why</b> ${esc(x.why)}</p>` : ''}</section>`).join('');
      body += `<p class="pm-hint">${esc(m.card || '')}</p><button class="btn" type="button" data-pm-more="approvals">${I.cards}<span>All decisions for you</span></button>`;
    } else if (s.section === 'next') {
      body += `<ul class="pm-work">${(m.items || []).map(it => `<li>${esc(it.text)}</li>`).join('')}</ul><p class="pm-hint">Proposed in the meeting. They become Team tasks when the meeting ends.</p>`;
    } else if (s.section === 'debate') {
      body += para('Challenge', m.text) + para('Changed my mind', m.changed_mind);
    } else if (s.section === 'risks') {
      body += `<ul class="pm-work">${(m.items || []).map(it => `<li>${esc(it.text)}</li>`).join('')}</ul>`;
    } else if (s.section === 'talk') {   // Live Boardroom Discussions: a motion's positions, or the chair's summary
      if ((m.items || []).length) {
        body += `<section><h4>Where each member stood</h4><ul class="pm-work">${m.items.map(x => `<li><b>${esc(x.by_name || x.by || '')}</b> ${esc(POSITION[x.position] || x.position || '')}${x.reason ? `<span>${esc(x.reason)}</span>` : ''}${x.condition ? `<small>Condition: ${esc(x.condition)}</small>` : ''}</li>`).join('')}</ul></section>`;
        body += m.note ? `<p class="pm-hint">${esc(m.note)}</p>` : '';
      } else {
        const L = (label, xs, f) => (xs || []).length ? `<section><h4>${esc(label)}</h4><ul class="pm-work">${xs.map(x => `<li>${f ? f(x) : esc(x)}</li>`).join('')}</ul></section>` : '';
        body += para('The summary', m.text) + L('Agreed', m.agreed) + L('Disagreements', m.disputes, x => `<b>${esc(x.between || '')}</b> ${esc(x.about || '')}`)
          + L('Open questions', m.open_questions) + L('Proposals', m.proposals, x => `<b>${esc(nameOf(x.by))}</b> ${esc(x.what || '')}`)
          + para('Not yet heard', m.unheard) + para('Suggested next step', m.next);
      }
      body += `<button class="btn" type="button" data-pm-talk>${I.talk}<span>Open the discussion</span></button>`;
    } else if (s.section === 'outcome') {
      body += para('Headline', m.text) + para('Strategy', m.strategy) + para('Profitability', m.profit_path) + para('Still disputed', m.disagreements) + para('What the meeting could not check', m.limitations);
    } else {
      body += para(s.by_name ? `In ${s.by_name}'s words` : 'From HQ records', m.text) + para('Evidence', m.evidence) + para('What could not be checked', m.could_not_check);
    }
    if (s.section !== 'summary' && m.evidence && s.section !== 'money') body += para('Evidence', m.evidence);
    if (s.section === 'money') body += para('Source', m.evidence);
    body += files(m.files);
    return `<h3>${esc(s.section_label || 'More')}</h3>${s.by_name ? `<p class="pm-hint">${esc(s.by_name)} · ${esc(s.by_title || '')}</p>` : '<p class="pm-hint">From HQ records</p>'}${body || '<p class="pm-hint">Nothing more is recorded for this slide.</p>'}`;
  }

  /* ---------- The room ---------- */
  function host() {
    let el = $('[data-pm]');
    if (!el) {
      el = document.createElement('div');
      el.className = 'pm'; el.setAttribute('data-pm', ''); el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', 'Presentation');
      el.tabIndex = -1; el.hidden = true;
      document.body.appendChild(el);
    }
    return el;
  }
  function pill() {
    let el = $('[data-pm-pill]');
    if (!el) { el = document.createElement('button'); el.type = 'button'; el.className = 'pm-pill'; el.setAttribute('data-pm-pill', ''); el.hidden = true; document.body.appendChild(el); }
    return el;
  }
  function render() {
    const d = deck(), el = host(), p = pill();
    if (!d || !d.slides.length) { el.hidden = true; p.hidden = true; return; }
    st.i = Math.max(0, Math.min(st.i, d.slides.length - 1));
    const s = cur(), n = d.slides.length, m = meetingOf(d.meeting) || {};
    const canSpeak = !!bridge() && OPEN.includes(m.state);
    const askTo = s.by || m.chair || 'cos';
    const sections = (d.sections || []).map(k => { const f = d.slides.findIndex(x => x.section === k); return f < 0 ? '' : `<button type="button" class="pm-chip${s.section === k ? ' is-on' : ''}" data-pm-go="${f}">${esc(d.slides[f].section_label)}</button>`; }).join('');
    p.hidden = !st.min;
    p.innerHTML = `${I.play}<span>Back to the presentation · slide ${st.i + 1} of ${n}</span>`;
    el.hidden = st.min;
    if (st.min) { track(); return; }
    const keep = snap();
    const fresh = talk.open ? 0 : unread(m);
    el.classList.toggle('is-more', !!st.more);
    el.classList.toggle('is-talk', !!talk.open);
    el.innerHTML = `
      <header class="pm-top"><div class="pm-where"><img src="${EMBLEM}" alt="" width="30" height="30"><span><b>${esc(d.subject || d.meeting)}</b><small>${esc(d.meeting)} · ${n} slides · ${esc(stateLine(m, d))}</small></span></div>
        <nav class="pm-chips" aria-label="Sections">${sections}</nav>
        <div class="pm-top-acts">
          <button class="pm-btn${talk.open ? ' is-on' : ''}" type="button" data-pm-talk aria-pressed="${!!talk.open}" title="The live discussion (T)">${I.talk}<span>Discussion</span>${fresh ? `<b class="pm-count" aria-label="${fresh} new">${fresh > 99 ? '99+' : fresh}</b>` : ''}</button>
          <div class="pm-menu-wrap"><button class="pm-btn" type="button" data-pm-menu aria-expanded="${st.menu}">${I.down}<span>Download</span></button>
            ${st.menu ? `<div class="pm-menu" role="menu"><button type="button" role="menuitem" data-pm-export="pptx">PowerPoint (.pptx)</button><button type="button" role="menuitem" data-pm-export="pdf">PDF</button></div>` : ''}</div>
          <button class="pm-btn${voiceOn() ? ' is-on' : ''}" type="button" data-pm-voice aria-pressed="${voiceOn()}" title="Read each slide aloud, each member in their own voice from this Mac (Boardroom › Voice Settings)">${I.voice}<span>Voices</span></button>
          <button class="pm-btn" type="button" data-pm-full title="Full screen (F)">${I.full}<span>Full screen</span></button>
          <button class="pm-btn" type="button" data-pm-close title="Close (Esc)">${I.close}<span>Close</span></button></div></header>
      <main class="pm-stage" tabindex="-1">${slideHtml(d, s, st.i, n)}</main>
      ${talk.open ? talkHtml(d, m) : ''}
      <aside class="pm-more" aria-label="More about this slide"${st.more ? '' : ' hidden'}><button class="pm-x" type="button" data-pm-more-close aria-label="Close">${I.close}</button>${st.more ? moreHtml(d, s, st.more) : ''}</aside>
      ${st.ask ? `<form class="pm-ask" data-pm-askform><label for="pm-q">Ask ${esc(nameOf(askTo))}</label>
        <textarea id="pm-q" rows="3" maxlength="6000" placeholder="Your question about this slide…">${esc(st.q || '')}</textarea>
        <div><button class="btn btn-primary" type="submit">Send</button><button class="btn btn-ghost" type="button" data-pm-ask-cancel>Cancel</button>
        <small>${esc(nameOf(askTo))} answers in the meeting. The answer comes in as a new slide, and you keep your place.</small></div></form>` : ''}
      <div class="vc-cap pm-cap" data-voice-cap hidden></div>
      <footer class="pm-bar">
        <div class="pm-nav"><button class="pm-btn" type="button" data-pm-prev${st.i ? '' : ' disabled'} title="Previous (←)">${I.prev}<span>Previous</span></button>
          <button class="pm-btn is-play" type="button" data-pm-play aria-pressed="${st.playing}" title="${st.playing ? 'Pause' : 'Play'} (K)">${st.playing ? I.pause : I.play}<span>${st.playing ? 'Pause' : 'Play'}</span></button>
          <button class="pm-btn" type="button" data-pm-next${st.i < n - 1 ? '' : ' disabled'} title="Next (→)">${I.next}<span>Next</span></button></div>
        <div class="pm-acts">
          <button class="pm-btn" type="button" data-pm-ask${canSpeak ? '' : ' disabled'} title="${canSpeak ? '' : esc(cantSpeak(m))}">${I.ask}<span>Ask ${esc(nameOf(askTo))}</span></button>
          <button class="pm-btn" type="button" data-pm-simpler${canSpeak ? '' : ' disabled'} title="${canSpeak ? '' : esc(cantSpeak(m))}">${I.simple}<span>Explain more simply</span></button>
          <button class="pm-btn${st.more && st.more !== 'work' && st.more !== 'approvals' ? ' is-on' : ''}" type="button" data-pm-more="slide">${I.evidence}<span>Show evidence</span></button>
          <button class="pm-btn${st.more === 'work' ? ' is-on' : ''}" type="button" data-pm-more="work">${I.work}<span>Completed work</span></button>
          <button class="pm-btn${st.more === 'approvals' ? ' is-on' : ''}" type="button" data-pm-more="approvals">${I.cards}<span>Pending approvals</span></button></div></footer>
      <div class="pm-progress" aria-hidden="true"><span style="width:${((st.i + 1) / n * 100).toFixed(2)}%"></span></div>`;
    if (talk.open && m.id) { talk.seen[m.id] = lastN(m); saveTalk(); }
    unsnap(keep);
    savePlace();
    if (window.HQVoices) window.HQVoices.paint();   // the caption of whoever is speaking, kept through every redraw
    track();
  }
  /* A re-draw keeps what you are typing, where the cursor is and where you have scrolled the conversation. */
  function snap() {
    const el = host(), a = document.activeElement, log = $('.pt-log', el);
    const inside = a && a !== el && el.contains(a) && a.id;
    return { id: inside ? a.id : null, s: inside && typeof a.selectionStart === 'number' ? a.selectionStart : null,
      e: inside && typeof a.selectionEnd === 'number' ? a.selectionEnd : null,
      top: log ? log.scrollTop : null, bottom: log ? log.scrollHeight - log.scrollTop - log.clientHeight < 48 : true };
  }
  function unsnap(k) {
    const el = host(), log = $('.pt-log', el);
    if (log) log.scrollTop = k.bottom || k.top == null ? log.scrollHeight : k.top;
    if (!k.id) return;
    const x = document.getElementById(k.id);
    if (!x || !el.contains(x) || x.disabled) return;
    x.focus({ preventScroll: true });
    if (k.s != null && typeof x.setSelectionRange === 'function') { try { x.setSelectionRange(k.s, k.e); } catch (e) { /* not a text field */ } }
  }
  function track() { const s = cur(); st.key = keyOf(s); st.count = slides().length; }
  const stateLine = (m, d) => d.archived ? 'archived' : ({ waiting_for_you: 'ready for you', answering: 'the team is answering', closed: 'closed', in_session: 'in session', called: 'starting', closing: 'writing minutes' }[m.state] || m.state || '');
  const cantSpeak = m => !bridge() ? 'Open HQ in the app to speak in the meeting.' : m.state === 'closed' ? 'The meeting has ended.' : 'The team is still preparing; you can speak once they have presented.';

  /* ---------- Moving through ---------- */
  function go(i, keepPlay) {
    const n = slides().length;
    if (!n) return;
    st.i = Math.max(0, Math.min(i, n - 1));
    if (st.more && st.more !== 'work' && st.more !== 'approvals') st.more = 'slide';
    st.ask = false; st.menu = false;
    if (!keepPlay) stop();
    render();
    const stage = $('.pm-stage', host());
    if (stage) stage.focus({ preventScroll: true });
    if (st.playing) speakThen(advance);
  }
  const advance = () => { if (!st.playing) return; if (st.i >= slides().length - 1) { stop(); render(); return; } go(st.i + 1, true); };
  function stop() { st.playing = false; clearTimeout(st.timer); st.timer = null; if (window.HQVoices && window.HQVoices.ready()) window.HQVoices.stop(); else if (window.speechSynthesis) window.speechSynthesis.cancel(); }
  function play() { if (st.playing) { stop(); render(); return; } st.playing = true; render(); speakThen(advance); }
  function dwell(s) { const w = [s.title].concat((s.points || []).map(p => p.text)).join(' ').split(/\s+/).length; return Math.max(8, Math.min(24, 5 + w * 0.45)) * 1000; }
  function speakThen(done) {
    clearTimeout(st.timer);
    const s = cur();
    if (!s) return;
    if (voiceOn() && say(s, () => { if (st.playing) st.timer = setTimeout(done, 1200); })) return;
    st.timer = setTimeout(done, dwell(s));
  }

  /* ---------- Voices: this Mac's own, off unless you turn them on ---------- */
  const voiceOn = () => !!load(VOICE, false) && !!window.speechSynthesis;
  // The Mac's novelty and older robotic voices never speak for a member.
  const NOVELTY = /^(Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Deranged|Eddy|Flo|Fred|Good News|Grandma|Grandpa|Hysterical|Jester|Junior|Kathy|Organ|Pipe Organ|Princess|Ralph|Reed|Rocko|Sandy|Shelley|Superstar|Trinoids|Whisper|Wobble|Zarvox)\b/i;
  function voices() { return window.speechSynthesis ? window.speechSynthesis.getVoices().filter(v => /^en([-_]|$)/i.test(v.lang) && v.localService && !NOVELTY.test(v.name)) : []; }
  function voiceFor(id) {
    const vs = voices().sort((a, b) => a.name.localeCompare(b.name));
    if (!vs.length) return null;
    const best = vs.filter(v => /premium|enhanced/i.test(v.name));   // the Mac's most natural voices, when installed
    const pool = best.length >= 4 ? best : vs;
    const m = st.id && meetingOf(st.id);   // in one meeting, each member keeps a different voice while there are enough
    const ids = m ? Array.from(new Set([m.chair].concat(m.participants || []).filter(Boolean))).sort() : [];
    let k = ids.indexOf(id);
    if (k < 0) { k = 0; for (const c of String(id || 'hq')) k = (k * 31 + c.charCodeAt(0)) >>> 0; }
    return pool[k % pool.length];
  }
  function say(s, done) {
    const text = [s.by_name ? `${s.by_name}.` : 'From HQ records.', s.title].concat((s.points || []).map(p => (p.label ? p.label + ': ' : '') + p.text)).join(' ').replace(/…/g, '.');
    if (window.HQVoices && window.HQVoices.ready()) {   // Fri Dec 18, 2026: each presenter in their own saved voice, with captions; the chair reads the HQ's records
      const m = curMeeting();
      return window.HQVoices.speak(s.by || (m && m.chair) || 'cos', text, done);
    }
    const v = voiceFor(s.by);
    if (!v) return false;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = v; u.lang = v.lang; u.rate = 1;
    u.onend = done; u.onerror = done;
    window.speechSynthesis.speak(u);
    return true;
  }

  /* ---------- Full screen ---------- */
  async function full() {
    const el = host();
    const fs = document.fullscreenElement || document.webkitFullscreenElement;
    try {
      if (fs) { await (document.exitFullscreen ? document.exitFullscreen() : document.webkitExitFullscreen()); return; }
      if (el.requestFullscreen) { await el.requestFullscreen(); return; }
      if (el.webkitRequestFullscreen) { el.webkitRequestFullscreen(); return; }
    } catch (e) { /* fall through to the app */ }
    if (bridge()) { try { await bridge().postMessage({ action: 'fullscreen' }); return; } catch (e) { /* the app did not answer */ } }
    UI.toast('Full screen needs the HQ app. Press Control-Command-F to fill the screen.', 6000);
  }

  /* ---------- Live discussion: the shared conversation beside the slides ----------
     Drawn from the meeting's record only (window.HQ_WORKFORCE.meetings): each message names who said it and when. A pass is
     shown as a pass. "Is thinking" comes from the runner's own working line, never a guess. */
  const TALK = TEST ? 'autonuity-hq-pm-talk-test-v1' : 'autonuity-hq-pm-talk-v1';
  const talk = Object.assign({ open: false, seen: {} }, load(TALK, {}));
  if (!talk.seen || typeof talk.seen !== 'object') talk.seen = {};
  const saveTalk = () => store(TALK, talk);
  const STANCE = { question: 'Question', challenge: 'Challenge', disagree: 'Disagrees', proposal: 'Proposal', build: 'Builds on it', agree: 'Agrees',
    answer: 'Answer', concern: 'Concern', new_point: 'New point' };
  const POSITION = { support: 'Supports', oppose: 'Opposes', abstain: 'Abstains' };
  const fTime = F({ hour: 'numeric', minute: '2-digit' });
  const time = iso => { const x = new Date(iso); return isNaN(x) ? '' : fTime.format(x); };
  const dayLocal = s => { const [y, mo, dd] = String(s || '').split('-').map(Number); const x = new Date(y, mo - 1, dd); return isNaN(x) ? String(s || '') : fDay.format(x); };
  const titleOf = id => ((roleOf(id) || {}).title || '');
  const who = id => id === 'founder' ? 'You' : id === 'hq' ? 'HQ' : id === 'all' ? 'Everyone' : nameOf(id);
  const toLine = to => (to || []).map(x => x === 'founder' ? 'you' : x === 'all' ? 'everyone' : nameOf(x)).join(', ');
  const clipW = (t, k) => { const w = String(t || '').split(/\s+/).filter(Boolean); return w.length > k ? w.slice(0, k).join(' ') + '…' : w.join(' '); };
  const liveOf = m => (m && m.discussion) || { open: false, paused: false, mode: 'join' };
  const entriesOf = m => (m && m.entries) || [];
  const lastN = m => entriesOf(m).reduce((a, e) => Math.max(a, Number(e.n) || 0), 0);
  const quiet = e => e.by === 'founder' || (e.kind === 'discussion' && e.speak === 'pass');
  const unread = m => { if (!m || !m.id) return 0; const s = Number(talk.seen[m.id]) || 0; return entriesOf(m).filter(e => (Number(e.n) || 0) > s && !quiet(e)).length; };
  const opened = m => !!(m && m.agenda) && ['in_session', 'waiting_for_you', 'answering'].includes(m.state);
  const canTalk = m => !!bridge() && opened(m);
  const notOpen = m => !bridge() ? 'Open HQ in the app to take part.' : m.state === 'closed' || m.state === 'cancelled' ? 'The meeting has ended.'
    : m.state === 'closing' ? 'The chair is writing the minutes.' : 'The meeting opens once the chair has set the agenda.';
  const slideOfEntry = (d, n) => d.slides.findIndex(s => (s.source || {}).entry === n);
  const replyOf = e => { const r = /^Reply to \[(\d+)\]/.exec(e.about || ''); return r ? Number(r[1]) : null; };
  const curMeeting = () => { const d = deck(); return d ? meetingOf(d.meeting) : null; };
  const nextAgenda = m => {
    const ag = entriesOf(m).find(x => x.n === (m.agenda || {}).n) || {};
    const titles = (ag.items || []).map(x => x.title).filter(Boolean);
    const i = (Number.isInteger(liveOf(m).agenda_i) ? liveOf(m).agenda_i : -1) + 1;
    return titles[i] || '';
  };

  function chatItem(d, m, e, can) {
    const n = Number(e.n) || 0, k = e.kind, at = `<time>${esc(time(e.at))}</time>`;
    const slideBtn = label => { const i = slideOfEntry(d, n); return i >= 0 ? ` <button type="button" class="pt-link" data-pm-go="${i}">${esc(label)} ${i + 1}</button>` : ''; };
    const sys = text => `<li class="pt-e is-sys" data-n="${n}"><p>${text}</p>${at}</li>`;
    if (e.by === 'hq' || k === 'hq') return `<li class="pt-e is-hq" data-n="${n}"><p><b>HQ</b> ${esc(e.body)}</p>${at}</li>`;
    if (e.by === 'founder') {
      if (k === 'discuss' || k === 'topic') {
        return `<li class="pt-topic" data-n="${n}"><span>${k === 'discuss' ? 'You opened a discussion' : 'Next topic'}</span><b>${esc(e.body)}</b>${at}</li>`;
      }
      if (k === 'motion') {
        const pos = entriesOf(m).filter(x => x.kind === 'position' && x.trigger === n);
        const owed = (m.participants || []).filter(id => id !== m.chair && !pos.some(x => x.by === id));
        const live = (liveOf(m).motion || {}).n === n && opened(m);
        return `<li class="pt-motion" data-n="${n}"><header><b>Your motion</b>${at}</header><p>${esc(e.body)}</p>
          <div class="pt-tallies">${['support', 'oppose', 'abstain'].map(x => `<span class="pt-tally is-${x}"><b>${pos.filter(y => y.position === x).length}</b> ${esc(x)}</span>`).join('')}</div>
          ${owed.length ? `<small>${live ? 'Not yet given' : 'No position'}: ${esc(owed.map(nameOf).join(', '))}</small>` : ''}
          <small>It records where the team stands and decides nothing. Your decision is a card in Approvals.</small></li>`;
      }
      if (k === 'founder') {
        const what = e.says === 'simpler' ? 'You asked for it more simply' : e.says === 'challenge' ? 'You challenged' : e.says === 'question' ? 'You asked' : 'You said';
        return `<li class="pt-e is-you" data-n="${n}"><header><b>${esc(what)}</b>${(e.to || []).length ? `<small>to ${esc(toLine(e.to))}</small>` : ''}${at}</header>
          <p>${esc(e.body)}</p>${e.about ? `<small class="pt-about">${esc(e.about)}</small>` : ''}</li>`;
      }
      if (k === 'assign') {
        return `<li class="pt-e is-you" data-n="${n}"><header><b>You assigned work</b><small>to ${esc(nameOf(e.owner))}</small>${at}</header><p>${esc(e.body)}</p>
          <small class="pt-about">Task ${esc(e.task || '')}${e.due ? ` · due ${esc(dayLocal(e.due))}` : ''}</small></li>`;
      }
      if (k === 'call') return sys('You called this meeting.');
      const said = { observe: 'You chose to observe.', join: 'You joined the conversation.', pause: 'You paused the discussion.', resume: 'You resumed the discussion.',
        summarize: `You asked ${nameOf(m.chair)} to sum up.` }[k];
      return sys(esc(said || e.body || k));
    }
    const head = (label, cls) => `<header><b>${esc(nameOf(e.by))}</b><i>${esc(titleOf(e.by))}</i>${label ? `<span class="pt-tag${cls ? ` is-${esc(cls)}` : ''}">${esc(label)}</span>` : ''}${at}</header>`;
    if (k === 'agenda') return sys(`${esc(nameOf(e.by))} set the agenda: ${esc((e.items || []).length)} item${(e.items || []).length === 1 ? '' : 's'}.`);
    if (k === 'presentation' || k === 'response') return sys(`${esc(nameOf(e.by))} ${k === 'presentation' ? 'presented' : 'spoke in the second round'}.${slideBtn('Slide')}`);
    if (k === 'minutes') return sys(`${esc(nameOf(e.by))} filed the minutes.${slideBtn('Slide')}`);
    if (k === 'discussion') {
      if (e.speak === 'pass') return `<li class="pt-e is-pass" data-n="${n}"><p>${esc(nameOf(e.by))} passed${e.reason ? `: ${esc(e.reason)}` : '.'}</p>${at}</li>`;
      const ref = e.builds_on ? entriesOf(m).find(x => x.n === e.builds_on) : null;
      const toMe = (e.to || []).includes('founder');
      return `<li class="pt-e is-talk${toMe ? ' is-tome' : ''}" data-n="${n}">${head(STANCE[e.stance] || '', e.stance)}
        ${(e.to || []).length ? `<small class="pt-to">to ${esc(toLine(e.to))}</small>` : ''}
        ${ref ? `<blockquote class="pt-ref"><b>${esc(who(ref.by))}</b> ${esc(clipW(ref.say || ref.body || ref.summary || ref.reason, 14))}</blockquote>` : ''}
        <p>${esc(e.say)}</p>
        ${(e.evidence || []).length ? `<ul class="pt-ev">${e.evidence.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}
        ${e.raise ? `<div class="pt-raise"><span>Wants to discuss next: ${esc(e.raise)}</span>${can ? `<button type="button" class="pt-link" data-pt-raise="${n}">Discuss this</button>` : ''}</div>` : ''}
        ${toMe && can ? `<button type="button" class="pt-link" data-pt-reply="${n}">Reply to ${esc(nameOf(e.by))}</button>` : ''}</li>`;
    }
    if (k === 'answer') {
      return `<li class="pt-e is-answer" data-n="${n}">${head(e.answering ? `Answer to your [${e.answering}]` : 'Answer', 'answer')}<p>${esc(e.summary)}</p>
        ${e.could_not_check ? `<small class="pt-about">Could not check: ${esc(e.could_not_check)}</small>` : ''}${slideBtn('On slide')}</li>`;
    }
    if (k === 'position') {
      return `<li class="pt-e is-position" data-n="${n}">${head(`${POSITION[e.position] || e.position} the motion`, e.position)}<p>${esc(e.reason)}</p>
        ${e.condition ? `<small class="pt-about">Condition: ${esc(e.condition)}</small>` : ''}</li>`;
    }
    if (k === 'summary') {
      const L = (label, xs, f) => (xs || []).length ? `<h4>${esc(label)}</h4><ul>${xs.map(x => `<li>${f ? f(x) : esc(x)}</li>`).join('')}</ul>` : '';
      return `<li class="pt-e is-summary" data-n="${n}">${head('Summary', 'summary')}<p>${esc(e.summary)}</p>
        ${L('Agreed', e.agreed)}${L('Disagreements', e.disputes, x => `<b>${esc(x.between || '')}</b> ${esc(x.about || '')}`)}
        ${L('Open questions', e.open_questions)}${L('Proposals', e.proposals, x => `<b>${esc(who(x.by))}</b> ${esc(x.what || '')}`)}
        ${e.unheard ? `<h4>Not yet heard</h4><p>${esc(e.unheard)}</p>` : ''}${e.next ? `<h4>Suggested next step</h4><p>${esc(e.next)}</p>` : ''}</li>`;
    }
    return `<li class="pt-e" data-n="${n}">${head(k)}<p>${esc(e.summary || e.say || e.body || '')}</p></li>`;
  }

  function talkForm(m) {
    const off = canTalk(m) ? '' : ' disabled';
    const btns = (go, hint) => `<div><button class="btn btn-primary" type="submit"${off}>${esc(go)}</button><button class="btn btn-ghost" type="button" data-pt-form-cancel>Cancel</button>${hint ? `<small>${esc(hint)}</small>` : ''}</div>`;
    if (st.form === 'motion') {
      return `<form class="pt-form" data-pt-formsend="motion"><label for="pt-topic">Your motion</label>
        <textarea id="pt-topic" rows="2" maxlength="600" placeholder="State what you put to the team.">${esc(st.topic || '')}</textarea>
        ${btns('Put the motion', 'Each member gives a position with a reason. It decides nothing.')}</form>`;
    }
    if (st.form === 'next_topic') {
      const a = nextAgenda(m);
      return `<form class="pt-form" data-pt-formsend="next_topic"><label for="pt-topic">Next topic</label>
        <input id="pt-topic" type="text" maxlength="300" value="${esc(st.topic || '')}" placeholder="${esc(a ? `Leave empty for the next agenda item: ${a}` : 'Name the next topic')}">
        ${btns('Move on', liveOf(m).open ? 'The discussion moves to this topic.' : 'Open a discussion to have the team talk it through.')}</form>`;
    }
    return `<form class="pt-form" data-pt-formsend="discuss"><label for="pt-topic">Topic</label>
      <input id="pt-topic" type="text" maxlength="300" value="${esc(st.topic || '')}">
      ${btns('Open discussion', 'Members speak when they have something new, and pass when they do not.')}</form>`;
  }

  function notesHtml(d, m, can) {
    const es = entriesOf(m);
    const said = es.filter(e => e.kind === 'discussion' && e.speak !== 'pass');
    const sums = es.filter(e => e.kind === 'summary');
    const sec = (label, rows, empty) => `<section><h4>${esc(label)}</h4>${rows.length ? `<ul>${rows.join('')}</ul>` : `<p class="pm-hint">${esc(empty)}</p>`}</section>`;
    const answered = new Set();
    es.forEach(x => { if (x.builds_on) answered.add(x.builds_on); if (x.answering) answered.add(x.answering); const r = replyOf(x); if (r) answered.add(r); });
    const heard = n => es.some(y => y.trigger === n && y.kind === 'discussion' && y.speak !== 'pass');
    const qRows = said.filter(x => x.stance === 'question' && (x.to || []).includes('founder') && !answered.has(x.n))
      .map(x => `<li class="is-you"><b>${esc(who(x.by))} asks you</b> ${esc(clipW(x.say, 30))}${can ? ` <button type="button" class="pt-link" data-pt-reply="${x.n}">Reply</button>` : ''}</li>`)
      .concat(said.filter(x => x.stance === 'question' && !(x.to || []).includes('founder') && !answered.has(x.n))
        .map(x => `<li><b>${esc(who(x.by))}</b> ${esc(clipW(x.say, 30))}<small>To ${esc(toLine(x.to) || 'the room')} · not answered yet</small></li>`))
      .concat(es.filter(x => x.by === 'founder' && x.kind === 'founder' && x.says !== 'comment' && !answered.has(x.n) && !heard(x.n))
        .map(x => `<li><b>Your ${esc(x.says === 'challenge' ? 'challenge' : 'question')}</b> ${esc(clipW(x.body, 24))}<small>Not answered yet</small></li>`))
      .concat(sums.flatMap(s => (s.open_questions || []).map(q => `<li>${esc(q)}<small>Open, in ${esc(who(s.by))}'s summary</small></li>`)));
    const dRows = sums.flatMap(s => (s.disputes || []).map(x => `<li><b>${esc(x.between || '')}</b> ${esc(x.about || '')}<small>In ${esc(who(s.by))}'s summary</small></li>`))
      .concat(said.filter(x => x.stance === 'disagree' || x.stance === 'challenge')
        .map(x => `<li><b>${esc(who(x.by))}</b> ${esc(clipW(x.say, 30))}<small>${esc(STANCE[x.stance])}${(x.to || []).length ? ` · to ${esc(toLine(x.to))}` : ''}</small></li>`));
    const debN = d.slides.filter(s => s.section === 'debate').length, firstDeb = d.slides.findIndex(s => s.section === 'debate');
    if (debN) dRows.unshift(`<li><b>${debN} “Where we disagree” slide${debN === 1 ? '' : 's'}</b> <button type="button" class="pt-link" data-pm-go="${firstDeb}">See them</button><small>The members' responses to one another in the presentation</small></li>`);
    const recSlides = d.slides.filter(s => s.section === 'recs').length;
    const pRows = said.filter(x => x.stance === 'proposal').map(x => `<li><b>${esc(who(x.by))}</b> ${esc(clipW(x.say, 30))}</li>`)
      .concat(sums.flatMap(s => (s.proposals || []).map(p => `<li><b>${esc(who(p.by))}</b> ${esc(p.what || '')}<small>As ${esc(who(s.by))} summed it up</small></li>`)));
    const decN = typeof d.decisions === 'number' ? d.decisions : d.slides.filter(s => s.section === 'decide').length;
    const firstDec = d.slides.findIndex(s => s.section === 'decide');
    const aRows = (decN ? [`<li><b>${decN} decision${decN === 1 ? '' : 's'} for you</b>${firstDec >= 0 ? ` <button type="button" class="pt-link" data-pm-go="${firstDec}">See them</button>` : ''}<small>Raised in this meeting. Each becomes a card in Approvals when the meeting ends; only your press there decides.</small></li>`] : [])
      .concat(es.filter(e => e.by === 'founder' && e.kind === 'motion').map(e => {
        const pos = es.filter(x => x.kind === 'position' && x.trigger === e.n), c = k => pos.filter(x => x.position === k).length;
        return `<li><b>Your motion</b> ${esc(clipW(e.body, 24))}<small>${c('support')} support · ${c('oppose')} oppose · ${c('abstain')} abstain. It decides nothing.</small></li>`;
      }));
    const tl = (d.slides.find(s => s.section === 'next' && s.chart && s.chart.type === 'timeline') || {}).chart;
    const rRows = es.filter(e => e.by === 'founder' && e.kind === 'assign')
      .map(e => `<li><b>${esc(nameOf(e.owner))}</b> ${esc(e.body)}<small>Task ${esc(e.task || '')}${e.due ? ` · due ${esc(dayLocal(e.due))}` : ''} · you assigned it</small></li>`)
      .concat(((tl || {}).all || (tl || {}).items || []).map(x => `<li><b>${esc(x.owner_name || x.owner || '')}</b> ${esc(clipW(x.full || x.what || '', 24))}<small>${esc(x.due_label || 'No date')} · proposed; a Team task when the meeting ends</small></li>`));
    const topics = es.filter(e => e.by === 'founder' && (e.kind === 'discuss' || e.kind === 'topic' || (e.kind === 'founder' && e.topic === e.n)));
    const tRows = topics.map(t => {
      const msgs = es.filter(x => x.kind === 'discussion' && x.topic === t.n), sp = msgs.filter(x => x.speak !== 'pass');
      const names = Array.from(new Set(sp.map(x => nameOf(x.by))));
      return `<li><b>${esc(t.kind === 'founder' ? clipW(t.body, 14) : t.body)}</b><small>${sp.length} message${sp.length === 1 ? '' : 's'}${names.length ? ` from ${esc(names.join(', '))}` : ''}${msgs.length - sp.length ? ` · ${msgs.length - sp.length} passed` : ''}</small></li>`;
    });
    const raised = said.filter(x => x.raise).map(x => `<li><b>${esc(who(x.by))}</b> ${esc(x.raise)}${can ? ` <button type="button" class="pt-link" data-pt-raise="${x.n}">Discuss this</button>` : ''}</li>`);
    return `<p class="pm-hint">Kept from the meeting's own record as it happens. The chair's minutes at the end are the full account.</p>
      ${sec('Questions waiting', qRows, 'No question is waiting.')}
      ${sec('Disagreements', dRows, 'No disagreement recorded yet.')}
      ${sec('Recommendations and proposals', pRows, recSlides ? `None proposed in the discussion yet. The presentation has ${recSlides} recommendation slide${recSlides === 1 ? '' : 's'}.` : 'None proposed in the discussion yet.')}
      ${sec('For your approval', aRows, 'Nothing raised for your approval yet.')}
      ${sec('Responsibilities', rRows, 'No work assigned yet.')}
      ${sec('Discussions', tRows, 'No discussion opened yet.')}
      ${raised.length ? sec('Raised for discussion', raised, '') : ''}`;
  }

  function talkHtml(d, m) {
    const L = liveOf(m), can = canTalk(m), off = notOpen(m);
    const dis = can ? '' : ` disabled title="${esc(off)}"`;
    const topic = (L.topic || {}).title || '';
    const where = L.open ? `${L.paused ? 'Paused' : 'Open'}${topic ? ` · ${topic}` : ''}` : topic ? `Closed · last topic: ${topic}` : 'No discussion open';
    const w = m.working && ['called', 'in_session', 'waiting_for_you', 'answering', 'closing'].includes(m.state) ? m.working : null;
    const observing = L.mode === 'observe';
    const members = Array.from(new Set([m.chair].concat(m.participants || []).filter(Boolean)));
    if (st.to !== 'all' && !members.includes(st.to)) st.to = 'all';
    const log = entriesOf(m).map(e => chatItem(d, m, e, can)).join('');
    return `<aside class="pt" aria-label="Discussion">
      <header class="pt-head"><div class="pt-title"><h2>Discussion</h2>
        <div class="pt-tabs" role="group" aria-label="Show"><button type="button" data-pt-view="chat" aria-pressed="${!st.notes}">Chat</button><button type="button" data-pt-view="notes" aria-pressed="${!!st.notes}">Notes</button></div></div>
        <p class="pt-state"><span class="pt-dot${L.open ? (L.paused ? ' is-paused' : ' is-open') : ''}" aria-hidden="true"></span><span>${esc(where)}</span></p>
        <p class="pt-state">${observing ? 'You are observing' : 'You are in the conversation'} · ${esc(nameOf(m.chair))} chairs</p></header>
      <div class="pt-ctl" role="toolbar" aria-label="Your meeting controls">
        <div class="pt-seg" role="group" aria-label="How you take part"><button type="button" class="pm-btn${observing ? '' : ' is-on'}" data-pt-ctl="join" aria-pressed="${!observing}"${dis}>Join</button><button type="button" class="pm-btn${observing ? ' is-on' : ''}" data-pt-ctl="observe" aria-pressed="${observing}"${dis}>Observe only</button></div>
        <button type="button" class="pm-btn${st.form === 'discuss' ? ' is-on' : ''}" data-pt-form="discuss"${dis}>Open discussion</button>
        <button type="button" class="pm-btn" data-pt-everyone${dis}>Ask everyone</button>
        ${L.open ? `<button type="button" class="pm-btn${L.paused ? ' is-on' : ''}" data-pt-ctl="${L.paused ? 'resume' : 'pause'}"${dis}>${L.paused ? 'Resume' : 'Pause'}</button>` : `<button type="button" class="pm-btn" disabled title="No discussion is open.">Pause</button>`}
        <button type="button" class="pm-btn" data-pt-ctl="summarize"${dis}>Summarize</button>
        <button type="button" class="pm-btn${st.form === 'motion' ? ' is-on' : ''}" data-pt-form="motion"${dis}>Motion</button>
        <button type="button" class="pm-btn${st.form === 'next_topic' ? ' is-on' : ''}" data-pt-form="next_topic"${dis}>Next topic</button>
        <button type="button" class="pm-btn" data-pt-ctl="end"${dis}>End meeting</button></div>
      ${st.form ? talkForm(m) : ''}
      ${st.notes ? `<div class="pt-notes">${notesHtml(d, m, can)}</div>` : `<ol class="pt-log" aria-live="polite" aria-label="The conversation">${log || '<li class="pt-e is-sys"><p>Nothing said yet.</p></li>'}</ol>`}
      ${w ? `<p class="pt-live" role="status"><span class="pt-pulse" aria-hidden="true"></span>${esc(w.whos ? w.name : nameOf(w.who))} ${w.whos ? 'are' : 'is'} ${esc(w.doing || 'speaking')}…</p>` : ''}
      ${observing ? `<div class="pt-say is-observing"><p>You are observing. The team talks among themselves and asks you only what only you can answer.</p><button type="button" class="pm-btn" data-pt-ctl="join"${dis}>Join the conversation</button></div>`
        : `<form class="pt-say" data-pt-say>
        <div class="pt-say-row"><label for="pt-to">To</label><select id="pt-to" data-pt-to${can ? '' : ' disabled'}><option value="all"${st.to === 'all' ? ' selected' : ''}>Everyone</option>${members.map(id => `<option value="${esc(id)}"${st.to === id ? ' selected' : ''}>${esc(nameOf(id))}${id === m.chair ? ' (chair)' : ''}</option>`).join('')}</select>
          <label class="vh" for="pt-says">What you are doing</label><select id="pt-says" data-pt-says${can ? '' : ' disabled'}>${[['comment', 'Comment'], ['question', 'Question'], ['challenge', 'Challenge']].map(([v, l]) => `<option value="${v}"${st.says === v ? ' selected' : ''}>${l}</option>`).join('')}</select></div>
        ${st.reply ? `<p class="pt-replying">Replying to ${esc(nameOf(st.reply.by))}: “${esc(st.reply.quote)}” <button type="button" class="pt-link" data-pt-noreply>Cancel</button></p>` : ''}
        <textarea id="pt-words" rows="2" maxlength="6000" placeholder="${esc(can ? 'Say something to the room…' : off)}"${can ? '' : ' disabled'}>${esc(st.words || '')}</textarea>
        <div class="pt-say-send"><small>${esc(can ? (st.to === 'all' ? 'Everyone may answer. Members pass when they have nothing new.' : `${nameOf(st.to)} answers.`) : off)}</small><button class="btn btn-primary" type="submit"${can ? '' : ' disabled'}>Send</button></div></form>`}
    </aside>`;
  }

  /* Your controls: each press goes through the HQ app, which files it with workforce.py and starts the members' runs. */
  async function control(action, body) {
    const m = curMeeting(), send = window.HQBoardroom && window.HQBoardroom.send;
    if (!m || !send) return;
    if (action === 'end' && !window.confirm('End this meeting? The chair then writes the minutes, and the outcomes go to Tasks, Approvals and your Inbox.')) return;
    const msg = { action, meeting: m.id };
    if (body != null) msg.body = String(body);
    const ok = { discuss: 'Discussion open. Members speak when they have something to add.', next_topic: 'On to the next topic.',
      motion: 'Motion put. Each member gives a position; it decides nothing.', summarize: `${nameOf(m.chair)} is summing up the discussion.`,
      pause: 'Paused. Nobody new starts speaking until you resume.', resume: 'Resumed.', observe: 'You are observing. The team talks among themselves.',
      join: 'You joined the conversation.', end: 'Ended. The chair is writing the minutes.' }[action] || 'Done.';
    const r = await send(msg, ok);
    if (r && r.ok) { st.form = null; st.topic = null; render(); }
  }
  async function sayToRoom() {
    const m = curMeeting(), send = window.HQBoardroom && window.HQBoardroom.send, body = String(st.words || '').trim();
    if (!m || !send || !body) return;
    const to = st.to || 'all';
    const msg = { action: 'say', meeting: m.id, body, says: st.says || 'comment', to: [to] };
    if (st.reply) msg.about = `Reply to [${st.reply.n}] ${nameOf(st.reply.by)}: “${st.reply.quote}”`.slice(0, 300);
    const r = await send(msg, to === 'all' ? 'Sent to everyone. Members answer when they have something new.' : `Sent. ${nameOf(to)} is answering.`);
    if (r && r.ok) { st.words = ''; st.reply = null; render(); }
  }

  /* New words in the Discussion, spoken in each member's voice when Voices is on and the slides are not playing. */
  const spoken = {};
  function speakNew(m) {
    if (!m || !m.id) return;
    const last = lastN(m);
    if (spoken[m.id] == null) { spoken[m.id] = last; return; }
    const fresh = entriesOf(m).filter(e => (Number(e.n) || 0) > spoken[m.id]);
    spoken[m.id] = last;
    if (!voiceOn() || !talk.open || st.playing) return;
    fresh.forEach(e => {
      const text = e.kind === 'discussion' && e.speak !== 'pass' ? e.say : e.kind === 'answer' ? e.summary
        : e.kind === 'position' ? `${POSITION[e.position] || ''} the motion. ${e.reason || ''}` : e.kind === 'summary' ? e.summary : null;
      if (text && window.HQVoices && window.HQVoices.ready()) { window.HQVoices.speak(e.by, `${nameOf(e.by)}. ${text}`); return; }   // one at a time, in their own voice
      const v = text && voiceFor(e.by);
      if (!v) return;
      const u = new SpeechSynthesisUtterance(`${nameOf(e.by)}. ${text}`);
      u.voice = v; u.lang = v.lang;
      window.speechSynthesis.speak(u);
    });
  }

  /* ---------- Speaking in the meeting (through the HQ app) ---------- */
  async function ask(kind, body) {
    const s = cur(), d = deck(), m = d && meetingOf(d.meeting);
    if (!s || !m || st.asking) return;   // Fri Dec 18, 2026: one press at a time (a double press ran a member twice)
    st.asking = true;
    try { await askNow(kind, body, s, m); } finally { st.asking = false; }
  }
  async function askNow(kind, body, s, m) {
    const to = s.by || m.chair || 'cos';
    const send = window.HQBoardroom && window.HQBoardroom.send;
    if (!send) return;
    const msg = { action: 'say', meeting: m.id, body, says: kind, to: [to], about: s.title.slice(0, 300) };
    const r = await send(msg, kind === 'simpler' ? `Asked. ${nameOf(to)} is putting it more simply. It comes in as a new slide.` : `Sent. ${nameOf(to)} is answering. It comes in as a new slide.`);
    if (r && r.ok) { st.ask = false; st.q = ''; render(); }
  }
  async function exportAs(fmt) {
    st.menu = false; render();
    const d = deck();
    if (!d) return;
    if (!bridge()) { UI.toast('Open HQ in the app to download the presentation.', 6000); return; }
    let r;
    try { r = await bridge().postMessage({ action: 'export', meeting: d.meeting, format: fmt }); } catch (e) { r = { ok: false, error: 'The app did not answer.' }; }
    if (r && r.ok) UI.toast(`Saved: ${String(r.name || r.path || '')}`, 6000);
    else if (r && r.cancelled) UI.toast('Not saved.', 3000);
    else UI.toast(`Not saved: ${String((r && r.error) || 'the app could not save it.')}`, 9000);
  }

  /* ---------- Opening and closing ---------- */
  function open(id, at, opts) {
    const d = deckOf(id);
    if (!d || !d.slides.length) { UI.toast(d && d.error ? d.error : 'This meeting has no presentation yet: no member has presented.', 6000); return; }
    st.from = document.activeElement;
    if (st.id !== id) { st.form = null; st.topic = null; st.words = ''; st.q = ''; st.reply = null; st.to = 'all'; st.says = 'comment'; st.notes = false; }
    st.id = id; st.min = false; st.more = null; st.ask = false; st.menu = false;
    if (opts && opts.talk) { talk.open = true; saveTalk(); }
    const m0 = meetingOf(id); if (m0) spoken[id] = lastN(m0);
    st.i = at != null ? at : (placeOf(id) || 0);
    stop();
    render();
    host().focus({ preventScroll: true });
    document.documentElement.classList.add('pm-open');
  }
  function close() {
    stop(); savePlace();
    st.id = null; st.min = false; st.more = null;
    host().hidden = true; pill().hidden = true;
    document.documentElement.classList.remove('pm-open');
    const fs = document.fullscreenElement || document.webkitFullscreenElement;
    if (fs && document.exitFullscreen) document.exitFullscreen().catch(() => {});
    if (window.HQBoardroom && window.HQBoardroom.render) window.HQBoardroom.render();
    if (st.from && st.from.focus) st.from.focus();
  }
  function minimise(hash) {
    stop(); st.min = true; render();
    document.documentElement.classList.remove('pm-open');
    if (hash) location.hash = hash;
  }

  /* ---------- Your clicks and keys ---------- */
  document.addEventListener('click', e => {
    const t = e.target.closest && e.target.closest('[data-pm-go],[data-pm-prev],[data-pm-next],[data-pm-play],[data-pm-full],[data-pm-close],[data-pm-more],[data-pm-more-close],[data-pm-ask],[data-pm-ask-cancel],[data-pm-simpler],[data-pm-approvals],[data-pm-menu],[data-pm-export],[data-pm-voice],[data-pm-pill],[data-pm-open],[data-pm-talk],[data-pt-view],[data-pt-ctl],[data-pt-form],[data-pt-form-cancel],[data-pt-everyone],[data-pt-raise],[data-pt-reply],[data-pt-noreply]');
    if (!t) { if (st.menu && !e.target.closest('.pm-menu-wrap')) { st.menu = false; render(); } return; }
    if (t.hasAttribute('data-pm-open')) { e.preventDefault(); open(t.getAttribute('data-pm-open'), t.hasAttribute('data-pm-at') ? Number(t.getAttribute('data-pm-at')) : null, { talk: t.hasAttribute('data-pm-talk-open') }); return; }
    if (t.hasAttribute('data-pm-pill')) { st.min = false; render(); host().focus({ preventScroll: true }); document.documentElement.classList.add('pm-open'); return; }
    if (!st.id) return;
    if (t.hasAttribute('data-pm-go')) { go(Number(t.getAttribute('data-pm-go'))); return; }
    if (t.hasAttribute('data-pm-talk')) {
      talk.open = t.closest('.pm-more') ? true : !talk.open; saveTalk(); render();   // the button under a slide's detail only opens it
      if (talk.open) { const w = $('#pt-words'); if (w && !w.disabled) w.focus({ preventScroll: true }); }
      return;
    }
    if (t.hasAttribute('data-pt-view')) { st.notes = t.getAttribute('data-pt-view') === 'notes'; render(); return; }
    if (t.hasAttribute('data-pt-form-cancel')) { st.form = null; st.topic = null; render(); return; }
    if (t.hasAttribute('data-pt-form')) {
      const k = t.getAttribute('data-pt-form');
      st.form = st.form === k ? null : k;
      st.topic = k === 'discuss' ? String((cur() || {}).title || '').slice(0, 300) : '';
      render();
      const f = $('#pt-topic'); if (f) { f.focus(); if (k === 'discuss' && f.select) f.select(); }
      return;
    }
    if (t.hasAttribute('data-pt-everyone')) { st.to = 'all'; st.says = 'question'; st.notes = false; st.reply = null; render(); const w = $('#pt-words'); if (w && !w.disabled) w.focus(); return; }
    if (t.hasAttribute('data-pt-reply')) {
      const m = curMeeting(), x = m && entriesOf(m).find(y => y.n === Number(t.getAttribute('data-pt-reply')));
      if (x) { st.to = x.by; st.says = 'comment'; st.reply = { n: x.n, by: x.by, quote: clipW(x.say || x.summary, 12) }; st.notes = false; render(); const w = $('#pt-words'); if (w && !w.disabled) w.focus(); }
      return;
    }
    if (t.hasAttribute('data-pt-noreply')) { st.reply = null; render(); return; }
    if (t.hasAttribute('data-pt-raise')) {
      const m = curMeeting(), x = m && entriesOf(m).find(y => y.n === Number(t.getAttribute('data-pt-raise')));
      if (x && x.raise) control(liveOf(m).open ? 'next_topic' : 'discuss', String(x.raise).slice(0, 300));
      return;
    }
    if (t.hasAttribute('data-pt-ctl')) { control(t.getAttribute('data-pt-ctl')); return; }
    if (t.hasAttribute('data-pm-prev')) { go(st.i - 1); return; }
    if (t.hasAttribute('data-pm-next')) { go(st.i + 1); return; }
    if (t.hasAttribute('data-pm-play')) { play(); return; }
    if (t.hasAttribute('data-pm-full')) { full(); return; }
    if (t.hasAttribute('data-pm-close')) { close(); return; }
    if (t.hasAttribute('data-pm-more-close')) { st.more = null; render(); return; }
    if (t.hasAttribute('data-pm-more')) { const k = t.getAttribute('data-pm-more'); st.more = st.more === k ? null : k; st.ask = false; render(); return; }
    if (t.hasAttribute('data-pm-ask')) { st.ask = !st.ask; st.more = null; render(); const q = $('#pm-q'); if (q) q.focus(); return; }
    if (t.hasAttribute('data-pm-ask-cancel')) { st.ask = false; render(); return; }
    if (t.hasAttribute('data-pm-simpler')) { ask('simpler', 'Please explain this more simply.'); return; }
    if (t.hasAttribute('data-pm-approvals')) { minimise('#approvals'); return; }
    if (t.hasAttribute('data-pm-menu')) { st.menu = !st.menu; render(); return; }
    if (t.hasAttribute('data-pm-export')) { exportAs(t.getAttribute('data-pm-export')); return; }
    if (t.hasAttribute('data-pm-voice')) {
      const on = !voiceOn();
      if (on && !voices().length) { UI.toast('No English voice is installed on this Mac. You can add one in System Settings: search for “system voice”.', 8000); return; }
      store(VOICE, on); if (!on) { if (window.HQVoices && window.HQVoices.ready()) window.HQVoices.stop(); else if (window.speechSynthesis) window.speechSynthesis.cancel(); }
      render(); UI.toast(on ? 'Voices on: Play reads each slide aloud, and new words in the Discussion are spoken, in this Mac’s own voices.' : 'Voices off.', 5000);
    }
  });
  // Fri Dec 18, 2026: the caption's Text only and Stop keep your place: the slide stays where it is
  document.addEventListener('hq-voices:text', () => {
    store(VOICE, false); const was = st.playing; stop(); render();
    UI.toast(was ? 'Text only. You are still on this slide: press Play to go on.' : 'Text only. Voices are off.', 5000);
  });
  document.addEventListener('hq-voices:stopped', () => { if (st.playing) { stop(); render(); } });
  document.addEventListener('submit', e => {
    if (e.target.matches('[data-pt-say]')) { e.preventDefault(); sayToRoom(); return; }
    if (e.target.matches('[data-pt-formsend]')) {
      e.preventDefault();
      const k = e.target.getAttribute('data-pt-formsend'), v = String(st.topic || '').trim();
      if (k !== 'next_topic' && !v) return;
      control(k, v);
      return;
    }
    if (!e.target.matches('[data-pm-askform]')) return;
    e.preventDefault();
    const q = $('#pm-q');
    if (q && q.value.trim()) ask('question', q.value.trim());
  });
  document.addEventListener('input', e => {
    const id = e.target && e.target.id;
    if (id === 'pt-words') st.words = e.target.value;
    else if (id === 'pt-topic') st.topic = e.target.value;
    else if (id === 'pm-q') st.q = e.target.value;
  });
  document.addEventListener('change', e => {
    const id = e.target && e.target.id;
    if (id === 'pt-to') { st.to = e.target.value; if (st.reply && st.reply.by !== st.to) st.reply = null; render(); }
    else if (id === 'pt-says') st.says = e.target.value;
  });
  document.addEventListener('keydown', e => {
    if (!st.id || st.min || host().hidden) return;
    const typing = /^(TEXTAREA|INPUT|SELECT)$/.test((document.activeElement || {}).tagName || '');
    const inTalk = typing && document.activeElement.closest && document.activeElement.closest('.pt');
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && inTalk) {   // Command-Return sends
      const f = document.activeElement.closest('form');
      if (f) { e.preventDefault(); if (f.requestSubmit) f.requestSubmit(); else f.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true })); }
      return;
    }
    if (e.key === 'Escape') {
      e.preventDefault();
      if (st.menu) { st.menu = false; render(); return; }
      if (st.form) { st.form = null; st.topic = null; render(); return; }
      if (inTalk) { document.activeElement.blur(); return; }
      if (st.ask) { st.ask = false; render(); return; }
      if (st.more) { st.more = null; render(); return; }
      if (document.fullscreenElement || document.webkitFullscreenElement) return;
      close(); return;
    }
    if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
    const k = e.key;
    if ((k === ' ' || k === 'Enter') && (document.activeElement || {}).tagName === 'BUTTON') return;   // the button's own press
    if (k === 'ArrowRight' || k === 'PageDown' || k === ' ') { e.preventDefault(); go(st.i + 1); }
    else if (k === 'ArrowLeft' || k === 'PageUp') { e.preventDefault(); go(st.i - 1); }
    else if (k === 'Home') { e.preventDefault(); go(0); }
    else if (k === 'End') { e.preventDefault(); go(slides().length - 1); }
    else if (k === 'k' || k === 'K') { e.preventDefault(); play(); }
    else if (k === 'f' || k === 'F') { e.preventDefault(); full(); }
    else if (k === 't' || k === 'T') { e.preventDefault(); talk.open = !talk.open; saveTalk(); render(); }
    else if (k === 'm' || k === 'M' || k === 'e' || k === 'E') { e.preventDefault(); st.more = st.more ? null : 'slide'; render(); }
  });

  /* ---------- New words arrive while you watch: your place stays ---------- */
  document.addEventListener('hq:workforce', () => {
    if (!st.id) return;
    const d = deck();
    if (!d) { close(); return; }
    const had = st.key, before = st.count || 0;
    const k = d.slides.findIndex(s => keyOf(s) === had);
    if (k >= 0) st.i = k;
    render();   // what you are typing stays (snap and unsnap)
    speakNew(meetingOf(d.meeting));
    const qa = d.slides.filter(s => s.section === 'qa');
    if (before && d.slides.length > before && qa.length) {
      const last = qa[qa.length - 1];
      UI.toast(`${last.by_name || 'The team'} answered. It is slide ${last.n}: press End to go there.`, 9000);
    }
    st.count = d.slides.length;
  });

  /* ---------- Presentation Library: Boardroom › Presentation Library ---------- */
  const lib = { q: '', dept: '', month: '' };
  const deptName = code => (((window.HQ_DATA || {}).departments || []).find(x => x.code === code) || {}).name || code;
  function libraryHtml() {
    const all = decks().filter(d => (d.slides || []).length).map(d => Object.assign({ m: meetingOf(d.meeting) || {} }, d));
    if (!all.length) return '<p class="empty">No presentation yet. Each meeting with you gets one as soon as the team has presented.</p>';
    const at = d => (d.m.schedule || {}).at || d.m.created || d.built_at;
    const months = Array.from(new Set(all.map(d => { const x = new Date(at(d)); return isNaN(x) ? '' : `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}`; }).filter(Boolean))).sort().reverse();
    const depts = Array.from(new Set(all.flatMap(d => d.departments || []))).sort();
    const q = lib.q.trim().toLowerCase();
    const shown = all.filter(d => (!q || `${d.subject} ${d.meeting}`.toLowerCase().includes(q)) && (!lib.dept || (d.departments || []).includes(lib.dept))
      && (!lib.month || (() => { const x = new Date(at(d)); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}` === lib.month; })()))
      .sort((a, b) => Date.parse(at(b)) - Date.parse(at(a)));
    const groups = {};
    shown.forEach(d => { const x = new Date(at(d)); const g = isNaN(x) ? 'Undated' : fMonth.format(x); (groups[g] = groups[g] || []).push(d); });
    const row = d => {
      const p = placeOf(d.meeting);
      return `<li class="pm-lib-row"><div><b>${esc(d.subject || d.meeting)}</b>
        <small>${esc(dayOf(at(d)))} · ${esc(d.meeting)} · ${esc(d.slides.length)} slides · ${esc(d.archived ? 'archived when the meeting closed' : d.m.state === 'closed' ? 'closed' : 'live: it grows as the meeting goes on')}</small>
        <span class="pm-lib-depts">${(d.departments || []).map(c => `<span class="br-chip">${esc(deptName(c))}</span>`).join('')}<span class="pm-lib-who">${esc((d.members || []).map(x => x.name).filter(Boolean).join(', '))}</span></span></div>
        <div class="br-acts"><button class="btn btn-primary" type="button" data-pm-open="${esc(d.meeting)}">${I.play}<span>${p ? `Resume · slide ${p + 1}` : 'Present'}</span></button></div></li>`;
    };
    return `<div class="pm-lib">
      <div class="pm-lib-filters" role="search"><label class="vh" for="pm-lib-q">Search presentations</label><input id="pm-lib-q" type="search" placeholder="Search by subject" value="${esc(lib.q)}" data-pm-libq>
        <label class="vh" for="pm-lib-m">Month</label><select id="pm-lib-m" data-pm-libm><option value="">Every month</option>${months.map(x => `<option value="${x}"${lib.month === x ? ' selected' : ''}>${esc(fMonth.format(new Date(Number(x.slice(0, 4)), Number(x.slice(5)) - 1, 1)))}</option>`).join('')}</select>
        <label class="vh" for="pm-lib-d">Department</label><select id="pm-lib-d" data-pm-libd><option value="">Every department</option>${depts.map(c => `<option value="${esc(c)}"${lib.dept === c ? ' selected' : ''}>${esc(deptName(c))}</option>`).join('')}</select></div>
      ${Object.keys(groups).length ? Object.entries(groups).map(([g, ds]) => `<section class="pm-lib-group"><h3 class="br-l">${esc(g)}</h3><ul class="pm-lib-list">${ds.map(row).join('')}</ul></section>`).join('') : '<p class="empty">No presentation matches.</p>'}
      <p class="br-hint">Each meeting's presentation is archived, read-only, when its minutes are filed: HQ › 13_Human_Approval_Centre › Boardroom › Presentations.</p></div>`;
  }
  const libRefresh = () => { const box = $('.pm-lib'); if (box && window.HQBoardroom && window.HQBoardroom.render) window.HQBoardroom.render(); };
  document.addEventListener('input', e => { if (e.target.matches && e.target.matches('[data-pm-libq]')) { lib.q = e.target.value; clearTimeout(lib.t); lib.t = setTimeout(() => { libRefresh(); const q = $('[data-pm-libq]'); if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); } }, 250); } });
  document.addEventListener('change', e => {
    if (!e.target.matches) return;
    if (e.target.matches('[data-pm-libm]')) { lib.month = e.target.value; libRefresh(); }
    if (e.target.matches('[data-pm-libd]')) { lib.dept = e.target.value; libRefresh(); }
  });

  /* ---------- For the HQ app's PDF export: one slide at a time, drawn the same way ---------- */
  const anyDeck = id => (W().presentations || []).find(d => d.meeting === id) || null;   // the app asks for the deck it is saving
  function pdfBegin(id) {
    const d = anyDeck(id);
    if (!d || !d.slides.length) return { count: 0 };
    let box = $('[data-pm-pdf]');
    if (!box) { box = document.createElement('div'); box.className = 'pm-pdf'; box.setAttribute('data-pm-pdf', ''); document.body.appendChild(box); }
    box.dataset.id = id;
    document.documentElement.classList.add('pm-pdfing');
    return { count: d.slides.length };
  }
  function pdfShow(i) {
    const box = $('[data-pm-pdf]'), d = box && anyDeck(box.dataset.id);
    if (!d) return null;
    box.innerHTML = slideHtml(d, d.slides[i], i, d.slides.length, true);
    const r = box.firstElementChild.getBoundingClientRect();
    return { x: r.left, y: r.top, w: r.width, h: r.height };
  }
  function pdfEnd() { const box = $('[data-pm-pdf]'); if (box) box.remove(); document.documentElement.classList.remove('pm-pdfing'); return true; }

  window.HQPresentation = { open, close, has: id => !!(deckOf(id) && deckOf(id).slides.length), placeOf, libraryHtml, pdfBegin, pdfShow, pdfEnd,
    slideCount: id => ((deckOf(id) || {}).slides || []).length,
    decisions: id => { const d = deckOf(id); return d && d.slides.length ? (typeof d.decisions === 'number' ? d.decisions
      : d.slides.filter(s => s.section === 'decide').length) : null; } };
  if (window.HQBoardroom && window.HQBoardroom.render) window.HQBoardroom.render();   // the Boardroom drew before this file loaded
})();
