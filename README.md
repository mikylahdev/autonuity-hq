# AUTONUITY HQ

**A human-in-the-loop AI workforce for a solo founder: agents propose, the founder approves.**

Status: **Private prototype · runs locally on macOS.** This repository is a sanitized public copy of the engineering. It runs with fictional sample data only.

- Live demo (fictional data, nothing is sent): https://mikylah.dev/demos/autonuity-hq/
- Case study: https://mikylah.dev/projects/autonuity-hq/

---

## Contents

- [Vision](#vision)
- [Screenshots](#screenshots)
- [Features](#features)
- [Agent orchestration](#agent-orchestration)
- [Model integrations](#model-integrations)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Repository layout](#repository-layout)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Safety and governance](#safety-and-governance)
- [Testing](#testing)
- [Known limitations](#known-limitations)
- [Future improvements](#future-improvements)
- [My role and AI-assisted development](#my-role-and-ai-assisted-development)
- [Licence](#licence)
- [Credits and third-party assets](#credits-and-third-party-assets)

---

## Vision

AUTONUITY HQ is a local "operating system" for a one-person company. A roster of 23 active AI roles (Chief of Staff, Rules Enforcement, an Independent Judge, research, curriculum, legal, security and more) does the reading, drafting and analysis. The founder stays the only decision-maker.

The design rules, enforced in code rather than in prompts alone:

- **Agents propose, the founder approves.** Every consequential action (send, publish, spend, book, deploy, share personal data and similar) goes through an approval queue with two independent reviews and then the founder's own decision.
- **Nothing is simulated.** The interface shows only states that exist in the records. A run that did not happen is never shown as work.
- **External actions are off.** There is no code path that sends email, posts, pays or deploys. Approved items are sent by the founder, by hand.
- **Every run is bounded.** Each Claude run is read-only, has a dollar budget, a time limit and a daily run cap.

## Screenshots

All screenshots show the fictional sample data from this repository.

| Today | Approvals |
|---|---|
| ![Today view with fictional sample data](docs/screenshots/hq-demo-1-today.jpg) | ![Approvals view with fictional decision cards](docs/screenshots/hq-demo-2-approvals.jpg) |
| **Team** | **Boardroom meeting** |
| ![Team org chart with fictional statuses](docs/screenshots/hq-demo-3-team.jpg) | ![Boardroom meeting with fictional contributions](docs/screenshots/hq-demo-4-boardroom-meeting.jpg) |

## Features

### Implemented and working in the private HQ

| Area | What it does | Code |
|---|---|---|
| Approval gate | Proposals, Rules review, Independent Judge review, founder decision, each bound to a fingerprint of the exact version; any change voids the reviews | `02_Workforce/tools/workforce.py` |
| Decision cards | Confirm / Not confirm / Change buttons recorded only by the macOS app, bound to the card's version and code | `workforce.py`, `Interface/App/AUTONUITY_HQ.swift`, `Interface/hq-decide.js` |
| Pre-action check | A Claude Code `PreToolUse` hook: per-role folder access, paused agents stopped, sending/deleting/deploying commands blocked, web requests logged before they leave, hash-chained logs; fails closed | `preaction_check.py`, `preaction_check.sh` |
| Team Inbox and Staff Inbox | The founder writes to any role; the addressed role answers in a read-only Claude run; one colleague question or hand-off per message | `inbox_responder.py`, `inbox_responder_guard.py`, `Interface/hq-inbox.js` |
| Boardroom | Meetings with an agenda, presentations, a second round, live discussion rounds, motions, minutes, then tasks and decision cards | `boardroom.py`, `Interface/hq-boardroom.js` |
| Slide deck builder | Builds the meeting's slides from members' own filed words; every quote is checked against its source; exports a PowerPoint file | `boardroom_deck.py`, `Interface/hq-presentation.js` |
| Follow-through | After a founder decision: marks it done, adds the task, installs prepared documents (earlier copies kept) or revises the card after a Change | `followthrough.py` |
| Decision-to-action | Every approved card gets one owned, dated Team task with a measurable outcome and follow-up date | `actions.py` |
| Team voices | Proposes a distinct macOS system voice per role for read-aloud; founder's choices always win | `voices.py`, `Interface/hq-voices.js` |
| System health | Fourteen checks from records and read-only tests, including a restore drill of the last checkpoint | `system_health.py`, `hq_backup.py`, `Interface/hq-health.js` |
| Weekly reviews | Per-role reviews from records only, with evidence or "not shown yet" | `team_review.py`, `Interface/hq-team-review.js` |
| Briefing | "Since your last visit": deliverables that exist as files, work underway, decisions waiting | `hq_briefing.py`, `Interface/hq-briefing.js` |
| macOS app | Native window around the local page (WebKit), with an isolated script world for the founder's buttons; no server, no network listener | `Interface/App/` |

### In this public repository: runs with fictional data

- The whole interface (`HQ_Home.html`) opens from disk with the fictional sample in `Interface/hq-data.js` and `Interface/hq-workforce.js`.
- All Python tools and their unit tests. The tests build throwaway HQ copies with fictional data and use a stand-in for the `claude` command, so they make no model call.
- The macOS app source and build scripts.
- The roster (`02_Workforce/registry.json`), policy (`policy.json`) and the switches for each runner, all set to **off**.

### Simulated in the web demo

The demo at mikylah.dev is the same interface with the same fictional data. No agent runs, and sending, calling meetings and deciding are switched off. Every meeting, message and card there is sample content.

### Not included (business modules)

The private HQ also has commercial modules (client pipeline, revenue and income dashboards, costs, sponsorships, proposals and their PDF builder, market intelligence, launch readiness, opportunity cost) and a Gemini-based research helper. They work from private business records, so their code, data, tests and pages are left out. In `HQ_Home.html` those areas show a short "not included" note. `workforce.py` still has some commands that write those records (for example `pipeline-add`, `call-record`, `expense-record`); they are part of the gate's code but have no data or page here.

Also not included: the agents' prompt files (`.claude/agents/*.md`), job cards, the workforce rules documents, the team-functions map (`team_functions.json`, optional in the code), scheduled-session prompts, and every real record (meetings, decisions, inbox, runs, audit logs).

## Agent orchestration

**Roles.** `02_Workforce/registry.json` lists each role: an id, a display name, a title, who it reports to, its status, whether it may use web tools, the folders it may read and its paused switch. Each role runs as a Claude Code subagent named `autonuity-<role>`. Agents do not message each other directly: work flows through the Chief of Staff and the two inboxes, so every hand-off leaves a record.

**Runs.** A run is one non-interactive call of the local `claude` command. The runners (`inbox_responder.py`, `boardroom.py`, `followthrough.py`) start it with `-p --restricted --tools Read --strict-mcp-config --disable-slash-commands --no-session-persistence`, a JSON schema for the answer and `--max-budget-usd`. Every file the run asks to read is checked by `inbox_responder_guard.py` against that role's folders. The runner, not the model, files the answer through `workforce.py`. Each run is logged with its cost.

**Approval queue.** `workforce.py propose` files an action with its type, destination, content, cost, scope and evidence. Then:

1. **Rules Enforcement** reviews it (`review --by rules`). `policy.json` adds automatic blocks (for example forbidden brand wording) and flags (email addresses, phone numbers, text that looks like copied instructions).
2. The **Independent Judge** reviews it separately (`review --by judge`), and can only review after Rules.
3. The **founder** decides (`decide`), in words that must include the item's id and its short code. Words that say no, not or not yet are never recorded as approval.

Each review is bound to a SHA-256 fingerprint of the exact version. Changing the recipient, content, cost or scope voids both reviews and any approval. Gate events go to a hash-chained audit file. There is no executor: an approved item is sent by the founder by hand.

**Boardroom meetings.** A meeting record moves through: agenda (the chair) → presentations (each participant, hearing everyone before them) → a second round (agree, challenge, build) → live discussion rounds when the founder speaks (each member speaks or passes; motions collect positions, never decisions) → minutes (the chair) → `meeting-connect`, which turns the minutes into Team tasks, decision cards (at most three new cards a day) and a proposed next meeting. Each contribution is that member's own read-only run.

**Slide deck.** `boardroom_deck.py` builds slides from members' filed words, cut only at sentence or word boundaries. `faithful()` checks every quoted line against its source contribution, and a slide that fails is dropped. Figures from records are labelled "record" or "projection". It can write a `.pptx` file (shapes only, no macros or links).

**Follow-through.** The macOS app starts `followthrough.py` after a founder press, if switched on. It completes only what the card says and never sends, publishes, pays or deletes.

**Voices.** `voices.py` reads the Mac's installed voices (`say -v ?`) and proposes a distinct one per role. It never plays a sound and saves only a proposal; the founder's own choices are saved by the app.

## Model integrations

- **Claude (Anthropic)** through the local Claude Code command line (`claude -p`), signed in to the founder's plan. There is no API key in this code. Each runner has a per-run budget (`budget_usd`, passed as `--max-budget-usd`), a time limit, retry settings and daily caps (`runs_per_day` for the Boardroom, `staff_runs_per_day` for colleague runs, `cards_per_day` for meeting cards). `system_health.py` reports today's runs against those caps and the summed run costs.
- **Gemini (Google)** was used in the private HQ for one research helper, with its key kept in the macOS Keychain. That module is a business module and is **not included** here.
- **Spending cap.** `policy.json` holds a monthly spending cap (`spend_cap_cad_month`); the gate blocks a proposal whose cost is above it.

## Architecture

```mermaid
flowchart LR
  F([Founder]) -->|clicks| APP[macOS app<br/>AUTONUITY_HQ.swift<br/>WebKit window]
  APP -->|loads from disk| UI[HQ_Home.html<br/>Interface/*.js, *.css]
  UI -->|reads| DATA[(Interface/hq-workforce.js<br/>hq-data.js<br/>page data)]
  APP -->|button presses only| WF[workforce.py<br/>approval gate]
  WF -->|writes| REC[(Queue, Decisions, Inbox,<br/>Boardroom, Work<br/>hash-chained audit)]
  WF -->|render| DATA
  APP -->|starts if switched on| RUN[inbox_responder.py<br/>boardroom.py<br/>followthrough.py]
  RUN -->|claude -p --tools Read<br/>budget, timeout| CL[Claude CLI]
  CL -->|every read checked| G[inbox_responder_guard.py]
  RUN -->|files answers via| WF
  CS[Chief of Staff session<br/>Claude Code] -->|every tool call| PA[preaction_check.py<br/>PreToolUse hook]
  CS --> WF
  POL[(registry.json<br/>policy.json)] --> WF
  POL --> PA
  POL --> G
```

A Boardroom meeting, from the founder's press to approval cards:

```mermaid
sequenceDiagram
  actor F as Founder
  participant A as macOS app
  participant W as workforce.py
  participant B as boardroom.py
  participant C as Claude CLI (read-only run)
  F->>A: Call meeting (topic, members)
  A->>W: meeting-founder (checked, audited)
  A->>B: start runner (if boardroom.json enabled)
  B->>C: Chair: prepare the agenda
  C-->>B: agenda (JSON schema)
  B->>W: meeting-post
  loop each participant
    B->>C: present, hearing everyone before you
    C-->>B: contribution
    B->>W: meeting-post
  end
  B->>C: second round (agree, challenge, build)
  F->>A: speaks or opens a discussion
  A->>W: meeting-founder
  B->>C: discussion rounds (speak or pass, motions)
  B->>C: Chair: minutes
  B->>W: meeting-connect
  W-->>F: Team tasks, decision cards (max 3 a day), next meeting
  F->>A: Confirm / Not confirm / Change on a card
  A->>W: decision-record (bound to version + code)
```

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tech stack

- **Interface:** HTML, CSS and plain JavaScript, no framework and no build step. Opens straight from disk. Self-hosted variable fonts (Archivo, Newsreader).
- **Desktop app:** Swift 5, AppKit, WebKit, PDFKit, UniformTypeIdentifiers; built with `swiftc` and ad-hoc code signing.
- **Tools:** Python 3 standard library only (no third-party packages), run as `/usr/bin/python3 -I -B`.
- **Agents:** Claude Code subagents and hooks; the Claude CLI in print mode for background runs.
- **Storage:** JSON and JSONL files with atomic writes, file locks, mode 600 and hash-chained audit logs.

## Repository layout

```
HQ_Home.html                     the interface (opens from disk)
Interface/                       page scripts and styles, fonts, fictional data files
  hq-data.js, hq-workforce.js    fictional sample data (both feeds)
  App/                           macOS app: AUTONUITY_HQ.swift, Info.plist, build_app.sh, icon scripts
01_Company_Brain/Brand_Assets/   AUTONUITY logo, icons and the night scenery the interface uses
02_Workforce/
  registry.json, policy.json     roster and gate policy
  boardroom.json, followthrough.json, inbox_responder.json   runner switches (all off here)
  schedules.json, team_functions.json, Voices/catalog.json
  Test_Sandbox/                  fictional page data (briefing, health, team review)
  tools/                         Python tools and their tests
.claude/settings.example.json    example Claude Code hooks (pre-action check, inbox check)
docs/                            architecture notes and screenshots
```

## Getting started

Requirements: macOS 13 or later (developed on macOS 26), `/usr/bin/python3` (3.9 or later), and the Xcode Command Line Tools for the app. The Claude CLI is only needed to run agents, not to view the interface or run the tests.

**1. Open the interface with fictional data**

```sh
open HQ_Home.html
```

**2. Run the tests** (no network, no model calls)

```sh
cd 02_Workforce/tools
# the follow-through PDF test needs the small WebKit PDF builder, compiled once:
xcrun swiftc -O builders/brief_pdf/render_pdf.swift -o builders/brief_pdf/render_pdf
for t in test_*.py; do /usr/bin/python3 -I -B "$t"; done
```

**3. Build the macOS app** (into an empty folder)

```sh
sh Interface/App/build_app.sh /path/to/an/empty/folder
HQ_ROOT="$PWD" open "/path/to/an/empty/folder/AUTONUITY HQ.app"
```

The app opens `HQ_ROOT/HQ_Home.html` when `HQ_ROOT` is set, otherwise `autonuity-hq` in your home folder. When opened from Finder, macOS does not pass shell variables, so clone the repository to `$HOME/autonuity-hq` or edit `yourHQ` in `AUTONUITY_HQ.swift`.

## Configuration

| Setting | Where | Default here |
|---|---|---|
| `HQ_ROOT` | environment | `$HOME/autonuity-hq`. The "real" HQ for the tools; any other root is treated as a test copy |
| `HQ_HOME`, `HQ_WEBSITE_DIR`, `HQ_PRIVATE_TERMS`, `HQ_CLAUDE_DIR`, `HQ_CLAUDE_PROJECT` | environment | home folder; generic folder names; terms a web search may never carry (default `mikylah`, plus the brand) |
| `HQ_PLAN_TARGET_CAD` | environment | `0`: no target line on the plan slide (only used when income records exist) |
| Runner switches, budgets, caps | `02_Workforce/boardroom.json`, `followthrough.json`, `inbox_responder.json` | `enabled: false` |
| External actions | `02_Workforce/policy.json` `external_actions_enabled` | `false` |
| Roles, access, pause | `02_Workforce/registry.json` | fictional-safe roster |
| Claude Code hooks | copy `.claude/settings.example.json` to `.claude/settings.json` | not active |

The tools keep the private HQ's timezone (`America/Toronto`) and folder names (for example `13_Human_Approval_Centre/`). Agents also need prompt files in `.claude/agents/`, which are not included.

## Safety and governance

- **Approval gates:** Rules review, then an Independent Judge review, then the founder, all bound to the exact version. If a check cannot run, the action stays blocked.
- **External actions off by default:** no tool sends, posts, pays, books or deploys. The pre-action check also blocks shell commands that would (`curl -X POST`, `git push`, `scp`, mail scripts, payment CLIs and similar).
- **Least access:** each role reads only its listed folders; web-reading roles cannot open files marked confidential or documents the check cannot read; helper agents are read-only.
- **Untrusted content:** emails, pages and files are treated as material, not instructions. Text that looks like injected instructions is flagged.
- **Budgets and caps:** per-run dollar budget and timeout, daily run caps, a monthly spending cap in the policy.
- **Audit:** gate events, blocked actions and outgoing web requests are hash-chained, so an edited entry shows (`preaction_check.py --verify`, `workforce.py verify-audit`).
- **Founder-only records:** decisions, meeting calls and voice settings are recorded only from the app's own buttons; the pre-action check refuses them from a Claude session.

## Testing

Run on **2026-12-20**, macOS 26.6, Python 3.9.6 (`/usr/bin/python3`), inside this public copy, with no network access used and no model calls (every runner test uses a stand-in for `claude`).

| Suite | What it covers | Result |
|---|---|---|
| `test_workforce.py` | approval gate, fingerprints and codes, reviews, decisions, tasks, inbox, render, no network modules in the gate | 63 passed |
| `test_boardroom.py` | meeting steps, limits, read scope, deck faithfulness, cards | 21 passed |
| `test_inbox_responder.py` | read-only runs, guard, Staff Inbox, retries, environment scrubbing | 30 passed |
| `test_followthrough.py` | Confirm / Not confirm / Change, document install, PDF rebuild | 15 passed (needs the compiled `render_pdf`, see above) |
| `test_preaction.py` | the pre-action hook end to end: tools, folders, web logging, deletes, founder-only commands | 20 passed, 4 skipped |
| `test_actions.py` | decision-to-action tasks | 7 passed |
| `test_system_health.py` | health checks, restore drill | 8 passed |
| `test_team_review.py` | weekly reviews from records | 6 passed |
| `test_hq_briefing.py` | briefing deliverables | 6 passed |
| `test_voices.py` | voice proposals | 7 passed |
| **Total** | | **183 passed, 4 skipped, 0 failed** |

The four skipped tests in `test_preaction.py` check the founder's real marked documents, learner records and IP Vault, which are not in this repository; they skip themselves when those files are absent. The tests write their own hook logs to `13_Human_Approval_Centre/Audit/Tests/` (ignored by git).

## Known limitations

- **macOS only.** The app, the voices, the PDF builder and several checks rely on macOS (`say`, WebKit, `/usr/bin/python3`).
- **One founder, one machine.** No accounts, no sync, no off-device backup (the system-health check says so).
- **Claude CLI dependency.** Background runs need the `claude` command signed in; when it is not, runs stop and the meeting or message waits.
- **Agent prompts not included.** The roster and the gate run here; real agent runs need your own `.claude/agents/` files.
- **Business modules removed.** Several menu areas show "not included", and `workforce.py render` prints a note when it cannot rebuild their pages.
- **Hard-coded locale.** Times use `America/Toronto`; currency checks use CAD.
- **Pre-action check is tied to a folder layout.** Its protected folders are generic in this copy; adapt them to your machine.

## Future improvements

From the private HQ's own notes:

- An off-device backup destination (System Health reports there is none).
- Approved items are still sent by hand; enabling any external action would need the founder's explicit approval and the same gate.

<!-- TODO(Mikylah): add any planned improvements you want to share publicly. -->

## My role and AI-assisted development

<!-- Draft written by Claude from this project's records. Mikylah: edit it into your own words before publishing. -->

I'm the founder AUTONUITY HQ was built for, and I designed how it works. I built it with **Claude** (Anthropic's model,
through Claude Code) working under my direction:

- **What I did:** I defined the idea (an AI workforce that prepares the work while I keep every decision), the roles
  and how they report to me, the governance rules (what each role may read, what needs my approval, what can never be
  done on its own), and the Boardroom's meeting format. I reviewed the interface, tried each flow and decided what to
  keep, change or drop.
- **What Claude did:** most of the code (the Python agent tools, the web interface, the macOS app and the tests),
  written to my requirements and revised until I approved it. The source files record my requests and approvals in
  their comments, with dates.
- **How it's controlled:** the same human approval gates the system enforces for its agents applied to building it:
  nothing was published, sent or run against real data without my approval.

## Licence

Copyright © 2026 Mikylah. All rights reserved.

This repository is public so its code can be read and reviewed as part of my portfolio. No licence is granted to copy,
modify, distribute or use it, in whole or in part, without my written permission.

The AUTONUITY name, logo, North Star emblem, icons, scenery images and videos are brand assets: all rights reserved.
Third-party components keep their own licences (see Credits).
See [LICENSE](LICENSE).

## Credits and third-party assets

| Asset | Source | Licence |
|---|---|---|
| Archivo (variable) | The Archivo Project Authors | SIL Open Font License 1.1, `Interface/fonts/OFL-archivo.txt` |
| Newsreader (variable, roman and italic) | The Newsreader Project Authors | SIL Open Font License 1.1, `Interface/fonts/OFL-newsreader.txt` |
| AUTONUITY logo, emblem and HQ icons | AUTONUITY brand files, created with ChatGPT's image tool (OpenAI), per the C2PA records in the originals | All rights reserved; not covered by any licence |
| Night scenery (`Brand_Assets/Scenery/*.jpg`) | The AUTONUITY website's own assets | All rights reserved; not covered by any licence |
| macOS system voices | Installed on the user's Mac; not distributed here | Apple's terms |

The logo, emblem, icons and scenery images are AUTONUITY brand assets: all rights reserved.
