#!/usr/bin/env python3
"""AUTONUITY HQ · System Health & Business Continuity (Fri Dec 18, 2026; the founder's master upgrade, section 12:
"Introduce a dedicated System Health section" … "Display the date and time of the last verified successful backup and identify
any information that remains unprotected." … "Never report successful backups, completed automations or resolved issues
without verification.")

Fourteen checks, from the HQ's records and read-only tests. Each gives a status from the founder's legend, what it found, the
evidence and, when a person is needed, who and what.

  build      page data: Interface/hq-health-data.js (with --fictional: 02_Workforce/Test_Sandbox/hq-health-test.js)
  drill      unpacks the last checkpoint's HQ part into a temporary folder, compares every file with the checkpoint's
             fingerprints, runs three checks on the copy and records the result. The live HQ is never touched.
  fix        the only repairs it makes on its own: page data older than its records is rebuilt with the HQ's own builders
             (derived files only), checked again and logged in 02_Workforce/System_Health/fixes.json.
  heartbeat  --task ID: a scheduled session records that it ran (the last line of its prompt).

It never deletes, never sends anything anywhere, never changes a permission and never reads the Keychain.
Run: /usr/bin/python3 -I -B 02_Workforce/tools/system_health.py build
"""
import argparse, datetime as dt, glob, hashlib, json, os, re, sqlite3, subprocess, sys, tempfile, time, urllib.parse, zoneinfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
TZ = zoneinfo.ZoneInfo('America/Toronto')
PY = '/usr/bin/python3'
ORDER = ('critical', 'at_risk', 'attention', 'awaiting_founder', 'in_progress', 'scheduled', 'done')
LABEL = {'done': 'On track', 'in_progress': 'In progress', 'attention': 'Needs attention', 'at_risk': 'At risk', 'critical': 'Urgent',
         'awaiting_founder': 'Waiting for your decision', 'scheduled': 'Scheduled'}
WARN = ('critical', 'at_risk', 'attention', 'awaiting_founder')
EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
REF_ID = re.compile(r'^(T|D|TH|MT|CP|DR|AQ|OC|MI|LR|WS|DEP|EAI-[A-Z]+)-\d{2,4}$')   # a record's id, not a file


def P(root, *a):
    return os.path.join(root, *a)


def jload(path, default=None):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def page_json(path):
    try:
        with open(path, encoding='utf-8') as fh:
            t = fh.read()
        return json.loads(t[t.index('{'):t.rstrip().rstrip(';').rindex('}') + 1])
    except (OSError, ValueError):
        return None


def at(s):
    try:
        d = dt.datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=TZ)


def worst(states):
    states = [s for s in states if s]
    return min(states, key=ORDER.index) if states else 'done'


def check(cid, area, status, headline, lines=(), action=None, who=None, evidence=None):
    return {'id': cid, 'area': area, 'status': status, 'label': LABEL[status], 'headline': headline, 'lines': [x for x in lines if x],
            'action': action, 'who': who, 'evidence': evidence}


def names(root):
    wf = page_json(P(root, 'Interface', 'hq-workforce.js')) or {}
    n = {r['id']: r.get('name') or r.get('title') or r['id'] for r in wf.get('roles') or [] if isinstance(r, dict) and r.get('id')}
    n.update({'founder': 'You', 'cos': n.get('cos', 'Timothée')})
    return n


def cfg(root):
    return jload(P(root, '02_Workforce', 'System_Health', 'health.json'), {}) or {}


def runs(root, since=None):
    """Every recorded automatic run (Boardroom, Inbox replies, follow-through), with its time, member, cost and result."""
    out = []
    for kind, folder in (('Boardroom', 'Boardroom'), ('Inbox reply', 'Inbox_Responder'), ('Follow-through', 'Followthrough')):
        for f in sorted(glob.glob(P(root, '02_Workforce', folder, 'Runs', '*.json'))):
            d = jload(f)
            if not isinstance(d, dict) or d.get('test'):
                continue
            t = at(d.get('started'))
            if since and (not t or t < since):
                continue
            atts = [a for a in d.get('attempts') or [] if isinstance(a, dict)]
            cost = d.get('cost_usd') if isinstance(d.get('cost_usd'), (int, float)) else sum(a['cost_usd'] for a in atts if isinstance(a.get('cost_usd'), (int, float)))
            o = str(d.get('outcome') or '')
            if kind == 'Boardroom':
                failed = d.get('ok') is False or bool(d.get('error'))
            elif kind == 'Inbox reply':
                failed = o in ('', 'not answered') or 'fail' in o or 'error' in o
            else:
                failed = not o or bool(re.search(r'fail|error|not added|not ', o))
            out.append({'kind': kind, 'file': os.path.relpath(f, root), 'at': t, 'by': d.get('by') or (atts[0].get('by') if atts else None),
                        'cost': float(cost or 0), 'failed': failed, 'outcome': o or ('ok' if not failed else 'failed'),
                        'why': str(d.get('why') or d.get('error') or '')[:160], 'staff': bool(d.get('staff') or d.get('colleague') or d.get('routed'))})
    return out


# ---------------------------------------------------------------- the fourteen checks

def c_automations(root, when, rs):
    week = [r for r in rs if r['at'] and r['at'] >= when - dt.timedelta(days=7)]
    bad = [r for r in week if r['failed']]
    lines = [f"{r['kind']} · {r['at']:%a %b %d %H:%M} · {r['outcome']}{(' · ' + r['why']) if r['why'] else ''}" for r in bad[:5]]
    if bad:
        return check('automations', 'Failed automations', 'attention', f'{len(bad)} of {len(week)} automatic runs failed in the last 7 days', lines,
                     'Timothée reads each run record and reruns or reports it.', 'cos', bad[0]['file'])
    return check('automations', 'Failed automations', 'done', f'No failed runs in the last 7 days ({len(week)} automatic runs)',
                 [f"Boardroom {sum(1 for r in week if r['kind'] == 'Boardroom')} · Inbox replies {sum(1 for r in week if r['kind'] == 'Inbox reply')} · "
                  f"follow-through {sum(1 for r in week if r['kind'] == 'Follow-through')}"], evidence='02_Workforce/*/Runs/')


def c_tasks(root, when, nm):
    items = [t for t in (jload(P(root, '02_Workforce', 'Work', 'tasks.json'), {}) or {}).get('items') or [] if not t.get('test')]
    open_ = [t for t in items if t.get('state') != 'done']
    late = sorted((t for t in open_ if t.get('due') and t['due'] < when.date().isoformat()), key=lambda t: t['due'])
    lines = [f"{t['id']} · {t.get('title', '')[:90]} · " + (f"waits for {nm.get(t['handoff_to'], t['handoff_to'])}'s review" if t.get('state') == 'waiting' and t.get('handoff_to')
             else nm.get(t.get('owner'), t.get('owner'))) + f" · due {t['due']}" for t in late[:5]]
    head = f"{len(open_)} open: {sum(1 for t in open_ if t.get('state') == 'doing')} in progress, {sum(1 for t in open_ if t.get('state') == 'waiting')} waiting, {len(late)} late"
    return check('tasks', 'Incomplete tasks', 'attention' if late else 'done', head, lines,
                 'Each owner finishes or re-dates a late task with a reason.' if late else None, 'cos' if late else None, '02_Workforce/Work/tasks.json')


def _last_due(cron, when, first=None):
    """The latest time a simple weekday or Sunday cron (M H * * DOW) was due, at or before now."""
    m = re.match(r'^(\d+) (\d+) \* \* (\S+)$', str(cron or ''))
    if not m:
        return None
    mi, h, dow = int(m.group(1)), int(m.group(2)), m.group(3)
    days = {'1-5': {0, 1, 2, 3, 4}, '0': {6}, '*': set(range(7))}.get(dow)
    if days is None:
        return None
    for back in range(0, 9):
        d = (when - dt.timedelta(days=back)).replace(hour=h, minute=mi, second=0, microsecond=0)
        if d.weekday() in days and d <= when:
            return None if first and d < first else d
    return None


def _next_due(cron, when):
    m = re.match(r'^(\d+) (\d+) \* \* (\S+)$', str(cron or ''))
    days = {'1-5': {0, 1, 2, 3, 4}, '0': {6}, '*': set(range(7))}.get(m.group(3)) if m else None
    if not days:
        return None
    for ahead in range(0, 9):
        d = (when + dt.timedelta(days=ahead)).replace(hour=int(m.group(2)), minute=int(m.group(1)), second=0, microsecond=0)
        if d.weekday() in days and d > when:
            return d
    return None


def _evidence(root, sid, hb):
    """When a scheduled task last left its record."""
    if hb.get(sid):
        return at(hb[sid].get('at')), '02_Workforce/System_Health/heartbeats.json'
    if sid == 'daily-brief':
        best = None
        for f in glob.glob(P(root, '13_Human_Approval_Centre', 'Inbox', 'TH-*.json')):
            d = jload(f, {}) or {}
            if str(d.get('subject', '')).startswith('Daily brief') and at(d.get('created')) and (not best or at(d['created']) > best[0]):
                best = (at(d['created']), os.path.relpath(f, root))
        return best or (None, None)
    if sid == 'business-development':
        fs = sorted(glob.glob(P(root, '09_Revenue_and_Sales', 'Client_Pipeline', 'Research', '*_team_research.json')))
        return (dt.datetime.fromtimestamp(os.path.getmtime(fs[-1]), TZ), os.path.relpath(fs[-1], root)) if fs else (None, None)
    if sid == 'weekly-ceo-meeting':
        it = [x for x in (jload(P(root, '00_Executive', 'Weekly_CEO_Meeting', 'index.json'), {}) or {}).get('items') or [] if x.get('date')]
        if it:
            x = max(it, key=lambda x: x['date'])
            return at(x['date'] + 'T23:59:00'), x.get('path')
    return None, None


def c_schedules(root, when):
    sch = jload(P(root, '02_Workforce', 'schedules.json'), {}) or {}
    hb = jload(P(root, '02_Workforce', 'System_Health', 'heartbeats.json'), {}) or {}
    notes = cfg(root).get('schedule_notes') or {}
    lines, states = [], []
    for s in sch.get('items') or []:
        sid, title = s.get('id'), s.get('title') or s.get('id')
        if not s.get('created') or not s.get('enabled'):
            states.append('scheduled')
            lines.append(f"{title}: not running yet ({str(s.get('when') or '')[:80]})")
            continue
        first = at((notes.get(sid) or {}).get('first_run')) or at(s.get('created_at'))
        due = _last_due(s.get('cron'), when - dt.timedelta(hours=2), first)   # two hours' grace: the app runs them "at about" the time
        seen, ev = _evidence(root, sid, hb)
        if not due:
            states.append('scheduled')
            nx = _next_due(s.get('cron'), max(when, first or when))
            lines.append(f"{title}: first run {(notes.get(sid) or {}).get('first_run_text') or (f'{nx:%a %b %d} at about {nx:%H:%M}' if nx else 'still to come')}")
        elif seen and seen >= due - dt.timedelta(minutes=30):
            states.append('done')
            lines.append(f"{title}: ran {seen:%a %b %d %H:%M}")
        else:
            states.append('attention')
            lines.append(f"{title}: no record since it was due {due:%a %b %d %H:%M}"
                         + (f" (last {seen:%a %b %d %H:%M})" if seen else '') + '. It may be waiting for a permission answer: its mode is not saved.')
    st = worst(states)
    return check('schedules', 'Scheduled task execution', 'attention' if 'attention' in states else ('done' if 'done' in states else st),
                 f"{sum(1 for x in states if x == 'done')} ran when due · {states.count('attention')} without a record · {states.count('scheduled')} not due yet",
                 lines, 'Open the task in the Claude app (Scheduled) to see whether it waits for a permission answer.' if 'attention' in states else None,
                 'founder' if 'attention' in states else None, '02_Workforce/schedules.json')


def c_agents(root, when, rs, nm):
    week = [r for r in rs if r['at'] and r['at'] >= when - dt.timedelta(days=7) and r['by']]
    by = {}
    for r in week:
        b = by.setdefault(r['by'], {'n': 0, 'usd': 0.0, 'failed': 0})
        b['n'] += 1
        b['usd'] += r['cost']
        b['failed'] += r['failed']
    top = sorted(by.items(), key=lambda kv: -kv[1]['n'])
    lines = [f"{nm.get(k, k)}: {v['n']} run{'s' if v['n'] != 1 else ''}, US${v['usd']:.2f}" + (f", {v['failed']} failed" if v['failed'] else '') for k, v in top[:6]]
    if len(top) > 6:
        lines.append(f'{len(top) - 6} more members ran too.')
    lines.append('Each member’s weekly review is in Team › Weekly reviews.')
    return check('agents', 'Agent activity and performance', 'attention' if any(v['failed'] for v in by.values()) else 'done',
                 f"{len(week)} runs by {len(by)} member{'s' if len(by) != 1 else ''} in the last 7 days", lines, evidence='02_Workforce/*/Runs/')


def c_limits(root, when, rs):
    today = when.date()
    br = jload(P(root, '02_Workforce', 'boardroom.json'), {}) or {}
    ib = jload(P(root, '02_Workforce', 'inbox_responder.json'), {}) or {}
    n_br = sum(1 for r in rs if r['kind'] == 'Boardroom' and r['at'] and r['at'].date() == today)
    n_st = sum(1 for r in rs if r['kind'] == 'Inbox reply' and r['staff'] and r['at'] and r['at'].date() == today)
    lim_br, lim_st = int(br.get('runs_per_day') or 40), int(ib.get('staff_runs_per_day') or 20)
    states = ['attention' if n_br >= 0.8 * lim_br else 'done', 'attention' if n_st >= 0.8 * lim_st else 'done']
    lines = [f'Boardroom runs today: {n_br} of {lim_br}', f'Staff Inbox runs today: {n_st} of {lim_st}']
    cli = cfg(root).get('cli_signin') or {}
    exp = at(cli.get('expires'))
    if exp:
        left = (exp - when).total_seconds() / 86400
        states.append('critical' if left <= 1 else 'attention' if left <= 7 else 'done')
        lines.append(f"Command-line sign-in (Inbox replies, follow-through, Boardroom): ends {exp:%a %b %d, %Y at %H:%M}, in {max(0, int(left))} days"
                     + (f" · reminder {cli['reminder']}" if cli.get('reminder') else ''))
    st = worst(states)
    return check('limits', 'Usage limits', st, 'Within every limit' if st == 'done' else 'A limit is close', lines,
                 'Renew the Claude command-line sign-in (claude auth login)' if exp and (exp - when).days <= 7 else None,
                 'founder' if exp and (exp - when).days <= 7 else None, '02_Workforce/boardroom.json, inbox_responder.json')


def c_costs(root, when, rs):
    day = sum(r['cost'] for r in rs if r['at'] and r['at'].date() == when.date())
    week = sum(r['cost'] for r in rs if r['at'] and r['at'] >= when - dt.timedelta(days=7))
    total = sum(r['cost'] for r in rs)
    lines = [f'Model runs: US${day:.2f} today · US${week:.2f} in 7 days · US${total:.2f} since the first recorded run',
             'Each run is capped at the budget in its switch file. No monthly budget for model runs is set.']
    gem = jload(P(root, '02_Workforce', 'gemini.json'), {}) or {}
    card = jload(P(root, '13_Human_Approval_Centre', 'Decisions', f"{gem.get('activation_card', 'D-0011')}.json"), {}) or {}
    lines.append('Gemini research: on, by your Confirm' if (card.get('decision') or {}).get('choice') == 'confirm' else
                 f"Gemini research: off until your Confirm on {gem.get('activation_card', 'D-0011')} · US$0")
    db = P(root, '09_Revenue_and_Sales', 'Income', 'data', 'income.sqlite')
    if os.path.exists(db):
        c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
        try:
            # Fri Dec 18, 2026: costs you recorded that still stand; a corrected cost and its correction are left out
            has_rev = 'reverses' in {r[1] for r in c.execute('PRAGMA table_info(expenses)')}
            stand = (" AND reverses IS NULL AND exp_id NOT IN (SELECT reverses FROM expenses WHERE reverses IS NOT NULL)"
                     if has_rev else '')
            n, s = c.execute("SELECT COUNT(*), COALESCE(SUM(amount_minor), 0) FROM expenses WHERE COALESCE(fictional, 0) = 0"
                             " AND kind <> 'time'" + stand).fetchone()
        finally:
            c.close()
        lines.append(f'Operating expenses recorded: {n}' + (f', CAD {s / 100:,.2f}' if n else ' (none yet)'))
    return check('costs', 'API and operating costs', 'done', f'US${week:.2f} of model runs in the last 7 days', lines, evidence='02_Workforce/*/Runs/')


def _local_refs(root):
    """Local files the page and the records point to."""
    refs = []
    try:
        html = open(P(root, 'HQ_Home.html'), encoding='utf-8').read()
    except OSError:
        html = ''
    for m in re.finditer(r'''(?:src|href)=["']([^"'#?]+)''', html):
        u = m.group(1)
        if not re.match(r'^(https?:|mailto:|tel:|data:|javascript:|/)', u) and '"' not in u and '+' not in u:
            refs.append(('HQ_Home.html', urllib.parse.unquote(u)))
    for t in (jload(P(root, '02_Workforce', 'Work', 'tasks.json'), {}) or {}).get('items') or []:
        for u in t.get('links') or []:
            if isinstance(u, str) and not re.match(r'^(https?:|mailto:)', u) and not REF_ID.match(u.strip()):
                refs.append((t.get('id'), u.split('#')[0]))
    for f in glob.glob(P(root, '13_Human_Approval_Centre', 'Decisions', 'D-*.json')):
        d = jload(f, {}) or {}
        v = (d.get('versions') or [{}])[-1]
        if isinstance(v.get('doc'), str):
            refs.append((d.get('id'), v['doc']))
    return refs


def c_links(root):
    refs = _local_refs(root)
    refs = sorted(set(refs))
    missing = [(w, u) for w, u in refs if not os.path.exists(P(root, u)) and not os.path.exists(os.path.expanduser(u))]
    # Fri Dec 18, 2026 (the founder: retired material is removed from HQ): a file moved to a Retired_from_HQ_* folder beside
    # the HQ is counted as moved out, not broken. Older records keep their links as written.
    out = glob.glob(os.path.join(os.path.dirname(os.path.abspath(root)), 'Retired_from_HQ_*'))
    moved = [(w, u) for w, u in missing if any(os.path.exists(os.path.join(r, u)) for r in out)]
    bad = [x for x in missing if x not in moved]
    lines = [f'{w}: {u}' for w, u in bad[:6]] + ([f'{len(bad) - 6} more'] if len(bad) > 6 else [])
    if moved:
        lines.append(f'{len(moved)} link{"s" if len(moved) != 1 else ""} in older records lead to files moved out of HQ on purpose')
    return check('links', 'Broken links', 'attention' if bad else 'done',
                 f'{len(bad)} of {len(refs)} local links lead nowhere' if bad else f'All {len(refs) - len(moved)} local links lead to a file', lines,
                 'Timothée corrects each link, or records where the file went.' if bad else None, 'cos' if bad else None,
                 'HQ_Home.html, tasks, decision cards')


STALE = [  # (page data, the records it is built from, the builder that rebuilds it)
    ('Interface/hq-workforce.js', ['02_Workforce/Work/tasks.json', '13_Human_Approval_Centre/Decisions', '13_Human_Approval_Centre/Inbox',
                                   '13_Human_Approval_Centre/Boardroom', '13_Human_Approval_Centre/Drafts/drafts.json'], ['02_Workforce/tools/workforce.py', 'render']),
    ('Interface/hq-client-pipeline-data.js', ['09_Revenue_and_Sales/Client_Pipeline/prospects.json', '09_Revenue_and_Sales/Income/data/income.sqlite'],
     ['02_Workforce/tools/client_pipeline.py', 'build']),
]


def _newest(root, rel):
    p = P(root, rel)
    if os.path.isdir(p):
        ts = [os.path.getmtime(f) for f in glob.glob(os.path.join(p, '*.json'))]
        return max(ts) if ts else 0
    return os.path.getmtime(p) if os.path.exists(p) else 0


def stale(root):
    out = []
    for page, srcs, cmd in STALE:
        if not os.path.exists(P(root, page)):
            continue
        pg, src = os.path.getmtime(P(root, page)), max(_newest(root, s) for s in srcs)
        if src - pg > 60:
            out.append({'page': page, 'behind_seconds': int(src - pg), 'cmd': cmd})
    return out


def c_errors(root):
    bad = []
    files = [P(root, 'Interface', 'hq-workforce.js')] + sorted(glob.glob(P(root, 'Interface', 'hq-*-data.js')))
    for f in files:
        if os.path.exists(f) and page_json(f) is None:
            bad.append(os.path.relpath(f, root))
    st = stale(root)
    lines = [f'{b}: the page cannot read it' for b in bad] + [f"{s['page']}: {s['behind_seconds'] // 60} min older than its records (fix rebuilds it)" for s in st]
    status = 'critical' if bad else 'attention' if st else 'done'
    return check('errors', 'Technical errors', status,
                 f'{len(bad)} page data file{"s" if len(bad) != 1 else ""} unreadable' if bad else (f'{len(st)} page data file{"s" if len(st) != 1 else ""} behind' if st else f'All {len(files)} page data files read correctly'),
                 lines, ('Timothée rebuilds it from the records.' if bad else 'Rebuilt automatically by the next fix run.') if status != 'done' else None,
                 'cos' if status != 'done' else None, 'Interface/')


def audit_chain(root):
    path = P(root, '13_Human_Approval_Centre', 'Audit', 'audit.jsonl')
    if not os.path.exists(path):
        return True, 0, 'no entries yet'
    prev, n = 'genesis', 0
    with open(path, encoding='utf-8') as fh:
        for i, line in enumerate(l for l in fh.read().splitlines() if l.strip()):
            try:
                e = json.loads(line)
            except ValueError:
                return False, i + 1, f'entry {i + 1} cannot be read'
            h = hashlib.sha256((prev + json.dumps({k: v for k, v in e.items() if k != 'hash'}, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()
            if e.get('prev') != prev or e.get('hash') != h or e.get('seq') != i + 1:
                return False, i + 1, f'chain broken at entry {i + 1}'
            prev, n = e['hash'], n + 1
    return True, n, 'chain intact'


def vault(root, run=True):
    tool = P(root, '10_IP_Vault', 'tools', 'vault_tool.py')
    if not run or not os.path.exists(tool):
        return None
    try:
        r = subprocess.run([PY, '-I', '-B', tool, 'verify'], capture_output=True, text=True, timeout=180, cwd=root)
    except (OSError, subprocess.TimeoutExpired):
        return {'ok': False, 'text': 'the vault check did not finish'}
    m = re.search(r'(\d+) of (\d+) fingerprints unchanged', r.stdout)
    miss = re.findall(r'(EAI-[A-Z]+-\d+): (.+)', r.stdout)
    return {'ok': bool(m), 'same': int(m.group(1)) if m else None, 'of': int(m.group(2)) if m else None, 'issues': miss}


def c_integrity(root, run_vault=True):
    lines, states = [], []
    ok, n, msg = audit_chain(root)
    states.append('done' if ok else 'critical')
    lines.append(f'Audit trail: {n} entries, {msg}')
    db = P(root, '09_Revenue_and_Sales', 'Income', 'data', 'income.sqlite')
    if os.path.exists(db):
        c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
        try:
            q = c.execute('PRAGMA quick_check').fetchone()[0]
        finally:
            c.close()
        states.append('done' if q == 'ok' else 'critical')
        lines.append(f'Income store: {q}')
    regs = ['02_Workforce/Work/tasks.json', '13_Human_Approval_Centre/Actions/actions.json', '13_Human_Approval_Centre/Drafts/drafts.json',
            '09_Revenue_and_Sales/Client_Pipeline/prospects.json']
    regs += [os.path.relpath(f, root) for f in glob.glob(P(root, '13_Human_Approval_Centre', 'Decisions', 'D-*.json'))]
    regs += [os.path.relpath(f, root) for f in glob.glob(P(root, '13_Human_Approval_Centre', 'Boardroom', 'MT-*.json'))]
    unread = [r for r in regs if os.path.exists(P(root, r)) and jload(P(root, r)) is None]
    states.append('critical' if unread else 'done')
    lines.append(f'Registers: {sum(1 for r in regs if os.path.exists(P(root, r)))} read correctly' if not unread else f"Registers that cannot be read: {', '.join(unread[:4])}")
    v = vault(root, run_vault)
    if v:
        known = set((cfg(root).get('vault_known') or {}).keys())
        other = [i for i in v.get('issues') or [] if i[0] not in known]
        states.append('at_risk' if (not v['ok'] or other) else ('awaiting_founder' if v.get('issues') else 'done'))
        lines.append(f"IP Vault: {v.get('same')} of {v.get('of')} fingerprints unchanged" if v['ok'] else f"IP Vault: {v.get('text', 'not read')}")
        lines += [f'{i[0]}: {i[1][:110]}' + (' · known since Dec 16; your decision' if i[0] in known else '') for i in (v.get('issues') or [])[:4]]
    st = worst(states)
    return check('integrity', 'Data integrity', st, 'Records intact' if st in ('done', 'awaiting_founder') else 'A record needs repair', lines,
                 'Known IP Vault fingerprint differences are waiting for your decision.' if st == 'awaiting_founder' else
                 ('Timothée restores the damaged record from the last checkpoint, on your word.' if st != 'done' else None),
                 'founder' if st == 'awaiting_founder' else ('cos' if st != 'done' else None), '13_Human_Approval_Centre/Audit/audit.jsonl, 10_IP_Vault')


def changed_since(root, t):
    """Files in the HQ changed after a checkpoint was made: changes not yet in any checkpoint."""
    n, by = 0, {}
    cut = t.timestamp()
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ('__pycache__',)]
        for f in files:
            if f == '.DS_Store':
                continue
            try:
                if os.path.getmtime(os.path.join(base, f)) > cut:
                    n += 1
                    top = os.path.relpath(base, root).split(os.sep)[0]
                    by[top] = by.get(top, 0) + 1
            except OSError:
                pass
    return n, by


def c_backup(root, when):
    b = jload(P(root, '02_Workforce', 'System_Health', 'backups.json'), {}) or {}
    good = [c for c in b.get('checkpoints') or [] if (c.get('verified') or {}).get('ok')]
    if not good:
        return check('backup', 'Backup status', 'critical', 'No verified checkpoint', ['Nothing can be restored yet.'],
                     'Timothée makes and verifies a checkpoint: hq_backup.py make.', 'cos', '02_Workforce/System_Health/backups.json')
    c = max(good, key=lambda c: c['made'])
    made, ver = at(c['made']), at(c['verified']['verified_at'])
    n, by = changed_since(root, made)
    lines = [f"Last verified checkpoint: {made:%a %b %d, %Y at %H:%M} ({c.get('files', 0):,} files; read back {ver:%H:%M}, {c['verified'].get('differences', 0)} differences)",
             f"Changed since, not in any checkpoint yet: {n:,} files" + (f" ({', '.join(f'{k} {v}' for k, v in sorted(by.items(), key=lambda kv: -kv[1])[:4])})" if by else '')]
    lines += [f'Not protected: {x}' for x in b.get('not_covered') or []]
    age = (when - made).days
    st = 'at_risk' if not c.get('off_device') else ('attention' if age > 7 else 'done')
    return check('backup', 'Backup status', st, f'Last verified backup {made:%a %b %d at %H:%M}' + (' · on this Mac only' if not c.get('off_device') else ''),
                 lines, 'An off-device, encrypted copy needs your decision on a card (see Outstanding technical dependencies).' if not c.get('off_device') else None,
                 'founder' if not c.get('off_device') else None, '02_Workforce/System_Health/backups.json')


def c_recovery(root, when):
    plan = P(root, '02_Workforce', 'System_Health', 'Recovery_Plan.md')
    drills = (jload(P(root, '02_Workforce', 'System_Health', 'restore_drills.json'), {}) or {}).get('drills') or []
    last = drills[-1] if drills else None
    lines = ['Recovery plan: 02_Workforce/System_Health/Recovery_Plan.md' if os.path.exists(plan) else 'Recovery plan: missing']
    if last:
        t = at(last['at'])
        lines.append(f"Last restore drill: {t:%a %b %d at %H:%M}, {'passed' if last.get('ok') else 'FAILED'} · {last.get('files_compared', 0):,} files compared, "
                     f"{last.get('differences', 0)} differences · {', '.join(f'{k} {v}' for k, v in (last.get('smoke') or {}).items())}")
    ok = os.path.exists(plan) and last and last.get('ok') and (when - at(last['at'])).days <= 30
    return check('recovery', 'Recovery readiness', 'done' if ok else 'attention',
                 'A restore was tested and passed' if ok else ('No restore drill in the last 30 days' if os.path.exists(plan) else 'No recovery plan'),
                 lines, None if ok else 'Timothée runs the drill: system_health.py drill.', None if ok else 'cos', '02_Workforce/System_Health/restore_drills.json')


def c_security(root, home=None):
    lines, states = [], []
    for f in ((os.path.join(home, 'Desktop', 'Autonuity HQ', '.claude', 'settings.json'),
               os.path.join(home, 'Desktop', 'Autonuity HQ', 'Phase-1_Discovery_and_Architecture', '.claude', 'settings.json')) if home else ()):
        d = jload(f)
        if d is None:
            continue
        hooks = json.dumps((d.get('hooks') or {}).get('PreToolUse') or [])
        has = 'preaction_check' in hooks
        states.append('done' if has else 'critical')
        lines.append(f"Pre-action check: {'set' if has else 'MISSING'} in {os.path.relpath(f, home)}")
    pol = jload(P(root, '02_Workforce', 'policy.json'), {}) or {}
    states.append('done' if pol.get('external_actions_enabled') is False else 'critical')
    lines.append('External actions: off' if pol.get('external_actions_enabled') is False else 'External actions: ON')
    db = P(root, '09_Revenue_and_Sales', 'Income', 'data', 'income.sqlite')
    if os.path.exists(db):
        c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
        try:
            conf = {k: json.loads(v) for k, v in c.execute("SELECT key, value FROM config WHERE key IN ('release_hold','sends_enabled','live_jobs_enabled','payments_mode','qr_codes_active')")}
        finally:
            c.close()
        safe = conf.get('release_hold') is True and conf.get('sends_enabled') is False and conf.get('live_jobs_enabled') is False and conf.get('payments_mode') == 'sandbox'
        states.append('done' if safe else 'critical')
        lines.append(f"Income: release hold {'on' if conf.get('release_hold') else 'OFF'}, sends {'off' if conf.get('sends_enabled') is False else 'ON'}, "
                     f"live jobs {'off' if conf.get('live_jobs_enabled') is False else 'ON'}, payments {conf.get('payments_mode')}")
    leaks = []
    for f in [P(root, 'Interface', 'hq-workforce.js')] + glob.glob(P(root, 'Interface', 'hq-*-data.js')):
        try:
            t = open(f, encoding='utf-8').read()
        except OSError:
            continue
        found = {e for e in EMAIL.findall(t) if not e.lower().endswith(('.png', '.jpg', '.svg'))}
        if found:
            leaks.append(f'{os.path.relpath(f, root)} ({len(found)})')
    states.append('attention' if leaks else 'done')
    lines.append('Page data: no email addresses' if not leaks else f"Page data with email addresses: {', '.join(leaks[:4])}")
    for k in cfg(root).get('known') or []:
        states.append(k.get('status') or 'attention')
        lines.append(k.get('what', ''))
    st = worst(states)
    return check('security', 'Security and privacy', st, 'Every safeguard is in place' if st == 'done' else ('A safeguard is off' if st == 'critical' else 'Safeguards in place, with notes'),
                 lines, None if st == 'done' else 'Timothée reports each note to you with its evidence; nothing is changed without your word.', None if st == 'done' else 'cos',
                 '.claude/settings.json, 02_Workforce/policy.json')


def c_integrations(root, when):
    lines, states = [], []
    gem = jload(P(root, '02_Workforce', 'gemini.json'), {}) or {}
    card = jload(P(root, '13_Human_Approval_Centre', 'Decisions', f"{gem.get('activation_card', 'D-0011')}.json"), {}) or {}
    on = (card.get('decision') or {}).get('choice') == 'confirm'
    states.append('done' if on else 'awaiting_founder')
    lines.append('Gemini research: confirmed by you' if on else f"Gemini research: built and off, never tested against the live service; waits for {gem.get('activation_card', 'D-0011')}")
    cli = cfg(root).get('cli_signin') or {}
    exp = at(cli.get('expires'))
    if exp:
        left = (exp - when).days
        states.append('critical' if left <= 1 else 'attention' if left <= 7 else 'done')
        lines.append(f'Claude command line (Inbox replies, follow-through, Boardroom): signed in until {exp:%b %d, %Y}')
    sch = {s.get('id'): s for s in (jload(P(root, '02_Workforce', 'schedules.json'), {}) or {}).get('items') or []}
    if 'inbox-check' in sch and not sch['inbox-check'].get('created'):
        states.append('scheduled')
        lines.append('Email: no mailbox connected yet, so the inbox check does not run')
    st = worst(states)
    return check('integrations', 'Integration failures', st, 'No integration has failed' if st in ('done', 'awaiting_founder', 'scheduled') else 'An integration needs attention',
                 lines, 'Gemini starts only with your Confirm on its card.' if st == 'awaiting_founder' else None, 'founder' if st == 'awaiting_founder' else None,
                 '02_Workforce/gemini.json')


def c_dependencies(root, nm):
    deps = [d for d in cfg(root).get('dependencies') or [] if d.get('status') != 'done']
    lines = [f"{d.get('what')} · {nm.get(d.get('owner'), d.get('owner'))} · since {d.get('since')}" + (f" · {d['note']}" if d.get('note') else '') for d in deps]
    st = worst([d.get('status') or 'attention' for d in deps]) if deps else 'done'
    return check('dependencies', 'Outstanding technical dependencies', st, f'{len(deps)} open' if deps else 'None open', lines,
                 evidence='02_Workforce/System_Health/health.json')


def compute(root, when=None, run_vault=True, home=None):
    when = when or dt.datetime.now(TZ)
    nm, rs = names(root), runs(root)
    checks = [c_automations(root, when, rs), c_tasks(root, when, nm), c_schedules(root, when), c_agents(root, when, rs, nm),
              c_limits(root, when, rs), c_costs(root, when, rs), c_links(root), c_errors(root), c_integrity(root, run_vault),
              c_backup(root, when), c_recovery(root, when), c_security(root, home), c_integrations(root, when), c_dependencies(root, nm)]
    warn = sorted((c for c in checks if c['status'] in WARN), key=lambda c: ORDER.index(c['status']))
    fixes = (jload(P(root, '02_Workforce', 'System_Health', 'fixes.json'), {}) or {}).get('fixes') or []
    b = next(c for c in checks if c['id'] == 'backup')
    return {'format': 'autonuity.health.page.v1', 'generated': when.isoformat(timespec='seconds'), 'overall': worst([c['status'] for c in checks]),
            'last_backup': b['headline'], 'checks': checks, 'warnings': [c['id'] for c in warn],
            'fixed': [f for f in fixes if f.get('verified')][-5:], 'legend': LABEL,
            'rules': 'Records and read-only checks only. Nothing here sends, deletes or changes a permission.'}


# ---------------------------------------------------------------- writing, drill, fix, heartbeat

def write(path, data, var='HQ_HEALTH', who='system_health.py'):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.hq-health-', dir=os.path.dirname(path))
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        fh.write(f'/* AUTONUITY™ HQ · written by 02_Workforce/tools/{who} from records. Do not edit by hand. */\n'
                 f'window.{var} = ' + json.dumps(data, ensure_ascii=False) + ';\n')
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.sh-', dir=os.path.dirname(path))
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def drill(root, when=None):
    """Restore the last verified checkpoint's HQ part into a temporary folder and prove it works. The live HQ is not touched."""
    import hq_backup as B
    when = when or dt.datetime.now(TZ)
    b = jload(P(root, '02_Workforce', 'System_Health', 'backups.json'), {}) or {}
    good = [c for c in b.get('checkpoints') or [] if (c.get('verified') or {}).get('ok')]
    if not good:
        raise SystemExit('no verified checkpoint to drill')
    cp = max(good, key=lambda c: c['made'])['path']
    man = jload(os.path.join(cp, 'MANIFEST.json'))
    t0 = time.time()
    rec = {'at': when.isoformat(timespec='seconds'), 'checkpoint': os.path.basename(cp), 'part': 'HQ'}
    with tempfile.TemporaryDirectory(prefix='hq-restore-drill-') as tmp:
        dest = os.path.join(tmp, 'restored')      # the archive's names start with HQ/
        B.restore(cp, 'HQ', dest)
        hq = os.path.join(dest, 'HQ')
        want, n, bad = man['archives']['HQ']['list'], 0, []
        for name, w in want.items():
            p = os.path.join(dest, name)
            if 'link' in w:
                ok = os.path.islink(p) and os.readlink(p) == w['link']
            else:
                try:
                    with open(p, 'rb') as fh:
                        ok = hashlib.sha256(fh.read()).hexdigest() == w['sha256']
                except OSError:
                    ok = False
            n += 1
            if not ok:
                bad.append(name)
        smoke = {}
        tool = os.path.join(hq, '02_Workforce', 'tools', 'workforce.py')
        if os.path.exists(tool):   # the restored copy's own gate reads its own audit trail
            r = subprocess.run([PY, '-I', '-B', tool, '--root', hq, 'verify-audit'], capture_output=True, text=True, timeout=120)
            smoke['audit'] = 'intact' if r.returncode == 0 else 'FAILED'   # verify-audit exits 0 only for an unbroken chain
        else:
            smoke['audit'] = 'intact' if audit_chain(hq)[0] else 'FAILED'
        db = os.path.join(hq, '09_Revenue_and_Sales', 'Income', 'data', 'income.sqlite')
        c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
        try:
            smoke['income store'] = c.execute('PRAGMA quick_check').fetchone()[0]
        finally:
            c.close()
        smoke['page'] = 'present' if os.path.exists(os.path.join(hq, 'HQ_Home.html')) else 'MISSING'
    rec.update({'files_compared': n, 'differences': len(bad), 'problems': bad[:10], 'smoke': smoke, 'seconds': round(time.time() - t0, 1),
                'ok': not bad and n > 0 and smoke == {'audit': 'intact', 'income store': 'ok', 'page': 'present'}})
    path = P(root, '02_Workforce', 'System_Health', 'restore_drills.json')
    d = jload(path, {}) or {'format': 'autonuity.restore_drills.v1', 'drills': []}
    d['drills'].append(rec)
    save_json(path, d)
    return rec


def fix(root, when=None):
    """Rebuild page data that is older than its records, then check again. Nothing else is repaired automatically."""
    when = when or dt.datetime.now(TZ)
    done = []
    for s in stale(root):
        before = os.path.getmtime(P(root, s['page']))
        tool = os.path.join(HERE, os.path.basename(s['cmd'][0]))   # the HQ's own builder, run on this HQ
        r = subprocess.run([PY, '-I', '-B', tool, '--hq' if 'client_pipeline' in tool else '--root', root, s['cmd'][1]],
                           capture_output=True, text=True, timeout=300, cwd=root)
        after = os.path.getmtime(P(root, s['page'])) if os.path.exists(P(root, s['page'])) else before
        still = any(x['page'] == s['page'] for x in stale(root))
        done.append({'at': when.isoformat(timespec='seconds'), 'what': f"{s['page']} was {s['behind_seconds'] // 60} min behind its records; rebuilt",
                     'command': ' '.join(s['cmd']), 'exit': r.returncode, 'verified': r.returncode == 0 and after > before and not still})
    if done:
        path = P(root, '02_Workforce', 'System_Health', 'fixes.json')
        d = jload(path, {}) or {'format': 'autonuity.health.fixes.v1', 'fixes': []}
        d['fixes'] += done
        save_json(path, d)
    return done


def heartbeat(root, task, when=None):
    when = when or dt.datetime.now(TZ)
    known = {s.get('id') for s in (jload(P(root, '02_Workforce', 'schedules.json'), {}) or {}).get('items') or []}
    if task not in known:
        raise SystemExit(f'unknown scheduled task: {task}')
    path = P(root, '02_Workforce', 'System_Health', 'heartbeats.json')
    d = jload(path, {}) or {}
    d[task] = {'at': when.isoformat(timespec='seconds')}
    save_json(path, d)


def fictional_page(root):
    """The same checks on a small fictional HQ, for the page's fictional test mode. Nothing real is read."""
    when = dt.datetime(2026, 12, 18, 10, 0, tzinfo=TZ)
    with tempfile.TemporaryDirectory(prefix='health-fict-') as tmp:
        for sub in ('02_Workforce/Work', '02_Workforce/System_Health', '02_Workforce/Boardroom/Runs', 'Interface', '13_Human_Approval_Centre/Inbox'):
            os.makedirs(P(tmp, sub), exist_ok=True)
        save_json(P(tmp, '02_Workforce', 'Work', 'tasks.json'), {'items': [
            {'id': 'T-9001', 'title': 'Fictional: prepare a workbook', 'owner': 'curriculum', 'due': '2026-12-15', 'state': 'todo'},
            {'id': 'T-9002', 'title': 'Fictional: check a sponsor page', 'owner': 'partnerships', 'due': '2026-12-22', 'state': 'doing'}]})
        save_json(P(tmp, '02_Workforce', 'Boardroom', 'Runs', '20261218_090000_MT-9001_cro_answer.json'),
                  {'started': '2026-12-18T09:00:00-05:00', 'by': 'cro', 'cost_usd': 0.31, 'ok': True})
        save_json(P(tmp, '02_Workforce', 'System_Health', 'backups.json'), {'checkpoints': [
            {'path': '/fictional', 'made': '2026-12-18T06:00:00-05:00', 'files': 1200, 'off_device': False,
             'verified': {'ok': True, 'verified_at': '2026-12-18T06:01:00-05:00', 'differences': 0}}],
            'not_covered': ['Fictional: an off-device copy']})
        save_json(P(tmp, '02_Workforce', 'System_Health', 'health.json'), {
            'cli_signin': {'expires': '2026-12-23T00:31:00-05:00', 'reminder': 'T-9003'},
            'dependencies': [{'what': 'Fictional: a new app build', 'owner': 'cos', 'since': '2026-12-18', 'status': 'in_progress'}]})
        save_json(P(tmp, '02_Workforce', 'policy.json'), {'external_actions_enabled': False})
        d = compute(tmp, when, run_vault=False)
    d['fictional'] = True
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('cmd', choices=('build', 'status', 'drill', 'fix', 'heartbeat'))
    ap.add_argument('--fictional', action='store_true')
    ap.add_argument('--task')
    a = ap.parse_args(argv)
    if a.cmd == 'build':
        if a.fictional:
            d = fictional_page(a.root)
            write(P(a.root, '02_Workforce', 'Test_Sandbox', 'hq-health-test.js'), d)
            print(f"fictional health page: {len(d['checks'])} checks")
            return 0
        d = compute(a.root, home=os.path.expanduser('~'))
        write(P(a.root, 'Interface', 'hq-health-data.js'), d)
        print(f"system health: {LABEL[d['overall']]} · {len(d['warnings'])} warning(s): "
              + ', '.join(f"{c['area']} ({c['label']})" for c in d['checks'] if c['id'] in d['warnings']))
        return 0
    if a.cmd == 'status':   # read-only, for the daily brief and the weekly meeting: prints the warnings and writes nothing
        d = compute(a.root, home=os.path.expanduser('~'))
        print(f"system health: {LABEL[d['overall']]} · {d['last_backup']}")
        by = {c['id']: c for c in d['checks']}
        for c in (by[w] for w in d['warnings']):   # the most serious first
            print(f"- {c['label']} · {c['area']}: {c['headline']}" + (f" Next: {c['action']}" if c.get('action') else ''))
        return 0
    if a.cmd == 'drill':
        r = drill(a.root)
        print(f"restore drill: {'passed' if r['ok'] else 'FAILED'} · {r['files_compared']} files compared, {r['differences']} differences · {r['smoke']} · {r['seconds']} s")
        return 0 if r['ok'] else 1
    if a.cmd == 'fix':
        done = fix(a.root)
        print('\n'.join(f"{x['what']} · {'verified' if x['verified'] else 'NOT verified'}" for x in done) or 'nothing to fix')
        return 0 if all(x['verified'] for x in done) else 1
    if not a.task:
        raise SystemExit('heartbeat needs --task')
    heartbeat(a.root, a.task)
    print(f'heartbeat: {a.task}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
