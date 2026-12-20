#!/usr/bin/python3 -I
"""Tests for the Boardroom (Thu Dec 17, 2026): the meetings in workforce.py and their runs in boardroom.py.
Everything runs in throwaway copies of the HQ with fictional files and a stand-in for the claude command that answers from a
script: no Claude run, no plan usage, and the real HQ is never touched. The founder's presses are filed the way the HQ app
files them (workforce.py meeting-founder / availability-set); the app's own part is checked by its self-test, and the
pre-action check's refusal of those commands by test_preaction.py.
Run: /usr/bin/python3 -I -B 02_Workforce/tools/test_boardroom.py
"""
import datetime, json, os, re, shutil, subprocess, sys, tempfile, unittest, zoneinfo

TOOLS = os.path.dirname(os.path.realpath(__file__))
SRC = os.path.realpath(os.path.join(TOOLS, '..', '..'))   # only its registry and policy are read
PY = '/usr/bin/python3'
TZ = zoneinfo.ZoneInfo('America/Toronto')

FAKE = r'''#!/usr/bin/python3 -I
import json, os, sys
root = os.environ.get('AUTONUITY_RESPONDER_ROOT', '')
mp = os.path.join(root, 'FAKE_MODE.json')
mode = json.load(open(mp)) if os.path.exists(mp) else {}
prompt = sys.stdin.read()
argv = sys.argv[1:]
schema = json.loads(argv[argv.index('--json-schema') + 1])
system = argv[argv.index('--append-system-prompt') + 1]
settings = json.loads(argv[argv.index('--settings') + 1])
hook = settings['hooks']['PreToolUse'][0]['hooks'][0]['command']
with open(os.path.join(root, 'FAKE_CALLS.jsonl'), 'a') as fh:
    fh.write(json.dumps({'argv': argv, 'prompt': prompt, 'system': system, 'hook': hook, 'required': schema['required']}) + '\n')
print(json.dumps({'type': 'system', 'subtype': 'init', 'tools': ['Read', 'StructuredOutput'], 'model': 'fake-model'}))
who = system.split(',')[0]
if mode.get('fail_for') and who == 'You are ' + mode['fail_for']:
    print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, 'result': 'Not logged in · Please run /login'}))
    sys.exit(1)
print(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': 't1', 'name': 'Read',
      'input': {'file_path': os.path.join(root, '09_Revenue_and_Sales', 'FICTIONAL_TEST_plan.md')}}]}}))
print(json.dumps({'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 't1', 'content': 'fictional'}]}}))
req = schema['required']
last = prompt.strip().splitlines()[-1]
import re, time
if mode.get('slow'):
    time.sleep(mode['slow'])
props = schema.get('properties') or {}
name = who.replace('You are ', '')
if req == ['speak']:
    m_ = re.search(r'This is round (\d+)', last)
    rnd = int(m_.group(1)) if m_ else 1
    if name in mode.get('pass_for', []) or rnd > mode.get('speak_rounds', 1):
        so = {'speak': 'pass', 'reason': 'Fictional: nothing new to add.', 'say': 'ignored when passing'}
    else:
        so = {'speak': 'speak', 'stance': mode.get('stance', 'challenge'), 'to': mode.get('to', ['all', 'founder', 'nobody']),
              'say': f'Fictional point from {name}, round {rnd}.', 'builds_on': mode.get('builds_on', 1),
              'evidence': ['AUTONUITY HQ › 09_Revenue_and_Sales › FICTIONAL_TEST_plan.md']}
        if mode.get('raise'):
            so['raise'] = mode['raise']
elif 'position' in req:
    so = {'position': mode.get('position', 'support'), 'reason': f'Fictional reason from {name}.', 'condition': 'Fictional condition.'}
elif 'disputes' in props:
    so = {'summary': 'Fictional summary of the discussion.', 'agreed': ['Fictional: two members agree on the fictional plan.'],
          'disputes': [{'between': 'Idris and Robyn', 'about': 'Fictional timing.'}], 'open_questions': ['Fictional open question?'],
          'proposals': [{'by': 'cro', 'what': 'Fictional proposal.'}], 'next': 'Fictional next step.'}
elif 'items' in req:
    so = {'purpose': 'Fictional purpose: agree a fictional plan.', 'items': [{'title': 'Fictional item', 'owner': 'cro', 'aim': 'A fictional aim.'}]}
elif 'headline' in req:
    so = {'headline': 'Fictional headline: the team agreed a fictional plan.', 'strategy': 'Fictional strategy (an estimate).',
          'completed_work': [{'who': 'cro', 'what': 'Fictional finished work, in AUTONUITY HQ › 09.'}],
          'decisions_required': [{'decision': 'Fictional decision ' + str(i), 'recommended': 'Yes, fictionally', 'why': 'Fictional.',
                                  'kind': 'financial', 'owner': 'cro'} for i in range(1, mode.get('decisions', 2) + 1)],
          'action_items': [{'owner': 'cro', 'what': 'Fictional action one', 'due': '2099-01-05'},
                           {'owner': 'nobody_here', 'what': 'Fictional action two', 'due': 'soon'}],
          'next_steps': ['Fictional next step'], 'disagreements': 'Fictional open disagreement.'}
    if mode.get('next_meeting'):
        so['next_meeting'] = {'subject': 'Fictional follow-up', 'with': 'cro,cfo', 'why': 'Fictional reason.'}
    if mode.get('contact'):
        so['headline'] += ' Reach jane.doe@example.com or 416-555-0199.'
else:
    so = {'summary': 'Fictional contribution. ' + last[:80], 'challenge': 'Fictional challenge to a colleague.',
          'recommendations': [{'what': 'Fictional recommendation', 'why': 'Fictional why', 'evidence': 'AUTONUITY HQ › 09', 'profit': 'Fictional estimate'}],
          'decisions_needed': [{'decision': 'Fictional decision', 'recommended': 'Fictional yes', 'why': 'Fictional'}]}
print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'total_cost_usd': 0.01, 'num_turns': 2,
                  'duration_ms': 5, 'structured_output': so}))
'''


class Copy:
    """A throwaway HQ with fictional files, meetings and a stand-in for the claude command."""
    def __init__(self, enabled=True, **cfg):
        self.base = tempfile.mkdtemp(prefix='autonuity-boardroom-test-')
        self.root = r = os.path.join(self.base, 'HQ')
        for d in ('02_Workforce/tools', '02_Workforce/Work', '13_Human_Approval_Centre/Inbox', '13_Human_Approval_Centre/Queue',
                  '13_Human_Approval_Centre/Audit', 'Interface', '.claude/agents', '09_Revenue_and_Sales', '08_Partnerships_and_Sponsorships'):
            os.makedirs(os.path.join(r, d), exist_ok=True)
        for f in ('registry.json', 'policy.json'):
            shutil.copy(os.path.join(SRC, '02_Workforce', f), os.path.join(r, '02_Workforce', f))
        for f in ('workforce.py', 'inbox_responder.py', 'inbox_responder_guard.py', 'boardroom.py', 'boardroom_deck.py'):
            shutil.copy(os.path.join(TOOLS, f), os.path.join(r, '02_Workforce', 'tools', f))
        self.write('02_Workforce/inbox_responder.json', json.dumps({'enabled': False}))
        c = {'enabled': enabled, 'attempts': 1, 'retry_wait_seconds': 0, 'timeout_seconds': 20, 'budget_usd': 1}
        c.update(cfg)
        self.write('02_Workforce/boardroom.json', json.dumps(c))
        self.write('02_Workforce/Work/deadlines.json', json.dumps({'version': 1, 'note': 'fictional', 'items': []}))
        self.write('09_Revenue_and_Sales/FICTIONAL_TEST_plan.md', 'Fictional plan.')
        self.write('08_Partnerships_and_Sponsorships/FICTIONAL_TEST_sponsors.md', 'Fictional sponsor note.')
        self.fake = os.path.join(self.base, 'fake_claude.py')
        with open(self.fake, 'w') as fh:
            fh.write(FAKE)
        os.chmod(self.fake, 0o700)
        p = os.path.join(r, '02_Workforce', 'tools', 'inbox_responder.py')
        s = self.read(p)
        s = s.replace("CLAUDE = os.path.join(PW.pw_dir, '.local', 'bin', 'claude')", f"CLAUDE = {self.fake!r}")
        assert self.fake in s
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(s)
        self.n = 0

    @staticmethod
    def read(p):
        with open(p, encoding='utf-8') as fh:
            return fh.read()

    def write(self, rel, text):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(text)

    def mode(self, **m):
        self.write('FAKE_MODE.json', json.dumps(m))

    def wf(self, *args):
        return subprocess.run([PY, '-I', '-B', os.path.join(self.root, '02_Workforce', 'tools', 'workforce.py'), '--root', self.root, *args],
                              capture_output=True, text=True, timeout=60)

    def br(self, *args):
        return subprocess.run([PY, '-I', '-B', os.path.join(self.root, '02_Workforce', 'tools', 'boardroom.py'), '--root', self.root, *args],
                              capture_output=True, text=True, timeout=300)

    def ref(self):
        self.n += 1
        return f"M-{datetime.datetime.now(TZ):%Y%m%d-%H%M}-{self.n:04x}"

    def founder(self, action, **kw):
        args = ['meeting-founder', '--action', action, '--ref', kw.pop('ref', None) or self.ref()]
        for k, v in kw.items():
            if isinstance(v, list):
                for x in v:
                    args += [f"--{k.replace('_', '-')}", x]
            else:
                args += [f"--{k.rstrip('_').replace('_', '-')}={v}"]
        return self.wf(*args)

    def meeting(self, mid):
        return json.loads(self.read(os.path.join(self.root, '13_Human_Approval_Centre', 'Boardroom', mid + '.json')))

    def json(self, rel, default=None):
        p = os.path.join(self.root, rel)
        return json.loads(self.read(p)) if os.path.exists(p) else default

    def calls(self):
        p = os.path.join(self.root, 'FAKE_CALLS.jsonl')
        return [json.loads(x) for x in self.read(p).splitlines() if x.strip()] if os.path.exists(p) else []

    def page(self):
        s = self.read(os.path.join(self.root, 'Interface', 'hq-workforce.js'))
        return json.loads(s[s.index('= ') + 2:s.rstrip().rindex(';')])

    def done(self):
        shutil.rmtree(self.base, ignore_errors=True)


def weekday_ahead(days):
    """A time two weeks ahead on a Tuesday at 10:00, Toronto time."""
    d = datetime.datetime.now(TZ).replace(hour=10, minute=0, second=0, microsecond=0) + datetime.timedelta(days=days)
    while d.weekday() != 1:
        d += datetime.timedelta(days=1)
    return d


class Gate(unittest.TestCase):
    def setUp(self):
        self.c = Copy()

    def tearDown(self):
        self.c.done()

    def test_who_can_call_what(self):
        c = self.c
        r = c.wf('meeting-call', '--by', 'cro', '--kind', 'internal', '--subject', 'Fictional', '--with', 'all')
        self.assertIn('Only the founder calls the whole team', r.stdout)
        r = c.wf('meeting-call', '--by', 'cro', '--kind', 'internal', '--subject', 'Fictional',
                 '--with', 'partnerships,cfo,marketing,clo,legal,cto,admin,quality,rules')
        self.assertIn('At most 8 members', r.stdout)
        r = c.wf('meeting-call', '--by', 'cro', '--kind', 'internal', '--subject', 'Fictional', '--with', 'house')
        self.assertIn('cannot take part', r.stdout)
        r = c.wf('meeting-call', '--by', 'founder', '--kind', 'internal', '--subject', 'Fictional', '--with', 'cfo')
        self.assertIn('own press in the HQ app', r.stdout)
        for i in range(2):
            r = c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', f'Fictional {i}', '--with', 'cro,cfo')
            self.assertTrue(r.stdout.startswith(f'MT-000{i + 1} · internal · called · 2 member(s)'), r.stdout)
        r = c.wf('meeting-call', '--by', 'cro', '--kind', 'internal', '--subject', 'Fictional 3', '--with', 'cfo')
        self.assertIn('called 2 meetings today', r.stdout)
        r = c.founder('call', kind='executive', subject='Fictional board meeting', with_='all')
        self.assertTrue(r.stdout.startswith('MT-0003'), r.stdout + r.stderr)
        m = c.meeting('MT-0003')
        self.assertTrue(m['whole_team'])
        self.assertNotIn('cos', m['participants'])
        self.assertNotIn('house', m['participants'])
        self.assertEqual(len(m['participants']), 22)
        self.assertEqual(m['entries'][0]['by'], 'founder')

    def test_a_proposed_meeting_counts_only_when_the_team_starts_it(self):
        c = self.c   # found in the first real meeting (Dec 17): the minutes' proposal used up the day's team meetings
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional proposal', '--with', 'cro', '--propose')
        self.assertTrue(r.stdout.startswith('MT-0001 · internal · proposed'), r.stdout + r.stderr)
        self.assertIsNone(c.meeting('MT-0001')['called_at'])
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional 1', '--with', 'cro,cfo')
        self.assertTrue(r.stdout.startswith('MT-0002 · internal · called'), r.stdout + r.stderr)
        r = c.wf('meeting-state', '--meeting', 'MT-0001', '--state', 'called')   # the team starts the proposal: it counts now
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = c.meeting('MT-0001')
        self.assertEqual((m['state'], m['started_by']), ('called', 'team'))
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'executive', '--subject', 'Fictional 2', '--with', 'cro')
        self.assertIn('called 2 meetings today', r.stdout)
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional 3', '--with', 'cfo', '--propose')
        self.assertTrue(r.stdout.startswith('MT-0003 · internal · proposed'), r.stdout + r.stderr)
        r = c.wf('meeting-state', '--meeting', 'MT-0003', '--state', 'called')
        self.assertIn('called 2 meetings today', r.stdout)
        self.assertEqual(c.meeting('MT-0003')['state'], 'proposed')
        r = c.founder('start', meeting='MT-0003')   # the founder may start it at any time, and it is not the team's
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = c.meeting('MT-0003')
        self.assertEqual((m['state'], m['started_by']), ('called', 'founder'))
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional 4', '--with', 'cfo')
        self.assertIn('called 2 meetings today', r.stdout)

    def test_scheduling_only_inside_the_founders_times(self):
        c = self.c
        t = weekday_ahead(14)
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'executive', '--subject', 'Fictional', '--with', 'cro', '--at', t.isoformat())
        self.assertIn('only inside the times', r.stdout)
        self.assertEqual(c.wf('meeting-slot').stdout.strip(), 'none: the founder has set no times for meetings')
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional', '--with', 'cro', '--at', t.isoformat())
        self.assertIn('Only a meeting with the founder is scheduled', r.stdout)
        r = c.wf('availability-set', '--windows-json', json.dumps([{'day': 'tue', 'from': '09:30', 'to': '12:00'}]))
        self.assertIn('availability saved: 1', r.stdout)
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'executive', '--subject', 'Fictional', '--with', 'cro', '--at', t.isoformat())
        self.assertTrue(r.stdout.startswith('MT-0001 · executive · called'), r.stdout)
        cal = c.json('02_Workforce/Work/deadlines.json')['items']
        self.assertEqual([x['meeting'] for x in cal], ['MT-0001'])
        self.assertEqual(cal[0]['date'], t.date().isoformat())
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'executive', '--subject', 'Fictional 2', '--with', 'cfo',
                 '--at', (t + datetime.timedelta(minutes=30)).isoformat())
        self.assertIn('meets MT-0001 at the same time', r.stdout)
        r = c.wf('meeting-call', '--by', 'cos', '--kind', 'executive', '--subject', 'Fictional 3', '--with', 'cfo',
                 '--at', t.replace(hour=15).isoformat())
        self.assertIn('outside the times', r.stdout)
        slot = datetime.datetime.fromisoformat(c.wf('meeting-slot').stdout.strip())
        self.assertEqual(slot.astimezone(TZ).weekday(), 1)
        bad = c.wf('availability-set', '--windows-json', json.dumps([{'day': 'tue', 'from': '09:30', 'to': '09:40'}]))
        self.assertIn('at least 30 minutes', bad.stdout)
        av = c.json('13_Human_Approval_Centre/Boardroom/availability.json')
        self.assertEqual(av['windows'], [{'day': 'tue', 'from': '09:30', 'to': '12:00'}])
        r = c.founder('cancel', meeting='MT-0001')
        self.assertIn('cancelled', r.stdout)
        self.assertTrue(c.json('02_Workforce/Work/deadlines.json')['items'][0]['what'].endswith('(cancelled)'))

    def test_contributions_need_their_own_run_record(self):
        c = self.c
        c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional', '--with', 'cro,cfo')
        stamp = datetime.datetime.now(TZ).strftime('%Y%m%d_%H%M%S')
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cro', '--kind', 'presentation', '--run', f'{stamp}_MT-0001_cro_presentation.json')
        self.assertIn('The agenda comes first', r.stdout)
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cos', '--kind', 'agenda', '--run', f'{stamp}_MT-0001_cos_agenda.json')
        self.assertIn('no run record', r.stdout)
        out = {'purpose': 'Fictional purpose.', 'items': [{'title': 'Fictional', 'owner': 'cro'}]}
        import hashlib
        rec = {'meeting': 'MT-0001', 'by': 'cos', 'kind': 'agenda', 'ok': True, 'output': out,
               'output_sha': hashlib.sha256(json.dumps(out, sort_keys=True, ensure_ascii=False).encode()).hexdigest()}
        name = f'{stamp}_MT-0001_cos_agenda.json'
        c.write('02_Workforce/Boardroom/Runs/' + name, json.dumps(dict(rec, output={'purpose': 'Changed after the run.', 'items': []})))
        self.assertIn('is not a finished agenda run', c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cos', '--kind', 'agenda', '--run', name).stdout)
        c.write('02_Workforce/Boardroom/Runs/' + name, json.dumps(rec))
        self.assertIn('The chair files the agenda', c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cro', '--kind', 'agenda', '--run', name).stdout)
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cos', '--kind', 'agenda', '--run', name)
        self.assertIn('#1 agenda by cos · in_session', r.stdout)
        self.assertIn('every contribution names its own run record',   # someone else's run record is not theirs
                      c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cro', '--kind', 'presentation', '--run', name).stdout)
        self.assertIn('already filed', c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cos', '--kind', 'agenda', '--run', name).stdout)
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'legal', '--kind', 'presentation', '--run', f'{stamp}_MT-0001_legal_presentation.json')
        self.assertIn('is not in MT-0001', r.stdout)
        audit = [json.loads(x) for x in c.read(os.path.join(c.root, '13_Human_Approval_Centre', 'Audit', 'audit.jsonl')).splitlines()]
        self.assertEqual([e['event'] for e in audit], ['meeting_call', 'meeting_contribution'])
        self.assertIn('chain intact', c.wf('verify-audit').stdout)

    def test_the_founders_press_is_filed_once(self):
        c = self.c
        ref = c.ref()
        a = c.founder('call', ref=ref, kind='internal', subject='Fictional', with_='cro,cfo', purpose='Fictional purpose')
        b = c.founder('call', ref=ref, kind='internal', subject='Fictional', with_='cro,cfo', purpose='Fictional purpose')
        self.assertTrue(a.stdout.startswith('MT-0001'))
        self.assertIn('already filed', b.stdout)
        self.assertEqual(c.wf('meetings').stdout.count('MT-'), 1)
        self.assertIn('bad --ref', c.wf('meeting-founder', '--action', 'say', '--ref', 'x', '--meeting', 'MT-0001', '--body=hi').stdout)
        r = c.founder('assign', meeting='MT-0001', owner='cfo', body='Fictional costing', due='2099-01-02')
        self.assertIn('MT-0001', r.stdout)
        tasks = c.json('02_Workforce/Work/tasks.json')['items']
        self.assertEqual((tasks[0]['owner'], tasks[0]['links'], tasks[0]['from'], tasks[0]['due']), ('cfo', ['MT-0001'], 'founder', '2099-01-02'))
        self.assertIn('Cancel it instead', c.founder('end', meeting='MT-0001').stdout)
        c.founder('say', meeting='MT-0001', body='Fictional words before the agenda')
        self.assertEqual(c.meeting('MT-0001')['state'], 'answering')
        self.assertIn('Cancel it instead', c.founder('end', meeting='MT-0001').stdout)   # no agenda yet: minutes could not be written


class Meetings(unittest.TestCase):
    def setUp(self):
        self.c = Copy()

    def tearDown(self):
        self.c.done()

    def test_an_internal_meeting_end_to_end(self):
        c = self.c
        c.mode(decisions=4, next_meeting=True)
        c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional launch readiness', '--with', 'cro,partnerships,cfo',
             '--purpose', 'Fictional purpose', '--agenda-item', 'Fictional item')
        r = c.br('--meeting', 'MT-0001')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = c.meeting('MT-0001')
        kinds = [(e['kind'], e['by']) for e in m['entries']]
        self.assertEqual(kinds[0], ('agenda', 'cos'))
        self.assertEqual([k for k in kinds if k[0] == 'presentation'], [('presentation', 'cro'), ('presentation', 'partnerships'), ('presentation', 'cfo')])
        self.assertEqual(len([k for k in kinds if k[0] == 'response']), 3)
        self.assertEqual(kinds[-1], ('minutes', 'cos'))
        self.assertEqual(m['state'], 'closed')
        self.assertEqual(len(m['runs']), 8)
        for e in m['entries']:
            self.assertTrue(os.path.exists(os.path.join(c.root, '02_Workforce', 'Boardroom', 'Runs', e['run'])), e)
            self.assertEqual(e['files_read'], ['09_Revenue_and_Sales/FICTIONAL_TEST_plan.md'])
        calls = c.calls()
        self.assertEqual(len(calls), 8)
        for x in calls:   # every run held to reading, with the other participants' folders as limits
            a = x['argv']
            self.assertEqual(a[a.index('--tools') + 1], 'Read')
            self.assertIn('--restricted', a)
            self.assertIn('inbox_responder_guard.py', x['hook'])
        hooks = [x['hook'] for x in calls]
        self.assertTrue(all('--with' in h for h in hooks))
        self.assertIn('--role cro --with cos --with partnerships --with cfo', hooks[1])
        self.assertIn('Everyone has presented; this is the second round', calls[4]['system'])
        self.assertIn('[2] Idris', calls[2]['prompt'])   # Robyn hears Idris before speaking
        out = m['outcomes']
        tasks = c.json('02_Workforce/Work/tasks.json')['items']
        self.assertEqual([(t['owner'], t['links']) for t in tasks], [('cro', ['MT-0001']), ('cos', ['MT-0001'])])
        self.assertEqual(tasks[0]['due'], '2099-01-05')
        self.assertIsNone(tasks[1]['due'])
        self.assertEqual(len(out['cards']), 3)   # three new cards a day
        waiting = [q for q in out['card_queue'] if not q.get('card')]
        self.assertEqual(len(waiting), 1)
        self.assertTrue(all(q['waits_until'] > datetime.datetime.now(TZ).date().isoformat() for q in waiting))
        d = c.json('13_Human_Approval_Centre/Decisions/' + out['cards'][0] + '.json')
        self.assertEqual(d['state'], 'waiting')
        self.assertEqual(d['versions'][0]['plan'], {'kind': 'task', 'owner': 'cro', 'title': d['versions'][0]['plan']['title']})
        st = c.json('13_Human_Approval_Centre/Inbox/' + out['staff'] + '.json')
        self.assertEqual(st['box'], 'staff')
        self.assertEqual(sorted(st['members']), ['cfo', 'cos', 'cro', 'partnerships'])
        self.assertIn('Fictional headline', st['messages'][0]['body'])
        self.assertTrue(st['review'])
        self.assertIsNone(out['inbox'])
        self.assertEqual(out['proposed'], ['MT-0002'])
        self.assertEqual(c.meeting('MT-0002')['state'], 'proposed')
        page = c.page()
        self.assertEqual([x['id'] for x in page['meetings']], ['MT-0001', 'MT-0002'])
        self.assertEqual(page['boardroom']['runs_today'], 8)
        self.assertFalse([t for t in page['threads'] if t.get('box') != 'staff'])   # nothing in My Inbox
        # a proposed meeting waits: the runner does not start it by itself
        r = c.br('--due')
        self.assertEqual(c.meeting('MT-0002')['state'], 'proposed')
        self.assertEqual(len(c.calls()), 8)
        self.assertIn('chain intact', c.wf('verify-audit').stdout)

    def test_a_double_press_is_filed_once(self):   # Fri Dec 18, 2026: "Explain more simply" twice in 3 s ran Idris twice (MT-0003)
        c = self.c
        mid = c.founder('call', kind='executive', subject='Fictional board meeting', with_='cro,cfo', purpose='Fictional purpose').stdout.split(' ')[0]
        c.br('--meeting', mid, '--woken-by', mid)
        a = c.founder('say', meeting=mid, body='Please explain this more simply.', says='simpler', to='cro', about='Fictional slide')
        b = c.founder('say', meeting=mid, body='Please explain this more simply.', says='simpler', to='cro', about='Fictional slide')
        self.assertEqual(a.returncode, 0, a.stdout + a.stderr)
        self.assertIn('You just asked that', b.stdout + b.stderr)
        self.assertEqual(sum(1 for e in c.meeting(mid)['entries'] if e['kind'] == 'founder'), 1)
        d = c.founder('say', meeting=mid, body='Please explain this more simply.', says='simpler', to='cro', about='Another fictional slide')
        self.assertEqual(d.returncode, 0, d.stdout + d.stderr)   # another slide is another question

    def test_a_meeting_with_the_founder(self):
        c = self.c
        r = c.founder('call', kind='executive', subject='Fictional board meeting', with_='cro,cfo', purpose='Fictional purpose')
        mid = r.stdout.split(' ')[0]
        c.br('--meeting', mid, '--woken-by', mid)
        m = c.meeting(mid)
        self.assertEqual(m['state'], 'waiting_for_you')
        self.assertEqual([e['kind'] for e in m['entries']], ['call', 'agenda', 'presentation', 'presentation', 'response', 'response'])
        self.assertIsNone(m['outcomes']['inbox'])   # the founder called it: no announcement
        self.assertIn('Only the founder ends a meeting', c.wf('meeting-state', '--meeting', mid, '--state', 'closing').stdout)
        self.assertIn('written when the founder ends it', c.wf('meeting-post', '--meeting', mid, '--by', 'cos', '--kind', 'minutes',
                                                               '--run', '20991231_000000_MT-0001_cos_minutes.json').stdout)
        c.founder('say', meeting=mid, body='Vera, what does the fictional plan cost?', says='challenge')
        self.assertEqual(c.meeting(mid)['state'], 'answering')
        c.br('--meeting', mid)
        m = c.meeting(mid)
        ans = [e for e in m['entries'] if e['kind'] == 'answer']
        self.assertEqual([(e['by'], e['answering']) for e in ans], [('cfo', 7)])
        self.assertEqual(m['state'], 'waiting_for_you')
        c.founder('say', meeting=mid, body='And the chair?')
        c.br('--meeting', mid)
        self.assertEqual([e['by'] for e in c.meeting(mid)['entries'] if e['kind'] == 'answer'], ['cfo', 'cos'])
        r = c.founder('say', meeting=mid, body='Fictional', to='legal')
        self.assertIn('is not in', r.stdout)
        c.founder('assign', meeting=mid, owner='cro', body='Fictional work for Idris')
        c.founder('end', meeting=mid)
        c.br('--meeting', mid)
        m = c.meeting(mid)
        self.assertEqual(m['state'], 'closed')
        self.assertEqual(m['entries'][-1]['kind'], 'minutes')
        th = c.json('13_Human_Approval_Centre/Inbox/' + m['outcomes']['inbox'] + '.json')
        self.assertEqual((th['with'], th['messages'][0]['from']), ('cos', 'cos'))
        self.assertIn(mid, th['messages'][0]['links'])
        self.assertEqual(len(m['outcomes']['tasks']), 3)   # the founder's assignment and two action items
        self.assertIn('Minutes: Fictional board meeting', th['subject'])

    def test_a_team_called_meeting_with_the_founder_is_announced_once(self):
        c = self.c
        c.wf('meeting-call', '--by', 'cos', '--kind', 'executive', '--subject', 'Fictional review', '--with', 'cro')
        c.br('--meeting', 'MT-0001')
        m = c.meeting('MT-0001')
        self.assertEqual(m['state'], 'waiting_for_you')
        th = c.json('13_Human_Approval_Centre/Inbox/' + m['outcomes']['inbox'] + '.json')
        self.assertIn('is ready in the Boardroom', th['messages'][0]['body'])
        c.br('--due')
        self.assertEqual(len(c.json('13_Human_Approval_Centre/Inbox/' + m['outcomes']['inbox'] + '.json')['messages']), 1)

    def test_a_member_who_cannot_run_is_not_counted_as_speaking(self):
        c = self.c
        c.mode(fail_for='Robyn')
        c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional', '--with', 'cro,partnerships')
        c.br('--meeting', 'MT-0001')
        m = c.meeting('MT-0001')
        self.assertFalse([e for e in m['entries'] if e.get('by') == 'partnerships'])
        notes = [e['body'] for e in m['entries'] if e['kind'] == 'hq']
        self.assertTrue(any('Robyn could not take part' in n and 'not signed in' in n for n in notes), notes)
        self.assertEqual(m['state'], 'closed')
        fails = [f for f in os.listdir(os.path.join(c.root, '02_Workforce', 'Boardroom', 'Runs')) if '_partnerships_' in f]
        self.assertEqual(len(fails), 1)
        self.assertFalse(json.loads(c.read(os.path.join(c.root, '02_Workforce', 'Boardroom', 'Runs', fails[0])))['ok'])

    def test_limits_and_the_switch(self):
        c = Copy(enabled=False)
        try:
            c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional', '--with', 'cro')
            r = c.br('--meeting', 'MT-0001')
            self.assertIn('switched off', r.stdout)
            self.assertEqual(c.calls(), [])
        finally:
            c.done()
        c = Copy(runs_per_day=2)
        try:
            c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional', '--with', 'cro,cfo')
            c.br('--meeting', 'MT-0001')
            m = c.meeting('MT-0001')
            self.assertEqual(len(c.calls()), 2)
            self.assertIn("Today's meeting runs are used", m['entries'][-1]['body'])
            self.assertEqual(m['state'], 'in_session')
            self.assertIsNone(m['working'])
        finally:
            c.done()

    def test_page_data_withholds_contact_details(self):
        c = self.c
        c.mode(contact=True)
        c.wf('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional', '--with', 'cro')
        c.br('--meeting', 'MT-0001')
        page = c.page()
        text = json.dumps(page['meetings'], ensure_ascii=False)
        self.assertNotIn('jane.doe@example.com', text)
        self.assertNotIn('416-555-0199', text)
        self.assertIn('[email withheld]', text)
        self.assertIn('[phone withheld]', text)

    def test_reading_is_limited_to_what_everyone_may_read(self):
        c = self.c
        g = os.path.join(c.root, '02_Workforce', 'tools', 'inbox_responder_guard.py')

        def read(rel, *roles):
            args = [PY, '-I', '-B', g, '--root', c.root, '--role', roles[0]] + sum((['--with', x] for x in roles[1:]), [])
            r = subprocess.run(args, input=json.dumps({'tool_name': 'Read', 'tool_input': {'file_path': os.path.join(c.root, rel)}, 'cwd': c.root}),
                               capture_output=True, text=True, timeout=30)
            return 'deny' if '"deny"' in r.stdout else 'ok'
        self.assertEqual(read('09_Revenue_and_Sales/FICTIONAL_TEST_plan.md', 'cro', 'cos', 'partnerships', 'cfo'), 'ok')
        self.assertEqual(read('08_Partnerships_and_Sponsorships/FICTIONAL_TEST_sponsors.md', 'cro', 'partnerships'), 'ok')
        self.assertEqual(read('08_Partnerships_and_Sponsorships/FICTIONAL_TEST_sponsors.md', 'cro', 'cos', 'partnerships', 'cfo'), 'deny')
        self.assertEqual(read('08_Partnerships_and_Sponsorships/FICTIONAL_TEST_sponsors.md', 'cos', 'cro', 'cfo'), 'deny')

    def test_a_long_list_of_members_gets_a_file_list_the_check_allows(self):
        c = self.c
        sys.path.insert(0, os.path.join(c.root, '02_Workforce', 'tools'))
        try:
            import importlib
            br = importlib.import_module('boardroom')
            B = br.Boardroom(c.root)
            path, _ = B.write_file_list(['cro', 'partnerships', 'cfo', 'marketing', 'clo', 'legal', 'cto', 'admin', 'quality', 'cos'])
            rel = os.path.relpath(path, os.path.realpath(c.root))
            self.assertRegex(rel, r'^02_Workforce/Inbox_Responder/HQ_file_list(?:_[a-z_]{1,60})?\.txt$')
        finally:
            sys.path.pop(0)
            sys.modules.pop('boardroom', None)
            sys.modules.pop('inbox_responder', None)


class Live(unittest.TestCase):
    """Live discussions (Thu Dec 17, 2026): every member speaks or passes, the founder's controls, motions, the chair's summary."""
    def setUp(self):
        self.c = Copy()
        c = self.c
        r = c.founder('call', kind='executive', subject='Fictional live meeting', with_='cro,partnerships,cfo')
        self.assertTrue(r.stdout.startswith('MT-0001'), r.stdout + r.stderr)   # the founder's own call starts at once
        r = c.br('--meeting', 'MT-0001')   # agenda, three presentations, the second round
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(c.meeting('MT-0001')['state'], 'waiting_for_you')
        self.before = len(c.calls())

    def tearDown(self):
        self.c.done()

    def kinds(self, m, kind):
        return [e for e in m['entries'] if e.get('kind') == kind]

    def test_an_open_discussion_runs_rounds_in_parallel_and_the_chair_sums_up(self):
        c = self.c
        c.mode(speak_rounds=1, slow=1)
        r = c.founder('discuss', meeting='MT-0001', body='Fictional topic: which sponsor first?', about='Fictional slide')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(c.meeting('MT-0001')['state'], 'answering')
        t0 = datetime.datetime.now()
        r = c.br('--meeting', 'MT-0001')
        took = (datetime.datetime.now() - t0).total_seconds()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = c.meeting('MT-0001')
        talk = self.kinds(m, 'discussion')
        r1 = [e for e in talk if e['round'] == 1]
        r2 = [e for e in talk if e['round'] == 2]
        self.assertEqual(sorted(e['by'] for e in r1), ['cfo', 'cro', 'partnerships'])
        self.assertTrue(all(e['speak'] == 'speak' and e['say'].startswith('Fictional point') for e in r1))
        self.assertTrue(all(e['to'] == ['all', 'founder'] for e in r1), [e.get('to') for e in r1])   # an unknown id is dropped
        self.assertEqual(sorted(e['by'] for e in r2), ['cfo', 'cro', 'partnerships'])   # everyone was addressed in round 1
        self.assertTrue(all(e['speak'] == 'pass' and 'say' not in e for e in r2))
        self.assertFalse([e for e in talk if e['round'] == 3])   # nobody spoke in round 2: the discussion rests
        trig = next(e for e in m['entries'] if e.get('kind') == 'discuss')
        self.assertTrue(all(e['trigger'] == trig['n'] and e['topic'] == trig['n'] for e in talk))
        self.assertEqual(trig['about'], 'Fictional slide')
        summ = self.kinds(m, 'summary')
        self.assertEqual(len(summ), 1)
        self.assertEqual((summ[0]['by'], summ[0]['trigger']), ('cos', trig['n']))
        self.assertEqual(summ[0]['disputes'][0]['between'], 'Idris and Robyn')
        self.assertEqual(m['state'], 'waiting_for_you')
        self.assertIsNone(m['working'])
        self.assertLess(took, 3 * 3 + 6, 'three members at once, not one after another')   # each stand-in run sleeps 1 s
        calls = c.calls()[self.before:]
        self.assertEqual([x['required'] for x in calls].count(['speak']), 6)
        first = next(x for x in calls if x['required'] == ['speak'])
        self.assertIn('Topic: Fictional topic: which sponsor first?', first['prompt'])
        self.assertIn('This is round 1 of at most 3', first['prompt'])
        self.assertIn('The founder is in the conversation', first['prompt'])
        md = c.read(os.path.join(c.root, '13_Human_Approval_Centre', 'Boardroom', 'MT-0001.md'))
        self.assertIn('_Passed: Fictional: nothing new to add._', md)
        self.assertIn('**To:** everyone, you', md)
        page = c.page()
        pm = next(x for x in page['meetings'] if x['id'] == 'MT-0001')
        self.assertEqual(pm['discussion']['topic']['n'], trig['n'])
        deck = next(x for x in page['presentations'] if x['meeting'] == 'MT-0001')
        self.assertTrue(any(sl['section'] == 'talk' for sl in deck['slides']), [sl['section'] for sl in deck['slides']])

    def test_observe_pause_and_resume(self):
        c = self.c
        c.mode(speak_rounds=0)
        self.assertEqual(c.founder('observe', meeting='MT-0001').returncode, 0)
        c.founder('discuss', meeting='MT-0001', body='Fictional topic')
        r = c.founder('pause', meeting='MT-0001')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c.br('--meeting', 'MT-0001')
        m = c.meeting('MT-0001')
        self.assertFalse(self.kinds(m, 'discussion'), 'nothing new starts while paused')
        self.assertEqual(m['state'], 'waiting_for_you')
        c.founder('resume', meeting='MT-0001')
        c.br('--meeting', 'MT-0001')
        m = c.meeting('MT-0001')
        talk = self.kinds(m, 'discussion')
        self.assertEqual(len(talk), 3)
        self.assertTrue(all(e['speak'] == 'pass' for e in talk))
        self.assertFalse(self.kinds(m, 'summary'), 'nobody spoke: nothing to sum up unless asked')
        calls = [x for x in c.calls()[self.before:] if x['required'] == ['speak']]
        self.assertIn('The founder is observing', calls[0]['prompt'])
        r = c.founder('summarize', meeting='MT-0001')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c.br('--meeting', 'MT-0001')
        self.assertEqual(len(self.kinds(c.meeting('MT-0001'), 'summary')), 1)

    def test_a_motion_records_positions_and_decides_nothing(self):
        c = self.c
        c.mode(position='oppose')
        cards = sorted(os.listdir(os.path.join(c.root, '13_Human_Approval_Centre', 'Decisions'))) \
            if os.path.isdir(os.path.join(c.root, '13_Human_Approval_Centre', 'Decisions')) else []
        r = c.founder('motion', meeting='MT-0001', body='Fictional motion: move the fictional target to Q2.')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c.br('--meeting', 'MT-0001')
        m = c.meeting('MT-0001')
        pos = self.kinds(m, 'position')
        self.assertEqual(sorted(e['by'] for e in pos), ['cfo', 'cro', 'partnerships'])
        self.assertTrue(all(e['position'] == 'oppose' and e['reason'].startswith('Fictional reason') for e in pos))
        after = sorted(os.listdir(os.path.join(c.root, '13_Human_Approval_Centre', 'Decisions'))) \
            if os.path.isdir(os.path.join(c.root, '13_Human_Approval_Centre', 'Decisions')) else []
        self.assertEqual(cards, after, 'a motion makes no card and decides nothing')
        run = next(f for f in os.listdir(os.path.join(c.root, '02_Workforce', 'Boardroom', 'Runs')) if f.endswith('_cro_position.json'))
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cro', '--kind', 'position', '--run', run, '--trigger', str(pos[0]['trigger']))
        self.assertIn('already', r.stdout + r.stderr)
        deck = next(x for x in c.page()['presentations'] if x['meeting'] == 'MT-0001')
        sl = next(x for x in deck['slides'] if x['section'] == 'talk' and x['title'].startswith('Your motion'))
        self.assertEqual([i['value'] for i in sl['chart']['items']], [0, 3, 0])

    def test_words_to_everyone_get_one_round_and_never_go_to_the_chair_alone(self):
        c = self.c
        c.mode(speak_rounds=3, pass_for=['Vera'])
        r = c.founder('say', meeting='MT-0001', body='Fictional question to everyone?', to='all')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c.br('--meeting', 'MT-0001')
        m = c.meeting('MT-0001')
        q = next(e for e in m['entries'] if e.get('kind') == 'founder' and e.get('to') == ['all'])
        self.assertEqual(q['rounds'], 1)
        talk = self.kinds(m, 'discussion')
        self.assertEqual(len(talk), 3)
        self.assertEqual({e['round'] for e in talk}, {1})
        self.assertEqual([e['by'] for e in talk if e['speak'] == 'pass'], ['cfo'])
        self.assertFalse([e for e in self.kinds(m, 'answer') if e.get('answering') == q['n']])

    def test_simpler_about_a_slide_goes_to_the_presenter(self):
        c = self.c
        r = c.founder('say', meeting='MT-0001', body='Please explain this more simply.', says='simpler', to='cro',
                      about='Fictional slide title')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c.br('--meeting', 'MT-0001')
        m = c.meeting('MT-0001')
        q = next(e for e in m['entries'] if e.get('says') == 'simpler')
        self.assertEqual(q['about'], 'Fictional slide title')
        ans = [e for e in self.kinds(m, 'answer') if e.get('answering') == q['n']]
        self.assertEqual([e['by'] for e in ans], ['cro'])
        call = [x for x in c.calls()[self.before:] if 'Answer the founder' in x['prompt'].strip().splitlines()[-1]][-1]
        self.assertIn('explain it more simply', call['prompt'])
        self.assertIn('Fictional slide title', call['prompt'])

    def test_limits_and_refusals(self):
        c = self.c
        c.write('02_Workforce/boardroom.json', json.dumps({'enabled': True, 'attempts': 1, 'retry_wait_seconds': 0, 'timeout_seconds': 20,
                                                          'budget_usd': 1, 'discussion_messages_max': 2}))
        c.mode(speak_rounds=3)
        c.founder('discuss', meeting='MT-0001', body='Fictional capped topic')
        c.br('--meeting', 'MT-0001')
        m = c.meeting('MT-0001')
        spoke = [e for e in self.kinds(m, 'discussion') if e['speak'] == 'speak']
        self.assertEqual(len(spoke), 2, 'never more speakers than the topic has room for')
        self.assertFalse([e for e in m['entries'] if e.get('kind') == 'hq' and 'could not take part' in (e.get('body') or '')])
        runs = os.path.join(c.root, '02_Workforce', 'Boardroom', 'Runs')
        filed = next(f for f in os.listdir(runs) if f.endswith('_discussion.json'))
        by = filed.split('_')[3]
        any_run = '20991231_000000_MT-0001_' + by + '_discussion.json'   # the same real record under a name not yet filed
        shutil.copy(os.path.join(runs, filed), os.path.join(runs, any_run))
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', by, '--kind', 'discussion', '--run', any_run)
        self.assertIn('--trigger', r.stdout + r.stderr)
        call_n = m['entries'][0]['n']
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', by, '--kind', 'discussion', '--run', any_run, '--trigger', str(call_n))
        self.assertIn('does not open a discussion', r.stdout + r.stderr)
        trig = next(e for e in m['entries'] if e.get('kind') == 'discuss')['n']
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', by, '--kind', 'discussion', '--run', any_run, '--trigger', str(trig))
        self.assertIn('already spoken or passed in this round', r.stdout + r.stderr)
        r = c.wf('meeting-post', '--meeting', 'MT-0001', '--by', 'cos', '--kind', 'discussion', '--run', any_run, '--trigger', str(trig))
        self.assertNotEqual(r.returncode, 0)
        for action, kw in (('discuss', {}), ('motion', {'body': 'x' * 601})):
            r = c.founder(action, meeting='MT-0001', **kw)
            self.assertNotEqual(r.returncode, 0, action)
        r = c.founder('next_topic', meeting='MT-0001')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        t = c.meeting('MT-0001')['entries'][-1]
        self.assertEqual((t['kind'], t['body'], t['opens']), ('topic', 'Fictional item', True))
        r = c.founder('next_topic', meeting='MT-0001')
        self.assertIn('last agenda item', r.stdout + r.stderr)

    def test_a_meeting_not_yet_open_refuses_the_controls(self):
        c = self.c
        r = c.founder('call', kind='executive', subject='Fictional second meeting', with_='cro')
        self.assertTrue(r.stdout.startswith('MT-0002'), r.stdout)
        for action in ('discuss', 'motion', 'summarize', 'next_topic'):
            r = c.founder(action, meeting='MT-0002', body='Fictional')
            self.assertNotEqual(r.returncode, 0, action)
        r = c.founder('pause', meeting='MT-0001')   # open, but no discussion yet
        self.assertIn('No discussion is open', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
