#!/usr/bin/env python3
"""AUTONUITY HQ · Team voices (Fri Dec 18, 2026; the founder's master upgrade, section 11: "Give every AI team member a unique,
natural-sounding adult voice. I want to recognize who is speaking even when I am looking away from the screen.")

Proposes one of this Mac's own English voices for each team member, saved under the member's permanent id in
02_Workforce/Voices/proposed.json:
  - a feminine voice for a member with a feminine name, a masculine one for a masculine name (Voices/catalog.json);
  - never the same voice for two members (a voice and its Enhanced or Premium version are one voice);
  - the chair and the revenue team first (catalog.json's priority), so Timothée, Idris, Robyn and Vera are distinct;
  - a member with a name of either kind, or with no name, stays in text mode until the founder chooses in Voice Settings;
  - when there are not enough voices, the rest stay in text mode and are listed as missing.
A proposal that still has its voice is kept as it is: a newly installed voice only fills a member in text mode.
The founder's own choices are saved apart (Voices/saved.json), only by their Save in the HQ app (workforce.py voices-save),
and always win. This tool reads the list of voices (`say -v ?`), sends nothing anywhere and never plays a sound.

  /usr/bin/python3 -I -B 02_Workforce/tools/voices.py propose [--root HQ]
  /usr/bin/python3 -I -B 02_Workforce/tools/voices.py status [--root HQ]
"""
import argparse, json, os, re, subprocess, sys, tempfile, datetime as dt

ROOT = os.environ.get('HQ_ROOT') or os.path.join(os.path.expanduser('~'), 'autonuity-hq')
LINE = re.compile(r'^(?P<name>.+?)\s+(?P<lang>[a-z]{2,3}_[A-Za-z0-9-]+)\s+#')


def path(root, which):
    return os.path.join(root, '02_Workforce', 'Voices', f'{which}.json')


def load(root, which, default=None):
    try:
        with open(path(root, which), encoding='utf-8') as fh:
            return json.load(fh)
    except FileNotFoundError:
        return default


def base(name):
    """'Samantha (Enhanced)' and 'Samantha' are one voice."""
    return str(name).split(' (')[0].strip()


def installed():
    """This Mac's voices, from `say -v ?`: [(name, lang)]."""
    out = subprocess.run(['/usr/bin/say', '-v', '?'], capture_output=True, text=True, timeout=30).stdout
    return [(m.group('name').strip(), m.group('lang')) for m in map(LINE.match, out.splitlines()) if m]


def kinds(cat):
    k = {}
    for kind, names in (cat.get('voices') or {}).items():
        for n in names:
            k[n] = kind
    return k


def usable(cat, voices):
    """English, not a novelty voice, and of a known kind: {base name: (kind, lang)}."""
    never, kind = set(cat.get('never') or []), kinds(cat)
    out = {}
    for name, lang in voices:
        b = base(name)
        if lang.startswith('en') and b not in never and b in kind and b not in out:
            out[b] = (kind[b], lang)
    return out


def member_kind(cat, role):
    n = role.get('name')
    if not n:
        return None
    for kind, names in (cat.get('names') or {}).items():
        if n in names:
            return kind
    return 'choose'   # a name of either kind: the founder chooses in Voice Settings


def propose(root, voices=None, when=None):
    cat = load(root, 'catalog')
    with open(os.path.join(root, '02_Workforce', 'registry.json'), encoding='utf-8') as fh:
        roles = json.load(fh)['roles']
    have = usable(cat, installed() if voices is None else voices)
    old = (load(root, 'proposed', {}) or {}).get('members') or {}
    pr = cat.get('priority') or []
    order = sorted(roles, key=lambda r: (pr.index(r['id']) if r['id'] in pr else len(pr), r['id']))
    used, members = set(), {}
    for r in order:   # first keep every earlier proposal whose voice is still here and of the member's kind
        o, k = old.get(r['id']) or {}, member_kind(cat, r)
        v = o.get('voice')
        if o.get('mode') == 'voice' and v in have and have[v][0] == k and v not in used:
            used.add(v)
            members[r['id']] = dict(o)
    for r in order:   # then fill the rest, in order, with voices nobody has
        if r['id'] in members:
            continue
        k = member_kind(cat, r)
        free = [v for v in (cat['voices'].get(k) or []) if v in have and v not in used] if k in ('feminine', 'masculine') else []
        if free:
            used.add(free[0])
            members[r['id']] = {'mode': 'voice', 'voice': free[0], 'lang': have[free[0]][1], 'kind': k, 'rate': 1.0, 'volume': 1.0}
        else:
            members[r['id']] = {'mode': 'text', 'voice': None, 'lang': None, 'kind': k, 'rate': 1.0, 'volume': 1.0,
                                'why': ('no name yet' if k is None else 'your choice: a name of either kind' if k == 'choose'
                                        else f'no {k} voice left on this Mac')}
    data = {'format': 'autonuity.voices.proposed.v1', 'at': (when or dt.datetime.now().astimezone()).isoformat(timespec='seconds'),
            'by': 'voices.py', 'installed': sorted(have), 'members': members,
            'missing': sorted(rid for rid, m in members.items() if m['mode'] == 'text')}
    os.makedirs(os.path.dirname(path(root, 'proposed')), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.proposed-', dir=os.path.dirname(path(root, 'proposed')))
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path(root, 'proposed'))
    return data


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', default=ROOT)
    ap.add_argument('cmd', choices=('propose', 'status'))
    a = ap.parse_args(argv)
    d = propose(a.root) if a.cmd == 'propose' else load(a.root, 'proposed')
    if not d:
        print('No proposal yet: run propose.')
        return 0
    saved = (load(a.root, 'saved', {}) or {}).get('members') or {}
    for rid, m in d['members'].items():
        s = saved.get(rid)
        print(f"{rid:14} {(s or m).get('voice') or 'text mode':10} {'saved by you' if s else 'proposed'}"
              + ('' if (s or m).get('voice') else f" ({m.get('why')})"))
    return 0


if __name__ == '__main__':
    sys.exit(main())
