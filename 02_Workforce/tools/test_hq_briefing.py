#!/usr/bin/python3 -I
"""Tests for hq_briefing.py on a temporary, fictional HQ (the real HQ is never read or written).
Run: /usr/bin/python3 -I -B 02_Workforce/tools/test_hq_briefing.py"""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hq_briefing as B  # noqa: E402

TZ = B.TZ


def at(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=TZ)


class Briefing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hq = os.path.join(self.tmp.name, 'HQ')
        for d in ('02_Workforce/Work', '02_Workforce/Inbox_Responder/Runs', '09_Revenue_and_Sales/Drafts', 'Interface'):
            os.makedirs(os.path.join(self.hq, d))
        self.write('09_Revenue_and_Sales/Drafts/fictional_sponsor_brief.md', '# Fictional Sponsor Co. (test)\n')
        self.write('02_Workforce/Inbox_Responder/Runs/2026-12-17_101500_TH-0099.json', '{}')
        outside = os.path.join(self.tmp.name, 'outside.md')
        with open(outside, 'w') as fh:
            fh.write('x')
        self.runs([
            dict(agent='partnerships', kind='real', ok=True, summary='Fictional sponsor brief (test)', output='09_Revenue_and_Sales/Drafts/fictional_sponsor_brief.md', at='2026-12-17T10:00:00-05:00'),
            dict(agent='cro', kind='real', ok=True, summary='A file that was never written', output='09_Revenue_and_Sales/Drafts/missing.md', at='2026-12-17T10:05:00-05:00'),
            dict(agent='cro', kind='real', ok=True, summary='A file outside the HQ', output=outside, at='2026-12-17T10:06:00-05:00'),
            dict(agent='cro', kind='real', ok=True, summary='No file at all', output=None, at='2026-12-17T10:07:00-05:00'),
            dict(agent='cro', kind='test', ok=True, summary='A test run', output='09_Revenue_and_Sales/Drafts/fictional_sponsor_brief.md', at='2026-12-17T10:08:00-05:00'),
            dict(agent='cro', kind='real', ok=False, summary='A failed run', output='09_Revenue_and_Sales/Drafts/fictional_sponsor_brief.md', at='2026-12-17T10:09:00-05:00'),
            dict(agent='cos', kind='real', ok=True, summary='Answered automatically', output='02_Workforce/Inbox_Responder/Runs/2026-12-17_101500_TH-0099.json', at='2026-12-17T10:15:00-05:00'),
        ])
        self.sched([dict(id='team-work-session', title='Team work session', task_id='x', cron='30 10,15 * * 1-5', enabled=True),
                    dict(id='inbox-check', title='Inbox check', cron='0 8 * * 1-5', enabled=False),
                    dict(id='weekly', title='Weekly', task_id='y', cron='10 17 * * 0', enabled=True)])

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        p = os.path.join(self.hq, rel)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(text)

    def runs(self, items):
        self.write('02_Workforce/Work/runs.json', json.dumps({'items': [dict(verified_by='Chief of Staff', test=False, **i) for i in items]}))

    def sched(self, items):
        self.write('02_Workforce/schedules.json', json.dumps({'items': items}))

    def test_only_real_files_inside_the_hq_are_listed(self):
        d = B.build(self.hq, at('2026-12-17T12:00:00'))
        self.assertEqual([x['title'] for x in d['deliverables']], ['Fictional sponsor brief (test)'])
        self.assertEqual(d['deliverables'][0]['path'], '09_Revenue_and_Sales/Drafts/fictional_sponsor_brief.md')
        self.assertEqual(d['left_out'], {'no_file': 1, 'missing_file': 1, 'outside_hq': 1, 'failed_or_test': 2})

    def test_automatic_replies_are_counted_not_listed(self):
        d = B.build(self.hq, at('2026-12-17T12:00:00'))
        self.assertEqual(len(d['replies']), 1)
        self.assertEqual(d['replies'][0]['thread'], 'TH-0099')
        self.assertNotIn('Answered automatically', [x['title'] for x in d['deliverables']])

    def test_future_runs_are_ignored(self):
        d = B.build(self.hq, at('2026-12-17T09:00:00'))
        self.assertEqual(d['deliverables'], [])

    def test_next_session_weekday_and_weekend(self):
        d = B.build(self.hq, at('2026-12-17T09:00:00'))      # Thursday morning
        self.assertEqual(d['upcoming'][0]['id'], 'team-work-session')
        self.assertEqual(d['upcoming'][0]['at'], '2026-12-17T10:30:00-05:00')
        self.assertNotIn('inbox-check', [u['id'] for u in d['upcoming']])   # switched off or never created
        t = B.next_fire('30 10,15 * * 1-5', at('2026-12-18T16:00:00'))      # Friday after the last session
        self.assertEqual(t.isoformat(), '2026-12-21T10:30:00-05:00')         # Monday
        self.assertEqual(B.next_fire('10 17 * * 0', at('2026-12-17T09:00:00')).isoformat(), '2026-12-20T17:10:00-05:00')

    def test_opportunities_come_only_from_the_client_pipeline(self):
        d = B.build(self.hq, at('2026-12-17T12:00:00'))
        self.assertEqual(d['opportunities'], [])
        os.makedirs(os.path.join(self.hq, '09_Revenue_and_Sales/Client_Pipeline'))
        self.write('09_Revenue_and_Sales/Client_Pipeline/prospects.json', json.dumps({'items': [
            dict(id='P-0001', org='Fictional Residence (test)', stage='qualified', created='2026-12-17T11:00:00-05:00', qualified_at='2026-12-17T11:30:00-05:00'),
            dict(id='P-0002', org='Fictional Library (test)', stage='researched', created='2026-12-17T11:10:00-05:00')]}))
        d = B.build(self.hq, at('2026-12-17T12:00:00'))
        self.assertEqual([o['id'] for o in d['opportunities']], ['P-0001'])
        self.assertEqual(d['pipeline_open'], 1)                              # qualified and later stages only

    def test_written_file_is_the_page_global(self):
        out = os.path.join(self.hq, 'Interface', 'hq-briefing-data.js')
        B.write_js(B.build(self.hq, at('2026-12-17T12:00:00')), out)
        text = open(out, encoding='utf-8').read()
        self.assertTrue(text.split('\n', 1)[1].startswith('window.HQ_BRIEFING = {'))
        data = json.loads(text[text.index('{'):text.rindex('}') + 1])
        self.assertEqual(data['format'], 'autonuity.briefing.v1')
        self.assertNotIn(self.tmp.name, json.dumps(data['deliverables']))   # paths stay relative to the HQ


if __name__ == '__main__':
    unittest.main(verbosity=1)
