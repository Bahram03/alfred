"""Typer CLI for Alfred's strategy, planning, accountability, and second-brain loop."""

import json
import os
import re
import shutil
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import django
import typer
from dateutil import parser as dateparser
from rich.console import Console
from rich.panel import Panel
from rich.table import Table


PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'alfred_project.settings')
django.setup()

from django.utils import timezone  # noqa: E402
from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402

from core.models import DailyPlan, Goal, Label, Milestone, PlanItem, Project, Task  # noqa: E402
from core.services.agents import exec_interactive, resolve_agent, run_oneshot  # noqa: E402
from core.services.brain import brain_state, queue_capture, recall as recall_from_brain, sync_captures  # noqa: E402
from core.services.planner import create_daily_plan, due_checkins, is_workday, next_workday  # noqa: E402
from core.services.renderer import render_briefing  # noqa: E402
from core.services.state import dump_state  # noqa: E402


app = typer.Typer(add_completion=False, no_args_is_help=False, help="Alfred - strategist and second brain")
console = Console()


def _parse_when(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.strip().lower()
    now = timezone.localtime()
    if normalized in ('today', 'eod', 'end of day'):
        return now.replace(hour=18, minute=0, second=0, microsecond=0)
    if normalized == 'tomorrow':
        return (now + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
    if normalized.endswith('d') and normalized[:-1].isdigit():
        return now + timedelta(days=int(normalized[:-1]))
    if normalized.endswith('h') and normalized[:-1].isdigit():
        return now + timedelta(hours=int(normalized[:-1]))
    weekdays = {'monday': 0, 'tuesday': 1, 'wednesday': 2, 'thursday': 3, 'friday': 4, 'saturday': 5, 'sunday': 6}
    if normalized in weekdays:
        delta = (weekdays[normalized] - now.weekday()) % 7 or 7
        target = now + timedelta(days=delta)
        return target.replace(hour=18, minute=0, second=0, microsecond=0)
    try:
        parsed = dateparser.parse(value)
    except (OverflowError, TypeError, ValueError) as exc:
        raise typer.BadParameter(f"Could not parse date or time '{value}'.") from exc
    if parsed is None:
        raise typer.BadParameter(f"Could not parse date or time '{value}'.")
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', normalized):
        parsed = parsed.replace(hour=18)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _parse_date(value: str | None) -> date | None:
    parsed = _parse_when(value)
    return timezone.localtime(parsed).date() if parsed else None


def _find_goal(query: str | None) -> Goal | None:
    if not query:
        return None
    if query.isdigit():
        goal = Goal.objects.filter(pk=int(query), is_active=True).first()
        if not goal:
            raise typer.BadParameter(f"No active goal has id {query}.")
        return goal
    matches = Goal.objects.filter(is_active=True, title__icontains=query)
    if matches.count() != 1:
        raise typer.BadParameter(f"Goal '{query}' must match exactly one active goal.")
    return matches.first()


def _find_project(query: str) -> Project:
    if query.isdigit():
        project = Project.objects.filter(pk=int(query)).first()
        if not project:
            raise typer.BadParameter(f"No project has id {query}.")
        return project
    project = Project.objects.filter(code__iexact=query).first()
    if project:
        return project
    matches = Project.objects.filter(name__icontains=query)
    if matches.count() != 1:
        raise typer.BadParameter(f"Project '{query}' must match one code or name.")
    return matches.first()


def _find_milestone(query: str | None) -> Milestone | None:
    if not query:
        return None
    if query.isdigit():
        milestone = Milestone.objects.filter(pk=int(query)).first()
        if not milestone:
            raise typer.BadParameter(f"No milestone has id {query}.")
        return milestone
    if '/' not in query:
        raise typer.BadParameter("Use a milestone id or <project-code>/<sequence>.")
    code, sequence = query.split('/', 1)
    try:
        sequence_number = int(sequence)
    except ValueError as exc:
        raise typer.BadParameter('Milestone sequence must be a number.') from exc
    matches = Milestone.objects.filter(project__code__iexact=code, sequence=sequence_number)
    if matches.count() != 1:
        raise typer.BadParameter(
            f"Milestone '{query}' must match exactly one row. Use the numeric id for legacy duplicates."
        )
    return matches.first()


def _labels(names: list[str]) -> list[Label]:
    resolved = []
    for name in names:
        slug = name.strip().lower().replace(' ', '-')
        label, _ = Label.objects.get_or_create(name=slug)
        resolved.append(label)
    return resolved


def _validate_choice(value: str, allowed: set[str], name: str) -> str:
    if value not in allowed:
        raise typer.BadParameter(f"{name} must be one of: {', '.join(sorted(allowed))}.")
    return value


def _validate_positive(value: int, name: str) -> int:
    if value <= 0:
        raise typer.BadParameter(f"{name} must be greater than zero.")
    return value


def _require_resolved_checkins() -> None:
    items = list(due_checkins())
    if not items:
        return
    console.print('[bold red]Update required before accepting more work:[/bold red]')
    for item in items[:5]:
        console.print(f"  #{item.id} {item.task.title}")
    console.print('Use `alfred update ID --status done|working|blocked|slipped`.')
    raise typer.Exit(1)


def _agent_response(prompt: str, agent: str) -> str:
    try:
        return run_oneshot(prompt, PROJECT_ROOT, agent)
    except (RuntimeError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc


def _doctor_line(ok: bool, label: str, detail: str) -> None:
    color = 'green' if ok else 'red'
    marker = 'ok' if ok else 'fail'
    console.print(f"[{color}]{marker:>4}[/{color}] {label}: {detail}")


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        brief()


@app.command()
def brief():
    """Show today's plan, required updates, and strategic risks."""
    render_briefing(console)


@app.command()
def doctor():
    """Verify Alfred's database, migrations, second brain, launcher, and agents."""
    failures = 0
    config_path = Path(
        os.environ.get(
            'ALFRED_CONFIG',
            Path(os.environ.get('ALFRED_CONFIG_DIR', '~/.config/alfred')).expanduser() / 'env',
        )
    ).expanduser()
    _doctor_line(config_path.is_file(), 'config', str(config_path))

    try:
        connection.ensure_connection()
        database_name = connection.settings_dict['NAME']
        _doctor_line(True, 'database', f"{connection.vendor} {database_name}")
    except Exception as exc:
        failures += 1
        _doctor_line(False, 'database', str(exc).splitlines()[0])

    if not failures:
        executor = MigrationExecutor(connection)
        pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
        migrations_ok = not pending
        failures += int(not migrations_ok)
        detail = 'up to date' if migrations_ok else f"{len(pending)} migration(s) pending"
        _doctor_line(migrations_ok, 'migrations', detail)

    brain = settings.ALFRED_SECOND_BRAIN
    brain_ok = (brain / 'raw').is_dir() and (brain / 'wiki' / 'index.md').is_file()
    failures += int(not brain_ok)
    _doctor_line(brain_ok, 'second brain', str(brain))

    available_agents = [name for name in ('claude', 'codex', 'opencode') if shutil.which(name)]
    agents_ok = bool(available_agents)
    failures += int(not agents_ok)
    _doctor_line(agents_ok, 'agents', ', '.join(available_agents) or 'none found')

    installed_launcher = Path(
        os.environ.get('ALFRED_BIN_DIR', '~/.local/bin')
    ).expanduser() / 'alfred'
    launcher = shutil.which('alfred') or (str(installed_launcher) if installed_launcher.exists() else None)
    _doctor_line(bool(launcher), 'launcher', launcher or 'use ./bin/alfred or rerun setup')

    if failures:
        raise typer.Exit(1)


@app.command()
def state(out: str = typer.Option('-', help="Output path or '-' for stdout")):
    """Dump all operational and second-brain context as JSON."""
    text = json.dumps(dump_state(), indent=2, ensure_ascii=False)
    if out == '-':
        typer.echo(text)
        return
    Path(out).write_text(text)
    console.print(f"[green]wrote {out}[/green]")


@app.command(name='add')
def add_task(
    title: str,
    kind: str = typer.Option('deep', help='deep|review|admin|prep|followup|writing|learning'),
    priority: str = typer.Option('med', help='low|med|high|urgent'),
    impact: str = typer.Option('med', help='low|med|high'),
    estimate: int = typer.Option(30, '--est'),
    due: str | None = typer.Option(None),
    when: str | None = typer.Option(None),
    goal: str | None = typer.Option(None),
    milestone: str | None = typer.Option(None),
    label: list[str] = typer.Option([], '--label'),
    details: str = typer.Option(''),
):
    """Add a task with enough context for the strategist to rank it."""
    kind = _validate_choice(kind, {'deep', 'review', 'admin', 'prep', 'followup', 'writing', 'learning'}, 'kind')
    priority = _validate_choice(priority, {'low', 'med', 'high', 'urgent'}, 'priority')
    impact = _validate_choice(impact, {'low', 'med', 'high'}, 'impact')
    estimate = _validate_positive(estimate, 'estimate')
    scheduled_for = _parse_date(when)
    if scheduled_for and not is_workday(scheduled_for):
        raise typer.BadParameter('Alfred does not schedule work on Thursday or Friday.')
    task = Task.objects.create(
        title=title,
        kind=kind,
        priority=priority,
        impact=impact,
        estimated_minutes=estimate,
        due_at=_parse_when(due),
        scheduled_for=scheduled_for,
        status='planned' if scheduled_for else 'backlog',
        goal=_find_goal(goal),
        milestone=_find_milestone(milestone),
        details=details,
    )
    task.labels.set(_labels(label))
    console.print(f"[green]task #{task.id} added:[/green] {task.title}")


@app.command()
def tasks(status: str = typer.Option('open', help='open|planned|blocked|done|all')):
    """List tasks."""
    status = _validate_choice(status, {'open', 'planned', 'blocked', 'done', 'all'}, 'status')
    queryset = Task.objects.select_related('goal', 'milestone__project')
    if status == 'open':
        queryset = queryset.exclude(status__in=['done', 'dropped'])
    elif status == 'planned':
        queryset = queryset.filter(status__in=['planned', 'in_progress'])
    elif status != 'all':
        queryset = queryset.filter(status=status)
    table = Table(title=f"Tasks ({status})")
    for column in ('ID', 'Title', 'Kind', 'Priority', 'Impact', 'Status', 'When', 'Due'):
        table.add_column(column)
    for task in queryset:
        table.add_row(
            str(task.id), task.title, task.kind, task.priority, task.impact, task.status,
            task.scheduled_for.isoformat() if task.scheduled_for else '',
            timezone.localtime(task.due_at).strftime('%Y-%m-%d %H:%M') if task.due_at else '',
        )
    console.print(table)


@app.command(name='task-edit')
def task_edit(
    task_id: int,
    title: str | None = typer.Option(None),
    kind: str | None = typer.Option(None),
    priority: str | None = typer.Option(None),
    impact: str | None = typer.Option(None),
    estimate: int | None = typer.Option(None, '--est'),
    due: str | None = typer.Option(None),
    when: str | None = typer.Option(None),
    goal: str | None = typer.Option(None),
    milestone: str | None = typer.Option(None),
    details: str | None = typer.Option(None),
):
    """Edit planning inputs on a task."""
    task = Task.objects.get(pk=task_id)
    if kind is not None:
        kind = _validate_choice(kind, {'deep', 'review', 'admin', 'prep', 'followup', 'writing', 'learning'}, 'kind')
    if priority is not None:
        priority = _validate_choice(priority, {'low', 'med', 'high', 'urgent'}, 'priority')
    if impact is not None:
        impact = _validate_choice(impact, {'low', 'med', 'high'}, 'impact')
    for field, value in (('title', title), ('kind', kind), ('priority', priority), ('impact', impact), ('details', details)):
        if value is not None:
            setattr(task, field, value)
    if estimate is not None:
        task.estimated_minutes = _validate_positive(estimate, 'estimate')
    if due is not None:
        task.due_at = _parse_when(due)
    if when is not None:
        scheduled_for = _parse_date(when)
        if scheduled_for and not is_workday(scheduled_for):
            raise typer.BadParameter('Alfred does not schedule work on Thursday or Friday.')
        task.scheduled_for = scheduled_for
    if goal is not None:
        task.goal = _find_goal(goal)
    if milestone is not None:
        task.milestone = _find_milestone(milestone)
    task.save()
    console.print(f"[green]task #{task.id} updated[/green]")


@app.command()
def done(task_id: int):
    """Mark a task done."""
    task = Task.objects.get(pk=task_id)
    task.close('done')
    console.print(f"[green]done:[/green] {task.title}")


@app.command()
def drop(task_id: int):
    """Drop a task deliberately."""
    task = Task.objects.get(pk=task_id)
    task.close('dropped')
    console.print(f"[yellow]dropped:[/yellow] {task.title}")


@app.command()
def reschedule(task_id: int, to: str = typer.Option(..., '--to')):
    """Move a task to another workday."""
    target = next_workday(_parse_date(to))
    task = Task.objects.get(pk=task_id)
    active_items = list(task.plan_items.filter(status__in=['planned', 'in_progress']))
    if active_items:
        for item in active_items:
            item.report('slipped', f"Rescheduled to {target}.", target)
    else:
        task.scheduled_for = target
        task.status = 'planned'
        task.save()
    console.print(f"[green]rescheduled #{task.id} to {target}[/green]")


@app.command(name='plan-day')
def plan_day(
    when: str = typer.Option('today', '--when'),
    capacity: int = typer.Option(300, '--capacity', help='Maximum focused minutes'),
):
    """Score open work and persist a realistic time-blocked plan."""
    capacity = _validate_positive(capacity, 'capacity')
    target = _parse_date(when)
    try:
        plan = create_daily_plan(target, capacity)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    console.print(f"[green]active plan for {target}:[/green] {plan.focus}")
    console.print(f"[dim]{plan.strategy}[/dim]")
    for item in plan.items.exclude(status='skipped'):
        console.print(
            f"  {timezone.localtime(item.start_at):%H:%M}-{timezone.localtime(item.end_at):%H:%M} "
            f"#{item.id} {item.task.title}"
        )


@app.command(name='plan-show')
def plan_show(when: str = typer.Option('today', '--when')):
    """Show a persisted plan."""
    plan = DailyPlan.objects.filter(date=_parse_date(when)).prefetch_related('items__task').first()
    if not plan:
        console.print('[yellow]no plan[/yellow]')
        return
    console.print(f"[bold]{plan.date} - {plan.focus}[/bold]\n[dim]{plan.strategy}[/dim]")
    for item in plan.items.exclude(status='skipped'):
        console.print(
            f"  #{item.id} {timezone.localtime(item.start_at):%H:%M}-{timezone.localtime(item.end_at):%H:%M} "
            f"({item.status}) {item.task.title}"
        )


@app.command(name='check-ins')
def check_ins():
    """List plan blocks that require an honest status update."""
    items = list(due_checkins())
    if not items:
        console.print('[green]no overdue check-ins[/green]')
        return
    for item in items:
        console.print(f"#{item.id} {item.task.title} - planned until {timezone.localtime(item.end_at):%H:%M}")
    console.print('[bold]Use `alfred update <item> --status done|working|blocked|slipped`.[/bold]')


@app.command()
def update(
    item_id: int,
    status: str = typer.Option(..., help='done|working|blocked|slipped'),
    note: str = typer.Option(''),
    to: str | None = typer.Option(None, '--to', help='New date when slipped'),
):
    """Report progress on a plan block and reschedule explicitly when needed."""
    item = PlanItem.objects.select_related('task', 'plan').get(pk=item_id)
    rescheduled_for = next_workday(_parse_date(to)) if to else None
    try:
        item.report(status, note, rescheduled_for)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    console.print(f"[green]updated #{item.id}:[/green] {status} - {item.task.title}")


@app.command()
def goals():
    """List active strategic goals."""
    for goal in Goal.objects.filter(is_active=True):
        console.print(f"#{goal.id} [bold]{goal.title}[/bold] ({goal.horizon}, weight {goal.weight})")


@app.command(name='goal-add')
def goal_add(
    title: str,
    horizon: str = typer.Option('quarter'),
    weight: int = typer.Option(3),
    due: str | None = typer.Option(None),
    body: str = typer.Option(''),
):
    """Add a goal that influences planning scores."""
    horizon = _validate_choice(horizon, {'week', 'month', 'quarter', 'half', 'year', 'reputation'}, 'horizon')
    if weight < 1 or weight > 5:
        raise typer.BadParameter('weight must be between 1 and 5.')
    goal = Goal.objects.create(title=title, horizon=horizon, weight=weight, due_at=_parse_date(due), body=body)
    console.print(f"[green]goal #{goal.id} added:[/green] {goal.title}")


@app.command(name='project-add')
def project_add(
    name: str,
    code: str = typer.Option(...),
    goal: str | None = typer.Option(None),
    target: str | None = typer.Option(None),
    description: str = typer.Option('', '--desc'),
):
    """Add a project under an optional strategic goal."""
    project = Project.objects.create(
        name=name, code=code, goal=_find_goal(goal), target_finish_at=_parse_date(target), description=description
    )
    console.print(f"[green]project {project.code} added[/green]")


@app.command()
def projects():
    """List active and paused projects."""
    for project in Project.objects.filter(status__in=['active', 'paused']).select_related('goal'):
        done_count, total = project.progress()
        console.print(
            f"[bold]{project.code}[/bold] {project.name} ({project.status}) "
            f"{done_count}/{total} milestones - {project.goal.title if project.goal else 'no goal'}"
        )


@app.command(name='project-done')
def project_done(project: str):
    """Complete a project."""
    obj = _find_project(project)
    obj.status = 'done'
    obj.finished_at = timezone.localdate()
    obj.save()
    console.print(f"[green]project {obj.code} completed[/green]")


@app.command(name='milestone-add')
def milestone_add(
    project: str,
    name: str,
    target: str | None = typer.Option(None),
    sequence: int | None = typer.Option(None, '--seq'),
    description: str = typer.Option('', '--desc'),
):
    """Add a project milestone."""
    obj = _find_project(project)
    if sequence is None:
        latest = obj.milestones.order_by('-sequence').values_list('sequence', flat=True).first()
        sequence = (latest or 0) + 1
    sequence = _validate_positive(sequence, 'sequence')
    if obj.milestones.filter(sequence=sequence).exists():
        raise typer.BadParameter(f"{obj.code}/{sequence} already exists. Choose another sequence.")
    milestone = Milestone.objects.create(
        project=obj, name=name, target_at=_parse_date(target), sequence=sequence, description=description
    )
    console.print(f"[green]milestone {obj.code}/{milestone.sequence} added[/green]")


@app.command()
def milestones():
    """List open milestones."""
    for milestone in Milestone.objects.exclude(status__in=['done', 'dropped']).select_related('project'):
        console.print(
            f"[bold]{milestone.project.code}/{milestone.sequence}[/bold] {milestone.name} "
            f"({milestone.status}) target={milestone.target_at or '-'}"
        )


@app.command(name='milestone-done')
def milestone_done(milestone: str):
    """Complete a milestone."""
    obj = _find_milestone(milestone)
    obj.status = 'done'
    obj.completed_at = timezone.localdate()
    obj.save()
    console.print(f"[green]completed {obj}[/green]")


@app.command()
def capture(title: str, body: str = typer.Option(...), topic: str = typer.Option('inbox')):
    """Capture immutable raw knowledge for later wiki ingestion."""
    queued = queue_capture(title, body, topic)
    try:
        path = sync_captures(queued.id)[0]
    except OSError as exc:
        console.print(f"[yellow]capture #{queued.id} queued but not exported:[/yellow] {exc}")
        raise typer.Exit(1) from exc
    console.print(f"[green]captured:[/green] {path}")


@app.command(name='brain-sync')
def brain_sync():
    """Export pending capture outbox rows to immutable raw files."""
    try:
        paths = sync_captures()
    except OSError as exc:
        console.print(f"[red]brain sync failed:[/red] {exc}")
        raise typer.Exit(1) from exc
    console.print(f"[green]exported {len(paths)} pending capture(s)[/green]")


@app.command()
def recall(query: list[str], limit: int = typer.Option(8)):
    """Search compiled second-brain articles."""
    matches = recall_from_brain(' '.join(query), limit)
    if not matches:
        console.print('[yellow]no compiled knowledge matched[/yellow]')
        return
    for match in matches:
        console.print(f"[bold]{match['path']}[/bold] [dim]score {match['score']}[/dim]\n  {match['snippet']}")


@app.command(name='brain-status')
def show_brain_status():
    """Show second-brain availability and counts."""
    brain = brain_state()
    console.print(
        f"{brain['root']} - {'available' if brain['available'] else 'missing'} - "
        f"{brain['article_count']} articles, {brain['raw_source_count']} raw sources"
    )


@app.command()
def agents():
    """Show the selected conversational agent."""
    try:
        selected = resolve_agent('auto')
    except (RuntimeError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    console.print(f"[green]{selected}[/green] [dim](override with --agent or ALFRED_AGENT)[/dim]")


@app.command()
def chat(agent: str = typer.Option('auto', help='auto|claude|codex|opencode')):
    """Open an interactive strategist session through any supported agent."""
    prompt = (
        'Act as Alfred. Read AGENTS.md and follow its strategist protocol. Run `./bin/alfred state` first. '
        'If checkins_due is non-empty, require an update before discussing or accepting new work.'
    )
    try:
        exec_interactive(prompt, PROJECT_ROOT, agent)
    except (RuntimeError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc


@app.command()
def ask(
    question: list[str],
    agent: str = typer.Option('auto', help='auto|claude|codex|opencode'),
):
    """Ask a concise question using operational state and second-brain context."""
    _require_resolved_checkins()
    payload = json.dumps(dump_state(), ensure_ascii=False)
    prompt = (
        'You are Alfred, Bahram\'s direct strategist. Answer the question from the state below and, when relevant, '
        'read the second-brain path named in it. Do not guess. Lead with any overdue check-in that blocks a reliable answer.\n\n'
        f"Question: {' '.join(question)}\n\nState: {payload}"
    )
    console.print(_agent_response(prompt, agent))


@app.command()
def tell(
    recipient: str,
    message: list[str],
    agent: str = typer.Option('auto', help='auto|claude|codex|opencode'),
):
    """Draft a direct message without maintaining a people database."""
    _require_resolved_checkins()
    prompt = (
        f"Draft a concise message from Bahram to {recipient}. Intent: {' '.join(message)}. "
        'Use direct, ownership-first language. Output only the message, with no preamble.'
    )
    draft = _agent_response(prompt, agent)
    console.print(Panel(draft, title=f"To {recipient}", border_style='magenta'))


if __name__ == '__main__':
    app()
