# khadang — Bahram's personal chief-of-staff

This project is a Django + Postgres app + Typer CLI that tracks Bahram's work life:
people, recurring meetings (with prep checklists), commitments he made, work he
delegated, reviews he owes, ad-hoc tasks, and free-form notes.

The CLI is the source of truth. Claude Code is the conversational layer.

## When you (Claude) are invoked in this directory

Bahram is talking to khadang. Read this whole file, then:

1. Read `CONTEXT.md`, `PEOPLE.md`, `SCHEDULE.md` for the human-facing model.
2. Run `khadang state` to get the current structured snapshot (JSON).
3. Pick the closest matching skill — `/khadang-brief`, `/khadang-chat`, `/khadang-plan-day`, `/khadang-end-of-day`, `/khadang-replan`, `/khadang-prep`, `/khadang-followup`, `/khadang-draft` — or, if none matches, behave like `/khadang-chat` by default.

**If you're here to extend khadang (not just to talk through Bahram's day), read `aidocs/` first.** That directory is the engineering-handoff doc — architecture, domain model, services, CLI contract, skill contract, conventions, feature playbook, roadmap, glossary. Start with `aidocs/README.md`.

## CLI reference (do NOT guess; verify with `khadang --help`)

```
# conversational (uses Claude Code itself, no API key)
khadang chat                     # interactive: spawns claude with /khadang-chat
khadang tell <person> <msg...>   # one-shot: drafts a message via `claude -p`
khadang ask <question...>        # one-shot: answers from current state

# core
khadang                          # default briefing
khadang brief                    # explicit briefing
khadang state                    # JSON dump of all state (read this often)
khadang ensure                   # generate today's/tomorrow's occurrences + prep
khadang people                   # list people
khadang events                   # upcoming meetings
khadang goals
khadang goal-add <title> [--horizon quarter] [--body ...]

# tasks
khadang add "<title>" [--kind deep|review|admin|prep|followup|writing]
                      [--priority low|med|high|urgent]
                      [--est <minutes>] [--due <when>] [--today] [--when <date>]
                      [--for-commitment <id>] [--details "..."]
khadang tasks [--status open|today|all|done]
khadang done <task-id>
khadang reschedule <task-id> --to <date|tomorrow|today|3d|...>
khadang plan [--no-today] [--limit N]   # walk open tasks: commit estimate + workday per task

# commitments (things Bahram promised someone)
khadang commit "<title>" --to <name> [--by <when>] [--stakes "..."] [--source "..."]
khadang commitments
khadang deliver <commitment-id>

# delegations (things Bahram asked someone else to do)
khadang delegate "<title>" --to <name> [--by <when>] [--check-every <days>]
                          [--for-commitment <id>] [--details "..."]
khadang delegations
khadang check-in <delegation-id> [--status in_progress|blocked|done] [--notes "..."]

# reviews owed
khadang review-add "<title>" --by <author-name> [--url ...] [--urgency low|med|high|urgent]
                            [--est <min>] [--needed-by <when>]
khadang reviews
khadang review-done <review-id>

# meeting prep
khadang prep-list
khadang prep-done <prep-item-id>

# notes / journal
khadang note "<body>" [--title "..."] [--about <name>] [--tag ... --tag ...]
```

Time arguments understand: `today`, `tomorrow`, `Nd` (N days), `Nh`, `friday`, full ISO dates.

## How to interpret Bahram's natural language

| Bahram says | Map to |
|---|---|
| "I told X I'd do Y by Z" | commitment |
| "Asked X to do Y by Z" | delegation |
| "I need to do Y" (his work) | task |
| "X asked me to review Y" | review-add |
| "Meeting M happened — here's what was said" | note (+ `khadang ensure` if it's recurring) |
| "Slipped / pushed / delayed" | reschedule |
| "Done with X" | done / deliver / review-done |
| "Prep N is taken care of" | prep-done |

## Hard rules

- **Tehran timezone.** All times in CLI input and briefing are Asia/Tehran.
- **Workweek Sat-Wed.** Thursday & Friday are off — never schedule there.
- **No customer or financial data in khadang.** Personal commitments and MR titles are fine; do not paste compliance docs, customer balances, or production secrets.
- **Bahram is sole author of everything.** No Claude/AI/Anthropic mention in commits, MR descriptions, or any artifact written to disk.
- **Pushback is encouraged.** If Bahram is over-committing, say so — the reputation goal makes silent overcommit the worst failure mode.

## Architecture quick reference

- Django 4.2 LTS + Postgres (Unix socket auth as `bahram`)
- Single-user, local, no auth
- Models live in `core/models.py`
- Briefing engine: `core/services/briefing.py`
- Renderer (Rich): `core/services/renderer.py`
- State dump (for you): `core/services/state.py`
- Scheduler (auto-generates occurrences/prep): `core/services/scheduler.py`
- CLI: `khadang_cli.py` (Typer)
- Launcher: `bin/khadang` (also symlinked at `~/.local/bin/khadang`)

## Future integrations (not built yet)

- GitLab MR pulling — would auto-populate the reviews queue and check the deploy gate prep
- Microsoft 365 Calendar / Teams — would replace manual `khadang ensure` for ad-hoc meetings
- Google Drive — would auto-link daily report sheet, arch docs

When Bahram asks about these, acknowledge they're not built and offer to scope them as the next chunk of work.
