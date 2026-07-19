# Alfred

Alfred is Bahram's terminal-native strategist, daily planner, accountability loop, and bridge to a Karpathy-style second brain. Django and Postgres hold operational truth. Claude Code, Codex, or OpenCode provide the conversational reasoning layer. Durable knowledge lives in `~/second-brain`.

## Core Loop

1. Capture goals, projects, milestones, and executable tasks.
2. Run `alfred plan-day`; Alfred scores work and persists a realistic Tehran-time schedule.
3. Run `alfred` or start an agent chat. Overdue plan blocks require an honest update before more work can be accepted.
4. Report `done`, `working`, `blocked`, or `slipped`. Replan when reality changes.
5. Capture durable decisions and lessons into the second brain; compile raw sources into the wiki.

## Quick Start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed

./bin/alfred goal-add "Ship wallet reliability" --horizon quarter --weight 5
./bin/alfred project-add "Wallet reliability" --code wallet --goal 2 --target 2026-08-15
./bin/alfred milestone-add wallet "Retry design approved" --target tomorrow
./bin/alfred add "Write retry design" --priority high --impact high --est 90 --milestone wallet/1 --due tomorrow
./bin/alfred plan-day --capacity 300
./bin/alfred
```

The launcher discovers the repository from its own location. Override Python with `ALFRED_PYTHON` or the repository with `ALFRED_HOME` only when needed.

## Accountability

Every plan item has an end-time check-in. When one is overdue:

```bash
./bin/alfred check-ins
./bin/alfred update 12 --status done
./bin/alfred update 13 --status working --note "Need another 30 minutes"
./bin/alfred update 14 --status blocked --note "Waiting on infra access"
./bin/alfred update 15 --status slipped --to saturday --note "Incident consumed the block"
./bin/alfred plan-day
```

`AGENTS.md` requires every supported conversational agent to resolve overdue check-ins before accepting new work or creating a new plan.

## Agents

```bash
./bin/alfred chat --agent claude
./bin/alfred chat --agent codex
./bin/alfred chat --agent opencode
./bin/alfred chat                 # auto: ALFRED_AGENT, then OpenCode, Codex, Claude

./bin/alfred ask what is threatening the wallet milestone --agent codex
./bin/alfred tell Mohsen wallet retry design will slip one day --agent claude
```

The shared behavior contract is `AGENTS.md`. `CLAUDE.md` points Claude Code to it, Codex reads it directly, and `opencode.json` loads it while exposing `~/second-brain` as a reference. Portable project skills live under `.agents/skills/`.

## Second Brain

```bash
./bin/alfred brain-status
./bin/alfred capture "Retry ownership decision" --topic work --body "The wallet service owns bounded retries..."
./bin/alfred brain-sync
./bin/alfred recall retry ownership
```

`capture` writes through a database outbox so filesystem failures remain retryable
with `brain-sync`. It creates immutable `raw/` source material only. The active
agent must then apply the wiki ingest procedure: merge or create compiled
articles, update links and `wiki/index.md`, and append `wiki/log.md`.

Set `ALFRED_SECOND_BRAIN` to override the CLI's default `~/second-brain` path.
If OpenCode should use a different vault, update the `second-brain` reference in
`opencode.json` to the same path.

## Database

Postgres is the default:

```text
ALFRED_DB_NAME=alfred
ALFRED_DB_USER=bahram
ALFRED_DB_PASSWORD=
ALFRED_DB_HOST=
ALFRED_DB_PORT=5432
```

For isolated development and tests, set `ALFRED_SQLITE=1` and optionally `ALFRED_DB_NAME`.

## Engineering

Read `aidocs/README.md`. Run:

```bash
ALFRED_SQLITE=1 .venv/bin/python manage.py check
ALFRED_SQLITE=1 .venv/bin/python manage.py makemigrations --check --dry-run
ALFRED_SQLITE=1 .venv/bin/python manage.py test
```
