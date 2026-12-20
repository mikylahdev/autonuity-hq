#!/usr/bin/python3 -I
"""AUTONUITY HQ · Boardroom presentations (since Thu Dec 17, 2026).

The founder's words: "Automatically prepare a presentation for every executive meeting using actual team contributions and verified
information. Clearly distinguish actual results from projections and proposed strategies." … "Never fabricate meetings,
discussions, participation or completed work."

build(meeting, ctx) turns one meeting record into slides. It writes no words of its own into a member's mouth:
- A member's slide shows that member's own words from their filed contribution, cut at a sentence or word boundary (an ellipsis
  marks a cut). The whole text, the evidence and the files they read sit behind the slide ("more").
- Slides from HQ records (counts, the 2027 plan, cash received, sponsors signed) say so: basis "record" or "projection".
- faithful() checks every quoted line against the contribution it came from; a slide that fails is dropped, never shown.
pptx(deck, path, logo) writes the slides as a PowerPoint file (shapes only, no macros, no links). Nothing here sends anything.
"""
import datetime, html, json, os, re, zipfile

# Public copy: the plan target line is configurable (HQ_PLAN_TARGET_CAD); 0 shows no target line.
PLAN_TARGET_CAD = int(os.environ.get('HQ_PLAN_TARGET_CAD') or 0)

SECTIONS = [('summary', 'Executive summary'), ('done', "What we've accomplished"), ('found', "What we've discovered"),
            ('money', 'Financial & revenue updates'), ('risks', 'Opportunities & risks'), ('recs', 'Team recommendations'),
            ('debate', 'Where we disagree'), ('decide', 'Decisions requiring your approval'), ('next', 'Next steps & responsibilities'),
            ('qa', 'Your questions'), ('talk', 'The discussion'), ('outcome', 'What the meeting concluded'), ('close', 'Over to you')]
LABEL = dict(SECTIONS)
SHORT = {'done': 'Done', 'progress': 'In progress', 'attention': 'Attention', 'urgent': 'Urgent', 'approval': 'Your approval'}
STATUS = {'done': 'Completed / on track', 'progress': 'In progress', 'attention': 'Requires attention', 'urgent': 'Urgent / at risk',
          'approval': 'Awaiting your approval'}
BASIS = {'actual': 'Actual result', 'projection': 'Projection', 'proposal': 'Proposed', 'record': 'HQ record'}
PATH = re.compile(r'AUTONUITY HQ\s*›\s*((?:[^›\n]+?\s*›\s*)*[^›\s]+\.[A-Za-z0-9]{1,5})')
SENT = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9“"‘\'(£$€])')


def norm(t):
    return ' '.join(str(t or '').split())


def sentences(t):
    return [s for s in SENT.split(norm(t)) if s]


def clip(t, words):
    """The start of t, at most `words` words, cut at a word boundary; an ellipsis marks the cut."""
    w = norm(t).split()
    if len(w) <= words:
        return ' '.join(w)
    cut = w[:words]
    for k in range(len(cut) - 1, max(int(words * 0.6), 1) - 1, -1):   # end at a clause if one ends near the limit
        if re.search(r'[,;:]$', cut[k]) or cut[k] in ('—', '–'):
            cut = cut[:k + 1]
            break
    return ' '.join(cut).rstrip(',;:—–-( ') + '…'


def lead(t, words, extra=0):
    """The first sentence (and the next ones while they fit), at most `words` words."""
    ss = sentences(t)
    if not ss:
        return ''
    out = ss[0]
    for s in ss[1:1 + extra]:
        if len((out + ' ' + s).split()) <= words:
            out += ' ' + s
    return clip(out, words)


def without_path(t):
    """A completed item's words without its 'AUTONUITY HQ › …' location, and the location as a relative path."""
    t = norm(t)
    m = PATH.search(t)
    if not m:
        return t, None
    rel = '/'.join(x.strip() for x in m.group(1).split('›'))
    words = (t[:m.start()] + t[m.end():]).strip(' .;,—–-')
    return words or t, rel


STOP = set(('a an and are as at be by do does for from has have in into is it its of on or our should so than that the their then '
             'this to was we were will with would you your').split())


def _stem(w):
    for suf in ('ing', 'ed', 'es', 's'):
        if len(w) > 4 and w.endswith(suf):
            return w[:-len(suf)]
    return w


def bag(t):
    return {_stem(w) for w in re.findall(r"[a-z0-9][a-z0-9,.'-]*[a-z0-9]|[a-z0-9]", norm(t).lower()) if w not in STOP}


def similar(a, b, cut=0.5):
    """Two decisions in other words: most of their content words are the same."""
    A, B = bag(a), bag(b)
    return bool(A and B) and len(A & B) / len(A | B) >= cut


def P(text, q=True, label=None):
    return {'text': text, 'q': q, **({'label': label} if label else {})}


def fit(title, pts, limit=30):
    """About 30 words a slide: shorten the longest quoted point (never below 6 words), then drop the last point."""
    total = lambda: len(title.split()) + sum(len(p['text'].split()) for p in pts)
    while total() > limit and pts:
        can = [p for p in pts if p.get('q') and len(p['text'].rstrip('…').split()) > 6]
        if not can:
            pts.pop()
            continue
        p = max(can, key=lambda p: len(p['text'].split()))
        words = p['text'].rstrip('…').split()
        p['text'] = clip(' '.join(words), max(6, len(words) - (total() - limit)))
        if not p['text'].endswith('…'):
            p['text'] += '…'
    return pts


def day_label(s):
    try:
        d = datetime.date.fromisoformat(str(s))
    except ValueError:
        return str(s or '')
    return f"{d:%b} {d.day}"


def money(minor):
    return f"CAD {round((minor or 0) / 100):,}"


def _income_figures(inc):
    if not isinstance(inc, dict) or inc.get('fictional'):
        return None
    fin = inc.get('finance') or {}
    plan = fin.get('plan') or {}
    qs = [q for q in plan.get('quarters') or [] if isinstance(q, dict) and q.get('quarter')]
    if not qs:
        return None
    cleared = sum(int(r.get('cash_cleared_minor') or 0) for r in fin.get('comparison') or [] if isinstance(r, dict))
    dash = (inc.get('sponsorship') or {}).get('dashboard') or {}
    return {'quarters': [(q['quarter'], int(q.get('original_minor') or 0)) for q in qs], 'cleared_minor': cleared,
            'plan_label': plan.get('label') or '', 'scenario': plan.get('scenario_id') or '',
            'sponsor_q': [(q.get('quarter'), int(q.get('target_minor') or 0), int(q.get('signed_minor') or 0))
                          for q in dash.get('quarters') or [] if isinstance(q, dict) and q.get('quarter')],
            'sponsor_received_minor': int(((dash.get('secured') or {}).get('received_minor')) or 0)}


def build(m, ctx):
    """ctx: roles {id: {name, title, dept}}, decisions [cards], tasks [tasks], income (HQ_INCOME or None), now (ISO)."""
    roles = ctx.get('roles') or {}
    who = lambda x: roles.get(x) or {'name': x, 'title': ''}
    ents = m.get('entries') or []
    pres = [e for e in ents if e.get('kind') == 'presentation']
    resp = [e for e in ents if e.get('kind') == 'response']
    said = pres + resp
    slides = []

    def add(section, title, points=(), by=None, status=None, basis=None, chart=None, more=None, src=None, title_q=True, also=None):
        r = who(by) if by else None
        points = [dict(p) for p in points if p and p.get('text')]
        if by:
            points = fit(title, points)
        slides.append({'section': section, 'section_label': LABEL[section], 'title': title, 'title_q': bool(by) and title_q,
                       'points': points, 'by': by,
                       'by_name': r.get('name') if r else None, 'by_title': r.get('title') if r else None,
                       'status': status, 'basis': basis, 'chart': chart, 'more': more or {}, 'source': src or {},
                       'also': [who(x).get('name') or x for x in also or []]})

    # what the HQ's records add (counted here, never a member's words)
    # one decision, raised by one or more members (the second round often combines two): grouped when their words are alike,
    # directly or through another member's wording; each group oldest first, groups in the order first raised
    raised = [(e, i, d) for e in said for i, d in enumerate(e.get('decisions_needed') or []) if norm(d.get('decision'))]
    up = list(range(len(raised)))

    def top(x):
        while up[x] != x:
            up[x] = up[up[x]]
            x = up[x]
        return x
    for a in range(len(raised)):
        for b in range(a + 1, len(raised)):
            if similar(raised[a][2]['decision'], raised[b][2]['decision']):
                up[top(b)] = top(a)
    groups = {}
    for k in range(len(raised)):
        groups.setdefault(top(k), []).append(k)
    clusters = [[raised[k] for k in g] for g in sorted(groups.values(), key=min)]
    recs = [(e, i, r) for e in pres for i, r in enumerate(e.get('recommendations') or [])]
    done = [(e, i, x) for e in pres for i, x in enumerate(e.get('completed') or [])]
    concerns = [(e, i, x) for e in pres for i, x in enumerate(e.get('concerns') or [])]
    acts = [(e, i, a) for e in said for i, a in enumerate(e.get('action_items') or [])]
    inc = _income_figures(ctx.get('income'))
    waiting_cards = [d for d in ctx.get('decisions') or [] if d.get('state') == 'waiting' and not d.get('test')]
    today = str(ctx.get('now') or '')[:10]
    near = {m['id']} | {x for x in m.get('origin') or [] if isinstance(x, str)}
    linked = [t for t in ctx.get('tasks') or [] if set(t.get('links') or []) & near and not t.get('test')
              and (t.get('state') or t.get('status')) not in ('done', 'closed', 'cancelled')]
    agenda = next((e for e in ents if e.get('kind') == 'agenda'), None)

    # 1 · Executive summary
    pts = [P(f"{len(clusters)} decision{'s' if len(clusters) != 1 else ''} need{'s' if len(clusters) == 1 else ''} you", q=False)]
    if recs:
        pts.append(P(f"{len(recs)} recommendation{'s' if len(recs) != 1 else ''} from {len({e['by'] for e, _, _ in recs})} "
                     f"member{'s' if len({e['by'] for e, _, _ in recs}) != 1 else ''}", q=False))
    if inc:
        pts.append(P(f"Received so far: {money(inc['cleared_minor'])}", q=False, label='Actual'))
    add('summary', m.get('subject') or 'Board meeting', pts, basis='record',
        more={'text': m.get('purpose') or '', 'agenda': (agenda or {}).get('items') or [],
              'members': [f"{who(x).get('name')} · {who(x).get('title')}" for x in [m.get('chair')] + list(m.get('participants') or []) if x]},
        src={'record': 'meeting'})
    overdue = [t for t in linked if t.get('due') and t['due'] < today]
    counts = [('done', len(done)), ('progress', len(linked) - len(overdue)), ('attention', len(concerns)), ('urgent', len(overdue)),
              ('approval', len(clusters) + len([d for d in waiting_cards if near & set(d.get('links') or [])]))]
    add('summary', 'Status at a glance', [], basis='record',
        chart={'type': 'status', 'items': [{'status': k, 'label': STATUS[k], 'short': SHORT[k], 'value': v} for k, v in counts]},
        more={'text': 'Counted from HQ records: completed work the members showed; open Team tasks from this meeting and the '
                      'one it builds on (overdue ones are urgent); concerns raised; decisions waiting for you.'},
        src={'record': 'meeting'})

    # 2 · What we've accomplished: one slide per member
    root = ctx.get('root')

    def found(rel):   # True: the file is in the HQ; False: it is not; None: the item names no file
        if not rel or not root:
            return None
        p = os.path.normpath(os.path.join(root, rel))
        return p.startswith(os.path.normpath(root) + os.sep) and os.path.exists(p)

    for e in pres:
        items = [without_path(x) for x in e.get('completed') or []]
        if not items:
            continue
        oks = [found(p) for _, p in items]
        missing = any(ok is False for ok in oks)
        add('done', clip(items[0][0], 16), [P(clip(t, 12)) for t, _ in items[1:3]], by=e['by'],
            status='attention' if missing else 'done', basis='actual' if any(oks) and not missing else None,
            more={'items': [{'text': t, 'path': p, 'found': ok} for (t, p), ok in zip(items, oks)], 'files': e.get('files_read') or []},
            src={'entry': e['n'], 'field': 'completed'})

    # 3 · What we've discovered: each member's own summary
    for e in pres:
        ss = sentences(e.get('summary'))
        if not ss:
            continue
        add('found', clip(ss[0], 18), [P(lead(' '.join(ss[1:]), 14))] if len(ss) > 1 else [], by=e['by'],
            more={'text': e.get('summary'), 'could_not_check': e.get('could_not_check'), 'files': e.get('files_read') or []},
            src={'entry': e['n'], 'field': 'summary'})

    # 4 · Financial & revenue updates: the 2027 plan and cash received (HQ records)
    if inc:
        cum, total, crossing = [], 0, None
        for q, v in inc['quarters']:
            total += v
            cum.append({'label': q, 'value': round(total / 100), 'basis': 'projection'})
            if PLAN_TARGET_CAD and crossing is None and total >= PLAN_TARGET_CAD * 100:
                crossing = q
        add('money', f"The 2027 plan reaches CAD {PLAN_TARGET_CAD:,} in {crossing} 2027" if crossing else 'The 2027 plan by quarter',
            [P('A planning scenario, not results', q=False, label='Projection'),
             P(f"Received so far: {money(inc['cleared_minor'])}", q=False, label='Actual')],
            basis='projection', chart={'type': 'bars', 'unit': 'CAD', 'items': cum, 'line': PLAN_TARGET_CAD or None, 'line_label': f'CAD {PLAN_TARGET_CAD:,}' if PLAN_TARGET_CAD else '',
                                       'note': 'Cumulative plan by quarter'},
            more={'text': inc['plan_label'], 'evidence': f"HQ income model: plan {inc['scenario']} for the plan; cleared payments only for money received."},
            src={'record': 'income'})
        if inc['sponsor_q']:
            signed = sum(s for _, _, s in inc['sponsor_q'])
            add('money', 'Sponsors signed so far: none' if not signed else f"Sponsors signed so far: {money(signed)}",
                [P(f"Q1 sponsor target: {money(inc['sponsor_q'][0][1])}", q=False, label='Projection'),
                 P(f"Received from sponsors: {money(inc['sponsor_received_minor'])}", q=False, label='Actual')],
                status='attention' if not signed else None, basis='record',
                chart={'type': 'compare', 'unit': 'CAD', 'items': [{'label': q, 'value': round(t / 100), 'actual': round(s / 100)}
                                                                   for q, t, s in inc['sponsor_q']],
                       'legend': ['Target (plan)', 'Signed (actual)']},
                more={'evidence': 'HQ income model, sponsorship programme dashboard.'}, src={'record': 'income'})

    # 5 · Opportunities & risks: each member's concerns
    for e in pres:
        cs = [x for x in e.get('concerns') or [] if norm(x)]
        if not cs:
            continue
        add('risks', lead(cs[0], 18), [P(lead(cs[1], 14))] if len(cs) > 1 else [], by=e['by'], status='attention',
            more={'items': [{'text': x} for x in cs]}, src={'entry': e['n'], 'field': 'concerns'})

    # 6 · Team recommendations: one each
    for e in pres:   # one slide a member: their first recommendation; the rest wait behind More
        rs = [r for r in e.get('recommendations') or [] if norm(r.get('what'))]
        if not rs:
            continue
        r = rs[0]
        pts = [P(lead(r['profit'], 14), label='Effect' if 'estimate' in norm(r['profit']).lower() else 'Effect (estimate)')] if r.get('profit') else []
        if len(rs) > 1:
            pts.append(P(f"{len(rs) - 1} more from {who(e['by']).get('name') or e['by']} under More", q=False))
        later = [x for y in resp if y['by'] == e['by'] for x in y.get('recommendations') or []]
        add('recs', lead(r.get('what'), 18), pts, by=e['by'], basis='proposal',
            more={'recs': rs, 'later': later, 'files': e.get('files_read') or []},
            src={'entry': e['n'], 'field': 'recommendations', 'i': 0})

    # 6b · Where we disagree: the second round's challenges, and who changed their mind
    for e in resp + [x for x in pres if x.get('challenge')]:
        if not (e.get('challenge') or e.get('changed_mind')):
            continue
        if e in pres and any(r['by'] == e['by'] and r.get('challenge') for r in resp):
            continue
        title = lead(e.get('challenge') or e.get('changed_mind'), 18)
        pts = [P(lead(e['changed_mind'], 14), label='Changed my mind')] if e.get('challenge') and e.get('changed_mind') else []
        add('debate', title, pts, by=e['by'], more={'text': e.get('challenge'), 'changed_mind': e.get('changed_mind')},
            src={'entry': e['n'], 'field': 'challenge' if e.get('challenge') else 'changed_mind'})

    # 7 · Decisions requiring your approval
    for c in clusters:
        e, i, d = c[-1]   # the latest wording: after the second round, the members' settled view
        others = []
        for x in c[:-1]:
            if x[0]['by'] != e['by'] and x[0]['by'] not in others:
                others.append(x[0]['by'])
        pts = [P(lead(d['recommended'], 14), label='Recommended')] if d.get('recommended') else []
        add('decide', lead(d.get('decision'), 18), pts, by=e['by'], status='approval', basis='proposal', also=others,
            more={'items': [{'by': x[0]['by'], 'by_name': who(x[0]['by']).get('name'), 'round': x[0].get('round') or 1,
                             'decision': x[2].get('decision'), 'recommended': x[2].get('recommended'), 'why': x[2].get('why')} for x in c],
                  'card': 'Decisions become cards in Approvals when the meeting ends. Only your press there decides.'},
            src={'entry': e['n'], 'field': 'decisions_needed', 'i': i})

    # 8 · Next steps & responsibilities: a timeline of the proposed action items
    # The same step proposed again (a member revising their own, or a colleague adding to it) is one step: same owner and either
    # close wording, or the same date with overlapping wording. Chains join (union-find); the latest wording and date stand.
    up = list(range(len(acts)))
    def root(x):
        while up[x] != x:
            up[x] = up[up[x]]
            x = up[x]
        return x
    for p_ in range(len(acts)):
        for q_ in range(p_ + 1, len(acts)):
            a, b = acts[p_][2], acts[q_][2]
            if a.get('owner') == b.get('owner') and (similar(a.get('what'), b.get('what'), 0.45)
                                                     or (a.get('due') == b.get('due') and similar(a.get('what'), b.get('what'), 0.2))):
                up[root(q_)] = root(p_)
    joined = {}
    for k in range(len(acts)):
        joined.setdefault(root(k), []).append(acts[k])
    uniq, also_by = [], {}
    for g in joined.values():
        last = max(g, key=lambda x: (x[0]['n'], -x[1]))
        uniq.append(last)
        also_by[(last[0]['n'], last[1])] = [x[0]['by'] for x in g if x[0]['by'] != last[0]['by']]
    # Commitments still open from decisions you approved (Fri Dec 18, 2026): reviewed at every meeting, from HQ records
    open_acts = [x for x in ctx.get('actions') or [] if x.get('state') != 'done' and x.get('task')]
    if open_acts:
        open_acts.sort(key=lambda x: (not x.get('late'), x.get('due') or ''))
        pts = [P(f"{x.get('owner_name')}: {x['decision']}, due {day_label(x['due'])} · {x.get('progress')}" + (' · late' if x.get('late') else ''), q=False)
               for x in open_acts[:4]]
        if len(open_acts) > 4:
            pts.append(P(f"{len(open_acts) - 4} more under Show evidence", q=False))
        add('next', 'Commitments still open', pts, status='urgent' if any(x.get('late') for x in open_acts) else 'progress', basis='record',
            more={'text': 'From the decisions you approved. Each is a Team task with an owner, a deadline, a measurable outcome and a '
                          'follow-up date; its progress is the task\'s state.',
                  'items': [{'text': f"{x['decision']} → {x['task']} · {x.get('owner_name')} · due {x['due']} · {x.get('progress')}"
                                     f" · follow-up {x.get('follow_up')} · outcome: {x.get('outcome') or 'not set yet'}"} for x in open_acts]},
            src={'record': 'actions'})
    if uniq:
        items = []
        for e, i, a in sorted(uniq, key=lambda x: (x[2].get('due') or '9999', x[0]['n'])):
            items.append({'owner': a.get('owner'), 'owner_name': who(a.get('owner')).get('name') or a.get('owner'),
                          'what': clip(a.get('what'), 9), 'full': norm(a.get('what')), 'due': a.get('due') or '',
                          'due_label': day_label(a['due']) if a.get('due') else '',
                          'by': e['by'], 'entry': e['n'], 'i': i,
                          'also': sorted({who(x).get('name') or x for x in also_by.get((e['n'], i), [])})})
        shown = 4   # about 30 words a slide: the soonest four, shortened; every item in full is under Show evidence and in Notes
        extra = [P(f"{len(items) - shown} more under Show evidence", q=False)] if len(items) > shown else []
        add('next', 'Who does what, by when', extra, status='progress' if m.get('state') == 'closed' else None, basis='proposal',
            chart={'type': 'timeline', 'items': [dict(x, what=clip(x['full'], 6)) for x in items[:shown]], 'all': items},
            more={'items': [{'text': f"{x['owner_name']}: {x['full']}" + (f" (due {x['due']})" if x['due'] else '')
                                     + (f" · also proposed by {', '.join(x['also'])}" if x['also'] else '')} for x in items]},
            src={'record': 'meeting', 'field': 'action_items'})

    # Your questions, with each member's answer
    for e in ents:
        if e.get('kind') != 'answer' or not e.get('summary'):
            continue
        q = next((x for x in ents if x.get('n') == e.get('answering')), None)
        add('qa', lead(e['summary'], 18), [P(clip((q or {}).get('body') or '', 12), q=False, label='You asked')] if q else [],
            by=e['by'], more={'text': e.get('summary')}, src={'entry': e['n'], 'field': 'summary'})

    # The live discussion: each motion with where every member stood (HQ counts their own positions), and the chair's summaries
    for e in ents:
        if e.get('kind') == 'motion' and e.get('by') == 'founder':
            pos = [x for x in ents if x.get('kind') == 'position' and x.get('trigger') == e['n']]
            if not pos:
                continue
            tally = [(k, sum(1 for x in pos if x.get('position') == k)) for k in ('support', 'oppose', 'abstain')]
            add('talk', 'Your motion: ' + clip(e.get('body'), 14), [P(f"{len(pos)} of {len(m.get('participants') or [])} members gave a position", q=False)],
                basis='record', chart={'type': 'bars', 'note': 'Where members stood', 'items': [{'label': k.capitalize(), 'value': n} for k, n in tally]},
                more={'items': [{'by': x['by'], 'by_name': who(x['by']).get('name'), 'position': x.get('position'), 'reason': x.get('reason'),
                                 'condition': x.get('condition')} for x in pos],
                      'note': 'A motion records where the team stands. It decides nothing: your decision is a card in Approvals.'},
                src={'record': 'meeting', 'entry': e['n']})
        elif e.get('kind') == 'summary' and e.get('summary'):
            pts = []
            if e.get('disputes'):
                pts.append(P(f"{len(e['disputes'])} disagreement{'s' if len(e['disputes']) != 1 else ''} still open", q=False))
            if e.get('open_questions'):
                pts.append(P(f"{len(e['open_questions'])} open question{'s' if len(e['open_questions']) != 1 else ''}", q=False))
            add('talk', lead(e['summary'], 18), pts, by=e['by'], status='attention' if e.get('disputes') else None, basis='record',
                more={'text': e.get('summary'), 'agreed': e.get('agreed'), 'disputes': e.get('disputes'),
                      'open_questions': e.get('open_questions'), 'proposals': e.get('proposals'), 'unheard': e.get('unheard'),
                      'next': e.get('next')},
                src={'entry': e['n'], 'field': 'summary'})

    # What the meeting concluded: the chair's minutes, once the meeting has ended (HQ counts what they became)
    mins = m.get('minutes') or {}
    me = next((e for e in ents if mins.get('run') and e.get('run') == mins['run']), None)
    if me and me.get('headline'):
        oc = m.get('outcomes') or {}
        pts = [P(f"{len(oc[k])} {label}", q=False) for k, label in (('tasks', 'Team tasks'), ('cards', 'cards in Approvals')) if oc.get(k)]
        waiting = sum(1 for q in oc.get('card_queue') or [] if not q.get('card'))
        if waiting:
            pts.append(P(f"{waiting} decision{'s' if waiting != 1 else ''} waiting for a card", q=False))
        add('outcome', lead(me['headline'], 20), pts, by=me['by'], status='done', basis='record',
            more={'text': me.get('headline'), 'strategy': me.get('strategy'), 'profit_path': me.get('profit_path'),
                  'disagreements': me.get('disagreements'), 'limitations': me.get('limitations')},
            src={'entry': me['n'], 'field': 'headline'})

    add('close', 'Over to you', [P('Ask, challenge or assign work', q=False), P('Decide on the cards in Approvals', q=False)],
        basis='record', src={'record': 'meeting'})

    slides = [s for s in slides if faithful(s, m)]
    for k, s in enumerate(slides, 1):
        s['n'], s['id'] = k, f"{m['id']}-s{k:02d}"
    parts = [m.get('chair')] + list(m.get('participants') or [])
    return {'format': 'autonuity.boardroom-deck/1', 'decisions': len(clusters), 'meeting': m['id'], 'subject': m.get('subject'), 'kind': m.get('kind'),
            'state': m.get('state'), 'chair': m.get('chair'), 'built_at': ctx.get('now'),
            'members': [{'id': x, 'name': who(x).get('name'), 'title': who(x).get('title'), 'dept': who(x).get('dept')} for x in parts if x],
            'departments': sorted({who(x).get('dept') for x in m.get('participants') or [] if who(x).get('dept')}),
            'runs': len(m.get('runs') or []), 'cost_usd': m.get('cost_usd'),
            'sections': [k for k, _ in SECTIONS if any(s['section'] == k for s in slides)], 'slides': slides,
            'test': bool(m.get('test'))}


def _source_text(s, m):
    src = s.get('source') or {}
    e = next((x for x in m.get('entries') or [] if x.get('n') == src.get('entry')), None)
    if not e:
        return None
    v = e.get(src.get('field'))
    if isinstance(v, list):
        v = v[src['i']] if 'i' in src and src['i'] < len(v) else v
    if isinstance(v, list):
        v = ' '.join(norm(x) if isinstance(x, str) else ' '.join(norm(y) for y in x.values()) for x in v)
    elif isinstance(v, dict):
        v = ' '.join(norm(y) for y in v.values())
    extra = ' '.join(norm(e.get(k)) for k in ('changed_mind',) if s['section'] == 'debate')
    return norm(v) + ' ' + extra


def faithful(s, m):
    """Every line marked as a member's words is their words: the text, without a closing ellipsis, appears in their contribution."""
    if not s.get('by'):
        return True
    src = _source_text(s, m)
    if src is None:
        return False
    plain = lambda t: norm(t).rstrip('…').strip()
    checks = ([s['title']] if s.get('title_q') else []) + [p['text'] for p in s['points'] if p.get('q')]
    return all(plain(t) in src for t in checks if plain(t))


# ---------------------------------------------------------------- PowerPoint (OOXML, written by hand: shapes only)
EMU = 914400
W_, H_ = 12192000, 6858000
NAVY, DEEP, CYAN, BLUE, WHITE, INK3 = '091E30', '010819', '5EE0FF', '80D4F7', 'E0F8FF', 'A8BCC8'
DOT = {'done': '3FCB7E', 'progress': '4C8DFF', 'attention': 'F2C94C', 'urgent': 'EB5757', 'approval': 'A77BF3'}
X = lambda t: html.escape(str(t or ''), quote=True)


def _run(text, size, color=WHITE, bold=False, font='Helvetica Neue', italic=False):
    return (f'<a:r><a:rPr lang="en-CA" sz="{int(size * 100)}" b="{1 if bold else 0}" i="{1 if italic else 0}" dirty="0">'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="{font}"/><a:cs typeface="{font}"/></a:rPr>'
            f'<a:t>{X(text)}</a:t></a:r>')


class _Slide:
    def __init__(self):
        self.shapes, self.n = [], 2

    def _id(self):
        self.n += 1
        return self.n

    def text(self, x, y, w, h, paras, anchor='t'):
        ps = ''.join(f'<a:p><a:pPr algn="{al}"/>{runs}</a:p>' for runs, al in paras) or '<a:p/>'
        i = self._id()
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Text {i}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{int(x)}" y="{int(y)}"/><a:ext cx="{int(w)}" cy="{int(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="{anchor}"><a:normAutofit/></a:bodyPr>'
            f'<a:lstStyle/>{ps}</p:txBody></p:sp>')

    def rect(self, x, y, w, h, color, geom='rect', alpha=None, line=None):
        i = self._id()
        a = f'<a:alpha val="{int(alpha * 1000)}"/>' if alpha is not None else ''
        ln = f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>' if line else '<a:ln><a:noFill/></a:ln>'
        fill = f'<a:solidFill><a:srgbClr val="{color}">{a}</a:srgbClr></a:solidFill>' if color else '<a:noFill/>'
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Shape {i}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{int(x)}" y="{int(y)}"/><a:ext cx="{max(1, int(w))}" cy="{max(1, int(h))}"/></a:xfrm>'
            f'<a:prstGeom prst="{geom}"><a:avLst/></a:prstGeom>{fill}{ln}</p:spPr></p:sp>')

    def pic(self, x, y, w, h, rid='rIdLogo'):
        i = self._id()
        self.shapes.append(
            f'<p:pic><p:nvPicPr><p:cNvPr id="{i}" name="Logo"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{int(x)}" y="{int(y)}"/><a:ext cx="{int(w)}" cy="{int(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')

    def xml(self):
        bg = (f'<p:bg><p:bgPr><a:gradFill rotWithShape="1"><a:gsLst><a:gs pos="0"><a:srgbClr val="{NAVY}"/></a:gs>'
              f'<a:gs pos="100000"><a:srgbClr val="{DEEP}"/></a:gs></a:gsLst><a:lin ang="5400000" scaled="0"/></a:gradFill>'
              f'<a:effectLst/></p:bgPr></p:bg>')
        return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
                f'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld>{bg}<p:spTree>'
                f'<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
                f'<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
                f'{"".join(self.shapes)}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def _draw(s, deck, k, n, has_logo):
    sl = _Slide()
    m = int(0.6 * EMU)
    if has_logo:
        sl.pic(m, int(0.45 * EMU), int(0.5 * EMU), int(0.5 * EMU))
    sl.text(m + (int(0.65 * EMU) if has_logo else 0), int(0.5 * EMU), int(7 * EMU), int(0.4 * EMU),
            [(_run(s['section_label'].upper(), 12, BLUE, True), 'l')])
    sl.text(W_ - m - int(3 * EMU), int(0.5 * EMU), int(3 * EMU), int(0.4 * EMU), [(_run(f'{k} / {n}', 12, INK3), 'r')])
    y = int(1.25 * EMU)
    if s.get('status'):
        sl.rect(m, y + int(0.07 * EMU), int(0.22 * EMU), int(0.22 * EMU), DOT[s['status']], 'ellipse')
        sl.text(m + int(0.32 * EMU), y, int(6 * EMU), int(0.36 * EMU), [(_run(STATUS[s['status']], 13, WHITE, True), 'l')])
    if s.get('basis'):
        sl.text(W_ - m - int(4 * EMU), y, int(4 * EMU), int(0.36 * EMU), [(_run(BASIS[s['basis']], 13, CYAN, True), 'r')])
    chart = s.get('chart')
    tw = int(W_ - 2 * m) if not chart else int(5.9 * EMU)
    sl.text(m, int(1.8 * EMU), tw, int(1.9 * EMU), [(_run(s['title'], 34 if len(s['title']) < 70 else 28, WHITE, False, 'Georgia'), 'l')])
    py = int(3.85 * EMU)
    for p in s.get('points') or []:
        runs = (_run(p['label'] + ' · ', 18, CYAN, True) if p.get('label') else '') + _run(p['text'], 20, 'D3E9F2')
        sl.text(m, py, tw, int(0.75 * EMU), [(runs, 'l')])
        py += int(0.8 * EMU)
    if chart:
        cx, cy, cw, ch = int(7.0 * EMU), int(1.8 * EMU), int(W_ - m - 7.0 * EMU), int(4.2 * EMU)
        sl.rect(cx, cy, cw, ch, '0F2B44', 'roundRect', alpha=70, line='1E4A6B')
        items = chart.get('items') or []
        if chart['type'] in ('bars', 'status', 'compare') and items:
            vals = [max(i.get('value') or 0, i.get('actual') or 0) for i in items] + [chart.get('line') or 0]
            top = max(vals) or 1
            bw = (cw - int(0.6 * EMU)) / len(items)
            base = cy + ch - int(0.7 * EMU)
            span = ch - int(1.3 * EMU)
            for j, it in enumerate(items):
                x0 = cx + int(0.3 * EMU) + j * bw
                h1 = span * (it.get('value') or 0) / top
                col = DOT.get(it.get('status'), BLUE) if chart['type'] == 'status' else BLUE
                sl.rect(x0 + bw * 0.15, base - h1, bw * (0.35 if chart['type'] == 'compare' else 0.7), h1, col)
                if chart['type'] == 'compare':
                    h2 = span * (it.get('actual') or 0) / top
                    sl.rect(x0 + bw * 0.52, base - h2, bw * 0.35, max(h2, 1), CYAN)
                lab = it.get('short') or it.get('label') or ''
                sl.text(x0, base + int(0.08 * EMU), bw, int(0.3 * EMU), [(_run(lab, 11, INK3), 'ctr')])
                if chart['type'] in ('bars', 'status'):
                    sl.text(x0, base - h1 - int(0.32 * EMU), bw, int(0.3 * EMU), [(_run(f"{it['value']:,}", 12, WHITE, True), 'ctr')])
            if chart.get('line'):
                ly = base - span * chart['line'] / top
                sl.rect(cx + int(0.2 * EMU), ly, cw - int(0.4 * EMU), int(0.02 * EMU), CYAN)
                sl.text(cx + int(0.25 * EMU), ly - int(0.3 * EMU), int(2.5 * EMU), int(0.28 * EMU), [(_run(chart.get('line_label', ''), 11, CYAN, True), 'l')])
            legend = chart.get('note') or (' · '.join(chart.get('legend') or []))
            if legend:
                sl.text(cx + int(0.3 * EMU), cy + int(0.2 * EMU), cw - int(0.6 * EMU), int(0.3 * EMU), [(_run(legend, 11, INK3), 'l')])
        elif chart['type'] == 'timeline' and items:
            yy = cy + int(0.25 * EMU)
            step = (ch - int(0.4 * EMU)) / max(len(items), 1)
            for it in items:
                sl.rect(cx + int(0.3 * EMU), yy + int(0.1 * EMU), int(0.14 * EMU), int(0.14 * EMU), DOT['progress'], 'ellipse')
                sl.text(cx + int(0.55 * EMU), yy, cw - int(0.8 * EMU), step,
                        [(_run((it.get('due_label') or 'no date') + ' · ', 12, CYAN, True) + _run(f"{it.get('owner_name')}: {it.get('what')}", 12, WHITE), 'l')])
                yy += step
    if s.get('by_name'):
        sl.text(m, H_ - int(0.95 * EMU), int(8 * EMU), int(0.45 * EMU),
                [(_run(s['by_name'], 15, WHITE, True) + _run('  ·  ' + (s.get('by_title') or '')
                                                             + (('  ·  also raised by ' + ' and '.join(s['also'])) if s.get('also') else ''), 13, INK3), 'l')])
    else:
        sl.text(m, H_ - int(0.95 * EMU), int(8 * EMU), int(0.45 * EMU), [(_run('From HQ records', 13, INK3), 'l')])
    sl.text(W_ - m - int(4.5 * EMU), H_ - int(0.95 * EMU), int(4.5 * EMU), int(0.45 * EMU),
            [(_run(f"{deck['meeting']} · Private", 11, INK3), 'r')])
    return sl.xml()


def pptx(deck, out, logo=None):
    """Writes deck as a .pptx at out. Returns the number of slides."""
    slides = deck.get('slides') or []
    has_logo = bool(logo and os.path.exists(logo))
    NS = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
    REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    files = {}
    ct = ''.join(f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' for i in range(1, len(slides) + 1))
    files['[Content_Types].xml'] = (
        head + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        '<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>'
        '<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>'
        '<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
        + ct + '</Types>')
    files['_rels/.rels'] = (head + f'<Relationships xmlns="{PKG}">'
                            f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="ppt/presentation.xml"/>'
                            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
                            f'<Relationship Id="rId3" Type="{REL}/extended-properties" Target="docProps/app.xml"/></Relationships>')
    now = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
    files['docProps/core.xml'] = (head + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                                  'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
                                  'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
                                  f'<dc:title>{X(deck.get("subject"))}</dc:title><dc:creator>AUTONUITY HQ Boardroom</dc:creator>'
                                  f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created></cp:coreProperties>')
    files['docProps/app.xml'] = (head + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
                                 f'<Application>AUTONUITY HQ</Application><Slides>{len(slides)}</Slides></Properties>')
    sids = ''.join(f'<p:sldId id="{256 + i}" r:id="rIdS{i}"/>' for i in range(1, len(slides) + 1))
    files['ppt/presentation.xml'] = (head + f'<p:presentation {NS} saveSubsetFonts="1">'
                                     '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rIdM"/></p:sldMasterIdLst>'
                                     f'<p:sldIdLst>{sids}</p:sldIdLst><p:sldSz cx="{W_}" cy="{H_}"/><p:notesSz cx="6858000" cy="9144000"/>'
                                     '<p:defaultTextStyle><a:defPPr><a:defRPr lang="en-CA"/></a:defPPr></p:defaultTextStyle></p:presentation>')
    rels = ''.join(f'<Relationship Id="rIdS{i}" Type="{REL}/slide" Target="slides/slide{i}.xml"/>' for i in range(1, len(slides) + 1))
    files['ppt/_rels/presentation.xml.rels'] = (head + f'<Relationships xmlns="{PKG}">'
                                                f'<Relationship Id="rIdM" Type="{REL}/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
                                                f'<Relationship Id="rIdT" Type="{REL}/theme" Target="theme/theme1.xml"/>'
                                                f'<Relationship Id="rIdP" Type="{REL}/presProps" Target="presProps.xml"/>'
                                                f'<Relationship Id="rIdV" Type="{REL}/viewProps" Target="viewProps.xml"/>'
                                                f'<Relationship Id="rIdY" Type="{REL}/tableStyles" Target="tableStyles.xml"/>{rels}</Relationships>')
    files['ppt/presProps.xml'] = head + f'<p:presentationPr {NS}/>'
    files['ppt/viewProps.xml'] = head + f'<p:viewPr {NS}><p:gridSpacing cx="76200" cy="76200"/></p:viewPr>'
    files['ppt/tableStyles.xml'] = head + '<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>'
    tree = ('<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>')
    files['ppt/slideMasters/slideMaster1.xml'] = (
        head + f'<p:sldMaster {NS}>{tree}<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
        'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rIdL"/></p:sldLayoutIdLst>'
        '<p:txStyles><p:titleStyle><a:lvl1pPr><a:defRPr sz="3200"/></a:lvl1pPr></p:titleStyle><p:bodyStyle><a:lvl1pPr><a:defRPr sz="2000"/></a:lvl1pPr></p:bodyStyle>'
        '<p:otherStyle><a:lvl1pPr><a:defRPr sz="1800"/></a:lvl1pPr></p:otherStyle></p:txStyles></p:sldMaster>')
    files['ppt/slideMasters/_rels/slideMaster1.xml.rels'] = (head + f'<Relationships xmlns="{PKG}">'
                                                             f'<Relationship Id="rIdL" Type="{REL}/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                                                             f'<Relationship Id="rIdT" Type="{REL}/theme" Target="../theme/theme1.xml"/></Relationships>')
    files['ppt/slideLayouts/slideLayout1.xml'] = (head + f'<p:sldLayout {NS} type="blank" preserve="1">'
                                                  '<p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
                                                  '<p:grpSpPr/></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')
    files['ppt/slideLayouts/_rels/slideLayout1.xml.rels'] = (head + f'<Relationships xmlns="{PKG}">'
                                                             f'<Relationship Id="rIdM" Type="{REL}/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>')
    fills = ''.join('<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' for _ in range(3))
    lines = ''.join(f'<a:ln w="{w}"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>' for w in (6350, 12700, 19050))
    files['ppt/theme/theme1.xml'] = (
        head + '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="AUTONUITY Boardroom"><a:themeElements>'
        f'<a:clrScheme name="AUTONUITY"><a:dk1><a:srgbClr val="{DEEP}"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
        f'<a:dk2><a:srgbClr val="{NAVY}"/></a:dk2><a:lt2><a:srgbClr val="{WHITE}"/></a:lt2><a:accent1><a:srgbClr val="{CYAN}"/></a:accent1>'
        f'<a:accent2><a:srgbClr val="{BLUE}"/></a:accent2><a:accent3><a:srgbClr val="2E78FF"/></a:accent3><a:accent4><a:srgbClr val="0386CD"/></a:accent4>'
        '<a:accent5><a:srgbClr val="3FCB7E"/></a:accent5><a:accent6><a:srgbClr val="A77BF3"/></a:accent6>'
        f'<a:hlink><a:srgbClr val="{CYAN}"/></a:hlink><a:folHlink><a:srgbClr val="{BLUE}"/></a:folHlink></a:clrScheme>'
        '<a:fontScheme name="AUTONUITY"><a:majorFont><a:latin typeface="Georgia"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>'
        '<a:minorFont><a:latin typeface="Helvetica Neue"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>'
        f'<a:fmtScheme name="AUTONUITY"><a:fillStyleLst>{fills}</a:fillStyleLst><a:lnStyleLst>{lines}</a:lnStyleLst>'
        '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        f'<a:bgFillStyleLst>{fills}</a:bgFillStyleLst></a:fmtScheme></a:themeElements><a:objectDefaults/><a:extraClrSchemeLst/></a:theme>')
    for i, s in enumerate(slides, 1):
        files[f'ppt/slides/slide{i}.xml'] = _draw(s, deck, i, len(slides), has_logo)
        files[f'ppt/slides/_rels/slide{i}.xml.rels'] = (head + f'<Relationships xmlns="{PKG}">'
                                                        f'<Relationship Id="rIdL" Type="{REL}/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
                                                        + (f'<Relationship Id="rIdLogo" Type="{REL}/image" Target="../media/logo.png"/>' if has_logo else '')
                                                        + '</Relationships>')
    tmp = out + '.part'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', files.pop('[Content_Types].xml'))
        for name, data in files.items():
            z.writestr(name, data)
        if has_logo:
            z.write(logo, 'ppt/media/logo.png')
    os.replace(tmp, out)
    return len(slides)


if __name__ == '__main__':   # a quick look: python3 boardroom_deck.py MEETING.json
    import sys
    m = json.load(open(sys.argv[1], encoding='utf-8'))
    d = build(m, {'now': datetime.datetime.now().isoformat(timespec='seconds')})
    for s in d['slides']:
        print(s['n'], s['section'], '|', s['title'], '|', ' / '.join(p['text'] for p in s['points']), '|', s.get('by_name') or 'HQ')
