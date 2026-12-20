#!/usr/bin/python3 -I
"""AUTONUITY HQ · a SessionStart hook: which of the founder's Inbox messages are waiting for the Chief of Staff.

Since Mon Dec 14, 2026 the HQ app files the founder's messages in the HQ the moment they press Send. At the start of each
HQ conversation in Claude, this lists the conversations whose latest message is the founder's and still waiting (state
"queued"), so the Chief of Staff reads them first. It only reads the Inbox files. It never changes anything, never sends
anything and never stops a conversation from starting. --root is for tests on a copy.

Since Tue Dec 15, 2026 the automatic-reply helper (inbox_responder.py) answers waiting messages by itself when it is
switched on. This also lists the messages it could not answer, the tasks its replies added for a working session that
are still open, and a conversation it is answering right now (leave that one to it).
"""
import json, os, sys

HQ = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))


def waiting(root):
    inbox = os.path.join(root, '13_Human_Approval_Centre', 'Inbox')
    out, unread = [], []
    for f in sorted(os.listdir(inbox)) if os.path.isdir(inbox) else []:
        if not (f.startswith('TH-') and f.endswith('.json')):
            continue
        try:
            with open(os.path.join(inbox, f), encoding='utf-8') as fh:
                t = json.load(fh)
            msgs = t.get('messages') or []
            if t.get('state') == 'queued' and msgs and msgs[-1].get('from') == 'founder':
                mine = []   # every message of the founder's since the team last wrote in this conversation
                for m in reversed(msgs):
                    if m.get('from') != 'founder':
                        break
                    mine.insert(0, m)
                out.append((t, mine))
        except (OSError, ValueError, AttributeError, TypeError):
            unread.append(f)   # one damaged file never hides the others
    return out, unread


def load(p, default):
    try:
        with open(p, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def automatic(root):
    """What the automatic-reply helper left for a conversation in Claude: (lines, the thread it is answering now)."""
    st = load(os.path.join(root, '02_Workforce', 'Inbox_Responder', 'state.json'), {})
    if not isinstance(st, dict):
        return [], None
    lines, busy = [], None
    w = st.get('working')
    if isinstance(w, dict) and w.get('thread'):
        busy = w['thread']
    for tid, u in sorted((st.get('unanswered') or {}).items()):
        t = load(os.path.join(root, '13_Human_Approval_Centre', 'Inbox', f'{tid}.json'), {})
        ms = t.get('messages') or []
        if isinstance(u, dict) and u.get('note_message') and len(ms) == u['note_message']:   # nothing written since the note
            lines.append(f"- {tid} · to {t.get('with_name')}: the automatic reply did not work ({u.get('why')}), "
                         f"{str(u.get('at'))[:16].replace('T', ' ')}. The founder's message is still unanswered.")
    open_tasks = {x.get('id'): x for x in (load(os.path.join(root, '02_Workforce', 'Work', 'tasks.json'), {}).get('items') or [])
                  if x.get('state') in ('todo', 'doing', 'waiting')}
    for tid, f in sorted((st.get('follow_ups') or {}).items()):
        x = open_tasks.get(tid)
        if x:
            lines.append(f"- {tid} · for {x.get('owner')} · from {f.get('thread') if isinstance(f, dict) else '?'}: “{str(x.get('title'))[:200]}” "
                         "(added by an automatic reply for a working session; still open)")
    return lines, busy


def main(argv):
    root = argv[argv.index('--root') + 1] if '--root' in argv else HQ
    found, unread = waiting(root)
    auto, busy = automatic(root)
    if not found and not unread and not auto:
        return
    lines = [] if found or not unread else ['HQ Inbox: no messages from the founder are waiting.']
    if found:
        n = sum(len(ms) for _, ms in found)
        lines += [f'HQ Inbox: {n} message(s) from the founder in {len(found)} conversation(s), filed in the HQ and waiting for the '
                  'Chief of Staff (read from the Inbox files when this conversation started):']
    if unread:
        lines.append(f"HQ Inbox: {len(unread)} conversation file(s) could not be read and may hold a message from the founder: {', '.join(unread[:5])}.")
    for t, ms in found[:10]:
        lines.append(f"- {t['id']} · to {t.get('with_name')} · {t.get('subject') or 'no subject'}"
                     + (' · the automatic-reply helper is answering this one now: leave it to the helper' if t['id'] == busy else ''))
        if len(ms) > 3:
            lines.append(f"  ({len(ms) - 3} earlier message(s) from the founder here: workforce.py inbox lists them)")
        for m in ms[-3:]:
            body = ' '.join(str(m.get('body') or '').split())
            lines.append(f"  · {m.get('kind')} · {str(m.get('at'))[:16].replace('T', ' ')}: “{body[:280]}{'…' if len(body) > 280 else ''}”")
    if len(found) > 10:
        lines.append(f'- and {len(found) - 10} more (workforce.py inbox lists them all)')
    if found:
        lines.append("These are Inbox messages filed as the founder's (by the HQ app, or by the Chief of Staff from words the founder "
                     "pasted), read from files. Handle them as Inbox requests under the existing "
                     "rules. A decision is never taken from the Inbox: it needs the founder's own words in this chat. Scheduled tasks "
                     "act on these only if their own instructions cover the Inbox.")
    if auto:
        lines += ['HQ Inbox, automatic replies: these need the Chief of Staff in a conversation:'] + auto
    print(json.dumps({'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': '\n'.join(lines)}}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        sys.stdin.read()
    except Exception:
        pass
    try:
        main(sys.argv[1:])
    except Exception:
        pass   # never stop or disturb a conversation from starting
    sys.exit(0)
