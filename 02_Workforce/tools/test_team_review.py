#!/usr/bin/env python3
"""Tests for team_review.py (Fri Dec 18, 2026; the founder's master upgrade, section 18). A temporary, fictional HQ only.
  /usr/bin/python3 -I -B 02_Workforce/tools/test_team_review.py"""
import argparse, datetime as dt, json, os, shutil, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import team_review as R  # noqa: E402
import system_health as SH  # noqa: E402

WHEN = dt.datetime(2026, 12, 18, 12, 0, tzinfo=R.TZ)


class TeamReview(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='review-test-')
        self.addCleanup(shutil.rmtree, self.root, True)
        os.makedirs(os.path.join(self.root, 'Interface'))
        with open(os.path.join(self.root, 'Interface', 'hq-workforce.js'), 'w') as fh:
            fh.write('window.HQ_WORKFORCE = ' + json.dumps({'roles': [{'id': r, 'name': f'Fictional {r}', 'title': r} for r in ('cro', 'legal', 'rules', 'clo', 'memory')]}) + ';')
        self.tasks([])

    def tasks(self, items):
        SH.save_json(os.path.join(self.root, '02_Workforce', 'Work', 'tasks.json'), {'items': items})

    def member(self, d, rid):
        return next(m for m in d['members'] if m['id'] == rid)

    def test_a_task_handed_to_a_colleague_waits_on_them_not_the_owner(self):
        self.tasks([{'id': 'T-9001', 'title': 'Fictional draft for review', 'owner': 'legal', 'handoff_to': 'rules', 'state': 'waiting', 'due': '2026-12-16',
                     'created': '2026-12-14T09:00:00-05:00'}])
        d = R.compute(self.root, WHEN)
        self.assertEqual(self.member(d, 'legal')['status'], 'scheduled')
        self.assertEqual(self.member(d, 'rules')['status'], 'attention')
        self.assertIn('waits for their review', self.member(d, 'rules')['watch'][0])
        self.assertEqual(d['team']['unresolved'], ['T-9001 · waits for Fictional rules · due 2026-12-16'])

    def test_a_quality_note_needs_evidence_and_shows_its_cause(self):
        args = argparse.Namespace(member='clo', criterion='accuracy', what='Fictional: named a card that did not exist', evidence=None,
                                  cause='Fictional cause', fix='Fictional fix', at='2026-12-17T15:00:00-05:00')
        with self.assertRaises(SystemExit):
            R.note_add(self.root, args)
        args.evidence = 'TH-9001'
        R.note_add(self.root, args)
        c = self.member(R.compute(self.root, WHEN), 'clo')
        self.assertEqual(c['criteria']['accuracy']['rating'], 'concern')
        self.assertIn('cause: Fictional cause', c['criteria']['accuracy']['evidence'][0])
        self.assertEqual(R.compute(self.root, WHEN)['team']['improvements'], ['Fictional fix'])

    def test_only_reads_outside_access_count_as_refusals(self):
        SH.save_json(os.path.join(self.root, '02_Workforce', 'Boardroom', 'Runs', '20261217_100000_MT-9001_cro_answer.json'),
                     {'started': '2026-12-17T10:00:00-05:00', 'by': 'cro', 'ok': True, 'cost_usd': 0.2,
                      'refused': [{'tool': 'StructuredOutput', 'refused': 'too long'}, {'tool': 'Read', 'refused': 'outside access'}]})
        c = self.member(R.compute(self.root, WHEN), 'cro')
        self.assertEqual(c['criteria']['compliance']['rating'], 'some')
        self.assertIn('refused 1 read', c['criteria']['compliance']['evidence'][0])
        self.assertEqual(c['watch'], [])

    def test_no_work_this_week_is_not_underperformance(self):
        d = R.compute(self.root, WHEN)
        m = self.member(d, 'memory')
        self.assertEqual(m['status'], 'scheduled')
        self.assertEqual(m['watch'], [])
        self.assertEqual(m['criteria']['impact']['rating'], 'none')

    def test_similar_open_tasks_with_two_owners_are_flagged(self):
        self.tasks([{'id': 'T-9001', 'title': 'Fictional: compare sponsor funding routes', 'owner': 'cro', 'state': 'todo'},
                    {'id': 'T-9002', 'title': 'Fictional: compare sponsor funding route', 'owner': 'legal', 'state': 'todo'}])
        self.assertEqual(len(R.compute(self.root, WHEN)['team']['duplicates']), 1)

    def test_the_staff_inbox_counts_as_collaboration_for_both(self):
        SH.save_json(os.path.join(self.root, '13_Human_Approval_Centre', 'Inbox', 'TH-9001.json'),
                     {'id': 'TH-9001', 'box': 'staff', 'with': 'clo', 'messages': [{'from': 'clo', 'at': '2026-12-17T15:31:00-05:00'},
                                                                                  {'from': 'legal', 'at': '2026-12-17T15:32:00-05:00'}]})
        d = R.compute(self.root, WHEN)
        for rid in ('clo', 'legal'):
            self.assertEqual(self.member(d, rid)['criteria']['collaboration']['rating'], 'some')


if __name__ == '__main__':
    unittest.main(verbosity=1)
