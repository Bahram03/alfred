# 00 · Overview — mental model in 90 seconds

## What problem alfred solves

Bahram is a senior backend engineer with a daily deploy gate at 11:00, a steady stream of MRs to review, architecture presentations to the CTO, work he delegates to teammates, and commitments he makes in meetings he can't always re-read. Without help he forgets follow-ups, misses prep deadlines, and lets things slip silently. **Silent slip is the worst failure mode** because his reputation goal — known for **ownership, integrity, easy to work with** — depends on visible follow-through.

alfred is the chief-of-staff that keeps this overhead off his head. He talks to it; it tracks; it tells him what matters now.

## The 4-layer mental model

```
┌──────────────────────────────────────────────────────────────────┐
│ 4 · CLAUDE CODE SKILLS  (~/.claude/skills/alfred-*)             │
│    /alfred-brief  /alfred-chat  /alfred-plan-day              │
│    /alfred-end-of-day  /alfred-replan  /alfred-prep           │
│    /alfred-followup  /alfred-draft                             │
│    — These read CLAUDE.md + CONTEXT.md + PEOPLE.md + SCHEDULE.md │
│    — Call the CLI for state and writes                           │
└──────────────────────────────────────────────────────────────────┘
                              ▲
                              │  shells out via Bash to ⇣
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│ 3 · TYPER CLI  (alfred_cli.py + bin/alfred launcher)           │
│    alfred [brief|state|add|done|commit|delegate|review-add|...] │
│    — Bahram's hands-on surface                                   │
│    — Also the *only* surface the skills use (no direct ORM)      │
└──────────────────────────────────────────────────────────────────┘
                              ▲
                              │  imports
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│ 2 · SERVICES  (core/services/)                                   │
│    scheduler  — auto-generate occurrences + prep items           │
│    briefing   — compose the "what matters now" snapshot          │
│    state      — full JSON dump (for the skills layer to read)    │
│    renderer   — Rich one-screen output                           │
└──────────────────────────────────────────────────────────────────┘
                              ▲
                              │  reads/writes
                              ▼
┌──────────────────────────────────────────────────────────────────┐
│ 1 · DOMAIN  (core/models.py + Postgres)                          │
│    Person · Goal · RecurringEvent · PrepRule                     │
│    EventOccurrence · PrepItem · Commitment · Delegation          │
│    ReviewRequest · Task · Note                                   │
└──────────────────────────────────────────────────────────────────┘
```

**Direction of flow:**
- Reads go top-down (skill → CLI → service → model).
- Writes also go top-down — never bypass the CLI from a skill, even though you could.

## The headline output

```
alfred · Wed 10 Jun · 17:52  workday  0 now · 3 risk · 0 reviews · 0 waiting
  » Fix at-risk: Architecture doc finalized & shared

⏰ AT RISK
  prep [Architecture] Architecture doc finalized & shared (overdue 1d4h)
  prep [Weekly retro] Retro points collected (overdue 7h52m)

📅 TODAY
  10:00 Daily standup    prep 1/1 ✓
  11:00 Weekly retro     prep 0/1 ⚠
  13:00 Architecture     prep 0/2 ⚠
```

That's it. ~15-25 lines, one screen, no scrolling. Everything else is a CLI subcommand away.

## How a request flows end-to-end

1. Bahram opens Claude Code in `~/work/alfred` and types `/alfred-chat`.
2. The skill (`~/.claude/skills/alfred-chat/SKILL.md`) loads its prompt. It reads CLAUDE.md, runs `alfred state`, and starts the conversation.
3. Bahram says: *"I told the CTO I'd ship the Aptos arch doc by Saturday."*
4. Claude maps that to: `alfred commit "Aptos arch doc" --to Amirreza --by saturday --stakes "CTO ask"`.
5. The CLI parses the date, finds the `Person` with name matching "Amirreza", creates a `Commitment` row.
6. Claude re-runs `alfred state` and continues.
7. Next morning, `alfred` shows the commitment under `AT RISK` if no task is scheduled to satisfy it within 48h.

## Tehran-time, Sat–Wed work week, baked in

This is not a generic productivity tool. It's Bahram's. Everywhere a date is parsed, everywhere a workday is computed, everywhere a recurring event is materialized — Tehran timezone + Sat–Wed work week is assumed. Don't add settings to make it generic. Hardcode for Bahram; refactor only if he asks.
