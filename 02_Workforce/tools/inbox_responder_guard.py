#!/usr/bin/python3 -I
"""AUTONUITY HQ · the check on every step of an automatic Inbox reply (a Claude Code PreToolUse hook).

inbox_responder.py attaches this check to the Claude runs that write automatic Inbox replies (Tue Dec 15, 2026). A run may
use two tools only: Read, for one plain-text file inside the HQ, and StructuredOutput, which returns its answer. It refuses:
- any other tool (commands, writing, web, agents, connectors);
- anything outside the HQ folder, and folders (one file at a time);
- the areas closed to every agent (registry "deny_all_agents": the IP Vault, the Personal Brand Studio, the Founder
  Development Academy, the listening notes, the Blueprint, the HQ's settings);
- learner and family records (policy "learner_family_paths"), except the approved pilot papers;
- the IP Vault's evidence files (paths listed in 10_IP_Vault/vault-data.js), evidence copies and earlier versions (Previous);
- documents that are not plain text (PDF, Word, images and the like), which this check cannot read;
- files with a RED label in their first 3,000 characters (Claude is an outside service: RED material is opened only on the
  founder's specific request, in a conversation, where its use is recorded).
If this check cannot run or cannot read what it needs, the step is refused. It changes nothing and records nothing; the
helper's run log lists every step and every refusal.

Each member's own folders (Thu Dec 17, 2026, with the Staff Inbox). With --role, a run also reads only inside that member's
folders as the registry lists them ("read": the same list the pre-action check applies to the member's agent); the Chief of
Staff's list is unlimited. With --with, it must also be inside each colleague's folders: a colleague answering a question in
the Staff Inbox reads only what both may read, so nothing passes from one member's folders to another's. The HQ file list
the helper writes for the run (02_Workforce/Inbox_Responder/HQ_file_list*.txt) is always readable. Before Dec 17 every reply
could read the whole HQ outside the closed areas; the registry's folders were applied only to agents run in Claude sessions.
"""
import json, os, re, sys

TEXT_EXT = ('.md', '.markdown', '.json', '.jsonl', '.txt', '.csv', '.tsv', '.js', '.html', '.htm', '.yaml', '.yml', '.css',
            '.py', '.sh', '.xml')
# The founder's RED label as their files carry it (the same pattern as the pre-action check): at the start of a line or
# after a "·" separator, as in "**Confidential: RED · Company Brain**". A mention of RED mid-sentence is not a label.
RED = re.compile(r'(?m:(?:^[ \t>#*_]*|·[ \t*_]*)(?:Confidential|Classification)[ \t*_]*[:·][ \t*_]*RED\b)')
HEAD = 3000
ALLOWED = ('Read', 'StructuredOutput')
FILE_LIST = re.compile(r'^02_Workforce/Inbox_Responder/HQ_file_list(?:_[a-z_]{1,60})?\.txt$')


def deny(reason):
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                             'permissionDecisionReason': reason}}, ensure_ascii=False))
    sys.exit(0)


def real(p):
    p = os.path.realpath(os.path.expanduser(p))
    # /System/Volumes/Data/<home> is the same folder as <home> (a firmlink), so the rules see one path.
    return p[len('/System/Volumes/Data'):] if p.startswith('/System/Volumes/Data/') else p


def under(p, d):
    d = d.rstrip('/')
    return p == d or p.startswith(d + '/')


def load(p):
    with open(p, encoding='utf-8') as fh:
        return json.load(fh)


def vault_paths(root):
    """The evidence files the IP Vault lists (their fingerprints are checked); empty when the vault has no list."""
    p = os.path.join(root, '10_IP_Vault', 'vault-data.js')
    if not os.path.exists(p):
        return set()
    with open(p, encoding='utf-8', errors='replace') as fh:
        s = fh.read()
    return {real(x) for x in re.findall(r'"(?:path|file)"\s*:\s*"([^"]+)"', s) if x.startswith(('/', '~'))}


def closed_reason(rp, root, reg, pol):
    """Why an automatic reply may not open this file; None if it may."""
    rel = os.path.relpath(rp, root)
    at = lambda x: real(os.path.join(root, x))
    if any(under(rp, at(x)) for x in reg.get('deny_all_agents', [])):
        return f'{rel} is in an area closed to every agent.'
    papers = {at(x) for x in reg.get('web_readable_learner_papers', [])}
    if any(under(rp, at(x)) for x in pol.get('learner_family_paths', [])) and rp not in papers:
        return f'{rel} is a learner or family record. Only the approved pilot papers are open.'
    parts = rel.split(os.sep)
    if 'Previous' in parts or 'Evidence_Copies' in parts:
        return f'{rel} is an earlier version or an evidence copy.'
    if rp in vault_paths(root):
        return f'{rel} is evidence the IP Vault keeps.'
    return None


def arg_all(flag):
    return [sys.argv[i + 1] for i, x in enumerate(sys.argv[:-1]) if x == flag]


def role_folders(reg, rid):
    """(name, entries) for a member: entries is the registry's "read" list, or None for no limit (the Chief of Staff).
    An unknown member reads nothing."""
    for r in reg.get('roles', []):
        if r.get('id') == rid:
            name = r.get('name') or r.get('title') or rid
            return name, (None if rid == 'cos' else list(r.get('read') or []))
    return rid, []


def in_folders(rp, root, entries):
    if entries is None:
        return True
    for x in entries:
        a = real(x if os.path.isabs(os.path.expanduser(x)) else os.path.join(root, x))
        if (x.endswith('/') and under(rp, a)) or (not x.endswith('/') and rp == a):
            return True
    return False


def main():
    try:
        root = real(os.environ.get('AUTONUITY_RESPONDER_ROOT') or sys.argv[sys.argv.index('--root') + 1])
        data = json.loads(sys.stdin.read())
        reg = load(os.path.join(root, '02_Workforce', 'registry.json'))
        pol = load(os.path.join(root, '02_Workforce', 'policy.json'))
    except Exception:
        deny('The check on automatic replies could not run, so this step is refused.')
    tool = data.get('tool_name')
    ti = data.get('tool_input') if isinstance(data.get('tool_input'), dict) else {}
    if tool == 'StructuredOutput':
        return
    if tool not in ALLOWED:
        deny(f'{tool} is not available in automatic replies: they only read HQ text files and answer.')
    fp = ti.get('file_path')
    if not isinstance(fp, str) or not fp.strip():
        deny('Name one file to read.')
    if not os.path.isabs(os.path.expanduser(fp)):
        fp = os.path.join(data.get('cwd') or root, fp)
    rp = real(fp)
    if not under(rp, root) or rp == root:
        deny('Automatic replies only read files inside the HQ folder.')
    why = closed_reason(rp, root, reg, pol)
    if why:
        deny(why + ' It is closed to automatic replies: the founder can ask for it in a conversation with Timothée in Claude.')
    rel = os.path.relpath(rp, root)
    roles, withs = arg_all('--role'), arg_all('--with')
    if (roles or withs) and not FILE_LIST.match(rel):
        if len(roles) != 1:
            deny('This run names no single team member, so this step is refused.')
        name, entries = role_folders(reg, roles[0])
        if not in_folders(rp, root, entries):
            deny(f'{rel} is outside the folders {name} may read (their job card). Answer from what you can read, and say what you could not check.')
        for w in withs:
            wname, wentries = role_folders(reg, w)
            if not in_folders(rp, root, wentries):
                deny(f'{rel} is outside what {wname} may read, so it stays out of this conversation between {name} and {wname}. '
                     'Answer from what you both may read, and say what you could not check.')
    if os.path.isdir(rp):
        deny('Read one file at a time. The HQ file list says what is where.')
    if not rp.lower().endswith(TEXT_EXT):
        deny(f'{os.path.basename(rp)} is not a plain-text file, so this check cannot read it. It is closed to automatic replies.')
    if not os.path.exists(rp):
        return   # Read itself reports that the file does not exist
    try:
        with open(rp, encoding='utf-8', errors='replace') as fh:
            head = fh.read(HEAD)
    except Exception:
        deny('This file could not be checked, so it is not opened.')
    if RED.search(head):
        deny(f'{os.path.relpath(rp, root)} is marked RED. RED material opens only on the founder\'s specific request, '
             'in a conversation with Timothée in Claude.')


if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        deny('The check on automatic replies failed, so this step is refused.')
    sys.exit(0)
