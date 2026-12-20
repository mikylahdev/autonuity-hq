/* =============================================================================
   AUTONUITY™ HQ · Inbox · v1 · Mon Dec 14, 2026
   Your conversations with your team, in their own area beside Team: one person, a group or a whole department.
   Reads Interface/hq-workforce.js, which 02_Workforce/tools/workforce.py writes from 13_Human_Approval_Centre/Inbox.
   Honest by design. Nothing here goes outside the HQ. In the AUTONUITY HQ app, "Send" files your message in this HQ at
   once, in your words (since Mon Dec 14, 2026: the app checks it and runs the HQ's own tool, workforce.py inbox-post).
   Your Chief of Staff reads it at the start of your next HQ conversation in Claude and runs the agent; the agent's own
   reply then appears here. In a browser, or if filing fails, "Send" copies your message with a reference instead, and it
   shows as "Not delivered yet" until your Chief of Staff files it. Nothing is shown as delivered or answered unless it is
   in the HQ's files. Approvals are never made here: the Approve, Edits and Reject buttons copy your decision for Claude.
   Since Thu Dec 17, 2026: in the HQ app those three give way to "Decide in Approvals", where Confirm, Not confirm and
   Change are recorded by the app. And Attach (your words: “also add an attachment option in the inbox incase i need to
   attach something for my team to review”): up to 5 documents or pictures per message, 25 MB each. The app copies each
   file you pick into the HQ, privately, with a plain-text copy your team can read where it can make one; programs,
   scripts and archives are refused. Attachments go only with your own messages.
   Pins, read marks, archiving and drafts are saved only in this browser on this Mac.
   Team only: business email stays separate. With ?test=fictional the page shows the isolated fictional test.
   Since Wed Dec 16, 2026, your executive communication standard: a team message shows its short message first, its
   options as buttons (a click sends those words as your reply and approves nothing; Let me see, Show, View, Review and
   Preview open the details) and the rest folded behind View Details. Your own words always show in full.
   Since Thu Dec 17, 2026, two inboxes (your words: “Please implement a two-inbox communication system within AUTONUITY
   HQ.”): 01 My Inbox, you and your team, as before; 02 Staff Inbox, your team members with one another (threads with
   box "staff"), searchable by subject, department and participants, with a For Your Review section. Each staff message
   was written by that member's own automatic run; the lines marked HQ say what happened (who asked whom, where an answer
   went). You can step into any staff conversation with Send. Review marks, like read marks, are saved only on this Mac.
   ============================================================================= */
(() => {
  'use strict';
  const UI = window.HQUI;
  if (!UI) return;
  const esc = UI.esc;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const TEST = /[?&]test=fictional(&|$)/.test(location.search);
  const KEY = TEST ? 'autonuity-hq-inbox-test-v1' : 'autonuity-hq-inbox-v1';
  const OLD_DRAFTS = 'autonuity-hq-inbox-drafts';   // drafts from the first Inbox (Sun Dec 13) are carried over once
  const D = window.HQ_DATA || {};
  let W = window.HQ_WORKFORCE || null;

  /* ---------- Words and times ---------- */
  const plain = s => String(s || '').replace(/\*\*|`/g, '').replace(/^#{1,6}\s*/gm, '').replace(/^\s*-{3,}\s*$/gm, '').replace(/\s+/g, ' ').trim();
  const inl = t => esc(t).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/`([^`]+)`/g, '<code>$1</code>');
  const md = s => String(s || '').trim().split(/\n{2,}/).map(b => {
    const ls = b.split('\n');
    if (/^\s*-{3,}\s*$/.test(b)) return '<hr>';
    if (ls.every(l => /^\s*[-•]\s+/.test(l))) return '<ul>' + ls.map(l => '<li>' + inl(l.replace(/^\s*[-•]\s+/, '')) + '</li>').join('') + '</ul>';
    if (ls.every(l => /^\s*\d+\.\s+/.test(l))) return '<ol>' + ls.map(l => '<li>' + inl(l.replace(/^\s*\d+\.\s+/, '')) + '</li>').join('') + '</ol>';
    return '<p>' + ls.map(inl).join('<br>') + '</p>';
  }).join('');
  // Your executive communication standard (Wed Dec 16, 2026): a team message is the message itself, then its options on one
  // line ([Yes] [No] [Let me see]) and, after a line that says View Details, the details, folded until you open them. An older,
  // longer message shows its first paragraph, with the rest folded the same way. Your own messages always show in full.
  const OPT_LINE = /^\s*(?:\[[^\[\]\n]{1,40}\]\s*){1,4}$/;
  const MORE_LINE = /^\s*(?:\*\*)?View Details(?:\*\*)?:?\s*$/i;
  // Fri Dec 18, 2026 (master upgrade, section 03): a link to a place in HQ reads as where it goes, not as its address.
  const LINK_LABEL = { '#followups': 'Open Pipeline › Follow-ups' };
  // Fri Dec 18, 2026 (master upgrade, section 13): status words use the founder's seven-colour legend (hq-ops.css), with the
  // same words as before: 🟣 Needs you, 🟡 For your review, 🔵 writing or sending, 🟢 Delivered, ⚪ Not delivered yet.
  const pill = (k, t, title = '') => `<span class="ops-st ops-st--${k}"${title ? ` title="${esc(title)}"` : ''}>${esc(t)}</span>`;
  const SHOWS = /^(let me see|see|show|view|review|preview)\b/i;
  const wordsIn = s => (plain(s).match(/\S+/g) || []).length;
  function parts(m) {
    const body = String((m && m.body) || '');
    if (!m || m.from === 'founder') return { text: body, opts: [], more: '' };
    const lines = body.split('\n'), cut = lines.findIndex(l => MORE_LINE.test(l));
    let head = cut < 0 ? lines : lines.slice(0, cut), more = cut < 0 ? '' : lines.slice(cut + 1).join('\n').trim(), opts = [];
    let i = head.length - 1;
    while (i >= 0 && !head[i].trim()) i--;
    if (i >= 0 && OPT_LINE.test(head[i])) {
      opts = head[i].match(/\[[^\[\]\n]{1,40}\]/g).map(x => x.slice(1, -1).trim()).filter(Boolean);
      head = head.slice(0, i);
    }
    let text = head.join('\n').trim();
    if (cut < 0 && !opts.length && wordsIn(text) > 60) {
      const ps = text.split(/\n{2,}/), keep = ps.length > 2 && wordsIn(ps[0]) < 8 ? 2 : 1;
      if (ps.length > keep) { more = ps.slice(keep).join('\n\n'); text = ps.slice(0, keep).join('\n\n'); }
    }
    return { text: text || body.trim(), opts, more };
  }
  const gist = m => plain(parts(m || {}).text);
  const openMore = new Set();   // the View Details you opened stay open while the page refreshes the conversation
  // Automatic replies (since Tue Dec 15, 2026): when the feed says they are on, the team member answers in the Inbox by
  // themself, usually within minutes, and the page says so. Nothing is shown as answered until the reply is in the HQ.
  const autoOn = () => !!(W && W.auto_reply && W.auto_reply.enabled);
  const NEXT = () => autoOn() ? 'A reply usually comes here within a few minutes.' : 'Your Chief of Staff reads it at the start of your next HQ conversation in Claude.';
  const working = () => {   // the automatic run at work right now, if any (less than 15 minutes old)
    const w = W && W.auto_reply && W.auto_reply.working, since = w && Date.parse(w.since);
    return w && since && Date.now() - since < 15 * 60e3 ? w : null;
  };
  const writing = t => {   // who is writing an automatic reply in this conversation right now, if anyone
    const w = working();
    return !w ? null : w.staff === t.id ? (w.staff_by || w.by) : w.thread === t.id ? w.by : null;
  };
  const asking = t => {   // a member asking a colleague in the Staff Inbox for this conversation right now: [asker, colleague, staff id]
    const w = working();
    return w && w.thread === t.id && w.staff && w.staff_by && w.staff_by !== w.by ? [w.by, w.staff_by, w.staff] : null;
  };
  const norm = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const F = o => new Intl.DateTimeFormat('en-CA', o);
  const fDay = F({ weekday: 'short', month: 'short', day: 'numeric' });
  const fTime = F({ hour: 'numeric', minute: '2-digit' });
  const sameDay = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
  function short(iso) {
    if (!iso) return '';
    const d = new Date(iso), n = new Date(), y = new Date(n.getFullYear(), n.getMonth(), n.getDate() - 1);
    return sameDay(d, n) ? fTime.format(d) : sameDay(d, y) ? 'Yesterday' : fDay.format(d);
  }
  const when = iso => { if (!iso) return ''; const d = new Date(iso); return `${fDay.format(d)}, ${fTime.format(d)}`; };
  const SVG = p => `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
  const PLUS = SVG('<path d="M8 3v10M3 8h10"/>');
  const PIN = SVG('<path d="M5.5 2.5h5M6.5 2.5v4L4 9h8L9.5 6.5v-4M8 9v4.5"/>');
  const COPY = SVG('<rect x="5.5" y="5.5" width="8" height="8" rx="2"/><path d="M10.5 3.5V3A1.5 1.5 0 0 0 9 1.5H4A1.5 1.5 0 0 0 2.5 3v5A1.5 1.5 0 0 0 4 9.5h.5"/>');
  const BACK = SVG('<path d="M10 3L5 8l5 5"/>');
  const CLIP = SVG('<path d="M10.5 4.5l-4.8 4.8a1.6 1.6 0 0 0 2.3 2.3l5-5a3 3 0 0 0-4.3-4.3l-5.1 5.1a4.4 4.4 0 0 0 6.2 6.2l4.2-4.2"/>');
  const sizeText = n => { n = Number(n) || 0; return n < 1024 ? `${n} bytes` : n < 1048576 ? `${Math.round(n / 1024)} KB` : `${(n / 1048576).toFixed(1)} MB`; };
  function attsHtml(list, filed) {   // your attachments: on a draft (with Remove) or on a filed message (each opens in the HQ app)
    if (!list || !list.length) return '';
    return `<ul class="ib-atts${filed ? ' is-filed' : ''}">${list.map(a => `<li class="ib-att">${filed
      ? `<a href="${esc(a.file)}">${CLIP}<span>${esc(a.name)}</span></a>` : `${CLIP}<span>${esc(a.name)}</span>`}
      <span class="ib-att-m">${esc(sizeText(a.size))}${a.text || /\.(txt|md|csv)$/i.test(a.name) ? '' : ' · no text copy for your team'}</span>
      ${filed ? '' : `<button class="ib-att-x" type="button" data-ib-unattach="${esc(a.id)}" aria-label="Remove ${esc(a.name)}">×</button>`}</li>`).join('')}</ul>`;
  }

  /* ---------- People: names always come from the registry, so a rename shows everywhere ---------- */
  const roles = () => (W && W.roles) || [];
  const role = id => roles().find(r => r.id === id);
  const reachable = r => !!r && r.id !== 'house' && (!!r.agent || r.id === 'cos');   // the private role stays outside company systems
  const team = () => roles().filter(reachable).slice().sort((a, b) => String(a.num).localeCompare(String(b.num)));
  const nameOf = (id, fb) => id === 'founder' ? 'You' : role(id) ? (role(id).name || role(id).title) : String(fb || id).split(' · ')[0];
  const posOf = (id, fb) => id === 'founder' ? 'Founder & CEO' : role(id) ? (role(id).name ? role(id).title : '') : (String(fb || '').split(' · ')[1] || '');
  const fullOf = (id, fb) => { const n = nameOf(id, fb), p = posOf(id, fb); return p ? `${n} · ${p}` : n; };
  const deptName = code => ((D.departments || []).find(d => d.code === code) || {}).name || `Department ${code}`;
  const deptTeam = code => team().filter(r => r.dept === code);
  const depts = () => (D.departments || []).filter(d => deptTeam(d.code).length);
  const letter = s => (norm(s).replace(/[^a-z0-9]/g, '')[0] || '?').toUpperCase();
  function avatar(ids, kind, code) {
    if (kind === 'department') return `<span class="ib-av is-dept" aria-hidden="true">${esc(code || '')}</span>`;
    if (kind === 'group') return `<span class="ib-av is-group" aria-hidden="true">${ids.slice(0, 2).map(id => `<i>${esc(letter(nameOf(id)))}</i>`).join('')}</span>`;
    const id = ids[0];
    return id === 'founder' ? `<span class="ib-av is-you" aria-hidden="true">${esc(letter((D.founder || {}).first || 'You'))}</span>`
      : `<span class="ib-av" aria-hidden="true">${esc(letter(nameOf(id)))}</span>`;
  }

  /* ---------- Your marks, saved only in this browser on this Mac ---------- */
  function load() {
    let s;
    try { s = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { s = {}; }
    for (const k of ['seen', 'pinned', 'archived', 'marked', 'drafts', 'reviewed']) if (!s[k] || typeof s[k] !== 'object') s[k] = {};
    if (!Array.isArray(s.outbox)) s.outbox = [];
    if (!s.migrated && !TEST) {
      try {
        const old = JSON.parse(localStorage.getItem(OLD_DRAFTS) || '{}');
        Object.keys(old).forEach(k => { if (old[k] && !s.drafts[k]) s.drafts[k] = { text: String(old[k]), kind: 'message' }; });
      } catch (e) { /* nothing to carry over */ }
      s.migrated = true;
    }
    return s;
  }
  let S = load();
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* private browsing: marks last for this visit */ } };

  /* ---------- Conversations ---------- */
  const threads = () => ((W && W.threads) || []).filter(t => TEST || !t.test);
  // Two inboxes (Thu Dec 17, 2026): 01 My Inbox is yours with the team; 02 Staff Inbox is the team's own conversations.
  const isStaff = t => t.box === 'staff';
  const mine = () => threads().filter(t => !isStaff(t));
  const staffAll = () => threads().filter(isStaff);
  const reviewed = t => !!t.review && (S.reviewed[t.id] || 0) >= Date.parse(t.review.at);
  const forReview = t => isStaff(t) && !!t.review && !reviewed(t);
  const fresh = t => !!S.marked[t.id] || (S.seen[t.id] || 0) < t.messages.length;   // staff messages you have not opened
  const kindOf = t => t.kind || 'direct';
  const membersOf = t => (t.members && t.members.length ? t.members : [t.with]);
  const lastOf = t => t.messages[t.messages.length - 1] || null;
  const lastAt = t => (lastOf(t) || {}).at || t.updated || t.created;
  const byRecent = (a, b) => Date.parse(lastAt(b)) - Date.parse(lastAt(a));
  const archived = t => (t.id in S.archived ? !!S.archived[t.id] : t.state === 'archived');
  const unread = t => !archived(t) && (!!S.marked[t.id] || (!!t.unread && (S.seen[t.id] || 0) < t.messages.length));
  const openAq = id => { const q = ((W && W.queue) || []).find(x => x.id === id); return !!q && !q.decision && !['approved', 'rejected', 'done', 'withdrawn'].includes(q.state); };
  const decide = t => !archived(t) && (t.state === 'needs_you' || (!!t.aq && openAq(t.aq)));
  const pinned = t => !!S.pinned[t.id];
  const staffTitle = t => { const n = membersOf(t).map(id => nameOf(id)); return n.length > 1 ? `${n[0]} → ${n.slice(1).join(', ')}` : n[0] || 'Your team'; };
  const titleOf = t => isStaff(t) ? staffTitle(t) : kindOf(t) === 'department' ? `${deptName(t.dept)} · department` : kindOf(t) === 'group' ? membersOf(t).map(id => nameOf(id)).join(', ') : nameOf(t.with, t.with_name);
  const alsoOf = t => (t.joined || []).length ? ` · also ${t.joined.map(id => nameOf(id)).join(', ')}` : '';
  const subOf = t => isStaff(t) ? membersOf(t).map(id => posOf(id)).filter(Boolean).join(' · ')
    : kindOf(t) === 'direct' ? posOf(t.with, t.with_name) + alsoOf(t) : `${membersOf(t).length} people · ${kindOf(t) === 'department' ? 'the whole department' : 'a group'}`;
  const avatarOf = t => avatar(membersOf(t), isStaff(t) ? 'group' : kindOf(t), t.dept);

  const SECTIONS = [['all', 'All Messages'], ['unread', 'Unread'], ['direct', 'Direct Messages'], ['group', 'Group Conversations'],
    ['decide', 'Needs My Decision'], ['pinned', 'Pinned'], ['archived', 'Archived']];
  function inSection(t, sec) {
    if (sec === 'archived') return archived(t);
    if (archived(t)) return false;
    return sec === 'unread' ? unread(t) : sec === 'direct' ? kindOf(t) === 'direct' : sec === 'group' ? kindOf(t) !== 'direct'
      : sec === 'decide' ? decide(t) : sec === 'pinned' ? pinned(t) : true;
  }
  function matches(t, q) {
    const words = norm(q).split(/\s+/).filter(Boolean);
    if (!words.length) return true;
    const hay = norm([t.id, t.subject, titleOf(t), subOf(t), membersOf(t).map(id => fullOf(id)).join(' '),
      (t.depts || [t.dept]).filter(Boolean).map(c => `${c} ${deptName(c)}`).join(' '), (t.joined || []).map(id => fullOf(id)).join(' '),
      (t.origin || []).join(' '), t.review ? t.review.why : '',
      ...t.messages.map(m => `${fullOf(m.from, m.from_name)} ${m.body} ${m.context || ''} ${m.action || ''}`), ...(t.events || []).map(e => e.text)].join(' '));
    return words.every(w => hay.includes(w));
  }

  /* ---------- Your messages, until your Chief of Staff files them ---------- */
  const KINDS = [['message', 'Message'], ['question', 'Question'], ['task', 'Task'], ['update_request', 'Request an update']];
  const KIND_LABEL = { message: 'Message', question: 'Question', task: 'Task', update_request: 'Update request', reply: 'Reply', follow_up: 'Follow-up',
    delegate: 'Delegated', approve: 'Approval', reject: 'Rejection', revise: 'Revision request', update: 'Update', draft: 'Draft' };
  function newRef() {
    const d = new Date(), p = n => String(n).padStart(2, '0');
    const r = Array.from(crypto.getRandomValues(new Uint8Array(2)), b => b.toString(16).padStart(2, '0')).join('');
    return `M-${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}-${r}`;
  }
  function tidy() {   // a message leaves "Not delivered yet" only when the HQ's files hold it, matched by its reference
    const filed = new Map();
    threads().forEach(t => t.messages.forEach(m => { if (m.ref) filed.set(m.ref, t.id); }));
    const n = S.outbox.length;
    S.outbox = S.outbox.filter(o => {
      if (!filed.has(o.ref)) return true;
      if (st.open === 'new:' + o.ref) st.open = filed.get(o.ref);   // your new conversation is filed: show the real one
      return false;
    });
    if (S.outbox.length !== n) save();
  }
  const toLine = o => o.to.kind === 'department' ? `${deptName(o.to.dept)} department (everyone in department ${o.to.dept})` : o.to.ids.map(id => fullOf(id)).join(', ');
  function packet(o) {
    const lines = [`HQ Inbox · ${o.ref}`, `To: ${toLine(o)}${o.thread ? ` · in ${o.thread}` : ' · a new conversation'}`, `Type: ${KIND_LABEL[o.kind] || 'Message'}`];
    if (o.subject) lines.push(`Subject: ${o.subject}`);
    if ((o.atts || []).length) lines.push(`Attached in the HQ app: ${o.atts.map(a => a.name).join(', ')} (kept in 13_Human_Approval_Centre/Inbox/Attachments/${o.atts[0].id.split('/').slice(0, 2).join('/')})`);
    return lines.concat('', o.body).join('\n');
  }
  // In the AUTONUITY HQ app (not in a browser, not in the fictional test), Send files your message in the HQ at once: the
  // app checks it and runs the HQ's own tool (workforce.py inbox-post). It can file a message from you, and nothing else.
  const bridge = () => (!TEST && window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.hqInbox) || null;
  async function fileNow(filer, o) {
    try {
      const r = await filer.postMessage({ ref: o.ref, kind: o.kind, thread: o.thread || null, to: o.thread ? null : o.to,
        subject: o.thread ? '' : (o.subject || ''), body: o.body, attachments: (o.atts || []).map(a => a.id) });
      return r && r.ok ? { ok: true, thread: String(r.thread || '') } : { ok: false, error: String((r && r.error) || 'no answer from the app') };
    } catch (e) {
      return { ok: false, error: String((e && e.message) || e) };
    }
  }
  async function resend(o) {   // Send now: a message that is still waiting (sent before this upgrade, or filing failed)
    const filer = bridge();
    if (!filer || o.sending || o.filed) return;
    o.sending = true;
    delete o.failed;
    save();
    render({ pane: true });
    const r = await fileNow(filer, o);
    delete o.sending;
    if (r.ok) {
      o.filed = r.thread;
      save();
      render({ pane: true });
      UI.toast(`Delivered: filed in your HQ as ${r.thread}. ${NEXT()}`, 6500);
      if (window.HQTeam && window.HQTeam.reload) window.HQTeam.reload();
      return;
    }
    o.failed = r.error;
    save();
    render({ pane: true });
    UI.toast('It still could not be filed. Choose Copy, then paste it into AUTONUITY HQ in Claude.', 7000);
  }

  /* ---------- The Staff Inbox: sections and filters ---------- */
  const SSECTIONS = [['review', 'For Your Review'], ['all', 'All conversations']];
  const inStaffSection = (t, sec) => sec === 'review' ? forReview(t) : true;
  const passes = t => (!st.dept || (t.depts || [t.dept]).includes(st.dept)) && (!st.member || membersOf(t).includes(st.member));

  /* ---------- What you are looking at ---------- */
  const st = { box: 'mine', sec: 'all', ssec: '', dept: '', member: '', q: '', open: null, to: { mode: 'person', id: '', ids: [], dept: '' } };
  const visible = () => { const v = document.getElementById('view-inbox'); return !!v && !v.hidden && !document.hidden; };

  /* ---------- Badge, Today and the Team directory ---------- */
  function renderBadge() {
    const n = mine().filter(unread).length;
    $$('[data-inbox-unread]').forEach(el => { el.textContent = String(n); });
    $$('[data-inbox-badge]').forEach(el => { el.hidden = n === 0; });
  }
  function renderMini() {
    const host = $('[data-team-inbox-mini]');
    if (!host || !W) return;
    const list = mine().filter(t => decide(t) || unread(t)).sort((a, b) => decide(b) - decide(a) || byRecent(a, b)).slice(0, 4);
    host.innerHTML = list.length ? list.map(t => {
      const m = lastOf(t) || {}, p = gist(m);
      return `<li class="row">${avatarOf(t)}<span class="row-body"><a class="row-t ib-link" href="#inbox" data-ib-open="${esc(t.id)}">${esc(titleOf(t))}: ${esc(t.subject)}</a>
        <span class="row-m">${esc(p.slice(0, 140))}${p.length > 140 ? '…' : ''} · ${esc(when(m.at))}</span></span>${decide(t) ? pill('awaiting_founder', 'Needs you') : ''}</li>`;
    }).join('') : '<li class="empty">Nothing unread. Your team writes here when it needs you.</li>';
  }
  function renderDirectory() {
    const host = $('[data-team-directory]');
    if (!host || !W) return;
    host.innerHTML = team().map(r => `<li class="ib-dir-i">${avatar([r.id], 'direct')}<span class="ib-dir-b"><b>${esc(r.name || r.title)}</b><span>${esc(r.name ? r.title : '')}</span>
      <span class="ib-dir-d">${esc(r.dept)} · ${esc(deptName(r.dept))}${r.paused ? ' · paused' : ''}</span></span>
      <button class="btn" type="button" data-ib-msg="${esc(r.id)}">Message</button></li>`).join('');
  }

  /* ---------- The Inbox ---------- */
  function frame(host) {
    if (host.dataset.ready) return;
    host.dataset.ready = '1';
    host.innerHTML = `<div class="ib-boxes" role="tablist" aria-label="Your two inboxes" data-ib-boxes></div>
      <p class="ib-box-l" data-ib-box-l></p>
      <div class="ib-bar">
        <div class="ib-secs" role="group" aria-label="Inbox sections" data-ib-secs></div>
        <div class="ib-tools"><span class="ib-filters" data-ib-filters></span><label class="vh" for="ib-q">Search messages by name, position or keyword</label>
          <input id="ib-q" type="search" placeholder="Search by name, position or keyword" autocomplete="off" data-ib-q>
          <button class="btn btn-primary" type="button" data-ib-new>${PLUS}<span>New conversation</span></button></div></div>
      <p class="ib-sum" data-ib-sum></p>
      <div class="ib-main"><section class="glass ib-list" aria-label="Conversations"><ul class="ib-rows" data-ib-list></ul></section>
        <section class="glass ib-pane" aria-label="Conversation" data-ib-pane></section></div>
      <p class="ib-foot" data-ib-foot></p>`;
  }
  function renderBoxes() {   // 01 My Inbox · 02 Staff Inbox, and what changes with them
    const host = $('[data-ib-boxes]');
    if (!host) return;
    const u = mine().filter(unread).length, r = staffAll().filter(forReview).length;
    host.innerHTML = [['mine', '01', 'My Inbox', u, `${u} unread`], ['staff', '02', 'Staff Inbox', r, `${r} for your review`]].map(([k, n, l, c, v]) =>
      `<button class="ib-box" type="button" role="tab" data-ib-box="${k}" aria-selected="${st.box === k}"><span class="ib-box-k">${n}</span>${esc(l)}${c ? `<span class="ib-n">${c}</span><span class="vh"> · ${esc(v)}</span>` : ''}</button>`).join('');
    const line = $('[data-ib-box-l]');
    if (line) line.textContent = st.box === 'staff'
      ? 'Your team, working with one another: questions, hand-offs and answers. Nothing here needs you. Step in whenever you like.'
      : 'You and your team: decisions, approvals, important updates and anything that needs you.';
    const nw = $('[data-ib-new]');
    if (nw) nw.hidden = st.box === 'staff';
    const f = $('[data-ib-filters]');
    if (f) {
      if (st.box !== 'staff') f.innerHTML = '';
      else {
        const ds = [...new Set(staffAll().flatMap(t => t.depts || [t.dept]).filter(Boolean))].sort();
        const ms = [...new Set(staffAll().flatMap(membersOf))].filter(id => role(id)).sort((a, b) => nameOf(a).localeCompare(nameOf(b)));
        if (st.dept && !ds.includes(st.dept)) st.dept = '';
        if (st.member && !ms.includes(st.member)) st.member = '';
        f.innerHTML = `<label class="vh" for="ib-fd">Department</label><select id="ib-fd" data-ib-fdept><option value="">All departments</option>${ds.map(c => `<option value="${esc(c)}"${c === st.dept ? ' selected' : ''}>${esc(c)} · ${esc(deptName(c))}</option>`).join('')}</select>
          <label class="vh" for="ib-fm">Person</label><select id="ib-fm" data-ib-fmember><option value="">Everyone</option>${ms.map(id => `<option value="${esc(id)}"${id === st.member ? ' selected' : ''}>${esc(fullOf(id))}</option>`).join('')}</select>`;
      }
    }
    const foot = $('[data-ib-foot]');
    if (foot) foot.innerHTML = st.box === 'staff'
      ? 'Staff Inbox: each message was written by that team member’s own automatic run, reading only the HQ files they may read. Lines marked <b>HQ</b> say what happened. Nothing here sends, approves or decides anything. Review and read marks are saved only on this Mac.'
      : 'Team only: business email stays separate, with Zayla (Inbox Agent), once a mailbox is connected. Pins, read marks, archiving and drafts are saved only in this browser on this Mac.';
  }
  function renderBar() {
    const host = $('[data-ib-secs]');
    if (!host) return;
    if (st.box === 'staff') {
      const all = staffAll(), r = all.filter(forReview).length;
      if (!st.ssec) st.ssec = r ? 'review' : 'all';
      host.innerHTML = SSECTIONS.map(([k, l]) => `<button class="ib-sec${k === 'review' && r ? ' is-decide' : ''}" type="button" data-ib-sec="${k}" aria-pressed="${st.ssec === k}">${esc(l)}<span class="ib-n">${k === 'review' ? r : all.length}</span></button>`).join('');
      const sum = $('[data-ib-sum]'), s2 = W && W.auto_reply && W.auto_reply.staff, w = working();
      if (sum) sum.textContent = [all.length ? `${all.length} conversation${all.length === 1 ? '' : 's'} between team members` : 'No conversations between team members yet',
        r ? `${r} for your review` : 'nothing for your review', w && w.staff ? `${nameOf(w.staff_by || w.by)} is writing now` : '',
        s2 ? (s2.enabled ? `team runs today: ${s2.today} of ${s2.limit}` : 'automatic team runs are switched off') : ''].filter(Boolean).join(' · ') + '.';
      return;
    }
    const c = {};
    SECTIONS.forEach(([k]) => { c[k] = mine().filter(t => inSection(t, k)).length; });
    host.innerHTML = SECTIONS.map(([k, l]) => `<button class="ib-sec${k === 'decide' && c[k] ? ' is-decide' : ''}" type="button" data-ib-sec="${k}" aria-pressed="${st.sec === k}">${esc(l)}<span class="ib-n">${c[k]}</span></button>`).join('');
    const sum = $('[data-ib-sum]');
    if (sum) {
      const u = mine().filter(unread).length, d = mine().filter(decide).length, p = S.outbox.filter(o => !o.filed && !o.sending).length;
      sum.textContent = [d ? `${d} need${d === 1 ? 's' : ''} your decision` : 'Nothing needs your decision', `${u} unread`,
        p ? `${p} of your messages not delivered yet` : ''].filter(Boolean).join(' · ') + '.';
    }
  }
  function rowHtml(t) {
    const m = lastOf(t) || {}, p = gist(m), u = unread(t), d = decide(t);
    const who = m.from === 'founder' ? 'You: ' : kindOf(t) !== 'direct' && m.from ? `${nameOf(m.from, m.from_name)}: ` : '';
    return `<li><button class="ib-row${u ? ' is-unread' : ''}" type="button" data-ib-open="${esc(t.id)}"${st.open === t.id ? ' aria-current="true"' : ''}>
      ${avatarOf(t)}<span class="ib-row-b"><span class="ib-row-top"><b class="ib-who">${esc(titleOf(t))}</b><time class="ib-time" datetime="${esc(lastAt(t))}">${esc(short(lastAt(t)))}</time></span>
      <span class="ib-pos">${esc(subOf(t))}</span>
      <span class="ib-subj">${u ? '<span class="ib-dot" aria-hidden="true"></span><span class="vh">Unread: </span>' : ''}${esc(t.subject || 'No subject')}</span>
      <span class="ib-prev">${esc(who + p.slice(0, 180))}</span>
      ${d || pinned(t) || t.test ? `<span class="ib-flags">${d ? pill('awaiting_founder', 'Needs you') : ''}${pinned(t) ? `<span class="ib-pin">${PIN}<span>Pinned</span></span>` : ''}${t.test ? '<span class="tag">Fictional test</span>' : ''}</span>` : ''}
      </span></button></li>`;
  }
  function pendingRowHtml(o) {
    const id = 'new:' + o.ref;
    return `<li><button class="ib-row is-pending" type="button" data-ib-open="${esc(id)}"${st.open === id ? ' aria-current="true"' : ''}>
      ${avatar(o.to.ids, o.to.kind, o.to.dept)}<span class="ib-row-b"><span class="ib-row-top"><b class="ib-who">${esc(o.to.kind === 'department' ? `${deptName(o.to.dept)} · department` : o.to.ids.map(x => nameOf(x)).join(', '))}</b><time class="ib-time" datetime="${esc(o.at)}">${esc(short(o.at))}</time></span>
      <span class="ib-subj">${esc(o.subject || 'No subject')}</span><span class="ib-prev">You: ${esc(plain(o.body).slice(0, 180))}</span>
      <span class="ib-flags">${o.filed ? pill('done', 'Delivered') : o.sending ? pill('in_progress', 'Sending…') : pill('scheduled', 'Not delivered yet')}</span></span></button></li>`;
  }
  function staffRowHtml(t) {
    const m = lastOf(t) || {}, p = gist(m), n = fresh(t), rv = forReview(t), by = writing(t), you = t.messages.some(x => x.from === 'founder');
    const who = m.from ? `${m.from === 'founder' ? 'You' : nameOf(m.from, m.from_name)}: ` : '';
    return `<li><button class="ib-row${n ? ' is-unread' : ''}" type="button" data-ib-open="${esc(t.id)}"${st.open === t.id ? ' aria-current="true"' : ''}>
      ${avatarOf(t)}<span class="ib-row-b"><span class="ib-row-top"><b class="ib-who">${esc(titleOf(t))}</b><time class="ib-time" datetime="${esc(lastAt(t))}">${esc(short(lastAt(t)))}</time></span>
      <span class="ib-pos">${esc(subOf(t))}</span>
      <span class="ib-subj">${n ? '<span class="ib-dot" aria-hidden="true"></span><span class="vh">New: </span>' : ''}${esc(t.subject || 'No subject')}</span>
      <span class="ib-prev">${esc(who + p.slice(0, 180))}</span>
      ${rv || by || you || t.test ? `<span class="ib-flags">${rv ? pill('attention', 'For your review', t.review.why) : ''}${by ? pill('in_progress', `${nameOf(by)} is writing…`) : ''}${you ? '<span class="tag">You wrote here</span>' : ''}${t.test ? '<span class="tag">Fictional test</span>' : ''}</span>` : ''}
      </span></button></li>`;
  }
  function renderList() {
    const host = $('[data-ib-list]');
    if (!host) return;
    if (st.box === 'staff') {
      const list = staffAll().filter(t => inStaffSection(t, st.ssec || 'all') && passes(t) && matches(t, st.q)).sort((a, b) => forReview(b) - forReview(a) || byRecent(a, b));
      host.innerHTML = list.map(staffRowHtml).join('') || `<li class="empty">${esc(st.q || st.dept || st.member ? 'Nothing matches. Try another word, department or person.'
        : st.ssec === 'review' ? 'Nothing for your review. Your team flags a conversation here when you may want to look.'
        : 'No conversations between team members yet. When one asks another for help, it shows here.')}</li>`;
      return;
    }
    const list = mine().filter(t => inSection(t, st.sec) && matches(t, st.q))
      .sort((a, b) => (['all', 'unread'].includes(st.sec) ? pinned(b) - pinned(a) : 0) || byRecent(a, b));
    const pend = st.q ? [] : S.outbox.filter(o => !o.thread && (st.sec === 'all' || (st.sec === 'direct' && o.to.kind === 'direct') || (st.sec === 'group' && o.to.kind !== 'direct')));
    const empty = { all: 'No conversations yet. Start one with New conversation.', unread: 'Nothing unread. You are up to date.', direct: 'No direct messages yet.',
      group: 'No group or department conversations yet. Start one with New conversation.', decide: 'Nothing needs your decision right now.',
      pinned: 'Nothing pinned. Open a conversation and choose Pin to keep it at the top.', archived: 'Nothing archived. Archiving hides a conversation and keeps all of its history.' };
    host.innerHTML = pend.map(pendingRowHtml).join('') + list.map(rowHtml).join('') ||
      `<li class="empty">${esc(st.q ? `Nothing matches “${st.q}”. Try a name, a position or another word.` : empty[st.sec])}</li>`;
  }
  function msgHtml(m, live, t, i) {   // live: the newest message in the conversation, from your team, not yet answered
    const you = m.from === 'founder', p = parts(m), mk = `${t ? t.id : ''}#${m.n || i}`;
    const to = (m.to || []).length ? `<span class="ib-msg-to">→ ${esc(m.to.map(x => x === 'founder' ? 'you' : nameOf(x)).join(', '))}</span>` : '';
    return `<article class="ib-msg${you ? ' is-you' : ''}">${avatar([m.from], 'direct')}<div class="ib-msg-b">
      <p class="ib-msg-h"><b>${esc(nameOf(m.from, m.from_name))}</b>${you ? '' : `<span>${esc(posOf(m.from, m.from_name))}</span>`}${to}<time datetime="${esc(m.at)}">${esc(when(m.at))}</time>${m.kind && m.kind !== 'message' ? `<span class="ib-kind">${esc(KIND_LABEL[m.kind] || m.kind)}</span>` : ''}</p>
      ${m.context ? `<p class="ib-k"><b>Context:</b> ${esc(m.context)}</p>` : ''}${m.for_review ? `<p class="ib-k"><b>For your review:</b> ${esc(m.for_review)}</p>` : ''}${m.action ? `<p class="ib-k"><b>Action needed:</b> ${esc(m.action)}</p>` : ''}
      <div class="ib-text">${md(p.text)}</div>${attsHtml(m.attachments, true)}${live && p.opts.length ? optsHtml(p, t) : ''}${(m.links || []).length ? `<p class="ib-k">${m.links.map(l => `<a href="${esc(l)}">${esc(LINK_LABEL[l] || l.split('/').pop())}</a>`).join(' · ')}</p>` : ''}${p.more ? `<details class="ib-more" data-ib-more="${esc(mk)}"${openMore.has(mk) ? ' open' : ''}><summary>View Details</summary><div class="ib-text">${md(p.more)}</div></details>` : ''}</div></article>`;
  }
  function optsHtml(p, t) {
    const aq = t && t.aq && openAq(t.aq);
    return `<div class="ib-opts" role="group" aria-label="Quick answers" data-ib-thread="${esc(t ? t.id : '')}">${p.opts.map(o =>
      `<button class="btn ib-opt${SHOWS.test(o) && p.more ? ' is-see' : ''}" type="button" data-ib-opt="${esc(o)}">${esc(o)}</button>`).join('')}</div>`
      + (aq ? '<p class="ib-opt-note">A button sends your answer as a message. Your approval is given with Approve, below.</p>' : '');
  }
  function pendingMsgHtml(o) {
    return `<article class="ib-msg is-you is-pending">${avatar(['founder'], 'direct')}<div class="ib-msg-b">
      <p class="ib-msg-h"><b>You</b><time datetime="${esc(o.at)}">${esc(when(o.at))}</time><span class="ib-kind">${esc(KIND_LABEL[o.kind] || 'Message')}</span></p>
      <div class="ib-text">${md(o.body)}</div>${(o.atts || []).length ? `<p class="ib-k">${CLIP} Attached: ${esc(o.atts.map(a => a.name).join(', '))}</p>` : ''}
      ${o.filed ? `<p class="ib-pending"><b>Delivered.</b> Filed in your HQ as ${esc(o.filed)}. ${esc(NEXT())}</p>`
        : o.sending ? '<p class="ib-pending"><b>Sending…</b> Filing it in your HQ.</p>'
        : `<p class="ib-pending"><b>Not delivered yet.</b> ${o.failed ? `The HQ app could not file it (${esc(o.failed)}). ${o.copied ? 'It was copied for your Chief of Staff instead.' : 'Copy it for your Chief of Staff.'}` : 'It was copied for your Chief of Staff.'} ${bridge() ? 'Choose Send now to file it in your HQ, or paste' : 'Paste'} it into AUTONUITY HQ in Claude; it shows as delivered once it is filed here.</p>
      <div class="tm-actions">${bridge() ? `<button class="btn btn-primary" type="button" data-ib-resend="${esc(o.ref)}"><span>Send now</span></button>` : ''}<button class="btn" type="button" data-ib-again="${esc(o.ref)}">${COPY}<span>${o.failed && !o.copied ? 'Copy' : 'Copy again'}</span></button><button class="btn btn-ghost" type="button" data-ib-drop="${esc(o.ref)}">Remove</button></div>`}</div></article>`;
  }
  function evHtml(e) {   // a line from the HQ itself: what happened, from no one
    const links = (e.links || []).map(id => threads().some(x => x.id === id) ? `<a href="#inbox" data-ib-open="${esc(id)}">${esc(id)}</a>` : `<span>${esc(id)}</span>`).join(' · ');
    return `<p class="ib-ev"><span class="ib-ev-k">HQ</span><time datetime="${esc(e.at)}">${esc(when(e.at))}</time><span>${esc(e.text)}</span>${links ? `<span class="ib-ev-l">${links}</span>` : ''}</p>`;
  }
  function timeline(t, liveAt) {   // the messages, with the HQ's lines where they happened
    const ev = {};
    (t.events || []).forEach(e => { const k = e.after || 0; (ev[k] = ev[k] || []).push(e); });
    return (ev[0] || []).map(evHtml).join('') + t.messages.map((m, i, all) => msgHtml(m, liveAt(m, i, all), t, i) + (ev[m.n] || []).map(evHtml).join('')).join('');
  }
  function composeHtml(key, label, aq, staff) {
    const dr = S.drafts[key] || {}, kind = dr.kind || 'message';
    return `<div class="ib-compose" data-ib-key="${esc(key)}">
      <fieldset class="ib-types"><legend class="vh">What kind of message</legend>${KINDS.map(([k, l]) => `<label class="ib-type"><input type="radio" name="ib-k-${esc(key)}" value="${k}"${k === kind ? ' checked' : ''}><span>${esc(l)}</span></label>`).join('')}</fieldset>
      <label class="vh" for="ib-c-${esc(key)}">Your message to ${esc(label)}</label>
      <textarea id="ib-c-${esc(key)}" rows="4" placeholder="Write to ${esc(label)}…" data-ib-text>${esc(dr.text || '')}</textarea>
      ${attsHtml(dr.atts, false)}
      <div class="tm-actions"><button class="btn btn-primary" type="button" data-ib-send>${COPY}<span>Send</span></button>
        ${bridge() ? `<button class="btn btn-ghost" type="button" data-ib-attach>${CLIP}<span>Attach</span></button>` : ''}
        ${aq && window.HQDecide && window.HQDecide.inApp() ? '<a class="btn" href="#approvals">Decide in Approvals</a>'
          : aq ? '<button class="btn" type="button" data-ib-approve>Approve</button><button class="btn" type="button" data-ib-revise>Ask for edits</button><button class="btn btn-ghost" type="button" data-ib-reject>Reject</button>' : ''}
        <span class="ib-saved" data-ib-saved aria-live="polite">${dr.text ? 'Draft saved on this Mac' : ''}</span></div>
      <p class="ib-note">${staff ? `${bridge() ? 'Send files your words in this conversation at once.' : 'Send copies your words for your Chief of Staff.'} ${autoOn() ? 'The person you name answers here, usually within a few minutes; otherwise the last one to write.' : 'Your Chief of Staff runs the team member at your next HQ conversation in Claude.'}` : bridge() && autoOn() ? 'Send files your words in this HQ at once. A reply usually comes in this conversation within a few minutes.' : bridge() ? `Send files your words in this HQ at once. Your Chief of Staff reads them at the start of your next HQ conversation in Claude, ${esc(label === 'your team' ? 'the agents run' : label + ' runs')}, and the reply appears in this conversation.` : `Send copies your words for your Chief of Staff. Paste them into AUTONUITY HQ in Claude: they are filed here in your words, ${esc(label === 'your team' ? 'the agents run' : label + ' runs')}, and the reply appears in this conversation.`} Nothing leaves the HQ.${aq ? ' Approve, Edits and Reject copy your decision for Claude: decisions are made there, in your own words.' : ''}</p></div>`;
  }
  function stateLine(t) {
    const m = lastOf(t);
    if (!m) return '';
    const ask = !isStaff(t) && asking(t);
    if (ask) return `<p class="ib-state"><b>${esc(nameOf(ask[0]))} asked ${esc(nameOf(ask[1]))} in the Staff Inbox</b> (<a href="#inbox" data-ib-open="${esc(ask[2])}">${esc(ask[2])}</a>). ${esc(nameOf(ask[1]))} is answering; the reply comes here.</p>`;
    if (m.from === 'founder' && t.state === 'queued') {
      const by = writing(t);
      return `<p class="ib-state">Your message is filed in the HQ (${esc(when(m.at))}). ${by ? `<b>${esc(nameOf(by))} is writing a reply.</b> It usually takes a few minutes.`
        : `Waiting for ${esc(kindOf(t) === 'direct' ? nameOf(t.with, t.with_name) : 'your team')} to reply.${autoOn() ? ' A reply usually comes here within a few minutes.' : ''}`}</p>`;
    }
    if (t.state === 'needs_you') {
      const p = parts(m);
      return `<p class="ib-state">This needs your decision. ${p.opts.length ? 'Choose an answer above, or reply in your own words.'
        : p.more ? 'It is in View Details above. Reply here in your own words.' : 'Reply here in your own words.'}</p>`;
    }
    if (t.state === 'blocked') return '<p class="ib-state">Blocked. Your Chief of Staff says why in the conversation.</p>';
    return '';
  }
  function staffThreadHtml(t) {
    const label = membersOf(t).map(id => nameOf(id)).join(' and ');
    const org = (t.origin || []).map(id => threads().some(x => x.id === id) ? `<a href="#inbox" data-ib-open="${esc(id)}">${esc(id)}</a>` : esc(id)).join(' · ');
    return `<header class="ib-head"><button class="btn btn-ghost ib-back" type="button" data-ib-back>${BACK}<span>All conversations</span></button>
      <div class="ib-head-who">${avatarOf(t)}<div><h2>${esc(titleOf(t))}</h2><p class="ib-head-m">${esc(membersOf(t).map(id => fullOf(id)).join(' · '))}</p></div></div>
      <p class="ib-head-s"><b>${esc(t.subject || 'No subject')}</b> · ${esc(t.id)} · Staff Inbox · ${t.messages.length} message${t.messages.length === 1 ? '' : 's'}${org ? ` · from ${org}` : ''}${t.test ? ' · <span class="tag">Fictional test</span>' : ''}</p>
      <div class="ib-head-acts">${t.review ? `<button class="btn btn-ghost" type="button" data-ib-reviewed="${esc(t.id)}" aria-pressed="${reviewed(t)}">${reviewed(t) ? 'Reviewed' : 'Mark reviewed'}</button>` : ''}<button class="btn btn-ghost" type="button" data-ib-unread="${esc(t.id)}">Mark unread</button></div></header>
      ${t.review ? `<p class="ib-review"><b>For your review.</b> ${esc(t.review.why)} <span>${esc(nameOf(t.review.by))}, ${esc(when(t.review.at))}</span></p>` : ''}
      <div class="ib-msgs">${timeline(t, (m, i, all) => i === all.length - 1 && m.from !== 'founder' && (m.to || []).includes('founder') && !S.outbox.some(o => o.thread === t.id))}${S.outbox.filter(o => o.thread === t.id).map(pendingMsgHtml).join('')}</div>
      ${stateLine(t)}${composeHtml(t.id, label, null, true)}`;
  }
  function threadHtml(t) {
    if (isStaff(t)) return staffThreadHtml(t);
    const d = kindOf(t) === 'direct', r = d ? role(t.with) : null, label = d ? nameOf(t.with, t.with_name) : kindOf(t) === 'department' ? `the ${deptName(t.dept)} department` : 'the group';
    return `<header class="ib-head"><button class="btn btn-ghost ib-back" type="button" data-ib-back>${BACK}<span>All conversations</span></button>
      <div class="ib-head-who">${avatarOf(t)}<div><h2>${esc(titleOf(t))}</h2><p class="ib-head-m">${esc(subOf(t))}${d ? '' : ` · ${esc(membersOf(t).map(id => fullOf(id)).join(' · '))}`}</p></div></div>
      <p class="ib-head-s"><b>${esc(t.subject || 'No subject')}</b> · ${esc(t.id)} · ${t.messages.length} message${t.messages.length === 1 ? '' : 's'}${t.test ? ' · <span class="tag">Fictional test</span>' : ''}</p>
      <div class="ib-head-acts"><button class="btn btn-ghost" type="button" data-ib-pin="${esc(t.id)}" aria-pressed="${pinned(t)}">${PIN}<span>${pinned(t) ? 'Unpin' : 'Pin'}</span></button>
        <button class="btn btn-ghost" type="button" data-ib-unread="${esc(t.id)}">Mark unread</button>
        <button class="btn btn-ghost" type="button" data-ib-archive="${esc(t.id)}">${archived(t) ? 'Unarchive' : 'Archive'}</button>
        ${r ? `<a class="btn btn-ghost" href="#team" data-ib-profile="${esc(r.id)}">Profile</a>` : ''}${r && r.card ? `<a class="btn btn-ghost" href="${esc(r.card)}">Job card</a>` : ''}</div></header>
      <div class="ib-msgs">${timeline(t, (m, i, all) => i === all.length - 1 && m.from !== 'founder' && !archived(t) && !S.outbox.some(o => o.thread === t.id))}${S.outbox.filter(o => o.thread === t.id).map(pendingMsgHtml).join('')}</div>
      ${stateLine(t)}${composeHtml(t.id, label, t.aq && openAq(t.aq) ? t.aq : null)}`;
  }
  function newHtml() {
    const to = st.to, people = team(), dr = S.drafts.new || {};
    if (!to.id || !role(to.id)) to.id = (people[0] || {}).id || '';
    if (!to.dept || !deptTeam(to.dept).length) to.dept = (depts()[0] || {}).code || '';
    const modes = [['person', 'One person'], ['group', 'A group'], ['dept', 'A whole department']];
    const pick = to.mode === 'person'
      ? `<label for="ib-to-1">To</label><select id="ib-to-1" data-ib-to>${people.map(r => `<option value="${esc(r.id)}"${r.id === to.id ? ' selected' : ''}>${esc(fullOf(r.id))}</option>`).join('')}</select>`
      : to.mode === 'group'
        ? `<p class="ib-to-l">Choose two or more people</p><div class="ib-pick">${people.map(r => `<label class="ib-pick-i"><input type="checkbox" value="${esc(r.id)}" data-ib-member${to.ids.includes(r.id) ? ' checked' : ''}><span><b>${esc(nameOf(r.id))}</b> ${esc(posOf(r.id))}</span></label>`).join('')}</div>`
        : `<label for="ib-to-d">Department</label><select id="ib-to-d" data-ib-dept>${depts().map(x => `<option value="${esc(x.code)}"${x.code === to.dept ? ' selected' : ''}>${esc(x.code)} · ${esc(x.name)}: ${esc(deptTeam(x.code).map(r => nameOf(r.id)).join(', '))}</option>`).join('')}</select>`;
    return `<header class="ib-head"><button class="btn btn-ghost ib-back" type="button" data-ib-back>${BACK}<span>All conversations</span></button>
      <div class="ib-head-who"><span class="ib-av is-you" aria-hidden="true">${PLUS}</span><div><h2>New conversation</h2><p class="ib-head-m">With one person, a group or a whole department</p></div></div></header>
      <fieldset class="ib-modes"><legend class="vh">Who it is with</legend>${modes.map(([k, l]) => `<label class="ib-type"><input type="radio" name="ib-mode" value="${k}" data-ib-mode${to.mode === k ? ' checked' : ''}><span>${esc(l)}</span></label>`).join('')}</fieldset>
      <div class="ib-to">${pick}<label for="ib-sub">Subject</label><input id="ib-sub" type="text" maxlength="120" placeholder="What it is about" data-ib-sub value="${esc(dr.subject || '')}"></div>
      ${composeHtml('new', 'your team', null)}`;
  }
  function personNewHtml(id) {   // a first conversation with one person, opened from their profile or the directory
    const r = role(id), dr = S.drafts['to:' + id] || {};
    return `<header class="ib-head"><button class="btn btn-ghost ib-back" type="button" data-ib-back>${BACK}<span>All conversations</span></button>
      <div class="ib-head-who">${avatar([id], 'direct')}<div><h2>${esc(nameOf(id))}</h2><p class="ib-head-m">${esc(posOf(id))} · a new conversation</p></div></div>
      <div class="ib-head-acts"><a class="btn btn-ghost" href="#team" data-ib-profile="${esc(id)}">Profile</a>${r.card ? `<a class="btn btn-ghost" href="${esc(r.card)}">Job card</a>` : ''}</div></header>
      <div class="ib-to"><label for="ib-sub">Subject</label><input id="ib-sub" type="text" maxlength="120" placeholder="What it is about" data-ib-sub value="${esc(dr.subject || '')}"></div>
      ${composeHtml('to:' + id, nameOf(id), null)}`;
  }
  function pendingPaneHtml(o) {
    return `<header class="ib-head"><button class="btn btn-ghost ib-back" type="button" data-ib-back>${BACK}<span>All conversations</span></button>
      <div class="ib-head-who">${avatar(o.to.ids, o.to.kind, o.to.dept)}<div><h2>${esc(o.to.kind === 'department' ? `${deptName(o.to.dept)} · department` : o.to.ids.map(x => nameOf(x)).join(', '))}</h2>
      <p class="ib-head-m">${esc(toLine(o))}</p></div></div><p class="ib-head-s"><b>${esc(o.subject || 'No subject')}</b> · a new conversation</p></header>
      <div class="ib-msgs">${pendingMsgHtml(o)}</div>`;
  }
  function emptyPaneHtml() {
    if (st.box === 'staff') {
      const r = staffAll().filter(forReview).length;
      return `<div class="ib-empty"><h2>Your team, with one another</h2><p>Choose a conversation to read it. Nothing here needs you; write in one whenever you want to step in.</p>
        ${r ? `<div class="tm-actions"><button class="btn" type="button" data-ib-sec="review">For Your Review · ${r}</button></div>` : ''}</div>`;
    }
    const d = mine().filter(decide).length;
    return `<div class="ib-empty"><h2>Choose a conversation</h2><p>Or start a new one with one person, a group or a whole department.</p>
      <div class="tm-actions">${d ? `<button class="btn" type="button" data-ib-sec="decide">Needs My Decision · ${d}</button>` : ''}<button class="btn btn-primary" type="button" data-ib-new>${PLUS}<span>New conversation</span></button></div></div>`;
  }
  function renderPane() {
    const host = $('[data-ib-pane]');
    if (!host) return;
    const box = host.closest('.ib');
    let html = null;
    if (st.open === 'new') html = newHtml();
    else if (st.open && st.open.startsWith('new:')) { const o = S.outbox.find(x => 'new:' + x.ref === st.open); if (o) html = pendingPaneHtml(o); }
    else if (st.open && st.open.startsWith('to:')) { const id = st.open.slice(3); if (reachable(role(id))) html = personNewHtml(id); }
    else if (st.open) {
      const t = threads().find(x => x.id === st.open);
      if (t) {
        if (visible() && ((S.seen[t.id] || 0) < t.messages.length || S.marked[t.id])) { S.seen[t.id] = t.messages.length; delete S.marked[t.id]; save(); }
        html = threadHtml(t);
      }
    }
    if (html === null) { st.open = null; html = emptyPaneHtml(); }
    box.classList.toggle('is-reading', st.open !== null);
    host.innerHTML = html;
    const msgs = $('.ib-msgs', host);
    if (msgs && msgs.lastElementChild && host._last !== st.open) { host._last = st.open; msgs.lastElementChild.scrollIntoView({ block: 'nearest' }); }
  }
  function renderNames() {   // a name written into the page (data-role-name) always shows the registry's current name
    $$('[data-role-name]').forEach(el => { const r = role(el.dataset.roleName); if (r && r.name && el.textContent !== r.name) el.textContent = r.name; });
  }
  function render(opts = {}) {
    renderNames(); renderDirectory();
    const host = $('[data-inbox]');
    if (host && !W) host.innerHTML = '<p class="empty">Your team’s messages did not load. Ask your Chief of Staff to refresh the HQ.</p>';
    if (host && W) {
      frame(host);
      renderBoxes();
      const pane = $('[data-ib-pane]');
      const typing = pane && pane.contains(document.activeElement) && /^(TEXTAREA|INPUT|SELECT)$/.test(document.activeElement.tagName);
      if (!typing || opts.pane) renderPane();   // the pane first: opening a conversation marks it read
      renderBar(); renderList();
    }
    renderBadge(); renderMini();
  }

  /* ---------- Doing things ---------- */
  function open(id) {
    st.open = id;
    const t = threads().find(x => x.id === id);
    if (t) { S.seen[t.id] = t.messages.length; delete S.marked[t.id]; st.box = S.box = isStaff(t) ? 'staff' : 'mine'; save(); }
    render({ pane: true });
    if (location.hash === '#inbox') {
      const pane = $('[data-ib-pane]');
      if (pane && matchMedia('(max-width:1000px)').matches) pane.scrollIntoView({ block: 'start' });
    }
  }
  function openWith(id, opt = {}) {   // the Message button on a profile or in the directory
    const r = role(id);
    if (!reachable(r)) return;
    const list = threads().filter(t => kindOf(t) === 'direct' && t.with === id).sort(byRecent);
    let key;
    if (list.length) {
      key = list[0].id; st.open = key; S.seen[key] = list[0].messages.length; delete S.marked[key];
      if (archived(list[0])) S.archived[key] = false;   // messaging someone brings your conversation back from Archived
    } else { key = 'to:' + id; st.open = key; }
    if (opt.text || opt.kind) {
      const dr = S.drafts[key] || {};
      S.drafts[key] = { ...dr, text: [dr.text, opt.text].filter(Boolean).join('\n\n'), kind: opt.kind || dr.kind || 'message' };
    }
    save();
    if (opt.text) UI.toast(`Your words are in your conversation with ${nameOf(id)}. Check them, then choose Send.`, 5000);
    st.sec = 'all'; st.q = '';
    const q = $('[data-ib-q]'); if (q) q.value = '';
    if (location.hash !== '#inbox') location.hash = '#inbox';
    render({ pane: true });
    setTimeout(() => { const ta = $('[data-ib-pane] [data-ib-text]'); if (ta) ta.focus({ preventScroll: true }); }, 220);
  }
  async function attach(box) {   // in the HQ app only: you pick the files; the app copies them into the HQ, privately
    const filer = bridge();
    if (!filer) return;
    keepDraft(box);
    const key = box.dataset.ibKey, dr = S.drafts[key] || (S.drafts[key] = {});
    dr.atts = dr.atts || [];
    if (dr.atts.length >= 5) { UI.toast('Up to 5 attachments in one message.'); return; }
    dr.ref = dr.ref || newRef();
    let r;
    try { r = await filer.postMessage({ action: 'attach', ref: dr.ref }); } catch (e) { r = { ok: false, error: String((e && e.message) || e) }; }
    if (!r || !r.ok) { if (r && r.error) UI.toast(`Not attached: ${r.error}`, 8000); return; }
    (r.files || []).forEach(f => { if (dr.atts.length < 5) dr.atts.push({ id: String(f.id), name: String(f.name), size: Number(f.size) || 0, text: !!f.text }); });
    S.drafts[key] = dr;
    save();
    render({ pane: true });
    if ((r.refused || []).length) UI.toast(`Not attached: ${r.refused.join(' ')}`, 9000);
    else if ((r.files || []).length) UI.toast(`Attached ${r.files.length === 1 ? r.files[0].name : `${r.files.length} files`}. It goes with your message when you press Send.`);
  }
  async function sendFrom(box, pick) {   // pick: an answer you clicked, sent as a message; your draft stays in the box
    const key = box.dataset.ibKey, ta = $('[data-ib-text]', box), body = pick ? String(pick).trim() : ta ? ta.value.trim() : '';
    const kind = pick ? 'message' : ($('input[type=radio]:checked', box) || {}).value || 'message';
    if (!body) { UI.toast('Write your message first.'); if (ta) ta.focus(); return; }
    let o;
    if (key === 'new') {
      const m = st.to.mode, sub = ($('[data-ib-sub]') || {}).value || '';
      if (m === 'person') {
        const id = ($('[data-ib-to]') || {}).value || st.to.id;
        if (!reachable(role(id))) { UI.toast('Choose who it is for.'); return; }
        o = { to: { kind: 'direct', ids: [id] } };
      } else if (m === 'group') {
        const ids = $$('[data-ib-member]:checked').map(x => x.value).filter(x => reachable(role(x)));
        if (ids.length < 2) { UI.toast('Choose at least two people for a group.'); return; }
        o = { to: { kind: 'group', ids } };
      } else {
        const code = ($('[data-ib-dept]') || {}).value || st.to.dept;
        if (!deptTeam(code).length) { UI.toast('Choose a department.'); return; }
        o = { to: { kind: 'department', ids: deptTeam(code).map(r => r.id), dept: code } };
      }
      o.thread = null;
      o.subject = sub.trim() || plain(body).slice(0, 60);
    } else if (key.startsWith('to:')) {
      const id = key.slice(3), sub = ($('[data-ib-sub]') || {}).value || '';
      if (!reachable(role(id))) return;
      o = { thread: null, subject: sub.trim() || plain(body).slice(0, 60), to: { kind: 'direct', ids: [id] } };
    } else {
      const t = threads().find(x => x.id === key);
      if (!t) return;
      o = { thread: t.id, subject: '', to: { kind: kindOf(t), ids: membersOf(t), dept: t.dept } };
    }
    const dk = S.drafts[key] || {}, atts = !pick && dk.atts && dk.atts.length ? dk.atts.slice() : null;
    Object.assign(o, { ref: atts ? dk.ref : newRef(), at: new Date().toISOString(), kind, body });
    if (atts) o.atts = atts;   // your attachments were prepared under this draft's reference
    const filer = bridge();
    if (filer) {   // in the HQ app: filed in the HQ at once (Mon Dec 14, 2026)
      o.sending = true;
      S.outbox.push(o);
      if (!pick) delete S.drafts[key];
      save();
      if (!o.thread) st.open = 'new:' + o.ref;
      render({ pane: true });
      const r = await fileNow(filer, o);
      delete o.sending;
      if (r.ok) {
        o.filed = r.thread;
        save();
        render({ pane: true });
        UI.toast(`Delivered: filed in your HQ as ${r.thread}. ${NEXT()}`, 6500);
        if (window.HQTeam && window.HQTeam.reload) window.HQTeam.reload();   // shows the filed conversation now, not at the next minute
        return;
      }
      o.failed = r.error;
      o.copied = await UI.copy(packet(o));
      save();
      render({ pane: true });
      UI.toast(o.copied ? 'It could not be filed automatically, so it was copied instead. Paste it into AUTONUITY HQ in Claude.'
        : 'It could not be filed automatically, and copying was blocked. Choose Copy, then paste it into AUTONUITY HQ in Claude.', 8000);
      return;
    }
    const ok = await UI.copy(packet(o));
    S.outbox.push(o);
    if (!pick) delete S.drafts[key];
    save();
    if (!o.thread) st.open = 'new:' + o.ref;
    render({ pane: true });
    UI.toast(ok ? 'Copied. Paste it into AUTONUITY HQ in Claude. It shows as delivered once your Chief of Staff files it.'
      : 'Copying was blocked. Choose Copy again, or send your words to your Chief of Staff yourself.', 6500);
  }
  async function copyWords(text, btn) {
    const ok = await UI.copy(text);
    if (btn) { btn.classList.add('is-copied'); setTimeout(() => btn.classList.remove('is-copied'), 2000); }
    UI.toast(ok ? 'Copied. Paste it to your Chief of Staff in Claude. Nothing happens until you send it.' : `Send this to your Chief of Staff: ${text}`, 5000);
  }
  let saveTimer = 0;
  function keepDraft(box) {
    const key = box.dataset.ibKey, ta = $('[data-ib-text]', box);
    const dr = S.drafts[key] || {};
    dr.text = ta ? ta.value : '';
    dr.kind = ($('input[type=radio]:checked', box) || {}).value || dr.kind || 'message';
    const sb = $('[data-ib-pane] [data-ib-sub]');
    if (sb && (key === 'new' || key.startsWith('to:'))) dr.subject = sb.value;
    if (key === 'new') dr.to = { mode: st.to.mode, id: st.to.id, ids: st.to.ids.slice(), dept: st.to.dept };   // the recipients stay with the draft
    if (dr.text || dr.subject || (dr.atts && dr.atts.length)) S.drafts[key] = dr; else delete S.drafts[key];
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => { save(); const s = $('[data-ib-saved]', box); if (s) s.textContent = dr.text ? 'Draft saved on this Mac' : ''; }, 350);
  }

  document.addEventListener('click', e => {
    const t = e.target instanceof Element ? e.target : null;
    if (!t) return;
    let b;
    if ((b = t.closest('[data-ib-open]'))) { if (b.tagName !== 'A') e.preventDefault(); open(b.dataset.ibOpen); return; }
    if ((b = t.closest('[data-ib-box]'))) {
      const k = b.dataset.ibBox === 'staff' ? 'staff' : 'mine';
      if (k !== st.box) { st.box = S.box = k; st.open = null; if (k === 'staff') st.ssec = ''; save(); render({ pane: true }); }
      return;
    }
    if ((b = t.closest('[data-ib-reviewed]'))) {
      const id = b.dataset.ibReviewed, th = threads().find(x => x.id === id);
      if (th && reviewed(th)) delete S.reviewed[id]; else S.reviewed[id] = Date.now();
      save(); render({ pane: true }); UI.toast(S.reviewed[id] ? 'Marked reviewed. It stays under All conversations.' : 'Back in For Your Review.'); return;
    }
    if ((b = t.closest('[data-ib-sec]'))) { if (st.box === 'staff') st.ssec = b.dataset.ibSec; else st.sec = b.dataset.ibSec; renderBar(); renderList(); return; }
    if ((b = t.closest('[data-ib-new]'))) {
      const d = S.drafts.new;   // an unsent new conversation keeps the people you chose for it
      if (d && d.to) st.to = { mode: d.to.mode || 'person', id: d.to.id || '', ids: (d.to.ids || []).slice(), dept: d.to.dept || '' };
      st.open = 'new'; render({ pane: true }); setTimeout(() => { const f = $('[data-ib-pane] select, [data-ib-pane] input[type=checkbox]'); if (f) f.focus(); }, 60); return; }
    if ((b = t.closest('[data-ib-back]'))) { const was = st.open; st.open = null; render({ pane: true }); const row = was && $(`[data-ib-open="${CSS.escape(was)}"]`); if (row) row.focus(); return; }
    if ((b = t.closest('[data-ib-msg]'))) { openWith(b.dataset.ibMsg); return; }
    if ((b = t.closest('[data-ib-profile]'))) { if (window.HQTeam && window.HQTeam.select) window.HQTeam.select(b.dataset.ibProfile); return; }
    if ((b = t.closest('[data-ib-pin]'))) {
      const id = b.dataset.ibPin; if (S.pinned[id]) delete S.pinned[id]; else S.pinned[id] = true;
      save(); render({ pane: true }); UI.toast(S.pinned[id] ? 'Pinned. It stays at the top of All Messages.' : 'Unpinned.'); return;
    }
    if ((b = t.closest('[data-ib-unread]'))) { S.marked[b.dataset.ibUnread] = true; save(); st.open = null; render({ pane: true }); UI.toast('Marked unread.'); return; }
    if ((b = t.closest('[data-ib-archive]'))) {
      const id = b.dataset.ibArchive, th = threads().find(x => x.id === id), now = th ? !archived(th) : true;
      S.archived[id] = now; save(); st.open = null; render({ pane: true });
      UI.toast(now ? 'Archived. Its whole history is kept: find it under Archived.' : 'Back in your Inbox.'); return;
    }
    if ((b = t.closest('[data-ib-send]'))) { const box = b.closest('[data-ib-key]'); if (box) sendFrom(box); return; }
    if ((b = t.closest('[data-ib-attach]'))) { const box = b.closest('[data-ib-key]'); if (box) attach(box); return; }
    if ((b = t.closest('[data-ib-unattach]'))) {
      const box = b.closest('[data-ib-key]'), dr = box && S.drafts[box.dataset.ibKey];
      if (dr && dr.atts) { dr.atts = dr.atts.filter(a => a.id !== b.dataset.ibUnattach); keepDraft(box); save(); render({ pane: true }); UI.toast('Removed from this message.'); }
      return;
    }
    if ((b = t.closest('[data-ib-opt]'))) {
      const label = b.dataset.ibOpt, msg = b.closest('.ib-msg'), more = msg && $('.ib-more', msg);
      if (SHOWS.test(label) && more) { openMore.add(more.dataset.ibMore); more.open = true; more.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); return; }
      const g = b.closest('[data-ib-thread]'), box = g && $(`.ib-compose[data-ib-key="${CSS.escape(g.dataset.ibThread)}"]`);
      if (box) sendFrom(box, label);
      return;
    }
    if ((b = t.closest('[data-ib-resend]'))) { const o = S.outbox.find(x => x.ref === b.dataset.ibResend); if (o) resend(o); return; }
    if ((b = t.closest('[data-ib-again]'))) {
      const o = S.outbox.find(x => x.ref === b.dataset.ibAgain);
      if (o) UI.copy(packet(o)).then(ok => UI.toast(ok ? 'Copied again. Paste it into AUTONUITY HQ in Claude.' : 'Copying was blocked by the browser.'));
      return;
    }
    if ((b = t.closest('[data-ib-drop]'))) {
      S.outbox = S.outbox.filter(x => x.ref !== b.dataset.ibDrop); save();
      if (st.open === 'new:' + b.dataset.ibDrop) st.open = null;
      render({ pane: true }); UI.toast('Removed from this page. If you already pasted it to your Chief of Staff, it is still filed.'); return;
    }
    if ((b = t.closest('[data-ib-approve], [data-ib-revise], [data-ib-reject]'))) {
      const box = b.closest('[data-ib-key]'), th = box && threads().find(x => x.id === box.dataset.ibKey);
      if (!th || !th.aq) return;
      const q = ((W && W.queue) || []).find(x => x.id === th.aq), text = (($('[data-ib-text]', box) || {}).value || '').trim();
      if ('ibApprove' in b.dataset) { copyWords(q ? `Approve ${q.id} · ${q.code}` : `Approve ${th.aq}`, b); return; }
      if ('ibReject' in b.dataset) { copyWords(`Reject ${th.aq}${text ? ': ' + text : ''}`, b); return; }
      if (!text) { UI.toast('Write the edits you want first.'); return; }
      copyWords(`Edits ${th.aq}: ${text}`, b);
    }
  });
  document.addEventListener('input', e => {
    const t = e.target;
    if (!(t instanceof Element)) return;
    if (t.matches('[data-ib-q]')) { st.q = t.value; renderList(); return; }
    const box = t.closest('[data-ib-key]');
    if (box && (t.matches('[data-ib-text]'))) keepDraft(box);
    if (t.matches('[data-ib-sub]')) { const c = $('[data-ib-pane] [data-ib-key]'); if (c) keepDraft(c); }
  });
  document.addEventListener('change', e => {
    const t = e.target;
    if (!(t instanceof Element)) return;
    const keepNew = () => { const c = $('[data-ib-key="new"]'); if (c) keepDraft(c); };
    if (t.matches('[data-ib-fdept]')) { st.dept = t.value; renderList(); return; }
    if (t.matches('[data-ib-fmember]')) { st.member = t.value; renderList(); return; }
    if (t.matches('[data-ib-mode]')) { st.to.mode = t.value; keepNew(); render({ pane: true }); return; }
    if (t.matches('[data-ib-to]')) { st.to.id = t.value; keepNew(); return; }
    if (t.matches('[data-ib-dept]')) { st.to.dept = t.value; keepNew(); return; }
    if (t.matches('[data-ib-member]')) { st.to.ids = $$('[data-ib-member]:checked').map(x => x.value); keepNew(); return; }
    const box = t.closest('[data-ib-key]');
    if (box && t.type === 'radio') keepDraft(box);
  });
  document.addEventListener('keydown', e => {
    const t = e.target instanceof Element ? e.target : null;
    if (t && t.matches('[data-ib-text]') && e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); const box = t.closest('[data-ib-key]'); if (box) sendFrom(box); return; }
    if (!visible()) return;
    const typing = t && /^(TEXTAREA|INPUT|SELECT)$/.test(t.tagName);
    if (e.key === '/' && !typing) { const q = $('[data-ib-q]'); if (q) { e.preventDefault(); q.focus(); } return; }
    if (e.key === 'Escape' && st.open && !typing && matchMedia('(max-width:1000px)').matches) { st.open = null; render({ pane: true }); }
  });

  /* ---------- Follow the feed: hq-team.js re-reads it every minute and says when it changed ---------- */
  document.addEventListener('hq:workforce', () => { W = window.HQ_WORKFORCE || W; tidy(); render(); soon(); });
  // While an automatic reply is on its way (the founder's message is the latest, less than 20 minutes old), look for it
  // every 15 seconds instead of every minute. It only re-reads the HQ's own data file.
  let soonTimer = null;
  function soon() {
    if (soonTimer || !autoOn() || document.hidden) return;
    const fresh = threads().some(t => { const m = lastOf(t); return t.state === 'queued' && m && m.from === 'founder' && Date.now() - Date.parse(m.at) < 20 * 60e3; });
    if (!fresh) return;
    soonTimer = setTimeout(() => { soonTimer = null; if (window.HQTeam && window.HQTeam.reload) window.HQTeam.reload(); soon(); }, 15000);
  }
  document.addEventListener('toggle', e => {   // toggle does not bubble: listen while it travels down
    const d = e.target instanceof Element && e.target.matches('details[data-ib-more]') ? e.target : null;
    if (d) openMore[d.open ? 'add' : 'delete'](d.dataset.ibMore);
  }, true);
  addEventListener('storage', e => { if (e.key === KEY) { S = load(); render({ pane: true }); } });   // another HQ tab changed your marks
  const view = document.getElementById('view-inbox');   // when the Inbox comes into view, what you see is marked read
  if (view && 'MutationObserver' in window) new MutationObserver(() => { if (visible()) render({ pane: true }); }).observe(view, { attributes: true, attributeFilter: ['hidden'] });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && visible()) renderPane(); });

  const openThread = id => {   // a link from elsewhere in HQ (a draft's conversation, Thu Dec 17, 2026)
    if (!threads().some(t => t.id === id)) return false;
    if (location.hash !== '#inbox') location.hash = '#inbox';
    open(id);
    return true;
  };
  window.HQInbox = { openWith, openThread, unread: () => mine().filter(unread).length, forReview: () => staffAll().filter(forReview).length };
  S.outbox.forEach(o => { if (o.sending) { delete o.sending; o.failed = 'the HQ was closed while it was being filed'; } });   // never left at "Sending…"
  tidy();
  render({ pane: true });
  soon();
})();
