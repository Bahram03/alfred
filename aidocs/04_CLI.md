# 04 · CLI reference

> Source: `khadang_cli.py`. Built with Typer. Launcher: `bin/khadang` (and `~/.local/bin/khadang` symlink).

The CLI is the contract. The Claude Code skills depend on these argument names and outputs being stable. **If you rename a flag, also grep `~/.claude/skills/khadang-*` for usage.**

## Commands by intent

### Briefing & introspection

```
khadang                           # default = brief
khadang brief                     # explicit
khadang state [--out -|<path>]    # JSON dump of full state, defaults to stdout
khadang ensure                    # materialize today/tomorrow occurrences + prep items
khadang people                    # list active people
khadang events                    # next 30 upcoming event occurrences
khadang goals                     # active goals
```

### Adding/closing work

```
khadang add "<title>"
  --kind deep|review|admin|prep|followup|writing   (default: deep)
  --priority low|med|high|urgent                   (default: med)
  --est <minutes>                                  (default: 30)
  --due <when>
  --today                                          shortcut for --when today + status=today
  --when <date>
  --for-commitment <commitment-id>
  --details "<text>"

khadang done <task-id>                             # mark task done
khadang tasks [--status open|today|all|done]
khadang reschedule <task-id> --to <when>
```

### Commitments (things you promised)

```
khadang commit "<title>" --to <name>
  [--by <when>] [--stakes "<text>"] [--source "<text>"] [--details "<text>"]

khadang commitments                                # list open
khadang deliver <commitment-id>                    # mark delivered
```

### Delegations (work you assigned)

```
khadang delegate "<title>" --to <name>
  [--by <when>] [--check-every <days>]
  [--for-commitment <commitment-id>] [--details "<text>"]

khadang delegations
khadang check-in <delegation-id>
  [--status in_progress|blocked|done] [--notes "<text>"]
```

### Reviews you owe

```
khadang review-add "<title>" --by <author-name>
  [--url <url>] [--urgency low|med|high|urgent]
  [--est <minutes>] [--needed-by <when>]

khadang reviews
khadang review-done <review-id>
```

### Meeting prep

```
khadang prep-list                                  # all pending prep items
khadang prep-done <prep-item-id>
```

### Notes / journal

```
khadang note "<body>"
  [--title "<text>"] [--about <name>] [--tag <t> --tag <t> ...]
```

### Goals

```
khadang goal-add "<title>"
  [--horizon week|month|quarter|half|year|reputation] [--body "<text>"]
```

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

Parsed via `_parse_when()` / `_parse_date()` in `khadang_cli.py`. If you add a new date keyword, put it there.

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

Typer returns 0 on success, 2 on Typer-validation error, non-zero on Python exception. Currently no custom exit codes — Bahram doesn't pipe khadang into shell logic. If you add `khadang assert-clean` for a CI-like check, use exit codes deliberately (0=clean, 1=at-risk, 2=do-now items).

## Adding a new CLI command

1. Open `khadang_cli.py`.
2. Add a `@app.command()` function. Use `typer.Argument(...)` for positional, `typer.Option(...)` for flags. Type-hint everything.
3. If the command needs to find a `Person`, call the local `_find_person(query)` helper.
4. If the command takes a date/datetime, use `_parse_when(value)` / `_parse_date(value)`.
5. Echo result with `console.print(...)` using Rich markup. Keep it single-line.
6. **Update aidocs/04_CLI.md** (this file) and `CLAUDE.md` (top-level) so the skill layer learns about the new command.

Don't import Django models at the top of a service-only function — let the CLI module do that. Services should not import Typer.
