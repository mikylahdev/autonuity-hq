# AUTONUITY HQ: architecture

This note goes one level below the README. Everything here is taken from the code in this repository.

## 1. Layers

| Layer | Files | Responsibility |
|---|---|---|
| Interface | `HQ_Home.html`, `Interface/hq-*.js`, `Interface/*.css` | Draws every area from data files. Holds no logic that changes records. Re-reads its data once a minute and when the tab returns. |
| Page data | `Interface/hq-workforce.js`, `hq-data.js`, `hq-briefing-data.js`, `hq-health-data.js`, `hq-team-review-data.js` | `window.HQ_*` objects. Written by the tools (`workforce.py render`, `hq_briefing.py build`, `system_health.py build`, `team_review.py build`). **In this repository they are fictional samples.** |
| Desktop app | `Interface/App/AUTONUITY_HQ.swift` | A WebKit window that loads the page from disk. Receives button presses through script message handlers and runs the Python tools with fixed arguments (`/usr/bin/python3 -I -B ... --root <HQ>`). Starts the background runners when their switch is on. No server, no network listener. |
| Gate | `02_Workforce/tools/workforce.py` | The only writer of queue items, reviews, decisions, tasks, inbox threads, meetings and drafts. Atomic writes, a file lock, mode 600, hash-chained audit. Starts no programs. |
| Runners | `inbox_responder.py`, `boardroom.py`, `followthrough.py` | Hold read-only Claude runs and file their answers through the gate. |
| Guards | `inbox_responder_guard.py`, `preaction_check.py` (+ `.sh`) | Check every read of a background run; check every tool call of an interactive Claude Code session. |
| Derived views | `boardroom_deck.py`, `actions.py`, `hq_briefing.py`, `system_health.py`, `team_review.py`, `voices.py` | Build slides, actions, briefing, health, reviews and voice proposals from records. Never decide or send. |
| Policy | `02_Workforce/registry.json`, `policy.json`, runner JSON files | Roster and access, gate rules, switches and limits. |

## 2. The approval gate

An approval-queue item (`AQ-####`) has versions. Each version stores its draft's SHA-256 and a **fingerprint**: a SHA-256 over the type, destination, content hash, cost, scope and evidence. From the fingerprint the gate derives a short human code (`ABC-DEF`).

```
propose ──► awaiting_rules ──► awaiting_judge ──► awaiting_founder ──► approved / rejected
              │ block/flag          │ block/disagree        │
              └──── back to author ─┘                       └── decide: words must name the id and the code
amend (new version) ──► every earlier review and approval is void ──► awaiting_rules
```

- `review --by rules` must come before `review --by judge`; an unknown verdict counts as a block.
- `policy.json` `blocks` and `flags` run on every version (regular expressions), and a cost over `spend_cap_cad_month` blocks.
- A decision counts only if the gate recorded it in the audit and the audit chain holds. Negative wording (no, not, not yet) is never recorded as approval.
- Destinations matching `test_destinations` (`.invalid`, `example.com/org/net`) are test destinations.
- There is no executor. `execute` always refuses (and audits the refusal with its reasons); `done` records that the founder sent an approved item by hand.

**Decision cards** (`D-####`) are the simpler path used from the interface: Confirm, Not confirm or Change, recorded only by `decision-record`, which the app calls from an isolated `WKContentWorld` and only after a real click on a visible button. The pre-action check refuses these commands from a Claude session.

## 3. Read-only Claude runs

```
claude -p --restricted --tools Read --strict-mcp-config --disable-slash-commands \
       --no-session-persistence --settings <generated> --output-format stream-json \
       --json-schema <schema> --max-budget-usd <budget_usd>
```

- The generated settings install `inbox_responder_guard.py` as the run's own `PreToolUse` hook, so every `Read` is checked against the role's `read` folders and the closed areas.
- The environment passed to the run drops `ANTHROPIC*` and `CLAUDE*` variables (tested).
- Answers must match the JSON schema; the runner files them through `workforce.py` and logs the run (agent, kind, ok, cost).
- Limits come from the runner's JSON file: `attempts`, `retry_wait_seconds`, `timeout_seconds`, `budget_usd`, and daily caps.

## 4. The Boardroom

`13_Human_Approval_Centre/Boardroom/MT-####.json` holds a meeting. `boardroom.py` advances it one step per start:

1. agenda by the chair (the Chief of Staff);
2. presentations, in turn, each hearing everyone before;
3. a second round in meetings of up to `second_round_max` members;
4. answers when the founder speaks (up to `answerers_max`, otherwise the chair);
5. live discussion rounds (`parallel_runs` at once; capped by `discussion_rounds_max`, `discussion_messages_max`, `discussion_turns_max`, `meeting_runs_max`, `runs_per_day`); motions collect support, oppose or abstain;
6. minutes by the chair;
7. `workforce.py meeting-connect`: Team tasks, decision cards (`cards_per_day`), one inbox message and a proposed next meeting.

In a meeting each run may read only what every participant may read, so nothing passes from one member's folders to another's.

`boardroom_deck.py build(meeting, ctx)` turns the record into slides in fixed sections (executive summary, accomplished, discovered, risks, recommendations, disagreements, decisions, next steps, questions, discussion, outcome). `faithful()` re-checks every quoted line against the contribution it came from. `pptx()` writes an Office Open XML deck with shapes only.

## 5. The pre-action check

`preaction_check.sh` pipes the hook input to `preaction_check.py`. If the Python check cannot run, the wrapper blocks agent actions, shell commands, web access and agent starts (fail closed).

Inside an `autonuity-*` agent:
- only the tools on its roster entry, and only its folders;
- a paused agent is stopped;
- web-reading agents cannot open files with a confidential mark in their first 3,000 characters, learner and family records, or documents the check cannot read (PDF, Word, mail, archives, images);
- web searches and page addresses may not carry private terms, emails or phone numbers, and are logged before they leave.

In the Chief of Staff's own session:
- shell commands that send, upload, deploy, register, pay, change schedules or keychains, or delete records in protected folders are blocked;
- writes into the read-only website project are blocked;
- founder-only commands (decisions, meeting calls, voice settings) are refused.

Both logs (`blocked_actions.jsonl`, `web_requests.jsonl`) are hash-chained; `--verify` checks them.

## 6. Data files written at runtime (not in this repository)

```
13_Human_Approval_Centre/Queue/      approval items and drafts
13_Human_Approval_Centre/Decisions/  decision cards
13_Human_Approval_Centre/Inbox/      My Inbox and Staff Inbox threads, attachments
13_Human_Approval_Centre/Boardroom/  meetings, founder availability
13_Human_Approval_Centre/Audit/      audit.jsonl, blocked_actions.jsonl, web_requests.jsonl (hash-chained)
02_Workforce/Work/                   tasks, runs, deadlines
02_Workforce/*/Runs/                 run logs per runner
```

All of these are excluded by `.gitignore`.

## 7. Public-copy changes

The tools originally used fixed paths on the founder's Mac. In this copy:

- `HQ_ROOT` (default `$HOME/autonuity-hq`) names the real HQ for `workforce.py`, `inbox_responder.py`, `voices.py`, `actions.py` and `hq_briefing.py`. Any other root is treated as a test copy, as before.
- `preaction_check.py` uses `HQ_ROOT` or the folder it sits in, and generic protected folders (`HQ_HOME`, `HQ_WEBSITE_DIR`, `HQ_PRIVATE_TERMS`).
- The app opens `HQ_ROOT` or `$HOME/autonuity-hq`.
- Runner switches are off. A former-brand wording rule was removed from `policy.json`.
- The plan slide's target line is `HQ_PLAN_TARGET_CAD` (default 0: no line).
- `test_preaction.py` skips four tests that read private files when those files are absent.
