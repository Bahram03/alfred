# Fixed Planning Rhythm

All times are Asia/Tehran. The workweek is Saturday through Wednesday. Thursday and Friday are days off and Alfred refuses to schedule work there.

## Saturday-Tuesday

| Time | Constraint |
|---|---|
| 09:00-10:00 | Protected deep work |
| 10:00-10:15 | Daily standup |
| 10:15-11:00 | Short executable work or reviews |
| 11:00-13:30 | Architecture/deploy meeting and lunch; never auto-plan |
| 13:30-17:00 | Reviews, admin, and remaining focused work |

## Wednesday

| Time | Constraint |
|---|---|
| 09:00-10:00 | Protected deep work |
| 10:00-10:15 | Daily standup |
| 10:15-11:00 | Short executable work or reviews |
| 11:00-14:00 | Retro, lunch, and architecture; never auto-plan |
| 14:00-17:00 | Reviews, admin, and remaining focused work |

`core/services/planner.py::work_windows` is the executable version of this rhythm. Alfred intentionally leaves unused capacity for interruptions and recovery.
