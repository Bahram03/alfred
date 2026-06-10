# 05 · Claude Code skills

> Skills live at `~/.claude/skills/khadang-*/SKILL.md`. They are not part of this repo's git history because they're a user-level Claude Code feature. If you change the CLI contract, also edit these.

## The 10 skills (current)

| Skill | When Bahram invokes it | What it does |
|---|---|---|
| `/khadang-brief` | "brief me", "what's on my plate", session start | Runs `khadang brief`, shows output verbatim, asks at most one follow-up question on the first AT-RISK / DO-NOW item. |
| `/khadang-chat` | Free-form: "I told the CTO...", "Amin's blocked", "force shit happened" | Loads full state, listens, maps natural language → CLI calls, re-reads state after each batch. The default fallback skill. Contains the master natural-language → CLI mapping table. |
| `/khadang-plan-day` | "plan my day", "what should I do today" | Fits backlog + obligations into Bahram's time blocks; proposes a schedule; applies via `reschedule`/`add`. |
| `/khadang-end-of-day` | "wrap up", "done for today" | Asks short questions about what got done, what slipped, new commitments, who he's waiting on; updates state; previews tomorrow. |
| `/khadang-replan` | "shit happened", "redo my week", "X slipped" | Reads state, lets Bahram explain the change, computes before/after diff, applies after approval. |
| `/khadang-prep` | "prep me for X", "ready me for arch" | Finds the relevant `EventOccurrence`, walks through pending `PrepItem`s, drafts artifacts (questions list, doc outline). |
| `/khadang-followup` | "follow ups", "who am I waiting on" | Walks delegations where `needs_check_in()` is True; drafts nudge messages; logs check-ins. |
| `/khadang-draft` | "draft a message to X", "email the CTO" | Drafts a message in Bahram's voice (direct, no padding, reputation-aware), shows for approval. |
| `/khadang-weekly-sync` | "weekly sync prep", "sync with Mohsen", "weekly update" | Per-project status synthesis for the Tabdeal weekly sync: open milestones, progress, commitments at risk, force/klo time tax. Outputs markdown for Teams. |
| `/khadang-inbox` | "process inbox", "check email" | Triages Outlook unread mail (key senders first) and translates into commitments / delegations / notes. Drafts replies to Outlook drafts folder. Requires `khadang ms365-auth`. |

## How a skill talks to khadang

Every skill follows the same shape:

```
1. Read CLAUDE.md + CONTEXT.md + PEOPLE.md + SCHEDULE.md (project root, ~/work/khadang/)
2. Run `khadang state` → parse JSON
3. Reason about it
4. Call `khadang <subcommand> ...` for any writes
5. Re-run `khadang state` if more decisions follow
```

**No direct ORM access from skills.** Skills shell out to Bash and call the CLI. This is the same contract the user has, which means there's no behavior divergence.

## The contract skills depend on

If you change any of these, you must update all affected skills:

- **JSON shape of `khadang state`** — keys, nesting, datetime format. Defined in `core/services/state.py`.
- **CLI flag names** — `--to`, `--by`, `--est`, `--needed-by`, `--check-every`, etc. Defined in `khadang_cli.py`.
- **Status values** — `open`, `delivered`, `dropped`, `renegotiated` for Commitment; `pending`, `in_progress`, `blocked`, `done` for Delegation; etc. Skills hardcode these.
- **Status terminology in briefing output** — e.g. "AT RISK", "DO NOW". Skills reference these section names.
- **Time-block labels** — "Morning deep work", "Afternoon review block", "Post-daily review window". Hardcoded in `briefing._compute_time_blocks`.

## Editing skills

The skill files are markdown with YAML frontmatter:

```yaml
---
name: khadang-brief
version: 1.0.0
description: <one-liner that triggers the skill>
allowed-tools:
  - Bash
  - Read
---

# khadang-brief — <human title>

<instructions>
```

The `description` is what Claude Code matches against natural language. Be specific about triggers ("when Bahram says 'X' or 'Y'"). The body is the system prompt that runs when the skill is invoked — write it like an internal procedure.

## Voice conventions across skills

- **No emojis in output unless Bahram uses them first.** (The briefing output itself contains emojis as section markers, but that's data from khadang, not the skill talking.)
- **No "Anything else?" wrap-up questions.** Skills end on a concrete next action or stay silent.
- **No filler ("Sure!", "Of course!", "Let me help with that").** Go straight to work.
- **Direct pushback when Bahram over-commits.** Reputation north star is "ownership, integrity, easy to work with" — silent over-commit is the worst failure. The skill is allowed (and instructed) to say "this is now a 14h day, what gets dropped?"
- **Persian or English** depending on Bahram's language in the message. Drafts to Persian-speaking recipients can be Persian; cross-functional written-record stuff defaults to English.

## What's a skill vs. what's CLI

If a thing can be a deterministic CLI command (with arguments), make it a CLI command. The skill layer is for:
1. **Natural-language translation** — "told CTO" → `commit ... --to Amirreza`.
2. **Drafting artifacts** — messages, questions lists, agenda outlines.
3. **Multi-turn dialogue** — "ok now plan tomorrow", "what about Hassan?".
4. **Soft judgment** — "is this commitment plausible given the week?".

If you find yourself writing a skill that does mostly mechanical CLI sequencing without natural-language or drafting, that's a smell. Promote it to a CLI subcommand.

## Future skills (not built)

- `/khadang-arch-doc` — drafts a full architecture proposal from a one-line problem statement (uses Bahram's writing voice; outputs to `data/prep/<date>_arch/...md`).
- `/khadang-retro` — Wednesday-aware: gathers signals from delegations, completed tasks, commitments delivered/slipped this week; drafts retro points.
- `/khadang-status-update-cto` — synthesizes a weekly written update for the CTO from delivered commitments + open ones.
