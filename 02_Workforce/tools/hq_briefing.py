#!/usr/bin/python3 -I
"""AUTONUITY™ HQ · the briefing you see each time you open HQ.

Thu Dec 17, 2026, your words: "Every time I open HQ, show me: Work completed since my last visit · Work currently
underway · New revenue opportunities · Decisions requiring my approval · Next priorities. Keep updates brief, organized
and visually clear. Show actual deliverables and measurable progress. Never simulate activity."

This writes Interface/hq-briefing-data.js for the page (Interface/hq-briefing.js draws it). It reads only:
  02_Workforce/Work/runs.json        work the team finished and logged (workforce.py log-run), with the file it produced
  02_Workforce/schedules.json        when the next background session is due
  09_Revenue_and_Sales/Client_Pipeline/prospects.json   new revenue opportunities, once the Client Pipeline holds them
The page reads tasks, decisions, the pipeline and deadlines live from Interface/hq-workforce.js.

A deliverable is listed only if its file exists inside the HQ. A run without a file, with a file that is missing or
outside the HQ, a failed run and a test run are left out and only counted. Nothing is ever made up.
It sends nothing, changes no record and deletes nothing.

usage: hq_briefing.py build [--hq DIR] [--out FILE] [--now ISO]
       hq_briefing.py fictional    (the clearly marked test data for HQ_Home.html?test=fictional)
"""
import argparse
import datetime as dt
import json
import os
import sys
import tempfile
from zoneinfo import ZoneInfo

TZ = ZoneInfo('America/Toronto')
HQ_DEFAULT = os.environ.get('HQ_ROOT') or os.path.join(os.path.expanduser('~'), 'autonuity-hq')
REPLIES = '02_Workforce/Inbox_Responder/'      # the automatic Inbox replies: counted, not listed as deliverables
FOLLOW = '02_Workforce/Followthrough/'         # after your Confirm, Not confirm or Change: shown with the decision
KEEP_DAYS = 45
OPEN_STAGES = ('qualified', 'priority', 'drafted', 'approved', 'contacted', 'replied', 'proposal')
SEGMENT_LABEL = {'corporate_sponsor': 'Corporate sponsor', 'retirement_residence': 'Retirement residence',
                 'community_organization': 'Community organization', 'educational_institution': 'Educational institution'}


def load(path, default):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except FileNotFoundError:
        return default


def when(s):
    """An ISO time as an aware datetime, or None."""
    if not s or not isinstance(s, str):
        return None
    try:
        t = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=TZ)


def inside(hq, rel):
    """The real path of rel if it is a file inside the HQ, else None."""
    if not rel or not isinstance(rel, str) or rel.startswith('~'):
        return None
    p = rel if os.path.isabs(rel) else os.path.join(hq, rel)
    rp, root = os.path.realpath(p), os.path.realpath(hq)
    if rp != root and not rp.startswith(root + os.sep):
        return None
    return rp if os.path.isfile(rp) else None


# ---------- when the next scheduled session is due (5-field cron, local time) ----------
def _field(spec, lo, hi):
    out = set()
    for part in spec.split(','):
        step = 1
        if '/' in part:
            part, s = part.split('/', 1)
            step = int(s)
        if part == '*':
            a, b = lo, hi
        elif '-' in part:
            a, b = (int(x) for x in part.split('-', 1))
        else:
            a = b = int(part)
        out.update(range(a, b + 1, step))
    return out


def next_fire(cron, now):
    """The next time a 5-field cron fires after now (Toronto time), within 15 days, or None."""
    try:
        mi, ho, dom, mon, dow = cron.split()
        M, H, D, MO = _field(mi, 0, 59), _field(ho, 0, 23), _field(dom, 1, 31), _field(mon, 1, 12)
        W = {d % 7 for d in _field(dow, 0, 7)}
    except (ValueError, AttributeError):
        return None
    now = now.astimezone(TZ)
    for k in range(16):
        day = (now + dt.timedelta(days=k)).date()
        cron_dow = (day.weekday() + 1) % 7          # cron: 0 = Sunday
        day_ok = (day.month in MO) and ((day.day in D) if dom != '*' and dow == '*' else
                                        (cron_dow in W) if dom == '*' and dow != '*' else
                                        (day.day in D or cron_dow in W) if dom != '*' else True)
        if not day_ok:
            continue
        for h in sorted(H):
            for m in sorted(M):
                t = dt.datetime(day.year, day.month, day.day, h, m, tzinfo=TZ)
                if t > now:
                    return t
    return None


def build(hq, now):
    left = {'no_file': 0, 'missing_file': 0, 'outside_hq': 0, 'failed_or_test': 0}
    since = now - dt.timedelta(days=KEEP_DAYS)
    deliverables, replies = [], []
    runs = load(os.path.join(hq, '02_Workforce', 'Work', 'runs.json'), {'items': []})
    for r in runs.get('items', []):
        at = when(r.get('at'))
        if not at or at < since or at > now + dt.timedelta(minutes=5):
            continue
        out = r.get('output')
        if r.get('kind') != 'real' or r.get('ok') is not True or r.get('test'):
            left['failed_or_test'] += 1
            continue
        if isinstance(out, str) and out.startswith(REPLIES):
            if inside(hq, out):
                name = os.path.basename(out)
                replies.append({'at': at.isoformat(), 'thread': name.rsplit('_', 1)[-1].split('.')[0] if '_TH-' in name else None})
            continue
        if isinstance(out, str) and out.startswith(FOLLOW):
            continue
        if not out:
            left['no_file'] += 1
            continue
        paths = [p.strip() for p in str(out).split(';') if p.strip()]
        real = [inside(hq, p) for p in paths]
        if not all(real):
            bad_outside = any(p and (os.path.isabs(p) or p.startswith('..') or p.startswith('~')) and not inside(hq, p) for p in paths)
            left['outside_hq' if bad_outside else 'missing_file'] += 1
            continue
        deliverables.append({'at': at.isoformat(), 'who': r.get('agent'), 'title': str(r.get('summary') or '').strip()[:240],
                             'path': os.path.relpath(real[0], os.path.realpath(hq)), 'more': len(paths) - 1})
    deliverables.sort(key=lambda x: x['at'], reverse=True)
    replies.sort(key=lambda x: x['at'], reverse=True)

    # New revenue opportunities from the Client Pipeline (09_Revenue_and_Sales/Client_Pipeline), when it holds any.
    opps, pipeline_open = [], 0
    store = load(os.path.join(hq, '09_Revenue_and_Sales', 'Client_Pipeline', 'prospects.json'), {'items': []})
    for p in store.get('items', []):
        if p.get('test'):
            continue
        pipeline_open += p.get('stage') in OPEN_STAGES
        at = when(p.get('qualified_at'))
        if not at or at < since or p.get('stage') not in OPEN_STAGES:
            continue
        opps.append({'at': at.isoformat(), 'id': p.get('id'), 'org': p.get('org'), 'segment': SEGMENT_LABEL.get(p.get('segment'), p.get('segment')),
                     'area': p.get('area'), 'stage': p.get('stage'), 'priority': p.get('priority'),
                     'value_minor': p.get('value_minor'), 'currency': p.get('currency'), 'source': p.get('source_url')})
    opps.sort(key=lambda x: x['at'], reverse=True)

    sched = load(os.path.join(hq, '02_Workforce', 'schedules.json'), {'items': []})
    upcoming = []
    for s in sched.get('items', []):
        if s.get('enabled') is not True or not s.get('cron') or not s.get('task_id'):
            continue
        t = next_fire(s['cron'], now)
        if t:
            upcoming.append({'id': s.get('id'), 'title': s.get('title'), 'at': t.isoformat(), 'when': s.get('when')})
    upcoming.sort(key=lambda x: x['at'])

    return {'format': 'autonuity.briefing.v1', 'generated': now.isoformat(timespec='seconds'), 'fictional': False,
            'deliverables': deliverables[:60], 'replies': replies[:60], 'opportunities': opps[:60],
            'upcoming': upcoming, 'left_out': left, 'pipeline_open': pipeline_open,
            'note': 'Built from the HQ records only (02_Workforce/tools/hq_briefing.py). A deliverable shows only if its file exists in the HQ.'}


def write_js(data, out):
    text = ('/* AUTONUITY™ HQ · your briefing data, written by 02_Workforce/tools/hq_briefing.py. Do not edit by hand. */\n'
            'window.HQ_BRIEFING = ' + json.dumps(data, ensure_ascii=False, indent=1) + ';\n')
    d = os.path.dirname(out) or '.'
    fd, tmp = tempfile.mkstemp(prefix='.hq-briefing-', dir=d)
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        fh.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, out)


def fictional(now):
    """Fictional test data for HQ_Home.html?test=fictional: a temporary HQ with made-up, clearly marked items."""
    import tempfile as tf
    with tf.TemporaryDirectory() as tmp:
        hq = os.path.join(tmp, 'HQ')
        for d in ('02_Workforce/Work', '02_Workforce/Inbox_Responder/Runs', '09_Revenue_and_Sales/Drafts', '09_Revenue_and_Sales/Client_Pipeline'):
            os.makedirs(os.path.join(hq, d))
        files = {'09_Revenue_and_Sales/Drafts/Fictional_Sponsor_Brief_TEST.md': 'Fictional sponsor brief for Example Co. (test)',
                 '09_Revenue_and_Sales/Drafts/Fictional_Residence_Proposal_TEST.md': 'Fictional residence workshop proposal (test)',
                 '02_Workforce/Inbox_Responder/Runs/fictional_TH-9001.json': None}
        for rel in files:
            with open(os.path.join(hq, rel), 'w', encoding='utf-8') as fh:
                fh.write('fictional test file\n')
        iso = lambda h: (now - dt.timedelta(hours=h)).isoformat(timespec='seconds')
        runs = [dict(agent='partnerships', kind='real', ok=True, summary=files['09_Revenue_and_Sales/Drafts/Fictional_Sponsor_Brief_TEST.md'],
                     output='09_Revenue_and_Sales/Drafts/Fictional_Sponsor_Brief_TEST.md', at=iso(2)),
                dict(agent='cro', kind='real', ok=True, summary=files['09_Revenue_and_Sales/Drafts/Fictional_Residence_Proposal_TEST.md'],
                     output='09_Revenue_and_Sales/Drafts/Fictional_Residence_Proposal_TEST.md', at=iso(30)),
                dict(agent='cos', kind='real', ok=True, summary='Answered automatically (test)', output='02_Workforce/Inbox_Responder/Runs/fictional_TH-9001.json', at=iso(1)),
                dict(agent='cro', kind='real', ok=True, summary='A run whose file is missing (test)', output='09_Revenue_and_Sales/Drafts/missing_TEST.md', at=iso(3))]
        with open(os.path.join(hq, '02_Workforce/Work/runs.json'), 'w', encoding='utf-8') as fh:
            json.dump({'items': [dict(verified_by='Chief of Staff', test=False, **r) for r in runs]}, fh)
        with open(os.path.join(hq, '02_Workforce/schedules.json'), 'w', encoding='utf-8') as fh:
            json.dump({'items': [dict(id='team-work-session', title='Team work session (test)', task_id='fictional', cron='30 10,15 * * 1-5', enabled=True)]}, fh)
        with open(os.path.join(hq, '09_Revenue_and_Sales/Client_Pipeline/prospects.json'), 'w', encoding='utf-8') as fh:
            json.dump({'items': [dict(id='P-T001', org='Example Residence (fictional)', segment='Retirement residence', area='Example City', stage='qualified',
                                      created=iso(5), qualified_at=iso(4)),
                                 dict(id='P-T002', org='Example Library (fictional)', segment='Community organization', area='Example City', stage='researched', created=iso(5))]}, fh)
        data = build(hq, now)
    data['fictional'] = True
    data['note'] = 'FICTIONAL TEST DATA for HQ_Home.html?test=fictional (hq_briefing.py fictional). Nothing here is real.'
    return data


def main(argv=None):
    ap = argparse.ArgumentParser(description='Write the HQ briefing data from the HQ records.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--hq', default=HQ_DEFAULT)
    b.add_argument('--out')
    b.add_argument('--now')
    f = sub.add_parser('fictional', help='write the fictional test data for ?test=fictional')
    f.add_argument('--hq', default=HQ_DEFAULT)
    f.add_argument('--out')
    f.add_argument('--now')
    a = ap.parse_args(argv)
    now = when(a.now) if a.now else dt.datetime.now(TZ)
    if a.cmd == 'fictional':
        out = a.out or os.path.join(a.hq, '02_Workforce', 'Test_Sandbox', 'hq-briefing-test.js')
        write_js(fictional(now), out)
        print(f'fictional briefing data -> {out}')
        return 0
    data = build(a.hq, now)
    out = a.out or os.path.join(a.hq, 'Interface', 'hq-briefing-data.js')
    write_js(data, out)
    lo = data['left_out']
    print(f"briefing: {len(data['deliverables'])} deliverables, {len(data['replies'])} automatic replies, "
          f"{len(data['opportunities'])} opportunities, next: {data['upcoming'][0]['title'] + ' ' + data['upcoming'][0]['at'] if data['upcoming'] else 'none'}; "
          f"left out: {sum(lo.values())} ({', '.join(f'{k} {v}' for k, v in lo.items() if v) or 'none'}) -> {out}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
