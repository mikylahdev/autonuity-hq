#!/usr/bin/env python3
"""Tests for actions.py (Fri Dec 18, 2026; the founder's master upgrade, section 11): every decision the founder approves gets
one action, with an owner, a deadline, a measurable outcome, a progress indicator and a follow-up date, and open actions come
back to the next Boardroom meeting. Fictional cards in a temporary HQ only.
  /usr/bin/python3 -I -B 02_Workforce/tools/test_actions.py"""
import datetime as dt, os, shutil, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import actions as A  # noqa: E402
import boardroom_deck  # noqa: E402
from test_workforce import Base, HQ_WF  # noqa: E402


class Actions(Base):
    def card(self, *extra, choice='confirm'):
        code, out = self.run_cmd('decision-add', '--title', 'Fictional: book the second residence?', '--detail', 'Fictional test card.',
                                 '--on-confirm', 'Idris books it.', '--due', '2026-12-30', *extra)
        self.assertEqual(code, 0, out)
        did, c = out.split()[0], out.split()[3]
        if choice:
            code, out = self.run_cmd('decision-record', did, '--choice', choice, '--v', '1', '--code', c)
            self.assertEqual(code, 0, out)
        return did

    def test_an_approved_card_gets_one_action(self):
        did = self.card('--action-owner', 'cro', '--action-due', '2027-01-08', '--action-outcome', 'A signed booking for Jan 21')
        made = A.sweep(self.root)
        self.assertEqual(len(made), 1)
        a = made[0]
        self.assertEqual((a['decision'], a['owner'], a['due'], a['outcome']), (did, 'cro', '2027-01-08', 'A signed booking for Jan 21'))
        self.assertEqual(a['follow_up'], '2027-01-06')   # two business days before the deadline
        t = next(x for x in self.wf().tasks()['items'] if x['id'] == a['task'])
        self.assertEqual((t['owner'], t['due'], t['from']), ('cro', '2027-01-08', 'founder'))
        self.assertIn(A.card_link(did), t['links'])
        self.assertEqual(A.sweep(self.root), [])   # never twice
        self.assertEqual(len(self.wf().tasks()['items']), 1)

    def test_without_the_fields_it_still_has_all_five(self):
        did = self.card()
        a = A.sweep(self.root)[0]
        self.assertEqual(a['owner'], 'cos')   # the card's author when no owner was named
        self.assertEqual((a['outcome'], a['outcome_missing'], a['due_default']), (None, True, True))   # missing is shown, never invented
        self.assertEqual(a['as_approved'], 'Idris books it.')
        self.assertIn('not set yet', A.line(A.status(self.root)[0]))
        self.assertGreater(a['due'], a['approved'][:10])
        self.assertLessEqual(a['follow_up'], a['due'])
        self.assertGreater(a['follow_up'], a['approved'][:10])

    def test_no_deadline_falls_on_a_holiday(self):
        self.assertEqual(A.bdays(dt.date(2026, 12, 18), 5), dt.date(2026, 12, 28))   # skips the weekends and Christmas Day (Fri)
        self.assertEqual(A.bdays(dt.date(2027, 1, 8), -2), dt.date(2027, 1, 6))

    def test_declined_and_waiting_cards_get_none(self):
        self.card(choice='not_confirm')
        self.card(choice=None)
        self.assertEqual(A.sweep(self.root), [])
        self.assertEqual(self.wf().tasks()['items'], [])

    def test_a_card_that_made_its_task_keeps_it(self):
        did = self.card()
        code, out = self.run_cmd('task-add', '--title', 'Fictional: book it', '--owner', 'cro', '--source-of', 'founder',
                                 '--source', f'{did} v1 · your Confirm in HQ', '--links', A.card_link(did))
        self.assertEqual(code, 0, out)
        a = A.sweep(self.root)[0]
        self.assertEqual((a['task'], a['owner']), (out.split()[0], 'cro'))
        self.assertEqual(len(self.wf().tasks()['items']), 1)

    def test_progress_and_lateness_follow_the_task(self):
        self.card('--action-due', '2027-01-08')
        a = A.sweep(self.root)[0]
        late = dt.datetime(2027, 1, 11, 9, 0, tzinfo=A.W.TZ)
        s = A.status(self.root, when=late)[0]
        self.assertEqual((s['progress'], s['percent'], s['late'], s['status'], s['follow_up_due']), ('Not started', 0, True, 'critical', True))
        code, out = self.run_cmd('task-update', a['task'], '--state', 'done', '--outcome', 'Fictional: booked.')
        self.assertEqual(code, 0, out)
        s = A.status(self.root, when=late)[0]
        self.assertEqual((s['progress'], s['percent'], s['late'], s['result']), ('Done', 100, False, 'Fictional: booked.'))
        self.assertEqual(A.open_commitments(self.root, when=late), [])

    def test_open_commitments_come_back_to_the_next_meeting(self):
        did = self.card('--action-owner', 'cro')
        A.sweep(self.root)
        shutil.copy(os.path.join(HQ_WF, 'boardroom.json'), os.path.join(self.root, '02_Workforce', 'boardroom.json'))
        code, out = self.run_cmd('meeting-call', '--by', 'cos', '--kind', 'internal', '--subject', 'Fictional weekly review',
                                 '--with', 'cro', '--propose')
        self.assertEqual(code, 0, out)
        wf = self.wf()
        m = wf.meetings()[-1]
        self.assertTrue(any(i.startswith('Open commitments from your approved decisions: 1 open') for i in m['agenda_items']))
        ctx = wf.br_deck_ctx()
        self.assertEqual([x['decision'] for x in ctx['actions']], [did])
        deck = boardroom_deck.build(m, ctx)
        s = next(x for x in deck['slides'] if x['title'] == 'Commitments still open')
        self.assertEqual((s['section'], s.get('by')), ('next', None))
        self.assertIn(did, s['points'][0]['text'])


if __name__ == '__main__':
    unittest.main(verbosity=1)
