#!/usr/bin/python3 -I
"""AUTONUITY pre-action check: a Claude Code PreToolUse hook.

Inside an AUTONUITY agent (agent_type autonuity-*): only the tools on its job card (plus the app's report-back tool, text only,
since Dec 14), only the folders on its job card,
no paused agents, and no web searches or pages that carry private terms. Anything else is denied.
An agent with web tools may never open a file carrying the founder's no-web mark or a RED header label (the founder's
existing rule; checked in each file's first 3,000 characters), nor learner and family records, nor a document the check
cannot read (PDF, Word, email files, archives, images). Every search and page sent outside is recorded in
Audit/web_requests.jsonl first; if it cannot be recorded, it is not sent. Both logs are hash-chained.
Any other helper agent (Explore, general-purpose and the like) may only read and search, under the same closed areas
and rules as an agent that reads the web (since Dec 13, 19:07, after the Security review).
In the Chief of Staff's own session: blocks shell commands that send, upload, deploy, register, pay,
change system schedules or keychains, or delete records in the company folders; blocks writes into the
read-only website project; refuses to start a paused or unknown AUTONUITY agent.
If this check fails, actions by agents and shell commands are blocked (see preaction_check.sh).
Since Mon Dec 14, 2026 (first-use check F4): a decision on an approval item, marking one as sent, pausing, resuming or
naming an agent is recorded only in words the founder typed in this conversation; the approval queue, the audit trail
and conversation records cannot be edited directly.
"""
import datetime, fcntl, hashlib, ipaddress, json, os, re, shlex, sys, unicodedata, urllib.parse

HOME = os.environ.get('HQ_HOME') or os.path.expanduser('~')
# The HQ folder: HQ_ROOT if set, otherwise the folder this repository is in (public copy: configurable).
HQ = os.environ.get('HQ_ROOT') or os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
REG = HQ + '/02_Workforce/registry.json'
POL = HQ + '/02_Workforce/policy.json'
LOG = HQ + '/13_Human_Approval_Centre/Audit/blocked_actions.jsonl'
TEST_LOG = HQ + '/13_Human_Approval_Centre/Audit/Tests/blocked_actions_TEST.jsonl'
WEB_LOG = HQ + '/13_Human_Approval_Centre/Audit/web_requests.jsonl'
TEST_WEB_LOG = HQ + '/13_Human_Approval_Centre/Audit/Tests/web_requests_TEST.jsonl'
# Folders outside the HQ that stay protected. Public copy: generic names; set HQ_WEBSITE_DIR for the website project.
WEBSITES = [os.environ.get('HQ_WEBSITE_DIR') or HOME + '/Desktop/Autonuity Website']
WEBSITE = next((w for w in WEBSITES if os.path.isdir(w)), WEBSITES[0])
# The marks as the founder's files carry them: their own sentence saying the file goes to no "agents that read the web",
# the same words used as a label at the start of a line, or a RED label in a header (at the start of a line or after a
# "\u00b7" separator, as in "**Confidential: RED \u00b7 Company Brain"). Mentioning the rule mid-sentence is not a mark.
DEFAULT_MARK_PATTERNS = [r'(?i:\bis\s+not\s+given\s+to\s+agents\s+that\s+read\s+the\s+web\b)',
                         r'(?im:^[ \t>#*_]*not\s+given\s+to\s+agents\s+that\s+read\s+the\s+web\b)',
                         r'(?m:(?:^[ \t>#*_]*|\u00b7[ \t*_]*)(?:Confidential|Classification)[ \t*_]*[:\u00b7][ \t*_]*RED\b)']
MARK_HEAD = 3000
UNREADABLE_DOCS = ('.pdf', '.doc', '.docx', '.pages', '.key', '.ppt', '.pptx', '.xls', '.xlsx', '.numbers', '.rtf', '.zip',
                   '.eml', '.emlx', '.mbox', '.msg', '.webarchive', '.odt', '.epub', '.tar', '.gz', '.tgz', '.bz2', '.xz', '.7z',
                   '.rar', '.dmg', '.png', '.jpg', '.jpeg', '.gif', '.heic', '.webp', '.tif', '.tiff', '.bmp',
                   '.mp3', '.m4a', '.wav', '.aiff', '.mp4', '.mov', '.m4v')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
PHONE = re.compile(r'(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)')
TEXT_EXT = ('.md', '.markdown', '.json', '.jsonl', '.txt', '.csv', '.tsv', '.js', '.html', '.htm', '.yaml', '.yml', '.css',
            '.py', '.sh', '.xml')
PROTECTED = [HQ, HOME + '/Desktop/Autonuity HQ', *WEBSITES, HOME + '/Desktop/AUTONUITY',
             HOME + '/Desktop/Private Archive', HOME + '/Documents/Private (off)', HOME + '/.claude']
# Terms a web search or page address may never carry. Public copy: the brand plus HQ_PRIVATE_TERMS (comma-separated),
# for the founder's own names.
PRIVATE_TERMS = ['autonuity'] + [t.strip().lower() for t in os.environ.get('HQ_PRIVATE_TERMS', 'mikylah').split(',') if t.strip()]
# Helper agents (not on the roster) may never open these, on top of the areas closed to every agent.
HELPER_DENY = [HOME + '/Documents/Private (off)', HOME + '/.claude/projects', HOME + '/.ssh', HOME + '/Library/Keychains',
               *(w + s for w in WEBSITES for s in ('/data', '/private', '/.env'))]
HELPER_NO_TOOLS = ('Bash', 'Write', 'Edit', 'MultiEdit', 'NotebookEdit', 'Agent', 'Task')
# The app's report-back tool (Dec 14): it returns an agent's report to the Chief of Staff, and can read, write or send nothing.
# Every AUTONUITY agent may use it, at the founder's word on Mon Dec 14, 2026, 10:05 ("Yes, allow report-back"). Text only:
# a non-empty field named like a path, file, folder, attachment or address is refused.
REPORT_TOOLS = ('SubagentHandback',)
REPORT_PATHLIKE = re.compile(r'(?i)path|file|dir|folder|attach|url|uri')
SEND = {'mail', 'mailx', 'sendmail', 'msmtp', 'mutt', 'scp', 'sftp', 'ssh', 'ftp', 'telnet', 'nc', 'ncat', 'netcat', 'twine'}
DEPLOY = {'vercel', 'netlify', 'firebase', 'surge', 'wrangler', 'heroku', 'fly', 'flyctl', 'railway', 'gcloud', 'az', 'doctl',
          'stripe', 'aws', 'gh', 'paypal', 'square'}
DELETE = {'rm', 'rmdir', 'unlink', 'shred', 'srm', 'trash'}
WRITE_CMDS = {'cp', 'mv', 'ln', 'rsync', 'install', 'ditto'}
TOUCH_CMDS = {'touch', 'mkdir', 'chmod', 'chown', 'chflags', 'tee', 'truncate', 'dd', 'xattr'}
WRAPPERS = {'sudo', 'env', 'command', 'exec', 'nohup', 'time', 'nice', 'caffeinate', 'xargs'}


def append_chained(path, entry):
    """Append one JSON line whose 'prev' is the SHA-256 of the line before it, under a lock."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'a+b') as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0, 2)
        size = fh.tell()
        prev = None
        if size:
            fh.seek(max(0, size - 65536))
            tail = fh.read().rstrip(b'\n').split(b'\n')[-1]
            prev = hashlib.sha256(tail).hexdigest()
        entry = dict(entry, prev=prev)
        fh.seek(0, 2)
        fh.write((json.dumps(entry, ensure_ascii=False) + '\n').encode('utf-8'))
        fh.flush()
        os.fsync(fh.fileno())
    os.chmod(path, 0o600)


def verify_chain(path):
    """(entries, entries from before the chain began, first broken line or None). Lines before Dec 13, 19:07 have no 'prev'."""
    if not os.path.exists(path):
        return 0, 0, None
    lines = [x for x in open(path, 'rb').read().split(b'\n') if x.strip()]
    legacy, started = 0, False
    for i, ln in enumerate(lines):
        try:
            o = json.loads(ln)
        except ValueError:
            return len(lines), legacy, i + 1
        if 'prev' not in o:
            if started:
                return len(lines), legacy, i + 1
            legacy += 1
            continue
        started = True
        want = hashlib.sha256(lines[i - 1]).hexdigest() if i else None
        if o['prev'] != want:
            return len(lines), legacy, i + 1
    return len(lines), legacy, None


def out_deny(reason, data, target=''):
    try:
        log = TEST_LOG if data.get('_test') is True else LOG
        entry = {'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'agent': data.get('agent_type') or 'chief-of-staff',
                 'tool': data.get('tool_name'), 'reason': reason[:300], 'target': str(target)[:160]}
        append_chained(log, entry)
    except Exception:
        pass
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                             'permissionDecisionReason': 'AUTONUITY pre-action check: ' + reason}}, ensure_ascii=False))
    sys.exit(0)


def fold(p):
    # This Mac's disk ignores case and accent encoding ("AUTONUITY Website" is the folder "Autonuity Website"),
    # so the rules do too.
    return unicodedata.normalize('NFC', p).casefold()


def under(path, root):
    path, root = fold(path), fold(root)
    return path == root or path.startswith(root.rstrip('/') + '/')


def real(p, cwd):
    p = os.path.expanduser(p.replace('${HOME}', HOME).replace('$HOME', HOME))
    if not os.path.isabs(p):
        p = os.path.join(cwd or HOME, p)
    p = os.path.realpath(p)
    # /System/Volumes/Data/<home> is the same folder as <home> (a firmlink), so the rules see one path.
    return p[len('/System/Volumes/Data'):] if p.startswith('/System/Volumes/Data/') else p


def in_website(p):
    return any(under(p, os.path.realpath(w)) for w in WEBSITES)


# Registry paths written before the Dec 14 rename are read at the folder's present name when the old one is gone,
# so its allowances and its closed areas (such as the IP Vault evidence in Phase-1) still apply.
RENAMED = []


def reg_real(hq, x):
    p = os.path.realpath(os.path.join(hq, x))
    for old, new in RENAMED:
        if under(p, old) and not os.path.exists(old):
            p = os.path.realpath(new + p[len(old):])
    return p


def agent_name(data):
    t = data.get('agent_type')
    if not isinstance(t, str) or not t.strip():
        return None
    m = re.search(r'(?:^|[:/])(autonuity-[a-z0-9-]+)$', t.strip())
    return m.group(1) if m else ('other:' + t.strip())


def load(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def find_profile(reg, name):
    """The role for an agent name, or for one of its desks (same role and pause switch, the desk's own tools and folders)."""
    for r in reg['roles']:
        if r.get('agent') == name:
            return r
        for d in r.get('desks') or []:
            if d.get('agent') == name:
                p = dict(r)
                p.update(tools=list(d.get('tools') or []), read=list(d.get('read') or []), desk=d.get('label'))
                return p
    return None


def mark_patterns(reg):
    return [re.compile(x) for x in (reg.get('no_web_patterns') or DEFAULT_MARK_PATTERNS)]


def is_marked(path, pats):
    try:
        with open(path, 'rb') as fh:
            raw = fh.read(MARK_HEAD)
    except Exception:
        return False
    if b'\x00' in raw:
        return False
    head = raw.decode('utf-8', 'ignore')
    return any(p.search(head) for p in pats)


def log_web(data, sent):
    """Record a web request before it goes out. False if it could not be recorded (then it must not go out)."""
    try:
        log = TEST_WEB_LOG if data.get('_test') is True else WEB_LOG
        entry = {'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'agent': data.get('agent_type') or 'chief-of-staff',
                 'tool': data.get('tool_name'), 'sent': str(sent)[:400]}
        append_chained(log, entry)
        return True
    except Exception:
        return False


def no_web_reason(rp, is_dir, reg, pol, hq, pats):
    """Why an agent that reads the web may not open this file or search this folder; None if it may."""
    rel = lambda x: os.path.relpath(x, hq)
    closed = [reg_real(hq, x) for x in reg.get('no_web_paths', [])]
    learner = [reg_real(hq, x) for x in pol.get('learner_family_paths', [])]
    papers = {reg_real(hq, x) for x in reg.get('web_readable_learner_papers', [])}
    if is_dir:
        inside = [x for x in closed + learner if under(rp, x) or under(x, rp)]
        if inside:
            return (f'this folder holds files closed to agents that read the web ({", ".join(rel(x) for x in inside[:5])}). '
                    'Search single files, or a folder without them.')
        hits = []
        for d, ds, fs in os.walk(rp):
            ds.sort()
            for f in sorted(fs):
                if is_marked(os.path.join(d, f), pats):
                    hits.append(rel(os.path.join(d, f)))
            if len(hits) >= 5:
                break
        if hits:
            return (f'this folder holds files closed to agents that read the web ({", ".join(hits[:5])}). '
                    'Search single files, or a folder without them.')
        return None
    if any(under(rp, x) for x in closed):
        return f'{rel(rp)} is closed to agents that read the web.'
    if any(under(rp, x) for x in learner) and rp not in papers:
        return f'{rel(rp)} is a learner or family record, closed to agents that read the web. Only the approved pilot papers are open.'
    if rp.lower().endswith(UNREADABLE_DOCS):
        return (f'agents that read the web may not open documents the check cannot read ({os.path.basename(rp)}). '
                'Ask the Chief of Staff for what you need.')
    if is_marked(rp, pats):
        return f'{rel(rp)} is closed to agents that read the web (the founder’s rule).'
    return None


def check_web(data, tool, ti):
    """Shared by agents and helpers: no private terms, addresses or phone numbers go out, and every request is recorded first."""
    if tool == 'WebSearch':
        q = ti.get('query') or ''
        low = q.lower()
        if any(t in low for t in PRIVATE_TERMS) or EMAIL.search(low):
            out_deny('Web searches may not contain AUTONUITY, the founder’s name or an email address.', data, q)
        if PHONE.search(q):
            out_deny('Web searches may not contain a phone number.', data, q)
        if not log_web(data, q):
            out_deny('This search could not be recorded in the web log, so it was not sent.', data, q)
    elif tool == 'WebFetch':
        url = ti.get('url') or ''
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ('http', 'https') or not u.hostname:
            out_deny('Only public http(s) pages may be opened.', data, url)
        host = u.hostname.lower()
        if host in ('localhost',) or host.endswith('.local') or host.endswith('.localhost') or host.endswith('.internal'):
            out_deny('Local addresses may not be opened.', data, url)
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                out_deny('Private network addresses may not be opened.', data, url)
        except ValueError:
            pass
        low = url
        for _ in range(4):
            nxt = urllib.parse.unquote(low)
            if nxt == low:
                break
            low = nxt
        low = low.lower()
        if any(t in low for t in PRIVATE_TERMS) or EMAIL.search(low):
            out_deny('Page addresses may not contain AUTONUITY, the founder’s name or an email address.', data, url)
        if not log_web(data, url):
            out_deny('This page request could not be recorded in the web log, so it was not sent.', data, url)


# ---------------- agents ----------------
def check_agent(name, data):
    reg = load(REG)
    role = find_profile(reg, name)
    tool = data.get('tool_name', '')
    ti = data.get('tool_input') or {}
    if not role:
        out_deny(f'{name} is not on the AUTONUITY roster.', data)
    if role.get('paused'):
        out_deny(f"{role.get('name') or role['title']} is paused by the founder.", data)
    if tool in REPORT_TOOLS:
        fields = ti.items() if isinstance(ti, dict) else []
        bad = sorted(str(k) for k, v in fields if REPORT_PATHLIKE.search(str(k)) and v not in (None, '', [], {}))
        if bad:
            out_deny(f'{tool} may carry the report as text only, not {", ".join(bad)}.', data)
        sys.exit(0)
    if tool not in role.get('tools', []):
        out_deny(f"{tool} is not on {role.get('name') or role['title']}'s job card. Allowed: {', '.join(role.get('tools', []))}.", data)
    web = any(t in role.get('tools', []) for t in ('WebSearch', 'WebFetch'))
    pats = mark_patterns(reg)
    hq = os.path.realpath(HQ)
    allowed = []
    for x in role.get('read', []):
        allowed.append((reg_real(hq, x), x.endswith('/')))
    denied = [reg_real(hq, x) for x in reg.get('deny_all_agents', [])]
    folders = ', '.join(r for r in role.get('read', []) if not r.startswith(('02_Workforce/00_', '02_Workforce/policy', '02_Workforce/registry')))

    def check_path(p, label):
        if not p:
            out_deny(f'{label}: give an absolute path inside your folders: {folders}', data)
        if '..' in p.split('/'):
            out_deny(f'{label}: paths with “..” are not allowed.', data, p)
        rp = real(p, data.get('cwd'))
        for d in denied:
            if under(rp, d):
                out_deny(f'{label}: {os.path.relpath(rp, hq)} is closed to every agent.', data, rp)
        for a, is_dir in allowed:
            if (is_dir and under(rp, a)) or (not is_dir and rp == a):
                return
        out_deny(f'{label}: {rp} is outside your folders. You may read: {folders}', data, rp)

    def check_no_web(p, label):
        """The founder's existing rule, kept: files for agents that do not read the web stay away from agents that do."""
        if not web:
            return
        rp = real(p, data.get('cwd'))
        why = no_web_reason(rp, os.path.isdir(rp), reg, load(POL), hq, pats)
        if why:
            out_deny(f'{label}: {why}', data, rp)

    if tool == 'Read':
        check_path(ti.get('file_path'), 'Read')
        check_no_web(ti.get('file_path'), 'Read')
    elif tool == 'Grep':
        check_path(ti.get('path') or data.get('cwd'), 'Search')
        check_no_web(ti.get('path') or data.get('cwd'), 'Search')
    elif tool == 'Glob':
        pat = ti.get('pattern') or ''
        if '..' in pat.split('/'):
            out_deny('Glob: patterns with “..” are not allowed.', data, pat)
        base = ti.get('path') or data.get('cwd')
        if pat.startswith('/') or pat.startswith('~'):
            static = re.split(r'[*?\[{]', pat, 1)[0]
            base = static if static.endswith('/') else os.path.dirname(static)
        check_path(base, 'Glob')
    elif tool in ('WebSearch', 'WebFetch'):
        check_web(data, tool, ti)
    sys.exit(0)


# ---------------- helper agents (not on the roster) ----------------
def check_helper(name, data):
    """Explore, general-purpose and other helpers: read and search only, under every closed area, treated as reading the web."""
    tool = data.get('tool_name', '')
    ti = data.get('tool_input') or {}
    kind = name.split(':', 1)[-1]
    if tool in HELPER_NO_TOOLS or tool.startswith('mcp__'):
        out_deny(f'Helper agents ({kind}) may only read and search. Writing, commands, outside services and starting agents '
                 'stay with the Chief of Staff’s own session.', data)
    reg, pol = load(REG), load(POL)
    hq = os.path.realpath(HQ)
    pats = mark_patterns(reg)
    closed = [reg_real(hq, x) for x in reg.get('deny_all_agents', [])] + [os.path.realpath(x) for x in HELPER_DENY]
    show = lambda c, rp: os.path.relpath(c, hq) if under(c, hq) else c

    def chk(p, label, search):
        if not p:
            return
        if '..' in str(p).split('/'):
            out_deny(f'{label}: paths with “..” are not allowed.', data, p)
        rp = real(p, data.get('cwd'))
        for c in closed:
            if under(rp, c) or (search and under(c, rp)):
                out_deny(f'{label}: {show(c, rp)} is closed to helper agents.', data, rp)
        why = no_web_reason(rp, os.path.isdir(rp), reg, pol, hq, pats)
        if why:
            out_deny(f'{label}: {why}', data, rp)

    if tool == 'Read':
        chk(ti.get('file_path'), 'Read', False)
    elif tool == 'Grep':
        chk(ti.get('path') or data.get('cwd'), 'Search', True)
    elif tool == 'Glob':
        pat = ti.get('pattern') or ''
        base = ti.get('path') or data.get('cwd')
        if pat.startswith('/') or pat.startswith('~'):
            static = re.split(r'[*?\[{]', pat, 1)[0]
            base = static if static.endswith('/') else os.path.dirname(static)
        if base:
            rp = real(base, data.get('cwd'))
            for c in closed:
                if under(rp, c):
                    out_deny(f'Glob: {show(c, rp)} is closed to helper agents.', data, rp)
    elif tool in ('WebSearch', 'WebFetch'):
        check_web(data, tool, ti)
    sys.exit(0)


# ---------------- Chief of Staff's session ----------------
def strip_heredocs(cmd):
    lines, out, i = cmd.split('\n'), [], 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        i += 1
        for m in re.finditer(r'(?<!<)<<(?!<)-?\s*([\'"]?)([A-Za-z_][A-Za-z0-9_]*)\1', line):
            while i < len(lines) and lines[i].strip() != m.group(2):
                i += 1
            i += 1
    return '\n'.join(out)


def segments(cmd):
    segs, cur, q, i, n = [], [], None, 0, len(cmd)
    while i < n:
        ch = cmd[i]
        if q:
            if ch == '\\' and q == '"' and i + 1 < n:
                cur.append(cmd[i:i + 2]); i += 2; continue
            if ch == q:
                q = None
            elif q == '"' and (ch == '`' or cmd.startswith('$(', i)):
                segs.append(''.join(cur)); cur = []; i += 2 if ch == '$' else 1; continue
            cur.append(ch); i += 1; continue
        if ch == '\\' and i + 1 < n:
            cur.append(cmd[i:i + 2]); i += 2; continue
        if ch in ('"', "'"):
            q = ch; cur.append(ch); i += 1; continue
        if ch in ';|&\n()`' or cmd.startswith('$(', i):
            segs.append(''.join(cur)); cur = []; i += 2 if cmd.startswith('$(', i) else 1; continue
        cur.append(ch); i += 1
    segs.append(''.join(cur))
    return [x.strip() for x in segs if x.strip()]


def words(seg):
    try:
        w = shlex.split(seg, comments=False, posix=True)
    except ValueError:
        w = seg.split()
    while w and (re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', w[0]) or os.path.basename(w[0]) in WRAPPERS or w[0].startswith('-')):
        w = w[1:]
    return w


# ---------------- The founder's own words, and records no one edits by hand (Mon Dec 14, 2026: first-use check F4) ----------------
# A decision on an approval item, marking one as sent, pausing or resuming an agent and naming one are recorded in the
# founder's words. The Chief of Staff may record one only when those exact words are a whole message the founder typed in
# this conversation: Claude Code marks those messages "human". Messages from other sessions ("peer"), tool output,
# summaries, the app's reminders, the Inbox and the assistant's own text never count. If the conversation record cannot be
# read, nothing is recorded. The approval queue and the audit trail are written only by workforce.py and this check (test
# records in Audit/Tests excepted), and conversation records only by Claude Code.
# Limit: a script file the Chief of Staff writes and then runs can still reach the gate's code. Such a decision is still
# in the record for the founder to see; approving inside the HQ app would close this.
# Since Thu Dec 17, 2026 (the founder: "for the approvals i simply want to be able to press a button confirm or not confirm
# or change within HQ"): the founder's Confirm, Not confirm or Change on a decision card is recorded only by the HQ app's
# buttons (workforce.py decision-record). No Claude session may record one, whatever words it quotes; the cards' folder
# (Decisions) and the Inbox's attachments are written only by workforce.py and the HQ app.
# Since Thu Dec 17, 2026 (the founder's Drafts section): Approve, Request revisions and Archive on a draft (draft-record) and
# the founder's own edit of a draft (draft-edit) are filed only by the HQ app as well; the Drafts register is written only
# by workforce.py.
# Since Thu Dec 17, 2026 (the founder's Boardroom): the founder's call, words, assignment, start, end and cancel in a meeting
# (meeting-founder) and the times they set for meetings (availability-set) are filed only by the HQ app too, so no session can
# put words in the founder's mouth. Meeting records and their run records are written only by workforce.py and boardroom.py.
# Since Fri Dec 18, 2026 (the founder's master upgrade, section 04, Call Mode): the founder's call outcome on a prospect
# (call-record) is filed only by the HQ app too, and the audit trail holds each one; a call without its audit entry shows as unverified.
# Since Fri Dec 18, 2026 (the founder's master upgrade, section 06, and their "Yes, add it" to a simple way to record business
# costs in HQ): a cost the founder paid (expense-record) and its correction (expense-reverse) are filed only by the HQ app's
# Record a cost and Correct. No Claude session records a real cost: neither through the income model's own functions nor by
# writing the expenses table, and the receipts in 10_IP_Vault/Founder_Private/Receipts are filed only by workforce.py.
FOUNDER_CMDS = ('decide', 'done', 'pause', 'resume', 'rename')
APP_ONLY_CMDS = ('decision-record', 'draft-record', 'draft-edit', 'meeting-founder', 'availability-set', 'call-record',
                 'decision-defer', 'decision-discuss',   # Fri Dec 18, 2026: the Decision Centre's Defer and Discuss in Boardroom
                 'voices-save',                          # Fri Dec 18, 2026: the founder's own voice choices (Voice Settings)
                 'expense-record', 'expense-reverse')    # Fri Dec 18, 2026: Record a cost and Correct (Finance)
GATE_CALL = re.compile(r"\.(decide|done|set_paused|save_item|audit|main|_run|decision_record|save_decision|decision_install|place_attachments|"
                       r"draft_record|draft_edit|draft_store|save_drafts|meeting_founder|availability_set|save_meeting|meeting_post|call_record|decision_defer|decision_discuss|voices_save|"
                       r"expense_record|expense_reverse|file_receipt)\s*\(|"
                       r"\brunpy\b|[\x27\x22](decide|done|pause|resume|rename|decision-record|draft-record|draft-edit|meeting-founder|availability-set|call-record|decision-defer|decision-discuss|voices-save|"
                       r"expense-record|expense-reverse)[\x27\x22]\s*[,\])]")
COST_CALL = re.compile(r"\b(record_expense|reverse_expense|add_expense)\s*\(")                    # the income model's own writers
COST_SQL = re.compile(r"(?i)\b(insert\s+(or\s+\w+\s+)?into|replace\s+into)\s+[\\\x22\x27`\[]*(\w+[\\\x22\x27`\]]*\.[\\\x22\x27`\[]*)?"
                      r"expenses\b")   # the table itself, in any quoting, with or without its schema
COST_DB = re.compile(r"(?i)sqlite3|\.execute|executescript|\.x\s*\(")
PY_WRITE = re.compile(r"open\([^)]*[\x27\x22][wax+]|write_text|write_bytes|os\.replace|os\.rename|shutil\.|\.unlink\(|os\.remove|json\.dump\(")
RECORD_TEXT = re.compile(r'(?i)human_approval_centre[/\\]+(queue|decisions|drafts|boardroom|inbox[/\\]+attachments|audit(?![/\\]+tests))|'
                         r'02_workforce[/\\]+boardroom[/\\]+runs|\.claude[/\\]+projects[/\\]|founder_private[/\\]+receipts')
MAX_RECORD = 2 * 1024 ** 3


def norm_words(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', str(s))).strip()


def message_text(content):
    """The text of a message the founder typed, without the app's reminders. None for anything else, such as tool output."""
    if isinstance(content, str):
        parts = [content]
    elif isinstance(content, list):
        parts = []
        for b in content:
            if not isinstance(b, dict):
                return None
            if b.get('type') == 'text':
                parts.append(str(b.get('text') or ''))
            elif b.get('type') not in ('image', 'document'):
                return None
    else:
        return None
    parts = [re.sub(r'<system-reminder>.*?</system-reminder>', '', x, flags=re.S) for x in parts]
    return '\n'.join(x for x in parts if x.strip())


def founder_messages(path):
    """Every whole message the founder typed in this conversation, as Claude Code recorded it."""
    if os.path.getsize(path) > MAX_RECORD:
        raise ValueError('conversation record too large to check')
    out = set()
    with open(path, 'rb') as fh:
        for line in fh:
            if b'"kind":"human"' not in line:
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if not isinstance(e, dict):
                continue
            text = None
            if e.get('type') == 'user' and (e.get('origin') or {}).get('kind') == 'human' and not e.get('isMeta') \
                    and not e.get('isCompactSummary') and 'toolUseResult' not in e:
                text = message_text((e.get('message') or {}).get('content'))
            elif e.get('type') == 'attachment':
                at = e.get('attachment') or {}
                if at.get('type') == 'queued_command' and (at.get('origin') or {}).get('kind') == 'human':
                    text = message_text(at.get('prompt'))
            if text and text.strip():
                out.add(norm_words(text))
    return out


def gate_command(w):
    """For a command that runs workforce.py: its subcommand and every --words value, in any spelling argparse accepts."""
    w = [x.strip('\'"') for x in w]   # when the shell words cannot be parsed, quote marks stay on them
    i = next((k for k, x in enumerate(w) if os.path.basename(x) == 'workforce.py' or (x == 'workforce' and k and w[k - 1] == '-m')), None)
    if i is None:
        return None, []
    rest, k = w[i + 1:], 0
    while k < len(rest) and rest[k].startswith('-'):
        k += 2 if rest[k] == '--root' else 1
    if k >= len(rest):
        return None, []
    sub, said, tail, j = rest[k], [], rest[k + 1:], 0
    while j < len(tail):
        name, eq, val = tail[j].partition('=')
        if len(name) >= 3 and '--words'.startswith(name):
            if eq:
                said.append(val)
            else:
                said.append(tail[j + 1] if j + 1 < len(tail) else '')
                j += 1
        j += 1
    return sub, said


def founder_scan(cmd, data, depth=0):
    """Every workforce.py command that records the founder's words, also inside sh -c, bash -c, zsh -c and eval."""
    for seg in segments(cmd):
        w = words(seg)
        sub, said = gate_command(w)
        if sub and any(c == sub or (len(sub) >= 10 and c.startswith(sub)) for c in APP_ONLY_CMDS):
            out_deny('Only your buttons in the HQ app record a Confirm, Not confirm or Change on a decision card, an Approve, '
                     'Request revisions, Archive or your own edit on a draft, your call, words, assignment, start, end, cancel or times '
                     'in the Boardroom, a call outcome in Call Mode, a Defer or Discuss in Boardroom on a decision card, your team\'s voices, '
                     'or a cost and its correction in Finance. No Claude session can record one, whatever words it has.', data, seg[:160])
        if sub and any(c == sub or (len(sub) >= 3 and c.startswith(sub)) for c in FOUNDER_CMDS):
            if re.search(r'\$\(|`', cmd):
                out_deny('The founder’s words must be written out plainly: no $( ) or ` in a command that records them.', data, seg[:160])
            check_founder_words(seg, said, data)
        if depth < 3:
            for x in w:
                if 'workforce' in x and re.search(r'\s', x):
                    founder_scan(x, data, depth + 1)


def check_founder_words(seg, said, data):
    if not said:
        return   # workforce.py refuses these commands without --words
    for s in said:
        if re.search(r'[$`\\]', s) and ("'" + s + "'") not in seg:
            out_deny('The founder’s words must be written out plainly in the command, in single quotes if they contain $, ` or \\.', data, seg[:160])
    tp = data.get('transcript_path') or ''
    try:
        typed = founder_messages(tp) if tp and os.path.isfile(tp) else None
    except Exception:
        typed = None
    if typed is None:
        out_deny('The founder’s words could not be checked against this conversation, so nothing is recorded.', data, seg[:160])
    for s in said:
        if norm_words(s) not in typed:
            out_deny('Only the founder can make this decision, in their own words: these words are not a whole message the founder typed '
                     'in this conversation (messages from other sessions, tools, files and the Inbox never count). Ask the founder to '
                     'send the exact words here, then record them, or put the decision on a card in the HQ for their buttons.', data, seg[:160])


def guarded(p):
    """Records no one edits by hand: what the path is, or None."""
    c13 = os.path.join(os.path.realpath(HQ), '13_Human_Approval_Centre')
    if under(p, os.path.join(c13, 'Queue')):
        return 'The approval queue'
    if under(p, os.path.join(c13, 'Decisions')):
        return 'The decision cards'
    if under(p, os.path.join(c13, 'Drafts')):
        return 'The Drafts register'
    if under(p, os.path.join(c13, 'Boardroom')) or under(p, os.path.join(os.path.realpath(HQ), '02_Workforce', 'Boardroom', 'Runs')):
        return 'The Boardroom records'
    if under(p, os.path.join(c13, 'Inbox', 'Attachments')):
        return 'The Inbox attachments'
    if under(p, os.path.join(c13, 'Audit')) and not under(p, os.path.join(c13, 'Audit', 'Tests')):
        return 'The audit trail'
    if under(p, os.path.realpath(os.path.join(HOME, '.claude', 'projects'))) and fold(p).endswith('.jsonl'):
        return 'A conversation record'
    if under(p, os.path.join(os.path.realpath(HQ), '10_IP_Vault', 'Founder_Private', 'Receipts')):   # Fri Dec 18, 2026
        return 'The receipts'
    return None


def guarded_target(t, cwd):
    """A path a command writes to, or for a pattern the fixed part before any * ? [ { $ `."""
    t = t.replace('${HOME}', HOME).replace('$HOME', HOME)
    head = re.split(r'[$`*?{\[]', t, 1)[0]
    if not head:
        return None
    g = guarded(real(head, cwd))
    if not g and head != t and fold(t).endswith('.jsonl') and under(real(head, cwd), os.path.realpath(os.path.join(HOME, '.claude', 'projects'))):
        g = 'A conversation record'
    return g


GUARDED_WHY = {'The approval queue': 'The approval queue is written only by workforce.py, never edited directly: a change needs a new version and new reviews.',
               'The decision cards': 'Decision cards are written only by workforce.py (a change makes a new version), and only your buttons in the HQ app record your choice.',
               'The Drafts register': 'The Drafts register is written only by workforce.py (draft-add, draft-revise, draft-set); only your buttons in the HQ app approve, archive or edit a draft.',
               'The Inbox attachments': 'Inbox attachments are added only by you, in the HQ app, and filed by workforce.py.',
               'The Boardroom records': 'Meetings are written only by workforce.py, each contribution from its member\u2019s own run record (boardroom.py); only your presses in the HQ app speak for you.',
               'The audit trail': 'The audit trail is written only by workforce.py and this check, never edited directly.',
               'A conversation record': 'Conversation records are written only by Claude Code, never edited.',
               'The receipts': 'Receipts are added only by you, with Record a cost in the HQ app, and filed by workforce.py; they stay private.'}


def check_bash(data):
    cmd = (data.get('tool_input') or {}).get('command') or ''
    cwd = data.get('cwd') or HOME
    full = cmd
    if re.search(r'smtplib|requests\.(post|put|patch|delete)\(|httpx\.(post|put|patch|delete)\(|urlopen\([^)]*data\s*=|'
                 r'method\s*=\s*["\'](POST|PUT|PATCH|DELETE)', full):
        out_deny('This command contains code that sends data to another system. Sending needs the founder’s approval of that specific action.', data, cmd[:160])
    if re.search(r'osascript', full) and re.search(r'application\s+"(Mail|Messages|Microsoft Outlook|Slack)"', full, re.I) and re.search(r'\bsend\b', full, re.I):
        out_deny('Sending a message through Mail or Messages is not allowed without the founder’s approval.', data, cmd[:160])
    if re.search(r'\bpython', full) and re.search(r'\b(workforce|commercial)\b', full) and GATE_CALL.search(full):   # commercial: Call Mode (Dec 18)
        out_deny('Approval records are made only through workforce.py’s own commands, so the founder’s words can be checked.', data, cmd[:160])
    if re.search(r'\bpython', full) and PY_WRITE.search(full) and RECORD_TEXT.search(full):
        out_deny('The approval queue, the audit trail and conversation records are never written directly.', data, cmd[:160])
    if (re.search(r'\bpython', full) and COST_CALL.search(full)) or (COST_SQL.search(full) and COST_DB.search(full)):   # Dec 18
        out_deny('Only your Record a cost and Correct buttons in the HQ app record a cost or its correction. No Claude session '
                 'records one, and recorded costs are never changed or deleted.', data, cmd[:160])
    founder_scan(strip_heredocs(cmd), data)
    eff_cwd = cwd
    for seg in segments(strip_heredocs(cmd)):
        w = words(seg)
        if not w:
            continue
        c = os.path.basename(w[0])
        args = w[1:]
        if c == 'cd' and args:
            eff_cwd = real(args[0], eff_cwd)
            continue
        if c in SEND:
            out_deny(f'“{c}” sends or connects to another system. Not allowed without the founder’s approval.', data, seg[:160])
        if c in DEPLOY:
            out_deny(f'“{c}” deploys, pays or changes an outside service. Not allowed without the founder’s approval.', data, seg[:160])
        if c == 'curl':
            a = ' '.join(args)
            if re.search(r'(^|\s)(-d|--data\S*|-F|--form\S*|-T|--upload-file|--json)(\s|=|$)|(-X|--request)\s*(POST|PUT|PATCH|DELETE)', a, re.I):
                out_deny('curl may only read public pages here; sending or uploading needs the founder’s approval.', data, seg[:160])
        if c == 'wget' and re.search(r'--(post|method|body)', ' '.join(args)):
            out_deny('wget may only read public pages here.', data, seg[:160])
        if c == 'git' and args and args[0] in ('push', 'send-email', 'remote', 'publish'):
            out_deny('git push, remotes and send-email are not allowed without the founder’s approval.', data, seg[:160])
        if c in ('npm', 'yarn', 'pnpm', 'bun') and 'publish' in args:
            out_deny('Publishing packages is not allowed.', data, seg[:160])
        if c == 'crontab' and args != ['-l']:
            out_deny('Changing system schedules is not allowed here. Schedules live in the Claude app, off until the founder switches them on.', data, seg[:160])
        if c == 'launchctl' and args and args[0] in ('load', 'bootstrap', 'enable', 'submit', 'kickstart', 'unload', 'bootout', 'disable'):
            out_deny('Changing system services is not allowed.', data, seg[:160])
        if c == 'security' and args and re.match(r'(find|dump|export|add|delete|set)-', args[0]):
            out_deny('Reading or changing the keychain is never allowed.', data, seg[:160])
        if c == 'defaults' and args and args[0] in ('write', 'delete'):
            out_deny('Changing system settings is not allowed without the founder’s approval.', data, seg[:160])
        if c == 'open' and any(re.match(r'(mailto|sms|tel|imessage):', x, re.I) for x in args):
            out_deny('Opening a message to someone is not allowed without the founder’s approval.', data, seg[:160])
        targets = [x for x in args if not x.startswith('-')]
        if c == 'mv' and len(targets) >= 2 and '.Trash' in targets[-1]:
            c = 'trash'
            targets = targets[:-1]
        if c in DELETE or (c == 'find' and re.search(r'(^|\s)-delete(\s|$)|-exec(dir)?\s+(rm|rmdir|unlink|shred)\b', seg)):
            paths = targets if c != 'find' else targets[:1] or ['.']
            for t in paths:
                if re.search(r'[$`*?{]', t):
                    if any(fold(r) in fold(t) for r in ('AUTONUITY', 'Private Archive', 'Agent Headquarters', '.claude', 'Private (off)')) or any(under(eff_cwd, os.path.realpath(r)) for r in PROTECTED):
                        out_deny('Deleting in the company folders is not allowed without the founder’s explicit approval (records are never deleted).', data, seg[:160])
                    continue
                if any(under(real(t, eff_cwd), os.path.realpath(r)) for r in PROTECTED):
                    out_deny('Deleting in the company folders is not allowed without the founder’s explicit approval (records are never deleted).', data, seg[:160])
        if c in WRITE_CMDS and targets and in_website(real(targets[-1], eff_cwd)):
            out_deny('The website project is read-only.', data, seg[:160])
        if c in TOUCH_CMDS and any(in_website(real(t, eff_cwd)) for t in targets if not re.search(r'[$`*?{]', t)):
            out_deny('The website project is read-only.', data, seg[:160])
        if c == 'sed' and any(x.startswith('-i') for x in args) and any(in_website(real(t, eff_cwd)) for t in targets[1:]):
            out_deny('The website project is read-only.', data, seg[:160])
        for m in re.finditer(r'>>?\s*("([^"]+)"|\'([^\']+)\'|(\S+))', seg):
            dest = m.group(2) or m.group(3) or m.group(4)
            if dest and not dest.startswith('&') and in_website(real(dest, eff_cwd)):
                out_deny('The website project is read-only.', data, seg[:160])
            g = dest and not dest.startswith('&') and guarded_target(dest, eff_cwd)
            if g:
                out_deny(GUARDED_WHY[g], data, seg[:160])
        written = []
        if c in WRITE_CMDS and targets:
            written = targets if c == 'mv' else targets[-1:]   # moving a record out of the queue changes it too
        elif c in TOUCH_CMDS:
            written = targets
        elif c in ('sed', 'perl') and any(re.match(r'-[A-Za-z]*i', x) for x in args):
            written = targets[1:] if c == 'sed' else targets
        if c == 'dd':
            written = [x[3:] for x in args if x.startswith('of=')]
        for t in written:
            g = guarded_target(t, eff_cwd)
            if g:
                out_deny(GUARDED_WHY[g], data, seg[:160])
    sys.exit(0)


def check_main(data):
    tool = data.get('tool_name', '')
    ti = data.get('tool_input') or {}
    if tool == 'Bash':
        check_bash(data)
    if tool in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
        p = ti.get('file_path') or ti.get('notebook_path') or ''
        if p and in_website(real(p, data.get('cwd'))):
            out_deny('The website project is read-only.', data, p)
        g = p and guarded(real(p, data.get('cwd')))
        if g:
            out_deny(GUARDED_WHY[g], data, p)
    if tool in ('WebSearch', 'WebFetch'):
        if not log_web(data, (ti.get('query') if tool == 'WebSearch' else ti.get('url')) or ''):
            out_deny('This web request could not be recorded in the web log, so it was not sent.', data)
    if tool in ('Agent', 'Task'):
        st = (ti.get('subagent_type') or '').strip()
        m = re.search(r'(?:^|[:/])(autonuity-[a-z0-9-]+)$', st)
        if m:
            reg = load(REG)
            role = find_profile(reg, m.group(1))
            if not role:
                out_deny(f'{st} is not on the AUTONUITY roster.', data, st)
            if role.get('paused'):
                out_deny(f"{role.get('name') or role['title']} is paused by the founder. Resume it first, with the founder's words.", data, st)
    sys.exit(0)


def main(data):
    name = agent_name(data)
    if name and name.startswith('autonuity-'):
        check_agent(name, data)
    if name and name.startswith('other:'):
        check_helper(name, data)
    check_main(data)


RISKY_TOOLS = ('Bash', 'Agent', 'Task', 'WebFetch', 'WebSearch')

if __name__ == '__main__' and sys.argv[1:2] == ['--verify']:
    for _p in (LOG, WEB_LOG):
        _n, _legacy, _bad = verify_chain(_p)
        print(f'{os.path.relpath(_p, HQ)}: {_n} entries, {_legacy} from before the chain began, '
              + ('chain intact' if _bad is None else f'CHAIN BROKEN at line {_bad}'))
    sys.exit(0)

if __name__ == '__main__':
    RAW, DATA = '', {}
    try:
        RAW = sys.stdin.read()
        DATA = json.loads(RAW) if RAW.strip() else {}
        main(DATA)
    except SystemExit:
        raise
    except Exception as e:
        # Fail closed for agents, shell commands, web and agent starts. The Chief of Staff's own file tools stay open,
        # so a broken check can always be repaired.
        risky = bool(re.search(r'"agent_type"\s*:\s*"', RAW)) or bool(re.search(r'"tool_name"\s*:\s*"(%s)"' % '|'.join(RISKY_TOOLS), RAW))
        if isinstance(DATA, dict) and DATA.get('tool_name') in RISKY_TOOLS:
            risky = True
        if risky:
            print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                                     'permissionDecisionReason': f'AUTONUITY pre-action check failed ({type(e).__name__}), so this action is blocked.'}}))
        sys.exit(0)
