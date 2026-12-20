/* AUTONUITY HQ · DEMO SAMPLE DATA.
   Everything in this file is made up (fictional sample for the public repository and the portfolio demo). No real
   record, message, decision, person or figure. Times are set relative to
   the moment the page opens, so the demo always looks current. */
(function () {
  const now = Date.now();
  const pad = (n) => String(n).padStart(2, '0');
  // ISO time with the visitor's own offset, like the HQ's records.
  const iso = (ms) => {
    const d = new Date(ms), o = -d.getTimezoneOffset(), s = o >= 0 ? '+' : '-';
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:00${s}${pad(Math.floor(Math.abs(o) / 60))}:${pad(Math.abs(o) % 60)}`;
  };
  const ago = (min) => iso(now - min * 60000);
  const day = (n) => { const d = new Date(now + n * 86400000); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };

  // ── The team: roles as the HQ defines them, with sample details ──
  const R = (num, id, hq_id, name, title, group, dept, status, reports_to, summary, tools, extra) => Object.assign({
    num, id, name, title, hq_id, agent: id === 'cos' ? '' : 'autonuity-' + id, group, priority: false, reports_to, dept, status, summary,
    measure: 'Sample measure: work finished on time, with its evidence, and nothing sent without approval.',
    needs: null, origin: 'Sample history for the portfolio demo.', paused: false, card: '',
    tools: tools ? ['Read', 'Grep', 'Glob', 'WebSearch', 'WebFetch'] : ['Read', 'Grep', 'Glob'],
    outbox: '', last_run: null, schedules: [],
    function: { primary: title, secondary: [], owns: [], mode: 'Read and draft only', former: '' },
    open_tasks: [], open_count: 0,
  }, extra || {});
  const roles = [
    R('01', 'cro', 'revenue', 'Idris', 'Chief Revenue Officer (CRO)', 'revenue', '09', 'ready', 'cos', 'Finds, ranks and tracks opportunities from approved pricing; keeps estimates apart from money received.', true, { priority: true }),
    R('02', 'inbox', '', 'Zayla', 'Inbox Agent', 'office', '13', 'manual', 'cos', 'Sorts incoming messages by urgency and risk, drafts replies for approval and keeps the team Inbox moving.', false, { priority: true }),
    R('03', 'marketing', 'marketing', 'Duke', 'Marketing Agent (CMO)', 'marketing', '06', 'ready', 'cos', 'A weekly market note with dated sources, content ideas and one private draft with a clear next step.', false, { priority: true }),
    R('04', 'cos', 'cos', 'Timothée', 'Chief of Staff', 'cos', '00', 'working', 'founder', 'Turns goals into assignments, coordinates handoffs, runs the approval queue and brings one briefing a day.', false, { tools: [] }),
    R('05', 'admin', '', 'Amara', 'Administrative Assistant', 'office', '00', 'ready', 'cos', 'Agendas, scheduling options, deadline reminders and follow-ups.'),
    R('06', 'memory', '', 'Chadwick', 'Memory & Documentation Agent', 'office', '01', 'ready', 'cos', 'Keeps decisions, approved language and procedures findable, with originals untouched.'),
    R('07', 'pr', '', 'Priya', 'Public Relations Agent', 'marketing', '06', 'ready', 'marketing', 'Finds media and award opportunities, checks eligibility and deadlines, drafts pitches on request.', true),
    R('08', 'advisor', '', 'Solomon', 'Strategic Advisor Agents', 'office', '00', 'ready', 'cos', 'Challenges plans with published ideas from chosen mentors, always cited and never as an endorsement.', true),
    R('09', 'quality', '', 'Zendaya', 'Quality Control & Voice Agent', 'oversight', '02', 'ready', 'founder', 'Checks facts, sources, accessibility and tone; shows suggested edits separately.'),
    R('10', 'rules', '', 'Kendall', 'Rules Enforcement Agent', 'oversight', '12', 'ready', 'founder', 'Checks every proposed action against written policies, permissions and data boundaries, and blocks violations.'),
    R('11', 'judge', '', 'Harper', 'Independent Judge Agent', 'oversight', '12', 'ready', 'founder', 'Independently reviews the exact action and its evidence, and flags uncertainty to the founder. Cannot approve.'),
    R('13', 'cto', 'technology', 'Daniel', 'Chief Technology Officer', 'technology', '04', 'ready', 'cos', 'Tracks technical priorities, reliability, integrations and testing across the HQ.', true),
    R('14', 'cfo', 'finance', 'Vera', 'Chief Financial Officer', 'finance', '11', 'ready', 'cos', 'Reconciles authorized records, tracks costs and margins, and labels every estimate.', true),
    R('15', 'clo', '', 'Jordan', 'Chief Learning Officer', 'learning', '15', 'ready', 'cos', 'Owns learning outcomes, quality and accessibility across all six levels.', true),
    R('16', 'research', 'research', 'Edward', 'AI Research & Emerging Technology Agent', 'research', '03', 'working', 'cos', 'Watches primary sources and records what changed, when and how certain it is.', true),
    R('17', 'curriculum', '', 'Nadia', 'Curriculum Development Agent', 'learning', '15', 'ready', 'clo', 'Turns verified findings into accessible lesson drafts and practice activities.', true),
    R('18', 'assessment', '', 'Grace', 'Educational Assessment Agent', 'learning', '15', 'ready', 'clo', 'Keeps a simple skills-based placement process and proposes assessments.'),
    R('19', 'ethics', 'ethics', 'Maya', 'AI Ethics & Safety Agent', 'oversight', '12', 'ready', 'founder', 'Reviews bias, fairness, human oversight and learner safety.', true),
    R('20', 'legal', '', 'Langston', 'Legal & Compliance Agent', 'governance', '12', 'ready', 'cos', 'Tracks licensing, copyright and privacy questions with sources, and says which need a professional.', true),
    R('21', 'partnerships', '', 'Robyn', 'Institutional Partnerships Agent', 'revenue', '08', 'ready', 'cro', 'Researches schools, libraries and employers and prepares pilot proposals.', true),
    R('22', 'cx', '', 'Bianca', 'Customer Experience Agent', 'learning', '15', 'ready', 'clo', 'Groups learner and educator feedback and drafts support replies.'),
    R('23', 'security', '', 'Octavia', 'Cybersecurity & Privacy Agent', 'technology', '12', 'ready', 'cos', 'Reviews who can see what, data minimization and retention.', true),
    R('24', 'founder_brand', '', 'Felix', 'Founder Brand & Public Speaking Agent', 'marketing', '06', 'off', 'marketing', 'Tracks speaking opportunities and prepares talk outlines. Paused in this sample.', true, { paused: true }),
  ];
  const run = (id, min, summary) => { const r = roles.find((x) => x.id === id); r.last_run = { at: ago(min), kind: 'test', summary, output: '' }; };
  run('cos', 3, 'Sample: prepared today’s briefing and the approval queue');
  run('research', 6, 'Sample: checked three primary sources for changes');
  run('rules', 42, 'Sample: checked one request against policy');
  run('judge', 38, 'Sample: reviewed one request independently');
  run('curriculum', 180, 'Sample: drafted a practice activity');
  run('cro', 260, 'Sample: ranked two pilot opportunities');
  run('ethics', 300, 'Sample: reviewed a lesson for children');

  const tasks = [
    ['T-101', 'Draft a practice activity on spotting fake reviews', 'curriculum', 'doing', 2],
    ['T-102', 'Check the new lesson for reading level and accessibility', 'quality', 'todo', 3],
    ['T-103', 'Summarize this week’s changes in AI safety guidance', 'research', 'doing', 1],
    ['T-104', 'Prepare a one-page library pilot outline', 'partnerships', 'waiting', 4],
    ['T-105', 'Review data retention for learner progress', 'security', 'todo', 5],
    ['T-106', 'Agenda for the weekly planning meeting', 'admin', 'done', -1],
  ].map(([id, title, owner, state, d]) => ({ id, title, owner, from: 'cos', source: 'Sample', due: day(d), state, links: [], handoff_to: null, created: ago(1440), notes: [], outcome: state === 'done' ? 'Sample: done' : '', test: false, updated: ago(60) }));
  tasks.filter((t) => t.state !== 'done').forEach((t) => { const r = roles.find((x) => x.id === t.owner); r.open_tasks.push({ id: t.id, title: t.title, due: t.due, state: t.state }); r.open_count++; });

  const msg = (n, from, from_name, dept, min, kind, body) => ({ n, from, from_name, dept, at: ago(min), kind, priority: 'normal', context: '', action: null, links: [], body });
  const threads = [
    { id: 'TH-201', subject: 'Library pilot: one question before I draft', with: 'partnerships', with_name: 'Robyn', dept: '08', created: ago(95), priority: 'high', state: 'needs_you', unread: true,
      messages: [msg(1, 'partnerships', 'Robyn', '08', 95, 'question', 'Sample: should the library pilot outline offer one session format or two? I recommend one, to keep the first pilot simple. Nothing is sent to anyone.')] },
    { id: 'TH-202', subject: 'Weekly research note is ready', with: 'research', with_name: 'Edward', dept: '03', created: ago(30), priority: 'normal', state: 'active', unread: true,
      messages: [msg(1, 'research', 'Edward', '03', 30, 'update', 'Sample: three sources changed this week. Each finding has its date and how certain it is. Two lessons may need a review by Nadia.')] },
    { id: 'TH-203', subject: 'Accessibility check on Lesson 4', with: 'quality', with_name: 'Zendaya', dept: '02', created: ago(400), priority: 'normal', state: 'active', unread: false,
      messages: [msg(1, 'founder', 'You', '00', 420, 'message', 'Please check Lesson 4 for reading level before it goes to review.'), msg(2, 'quality', 'Zendaya', '02', 400, 'reply', 'Sample: done. Two sentences are long for the Junior level; my suggested edits are shown separately, and your wording is kept.')] },
    { id: 'TH-204', subject: 'Planning meeting agenda', with: 'admin', with_name: 'Amara', dept: '00', created: ago(1500), priority: 'low', state: 'active', unread: false,
      messages: [msg(1, 'admin', 'Amara', '00', 1500, 'update', 'Sample: the agenda for the weekly planning meeting is in the Boardroom.')] },
  ].map((t) => Object.assign(t, { test: false, aq: null, updated: t.messages[t.messages.length - 1].at }));

  const decision = (id, by, by_name, title, detail, state, min, extra) => Object.assign({
    id, by, by_name, title, detail, on_confirm: 'Sample: the Chief of Staff records the decision and finishes the work in the HQ. Nothing is sent.',
    doc: '', kind: 'task', files: [], build: [], v: 1, code: id + '-v1-' + Math.abs(id.split('').reduce((a, c) => a * 31 + c.charCodeAt(0), 7) % 9000 + 1000),
    state, state_why: '', decision: null, result: null, installed: null, created: ago(min), updated: ago(min), due: day(2),
    thread: null, versions: 1, changes: null, test: false, brief: {}, deferred: null, discuss: null, action_owner_name: null,
    history: [{ at: ago(min), event: 'created', v: 1 }],
  }, extra || {});
  const decisions = [
    decision('D-301', 'cos', 'Timothée', 'Approve the Lesson 4 revision for review', 'Sample: Nadia revised Lesson 4 after the accessibility check. Approving sends it to the internal review step only; nothing is published.', 'waiting', 50),
    decision('D-302', 'cfo', 'Vera', 'Keep the monthly spending cap where it is', 'Sample: no new costs this month. Vera recommends keeping the sample cap unchanged.', 'waiting', 140),
    decision('D-300', 'cos', 'Timothée', 'Start the weekly research note', 'Sample: a weekly note on changes in AI guidance, with dated sources.', 'done', 2900,
      { decision: { v: 1, code: 'D-300-v1', fingerprint: '', choice: 'confirm', words: 'Approved. Start it this week.', at: ago(2800), via: 'app' }, result: { at: ago(2790), ok: true, text: 'Sample: recorded and scheduled.', doc: null } }),
  ];

  const queue = [{
    id: 'Q-401', title: 'Share the library pilot outline with a fictional library', by: 'partnerships', by_name: 'Robyn', type: 'outreach',
    destination: { kind: 'email', to: 'events@library.example.org' }, cost: { amount: 0, currency: 'CAD', recurring: false },
    scope: 'Sample: one email with the one-page outline. External actions are off, so if approved the founder sends it by hand.',
    risks: ['Sample: the outline is a draft', 'Sample: dates are not confirmed', 'Sample: no price is offered'],
    evidence: ['Sample: the library’s public events page', 'Sample: the approved catalogue', 'Sample: Rules check passed', 'Sample: Judge review pending'],
    links: [], state: 'awaiting_judge', state_why: 'Rules passed; waiting for the Independent Judge.', v: 1, code: 'Q-401-v1-2741',
    draft_path: '', draft: 'Sample draft: Hello, we are piloting a short, free session on recognizing AI-generated scams…',
    reviews: { rules: { verdict: 'pass', said: 'Within policy: no cost, no personal data, external actions off.', notes: '', auto: [{ id: 'external-actions-off', result: 'note', why: 'External actions are switched off. If you approve, you send it yourself, by hand.' }], at: ago(42), disagrees: false } },
    decision: null, history: [{ at: ago(60), event: 'created', from_v: 0, to_v: 1, changed: [], invalidated: false }], versions: 1, test: false, created: ago(60),
  }];

  const entry = (n, min, by, by_name, kind, more) => Object.assign({ n, at: ago(min), by, by_name, kind, round: 1, run: 'run-' + n, run_at: ago(min), model: 'claude-opus-5-5', cost_usd: 0.02, files_read: [], refused: 0, reads_as: [] }, more);
  const talkEntry = (n, min, by, by_name, stance, say, more) => entry(n, min, by, by_name, 'discussion', Object.assign({ speak: 'say', stance, say, to: [], evidence: [] }, more));
  const meetings = [
    { id: 'M-501', kind: 'internal', subject: 'Weekly planning', purpose: 'Sample: agree the week’s three priorities and who owns each.',
      agenda_items: ['Lesson 4 revision', 'Research note', 'Library pilot outline'], called_by: 'cos', called_by_name: 'Timothée', created: ago(1600), chair: 'cos',
      participants: ['cos', 'curriculum', 'research', 'partnerships'], whole_team: false, founder_in: false, origin: [], schedule: { at: null, minutes: 30, how: null },
      state: 'closed', working: null, agenda: { at: ago(1590), run: 'run-1', n: 1 }, minutes: { at: ago(1500), run: 'run-5', n: 5 },
      entries: [
        entry(1, 1590, 'cos', 'Timothée', 'agenda', { purpose: 'Sample: three short items, one owner each.', items: [
          { title: 'Lesson 4 revision', owner: 'curriculum', aim: 'Ready for review by Thursday' },
          { title: 'Weekly research note', owner: 'research', aim: 'Three dated findings' },
          { title: 'Library pilot outline', owner: 'partnerships', aim: 'One page, no prices' }], note: '' }),
        entry(2, 1580, 'curriculum', 'Nadia', 'presentation', { summary: 'Sample: Lesson 4 is drafted; the accessibility check is next.', completed: ['Sample: Lesson 4 draft'], recommendations: [{ what: 'Shorten two long sentences', why: 'Junior reading level', evidence: 'Quality check', profit: '' }], concerns: [], challenge: '', decisions_needed: [], action_items: [{ owner: 'quality', what: 'Accessibility check', due: day(1) }], could_not_check: '' }),
        entry(3, 1570, 'research', 'Edward', 'presentation', { summary: 'Sample: three sources changed; two lessons may need a look.', completed: ['Sample: source check'], recommendations: [{ what: 'Flag two lessons for review', why: 'Guidance changed', evidence: 'Dated sources', profit: '' }], concerns: ['Sample: one source is a draft, so certainty is low'], challenge: '', decisions_needed: [], action_items: [], could_not_check: 'Sample: one paywalled source' }),
        entry(4, 1560, 'partnerships', 'Robyn', 'response', { summary: 'Sample: the outline should stay to one page with no prices.', recommendations: [], concerns: [], challenge: 'Sample: is one format enough for a first pilot?', decisions_needed: [{ decision: 'One session format or two?', recommended: 'One', why: 'Simpler first pilot' }], action_items: [{ owner: 'partnerships', what: 'Draft the outline', due: day(3) }], could_not_check: '', changed_mind: '', completed: [] }),
        entry(5, 1500, 'cos', 'Timothée', 'minutes', { headline: 'Sample: three priorities agreed, one decision for the founder.',
          completed_work: [{ who: 'curriculum', what: 'Lesson 4 draft' }, { who: 'research', what: 'Source check' }],
          strategy: 'Sample: finish the lesson, publish nothing, keep the pilot simple.', profit_path: 'Sample: none yet; no money is expected this week.',
          recommendations: [{ by: 'curriculum', what: 'Shorten two sentences', why: 'Reading level', evidence: 'Quality check', profit: '', support: 'All agreed' }],
          concerns_raised: [{ by: 'research', what: 'One source is a draft' }],
          decisions_required: [{ decision: 'One session format or two?', recommended: 'One', why: 'Simpler first pilot', kind: 'task', owner: 'partnerships' }],
          action_items: [{ owner: 'quality', what: 'Accessibility check', due: day(1) }, { owner: 'partnerships', what: 'Draft the outline', due: day(3) }],
          next_steps: ['Sample: Judge reviews the outline request'], disagreements: 'None.', limitations: 'Sample data for the portfolio demo.', next_meeting: { subject: 'Weekly planning', with: 'Same group', why: 'Weekly rhythm' } }),
      ],
      outcomes: { tasks: ['T-101', 'T-102', 'T-104'], cards: [], card_queue: [], inbox: null, staff: '', calendar: null, proposed: [], announced: null, connected: '', connected_at: '' },
      runs: ['run-1', 'run-2', 'run-3', 'run-4', 'run-5'], cost_usd: 0.1, test: false, updated: ago(1500) },
    { id: 'M-502', kind: 'executive', subject: 'Pilot readiness review', purpose: 'Sample: the team presents where the first pilot stands and what it needs from the founder.',
      agenda_items: ['Lesson readiness', 'Safety review', 'Open decisions'], called_by: 'cos', called_by_name: 'Timothée', created: ago(120), chair: 'cos',
      participants: ['cos', 'clo', 'ethics', 'cro'], whole_team: false, founder_in: true, origin: [], schedule: { at: null, minutes: 45, how: null },
      state: 'waiting_for_you', working: null, agenda: { at: ago(110), run: 'run-11', n: 1 }, minutes: null,
      entries: [
        entry(1, 110, 'cos', 'Timothée', 'agenda', { purpose: 'Sample: is the first pilot ready, and what is still needed?', items: [
          { title: 'Lesson readiness', owner: 'clo', aim: 'Which lessons are reviewed' },
          { title: 'Safety review', owner: 'ethics', aim: 'Risks for younger learners' },
          { title: 'Open decisions', owner: 'cos', aim: 'What only the founder can decide' }], note: '' }),
        entry(2, 100, 'clo', 'Jordan', 'presentation', { summary: 'Sample: four of six lessons are reviewed.', completed: ['Sample: four lessons reviewed'], recommendations: [{ what: 'Pilot with the four reviewed lessons', why: 'Ready now', evidence: 'Review records', profit: '' }], concerns: [], challenge: '', decisions_needed: [{ decision: 'Pilot with four lessons, or wait for six?', recommended: 'Four', why: 'Learn sooner' }], action_items: [], could_not_check: '' }),
        entry(3, 95, 'ethics', 'Maya', 'presentation', { summary: 'Sample: no blocking risks; one lesson needs a parent note.', completed: ['Sample: safety review'], recommendations: [{ what: 'Add a parent note to Lesson 2', why: 'Younger learners', evidence: 'Safety checklist', profit: '' }], concerns: ['Sample: consent wording needs a legal look'], challenge: '', decisions_needed: [], action_items: [{ owner: 'legal', what: 'Review the consent wording', due: day(4) }], could_not_check: '' }),
        entry(4, 90, 'cro', 'Idris', 'response', { summary: 'Sample: a smaller first pilot is easier to run and to learn from.', completed: [], recommendations: [{ what: 'Ask the library for one evening session', why: 'Small and easy to staff', evidence: 'Sample: the library’s public events page', profit: 'None: the pilot is free' }], concerns: [], challenge: 'Sample: four lessons may feel short to the library.', changed_mind: '', decisions_needed: [], action_items: [], could_not_check: 'Sample: the library has not replied yet' }),
        { n: 5, at: ago(80), by: 'founder', by_name: 'Mikylah', kind: 'discuss', body: 'Should the pilot start with the four reviewed lessons, or wait for all six?' },
        talkEntry(6, 78, 'clo', 'Jordan', 'proposal', 'Start with four. They are reviewed, and two more weeks of waiting teaches us nothing new.', { evidence: ['Sample: review records for Lessons 1–4'] }),
        talkEntry(7, 76, 'ethics', 'Maya', 'concern', 'Four is fine for safety, but Lesson 2 needs the parent note first. Without it I would not run that lesson.', { builds_on: 6 }),
        talkEntry(8, 74, 'cro', 'Idris', 'build', 'Agreed. One evening, four lessons, and we ask families for feedback at the end.', { builds_on: 7, raise: 'How we collect feedback without personal data' }),
        talkEntry(10, 72, 'cos', 'Timothée', 'question', 'Mikylah, are you comfortable starting before Lessons 5 and 6 are reviewed?', { to: ['founder'] }),
        { n: 11, at: ago(60), by: 'founder', by_name: 'Mikylah', kind: 'founder', says: 'question', to: ['ethics'], about: 'Reply to [7]', body: 'How long would the parent note take, and who checks it?' },
        entry(12, 58, 'ethics', 'Maya', 'answer', { answering: 11, summary: 'Sample: about a day to write. The Quality agent checks the reading level and Legal checks the consent line.', changed_mind: '', could_not_check: '' }),
        { n: 13, at: ago(50), by: 'founder', by_name: 'Mikylah', kind: 'motion', body: 'Start the pilot with the four reviewed lessons once the parent note is approved.' },
        entry(14, 48, 'clo', 'Jordan', 'position', { trigger: 13, position: 'support', reason: 'Sample: the lessons are ready and we learn sooner.' }),
        entry(15, 47, 'ethics', 'Maya', 'position', { trigger: 13, position: 'support', reason: 'Sample: safe once the note is in.', condition: 'The parent note is approved first.' }),
        entry(16, 46, 'cro', 'Idris', 'position', { trigger: 13, position: 'abstain', reason: 'Sample: no view until the library replies about dates.' }),
        entry(17, 40, 'cos', 'Timothée', 'summary', { summary: 'Sample: the room leans toward a four-lesson pilot once the parent note is approved.',
          agreed: ['Sample: four reviewed lessons are enough to start', 'Sample: Lesson 2 waits for the parent note'],
          disputes: [{ between: 'Idris and Jordan', about: 'Sample: whether four lessons feel too short to the library' }],
          open_questions: ['Sample: how to collect feedback without personal data'],
          proposals: [{ by: 'cro', what: 'Sample: one evening session at the library' }],
          unheard: '', next: 'Sample: approve the four-lesson pilot card in Approvals when you are ready.' }),
      ],
      discussion: { open: true, paused: false, mode: 'join', topic: { title: 'Four lessons or six?' }, agenda_i: 0, motion: null },
      outcomes: { tasks: [], cards: [], card_queue: [], inbox: null, staff: '', calendar: null, proposed: [], announced: null, connected: '', connected_at: '' },
      runs: ['run-11', 'run-12', 'run-13', 'run-14', 'run-16', 'run-17'], cost_usd: 0.14, test: false, updated: ago(40) },
  ];


  // Sample slide deck for M-502, in the format the HQ builds from a meeting's own record. All of it is sample text.
  const SL = (section, section_label, title, by, by_name, by_title, points, extra) => Object.assign({ section, section_label, title, by, by_name, by_title,
    points: points.map((t) => (typeof t === 'string' ? { text: t, q: !!by } : t)), also: [], basis: null, status: null, chart: null, more: {}, source: by ? { entry: 2 } : { record: 'meeting' }, title_q: !!by }, extra || {});
  const slides = [
    SL('summary', 'Executive summary', 'Is the first pilot ready?', null, null, null, ['Sample: four of six lessons are reviewed.', 'Sample: no blocking safety risks; one parent note to add.'],
      { basis: 'record', more: { text: 'Sample: the team presents where the first pilot stands and what it needs from the founder.', agenda: [
        { title: 'Lesson readiness', owner: 'clo', aim: 'Which lessons are reviewed' }, { title: 'Safety review', owner: 'ethics', aim: 'Risks for younger learners' }, { title: 'Open decisions', owner: 'cos', aim: 'What only the founder can decide' }],
        members: ['Timothée · Chief of Staff', 'Jordan', 'Maya', 'Idris · CRO'] } }),
    SL('summary', 'Executive summary', 'Where things stand', null, null, null, [], { basis: 'record', more: { text: 'Sample counts for the demo.' },
      chart: { type: 'status', items: [{ status: 'done', label: 'Completed / on track', short: 'Done', value: 4 }, { status: 'progress', label: 'In progress', short: 'In progress', value: 2 },
        { status: 'attention', label: 'Requires attention', short: 'Attention', value: 1 }, { status: 'approval', label: 'Awaiting your approval', short: 'Approval', value: 1 }] } }),
    SL('done', "What we've accomplished", 'Four lessons are reviewed', 'clo', 'Jordan', 'Chief Learning Officer', ['Sample: Lessons 1–4 passed review.', 'Sample: Lessons 5 and 6 are in progress.'],
      { status: 'done', basis: 'actual', source: { entry: 2, field: 'completed' }, more: { items: [{ text: 'Sample: four lessons reviewed', path: '', found: null }] } }),
    SL('done', "What we've accomplished", 'The safety review is complete', 'ethics', 'Maya', 'AI Ethics & Safety Agent', ['Sample: no blocking risks were found.'],
      { status: 'done', basis: 'actual', source: { entry: 3, field: 'completed' }, more: { items: [{ text: 'Sample: safety review', path: '', found: null }] } }),
    SL('found', "What we've discovered", 'Younger learners need a parent note', 'ethics', 'Maya', 'AI Ethics & Safety Agent', ['Sample: Lesson 2 discusses online strangers.', 'Sample: a short note helps families talk it through.'],
      { source: { entry: 3, field: 'summary' }, more: { text: 'Sample: no blocking risks; one lesson needs a parent note.', evidence: 'Sample: safety checklist' } }),
    SL('risks', 'Opportunities & risks', 'Consent wording needs a legal look', 'ethics', 'Maya', 'AI Ethics & Safety Agent', ['Sample: the sign-up line should be checked before any family sees it.'],
      { status: 'attention', source: { entry: 3, field: 'concerns' }, more: { items: [{ text: 'Sample: consent wording needs a legal look' }] } }),
    SL('recs', 'Team recommendations', 'Pilot with the four reviewed lessons', 'clo', 'Jordan', 'Chief Learning Officer', [{ label: 'Why', text: 'Sample: ready now, and we learn sooner.', q: true }],
      { basis: 'proposal', source: { entry: 2, field: 'recommendations' }, more: { recs: [{ what: 'Pilot with the four reviewed lessons', why: 'Ready now', evidence: 'Review records', profit: '' }] } }),
    SL('recs', 'Team recommendations', 'One evening session at the library', 'cro', 'Idris', 'Chief Revenue Officer (CRO)', [{ label: 'Why', text: 'Sample: small, free and easy to staff.', q: true }],
      { basis: 'proposal', source: { entry: 4, field: 'recommendations' }, more: { recs: [{ what: 'Ask the library for one evening session', why: 'Small and easy to staff', evidence: 'Sample: the library’s public events page', profit: 'None: the pilot is free' }] } }),
    SL('debate', 'Where we disagree', 'Will four lessons feel too short?', 'cro', 'Idris', 'Chief Revenue Officer (CRO)', ['Sample: the library may expect a longer program.'],
      { source: { entry: 4, field: 'challenge' }, more: { text: 'Sample: four lessons may feel short to the library.', changed_mind: '' } }),
    SL('talk', 'Discussion', 'Where the room stands', 'cos', 'Timothée', 'Chief of Staff', ['Sample: two support the motion, one abstains.', 'Sample: Lesson 2 waits for the parent note.'],
      { source: { entry: 17 }, more: { items: [{ by_name: 'Jordan', position: 'support', reason: 'Sample: the lessons are ready.' }, { by_name: 'Maya', position: 'support', reason: 'Sample: safe once the note is in.', condition: 'The parent note is approved first.' }, { by_name: 'Idris', position: 'abstain', reason: 'Sample: waiting for the library.' }],
        note: 'A motion records where the team stands. It decides nothing.' } }),
    SL('decide', 'Decisions requiring your approval', 'Pilot with four lessons, or wait for six?', 'clo', 'Jordan', 'Chief Learning Officer', [{ label: 'Recommended', text: 'Sample: four.', q: true }],
      { status: 'approval', basis: 'proposal', source: { entry: 2, field: 'decisions_needed', i: 0 }, more: { items: [{ by: 'clo', by_name: 'Jordan', decision: 'Pilot with four lessons, or wait for six?', recommended: 'Four', why: 'Learn sooner', round: 1 }],
        card: 'It becomes a card in Approvals when the meeting ends. Only your press there decides.' } }),
    SL('next', 'Next steps & responsibilities', 'Who does what next', null, null, null, [], { status: 'progress', basis: 'record',
      more: { items: [{ text: 'Sample: Maya writes the parent note' }, { text: 'Sample: Legal reviews the consent wording' }] },
      chart: { type: 'timeline', all: 2, items: [{ owner: 'ethics', owner_name: 'Maya', what: 'Write the Lesson 2 parent note', full: '', due: day(1), due_label: 'Tomorrow' },
        { owner: 'legal', owner_name: 'Legal', what: 'Review the consent wording', full: '', due: day(4), due_label: 'In 4 days' }] } }),
    SL('close', 'Over to you', 'Over to you', null, null, null, ['Sample: ask the team anything in the Discussion.', 'Sample: decisions wait for you in Approvals.'], { basis: 'record' }),
  ].map((x, i) => Object.assign(x, { n: i + 1, id: 'M-502-s' + (i + 1) }));
  const presentations = [{ format: 'autonuity.boardroom-deck/1', meeting: 'M-502', subject: 'Pilot readiness review', kind: 'executive', state: 'waiting_for_you', chair: 'cos',
    built_at: ago(39), decisions: 1, members: [{ id: 'cos', name: 'Timothée', title: 'Chief of Staff', dept: 'cos' }, { id: 'clo', name: 'Jordan', title: 'Chief Learning Officer', dept: 'learning' },
      { id: 'ethics', name: 'Maya', title: 'AI Ethics & Safety Agent', dept: 'ethics' }, { id: 'cro', name: 'Idris', title: 'Chief Revenue Officer (CRO)', dept: 'revenue' }],
    departments: ['cos', 'learning', 'ethics', 'revenue'], runs: 6, cost_usd: 0.14, sections: ['summary', 'done', 'found', 'risks', 'recs', 'debate', 'talk', 'decide', 'next', 'close'],
    test: false, slides }];
  const names = { feminine: ['Zayla', 'Amara', 'Priya', 'Zendaya', 'Vera', 'Nadia', 'Grace', 'Maya', 'Robyn', 'Bianca', 'Octavia'], masculine: ['Idris', 'Duke', 'Timothée', 'Chadwick', 'Solomon', 'Daniel', 'Edward', 'Langston', 'Felix'] };
  window.HQ_WORKFORCE = {
    generated: ago(3), fictional: true, external_actions_enabled: false, roles,
    extras: [
      { id: 'events', title: 'Events & Operations', hq_id: '', status: 'later', reports_to: 'cos', summary: 'Activated only on a proven need.', origin: 'Sample.' },
      { id: 'coach', title: 'Executive Communication Coach', hq_id: '', status: 'later', reports_to: 'founder', summary: 'Activated only on a proven need.', origin: 'Sample.' },
    ],
    queue, pipeline: [], tasks, threads, schedules: [],
    auto_reply: { enabled: false, working: null, staff: { enabled: false, today: 0, limit: 20 } },
    decisions, followthrough: { enabled: false, working: null },
    measures: { projected: {}, received: {}, savings_documented: {}, savings_estimated: {}, time_documented: {}, time_estimated: {} },
    results: [], audit: { ok: true, entries: 48, why: '' }, weekly: [],
    deadlines: [
      { date: day(1), what: 'Lesson 4 accessibility check', owner: 'quality', source: 'Sample' },
      { date: day(3), what: 'Library pilot outline', owner: 'partnerships', source: 'Sample' },
      { date: day(4), what: 'Consent wording review', owner: 'legal', source: 'Sample' },
      { date: day(9), what: 'Pilot readiness decision', owner: 'founder', source: 'Sample' },
    ],
    drafts: [], drafts_meta: { categories: [], states: [], scan: { new_versions: 0, found: 0, error: null } },
    meetings,
    boardroom: { enabled: true, limits: { runs_per_day: 40, max_participants: 8, second_round_max: 4, answerers_max: 3, member_meetings_per_day: 2, cards_per_day: 3, budget_usd: 3, parallel_runs: 3, discussion_rounds_max: 3, discussion_messages_max: 18, discussion_turns_max: 4, meeting_runs_max: 40 },
      runs_today: 3, cards_today: 0, availability: { windows: [], note: '', set_at: null }, next_slot: null, members: roles.filter((r) => r.agent).map((r) => r.id) },
    actions: [],
    voices: { catalog: { voices: { feminine: ['Samantha', 'Ava', 'Allison', 'Susan', 'Zoe', 'Karen', 'Moira', 'Tessa', 'Kate', 'Serena', 'Fiona'], masculine: ['Daniel', 'Alex', 'Tom', 'Evan', 'Nathan', 'Aaron', 'Oliver', 'Arthur', 'Lee', 'Gordon'] }, never: [], names,
      priority: roles.map((r) => r.id), accents: { en_US: 'English (US)', en_GB: 'English (UK)', en_AU: 'English (Australia)', en_IE: 'English (Ireland)', en_ZA: 'English (South Africa)', en_IN: 'English (India)', en_NZ: 'English (New Zealand)' } },
      proposed: {}, proposed_at: null, installed: null, saved: null, saved_at: null },
    presentations,
  };

  // ── The HQ snapshot the home page reads ──
  window.HQ_DATA = {
    updated: ago(3), founder: { first: 'Mikylah' }, launch: day(30),
    heroMilestones: [{ date: day(30), what: 'Sample milestone: first reviewed pilot', detail: ['Four lessons reviewed', 'Safety review done', 'Founder approval needed'], source: 'Sample data' }],
    approvals: { waiting: [], decided: [
      { id: 'D-300', title: 'Start the weekly research note', words: 'Approved. Start it this week.', at: ago(2800), outcome: 'Approved' },
      { id: 'D-299', title: 'Adopt the accessibility checklist', words: 'Yes, use it for every lesson.', at: ago(5800), outcome: 'Approved' },
    ] },
    priorities: [
      { title: 'Finish Lesson 4 for review', detail: 'Sample: Nadia and Zendaya, by Thursday.' },
      { title: 'Decide the pilot format', detail: 'Sample: Robyn recommends one session format.' },
      { title: 'Read the weekly research note', detail: 'Sample: three dated findings from Edward.' },
    ],
    agentRules: 'Agents draft; the founder decides. Nothing external happens without approval, and every action is logged.',
    agents: [
      { id: 'founder', name: 'Mikylah', role: 'Founder & CEO', state: 'human', group: 'founder', note: 'The only final decision-maker' },
      { id: 'cos', name: 'Timothée', role: 'Chief of Staff', state: 'ready', group: 'initial', note: 'Sample: coordinating today’s work' },
      { id: 'research', name: 'Edward', role: 'Research', state: 'ready', group: 'initial', note: 'Sample: weekly note' },
      { id: 'technology', name: 'Daniel', role: 'Technology', state: 'ready', group: 'initial', note: 'Sample' },
      { id: 'marketing', name: 'Duke', role: 'Marketing', state: 'setup', group: 'initial', note: 'Sample: being set up' },
      { id: 'ethics', name: 'Maya', role: 'AI Ethics & Safety Agent', state: 'ready', group: 'initial', note: 'Sample' },
      { id: 'revenue', name: 'Idris', role: 'Revenue', state: 'ready', group: 'initial', note: 'Sample' },
      { id: 'finance', name: 'Vera', role: 'Finance', state: 'later', group: 'later', note: 'Sample: later' },
    ],
    activity: [
      [3, 'cos', 'Prepared today’s briefing', 'Sample: one briefing, two decisions waiting.'],
      [30, 'research', 'Finished the weekly research note', 'Sample: three dated findings.'],
      [42, 'rules', 'Checked the library pilot request', 'Sample: within policy.'],
      [95, 'partnerships', 'Asked the founder a question', 'Sample: one format or two?'],
      [400, 'quality', 'Finished an accessibility check', 'Sample: two suggested edits, wording kept.'],
      [1500, 'cos', 'Wrote the planning meeting minutes', 'Sample: three priorities agreed.'],
      [2800, 'you', 'Approved the weekly research note', 'Sample: “Approved. Start it this week.”'],
    ].map(([m, who, what, detail], i) => ({ id: 'A-' + (700 - i), at: ago(m), who, what, detail })),
    milestones: [
      { date: day(-20), label: 'HQ design approved', note: 'Sample', state: 'done' },
      { date: day(-10), label: 'Team set up', note: 'Sample', state: 'done' },
      { date: day(0), label: 'Today', note: '', today: true },
      { date: day(14), label: 'Lessons reviewed', note: 'Sample target' },
      { date: day(30), label: 'First reviewed pilot', note: 'Sample target' },
    ],
    week0: [
      { n: 1, task: 'Read the briefing', mins: 5, by: day(0) },
      { n: 2, task: 'Decide the two waiting cards', mins: 10, by: day(1) },
      { n: 3, task: 'Reply to Robyn', mins: 5, by: day(1) },
      { n: 4, task: 'Skim the research note', mins: 10, by: day(2) },
      { n: 5, task: 'Enter the pilot readiness meeting', mins: 20, by: day(3) },
    ],
    order: ['Learner safety and quality', 'Curriculum development', 'Institutional partnerships', 'Independent research', 'Sustainable growth'],
    rhythm: [{ label: 'Briefing and decisions', mins: 20 }, { label: 'Team conversations', mins: 20 }, { label: 'Deep work', mins: 20 }],
    departments: [
      ['00', 'Executive'], ['01', 'Company Brain'], ['02', 'Workforce'], ['03', 'Research & Innovation'], ['04', 'Technology & Product'], ['05', 'Brand Studio'],
      ['06', 'Media & Marketing'], ['08', 'Partnerships'], ['09', 'Revenue & Sales'], ['10', 'IP Vault'], ['11', 'Finance & Operations'], ['12', 'Ethics & Governance'],
      ['13', 'Human Approval Centre'], ['14', 'Events'], ['15', 'Academy'], ['99', 'Archive'],
    ].map(([code, name], i) => ({ code, name, owner: 'Sample', mode: ['00', '02', '03', '12', '13', '15'].includes(code) ? 'Active' : code === '99' ? 'Records' : i % 3 ? 'Dormant' : 'Light', folder: '', inside: 'Sample department for the demo.' })),
    scorecard: [], safety: { externalWithoutApproval: 0, privacyIncidents: 0 },
    finance: { revenue: 0, newMonthly: 0, cap: 50, capOnce: 0, capApproved: true, capStatus: 'Sample cap', expected: 'Sample: no costs expected' },
    archive: { checked: ago(1440), status: 'Sample archive, read-only.' },
    library: [],
  };
})();
