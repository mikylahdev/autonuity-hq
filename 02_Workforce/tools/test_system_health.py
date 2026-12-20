#!/usr/bin/env python3
"""Tests for system_health.py (Fri Dec 18, 2026; the founder's master upgrade, section 12). Temporary HQs and a fictional
checkpoint only; the live HQ and its checkpoints are never read or written.
  /usr/bin/python3 -I -B 02_Workforce/tools/test_system_health.py"""
import datetime as dt, hashlib, io, json, os, sqlite3, sys, tarfile, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import system_health as H  # noqa: E402
from test_workforce import Base  # noqa: E402


class SystemHealth(Base):
    def test_fourteen_checks_with_the_warnings_first(self):
        d = H.fictional_page(self.root)
        self.assertEqual(len(d['checks']), 14)
        order = [H.ORDER.index(next(c for c in d['checks'] if c['id'] == w)['status']) for w in d['warnings']]
        self.assertEqual(order, sorted(order))
        by = {c['id']: c for c in d['checks']}
        self.assertEqual(by['backup']['status'], 'at_risk')                # every checkpoint on one Mac
        self.assertIn('1 late', by['tasks']['headline'])
        self.assertEqual(by['recovery']['status'], 'attention')            # no restore drill yet
        self.assertTrue(d['fictional'])

    def checkpoint(self, tamper=False):
        """A fictional checkpoint of this temporary HQ, with its fingerprints, recorded as verified."""
        os.makedirs(os.path.join(self.root, '09_Revenue_and_Sales', 'Income', 'data'))
        sqlite3.connect(os.path.join(self.root, '09_Revenue_and_Sales', 'Income', 'data', 'income.sqlite')).execute('CREATE TABLE t (x)').connection.close()
        with open(os.path.join(self.root, 'HQ_Home.html'), 'w') as fh:
            fh.write('<!doctype html><title>Fictional</title>')
        self.run_cmd('task-add', '--title', 'Fictional task', '--owner', 'cos')
        cp = tempfile.mkdtemp(prefix='hq-fict-checkpoint-')
        self.addCleanup(__import__('shutil').rmtree, cp, True)
        lst = {}
        with tarfile.open(os.path.join(cp, 'HQ.tar.gz'), 'w:gz') as tar:
            for base, dirs, files in os.walk(self.root):
                for f in files:
                    full = os.path.join(base, f)
                    name = 'HQ/' + os.path.relpath(full, self.root)
                    tar.add(full, arcname=name, recursive=False)
                    with open(full, 'rb') as fh:
                        lst[name] = {'sha256': hashlib.sha256(fh.read()).hexdigest()}
        if tamper:
            lst['HQ/HQ_Home.html']['sha256'] = '0' * 64
        with open(os.path.join(cp, 'MANIFEST.json'), 'w') as fh:
            json.dump({'archives': {'HQ': {'list': lst}}}, fh)
        H.save_json(os.path.join(self.root, '02_Workforce', 'System_Health', 'backups.json'), {'checkpoints': [
            {'path': cp, 'made': '2026-12-18T06:00:00-05:00', 'off_device': False, 'verified': {'ok': True, 'verified_at': '2026-12-18T06:01:00-05:00'}}]})
        return lst

    def test_a_restore_drill_proves_the_copy_works(self):
        lst = self.checkpoint()
        r = H.drill(self.root)
        self.assertTrue(r['ok'], r)
        self.assertEqual((r['files_compared'], r['differences']), (len(lst), 0))
        self.assertEqual(r['smoke'], {'audit': 'intact', 'income store': 'ok', 'page': 'present'})

    def test_a_drill_never_reports_success_when_a_file_differs(self):
        self.checkpoint(tamper=True)
        r = H.drill(self.root)
        self.assertFalse(r['ok'])
        self.assertEqual(r['problems'], ['HQ/HQ_Home.html'])
        with open(os.path.join(self.root, '02_Workforce', 'System_Health', 'restore_drills.json')) as fh:
            drills = json.load(fh)['drills']
        self.assertFalse(drills[-1]['ok'])
        c = H.c_recovery(self.root, dt.datetime.now(H.TZ))
        self.assertEqual(c['status'], 'attention')
        self.assertIn('FAILED', ' '.join(c['lines']))

    def test_fix_rebuilds_page_data_behind_its_records_and_checks_again(self):
        os.makedirs(os.path.join(self.root, 'Interface'), exist_ok=True)
        page = os.path.join(self.root, 'Interface', 'hq-workforce.js')
        self.assertEqual(self.run_cmd('render', '--out', page)[0], 0)
        old = time.time() - 3600
        os.utime(page, (old, old))
        self.run_cmd('task-add', '--title', 'Fictional newer task', '--owner', 'cos')
        self.assertEqual([s['page'] for s in H.stale(self.root)], ['Interface/hq-workforce.js'])
        done = H.fix(self.root)
        self.assertEqual(len(done), 1)
        self.assertTrue(done[0]['verified'], done)
        self.assertEqual(H.stale(self.root), [])
        with open(os.path.join(self.root, '02_Workforce', 'System_Health', 'fixes.json')) as fh:
            log = json.load(fh)['fixes']
        self.assertTrue(log[-1]['verified'])

    def test_a_missing_file_is_a_broken_link_and_a_record_id_is_not(self):
        self.run_cmd('task-add', '--title', 'Fictional linked task', '--owner', 'cos', '--links', '02_Workforce/nowhere.md')
        self.run_cmd('task-add', '--title', 'Fictional id link', '--owner', 'cos', '--links', 'T-0001')
        c = H.c_links(self.root)
        self.assertEqual(c['status'], 'attention')
        self.assertIn('02_Workforce/nowhere.md', ' '.join(c['lines']))
        self.assertNotIn(': T-0001', ' '.join(c['lines']))

    def test_status_prints_the_warnings_and_writes_nothing(self):
        import contextlib, unittest.mock
        before = {os.path.join(b, f): os.stat(os.path.join(b, f)).st_mtime_ns for b, _, fs in os.walk(self.root) for f in fs}
        home = tempfile.mkdtemp(prefix='hq-fict-home-')
        self.addCleanup(__import__('shutil').rmtree, home, True)
        out = io.StringIO()
        with unittest.mock.patch.dict(os.environ, {'HOME': home}), contextlib.redirect_stdout(out):
            self.assertEqual(H.main(['--root', self.root, 'status']), 0)
        after = {os.path.join(b, f): os.stat(os.path.join(b, f)).st_mtime_ns for b, _, fs in os.walk(self.root) for f in fs}
        self.assertEqual(before, after)                                     # nothing written, nothing changed
        lines = out.getvalue().splitlines()
        self.assertTrue(lines[0].startswith('system health: '))
        self.assertTrue(any(l.startswith('- ') and 'Backup' in l for l in lines[1:]), lines)   # no checkpoint in a new HQ: a warning

    def test_a_heartbeat_is_only_for_a_known_scheduled_task(self):
        with self.assertRaises(SystemExit):
            H.heartbeat(self.root, 'not-a-task')



class MovedOutLinks(unittest.TestCase):
    """Fri Dec 18, 2026: a link to a file moved to Retired_from_HQ_* beside the HQ is counted apart; a truly missing one still warns."""
    def test_moved_counts_apart_and_missing_still_warns(self):
        with tempfile.TemporaryDirectory() as t:
            root = os.path.join(t, 'HQ'); os.makedirs(os.path.join(root, '02_Workforce', 'Work'))
            os.makedirs(os.path.join(t, 'Retired_from_HQ_2026-12-18', 'Old'))
            open(os.path.join(t, 'Retired_from_HQ_2026-12-18', 'Old', 'kit.md'), 'w').write('fictional')
            open(os.path.join(root, 'HQ_Home.html'), 'w').write('<a href="Old/kit.md">x</a>')
            c = H.c_links(root)
            self.assertEqual(c['status'], 'done'); self.assertIn('moved out of HQ on purpose', ' '.join(c['lines']))
            open(os.path.join(root, 'HQ_Home.html'), 'w').write('<a href="Old/kit.md">x</a><a href="Gone/none.md">y</a>')
            c = H.c_links(root)
            self.assertEqual(c['status'], 'attention'); self.assertIn('Gone/none.md', ' '.join(c['lines']))

if __name__ == '__main__':
    unittest.main(verbosity=1)
