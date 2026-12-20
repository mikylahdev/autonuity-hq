/* =============================================================================
   AUTONUITY™ HQ · your team · v2 · Mon Dec 14, 2026 (v1 of Sun Dec 13 said “workforce”; conversations moved to hq-inbox.js)
   Renders the team from Interface/hq-workforce.js (written by 02_Workforce/tools/workforce.py):
   the org chart and profiles, the approval queue's items, the team Inbox, deadlines, the weekly
   CEO meeting, the pipeline, tasks and the four separate measures.
   Every button only copies words for you to send to your Chief of Staff. Nothing is decided, sent
   or changed from this page. With ?test=fictional the page shows the isolated test, clearly marked.
   Since Thu Dec 17, 2026 (your words: "press a button confirm or not confirm or change within HQ"): in the HQ app an item
   waiting for you has Confirm, Not confirm and Change (hq-decide.js). The app records your press with the HQ's own tool,
   bound to the item's exact version and code; approving still sends nothing: you send it yourself.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  const esc = UI.esc;
  /* Messages may carry light markdown (bold, code, lists, rules): escaped first, then shaped. Added Sun Dec 13. */
  const plain = s => String(s || '').replace(/\*\*|`/g, '').replace(/^#{1,6}\s*/gm, '').replace(/^\s*-{3,}\s*$/gm, '').replace(/\s+/g, ' ').trim();
  const inl = t => esc(t).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/`([^`]+)`/g, '<code>$1</code>');
  const md = s => String(s || '').trim().split(/\n{2,}/).map(b => {
    const ls = b.split('\n');
    if (/^\s*-{3,}\s*$/.test(b)) return '<hr>';
    if (ls.every(l => /^\s*[-•]\s+/.test(l))) return '<ul>' + ls.map(l => '<li>' + inl(l.replace(/^\s*[-•]\s+/, '')) + '</li>').join('') + '</ul>';
    if (ls.every(l => /^\s*\d+\.\s+/.test(l))) return '<ol>' + ls.map(l => '<li>' + inl(l.replace(/^\s*\d+\.\s+/, '')) + '</li>').join('') + '</ol>';
    return '<p>' + ls.map(inl).join('<br>') + '</p>';
  }).join('');
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const TEST = /[?&]test=fictional(&|$)/.test(location.search);
  const SRC = TEST ? '02_Workforce/Test_Sandbox/hq-workforce-test.js' : 'Interface/hq-workforce.js';
  let W = window.HQ_WORKFORCE || null;
  let selected = 'cro';

  const F = o => new Intl.DateTimeFormat('en-CA', o);
  const fDay = F({ weekday: 'short', month: 'short', day: 'numeric' });
  const fTime = F({ hour: 'numeric', minute: '2-digit' });
  const fNum = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 0 });
  const day = s => { const [y, m, d] = String(s).slice(0, 10).split('-').map(Number); return new Date(y, m - 1, d || 1); };
  const monthOnly = s => /^\d{4}-\d{2}$/.test(String(s));
  const lastDay = s => { const [y, m] = String(s).split('-').map(Number); return new Date(y, m, 0); };
  const when = iso => { if (!iso) return ''; const d = new Date(iso); return `${fDay.format(d)}, ${fTime.format(d)}`; };
  const today0 = () => { const n = new Date(); return new Date(n.getFullYear(), n.getMonth(), n.getDate()); };
  const sig = (k, label) => `<span class="sig sig-${k}" ${label ? `role="img" aria-label="${esc(label)}"` : 'aria-hidden="true"'}></span>`;
  const ICON = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="5.5" y="5.5" width="8" height="8" rx="2"/><path d="M10.5 3.5V3A1.5 1.5 0 0 0 9 1.5H4A1.5 1.5 0 0 0 2.5 3v5A1.5 1.5 0 0 0 4 9.5h.5"/></svg>';

  const roles = () => (W && W.roles) || [];
  const role = id => roles().find(r => r.id === id);
  const label = r => r ? (r.name ? `${r.name}` : r.title) : '';
  const full = r => r ? (r.name ? `${r.name} · ${r.title}` : r.title) : '';
  // Names always come from the registry, so a rename shows everywhere at once (Mon Dec 14)
  const mgr = id => { const r = role(id); return id === 'founder' ? 'You, directly' : !r ? id : r.name ? `${r.name}, ${id === 'cos' ? 'your Chief of Staff' : r.title}` : r.title; };
  const named = id => label(role(id)) || id;
  const NAME_OK = /^[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’-]{1,23}$/;   // the same rule workforce.py applies to a new name
  const money = (o) => { const ks = Object.keys(o || {}).filter(c => Number(o[c])); return ks.length ? ks.map(c => `${c === 'CAD' ? 'C$' : c === 'USD' ? 'US$' : c + ' '}${fNum.format(o[c])}`).join(' + ') : ''; };
  const shortSrc = t => String(t).split(' ').map(w => { if (/^https?:\/\//.test(w)) { try { return new URL(w).hostname.replace(/^www\./, ''); } catch (e) { return w; } } return w.replace(/^(?:[\w.-]+\/)+/, ''); }).join(' ');

  /* ---------- Status, honestly ---------- */
  function status(r) {
    if (!r) return { k: 'later', short: '', long: '' };
    if (r.paused) return { k: 'later', short: 'Paused by you', long: 'Paused by you. It cannot run until you resume it.' };
    if (r.status === 'off') return { k: 'later', short: 'Off · private', long: 'Off, and kept outside the company on purpose.' };
    if (r.status === 'later') return { k: 'later', short: 'Later', long: r.summary || 'Later' };
    if (r.id === 'cos') return { k: 'ready', short: 'Working in your sessions', long: 'Working: this is Claude in your sessions.' };
    const run = r.last_run;
    const ran = run ? `verified ${fDay.format(new Date(run.at))}${run.kind === 'test' ? ' (fictional test)' : run.kind === 'smoke' ? ' (start-up check)' : ''}` : '';
    if (r.status === 'manual') return { k: run ? 'ready' : 'setup', short: run ? 'Manual · ' + ran : 'Manual workflow', long: `Manual workflow until a mailbox is connected${run ? '; ' + ran : ''}.` };
    if (run) return { k: 'ready', short: 'In service · ' + ran, long: `In service: ${ran}.` };
    return { k: 'setup', short: 'Ready · not run yet', long: 'Ready, not run yet.' };
  }
  const needsYou = id => ((W && W.threads) || []).some(t => t.with === id && t.state === 'needs_you');

  /* ---------- Approval queue items (merged into your approvals by hq-home.js) ---------- */
  const awaiting = () => ((W && W.queue) || []).filter(q => q.state === 'awaiting_founder' && (TEST || !q.test));
  function gateFacts(q) {
    const d = q.destination || {};
    const dest = [d.name, d.to || d.url || d.address].filter(Boolean).join(' · ') || 'Internal: no one outside';
    const cost = q.cost && Number(q.cost.amount) > 0 ? `${q.cost.currency} ${q.cost.amount}${q.cost.recurring ? ' (recurring)' : ' (once)'}` : 'None';
    const rv = q.reviews || {};
    const rev = k => rv[k] ? `${rv[k].verdict}${rv[k].said && rv[k].said !== rv[k].verdict ? ` (the reviewer said “${rv[k].said}”)` : ''}${rv[k].notes ? ': ' + rv[k].notes : ''}` : 'not yet';
    const autos = (rv.rules && rv.rules.auto || []).filter(a => a.result !== 'note').map(a => `${a.result}: ${a.why}`);
    const changed = (q.history || []).filter(h => h.event === 'amended').map(h => `v${h.from_v} to v${h.to_v} (${h.changed.join(', ')})${h.invalidated ? ': earlier reviews and approval void' : ''}`);
    const rows = [['Destination', dest], ['Cost', cost], ['Scope', q.scope], ['Risks', (q.risks || []).join(' · ') || 'None named'],
      [`Rules review (${named('rules')})`, rev('rules')], [`Independent Judge (${named('judge')})`, rev('judge') + (rv.judge && rv.judge.disagrees ? ' · disagrees with Rules' : '')]];
    if (autos.length) rows.push(['Automatic checks', autos.join(' · ')]);
    rows.push(['Version', `v${q.v} · code ${q.code}${changed.length ? ' · changed ' + changed.join('; ') : ''}`]);
    const ev = (q.evidence || []).map(e => /^https?:/.test(e) ? `<a href="${esc(e)}">${esc(e)}</a>` : `<a href="${esc(e)}">${esc(e.split('/').pop())}</a>`).join(' · ');
    return `<dl class="tm-facts">${rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}${ev ? `<div><dt>Evidence</dt><dd>${ev}</dd></div>` : ''}</dl>`;
  }
  /* Earlier versions (since Tue Dec 15, 2026, first-use check C3): what was proposed before, for comparison only. Your
     approval always names the current version's code, so nothing in this part can be approved, and it has no buttons. */
  function wordDiff(a, b) {   // the words removed and added between two texts, escaped; null when too long to compare here
    const A = String(a || '').split(/(\s+)/), B = String(b || '').split(/(\s+)/), n = A.length, m = B.length, w = m + 1;
    if (n * m > 4e6) return null;
    const L = new Uint32Array((n + 1) * w);
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
      L[i * w + j] = A[i] === B[j] ? L[(i + 1) * w + j + 1] + 1 : Math.max(L[(i + 1) * w + j], L[i * w + j + 1]);
    const seg = [];   // [text] where unchanged, [removed, added] where changed; the two kinds alternate
    const put = (t, s) => {
      let l = seg[seg.length - 1];
      if (t === '=') { if (l && l.length === 1) l[0] += s; else seg.push([s]); return; }
      if (!l || l.length === 1) seg.push(l = ['', '']);
      l[t === '-' ? 0 : 1] += s;
    };
    let i = 0, j = 0;
    while (i < n || j < m) {
      if (i < n && j < m && A[i] === B[j]) { put('=', A[i]); i++; j++; }
      else if (i < n && (j >= m || L[(i + 1) * w + j] >= L[i * w + j + 1])) { put('-', A[i]); i++; }   // removed words first
      else { put('+', B[j]); j++; }
    }
    for (let k = 1; k < seg.length - 1; k++) {   // a short unchanged stretch between two changes joins them: a rewrite reads as one change
      const p = seg[k - 1], e = seg[k], x = seg[k + 1];
      if (e.length === 1 && e[0].length <= Math.max(p[0].length, p[1].length) && e[0].length <= Math.max(x[0].length, x[1].length)) {
        seg.splice(k - 1, 3, [p[0] + e[0] + x[0], p[1] + e[0] + x[1]]);
        k = Math.max(0, k - 3);
      }
    }
    return seg.map(s => s.length === 1 ? esc(s[0]) : (s[0] ? `<del>${esc(s[0])}</del>` : '') + (s[1] ? `<ins>${esc(s[1])}</ins>` : '')).join('');
  }
  function earlierHtml(q) {
    const list = (q.earlier || []).slice().reverse();   // the latest earlier version first
    if (!list.length) return '';
    const prev = list[0];
    const show = {
      destination: d => [d && d.name, d && (d.to || d.url || d.address)].filter(Boolean).join(' · ') || 'Internal: no one outside',
      cost: c => c && Number(c.amount) > 0 ? `${c.currency} ${c.amount}${c.recurring ? ' (recurring)' : ' (once)'}` : 'None',
      scope: s => s || 'None given' };
    const label = { destination: 'Destination', cost: 'Cost', scope: 'Scope' };
    const rows = ['destination', 'cost', 'scope'].filter(k => show[k](prev[k]) !== show[k](q[k]))
      .map(k => `<div><dt>${label[k]}</dt><dd><del>${esc(show[k](prev[k]))}</del> → ${esc(show[k](q[k]))}</dd></div>`).join('');
    const cut = t => /…$/.test(t || '');
    const whole = t => cut(t) ? t.slice(0, -1).replace(/\S*$/, '') : t;   // a cut text loses its last, possibly partial, word
    let diff = prev.draft == null ? null : prev.draft === q.draft ? '' : wordDiff(whole(prev.draft), whole(q.draft));
    if (diff && cut(prev.draft) && cut(q.draft)) {   // both cut: a change in the last words may only be where they were cut
      const t = diff.replace(/(<del>[^<]*<\/del>)?(<ins>[^<]*<\/ins>)?$/, '');
      if (/<(del|ins)>/.test(t)) diff = t;
    }
    const asked = q.decision && q.decision.outcome === 'edits' && q.decision.v !== q.v
      ? `<p class="tm-earlier-n">You asked for edits on v${esc(q.decision.v)}: <q>${esc(q.decision.words)}</q></p>` : '';
    const text = prev.draft == null ? `<p class="tm-earlier-n">The text of v${esc(prev.v)} is not in the page data. It is kept in the HQ: ${esc(prev.draft_path || '')}.</p>`
      : diff === '' ? '<p class="tm-earlier-n">The text did not change.</p>'
      : diff === null ? `<p class="tm-earlier-n">The texts are too long to compare here. Both are kept in the HQ: ${esc(prev.draft_path || '')} and ${esc(q.draft_path || '')}.</p>`
      : `<p class="tm-earlier-n">In the text, <del>struck-through words</del> were removed and <ins>highlighted words</ins> were added.${cut(prev.draft) || cut(q.draft) ? ' Only the first 2,400 characters are compared.' : ''}</p><pre class="tm-diff">${diff}${cut(prev.draft) || cut(q.draft) ? '…' : ''}</pre>`;
    const older = (Number(q.versions) || 0) - 1 - list.length;
    return `<details class="tm-draft tm-earlier"><summary>What changed since v${esc(prev.v)}</summary>
      <p class="tm-earlier-n">For comparison only. Earlier versions cannot be approved: an approval names this version's code, ${esc(q.code)}.${prev.altered ? ` <b>The file for v${esc(prev.v)} has changed since it was proposed</b>, so this comparison may not show what was reviewed.` : ''}</p>
      ${asked}${rows ? `<dl class="tm-facts">${rows}</dl>` : ''}${text}
      ${list.map(x => `<details class="tm-draft"><summary>Read v${esc(x.v)} · code ${esc(x.code)} · cannot be approved</summary>
        ${x.altered ? `<p class="tm-earlier-n"><b>This file has changed since v${esc(x.v)} was proposed</b>, so the text below may not be the one that was reviewed.</p>` : ''}
        <pre>${esc(x.draft == null ? '(Not in the page data.)' : x.draft)}</pre>${x.draft == null || cut(x.draft) ? `<p class="tm-earlier-n">The whole text is kept in the HQ: ${esc(x.draft_path || '')}.</p>` : ''}</details>`).join('')}
      ${older > 0 ? `<p class="tm-earlier-n">${older === 1 ? 'One older version is' : `${older} older versions are`} kept in the HQ with this item.</p>` : ''}
    </details>`;
  }
  function gateHtml(rich) {
    const DC = window.HQDecide;
    return awaiting().map(q => {
      const words = `Approve ${q.id} · ${q.code}`;
      if (DC && DC.inApp()) {   // in the HQ app: Confirm, Not confirm and Change (Thu Dec 17, 2026); a browser keeps the copy buttons
        return `<li class="appr tm-gate" data-hq-card="${esc(q.id)}">${sig('awaiting', 'Waiting for you')}
        <div>
          <p class="appr-t">${esc(q.title)}${q.test ? ' <span class="tag">Fictional test</span>' : ''}</p>
          <p class="appr-d">${esc(q.by_name)} · reviewed by ${esc(named('rules'))} (Rules) and ${esc(named('judge'))} (Independent Judge)</p>
          ${rich ? gateFacts(q) + `<details class="tm-draft"><summary>Read the exact draft (v${q.v})</summary><pre>${esc(q.draft)}</pre></details>` + earlierHtml(q) : ''}
          <p class="appr-meta"><span>Confirm approves this exact version: v${esc(q.v)} · code ${esc(q.code)}. Nothing is sent: you send it yourself.</span>${rich ? '<span>Any change to the recipient, content, cost or scope makes a new version that needs new reviews.</span>' : ''}</p>
        </div>
        <div class="appr-actions">${DC.buttons('aq', q.id, q.v, q.code, rich ? 'full' : 'mini')}
          ${rich ? `<a class="btn btn-ghost" href="${esc(q.draft_path)}">Open the draft</a>` : ''}
        </div></li>`;
      }
      return `<li class="appr tm-gate">${sig('awaiting', 'Waiting for you')}
        <div>
          <p class="appr-t">${esc(q.title)}${q.test ? ' <span class="tag">Fictional test</span>' : ''}</p>
          <p class="appr-d">${esc(q.by_name)} · reviewed by ${esc(named('rules'))} (Rules) and ${esc(named('judge'))} (Independent Judge)</p>
          ${rich ? gateFacts(q) + `<details class="tm-draft"><summary>Read the exact draft (v${q.v})</summary><pre>${esc(q.draft)}</pre></details>` + earlierHtml(q) : ''}
          <p class="appr-meta"><span>Approve with <q>${esc(words)}</q></span>${rich ? '<span>Any change to the recipient, content, cost or scope makes a new version that needs new reviews.</span>' : ''}</p>
        </div>
        <div class="appr-actions">
          <button class="btn btn-primary" type="button" data-copy="${esc(words)}" data-label="Approve">${ICON}<span>Approve</span></button>
          ${rich ? `<button class="btn" type="button" data-copy="Edits ${esc(q.id)}: " data-label="Ask for edits">${ICON}<span>Ask for edits</span></button>
          <button class="btn btn-ghost" type="button" data-copy="Reject ${esc(q.id)}" data-label="Reject">${ICON}<span>Reject</span></button>
          <a class="btn btn-ghost" href="${esc(q.draft_path)}">Open the draft</a>` : ''}
        </div></li>`;
    }).join('');
  }
  function renderReview() {
    const host = $('[data-gate-review]');
    if (!host) return;
    const items = ((W && W.queue) || []).filter(q => q.state !== 'awaiting_founder' && (TEST || !q.test));
    const NAMES = { awaiting_rules: `Waiting for ${named('rules')} (Rules)`, awaiting_judge: `Waiting for ${named('judge')} (Independent Judge)`, blocked: 'Blocked',
      approved: 'Approved by you · you send it', changes_requested: 'You asked for edits', rejected: 'Rejected', done: 'Sent by you', withdrawn: 'Withdrawn' };
    // Fri Dec 18, 2026 (master upgrade, section 13): the founder's seven-colour legend (hq-ops.css), with the same words.
    const QST = { awaiting_rules: 'in_progress', awaiting_judge: 'in_progress', blocked: 'critical', approved: 'done', changes_requested: 'in_progress',
      rejected: 'scheduled', done: 'done', withdrawn: 'scheduled' };
    host.innerHTML = items.length ? items.map(q => `<li class="row">${sig(q.state === 'blocked' ? 'awaiting' : ['approved', 'done'].includes(q.state) ? 'done' : 'setup')}
      <span class="row-body"><span class="row-t">${esc(q.id)} · ${esc(q.title)}${q.test ? ' <span class="tag">Fictional test</span>' : ''}</span>
      <span class="row-m">${esc(q.by_name)} · v${q.v} · ${esc(q.state_why || '')}</span></span><span class="ops-st ops-st--${QST[q.state] || 'scheduled'}">${esc(NAMES[q.state] || q.state)}</span></li>`).join('')
      : '<li class="empty">Nothing in review.</li>';
  }

  /* ---------- Today: who is doing what, deadlines, the weekly meeting ---------- */
  function counts() {
    const rs = roles();
    const c = { service: 0, manual: 0, ready: 0, off: 0, paused: 0 };
    rs.forEach(r => {
      if (r.paused) c.paused++;
      else if (r.status === 'off' || r.status === 'later') c.off++;
      else if (r.status === 'manual') c.manual++;
      else if (r.id === 'cos' || r.last_run) c.service++;
      else c.ready++;
    });
    return c;
  }
  function renderGlance() {
    const host = $('[data-team-glance]');
    if (!host) return;
    const firsts = ['cro', 'inbox', 'marketing'].map(role).filter(Boolean);
    const c = counts(), total = roles().length;
    host.innerHTML = firsts.map(r => { const s = status(r); return `<li class="row">${sig(needsYou(r.id) ? 'awaiting' : s.k)}<span class="row-body"><span class="row-t">${esc(full(r))}</span><span class="row-m">${esc(s.short)}</span></span></li>`; }).join('') +
      `<li class="row">${sig('ready')}<span class="row-body"><span class="row-t">${c.service + c.manual} of ${total} roles in service</span><span class="row-m">${[c.manual ? `${c.manual} manual` : '', c.ready ? `${c.ready} ready, not run yet` : '', c.paused ? `${c.paused} paused` : '', c.off ? `${c.off} off on purpose` : ''].filter(Boolean).join(' · ') || 'All in service'}</span></span></li>` +
      `<li class="row">${sig('human')}<span class="row-body"><span class="row-t">Reviewers write to you directly</span><span class="row-m">${esc(named('rules'))} (Rules) · ${esc(named('judge'))} (Independent Judge) · ${esc(named('quality'))} (Quality) · ${esc(named('ethics'))} (AI Ethics &amp; Safety). None can approve for you.</span></span></li>`;
  }
  function renderDeadlines() {
    const host = $('[data-deadlines]');
    if (!host) return;
    const t0 = today0();
    const list = ((W && W.deadlines) || []).filter(d => (monthOnly(d.date) ? lastDay(d.date) : day(d.date)) >= t0).slice(0, 7);
    host.innerHTML = list.length ? list.map(d => {
      if (monthOnly(d.date)) {
        return `<li class="row">${sig('setup')}<span class="row-body"><span class="row-t">${esc(d.what)}</span><span class="row-m">${esc(d.dateText || d.date)} · ${esc(d.owner || '')}</span></span></li>`;
      }
      const n = Math.round((day(d.date) - t0) / 864e5);
      const k = n <= 2 ? 'awaiting' : n <= 7 ? 'ready' : 'setup';
      return `<li class="row">${sig(k)}<span class="row-body"><span class="row-t">${esc(d.what)}</span><span class="row-m">${esc(d.dateText || fDay.format(day(d.date)))}${n === 0 ? ' · today' : n === 1 ? ' · tomorrow' : ` · in ${n} days`} · ${esc(d.owner || '')}</span></span></li>`;
    }).join('') : '<li class="empty">No deadlines recorded.</li>';
    const wk = $('[data-weekly]');
    if (wk) {
      const w = ((W && W.weekly) || [])[0];
      wk.innerHTML = w ? `<p class="muted" style="margin:14px 0 8px">Weekly CEO meeting · ${esc(fDay.format(day(w.date)))}: ${esc(w.summary || '')}</p><div class="tm-actions"><a class="btn" href="${esc(w.path)}">Read the briefing</a>${(w.reports || []).length ? `<a class="btn btn-ghost" href="${esc(w.reports_dir || w.path)}">Department reports (${w.reports.length})</a>` : ''}</div>`
        : '<p class="muted" style="margin:14px 0 0">The first weekly CEO meeting briefing appears here.</p>';
    }
  }

  /* ---------- Team: org chart and profiles ---------- */
  const LANES = [
    ['Executive office', ['inbox', 'admin', 'memory', 'advisor']],
    ['Revenue', ['cro', ['partnerships']]],
    ['Marketing', ['marketing', ['pr', 'founder_brand']]],
    ['Learning', ['clo', ['curriculum', 'assessment', 'cx']]],
    ['Research', ['research']],
    ['Technology and security', ['cto', 'security']],
    ['Finance', ['cfo']],
    ['Legal', ['legal']],
    ['Events', ['x:events']],
  ];
  const extra = id => ((W && W.extras) || []).find(x => x.id === id);
  function node(id, cls = '') {
    if (id.startsWith('x:')) {
      const x = extra(id.slice(2));
      if (!x) return '';
      return `<button class="node tm-node is-later ${cls}" type="button" data-role="${esc(id)}" aria-pressed="${selected === id}">${sig('later')}<span class="node-name">${esc(x.title)}</span><span class="node-state">Later</span></button>`;
    }
    const r = role(id);
    if (!r) return '';
    const s = status(r), k = needsYou(id) ? 'awaiting' : s.k;
    return `<button class="node tm-node is-${k}${s.k === 'later' ? ' is-later' : ''} ${cls}" type="button" data-role="${esc(id)}" aria-pressed="${selected === id}">${sig(k)}<span class="node-name">${esc(r.num)} · ${esc(label(r))}</span><span class="node-state">${esc(r.name ? r.title : '')}${r.name ? ' · ' : ''}${esc(s.short)}</span></button>`;
  }
  function renderOrg() {
    const host = $('[data-team-org]');
    if (!host || !W) return;
    const lanes = LANES.map(([t, ids]) => {
      const head = ids[0], subs = Array.isArray(ids[1]) ? ids[1] : ids.slice(1);
      const nested = Array.isArray(ids[1]);
      return `<div class="tm-lane"><p class="org-lane-t">${esc(t)}</p>${node(head, nested ? 'tm-head' : '')}${subs.length ? `<div class="${nested ? 'tm-sub' : 'tm-flat'}">${subs.map(s => node(s)).join('')}</div>` : ''}</div>`;
    }).join('');
    host.innerHTML = `<div class="tm-top"><button class="node is-human tm-node" type="button" data-role="founder" aria-pressed="${selected === 'founder'}">${sig('human')}<span class="node-name">Mikylah · Founder &amp; CEO</span><span class="node-state">The only final decision-maker</span></button></div>
      <div class="tm-row2"><div class="tm-lane tm-direct"><p class="org-lane-t">Reviewers · write to you directly · cannot approve</p><div class="tm-flat">${['rules', 'judge', 'quality', 'ethics'].map(i => node(i)).join('')}</div></div>
      <div class="tm-lane tm-direct"><p class="org-lane-t">Private to you</p><div class="tm-flat">${node('x:coach')}</div></div></div>
      <div class="tm-top">${node('cos', 'tm-cos')}</div>
      <div class="tm-lanes">${lanes}</div>`;
    renderDetail(false);
  }
  const renameHtml = r => `<details class="tm-rename"><summary>Rename ${esc(label(r))}</summary>
    <div class="tm-rename-b"><label for="tm-rn-${esc(r.id)}">New first name</label><input id="tm-rn-${esc(r.id)}" type="text" maxlength="24" autocomplete="off" spellcheck="false" data-rename-input placeholder="${esc(r.name || 'A first name')}">
    <button class="btn" type="button" data-rename="${esc(r.id)}">${ICON}<span>Copy for your Chief of Staff</span></button></div>
    <p class="tm-rename-n">Your Chief of Staff renames them everywhere in the HQ. Their job, memory and conversations stay the same, and the old name is kept in their history.</p></details>`;
  function renderDetail(animate) {
    const host = $('[data-team-detail]');
    if (!host || !W) return;
    let h;
    if (selected === 'founder') {
      h = `<p class="eyebrow">Founder &amp; CEO · selected</p><h2 class="ad-name">${sig('human')}Mikylah</h2><dl>
        <div><dt>Authority</dt><dd>The only final decision-maker. No agent or reviewer can approve for you.</dd></div>
        <div><dt>Decides</dt><dd>Everything external: sending, publishing, contacting anyone, spending, prices, accounts, contracts, access and deployments.</dd></div>
        <div><dt>How you manage</dt><dd>Talk to your Chief of Staff in Claude. Every button on this page copies words for you to send; nothing happens until you send them.</dd></div></dl>`;
    } else if (selected.startsWith('x:')) {
      const x = extra(selected.slice(2)) || {};
      h = `<p class="eyebrow">Later · selected</p><h2 class="ad-name">${sig('later')}${esc(x.title || '')}</h2><dl><div><dt>About</dt><dd>${esc(x.summary || '')}</dd></div><div><dt>History</dt><dd>${esc(x.origin || '')}</dd></div><div><dt>Reports to</dt><dd>${esc(mgr(x.reports_to) || '')}</dd></div></dl>`;
    } else {
      const r = role(selected);
      if (!r) { host.innerHTML = ''; return; }
      const s = status(r);
      const run = r.last_run;
      const sch = (r.schedules || []).map(x => `${x.title}: ${x.when}. ${x.created === false ? (x.waits || 'Drafted only: not created, because creating it needs your permission') : (x.enabled ? 'On' : 'Configured, off until you switch it on') + (x.tested ? '' : ' (untested)')}.`).join(' ') || 'No schedule: works when you or your Chief of Staff assign work.';
      const rows = [['Status', s.long], ['Responsibilities', r.summary], ['Last verified run', run ? `${when(run.at)} · ${run.kind === 'real' ? 'real work' : run.kind === 'test' ? 'fictional test' : 'start-up check'} · ${run.summary}` : 'None yet'],
        ['Next scheduled run', sch], ['Success measure', r.measure], ['Reports to', mgr(r.reports_to)]];
      // Fri Dec 18, 2026 (Prompt 02; rules 24): function, how this member really runs, and the open task, from records only.
      const fn = r.function;
      if (fn) {
        rows.splice(1, 0, ['Function', (fn.owns.length ? 'Owns ' + fn.owns.join(' and ') : fn.primary ? 'Works in ' + fn.primary : 'None yet') +
          (fn.secondary.length ? '. Also helps: ' + fn.secondary.join(', ') : '') + '.'], ['Runs as', fn.mode || '']);
      }
      const ot = r.open_tasks || [];
      rows.splice(fn ? 3 : 1, 0, ['Current task', ot.length ? ot.map(t => `${t.id} ${t.title}${t.due ? ' (due ' + t.due + ')' : ''}`).join(' · ') + (r.open_count > ot.length ? ` · and ${r.open_count - ot.length} more` : '') : 'None open']);
      if (r.desk_note) rows.push(['Desks', r.desk_note]);
      if (r.needs) rows.push(['Missing', r.needs]);
      if (r.tools && r.tools.length) rows.push(['Tools', r.tools.join(', ') + '. Read and research only.']);
      rows.push(['History', r.origin]);
      const nm = label(r);
      h = `<p class="eyebrow">Role ${esc(r.num)} · selected</p><h2 class="ad-name">${sig(s.k)}${esc(full(r))}</h2>
        <dl>${rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v || '')}</dd></div>`).join('')}</dl>
        ${r.agent ? `<div class="tm-compose" data-assign="${esc(r.id)}"><label class="vh" for="tm-a-${esc(r.id)}">Work for ${esc(nm)}</label><textarea id="tm-a-${esc(r.id)}" rows="2" placeholder="Assign work to ${esc(nm)}…"></textarea>
        <div class="tm-actions"><button class="btn btn-primary" type="button" data-compose="assign">Assign work</button><button class="btn" type="button" data-compose="message">Message</button>
        <button class="btn btn-ghost" type="button" data-copy="${esc((r.paused ? 'Resume ' : 'Pause ') + nm)}" data-label="${r.paused ? 'Resume' : 'Pause'}">${ICON}<span>${r.paused ? 'Resume' : 'Pause'}</span></button>
        ${r.card ? `<a class="btn btn-ghost" href="${esc(r.card)}">Job card</a>` : ''}</div></div>` : ''}
        ${!r.agent && r.id === 'cos' ? '<div class="tm-actions"><button class="btn btn-primary" type="button" data-ib-msg="cos">Message</button></div>' : ''}
        ${r.id !== 'house' && (r.agent || r.id === 'cos') ? renameHtml(r) : ''}`;
    }
    host.innerHTML = `<div class="ad${animate ? ' is-swap' : ''}">${h}</div>`;
  }

  /* ---------- Work and results ---------- */
  function renderMeasures() {
    const host = $('[data-measures]');
    if (!host || !W) return;
    const m = W.measures || {};
    const open = (W.pipeline || []).filter(o => !['won', 'lost'].includes(o.stage) && (TEST || !o.test)).length;
    const time = o => { const v = (o || {}).minutes || 0; return v ? `${fNum.format(v)} min` : ''; };
    host.innerHTML = `<div class="fig"><dt>Pipeline value · estimate</dt><dd>${esc(money(m.projected) || 'C$0')}<small>Projected, never money received: values apply only after your launch approval. From ${open} open ${open === 1 ? 'opportunity' : 'opportunities'}.</small></dd></div>
      <div class="fig"><dt>Money received · actual</dt><dd>${esc(money(m.received) || 'C$0')}<small>Only from real records, by Vera. Nothing is sold before your launch approval.</small></dd></div>
      <div class="fig"><dt>Savings · documented</dt><dd>${esc(money(m.savings_documented) || 'None yet')}<small>${money(m.savings_estimated) ? 'Estimated, kept apart: ' + esc(money(m.savings_estimated)) : 'No estimates recorded either.'}</small></dd></div>
      <div class="fig"><dt>Your time saved</dt><dd>${esc(time(m.time_documented) || 'No data yet')}<small>Goal: 30 minutes a day. Counted only once you confirm it.${time(m.time_estimated) ? ' Estimated, kept apart: ' + esc(time(m.time_estimated)) + '.' : ''}</small></dd></div>`;
  }
  const TYPE = { paid_enrolment: 'Paid enrolment', school_licence: 'School licence', sponsorship: 'Sponsorship', funding: 'Funding', partnership: 'Partnership', speaking: 'Speaking', other: 'Other' };
  function renderPipe() {
    const host = $('[data-pipeline]');
    if (!host || !W) return;
    const list = (W.pipeline || []).filter(o => TEST || !o.test);
    host.innerHTML = list.length ? `<div class="tm-scroll"><table class="tm-table"><thead><tr><th scope="col">#</th><th scope="col">Opportunity</th><th scope="col">Type</th><th scope="col">Stage</th><th scope="col">Score</th><th scope="col">Likely value · estimate</th><th scope="col">Next action</th><th scope="col">Follow-up</th><th scope="col">Owner</th></tr></thead><tbody>${
      list.map((o, i) => `<tr><td>${i + 1}</td><td><b>${esc(o.org)}</b>${o.test ? ' <span class="tag">Fictional test</span>' : ''}<span class="tm-src" title="${esc((o.sources || []).join(' · '))}">${esc((o.sources || []).map(shortSrc).join(' · '))}${o.seen_count > 1 ? ` · found ${o.seen_count} times, kept once` : ''}</span></td><td>${esc(TYPE[o.type] || o.type)}</td><td>${esc(o.stage)}</td>
        <td title="fit ${o.fit} · evidence ${o.evidence_strength} · effort ${o.effort}">${o.score}</td><td>${Number(o.value.amount) ? esc(money({ [o.value.currency]: Number(o.value.amount) })) : '—'}<span class="tm-src">${esc(o.value.method || '')}</span></td>
        <td>${esc(o.next_action)}</td><td>${esc(o.follow_up ? fDay.format(day(o.follow_up)) : '')}</td><td>${esc(full(role(o.owner)) || o.owner)}</td></tr>`).join('')}</tbody></table></div>`
      : '<p class="empty">No opportunities recorded yet.</p>';
  }
  function renderTasks() {
    const host = $('[data-tasks]');
    if (!host || !W) return;
    const list = (W.tasks || []).filter(t => TEST || !t.test).slice().reverse().slice(0, 12);
    // Fri Dec 18, 2026 (master upgrade, section 13): a task's state uses the founder's seven-colour legend (hq-ops.css), same word.
    const CH = { todo: 'scheduled', doing: 'in_progress', waiting: 'attention', done: 'done', blocked: 'critical' };
    host.innerHTML = list.length ? list.map(t => `<li class="row">${sig(t.state === 'done' ? 'done' : t.state === 'blocked' ? 'awaiting' : 'ready')}<span class="row-body"><span class="row-t">${esc(t.id)} · ${esc(t.title)}${t.test ? ' <span class="tag">Fictional test</span>' : ''}</span>
      <span class="row-m">${esc(full(role(t.owner)) || t.owner)}${t.due ? ' · due ' + esc(fDay.format(day(t.due))) : ''}${t.source ? ' · from ' + esc(t.source) : ''}${t.handoff_to ? ' · then ' + esc(label(role(t.handoff_to)) || t.handoff_to) : ''}${t.outcome ? ' · outcome: ' + esc(t.outcome) : ''}</span>
      ${(t.links || []).length ? `<span class="row-m">${t.links.map(l => `<a href="${esc(l)}">${esc(l.split('/').pop())}</a>`).join(' · ')}</span>` : ''}</span><span class="ops-st ops-st--${CH[t.state] || 'scheduled'}">${esc(t.state)}</span></li>`).join('')
      : '<li class="empty">No tasks yet.</li>';
  }

  /* ---------- Copying words for your Chief of Staff ---------- */
  async function copyOut(text, btn) {
    const ok = await UI.copy(text);
    if (btn) { btn.classList.add('is-copied'); setTimeout(() => btn.classList.remove('is-copied'), 2000); }
    UI.toast(ok ? 'Copied. Paste it to your Chief of Staff in Claude: it is recorded in your words and delivered. Nothing happens until you send it.' : `Send this to your Chief of Staff: ${text}`);
  }
  document.addEventListener('click', e => {
    const t = e.target instanceof Element ? e.target : null;
    if (!t) return;
    const n = t.closest('.node[data-role]');
    if (n) {
      selected = n.dataset.role;
      $$('.node[data-role]').forEach(x => x.setAttribute('aria-pressed', String(x.dataset.role === selected)));
      renderDetail(true);
      return;
    }
    const rn = t.closest('[data-rename]');
    if (rn) {   // the page cannot rename anyone: it copies your words for your Chief of Staff, who runs workforce.py rename
      const r = role(rn.dataset.rename), inp = $('[data-rename-input]', rn.parentElement);
      const nm = inp ? inp.value.trim() : '';
      if (!r) return;
      if (!NAME_OK.test(nm)) { UI.toast('Use one first name: a capital letter, then letters only (2 to 24).'); if (inp) inp.focus(); return; }
      if (r.name && r.name.toLowerCase() === nm.toLowerCase()) { UI.toast(`${r.name} is already their name.`); return; }
      const clash = roles().find(x => x.id !== r.id && x.name && x.name.toLowerCase() === nm.toLowerCase());
      if (clash) { UI.toast(`${clash.name} is already on your team (${clash.title}). Choose another name.`); if (inp) inp.focus(); return; }
      copyOut(`Rename ${label(r)} (${r.title}) to ${nm}`, rn);
      return;
    }
    const b = t.closest('[data-compose]');
    if (!b) return;
    const box = b.closest('.tm-compose');
    const ta = box && $('textarea', box);
    const text = ta ? ta.value.trim() : '';
    const kind = b.dataset.compose;
    if (box && box.dataset.assign) {
      const r = role(box.dataset.assign), nm = label(r);
      if (window.HQInbox) {   // since Mon Dec 14 your words go into your conversation with them, in the Inbox
        window.HQInbox.openWith(r.id, { text, kind: kind === 'assign' ? 'task' : 'message' });
        if (ta) ta.value = '';
        return;
      }
      if (!text) { UI.toast(`Write the work for ${nm} first.`); ta && ta.focus(); return; }
      copyOut(kind === 'assign' ? `Assign to ${nm}: ${text}` : `Message ${nm}: ${text}`, b);
    }
  });

  /* ---------- Render, and follow the feed ---------- */
  function banner() {
    if (!TEST || $('.tm-banner')) return;
    const main = $('#main');
    if (main) main.insertAdjacentHTML('afterbegin', `<div class="tm-banner" role="status"><b>Fictional test data</b> · the isolated team test from ${W ? esc(when(W.generated).replace(/\.$/, '')) : 'the sandbox'}. Nothing here is real, and nothing was sent. <a href="HQ_Home.html">Back to your real HQ</a></div>`);
  }
  function renderAll() {
    if (!W) return;
    banner();
    renderGlance(); renderDeadlines(); renderReview(); renderOrg(); renderMeasures(); renderPipe(); renderTasks();
  }
  function reload() {
    const s = document.createElement('script');
    s.src = `${SRC}?r=${Date.now()}`;
    s.onload = () => {
      s.remove();
      const next = window.HQ_WORKFORCE;
      if (next && next.generated !== (W && W.generated)) {
        const ta = document.activeElement && document.activeElement.tagName === 'TEXTAREA';
        W = next;
        if (!ta) renderAll(); else { renderGlance(); renderDeadlines(); renderReview(); renderMeasures(); renderPipe(); renderTasks(); }
        document.dispatchEvent(new CustomEvent('hq:workforce'));
      }
    };
    s.onerror = () => s.remove();
    document.head.appendChild(s);
  }
  function select(id) {   // the Inbox's Profile button opens someone's profile on Team
    if (id !== 'founder' && !role(id)) return;
    selected = id;
    $$('.node[data-role]').forEach(x => x.setAttribute('aria-pressed', String(x.dataset.role === selected)));
    renderDetail(true);
  }
  window.HQTeam = { select, reload, waiting: () => awaiting().length, gateHtml, inService: () => { const c = counts(); return c.service + c.manual; }, total: () => roles().length, test: TEST };
  renderAll();
  setInterval(() => { if (!document.hidden) reload(); }, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) reload(); });
})();
