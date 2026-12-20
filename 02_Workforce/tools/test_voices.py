#!/usr/bin/env python3
"""Tests for voices.py and the gate's voices-save (Fri Dec 18, 2026; the founder's master upgrade, section 11). Fictional voice
lists in a temporary HQ only: nothing is spoken.
  /usr/bin/python3 -I -B 02_Workforce/tools/test_voices.py"""
import json, os, shutil, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import voices as V  # noqa: E402
from test_workforce import Base, HQ_WF  # noqa: E402

THIS_MAC = [('Samantha', 'en_US'), ('Karen', 'en_AU'), ('Moira', 'en_IE'), ('Tessa', 'en_ZA'), ('Tara', 'en_IN'), ('Daniel', 'en_GB'),
            ('Rishi', 'en_IN'), ('Aman', 'en_IN'), ('Fred', 'en_US'), ('Eddy (English (US))', 'en_US'), ('Thomas', 'fr_FR')]


class Voices(Base):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, '02_Workforce', 'Voices'))
        shutil.copy(os.path.join(HQ_WF, 'Voices', 'catalog.json'), os.path.join(self.root, '02_Workforce', 'Voices', 'catalog.json'))
        self.cat = V.load(self.root, 'catalog')

    def test_each_member_gets_a_different_voice_of_their_names_kind(self):
        d = V.propose(self.root, THIS_MAC)
        m = d['members']
        given = [x['voice'] for x in m.values() if x['mode'] == 'voice']
        self.assertEqual(len(given), len(set(given)))   # never the same voice twice
        self.assertEqual(len(given), 8)   # Fred, Eddy and the French voice never speak for a member
        fem, mas = set(self.cat['voices']['feminine']), set(self.cat['voices']['masculine'])
        self.assertIn(m['partnerships']['voice'], fem); self.assertIn(m['cfo']['voice'], fem)       # Robyn and Vera
        self.assertNotEqual(m['partnerships']['voice'], m['cfo']['voice'])
        self.assertIn(m['cos']['voice'], mas); self.assertIn(m['cro']['voice'], mas)                # Timothée and Idris
        self.assertNotEqual(m['cos']['voice'], m['cro']['voice'])
        names = {r['id']: r.get('name') for r in self.wf().reg['roles']}
        for rid, x in m.items():
            if x['mode'] == 'voice':
                self.assertIn(names[rid], self.cat['names']['feminine' if x['voice'] in fem else 'masculine'])

    def test_either_kind_of_name_waits_for_the_founder_and_the_rest_are_missing(self):
        m = V.propose(self.root, THIS_MAC)['members']
        for rid in ('rules', 'judge', 'clo'):   # Kendall, Harper, Jordan
            self.assertEqual((m[rid]['mode'], m[rid]['kind']), ('text', 'choose'))
        self.assertEqual(m['house']['mode'], 'text')   # no name yet
        self.assertEqual(m['legal']['why'], 'no masculine voice left on this Mac')

    def test_a_proposal_stays_and_a_new_voice_only_fills_a_gap(self):
        first = V.propose(self.root, THIS_MAC)['members']
        again = V.propose(self.root, [('Ava (Premium)', 'en_US')] + THIS_MAC)['members']
        for rid, x in first.items():
            if x['mode'] == 'voice':
                self.assertEqual(again[rid]['voice'], x['voice'])
        self.assertEqual([rid for rid in again if again[rid]['voice'] == 'Ava'], ['curriculum'])   # Nadia: the next feminine name

    def save(self, members):
        return self.run_cmd('voices-save', '--members-json', json.dumps(members))

    def test_the_founders_save_refuses_a_shared_voice(self):
        code, out = self.save({'partnerships': {'mode': 'voice', 'voice': 'Samantha'}, 'cfo': {'mode': 'voice', 'voice': 'Samantha (Enhanced)'}})
        self.assertNotEqual(code, 0)
        self.assertFalse(os.path.exists(V.path(self.root, 'saved')))
        code, out = self.save({'partnerships': {'mode': 'voice', 'voice': 'Samantha', 'rate': 1.1, 'volume': 0.8},
                               'cfo': {'mode': 'voice', 'voice': 'Karen'}, 'clo': {'mode': 'text'}})
        self.assertEqual(code, 0, out)
        s = V.load(self.root, 'saved')
        self.assertEqual((s['by'], s['via'], s['members']['partnerships']['rate'], s['members']['clo']['voice']), ('founder', 'HQ app', 1.1, None))

    def test_the_founders_save_refuses_a_novelty_voice(self):
        code, out = self.save({'cos': {'mode': 'voice', 'voice': 'Zarvox', 'rate': 1, 'volume': 1}})
        self.assertNotEqual(code, 0)
        self.assertIn('novelty voice', out)

    def test_the_founders_save_refuses_what_it_cannot_read(self):
        for bad in ({'nobody': {'mode': 'text'}}, {'cos': {'mode': 'voice', 'voice': '<script>'}}, {'cos': {'mode': 'voice', 'voice': 'Daniel', 'rate': 3}},
                    {'cos': {'mode': 'loud'}}, {}):
            code, out = self.save(bad)
            self.assertNotEqual(code, 0, bad)
        self.assertFalse(os.path.exists(V.path(self.root, 'saved')))

    def test_the_page_gets_proposals_and_saved_choices_apart(self):
        V.propose(self.root, THIS_MAC)
        self.save({'cos': {'mode': 'voice', 'voice': 'Rishi'}, 'cro': {'mode': 'voice', 'voice': 'Daniel'}})
        v = self.wf().voices_view()
        self.assertEqual((v['proposed']['cos']['voice'], v['saved']['cos']['voice']), ('Daniel', 'Rishi'))
        self.assertIn('names', v['catalog'])


if __name__ == '__main__':
    unittest.main(verbosity=1)
