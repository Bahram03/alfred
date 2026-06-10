# 01 · Architecture

## Stack

| Layer | Tech | Why this choice |
|---|---|---|
| DB | **PostgreSQL 13** | Already running locally; JSONField support; future analytics. SQLite was rejected by Bahram. |
| ORM/framework | **Django 4.2 LTS** | Bahram's daily driver. Pinned to 4.2 because Postgres 13 < 14 required by Django 5. |
| DB driver | **psycopg[binary] >= 3.1** | Modern psycopg. Binary build avoids local libpq build issues. |
| CLI framework | **Typer >= 0.12** | Type-hint-driven CLI; Bahram knows Click semantics; nice `--help`. |
| Terminal rendering | **Rich >= 13** | Tables, colors, panels — fits the one-screen briefing design. |
| Date parsing | **python-dateutil** | Permissive natural-date parsing (`tomorrow`, `friday`, `2026-06-15`). |
| HTTP (future) | **requests** | For GitLab integration. Not used yet. |
| AI brain | **Claude Code** (no API, no key) | Bahram has Claude Code via Tabdeal team subscription. |

## Filesystem layout

```
~/work/khadang/
├── manage.py                # Django entrypoint
├── khadang_cli.py           # Typer CLI app (the binary's body)
├── bin/khadang              # bash launcher; execs the venv python on khadang_cli.py
├── requirements.txt
├── .gitignore
│
├── khadang_project/         # Django project (settings, urls, wsgi)
│   ├── settings.py          # Postgres via Unix socket, timezone Asia/Tehran,
│   │                        # KHADANG_WORK_WEEK = [5,6,0,1,2] (Sat..Wed)
│   ├── urls.py              # Django admin only
│   ├── wsgi.py
│   └── asgi.py
│
├── core/                    # The one and only Django app
│   ├── models.py            # ← all domain logic lives here (see 02_DOMAIN_MODEL.md)
│   ├── admin.py             # Django admin registrations
│   ├── apps.py
│   ├── migrations/
│   │   └── 0001_initial.py
│   ├── management/
│   │   └── commands/
│   │       └── seed.py      # `python manage.py seed` → idempotent seed
│   └── services/            # Stateless service functions called by the CLI
│       ├── scheduler.py     # ensure_occurrences_for_range, ensure_today_and_tomorrow
│       ├── briefing.py      # build_briefing() -> Briefing
│       ├── state.py         # dump_state() -> dict (JSON-safe)
│       └── renderer.py      # render_briefing(briefing) -> stdout (Rich)
│
├── data/                    # Runtime artifacts (.gitignored except .gitkeep)
│   └── prep/                # Per-meeting prep docs drafted by /khadang-prep
│
├── CLAUDE.md                # Contract for Claude Code sessions in this dir
├── CONTEXT.md               # Who Bahram is, reputation goal
├── PEOPLE.md                # Working circle reference
├── SCHEDULE.md              # Weekly rhythm + currently encoded prep rules
├── README.md                # Human-facing readme
└── aidocs/                  # ← you are here
```

## Database connection

Local PostgreSQL on a Unix socket. The Django connection is:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'khadang',
        'USER': 'bahram',
        'PASSWORD': '',
        'HOST': '',          # empty = Unix socket → 'trust' auth on localhost
        'PORT': '5432',
    }
}
```

Each setting is overridable via `KHADANG_DB_*` env var if the machine ever needs TCP/password auth.

**Why socket-not-TCP:** local Postgres on Ubuntu is configured for `trust` auth on the socket and `password` on TCP. Socket works without secrets. If you ever move to TCP, set `KHADANG_DB_HOST=127.0.0.1` and put the password in `~/.pgpass`.

## Single-user, no-auth assumption

khadang has **no authentication layer**, **no users table for app users** (Django's `auth_user` table exists only because of `INSTALLED_APPS` defaults — the Django admin uses it). The `Person` table holds Bahram's colleagues; Bahram himself is the `Person(is_self=True)` row.

Why: zero ops, zero friction. If khadang ever becomes multi-user, this is the moment of biggest refactor — every query implicitly assumes "Bahram." Don't try to make it multi-tenant; fork instead.

## Why three layers (services / CLI / skills) instead of one fat CLI

Because each layer has a different consumer.

| Layer | Consumer | Reason it exists |
|---|---|---|
| **Services** | CLI + tests + admin | Pure Python functions, easy to test, no terminal coupling. |
| **CLI (Typer)** | Bahram's hands + Claude Code skills | Stable contract. Skills depend on `khadang state` JSON shape and on argument names like `--by`, `--est`. |
| **Skills** | Claude Code | Natural-language → CLI translation, plus message drafting and tone matching. |

Concretely: if a skill bypassed the CLI and wrote directly to the ORM, then Bahram running `khadang add ...` and a skill running `Task.objects.create(...)` could enter slightly different states (e.g., the CLI normalizes dates, the ORM doesn't). One write path = one source of behavior.

## Migrations

```bash
.venv/bin/python manage.py makemigrations core
.venv/bin/python manage.py migrate
```

**Migration style:**
- Forward-only. Never write a manual `RunPython.reverse_code` for production data shaping.
- Default values for new non-null columns must be supplied via `default=` in the field — Django auto-generates the data migration.
- For renames, *do* rename explicitly via Django's prompt rather than letting it think a column was dropped+added.

## How a clean install happens

```bash
git clone <repo> ~/work/khadang
cd ~/work/khadang
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
createdb -U bahram khadang
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed
ln -s ~/work/khadang/bin/khadang ~/.local/bin/khadang
khadang
```

That's the entire installation. If it gets more complex than this, push back — khadang's value is being friction-free.
