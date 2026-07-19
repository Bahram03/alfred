# alfred

Bahram's personal chief-of-staff. Lives in a terminal. Django + Postgres backend, Typer CLI front, Claude Code as the conversational brain.

## Quick start

```bash
# briefing
alfred

# add a task for today
alfred add "refactor wallet transfer queue" --kind deep --priority high --est 90 --today

# record a commitment to someone
alfred commit "Aptos arch doc" --to Amirreza --by saturday --stakes "CTO review"

# delegate work
alfred delegate "implement Aptos retry logic" --to Amin --by 2d --check-every 1

# add a review you owe
alfred review-add "MR #1247" --by Amin --urgency high --needed-by tomorrow --url ...

# free-form note
alfred note "Hassan agreed to spin up new full node Thu" --about Hassan --tag infra

# end of day check-in on a delegation
alfred check-in 1 --status in_progress --notes "70% done, will finish tomorrow"

# JSON state dump (Claude Code reads this)
alfred state
```

Full CLI reference: `alfred --help`, or read `CLAUDE.md`.

## Talking to alfred (via Claude Code)

From `~/work/alfred`, open Claude Code. Then invoke any skill:

- `/alfred-brief` — show the briefing.
- `/alfred-chat` — free-form conversation. Tell it what's happening; it updates the DB.
- `/alfred-plan-day` — turn today's backlog + obligations into a time-blocked schedule.
- `/alfred-end-of-day` — capture what happened, prep tomorrow.
- `/alfred-replan` — re-derive the plan when something slipped.
- `/alfred-prep <meeting>` — get ready for a specific meeting.
- `/alfred-followup` — clear delegation check-ins, draft nudges.
- `/alfred-draft <person>` — draft a message in Bahram's voice.

Skills auto-load CLAUDE.md, CONTEXT.md, PEOPLE.md, SCHEDULE.md as context.

## Layout

```
alfred/
├── CLAUDE.md            # contract for Claude Code sessions in this dir
├── CONTEXT.md           # who Bahram is, what he optimizes for
├── PEOPLE.md            # working circle
├── SCHEDULE.md          # weekly rhythm, prep rules
├── alfred_cli.py       # Typer entry point
├── alfred_project/     # Django settings, urls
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
├── bin/alfred          # launcher (also symlinked at ~/.local/bin/alfred)
├── data/                # prep artifacts, exports
└── .venv/
```

## Database

Postgres. Default: local Unix socket as user `bahram`, database `alfred`. Override via env:

```
ALFRED_DB_NAME=alfred
ALFRED_DB_USER=bahram
ALFRED_DB_PASSWORD=
ALFRED_DB_HOST=
ALFRED_DB_PORT=5432
```

## Admin UI

```bash
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
# http://localhost:8000/admin/
```

For bulk edits, the Django admin is the path of least resistance.

## Engineering handoff

If you're extending alfred (new features, refactors, integrations), read `aidocs/` start to finish — it's the project's onboarding doc. `aidocs/08_ROADMAP.md` lists what's not built yet, ranked by leverage.
