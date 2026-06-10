# aidocs — Claude's read-this-first index for khadang

**You are an engineer joining the khadang project.** Read these in order. By the end you'll know the codebase well enough to add features without breaking things.

| # | File | Read when |
|---|---|---|
| 00 | [OVERVIEW.md](00_OVERVIEW.md) | First. Mental model in 90 seconds. |
| 01 | [ARCHITECTURE.md](01_ARCHITECTURE.md) | Before touching any layer for the first time. |
| 02 | [DOMAIN_MODEL.md](02_DOMAIN_MODEL.md) | Before changing `core/models.py` or adding a new entity. |
| 03 | [SERVICES.md](03_SERVICES.md) | Before changing the briefing, scheduler, state dump, or renderer. |
| 04 | [CLI.md](04_CLI.md) | Before adding/changing a CLI command. |
| 05 | [SKILLS.md](05_SKILLS.md) | Before changing the Claude Code skills under `~/.claude/skills/khadang-*`. |
| 06 | [CONVENTIONS.md](06_CONVENTIONS.md) | Before writing any code. Style is enforced socially, not by linter. |
| 07 | [ADD_FEATURE.md](07_ADD_FEATURE.md) | Whenever Bahram asks for "a new thing". Step-by-step playbook. |
| 08 | [ROADMAP.md](08_ROADMAP.md) | When picking what to build next. |
| 09 | [GLOSSARY.md](09_GLOSSARY.md) | When you don't know what a word means in this project. |

## Hard ground rules

- **Bahram is the sole author.** No `Co-Authored-By: Claude`, no "Generated with Claude Code", no AI/Anthropic mention in commits, MRs, branch names, or any artifact you write.
- **Conventional commits, lowercase-ish.** `feat:`, `fix:`, `refactor:`, `chore:`, `docs:`, `test:`, `perf:`. Subject ≤72 chars, no period.
- **No comments in code.** Self-documenting names. Only exception: `# WHY:` lines for genuinely non-obvious decisions (workarounds, invariants).
- **Tehran timezone.** Workweek Saturday–Wednesday. Days off Thursday + Friday.
- **No customer or financial data.** Personal commitments and MR titles are fine; never paste compliance docs, customer balances, or production secrets.
- **The CLI is the source of truth.** Don't bypass it by writing directly to the ORM in user-facing flows — adapt `khadang_cli.py` instead.

## What khadang is (one paragraph)

A single-user terminal app that tracks Bahram's work life — recurring meetings (with prep checklists), commitments he made to people, work he delegated, code reviews he owes, ad-hoc tasks, and notes. Django + Postgres + Typer CLI + Rich rendering. Claude Code is the conversational brain, plugged in via skills at `~/.claude/skills/khadang-*` that call the CLI for reads (`khadang state`) and writes (`khadang add/commit/delegate/...`). The headline output is a one-screen morning briefing.

## What khadang is *not*

- Not a calendar app. It doesn't replace Microsoft 365; it complements it.
- Not a project management tool for teams. Single-user only.
- Not a notification system. Pull-based (Bahram runs `khadang`), no nags yet.
- Not a chatbot. The "chat" surface is Claude Code itself, talking through skills.
- Not a code reviewer. It tracks reviews owed; it doesn't read MRs (yet).
