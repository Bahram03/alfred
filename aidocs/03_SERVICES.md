# 03 · Services layer

> `core/services/` — stateless pure-Python functions that the CLI orchestrates. No HTTP, no Django request/response, no terminal concerns except in `renderer.py`.

## 1. `scheduler.py` — the gardener

```python
from core.services.scheduler import (
    is_workday,            # date -> bool
    next_workday,          # date -> date
    ensure_occurrences_for_range,   # (start, end) -> list[EventOccurrence] created
    ensure_today_and_tomorrow,      # -> list created
)
```

**Purpose:** materialize concrete `EventOccurrence` + `PrepItem` rows from the recurring templates. Idempotent. Safe to call on every CLI invocation.

**When it runs:**
- Implicitly: every `build_briefing()` call (the first line of `briefing.build_briefing()` is `ensure_today_and_tomorrow()`).
- Explicitly: `khadang ensure` CLI command — useful after editing seeded events to backfill prep items.

**Why it can't be a cron:** khadang has no daemon. The CLI is the only execution context. So instead of a periodic job, the scheduler runs lazily-on-read. The window is "today + tomorrow" only — far-future occurrences aren't materialized to avoid pollution.

**Bug class to watch for:** if you change a `RecurringEvent.start_time` after occurrences for today were already created, the old occurrences keep their old start_time. Either `khadang ensure` won't help (uniqueness on `(recurring, start_at)` prevents recreation) or you'd want to delete-and-regenerate. There's no migration helper for this yet. Add one if it becomes a pain.

## 2. `briefing.py` — composer of the headline output

```python
from core.services.briefing import Briefing, build_briefing
b = build_briefing()      # Briefing dataclass, also has .to_dict()
```

**What's inside a Briefing:**
- `now: datetime` — Tehran-localized current time
- `is_workday: bool`
- `weekday: str`
- `do_now: list[dict]` — items needing action in the next 60 min OR `priority='urgent'/high'` tasks scheduled today OR meetings starting within 60 min
- `at_risk: list[dict]` — overdue blocking prep items + commitments due in next 24h without a working task attached
- `today_schedule: list[dict]` — today's `EventOccurrence` rows + non-urgent today tasks
- `reviews: list[dict]` — pending review requests, sorted by `(-urgency, needed_by, requested_at)`
- `waiting_on: list[dict]` — delegations where `needs_check_in()` is True
- `commitments_open: list[dict]` — all open commitments (renderer trims to "at risk" ones)
- `deep_work_blocks: list[dict]`, `review_windows: list[dict]` — time-block hints
- `goals: list[dict]` — active goals (not shown in compact renderer by default)
- `week_schedule: list[dict]` — one entry per workday of the current Sat–Wed work week (or next week if today is Thu/Fri). Each entry: `date`, `weekday`, `is_today`, `is_past`, `task_count`, `total_minutes`, `is_heavy` (>6h), `is_overload` (>8h), `tasks: list[{id,title,kind,priority,status,estimated_min,milestone_ref,labels}]`. Built by `build_week_schedule(today)` which is also reused by `state.dump_state`.
- `unscheduled_open_tasks: int` — count of open tasks with no `scheduled_for` — the "you still need to plan these" signal.
- `suggestion: str` — one-line headline recommendation

**The ranking heuristic** lives in `_compose_suggestion()`. Order of precedence:
1. Day off → "X — day off."
2. At-risk items exist → "Fix at-risk: {first}"
3. Do-now items exist → "Start: {first}"
4. Urgent/high review exists → "Review {title} ({author})"
5. Otherwise → "Clear runway — pick the next deep-work item."

If you change this, also update the `khadang-brief` skill so it doesn't add redundant suggestions.

**Time block computation** (`_compute_time_blocks`) is opinionated for Bahram:
- 09:00–10:00 = deep work (unless a meeting overlaps)
- 10:15–11:00 = post-daily review window
- 13:30–17:00 = afternoon review block

To change these, edit the constants inside `_compute_time_blocks`. They aren't config because they're Bahram's preference, not a knob.

## 3. `state.py` — full JSON dump for skill consumption

```python
from core.services.state import dump_state
payload = dump_state(days_ahead=7, days_back=7)   # plain dict, JSON-safe
```

**Purpose:** the Claude Code skills (`/khadang-chat`, `/khadang-plan-day`, etc.) need to *see* the world before they can decide anything. `khadang state` (CLI) calls `dump_state()` and prints JSON to stdout.

**Shape:** flat dict with keys `now`, `today`, `people`, `goals`, `projects_open`, `milestones_open`, `labels`, `tasks_open`, `commitments_open`, `delegations_active`, `reviews_pending`, `events_upcoming`, `prep_items_pending`, `notes_recent`, `week_schedule`, `tasks_unscheduled_count`. All datetime values are ISO-format with timezone offset.

**Stability contract:** the skills *depend on this shape*. If you rename a key here, you must also update every `~/.claude/skills/khadang-*/SKILL.md` that references it. Bahram won't notice the breakage until a skill produces wrong CLI calls.

**Don't put computation in `state.py`.** It's a dumb projection of DB → dict. Ranking, filtering, suggestion logic — all live in `briefing.py`.

## 4. `renderer.py` — Rich one-screen briefing

```python
from core.services.renderer import render_briefing
from rich.console import Console
render_briefing(briefing_or_dict, console=Console())
```

**Design rule:** total output must fit in ~25 lines so Bahram never scrolls. This is non-negotiable. If you add a section, either truncate aggressively, or hide it behind a `--verbose` flag.

**Truncation:**
- `_trunc(text, width=60)` for titles
- `_MAX_LIST = 5` items per section, then `+N more`
- `_t(iso)` formats datetimes as `HH:MM` if today, `Day HH:MM` otherwise

**Section ordering** (top-down, most-important first):
1. Header (1 line — date, workday, counts summary)
2. Suggestion (1 line — italic)
3. ⚡ NOW
4. ⏰ AT RISK
5. 📅 TODAY
6. 👀 REVIEWS
7. 📨 WAITING ON
8. 🤝 COMMITMENTS (only risky ones — due ≤72h)
9. 🧱 Time blocks line

Empty sections are silently skipped. North Star / Goals are *not* shown by default in the compact renderer — they were noise. To re-surface, add a `--full` flag and gate the goals block on it.

**Don't introduce a paginator.** The whole point is no scrolling. If the data exceeds what fits, that's a signal to truncate harder, not to paginate.

## 5. `core/integrations/` — external systems (gracefully optional)

Each integration module follows the same shape:

- Lives in `core/integrations/<system>.py`.
- Raises `IntegrationNotConfigured` (from `core/integrations/__init__.py`) with a `setup_hint` when credentials are missing.
- Stores secrets / tokens under `~/.config/khadang/` (override via `KHADANG_CONFIG_DIR` env).
- Exposes pure functions; **does not call into services or models**. The CLI is the only consumer.

### `google_drive.py`

OAuth user-flow against the Sheets / Drive / Docs APIs. Bahram runs `khadang gdrive-auth` once; token persists.

Exposed: `authenticate_interactive()`, `read_sheet(spreadsheet_id, range_)`, `append_to_sheet(spreadsheet_id, range_, rows)`, `find_docs(query, limit)`, `read_doc_text(doc_id)`, `append_daily_report_row(...)`.

The daily-report-sheet config lives at `~/.config/khadang/google_daily_report.json` and Bahram supplies it once: `{"spreadsheet_id": "...", "tab": "...", "columns": [...]}`.

### `outlook.py`

Microsoft Graph API via MSAL (device-code flow — no redirect URI server needed). Bahram registers a public-client app on Entra (or asks Tabdeal IT to whitelist one), saves `client_id` + `tenant_id` to `~/.config/khadang/ms365_oauth.json`, runs `khadang ms365-auth` once.

Exposed: `authenticate_device_code()`, `list_inbox(top, since_iso, from_address)`, `list_unread(top)`, `create_draft(to, subject, body_text, cc)`, `list_calendar_events(start_iso, end_iso, top)`, `whoami()`.

**Why device code, not auth-code-flow:** the CLI has no web server. Device code prints a code, Bahram opens microsoft.com/devicelogin in any browser, pastes the code, signs in. Token persists in MSAL cache.

### Failure model

Both integrations should fail loudly with `IntegrationNotConfigured` if creds are missing. The CLI's `_handle_integration_error` helper catches it and prints the setup hint then exits 1 — no stack traces, no cryptic OAuth errors.

If you add a new integration, follow the same pattern. Resist putting fallback "mock mode" or in-memory stubs.

## Adding a new service

If you find yourself wanting to add a fifth file under `core/services/`, ask: is this **stateless computation over the model**, or is it **I/O to an external system** (GitLab, MS365, Google Drive)?

- Stateless compute → fine to add. Same pattern: pure function or dataclass-returning function, no Django shells, no terminal output.
- I/O to external system → put it in a new module *outside* `services/`, e.g. `core/integrations/gitlab.py`. Services should not call out to the network. Integrations should not contain business logic — they should normalize external data into our domain (returning Python dicts or model instances) and let services consume them.

## Performance posture

This is a single-user local app. Queries can be lazy and unindexed; result sets are small (tens to low-hundreds of rows). Don't pre-optimize. Add `select_related`/`prefetch_related` only where you've already seen N+1 in a real run.

The one index that matters: `EventOccurrence.start_at` (already declared in `Meta.indexes`). Range queries over `start_at` are the hot path.
