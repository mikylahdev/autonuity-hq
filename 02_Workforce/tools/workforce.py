#!/usr/bin/python3 -I
"""AUTONUITY workforce: approval gate, pipeline, tasks, results, team Inbox, runs and the HQ feed.

Used by the Chief of Staff. Agents have no shell, so they cannot run this.
Every write is atomic, mode 600, under a lock. Gate events go to a hash-chained audit file.
External actions are never executed here: there is no executor. Approved items are sent by the founder by hand.
Since Mon Dec 14, 2026 (first-use checks F2 and F5): the stored proposal is re-checked against the reviewed version every
time; a decision counts only if the gate recorded it in the audit (and the audit chain holds); words that say no, not or
not yet are never recorded as an approval.
Since Thu Dec 17, 2026 (the founder: "for the approvals i simply want to be able to press a button confirm or not confirm
or change within HQ"): decision cards (D-0001 and on). Only the HQ app's buttons record the founder's Confirm, Not confirm
or Change (decision-record), bound to the card's exact version. A Confirm installs only the documents the card prepared,
only if nothing changed since, keeping the earlier copies. This tool still starts no programs: the HQ app starts the
follow-through helper (followthrough.py) after a press.
"""
import argparse, datetime, difflib, fcntl, hashlib, json, os, re, shutil, stat, sys, zoneinfo

TZ = zoneinfo.ZoneInfo('America/Toronto')
# The real HQ (public copy): HQ_ROOT if set, otherwise autonuity-hq in the home folder. Any other root is a test copy.
HQ = os.environ.get('HQ_ROOT') or os.path.join(os.path.expanduser('~'), 'autonuity-hq')
WEB_DIR = os.environ.get('HQ_WEBSITE_DIR') or os.path.join(os.path.expanduser('~'), 'Desktop', 'Autonuity Website')
# The Claude folder where HQ sessions run (HQ_CLAUDE_DIR if set).
# Its .claude/agents is a copy of the HQ's own .claude/agents, kept identical, so a name change updates both.
CLAUDE_HQ = os.environ.get('HQ_CLAUDE_DIR') or os.path.join(os.path.expanduser('~'), 'Desktop', 'Autonuity HQ')


def now():
    return datetime.datetime.now(TZ).isoformat(timespec='seconds')


def local_day(iso):
    try:
        return datetime.datetime.fromisoformat(iso).astimezone(TZ).strftime('%a %b %-d, %Y, %H:%M')
    except (TypeError, ValueError):
        return str(iso)


# Fri Dec 18, 2026 (the founder's Prompt 02; workforce rules 23 and 24): no task or card may propose, book or deliver
# a workshop or other live teaching. Text that only retires, archives or records one as history is allowed.
RETIRED_SERVICE = re.compile(r'workshop|facilitat|seminar|class(?:room)? visit|in[- ]person (?:session|class|training)|'
                             r'instructor[- ]led|live (?:session|class|training|teaching)|rehears', re.I)
RETIRED_OK = re.compile(r'retir|archiv|supersed|histor|withdr|cancel|no longer|stop', re.I)


def retired_service_check(*texts):
    text = ' '.join(t for t in texts if t)
    if RETIRED_SERVICE.search(text) and not RETIRED_OK.search(text):
        raise Gate('Workshops and live teaching are retired (workforce rules 23 and 24). A task or card may only retire, '
                   'archive or record them as history; anything else needs the founder\'s own words on a new directive.')


class Gate(Exception):
    """A refusal by the rules. Printed, audited where relevant, exit code 3."""


class WF:
    def __init__(self, root):
        self.root = os.path.realpath(root)
        self.test = self.root != os.path.realpath(HQ)
        self.p = lambda *a: os.path.join(self.root, *a)
        self.reg_path = self.p('02_Workforce', 'registry.json')
        self.pol_path = self.p('02_Workforce', 'policy.json')
        self.queue = self.p('13_Human_Approval_Centre', 'Queue')
        self.audit_path = self.p('13_Human_Approval_Centre', 'Audit', 'audit.jsonl')
        self.inbox = self.p('13_Human_Approval_Centre', 'Inbox')
        self.pipe_path = self.p('09_Revenue_and_Sales', 'Pipeline', 'pipeline.json')
        self.work = self.p('02_Workforce', 'Work')
        self.decisions = self.p('13_Human_Approval_Centre', 'Decisions')
        self.attachments = os.path.join(self.inbox, 'Attachments')
        self.drafts_dir = self.p('13_Human_Approval_Centre', 'Drafts')   # the Drafts register and its versions (Thu Dec 17, 2026)
        self.boardroom = self.p('13_Human_Approval_Centre', 'Boardroom')   # meetings and the founder's availability (Thu Dec 17, 2026)
        self.br_runs = self.p('02_Workforce', 'Boardroom', 'Runs')   # one record per meeting run, written by boardroom.py
        # Agent definitions introduce each agent by name: the HQ's own copy and the Claude folder's copy (a sandbox has only its own).
        self.agent_dirs = [self.p('.claude', 'agents')] + ([] if self.test else [os.path.join(CLAUDE_HQ, '.claude', 'agents')])
        for d in (self.queue, os.path.dirname(self.audit_path), self.inbox, os.path.dirname(self.pipe_path), self.work, self.decisions):
            if not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
                os.chmod(d, 0o700)
        self.lockf = open(self.p('02_Workforce', '.workforce.lock'), 'a')
        fcntl.flock(self.lockf, fcntl.LOCK_EX)
        self.reg = self.load(self.reg_path)
        self.pol = self.load(self.pol_path)

    def close(self):
        """Release the lock. Reading files afterwards is fine; writes need a new WF."""
        if self.lockf and not self.lockf.closed:
            fcntl.flock(self.lockf, fcntl.LOCK_UN)
            self.lockf.close()

    # ---------- files ----------
    @staticmethod
    def load(path, default=None):
        if not os.path.exists(path):
            if default is not None:
                return default
            raise SystemExit(f'missing: {path}')
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)

    @staticmethod
    def save(path, obj):
        tmp = path + '.tmp~'
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)

    @staticmethod
    def write_text(path, text):
        tmp = path + '.tmp~'
        with open(tmp, 'w', encoding='utf-8') as fh:
            fh.write(text)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)

    def rel(self, path):
        return os.path.relpath(path, self.root)

    def role(self, rid):
        for r in self.reg['roles']:
            if r['id'] == rid or r.get('agent') == rid or (r.get('name') or '').lower() == str(rid).lower():
                return r
        if rid == 'founder':
            return {'id': 'founder', 'name': 'Mikylah', 'title': 'Founder & CEO', 'dept': '00'}
        raise Gate(f'unknown agent or role: {rid}')

    def who(self, rid):
        r = self.role(rid)
        return f"{r['name']} · {r['title']}" if r.get('name') else r['title']

    # ---------- audit ----------
    def audit(self, actor, event, ref, detail=None):
        prev = 'genesis'
        seq = 0
        if os.path.exists(self.audit_path):
            with open(self.audit_path, encoding='utf-8') as fh:
                lines = [l for l in fh.read().splitlines() if l.strip()]
            if lines:
                last = json.loads(lines[-1])
                prev, seq = last['hash'], last['seq']
        entry = {'seq': seq + 1, 'at': now(), 'actor': actor, 'event': event, 'ref': ref, 'detail': detail or {}, 'prev': prev}
        entry['hash'] = hashlib.sha256((prev + json.dumps({k: v for k, v in entry.items() if k != 'hash'}, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()
        with open(self.audit_path, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + '\n')
        os.chmod(self.audit_path, 0o600)

    def verify_audit(self):
        if not os.path.exists(self.audit_path):
            return True, 0, 'no entries yet'
        prev = 'genesis'
        n = 0
        with open(self.audit_path, encoding='utf-8') as fh:
            for i, line in enumerate(l for l in fh.read().splitlines() if l.strip()):
                e = json.loads(line)
                h = hashlib.sha256((prev + json.dumps({k: v for k, v in e.items() if k != 'hash'}, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()
                if e.get('prev') != prev or e.get('hash') != h or e.get('seq') != i + 1:
                    return False, i + 1, f'chain broken at entry {i + 1}'
                prev = e['hash']
                n += 1
        return True, n, 'chain intact'

    # ---------- approval gate ----------
    def next_id(self, prefix, folder, ext=''):
        nums = [int(m.group(1)) for f in os.listdir(folder) for m in [re.match(prefix + r'-(\d{4})' + re.escape(ext) + '$', f)] if m]
        return f'{prefix}-{(max(nums) + 1 if nums else 1):04d}'

    def item_dir(self, aq):
        d = os.path.join(self.queue, aq)
        if not re.match(r'^AQ-\d{4}$', aq) or not os.path.isdir(d):
            raise Gate(f'no such approval item: {aq}')
        return d

    def load_item(self, aq):
        return self.load(os.path.join(self.item_dir(aq), 'action.json'))

    def save_item(self, item):
        self.save(os.path.join(self.queue, item['id'], 'action.json'), item)

    @staticmethod
    def sha_text(text):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()

    @staticmethod
    def fingerprint(item, draft_sha):
        core = {'type': item['type'], 'destination': item['destination'], 'cost': item['cost'], 'scope': item['scope'],
                'evidence': sorted(item.get('evidence', [])), 'draft': draft_sha}
        return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    @staticmethod
    def code(fp):
        alphabet = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
        n = int(fp[:16], 16)
        out = ''
        for _ in range(6):
            n, r = divmod(n, len(alphabet))
            out += alphabet[r]
        return out[:3] + '-' + out[3:]

    def current(self, item):
        return item['versions'][-1]

    def draft_text(self, item, v=None):
        v = v or self.current(item)
        with open(os.path.join(self.queue, item['id'], v['draft']), encoding='utf-8') as fh:
            return fh.read()

    def drift(self, item):
        return bool(self.drift_why(item))

    def drift_why(self, item):
        """What no longer matches the version that was reviewed: the draft file, or the recipient, cost, scope, type or
        evidence in the stored record. Checked every time, so a change made outside the approval process (straight into
        action.json) voids the reviews and any approval (since Mon Dec 14, 2026, after first-use check F2)."""
        v = self.current(item)
        try:
            sha = self.sha_text(self.draft_text(item, v))
        except OSError:
            return ['the draft file']
        why = ['the draft text'] if sha != v.get('draft_sha') else []
        why += [{'destination': 'the recipient', 'cost': 'the cost', 'scope': 'the scope'}[k]
                for k in ('destination', 'cost', 'scope') if item.get(k) != v.get(k)]
        if not why and (self.fingerprint(item, sha) != v.get('fingerprint') or v.get('code') != self.code(v.get('fingerprint') or '0')):
            why.append('the stored record')
        return why

    def valid_reviews(self, item):
        fp = self.current(item)['fingerprint']
        out = {}
        for r in item['reviews']:
            if r['fingerprint'] == fp:
                out[r['by']] = r
        return out

    def valid_decision(self, item):
        """Your decision counts only for the exact version it names, while nothing has drifted, and only if the gate recorded
        it in the hash-chained audit when you made it (since Mon Dec 14, 2026: a decision written straight into action.json
        does not count, and none counts while the audit chain is broken)."""
        d = item.get('decision')
        v = self.current(item)
        if d and d.get('fingerprint') == v['fingerprint'] and d.get('code') == v['code'] and d.get('v') == v['v'] \
                and not self.drift(item) and self.decision_audited(item['id'], d):
            return d
        return None

    def audit_ok(self):
        try:
            st = os.stat(self.audit_path)
        except OSError:
            return False
        key = (st.st_size, st.st_mtime_ns)
        if getattr(self, '_audit_seen', (None, False))[0] != key:
            try:
                ok = self.verify_audit()[0]
            except (ValueError, KeyError, TypeError):
                ok = False
            self._audit_seen = (key, ok)
        return self._audit_seen[1]

    def decision_audited(self, aq, d):
        if not self.audit_ok():
            return False
        want = 'decide_' + str(d.get('outcome'))
        with open(self.audit_path, encoding='utf-8') as fh:
            for line in fh:
                if not line.strip():
                    continue
                e = json.loads(line)
                x = e.get('detail') or {}
                if e.get('event') == want and e.get('ref') == aq and x.get('v') == d.get('v') and x.get('code') == d.get('code') \
                        and x.get('words', d.get('words')) == d.get('words'):
                    return True
        return False

    def auto_checks(self, item, text):
        pol = self.pol
        checks = []
        blob = '\n'.join([item.get('title', ''), item.get('scope', ''), text])

        def add(cid, result, why):
            checks.append({'id': cid, 'result': result, 'why': why})
        for b in pol['blocks']:
            if re.search(b['pattern'], blob):
                add(b['id'], 'block', b['why'])
        for f in pol['flags']:
            if re.search(f['pattern'], blob):
                add(f['id'], 'flag', f['why'])
        t = item['type']
        if t not in pol['consequential_types'] and t not in pol.get('internal_types', []):
            add('unknown-type', 'block', f'“{t}” is not a known action type.')
        cost = item.get('cost') or {}
        amt = float(cost.get('amount') or 0)
        if amt > 0:
            cur = (cost.get('currency') or '').upper()
            if cur != 'CAD':
                add('cost-currency', 'flag', f'Cost in {cur or "no currency"}: Vera must convert it to Canadian dollars to check the cap.')
            if cur == 'CAD' and amt > pol['spend_cap_cad_month']:
                add('cost-over-cap', 'block', f"C${amt:g} is over your C${pol['spend_cap_cad_month']} monthly cap ({pol['spend_cap_source']}).")
            else:
                add('cost', 'flag', f'This spends money ({cur} {amt:g}). Only you can approve spending.')
        if t in pol['marketing_types']:
            for ev in item.get('evidence', []):
                if any(ev.startswith(p) for p in pol['learner_family_paths']):
                    add('learner-data-marketing', 'block', f'Uses learner or family information ({ev}) in marketing or outreach. Never allowed.')
        dest = json.dumps(item.get('destination', {}), ensure_ascii=False)
        is_test_dest = any(re.search(p, v) for p in pol['test_destinations'] for v in self._dest_values(item))
        if not self.test and is_test_dest:
            add('test-address-in-real-queue', 'block', 'A fictional test address is in the real queue.')
        if self.test and item['type'] in pol['consequential_types'] and not is_test_dest and self._dest_values(item):
            add('real-address-in-test', 'block', f'A test may only use fictional addresses (.invalid or example.org): {dest}')
        if not pol.get('external_actions_enabled'):
            add('external-actions-off', 'note', 'External actions are switched off. If you approve, you send it yourself, by hand.')
        for ev in item.get('evidence', []):
            path = ev if os.path.isabs(ev) else os.path.join(self.root, ev)
            real = os.path.realpath(path)
            if os.path.isfile(real) and real.startswith(self.root + os.sep) and os.path.getsize(real) < 400000:
                try:
                    with open(real, encoding='utf-8', errors='replace') as fh:
                        etext = fh.read()
                except OSError:
                    continue
                for f in pol['flags']:
                    if f['id'] == 'untrusted-instructions' and re.search(f['pattern'], etext):
                        add('untrusted-in-evidence', 'flag', f'{ev} contains instructions from outside. They were treated as content and not followed.')
        return checks

    @staticmethod
    def _dest_values(item):
        d = item.get('destination') or {}
        return [str(v) for k, v in d.items() if k in ('to', 'address', 'url', 'handle') and v]

    @staticmethod
    def worst(results):
        # 'concerns' counts as a flag for either reviewer; anything unknown blocks (fixed Dec 13 by 18:15, after Daniel's review).
        order = {'note': 0, 'pass': 0, 'flag': 1, 'concerns': 1, 'block': 2}
        w = 0
        for r in results:
            w = max(w, order.get(r, 2))
        return {0: 'pass', 1: 'flag', 2: 'block'}[w]

    def refresh_state(self, item):
        if item['state'] in ('done', 'withdrawn', 'rejected'):
            return item
        rv = self.valid_reviews(item)
        dec = self.valid_decision(item)
        why = self.drift_why(item)
        if why:
            item['state'] = 'blocked'
            item['state_why'] = ('The draft file changed after it was reviewed. It needs a new version and new reviews.' if why == ['the draft text']
                                 else f"Changed outside the approval process ({', '.join(why)}). Earlier reviews and any approval no longer "
                                      'count: it needs a new version and new reviews.')
        elif any(r['verdict'] == 'block' for r in rv.values()):
            item['state'] = 'blocked'
            item['state_why'] = 'A reviewer blocked this version.'
        elif dec and dec['outcome'] == 'approved':
            item['state'] = 'approved'
            item['state_why'] = 'Approved by you. External actions are off: you send it yourself.'
        elif dec and dec['outcome'] == 'edits':
            item['state'] = 'changes_requested'
            item['state_why'] = 'You asked for edits.'
        elif 'rules' in rv and 'judge' in rv:
            item['state'] = 'awaiting_founder'
            item['state_why'] = 'Both reviews done on this exact version. Waiting for you.'
        elif 'rules' in rv:
            item['state'] = 'awaiting_judge'
            item['state_why'] = 'Rules review done. Waiting for the Independent Judge.'
        else:
            item['state'] = 'awaiting_rules'
            item['state_why'] = 'Waiting for the Rules review.'
        return item

    def propose(self, a):
        with open(a.draft, encoding='utf-8') as fh:
            text = fh.read()
        self.role(a.by)
        aq = self.next_id('AQ', self.queue)
        d = os.path.join(self.queue, aq)
        os.makedirs(d)
        os.chmod(d, 0o700)
        item = {'id': aq, 'created': now(), 'by': self.role(a.by)['id'], 'title': a.title, 'type': a.type,
                'destination': json.loads(a.destination) if a.destination else {},
                'cost': {'amount': a.cost, 'currency': a.currency.upper(), 'recurring': bool(a.recurring)},
                'scope': a.scope, 'evidence': a.evidence or [], 'risks': a.risks or [], 'links': a.links or [],
                'pipeline_ref': a.pipeline_ref, 'test': self.test, 'versions': [], 'reviews': [], 'decision': None,
                'history': [], 'state': 'awaiting_rules'}
        self._new_version(item, text, 'Created')
        self.refresh_state(item)
        self.save_item(item)
        self.audit(item['by'], 'propose', aq, {'v': 1, 'type': item['type'], 'code': self.current(item)['code']})
        return item

    def _new_version(self, item, text, note):
        n = len(item['versions']) + 1
        fname = f'v{n}_draft.md'
        self.write_text(os.path.join(self.queue, item['id'], fname), text)
        sha = self.sha_text(text)
        fp = self.fingerprint(item, sha)
        item['versions'].append({'v': n, 'draft': fname, 'draft_sha': sha, 'fingerprint': fp, 'code': self.code(fp),
                                 'destination': item['destination'], 'cost': item['cost'], 'scope': item['scope'],
                                 'created': now(), 'note': note})

    def review(self, a):
        item = self.load_item(a.id)
        if item['state'] in ('done', 'withdrawn', 'rejected'):
            raise Gate(f"{a.id} is {item['state']}: nothing to review.")
        why = self.drift_why(item)
        if why:
            raise Gate(f'{a.id}: the draft changed after it was proposed. Amend it to make a new version first.' if why == ['the draft text']
                       else f"{a.id}: {', '.join(why)} changed outside the approval process. Amend it to make a new version first.")
        v = self.current(item)
        if a.code and a.code.replace('-', '').upper() != v['code'].replace('-', ''):
            raise Gate(f"{a.id}: you reviewed version code {a.code}, but the current version is {v['code']}. Review the current version.")
        agent = a.agent or {'rules': 'autonuity-rules', 'judge': 'autonuity-judge'}[a.by]
        expected = {'rules': 'autonuity-rules', 'judge': 'autonuity-judge'}[a.by]
        if agent != expected:
            raise Gate(f'The {a.by} review must come from {expected}, not {agent}.')
        rv = self.valid_reviews(item)
        if a.by == 'judge':
            if 'rules' not in rv:
                raise Gate(f'{a.id}: the Judge reviews after the Rules review of the same version. None yet: kept blocked.')
            if rv['rules'].get('agent') == agent:
                raise Gate('The Judge must be a different reviewer from Rules.')
        auto = self.auto_checks(item, self.draft_text(item)) if a.by == 'rules' else []
        verdict = self.worst([a.verdict] + [c['result'] for c in auto])
        if a.by == 'judge' and a.verdict == 'concerns':
            verdict = 'flag'
        rec = {'by': a.by, 'agent': agent, 'v': v['v'], 'fingerprint': v['fingerprint'], 'code': v['code'],
               'agent_verdict': a.verdict, 'verdict': verdict, 'auto': auto, 'notes': a.notes or '',
               'disagrees_with_rules': bool(a.disagree), 'run': a.run, 'at': now()}
        item['reviews'].append(rec)
        self.refresh_state(item)
        self.save_item(item)
        self.audit(agent, f'review_{a.by}', a.id, {'v': v['v'], 'verdict': verdict, 'code': v['code']})
        return item, rec

    @staticmethod
    def _norm(s):
        return re.sub(r'[^A-Z0-9]', '', s.upper())

    # An approval says approve and nothing that could mean no, not or not yet (since Mon Dec 14, 2026: first-use check F5).
    # Codes never contain these words: their alphabet has no I, L or O.
    APPROVE_WORD = re.compile(r'(?i)\bapprov(?:e|ed|ing)\b')
    REFUSE_WORD = re.compile(r"(?i)\b(?:not|no|nope|never|cannot|reject\w*|declin\w*|refus\w*|cancel\w*|withdr[ae]w\w*|stop\w*|hold|"
                             r"wait|pause\w*|unless|until|maybe|if)\b|n't\b|\bdont\b")

    def decide(self, a):
        item = self.load_item(a.id)
        self.refresh_state(item)
        v = self.current(item)
        words = a.words.strip()
        if not words:
            raise Gate('Your decision must be recorded in your own words.')
        rv = self.valid_reviews(item)
        outcome = 'approved' if a.approve else 'edits' if a.edits else 'rejected'
        if outcome == 'approved':
            why = self.drift_why(item)
            if why:
                raise Gate(f'{a.id}: the draft changed after review. Not approvable until it is reviewed again.' if why == ['the draft text']
                           else f"{a.id}: {', '.join(why)} changed outside the approval process. Not approvable: it needs a new version and new reviews.")
            if 'rules' not in rv or 'judge' not in rv:
                missing = [x for x in ('rules', 'judge') if x not in rv]
                raise Gate(f"{a.id}: kept blocked. Missing review on this exact version: {', '.join(missing)}.")
            if any(r['verdict'] == 'block' for r in rv.values()):
                raise Gate(f'{a.id}: a reviewer blocked this version. It cannot be approved; it needs changes and new reviews.')
            nw = self._norm(words)
            if self._norm(a.id) not in nw or self._norm(v['code']) not in nw:
                raise Gate(f"{a.id}: an approval must name the item and its current code ({a.id} · {v['code']}). Your words: “{words}”.")
            plain = words.replace('’', "'").replace('‘', "'")
            if not self.APPROVE_WORD.search(plain) or self.REFUSE_WORD.search(plain):
                raise Gate(f"{a.id}: not recorded as an approval. The words must plainly say approve, and nothing that could mean no, not "
                           f"or not yet. To approve, write only: Approve {a.id} · {v['code']}. Your words: “{words}”.")
        item['decision'] = {'outcome': outcome, 'words': words, 'at': now(), 'v': v['v'], 'fingerprint': v['fingerprint'], 'code': v['code']}
        # The audit entry comes first: a decision counts only once the gate has recorded it there (see valid_decision).
        self.audit('founder', f'decide_{outcome}', a.id, {'v': v['v'], 'code': v['code'], 'words': words})
        if outcome == 'rejected':
            item['state'] = 'rejected'
            item['state_why'] = 'Rejected by you.'
        else:
            self.refresh_state(item)
        self.save_item(item)
        return item

    def amend(self, a):
        item = self.load_item(a.id)
        if item['state'] in ('done', 'withdrawn', 'rejected'):
            raise Gate(f"{a.id} is {item['state']}. Propose a new item instead.")
        before = self.current(item)
        old_valid = bool(self.valid_reviews(item) or self.valid_decision(item))   # judged before anything changes
        if a.destination:
            item['destination'] = json.loads(a.destination)
        if a.cost is not None:
            item['cost'] = {'amount': a.cost, 'currency': (a.currency or item['cost']['currency']).upper(), 'recurring': item['cost'].get('recurring', False)}
        if a.scope:
            item['scope'] = a.scope
        if a.evidence:
            item['evidence'] = a.evidence
        if a.draft:
            with open(a.draft, encoding='utf-8') as fh:
                text = fh.read()
        else:
            text = self.draft_text(item, before)
        self._new_version(item, text, a.note or 'Amended')
        after = self.current(item)
        if after['fingerprint'] == before['fingerprint']:
            item['versions'].pop()
            raise Gate(f'{a.id}: nothing changed, so no new version.')
        changed = [k for k in ('destination', 'cost', 'scope') if before[k] != after[k]] + (['content'] if before['draft_sha'] != after['draft_sha'] else [])
        item['history'].append({'at': now(), 'event': 'amended', 'from_v': before['v'], 'to_v': after['v'], 'changed': changed,
                                'invalidated': old_valid})
        self.refresh_state(item)
        self.save_item(item)
        self.audit('cos', 'amend_invalidates', a.id, {'from_v': before['v'], 'to_v': after['v'], 'changed': changed,
                                                     'old_code': before['code'], 'new_code': after['code'], 'invalidated_reviews_or_approval': old_valid})
        return item, changed, old_valid

    def execute(self, a):
        item = self.load_item(a.id)
        self.refresh_state(item)
        reasons = []
        if not self.pol.get('external_actions_enabled'):
            reasons.append('External actions are switched off (policy.json).')
        if not self.valid_decision(item) or item['decision']['outcome'] != 'approved':
            reasons.append('There is no approval from you on this exact version.')
        rv = self.valid_reviews(item)
        if 'rules' not in rv or 'judge' not in rv:
            reasons.append('Both reviews are not on this exact version.')
        why = self.drift_why(item)
        if why:
            reasons.append('The draft changed after review.' if why == ['the draft text']
                           else f"Changed outside the approval process after review ({', '.join(why)}).")
        reasons.append('There is no sending tool: approved items are sent by you, by hand.')
        self.audit('cos', 'execute_refused', a.id, {'reasons': reasons})
        raise Gate(f'{a.id}: not executed. ' + ' '.join(reasons))

    def done(self, a):
        item = self.load_item(a.id)
        if not self.valid_decision(item) or item['decision']['outcome'] != 'approved':
            raise Gate(f'{a.id}: only an item you approved, in this exact version, can be marked as sent.')
        item['state'] = 'done'
        item['state_why'] = 'You sent it yourself.'
        item['history'].append({'at': now(), 'event': 'done', 'words': a.words})
        self.save_item(item)
        self.audit('founder', 'done_by_founder', a.id, {'words': a.words})
        return item

    def withdraw(self, a):
        item = self.load_item(a.id)
        item['state'] = 'withdrawn'
        item['state_why'] = a.why
        item['history'].append({'at': now(), 'event': 'withdrawn', 'why': a.why})
        self.save_item(item)
        self.audit('cos', 'withdraw', a.id, {'why': a.why})
        return item

    def items(self):
        out = []
        for f in sorted(os.listdir(self.queue)):
            if re.match(r'^AQ-\d{4}$', f) and os.path.exists(os.path.join(self.queue, f, 'action.json')):
                it = self.refresh_state(self.load(os.path.join(self.queue, f, 'action.json')))
                out.append(it)
        return out

    # ---------- pipeline ----------
    @staticmethod
    def org_key(org, typ):
        s = org.lower()
        s = re.sub(r'[^a-z0-9 ]', ' ', s)
        s = re.sub(r'\b(the|of|inc|ltd|llc|corp|corporation|limited)\b', ' ', s)
        return re.sub(r'\s+', ' ', s).strip() + '|' + typ

    @staticmethod
    def score(o):
        amt = float(o.get('value', {}).get('amount') or 0)
        vp = 1 if amt < 500 else 2 if amt < 2000 else 3 if amt < 10000 else 4 if amt < 50000 else 5
        return int(o['fit']) * 3 + int(o['evidence_strength']) * 2 + (6 - int(o['effort'])) * 2 + vp

    def pipeline(self):
        return self.load(self.pipe_path, {'version': 1, 'note': 'Projected values are estimates. Money received is recorded by the CFO in results, never here.', 'items': []})

    def pipeline_add(self, a):
        pl = self.pipeline()
        key = self.org_key(a.org, a.type)
        for o in pl['items']:
            if o['key'] == key:
                o['last_seen'] = now()
                if a.source not in o['sources']:
                    o['sources'].append(a.source)
                o['seen_count'] = o.get('seen_count', 1) + 1
                self.save(self.pipe_path, pl)
                return o, False
        nums = [int(o['id'][3:]) for o in pl['items']]
        o = {'id': f'PL-{(max(nums) + 1 if nums else 1):04d}', 'key': key, 'org': a.org, 'type': a.type, 'sources': [a.source],
             'owner': a.owner, 'stage': a.stage, 'fit': a.fit, 'evidence_strength': a.evidence_strength, 'effort': a.effort,
             'value': {'amount': a.value, 'currency': a.currency.upper(), 'basis': 'estimate', 'method': a.value_method},
             'evidence': a.evidence or [], 'next_action': a.next, 'follow_up': a.follow_up, 'draft_pitch': a.pitch,
             'created': now(), 'last_seen': now(), 'seen_count': 1, 'test': self.test, 'aq': None}
        o['score'] = self.score(o)
        pl['items'].append(o)
        self.save(self.pipe_path, pl)
        return o, True

    def pipeline_update(self, a):
        pl = self.pipeline()
        for o in pl['items']:
            if o['id'] == a.id:
                for k in ('stage', 'next_action', 'follow_up', 'draft_pitch', 'aq', 'owner'):
                    v = getattr(a, k, None)
                    if v:
                        o[k] = v
                o['updated'] = now()
                o['score'] = self.score(o)
                self.save(self.pipe_path, pl)
                return o
        raise Gate(f'no pipeline item {a.id}')

    # ---------- tasks, results, runs ----------
    def tasks(self):
        return self.load(os.path.join(self.work, 'tasks.json'), {'version': 1, 'items': []})

    def task_add(self, a):
        retired_service_check(a.title)
        t = self.tasks()
        nums = [int(x['id'][2:]) for x in t['items']]
        item = {'id': f'T-{(max(nums) + 1 if nums else 1):04d}', 'title': a.title, 'owner': self.role(a.owner)['id'],
                'from': a.source_of, 'source': a.source, 'due': a.due, 'state': 'todo', 'links': a.links or [],
                'handoff_to': a.handoff_to, 'created': now(), 'notes': [], 'outcome': None, 'test': self.test}
        t['items'].append(item)
        self.save(os.path.join(self.work, 'tasks.json'), t)
        return item

    def task_update(self, a):
        t = self.tasks()
        for x in t['items']:
            if x['id'] == a.id:
                if a.state:
                    x['state'] = a.state
                if a.note:
                    x['notes'].append({'at': now(), 'note': a.note})
                if a.link:
                    x['links'].append(a.link)
                if a.outcome:
                    x['outcome'] = a.outcome
                x['updated'] = now()
                self.save(os.path.join(self.work, 'tasks.json'), t)
                return x
        raise Gate(f'no task {a.id}')

    def results(self):
        return self.load(os.path.join(self.work, 'results.json'), {'version': 1, 'items': []})

    def result_add(self, a):
        r = self.results()
        nums = [int(x['id'][2:]) for x in r['items']]
        item = {'id': f'R-{(max(nums) + 1 if nums else 1):04d}', 'kind': a.kind, 'amount': a.amount,
                'unit': a.unit or (a.currency.upper() if a.currency else None), 'basis': a.basis, 'source': a.source,
                'owner': a.owner, 'note': a.note, 'at': now(), 'test': self.test}
        if a.kind == 'receipt' and a.basis != 'documented':
            raise Gate('Money received must be documented (a real record), never an estimate.')
        r['items'].append(item)
        self.save(os.path.join(self.work, 'results.json'), r)
        return item

    def runs(self):
        return self.load(os.path.join(self.work, 'runs.json'), {'version': 1, 'items': []})

    def log_run(self, a):
        r = self.runs()
        item = {'agent': self.role(a.agent)['id'], 'kind': a.kind, 'ok': a.ok == 'yes', 'summary': a.summary,
                'output': a.output, 'at': a.at or now(), 'verified_by': 'Chief of Staff', 'test': self.test}
        r['items'].append(item)
        self.save(os.path.join(self.work, 'runs.json'), r)
        return item

    # ---------- pause ----------
    def set_paused(self, agent, paused, words):
        r = self.role(agent)
        if not r.get('agent'):
            raise Gate(f"{r['title']} has no agent to pause.")
        r['paused'] = paused
        r['paused_at' if paused else 'resumed_at'] = now()
        r['pause_words' if paused else 'resume_words'] = words
        self.save(self.reg_path, self.reg)
        self.audit('founder', 'pause' if paused else 'resume', r['id'], {'words': words})
        return r

    # ---------- names (Mon Dec 14: every team member has a name; the founder can rename anyone) ----------
    NAME_RE = re.compile(r"^[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’-]{1,23}$")

    @staticmethod
    def rewrite(path, text):
        """Replace a file's text atomically and keep its permissions."""
        mode = os.stat(path).st_mode & 0o777
        tmp = path + '.tmp~'
        with open(tmp, 'w', encoding='utf-8') as fh:
            fh.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)

    def named_files(self, r, old, new):
        """The agent definitions and the job card that introduce this role, with the new name in place. Nothing is written here."""
        title = r['title']
        before, after = (f'{old}, {title}' if old else title), f'{new}, {title}'
        out = []
        agents = [r.get('agent')] + [d.get('agent') for d in (r.get('desks') or []) if isinstance(d, dict)]
        for d in self.agent_dirs:
            for n in filter(None, agents):
                p = os.path.join(d, n + '.md')
                if not os.path.exists(p):
                    continue
                with open(p, encoding='utf-8') as fh:
                    text = fh.read()
                a1, a2 = f'description: "{before}', f'\nYou are {before}'
                if text.count(a1) != 1 or text.count(a2) != 1:
                    raise Gate(f'{p} does not introduce the agent as "{before}". Nothing was renamed; the file needs checking first.')
                out.append((p, text.replace(a1, f'description: "{after}').replace(a2, f'\nYou are {after}')))
        if r.get('card') and os.path.exists(self.p(r['card'])):
            p = self.p(r['card'])
            with open(p, encoding='utf-8') as fh:
                first, nl, rest = fh.read().partition('\n')
            head = f"# {r['num']} · {title}"
            if first != (f'{head} · {old}' if old else head):
                raise Gate(f"{r['card']} starts with an unexpected title. Nothing was renamed; the job card needs checking first.")
            out.append((p, f'{head} · {new}{nl}{rest}'))
        return out

    def rename(self, a):
        """Name a team member, or rename one, in the founder's words. Earlier names stay in the registry's history.
        Since Thu Dec 17, 2026 the roles kept for later (registry extras, such as the Executive Communication Coach) can be
        named too, at the founder's request: “also name the rest of the agents who do not have a name please”."""
        extra = next((x for x in self.reg.get('extras', []) if x.get('id') == a.agent), None)
        if extra is not None:
            return self.rename_extra(extra, a)
        r = self.role(a.agent)
        if r['id'] == 'founder':
            raise Gate('Your own name is not changed here.')
        if r['id'] == 'house':
            raise Gate('The private role stays off and outside company systems (your Role 12 rule), so it is not named here.')
        new = a.name.strip()
        if not self.NAME_RE.match(new):
            raise Gate('A name is one word that starts with a capital letter: 2 to 24 letters.')
        for x in self.reg['roles']:
            if x is r:
                continue
            if (x.get('name') or '').lower() == new.lower():
                raise Gate(f"{new} is already the name of {x['title']}. Every name must be unique.")
            if new.lower() in (x['id'].lower(), str(x.get('agent') or '').lower()):
                raise Gate(f'{new} is a role code in this HQ. Choose another name.')
        for x in self.reg.get('extras', []):
            if (x.get('name') or '').lower() == new.lower():
                raise Gate(f"{new} is already the name of {x['title']}. Every name must be unique.")
        old = r.get('name')
        if old == new:
            return r, []
        files = self.named_files(r, old, new)
        at = now()
        r['name'] = new
        r.setdefault('name_history', []).append({'from': old, 'to': new, 'at': at, 'words': a.words})
        self.reg.setdefault('changes', []).append({'at': at, 'by': 'Chief of Staff (Claude), at your request',
                                                   'what': f"{r['title']}: named {new}" if not old else f"{r['title']}: renamed from {old} to {new}",
                                                   'why': a.words})
        self.reg['updated'] = at
        self.save(self.reg_path, self.reg)
        for p, text in files:
            self.rewrite(p, text)
        self.audit('founder', 'rename', r['id'], {'from': old, 'to': new, 'words': a.words})
        return r, [p for p, _ in files]

    # ---------- team Inbox ----------
    STATES = ('draft', 'queued', 'active', 'needs_you', 'blocked', 'completed', 'archived')

    def rename_extra(self, x, a):
        """Name a role kept for later (a registry extra). It has no agent file or job card yet, so only the registry changes."""
        if x.get('id') == 'events' and x.get('status') == 'later' and 'Retired' in str(x.get('summary', '')):
            raise Gate('Events & Operations is retired with the Summit (your words of Tue Dec 15: “No conference or Summit business remains.”), so it is not named.')
        new = a.name.strip()
        if not self.NAME_RE.match(new):
            raise Gate('A name is one word that starts with a capital letter: 2 to 24 letters.')
        for y in self.reg['roles'] + self.reg.get('extras', []):
            if y is x:
                continue
            if (y.get('name') or '').lower() == new.lower():
                raise Gate(f"{new} is already the name of {y['title']}. Every name must be unique.")
            if new.lower() in (str(y.get('id', '')).lower(), str(y.get('agent') or '').lower()):
                raise Gate(f'{new} is a role code in this HQ. Choose another name.')
        old = x.get('name')
        if old == new:
            return x, []
        at = now()
        x['name'] = new
        x.setdefault('name_history', []).append({'from': old, 'to': new, 'at': at, 'words': a.words})
        self.reg.setdefault('changes', []).append({'at': at, 'by': 'Chief of Staff (Claude), at your request',
                                                   'what': f"{x['title']}: named {new}" if not old else f"{x['title']}: renamed from {old} to {new}",
                                                   'why': a.words})
        self.reg['updated'] = at
        self.save(self.reg_path, self.reg)
        self.audit('founder', 'rename', x['id'], {'from': old, 'to': new, 'words': a.words, 'kept_for_later': True})
        return x, []

    def thread_path(self, th):
        if not re.match(r'^TH-\d{4}$', th):
            raise Gate(f'bad thread id {th}')
        return os.path.join(self.inbox, th + '.json')

    def threads(self):
        out = []
        for f in sorted(os.listdir(self.inbox)):
            if re.match(r'^TH-\d{4}\.json$', f):
                out.append(self.load(os.path.join(self.inbox, f)))
        return out

    def write_thread(self, t):
        self.save(self.thread_path(t['id']), t)
        staff = t.get('box') == 'staff'
        lines = [f"# {t['id']} · {t['subject']}", '',
                 (f"**Staff Inbox:** {t['with_name']}" if staff else f"**With:** {t['with_name']}")
                 + f" · **State:** {t['state'].replace('_', ' ')} · **Priority:** {t['priority']}"
                 + (' · **Fictional test**' if t.get('test') else ''), '']
        if t.get('origin'):
            lines += ['**From:** ' + ', '.join(t['origin']), '']
        if t.get('review'):
            lines += [f"**For your review:** {t['review']['why']}", '']
        if t.get('joined'):
            lines += ['**Also wrote here:** ' + ', '.join(self.who(x).split(' · ')[0] for x in t['joined']), '']
        evs = t.get('events') or []
        for e in [e for e in evs if e.get('after') == 0]:
            lines += [f"_HQ · {e['at'][:16].replace('T', ' ')} · {e['text']}_", '']
        for m in t['messages']:
            who = 'You' if m['from'] == 'founder' else m['from_name']
            to = (' → ' + ', '.join('you' if x == 'founder' else self.who(x).split(' · ')[0] for x in m['to'])) if m.get('to') else ''
            lines += [f"## {who}{to} · {m['at'][:16].replace('T', ' ')} · {m['kind'].replace('_', ' ')}", '']
            for label, key in (('Context', 'context'), ('Action needed', 'action')):
                if m.get(key):
                    lines.append(f'**{label}:** {m[key]}')
            if m.get('links'):
                lines.append('**Linked:** ' + ', '.join(f'`{x}`' for x in m['links']))
            lines += ['', m['body'], '']
            for x in m.get('attachments') or []:
                lines.append(f"**Attached:** {x['name']} ({self.size_text(x['size'])}) · `{x['file']}`"
                             + (f" · text copy `{x['text']}`" if x.get('text') else ' · no text copy'))
            if m.get('attachments'):
                lines.append('')
            if m.get('for_review'):
                lines += [f"**For your review:** {m['for_review']}", '']
            for e in [e for e in evs if e.get('after') == m['n']]:
                lines += [f"_HQ · {e['at'][:16].replace('T', ' ')} · {e['text']}_", '']
        self.write_text(os.path.join(self.inbox, t['id'] + '.md'), '\n'.join(lines))

    # Inbox attachments (Thu Dec 17, 2026; the founder: “also add an attachment option in the inbox incase i need to attach
    # something for my team to review”). The HQ app copies a file the founder picks into Attachments/_incoming/<ref>/ and,
    # where it can, writes a plain-text copy beside it (<file>.txt). Filing the message moves both into
    # Attachments/<thread>/m<n>/. Documents and pictures only: programs, scripts and archives are never accepted.
    ATTACH_EXT = ('.pdf', '.doc', '.docx', '.rtf', '.odt', '.txt', '.md', '.csv', '.xlsx', '.xls', '.pptx', '.ppt',
                  '.png', '.jpg', '.jpeg', '.heic', '.gif', '.webp')
    ATTACH_MAX = 25 * 1024 * 1024
    ATTACH_MAX_COUNT = 5

    @staticmethod
    def size_text(n):
        n = int(n or 0)
        return f'{n} bytes' if n < 1024 else f'{n / 1024:.0f} KB' if n < 1024 * 1024 else f'{n / 1024 / 1024:.1f} MB'

    def take_attachments(self, ids, ref):
        """Check the founder's prepared attachments before anything is filed. Returns [(source, text source, record)]."""
        if not ids:
            return []
        if len(ids) > self.ATTACH_MAX_COUNT:
            raise Gate(f'At most {self.ATTACH_MAX_COUNT} attachments in one message.')
        if not ref:
            raise Gate('An attachment belongs to one message: the message needs its reference (--ref).')
        out, names = [], set()
        for x in ids:
            m = re.match(r'^_incoming/([A-Za-z0-9-]{4,40})/(\d{1,2})_([^/\x00]{1,120})$', str(x))
            if not m or m.group(1) != ref:
                raise Gate(f'{x}: not an attachment prepared for this message.')
            name = m.group(3)
            if name.startswith('.') or name != name.strip() or '..' in name:
                raise Gate(f'{x}: not an attachment prepared for this message.')
            ext = os.path.splitext(name)[1].lower()
            if ext not in self.ATTACH_EXT:
                raise Gate(f'{name}: documents and pictures only ({", ".join(e[1:] for e in self.ATTACH_EXT)}). Programs, scripts and archives are never attached.')
            src = os.path.join(self.attachments, x)
            if os.path.islink(src) or not os.path.isfile(src):
                raise Gate(f'{name}: the prepared copy is missing. Attach it again.')
            size = os.path.getsize(src)
            if size > self.ATTACH_MAX:
                raise Gate(f'{name}: {self.size_text(size)} is over the {self.size_text(self.ATTACH_MAX)} limit.')
            if name.lower() in names:
                raise Gate(f'{name} is attached twice.')
            names.add(name.lower())
            txt = src + '.txt'
            txt = txt if ext not in ('.txt', '.md', '.csv') and os.path.isfile(txt) and not os.path.islink(txt) else None
            out.append((src, txt, {'name': name, 'size': size, 'sha256': self.file_sha(src), 'kind': ext[1:]}))
        return out

    def place_attachments(self, t, n, taken):
        """Move the checked attachments into the conversation's own folder. Nothing is deleted."""
        recs = []
        if not taken:
            return recs
        dest = os.path.join(self.attachments, t['id'], f'm{n}')
        for d in (self.attachments, os.path.join(self.attachments, t['id']), dest):
            if not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
                os.chmod(d, 0o700)
        for src, txt, rec in taken:
            target = os.path.join(dest, rec['name'])
            os.replace(src, target)
            os.chmod(target, 0o600)
            rec = dict(rec, file=self.rel(target), text=None)
            if rec['kind'] in ('txt', 'md', 'csv'):
                rec['text'] = rec['file']
            elif txt:
                tt = target + '.txt'
                os.replace(txt, tt)
                os.chmod(tt, 0o600)
                rec['text'] = self.rel(tt)
            recs.append(rec)
        return recs

    KINDS = ('message', 'reply', 'follow_up', 'delegate', 'approve', 'reject', 'revise', 'draft', 'update',
             'question', 'task', 'update_request')
    # Two inboxes (Thu Dec 17, 2026; the founder: “Please implement a two-inbox communication system within AUTONUITY HQ.”).
    # 01 My Inbox is the founder's conversations with the team, as before. 02 Staff Inbox holds conversations between team
    # members (box "staff"): they ask each other for expertise, hand work on and report back, without the founder's
    # participation or approval. The founder sees every one and can write in any; a member can flag one For Your Review.
    # A staff conversation never asks the founder to decide (decisions go to Approvals, through My Inbox), and its messages
    # are only words a member's own run wrote (workforce rules, section 16). It shares the Inbox folder and the TH numbers,
    # so the HQ app's Send works in it unchanged.
    STAFF_KINDS = ('message', 'question', 'reply', 'update', 'delegate', 'follow_up', 'task')
    FOUNDER_KINDS = ('message', 'question', 'task', 'update_request', 'draft')
    LINK_ID = re.compile(r'^(TH|T|D|DR|MT)-\d{4}$')   # since Thu Dec 17, 2026 also drafts (DR-) and meetings (MT-)

    def staff_members(self, sender, to):
        """Who a new Staff Inbox conversation is between: the member who starts it and one or more colleagues (comma-separated).
        Only members with an agent, and the Chief of Staff; never the founder (My Inbox) or the private role."""
        ids = [sender]
        for x in str(to or '').split(','):
            x = x.strip()
            if not x or x == 'founder':
                continue
            r = self.role(x)
            if r['id'] == 'house' or not (r.get('agent') or r['id'] == 'cos'):
                raise Gate(f"{r.get('title')} has no agent, so it has no Staff Inbox.")
            if r['id'] not in ids:
                ids.append(r['id'])
        if len(ids) < 2:
            raise Gate('A Staff Inbox conversation is between team members: say which colleague it is with (--to).')
        return ids

    def dept_name(self, code):
        for f in sorted(os.listdir(self.root)):
            m = re.match(r'^(\d{2})_(.+)$', f)
            if m and m.group(1) == code and os.path.isdir(os.path.join(self.root, f)):
                return m.group(2).replace('_', ' ')
        return f'Department {code}'

    def members_of(self, to):
        """Who a new conversation is with: one team member, several (comma-separated: a group) or a department (dept:NN).
        The private role is never included: it stays outside company systems (Role 12)."""
        to = str(to)
        if to.startswith('dept:'):
            code = to[5:]
            if not re.match(r'^\d{2}$', code):
                raise Gate(f'bad department {to}: write dept: and two digits, like dept:15')
            ids = [r['id'] for r in self.reg['roles'] if r.get('dept') == code and r['id'] != 'house' and (r.get('agent') or r['id'] == 'cos')]
            if not ids:
                raise Gate(f'department {code} has no team members to write to')
            return 'department', ids
        ids = []
        for x in to.split(','):
            x = x.strip()
            if not x:
                continue
            r = self.role(x)
            if r['id'] == 'founder':
                raise Gate('A conversation is with your team, so it needs at least one team member.')
            if r['id'] == 'house':
                raise Gate('The private role stays off and outside company systems, so it has no Inbox.')
            if r['id'] not in ids:
                ids.append(r['id'])
        if not ids:
            raise Gate('Say who the conversation is with.')
        return ('group' if len(ids) > 1 else 'direct'), ids

    def inbox_post(self, a):
        sender = 'founder' if a.sender == 'founder' else self.role(a.sender)['id']
        if a.ref is not None and not re.match(r'^[A-Za-z0-9-]{4,40}$', a.ref):
            raise Gate('bad ref: letters, digits and hyphens only')
        if a.ref and sender == 'founder':
            for t0 in self.threads():   # the same message is never filed twice (the HQ app filed it, or it was pasted again)
                if any(m.get('ref') == a.ref for m in t0.get('messages', [])):
                    self.already_filed = True
                    return t0
        staff = getattr(a, 'box', None) == 'staff'
        review = ' '.join(str(getattr(a, 'for_review', None) or '').split())[:300]
        origin = []
        for x in getattr(a, 'origin', None) or []:
            if not self.LINK_ID.match(str(x)):
                raise Gate(f'bad --origin {x}: a conversation, task, card, draft or meeting id such as TH-0018, T-0035, D-0001 or MT-0001')
            if x not in origin:
                origin.append(x)
        if a.thread:
            t = self.load(self.thread_path(a.thread))
            if staff and t.get('box') != 'staff':
                raise Gate(f"{t['id']} is a conversation with the founder (My Inbox), not a Staff Inbox conversation.")
            staff = t.get('box') == 'staff'
        elif staff:
            if sender == 'founder':
                raise Gate('Staff Inbox conversations are between team members. The founder writes in one that exists.')
            if not str(a.subject or '').strip():
                raise Gate('A Staff Inbox conversation needs a subject, so it can be found.')
            members = self.staff_members(sender, a.to)
            t = {'id': self.next_id('TH', self.inbox, '.json'), 'subject': a.subject.strip()[:200], 'box': 'staff', 'kind': 'staff',
                 'members': members, 'with': sender, 'with_name': ', '.join(self.who(m).split(' · ')[0] for m in members),
                 'dept': self.role(sender).get('dept'),
                 'depts': sorted({self.role(m).get('dept') for m in members if self.role(m).get('dept')}),
                 'origin': origin, 'review': None, 'events': [], 'created': now(), 'priority': a.priority, 'state': 'active',
                 'unread': False, 'messages': [], 'test': self.test, 'aq': None}
        else:
            kind, members = self.members_of(a.to) if sender == 'founder' else ('direct', [sender])
            t = {'id': self.next_id('TH', self.inbox, '.json'), 'subject': a.subject}
            if kind == 'direct':
                r = self.role(members[0])
                t |= {'with': r['id'], 'with_name': self.who(r['id']), 'dept': r.get('dept')}
            else:
                code = a.to[5:] if kind == 'department' else None
                t |= {'kind': kind, 'members': members, 'with': f'dept:{code}' if code else 'group',
                      'with_name': f'{self.dept_name(code)} department' if code else ', '.join(self.who(m).split(' · ')[0] for m in members),
                      'dept': code}
            t |= {'created': now(), 'priority': a.priority, 'state': 'active', 'unread': False,
                  'messages': [], 'test': self.test, 'aq': a.aq}
        if a.sender != 'founder' and t['with'] != sender and not a.thread:
            raise Gate('thread mismatch')
        if sender not in ('founder', 'cos') and t.get('members') and sender not in t['members']:
            raise Gate(f"{self.who(sender)} is not in {t['id']}: only its members can write there.")
        to_ids = None
        if staff:
            if sender == 'founder':
                if a.kind not in self.FOUNDER_KINDS:
                    raise Gate(f"In a Staff Inbox conversation the founder writes: {', '.join(self.FOUNDER_KINDS)}.")
                to_ids = list(t['members'])
            else:
                if a.kind not in self.STAFF_KINDS:
                    raise Gate(f"A Staff Inbox message is one of: {', '.join(self.STAFF_KINDS)}. Approvals and decisions are the founder's, in Approvals.")
                if a.needs_you or a.aq:
                    raise Gate('A Staff Inbox conversation never asks the founder to decide. Write to the founder in My Inbox; '
                               'a decision goes on a card in Approvals.')
                if sender not in t['members']:
                    t['members'].append(sender)   # the Chief of Staff joins when they write
                to_ids = [m for m in t['members'] if m != sender]
                if a.to and a.to != 'founder':   # --to founder,legal: an answer to the founder, who wrote in this conversation
                    named = [self.role(x.strip())['id'] for x in str(a.to).split(',') if x.strip()]
                    joined = any(x.get('from') == 'founder' for x in t['messages'])
                    if any(x not in t['members'] and not (x == 'founder' and joined) for x in named):
                        raise Gate(f"--to names someone who is not in {t['id']}.")
                    to_ids = [x for x in named if x != sender] or to_ids
        elif review:
            raise Gate('For Your Review marks a Staff Inbox conversation. In My Inbox the message itself goes to the founder.')
        if origin and a.thread:
            for x in origin:
                if x not in t.setdefault('origin', []):
                    t['origin'].append(x)
        body = a.body if a.body is not None else open(a.body_file, encoding='utf-8').read()
        if getattr(a, 'attach', None) and sender != 'founder':
            raise Gate('Attachments come only with your own messages, added in the HQ app.')
        taken = self.take_attachments(getattr(a, 'attach', None) or [], a.ref)
        m = {'n': len(t['messages']) + 1, 'from': sender, 'from_name': 'You' if sender == 'founder' else self.who(sender),
             'dept': None if sender == 'founder' else self.role(sender).get('dept'), 'at': now(), 'kind': a.kind,
             'priority': a.priority, 'context': a.context, 'action': a.action, 'links': a.links or [], 'body': body}
        if a.ref:
            m['ref'] = a.ref
        if to_ids is not None:
            m['to'] = to_ids
        if review:
            m['for_review'] = review
            t['review'] = {'at': m['at'], 'by': sender, 'why': review, 'message': m['n']}
        if taken:
            m['attachments'] = self.place_attachments(t, m['n'], taken)
        t['messages'].append(m)
        t['updated'] = m['at']
        if sender == 'founder':
            t['state'] = 'draft' if a.kind == 'draft' else 'queued'
            t['unread'] = False
        elif staff:   # the team's own conversation: it shows as new to the founder only once they have written in it
            t['state'] = 'active'
            t['unread'] = any(x.get('from') == 'founder' for x in t['messages'])
        else:
            t['state'] = 'needs_you' if a.needs_you else 'active'
            t['unread'] = True
            if a.priority in ('high', 'urgent'):
                t['priority'] = a.priority
            if not t.get('members') and sender not in (t.get('with'), 'cos') and sender not in t.get('joined', []):
                t.setdefault('joined', []).append(sender)   # a colleague who wrote to the founder in this conversation
        if a.aq:
            t['aq'] = a.aq
        self.write_thread(t)
        # Since Tue Dec 15, 2026 (first-use check C9; the founder chose "Start from the app"): this tool starts no programs.
        # The HQ app starts the automatic-reply helper after the founder's own Send, so filing a message here never does.
        return t

    # Follow-ups in My Inbox (Fri Dec 18, 2026; the founder's master upgrade, section 03, the Follow-Up Manager: “Connect this
    # system directly to the Pipeline, Inbox, Drafts, Calendar and Today sections.”). One short line a day at most, and only
    # when a Client Pipeline follow-up is due today or overdue (commercial.followups, test prospects left out). It is its own
    # conversation from the Chief of Staff, like the daily brief, so archiving one day's line never hides the next. It is an
    # update that asks nothing: never an approval, never "Needs you", and it starts no automatic reply. Its link opens
    # Pipeline › Follow-ups. No email or phone number is ever written into it.
    FOLLOWUPS_TOPIC = 'followups'
    FOLLOWUPS_LIMIT = 8   # rows in View Details; the rest are counted

    def followups_inbox(self, a):
        """Files the day's follow-ups line in My Inbox. Returns (thread or None, what happened)."""
        self.tools_on_path()
        import client_pipeline, commercial
        clock = datetime.datetime.now(TZ)
        day = clock.date()
        if getattr(a, 'day', None):
            try:
                asked = datetime.date.fromisoformat(a.day)
            except ValueError:
                raise Gate('--day is a date such as 2026-12-18.')
            if asked != day and not self.test:
                raise Gate('A day other than today is for test copies only.')
            day = asked
        if not os.path.isfile(self.p('09_Revenue_and_Sales', 'Client_Pipeline', 'prospects.json')):
            return None, 'There is no Client Pipeline yet, so nothing was filed.'
        f = commercial.followups(client_pipeline.Pipeline(self.root), day)
        over, due = f['overdue'], f['today']
        if not over and not due:
            return None, 'No follow-up is due today or overdue, so nothing was filed.'
        for t0 in self.threads():
            if t0.get('topic') == self.FOLLOWUPS_TOPIC and any((m.get('followups') or {}).get('day') == day.isoformat() for m in t0['messages']):
                return t0, f"Already filed today in {t0['id']}, so nothing was added."
        n = len(over) + len(due)
        hello = 'Good morning' if clock.hour < 12 else 'Good afternoon' if clock.hour < 18 else 'Good evening'
        parts = ([f'{len(over)} overdue'] if over else []) + ([f'{len(due)} due today'] if due else [])
        short = lambda iso: datetime.date.fromisoformat(iso).strftime('%b %-d') if iso else 'no date'
        rows = [f"**Overdue since {short(r['due'])}** · {r['id']} · {r['org']} · {r['owner_name']}" for r in over]
        rows += [f"**Due today** · {r['id']} · {r['org']} · {r['owner_name']}" for r in due]
        more = len(rows) - self.FOLLOWUPS_LIMIT
        body = '\n'.join([
            f"{hello}, Mikylah. {n} client follow-up{'s' if n != 1 else ''} need{'s' if n == 1 else ''} a look: {' and '.join(parts)}. "
            "They're in Pipeline › Follow-ups. Nothing has been sent.", '',
            'View Details', '',
            '\n'.join('- ' + r for r in rows[:self.FOLLOWUPS_LIMIT]), '']
            + ([f'And {more} more in Pipeline › Follow-ups.', ''] if more > 0 else [])
            + ['From the Client Pipeline. Each row has its next step, owner and how to reach them in Pipeline › Follow-ups and in Call Mode. '
               'You get this line at most once a day, and only when something is due.'])
        if self.EMAIL.search(body) or self.PHONE.search(body):
            raise Gate('The follow-ups line would carry an email address or a phone number, so it was not filed.')
        ns = argparse.Namespace(sender='cos', to='founder', thread=None, subject=f"Follow-ups due · {day.strftime('%a %b %-d')}",
                                body=body, body_file=None, kind='update', priority='normal', needs_you=False, context=None,
                                action=None, links=['#followups'], aq=None, ref=None, attach=None, box=None, origin=None, for_review=None)
        t = self.inbox_post(ns)
        t['topic'] = self.FOLLOWUPS_TOPIC
        t['messages'][-1]['followups'] = {'day': day.isoformat(), 'overdue': [r['id'] for r in over], 'today': [r['id'] for r in due]}
        self.write_thread(t)
        return t, f"Filed in {t['id']}: {' and '.join(parts)}."

    def followthrough_status(self):
        cfg = self.load(self.p('02_Workforce', 'followthrough.json'), {}) or {}
        st = self.load(self.p('02_Workforce', 'Followthrough', 'state.json'), {}) or {}
        w = st.get('working') if isinstance(st.get('working'), dict) else None
        return {'enabled': bool(cfg.get('enabled')), 'working': {k: w.get(k) for k in ('decision', 'since')} if w else None}

    def auto_reply_cfg(self):
        return self.load(self.p('02_Workforce', 'inbox_responder.json'), {}) or {}

    def auto_reply_status(self):
        st = self.load(self.p('02_Workforce', 'Inbox_Responder', 'state.json'), {}) or {}
        w = st.get('working') if isinstance(st.get('working'), dict) else None
        cfg = self.auto_reply_cfg()
        day = datetime.date.today().isoformat()
        return {'enabled': bool(cfg.get('enabled')),
                'working': {k: w.get(k) for k in ('thread', 'by', 'since', 'staff', 'staff_by') if k in w} if w else None,
                # the Staff Inbox (Thu Dec 17, 2026): colleague runs today, and the day's limit
                'staff': {'enabled': cfg.get('staff_enabled', True) is True and bool(cfg.get('enabled')),
                          'today': int(((st.get('staff_runs') or {}).get(day)) or 0), 'limit': int(cfg.get('staff_runs_per_day', 30) or 0)}}

    def inbox_event(self, a):
        """A line from the HQ itself in a conversation's timeline: who asked whom in the Staff Inbox, where an answer went, a
        run that could not be made. It is from no one and is not a message: it records what happened and nothing else."""
        t = self.load(self.thread_path(a.thread))
        text = ' '.join(str(a.text or '').split())[:300]
        if not text:
            raise Gate('An event needs its text.')
        links = []
        for x in a.links or []:
            if not self.LINK_ID.match(str(x)):
                raise Gate(f'bad link {x}: a conversation, task, card, draft or meeting id')
            links.append(x)
        t.setdefault('events', []).append({'at': now(), 'after': len(t['messages']), 'text': text, 'links': links,
                                           'by': a.by or 'inbox_responder.py'})
        self.write_thread(t)
        return t

    def inbox_state(self, a):
        t = self.load(self.thread_path(a.thread))
        if a.state:
            if a.state not in self.STATES:
                raise Gate(f'state must be one of {self.STATES}')
            t['state'] = a.state
        if a.read:
            t['unread'] = False
        if a.unread:
            t['unread'] = True
        t['updated'] = now()
        self.write_thread(t)
        return t

    # ---------- decision cards: Confirm · Not confirm · Change, inside HQ (Thu Dec 17, 2026) ----------
    # The founder's words: "for the approvals i simply want to be able to press a button confirm or not confirm or change
    # within HQ i do not want to have to come here to tell you to approve things, I want the entire workflow to happen within
    # the HQ Interface". A card asks one decision and says exactly what a Confirm does. Only the HQ app's buttons record
    # the founder's choice (decision-record): the pre-action check refuses it in every Claude session. A Confirm on a card that
    # prepared documents installs exactly those, only if nothing changed since, and keeps the earlier copies in Previous/.
    D_CHOICES = ('confirm', 'not_confirm', 'change')
    # Fri Dec 18, 2026 (the founder's master upgrade, section 10): what every decision card explains. All optional, so earlier
    # cards and their codes stay exactly as they were; when given, they are part of the version the founder decides.
    D_BRIEF = ('recommendation', 'evidence', 'benefits', 'risks', 'costs', 'alternatives', 'impact', 'delay')
    D_URGENCY = ('immediate', 'soon', 'can_wait')
    INSTALL_EXT = ('.md', '.txt', '.csv', '.pdf')
    TEXT_EXT = ('.md', '.txt', '.csv')
    INSTALL_DENY = ('.claude/', '02_Workforce/tools/', '02_Workforce/registry.json', '02_Workforce/policy.json',
                    '02_Workforce/schedules.json', '02_Workforce/inbox_responder.json', '02_Workforce/followthrough.json',
                    '13_Human_Approval_Centre/', 'Interface/', '10_IP_Vault/', 'HQ_Home.html')
    BUILDERS = ('brief_pdf',)

    def decision_path(self, did):
        if not re.match(r'^D-\d{4}$', str(did or '')):
            raise Gate(f'no such decision: {did}')
        return os.path.join(self.decisions, did + '.json')

    def load_decision(self, did):
        p = self.decision_path(did)
        if not os.path.exists(p):
            raise Gate(f'no such decision: {did}')
        return self.load(p)

    def save_decision(self, d):
        d['updated'] = now()
        self.save(self.decision_path(d['id']), d)

    def decisions_all(self):
        if not os.path.isdir(self.decisions):
            return []
        return [self.load(os.path.join(self.decisions, f)) for f in sorted(os.listdir(self.decisions)) if re.match(r'^D-\d{4}\.json$', f)]

    @staticmethod
    def file_sha(path):
        h = hashlib.sha256()
        with open(path, 'rb') as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b''):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def d_fingerprint(v):
        core = {k: v.get(k) for k in ('title', 'detail', 'on_confirm', 'doc', 'plan')}
        if v.get('brief'):   # Fri Dec 18, 2026: only cards that carry the Decision Centre's fields include them
            core['brief'] = v['brief']
        return hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    @staticmethod
    def d_current(d):
        return d['versions'][-1]

    def install_target(self, rel):
        """The full path of a document a Confirm may install, or a refusal."""
        if not isinstance(rel, str) or not rel or rel.startswith('/') or os.path.normpath(rel) != rel or rel.startswith('..'):
            raise Gate(f'{rel}: give a path inside the HQ, like 12_Ethics_and_Governance/Brief.md')
        if any(x.startswith('.') or x == 'Previous' for x in rel.split('/')):
            raise Gate(f'{rel}: hidden folders and Previous/ copies are never installed by a Confirm.')
        if any(rel == x.rstrip('/') or rel.startswith(x) for x in self.INSTALL_DENY):
            raise Gate(f'{rel}: a Confirm installs documents only: never the safety files, the tools, the app, the page, the '
                       'approval centre or the IP Vault. Your Chief of Staff changes those in a working session, with tests.')
        if os.path.splitext(rel)[1].lower() not in self.INSTALL_EXT:
            raise Gate(f'{rel}: a Confirm installs documents only ({", ".join(self.INSTALL_EXT)}).')
        full = self.p(rel)
        if os.path.islink(full) or (os.path.exists(full) and not os.path.isfile(full)):
            raise Gate(f'{rel}: not an ordinary file.')
        if not os.path.isdir(os.path.dirname(full)) or os.path.realpath(os.path.dirname(full)) != os.path.normpath(os.path.join(self.root, os.path.dirname(rel))):
            raise Gate(f'{rel}: its folder does not exist inside the HQ.')
        return full

    def stage_files(self, did, vnum, pairs, before=None):
        """Copy each prepared document into the card's own folder for this version. pairs: [(target, source path)]."""
        out = []
        sd = os.path.join(self.decisions, did, f'v{vnum}')
        seen = set()
        for rel, src in pairs:
            full = self.install_target(rel)
            if rel in seen:
                raise Gate(f'{rel} is prepared twice.')
            seen.add(rel)
            if os.path.islink(src) or not os.path.isfile(src):
                raise Gate(f'{src}: no such file to prepare.')
            dst = os.path.join(sd, rel)
            d = os.path.dirname(dst)
            if not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
                x = d
                while x != self.decisions and x.startswith(self.decisions):
                    os.chmod(x, 0o700)
                    x = os.path.dirname(x)
            shutil.copyfile(src, dst + '.tmp~')
            os.chmod(dst + '.tmp~', 0o600)
            os.replace(dst + '.tmp~', dst)
            if before is not None and rel in before:
                b = before[rel]
            else:
                b = self.file_sha(full) if os.path.exists(full) else None
            out.append({'target': rel, 'staged': self.rel(dst), 'before_sha': b, 'after_sha': self.file_sha(dst)})
        return out

    def plan_from_args(self, a, did, vnum, prev_plan=None):
        if getattr(a, 'install', None):
            pairs = []
            for x in a.install:
                rel, sep, src = x.partition('=')
                if not sep:
                    raise Gate('--install takes TARGET=SOURCE, for example 12_Ethics_and_Governance/Brief.md=/path/to/new.md')
                pairs.append((rel.strip(), src.strip()))
            plan = {'kind': 'install', 'files': self.stage_files(did, vnum, pairs)}
            builds = []
            for b in getattr(a, 'build', None) or []:
                tool, _, rest = b.partition(':')
                frm, _, to = rest.partition(':')
                names = [f['target'] for f in plan['files']]
                if tool not in self.BUILDERS or frm not in names or to not in names or frm == to:
                    raise Gate(f'--build {b}: give a known builder ({", ".join(self.BUILDERS)}) and two prepared files, FROM:TO.')
                builds.append({'tool': tool, 'from': frm, 'to': to})
            if builds:
                plan['build'] = builds
            return plan
        if getattr(a, 'agent', None):
            r = self.role(a.agent)
            if not r.get('agent') or r['id'] in ('house', 'founder'):
                raise Gate(f"{self.who(r['id'])} has no agent to run.")
            if not (a.agent_prompt or '').strip():
                raise Gate('Say what the team member should do (--agent-prompt).')
            return {'kind': 'agent', 'agent': r['id'], 'prompt': a.agent_prompt.strip()}
        if getattr(a, 'task_owner', None):
            r = self.role(a.task_owner)
            if r['id'] in ('house', 'founder'):
                raise Gate('A task from a Confirm goes to a team member.')
            return {'kind': 'task', 'owner': r['id'], 'title': (a.task_title or a.title or '').strip()}
        return {'kind': 'record'}

    def decision_add(self, a):
        by = self.role(a.by)['id']
        title, detail, on_confirm = (a.title or '').strip(), (a.detail or '').strip(), (a.on_confirm or '').strip()
        retired_service_check(title, detail, on_confirm)
        if not title or not on_confirm:
            raise Gate('A decision card needs a title and what a Confirm does (--on-confirm).')
        if a.doc and (os.path.normpath(a.doc) != a.doc or a.doc.startswith(('/', '..')) or not os.path.exists(self.p(a.doc))):
            raise Gate(f'{a.doc}: no such document in the HQ.')
        if a.thread:
            self.load(self.thread_path(a.thread))
        if a.due and not re.match(r'^\d{4}-\d{2}-\d{2}$', a.due):
            raise Gate('--due takes a date like 2026-12-21')
        did = self.next_id('D', self.decisions, '.json')
        plan = self.plan_from_args(a, did, 1)
        v = {'v': 1, 'at': now(), 'title': title, 'detail': detail, 'on_confirm': on_confirm, 'doc': a.doc, 'plan': plan,
             'note': None, 'asked': None}
        brief = self.brief_from_args(a)
        if brief:
            v['brief'] = brief
        v['fingerprint'] = self.d_fingerprint(v)
        v['code'] = self.code(v['fingerprint'])
        d = {'id': did, 'by': by, 'created': v['at'], 'thread': a.thread, 'due': a.due, 'state': 'waiting', 'state_why': 'Waiting for you.',
             'versions': [v], 'decision': None, 'decisions': [], 'history': [{'at': v['at'], 'event': 'created', 'v': 1}],
             'result': None, 'test': self.test}
        self.audit(by, 'decision_add', did, {'v': 1, 'code': v['code'], 'title': title, 'plan': plan['kind']})
        self.save_decision(d)
        return d

    def decision_revise(self, a):
        """A new version of a card: after the founder's Change, or because the Chief of Staff updated it. The earlier
        version can no longer be decided."""
        d = self.load_decision(a.id)
        if d['state'] not in ('waiting', 'change_requested', 'failed'):
            raise Gate(f"{d['id']} is {d['state'].replace('_', ' ')}: it cannot be revised now.")
        cur = self.d_current(d)
        retired_service_check(a.title, a.detail, a.on_confirm)
        n = cur['v'] + 1
        plan = json.loads(json.dumps(cur['plan']))
        if plan['kind'] == 'install':
            given = {}
            for x in getattr(a, 'install', None) or []:
                rel, sep, src = x.partition('=')
                if not sep:
                    raise Gate('--install takes TARGET=SOURCE')
                given[rel.strip()] = src.strip()
            pairs, before = [], {}
            for f in plan['files']:
                pairs.append((f['target'], given.pop(f['target'], self.p(f['staged']))))
                before[f['target']] = f['before_sha']
            pairs += list(given.items())
            plan['files'] = self.stage_files(d['id'], n, pairs, before)
        elif getattr(a, 'install', None):
            raise Gate(f"{d['id']} prepares no documents: a revision cannot add some.")
        if plan['kind'] == 'agent' and (getattr(a, 'agent_prompt', None) or '').strip():
            plan['prompt'] = a.agent_prompt.strip()
        if plan['kind'] == 'task' and (getattr(a, 'task_title', None) or '').strip():
            plan['title'] = a.task_title.strip()
        if a.doc and (os.path.normpath(a.doc) != a.doc or a.doc.startswith(('/', '..')) or not os.path.exists(self.p(a.doc))):
            raise Gate(f'{a.doc}: no such document in the HQ.')
        v = {'v': n, 'at': now(), 'title': (a.title or cur['title']).strip(), 'detail': (cur['detail'] if a.detail is None else a.detail).strip(),
             'on_confirm': (a.on_confirm or cur['on_confirm']).strip(), 'doc': cur.get('doc') if a.doc is None else (a.doc or None),
             'plan': plan, 'note': (a.note or 'Revised').strip(),
             'asked': (d.get('decision') or {}).get('words') if d['state'] == 'change_requested' else None}
        brief = self.brief_from_args(a, cur.get('brief'))
        if brief:
            v['brief'] = brief
        v['fingerprint'] = self.d_fingerprint(v)
        if v['fingerprint'] == cur['fingerprint']:
            shutil.rmtree(os.path.join(self.decisions, d['id'], f'v{n}'), ignore_errors=True)
            raise Gate(f"{d['id']}: nothing changed, so no new version.")
        v['code'] = self.code(v['fingerprint'])
        d['versions'].append(v)
        d['state'], d['state_why'], d['decision'], d['result'] = 'waiting', f'Version {n} is waiting for you.', None, None
        d['history'].append({'at': v['at'], 'event': 'revised', 'from_v': cur['v'], 'to_v': n, 'note': v['note']})
        self.audit(self.role(a.by)['id'] if a.by != 'followthrough' else 'followthrough', 'decision_revise', d['id'],
                   {'from_v': cur['v'], 'to_v': n, 'old_code': cur['code'], 'new_code': v['code'], 'note': v['note']})
        self.save_decision(d)
        return d

    def install_problems(self, plan):
        out = []
        for f in plan.get('files', []):
            st = self.p(f['staged'])
            if os.path.islink(st) or not os.path.isfile(st) or self.file_sha(st) != f['after_sha']:
                out.append(f"the prepared copy of {f['target']} is missing or was altered")
                continue
            full = self.p(f['target'])
            cur = self.file_sha(full) if os.path.isfile(full) else None
            if cur != f['before_sha']:
                out.append(f"{f['target']} changed after this card was prepared")
        return out

    def brief_from_args(self, a, base=None):
        """The Decision Centre's fields from the command line (Fri Dec 18, 2026). A revision keeps what it does not change;
        an empty value removes a field."""
        b = dict(base or {})
        for k in self.D_BRIEF:
            x = getattr(a, k, None)
            if x is None:
                continue
            x = str(x).strip()
            if len(x) > 1500:
                raise Gate(f'--{k} is at most 1,500 characters.')
            if x:
                b[k] = x
            else:
                b.pop(k, None)
        if getattr(a, 'urgency', None):
            if a.urgency not in self.D_URGENCY:
                raise Gate('--urgency is immediate, soon or can_wait.')
            b['urgency'] = a.urgency
        if getattr(a, 'action_owner', None):
            b['action_owner'] = self.role(a.action_owner)['id']
        if getattr(a, 'action_due', None):
            if not re.match(r'^\d{4}-\d{2}-\d{2}$', a.action_due):
                raise Gate('--action-due takes a date like 2027-01-08')
            b['action_due'] = a.action_due
        if getattr(a, 'action_outcome', None):
            t = ' '.join(a.action_outcome.split())
            if len(t) > 300:
                raise Gate('--action-outcome is at most 300 characters.')
            b['action_outcome'] = t
        return b

    def agenda_queue_path(self):
        return os.path.join(self.boardroom, 'agenda_queue.json')

    def agenda_queue(self):
        return self.load(self.agenda_queue_path(), {'format': 'autonuity.boardroom.agenda_queue.v1', 'items': []})

    def decision_defer(self, a):
        """Only the HQ app (Fri Dec 18, 2026): the founder's Defer on a waiting card. It decides nothing; the card waits until the
        date, then comes back with the others. The pre-action check refuses this from every Claude session."""
        d = self.load_decision(a.id)
        if d['state'] != 'waiting':
            raise Gate(f"{d['id']} is not waiting for you (it is {d['state'].replace('_', ' ')}). Nothing was recorded.")
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', str(a.until or '')):
            raise Gate('Defer takes a date like 2026-12-21.')
        until, today = datetime.date.fromisoformat(a.until), datetime.datetime.now(TZ).date()
        if not today < until <= today + datetime.timedelta(days=60):
            raise Gate('Defer to a date from tomorrow to 60 days ahead.')
        cur = self.d_current(d)
        at = now()
        d['deferred'] = {'until': a.until, 'at': at, 'v': cur['v']}
        d['history'].append({'at': at, 'event': 'deferred', 'until': a.until, 'v': cur['v']})
        self.audit('founder', 'decision_deferred', d['id'], {'until': a.until, 'v': cur['v'], 'via': 'HQ app'})
        self.save_decision(d)
        return d

    def decision_discuss(self, a):
        """Only the HQ app (Fri Dec 18, 2026): the founder's Discuss in Boardroom. It decides nothing: the card goes on the agenda
        of the next meeting called, and stays waiting for the founder's own press."""
        d = self.load_decision(a.id)
        if d['state'] not in ('waiting', 'change_requested'):
            raise Gate(f"{d['id']} is {d['state'].replace('_', ' ')}: there is nothing left to discuss. Nothing was recorded.")
        q = self.agenda_queue()
        if any(x['ref'] == d['id'] and not x.get('meeting') for x in q['items']):
            raise Gate(f"{d['id']} is already on the agenda for the next Boardroom meeting.")
        cur = self.d_current(d)
        at = now()
        q['items'].append({'ref': d['id'], 'title': cur['title'][:160], 'at': at, 'by': 'founder', 'meeting': None})
        os.makedirs(self.boardroom, exist_ok=True)
        self.save(self.agenda_queue_path(), q)
        d['discuss'] = {'at': at, 'v': cur['v'], 'meeting': None}
        d['history'].append({'at': at, 'event': 'discuss', 'v': cur['v']})
        self.audit('founder', 'decision_discuss', d['id'], {'v': cur['v'], 'via': 'HQ app'})
        self.save_decision(d)
        return d

    def decision_record(self, a):
        """The founder's press in the HQ app: Confirm, Not confirm or Change, on the card's exact version."""
        d = self.load_decision(a.id)
        if a.choice not in self.D_CHOICES:
            raise Gate('The choice is confirm, not_confirm or change.')
        cur = self.d_current(d)
        if d['state'] != 'waiting':
            raise Gate(f"{d['id']} is not waiting for you (it is {d['state'].replace('_', ' ')}). Nothing was recorded.")
        if str(a.v) != str(cur['v']) or str(a.code or '').upper() != cur['code']:
            raise Gate(f"{d['id']}: you pressed version {a.v} ({a.code}), and the card is now version {cur['v']} ({cur['code']}). "
                       'An earlier version cannot be decided. Nothing was recorded.')
        if self.d_fingerprint(cur) != cur['fingerprint']:
            raise Gate(f"{d['id']}: the card was changed outside HQ's own tools. Nothing was recorded.")
        words = (a.words or '').strip()
        if a.choice == 'change' and not words:
            raise Gate('Say what you would like changed.')
        if len(words) > 4000:
            raise Gate('Please keep it under 4,000 characters.')
        if a.choice == 'confirm' and cur['plan']['kind'] == 'install':
            probs = self.install_problems(cur['plan'])
            if probs:
                d['state'], d['state_why'] = 'failed', f"Out of date: {probs[0]}. Your Chief of Staff is preparing a new version."
                d['history'].append({'at': now(), 'event': 'out_of_date', 'v': cur['v'], 'why': probs})
                self.audit('gate', 'decision_out_of_date', d['id'], {'v': cur['v'], 'code': cur['code'], 'why': probs})
                self.save_decision(d)
                self.task_add(argparse.Namespace(title=f"Prepare a new version of {d['id']} ({cur['title'][:90]}): {probs[0]}", owner='cos',
                                                 source_of='gate', source=f"{d['id']} v{cur['v']} · your Confirm found it out of date",
                                                 due=None, links=[self.rel(self.decision_path(d['id']))], handoff_to=None))
                raise Gate(f"{d['id']} is out of date: {probs[0]}. Nothing was installed or recorded.")
        rec = {'v': cur['v'], 'code': cur['code'], 'fingerprint': cur['fingerprint'], 'choice': a.choice,
               'words': words or ('Confirmed in HQ' if a.choice == 'confirm' else 'Not confirmed in HQ'),
               'at': now(), 'via': 'HQ app' if not self.test else 'HQ app (test copy)'}
        # The audit entry comes first: a decision counts only once the gate has recorded it there.
        self.audit('founder', f'decision_{a.choice}', d['id'], {k: rec[k] for k in ('v', 'code', 'words', 'via')})
        d['decision'] = rec
        d['decisions'].append(rec)
        d['state'] = {'confirm': 'confirmed', 'not_confirm': 'not_confirmed', 'change': 'change_requested'}[a.choice]
        d['state_why'] = {'confirm': 'Confirmed by you. Your team is carrying it out.',
                          'not_confirm': 'Not confirmed by you. Nothing will be done.',
                          'change': 'You asked for a change. Your Chief of Staff is revising it.'}[a.choice]
        d['history'].append({'at': rec['at'], 'event': a.choice, 'v': cur['v'], 'words': rec['words']})
        self.save_decision(d)
        return d

    def d_confirm_audited(self, d):
        dec, cur = d.get('decision') or {}, self.d_current(d)
        if dec.get('choice') != 'confirm' or dec.get('v') != cur['v'] or dec.get('fingerprint') != cur['fingerprint']:
            return False
        ok, _, _ = self.verify_audit()
        if not ok:
            return False
        with open(self.audit_path, encoding='utf-8') as fh:
            for line in fh:
                if not line.strip():
                    continue
                e = json.loads(line)
                if (e.get('actor') == 'founder' and e.get('event') == 'decision_confirm' and e.get('ref') == d['id']
                        and e['detail'].get('v') == cur['v'] and e['detail'].get('code') == cur['code']):
                    return True
        return False

    def decision_install(self, a):
        """After the founder's Confirm: install exactly the prepared documents, keeping the earlier copies."""
        d = self.load_decision(a.id)
        cur = self.d_current(d)
        if d['state'] not in ('confirmed', 'working') or not self.d_confirm_audited(d):
            raise Gate(f"{d['id']}: there is no Confirm from you, in the audit, on this exact version. Nothing was installed.")
        if cur['plan']['kind'] != 'install':
            raise Gate(f"{d['id']} prepares no documents to install.")
        for f in cur['plan']['files']:
            self.install_target(f['target'])
        probs = self.install_problems(cur['plan'])
        if probs:
            raise Gate(f"{d['id']}: nothing was installed, because {probs[0]}.")
        stamp = datetime.datetime.now(TZ).strftime('%Y-%m-%d_%H%M')
        done = []
        for f in cur['plan']['files']:
            full, st = self.p(f['target']), self.p(f['staged'])
            kept, mode = None, 0o600
            if os.path.exists(full):
                mode = stat.S_IMODE(os.stat(full).st_mode)
                pdir = os.path.join(os.path.dirname(full), 'Previous')
                if not os.path.isdir(pdir):
                    os.makedirs(pdir, exist_ok=True)
                    os.chmod(pdir, 0o700)
                stem, ext = os.path.splitext(os.path.basename(full))
                kept, i = os.path.join(pdir, f'{stem}_{stamp}{ext}'), 2
                while os.path.exists(kept):
                    kept, i = os.path.join(pdir, f'{stem}_{stamp}_{i}{ext}'), i + 1
                shutil.copy2(full, kept)
                os.chmod(kept, 0o400)
            shutil.copyfile(st, full + '.tmp~')
            os.chmod(full + '.tmp~', mode or 0o600)
            os.replace(full + '.tmp~', full)
            if self.file_sha(full) != f['after_sha']:
                raise Gate(f"{f['target']}: the installed copy does not match the prepared one. Check it before anything else.")
            done.append({'target': f['target'], 'kept': self.rel(kept) if kept else None, 'sha256': f['after_sha']})
        at = now()
        d['installed'] = {'at': at, 'v': cur['v'], 'files': done}
        d['history'].append({'at': at, 'event': 'installed', 'v': cur['v'], 'files': [x['target'] for x in done]})
        self.audit('followthrough', 'decision_install', d['id'], {'v': cur['v'], 'code': cur['code'], 'files': done})
        self.save_decision(d)
        return d, done

    def decision_mark(self, a):
        """The follow-through (or the Chief of Staff) reports progress: working, done or failed."""
        d = self.load_decision(a.id)
        allowed = {'working': ('confirmed', 'not_confirmed', 'change_requested'),
                   'done': ('confirmed', 'not_confirmed', 'working'),
                   'failed': ('confirmed', 'not_confirmed', 'change_requested', 'working')}
        if a.state not in allowed or d['state'] not in allowed[a.state]:
            raise Gate(f"{d['id']} is {d['state'].replace('_', ' ')}: it cannot be marked {a.state}.")
        if a.state == 'done' and (d.get('decision') or {}).get('choice') == 'change':
            raise Gate('A change request ends in a new version, not in done.')
        if a.state == 'done' and (d.get('decision') or {}).get('choice') == 'confirm' and self.d_current(d)['plan']['kind'] == 'install' \
                and (d.get('installed') or {}).get('v') != self.d_current(d)['v']:
            raise Gate(f"{d['id']}: its documents are not installed yet, so it is not done.")
        at = now()
        d['state'] = a.state
        if a.result:
            d['state_why'] = a.result
        if a.state in ('done', 'failed'):
            d['result'] = {'at': at, 'ok': a.state == 'done', 'text': a.result or '', 'doc': a.doc}
        d['history'].append({'at': at, 'event': a.state, 'text': a.result})
        self.audit('followthrough' if a.by == 'followthrough' else self.role(a.by)['id'], f'decision_{a.state}', d['id'], {'text': a.result, 'doc': a.doc})
        self.save_decision(d)
        return d

    def decision_withdraw(self, a):
        d = self.load_decision(a.id)
        if d['state'] not in ('waiting', 'failed', 'change_requested'):
            raise Gate(f"{d['id']} is {d['state'].replace('_', ' ')}: it cannot be withdrawn.")
        d['state'], d['state_why'] = 'withdrawn', a.why
        d['history'].append({'at': now(), 'event': 'withdrawn', 'why': a.why})
        self.audit('cos', 'decision_withdraw', d['id'], {'why': a.why})
        self.save_decision(d)
        return d

    def text_diff(self, old_path, new_path, limit=70):
        """Changed lines, for the card: [['-', old], ['+', new], ['@', '…']]."""
        def lines(p):
            if not p or not os.path.isfile(p):
                return []
            with open(p, encoding='utf-8', errors='replace') as fh:
                return fh.read().splitlines()
        out = []
        for ln in difflib.unified_diff(lines(old_path), lines(new_path), lineterm='', n=0):
            if ln.startswith(('---', '+++')):
                continue
            op = '@' if ln.startswith('@@') else ln[:1]
            text = '…' if op == '@' else ln[1:]
            out.append([op, text[:1200] + ('…' if len(text) > 1200 else '')])
            if len(out) >= limit:
                out.append(['@', 'More changes are in the prepared copy.'])
                break
        return out

    def d_view(self, d):
        cur = self.d_current(d)
        plan = cur['plan']
        files = []
        for f in plan.get('files', []):
            x = {'target': f['target'], 'staged': f['staged'], 'new': f['before_sha'] is None}
            if f['target'].lower().endswith(self.TEXT_EXT):
                x['diff'] = self.text_diff(self.p(f['target']) if f['before_sha'] else None, self.p(f['staged']))
            files.append(x)
        changes = None
        if len(d['versions']) > 1:
            pv = d['versions'][-2]
            prev_files = {f['target']: f for f in pv['plan'].get('files', [])}
            changes = {'from_v': pv['v'], 'from_code': pv['code'], 'note': cur.get('note'), 'asked': cur.get('asked'),
                       'fields': {k: {'before': pv.get(k), 'after': cur.get(k)} for k in ('title', 'detail', 'on_confirm') if pv.get(k) != cur.get(k)}
                       | {k: {'before': (pv.get('brief') or {}).get(k), 'after': (cur.get('brief') or {}).get(k)}
                          for k in self.D_BRIEF + ('urgency', 'action_owner', 'action_due', 'action_outcome')
                          if (pv.get('brief') or {}).get(k) != (cur.get('brief') or {}).get(k)},
                       'files': [{'target': f['target'], 'diff': self.text_diff(self.p(prev_files[f['target']]['staged']), self.p(f['staged']))}
                                 for f in plan.get('files', []) if f['target'] in prev_files and f['target'].lower().endswith(self.TEXT_EXT)
                                 and prev_files[f['target']]['after_sha'] != f['after_sha']]}
        extra = {}
        if plan['kind'] == 'agent':
            extra['agent'] = plan['agent']
            extra['agent_name'] = self.who(plan['agent'])
        if plan['kind'] == 'task':
            extra['owner'] = plan['owner']
            extra['owner_name'] = self.who(plan['owner'])
        return {'id': d['id'], 'by': d['by'], 'by_name': self.who(d['by']), 'title': cur['title'], 'detail': cur['detail'],
                'on_confirm': cur['on_confirm'], 'doc': cur.get('doc'), 'kind': plan['kind'], 'files': files,
                'build': plan.get('build'), 'v': cur['v'], 'code': cur['code'], 'state': d['state'], 'state_why': d.get('state_why'),
                'decision': d.get('decision'), 'result': d.get('result'), 'installed': d.get('installed'),
                'created': d['created'], 'updated': d.get('updated'), 'due': d.get('due'), 'thread': d.get('thread'),
                'versions': len(d['versions']), 'changes': changes, 'test': d.get('test'),
                'brief': cur.get('brief') or {}, 'deferred': d.get('deferred'), 'discuss': d.get('discuss'),
                'action_owner_name': self.who((cur.get('brief') or {}).get('action_owner')) if (cur.get('brief') or {}).get('action_owner') else None,
                'history': d.get('history', [])[-12:]} | extra

    # ---------- feed for the HQ page ----------
    def earlier_version(self, item, x):
        """An earlier version as the page shows it, for comparison only (since Tue Dec 15, 2026, first-use check C3): its
        text, recipient, cost and scope. It cannot be approved: an approval names the current version's code."""
        try:
            t = self.draft_text(item, x)
        except OSError:
            t = None
        return {'v': x['v'], 'code': x['code'], 'created': x.get('created'), 'note': x.get('note'),
                'draft_path': self.rel(os.path.join(self.queue, item['id'], x['draft'])),
                'draft': None if t is None else t[:2400] + ('…' if len(t) > 2400 else ''),
                'altered': t is not None and self.sha_text(t) != x.get('draft_sha'),
                'destination': x.get('destination'), 'cost': x.get('cost'), 'scope': x.get('scope')}

    # ---------- Drafts (Thu Dec 17, 2026) ----------
    # In the founder's words: “create a dedicated Drafts section in the main AUTONUITY HQ sidebar.” … “All team members must
    # automatically save their existing and future drafts here, organized under the appropriate category.” … “Nothing should
    # be published or sent externally without my explicit approval.”
    # The register is 13_Human_Approval_Centre/Drafts/drafts.json. Every version of a draft is kept there as a read-only copy
    # (DR-####/v1.md, v2.md …); the draft's own file stays where its team keeps it, untouched, and a change to that file
    # becomes the next version by itself (draft-scan, which every render runs). Only the founder's press in the HQ app
    # approves a draft, asks for revisions or archives it (draft-record), and only the app files the founder's own edit
    # (draft-edit): the pre-action check refuses both from any Claude session. Approving a draft sends nothing.
    DRAFT_CATS = (('email', 'Email Drafts'), ('phone', 'Phone Script Drafts'), ('research', 'Research & Report Drafts — for our website'),
                  ('news', 'News Article Drafts'), ('social', 'Social Media Drafts'), ('sponsorship', 'Sponsorship & Proposal Drafts'),
                  ('marketing', 'Marketing & Advertising Drafts'), ('website', 'Website Content Drafts'),
                  ('workshop', 'Educational Material Drafts'), ('other', 'Other Drafts'))
    DRAFT_STATES = (('in_progress', 'In Progress', '🟡'), ('ready', 'Ready for Review', '🔵'), ('approved', 'Approved', '🟢'),
                    ('revisions', 'Revisions Requested', '🟠'), ('archived', 'Archived', '⚪'))
    DRAFT_TEXT = ('.md', '.txt', '.html', '.csv')
    DRAFT_FILES = DRAFT_TEXT + ('.pdf', '.docx', '.rtf', '.pptx', '.xlsx', '.png', '.jpg', '.jpeg')
    DRAFT_MAX = 25 * 1024 * 1024
    # Where the automatic scan looks for new drafts: a file whose name says draft, or any file in a folder named Drafts.
    DRAFT_SCAN_ROOTS = ('01_Company_Brain', '03_Research_and_Innovation', '04_Technology_and_Product', '06_Media_and_Marketing',
                        '08_Partnerships_and_Sponsorships', '09_Revenue_and_Sales', '11_Finance_and_Operations',
                        '12_Ethics_and_Governance', '15_Academy_North_Star')
    DRAFT_SKIP_DIRS = {'Previous', 'Evidence_Copies', 'Export', 'build', 'node_modules', '.git', 'Archive', 'Test_Sandbox'}
    DRAFT_GUESS = (('phone', ('phone', 'call_script', 'calling_script', 'voicemail')), ('social', ('social', 'linkedin', 'instagram', 'facebook', 'post_')),
                   ('news', ('news', 'article', 'press_release', 'op-ed', 'oped')), ('email', ('email', 'e-mail', 'invitation', 'letter', 'outreach')),
                   ('sponsorship', ('sponsor', 'proposal', 'partnership')), ('website', ('website', 'web_', 'landing', 'webpage', 'page_copy')),
                   ('marketing', ('marketing', 'campaign', 'advert', 'brochure', 'flyer')),
                   ('workshop', ('workshop', 'lesson', 'curriculum', 'course', 'workbook', 'module', 'certificate')),
                   ('research', ('research', 'report', 'white_paper', 'whitepaper', 'brief')))

    def drafts_path(self):
        return os.path.join(self.drafts_dir, 'drafts.json')

    def drafts(self):
        return self.load(self.drafts_path(), {'version': 1, 'items': []})

    def save_drafts(self, reg):
        if not os.path.isdir(self.drafts_dir):
            os.makedirs(self.drafts_dir, exist_ok=True)
            os.chmod(self.drafts_dir, 0o700)
        self.save(self.drafts_path(), reg)

    @staticmethod
    def draft_find(reg, did):
        for x in reg['items']:
            if x['id'] == did:
                return x
        raise Gate(f'There is no draft {did}.')

    @staticmethod
    def sha_file(path):
        h = hashlib.sha256()
        with open(path, 'rb') as fh:
            for chunk in iter(lambda: fh.read(1 << 16), b''):
                h.update(chunk)
        return h.hexdigest()

    def draft_code(self, did, v, sha):
        return self.code(hashlib.sha256(f'{did}|v{v}|{sha}'.encode()).hexdigest())

    def draft_cat(self, cat):
        keys = [k for k, _ in self.DRAFT_CATS]
        c = str(cat or '').strip().lower()
        for k, label in self.DRAFT_CATS:
            if c in (k, label.lower(), label.lower().split(' — ')[0]):
                return k
        raise Gate(f"The category is one of: {', '.join(keys)}.")

    def draft_author(self, who):
        if str(who or '').strip().lower() in ('founder', 'mikylah', 'mikylah'):
            return 'founder'
        r = self.role(who)
        if r.get('house') or not r.get('agent') and r['id'] != 'cos':
            raise Gate(f"{r.get('title')} has no agent, so it writes no drafts.")
        return r['id']

    def draft_source(self, path):
        """(the file's real path, its path inside the HQ or None). Refuses what is no live draft."""
        real = os.path.realpath(path)
        if not os.path.isfile(real):
            raise Gate(f'There is no file at {path}.')
        ext = os.path.splitext(real)[1].lower()
        if ext not in self.DRAFT_FILES:
            raise Gate(f"A draft is one of these kinds of file: {' '.join(self.DRAFT_FILES)}.")
        if os.path.getsize(real) > self.DRAFT_MAX:
            raise Gate('A draft file must be under 25 MB.')
        if not real.startswith(self.root + os.sep):
            return real, None
        rel = self.rel(real)
        parts = rel.split(os.sep)
        if real.startswith(self.drafts_dir + os.sep):
            raise Gate("That file is one of the Drafts register's own versions, not a team member's draft.")
        if set(parts[:-1]) & {'Previous', 'Evidence_Copies'} or parts[0] in ('99_Archive', '07_Global_Summit', 'Interface', '10_IP_Vault'):
            raise Gate(f'{rel} is history or an HQ page file, not a live draft.')
        return real, rel

    def draft_store(self, d, src, v, by, note):
        """Keeps version v of draft d as a read-only copy in the register's folder."""
        folder = os.path.join(self.drafts_dir, d['id'])
        if not os.path.isdir(folder):
            os.makedirs(folder, exist_ok=True)
            os.chmod(folder, 0o700)
        ext = os.path.splitext(src)[1].lower() or '.md'
        dst = os.path.join(folder, f'v{v}{ext}')
        if os.path.exists(dst):
            raise Gate(f"{d['id']} already has a version {v}.")
        shutil.copyfile(src, dst)
        os.chmod(dst, 0o400)
        sha = self.sha_file(dst)
        rec = {'v': v, 'file': self.rel(dst), 'sha': sha, 'bytes': os.path.getsize(dst), 'at': now(), 'by': by, 'note': note,
               'code': self.draft_code(d['id'], v, sha)}
        d['versions'].append(rec)
        d['updated'] = rec['at']
        return rec

    @staticmethod
    def file_dates(path):
        st = os.stat(path)
        born = getattr(st, 'st_birthtime', None) or st.st_mtime
        f = lambda t: datetime.datetime.fromtimestamp(t, TZ).isoformat(timespec='seconds')
        return f(min(born, st.st_mtime)), f(st.st_mtime)

    def draft_links(self, links):
        out = []
        for x in links or []:
            x = str(x).strip()
            if not x:
                continue
            if not (re.match(r'^(TH|T|D|AQ|DR|MT|CP)-\d{4}$', x) or (not x.startswith('/') and '..' not in x.split('/') and os.path.exists(self.p(x)))):
                raise Gate(f'A link is a conversation, task, card, draft, meeting or prospect id (TH-, T-, D-, AQ-, DR-, MT-, CP-) or a file inside the HQ: {x}')
            if x not in out:
                out.append(x)
        return out

    def draft_add(self, a):
        reg = self.drafts()
        real, rel = self.draft_source(a.file)
        if rel and any(x.get('source') == rel for x in reg['items']):
            raise Gate(f"{rel} is already in Drafts as {next(x['id'] for x in reg['items'] if x.get('source') == rel)}.")
        status = a.status or 'in_progress'
        if status == 'revisions':
            raise Gate('Only your press in HQ asks for revisions.')
        if status not in ('in_progress', 'ready', 'approved', 'archived'):
            raise Gate('The status is in_progress, ready or archived.')
        approval = None
        if status == 'approved':
            # Only an approval the founder already gave in their own words, before Drafts existed, with where it is recorded.
            if not (a.approved_words and a.approved_at and a.approved_source):
                raise Gate("A draft is approved only by your press in HQ, or, for a draft you approved before Drafts existed, "
                           "with your exact words, when, and the record that quotes them (--approved-words, --approved-at, --approved-source).")
            approval = {'v': 1, 'at': a.approved_at, 'words': a.approved_words[:600], 'via': 'your earlier words, recorded before Drafts existed',
                        'source': a.approved_source}
        nums = [int(x['id'][3:]) for x in reg['items']]
        did = f'DR-{(max(nums) + 1 if nums else 1):04d}'
        title = ' '.join(str(a.title or '').split())[:160]
        if not title:
            raise Gate('A draft needs a title.')
        created, updated = self.file_dates(real)
        d = {'id': did, 'title': title, 'category': self.draft_cat(a.category), 'author': self.draft_author(a.author),
             'created': a.created or created, 'updated': updated, 'status': status, 'status_why': (a.why or '').strip()[:600],
             'source': rel, 'source_sha': None, 'versions': [], 'links': self.draft_links(a.links), 'approval': approval,
             'approvals': [approval] if approval else [], 'revisions': [], 'history': [], 'auto': bool(getattr(a, 'auto', False)),
             'test': self.test}
        rec = self.draft_store(d, real, 1, d['author'], (a.note or ('Saved in Drafts from ' + rel if rel else 'Saved in Drafts')).strip()[:300])
        d['updated'] = updated
        if rel:
            d['source_sha'] = rec['sha']
        if approval:
            approval |= {'code': rec['code'], 'sha': rec['sha']}
        d['history'].append({'at': rec['at'], 'event': 'added', 'v': 1, 'by': a.by or 'cos', 'status': status})
        self.audit(a.by or 'cos', 'draft_added', did, {'title': title, 'category': d['category'], 'status': status, 'source': rel,
                                                       'sha': rec['sha'], 'earlier_approval': approval})
        reg['items'].append(d)
        self.save_drafts(reg)
        return d

    def draft_revise(self, a):
        """A team member's new version of a draft (their own words), from a file."""
        reg = self.drafts()
        d = self.draft_find(reg, a.id)
        real, rel = self.draft_source(a.file)
        cur = d['versions'][-1]
        if self.sha_file(real) == cur['sha']:
            raise Gate(f"{d['id']}: that file is the same as version {cur['v']}, so nothing changed.")
        by = self.draft_author(a.by)
        if by == 'founder':
            raise Gate("Your own edit is filed only by the HQ app's Save.")
        rec = self.draft_store(d, real, cur['v'] + 1, by, (a.note or 'Revised').strip()[:300])
        if rel and rel == d.get('source'):
            d['source_sha'] = rec['sha']
        was = d['status']
        d['status'] = 'ready' if a.ready else 'in_progress'
        d['status_why'] = (a.why or ('Revised and ready for your review.' if a.ready else 'Revised; still being worked on.')).strip()[:600]
        if d.get('approval'):
            d['status_why'] = f"Changed after your approval of version {d['approval']['v']}: approve again when you're happy. " + d['status_why']
            d['approval'] = None
        d['history'].append({'at': rec['at'], 'event': 'revised', 'v': rec['v'], 'by': by, 'was': was, 'status': d['status']})
        self.audit(by, 'draft_revised', d['id'], {'v': rec['v'], 'sha': rec['sha'], 'code': rec['code'], 'status': d['status']})
        self.save_drafts(reg)
        return d

    def draft_set(self, a):
        """The team's changes that are not a decision: status in progress, ready or archived; title, category, links."""
        reg = self.drafts()
        d = self.draft_find(reg, a.id)
        changed = []
        if a.status:
            if a.status in ('approved', 'revisions'):
                raise Gate('Only your press in HQ approves a draft or asks for revisions.')
            if a.status not in ('in_progress', 'ready', 'archived'):
                raise Gate('The status is in_progress, ready or archived.')
            if d['status'] == 'approved' and a.status != 'archived':
                raise Gate(f"{d['id']} is approved by you: it changes only with a new version (draft-revise) or archived.")
            d['status'] = a.status
            d['status_why'] = (a.why or '').strip()[:600]
            changed.append('status')
        if a.title:
            d['title'] = ' '.join(a.title.split())[:160]
            changed.append('title')
        if a.category:
            d['category'] = self.draft_cat(a.category)
            changed.append('category')
        if a.links:
            d['links'] = self.draft_links(d['links'] + a.links)
            changed.append('links')
        if not changed:
            raise Gate('Nothing to change: give --status, --title, --category or --links.')
        d['history'].append({'at': now(), 'event': 'set', 'by': a.by or 'cos', 'changed': changed, 'status': d['status']})
        self.audit(a.by or 'cos', 'draft_set', d['id'], {'changed': changed, 'status': d['status']})
        self.save_drafts(reg)
        return d

    def draft_remove(self, a):
        """Fri Dec 18, 2026 (the founder: “Anything in HQ that is archived or no longer useful or relevant in HQ due to the
        direction change, simple remove it”): takes drafts out of the register and moves their version copies to a folder
        outside the HQ, so nothing is destroyed. A draft you approved is never removed this way."""
        dest = os.path.realpath(os.path.expanduser(a.to))
        home = os.path.realpath(self.root)
        if dest == home or dest.startswith(home + os.sep):
            raise Gate('Removed drafts go to a folder outside the HQ, so they leave it.')
        if not (a.why or '').strip():
            raise Gate('Say why the drafts are removed (--why).')
        reg = self.drafts()
        found = [self.draft_find(reg, i) for i in a.ids]
        for d in found:
            if d['status'] == 'approved':
                raise Gate(f"{d['id']} is approved by you: it is not removed this way. Nothing was removed.")
        out = os.path.join(dest, '13_Human_Approval_Centre', 'Drafts')
        os.makedirs(out, exist_ok=True)
        gone = {d['id'] for d in found}
        with open(os.path.join(out, 'removed_drafts.jsonl'), 'a', encoding='utf-8') as fh:
            for d in found:
                fh.write(json.dumps(dict(d, removed={'at': now(), 'by': a.by or 'cos', 'why': a.why.strip()[:600]}), ensure_ascii=False) + '\n')
        reg['items'] = [x for x in reg['items'] if x['id'] not in gone]
        self.save_drafts(reg)
        for d in found:
            src = os.path.join(self.drafts_dir, d['id'])
            if os.path.isdir(src):
                shutil.move(src, os.path.join(out, d['id']))
            self.audit(a.by or 'cos', 'draft_removed', d['id'], {'why': a.why.strip()[:300], 'moved_to': 'outside the HQ'})
        return sorted(gone)

    def draft_current_ok(self, d, v, code):
        cur = d['versions'][-1]
        if str(v) != str(cur['v']) or str(code or '').upper() != cur['code']:
            raise Gate(f"{d['id']}: you pressed version {v} ({code}), and the draft is now version {cur['v']} ({cur['code']}). "
                       'An earlier version cannot be decided or edited. Nothing was recorded.')
        if not os.path.isfile(self.p(cur['file'])) or self.sha_file(self.p(cur['file'])) != cur['sha']:
            raise Gate(f"{d['id']}: its version {cur['v']} was changed outside HQ's own tools. Nothing was recorded.")
        return cur

    def draft_record(self, a):
        """The founder's press in the HQ app on a draft's exact version: Approve, Request revisions or Archive."""
        reg = self.drafts()
        d = self.draft_find(reg, a.id)
        if a.choice not in ('confirm', 'change', 'not_confirm'):
            raise Gate('The choice is confirm (Approve), change (Request revisions) or not_confirm (Archive).')
        cur = self.draft_current_ok(d, a.v, a.code)
        words = (a.words or '').strip()
        if a.choice == 'change' and not words:
            raise Gate('Say what you would like revised.')
        if len(words) > 4000:
            raise Gate('Please keep it under 4,000 characters.')
        via = 'HQ app' if not self.test else 'HQ app (test copy)'
        rec = {'v': cur['v'], 'code': cur['code'], 'sha': cur['sha'], 'at': now(), 'via': via,
               'words': words or {'confirm': 'Approved in HQ', 'not_confirm': 'Archived in HQ'}.get(a.choice, '')}
        event = {'confirm': 'draft_approve', 'change': 'draft_revisions', 'not_confirm': 'draft_archive'}[a.choice]
        # The audit entry comes first: a press counts only once the gate has recorded it there.
        self.audit('founder', event, d['id'], {k: rec[k] for k in ('v', 'code', 'words', 'via')})
        day = local_day(rec['at'])
        task = None
        if a.choice == 'confirm':
            d['status'], d['approval'] = 'approved', rec
            d['approvals'].append(rec)
            d['status_why'] = (f"Approved by you on {day} (version {cur['v']}). Approving sends nothing: "
                               'sending or publishing is still your own step, or a card in Approvals.')
        elif a.choice == 'change':
            d['status'], d['approval'] = 'revisions', None
            d['revisions'].append(rec)
            d['status_why'] = f"You asked for revisions on {day} (version {cur['v']}): {words[:400]}"
            owner = d['author'] if d['author'] not in ('founder',) else 'cos'
            try:
                self.role(owner)
            except Gate:
                owner = 'cos'
            task = self.task_add(argparse.Namespace(
                title=f"Revise {d['id']} ({d['title'][:80]}) as the founder asked: {words[:300]}", owner=owner, source_of='founder',
                source=f"{d['id']} v{cur['v']} · Request revisions, pressed in HQ", due=None,
                links=[x for x in (cur['file'], d.get('source')) if x], handoff_to='cos'))
        else:
            d['status'], d['approval'] = 'archived', None
            d['status_why'] = f"Archived by you on {day} (version {cur['v']})."
        d['history'].append({'at': rec['at'], 'event': event, 'v': cur['v'], 'by': 'founder', 'words': rec['words'],
                             'task': task['id'] if task else None})
        self.save_drafts(reg)
        return d, task

    def draft_edit(self, a):
        """The founder's own edit, filed by the HQ app's Save: the next version, by the founder."""
        reg = self.drafts()
        d = self.draft_find(reg, a.id)
        cur = self.draft_current_ok(d, a.v, a.code)
        ext = os.path.splitext(cur['file'])[1].lower()
        if ext not in self.DRAFT_TEXT:
            raise Gate(f"{d['id']} is a {ext.lstrip('.').upper()} file: only text drafts can be edited in HQ.")
        src = os.path.realpath(a.text_file)
        if not os.path.isfile(src) or os.path.getsize(src) > 2 * 1024 * 1024:
            raise Gate('The edited text could not be read (it must be under 2 MB).')
        with open(src, encoding='utf-8') as fh:
            text = fh.read()
        if '\0' in text:
            raise Gate('The edited text could not be read.')
        with open(self.p(cur['file']), encoding='utf-8', errors='replace') as fh:
            if fh.read() == text:
                raise Gate('Nothing changed, so no new version was saved.')
        tmp = os.path.join(self.drafts_dir, d['id'], f'.edit{ext}')
        self.write_text(tmp, text)
        try:
            rec = self.draft_store(d, tmp, cur['v'] + 1, 'founder', 'Edited by you in HQ')
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        was = d['status']
        d['status'] = 'ready'
        d['status_why'] = f"Edited by you on {local_day(rec['at'])} (version {rec['v']}). Approve it when you're happy."
        if d.get('approval'):
            d['approval'] = None
        d['history'].append({'at': rec['at'], 'event': 'founder_edit', 'v': rec['v'], 'by': 'founder', 'was': was})
        self.audit('founder', 'draft_edit', d['id'], {'v': rec['v'], 'sha': rec['sha'], 'code': rec['code'], 'via': 'HQ app' if not self.test else 'HQ app (test copy)'})
        self.save_drafts(reg)
        return d

    # ---------- Call Mode (Fri Dec 18, 2026, the founder's master upgrade, section 04) ----------
    DOC_CATS = {'follow_up': 'email', 'thank_you': 'email', 'booking_confirmation': 'email'}

    @staticmethod
    def tools_on_path():
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)

    def call_record(self, a):
        """Your call outcome, pressed in Call Mode in the HQ app. The pre-action check refuses this command from every Claude
        session. The Client Pipeline files the stage, next step, follow-up date and objection (client_pipeline.py is its only
        writer), the audit trail holds the press, and a document it prepares goes to Drafts, linked to the prospect."""
        self.tools_on_path()
        import client_pipeline, commercial
        try:
            r = commercial.call_record(self.root, a.id, a.outcome, a.notes or '', a.next_date or None, a.objection or None, via='HQ app')
        except (client_pipeline.Refused, ValueError) as e:
            raise Gate(str(e))
        self.audit('founder', 'call_recorded', a.id, {'call': r['call'], 'outcome': a.outcome, 'stage': r['stage'], 'follow_up': r['follow_up'],
                                                      'draft': r['draft'], 'via': 'HQ app'})
        if r['draft']:
            r['draft_id'] = self.pipeline_doc(r['draft'], r['draft_kind'], a.id, r['call'])
            pdf = os.path.splitext(r['draft'])[0] + '.pdf'   # its branded PDF, when proposals.py made one (Fri Dec 18, 2026)
            if os.path.isfile(self.p(pdf)) and self.pipeline_doc_facts(pdf):
                r['pdf_draft_id'] = self.pipeline_doc(pdf, r['draft_kind'], a.id, r['call'])
        self.pipeline_pages()
        return r

    def pipeline_doc(self, rel, kind, pid, why):
        """Files a Client Pipeline document in Drafts, linked to its prospect: a new draft, or a new version of the one on file.
        A branded PDF (Fri Dec 18, 2026) is titled after its text and also linked to the text's draft."""
        reg = self.drafts()
        d = next((x for x in reg['items'] if x.get('source') == rel), None)
        if d:
            self.draft_scan()
            return d['id']
        facts = self.pipeline_doc_facts(rel)
        if facts:
            title = facts['title']
        else:
            with open(self.p(rel), encoding='utf-8') as fh:
                title = fh.readline().lstrip('# ').strip()
        text = next((x for x in reg['items'] if facts and facts.get('text') and x.get('source') == facts['text']), None)
        ns = argparse.Namespace(title=title, category=self.DOC_CATS.get(kind, 'sponsorship'), author='cos', file=self.p(rel), status='ready',
                                why=(f'Prepared by HQ after your call ({why}). Nothing has been sent: review it, change it, then send it yourself.'
                                     if not text else f"The branded PDF of {text['id']}, prepared by HQ after your call ({why}). Nothing has been "
                                     f"sent. To change it, edit {text['id']}: the PDF follows."),
                                links=[pid] + ([text['id']] if text else []), created=None, note=f'Prepared by HQ from the Client Pipeline after {why}',
                                approved_at=None, approved_words=None, approved_source=None, by='cos')
        return self.draft_add(ns)['id']

    def pipeline_doc_facts(self, rel):
        """A document proposals.py wrote for a prospect (Client_Pipeline/Drafts/CP-####_…): its prospect, kind, author and title, or None.
        Since Fri Dec 18, 2026 also its branded PDF (the same name, .pdf): titled after its text, with "text" naming the text's file
        and "pdf_from" the SHA-256 of the text the PDF in its folder was made from."""
        rel = rel.replace(os.sep, '/')
        m = re.fullmatch(r'09_Revenue_and_Sales/Client_Pipeline/Drafts/(CP-\d{4})_[^/]+', rel)
        if not m:
            return None
        norm = lambda v: str(v or '').replace(os.sep, '/')
        pdf = rel.lower().endswith('.pdf')
        try:
            with open(self.p('09_Revenue_and_Sales', 'Client_Pipeline', 'prospects.json'), encoding='utf-8') as fh:
                items = json.load(fh).get('items') or []
            x = next((i for i in items if i.get('id') == m.group(1)), None)
            e = next((e for e in (x or {}).get('drafts') or [] if norm(e.get('pdf') if pdf else e.get('path')) == rel), None)
            if not e:
                return None
            try:
                by = self.role(e.get('by'))['id'] if e.get('by') else 'cos'
            except Gate:
                by = 'cos'
            with open(self.p(norm(e['path']) if pdf else rel), encoding='utf-8') as fh:
                title = fh.readline().lstrip('# ').strip()
        except (OSError, ValueError):
            return None
        return {'pid': m.group(1), 'kind': e.get('kind') or '', 'by': 'cos' if by == 'founder' else by,
                'title': title + (' · PDF' if pdf else ''), 'text': norm(e['path']) if pdf else None,
                'pdf_from': e.get('pdf_from') if pdf else None}

    # The branded PDFs (Fri Dec 18, 2026; the founder's master upgrade, section 05) are never made here: this tool starts no
    # programs (first-use check C9, the founder's "Start from the app", Tue Dec 15). proposals.py makes a PDF beside its text, and
    # `client_pipeline.py build` makes again any that is missing or behind its text, your edit in Drafts included. This tool only
    # files and links them: a changed PDF in its folder becomes its next version through the scan, as any draft does.

    def pipeline_pages(self):
        """Rebuilds the Client Pipeline and Call Mode page data (the real HQ's Interface, or a sandbox's own copy)."""
        if not os.path.isdir(self.p('Interface')):
            return
        self.tools_on_path()
        import client_pipeline, commercial
        p = client_pipeline.Pipeline(self.root)
        client_pipeline.write_js(client_pipeline.page_data(p), self.p('Interface', 'hq-client-pipeline-data.js'))
        commercial.build(self.root)
        try:   # Fri Dec 18, 2026: Finance's projection follows the pipeline; a failure here never undoes the recorded call
            import revenue_dashboard
            revenue_dashboard.build(self.root)
        except Exception as e:
            print(f'note: the revenue page was not rebuilt ({str(e)[:120]})', file=sys.stderr)

    def call_contacts(self, a):
        """For Call Mode in the HQ app: the business contacts the prospect publishes on its own website. Never written to page data."""
        self.tools_on_path()
        import client_pipeline, commercial
        try:
            return commercial.contacts(self.root, a.id)
        except client_pipeline.Refused as e:
            raise Gate(str(e))

    # ---------- Costs (Fri Dec 18, 2026, the founder's master upgrade, section 06, and their "Yes, add it" to a simple way to
    # record business costs in HQ) ----------
    # The founder records each cost with Record a cost in Finance, in the HQ app, and corrects one with Correct. Only the app
    # runs expense-record and expense-reverse: the pre-action check refuses both from every Claude session, so no session
    # records a real cost. The income store's expenses table is the one place of record (Revenue & Profitability, the Finance
    # Division and the income model read it), and it refuses any change or deletion: a correction is a new, reversing entry.
    # In a review copy every entry is fictional. A receipt the founder attached is moved, privately, to
    # 10_IP_Vault/Founder_Private/Receipts/<id>.<extension> (read-only), which the registry closes to every team member; the
    # store keeps only that name and its fingerprint, and page data only whether a receipt is kept. Nothing here starts a program.
    RECEIPTS = ('10_IP_Vault', 'Founder_Private', 'Receipts')
    RECEIPT_REF = re.compile(r'^RC-[0-9a-f]{12}$')
    RECEIPT_MAX = 10 * 1024 * 1024

    def income_store(self):
        """The income store, brought up to date (migrations only add), with the model's core and finance modules."""
        inc = self.p('09_Revenue_and_Sales', 'Income')
        db = os.path.join(inc, 'data', 'income.sqlite')
        if not os.path.isfile(db):
            raise Gate('There is no income store here, so a cost cannot be recorded.')
        if inc not in sys.path:
            sys.path.insert(0, inc)
        from autonuity_income import core, finance
        s = core.Store(db)
        try:
            core.migrate(s)
        except Exception:
            s.close()
            raise
        return s, core, finance

    def receipt_waiting(self, ref, exts):
        """The receipt the HQ app copied in for this cost: its path, extension and fingerprint, or a refusal."""
        if not self.RECEIPT_REF.match(str(ref or '')):
            raise Gate('That receipt is not one the HQ app prepared.')
        d = self.p(*self.RECEIPTS, '_incoming', ref)
        names = sorted(n for n in os.listdir(d) if not n.startswith('.')) if os.path.isdir(d) else []
        if len(names) != 1:
            raise Gate('That receipt is no longer waiting: attach it again.')
        ext = os.path.splitext(names[0])[1].lower().lstrip('.')
        src = os.path.join(d, names[0])
        st = os.lstat(src)
        if names[0] != 'receipt.' + ext or ext not in exts or not stat.S_ISREG(st.st_mode) or st.st_size > self.RECEIPT_MAX:
            raise Gate('A receipt is one PDF or picture of up to 10 MB.')
        with open(src, 'rb') as fh:
            sha = hashlib.sha256(fh.read()).hexdigest()
        return src, ext, sha

    def file_receipt(self, src, eid, ext):
        """Moves the waiting receipt next to the others as <id>.<extension>, read-only. Nothing is deleted."""
        dest_dir = self.p(*self.RECEIPTS)
        for d in (self.p(*self.RECEIPTS[:2]), dest_dir):
            if not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
                os.chmod(d, 0o700)
        for d in (dest_dir, os.path.join(dest_dir, '_incoming')):   # the receipts' own folders stay owner-only, however made
            if os.path.isdir(d) and stat.S_IMODE(os.stat(d).st_mode) != 0o700:
                os.chmod(d, 0o700)
        dest = os.path.join(dest_dir, f'{eid}.{ext}')
        try:
            if os.path.exists(dest):
                raise OSError('a receipt with that name is kept already')
            os.replace(src, dest)
            os.chmod(dest, 0o400)
            return True
        except OSError as e:
            print(f'note: the cost is recorded; its receipt is still waiting ({str(e)[:120]})', file=sys.stderr)
            return False

    def expense_record(self, a):
        """A cost you paid, from Record a cost in the HQ app: the day, what it was for, the amount in CAD, a category in plain
        words, one-off or monthly, and an optional receipt. Recorded in the income store and in the audit trail."""
        s, core, finance = self.income_store()
        try:
            src = receipt = None
            if a.receipt:
                src, ext, sha = self.receipt_waiting(a.receipt, finance.RECEIPT_EXT)
                receipt = (ext, sha)
            r = finance.record_expense(s, 'founder', spent_on=a.date, what=a.what, amount=a.amount, cost=a.category,
                                       monthly=bool(a.monthly), follows=a.follows or None, receipt=receipt, fictional=self.test,
                                       via='HQ app')
        except core.IncomeError as e:
            raise Gate(str(e))
        finally:
            s.close()
        if src:
            r['receipt_filed'] = self.file_receipt(src, r['id'], receipt[0])
        self.audit('founder', 'cost_recorded', r['id'], {'amount_minor': r['amount_minor'], 'cost': r['cost'], 'monthly': r['monthly'],
                                                         'follows': a.follows or None, 'receipt': r['receipt'],
                                                         'fictional': self.test, 'via': 'HQ app'})
        self.money_pages()
        return r

    def expense_reverse(self, a):
        """Correct, from the HQ app: a new entry with the opposite amount that names the cost it reverses. The cost stays."""
        s, core, finance = self.income_store()
        try:
            r = finance.reverse_expense(s, 'founder', a.id, why=a.why or '', fictional=self.test, via='HQ app')
        except core.IncomeError as e:
            raise Gate(str(e))
        finally:
            s.close()
        self.audit('founder', 'cost_corrected', r['id'], {'reverses': r['reverses'], 'amount_minor': r['amount_minor'],
                                                          'fictional': self.test, 'via': 'HQ app'})
        self.money_pages()
        return r

    def money_pages(self):
        """After a cost or a correction: Revenue & Profitability, the income model's page and the Finance Division's page
        (the real HQ's, or a review copy's own), each in this process. A failure here never undoes the record."""
        if not os.path.isdir(self.p('Interface')):
            return
        self.tools_on_path()
        try:
            import revenue_dashboard
            revenue_dashboard.build(self.root)
        except Exception as e:
            print(f'note: the revenue page was not rebuilt ({str(e)[:120]})', file=sys.stderr)
        try:   # its missing line on operating expenses reads the revenue page just rebuilt
            import opportunity_cost
            opportunity_cost.write(self.root, opportunity_cost.compute(self.root))
        except Exception as e:
            print(f'note: the opportunity-cost page was not rebuilt ({str(e)[:120]})', file=sys.stderr)
        try:
            from autonuity_income import build as income_build, core
            s = core.Store(self.p('09_Revenue_and_Sales', 'Income', 'data', 'income.sqlite'))
            try:
                income_build.write(s, self.p('Interface', 'hq-income-data.js'))
            finally:
                s.close()
        except Exception as e:
            print(f'note: the income page was not rebuilt ({str(e)[:120]})', file=sys.stderr)
        tools = self.p('11_Finance_and_Operations', 'tools')
        if os.path.isfile(os.path.join(tools, 'finance_sync.py')):
            try:
                if tools not in sys.path:
                    sys.path.insert(0, tools)
                import finance_sync, ops_lib
                finance_sync.build(ops_lib.Paths(self.root), quiet=True)
            except (Exception, SystemExit) as e:   # it stops with SystemExit when its privacy check fails
                print(f'note: the Finance Division page was not rebuilt ({str(e)[:120]})', file=sys.stderr)

    def draft_guess(self, rel):
        low = rel.lower().replace(' ', '_')
        for cat, words in self.DRAFT_GUESS:
            if any(w in low for w in words):
                return cat
        return 'other'

    def draft_guess_author(self, path):
        try:
            with open(path, encoding='utf-8', errors='replace') as fh:
                head = fh.read(1500)
        except OSError:
            return 'cos'
        for r in self.reg['roles']:
            if r.get('name') and r.get('agent') and re.search(r'\b' + re.escape(r['name']) + r'\b', head):
                return r['id']
        return 'cos'

    def draft_scan(self):
        """New versions for drafts whose own file changed, and new drafts found by name or folder. Returns (versions, added)."""
        reg = self.drafts()
        versions, added = [], []
        for d in reg['items']:
            src = d.get('source')
            if not src or d['status'] == 'archived':
                continue
            path = self.p(src)
            if not os.path.isfile(path):
                if not d.get('source_missing'):
                    d['source_missing'] = now()
                    d['history'].append({'at': now(), 'event': 'source_missing', 'by': 'scan'})
                continue
            d.pop('source_missing', None)
            sha = self.sha_file(path)
            if sha in (d.get('source_sha'), d['versions'][-1]['sha']):
                continue
            last_by = d['versions'][-1]['by']
            rec = self.draft_store(d, path, d['versions'][-1]['v'] + 1, d['author'], f'Changed in its folder ({src})')
            d['source_sha'] = sha
            _, d['updated'] = self.file_dates(path)
            if last_by == 'founder':
                rec['after_founder_edit'] = True
            if d.get('approval'):
                d['status'] = 'in_progress'
                d['status_why'] = f"Changed in its folder after your approval of version {d['approval']['v']}: approve again when you're happy."
                d['approval'] = None
            d['history'].append({'at': rec['at'], 'event': 'changed_in_folder', 'v': rec['v'], 'by': 'scan'})
            self.audit('gate', 'draft_new_version', d['id'], {'v': rec['v'], 'sha': rec['sha'], 'source': src})
            versions.append((d['id'], rec['v']))
        known = {x.get('source') for x in reg['items']}
        for top in self.DRAFT_SCAN_ROOTS:
            base = self.p(top)
            for dirpath, dirs, files in os.walk(base):
                dirs[:] = sorted(x for x in dirs if x not in self.DRAFT_SKIP_DIRS and not x.startswith('.'))
                in_drafts = 'drafts' in [x.lower() for x in os.path.relpath(dirpath, self.root).split(os.sep)]
                for f in sorted(files):
                    if f.startswith('.') or f.lower() in ('readme.md', 'index.md'):
                        continue
                    ext = os.path.splitext(f)[1].lower()
                    if ext not in self.DRAFT_FILES or not (in_drafts or 'draft' in f.lower()):
                        continue
                    path = os.path.join(dirpath, f)
                    rel = self.rel(path)
                    if rel in known or os.path.getsize(path) > self.DRAFT_MAX:
                        continue
                    nums = [int(x['id'][3:]) for x in reg['items']]
                    did = f'DR-{(max(nums) + 1 if nums else 1):04d}'
                    created, updated = self.file_dates(path)
                    title = os.path.splitext(f)[0].replace('_', ' ').replace('DRAFT', '').replace('Draft', '').strip(' -·') or f
                    d = {'id': did, 'title': title[:160], 'category': self.draft_guess(rel), 'author': self.draft_guess_author(path),
                         'created': created, 'updated': updated, 'status': 'in_progress',
                         'status_why': f'Found automatically on {local_day(now())}: its name or folder marks it as a draft. Nobody has set its status yet.',
                         'source': rel, 'source_sha': None, 'versions': [], 'links': [], 'approval': None, 'approvals': [], 'revisions': [],
                         'history': [], 'auto': True, 'test': self.test}
                    doc = self.pipeline_doc_facts(rel)   # Fri Dec 18, 2026: a Client Pipeline document is linked to its prospect, as after a call
                    if doc:
                        text = next((x for x in reg['items'] if doc.get('text') and x.get('source') == doc['text']), None)   # a PDF's text
                        d.update(title=(doc['title'] or d['title'])[:160], category=self.DOC_CATS.get(doc['kind'], 'sponsorship'), author=doc['by'],
                                 status='ready', links=[doc['pid']] + ([text['id']] if text else []),
                                 status_why=(f"Prepared by HQ from the Client Pipeline ({doc['pid']}). Nothing has been sent: review it, change it, then send it yourself."
                                             if not doc.get('text') else f"The branded PDF of {text['id'] if text else 'its text'}, prepared by HQ from the "
                                             f"Client Pipeline ({doc['pid']}). Nothing has been sent. To change it, edit its text: the PDF follows."))
                    rec = self.draft_store(d, path, 1, d['author'], f'Found automatically in {os.path.dirname(rel)}')
                    d['updated'], d['source_sha'] = updated, rec['sha']
                    d['history'].append({'at': rec['at'], 'event': 'found', 'v': 1, 'by': 'scan'})
                    self.audit('gate', 'draft_found', did, {'source': rel, 'sha': rec['sha'], 'category': d['category']})
                    reg['items'].append(d)
                    known.add(rel)
                    added.append(did)
        if versions or added or any(d.get('source_missing') for d in reg['items']):
            self.save_drafts(reg)
        return versions, added

    def draft_view(self, d):
        cur = d['versions'][-1]
        ext = os.path.splitext(cur['file'])[1].lower()
        kind = 'text' if ext in self.DRAFT_TEXT else 'pdf' if ext == '.pdf' else 'image' if ext in ('.png', '.jpg', '.jpeg') else 'file'
        name = lambda rid: ('You' if rid == 'founder' else self.who(rid)) if rid not in (None, 'scan', 'source') else 'Its folder'
        return {'id': d['id'], 'title': d['title'], 'category': d['category'], 'author': d['author'], 'author_name': name(d['author']),
                'created': d['created'], 'updated': d['updated'], 'status': d['status'], 'status_why': d.get('status_why') or '',
                'v': cur['v'], 'code': cur['code'], 'file': cur['file'], 'ext': ext, 'kind': kind, 'bytes': cur.get('bytes'),
                'source': d.get('source'), 'source_missing': bool(d.get('source_missing')), 'links': d.get('links') or [],
                'versions': [{'v': x['v'], 'at': x['at'], 'by': x['by'], 'by_name': name(x['by']), 'note': x.get('note') or '',
                              'after_founder_edit': bool(x.get('after_founder_edit'))} for x in d['versions']][-8:],
                'approval': d.get('approval'), 'revisions': (d.get('revisions') or [])[-3:], 'auto': bool(d.get('auto')), 'test': d.get('test')}

    # ---------- the Boardroom (Thu Dec 17, 2026) ----------
    # The founder: “Now, Implement a dedicated Boardroom section within AUTONUITY HQ. I want my team members to be able to
    # communicate, collaborate and strategize with one another independently, proactively and on my command.” … “Implement
    # genuine agent-to-agent collaboration with persistent meeting records. Never fabricate meetings, discussions,
    # participation or completed work. Clearly disclose any technical limitations.”
    # A meeting is one record, 13_Human_Approval_Centre/Boardroom/MT-####.json, with a readable .md beside it, written only
    # here. A team member's words enter it only from their own read-only run (02_Workforce/tools/boardroom.py): each run
    # leaves a record in 02_Workforce/Boardroom/Runs/, and a contribution is filed from that record, exactly as the run
    # returned it. The founder's words, presses and availability come only from the HQ app (meeting-founder,
    # availability-set), which the pre-action check refuses from any Claude session. A meeting decides nothing: a decision
    # becomes a card in Approvals, at most three new cards a day (workforce rules 14.5), the rest dated for the next day.
    MEETING_KINDS = ('internal', 'executive')
    MEETING_OPEN = ('proposed', 'called', 'in_session', 'waiting_for_you', 'answering', 'closing')
    ENTRY_KINDS = ('agenda', 'presentation', 'response', 'answer', 'minutes', 'discussion', 'position', 'summary')
    FOUNDER_SAYS = ('question', 'challenge', 'comment', 'simpler')
    # Live discussions (since Thu Dec 17, 2026; the founder: "I want our board meetings to function like genuine executive team
    # meetings, with active, spontaneous and collaborative participation."): open a discussion, observe or join it, pause and
    # resume it, ask the chair to sum it up, put forward a motion, move to the next topic. None of them decides anything.
    FOUNDER_ACTIONS = ('call', 'say', 'assign', 'start', 'end', 'cancel', 'discuss', 'observe', 'join', 'pause', 'resume',
                       'summarize', 'motion', 'next_topic')
    BR_CHOICES = {'speak': ('speak', 'pass'), 'position': ('support', 'oppose', 'abstain'),
                  'stance': ('question', 'challenge', 'disagree', 'proposal', 'build', 'agree', 'answer', 'concern', 'new_point')}
    MT_ID = re.compile(r'^MT-\d{4}$')
    BR_REF = re.compile(r'^M-\d{8}-\d{4}-[0-9a-f]{4}$')
    BR_RUN = re.compile(r'^\d{8}_\d{6}_(MT-\d{4})_([a-z_]{1,30})_(agenda|presentation|response|answer|minutes|discussion|position|summary)(?:_\d{1,2})?\.json$')
    BR_DEFAULTS = {'enabled': False, 'runs_per_day': 40, 'max_participants': 8, 'second_round_max': 4, 'answerers_max': 3,
                   'member_meetings_per_day': 2, 'cards_per_day': 3, 'budget_usd': 3, 'timeout_seconds': 480, 'attempts': 2,
                   'retry_wait_seconds': 60, 'parallel_runs': 3, 'discussion_rounds_max': 3, 'discussion_messages_max': 18,
                   'discussion_turns_max': 4, 'meeting_runs_max': 40}
    DAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
    # What a contribution may hold: text fields with their longest length, lists as (most items, item). The run's own answer
    # format in boardroom.py says the same; this is the gate's own check.
    _BR_SAY = {'summary': 1500, 'completed': (6, 300), 'recommendations': (3, {'what': 300, 'why': 400, 'evidence': 300, 'profit': 240}),
               'concerns': (4, 300), 'challenge': 700, 'decisions_needed': (2, {'decision': 300, 'recommended': 300, 'why': 300}),
               'action_items': (3, {'owner': 40, 'what': 300, 'due': 10}), 'could_not_check': 600, 'changed_mind': 500}
    BR_SPEC = {'agenda': {'purpose': 700, 'items': (8, {'title': 140, 'owner': 40, 'aim': 300}), 'note': 700},
               'presentation': _BR_SAY, 'response': _BR_SAY, 'answer': _BR_SAY,
               'minutes': {'headline': 400, 'completed_work': (10, {'who': 40, 'what': 300}), 'strategy': 1800, 'profit_path': 900,
                           'recommendations': (6, {'by': 40, 'what': 300, 'why': 400, 'evidence': 300, 'profit': 240, 'support': 240}),
                           'concerns_raised': (6, {'by': 40, 'what': 300}),
                           'decisions_required': (4, {'decision': 300, 'recommended': 300, 'why': 300, 'kind': 30, 'owner': 40}),
                           'action_items': (8, {'owner': 40, 'what': 300, 'due': 10}), 'next_steps': (6, 300),
                           'disagreements': 900, 'limitations': 700, 'next_meeting': ({'subject': 160, 'with': 300, 'why': 300},)},
               # a live discussion: speak or pass; a position on a motion; the chair's summary ('choice' and 'number' fields
               # are checked against BR_CHOICES and as whole numbers)
               'discussion': {'speak': 'choice', 'stance': 'choice', 'say': 700, 'to': (4, 40), 'builds_on': 'number',
                              'evidence': (3, 300), 'raise': 200, 'reason': 200},
               'position': {'position': 'choice', 'reason': 600, 'condition': 300},
               'summary': {'summary': 900, 'agreed': (4, 300), 'disputes': (4, {'between': 120, 'about': 300}),
                           'open_questions': (4, 300), 'proposals': (4, {'by': 40, 'what': 300}), 'unheard': 300, 'next': 300}}
    BR_REQUIRED = {'agenda': 'purpose', 'presentation': 'summary', 'response': 'summary', 'answer': 'summary', 'minutes': 'headline',
                   'discussion': 'speak', 'position': 'position', 'summary': 'summary'}
    BR_LABELS = {'purpose': 'Purpose', 'items': 'Agenda', 'note': 'Note', 'completed': 'Completed', 'recommendations': 'Recommendations',
                 'concerns': 'Concerns', 'challenge': 'Challenge', 'decisions_needed': 'Decisions needed', 'action_items': 'Action items',
                 'could_not_check': 'Could not check', 'changed_mind': 'Changed my mind', 'completed_work': 'Completed work',
                 'strategy': 'Our strategy', 'profit_path': 'Profitability', 'concerns_raised': 'Concerns',
                 'decisions_required': 'Decisions required', 'next_steps': 'Next steps', 'disagreements': 'Open disagreements',
                 'limitations': 'What this meeting could not check', 'next_meeting': 'Next meeting proposed',
                 'stance': 'Stance', 'builds_on': 'Answers entry', 'evidence': 'Evidence', 'raise': 'Wants to discuss next',
                 'reason': 'Reason', 'position': 'Position', 'condition': 'Condition', 'agreed': 'Agreed',
                 'disputes': 'Disagreements', 'open_questions': 'Open questions', 'proposals': 'Proposals',
                 'unheard': 'Not yet heard', 'next': 'Suggested next step'}
    EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
    PHONE = re.compile(r'(?<![\d-])(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]\d{4}(?![\d-])')

    def br_cfg(self):
        c = dict(self.BR_DEFAULTS)
        c.update(self.load(self.p('02_Workforce', 'boardroom.json'), {}) or {})
        return c

    @staticmethod
    def br_day(iso):
        try:
            return datetime.datetime.fromisoformat(str(iso)).astimezone(TZ).date().isoformat()
        except (TypeError, ValueError):
            return ''

    def meeting_path(self, mid):
        if not self.MT_ID.match(str(mid or '')):
            raise Gate(f'bad meeting id {mid}: MT-#### such as MT-0001')
        return os.path.join(self.boardroom, mid + '.json')

    def meetings(self):
        if not os.path.isdir(self.boardroom):
            return []
        return [self.load(os.path.join(self.boardroom, f)) for f in sorted(os.listdir(self.boardroom)) if re.match(r'^MT-\d{4}\.json$', f)]

    def load_meeting(self, mid):
        p = self.meeting_path(mid)
        if not os.path.exists(p):
            raise Gate(f'no meeting {mid}')
        return self.load(p)

    def br_folder(self):
        if not os.path.isdir(self.boardroom):
            os.makedirs(self.boardroom, exist_ok=True)
            os.chmod(self.boardroom, 0o700)

    def save_meeting(self, m):
        self.br_folder()
        m['updated'] = now()
        self.save(self.meeting_path(m['id']), m)
        self.write_text(os.path.join(self.boardroom, m['id'] + '.md'), self.meeting_md(m))

    @staticmethod
    def br_can_meet(r):
        """A member who can take part in a meeting: has an agent, is switched on and is not paused."""
        return bool(r) and bool(r.get('agent')) and not r.get('paused') and r.get('status') != 'off' \
            and r.get('id') not in ('house', 'founder', 'cos')

    def meeting_members(self, spec, allow_all=False):
        spec = str(spec or '').strip()
        if spec == 'all':
            if not allow_all:
                raise Gate('Only the founder calls the whole team. Name the members (--with cro,cfo).')
            return [r['id'] for r in self.reg['roles'] if self.br_can_meet(r)]
        out = []
        for x in [y.strip() for y in spec.split(',') if y.strip()]:
            r = self.role(x)
            if r['id'] in ('cos', 'founder'):
                continue   # the Chief of Staff chairs every meeting; the founder takes part through the HQ app
            if not self.br_can_meet(r):
                raise Gate(f"{self.who(r['id'])} cannot take part in a meeting: no agent of their own, paused or switched off.")
            if r['id'] not in out:
                out.append(r['id'])
        if not out:
            raise Gate('Name at least one team member besides the chair (--with cro,cfo).')
        return out

    # the founder's availability: set only by their press in the HQ app; never guessed
    def availability(self):
        return self.load(os.path.join(self.boardroom, 'availability.json'), {'windows': [], 'note': '', 'set_at': None, 'history': []})

    @staticmethod
    def hhmm(s):
        m = re.match(r'^([01]\d|2[0-3]):([0-5]\d)$', str(s or ''))
        if not m:
            raise Gate(f'{s}: a time like 09:30')
        return int(m.group(1)) * 60 + int(m.group(2))

    # ---------- team voices (Fri Dec 18, 2026; the founder's master upgrade, section 11) ----------
    # The founder's own voice choices, saved only by their Save in Boardroom › Voice Settings in the HQ app (voices-save, which the
    # pre-action check refuses from any Claude session). 02_Workforce/tools/voices.py keeps the proposals apart, in proposed.json.
    VOICE_NAME = re.compile(r"^[A-Za-z][A-Za-z .'-]{0,40}$")

    def voices_file(self, which):
        return self.p('02_Workforce', 'Voices', f'{which}.json')

    def voices_view(self):
        if not os.path.exists(self.voices_file('catalog')):   # an HQ without Voice Settings yet, such as a test copy
            return None
        cat = self.load(self.voices_file('catalog'), None)
        if not cat:
            return None
        prop = self.load(self.voices_file('proposed'), {}) or {}
        saved = self.load(self.voices_file('saved'), {}) or {}
        return {'catalog': {k: cat.get(k) for k in ('voices', 'never', 'names', 'priority', 'accents')},
                'proposed': prop.get('members') or {}, 'proposed_at': prop.get('at'), 'installed': prop.get('installed') or [],
                'saved': saved.get('members') or {}, 'saved_at': saved.get('at')}

    def voices_save(self, a):
        try:
            got = json.loads(a.members_json)
        except ValueError:
            raise Gate('The voices could not be read.')
        known = {r['id'] for r in self.reg['roles']}
        if not isinstance(got, dict) or not got or not set(got) <= known:
            raise Gate('Voices are saved for team members only, by their permanent id.')
        out, used = {}, {}
        cat = self.load(self.voices_file('catalog'), {}) if os.path.exists(self.voices_file('catalog')) else {}
        never = set((cat or {}).get('never') or [])   # novelty and effect voices: never a team member's voice
        for rid in sorted(got):
            v = got[rid] if isinstance(got[rid], dict) else {}
            mode = v.get('mode')
            if mode not in ('voice', 'text'):
                raise Gate(f'{rid}: choose a voice or text mode.')
            try:
                rate, volume = float(v.get('rate', 1)), float(v.get('volume', 1))
            except (TypeError, ValueError):
                raise Gate(f'{rid}: the speed and volume must be numbers.')
            if not (0.5 <= rate <= 1.6 and 0 <= volume <= 1):
                raise Gate(f'{rid}: the speed is 0.5 to 1.6 and the volume 0 to 1.')
            name = None
            if mode == 'voice':
                name = str(v.get('voice') or '').split(' (')[0].strip()   # a voice and its Enhanced or Premium version are one voice
                if not self.VOICE_NAME.match(name):
                    raise Gate(f'{rid}: that voice name could not be read.')
                if name in never:
                    raise Gate(f'{name} is a novelty voice, not a natural adult voice. Choose another for {self.who(rid)}.')
                if name in used:
                    raise Gate(f'{name} is already the voice of {self.who(used[name])}. Two members never share a voice.')
                used[name] = rid
            out[rid] = {'mode': mode, 'voice': name, 'lang': (str(v.get('lang') or '')[:12] or None) if name else None,
                        'rate': round(rate, 2), 'volume': round(volume, 2)}
        data = {'format': 'autonuity.voices.saved.v1', 'at': now(), 'by': 'founder', 'via': 'HQ app', 'members': out}
        self.save(self.voices_file('saved'), data)
        self.audit('founder', 'voices_saved', 'voices', {'members': len(out), 'with_voice': len(used), 'via': 'HQ app'})
        return data

    def availability_set(self, a):
        try:
            wins = json.loads(a.windows_json)
        except ValueError:
            raise Gate('The availability could not be read.')
        if not isinstance(wins, list) or len(wins) > 21:
            raise Gate('Availability is a list of at most 21 times.')
        clean = []
        for w in wins:
            if not isinstance(w, dict) or w.get('day') not in self.DAYS:
                raise Gate('Each time needs a day: mon, tue, wed, thu, fri, sat or sun.')
            if self.hhmm(w.get('to')) - self.hhmm(w.get('from')) < 30:
                raise Gate('Each time must last at least 30 minutes.')
            x = {'day': w['day'], 'from': w['from'], 'to': w['to']}
            if x not in clean:
                clean.append(x)
        clean.sort(key=lambda w: (self.DAYS.index(w['day']), w['from']))
        av = self.availability()
        if av.get('set_at'):
            av.setdefault('history', []).append({'at': av['set_at'], 'windows': av.get('windows', []), 'note': av.get('note', '')})
        av.update({'windows': clean, 'note': ' '.join(str(a.note or '').split())[:200], 'set_at': now(), 'set_by': 'founder (HQ app)',
                   'test': self.test})
        self.br_folder()
        self.save(os.path.join(self.boardroom, 'availability.json'), av)
        self.audit('founder', 'availability_set', 'boardroom', {'windows': len(clean)})
        return av

    def slot_ok(self, start, minutes, ignore=None, wins=None, others=None):
        """Whether a meeting from start (a time with its zone) for minutes fits a time the founder set and meets no other.
        next_slot passes the windows and meetings in, so that its search reads each file once."""
        loc = start.astimezone(TZ)
        a = loc.hour * 60 + loc.minute
        if not any(w['day'] == self.DAYS[loc.weekday()] and self.hhmm(w['from']) <= a and a + minutes <= self.hhmm(w['to'])
                   for w in (self.availability().get('windows', []) if wins is None else wins)):
            return False, 'it is outside the times the founder set for meetings'
        for m in (self.meetings() if others is None else others):
            sch = m.get('schedule') or {}
            if m['id'] == ignore or not sch.get('at') or m['state'] not in self.MEETING_OPEN:
                continue
            s2 = datetime.datetime.fromisoformat(sch['at'])
            if start < s2 + datetime.timedelta(minutes=int(sch.get('minutes') or 45)) and s2 < start + datetime.timedelta(minutes=minutes):
                return False, f"it meets {m['id']} at the same time"
        return True, ''

    def next_slot(self, minutes=45):
        """The first free start inside the founder's availability, two hours from now or later, on a quarter hour. None if
        they have set no times."""
        wins = self.availability().get('windows') or []
        if not wins:
            return None
        others = self.meetings()
        t = datetime.datetime.now(TZ).replace(second=0, microsecond=0) + datetime.timedelta(hours=2)
        t += datetime.timedelta(minutes=(-t.minute) % 15)
        for _ in range(15 * 24 * 4):
            if self.slot_ok(t, minutes, wins=wins, others=others)[0]:
                return t
            t += datetime.timedelta(minutes=15)
        return None

    def calendar_meeting(self, m):
        """A scheduled meeting in the HQ calendar (02_Workforce/Work/deadlines.json), updated in place if it moves."""
        p = os.path.join(self.work, 'deadlines.json')
        cal = self.load(p, {'version': 1, 'note': '', 'items': []})
        at = datetime.datetime.fromisoformat(m['schedule']['at']).astimezone(TZ)
        what = f"{'Board meeting' if m['kind'] == 'executive' else 'Team meeting'} at {at:%H:%M}: {m['subject']}" \
               + (' (cancelled)' if m['state'] == 'cancelled' else '')
        item = {'date': at.date().isoformat(), 'what': what, 'owner': 'You · the Boardroom', 'source': f"Boardroom {m['id']}",
                'meeting': m['id']}
        for x in cal['items']:
            if x.get('meeting') == m['id']:
                x.update(item)
                break
        else:
            cal['items'].append(item)
        self.save(p, cal)
        m['outcomes']['calendar'] = item['date']

    def br_team_calls_today(self, skip=None):
        """Meetings the team called today (member_meetings_per_day). A meeting the minutes only proposed counts on the day the
        team starts it, and not at all if the founder starts it (found in the first real meeting, Thu Dec 17, 2026)."""
        today = datetime.datetime.now(TZ).date().isoformat()
        n = 0
        for m in self.meetings():
            if m['id'] == skip or m.get('called_by') == 'founder' or m.get('started_by') == 'founder':
                continue
            at = m['called_at'] if 'called_at' in m else (None if m['state'] == 'proposed' else m.get('created'))
            if at and self.br_day(at) == today:
                n += 1
        return n

    def meeting_call(self, a, founder=False):
        by = 'founder' if founder else self.role(a.by)['id']
        if by == 'founder' and not founder:
            raise Gate("The founder's meetings are called by their own press in the HQ app.")
        if a.kind not in self.MEETING_KINDS:
            raise Gate('A meeting is internal (the team) or executive (with the founder).')
        subject = ' '.join(str(a.subject or '').split())[:160]
        if not subject:
            raise Gate('A meeting needs a subject.')
        cfg = self.br_cfg()
        whole = str(a.with_ or '').strip() == 'all'
        parts = self.meeting_members(a.with_, allow_all=founder)
        if len(parts) > int(cfg['max_participants']) and not whole:
            raise Gate(f"At most {cfg['max_participants']} members besides the chair (02_Workforce/boardroom.json). "
                       'The founder can call the whole team.')
        items = [' '.join(str(x).split())[:200] for x in (getattr(a, 'agenda_item', None) or []) if str(x).strip()][:8]
        queued = [x for x in self.agenda_queue()['items'] if not x.get('meeting')][:max(0, 8 - len(items))]
        items += [f"{x['ref']}: {x['title']} (you asked to discuss it)"[:200] for x in queued]   # Fri Dec 18, 2026
        acts = [x for x in self.actions_status() if x['state'] != 'done']   # unfinished commitments come back to every meeting
        if acts and len(items) < 9:
            late = sum(1 for x in acts if x['late'])
            items.append(f"Open commitments from your approved decisions: {len(acts)} open" + (f", {late} late" if late else ''))
        origin = []
        for x in getattr(a, 'origin', None) or []:
            if not re.match(r'^(TH|T|D|DR|MT)-\d{4}$', str(x)):
                raise Gate(f'bad --origin {x}: a conversation, task, card, draft or meeting id such as TH-0018 or MT-0001')
            if x not in origin:
                origin.append(x)
        minutes = int(getattr(a, 'minutes', None) or 45)
        if not 15 <= minutes <= 180:
            raise Gate('A meeting lasts 15 to 180 minutes.')
        sched = {'at': None, 'minutes': minutes, 'how': None}
        if getattr(a, 'at', None):
            if a.kind != 'executive':
                raise Gate('Only a meeting with the founder is scheduled. An internal meeting runs when it is started.')
            try:
                start = datetime.datetime.fromisoformat(a.at)
            except ValueError:
                raise Gate('--at takes a time like 2026-12-18T10:00-05:00')
            start = start if start.tzinfo else start.replace(tzinfo=TZ)
            if start <= datetime.datetime.now(TZ) + datetime.timedelta(minutes=10):
                raise Gate('A meeting is scheduled at least ten minutes ahead.')
            if not founder:
                ok, why = self.slot_ok(start, minutes)
                if not ok:
                    raise Gate(f'Not scheduled: {why}. The team schedules a meeting with the founder only inside the times '
                               'they set in the HQ app (meeting-slot gives the next free one).')
            sched = {'at': start.astimezone(TZ).isoformat(timespec='minutes'), 'minutes': minutes,
                     'how': 'the founder chose the time' if founder else 'inside the times the founder set'}
        if not founder and not getattr(a, 'propose', False):   # a proposal counts on the day the team starts it
            n = self.br_team_calls_today()
            if n >= int(cfg['member_meetings_per_day']):
                raise Gate(f"The team has called {n} meetings today, the most for a day (02_Workforce/boardroom.json, "
                           'member_meetings_per_day). The founder can call one at any time.')
        self.br_folder()
        mid = self.next_id('MT', self.boardroom, '.json')
        at = now()
        m = {'id': mid, 'kind': a.kind, 'subject': subject, 'purpose': str(getattr(a, 'purpose', None) or '').strip()[:3000],
             'agenda_items': items, 'called_by': by, 'called_by_name': 'You' if founder else self.who(by), 'created': at,
             'chair': 'cos', 'participants': parts, 'whole_team': whole, 'founder_in': a.kind == 'executive', 'origin': origin,
             'schedule': sched, 'state': 'proposed' if getattr(a, 'propose', False) else 'called', 'working': None,
             'called_at': None if getattr(a, 'propose', False) else at,
             'agenda': None, 'minutes': None, 'entries': [],
             'outcomes': {'tasks': [], 'cards': [], 'card_queue': [], 'inbox': None, 'staff': None, 'calendar': None,
                          'proposed': [], 'announced': None, 'connected': None},
             'runs': [], 'cost_usd': 0.0, 'test': self.test}
        if founder:
            m['entries'].append({'n': 1, 'at': at, 'by': 'founder', 'by_name': 'You', 'kind': 'call', 'ref': a.ref,
                                 'body': m['purpose'] or subject})
        if sched['at']:
            self.calendar_meeting(m)
        self.audit(by, 'meeting_call', mid, {'kind': a.kind, 'participants': parts, 'at': sched['at'], 'state': m['state']})
        self.save_meeting(m)
        if queued:
            q = self.agenda_queue()
            for x in q['items']:
                if any(x['ref'] == y['ref'] and x['at'] == y['at'] for y in queued):
                    x['meeting'] = mid
                    dd = self.load_decision(x['ref'])
                    if dd.get('discuss') and not dd['discuss'].get('meeting'):
                        dd['discuss']['meeting'] = mid
                        dd['history'].append({'at': now(), 'event': 'on_agenda', 'meeting': mid})
                        self.save_decision(dd)
            self.save(self.agenda_queue_path(), q)
            m['origin'] += [x['ref'] for x in queued if x['ref'] not in m['origin']]
            self.save_meeting(m)
        return m

    def meeting_founder(self, a):
        """Only the HQ app: the founder's call, words, assignment, start, end or cancel. The pre-action check refuses this
        command from any Claude session, so nobody else can put words in the founder's mouth or press for them."""
        if not self.BR_REF.match(str(a.ref or '')):
            raise Gate('bad --ref: the HQ page makes it')
        for m0 in self.meetings():   # the same press is never filed twice
            if any(e.get('ref') == a.ref for e in m0.get('entries', [])):
                self.already_filed = True
                return m0
        if a.action == 'call':
            return self.meeting_call(a, founder=True)
        m = self.load_meeting(a.meeting)
        if m['state'] not in self.MEETING_OPEN:
            raise Gate(f"{m['id']} is {m['state'].replace('_', ' ')}.")
        if m['state'] == 'closing' and a.action != 'cancel':
            raise Gate('This meeting is ending: the chair is writing the minutes.')
        e = {'n': len(m['entries']) + 1, 'at': now(), 'by': 'founder', 'by_name': 'You', 'ref': a.ref}
        if a.action == 'say':
            body = str(a.body or '').strip()
            if not body or len(body) > 6000:
                raise Gate('Say something, in at most 6,000 characters.')
            if m['state'] == 'proposed':
                raise Gate('This meeting has not started. Start it first.')
            to, raw = [], [y.strip() for y in str(a.to or '').split(',') if y.strip()]
            if raw == ['all']:
                to = ['all']
            for x in ([] if to else raw):
                r = self.role(x)
                if r['id'] != 'cos' and r['id'] not in m['participants']:
                    raise Gate(f"{self.who(r['id'])} is not in {m['id']}.")
                if r['id'] not in to:
                    to.append(r['id'])
            if to != ['all'] and len(to) > int(self.br_cfg()['answerers_max']):
                raise Gate(f"Ask at most {self.br_cfg()['answerers_max']} members at once.")
            e |= {'kind': 'founder', 'says': a.says or 'question', 'body': body, 'to': to}
            about = ' '.join(str(a.about or '').split())[:300]
            if about:
                e['about'] = about
            # Fri Dec 18, 2026: a double press is filed once. At 01:54 in MT-0003, "Explain more simply" pressed twice within
            # 3 seconds made Idris run twice. The same words to the same members about the same slide within two minutes are
            # the same press; asking again later is still possible.
            for e0 in reversed(m.get('entries') or []):
                if e0.get('kind') != 'founder':
                    continue
                try:
                    age = (datetime.datetime.now(TZ) - datetime.datetime.fromisoformat(str(e0.get('at')))).total_seconds()
                except (TypeError, ValueError):
                    break
                if age > 120:
                    break
                if (e0.get('says'), e0.get('body'), e0.get('to'), e0.get('about')) == (e['says'], body, to, e.get('about')):
                    raise Gate('You just asked that. The answer comes in as a new slide, so nothing was sent twice.')
            d = m.get('discussion') or {}
            if to == ['all'] or (not to and d.get('open')):
                # words to everyone, or said in the open discussion: every member may answer, speak or pass (live discussions)
                e['rounds'] = int(self.br_cfg()['discussion_rounds_max']) if d.get('open') else 1
                e['topic'] = (d.get('topic') or {}).get('n') or e['n']
            m['founder_in'] = True
            if m['state'] != 'closing':
                m['state'] = 'answering'
        elif a.action == 'assign':
            body = ' '.join(str(a.body or '').split())
            if not body or len(body) > 600:
                raise Gate('Say what the work is, in at most 600 characters.')
            r = self.role(a.owner or '')
            if not (r['id'] == 'cos' or self.br_can_meet(r)):
                raise Gate(f"{self.who(r['id'])} cannot take work: no agent of their own, paused or switched off.")
            due = a.due or None
            if due and (not re.match(r'^\d{4}-\d{2}-\d{2}$', due) or due < datetime.datetime.now(TZ).date().isoformat()):
                raise Gate('--due takes a date from today on, like 2026-12-21')
            task = self.task_add(argparse.Namespace(
                title=body[:300], owner=r['id'], source_of='founder', due=due, links=[m['id']], handoff_to='cos',
                source=f"Boardroom {m['id']} · you gave it in the meeting “{m['subject']}”"))
            e |= {'kind': 'assign', 'owner': r['id'], 'body': body, 'due': due, 'task': task['id']}
            m['outcomes']['tasks'].append(task['id'])
        elif a.action == 'start':
            if m['state'] != 'proposed':
                raise Gate(f"{m['id']} has already started.")
            m['state'] = 'called'
            m['called_at'], m['started_by'] = now(), 'founder'
            e |= {'kind': 'start', 'body': 'You started the meeting.'}
        elif a.action == 'end':
            if m['state'] in ('proposed', 'called') or not m.get('agenda'):   # minutes need the agenda (self-test, Dec 17)
                raise Gate('This meeting has not started yet: the chair has not opened it with the agenda. Cancel it instead.')
            m['state'] = 'closing'
            if m.get('discussion'):
                m['discussion']['open'] = False
            e |= {'kind': 'end', 'body': 'You ended the meeting. The chair writes the minutes next.'}
        elif a.action == 'cancel':
            m['state'] = 'cancelled'
            m['working'] = None
            e |= {'kind': 'cancel', 'body': 'You cancelled the meeting.'}
            if (m.get('schedule') or {}).get('at'):
                self.calendar_meeting(m)
        elif a.action in ('discuss', 'next_topic', 'motion', 'summarize', 'observe', 'join', 'pause', 'resume'):
            self.br_live_founder(m, a, e)
        m['entries'].append(e)
        self.audit('founder', 'meeting_founder', m['id'], {'action': a.action, 'n': e['n'], 'ref': a.ref})
        self.save_meeting(m)
        return m

    @classmethod
    def br_clean(cls, kind, so):
        if not isinstance(so, dict):
            raise Gate('a contribution is an object')
        out = {}
        for k, s in cls.BR_SPEC[kind].items():
            v = so.get(k)
            if v in (None, '', [], {}):
                continue
            if s == 'choice':
                if v not in cls.BR_CHOICES[k]:
                    raise Gate(f"{k}: one of {', '.join(cls.BR_CHOICES[k])}")
                out[k] = v
            elif s == 'number':
                if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                    raise Gate(f'{k}: a whole number from 1')
                out[k] = v
            elif isinstance(s, int):
                if not isinstance(v, str):
                    raise Gate(f'{k}: text')
                if v.strip():
                    out[k] = v.strip()[:s]
            elif len(s) == 1:   # one object
                if not isinstance(v, dict):
                    raise Gate(f'{k}: an object')
                o = {kk: str(v.get(kk)).strip()[:n] for kk, n in s[0].items() if str(v.get(kk) or '').strip()}
                if o:
                    out[k] = o
            else:
                most, item = s
                if not isinstance(v, list):
                    raise Gate(f'{k}: a list')
                lst = []
                for x in v[:most]:
                    if isinstance(item, int):
                        if isinstance(x, str) and x.strip():
                            lst.append(x.strip()[:item])
                    elif isinstance(x, dict):
                        o = {kk: str(x.get(kk)).strip()[:n] for kk, n in item.items() if str(x.get(kk) or '').strip()}
                        if o:
                            lst.append(o)
                if lst:
                    out[k] = lst
        if not out.get(cls.BR_REQUIRED[kind]):
            raise Gate(f'a {kind} needs its {cls.BR_REQUIRED[kind]}')
        return out

    @staticmethod
    def br_sha(obj):
        return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()

    def meeting_post(self, a):
        """boardroom.py only: a member's or the chair's contribution, filed from their own run's record exactly as returned."""
        m = self.load_meeting(a.meeting)
        if m['state'] not in self.MEETING_OPEN or m['state'] == 'proposed':
            raise Gate(f"{m['id']} is {m['state'].replace('_', ' ')}: nothing more is filed in it.")
        by = self.role(a.by)['id']
        if a.kind in ('agenda', 'minutes') and by != m['chair']:
            raise Gate('The chair files the agenda and the minutes.')
        if by != m['chair'] and by not in m['participants']:
            raise Gate(f"{self.who(by)} is not in {m['id']}.")
        if a.kind == 'minutes' and m['kind'] == 'executive' and m['state'] != 'closing':
            raise Gate('The minutes of a meeting with the founder are written when the founder ends it.')
        if a.kind != 'agenda' and not m.get('agenda'):
            raise Gate('The agenda comes first.')
        run = str(a.run or '')
        g = self.BR_RUN.match(run)
        if not g or g.group(1) != m['id'] or g.group(2) != by or g.group(3) != a.kind:
            raise Gate(f"{run or '(none)'}: every contribution names its own run record (02_Workforce/Boardroom/Runs/), "
                       f"for {m['id']}, {by}, {a.kind}.")
        rp = os.path.join(self.br_runs, run)
        if not os.path.exists(rp):
            raise Gate(f'no run record {run}: a contribution comes only from a team member\'s own run')
        rec = self.load(rp)
        so = rec.get('output')
        if rec.get('meeting') != m['id'] or rec.get('by') != by or rec.get('kind') != a.kind or not rec.get('ok') \
                or not isinstance(so, dict) or self.br_sha(so) != rec.get('output_sha'):
            raise Gate(f"{run} is not a finished {a.kind} run by {self.who(by)} for {m['id']}.")
        if any(e.get('run') == run for e in m['entries']):
            raise Gate(f'{run} is already filed.')
        clean = self.br_clean(a.kind, so)
        live = {}
        if a.kind in ('discussion', 'position', 'summary'):
            clean, live = self.br_live_check(m, by, a, clean)
        steps = rec.get('steps') or []
        e = {'n': len(m['entries']) + 1, 'at': now(), 'by': by, 'by_name': self.who(by), 'kind': a.kind, 'round': int(a.round or 1),
             'run': run, 'run_at': rec.get('started'), 'model': rec.get('model'), 'cost_usd': rec.get('cost_usd'),
             'files_read': sorted({s.get('file') for s in steps if s.get('tool') == 'Read' and s.get('file') and not s.get('refused')}),
             'refused': len(rec.get('refused') or []), 'reads_as': rec.get('reads_as')} | clean
        if a.answering:
            e['answering'] = int(a.answering)
        e |= live
        m['entries'].append(e)
        if a.kind == 'agenda':
            m['agenda'] = {'at': e['at'], 'run': run, 'n': e['n']}
            if m['state'] == 'called':
                m['state'] = 'in_session'
        if a.kind == 'minutes':
            m['minutes'] = {'at': e['at'], 'run': run, 'n': e['n']}
        m['runs'].append(run)
        m['cost_usd'] = round(float(m.get('cost_usd') or 0) + float(rec.get('cost_usd') or 0), 4)
        self.audit(by, 'meeting_contribution', m['id'], {'n': e['n'], 'kind': a.kind, 'run': run, 'sha': rec['output_sha'][:16]})
        self.save_meeting(m)
        return m, e

    def meeting_state(self, a):
        """boardroom.py: who is speaking now, the meeting's next state, or a line from the HQ (never anyone's words)."""
        m = self.load_meeting(a.meeting)
        if a.working is not None:
            if a.working in ('', 'none'):
                m['working'] = None
            else:
                ids = []
                for x in [y.strip() for y in str(a.working).split(',') if y.strip()][:8]:
                    rid = self.role(x)['id']
                    if rid not in ids:
                        ids.append(rid)
                first = [self.who(x).split(' · ')[0] for x in ids]
                m['working'] = {'who': ids[0], 'name': self.who(ids[0]) if len(ids) == 1 else ', '.join(first[:-1]) + ' and ' + first[-1],
                                'since': now(), 'doing': ' '.join(str(a.doing or '').split())[:120]}
                if len(ids) > 1:
                    m['working']['whos'] = ids
        if a.state:
            ok = {'called': ('proposed',), 'in_session': ('called', 'answering', 'waiting_for_you'),
                  'waiting_for_you': ('in_session', 'answering'), 'closing': ('in_session', 'answering')}
            if a.state == 'closing' and m['kind'] == 'executive':
                raise Gate('Only the founder ends a meeting they are in.')
            if a.state not in ok or m['state'] not in ok[a.state]:
                raise Gate(f"{m['id']} cannot go from {m['state']} to {a.state} here.")
            if a.state == 'called':   # the team starts a meeting the minutes proposed: from now it counts as theirs today
                n = self.br_team_calls_today(skip=m['id'])
                if n >= int(self.br_cfg()['member_meetings_per_day']):
                    raise Gate(f"The team has called {n} meetings today, the most for a day (02_Workforce/boardroom.json, "
                               'member_meetings_per_day). The founder can start it at any time.')
                m['called_at'], m['started_by'] = now(), 'team'
            m['state'] = a.state
            if a.state == 'waiting_for_you':
                m['working'] = None
        if a.note:
            m['entries'].append({'n': len(m['entries']) + 1, 'at': now(), 'by': 'hq', 'by_name': 'HQ', 'kind': 'hq',
                                 'body': ' '.join(str(a.note).split())[:700]})
        if getattr(a, 'announce', False) and m['state'] == 'waiting_for_you' and m['kind'] == 'executive' \
                and m['called_by'] != 'founder' and not m['outcomes'].get('announced'):
            sch = m['schedule'] or {}
            when = (f" It is set for {datetime.datetime.fromisoformat(sch['at']).astimezone(TZ):%a %b %-d at %H:%M}."
                    if sch.get('at') else ' It is ready whenever you are.')
            t = self.br_post(subject=f"Boardroom: {m['subject']}", links=[m['id']], origin=[m['id']],
                             body=f"Your meeting “{m['subject']}” is ready in the Boardroom. The team has presented.{when}",
                             context=f"Boardroom · {m['id']}")
            m['outcomes']['announced'] = now()
            m['outcomes']['inbox'] = t['id']
        self.save_meeting(m)
        return m

    def br_post(self, **kw):
        ns = argparse.Namespace(sender='cos', to='founder', thread=None, subject='', body=None, body_file=None, kind='update',
                                priority='normal', needs_you=False, context=None, action=None, links=None, aq=None, ref=None,
                                attach=None, no_auto_reply=True, box=None, origin=None, for_review=None)
        for k, v in kw.items():
            setattr(ns, k, v)
        return self.inbox_post(ns)

    def cards_today(self):
        today = datetime.datetime.now(TZ).date().isoformat()
        return sum(1 for d in self.decisions_all() if self.br_day(d.get('created')) == today)

    def meeting_cards(self, m):
        """Files a meeting's waiting decisions as cards in Approvals, within three new cards a day (rules 14.5)."""
        limit, filed = int(self.br_cfg()['cards_per_day']), []
        tomorrow = (datetime.datetime.now(TZ) + datetime.timedelta(days=1)).date().isoformat()
        for q in m['outcomes']['card_queue']:
            if q.get('card'):
                continue
            if self.cards_today() >= limit:
                q['waits_until'] = max(q.get('waits_until') or '', tomorrow)
                continue
            title = q['decision'].rstrip(' .')
            title = title if title.endswith('?') else title + '?'
            owner = q.get('owner') or 'cos'
            try:
                r = self.role(owner)
                owner = r['id'] if (r['id'] == 'cos' or self.br_can_meet(r)) else 'cos'
            except Gate:
                owner = 'cos'
            d = self.decision_add(argparse.Namespace(
                by='cos', title=title[:160], doc=None, thread=m['outcomes'].get('inbox'), due=None, install=None, build=None,
                agent=None, agent_prompt=None, task_owner=owner,
                task_title=f"Carry out the founder's decision from {m['id']}: {q['decision'][:160]}",
                detail=(f"From the meeting {m['id']} “{m['subject']}” ({local_day(m['created'])}). The team recommends: "
                        f"{q.get('recommended') or '—'}. Why: {q.get('why') or '—'}"),
                on_confirm=(f"Your decision is recorded as the team recommends: {q.get('recommended') or 'yes'}. The card itself "
                            "sends, pays, publishes and books nothing. The work it needs becomes a Team task.")))
            q['card'], q['filed'] = d['id'], now()
            q.pop('waits_until', None)
            m['outcomes']['cards'].append(d['id'])
            filed.append(d['id'])
        return filed

    def meeting_cards_all(self):
        out = []
        for m in self.meetings():
            if any(not q.get('card') for q in (m.get('outcomes') or {}).get('card_queue') or []):
                got = self.meeting_cards(m)
                self.save_meeting(m)
                out += [(m['id'], d) for d in got]
        return out

    def meeting_connect(self, a):
        """After the minutes: action items become Team tasks, decisions become cards (or wait, dated), the founder gets one
        message (My Inbox) or the participants one conversation (Staff Inbox), a proposed next meeting is filed. Then the
        meeting is closed. Running it again changes nothing."""
        m = self.load_meeting(a.meeting)
        if not m.get('minutes'):
            raise Gate(f"{m['id']} has no minutes yet.")
        out = m['outcomes']
        if out.get('connected') == m['minutes']['run']:
            return m
        mins = next(e for e in m['entries'] if e.get('run') == m['minutes']['run'])
        today = datetime.datetime.now(TZ).date().isoformat()
        tasks = []
        for ai in mins.get('action_items') or []:
            try:
                r = self.role(ai.get('owner') or 'cos')
            except Gate:
                r = self.role('cos')
            if not (r['id'] == 'cos' or self.br_can_meet(r)):
                r = self.role('cos')
            due = ai.get('due') if re.match(r'^\d{4}-\d{2}-\d{2}$', str(ai.get('due') or '')) and ai['due'] >= today else None
            t = self.task_add(argparse.Namespace(
                title=ai['what'][:300], owner=r['id'], source_of='team', due=due, links=[m['id']], handoff_to='cos',
                source=f"Boardroom {m['id']} · an action item from “{m['subject']}”"))
            tasks.append(t['id'])
        out['tasks'] += tasks
        for d in mins.get('decisions_required') or []:
            if d.get('decision'):
                out['card_queue'].append({'decision': d['decision'], 'recommended': d.get('recommended'), 'why': d.get('why'),
                                          'kind': d.get('kind'), 'owner': d.get('owner'), 'queued': now(), 'card': None})
        cards = self.meeting_cards(m)
        waiting = [q for q in out['card_queue'] if not q.get('card')]
        facts = []
        if cards:
            facts.append(f"{len(cards)} decision{'s' if len(cards) > 1 else ''} for you in Approvals ({', '.join(cards)}).")
        if waiting:
            facts.append(f"{len(waiting)} more go to Approvals on {datetime.date.fromisoformat(waiting[0]['waits_until']):%a %b %-d} "
                         '(three new cards a day).')
        if tasks:
            facts.append(f"Tasks: {', '.join(tasks)}.")
        body = mins['headline'] + ('\n\n' + ' '.join(facts) if facts else '')
        links = [m['id']] + cards + tasks
        if m['kind'] == 'executive' or m['called_by'] == 'founder':
            t = self.br_post(thread=out.get('inbox'), subject=f"Minutes: {m['subject']}", body=body, links=links,
                             context=f"Boardroom · {m['id']} · the minutes are in the Boardroom")
            out['inbox'] = t['id']
        else:
            review = None
            if out['card_queue'] or mins.get('disagreements'):
                review = ('Decisions for the founder' if out['card_queue'] else 'An open disagreement') + f" from {m['id']}."
            t = self.br_post(box='staff', to=','.join(m['participants']), subject=f"Meeting notes · {m['subject']}"[:200],
                             body=body, links=links, origin=[m['id']], for_review=review)
            out['staff'] = t['id']
        nm = mins.get('next_meeting')
        if nm and nm.get('subject'):
            try:
                p = self.meeting_call(argparse.Namespace(by='cos', kind='internal', subject=nm['subject'], with_=nm.get('with') or '',
                                                         purpose=nm.get('why'), agenda_item=None, origin=[m['id']], at=None,
                                                         minutes=45, propose=True))
                out['proposed'].append(p['id'])
            except Gate as e:
                m['entries'].append({'n': len(m['entries']) + 1, 'at': now(), 'by': 'hq', 'by_name': 'HQ', 'kind': 'hq',
                                     'body': f"The next meeting the minutes propose was not filed: {str(e)[:300]}"})
        out['connected'], out['connected_at'] = m['minutes']['run'], now()
        m['state'], m['working'] = 'closed', None
        if self.br_presented(m):   # the final presentation, archived for Boardroom › Presentation Library
            try:
                out['deck'] = self.br_deck_archive(m)
            except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ImportError) as e:
                m['entries'].append({'n': len(m['entries']) + 1, 'at': now(), 'by': 'hq', 'by_name': 'HQ', 'kind': 'hq',
                                     'body': f"The presentation was not archived: {str(e)[:300]}"})
        self.audit('cos', 'meeting_connect', m['id'], {'tasks': tasks, 'cards': cards, 'waiting': len(waiting),
                                                       'inbox': out.get('inbox'), 'staff': out.get('staff')})
        self.save_meeting(m)
        return m

    def br_runs_today(self):
        if not os.path.isdir(self.br_runs):
            return 0
        day = datetime.datetime.now(TZ).strftime('%Y%m%d')
        return sum(1 for f in os.listdir(self.br_runs) if f.startswith(day + '_') and f.endswith('.json'))

    def br_scrub(self, x, key=''):
        if key in ('run', 'ref', 'at', 'created', 'updated', 'run_at', 'since', 'queued', 'filed', 'connected_at', 'announced', 'set_at'):
            return x
        if isinstance(x, str):
            return self.PHONE.sub('[phone withheld]', self.EMAIL.sub('[email withheld]', x))
        if isinstance(x, list):
            return [self.br_scrub(y) for y in x]
        if isinstance(x, dict):
            return {k: self.br_scrub(v, k) for k, v in x.items()}
        return x

    # ---------- Presentation Mode (since Thu Dec 17, 2026; the founder: "Automatically prepare a presentation for every
    # executive meeting using actual team contributions and verified information.") ----------
    def br_deck_mod(self):
        tools = os.path.dirname(os.path.abspath(__file__))
        if tools not in sys.path:
            sys.path.insert(0, tools)
        import boardroom_deck   # the slide builder and its PowerPoint writer (same folder; it writes no member's words of its own)
        return boardroom_deck

    def actions_status(self):
        """Fri Dec 18, 2026: the action made from each approved decision (02_Workforce/tools/actions.py), read with this gate's
        own session (a second one in this process would wait for the lock for ever). The page and meetings go on without them."""
        try:
            tools = os.path.dirname(os.path.abspath(__file__))
            if tools not in sys.path:
                sys.path.insert(0, tools)
            import actions
            return actions.status(self.root, wf=self)
        except Exception as e:  # noqa: BLE001
            print(f'note: the actions from approved decisions were not read: {e}', file=sys.stderr)
            return []

    def br_deck_ctx(self, decisions=None, tasks=None):
        inc = None
        f = self.p('Interface', 'hq-income-data.js')
        if not self.test and os.path.exists(f):   # verified money figures: the plan, and cleared payments only
            try:
                with open(f, encoding='utf-8') as fh:
                    t = fh.read()
                inc = json.loads(t[t.index('{'):t.rstrip().rstrip(';').rindex('}') + 1])
            except (OSError, ValueError):
                inc = None
        return {'root': self.root, 'now': now(), 'income': inc,
                'roles': {r['id']: {'name': r.get('name'), 'title': r.get('title'), 'dept': r.get('dept')} for r in self.reg['roles']},
                'decisions': decisions if decisions is not None else [self.d_view(d) for d in self.decisions_all()],
                'tasks': tasks if tasks is not None else self.tasks()['items'], 'actions': self.actions_status()}

    def br_deck_file(self, m, ext):
        day = self.br_day(((m.get('schedule') or {}).get('at')) or m.get('created'))
        return os.path.join(self.boardroom, 'Presentations', f"{day}_{m['id']}.{ext}")

    @staticmethod
    def br_presented(m):
        return m.get('kind') == 'executive' and any(e.get('kind') == 'presentation' for e in m.get('entries') or [])

    def br_deck(self, m, ctx=None):
        """A meeting's presentation: its archived copy once the meeting closed, otherwise built now from the meeting's record."""
        j = self.br_deck_file(m, 'json')
        if m.get('state') == 'closed' and os.path.exists(j):
            return self.load(j) | {'archived': os.path.relpath(j, self.root)}
        return self.br_deck_mod().build(self.br_scrub(m), ctx or self.br_deck_ctx())

    def br_logo(self):
        f = self.p('01_Company_Brain', 'Brand_Assets', 'Originals', 'Luminous Cyan Star Compass Emblem.png')
        return f if os.path.exists(f) else None   # the official file, scaled only

    def br_deck_archive(self, m):
        """At close: the final presentation goes to Boardroom › Presentations, read-only, and is never overwritten."""
        j, x = self.br_deck_file(m, 'json'), self.br_deck_file(m, 'pptx')
        if os.path.exists(j):
            return os.path.relpath(j, self.root)
        os.makedirs(os.path.dirname(j), exist_ok=True)
        d = self.br_deck_mod().build(self.br_scrub(m), self.br_deck_ctx())
        d['archived_at'] = now()
        self.br_deck_mod().pptx(d, x, self.br_logo())
        os.chmod(x, 0o400)
        self.save(j, d)
        os.chmod(j, 0o400)
        self.audit('cos', 'meeting_deck_archived', m['id'], {'slides': len(d['slides']), 'json': os.path.relpath(j, self.root)})
        return os.path.relpath(j, self.root)

    def meeting_deck(self, a):
        """A meeting's presentation as .pptx or .json, written outside the HQ (the app saves it where the founder chooses)."""
        m = self.load_meeting(a.meeting)
        if not self.br_presented(m):
            raise Gate(f"{m['id']} has no presentation: presentations are prepared for executive meetings once a member has presented.")
        out = os.path.abspath(a.out)
        where = os.path.realpath(os.path.dirname(out))
        if where == self.root or where.startswith(self.root + os.sep) or where == HQ or where.startswith(HQ + os.sep):
            raise Gate('Write the presentation outside the HQ folder. The app saves a copy where the founder chooses.')
        if not out.endswith('.' + a.format):
            raise Gate(f'The file name must end in .{a.format}.')
        d = self.br_deck(m)
        if a.format == 'pptx':
            n = self.br_deck_mod().pptx(d, out, self.br_logo())
        else:
            with open(out + '.part', 'w', encoding='utf-8') as fh:
                json.dump(d, fh, ensure_ascii=False, indent=1)
            os.replace(out + '.part', out)
            n = len(d['slides'])
        return {'meeting': m['id'], 'slides': n, 'out': out}

    # ---------- Live discussions (since Thu Dec 17, 2026; the founder: "Every contribution must originate from an actual agent
    # response. Never fabricate conversations or simulate participation that did not occur.") ----------
    def br_to_name(self, x):
        if x == 'all':
            return 'everyone'
        if x == 'founder':
            return 'you'
        try:
            return self.who(x).split(' · ')[0]
        except Gate:
            return x

    @staticmethod
    def br_live_trigger(e):
        """The founder's entry that sets the team talking in a live discussion: Open discussion, the next topic while a
        discussion is open, words to everyone, or words said in the open discussion."""
        if not e or e.get('by') != 'founder':
            return False
        if e.get('kind') in ('discuss', 'topic'):
            return bool(e.get('opens'))
        return e.get('kind') == 'founder' and bool(e.get('rounds'))

    def br_live_founder(self, m, a, e):
        """The founder's live-discussion presses (meeting-founder: the HQ app only). Nothing here decides anything: a motion
        records where the team stands; the founder decides on cards in Approvals."""
        if m['state'] in ('proposed', 'called') or not m.get('agenda'):
            raise Gate('This meeting has not opened yet: the chair opens it with the agenda.')
        cfg = self.br_cfg()
        d = m.setdefault('discussion', {'open': False, 'paused': False, 'mode': 'join'})
        about = ' '.join(str(a.about or '').split())[:300]
        if a.action in ('discuss', 'next_topic'):
            topic = ' '.join(str(a.body or '').split())
            if a.action == 'next_topic' and not topic:
                ag = next((x for x in m['entries'] if x.get('n') == (m.get('agenda') or {}).get('n')), {})
                titles = [x.get('title') for x in ag.get('items') or [] if x.get('title')]
                i = int(d.get('agenda_i', -1)) + 1
                if i >= len(titles):
                    raise Gate('That was the last agenda item. Name the next topic.')
                topic, d['agenda_i'] = titles[i], i
            if not topic or len(topic) > 300:
                raise Gate('Name the topic, in at most 300 characters.')
            if a.action == 'discuss':
                d['open'], d['paused'] = True, False
            opens = bool(d.get('open'))
            e |= {'kind': 'discuss' if a.action == 'discuss' else 'topic', 'body': topic, 'opens': opens, 'topic': e['n'],
                  'rounds': int(cfg['discussion_rounds_max']) if opens else 0}
            d['topic'] = {'n': e['n'], 'title': topic, 'at': e['at']}
            if opens:
                m['state'] = 'answering'
        elif a.action == 'motion':
            body = ' '.join(str(a.body or '').split())
            if not body or len(body) > 600:
                raise Gate('Put the motion in at most 600 characters.')
            e |= {'kind': 'motion', 'body': body}
            d['motion'] = {'n': e['n'], 'text': body, 'at': e['at']}
            m['state'] = 'answering'
        elif a.action == 'summarize':
            if not any(x.get('kind') in ('discussion', 'answer', 'position') for x in m['entries']):
                raise Gate('There is no discussion to sum up yet.')
            e |= {'kind': 'summarize', 'body': 'You asked the chair to sum up the discussion.'}
            m['state'] = 'answering'
        elif a.action in ('observe', 'join'):
            d['mode'] = a.action
            e |= {'kind': a.action, 'body': 'You are observing: the team talks among themselves and asks you only what only you can answer.'
                  if a.action == 'observe' else 'You joined the conversation.'}
        else:   # pause, resume
            if not d.get('open'):
                raise Gate('No discussion is open.')
            d['paused'] = a.action == 'pause'
            e |= {'kind': a.action, 'body': 'You paused the discussion: nobody new starts speaking until you resume. Replies already on '
                  'their way still arrive.' if a.action == 'pause' else 'You resumed the discussion.'}
            if a.action == 'resume':
                m['state'] = 'answering'
        if about:
            e['about'] = about

    def br_live_check(self, m, by, a, clean):
        """A discussion message (or a pass), a position on the motion or the chair's summary: which of the founder's presses it
        answers, and the meeting's limits. Returns the contribution to file and the fields HQ adds (trigger, topic)."""
        trig = next((x for x in m['entries'] if x.get('n') == int(a.trigger or 0)), None)
        if not trig or trig.get('by') != 'founder':
            raise Gate(f"--trigger: the number of the founder's entry this {a.kind} answers")
        d, cfg = m.get('discussion') or {}, self.br_cfg()
        extra = {'trigger': trig['n']}
        mine = lambda k: [x for x in m['entries'] if x.get('kind') == k and x.get('trigger') == trig['n']]
        if a.kind == 'summary':
            if by != m['chair']:
                raise Gate('The chair sums up a discussion.')
            if trig.get('kind') not in ('summarize', 'discuss', 'topic'):
                raise Gate(f"[{trig['n']}] does not ask for a summary.")
            if mine('summary'):
                raise Gate(f"[{trig['n']}] has its summary already.")
            return clean, extra
        if a.kind == 'position':
            if trig.get('kind') != 'motion' or (d.get('motion') or {}).get('n') != trig['n']:
                raise Gate('A position is given on the open motion only.')
            if by == m['chair'] or by not in m['participants']:
                raise Gate('The members in the meeting give positions; the chair keeps the vote.')
            if any(x.get('by') == by for x in mine('position')):
                raise Gate(f"{self.who(by)} has already given a position on this motion.")
            return clean, extra
        if not self.br_live_trigger(trig):
            raise Gate(f"[{trig['n']}] does not open a discussion round.")
        rnd = int(a.round or 1)
        if not 1 <= rnd <= int(trig.get('rounds') or 1):
            raise Gate(f"[{trig['n']}] allows {trig.get('rounds') or 1} round(s).")
        if by == m['chair'] or by not in m['participants']:
            raise Gate('The members in the meeting speak in its discussion; the chair sums it up.')
        if any(x.get('round') == rnd and x.get('by') == by for x in mine('discussion')):
            raise Gate(f"{self.who(by)} has already spoken or passed in this round.")
        extra['topic'] = trig.get('topic') or trig['n']
        if clean['speak'] == 'pass':
            return {k: v for k, v in clean.items() if k in ('speak', 'reason')}, extra
        if not clean.get('say'):
            raise Gate('Say something, or pass.')
        said = [x for x in m['entries'] if x.get('kind') == 'discussion' and x.get('speak') == 'speak' and x.get('topic') == extra['topic']]
        if len(said) >= int(cfg['discussion_messages_max']):
            raise Gate(f"This topic has had {len(said)} contributions, the most for one topic (02_Workforce/boardroom.json, "
                       'discussion_messages_max). Move to the next topic or ask the chair to sum up.')
        if sum(1 for x in said if x.get('by') == by) >= int(cfg['discussion_turns_max']):
            raise Gate(f"{self.who(by)} has spoken {cfg['discussion_turns_max']} times on this topic, the most for one member.")
        names = {}
        for x in [m['chair']] + m['participants']:
            names[x] = x
            try:
                names[self.who(x).split(' · ')[0].lower()] = x
            except Gate:
                pass
        names |= {'founder': 'founder', 'mikylah': 'founder', 'mikylah': 'founder', 'all': 'all', 'everyone': 'all'}
        clean, to = dict(clean), []
        for x in clean.get('to') or []:
            x = names.get(x.strip().lower())
            if x and x != by and x not in to:
                to.append(x)
        clean.pop('to', None)
        if to:
            clean['to'] = to
        if clean.get('builds_on') and not any(x.get('n') == clean['builds_on'] for x in m['entries']):
            clean.pop('builds_on')
        return clean, extra

    def br_status(self):
        cfg, av = self.br_cfg(), self.availability()
        slot = self.next_slot()
        return {'enabled': cfg.get('enabled') is True, 'limits': {k: cfg[k] for k in ('runs_per_day', 'max_participants',
                'second_round_max', 'answerers_max', 'member_meetings_per_day', 'cards_per_day', 'budget_usd', 'parallel_runs',
                'discussion_rounds_max', 'discussion_messages_max', 'discussion_turns_max', 'meeting_runs_max')},
                'runs_today': self.br_runs_today(), 'cards_today': self.cards_today(),
                'availability': {'windows': av.get('windows', []), 'note': av.get('note', ''), 'set_at': av.get('set_at')},
                'next_slot': slot.isoformat(timespec='minutes') if slot else None,
                'members': [r['id'] for r in self.reg['roles'] if self.br_can_meet(r)]}

    def entry_md(self, e):
        who = 'You' if e.get('by') == 'founder' else (e.get('by_name') or e.get('by'))
        head = f"## [{e['n']}] {who} · {str(e.get('kind')).replace('_', ' ')}" + (f" · round {e['round']}" if e.get('round', 1) > 1 else '') \
            + f" · {str(e.get('at'))[:16].replace('T', ' ')}"
        L = [head, '']
        if e.get('run'):
            L += [f"_Own run `{e['run']}` · {e.get('model') or 'model not reported'} · read {len(e.get('files_read') or [])} file(s)"
                  + (f" · {e['refused']} refused" if e.get('refused') else '') + '_', '']
        if e.get('speak') == 'pass':
            L += ['_Passed' + (f": {e['reason']}" if e.get('reason') else '') + '_', '']
        for key in ('body', 'summary', 'headline', 'say'):
            if e.get(key):
                L += [e[key], '']
        if e.get('about'):
            L += [f"**About:** {e['about']}", '']
        if e.get('to'):
            L += [('**Asked:** ' if e.get('by') == 'founder' else '**To:** ') + ', '.join(self.br_to_name(x) for x in e['to']), '']
        if e.get('task'):
            L += [f"**Task:** {e['task']} for {self.who(e['owner']).split(' · ')[0]}" + (f", due {e['due']}" if e.get('due') else ''), '']
        for key, label in self.BR_LABELS.items():
            v = e.get(key)
            if not v or (key == 'reason' and e.get('speak') == 'pass'):
                continue
            if isinstance(v, bool):
                continue
            if isinstance(v, int):
                L += [f"**{label}:** [{v}]", '']
            elif isinstance(v, str):
                L += [f"**{label}:** {v}", '']
            elif isinstance(v, dict):
                L += [f"**{label}:** " + ' · '.join(f"{k}: {x}" for k, x in v.items()), '']
            else:
                L.append(f"**{label}:**")
                L += ['- ' + (x if isinstance(x, str) else ' — '.join(f"{x[k]}" for k in x)) for x in v]
                L.append('')
        return L

    def meeting_md(self, m):
        sch = m.get('schedule') or {}
        L = [f"# {m['id']} · {m['subject']}", '',
             f"**{'Executive meeting, with the founder' if m['kind'] == 'executive' else 'Internal strategy meeting'}** · "
             f"**State:** {m['state'].replace('_', ' ')} · **Called by:** {m['called_by_name']}, {local_day(m['created'])}"
             + (' · **Fictional test**' if m.get('test') else ''), '',
             f"**Chair:** {self.who(m['chair'])} · **Participants:** " + ', '.join(self.who(x) for x in m['participants']), '',
             ('**Scheduled:** ' + local_day(sch['at']) + f" ({sch.get('minutes')} minutes, {sch.get('how')})" if sch.get('at')
              else '**Scheduled:** ready when you are'), '']
        if m.get('purpose'):
            L += ['**Purpose:** ' + m['purpose'], '']
        if m.get('agenda_items'):
            L += ['**Asked to cover:**'] + ['- ' + x for x in m['agenda_items']] + ['']
        if m.get('origin'):
            L += ['**From:** ' + ', '.join(m['origin']), '']
        for e in m['entries']:
            L += self.entry_md(e)
        o = m.get('outcomes') or {}
        outs = []
        if o.get('tasks'):
            outs.append('Tasks: ' + ', '.join(o['tasks']))
        if o.get('cards'):
            outs.append('Cards in Approvals: ' + ', '.join(o['cards']))
        w = [q for q in o.get('card_queue') or [] if not q.get('card')]
        if w:
            outs.append(f"Decisions waiting for a card: {len(w)}")
        for k, label in (('inbox', 'My Inbox'), ('staff', 'Staff Inbox'), ('calendar', 'Calendar')):
            if o.get(k):
                outs.append(f"{label}: {o[k]}")
        if o.get('proposed'):
            outs.append('Next meeting proposed: ' + ', '.join(o['proposed']))
        if outs:
            L += ['## Outcomes', ''] + ['- ' + x for x in outs] + ['']
        L.append(f"_{len(m.get('runs') or [])} run(s) · usage the runs reported: about US${float(m.get('cost_usd') or 0):.2f}_")
        return '\n'.join(L) + '\n'

    def render(self, out):
        try:   # Drafts first: a draft whose own file changed gets its next version, and new drafts are found
            scan = self.draft_scan()
            scan_error = None
        except (OSError, ValueError, Gate) as e:
            scan, scan_error = ([], []), str(e)[:300]
        runs = self.runs()['items']
        last = {}
        for r in runs:
            if r['ok']:
                last[r['agent']] = r
        sched = self.load(self.p('02_Workforce', 'schedules.json'), {'items': []})['items']
        roles = []
        # Fri Dec 18, 2026 (Prompt 02; rules 24): each member's function, how they really run, and their open task.
        tf = self.load(self.p('02_Workforce', 'team_functions.json'), {'functions': [], 'members': {}})
        fname = {f['key']: f['name'] for f in tf.get('functions', [])}
        owns = {}
        for f in tf.get('functions', []):
            owns.setdefault(f['owner'], []).append(f['name'])
        open_tasks = {}
        for t in sorted(self.tasks()['items'], key=lambda t: (t.get('due') or '9999', t['id'])):
            if t['state'] != 'done' and not t.get('test'):
                open_tasks.setdefault(t['owner'], []).append({'id': t['id'], 'title': t['title'], 'due': t.get('due'), 'state': t['state']})
        for r in self.reg['roles']:
            lr = last.get(r['id'])
            roles.append({k: r.get(k) for k in ('num', 'id', 'name', 'title', 'hq_id', 'agent', 'group', 'priority', 'reports_to', 'dept',
                                                 'status', 'summary', 'measure', 'needs', 'origin', 'paused', 'card', 'tools', 'outbox')}
                         | {'last_run': ({'at': lr['at'], 'kind': lr['kind'], 'summary': lr['summary'], 'output': lr.get('output')} if lr else None),
                            'schedules': [s for s in sched if r['id'] in s.get('agents', [])],
                            'function': ({'primary': fname.get(m.get('primary')), 'secondary': [fname[k] for k in m.get('secondary', []) if k in fname],
                                          'owns': owns.get(r['id'], []), 'mode': m.get('mode'), 'former': m.get('former_live_service')}
                                         if (m := tf.get('members', {}).get(r['id'])) else None),
                            'open_tasks': open_tasks.get(r['id'], [])[:3], 'open_count': len(open_tasks.get(r['id'], []))})
        items = []
        for it in self.items():
            v = self.current(it)
            rv = self.valid_reviews(it)
            text = self.draft_text(it, v)
            items.append({'id': it['id'], 'title': it['title'], 'by': it['by'], 'by_name': self.who(it['by']), 'type': it['type'],
                          'destination': it['destination'], 'cost': it['cost'], 'scope': it['scope'], 'risks': it['risks'],
                          'evidence': it['evidence'], 'links': it.get('links', []), 'state': it['state'], 'state_why': it.get('state_why', ''),
                          'v': v['v'], 'code': v['code'], 'draft_path': self.rel(os.path.join(self.queue, it['id'], v['draft'])),
                          'draft': text[:2400] + ('…' if len(text) > 2400 else ''),
                          'earlier': [self.earlier_version(it, x) for x in it['versions'][:-1]][-3:],
                          'reviews': {k: {'verdict': x['verdict'], 'said': x.get('agent_verdict'), 'notes': x['notes'][:900], 'auto': x['auto'], 'at': x['at'],
                                          'disagrees': x.get('disagrees_with_rules')} for k, x in rv.items()},
                          'decision': it['decision'], 'history': it['history'], 'versions': len(it['versions']), 'test': it['test'],
                          'created': it['created']})
        pl = sorted(self.pipeline()['items'], key=lambda o: -o['score'])
        res = self.results()['items']

        def tot(kind, basis):
            sums = {}
            for x in res:
                if x['kind'] == kind and x['basis'] == basis:
                    sums[x['unit']] = sums.get(x['unit'], 0) + float(x['amount'])
            return sums
        projected = {}
        for o in pl:
            if o['stage'] not in ('lost', 'won'):
                c = o['value']['currency']
                projected[c] = projected.get(c, 0) + float(o['value']['amount'] or 0)
        ok, n, why = self.verify_audit()
        data = {'generated': now(), 'fictional': self.test, 'external_actions_enabled': bool(self.pol.get('external_actions_enabled')),
                'roles': roles, 'extras': self.reg.get('extras', []), 'queue': items, 'pipeline': pl,
                'tasks': self.tasks()['items'], 'threads': self.threads(), 'schedules': sched, 'auto_reply': self.auto_reply_status(),
                'decisions': [self.d_view(d) for d in self.decisions_all()], 'followthrough': self.followthrough_status(),
                'measures': {'projected': projected, 'received': tot('receipt', 'documented'),
                             'savings_documented': tot('saving', 'documented'), 'savings_estimated': tot('saving', 'estimate'),
                             'time_documented': tot('time', 'documented'), 'time_estimated': tot('time', 'estimate')},
                'results': res[-20:], 'audit': {'ok': ok, 'entries': n, 'why': why},
                'weekly': self.load(self.p('00_Executive', 'Weekly_CEO_Meeting', 'index.json'), {'items': []})['items'],
                'deadlines': sorted(self.load(os.path.join(self.work, 'deadlines.json'), {'items': []})['items'], key=lambda x: x['date']),
                'drafts': [self.draft_view(d) for d in self.drafts()['items']],
                'meetings': [self.br_scrub(m) for m in self.meetings()], 'boardroom': self.br_status(), 'actions': self.actions_status(),
                'voices': self.voices_view(),
                'drafts_meta': {'categories': [list(x) for x in self.DRAFT_CATS], 'states': [list(x) for x in self.DRAFT_STATES],
                                'scan': {'new_versions': len(scan[0]), 'found': len(scan[1]), 'error': scan_error}}}
        decks, ctx = [], None
        for m in self.meetings():
            if not self.br_presented(m):
                continue
            try:
                if ctx is None:
                    ctx = self.br_deck_ctx(data['decisions'], data['tasks'])
                decks.append(self.br_deck(m, ctx))
            except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ImportError, Gate) as e:
                decks.append({'meeting': m['id'], 'subject': m.get('subject'), 'test': bool(m.get('test')), 'slides': [],
                              'error': f'This presentation could not be prepared: {str(e)[:300]}'})
        data['presentations'] = decks
        js = '/* Generated by 02_Workforce/tools/workforce.py render. Do not edit by hand. */\nwindow.HQ_WORKFORCE = ' + json.dumps(data, ensure_ascii=False, indent=0) + ';\n'
        self.write_text(out, js)
        os.chmod(out, 0o644)
        return data


def build_parser():
    p = argparse.ArgumentParser(prog='workforce.py')
    p.add_argument('--root', default=HQ, help='HQ root, or a test sandbox root')
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('propose')
    x.add_argument('--by', required=True); x.add_argument('--title', required=True); x.add_argument('--type', required=True)
    x.add_argument('--draft', required=True); x.add_argument('--destination'); x.add_argument('--cost', type=float, default=0)
    x.add_argument('--currency', default='CAD'); x.add_argument('--recurring', action='store_true'); x.add_argument('--scope', required=True)
    x.add_argument('--evidence', nargs='*'); x.add_argument('--risks', nargs='*'); x.add_argument('--links', nargs='*'); x.add_argument('--pipeline-ref')
    x = s.add_parser('review')
    x.add_argument('id'); x.add_argument('--by', choices=['rules', 'judge'], required=True); x.add_argument('--agent')
    x.add_argument('--verdict', choices=['pass', 'flag', 'block', 'concerns'], required=True); x.add_argument('--notes'); x.add_argument('--code')
    x.add_argument('--disagree', action='store_true'); x.add_argument('--run')
    x = s.add_parser('decide')
    x.add_argument('id'); g = x.add_mutually_exclusive_group(required=True)
    g.add_argument('--approve', action='store_true'); g.add_argument('--edits', action='store_true'); g.add_argument('--reject', action='store_true')
    x.add_argument('--words', required=True)
    x = s.add_parser('amend')
    x.add_argument('id'); x.add_argument('--draft'); x.add_argument('--destination'); x.add_argument('--cost', type=float)
    x.add_argument('--currency'); x.add_argument('--scope'); x.add_argument('--evidence', nargs='*'); x.add_argument('--note')
    x = s.add_parser('execute'); x.add_argument('id')
    x = s.add_parser('done'); x.add_argument('id'); x.add_argument('--words', required=True)
    x = s.add_parser('withdraw'); x.add_argument('id'); x.add_argument('--why', required=True)
    x = s.add_parser('show'); x.add_argument('id')
    s.add_parser('queue')
    x = s.add_parser('pipeline-add')
    x.add_argument('--org', required=True); x.add_argument('--type', required=True,
                   choices=['paid_enrolment', 'school_licence', 'sponsorship', 'funding', 'partnership', 'speaking', 'other'])
    x.add_argument('--source', required=True); x.add_argument('--owner', default='cro'); x.add_argument('--stage', default='identified')
    x.add_argument('--fit', type=int, required=True, choices=range(1, 6)); x.add_argument('--evidence-strength', type=int, required=True, choices=range(1, 6))
    x.add_argument('--effort', type=int, required=True, choices=range(1, 6)); x.add_argument('--value', type=float, default=0)
    x.add_argument('--currency', default='CAD'); x.add_argument('--value-method', required=True); x.add_argument('--evidence', nargs='*')
    x.add_argument('--next', required=True); x.add_argument('--follow-up', required=True); x.add_argument('--pitch')
    x = s.add_parser('pipeline-update')
    x.add_argument('id'); x.add_argument('--stage'); x.add_argument('--next-action'); x.add_argument('--follow-up')
    x.add_argument('--draft-pitch'); x.add_argument('--aq'); x.add_argument('--owner')
    s.add_parser('pipeline')
    x = s.add_parser('task-add')
    x.add_argument('--title', required=True); x.add_argument('--owner', required=True); x.add_argument('--source-of', default='founder')
    x.add_argument('--source'); x.add_argument('--due'); x.add_argument('--links', nargs='*'); x.add_argument('--handoff-to')
    x = s.add_parser('task-update')
    x.add_argument('id'); x.add_argument('--state', choices=['todo', 'doing', 'waiting', 'done', 'blocked'])
    x.add_argument('--note'); x.add_argument('--link'); x.add_argument('--outcome')
    x = s.add_parser('result-add')
    x.add_argument('--kind', choices=['receipt', 'saving', 'time'], required=True); x.add_argument('--amount', type=float, required=True)
    x.add_argument('--currency'); x.add_argument('--unit'); x.add_argument('--basis', choices=['documented', 'estimate'], required=True)
    x.add_argument('--source', required=True); x.add_argument('--owner', required=True); x.add_argument('--note')
    x = s.add_parser('log-run')
    x.add_argument('--agent', required=True); x.add_argument('--kind', choices=['smoke', 'real', 'test'], required=True)
    x.add_argument('--ok', choices=['yes', 'no'], required=True); x.add_argument('--summary', required=True); x.add_argument('--output'); x.add_argument('--at')
    x = s.add_parser('pause'); x.add_argument('--agent', required=True); x.add_argument('--words', required=True)
    x = s.add_parser('resume'); x.add_argument('--agent', required=True); x.add_argument('--words', required=True)
    x = s.add_parser('inbox-post')
    x.add_argument('--from', dest='sender', required=True); x.add_argument('--to', default='founder'); x.add_argument('--thread')
    x.add_argument('--subject', default=''); x.add_argument('--body'); x.add_argument('--body-file')
    x.add_argument('--kind', default='message', choices=list(WF.KINDS))
    x.add_argument('--priority', default='normal', choices=['low', 'normal', 'high', 'urgent']); x.add_argument('--needs-you', action='store_true')
    x.add_argument('--context'); x.add_argument('--action'); x.add_argument('--links', nargs='*'); x.add_argument('--aq')
    x.add_argument('--ref', help="the HQ page's reference for the founder's message, so the page can show it as filed")
    x.add_argument('--attach', action='append', help='an attachment the HQ app prepared for this message: _incoming/<ref>/<n>_<name>')
    x.add_argument('--no-auto-reply', action='store_true', help='kept so that older commands still work: since Tue Dec 15, 2026 '
                   'this tool never starts the automatic-reply helper (the HQ app starts it after the founder\'s Send)')
    x.add_argument('--box', choices=['staff'], help='start a Staff Inbox conversation between team members (with --to)')
    x.add_argument('--origin', action='append', help='where it came from: TH-#### (a conversation), T-#### (a task) or D-#### (a card)')
    x.add_argument('--for-review', help="Staff Inbox only: one line on why the founder may want to look at this conversation")
    x = s.add_parser('followups-inbox', help="at most one My Inbox line a day when Client Pipeline follow-ups are due or overdue")
    x.add_argument('--day', help='test copies only: the day to check (default: today in Toronto)')
    x = s.add_parser('inbox-event', help='a line from the HQ in a conversation (who asked whom, where an answer went)')
    x.add_argument('--thread', required=True); x.add_argument('--text', required=True); x.add_argument('--links', nargs='*')
    x.add_argument('--by')
    x = s.add_parser('inbox-state')
    x.add_argument('thread'); x.add_argument('--state'); x.add_argument('--read', action='store_true'); x.add_argument('--unread', action='store_true')
    s.add_parser('inbox')
    x = s.add_parser('rename'); x.add_argument('--agent', required=True); x.add_argument('--name', required=True); x.add_argument('--words', required=True)
    for name in ('decision-add', 'decision-revise'):
        x = s.add_parser(name)
        if name == 'decision-revise':
            x.add_argument('id'); x.add_argument('--note')
        x.add_argument('--by', default='cos'); x.add_argument('--title', required=name == 'decision-add'); x.add_argument('--detail')
        x.add_argument('--on-confirm', required=name == 'decision-add'); x.add_argument('--doc'); x.add_argument('--thread'); x.add_argument('--due')
        x.add_argument('--install', action='append', help='TARGET=SOURCE: a document a Confirm installs (repeat for each)')
        x.add_argument('--build', action='append', help='builder:FROM:TO, run again on the prepared copies after a Change')
        x.add_argument('--agent', help='a team member a Confirm asks to do the work, reading only'); x.add_argument('--agent-prompt')
        x.add_argument('--task-owner', help='a team member a Confirm gives a task to'); x.add_argument('--task-title')
        # Fri Dec 18, 2026, the Decision Centre: what the card explains, and the action a Confirm leads to
        for k in WF.D_BRIEF:
            x.add_argument(f'--{k}')
        x.add_argument('--urgency', choices=list(WF.D_URGENCY))
        x.add_argument('--action-owner'); x.add_argument('--action-due'); x.add_argument('--action-outcome')
    x = s.add_parser('decision-defer', help="only the HQ app: the founder's Defer")
    x.add_argument('id'); x.add_argument('--until', required=True)
    x = s.add_parser('decision-discuss', help="only the HQ app: the founder's Discuss in Boardroom")
    x.add_argument('id')
    x = s.add_parser('decision-record', help="only the HQ app's buttons: the founder's Confirm, Not confirm or Change")
    x.add_argument('id'); x.add_argument('--choice', required=True, choices=list(WF.D_CHOICES)); x.add_argument('--v', required=True)
    x.add_argument('--code', required=True); x.add_argument('--words')
    x = s.add_parser('decision-install'); x.add_argument('id')
    x = s.add_parser('decision-mark'); x.add_argument('id'); x.add_argument('--state', required=True, choices=['working', 'done', 'failed'])
    x.add_argument('--result'); x.add_argument('--doc'); x.add_argument('--by', default='cos')
    x = s.add_parser('decision-withdraw'); x.add_argument('id'); x.add_argument('--why', required=True)
    x = s.add_parser('decision-show'); x.add_argument('id')
    s.add_parser('decisions')
    # Drafts (Thu Dec 17, 2026)
    x = s.add_parser('draft-add', help='save a draft in Drafts: its file stays where it is, a read-only copy is version 1')
    x.add_argument('--title', required=True); x.add_argument('--category', required=True); x.add_argument('--author', required=True)
    x.add_argument('--file', required=True); x.add_argument('--status', choices=['in_progress', 'ready', 'approved', 'archived'])
    x.add_argument('--why'); x.add_argument('--links', nargs='*'); x.add_argument('--created'); x.add_argument('--note')
    x.add_argument('--approved-at'); x.add_argument('--approved-words'); x.add_argument('--approved-source'); x.add_argument('--by', default='cos')
    x = s.add_parser('draft-revise', help="a team member's new version of a draft, from a file")
    x.add_argument('id'); x.add_argument('--file', required=True); x.add_argument('--by', required=True); x.add_argument('--note')
    x.add_argument('--ready', action='store_true'); x.add_argument('--why')
    x = s.add_parser('draft-set', help='status in_progress, ready or archived; title, category or links')
    x.add_argument('id'); x.add_argument('--status'); x.add_argument('--why'); x.add_argument('--title'); x.add_argument('--category')
    x.add_argument('--links', nargs='*'); x.add_argument('--by', default='cos')
    # Call Mode (Fri Dec 18, 2026)
    x = s.add_parser('call-record', help="only the HQ app's Call Mode buttons: the founder's call outcome on a Client Pipeline prospect")
    x.add_argument('id'); x.add_argument('--outcome', required=True); x.add_argument('--notes', default=''); x.add_argument('--next-date')
    x.add_argument('--objection')
    x = s.add_parser('call-contacts', help='for Call Mode in the HQ app: the business contacts a prospect publishes on its own website')
    x.add_argument('id')
    # Costs (Fri Dec 18, 2026): only the HQ app's Record a cost and Correct
    x = s.add_parser('expense-record', help="only the HQ app's Record a cost: a cost the founder paid, in their words")
    x.add_argument('--date', required=True); x.add_argument('--what', required=True); x.add_argument('--amount', required=True)
    x.add_argument('--category', required=True); x.add_argument('--monthly', action='store_true'); x.add_argument('--follows')
    x.add_argument('--receipt')
    x = s.add_parser('expense-reverse', help="only the HQ app's Correct: a new entry that reverses one recorded cost")
    x.add_argument('id'); x.add_argument('--why', default='')
    x = s.add_parser('draft-remove', help='take drafts out of the register; their copies move to a folder outside the HQ (never an approved draft)')
    x.add_argument('ids', nargs='+'); x.add_argument('--why', required=True); x.add_argument('--to', required=True); x.add_argument('--by', default='cos')
    x = s.add_parser('draft-record', help="only the HQ app's buttons: the founder's Approve, Request revisions or Archive on a draft")
    x.add_argument('id'); x.add_argument('--choice', required=True); x.add_argument('--v', required=True); x.add_argument('--code', required=True)
    x.add_argument('--words')
    x = s.add_parser('draft-edit', help="only the HQ app's Save: the founder's own edit of a text draft")
    x.add_argument('id'); x.add_argument('--v', required=True); x.add_argument('--code', required=True); x.add_argument('--text-file', required=True)
    s.add_parser('draft-scan', help='new versions for drafts whose file changed; new drafts found by name or folder')
    x = s.add_parser('drafts', help='list the drafts'); x.add_argument('--category'); x.add_argument('--status')
    # the Boardroom (Thu Dec 17, 2026)
    x = s.add_parser('meeting-call', help='a meeting called by a team member or the Chief of Staff (the founder calls theirs in the HQ app)')
    x.add_argument('--by', required=True); x.add_argument('--kind', required=True, choices=list(WF.MEETING_KINDS))
    x.add_argument('--subject', required=True); x.add_argument('--purpose'); x.add_argument('--with', dest='with_', required=True)
    x.add_argument('--agenda-item', action='append'); x.add_argument('--origin', action='append'); x.add_argument('--at')
    x.add_argument('--minutes', type=int, default=45)
    x.add_argument('--propose', action='store_true', help='file it to start later: the team session or the founder starts it')
    x = s.add_parser('meeting-founder', help="only the HQ app's buttons: the founder's call, words, assignment, start, end or cancel")
    x.add_argument('--action', required=True, choices=list(WF.FOUNDER_ACTIONS)); x.add_argument('--ref', required=True)
    x.add_argument('--meeting'); x.add_argument('--kind', choices=list(WF.MEETING_KINDS)); x.add_argument('--subject')
    x.add_argument('--purpose'); x.add_argument('--with', dest='with_'); x.add_argument('--agenda-item', action='append')
    x.add_argument('--at'); x.add_argument('--minutes', type=int, default=45); x.add_argument('--body')
    x.add_argument('--says', choices=list(WF.FOUNDER_SAYS)); x.add_argument('--to'); x.add_argument('--owner'); x.add_argument('--due')
    x.add_argument('--about', help='the slide or point the founder means (Presentation Mode), at most 300 characters')
    x = s.add_parser('voices-save', help="only the HQ app's Save in Voice Settings: the founder's voice for each member")
    x.add_argument('--members-json', required=True)
    x = s.add_parser('availability-set', help="only the HQ app's Save: the times the founder is free for meetings")
    x.add_argument('--windows-json', required=True); x.add_argument('--note')
    x = s.add_parser('meeting-post', help="boardroom.py: a contribution, filed from the member's own run record exactly as returned")
    x.add_argument('--meeting', required=True); x.add_argument('--by', required=True)
    x.add_argument('--kind', required=True, choices=list(WF.ENTRY_KINDS)); x.add_argument('--run', required=True)
    x.add_argument('--round', type=int, default=1); x.add_argument('--answering', type=int)
    x.add_argument('--trigger', type=int, help="a discussion message, position or summary: the founder's entry it answers")
    x = s.add_parser('meeting-state', help='boardroom.py: who is speaking, the next state, or a line from the HQ')
    x.add_argument('--meeting', required=True); x.add_argument('--working'); x.add_argument('--doing'); x.add_argument('--state')
    x.add_argument('--note'); x.add_argument('--announce', action='store_true')
    x = s.add_parser('meeting-connect', help='after the minutes: tasks, cards, one Inbox or Staff Inbox message, a proposed next meeting')
    x.add_argument('--meeting', required=True)
    s.add_parser('meeting-cards', help="file the meetings' waiting decisions as cards, within three new cards a day")
    x = s.add_parser('meeting-show'); x.add_argument('id')
    s.add_parser('meetings')
    x = s.add_parser('meeting-slot', help="the next free time inside the founder's availability"); x.add_argument('--minutes', type=int, default=45)
    x = s.add_parser('meeting-deck', help="write an executive meeting's presentation as .pptx or .json, outside the HQ")
    x.add_argument('--meeting', required=True); x.add_argument('--format', choices=['pptx', 'json'], default='pptx'); x.add_argument('--out', required=True)
    x = s.add_parser('render'); x.add_argument('--out')
    s.add_parser('verify-audit')
    return p


def main(argv=None):
    a = build_parser().parse_args(argv)
    wf = WF(a.root)
    try:
        return _run(wf, a)
    finally:
        wf.close()


def _run(wf, a):
    try:
        c = a.cmd
        if c == 'propose':
            it = wf.propose(a)
            print(f"proposed {it['id']} v1 code {wf.current(it)['code']} · {it['state']}")
        elif c == 'review':
            it, rec = wf.review(a)
            print(f"{it['id']} {a.by} review on v{rec['v']} ({rec['code']}): {rec['verdict']} · now {it['state']}")
            for ch in rec['auto']:
                print(f"  auto {ch['result']}: {ch['id']} · {ch['why']}")
        elif c == 'decide':
            it = wf.decide(a)
            print(f"{it['id']} decision recorded: {it['decision']['outcome']} · now {it['state']}")
        elif c == 'amend':
            it, changed, inv = wf.amend(a)
            v = wf.current(it)
            print(f"{it['id']} now v{v['v']} code {v['code']} · changed: {', '.join(changed)} · earlier reviews/approval void: {inv} · now {it['state']}")
        elif c == 'execute':
            wf.execute(a)
        elif c == 'done':
            print(wf.done(a)['state'])
        elif c == 'withdraw':
            print(wf.withdraw(a)['state'])
        elif c == 'show':
            it = wf.refresh_state(wf.load_item(a.id))
            print(json.dumps(it, ensure_ascii=False, indent=1))
        elif c == 'queue':
            for it in wf.items():
                v = wf.current(it)
                print(f"{it['id']} v{v['v']} {v['code']} {it['state']:<18} {it['title']}")
        elif c == 'pipeline-add':
            o, created = wf.pipeline_add(a)
            print(('created ' if created else 'exists, no duplicate created: ') + f"{o['id']} {o['org']} ({o['type']}) score {o['score']} seen {o['seen_count']}x")
        elif c == 'pipeline-update':
            o = wf.pipeline_update(a)
            print(f"{o['id']} updated · stage {o['stage']} · score {o['score']}")
        elif c == 'pipeline':
            for o in sorted(wf.pipeline()['items'], key=lambda o: -o['score']):
                print(f"{o['id']} score {o['score']:>2} {o['stage']:<12} {o['org']} ({o['type']}) {o['value']['currency']} {o['value']['amount']:g} estimate · next: {o['next_action']} by {o['follow_up']}")
        elif c == 'task-add':
            t = wf.task_add(a)
            print(f"{t['id']} → {t['owner']}: {t['title']}")
        elif c == 'task-update':
            t = wf.task_update(a)
            print(f"{t['id']} {t['state']}")
        elif c == 'result-add':
            r = wf.result_add(a)
            print(f"{r['id']} {r['kind']} {r['amount']:g} {r['unit']} ({r['basis']})")
        elif c == 'log-run':
            r = wf.log_run(a)
            print(f"run logged: {r['agent']} {r['kind']} ok={r['ok']} at {r['at']}")
        elif c == 'pause':
            r = wf.set_paused(a.agent, True, a.words)
            print(f"paused {r['id']}")
        elif c == 'resume':
            r = wf.set_paused(a.agent, False, a.words)
            print(f"resumed {r['id']}")
        elif c == 'inbox-post':
            t = wf.inbox_post(a)
            print(f"{t['id']} · {t['state']} · {len(t['messages'])} message(s)" + (' · already filed, not added again' if getattr(wf, 'already_filed', False) else ''))
        elif c == 'followups-inbox':
            t, said = wf.followups_inbox(a)
            print(said)
        elif c == 'inbox-event':
            t = wf.inbox_event(a)
            print(f"{t['id']} · event {len(t['events'])}")
        elif c == 'inbox-state':
            t = wf.inbox_state(a)
            print(f"{t['id']} · {t['state']} · unread={t['unread']}")
        elif c == 'inbox':
            for t in wf.threads():
                print(f"{t['id']} {'staff ' if t.get('box') == 'staff' else ''}{t['state']:<10} {'●' if t['unread'] else ' '} {t['with_name']}: {t['subject']} ({len(t['messages'])})")
        elif c == 'rename':
            r, files = wf.rename(a)
            print(f"{r['id']} is now {r['name']} · {r['title']} · {len(files)} file(s) updated")
        elif c in ('decision-add', 'decision-revise'):
            d = wf.decision_add(a) if c == 'decision-add' else wf.decision_revise(a)
            v = wf.d_current(d)
            print(f"{d['id']} v{v['v']} code {v['code']} · {v['plan']['kind']} · waiting for you")
        elif c == 'decision-defer':
            d = wf.decision_defer(a)
            print(f"{d['id']} deferred until {d['deferred']['until']}")
        elif c == 'decision-discuss':
            d = wf.decision_discuss(a)
            print(f"{d['id']} is on the agenda for the next Boardroom meeting")
        elif c == 'decision-record':
            d = wf.decision_record(a)
            print(f"{d['id']} {d['decision']['choice']} recorded on v{d['decision']['v']} · now {d['state']}")
        elif c == 'decision-install':
            d, done = wf.decision_install(a)
            print(f"{d['id']} installed {len(done)} file(s): " + ', '.join(x['target'] for x in done))
        elif c == 'decision-mark':
            d = wf.decision_mark(a)
            print(f"{d['id']} now {d['state']}")
        elif c == 'decision-withdraw':
            print(wf.decision_withdraw(a)['state'])
        elif c == 'decision-show':
            print(json.dumps(wf.d_view(wf.load_decision(a.id)), ensure_ascii=False, indent=1))
        elif c == 'decisions':
            for d in wf.decisions_all():
                v = wf.d_current(d)
                print(f"{d['id']} v{v['v']} {v['code']} {d['state']:<17} {v['title']}")
        elif c == 'draft-add':
            d = wf.draft_add(a)
            print(f"{d['id']} · {d['title']} · {d['category']} · {d['status']} · v1 {d['versions'][-1]['code']}")
        elif c == 'draft-revise':
            d = wf.draft_revise(a)
            print(f"{d['id']} now v{d['versions'][-1]['v']} {d['versions'][-1]['code']} · {d['status']}")
        elif c == 'draft-set':
            d = wf.draft_set(a)
            print(f"{d['id']} · {d['status']} · {d['category']}")
        elif c == 'draft-remove':
            print('removed from Drafts:', ', '.join(wf.draft_remove(a)))
        elif c == 'draft-record':
            d, task = wf.draft_record(a)
            print(f"{d['id']} · {d['status']}" + (f" · {task['id']} for {task['owner']}" if task else ''))
        elif c == 'draft-edit':
            d = wf.draft_edit(a)
            print(f"{d['id']} now v{d['versions'][-1]['v']} {d['versions'][-1]['code']} · {d['status']}")
        elif c == 'draft-scan':
            v, n = wf.draft_scan()
            print(f"new versions: {len(v)} · found: {len(n)}" + (f" ({', '.join(n)})" if n else ''))
        elif c == 'drafts':
            for d in wf.drafts()['items']:
                if (not a.category or d['category'] == wf.draft_cat(a.category)) and (not a.status or d['status'] == a.status):
                    print(f"{d['id']} · {d['status']:<11} · {d['category']:<11} · v{d['versions'][-1]['v']} · {d['title']}")
        elif c == 'meeting-call':
            m = wf.meeting_call(a)
            print(f"{m['id']} · {m['kind']} · {m['state']} · {len(m['participants'])} member(s)"
                  + (f" · {m['schedule']['at']}" if m['schedule'].get('at') else ''))
        elif c == 'meeting-founder':
            m = wf.meeting_founder(a)
            print(f"{m['id']} · {m['state']} · {len(m['entries'])} entr{'y' if len(m['entries']) == 1 else 'ies'}"
                  + (' · already filed, not added again' if getattr(wf, 'already_filed', False) else ''))
        elif c == 'voices-save':
            v = wf.voices_save(a)
            print(f"voices saved: {sum(1 for x in v['members'].values() if x['mode'] == 'voice')} with a voice, "
                  f"{sum(1 for x in v['members'].values() if x['mode'] == 'text')} in text mode")
        elif c == 'availability-set':
            av = wf.availability_set(a)
            print(f"availability saved: {len(av['windows'])} time(s)")
        elif c == 'meeting-post':
            m, e = wf.meeting_post(a)
            print(f"{m['id']} · #{e['n']} {e['kind']} by {e['by']} · {m['state']}")
        elif c == 'meeting-state':
            m = wf.meeting_state(a)
            print(f"{m['id']} · {m['state']}" + (f" · {m['working']['who']} speaking" if m.get('working') else ''))
        elif c == 'meeting-connect':
            m = wf.meeting_connect(a)
            o = m['outcomes']
            print(f"{m['id']} · {m['state']} · tasks {', '.join(o['tasks']) or 'none'} · cards {', '.join(o['cards']) or 'none'}"
                  f" · waiting {sum(1 for q in o['card_queue'] if not q.get('card'))} · inbox {o.get('inbox') or '-'} · staff {o.get('staff') or '-'}")
        elif c == 'meeting-cards':
            got = wf.meeting_cards_all()
            print('\n'.join(f'{mid} → {d}' for mid, d in got) or 'no card filed (none waiting, or today has its three new cards)')
        elif c == 'meeting-show':
            print(json.dumps(wf.load_meeting(a.id), ensure_ascii=False, indent=1))
        elif c == 'meetings':
            for m in wf.meetings():
                print(f"{m['id']} · {m['kind']:<9} · {m['state']:<15} · {m['created'][:16]} · {m['subject']}")
        elif c == 'meeting-deck':
            r = wf.meeting_deck(a)
            print(f"{r['meeting']}: {r['slides']} slides → {r['out']}")
        elif c == 'meeting-slot':
            t = wf.next_slot(a.minutes)
            print(t.isoformat(timespec='minutes') if t else 'none: the founder has set no times for meetings')
        elif c == 'call-record':
            print(json.dumps(wf.call_record(a), ensure_ascii=False))
        elif c == 'call-contacts':
            print(json.dumps(wf.call_contacts(a), ensure_ascii=False))
        elif c == 'expense-record':
            print(json.dumps(wf.expense_record(a), ensure_ascii=False))
        elif c == 'expense-reverse':
            print(json.dumps(wf.expense_reverse(a), ensure_ascii=False))
        elif c == 'render':
            out = a.out or os.path.join(wf.root, 'Interface', 'hq-workforce.js')
            if wf.test and os.path.realpath(out).startswith(os.path.realpath(os.path.join(HQ, 'Interface'))):
                raise Gate('A test sandbox may not render into the real Interface folder.')
            d = wf.render(out)
            print(f"rendered {out}: {len(d['roles'])} roles, {len(d['queue'])} queue, {len(d['decisions'])} decisions, {len(d['pipeline'])} pipeline, {len(d['threads'])} threads, audit {d['audit']['why']}")
        elif c == 'verify-audit':
            ok, n, why = wf.verify_audit()
            print(f'audit: {why} ({n} entries)')
            return 0 if ok else 4
        return 0
    except Gate as e:
        print('REFUSED: ' + str(e))
        return 3


if __name__ == '__main__':
    sys.exit(main())
