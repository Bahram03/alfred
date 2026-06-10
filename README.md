# khadang

Bahram's personal chief-of-staff. Lives in a terminal. Django + Postgres backend, Typer CLI front, Claude Code as the conversational brain.

## Quick start

```bash
# briefing
khadang

# add a task for today
khadang add "refactor wallet transfer queue" --kind deep --priority high --est 90 --today

# record a commitment to someone
khadang commit "Aptos arch doc" --to Amirreza --by saturday --stakes "CTO review"

# delegate work
khadang delegate "implement Aptos retry logic" --to Amin --by 2d --check-every 1

# add a review you owe
khadang review-add "MR #1247" --by Amin --urgency high --needed-by tomorrow --url ...

# free-form note
khadang note "Hassan agreed to spin up new full node Thu" --about Hassan --tag infra

# end of day check-in on a delegation
khadang check-in 1 --status in_progress --notes "70% done, will finish tomorrow"

# JSON state dump (Claude Code reads this)
khadang state
```

Full CLI reference: `khadang --help`, or read `CLAUDE.md`.

## Talking to khadang (via Claude Code)

From `~/work/khadang`, open Claude Code. Then invoke any skill:

- `/khadang-brief` — show the briefing.
- `/khadang-chat` — free-form conversation. Tell it what's happening; it updates the DB.
- `/khadang-plan-day` — turn today's backlog + obligations into a time-blocked schedule.
- `/khadang-end-of-day` — capture what happened, prep tomorrow.
- `/khadang-replan` — re-derive the plan when something slipped.
- `/khadang-prep <meeting>` — get ready for a specific meeting.
- `/khadang-followup` — clear delegation check-ins, draft nudges.
- `/khadang-draft <person>` — draft a message in Bahram's voice.

Skills auto-load CLAUDE.md, CONTEXT.md, PEOPLE.md, SCHEDULE.md as context.

## Layout

```
khadang/
├── CLAUDE.md            # contract for Claude Code sessions in this dir
├── CONTEXT.md           # who Bahram is, what he optimizes for
├── PEOPLE.md            # working circle
├── SCHEDULE.md          # weekly rhythm, prep rules
├── khadang_cli.py       # Typer entry point
├── khadang_project/     # Django settings, urls
├── core/
│   ├── models.py        # Person, Goal, RecurringEvent, PrepRule, EventOccurrence,
│   │                    # PrepItem, Commitment, Delegation, ReviewRequest, Task, Note
│   ├── admin.py
│   ├── services/
│   │   ├── briefing.py  # builds the structured "what matters now"
│   │   ├── renderer.py  # Rich terminal rendering
│   │   ├── scheduler.py # auto-generates EventOccurrences + PrepItems
│   │   └── state.py     # JSON dump for Claude Code consumption
│   └── management/commands/seed.py
├── bin/khadang          # launcher (also symlinked at ~/.local/bin/khadang)
├── data/                # prep artifacts, exports
└── .venv/
```

## Database

Postgres. Default: local Unix socket as user `bahram`, database `khadang`. Override via env:

```
KHADANG_DB_NAME=khadang
KHADANG_DB_USER=bahram
KHADANG_DB_PASSWORD=
KHADANG_DB_HOST=
KHADANG_DB_PORT=5432
```

## Admin UI

```bash
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
# http://localhost:8000/admin/
```

For bulk edits, the Django admin is the path of least resistance.

## Roadmap (not yet built)

1. **GitLab integration** — pull MRs Bahram owns + MRs assigned to him for review, auto-populate the review queue, check deploy-gate prep automatically.
2. **Microsoft 365 calendar** — replace manual occurrence creation for ad-hoc meetings.
3. **Google Drive** — link daily report sheet, find arch docs by name, append to retro.
4. **APScheduler nags** — proactive desktop/Teams notifications when prep items go red.
5. **`khadang chat` as a built-in CLI command** that shells out to Claude Code with the right skill loaded.
