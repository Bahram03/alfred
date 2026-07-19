# Alfred Engineering Guide

Read these documents before changing Alfred:

1. [Architecture](ARCHITECTURE.md) explains boundaries and execution flow.
2. [Domain](DOMAIN.md) explains the compact operational core and migrations.
3. [CLI](CLI.md) defines the public contract used by humans and agents.

## Non-Negotiable Invariants

- Alfred is single-user and Tehran-time-specific.
- Workdays are Saturday-Wednesday; Thursday and Friday are never planned.
- Operational writes go through `alfred_cli.py`, never direct ORM calls from agents.
- Overdue `PlanItem` check-ins block new planning in every agent conversation.
- Advice accepted in chat becomes a persisted task, plan, or update.
- Operational state stays in Postgres; durable knowledge stays in `~/second-brain`.
- `raw/` knowledge sources are immutable.
- Google, Microsoft, mail, calendar, and messaging integrations are out of scope.
- Reviews, commitments, follow-ups, and preparation are task kinds, not models.
- Keep the model compact. Add a model only when the concept has a distinct lifecycle that cannot fit an existing one.

## Code Style

- Prefer the smallest correct change and direct functions over framework abstractions.
- Use descriptive names and type-hint function signatures.
- Add comments only for non-obvious reasons or invariants.
- Services may coordinate multiple models; single-object behavior belongs on the model.
- Use forward-only migrations and preserve useful user data explicitly.
- Keep agent-specific behavior in `core/services/agents.py`; domain code must not know which agent is active.

## Verification

```bash
ALFRED_SQLITE=1 .venv/bin/python manage.py check
ALFRED_SQLITE=1 .venv/bin/python manage.py makemigrations --check --dry-run
ALFRED_SQLITE=1 .venv/bin/python manage.py test
python3 -m py_compile alfred_cli.py core/models.py core/services/*.py
opencode debug config
```
