# 02 · Domain model

> Read `core/models.py` alongside this file. This document is the *why*; the file is the *what*.

## Entity map (relationships)

```
       ┌─────────────────────────────────────────────────────┐
       │  Project          (Tabdeal E2E-ownership unit)      │
       │  code, owner→Person, tech_lead→Person, status,      │
       │  target_finish_at                                   │
       └─────────────────────────────────────────────────────┘
                                ▲
                                │ project (CASCADE)
                                │
       ┌─────────────────────────────────────────────────────┐
       │  Milestone   sequence, target_at, status            │
       │  ref shorthand: "<project.code>/<sequence>"         │
       └─────────────────────────────────────────────────────┘
              ▲           ▲           ▲
              │           │           │
              │milestone  │milestone  │milestone
              │ (SET_NULL)│ (SET_NULL)│ (SET_NULL)
              │           │           │
       ┌──────┴──┐ ┌──────┴──────┐ ┌──┴──────┐
       │  Task   │ │ Delegation  │ │Commitment│
       └─────────┘ └─────────────┘ └──────────┘

       ┌─────────────────┐
       │     Label       │  M2M with Task: force / klo / learning /
       │ name (slug),    │  biz / infra / review (+ custom)
       │ color, desc     │
       └─────────────────┘

                              ┌────────────────┐
                              │     Goal       │  always-on / week / month /
                              │ (no FKs)       │  quarter / half / year /
                              └────────────────┘  reputation
                                       
       ┌─────────────────────┐         ┌────────────────────┐
       │     Person          │←────────│     Commitment     │ to_person
       │ is_self=True for    │         │ I promised someone │ stakes / source
       │ Bahram              │         └────────────────────┘
       │ (name, role, squad, │                 ▲
       │  channel, notes)    │                 │ related_commitment
       │                     │         ┌───────┴─────┐
       │                     │←────────│  Delegation │ to_person
       │                     │         │ asked of    │ check_in_every_days
       │                     │         │ someone     │ last_check_in_at
       │                     │         └─────────────┘
       │                     │
       │                     │←────────┌────────────────────┐
       │                     │ author  │   ReviewRequest    │ mr_url, urgency,
       │                     │         │   MR I owe to read │ needed_by
       │                     │         └────────────────────┘
       │                     │
       │                     │←────────┌────────────────────┐
       │                     │  M2M    │   EventOccurrence  │ start_at, end_at
       │                     │attendees│   one concrete     │ status
       └─────────────────────┘         │   instance         │
                                       └────────────────────┘
                                          ▲             ▲
                                  recurring│             │
                                          │             │occurrence
                              ┌───────────┴────┐  ┌─────┴──────────┐
                              │ RecurringEvent │  │   PrepItem     │ due_at,
                              │ (template)     │  │ (per-occur,    │ status,
                              │ weekdays,      │  │  per-rule)     │ is_blocking
                              │ start_time     │  └────────────────┘
                              └────────────────┘     ▲
                                       ▲             │ rule
                                       │      ┌──────┴──────────┐
                                       │      │   PrepRule       │ minutes_before
                                       └──────│  (template)      │ is_blocking
                                              └──────────────────┘
                                                   
       ┌──────────────────────────┐
       │          Task            │ kind (deep/review/admin/prep/followup/writing)
       │  Bahram's own work       │ priority (low/med/high/urgent)
       │  ──────────────────────  │ status (backlog/today/in_progress/blocked/done/abandoned)
       │  related_commitment ────→│ Commitment    (task that satisfies a promise)
       │  related_occurrence ────→│ EventOccurrence (e.g., prep task)
       └──────────────────────────┘

       ┌──────────────────────────┐
       │          Note            │ free-form journal
       │  ──────────────────────  │ tags: JSON list of strings
       │  related_person ────────→│ Person   (related_name='journal')
       │  related_occurrence ───→ │ EventOccurrence  (related_name='journal')
       └──────────────────────────┘
```

## Per-entity notes

### Project (Tabdeal-style)

Bahram's work at Tabdeal is **project-based with end-to-end ownership** — no sprints. Each `Project` is one initiative he owns, syncs weekly with `tech_lead` (Mohsen for squad work, Amirreza for CTO-level), and ships against committed milestone dates.

- `code` is a unique slug for CLI reference (`aptos`, `wallet-redesign`). Keep short.
- `owner` is usually `Person(is_self=True)` (Bahram). E2E ownership means Bahram is accountable from inception to launch.
- `tech_lead` is the weekly sync target. Not the same as `owner` — Bahram owns, the tech lead reviews and unblocks.
- `status='paused'` is for project deliberately on hold (waiting on infra, dependency, decision). Different from `dropped` which means cancelled.
- `progress()` returns `(done_milestones, total_milestones)` — the headline metric for weekly sync.

### Milestone

A committed deadline-bearing chunk of a project. Has a `target_at` date which **was discussed and agreed with the tech lead at the weekly sync**. Slipping it requires renegotiation, same reputation contract as a `Commitment`.

- `sequence` orders milestones within a project (1, 2, 3, ...). The CLI shorthand `<project-code>/<sequence>` (e.g. `aptos/1`) is the canonical user-facing reference. The DB id is internal.
- `status='at_risk'` is a manual flag Bahram sets when he realizes a milestone is in trouble *before* the deadline. The briefing also auto-treats milestones within 3 days as visually at-risk regardless of status, but the explicit `at_risk` value lets him over-mark earlier.
- `days_until_target()` returns int (negative for overdue), used by the briefing renderer.

### Label

Tags for `Task` that don't belong to a milestone (or coexist with one). Bahram's vocabulary:

- **force** — unplanned forced work (incidents, urgent fixes). High-frequency = signal of unstable systems.
- **klo** — keep the lights on; operational maintenance.
- **learning** — skill / exploration / R&D.
- **biz** — business / non-technical work.
- **infra** — infrastructure / DevOps work.
- **review** — code or design review for others (distinct from `ReviewRequest`; this is a Task-side label for time spent reviewing).

Labels are M2M on `Task` only (not Delegation/Commitment/etc — those have `milestone` for project-anchoring). Future: weekly/monthly analytics on time-by-label.

### Person

The set of humans Bahram interacts with, including himself.

- `is_self=True` → exactly one row (Bahram). Used by future features (e.g., "tasks assigned to me" filter).
- `channel` is a free-form string like `'Telegram @amin'`, `'Teams: a.najjari'`, `'email'`. Not parsed.
- Name matching for CLI args (`--to Amin`) does a case-insensitive `icontains` search. Ambiguous matches raise — first-name-only works for the seeded 5 people.

### Goal

Bahram's vision/OKR-like layer. The seed creates one `Goal(horizon='reputation')` — the reputation north star — which is always-on. Add `horizon='quarter'` rows when planning a 3-month window.

- No FK to Task or Commitment; the linkage is implicit in the briefing engine's ranking logic (urgent reviews → reputation cost on "easy to work with").
- If you add explicit linkage later, make it M2M `Goal.commitments` not on the Commitment side, because one commitment can serve multiple goals.

### RecurringEvent + PrepRule (templates)

- `RecurringEvent` is the template. `weekdays` is a CSV of Python weekday numbers (Mon=0 .. Sun=6). For Bahram: Sat=5, Sun=6, Mon=0, Tue=1, Wed=2 = `'5,6,0,1,2'`.
- `PrepRule` lives under a `RecurringEvent` and says: "this checklist item must be satisfied N minutes before the event starts." `is_blocking=True` items get red-flagged in the briefing AT RISK section if overdue.
- Templates are immutable from the CLI for now; edit `core/management/commands/seed.py` or use Django admin.

### EventOccurrence + PrepItem (instances)

- `EventOccurrence` is one concrete instance: "the architecture meeting at 11:00 on 2026-06-13".
- `PrepItem` is one prep checklist row for that occurrence, materialized from a `PrepRule`.
- **`scheduler.ensure_today_and_tomorrow()`** is the gardener. It runs every time `khadang state` or `khadang brief` is called. It's idempotent: `get_or_create` on `(recurring, start_at)` and `(occurrence, rule)`.
- Ad-hoc (non-recurring) occurrences are allowed: just create an `EventOccurrence` with `recurring=None`. The scheduler ignores them — they're "carved in stone" by whoever created them.

### Commitment

What Bahram promised someone. The most reputation-sensitive entity.

- `stakes` is free text. Future briefing logic could rank by stakes severity (e.g., "CTO" keyword = always high).
- `source` is provenance ("Wed arch meeting", "Slack thread", "Telegram with Mohsen"). Helps Bahram reconstruct context when he doesn't remember.
- `status='renegotiated'` is the "visibly slipped" terminal state. Use it when Bahram told the stakeholder ahead of time. This is *good* — it preserves integrity.

### Delegation

Work Bahram asked someone else to do. The mirror of Commitment.

- `check_in_every_days` defaults to 2. `needs_check_in()` returns True when days-since-last-check-in exceeds the cadence.
- `last_check_in_at` is updated via `khadang check-in <id>`. The briefing's WAITING ON section shows only delegations where `needs_check_in()` is True.
- `related_commitment`: if Bahram delegated to fulfill his own commitment, link them. Then briefing can warn: "your commitment to CTO depends on Amin's delegation, which is now 3d past check-in."

### ReviewRequest

MRs Bahram owes a review on. Ranked by `(urgency, needed_by, requested_at)`.

- `urgency='urgent'` → forced into the DO NOW section regardless of time-of-day.
- `aging_days` is computed at render time: `(now - requested_at).days`. ≥2 days = yellow in WAITING ON-style display.
- Not auto-populated yet. GitLab integration (see roadmap) will create these from MRs assigned to Bahram as reviewer.

### Task

Bahram's own work units. The kitchen-sink entity — anything that's not a meeting, commitment, delegation, review, or note is a task.

- `kind`: shapes time-block placement. `deep` → morning. `review` → afternoon. `prep` → before its `related_occurrence`. `followup` → opportunistic.
- `status='today'` is a soft "I plan to do this today" signal. The briefing's TODAY section pulls these.
- `scheduled_for` (date) vs. `due_at` (datetime): `scheduled_for` is when Bahram *plans* to work on it. `due_at` is when it must be done. Both can coexist.

### Note

Free-form journal. The escape hatch for everything that doesn't fit the model: meeting outcomes, observations, half-formed ideas.

- `tags` is a JSONField list of strings — no central tag registry. Conventions: `infra`, `aptos`, `cto`, `draft`, `meeting`, `idea`. Add tags freely.
- `related_person.related_name='journal'` (not `notes`) to avoid collision with `Person.notes` text field.

## Invariants (do not break)

1. **One `Person` is `is_self=True`.** Code that needs "Bahram" can rely on `Person.objects.get(is_self=True)`. If you add a second, the briefing's rank logic breaks subtly.
2. **`EventOccurrence` is unique on `(recurring, start_at)`.** The scheduler uses `get_or_create` on this. Adding a row that violates uniqueness from outside (admin?) will cause the scheduler to silently skip the prep-item materialization.
3. **`PrepItem.due_at` must be ≤ `occurrence.start_at`.** Not enforced by the DB; enforced by `scheduler._ensure_prep_items_for`. If you write a new prep generator, preserve this.
4. **Tehran timezone for all stored datetimes.** Django stores in UTC; the CLI parses input as local-tz; the renderer converts back to local for display. Don't introduce a code path that bypasses `timezone.make_aware`.
5. **Workdays from `settings.KHADANG_WORK_WEEK` only.** Never hardcode `weekday() < 5` (that's a US/EU work week).

## When the model needs to change

- **New 1:1 link** between two entities → add a nullable FK with `related_name=` and a clear name. Don't make it required at first; backfill later.
- **New many-to-many** → use `ManyToManyField` directly, no through table unless you need extra fields.
- **New entity type entirely** → it's probably either a `Task` with a new `kind`, or a `Note` with a tag. Resist creating new models unless the entity has its own *lifecycle* (states + transitions) distinct from existing ones.
- **New status value** → add it to `STATUS_CHOICES`, write a one-line data migration if existing rows need backfill. Update the briefing engine if the new status changes ranking.

## Tests

There are no tests yet. This is intentional for v1 — the cost of changing things is low (Bahram is the only user), and the briefing output is its own smoke test. When khadang grows enough that a regression in the briefing would actually cost something, add tests starting with `core/services/briefing.py::build_briefing` (snapshot the dict for a fixed-time fixture).
