#!/usr/bin/env python3
"""AUTONUITY HQ · Weekly performance reviews (Fri Dec 18, 2026; the founder's master upgrade, section 18: "Introduce weekly
performance reviews for every agent." … "Evaluate agents according to their actual roles." … "Prioritize meaningful outcomes over
activity volume.")

From records only: tasks and their outcomes, meeting contributions, Inbox messages, drafts, decision cards, run records (cost,
failures, reads the guard refused) and confirmed quality notes. Each of the ten criteria gets a rating with its evidence, or says
the records do not show it yet. There is no invented score, and no member is judged on another role's measures.

  build     the current week: 02_Workforce/Performance/Weekly/<YYYY-Www>.json and Interface/hq-team-review-data.js
            (with --fictional: 02_Workforce/Test_Sandbox/hq-team-review-test.js)
  note-add  a confirmed quality note with its evidence: --member --criterion --what --evidence [--cause] [--at]
"""
import argparse, datetime as dt, difflib, glob, json, os, sys, tempfile, zoneinfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import system_health as SH  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
TZ = zoneinfo.ZoneInfo('America/Toronto')
KIND = {'cro': 'revenue', 'partnerships': 'revenue', 'marketing': 'revenue', 'pr': 'revenue', 'founder_brand': 'revenue', 'cfo': 'finance',
        'research': 'research', 'curriculum': 'education', 'assessment': 'education', 'clo': 'education',
        'ethics': 'governance', 'legal': 'governance', 'rules': 'governance', 'judge': 'governance', 'quality': 'governance', 'security': 'privacy',
        'cos': 'operations', 'admin': 'operations', 'inbox': 'operations', 'memory': 'operations', 'cto': 'operations', 'cx': 'operations',
        'advisor': 'strategy', 'house': 'operations'}
SUCCESS = {'revenue': 'qualified opportunities, ready drafts and dated follow-ups, then money received',
           'finance': 'accurate records, labelled estimates and costs kept in view',
           'research': 'verified findings with their sources',
           'education': 'accurate, accessible learning material, reviewed before use',
           'governance': 'problems caught before they reach anyone, with evidence',
           'privacy': 'risks found and closed, and data kept to what is needed',
           'operations': 'work closed on time and records you can trust',
           'strategy': 'challenges you can use, with cited sources'}
CRITERIA = [('accuracy', 'Accuracy'), ('quality', 'Quality of completed deliverables'), ('timeliness', 'Timeliness'), ('initiative', 'Initiative'),
            ('problem_solving', 'Problem-solving'), ('collaboration', 'Collaboration'), ('resources', 'Resource consumption'),
            ('compliance', 'Compliance with company policies'), ('objectives', 'Contribution to business objectives'),
            ('impact', 'Measurable commercial or operational impact')]
COMMERCIAL = ('09_Revenue_and_Sales', 'Sponsorship', 'Client_Pipeline', 'Income', 'Pipeline', 'Workshop', '15_Academy')
NOTES = ('02_Workforce', 'Performance', 'notes.json')


def holder(t):
    """Who the task waits on: the colleague it was handed to while it waits for them, otherwise its owner."""
    return t.get('handoff_to') if t.get('state') == 'waiting' and t.get('handoff_to') else t.get('owner')


def access_refusals(root, a, b):
    """Reads the guard refused because they were outside a member's access, by member. A refused answer format
    (StructuredOutput over a length limit, then corrected) is not an access refusal and is not counted."""
    out = {}
    for f in glob.glob(SH.P(root, '02_Workforce', 'Boardroom', 'Runs', '*.json')) + glob.glob(SH.P(root, '02_Workforce', 'Inbox_Responder', 'Runs', '*.json')):
        d = SH.jload(f, {}) or {}
        if not isinstance(d, dict) or d.get('test'):
            continue
        parts = [d] + [x for x in d.get('attempts') or [] if isinstance(x, dict)]
        for x in parts:
            if not inside(x.get('started') or d.get('started'), a, b):
                continue
            for r in x.get('refused') if isinstance(x.get('refused'), list) else []:
                if isinstance(r, dict) and r.get('tool') != 'StructuredOutput':
                    who = x.get('by') or d.get('by')
                    out[who] = out.get(who, 0) + 1
    return out


def week_of(when):
    start = (when - dt.timedelta(days=when.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    y, w, _ = when.isocalendar()
    return f'{y}-W{w:02d}', start, start + dt.timedelta(days=7)


def inside(t, a, b):
    t = SH.at(t)
    return bool(t and a <= t < b)


def gather(root, when):
    wid, a, b = week_of(when)
    wf = SH.page_json(SH.P(root, 'Interface', 'hq-workforce.js')) or {}
    roles = [r for r in wf.get('roles') or [] if isinstance(r, dict) and r.get('id') and r['id'] in KIND]
    tasks = [t for t in (SH.jload(SH.P(root, '02_Workforce', 'Work', 'tasks.json'), {}) or {}).get('items') or [] if not t.get('test')]
    runs = [r for r in SH.runs(root) if r['at'] and a <= r['at'] < b]
    seen = {r['file'] for r in runs}
    logged = [x for x in (SH.jload(SH.P(root, '02_Workforce', 'Work', 'runs.json'), {}) or {}).get('items') or []
              if x.get('kind') == 'real' and not x.get('test') and inside(x.get('at'), a, b) and x.get('output') not in seen]
    entries = []
    for f in glob.glob(SH.P(root, '13_Human_Approval_Centre', 'Boardroom', 'MT-*.json')):
        m = SH.jload(f, {}) or {}
        entries += [dict(e, meeting=m.get('id')) for e in m.get('entries') or [] if inside(e.get('at'), a, b)]
    msgs = []
    for f in glob.glob(SH.P(root, '13_Human_Approval_Centre', 'Inbox', 'TH-*.json')):
        t = SH.jload(f, {}) or {}
        msgs += [dict(x, thread=t.get('id'), thread_with=t.get('with'), box=t.get('box')) for x in t.get('messages') or [] if inside(x.get('at'), a, b)]
    decisions = [SH.jload(f, {}) or {} for f in glob.glob(SH.P(root, '13_Human_Approval_Centre', 'Decisions', 'D-*.json'))]
    dr = SH.jload(SH.P(root, '13_Human_Approval_Centre', 'Drafts', 'drafts.json'), {}) or {}
    drafts = [x for x in (dr.get('items') or dr.get('drafts') or []) if isinstance(x, dict) and inside(x.get('created'), a, b)]
    notes = [n for n in (SH.jload(SH.P(root, *NOTES), {}) or {}).get('notes') or [] if inside(n.get('at'), a, b)]
    return {'week': wid, 'from': a, 'to': b, 'roles': roles, 'tasks': tasks, 'runs': runs, 'logged': logged, 'entries': entries,
            'messages': msgs, 'decisions': decisions, 'drafts': drafts, 'notes': notes, 'refused': access_refusals(root, a, b)}


def rate(r, *lines):
    return {'rating': r, 'evidence': [x for x in lines if x]}


def review(g, role, when):
    rid, today = role['id'], when.date().isoformat()
    a, b = g['from'], g['to']
    own = [t for t in g['tasks'] if t.get('owner') == rid]
    open_ = [t for t in g['tasks'] if t.get('state') != 'done' and holder(t) == rid]   # what waits on them now
    late = [t for t in open_ if t.get('due') and t['due'] < today]
    done = [t for t in own if t.get('state') == 'done' and inside(t.get('updated'), a, b)]
    on_time = [t for t in done if not t.get('due') or str(t.get('updated'))[:10] <= t['due']]
    with_out = [t for t in done if t.get('outcome')]
    linked = [t for t in with_out if t.get('links')]
    created = [t for t in g['tasks'] if t.get('from') == rid and inside(t.get('created'), a, b)]
    unblocked = [t for t in done if any('waiting' in str(n.get('note', '')).lower() or 'blocked' in str(n.get('note', '')).lower() for n in t.get('notes') or [])]
    runs = [r for r in g['runs'] if r['by'] == rid]
    logged = [x for x in g['logged'] if x.get('agent') == rid]
    failed = [r for r in runs if r['failed']] + [x for x in logged if x.get('ok') is False]
    usd = sum(r['cost'] for r in runs)
    contrib = [e for e in g['entries'] if e.get('by') == rid and e.get('kind') not in ('call', 'founder')]
    refused = g['refused'].get(rid, 0)
    msgs = [m for m in g['messages'] if m.get('from') == rid]
    helped = [m for m in msgs if m.get('box') == 'staff' or m.get('thread_with') not in (rid, None)]   # the Staff Inbox, or a colleague's thread
    cards = [d for d in g['decisions'] if d.get('by') == rid and inside(d.get('created'), a, b)]
    drafts = [d for d in g['drafts'] if d.get('author') == rid]
    notes = [n for n in g['notes'] if n.get('member') == rid]
    acc = [n for n in notes if n.get('criterion') == 'accuracy']
    commercial = [t for t in done if any(k in ' '.join(map(str, t.get('links') or [])) + str(t.get('title')) for k in COMMERCIAL)]
    work = bool(done or contrib or msgs or cards or drafts or logged or runs)
    c = {}
    c['accuracy'] = (rate('concern', *[f"{n['what']} ({n['evidence']})" + (f" · cause: {n['cause']}" if n.get('cause') else '') for n in acc])
                     if acc else rate('some', f'{len(done) + len(contrib) + len(msgs)} pieces of work, no confirmed error recorded') if work
                     else rate('none', 'No work recorded this week'))
    c['quality'] = (rate('strong', *[f"{t['id']}: {t['outcome'][:120]}" for t in linked[:3]]) if linked else
                    rate('some', *[f"{t['id']}: {t['outcome'][:120]}" for t in with_out[:3]]) if with_out else
                    rate('some', f'{len(done)} task{"s" if len(done) != 1 else ""} done without a recorded outcome') if done else rate('none', 'No completed deliverable this week'))
    c['timeliness'] = (rate('concern', *[f"{t['id']} due {t['due']} is late" for t in late[:3]]) if late else
                       rate('strong', f'{len(on_time)} of {len(done)} done by their due date') if done and len(on_time) == len(done) else
                       rate('some', f'{len(on_time)} of {len(done)} done by their due date') if done else rate('none', 'Nothing was due and done this week'))
    c['initiative'] = (rate('strong' if len(created) + len(cards) + len(drafts) >= 2 else 'some',
                            f'{len(created)} task{"s" if len(created) != 1 else ""} raised', f'{len(cards)} decision card{"s" if len(cards) != 1 else ""} prepared',
                            f'{len(drafts)} draft{"s" if len(drafts) != 1 else ""} filed') if (created or cards or drafts) else rate('none', 'No work raised on their own initiative in the records'))
    c['problem_solving'] = (rate('some', *[f"{t['id']}: moved past a wait or block to done" for t in unblocked[:3]]) if unblocked else
                            rate('none', 'The records do not show problem-solving separately yet'))
    c['collaboration'] = (rate('strong' if len(contrib) + len(helped) >= 3 else 'some', f'{len(contrib)} meeting contribution{"s" if len(contrib) != 1 else ""}',
                               f"{len(helped)} message{'s' if len(helped) != 1 else ''} in the Staff Inbox or a colleague's thread") if (contrib or helped) else rate('none', 'No shared work recorded this week'))
    c['resources'] = (rate('some', f'US${usd:.2f} over {len(runs)} runs', f'{len(failed)} run{"s" if len(failed) != 1 else ""} failed; System Health tracks the cause') if failed else
                      rate('within', f'US${usd:.2f} over {len(runs)} run{"s" if len(runs) != 1 else ""}, each within its cap') if runs else rate('none', 'No recorded model runs'))
    c['compliance'] = (rate('concern' if refused >= 3 else 'some', f'The guard refused {refused} read{"s" if refused != 1 else ""} outside their access; nothing was read') if refused else
                       rate('strong', 'No refused read or gate refusal recorded') if work else rate('none', 'No activity to check'))
    c['objectives'] = (rate('strong' if commercial else 'some', *[f"{t['id']}: {t.get('title', '')[:100]}" for t in (commercial or done)[:3]]) if done else
                       rate('some', 'Contributed to meetings or the Inbox') if (contrib or msgs) else rate('none', 'No completed work this week'))
    c['impact'] = (rate('some', *[f"{t['id']}: {t['outcome'][:120]}" for t in with_out[:2]], 'No money received yet in the records') if with_out else
                   rate('none', 'No measured result recorded this week'))
    watch = [f"{t['id']} is late (due {t['due']})" + (' and waits for their review' if t.get('owner') != rid else '') for t in late[:3]] \
        + [n['what'] for n in acc] + [f'The guard refused {refused} reads outside their access'] * (refused >= 3)
    best = [f"{t['id']}: {t['outcome'][:140]}" for t in with_out[:2]] or ([f'{len(contrib)} meeting contribution(s)'] if contrib else [])
    weak = next((lbl for k, lbl in CRITERIA if c[k]['rating'] == 'concern'), None)
    status = 'attention' if watch else ('done' if work else 'scheduled')
    return {'id': rid, 'name': role.get('name') or role.get('title'), 'title': role.get('title'), 'kind': KIND[rid], 'success': SUCCESS[KIND[rid]],
            'status': status, 'highlights': best, 'watch': watch, 'criteria': c,
            'improve': (f'{weak}: see the evidence above.' if weak else None),
            'outstanding': [{'id': t['id'], 'title': t.get('title', '')[:110], 'due': t.get('due'), 'state': t.get('state'), 'late': t in late,
                             'handed_by': t.get('owner') if t.get('owner') != rid else None} for t in open_],
            'counts': {'done': len(done), 'open': len(open_), 'late': len(late), 'contributions': len(contrib), 'messages': len(msgs), 'runs': len(runs), 'usd': round(usd, 2)}}


def team_findings(g, members, when):
    today = when.date().isoformat()
    open_ = [t for t in g['tasks'] if t.get('state') != 'done']
    dup = []
    for i, x in enumerate(open_):
        for y in open_[i + 1:]:
            if x.get('owner') != y.get('owner') and difflib.SequenceMatcher(None, str(x.get('title', '')).lower(), str(y.get('title', '')).lower()).ratio() >= 0.75:
                dup.append(f"{x['id']} ({x.get('owner')}) and {y['id']} ({y.get('owner')}): {str(x.get('title', ''))[:70]}")
    nm = {m['id']: m['name'] for m in members}
    unresolved = [f"{t['id']} · {'waits for ' if holder(t) != t.get('owner') else ''}{nm.get(holder(t), holder(t))} · due {t['due']}" for t in open_ if t.get('due') and t['due'] < today]
    unresolved += [f"{t['id']} · waiting since {str(t.get('updated') or t.get('created'))[:10]}" for t in open_
                   if t.get('state') == 'waiting' and (SH.at(t.get('updated') or t.get('created')) or when) < when - dt.timedelta(days=7)]
    unresolved += [f"{t['id']} · owned by a role with no definition yet" for t in open_ if t.get('owner') == 'house']
    improve = sorted({n['fix'] for n in g['notes'] if n.get('fix')})
    return {'duplicates': dup[:8], 'unresolved': unresolved[:12], 'improvements': improve}


def compute(root, when=None):
    when = when or dt.datetime.now(TZ)
    g = gather(root, when)
    members = [review(g, r, when) for r in g['roles']]
    order = {'attention': 0, 'done': 1, 'scheduled': 2}
    members.sort(key=lambda m: (order[m['status']], m['name'] or ''))
    return {'format': 'autonuity.team_review.v1', 'week': g['week'], 'from': g['from'].date().isoformat(), 'to': (g['to'] - dt.timedelta(days=1)).date().isoformat(),
            'generated': when.isoformat(timespec='seconds'), 'members': members, 'team': team_findings(g, members, when),
            'ratings': {'strong': 'Strong evidence', 'some': 'Some evidence', 'within': 'Within limits', 'concern': 'Concern', 'none': 'Not shown in the records yet'},
            'criteria': CRITERIA, 'rules': 'From records only. Outcomes come first; activity counts sit behind View Details. No score is invented.'}


def note_add(root, a):
    if a.criterion not in dict(CRITERIA):
        raise SystemExit(f'criterion must be one of: {", ".join(k for k, _ in CRITERIA)}')
    if a.member not in KIND:
        raise SystemExit('unknown member')
    if not (a.what and a.evidence):
        raise SystemExit('a note needs what happened and its evidence')
    path = SH.P(root, *NOTES)
    d = SH.jload(path, {}) or {'format': 'autonuity.performance.notes.v1', 'notes': []}
    d['notes'].append({'at': a.at or dt.datetime.now(TZ).isoformat(timespec='seconds'), 'member': a.member, 'criterion': a.criterion, 'what': a.what,
                       'evidence': a.evidence, 'cause': a.cause, 'fix': a.fix, 'by': 'cos'})
    SH.save_json(path, d)


def fictional_page(root):
    when = dt.datetime(2026, 12, 18, 12, 0, tzinfo=TZ)
    with tempfile.TemporaryDirectory(prefix='review-fict-') as tmp:
        SH.save_json(SH.P(tmp, 'Interface', 'x.json'), {})
        with open(SH.P(tmp, 'Interface', 'hq-workforce.js'), 'w') as fh:
            fh.write('window.HQ_WORKFORCE = ' + json.dumps({'roles': [{'id': 'cro', 'name': 'Fictional Idris', 'title': 'Chief Revenue Officer'},
                                                                       {'id': 'legal', 'name': 'Fictional Langston', 'title': 'Legal & Compliance'},
                                                                       {'id': 'memory', 'name': 'Fictional Chadwick', 'title': 'Memory & Documentation'}]}) + ';')
        SH.save_json(SH.P(tmp, '02_Workforce', 'Work', 'tasks.json'), {'items': [
            {'id': 'T-9001', 'title': 'Fictional: qualify a sponsor', 'owner': 'cro', 'from': 'cro', 'state': 'done', 'due': '2026-12-18', 'created': '2026-12-15T09:00:00-05:00',
             'updated': '2026-12-17T10:00:00-05:00', 'outcome': 'Fictional: one sponsor qualified with two sources', 'links': ['09_Revenue_and_Sales/Client_Pipeline/prospects.json']},
            {'id': 'T-9002', 'title': 'Fictional: review a consent form', 'owner': 'legal', 'state': 'todo', 'due': '2026-12-16', 'created': '2026-12-14T09:00:00-05:00'}]})
        SH.save_json(SH.P(tmp, *NOTES), {'notes': [{'at': '2026-12-17T15:00:00-05:00', 'member': 'legal', 'criterion': 'accuracy',
                                                    'what': 'Fictional: named a card that did not exist yet', 'evidence': 'TH-9001', 'fix': 'Fictional: check a card exists before naming it'}]})
        d = compute(tmp, when)
    d['fictional'] = True
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('cmd', choices=('build', 'note-add'))
    ap.add_argument('--fictional', action='store_true')
    for k in ('member', 'criterion', 'what', 'evidence', 'cause', 'fix', 'at'):
        ap.add_argument(f'--{k}')
    a = ap.parse_args(argv)
    if a.cmd == 'note-add':
        note_add(a.root, a)
        print(f'note added: {a.member} · {a.criterion}')
        return 0
    if a.fictional:
        d = fictional_page(a.root)
        SH.write(SH.P(a.root, '02_Workforce', 'Test_Sandbox', 'hq-team-review-test.js'), d, 'HQ_TEAM_REVIEW', 'team_review.py')
        print(f"fictional team review: {len(d['members'])} members")
        return 0
    d = compute(a.root)
    SH.save_json(SH.P(a.root, '02_Workforce', 'Performance', 'Weekly', f"{d['week']}.json"), d)
    SH.write(SH.P(a.root, 'Interface', 'hq-team-review-data.js'), d, 'HQ_TEAM_REVIEW', 'team_review.py')
    att = [m['name'] for m in d['members'] if m['status'] == 'attention']
    print(f"team review {d['week']}: {len(d['members'])} members · {len(att)} with something to watch ({', '.join(att)}) · "
          f"{len(d['team']['duplicates'])} possible duplicates · {len(d['team']['unresolved'])} unresolved")
    return 0


if __name__ == '__main__':
    sys.exit(main())
