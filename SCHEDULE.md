# SCHEDULE.md — Bahram's fixed rhythm

Tehran time. Workweek **Saturday → Wednesday**. Off **Thursday + Friday**.

## Every workday (Sat–Wed)

| Time | Event | Notes |
|---|---|---|
| 09:00–10:00 | **Deep work block** | Morning protected for the hardest single task. |
| **10:00–10:15** | **Daily standup** | Squad. Yesterday / today / blockers. Daily report sheet must be updated 30 min before. |
| 10:15–11:00 | Short review window | Time for quick MR reviews. |
| **11:00–12:00** | **Architecture & Deploy** *(Sat–Tue)* | Daily. **Deploy gate:** every shipping MR must be tested, reviewed, and GitLab-approved by start. Arch proposals shared 2h before. |
| 12:00–13:30 | Lunch / context switch | |
| 13:30–17:00 | Reviews + remaining deep work | Afternoon block. |

## Wednesday (different)

| Time | Event |
|---|---|
| 10:00–10:15 | Daily standup |
| **11:00–12:00** | **Weekly retro** |
| 13:00 | Lunch |
| **13:00–14:00** | **Architecture session** | Doc must be finalized & shared 24h before. |

## Prep rules currently encoded

Run `khadang events` to see what's coming up. Prep items are auto-generated per occurrence based on the rules below:

- **Daily standup** — daily report sheet updated, 30 min before.
- **Architecture & Deploy** —
  - all deploy MRs GitLab-approved, 60 min before (blocking)
  - all deploy MRs green CI, 60 min before (blocking)
  - any arch proposal: doc shared, 2h before
  - questions/discussion points drafted, 30 min before
- **Weekly retro** — retro points (worked / didn't / try-next) collected, 60 min before.
- **Architecture (Wed)** — doc finalized & shared 24h before; questions/decisions list 60 min before.

To change a rule: edit `core/management/commands/seed.py` (or use `python manage.py shell` / Django admin).
To add a one-off non-recurring event, create an `EventOccurrence` directly via admin or shell — recurring isn't required.

## CTO 1:1 (not yet encoded)

If Bahram has a regular CTO 1:1, add it as a recurring event with prep:
- 24h before: agenda topics + asks/blockers collected
- 1h before: written update on last week's commitments
