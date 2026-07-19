---
name: alfred-strategist
description: Use when Bahram asks to plan the day, reprioritize, report progress, add work, discuss strategy, or asks what to do next in Alfred.
---

# Alfred Strategist

Read `AGENTS.md`, `CONTEXT.md`, and `SCHEDULE.md`, then run `./bin/alfred state`.

Resolve every item in `checkins_due` before adding work or planning. Ask for one of `done`, `working`, `blocked`, or `slipped`, then persist it with `./bin/alfred update`.

For planning:

1. Check deadlines, blocked work, active goals, project milestones, estimates, and remaining capacity.
2. Challenge unaligned or excessive work directly.
3. Apply accepted corrections through the CLI.
4. Run `./bin/alfred plan-day` to persist the plan.
5. Explain the focus, tradeoffs, protected slack, and next required check-in.

Never leave an accepted suggestion only in chat.
