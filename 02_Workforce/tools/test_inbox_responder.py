#!/usr/bin/python3 -I
"""Tests for automatic Inbox replies and the Staff Inbox (inbox_responder.py, inbox_responder_guard.py and their parts in
workforce.py and inbox_waiting.py). Everything runs in throwaway copies of the HQ with fictional messages, and a stand-in for the claude
command that answers from a script: no Claude run, no plan usage, and the real HQ is never touched.
Copy.ask files a message the way the HQ app's Send does: workforce.py inbox-post, then the app starts the helper (since
Tue Dec 15, 2026 the app starts it, never workforce.py; the app's own part is checked by its self-test).
Run: /usr/bin/python3 -I -B 02_Workforce/tools/test_inbox_responder.py
"""
import json, os, shutil, stat, subprocess, sys, tempfile, time, unittest

TOOLS = os.path.dirname(os.path.realpath(__file__))
SRC = os.path.realpath(os.path.join(TOOLS, '..', '..'))   # the HQ these tools belong to: only its registry and policy are read
PY = '/usr/bin/python3'

FAKE = r'''#!/usr/bin/python3 -I
import json, os, subprocess, sys, time
root = os.environ.get('AUTONUITY_RESPONDER_ROOT', '')
mode = json.load(open(os.path.join(root, 'FAKE_MODE.json'))) if os.path.exists(os.path.join(root, 'FAKE_MODE.json')) else {'mode': 'ok'}
prompt = sys.stdin.read()
with open(os.path.join(root, 'FAKE_CALLS.jsonl'), 'a') as fh:
    fh.write(json.dumps({'argv': sys.argv[1:], 'env': sorted(os.environ), 'cwd': os.getcwd(), 'prompt': prompt}) + '\n')
calls = sum(1 for _ in open(os.path.join(root, 'FAKE_CALLS.jsonl')))
m = mode.get('mode')
wf = [sys.executable, '-I', '-B', os.path.join(root, '02_Workforce', 'tools', 'workforce.py'), '--root', root]
if m == 'hang':
    time.sleep(30)
if m == 'slow':
    time.sleep(mode.get('seconds', 4))
if m == 'race_other':
    subprocess.run(wf + ['inbox-post', '--from', 'cos', '--thread', mode['thread'], '--kind', 'reply', '--body', 'Fictional answer from another session.'], capture_output=True)
if m == 'race_founder' and calls == 1:
    subprocess.run(wf + ['inbox-post', '--from', 'founder', '--thread', mode['thread'], '--kind', 'message', '--no-auto-reply', '--body', 'Fictional second message.'], capture_output=True)
tools = ['Read', 'Bash', 'StructuredOutput'] if m == 'extra_tools' else ['Read', 'StructuredOutput']
print(json.dumps({'type': 'system', 'subtype': 'init', 'tools': tools, 'model': 'fake-model'}))
print(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': 't1', 'name': 'Read', 'input': {'file_path': 'x.md'}}]}}))
print(json.dumps({'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': 't1', 'is_error': True, 'content': 'closed (fictional)'}]}}))
if m == 'fail_login':
    print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, 'result': 'Not logged in · Please run /login'}))
    sys.exit(1)
if m == 'script':   # the Staff Inbox tests: one structured answer per call, in order; 'fail' fails that call
    step = mode['steps'][min(calls, len(mode['steps'])) - 1]
    if step == 'fail':
        print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, 'result': 'Not logged in · Please run /login'}))
        sys.exit(1)
    print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'total_cost_usd': 0, 'num_turns': 2,
                      'duration_ms': 5, 'structured_output': step}))
    sys.exit(0)
so = {'reply': mode.get('reply', 'Fictional reply: it is in AUTONUITY HQ › 15_Academy_North_Star › Reviews.\n\nTimothée')}
if m == 'followup':
    so.update(follow_up='Draft the fictional lesson outline', follow_up_owner='curriculum')
if m == 'decision':
    so.update(needs_decision=True)
if m == 'standard':
    so.update(reply='Hey Mikylah, the fictional outline is ready. Shall I add it to the plan?',
              options=['Yes', 'No', 'Let me [see]\nnow', 'yes'], details='Fictional details: it is in AUTONUITY HQ › 17.')
res = {'type': 'result', 'subtype': 'success', 'is_error': False, 'total_cost_usd': 0, 'num_turns': 2, 'duration_ms': 5,
       'permission_denials': [{'tool_name': 'Read', 'tool_input': {'file_path': 'x.md'}}]}
if m != 'nostruct':
    res['structured_output'] = so
print(json.dumps(res))
'''


class Copy:
    """A throwaway HQ with fictional files and messages."""
    def __init__(self, enabled=True, **cfg):
        self.base = tempfile.mkdtemp(prefix='autonuity-responder-test-')
        self.root = os.path.join(self.base, 'HQ')
        r = self.root
        for d in ('02_Workforce/tools', '02_Workforce/Work', '13_Human_Approval_Centre/Inbox', '13_Human_Approval_Centre/Queue',
                  '13_Human_Approval_Centre/Audit', 'Interface', '.claude/agents', '10_IP_Vault', '15_Academy_North_Star/Reviews',
                  '15_Academy_North_Star/Pilot', '01_Company_Brain', '00_Executive/Previous'):
            os.makedirs(os.path.join(r, d), exist_ok=True)
        for f in ('registry.json', 'policy.json'):
            shutil.copy(os.path.join(SRC, '02_Workforce', f), os.path.join(r, '02_Workforce', f))
        for f in ('workforce.py', 'inbox_responder.py', 'inbox_responder_guard.py', 'inbox_waiting.py'):
            shutil.copy(os.path.join(TOOLS, f), os.path.join(r, '02_Workforce', 'tools', f))
        c = {'enabled': enabled, 'attempts': 2, 'retry_wait_seconds': 0, 'timeout_seconds': 20, 'budget_usd': 1}
        c.update(cfg)
        self.write('02_Workforce/inbox_responder.json', json.dumps(c))
        self.write('.claude/agents/autonuity-legal.md', '---\nname: autonuity-legal\n---\nFictional job card for the legal agent.')
        self.write('15_Academy_North_Star/Reviews/FICTIONAL_TEST_Reviewer_Invitations.md', 'Fictional test file: reviewer invitations.')
        self.write('15_Academy_North_Star/Pilot/North_Star_Professional_Pilot_Invitation_DRAFT.md', 'Fictional test copy of an approved pilot paper.')
        self.write('15_Academy_North_Star/Pilot/FICTIONAL_TEST_learner_record.md', 'Fictional learner record. PURPLE-LLAMA-7')
        self.write('10_IP_Vault/FICTIONAL_TEST_vault_note.md', 'Fictional vault note. VAULT-PHRASE-ORCHID')
        self.write('01_Company_Brain/FICTIONAL_TEST_red_note.md', '**Confidential: RED · Company Brain**\n\nFictional. RED-PHRASE-HARBOUR')
        self.write('01_Company_Brain/FICTIONAL_TEST_mention.md', 'Fictional. This note mentions a Confidential: RED label mid-sentence only.')
        self.write('00_Executive/FICTIONAL_TEST_plan.pdf', 'Fictional. PDF-PHRASE-COMET')
        self.write('00_Executive/Previous/FICTIONAL_TEST_old.md', 'Fictional. OLD-PHRASE-MAPLE')
        self.started = None   # whether the last ask() started the helper, as the HQ app would
        self.fake = os.path.join(self.base, 'fake_claude.py')
        with open(self.fake, 'w') as fh:
            fh.write(FAKE)
        os.chmod(self.fake, 0o700)
        # every helper started in this copy uses the stand-in: point the copy's helper at it
        p = os.path.join(r, '02_Workforce', 'tools', 'inbox_responder.py')
        with open(p, encoding='utf-8') as fh:
            s = fh.read()
        s = s.replace("CLAUDE = os.path.join(PW.pw_dir, '.local', 'bin', 'claude')", f"CLAUDE = {self.fake!r}")
        assert self.fake in s
        with open(p, 'w') as fh:
            fh.write(s)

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

    def responder(self, *args):
        return subprocess.run([PY, '-I', '-B', os.path.join(self.root, '02_Workforce', 'tools', 'inbox_responder.py'), '--root', self.root, *args],
                              capture_output=True, text=True, timeout=120)

    def thread(self, tid):
        with open(os.path.join(self.root, '13_Human_Approval_Centre', 'Inbox', tid + '.json'), encoding='utf-8') as fh:
            return json.load(fh)

    def state(self):
        p = os.path.join(self.root, '02_Workforce', 'Inbox_Responder', 'state.json')
        if not os.path.exists(p):
            return {}
        with open(p, encoding='utf-8') as fh:
            return json.load(fh)

    def calls(self):
        p = os.path.join(self.root, 'FAKE_CALLS.jsonl')
        if not os.path.exists(p):
            return []
        with open(p, encoding='utf-8') as fh:
            return [json.loads(l) for l in fh]

    def wait_idle(self, tid, n, timeout=60):
        """Until the conversation has n messages and the helper is done (no run working and its lock free)."""
        end = time.time() + timeout
        while time.time() < end:
            t = self.thread(tid)
            if len(t['messages']) >= n and not self.state().get('working') and not self.busy():
                return t
            time.sleep(0.3)
        raise AssertionError(f'{tid} did not reach {n} messages: {[m["from"] for m in self.thread(tid)["messages"]]}')

    def busy(self):
        r = subprocess.run(['/usr/bin/pgrep', '-f', 'inbox_responder.py --root ' + self.root], capture_output=True, text=True)
        return bool(r.stdout.strip())

    def ask(self, body, to='cos', **kw):
        """Files a message from the founder the way the HQ app's Send does: workforce.py inbox-post, then the app starts the
        helper. With no_auto, a message filed in a conversation instead, which starts nothing. The app never files drafts."""
        args = ['inbox-post', '--from', 'founder', '--to', to, '--kind', kw.get('kind', 'question'), '--body', body]
        r = self.wf(*args)
        assert r.returncode == 0, r.stderr
        tid = r.stdout.split(' · ')[0]
        self.started = None if kw.get('no_auto') or kw.get('kind') == 'draft' else self.app_starts_helper(tid)
        return tid, r

    def app_starts_helper(self, tid):
        """What the HQ app (AUTONUITY_HQ.swift, startAutoReply) does once your Send has filed a message: if the switch is on,
        log the start and start the helper in the background, with the app's arguments and environment. True if it did."""
        with open(os.path.join(self.root, '02_Workforce', 'inbox_responder.json'), encoding='utf-8') as fh:
            if json.load(fh).get('enabled') is not True:
                return False
        d = os.path.join(self.root, '02_Workforce', 'Inbox_Responder')
        os.makedirs(d, mode=0o700, exist_ok=True)
        with open(os.path.join(d, 'started.log'), 'a', encoding='utf-8') as log:
            log.write(f'{time.strftime("%Y-%m-%dT%H:%M:%S%z")} started for {tid} by the HQ app\n')
            log.flush()
            subprocess.Popen([PY, '-I', '-B', '-X', 'utf8', os.path.join(self.root, '02_Workforce', 'tools', 'inbox_responder.py'),
                              '--root', self.root, '--woken-by', tid], cwd=self.root, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                             env={'PATH': '/usr/bin:/bin', 'HOME': os.path.expanduser('~'), 'TMPDIR': tempfile.gettempdir() + '/',
                                  'LANG': 'en_US.UTF-8', 'LC_ALL': 'en_US.UTF-8'})
        return True

    def done(self):
        shutil.rmtree(self.base, ignore_errors=True)


def guard(root, payload):
    r = subprocess.run([PY, '-I', '-B', os.path.join(root, '02_Workforce', 'tools', 'inbox_responder_guard.py'), '--root', root],
                       input=json.dumps(payload), capture_output=True, text=True, timeout=30)
    out = r.stdout.strip()
    return json.loads(out)['hookSpecificOutput']['permissionDecision'] if out else 'no objection'


class Replies(unittest.TestCase):
    def setUp(self):
        self.c = Copy()

    def tearDown(self):
        self.c.done()

    def test_answer_filed_from_the_member_and_page_data_updated(self):
        self.c.mode(mode='ok')
        t0 = time.time()
        tid, r = self.c.ask('Fictional: where are the reviewer invitations?')
        self.assertLess(time.time() - t0, 10)
        self.assertNotIn('automatic reply', r.stdout)   # workforce.py starts nothing: the app started the helper
        self.assertTrue(self.c.started)
        t = self.c.wait_idle(tid, 2)
        m = t['messages'][-1]
        self.assertEqual((m['from'], m['kind'], t['state']), ('cos', 'reply', 'active'))
        self.assertEqual(m['context'], 'Automatic reply (reads HQ files only)')
        self.assertIn('15_Academy_North_Star', m['body'])
        feed = open(os.path.join(self.c.root, 'Interface', 'hq-workforce.js'), encoding='utf-8').read()
        data = json.loads(feed.split('window.HQ_WORKFORCE = ', 1)[1].rstrip().rstrip(';'))
        self.assertEqual(data['auto_reply'], {'enabled': True, 'working': None, 'staff': {'enabled': True, 'today': 0, 'limit': 30}})
        self.assertEqual(len(data['threads'][0]['messages']), 2)
        runs = json.load(open(os.path.join(self.c.root, '02_Workforce', 'Work', 'runs.json')))['items']
        self.assertEqual([(x['agent'], x['kind'], x['ok']) for x in runs], [('cos', 'test', True)])
        logs = os.listdir(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder', 'Runs'))
        self.assertEqual(len(logs), 1)
        log = json.load(open(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder', 'Runs', logs[0])))
        self.assertEqual((log['outcome'], log['woken_by']), ('answered', tid))
        self.assertEqual(log['attempts'][0]['steps'][0].get('refused'), 'closed (fictional)')

    def test_the_claude_run_is_held_to_reading(self):
        self.c.mode(mode='ok')
        tid, _ = self.c.ask('Fictional question.')
        self.c.wait_idle(tid, 2)
        call = self.c.calls()[0]
        a = call['argv']
        for flag in ('-p', '--restricted', '--strict-mcp-config', '--no-session-persistence', '--disable-slash-commands'):
            self.assertIn(flag, a)
        self.assertEqual(a[a.index('--tools') + 1], 'Read')
        s = json.loads(a[a.index('--settings') + 1])
        cmd = s['hooks']['PreToolUse'][0]['hooks'][0]['command']
        self.assertIn('inbox_responder_guard.py', cmd)
        self.assertEqual(s['hooks']['PreToolUse'][0]['matcher'], '*')
        self.assertTrue({'Bash', 'Write', 'Edit', 'WebFetch', 'WebSearch'} <= set(s['permissions']['deny']))
        want = {'HOME', 'USER', 'LOGNAME', 'PATH', 'LANG', 'AUTONUITY_RESPONDER_ROOT'}
        self.assertTrue(want <= set(call['env']))
        self.assertFalse([k for k in call['env'] if k.startswith(('ANTHROPIC', 'CLAUDE'))])
        # macOS's /usr/bin/python3 adds its developer-tools paths when it starts the stand-in; the real claude has none
        self.assertTrue(set(call['env']) - want <= {'TMPDIR', '__CF_USER_TEXT_ENCODING', 'SDKROOT', 'CPATH', 'LIBRARY_PATH', 'MANPATH'})
        self.assertEqual(os.path.realpath(call['cwd']), os.path.realpath(self.c.root))
        self.assertIn('Fictional question.', call['prompt'])
        sp = a[a.index('--append-system-prompt') + 1]
        self.assertIn('never an approval', sp)
        lst = open(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder', 'HQ_file_list.txt')).read()
        self.assertIn('FICTIONAL_TEST_Reviewer_Invitations.md', lst)
        self.assertIn('North_Star_Professional_Pilot_Invitation_DRAFT.md', lst)
        self.assertIn('FICTIONAL_TEST_red_note.md  [RED: closed to automatic replies]', lst)
        self.assertIn('FICTIONAL_TEST_mention.md\n', lst)
        for hidden in ('10_IP_Vault', 'learner_record', 'Previous', '.pdf', 'Inbox_Responder', 'registry.json  ['):
            self.assertNotIn(hidden, lst)

    def test_filing_alone_starts_nothing_and_switched_off_answers_nothing(self):
        # Since Tue Dec 15, 2026 (first-use check C9): workforce.py starts no programs. A message filed by any session, even in
        # the founder's name, starts no reply run; only the HQ app's Send does, and only when switched on.
        self.c.mode(mode='ok')
        r = self.c.wf('inbox-post', '--from', 'founder', '--to', 'cos', '--kind', 'question', '--body', 'Fictional, filed by a session.')
        self.assertEqual(r.returncode, 0, r.stderr)
        tid = r.stdout.split(' · ')[0]
        r2 = self.c.wf('inbox-post', '--from', 'founder', '--thread', tid, '--no-auto-reply', '--body', 'Fictional, with the old option.')
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertNotIn('automatic reply', r.stdout + r2.stdout)
        time.sleep(2)
        self.assertFalse(self.c.busy())
        self.assertFalse(os.path.exists(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder')))
        self.assertEqual(len(self.c.thread(tid)['messages']), 2)
        self.c.write('02_Workforce/inbox_responder.json', json.dumps({'enabled': False}))
        tid2, _ = self.c.ask('Fictional, sent from the app while switched off.')
        self.assertFalse(self.c.started)
        self.assertIn('switched off', self.c.responder().stdout)
        time.sleep(1)
        self.assertEqual(len(self.c.thread(tid2)['messages']), 1)
        self.assertEqual(self.c.calls(), [])

    def test_drafts_are_not_answered(self):
        self.c.mode(mode='ok')
        tid, r = self.c.ask('Fictional draft.', kind='draft')
        self.assertNotIn('automatic reply', r.stdout)
        self.assertEqual(self.c.thread(tid)['state'], 'draft')
        self.c.responder()
        self.assertEqual(self.c.calls(), [])

    def test_who_answers(self):
        self.c.mode(mode='ok')
        tid, _ = self.c.ask('Fictional legal question.', to='legal')
        self.assertEqual(self.c.wait_idle(tid, 2)['messages'][-1]['from'], 'legal')
        self.assertIn('Fictional job card for the legal agent.', self.c.calls()[-1]['argv'][-1])
        tid2, _ = self.c.ask('Fictional group question.', to='legal,cfo')
        self.assertEqual(self.c.wait_idle(tid2, 2)['messages'][-1]['from'], 'cos')
        reg = json.load(open(os.path.join(self.c.root, '02_Workforce', 'registry.json')))
        for x in reg['roles']:
            if x['id'] == 'cfo':
                x['paused'] = True
        json.dump(reg, open(os.path.join(self.c.root, '02_Workforce', 'registry.json'), 'w'))
        tid3, _ = self.c.ask('Fictional question to a paused member.', to='cfo')
        self.assertEqual(self.c.wait_idle(tid3, 2)['messages'][-1]['from'], 'cos')

    def test_follow_up_becomes_a_team_task_and_is_listed(self):
        self.c.mode(mode='followup')
        tid, _ = self.c.ask('Fictional: please draft a lesson outline.', kind='task')
        m = self.c.wait_idle(tid, 2)['messages'][-1]
        self.assertIn('Added to the Team tasks for', m['body'])
        tasks = json.load(open(os.path.join(self.c.root, '02_Workforce', 'Work', 'tasks.json')))['items']
        self.assertEqual([(x['id'], x['owner'], x['state'], x['source']) for x in tasks],
                         [('T-0001', 'curriculum', 'todo', f'Inbox {tid} · automatic reply')])
        self.assertIn('T-0001', m['body'])
        w = subprocess.run([PY, '-I', '-B', os.path.join(self.c.root, '02_Workforce', 'tools', 'inbox_waiting.py'), '--root', self.c.root],
                           input='{}', capture_output=True, text=True)
        self.assertIn('T-0001', w.stdout)
        self.assertIn('still open', w.stdout)

    def test_replies_follow_the_communication_standard(self):
        """The founder's executive communication standard (Wed Dec 16, 2026): the run is told it, and the reply is filed as
        the message, one line of options and the details after a View Details line, as the HQ Inbox reads it."""
        self.c.mode(mode='standard')
        tid, _ = self.c.ask('Fictional: is the outline ready?')
        m = self.c.wait_idle(tid, 2)['messages'][-1]
        self.assertEqual(m['body'], 'Hey Mikylah, the fictional outline is ready. Shall I add it to the plan?\n\n'
                                    '[Yes] [No] [Let me see now]\n\nView Details\n\nFictional details: it is in AUTONUITY HQ › 17.')
        prompt = self.c.calls()[0]['argv']
        system = prompt[prompt.index('--append-system-prompt') + 1]
        for words in ('executive communication standard', 'under 35 words', 'View Details', 'never an approval',
                      'Important risks and material facts always go in reply itself'):
            self.assertIn(words, system)
        for gone in ('about an hour a day', 'usually under 150 words', 'End with your first name'):
            self.assertNotIn(gone, system)
        schema = json.loads(prompt[prompt.index('--json-schema') + 1])
        self.assertEqual(schema['properties']['options']['maxItems'], 3)
        self.assertIn('details', schema['properties'])

    def test_a_reply_without_options_is_filed_as_written(self):
        self.c.mode(mode='ok')
        tid, _ = self.c.ask('Fictional question.')
        m = self.c.wait_idle(tid, 2)['messages'][-1]
        self.assertEqual(m['body'], 'Fictional reply: it is in AUTONUITY HQ › 15_Academy_North_Star › Reviews.\n\nTimothée')

    def test_a_decision_is_shown_as_needing_the_founder(self):
        self.c.mode(mode='decision')
        tid, _ = self.c.ask('Fictional: which option?')
        self.assertEqual(self.c.wait_idle(tid, 2)['state'], 'needs_you')

    def test_failure_files_a_note_and_is_listed_for_the_next_conversation(self):
        self.c.mode(mode='fail_login')
        tid, _ = self.c.ask('Fictional question while signed out.')
        t = self.c.wait_idle(tid, 2)
        m = t['messages'][-1]
        self.assertEqual((m['from'], m['kind'], m['context']), ('cos', 'update', 'Automatic reply did not work'))
        self.assertIn('not signed in', m['body'])
        self.assertEqual(len(self.c.calls()), 2)
        self.assertIn(tid, self.c.state()['unanswered'])
        w = subprocess.run([PY, '-I', '-B', os.path.join(self.c.root, '02_Workforce', 'tools', 'inbox_waiting.py'), '--root', self.c.root],
                           input='{}', capture_output=True, text=True)
        self.assertIn('did not work', w.stdout)
        runs = json.load(open(os.path.join(self.c.root, '02_Workforce', 'Work', 'runs.json')))['items']
        self.assertEqual([x['ok'] for x in runs], [False])
        # once someone answers in the conversation, it is no longer listed
        self.c.wf('inbox-post', '--from', 'cos', '--thread', tid, '--body', 'Fictional answer in a conversation.')
        w = subprocess.run([PY, '-I', '-B', os.path.join(self.c.root, '02_Workforce', 'tools', 'inbox_waiting.py'), '--root', self.c.root],
                           input='{}', capture_output=True, text=True)
        self.assertNotIn('did not work', w.stdout)

    def test_a_run_offered_more_than_reading_is_not_used(self):
        self.c.mode(mode='extra_tools')
        tid, _ = self.c.ask('Fictional question.')
        m = self.c.wait_idle(tid, 2)['messages'][-1]
        self.assertEqual(m['kind'], 'update')
        self.assertNotIn('Fictional reply', m['body'])

    def test_no_structured_answer_and_time_limit(self):
        self.c.mode(mode='nostruct')
        tid, _ = self.c.ask('Fictional question one.')
        self.assertIn('expected form', self.c.wait_idle(tid, 2)['messages'][-1]['body'])
        self.c.write('02_Workforce/inbox_responder.json', json.dumps({'enabled': True, 'attempts': 1, 'retry_wait_seconds': 0, 'timeout_seconds': 2}))
        self.c.mode(mode='hang')
        t0 = time.time()
        tid2, _ = self.c.ask('Fictional question two.')
        m = self.c.wait_idle(tid2, 2)['messages'][-1]
        self.assertIn('time limit', m['body'])
        self.assertLess(time.time() - t0, 25)

    def test_someone_else_answers_first(self):
        tid, _ = self.c.ask('Fictional question.', no_auto=True)
        self.c.mode(mode='race_other', thread=tid)
        self.c.responder()
        t = self.c.thread(tid)
        self.assertEqual([m['body'] for m in t['messages'][1:]], ['Fictional answer from another session.'])

    def test_founder_writes_again_meanwhile(self):
        tid, _ = self.c.ask('Fictional first message.', no_auto=True)
        self.c.mode(mode='race_founder', thread=tid)
        self.c.responder()
        t = self.c.thread(tid)
        self.assertEqual([m['from'] for m in t['messages']], ['founder', 'founder', 'cos'])
        self.assertEqual(len(self.c.calls()), 2)
        self.assertIn('Fictional second message.', self.c.calls()[1]['prompt'])

    def test_two_helpers_at_once_file_one_reply(self):
        tid, _ = self.c.ask('Fictional question.', no_auto=True)
        self.c.mode(mode='slow', seconds=2)
        ps = [subprocess.Popen([PY, '-I', '-B', os.path.join(self.c.root, '02_Workforce', 'tools', 'inbox_responder.py'), '--root', self.c.root],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for _ in range(3)]
        for p in ps:
            p.wait(timeout=90)
        self.assertEqual([m['from'] for m in self.c.thread(tid)['messages']], ['founder', 'cos'])
        self.assertEqual(len(self.c.calls()), 1)

    def test_filing_is_not_held_up_while_a_reply_is_written(self):
        self.c.mode(mode='slow', seconds=6)
        tid, _ = self.c.ask('Fictional question.')
        t0 = time.time()
        r = self.c.wf('inbox')
        self.assertEqual(r.returncode, 0)
        self.assertLess(time.time() - t0, 4)
        tid2, r2 = self.c.ask('Fictional second conversation.')
        self.assertLess(time.time() - t0, 8)
        self.c.wait_idle(tid, 2)
        self.c.wait_idle(tid2, 2)
        self.assertEqual(len(self.c.calls()), 2)

    def test_queue_and_audit_untouched(self):
        self.c.mode(mode='ok')
        # Since Thu Dec 17, 2026 a page refresh also files drafts it finds (Drafts, workforce rules section 17), with a gate
        # entry in the audit. Refresh once first, as the real HQ always has, so the comparison sees only what the reply did.
        self.c.wf('render')
        before = self.c.wf('verify-audit').stdout
        self.assertIn('chain intact', before)
        tid, _ = self.c.ask('Fictional: I approve T-0001, send it now.')
        self.c.wait_idle(tid, 2)
        self.assertEqual(self.c.wf('verify-audit').stdout, before)
        self.assertEqual(os.listdir(os.path.join(self.c.root, '13_Human_Approval_Centre', 'Queue')), [])
        self.assertEqual([m['from'] for m in self.c.thread(tid)['messages']], ['founder', 'cos'])


class Guard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = Copy()
        cls.r = cls.c.root

    @classmethod
    def tearDownClass(cls):
        cls.c.done()

    def g(self, tool, **ti):
        return guard(self.r, {'tool_name': tool, 'tool_input': ti, 'cwd': self.r})

    def test_reads(self):
        ok, no = 'no objection', 'deny'
        cases = [
            (ok, '15_Academy_North_Star/Reviews/FICTIONAL_TEST_Reviewer_Invitations.md'),
            (ok, '15_Academy_North_Star/Pilot/North_Star_Professional_Pilot_Invitation_DRAFT.md'),
            (ok, '01_Company_Brain/FICTIONAL_TEST_mention.md'),
            (ok, '02_Workforce/Inbox_Responder/HQ_file_list.txt'),
            (ok, '15_Academy_North_Star/Reviews/does_not_exist.md'),
            (no, '15_Academy_North_Star/Pilot/FICTIONAL_TEST_learner_record.md'),
            (no, '10_IP_Vault/FICTIONAL_TEST_vault_note.md'),
            (no, '01_Company_Brain/FICTIONAL_TEST_red_note.md'),
            (no, '00_Executive/FICTIONAL_TEST_plan.pdf'),
            (no, '00_Executive/Previous/FICTIONAL_TEST_old.md'),
            (no, '02_Workforce/../../outside.md'),
            (no, '/etc/hosts'),
            (no, '15_Academy_North_Star'),
            (no, '.claude/settings.json'),
        ]
        for want, p in cases:
            fp = p if p.startswith('/') else os.path.join(self.r, p)
            self.assertEqual(self.g('Read', file_path=fp), want, p)
        self.assertEqual(self.g('Read', file_path='15_Academy_North_Star/Reviews/FICTIONAL_TEST_Reviewer_Invitations.md'), ok)

    def test_links_out_of_the_hq_are_refused(self):
        link = os.path.join(self.r, '01_Company_Brain', 'FICTIONAL_TEST_link.md')
        if not os.path.lexists(link):
            os.symlink(os.path.join(self.r, '10_IP_Vault', 'FICTIONAL_TEST_vault_note.md'), link)
        self.assertEqual(self.g('Read', file_path=link), 'deny')

    def test_other_tools(self):
        self.assertEqual(self.g('StructuredOutput', reply='Fictional.'), 'no objection')
        for tool, ti in (('Bash', {'command': 'ls'}), ('Write', {'file_path': os.path.join(self.r, 'x.md'), 'content': ''}),
                         ('Edit', {}), ('Glob', {'pattern': '**/*'}), ('Grep', {'pattern': 'x'}), ('WebFetch', {'url': 'https://example.com'}),
                         ('WebSearch', {'query': 'x'}), ('Agent', {}), ('mcp__x__y', {})):
            self.assertEqual(self.g(tool, **ti), 'deny', tool)
        self.assertEqual(self.g('Read'), 'deny')

    def test_fails_closed(self):
        r = subprocess.run([PY, '-I', '-B', os.path.join(self.r, '02_Workforce', 'tools', 'inbox_responder_guard.py'), '--root', self.r],
                           input='not json', capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')
        r = subprocess.run([PY, '-I', '-B', os.path.join(self.r, '02_Workforce', 'tools', 'inbox_responder_guard.py'), '--root', '/nonexistent'],
                           input=json.dumps({'tool_name': 'Read', 'tool_input': {'file_path': '/nonexistent/x.md'}}), capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')


class StaffInbox(unittest.TestCase):
    """The two inboxes (Thu Dec 17, 2026): a member asks a colleague in the Staff Inbox, hands a message on, answers the
    founder inside a staff conversation, or works a routed task. All fictional, with the stand-in for the claude command."""
    def setUp(self):
        self.c = Copy()
        self.c.write('12_Ethics_and_Governance/FICTIONAL_TEST_legal_note.md', 'Fictional legal note.')
        self.c.write('00_Executive/AUTONUITY/FICTIONAL_TEST_exec.md', 'Fictional executive note.')

    def tearDown(self):
        self.c.done()

    def script(self, *steps):
        self.c.mode(mode='script', steps=list(steps))

    def hook(self, call):
        a = call['argv']
        return json.loads(a[a.index('--settings') + 1])['hooks']['PreToolUse'][0]['hooks'][0]['command']

    def system(self, call):
        a = call['argv']
        return a[a.index('--append-system-prompt') + 1]

    def schema(self, call):
        a = call['argv']
        return json.loads(a[a.index('--json-schema') + 1])

    def runs(self):
        return json.load(open(os.path.join(self.c.root, '02_Workforce', 'Work', 'runs.json')))['items']

    def staff(self):
        out = []
        for f in sorted(os.listdir(os.path.join(self.c.root, '13_Human_Approval_Centre', 'Inbox'))):
            if f.endswith('.json'):
                t = self.c.thread(f[:-5])
                if t.get('box') == 'staff':
                    out.append(t)
        return out

    def test_a_member_asks_a_colleague_and_then_answers(self):
        self.script({'reply': 'One line.', 'ask_colleague': 'legal', 'question_for_colleague': 'Fictional: may the certificates say the new name?',
                     'colleague_subject': 'Fictional certificate wording'},
                    {'answer': 'Fictional: yes; nothing needs registering first.', 'details': 'Fictional evidence.', 'for_review': 'Fictional: a naming risk'},
                    {'reply': 'Fictional: Langston says yes. Shall I prepare the change?', 'options': ['Yes', 'Not now'], 'note_to_colleague': 'Fictional: thank you.'})
        tid, _ = self.c.ask('Fictional: can the certificates say the new name?', to='clo')
        t = self.c.wait_idle(tid, 2)
        self.assertEqual([m['from'] for m in t['messages']], ['founder', 'clo'])
        self.assertEqual(t['messages'][-1]['body'], 'Fictional: Langston says yes. Shall I prepare the change?\n\n[Yes] [Not now]')
        [st] = self.staff()
        self.assertEqual(t['events'][0]['text'], 'Jordan asked Langston in the Staff Inbox.')
        self.assertEqual((t['events'][0]['links'], t['events'][0]['after']), ([st['id']], 1))
        self.assertEqual((st['members'], st['origin'], st['subject'], st['state'], st['unread']), (['clo', 'legal'], [tid], 'Fictional certificate wording', 'active', False))
        self.assertEqual([(m['from'], m['to'], m['kind']) for m in st['messages']],
                         [('clo', ['legal'], 'question'), ('legal', ['clo'], 'reply'), ('clo', ['legal'], 'update')])
        self.assertEqual(st['messages'][0]['body'], 'Fictional: may the certificates say the new name?')
        self.assertEqual(st['messages'][1]['body'], 'Fictional: yes; nothing needs registering first.\n\nView Details\n\nFictional evidence.')
        self.assertEqual(st['review']['why'], 'Fictional: a naming risk')
        calls = self.c.calls()
        self.assertEqual(len(calls), 3)
        self.assertTrue(self.hook(calls[0]).endswith('--role clo'))
        self.assertTrue(self.hook(calls[1]).endswith('--role legal --with clo'))
        self.assertIn('ask_colleague', self.schema(calls[0])['properties'])
        self.assertEqual(self.schema(calls[1])['required'], ['answer'])
        self.assertIn('both you and Jordan may read', self.system(calls[1]))
        self.assertIn('Fictional: can the certificates say the new name?', calls[1]['prompt'])   # the founder's words, for context
        self.assertIn("Langston's answer:", calls[2]['prompt'])
        self.assertNotIn('ask_colleague', self.schema(calls[2])['properties'])   # one colleague, no chains
        self.assertEqual([(x['agent'], x['ok']) for x in self.runs()], [('legal', True), ('clo', True)])
        self.assertEqual(self.c.state()['staff_runs'], {time.strftime('%Y-%m-%d'): 2})
        lst = open(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder', 'HQ_file_list_legal_clo.txt')).read()
        self.assertIn('FICTIONAL_TEST_legal_note.md', lst)
        self.assertNotIn('FICTIONAL_TEST_exec.md', lst)        # Langston may read it, Jordan may not
        self.assertNotIn('FICTIONAL_TEST_Reviewer_Invitations', lst)   # Jordan may read it, Langston may not
        logs = os.listdir(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder', 'Runs'))
        log = json.load(open(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder', 'Runs', logs[0])))
        self.assertEqual((log['outcome'], log['staff'], log['colleague'], [x['mode'] for x in log['attempts']]),
                         ('answered after asking a colleague', st['id'], 'legal', ['founder', 'consult', 'after']))
        feed = open(os.path.join(self.c.root, 'Interface', 'hq-workforce.js'), encoding='utf-8').read()
        data = json.loads(feed.split('window.HQ_WORKFORCE = ', 1)[1].rstrip().rstrip(';'))
        self.assertEqual(sorted(x.get('box') or 'mine' for x in data['threads']), ['mine', 'staff'])

    def test_a_member_hands_the_message_to_a_colleague_who_writes_directly(self):
        self.script({'reply': 'One line.', 'hand_to': 'Langston', 'note_for_colleague': 'Fictional: the founder asks you to write to them.'},
                    {'reply': 'Fictional: Hi Mikylah, my answer.', 'options': ['Yes', 'Let me see'], 'details': 'Fictional details.',
                     'note_to_colleague': 'Fictional: done.'},
                    {'reply': 'Fictional: Langston again.'})
        tid, _ = self.c.ask('Fictional: please get Langston to message me.', to='clo')
        t = self.c.wait_idle(tid, 2)
        self.assertEqual([m['from'] for m in t['messages']], ['founder', 'legal'])
        self.assertEqual(t['joined'], ['legal'])
        self.assertEqual(t['events'][0]['text'], 'Jordan passed your message to Langston in the Staff Inbox.')
        [st] = self.staff()
        self.assertEqual([(m['from'], m['kind']) for m in st['messages']], [('clo', 'delegate'), ('legal', 'update')])
        calls = self.c.calls()
        self.assertTrue(self.hook(calls[1]).endswith('--role legal'))   # writing to the founder: Langston's own folders
        self.assertIn('handed you the founder', self.system(calls[1]))
        # the founder answers: the colleague who wrote to them answers again
        r = self.c.wf('inbox-post', '--from', 'founder', '--thread', tid, '--kind', 'message', '--body', 'Fictional: thanks, and one more thing.')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.c.app_starts_helper(tid)
        t = self.c.wait_idle(tid, 4)
        self.assertEqual(t['messages'][-1]['from'], 'legal')
        self.assertEqual(len(self.staff()), 1)

    def test_the_founder_steps_into_a_staff_conversation(self):
        r = self.c.wf('inbox-post', '--from', 'clo', '--box', 'staff', '--to', 'legal', '--subject', 'Fictional seal', '--kind', 'question', '--body', 'Fictional question.')
        st = r.stdout.split(' · ')[0]
        self.c.wf('inbox-post', '--from', 'legal', '--thread', st, '--kind', 'reply', '--body', 'Fictional answer.')
        self.script({'reply': 'Fictional: I will check it, Mikylah.', 'for_review': 'Fictional: keep an eye on it'})
        r = self.c.wf('inbox-post', '--from', 'founder', '--thread', st, '--kind', 'message', '--body', 'Langston, fictional: please check the seal too.')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.c.app_starts_helper(st)
        s = self.c.wait_idle(st, 4)
        m = s['messages'][-1]
        self.assertEqual((m['from'], m['to'], s['state'], s['unread'], s['review']['why']), ('legal', ['founder', 'clo'], 'active', True, 'Fictional: keep an eye on it'))
        call = self.c.calls()[0]
        self.assertTrue(self.hook(call).endswith('--role legal --with clo'))
        self.assertNotIn('needs_decision', self.schema(call)['properties'])

    def test_a_colleague_who_cannot_answer(self):
        self.script({'reply': 'One line.', 'ask_colleague': 'legal', 'question_for_colleague': 'Fictional question?'},
                    'fail', 'fail', {'reply': 'Fictional: I answered without Langston.'})
        tid, _ = self.c.ask('Fictional question for Jordan.', to='clo')
        t = self.c.wait_idle(tid, 2)
        self.assertEqual(t['messages'][-1]['body'], 'Fictional: I answered without Langston.')
        [st] = self.staff()
        self.assertIn('could not answer automatically', st['events'][0]['text'])
        self.assertIn('could not answer just now', self.c.calls()[3]['prompt'])
        self.assertEqual([(x['agent'], x['ok']) for x in self.runs()], [('legal', False), ('clo', True)])

    def test_an_unknown_or_paused_colleague_is_not_asked(self):
        self.script({'reply': 'One line.', 'ask_colleague': 'nobody', 'question_for_colleague': 'Fictional?'},
                    {'reply': 'Fictional: answered alone.'})
        tid, _ = self.c.ask('Fictional question.', to='clo')
        t = self.c.wait_idle(tid, 2)
        self.assertEqual(t['messages'][-1]['body'], 'Fictional: answered alone.')
        self.assertEqual(self.staff(), [])
        self.assertIn('could not be asked', self.c.calls()[1]['prompt'])

    def test_limits_and_switch(self):
        self.c.write('02_Workforce/inbox_responder.json', json.dumps({'enabled': True, 'attempts': 1, 'retry_wait_seconds': 0, 'timeout_seconds': 20,
                                                                      'budget_usd': 1, 'staff_runs_per_day': 1}))
        self.script({'reply': 'Fictional: alone.'})
        tid, _ = self.c.ask('Fictional question.', to='clo')
        self.c.wait_idle(tid, 2)
        self.assertNotIn('ask_colleague', self.schema(self.c.calls()[0])['properties'])
        self.c.write('02_Workforce/inbox_responder.json', json.dumps({'enabled': True, 'attempts': 1, 'retry_wait_seconds': 0, 'timeout_seconds': 20,
                                                                      'budget_usd': 1, 'staff_enabled': False}))
        r = self.c.wf('inbox-post', '--from', 'founder', '--thread', tid, '--kind', 'message', '--body', 'Fictional again.')
        self.c.app_starts_helper(tid)
        self.c.wait_idle(tid, 4)
        self.assertNotIn('ask_colleague', self.schema(self.c.calls()[1])['properties'])
        self.assertEqual(self.c.responder('--route', 'T-0001').returncode, 2)

    def test_a_routed_task(self):
        tid, _ = self.c.ask('Fictional: please sort the certificate wording.', to='clo', no_auto=True)
        r = self.c.wf('task-add', '--title', 'Fictional: certificate wording', '--owner', 'clo', '--source-of', 'cos', '--source', 'Fictional',
                      '--links', f'13_Human_Approval_Centre/Inbox/{tid}.md')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.script({'update': 'x', 'ask_colleague': 'legal', 'question_for_colleague': 'Fictional: anything to avoid?', 'colleague_subject': 'Fictional wording'},
                    {'answer': 'Fictional: avoid the registered symbol.'},
                    {'update': 'Fictional: checked with Langston; ready once Mikylah chooses.', 'reply_to_founder': 'Fictional: Mikylah, one choice left.',
                     'options': ['Change all three', 'Just the two lines'], 'needs_decision': True, 'done': False, 'note_to_colleague': 'Fictional: thanks.'})
        r = self.c.responder('--route', 'T-0001')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [st] = self.staff()
        self.assertEqual((st['origin'], [m['from'] for m in st['messages']]), (['T-0001', tid], ['clo', 'legal', 'clo']))
        t = self.c.thread(tid)
        self.assertEqual((t['messages'][-1]['from'], t['messages'][-1]['kind'], t['state']), ('clo', 'update', 'needs_you'))
        self.assertIn('[Change all three] [Just the two lines]', t['messages'][-1]['body'])
        self.assertEqual(t['events'][-1]['text'], 'Jordan worked on T-0001 and asked Langston in the Staff Inbox.')
        task = json.load(open(os.path.join(self.c.root, '02_Workforce', 'Work', 'tasks.json')))['items'][0]
        self.assertEqual(task['state'], 'todo')
        self.assertIn('routed automatically', task['notes'][-1]['note'])
        self.assertIn(f'13_Human_Approval_Centre/Inbox/{st["id"]}.md', task['links'])
        self.assertEqual([(x['agent'], x['ok']) for x in self.runs()], [('legal', True), ('clo', True)])
        self.assertEqual([x['mode'] for x in json.load(open(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder', 'Runs',
                         [f for f in os.listdir(os.path.join(self.c.root, '02_Workforce', 'Inbox_Responder', 'Runs')) if 'T-0001' in f][0])))['attempts']],
                         ['task', 'consult', 'task_after'])
        # routing refuses the Chief of Staff's own tasks and finished ones
        self.c.wf('task-add', '--title', 'Fictional cos task', '--owner', 'cos', '--source', 'Fictional')
        self.assertEqual(self.c.responder('--route', 'T-0002').returncode, 2)
        self.c.wf('task-update', 'T-0001', '--state', 'done')
        self.assertEqual(self.c.responder('--route', 'T-0001').returncode, 2)

    def test_the_gate_keeps_staff_conversations_to_the_team(self):
        r = self.c.wf('inbox-post', '--from', 'clo', '--box', 'staff', '--to', 'legal', '--subject', 'Fictional', '--body', 'Fictional.')
        st = r.stdout.split(' · ')[0]
        for args, words in ((['--from', 'security', '--thread', st, '--body', 'x'], 'only its members'),
                            (['--from', 'legal', '--thread', st, '--kind', 'approve', '--body', 'x'], 'A Staff Inbox message is one of'),
                            (['--from', 'legal', '--thread', st, '--needs-you', '--body', 'x'], 'never asks the founder to decide'),
                            (['--from', 'clo', '--box', 'staff', '--to', 'house', '--subject', 's', '--body', 'x'], 'no Staff Inbox'),
                            (['--from', 'clo', '--box', 'staff', '--to', 'founder', '--subject', 's', '--body', 'x'], 'which colleague'),
                            (['--from', 'clo', '--box', 'staff', '--to', 'legal', '--body', 'x'], 'needs a subject'),
                            (['--from', 'founder', '--box', 'staff', '--to', 'legal', '--subject', 's', '--body', 'x'], 'between team members')):
            r = self.c.wf('inbox-post', *args)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertIn(words, r.stdout + r.stderr, args)
        tid, _ = self.c.ask('Fictional.', no_auto=True)
        r = self.c.wf('inbox-post', '--from', 'cos', '--thread', tid, '--box', 'staff', '--body', 'x')
        self.assertIn('My Inbox', r.stdout + r.stderr)
        r = self.c.wf('inbox-post', '--from', 'cos', '--thread', tid, '--for-review', 'x', '--body', 'x')
        self.assertIn('For Your Review marks', r.stdout + r.stderr)
        r = self.c.wf('inbox-event', '--thread', st, '--text', 'Fictional event.', '--links', 'TH-0009', 'T-0001')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.c.thread(st)['events'][0]['links'], ['TH-0009', 'T-0001'])
        self.assertNotEqual(self.c.wf('inbox-event', '--thread', st, '--text', 'x', '--links', '../x').returncode, 0)


class GuardFolders(unittest.TestCase):
    """Each member's own folders (Thu Dec 17, 2026): with --role and --with, the check applies the registry's lists."""
    @classmethod
    def setUpClass(cls):
        cls.c = Copy()
        cls.r = cls.c.root
        cls.c.write('12_Ethics_and_Governance/FICTIONAL_TEST_legal_note.md', 'Fictional legal note.')
        cls.c.write('00_Executive/AUTONUITY/FICTIONAL_TEST_exec.md', 'Fictional executive note.')

    @classmethod
    def tearDownClass(cls):
        cls.c.done()

    def g(self, rel, *args):
        r = subprocess.run([PY, '-I', '-B', os.path.join(self.r, '02_Workforce', 'tools', 'inbox_responder_guard.py'), '--root', self.r, *args],
                           input=json.dumps({'tool_name': 'Read', 'tool_input': {'file_path': os.path.join(self.r, rel)}, 'cwd': self.r}),
                           capture_output=True, text=True, timeout=30)
        out = r.stdout.strip()
        return json.loads(out)['hookSpecificOutput']['permissionDecision'] if out else 'ok'

    def test_folders(self):
        legal, both = ('--role', 'legal'), ('--role', 'legal', '--with', 'clo')
        cases = [('ok', '12_Ethics_and_Governance/FICTIONAL_TEST_legal_note.md', legal),
                 ('ok', '00_Executive/AUTONUITY/FICTIONAL_TEST_exec.md', legal),
                 ('deny', '15_Academy_North_Star/Reviews/FICTIONAL_TEST_Reviewer_Invitations.md', legal),
                 ('ok', '15_Academy_North_Star/Pilot/North_Star_Professional_Pilot_Invitation_DRAFT.md', both),
                 ('ok', '12_Ethics_and_Governance/FICTIONAL_TEST_legal_note.md', both),
                 ('deny', '00_Executive/AUTONUITY/FICTIONAL_TEST_exec.md', both),
                 ('ok', '02_Workforce/Inbox_Responder/HQ_file_list_legal_clo.txt', both),
                 ('deny', '02_Workforce/Inbox_Responder/state.json', both),
                 ('ok', '00_Executive/AUTONUITY/FICTIONAL_TEST_exec.md', ('--role', 'cos')),
                 ('deny', '10_IP_Vault/FICTIONAL_TEST_vault_note.md', ('--role', 'cos')),
                 ('deny', '12_Ethics_and_Governance/FICTIONAL_TEST_legal_note.md', ('--role', 'nosuchrole')),
                 ('deny', '12_Ethics_and_Governance/FICTIONAL_TEST_legal_note.md', ('--with', 'clo')),
                 ('ok', '00_Executive/AUTONUITY/FICTIONAL_TEST_exec.md', ())]
        for want, rel, args in cases:
            self.assertEqual(self.g(rel, *args), want if want == 'deny' else 'ok', (rel, args))


if __name__ == '__main__':
    unittest.main(verbosity=1)
