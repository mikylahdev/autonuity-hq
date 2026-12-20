#!/usr/bin/env python3
"""AUTONUITY HQ · From decision to action (Fri Dec 18, 2026; the founder's master upgrade, section 11: "Every approved decision
should automatically generate an assigned action, a responsible team member, a deadline, a measurable outcome, a progress
indicator and a follow-up date.")

Every decision card the founder approved in the HQ app from FROM on gets one action. The action is a Team task (the HQ's
existing tasks, so there is no second list): its owner, its deadline and its state, which is the progress shown. This tool
keeps, in 13_Human_Approval_Centre/Actions/actions.json, what the task alone does not hold: the measurable outcome and the
follow-up date. A card that already made a task when it was approved (a task card) keeps that task as its action.
Open actions are listed for the next Boardroom meeting (the agenda, each member's prompt and the slides) and on the HQ page
(workforce.py render adds them to the page data).

It never decides, sends or deletes anything; it adds tasks through the HQ's own gate, which audits each one.

  /usr/bin/python3 -I -B 02_Workforce/tools/actions.py sweep [--root HQ]   (follow-through runs it after your press)
  /usr/bin/python3 -I -B 02_Workforce/tools/actions.py status [--root HQ]
Inside workforce.py, pass its own WF as wf=: a second WF in the same process would wait for the gate's lock for ever.
"""
import argparse, datetime as dt, json, os, sys, tempfile
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import workforce as W  # noqa: E402

ROOT = os.environ.get('HQ_ROOT') or os.path.join(os.path.expanduser('~'), 'autonuity-hq')
FROM = '2026-12-18'          # actions start with the decisions approved on the day the founder asked for them
HOLIDAYS = ('01-01', '07-01', '12-25', '12-26')   # fixed-date statutory holidays: never a deadline or a follow-up day
PROGRESS = {'todo': ('Not started', 0, 'scheduled'), 'doing': ('In progress', 50, 'in_progress'), 'waiting': ('Waiting', 50, 'attention'),
            'blocked': ('Blocked', 25, 'at_risk'), 'done': ('Done', 100, 'done')}


def reg_path(root):
    return os.path.join(root, '13_Human_Approval_Centre', 'Actions', 'actions.json')


def load(root):
    try:
        with open(reg_path(root), encoding='utf-8') as fh:
            return json.load(fh)
    except FileNotFoundError:
        return {'format': 'autonuity.actions.v1', 'from': FROM, 'actions': {}}


def save(root, reg):
    os.makedirs(os.path.dirname(reg_path(root)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.actions-', dir=os.path.dirname(reg_path(root)))
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        json.dump(reg, fh, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, reg_path(root))


def bdays(day, n):
    """n business days after day (before it, for negative n)."""
    step = 1 if n >= 0 else -1
    left = abs(n)
    while left:
        day += dt.timedelta(days=step)
        if day.weekday() < 5 and day.strftime('%m-%d') not in HOLIDAYS:
            left -= 1
    return day


def card_link(did):
    return f'13_Human_Approval_Centre/Decisions/{did}.json'


def sweep(root, when=None, wf=None):
    """Adds the action for every approved card that has none yet. Returns what it added."""
    reg = load(root)
    own = wf is None
    wf = wf or W.WF(root)
    made = []
    try:
        tasks = wf.tasks()['items']
        for d in wf.decisions_all():
            dec = d.get('decision') or {}
            if dec.get('choice') != 'confirm' or str(dec.get('at') or '')[:10] < FROM or d['id'] in reg['actions']:
                continue
            if d.get('test') and not wf.test:
                continue
            cur = d['versions'][-1]
            brief, plan = cur.get('brief') or {}, cur.get('plan') or {}
            decided = dt.date.fromisoformat(str(dec['at'])[:10])
            t = next((x for x in tasks if (card_link(d['id']) in (x.get('links') or []) or d['id'] in (x.get('links') or []))
                      and str(x.get('source') or '').startswith(d['id'] + ' ')), None)   # the task follow-through made for it
            owner = brief.get('action_owner') or (t or {}).get('owner') or (plan.get('owner') if plan.get('kind') == 'task' else None) or d['by']
            if owner == 'founder':
                owner = 'cos'
            due = brief.get('action_due') or (t or {}).get('due') or bdays(decided, 5).isoformat()   # the default is a rule, not a guess
            due_default = not (brief.get('action_due') or (t or {}).get('due'))
            if not t:
                t = wf.task_add(SimpleNamespace(title=f"Carry out {d['id']}: {cur['title']}"[:200], owner=owner, source_of='founder',
                                                source=f"{d['id']} v{dec.get('v')} · the action for your approval in HQ ({decided.isoformat()})",
                                                due=due, links=[card_link(d['id'])], handoff_to=None))
                wf.audit('cos', 'action_add', t['id'], {'decision': d['id'], 'owner': owner, 'due': due})
                tasks.append(t)
            follow = max(bdays(dt.date.fromisoformat(due), -2), bdays(decided, 1))
            reg['actions'][d['id']] = {'decision': d['id'], 'title': cur['title'][:200], 'task': t['id'], 'owner': owner, 'due': due,
                                       'outcome': (brief.get('action_outcome') or '')[:300] or None,   # never invented: missing is shown
                                       'outcome_missing': not brief.get('action_outcome'), 'due_default': due_default,
                                       'as_approved': cur['on_confirm'][:300],
                                       'follow_up': follow.isoformat(), 'approved': str(dec['at']), 'created': W.now()}
            made.append(reg['actions'][d['id']])
        if made:
            save(root, reg)
    finally:
        if own:
            wf.close()
    return made


def status(root, when=None, wf=None):
    """Each action with its progress (the task's state), and whether it is late or due for its follow-up."""
    reg = load(root)
    if not reg['actions']:
        return []
    own = wf is None
    wf = wf or W.WF(root)
    try:
        tasks = {t['id']: t for t in wf.tasks()['items']}
        who = {r['id']: r.get('name') or r.get('title') for r in wf.reg['roles']}
    finally:
        if own:
            wf.close()
    today = (when or dt.datetime.now(W.TZ)).date().isoformat()
    out = []
    for a in sorted(reg['actions'].values(), key=lambda a: a['due']):
        t = tasks.get(a['task']) or {}
        st = t.get('state') or 'todo'
        label, pct, colour = PROGRESS.get(st, (st, 0, 'scheduled'))
        late = st != 'done' and a['due'] < today
        out.append(dict(a, owner_name=who.get(a['owner'], a['owner']), state=st, progress=label, percent=pct,
                        status='critical' if late else colour, late=late,
                        follow_up_due=st != 'done' and a['follow_up'] <= today, result=t.get('outcome')))
    return out


def open_commitments(root, when=None, limit=12, wf=None):
    """For the next Boardroom meeting: actions not done yet, late ones first."""
    rows = [a for a in status(root, when, wf) if a['state'] != 'done']
    return sorted(rows, key=lambda a: (not a['late'], a['due']))[:limit]


def line(a):
    """One short line for an agenda, a prompt or a slide."""
    return (f"{a['decision']} → {a['task']} · {a['owner_name']} · due {a['due']}" + (' (default)' if a.get('due_default') else '')
            + f" · {a['progress']}" + (' · LATE' if a['late'] else '')
            + f" · outcome: {a['outcome'] or 'not set yet: the owner proposes a measurable one'}")[:300]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('cmd', choices=('sweep', 'status'))
    a = ap.parse_args(argv)
    if a.cmd == 'sweep':
        made = sweep(a.root)
        print(f"{len(made)} action{'s' if len(made) != 1 else ''} added" + ''.join(f"\n  {x['decision']} → {x['task']} ({x['owner']}, due {x['due']})" for x in made))
    else:
        print(json.dumps(status(a.root), indent=1, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
