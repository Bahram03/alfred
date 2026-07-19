# Domain

## Models

| Model | Lifecycle and purpose |
|---|---|
| `Goal` | Active strategic outcome with horizon and planning weight 1-5 |
| `Project` | Active/paused/done/dropped initiative linked to an optional goal |
| `Milestone` | Open/in-progress/at-risk/done/dropped project checkpoint with target date |
| `Label` | Lightweight task classification such as force, KLO, infra, or learning |
| `BrainCapture` | Reliable pending/exported outbox for immutable second-brain raw sources |
| `Task` | The only executable-work model; kind, priority, impact, estimate, deadline, alignment, and status |
| `DailyPlan` | One persisted plan per date with capacity, focus, strategy, and lifecycle |
| `PlanItem` | A timed task block with an end-time check-in and status history |

## Alignment

A task can link directly to a goal or indirectly through `task.milestone.project.goal`. `Task.strategic_goal` resolves direct alignment first. High-priority unaligned tasks are penalized by the planner and surfaced as a strategic challenge.

## Accountability

A plan item needs a check-in when its status is `planned` or `in_progress` and `check_in_at <= now`. Accepted statuses are:

| User report | Plan item | Task effect |
|---|---|---|
| `done` | done | task done and timestamped |
| `working` | in_progress | task in progress; next check-in in 45 minutes |
| `blocked` | blocked | task blocked |
| `slipped` | slipped | task moved to explicit workday or backlog |

A daily plan closes automatically when no planned or in-progress items remain.

## Removed Concepts

`Person`, `Commitment`, `Delegation`, `ReviewRequest`, `Note`, recurring events, occurrences, and prep items were removed. Reviews, promises, prep, and follow-ups are tasks. People and durable contextual notes belong in the second brain. Fixed schedule constraints live in `SCHEDULE.md` and `planner.work_windows`.

Migration `0003_strategist_core` preserves useful data transactionally:

- Open commitments become high-priority/high-impact follow-up tasks.
- Pending reviews become review tasks.
- Pending prep items become prep tasks.
- Legacy notes and people become pending `BrainCapture` rows under the `alfred-import` topic.
- Project owner/lead names are retained in project descriptions.
- Delegations are intentionally not migrated.
- Existing `today` and `abandoned` task statuses become `planned` and `dropped`.

Run `alfred brain-sync` after migration to export pending legacy captures. Set
`ALFRED_SECOND_BRAIN` first if the vault is not at `~/second-brain`.
