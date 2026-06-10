# 06 · Code conventions

Style is enforced socially in this repo (no linters/formatters in CI). Match it; Bahram notices.

## Naming

- **Self-documenting names always.** A reader who has never seen this code should understand what a function does from the name. `compose_briefing_for_today()` beats `bf()`.
- **`snake_case` for functions and variables.** `PascalCase` for classes. `SCREAMING_SNAKE` for module-level constants.
- **No abbreviations** unless they're standard in the domain (`mr` for merge request, `ci` for continuous integration, `kw` for kwargs is acceptable, but spell out `commitment`, `delegation`, `prep_item`).
- **Domain terms from this codebase**, not generic ones: `Commitment` (not `Promise` or `Task`), `Delegation` (not `Assignment`), `EventOccurrence` (not `MeetingInstance`).
- Long, clear names > short, ambiguous ones. `days_since_check_in()` beats `dsci()`.

## Structure

- **No inline comments.** Code must read itself. If logic is unclear, extract a well-named helper.
- **Allow one-line `# WHY:` comments** for genuinely non-obvious decisions (workarounds, performance hacks, invariants depended on by other modules). Format: `# WHY: <reason>`.
- **No docstrings on obvious things.** A module-level docstring (one paragraph) for each file is welcome and present in existing files. Function docstrings only when the function's behavior is non-trivial.
- **Avoid deep nesting (≤4 indents).** If you're at 5, extract a helper.
- **Layered functions.** The top-level entry shows the big picture; depth lives below it. Example: `build_briefing()` calls `_compose_suggestion()`, not the other way around.
- **Each function does one thing.** A `def` doing CLI parsing AND DB writes AND rendering is three functions.
- **Don't over-extract.** A 3-line helper called once is worse than 3 inline lines. Extract when there's standalone meaning or reuse.
- **Group logical steps with blank lines** inside long functions (setup → validate → act → respond).
- **Don't break lines unnecessarily.** Default to one line; break only when truly past ~100 chars.

## Type hints

- **Type-hint all function signatures.** Parameters and return types both.
- **QuerySet types** explicit when iterating: `tasks: QuerySet[Task] = Task.objects.filter(...)`.
- **`list[dict]` / `dict[str, Any]`** preferred to bare `list` / `dict`.
- **`| None`** in Python 3.10+ syntax. `Optional[X]` only when 3.9 support matters (it doesn't here).

## Django models — fat models, no service layer

This matches Tabdeal's house style (see `/home/bahram/work/exchange/.claude/CLAUDE.md`):

- **Business logic in `models.py`.** Instance methods for single-object logic. Class methods for queries returning multiple. Static methods for pure utilities (unique IDs).
- **No service/selector classes** as a pattern. The `core/services/` directory in this repo is the *exception* — it's there only because the briefing/scheduler/state logic spans multiple models and would bloat any single model. Resist adding new "services" that operate on one model.
- **No business logic in views or in the CLI.** The CLI parses args and calls into models/services; it does not compute or transform.
- **Always read `clean()` / `save()` / FK chains before changing a field.** A change that looks local often isn't.
- **`unique_id` fields** (when added) are human-readable, prefixed, embed object IDs. (Pattern from exchange repo; no `unique_id` fields in khadang yet, but follow this if you add one.)

## Tests

- None today. When you add them, use Django's test runner.
- Snapshot the briefing dict with a frozen `timezone.now()` to detect regressions.
- Don't mock the DB. Use real Postgres (or sqlite for test DB if Django config supports it). This repo's whole architecture is "the DB is cheap".

## Commits

- **Conventional commits** with the type prefix: `feat:`, `fix:`, `refactor:`, `chore:`, `docs:`, `test:`, `perf:`, `style:`, `build:`, `ci:`.
- **Subject lowercase-ish, no period, ≤72 chars.** Examples Bahram likes:
  - `fix idle before done swaps`
  - `feat: add redis health investigation script`
  - `refactor: split briefing engine from renderer`
- **Body only when there's genuine signal.** 1–3 short lines max. Don't pad with fake rationale.
- **Bahram is sole author.** Git config is `mmd.bahrami82 / mmd.bahrami82@gmail.com`. **Never add** `Co-Authored-By: Claude ...`, "Generated with Claude Code", or any AI/Anthropic mention.
- **Never `git add -A` or `git add .`.** Add explicit files.
- **No `--no-verify`, `--no-gpg-sign`.** Hooks stay on. If a hook fails, fix the cause and create a new commit (don't `--amend`).
- **Never force-push to main.** Never `git reset --hard` without explicit ask.
- **When a diff spans unrelated changes**, propose splitting into multiple commits rather than smashing them together.

See `~/.claude/agents/git-manager.md` for the full ruleset (applies to other Tabdeal repos too).

## File touching etiquette

- **Edit existing files; don't create new ones unless required.** Especially: don't create `*.md` docs unless Bahram asked.
- **No emojis in code or commits** unless Bahram uses them first. The briefing output has emojis on purpose; nowhere else should.
- **Don't add backwards-compat shims** for removed/renamed things. Bahram is the only user; delete cleanly.

## When in doubt

Match the style of the surrounding code. If `models.py` has no docstring inside `class Person`, your new `class Foo` shouldn't either. If `khadang_cli.py` puts each `@app.command()` as a small function, don't introduce a router/class.
