# 09 · Glossary

Terms that have a specific meaning in khadang or in Bahram's working environment. When you don't know what a word means, check here first.

## khadang concepts

| Term | Meaning |
|---|---|
| **Briefing** | The one-screen Rich-rendered output from `khadang` / `khadang brief`. Composed by `core/services/briefing.py`, rendered by `core/services/renderer.py`. |
| **DO NOW** | Briefing section. Items needing action in the next 60 min, OR urgent/high-priority tasks scheduled today, OR meetings starting within 60 min. |
| **AT RISK** | Briefing section. Overdue blocking prep items + commitments due in next 24h with no scheduled work attached. |
| **TODAY** | Briefing section. Today's `EventOccurrence` rows + today's non-urgent tasks. |
| **WAITING ON** | Briefing section. Delegations where `Delegation.needs_check_in()` returns True. |
| **TIME BLOCKS** | Briefing footer. Computed by `briefing._compute_time_blocks()` from Bahram's daily pattern. |
| **Commitment** | A promise Bahram made to someone. Has `to_person`, `due_at`, `stakes`, `source`. The most reputation-sensitive entity. |
| **Delegation** | Work Bahram asked someone else to do. Has `to_person`, `check_in_every_days` cadence, `last_check_in_at`. |
| **Prep item** | A checklist row that must be done some minutes before a specific `EventOccurrence`. Materialized from a `PrepRule` template by the scheduler. |
| **Blocking prep** | A prep item with `is_blocking=True`. Overdue blocking prep gets red-flagged in AT RISK. |
| **Renegotiated** | A `Commitment.status` value meaning Bahram visibly slipped the deadline by telling the stakeholder ahead of time. *This is good* — it preserves "integrity". |
| **Reputation north star** | Bahram's always-on `Goal(horizon='reputation')`: known for ownership, integrity, easy to work with. Used implicitly by ranking logic and explicitly in skill prompts. |
| **The deploy gate** | Daily 11:00 architecture & deploy meeting (Sat–Tue). Every MR shipping that day must be tested, reviewed, and GitLab-approved by start. khadang surfaces gate risk aggressively in morning briefings. |
| **State dump** | Output of `khadang state` — the canonical JSON snapshot read by Claude Code skills. Defined in `core/services/state.py`. |
| **Project (Tabdeal sense)** | An E2E-owned initiative with milestones and a weekly sync target. Not a sprint, not a story. The work unit at Tabdeal. |
| **E2E ownership** | The Tabdeal expectation that the project owner is accountable from inception (problem framing) to launch (post-deploy). No hand-offs mid-project. |
| **Weekly sync** | Recurring meeting between Bahram and the project's `tech_lead` (Mohsen for squad, Amirreza for CTO-level) to review milestone progress, surface blockers, and renegotiate ETAs. The `/khadang-weekly-sync` skill preps for this. |
| **Milestone ref** | The user-facing shorthand `<project-code>/<sequence>`, e.g. `aptos/1`. Always prefer this over numeric ids in CLI args and messages. |
| **force (label)** | Unplanned forced work — incidents, urgent fixes, anything that wasn't on the plan. Tracking it explicitly so post-hoc Bahram can see how much of his week got eaten by it. |
| **KLO (label)** | "Keep the lights on" — operational maintenance work outside any active project. Token rotations, runbook updates, dependency bumps, monitoring tweaks. |

## Time / schedule terms

| Term | Meaning |
|---|---|
| **Workweek** | Saturday → Wednesday (Tehran). Encoded as `settings.KHADANG_WORK_WEEK = [5, 6, 0, 1, 2]` (Python weekday numbers: Mon=0..Sun=6). |
| **Day off** | Thursday + Friday. Briefing shows "day off" badge. Never schedule tasks for these. |
| **Tehran timezone** | `Asia/Tehran` = UTC+03:30. All input times, all displayed times. UTC only inside Postgres storage. |
| **Daily** | The 10:00–10:15 squad standup. Sat–Wed. |
| **Architecture meeting** | Confusingly, there are two: the daily 11:00–12:00 "Architecture & Deploy" (Sat–Tue), and the Wednesday 13:00–14:00 "Architecture" session. The seeded events are named distinctly. |
| **Weekly retro** | Wednesday 11:00–12:00. |
| **Deep work block** | 09:00 → first meeting. Briefing recommends working on `kind=deep` tasks here. |
| **Review window** | Post-daily (10:15–11:00) and afternoon (13:30–17:00). Briefing recommends reviewing MRs here. |

## Tabdeal-specific terms

| Term | Meaning |
|---|---|
| **Tabdeal** | Bahram's employer. Cryptocurrency trading and investment platform (exchange). |
| **Blockchain squad** | Bahram's team. Owns on-chain integrations (Aptos network handler, wallet handler, etc.). |
| **L3 dev** | Senior individual contributor level at Tabdeal. Amin Najjari is L3. |
| **MR** | Merge request (GitLab terminology, same as PR on GitHub). |
| **CTO / Amirreza Fathi** | Co-founder, sets architecture direction. Commitments to him are reputation-critical. |
| **TPM** | Technical Product Manager. Mohsen Rahnemaei holds this role for Blockchain squad. |
| **Daily report sheet** | Google Sheet where Bahram updates yesterday/today/blockers before standup. Currently manual; future Google Drive integration. |

## Code terms

| Term | Meaning |
|---|---|
| **Fat models** | Tabdeal convention: all business logic in `models.py` instance/class/static methods. No service layer (mostly). |
| **`is_self`** | The boolean flag on the one `Person` row representing Bahram himself. |
| **Recurring template** | A `RecurringEvent` + its `PrepRule`s. Versus an **occurrence**, which is a concrete `EventOccurrence` + materialized `PrepItem`s for a specific date. |
| **Materialize** | Verb for "create an `EventOccurrence` and its `PrepItem`s from a `RecurringEvent` template". Done by `scheduler.ensure_*`. |
| **Idempotent (scheduler)** | The scheduler can run repeatedly with no side effect after the first run. Implemented via `get_or_create` on `(recurring, start_at)`. |
| **`khadang state` contract** | The JSON shape returned by `core/services/state.py::dump_state()`. Skills depend on it; treat it as a public API. |

## Claude / agentic terms

| Term | Meaning |
|---|---|
| **Skill** | A Claude Code feature: a `SKILL.md` file with YAML frontmatter + markdown body, invokable by `/<skill-name>`. khadang skills live at `~/.claude/skills/khadang-*`. |
| **Skill description** | The triggering text — Claude Code matches user input against these to pick which skill to invoke. |
| **CLAUDE.md (root)** | The contract Claude Code reads when opening this project. `~/work/khadang/CLAUDE.md`. |
| **aidocs/** | This directory. Read-this-first project documentation for AI engineers (you). |
