#!/usr/bin/env python3
"""AUTONUITY HQ · checkpoints you can restore (Fri Dec 18, 2026).

The founder: "Create and verify a recoverable backup before making structural changes."

make     archives the HQ, the Desktop HQ folder, the HQ app, the scheduled-task prompts and the
         Chief of Staff's memory into <folder above the HQ>/Backups/HQ_Checkpoint_<date>_<time>_<why>/,
         with every file's SHA-256 in MANIFEST.json, then reads every archive back and compares.
verify   reads a checkpoint's archives back and compares every file with its manifest.
restore  unpacks one archive of a checkpoint into a NEW folder (never over the live HQ).
status   the last verified checkpoint, and what is still unprotected.

It never deletes, never overwrites a file, never sends anything anywhere, and never reads the Keychain.
Run: /usr/bin/python3 -I -B 02_Workforce/tools/hq_backup.py make --why "before the master upgrade"
"""
import argparse, datetime, hashlib, io, json, os, re, sys, tarfile, tempfile

HOME = os.path.expanduser('~')
HQ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
BACKUPS = os.path.join(os.path.dirname(HQ), 'Backups')
STATUS = os.path.join(HQ, '02_Workforce', 'System_Health', 'backups.json')
SOURCES = [  # (archive name, folder, what it is)
    ('HQ', HQ, 'the whole HQ, including the IP Vault, the income store and every Previous copy'),
    ('Desktop_HQ', os.path.join(HOME, 'Desktop', 'Autonuity HQ'), 'the Desktop HQ folder: CLAUDE.md, Phase 1, both .claude folders and the team definitions'),
    ('HQ_App', os.path.join(HOME, 'Desktop', 'AUTONUITY HQ.app'), 'the installed HQ app'),
    ('Scheduled_tasks', os.path.join(HOME, '.claude', 'scheduled-tasks'), 'the prompts of the scheduled tasks'),
    ('Claude_memory', os.path.join(HOME, '.claude', 'projects', os.environ.get('HQ_CLAUDE_PROJECT', 'hq-project'), 'memory'), "the Chief of Staff's memory for this project"),
]
SKIP_NAMES = {'.DS_Store', '__pycache__'}
NOT_COVERED = [
    'Off-device copy: every checkpoint is on this Mac. A lost, stolen or failed Mac loses the HQ and its checkpoints together. Time Machine has no destination.',
    'The Keychain (the Gemini key): never read or copied by the HQ. Keep your own Keychain backup.',
    'The website folder and private folders outside the HQ: the website has its own session.',
    "Claude's conversation transcripts: not copied (they hold whole conversations).",
]
SECRET = re.compile(rb'-----BEGIN [A-Z ]*PRIVATE KEY-----|sk-ant-[A-Za-z0-9_-]{20,}|\bsk-[A-Za-z0-9]{32,}|AIza[0-9A-Za-z_-]{35}|xox[abpr]-[0-9A-Za-z-]{10,}|ghp_[A-Za-z0-9]{36}|AKIA[0-9A-Z]{16}')


def now():
    return datetime.datetime.now().astimezone()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def walk(root):
    for d, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_NAMES)
        for name in sorted(files) + sorted(x for x in dirs if os.path.islink(os.path.join(d, x))):
            if name not in SKIP_NAMES:
                yield os.path.join(d, name)


def make(why):
    stamp = now()
    slug = re.sub(r'[^a-z0-9]+', '_', why.lower()).strip('_')[:48] or 'checkpoint'
    out = os.path.join(BACKUPS, f"HQ_Checkpoint_{stamp:%Y-%m-%d_%H%M}_{slug}")
    if os.path.exists(out):
        sys.exit(f'refused: {out} already exists (a checkpoint is never overwritten)')
    os.makedirs(out, mode=0o700)
    manifest = {'made': stamp.isoformat(timespec='seconds'), 'why': why, 'by': 'hq_backup.py', 'archives': {}}
    secrets, changed = [], []
    for name, root, what in SOURCES:
        if not os.path.exists(root):
            manifest['archives'][name] = {'source': root, 'what': what, 'missing': True}
            continue
        base = os.path.dirname(root.rstrip('/'))
        files, total = {}, 0
        arc = os.path.join(out, f'{name}.tar.gz')
        fd = os.open(arc, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as fh, tarfile.open(fileobj=fh, mode='w:gz', compresslevel=6) as tar:
            tar.add(root, arcname=os.path.relpath(root, base), recursive=False)
            for p in walk(root):
                rel = os.path.relpath(p, base)
                st = os.lstat(p)
                if os.path.islink(p):
                    tar.add(p, arcname=rel, recursive=False)
                    files[rel] = {'link': os.readlink(p)}
                    continue
                if os.path.isdir(p):
                    continue
                with open(p, 'rb') as f:
                    data = f.read()
                if SECRET.search(data):
                    secrets.append(rel)
                info = tar.gettarinfo(p, arcname=rel)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
                files[rel] = {'size': len(data), 'mode': oct(st.st_mode & 0o7777), 'sha256': sha(data)}
                total += len(data)
                if os.lstat(p).st_mtime != st.st_mtime:
                    changed.append(rel)
            for d, dirs, _ in os.walk(root):  # keep empty folders too
                dirs[:] = [x for x in dirs if x not in SKIP_NAMES and not os.path.islink(os.path.join(d, x))]
                for x in dirs:
                    full = os.path.join(d, x)
                    if not os.listdir(full):
                        tar.add(full, arcname=os.path.relpath(full, base), recursive=False)
        manifest['archives'][name] = {'source': root, 'what': what, 'files': len(files), 'bytes': total,
                                      'archive_bytes': os.path.getsize(arc), 'list': files}
    manifest['secrets_found_in'] = secrets
    manifest['changed_while_copying'] = changed
    mpath = os.path.join(out, 'MANIFEST.json')
    fd = os.open(mpath, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    write_restore(out, manifest)
    result = verify(out)
    record(out, manifest, result)
    return out, manifest, result


def verify(out):
    with open(os.path.join(out, 'MANIFEST.json'), encoding='utf-8') as f:
        manifest = json.load(f)
    checked = bad = 0
    problems = []
    for name, a in manifest['archives'].items():
        if a.get('missing'):
            continue
        seen = set()
        with tarfile.open(os.path.join(out, f'{name}.tar.gz'), 'r:gz') as tar:
            for m in tar:
                if m.name not in a['list']:
                    continue
                want = a['list'][m.name]
                seen.add(m.name)
                if 'link' in want:
                    ok = m.issym() and m.linkname == want['link']
                else:
                    f = tar.extractfile(m)
                    ok = f is not None and sha(f.read()) == want['sha256']
                checked += 1
                if not ok:
                    bad += 1
                    problems.append(f'{name}: {m.name} differs')
        missing = set(a['list']) - seen
        bad += len(missing)
        problems += [f'{name}: {x} missing from the archive' for x in sorted(missing)[:20]]
    return {'verified_at': now().isoformat(timespec='seconds'), 'files_checked': checked, 'differences': bad,
            'ok': bad == 0 and checked > 0, 'problems': problems[:20]}


def restore(out, name, dest):
    if os.path.exists(dest):
        sys.exit(f'refused: {dest} exists. Restore goes into a new folder; the live HQ is never overwritten.')
    os.makedirs(dest, mode=0o700)
    with tarfile.open(os.path.join(out, f'{name}.tar.gz'), 'r:gz') as tar:
        for m in tar.getmembers():
            if m.name.startswith('/') or '..' in m.name.split('/'):
                sys.exit(f'refused: unsafe path in archive: {m.name}')
        tar.extractall(dest)
    return dest


def write_restore(out, manifest):
    rows = '\n'.join(f"| `{n}.tar.gz` | {a['what']} | {a.get('files', 0)} |" for n, a in manifest['archives'].items() if not a.get('missing'))
    when = datetime.datetime.fromisoformat(manifest['made'])
    text = f"""# How to restore this checkpoint

**Made {when:%a %b %d, %Y at %H:%M} (Toronto), {manifest['why']}, by your Chief of Staff (Claude) with `02_Workforce/tools/hq_backup.py`.** It is a local copy on this Mac.

| File | What it holds | Files |
|---|---|---|
{rows}
| `MANIFEST.json` | every file's size, permissions and SHA-256 fingerprint | |

## The easy way

Tell your Chief of Staff: "Restore the checkpoint {os.path.basename(out)}." The current version is moved aside first, never deleted.

## Check it first (changes nothing)

```
/usr/bin/python3 -I -B {HQ}/02_Workforce/tools/hq_backup.py verify "{out}"
```

## Unpack one part into a new folder, to compare or copy back

```
/usr/bin/python3 -I -B {HQ}/02_Workforce/tools/hq_backup.py restore "{out}" HQ {os.path.dirname(HQ)}/HQ_restored_$(date +%Y%m%d_%H%M)
```

## Replace the whole HQ (only on your word; close HQ and every Claude session first)

```
cd "{os.path.dirname(HQ)}" && mv HQ "HQ_moved_aside_$(date +%Y%m%d_%H%M)" && tar -xzf "{out}/HQ.tar.gz"
```

On a new or repaired Mac: copy this folder from your off-device copy, install the Claude app, then unpack `HQ.tar.gz` into the folder above the HQ, `Desktop_HQ.tar.gz` and `HQ_App.tar.gz` onto the Desktop, `Scheduled_tasks.tar.gz` into `$HOME/.claude/` and `Claude_memory.tar.gz` into the project's folder under `$HOME/.claude/projects/`. Then run `verify` above and the HQ's own tests.

## Not covered

""" + '\n'.join(f'- {x}' for x in NOT_COVERED) + '\n'
    fd = os.open(os.path.join(out, 'RESTORE.md'), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)


def record(out, manifest, result):
    os.makedirs(os.path.dirname(STATUS), exist_ok=True)
    data = {'checkpoints': []}
    if os.path.exists(STATUS):
        with open(STATUS, encoding='utf-8') as f:
            data = json.load(f)
    data['checkpoints'].append({
        'path': out, 'made': manifest['made'], 'why': manifest['why'], 'verified': result,
        'files': sum(a.get('files', 0) for a in manifest['archives'].values()),
        'bytes': sum(a.get('bytes', 0) for a in manifest['archives'].values()),
        'archive_bytes': sum(a.get('archive_bytes', 0) for a in manifest['archives'].values()),
        'sources': {n: {'source': a['source'], 'files': a.get('files', 0), 'missing': bool(a.get('missing'))} for n, a in manifest['archives'].items()},
        'secrets_found_in': manifest['secrets_found_in'], 'changed_while_copying': manifest['changed_while_copying'],
        'off_device': False})
    data['not_covered'] = NOT_COVERED
    tmp = STATUS + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, STATUS)


def status():
    if not os.path.exists(STATUS):
        return {'last_verified': None, 'not_covered': NOT_COVERED}
    with open(STATUS, encoding='utf-8') as f:
        data = json.load(f)
    ok = [c for c in data['checkpoints'] if c['verified'].get('ok')]
    last = ok[-1] if ok else None
    return {'last_verified': last and {k: last[k] for k in ('path', 'made', 'files', 'archive_bytes', 'off_device')},
            'verified_at': last and last['verified']['verified_at'], 'checkpoints': len(data['checkpoints']),
            'not_covered': data.get('not_covered', NOT_COVERED)}


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('make'); x.add_argument('--why', required=True)
    x = s.add_parser('verify'); x.add_argument('checkpoint')
    x = s.add_parser('restore'); x.add_argument('checkpoint'); x.add_argument('part'); x.add_argument('dest')
    s.add_parser('status')
    a = p.parse_args()
    if a.cmd == 'make':
        out, m, r = make(a.why)
        print(json.dumps({'checkpoint': out, 'verified': r, 'secrets_found_in': m['secrets_found_in'],
                          'changed_while_copying': m['changed_while_copying'],
                          'parts': {n: (x.get('files'), x.get('archive_bytes')) for n, x in m['archives'].items()}}, indent=1))
    elif a.cmd == 'verify':
        print(json.dumps(verify(os.path.abspath(a.checkpoint)), indent=1))
    elif a.cmd == 'restore':
        print(restore(os.path.abspath(a.checkpoint), a.part, os.path.abspath(os.path.expanduser(a.dest))))
    else:
        print(json.dumps(status(), indent=1))


if __name__ == '__main__':
    main()
