# Architecture

## Boundaries

```text
Claude Code / Codex / OpenCode
              |
        AGENTS.md contract
              |
        alfred CLI commands
              |
  planner / state / brain / agents
       |                    |
Postgres operational DB   ~/second-brain
```

The CLI is the behavioral boundary. Agents inspect `alfred state`, reason, and call CLI commands for writes. This keeps all providers consistent and prevents prompt-specific state mutations.

## Files

| Path | Responsibility |
|---|---|
| `core/models.py` | Goals, projects, milestones, labels, tasks, daily plans, plan items, capture outbox |
| `core/services/planner.py` | Workday windows, scoring, plan persistence, check-ins, recommendations |
| `core/services/state.py` | Stable JSON projection for agents |
| `core/services/brain.py` | Raw capture, compiled-wiki recall, brain metadata |
| `core/services/agents.py` | Provider selection and safe subprocess argument construction |
| `core/services/renderer.py` | Compact accountability-first terminal briefing |
| `alfred_cli.py` | Input parsing, command orchestration, write boundary |
| `AGENTS.md` | Shared strategist and accountability contract |
| `.agents/skills/` | Portable focused procedures for planning and second-brain work |
| `opencode.json` | OpenCode instruction, skill, and second-brain reference wiring |
| `bin/setup` | Idempotent Postgres upgrade or fresh SQLite bootstrap |

## Local Configuration

`bin/setup` writes `~/.config/alfred/env`; `bin/alfred` sources it before
starting Django. This keeps the laptop on Postgres while another machine can
use SQLite without code changes. `ALFRED_CONFIG_DIR` and `ALFRED_BIN_DIR` make
setup testable without touching the user's real configuration or PATH.

## Agent Selection

`alfred chat`, `ask`, and `tell` accept `--agent auto|claude|codex|opencode`. Auto selection checks `ALFRED_AGENT`, then installed binaries in this order: OpenCode, Codex, Claude Code.

Interactive chat uses each provider's native TUI. One-shot commands use Claude `-p`, Codex `exec` in read-only mode, or OpenCode `run`. The second-brain directory is passed as an additional directory or configured reference.

## Planning

Planning is deterministic. The LLM improves task inputs and resolves tradeoffs; `create_daily_plan` owns final scoring and time placement.

Task score considers priority, impact, in-progress state, carryover, due date, goal weight, and milestone proximity. Morning windows prefer deep/writing/learning work. Afternoon windows prefer executable shallow work. Tasks must fit a remaining contiguous block; oversized work is intentionally left out so the strategist can ask for decomposition.

Replanning keeps completed history and marks unresolved old blocks as superseded before creating new blocks.

## Second Brain

Alfred does not duplicate compiled wiki knowledge in Postgres. `capture` briefly
uses a database outbox, then exports a dated immutable raw file. Failed exports
remain retryable with `brain-sync`. Agents compile exported sources using the
portable second-brain procedure. `recall` searches compiled articles only,
making answers depend on maintained knowledge rather than raw-document retrieval.
