#!/usr/bin/python3 -I
"""Tests for the follow-through after the founder's Confirm, Not confirm or Change in the HQ app (followthrough.py, Thu Dec 17,
2026). Everything runs in throwaway copies of the HQ with fictional cards, and a stand-in for the claude command that answers
from a script: no Claude run, no plan usage, and the real HQ is never touched. Each press is recorded the way the HQ app
records it (workforce.py decision-record or decide); the app's own part is checked by its self-test.
Run: /usr/bin/python3 -I -B 02_Workforce/tools/test_followthrough.py
"""
import json, os, shutil, subprocess, tempfile, unittest

TOOLS = os.path.dirname(os.path.realpath(__file__))
# The HQ these tests sit in (a review copy keeps its own): only its registry, policy and fonts are read. A scratch build
# folder has none, so it reads them from your HQ.
_HQ_HERE = os.path.dirname(os.path.dirname(TOOLS))
SRC = _HQ_HERE if os.path.isfile(os.path.join(_HQ_HERE, '02_Workforce', 'registry.json')) else os.environ.get('HQ_ROOT', _HQ_HERE)
PY = '/usr/bin/python3'

FAKE = r'''#!/usr/bin/python3 -I
import json, os, sys
root = os.environ.get('AUTONUITY_RESPONDER_ROOT', '')
mp = os.path.join(root, 'FAKE_MODE.json')
mode = json.load(open(mp)) if os.path.exists(mp) else {'mode': 'ok'}
prompt = sys.stdin.read()
with open(os.path.join(root, 'FAKE_CALLS.jsonl'), 'a') as fh:
    fh.write(json.dumps({'argv': sys.argv[1:], 'prompt': prompt}) + '\n')
m = mode.get('mode')
tools = ['Read', 'Bash', 'StructuredOutput'] if m == 'extra_tools' else ['Read', 'StructuredOutput']
print(json.dumps({'type': 'system', 'subtype': 'init', 'tools': tools, 'model': 'fake-model'}))
if m == 'fail_login':
    print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': True, 'result': 'Not logged in · Please run /login'}))
    sys.exit(1)
so = mode.get('answer', {})
print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'total_cost_usd': 0, 'num_turns': 1, 'structured_output': so}))
'''

EMPTY = {'can': True, 'why': '', 'note': '', 'title': '', 'detail': '', 'on_confirm': '', 'replacements': [], 'task_title': '', 'agent_prompt': ''}


class Copy:
    """A throwaway HQ with fictional documents and cards."""
    def __init__(self, enabled=True):
        self.base = tempfile.mkdtemp(prefix='autonuity-followthrough-test-')
        self.root = r = os.path.join(self.base, 'HQ')
        for d in ('02_Workforce/tools', '02_Workforce/Work', '13_Human_Approval_Centre/Inbox', '13_Human_Approval_Centre/Queue',
                  '13_Human_Approval_Centre/Audit', 'Interface', '.claude/agents', '12_Ethics_and_Governance', 'drafts'):
            os.makedirs(os.path.join(r, d), exist_ok=True)
        for f in ('registry.json', 'policy.json'):
            shutil.copy(os.path.join(SRC, '02_Workforce', f), os.path.join(r, '02_Workforce', f))
        for f in ('workforce.py', 'inbox_responder.py', 'inbox_responder_guard.py', 'followthrough.py'):
            shutil.copy(os.path.join(TOOLS, f), os.path.join(r, '02_Workforce', 'tools', f))
        shutil.copytree(os.path.join(TOOLS, 'builders'), os.path.join(r, '02_Workforce', 'tools', 'builders'))
        shutil.copytree(os.path.join(SRC, 'Interface', 'fonts'), os.path.join(r, 'Interface', 'fonts'))
        self.write('02_Workforce/followthrough.json', json.dumps({'enabled': enabled, 'timeout_seconds': 20, 'budget_usd': 1}))
        self.write('.claude/agents/autonuity-legal.md', '---\nname: autonuity-legal\n---\nFictional job card for the legal agent.')
        self.brief = '12_Ethics_and_Governance/Brief.md'
        self.write(self.brief, '# Fictional brief\n\nThe old line.\n\nAnother line.\n')
        self.fake = os.path.join(self.base, 'fake_claude.py')
        with open(self.fake, 'w') as fh:
            fh.write(FAKE)
        os.chmod(self.fake, 0o700)

    def write(self, rel, text):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(text)
        return p

    def read(self, rel):
        with open(os.path.join(self.root, rel), encoding='utf-8') as fh:
            return fh.read()

    def mode(self, **m):
        self.write('FAKE_MODE.json', json.dumps(m))

    def calls(self):
        p = os.path.join(self.root, 'FAKE_CALLS.jsonl')
        return [json.loads(x) for x in open(p)] if os.path.exists(p) else []

    def wf(self, *args):
        return subprocess.run([PY, '-I', '-B', os.path.join(self.root, '02_Workforce', 'tools', 'workforce.py'), '--root', self.root, *args],
                              capture_output=True, text=True, timeout=60)

    def follow(self):
        return subprocess.run([PY, '-I', '-B', os.path.join(self.root, '02_Workforce', 'tools', 'followthrough.py'), '--root', self.root,
                               '--claude', self.fake, '--wait', '5'], capture_output=True, text=True, timeout=180)

    def card(self, *extra, title='Use the fictional revised brief?'):
        res = self.wf('decision-add', '--title', title, '--on-confirm', 'Your fictional brief is replaced.', *extra)
        assert res.returncode == 0, res.stdout + res.stderr
        did, v, _, code = res.stdout.split()[:4]
        return did, code

    def press(self, did, choice, code, v=1, words=None):
        args = ['decision-record', did, '--choice', choice, '--v', str(v), '--code', code]
        if words:
            args += ['--words', words]
        res = self.wf(*args)
        assert res.returncode == 0, res.stdout + res.stderr
        return res

    def d(self, did):
        with open(os.path.join(self.root, '13_Human_Approval_Centre', 'Decisions', did + '.json'), encoding='utf-8') as fh:
            return json.load(fh)

    def threads(self):
        ib = os.path.join(self.root, '13_Human_Approval_Centre', 'Inbox')
        return [json.load(open(os.path.join(ib, f))) for f in sorted(os.listdir(ib)) if f.startswith('TH-') and f.endswith('.json')]

    def tasks(self):
        p = os.path.join(self.root, '02_Workforce', 'Work', 'tasks.json')
        return json.load(open(p))['items'] if os.path.exists(p) else []

    def close(self):
        shutil.rmtree(self.base, ignore_errors=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.c = Copy()

    def tearDown(self):
        self.c.close()

    def install_card(self, text='# Fictional brief\n\nThe new line.\n\nAnother line.\n'):
        src = self.c.write('drafts/new.md', text)
        return self.c.card('--install', f'{self.c.brief}={src}')


class Confirm(Base):
    def test_record_is_marked_done_with_no_note(self):
        did, code = self.c.card()
        self.c.press(did, 'confirm', code)
        out = self.c.follow()
        self.assertEqual(out.returncode, 0, out.stderr)
        d = self.c.d(did)
        self.assertEqual(d['state'], 'done')
        self.assertEqual(d['result']['text'], 'Recorded as your decision.')
        self.assertEqual(self.c.threads(), [])
        self.assertEqual(self.c.calls(), [])   # no Claude run for a record

    def test_task_card_adds_the_task(self):
        did, code = self.c.card('--task-owner', 'legal', '--task-title', 'Fictional task from a Confirm')
        self.c.press(did, 'confirm', code)
        self.c.follow()
        t = self.c.tasks()
        self.assertEqual([(x['owner'], x['title']) for x in t], [('legal', 'Fictional task from a Confirm')])
        self.assertIn(t[0]['id'], self.c.d(did)['result']['text'])

    def test_install_puts_in_the_prepared_copy_and_keeps_the_earlier_one(self):
        did, code = self.install_card()
        self.c.press(did, 'confirm', code)
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'done', d.get('state_why'))
        self.assertIn('The new line.', self.c.read(self.c.brief))
        prev = os.listdir(os.path.join(self.c.root, '12_Ethics_and_Governance', 'Previous'))
        self.assertEqual(len(prev), 1)
        self.assertIn('The old line.', self.c.read('12_Ethics_and_Governance/Previous/' + prev[0]))

    def test_a_document_changed_after_the_confirm_is_not_installed(self):
        did, code = self.install_card()
        self.c.press(did, 'confirm', code)
        self.c.write(self.c.brief, '# Fictional brief\n\nEdited by someone else.\n')
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'failed')
        self.assertIn('Nothing was installed', d['state_why'])
        self.assertIn('Edited by someone else.', self.c.read(self.c.brief))
        self.assertTrue(any(t['owner'] == 'cos' and did in t['title'] for t in self.c.tasks()))
        notes = self.c.threads()
        self.assertEqual(len(notes), 1)
        self.assertIn("couldn't finish", notes[0]['messages'][-1]['body'])

    def test_agent_card_files_the_report_and_a_short_note(self):
        did, code = self.c.card('--agent', 'legal', '--agent-prompt', 'Check the fictional brief.')
        self.c.press(did, 'confirm', code)
        self.c.mode(mode='ok', answer={'summary': 'Fictional summary: two small fixes.', 'report': '# Fictional report\n\nTwo fixes.'})
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'done', d.get('state_why'))
        self.assertTrue(d['result']['doc'].startswith('02_Workforce/Followthrough/Reports/'))
        self.assertIn('Two fixes.', self.c.read(d['result']['doc']))
        th = self.c.threads()
        self.assertEqual(len(th), 1)
        self.assertIn('Fictional summary', th[0]['messages'][-1]['body'])
        call = self.c.calls()[0]['argv']
        self.assertEqual(call[call.index('--tools') + 1], 'Read')
        self.assertIn('--restricted', call)
        self.assertIn('inbox_responder_guard.py', call[call.index('--settings') + 1])

    def test_switched_off_does_nothing(self):
        did, code = self.c.card()
        self.c.press(did, 'confirm', code)
        self.c.write('02_Workforce/followthrough.json', json.dumps({'enabled': False}))
        out = self.c.follow()
        self.assertIn('switched off', out.stdout)
        self.assertEqual(self.c.d(did)['state'], 'confirmed')


class NotConfirm(Base):
    def test_nothing_changes(self):
        did, code = self.install_card()
        self.c.press(did, 'not_confirm', code)
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'done')
        self.assertIn('Nothing was changed', d['result']['text'])
        self.assertIn('The old line.', self.c.read(self.c.brief))
        self.assertFalse(os.path.exists(os.path.join(self.c.root, '12_Ethics_and_Governance', 'Previous')))
        self.assertEqual(self.c.threads(), [])


class Change(Base):
    def revise(self, **kw):
        a = dict(EMPTY)
        a.update(kw)
        self.c.mode(mode='ok', answer=a)

    def test_change_makes_version_two_with_exactly_the_replacements(self):
        did, c1 = self.install_card()
        self.c.press(did, 'change', c1, words='Make the new line say fictional.')
        self.revise(note='The line now says fictional', replacements=[{'file': self.c.brief, 'old': 'The new line.', 'new': 'The new, fictional line.'}])
        out = self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'waiting', (d.get('state_why'), out.stdout, out.stderr))
        v2 = d['versions'][-1]
        self.assertEqual(v2['v'], 2)
        self.assertEqual(v2['asked'], 'Make the new line say fictional.')
        staged = self.c.read(v2['plan']['files'][0]['staged'])
        self.assertEqual(staged, '# Fictional brief\n\nThe new, fictional line.\n\nAnother line.\n')
        self.assertIn('The old line.', self.c.read(self.c.brief))   # nothing installed until the founder confirms v2
        res = self.c.wf('decision-record', did, '--choice', 'confirm', '--v', '1', '--code', c1)
        self.assertEqual(res.returncode, 3)
        th = self.c.threads()
        self.assertIn('Version 2', th[0]['messages'][-1]['body'])
        prompt = self.c.calls()[0]['prompt']
        self.assertIn('Make the new line say fictional.', prompt)
        self.assertIn('The new line.', prompt)
        # then the founder confirms version 2 and it is installed
        self.c.press(did, 'confirm', v2['code'], v=2)
        self.c.follow()
        self.assertIn('The new, fictional line.', self.c.read(self.c.brief))

    def test_a_passage_not_found_once_is_refused(self):
        did, c1 = self.install_card()
        self.c.press(did, 'change', c1, words='Fictional change.')
        self.revise(note='x', replacements=[{'file': self.c.brief, 'old': 'line', 'new': 'LINE'}])
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'failed')
        self.assertEqual(len(d['versions']), 1)
        self.assertTrue(any(t['owner'] == 'cos' and did in t['title'] for t in self.c.tasks()))

    def test_a_replacement_in_another_file_is_refused(self):
        did, c1 = self.install_card()
        self.c.press(did, 'change', c1, words='Fictional change.')
        self.revise(note='x', replacements=[{'file': '02_Workforce/policy.json', 'old': '{', 'new': '['}])
        self.c.follow()
        self.assertEqual(self.c.d(did)['state'], 'failed')
        with open(os.path.join(SRC, '02_Workforce', 'policy.json'), encoding='utf-8') as a, \
                open(os.path.join(self.c.root, '02_Workforce', 'policy.json'), encoding='utf-8') as b:
            self.assertEqual(a.read(), b.read())

    def test_when_it_cannot_be_done_the_card_says_so(self):
        did, c1 = self.c.card()
        self.c.press(did, 'change', c1, words='Also email the fictional firm.')
        self.revise(can=False, why='Emailing the firm is your own step')
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'failed')
        self.assertIn('Emailing the firm is your own step', d['state_why'])
        self.assertIn('Emailing the firm', self.c.threads()[0]['messages'][-1]['body'])

    def test_a_run_offered_more_than_reading_is_not_used(self):
        did, c1 = self.c.card()
        self.c.press(did, 'change', c1, words='Shorter title.')
        self.c.mode(mode='extra_tools', answer=dict(EMPTY, title='Shorter?', note='Shorter title'))
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'failed')
        self.assertEqual(len(d['versions']), 1)

    def test_a_record_card_can_be_retitled(self):
        did, c1 = self.c.card()
        self.c.press(did, 'change', c1, words='Say fictional in the title.')
        self.revise(title='Use the fictional revised brief, fictionally?', note='Title says fictional')
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'waiting')
        self.assertEqual(d['versions'][-1]['title'], 'Use the fictional revised brief, fictionally?')

    def test_the_pdf_is_rebuilt_from_the_revised_text(self):
        md = '**Private.** A fictional HQ header, kept off the page.\n\n---\n\n# Fictional brief\n\nThe new line.\n\nAnother line.\n'
        src_md = self.c.write('drafts/brief.md', md)
        src_pdf = self.c.write('drafts/brief.pdf', '%PDF-1.4 fictional placeholder')
        self.c.write('12_Ethics_and_Governance/Brief.pdf', '%PDF-1.4 fictional old')
        did, c1 = self.c.card('--install', f'{self.c.brief}={src_md}', '--install', f'12_Ethics_and_Governance/Brief.pdf={src_pdf}',
                              '--build', f'brief_pdf:{self.c.brief}:12_Ethics_and_Governance/Brief.pdf')
        self.c.press(did, 'change', c1, words='Say fictional.')
        self.revise(note='Says fictional', replacements=[{'file': self.c.brief, 'old': 'The new line.', 'new': 'The new, fictional line.'}])
        self.c.follow()
        d = self.c.d(did)
        self.assertEqual(d['state'], 'waiting', d.get('state_why'))
        pdf = [f for f in d['versions'][-1]['plan']['files'] if f['target'].endswith('.pdf')][0]
        with open(os.path.join(self.c.root, pdf['staged']), 'rb') as fh:
            self.assertTrue(fh.read(5) == b'%PDF-')
        self.assertNotEqual(pdf['after_sha'], d['versions'][0]['plan']['files'][1]['after_sha'])


class QueueChanges(Base):
    def test_a_change_on_a_queue_item_becomes_one_task_and_one_note(self):
        draft = self.c.write('drafts/aq.md', 'Hello. A fictional pilot proposal.')
        res = self.c.wf('propose', '--by', 'partnerships', '--title', 'Fictional pilot proposal', '--type', 'send_email', '--draft', draft,
                        '--destination', json.dumps({'kind': 'email', 'to': 'principal@school.invalid'}), '--scope', 'One fictional email')
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        aq = res.stdout.split()[1]
        res = self.c.wf('decide', aq, '--edits', '--words', f'Change requested in HQ for {aq}: shorter, please.')
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.c.follow()
        self.c.follow()
        ts = [t for t in self.c.tasks() if aq in t['title']]
        self.assertEqual(len(ts), 1)
        self.assertEqual(len(self.c.threads()), 1)


if __name__ == '__main__':
    unittest.main(verbosity=1)
