# Alfred

Alfred is Bahram's terminal-native strategist, daily planner, accountability loop, and bridge to a Karpathy-style second brain. Django and Postgres hold operational truth. Claude Code, Codex, or OpenCode provide the conversational reasoning layer. Durable knowledge lives in `~/second-brain`.

## Core Loop

1. Capture goals, projects, milestones, and executable tasks.
2. Run `alfred plan-day`; Alfred scores work and persists a realistic Tehran-time schedule.
3. Run `alfred` or start an agent chat. Overdue plan blocks require an honest update before more work can be accepted.
4. Report `done`, `working`, `blocked`, or `slipped`. Replan when reality changes.
5. Capture durable decisions and lessons into the second brain; compile raw sources into the wiki.

## Install or Upgrade

Alfred has no separate build step. The setup script creates the virtualenv,
installs Python dependencies, configures the database, runs migrations and seed,
syncs pending second-brain captures, and installs the `alfred` launcher.

On your laptop, preserve and upgrade the existing Postgres data:

```bash
git pull
./bin/setup --postgres --agent claude
alfred doctor
```

On an OpenCode/Codex machine without Postgres, create a local SQLite database:

```bash
git pull
./bin/setup --sqlite --agent opencode  # or: --agent codex
alfred doctor
```

The two machines have separate operational task/plan databases. Both can use
the same `~/second-brain` directory when that directory is available on each
machine. Setup never converts an existing Postgres install to SQLite unless you
explicitly pass `--sqlite`.

If `alfred` is not found after setup, add this once to your shell profile and
open a new terminal:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Configuration is stored at `~/.config/alfred/env`. Rerun setup after pulling
dependency or migration changes; it is safe and idempotent.

## First Plan

```bash

alfred goal-add "Ship wallet reliability" --horizon quarter --weight 5
alfred project-add "Wallet reliability" --code wallet --goal 2 --target 2026-08-15
alfred milestone-add wallet "Retry design approved" --target tomorrow
alfred add "Write retry design" --priority high --impact high --est 90 --milestone wallet/1 --due tomorrow
alfred plan-day --capacity 300
alfred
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

From any directory, let Alfred open the configured agent with its strategist
contract and current state:

```bash
alfred chat --agent claude
alfred chat --agent codex
alfred chat --agent opencode
alfred chat                 # uses the agent selected during setup

alfred ask what is threatening the wallet milestone --agent codex
alfred tell Mohsen wallet retry design will slip one day --agent claude
```

You can also open an agent directly in the repository; `AGENTS.md`,
`CLAUDE.md`, and `opencode.json` load the same behavior:

```bash
cd ~/alfred
opencode                  # OpenCode
codex                     # Codex
claude                    # Claude Code
```

After pulling changes to `opencode.json` or `.agents/skills/`, quit and restart
OpenCode because it loads project configuration only at startup.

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

`./bin/setup --sqlite` persists these values automatically. For temporary test
runs, set `ALFRED_SQLITE=1` and optionally `ALFRED_DB_NAME` directly.

## Engineering

Read `aidocs/README.md`. Run:

```bash
ALFRED_SQLITE=1 .venv/bin/python manage.py check
ALFRED_SQLITE=1 .venv/bin/python manage.py makemigrations --check --dry-run
ALFRED_SQLITE=1 .venv/bin/python manage.py test
```
