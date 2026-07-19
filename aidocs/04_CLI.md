# 04 · CLI reference

> Source: `alfred_cli.py`. Built with Typer. Launcher: `bin/alfred` (and `~/.local/bin/alfred` symlink).

The CLI is the contract. The Claude Code skills depend on these argument names and outputs being stable. **If you rename a flag, also grep `~/.claude/skills/alfred-*` for usage.**

## Commands by intent

### Conversational (uses Claude Code, no API key)

```
alfred                            # default briefing
alfred chat                       # spawn interactive Claude Code with /alfred-chat
alfred tell <person> <message...> # draft a message via headless Claude Code
                                   #   --via email|teams|telegram|paste|auto
                                   #   --save-note/--no-note (default save)
                                   #   --save-draft  (Outlook draft, needs ms365)
alfred ask <question...>          # answer a question from your current state
```

`tell` and `ask` shell out to `claude -p "<prompt>"` (Claude Code's headless mode), using Bahram's existing Claude Code subscription via the OAuth token in his keychain. No `ANTHROPIC_API_KEY` is needed. Round-trip is ~10–30s.

The prompt includes:
- The user's intent verbatim
- A compact snapshot from `alfred state` (capped at 12KB)
- Voice/style rules from `CONTEXT.md`
- For `tell`: target person, role, channel auto-detected from `Person.channel`

Drafts from `tell` are auto-saved as `Note` rows with tags `[draft, tell, <channel>]` so they can be recovered later via `alfred notes --tag draft`.

Set `ALFRED_CLAUDE_CMD` env var if the Claude Code binary isn't on PATH as `claude`.

### Briefing & introspection

```
alfred                           # default = brief
alfred brief                     # explicit
alfred state [--out -|<path>]    # JSON dump of full state, defaults to stdout
alfred ensure                    # materialize today/tomorrow occurrences + prep items
alfred people                    # list active people
alfred events                    # next 30 upcoming event occurrences
alfred goals                     # active goals
```

### Adding/closing work

```
alfred add "<title>"
  --kind deep|review|admin|prep|followup|writing   (default: deep)
  --priority low|med|high|urgent                   (default: med)
  --est <minutes>                                  (default: 30)
  --due <when>
  --today                                          shortcut for --when today + status=today
  --when <date>
  --for-commitment <commitment-id>
  --details "<text>"

alfred done <task-id>                             # mark task done
alfred tasks [--status open|today|all|done]
alfred reschedule <task-id> --to <when>

alfred plan                                       # interactive week-planner
  [--no-today]                                     # skip tasks already on today
  [--limit N]                                      # only walk first N tasks
```

`plan` walks every open task in priority order. For each task it shows the
current estimate, scheduled day, and details, then asks two questions:

1. **estimate (min)** — `<Enter>` keeps current; a positive integer overwrites.
2. **when** — `<Enter>`/`skip` keeps; `today` / `tomorrow` / `sat|sun|mon|tue|wed`
   schedules on the next occurrence of that workday; `backlog` clears the
   schedule; `drop` sets status to `abandoned`; `q` quits early.

A running per-day total is shown after each schedule change. Going above 6h
flags `(heavy)`; above 8h flags `(overload)` and prints a hard warning urging
Bahram to push something out before continuing. A weekly summary (Sat–Wed
totals + unscheduled count) prints at the end.

### Commitments (things you promised)

```
alfred commit "<title>" --to <name>
  [--by <when>] [--stakes "<text>"] [--source "<text>"] [--details "<text>"]

alfred commitments                                # list open
alfred deliver <commitment-id>                    # mark delivered
```

### Delegations (work you assigned)

```
alfred delegate "<title>" --to <name>
  [--by <when>] [--check-every <days>]
  [--for-commitment <commitment-id>] [--details "<text>"]

alfred delegations
alfred check-in <delegation-id>
  [--status in_progress|blocked|done] [--notes "<text>"]
```

### Reviews you owe

```
alfred review-add "<title>" --by <author-name>
  [--url <url>] [--urgency low|med|high|urgent]
  [--est <minutes>] [--needed-by <when>]

alfred reviews
alfred review-done <review-id>
```

### Meeting prep

```
alfred prep-list                                  # all pending prep items
alfred prep-done <prep-item-id>
```

### Notes / journal

```
alfred note "<body>"
  [--title "<text>"] [--about <name>] [--tag <t> --tag <t> ...]
```

### Goals

```
alfred goal-add "<title>"
  [--horizon week|month|quarter|half|year|reputation] [--body "<text>"]
alfred goal-edit <goal-id> [--title ...] [--body ...] [--horizon ...] [--archive]
```

### Projects (Tabdeal-style E2E ownership)

```
alfred project-add "<name>" --code <slug> --lead <person>
  [--owner <person>] [--target <date>] [--started <date>] [--desc "<text>"]

alfred projects [--status open|active|all|done]
alfred project-edit <code> [--name ...] [--code ...] [--lead ...] [--owner ...]
                             [--status ...] [--target ...] [--desc ...]
alfred project-done <code>
```

### Milestones

```
alfred milestone-add <project-code> "<name>" [--target <date>] [--seq <n>] [--desc "<text>"]
alfred milestones [--project <code>] [--open|--all]
alfred milestone-edit <ref> [--name ...] [--target ...] [--status ...]
                              [--seq <n>] [--desc ...]
alfred milestone-done <ref>
```

`<ref>` is either the numeric milestone id, or the shorthand `<project-code>/<sequence>` (e.g. `aptos/2`).

### Labels

```
alfred label-add <name> [--desc "<text>"] [--color cyan|red|yellow|...]
alfred labels
```

Default labels seeded: `force`, `klo`, `learning`, `biz`, `infra`, `review`.

### Editing existing entities (chat coverage)

```
alfred task-edit <task-id>
  [--title ...] [--kind ...] [--priority ...] [--est <min>] [--status ...]
  [--when <date>] [--due <when>] [--milestone <ref>] [--details ...]
  [--add-label <name>] [--remove-label <name>]

alfred commitment-edit <commitment-id>
  [--title ...] [--by <when>] [--stakes ...] [--source ...]
  [--milestone <ref>] [--details ...]
alfred commitment-renegotiate <id> --new-by <date> [--notes "<text>"]   # visibly slip
alfred commitment-drop <id> [--notes "..."]

alfred delegation-edit <id>
  [--title ...] [--by <when>] [--check-every <days>] [--milestone <ref>] [--details ...]
alfred delegation-drop <id> [--notes "..."]

alfred review-edit <id>
  [--title ...] [--url ...] [--urgency ...] [--est <min>] [--needed-by <when>] [--status ...]
alfred review-decline <id> [--notes "..."]

alfred note-edit <id> [--title ...] [--body ...] [--add-tag <t>] [--remove-tag <t>]
alfred note-delete <id>
alfred notes [--about <name>] [--tag <t>] [--limit <n>]

alfred person-add <name> [--role ...] [--squad ...] [--channel ...] [--notes ...]
alfred person-edit <name-or-id> [--name ...] [--role ...] [--squad ...]
                                  [--channel ...] [--notes ...] [--inactive]
```

### Ad-hoc events / recurring events / prep rules

```
alfred occurrence-add "<title>" --at <when> [--duration <min>] [--attendee <name>] [--notes ...]
alfred event-add "<name>" --weekdays sat,sun,mon --at HH:MM [--duration <min>] [--importance 1-5] [--desc ...]
alfred event-edit <id> [--name ...] [--weekdays ...] [--at HH:MM] [--duration ...] [--importance ...] [--inactive]
alfred prep-rule-add <event-id-or-name> "<title>" --before <minutes> [--blocking|--non-blocking] [--desc ...]
```

### Google Drive integration

```
alfred gdrive-auth                                         # one-time OAuth consent
alfred gdrive-find "<query>" [--limit <n>]                 # search by filename
alfred gdrive-doc <document-id>                            # print plain text
alfred report-yesterday [--blockers "x,y"] [--mrs "url1,url2"] [--today-plan "..."]
```

Setup: `~/.config/alfred/google_oauth_client.json` (downloaded from Google Cloud Console) and `~/.config/alfred/google_daily_report.json` (sheet id + tab name).

### Microsoft 365 (Outlook + Calendar) integration

```
alfred ms365-auth                                          # device-code flow
alfred inbox [--top <n>] [--unread] [--from <email>]
alfred draft-email "<to,addresses>" --subject "..." --body "..." [--cc "..."]
alfred calendar-sync [--days <n>]                          # upsert events as EventOccurrence
```

Setup: `~/.config/alfred/ms365_oauth.json` with `client_id` and `tenant_id` from an Entra app registration.

## Time arguments

`--by`, `--due`, `--when`, `--needed-by`, `--to` (in reschedule) all accept:

| Input | Means |
|---|---|
| `today` | Today 18:00 local |
| `tomorrow` | Tomorrow 18:00 local |
| `eod`, `end of day` | Today 18:00 local |
| `3d`, `14d` | Now + N days |
| `2h`, `6h` | Now + N hours |
| `friday`, `saturday`, `monday`, ... | Next occurrence of that weekday |
| `2026-06-15`, `2026-06-15 14:30` | Explicit |
| Anything else | Falls through to `dateutil.parser.parse()` |

Parsed via `_parse_when()` / `_parse_date()` in `alfred_cli.py`. If you add a new date keyword, put it there.

## Person matching

`--to <name>`, `--by <name>`, `--about <name>` use case-insensitive `icontains`. With the 5 seeded people, first-name only is unambiguous.

| Argument | Matches |
|---|---|
| `--to Amin` | Amin Najjari |
| `--to amir` | Amirreza Fathi |
| `--to mohsen` | Mohsen Rahnemaei |
| `--to hassan` | Hassan Farahani |
| `--to bahram` | Bahram (self) |

Ambiguous match → CLI raises `Typer.BadParameter`. No fuzzy fallback; be explicit.

## Output conventions

- **Single-line write confirmations**: `[green]task #12 added:[/green] <title>`
- **Tables** via Rich for `tasks`, `reviews`, `delegations`, `commitments`, `people`, `events`. Headers in bold.
- **The briefing** uses the compact renderer (see `03_SERVICES.md` § renderer).

## Exit codes

Typer returns 0 on success, 2 on Typer-validation error, non-zero on Python exception. Currently no custom exit codes — Bahram doesn't pipe alfred into shell logic. If you add `alfred assert-clean` for a CI-like check, use exit codes deliberately (0=clean, 1=at-risk, 2=do-now items).

## Adding a new CLI command

1. Open `alfred_cli.py`.
2. Add a `@app.command()` function. Use `typer.Argument(...)` for positional, `typer.Option(...)` for flags. Type-hint everything.
3. If the command needs to find a `Person`, call the local `_find_person(query)` helper.
4. If the command takes a date/datetime, use `_parse_when(value)` / `_parse_date(value)`.
5. Echo result with `console.print(...)` using Rich markup. Keep it single-line.
6. **Update aidocs/04_CLI.md** (this file) and `CLAUDE.md` (top-level) so the skill layer learns about the new command.

Don't import Django models at the top of a service-only function — let the CLI module do that. Services should not import Typer.
