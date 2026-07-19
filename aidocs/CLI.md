# CLI Contract

## State and Planning

```text
alfred
alfred doctor
alfred brief
alfred state [--out -|PATH]
alfred plan-day [--when today] [--capacity 300]
alfred plan-show [--when today]
alfred check-ins
alfred update ITEM --status done|working|blocked|slipped [--to DATE] [--note TEXT]
```

`state` exposes `now`, `today`, `goals`, `projects`, `milestones`, `labels`, `tasks`, `recently_completed`, `plans`, `checkins_due`, `recommendations`, and `second_brain`. Treat those keys as the agent API.

`doctor` checks local configuration, database connectivity, pending migrations,
the second-brain structure, installed agent CLIs, and the global launcher.

## Tasks

```text
alfred add TITLE [--kind deep] [--priority med] [--impact med] [--est 30]
                 [--due WHEN] [--when DATE] [--goal ID|TEXT]
                 [--milestone CODE/SEQ] [--label NAME] [--details TEXT]
alfred tasks [--status open|planned|blocked|done|all]
alfred task-edit ID [planning fields]
alfred done ID
alfred drop ID
alfred reschedule ID --to DATE
```

## Strategy

```text
alfred goals
alfred goal-add TITLE [--horizon quarter] [--weight 3] [--due DATE] [--body TEXT]
alfred projects
alfred project-add NAME --code CODE [--goal ID|TEXT] [--target DATE] [--desc TEXT]
alfred project-done CODE
alfred milestones
alfred milestone-add PROJECT NAME [--target DATE] [--seq N] [--desc TEXT]
alfred milestone-done CODE/SEQ
```

## Knowledge

```text
alfred brain-status
alfred capture TITLE --body TEXT [--topic inbox]
alfred brain-sync
alfred recall QUERY... [--limit 8]
```

Capture does not compile the wiki. Agents must finish the ingest workflow after meaningful captures.

## Conversations

```text
alfred agents
alfred chat [--agent auto|claude|codex|opencode]
alfred ask QUESTION... [--agent ...]
alfred tell RECIPIENT MESSAGE... [--agent ...]
```

Set `ALFRED_AGENT` for a persistent default. Arguments are passed as subprocess argument arrays, never through a shell.

## Dates

Date inputs support `today`, `tomorrow`, `eod`, `Nd`, `Nh`, weekday names, and dateutil-compatible explicit values. Planning and rescheduling normalize to the Tehran timezone. Rescheduling from Thursday or Friday moves to Saturday; direct task scheduling rejects days off.
