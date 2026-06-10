# 07 · Adding a feature — playbook

When Bahram asks for a new thing, follow this. The steps look like ceremony; they're not — they're the shortest path that doesn't break the existing layers.

## Step 0 · Classify the ask

Which layer changes? Most asks fit one of these shapes:

| Shape of ask | Touched layers |
|---|---|
| "Track a new kind of thing" (entity) | model → migration → CLI → state dump → briefing → renderer → skills |
| "New CLI verb" | CLI only |
| "Change the briefing" | briefing service (+ maybe renderer) |
| "New conversational behavior" | skill markdown only |
| "Connect to external system" | new `core/integrations/<system>.py` + maybe CLI |
| "Change how a meeting's prep works" | seed data (or admin) — no code |
| "Visual tweak in briefing" | renderer only |

Identify the shape first. It tells you which files to touch and which to leave alone.

## Step 1 · Confirm scope in one sentence

Write the change as one sentence that includes the user-visible effect.

> Bad: "Add a Linear integration."
> Good: "Pull issues assigned to me from Linear and surface unresolved ones in the morning briefing under a 🧩 ASSIGNED ISSUES section."

If you can't write the sentence, the scope isn't clear yet. Ask Bahram one specific question.

## Step 2 · Touch the model (only if entity-shaped)

If the ask is a new entity or new attribute:

1. Open `core/models.py`.
2. Add the model or field. Type-hint everything. No docstrings unless behavior is non-trivial.
3. `python manage.py makemigrations core` → review the generated migration.
4. `python manage.py migrate`.
5. Register in `core/admin.py`.
6. Add invariants to `aidocs/02_DOMAIN_MODEL.md`.

**Smell checks before moving on:**
- Are you sure this isn't a `Task` with a new `kind` or a `Note` with a tag? New models should have their own lifecycle.
- Did you add a `related_name` to every FK? (Default reverse names cause clashes — see the existing `Note.related_person → related_name='journal'` workaround.)
- Did you add an index on any field you'll filter by in the briefing?

## Step 3 · Extend the service layer (only if compute changes)

For new ranking/filtering logic in the briefing, edit `core/services/briefing.py`. For new auto-generated state (analogous to prep items), extend `scheduler.py`. For new fields in the state dump, edit `state.py` — and update `aidocs/03_SERVICES.md` so the JSON shape contract stays documented.

**Rule:** if the new logic spans one model, put it on the model. If it spans many, put it in `services/`.

## Step 4 · Add CLI surface

For every new state-changing operation, there must be a CLI command. Skills only call the CLI, never the ORM.

1. Open `khadang_cli.py`.
2. Add a `@app.command()` function with Typer-annotated parameters.
3. Reuse helpers: `_find_person(query)`, `_parse_when(value)`, `_parse_date(value)`.
4. Print a one-line confirmation with Rich markup.
5. Document the new command in `aidocs/04_CLI.md` AND in the top-level `CLAUDE.md`.

## Step 5 · Update the renderer (only if briefing changes)

If the new entity should show up in the briefing:

1. Decide which section it belongs in (usually a new one).
2. Add a section render in `core/services/renderer.py` (use the `_section()` helper).
3. Add a `_line_<x>(item)` function for per-item formatting.
4. **Verify total briefing still fits in ~25 lines** with realistic data. If it doesn't, truncate that section harder.
5. Update the header counts summary if it makes sense.

## Step 6 · Update or add a skill

If Bahram should be able to invoke the new feature via natural language:

1. Either extend an existing skill (`/khadang-chat` mostly) by adding rows to its "natural language → CLI" mapping table, or
2. Create a new skill at `~/.claude/skills/khadang-<verb>/SKILL.md` with frontmatter (name, version, description, allowed-tools) and a body describing the procedure.

**Test the skill mentally:** if Bahram says exactly the trigger phrase from your skill's description, does Claude Code pick the right skill? Will the procedure produce the right CLI call?

## Step 7 · Test by using it

Run the actual scenario end-to-end:

```bash
khadang <new command> ...
khadang                      # confirm briefing shows the new thing
khadang state | jq .         # confirm state JSON includes it
```

For skills, open Claude Code in `~/work/khadang` and invoke the skill with realistic input.

## Step 8 · Commit

One conventional commit per logical change. Use the patterns from `aidocs/06_CONVENTIONS.md`:

```
feat: surface assigned linear issues in morning briefing

  - adds Issue model + initial migration
  - khadang issue-add / issue-list / issue-done CLI verbs
  - new ASSIGNED ISSUES section in renderer (max 5)
  - linear pull script under core/integrations/linear.py
```

If the change touches model + CLI + renderer, that's still one feature — *one commit*. Splitting into "feat: add Issue model" + "feat: add Issue CLI" creates broken middle states. The rule "split unrelated changes" doesn't mean "split every layer of one feature".

## Step 9 · Update aidocs

If you changed the architecture, the model, the services, the CLI, or the conventions, update the corresponding aidoc. Treat aidocs as load-bearing: a future Claude session must trust them.

## Anti-patterns to avoid

- **Adding "Phase 1 / Phase 2" plans.** Bahram already rejected MVP framing. Ship the full ambitious version in one go.
- **Wiring in feature flags / settings toggles.** This is single-user; just code the desired behavior.
- **Adding error handling for impossible states.** Don't `try/except` on internal calls. Validate only at boundaries (user input, external APIs).
- **Writing tests for code with no failure modes.** A getter that returns `self.x` doesn't need a test.
- **Generic abstractions for one use case.** Wait for the third repetition before extracting.
- **Backwards-compatibility shims** when removing things. Just remove.

## Example: end-to-end "add an issue tracker integration"

> Imaginary ask: "Track Linear issues assigned to me; show them in the briefing if they're unresolved."

1. **Scope:** "Pull Linear issues assigned to Bahram every time `khadang ensure` runs and surface unresolved ones in a new ISSUES section in the briefing."
2. **Model:** add `Issue(model)` with `id, title, url, status, assigned_at, resolved_at, source`. Migration, admin registration.
3. **Service:** `core/integrations/linear.py` with `pull_assigned_issues() -> list[Issue]`. Called from `scheduler.ensure_today_and_tomorrow()` (or from a new explicit `khadang sync` command).
4. **Briefing:** add `issues_unresolved` list to `Briefing` dataclass; populate it in `build_briefing()`.
5. **CLI:** `khadang issues`, `khadang issue-done <id>`, maybe `khadang sync`.
6. **Renderer:** new `🧩 ISSUES` section, max 5 entries.
7. **Skill:** add a row to `/khadang-chat`'s mapping table.
8. **Test:** run a real pull, see issues in briefing, mark one done, see it gone.
9. **Commit:** `feat: linear integration for assigned issues`.
10. **Aidocs:** update `02_DOMAIN_MODEL.md` (new entity), `03_SERVICES.md` (Integrations section), `04_CLI.md` (new commands).
