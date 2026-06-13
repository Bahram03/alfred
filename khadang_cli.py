"""khadang CLI — Typer entry point. Bootstraps Django then dispatches to subcommands.

Usage:
    khadang                           # default = today's briefing
    khadang brief                     # explicit briefing
    khadang add "review payment spec" --kind deep --priority high --today
    khadang done <task-id>
    khadang delegate "fix gateway" --to amin --in 3d --check-every 2d
    khadang commit "ship arch doc" --to amirreza --by friday --stakes "CTO promise"
    khadang review-add "MR #1247 retry logic" --by amin --url ... --urgency high
    khadang review-done <id>
    khadang note "Hassan agreed to spin up infra Thu"
    khadang state                     # JSON dump for Claude Code
    khadang people / events / commitments / delegations / reviews / tasks
    khadang ensure                    # generate today's event occurrences + prep
    khadang reschedule <task-id> --to tomorrow
    khadang check-in <delegation-id>
    khadang prep-done <prep-item-id>
"""

import json
import os
import subprocess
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
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'khadang_project.settings')
django.setup()

from django.utils import timezone  # noqa: E402

from core.models import (  # noqa: E402
    Commitment,
    Delegation,
    EventOccurrence,
    Goal,
    Label,
    Milestone,
    Note,
    Person,
    PrepItem,
    Project,
    PrepRule,
    RecurringEvent,
    ReviewRequest,
    Task,
)
from core.services.briefing import (  # noqa: E402
    DAY_HEAVY_MINUTES,
    DAY_OVERLOAD_MINUTES,
    PRIORITY_WEIGHT,
    build_briefing,
    current_work_week_dates,
)
from core.services.renderer import render_briefing  # noqa: E402
from core.services.scheduler import ensure_today_and_tomorrow  # noqa: E402
from core.services.state import dump_state  # noqa: E402


app = typer.Typer(
    add_completion=False,
    no_args_is_help=False,
    help="khadang — Bahram's personal chief-of-staff",
)
console = Console()


def _parse_when(value: str | None) -> datetime | None:
    if not value:
        return None
    v = value.strip().lower()
    now = timezone.localtime()
    if v in ('today', 'eod', 'end of day'):
        return now.replace(hour=18, minute=0, second=0, microsecond=0)
    if v == 'tomorrow':
        return (now + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
    if v.endswith('d'):
        try:
            return now + timedelta(days=int(v[:-1]))
        except ValueError:
            pass
    if v.endswith('h'):
        try:
            return now + timedelta(hours=int(v[:-1]))
        except ValueError:
            pass
    parsed = dateparser.parse(value)
    if parsed and timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _parse_date(value: str | None) -> date | None:
    dt = _parse_when(value)
    return dt.date() if dt else None


def _find_person(query: str) -> Person:
    q = query.strip()
    matches = Person.objects.filter(is_active=True).filter(name__icontains=q)
    if matches.count() == 1:
        return matches.first()
    if matches.count() == 0:
        raise typer.BadParameter(f"No person matches '{q}'. Use `khadang people` to list.")
    raise typer.BadParameter(
        f"Ambiguous: '{q}' matches {[m.name for m in matches]}. Be more specific."
    )


def _find_project(query: str) -> Project:
    q = query.strip()
    if q.isdigit():
        return Project.objects.get(pk=int(q))
    by_code = Project.objects.filter(code__iexact=q).first()
    if by_code:
        return by_code
    matches = Project.objects.filter(name__icontains=q)
    if matches.count() == 1:
        return matches.first()
    if matches.count() == 0:
        raise typer.BadParameter(f"No project matches '{q}'. Use `khadang projects` to list.")
    raise typer.BadParameter(
        f"Ambiguous: '{q}' matches {[m.code for m in matches]}."
    )


def _find_milestone(query: str) -> Milestone:
    q = query.strip()
    if q.isdigit():
        return Milestone.objects.get(pk=int(q))
    if '/' in q:
        code, seq = q.split('/', 1)
        return Milestone.objects.get(project__code__iexact=code.strip(), sequence=int(seq))
    raise typer.BadParameter(
        f"Milestone '{q}' not understood. Use numeric id or '<project-code>/<sequence>'."
    )


def _resolve_labels(names: list[str]) -> list[Label]:
    out = []
    for n in names:
        slug = n.strip().lower().replace(' ', '-')
        label, _ = Label.objects.get_or_create(name=slug)
        out.append(label)
    return out


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        brief()


@app.command()
def brief():
    """Show today's briefing (default)."""
    render_briefing(build_briefing())


@app.command()
def state(out: str = typer.Option('-', help="Output path or '-' for stdout")):
    """Dump full structured state as JSON. For Claude Code to consume."""
    payload = dump_state()
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if out == '-':
        typer.echo(text)
    else:
        Path(out).write_text(text)
        console.print(f"[green]wrote {out}[/green]")


@app.command()
def ensure():
    """Generate today's and tomorrow's event occurrences + prep items."""
    created = ensure_today_and_tomorrow()
    console.print(f"[green]ensured. created {len(created)} new occurrence(s).[/green]")


@app.command()
def people():
    """List the people you work with."""
    table = Table(title="People")
    table.add_column("Name"); table.add_column("Role"); table.add_column("Squad"); table.add_column("Channel")
    for p in Person.objects.filter(is_active=True).order_by('name'):
        table.add_row(p.name, p.role, p.squad, p.channel)
    console.print(table)


@app.command(name="add")
def add_task(
    title: str = typer.Argument(...),
    kind: str = typer.Option('deep', help="deep|review|admin|prep|followup|writing"),
    priority: str = typer.Option('med', help="low|med|high|urgent"),
    estimate: int = typer.Option(30, '--est', help="estimated minutes"),
    due: str | None = typer.Option(None, '--due'),
    today: bool = typer.Option(False, '--today', help="Schedule for today"),
    when: str | None = typer.Option(None, '--when', help="Date to schedule"),
    commitment: int | None = typer.Option(None, '--for-commitment'),
    milestone: str | None = typer.Option(None, '--milestone', help="Milestone id or <code>/<seq>"),
    label: list[str] = typer.Option([], '--label', help="Add label (repeatable). Creates if missing."),
    details: str = typer.Option('', '--details'),
):
    """Add a task."""
    scheduled_for = None
    if today:
        scheduled_for = timezone.localdate()
    elif when:
        scheduled_for = _parse_date(when)

    t = Task.objects.create(
        title=title,
        kind=kind,
        priority=priority,
        estimated_minutes=estimate,
        due_at=_parse_when(due),
        scheduled_for=scheduled_for,
        details=details,
        status='today' if today else 'backlog',
        related_commitment_id=commitment,
        milestone=_find_milestone(milestone) if milestone else None,
    )
    if label:
        t.labels.set(_resolve_labels(label))
    suffix = f" [{', '.join(label)}]" if label else ""
    console.print(f"[green]task #{t.id} added:[/green] {t.title}{suffix}")


@app.command()
def done(task_id: int):
    """Mark a task as done."""
    t = Task.objects.get(pk=task_id)
    t.status = 'done'
    t.completed_at = timezone.now()
    t.save()
    console.print(f"[green]✓ done:[/green] {t.title}")


@app.command()
def tasks(
    status: str = typer.Option('open', help="open|today|all|done"),
):
    """List tasks."""
    qs = Task.objects.all()
    if status == 'open':
        qs = qs.exclude(status__in=['done', 'abandoned'])
    elif status == 'today':
        qs = qs.filter(scheduled_for=timezone.localdate())
    elif status == 'done':
        qs = qs.filter(status='done')
    table = Table(title=f"Tasks ({status})")
    table.add_column("ID"); table.add_column("Title"); table.add_column("Kind"); table.add_column("Prio")
    table.add_column("Status"); table.add_column("Sched"); table.add_column("Due")
    for t in qs:
        table.add_row(
            str(t.id), t.title, t.kind, t.priority, t.status,
            t.scheduled_for.isoformat() if t.scheduled_for else '',
            t.due_at.strftime('%Y-%m-%d %H:%M') if t.due_at else '',
        )
    console.print(table)


@app.command()
def reschedule(task_id: int, to: str = typer.Option(..., '--to')):
    """Reschedule a task: `khadang reschedule 12 --to tomorrow`."""
    t = Task.objects.get(pk=task_id)
    t.scheduled_for = _parse_date(to)
    t.status = 'today' if t.scheduled_for == timezone.localdate() else 'backlog'
    t.save()
    console.print(f"[green]rescheduled #{t.id} to {t.scheduled_for}[/green]")


_DAY_NAME_TO_WEEKDAY = {
    'mon': 0, 'tue': 1, 'wed': 2, 'thu': 3, 'fri': 4, 'sat': 5, 'sun': 6,
}


def _parse_workday_input(value: str, today: date) -> date | None:
    v = value.strip().lower()
    if v == 'today':
        return today
    if v == 'tomorrow':
        return today + timedelta(days=1)
    key = v[:3]
    if key not in _DAY_NAME_TO_WEEKDAY:
        return None
    target = _DAY_NAME_TO_WEEKDAY[key]
    for i in range(8):
        d = today + timedelta(days=i)
        if d.weekday() == target:
            return d
    return None


def _format_minutes(total: int) -> str:
    if total < 60:
        return f"{total}m"
    h, m = divmod(total, 60)
    return f"{h}h{m:02d}m" if m else f"{h}h"


@app.command()
def plan(
    include_today: bool = typer.Option(
        True, '--today/--no-today',
        help="Include tasks already scheduled for today in the walk-through.",
    ),
    limit: int = typer.Option(0, '--limit', help="Only walk through N tasks (0 = all)."),
):
    """Walk through open tasks; commit estimates and pick a workday for each.

    For each open task in priority order khadang asks how long you think it'll
    take and which workday you'll do it on. It pushes back when a day goes over
    6h scheduled and warns hard when it crosses 8h. Press <Enter> to keep a
    value, type `q` at any prompt to stop. A weekly summary is printed at the
    end.
    """
    today = timezone.localdate()
    week_dates = current_work_week_dates(today)

    tasks_qs = Task.objects.exclude(status__in=['done', 'abandoned']) \
        .prefetch_related('labels').select_related('milestone__project')
    if not include_today:
        tasks_qs = tasks_qs.exclude(scheduled_for=today)

    tasks = sorted(
        tasks_qs,
        key=lambda t: (
            -PRIORITY_WEIGHT.get(t.priority, 0),
            t.due_at or timezone.now() + timedelta(days=365),
            t.scheduled_for or date(9999, 1, 1),
            t.created_at,
        ),
    )
    if limit:
        tasks = tasks[:limit]

    if not tasks:
        console.print("[dim]no open tasks — clear backlog.[/dim]")
        return

    day_totals: dict[date, int] = {d: 0 for d in week_dates}
    for t in Task.objects.filter(scheduled_for__in=week_dates).exclude(
        status__in=['done', 'abandoned']
    ):
        day_totals[t.scheduled_for] = day_totals.get(t.scheduled_for, 0) + (t.estimated_minutes or 0)

    console.print(
        f"\n[bold magenta]plan[/bold magenta] — walking {len(tasks)} open task(s) "
        f"in priority order"
    )
    console.print(
        "[dim]<Enter> keep · number=minutes · day=today|tomorrow|sat|sun|mon|tue|wed · "
        "skip · backlog · drop · q to quit[/dim]\n"
    )

    stopped = False
    touched = 0
    for idx, t in enumerate(tasks, 1):
        labels = ' '.join(f"#{l.name}" for l in t.labels.all())
        milestone = (
            f" [magenta]{t.milestone.project.code}/{t.milestone.sequence}[/magenta]"
            if t.milestone else ''
        )
        sched_str = t.scheduled_for.strftime('%a %d %b') if t.scheduled_for else '—'
        prio_color = {'urgent': 'bold red', 'high': 'bold yellow', 'med': 'cyan', 'low': 'dim'}.get(t.priority, '')

        console.print(
            f"[bold cyan]{idx}/{len(tasks)}[/bold cyan] "
            f"#{t.id} [{prio_color}]{t.priority}[/{prio_color}] "
            f"[{t.kind}]{milestone} {t.title}"
            + (f"  [dim]{labels}[/dim]" if labels else '')
        )
        if t.details:
            preview = t.details.strip().replace('\n', ' ')[:160]
            console.print(f"   [dim]{preview}[/dim]")
        console.print(
            f"   [dim]current:[/dim] est=[bold]{t.estimated_minutes}m[/bold]  "
            f"scheduled=[bold]{sched_str}[/bold]  status={t.status}"
        )

        est_in = _safe_prompt(f"   estimate (min) [{t.estimated_minutes}]")
        if est_in is None or est_in.strip().lower() in ('q', 'quit', 'exit'):
            stopped = True
            break

        new_est = t.estimated_minutes
        if est_in.strip():
            try:
                parsed = int(est_in.strip())
                if parsed <= 0:
                    raise ValueError
                new_est = parsed
            except ValueError:
                console.print("   [yellow]not a positive number — kept previous estimate.[/yellow]")

        day_in = _safe_prompt("   when [skip]")
        if day_in is None or day_in.strip().lower() in ('q', 'quit', 'exit'):
            t.estimated_minutes = new_est
            t.save()
            touched += 1
            stopped = True
            break

        old_sched = t.scheduled_for
        old_est = t.estimated_minutes
        new_sched = old_sched
        new_status = t.status
        action = 'kept schedule'

        cmd = day_in.strip().lower()
        if not cmd or cmd == 'skip':
            pass
        elif cmd == 'drop':
            new_status = 'abandoned'
            new_sched = None
            action = '[red]dropped[/red]'
        elif cmd == 'backlog':
            new_sched = None
            new_status = 'backlog'
            action = 'moved to backlog'
        else:
            parsed_day = _parse_workday_input(cmd, today)
            if parsed_day is None:
                console.print(f"   [yellow]unknown day '{day_in.strip()}' — kept previous.[/yellow]")
            else:
                new_sched = parsed_day
                new_status = 'today' if parsed_day == today else 'backlog'
                action = f"→ {parsed_day.strftime('%a %d %b')}"

        if old_sched in day_totals:
            day_totals[old_sched] = max(0, day_totals[old_sched] - (old_est or 0))
        if new_sched in day_totals:
            day_totals[new_sched] = day_totals.get(new_sched, 0) + new_est

        t.estimated_minutes = new_est
        t.scheduled_for = new_sched
        t.status = new_status
        t.save()
        touched += 1

        load_note = ''
        if new_sched in day_totals:
            load = day_totals[new_sched]
            tag = ''
            if load > DAY_OVERLOAD_MINUTES:
                tag = ' [bold red](overload)[/bold red]'
            elif load > DAY_HEAVY_MINUTES:
                tag = ' [yellow](heavy)[/yellow]'
            load_note = f"  [dim]{new_sched.strftime('%a')} now {_format_minutes(load)}{tag}[/dim]"

        console.print(f"   [green]{action}, est={new_est}m[/green]{load_note}\n")

        if new_sched in day_totals and day_totals[new_sched] > DAY_OVERLOAD_MINUTES:
            console.print(
                f"   [bold red]⚠ {new_sched.strftime('%a %d %b')} is over 8h scheduled. "
                f"Push something out before continuing.[/bold red]\n"
            )

    console.print()
    console.print(f"[bold magenta]week summary[/bold magenta]  [dim]{touched} task(s) updated"
                  + (', stopped early' if stopped else '') + "[/dim]")
    for d in week_dates:
        load = day_totals.get(d, 0)
        scheduled = list(
            Task.objects.filter(scheduled_for=d)
            .exclude(status__in=['done', 'abandoned'])
        )
        marker = ''
        if d == today:
            marker = ' [bold cyan](today)[/bold cyan]'
        if not scheduled:
            console.print(f"  [dim]{d.strftime('%a %d %b')}  empty[/dim]{marker}")
            continue
        tag = ''
        if load > DAY_OVERLOAD_MINUTES:
            tag = ' [bold red](overload)[/bold red]'
        elif load > DAY_HEAVY_MINUTES:
            tag = ' [yellow](heavy)[/yellow]'
        console.print(
            f"  {d.strftime('%a %d %b')}  {len(scheduled)} task(s) · "
            f"{_format_minutes(load)}{tag}{marker}"
        )

    unscheduled = Task.objects.exclude(status__in=['done', 'abandoned']).filter(
        scheduled_for__isnull=True
    ).count()
    if unscheduled:
        console.print(f"\n[dim]{unscheduled} task(s) still unscheduled — run `khadang plan` again.[/dim]")


def _safe_prompt(text: str) -> str | None:
    try:
        return typer.prompt(text, default='', show_default=False)
    except (KeyboardInterrupt, EOFError):
        console.print()
        return None


@app.command()
def commit(
    title: str = typer.Argument(...),
    to: str = typer.Option(..., '--to'),
    by: str | None = typer.Option(None, '--by'),
    stakes: str = typer.Option('', '--stakes'),
    source: str = typer.Option('', '--source'),
    details: str = typer.Option('', '--details'),
    milestone: str | None = typer.Option(None, '--milestone'),
):
    """Record a commitment you made to someone."""
    person = _find_person(to)
    c = Commitment.objects.create(
        title=title,
        to_person=person,
        due_at=_parse_when(by),
        stakes=stakes,
        source=source,
        details=details,
        milestone=_find_milestone(milestone) if milestone else None,
    )
    console.print(f"[green]commitment #{c.id} -> {person.name}:[/green] {c.title}")


@app.command(name="commitments")
def list_commitments():
    """List open commitments."""
    table = Table(title="Open commitments")
    table.add_column("ID"); table.add_column("To"); table.add_column("Title"); table.add_column("Due"); table.add_column("Stakes")
    for c in Commitment.objects.filter(status='open').select_related('to_person'):
        table.add_row(
            str(c.id), c.to_person.name, c.title,
            c.due_at.strftime('%Y-%m-%d %H:%M') if c.due_at else '',
            c.stakes[:40],
        )
    console.print(table)


@app.command()
def deliver(commitment_id: int):
    """Mark a commitment as delivered."""
    c = Commitment.objects.get(pk=commitment_id)
    c.status = 'delivered'
    c.delivered_at = timezone.now()
    c.save()
    console.print(f"[green]✓ delivered:[/green] {c.title}")


@app.command()
def delegate(
    title: str = typer.Argument(...),
    to: str = typer.Option(..., '--to'),
    by: str | None = typer.Option(None, '--by'),
    check_every: int = typer.Option(2, '--check-every', help="days between check-ins"),
    for_commitment: int | None = typer.Option(None, '--for-commitment'),
    milestone: str | None = typer.Option(None, '--milestone'),
    details: str = typer.Option('', '--details'),
):
    """Delegate work to someone."""
    person = _find_person(to)
    d = Delegation.objects.create(
        title=title,
        to_person=person,
        due_at=_parse_when(by),
        check_in_every_days=check_every,
        related_commitment_id=for_commitment,
        details=details,
        milestone=_find_milestone(milestone) if milestone else None,
    )
    console.print(f"[green]delegated #{d.id} -> {person.name}:[/green] {d.title}")


@app.command()
def delegations():
    """List active delegations."""
    table = Table(title="Delegations")
    table.add_column("ID"); table.add_column("To"); table.add_column("Title"); table.add_column("Status")
    table.add_column("Due"); table.add_column("Last check-in"); table.add_column("Needs ping?")
    for d in Delegation.objects.exclude(status__in=['done', 'dropped']).select_related('to_person'):
        table.add_row(
            str(d.id), d.to_person.name, d.title, d.status,
            d.due_at.strftime('%Y-%m-%d') if d.due_at else '',
            d.last_check_in_at.strftime('%Y-%m-%d') if d.last_check_in_at else '—',
            '⚠ yes' if d.needs_check_in() else 'no',
        )
    console.print(table)


@app.command(name="check-in")
def check_in(delegation_id: int, status: str | None = typer.Option(None), notes: str = typer.Option('')):
    """Log a check-in on a delegation."""
    d = Delegation.objects.get(pk=delegation_id)
    d.last_check_in_at = timezone.now()
    if status:
        d.status = status
    if notes:
        Note.objects.create(
            title=f"Check-in: {d.title}",
            body=notes,
            related_person=d.to_person,
        )
    d.save()
    console.print(f"[green]checked in on #{d.id}[/green]")


@app.command(name="review-add")
def review_add(
    title: str = typer.Argument(...),
    by: str = typer.Option(..., '--by', help="author name"),
    url: str = typer.Option('', '--url'),
    urgency: str = typer.Option('med'),
    estimate: int = typer.Option(20, '--est'),
    needed_by: str | None = typer.Option(None, '--needed-by'),
):
    """Add an incoming review request you owe."""
    person = _find_person(by)
    r = ReviewRequest.objects.create(
        title=title,
        author=person,
        mr_url=url,
        urgency=urgency,
        estimated_minutes=estimate,
        needed_by=_parse_when(needed_by),
    )
    console.print(f"[green]review #{r.id} from {person.name}:[/green] {r.title}")


@app.command(name="review-done")
def review_done(review_id: int):
    r = ReviewRequest.objects.get(pk=review_id)
    r.status = 'done'
    r.completed_at = timezone.now()
    r.save()
    console.print(f"[green]✓ reviewed:[/green] {r.title}")


@app.command(name="reviews")
def list_reviews():
    table = Table(title="Pending reviews")
    table.add_column("ID"); table.add_column("Author"); table.add_column("Title"); table.add_column("Urgency")
    table.add_column("Est"); table.add_column("Needed by"); table.add_column("Aging")
    now = timezone.now()
    for r in ReviewRequest.objects.filter(status__in=['pending', 'in_progress']).select_related('author'):
        table.add_row(
            str(r.id), r.author.name, r.title, r.urgency, f"{r.estimated_minutes}m",
            r.needed_by.strftime('%Y-%m-%d %H:%M') if r.needed_by else '',
            f"{(now - r.requested_at).days}d",
        )
    console.print(table)


@app.command()
def note(
    body: str = typer.Argument(...),
    title: str = typer.Option('', '--title'),
    about: str | None = typer.Option(None, '--about', help="person name"),
    tag: list[str] = typer.Option([], '--tag'),
):
    """Drop a free-form note into the journal."""
    person = _find_person(about) if about else None
    n = Note.objects.create(title=title, body=body, related_person=person, tags=list(tag))
    console.print(f"[green]note #{n.id} saved[/green]")


@app.command(name="prep-done")
def prep_done(prep_id: int):
    p = PrepItem.objects.get(pk=prep_id)
    p.status = 'done'
    p.completed_at = timezone.now()
    p.save()
    console.print(f"[green]✓ prep done:[/green] {p.title}")


@app.command(name="prep-list")
def prep_list():
    table = Table(title="Pending prep items")
    table.add_column("ID"); table.add_column("Event"); table.add_column("Item"); table.add_column("Due")
    for p in PrepItem.objects.filter(status='pending').select_related('occurrence'):
        table.add_row(str(p.id), p.occurrence.title, p.title, p.due_at.strftime('%Y-%m-%d %H:%M'))
    console.print(table)


@app.command()
def events():
    """List upcoming event occurrences."""
    now = timezone.localtime()
    table = Table(title="Upcoming events")
    table.add_column("ID"); table.add_column("When"); table.add_column("Event"); table.add_column("Prep")
    for o in EventOccurrence.objects.filter(start_at__gte=now).select_related('recurring')[:30]:
        prep_total = o.prep_items.count()
        prep_done = o.prep_items.filter(status='done').count()
        table.add_row(
            str(o.id),
            o.start_at.strftime('%a %d %b %H:%M'),
            o.title,
            f"{prep_done}/{prep_total}" if prep_total else '—',
        )
    console.print(table)


@app.command()
def goals():
    """List active goals."""
    table = Table(title="Active goals")
    table.add_column("ID"); table.add_column("Horizon"); table.add_column("Title")
    for g in Goal.objects.filter(is_active=True):
        table.add_row(str(g.id), g.get_horizon_display(), g.title)
    console.print(table)


@app.command(name="goal-add")
def goal_add(title: str, horizon: str = typer.Option('quarter'), body: str = typer.Option('')):
    g = Goal.objects.create(title=title, horizon=horizon, body=body)
    console.print(f"[green]goal #{g.id} added[/green]")


@app.command(name="goal-edit")
def goal_edit(
    goal_id: int,
    title: str | None = typer.Option(None, '--title'),
    body: str | None = typer.Option(None, '--body'),
    horizon: str | None = typer.Option(None, '--horizon'),
    archive: bool = typer.Option(False, '--archive'),
):
    g = Goal.objects.get(pk=goal_id)
    if title is not None: g.title = title
    if body is not None: g.body = body
    if horizon is not None: g.horizon = horizon
    if archive: g.is_active = False
    g.save()
    console.print(f"[green]goal #{g.id} updated[/green]")


@app.command(name="project-add")
def project_add(
    name: str = typer.Argument(...),
    code: str = typer.Option(..., '--code', help="Short slug"),
    lead: str = typer.Option(..., '--lead', help="Tech lead name (weekly sync target)"),
    owner: str | None = typer.Option(None, '--owner', help="Defaults to Bahram"),
    target: str | None = typer.Option(None, '--target', help="Target finish date"),
    started: str | None = typer.Option(None, '--started'),
    desc: str = typer.Option('', '--desc'),
):
    """Start a new project (Tabdeal-style: E2E ownership, weekly syncs)."""
    lead_p = _find_person(lead)
    owner_p = _find_person(owner) if owner else Person.objects.get(is_self=True)
    p = Project.objects.create(
        name=name, code=code, description=desc,
        owner=owner_p, tech_lead=lead_p,
        target_finish_at=_parse_date(target),
        started_at=_parse_date(started) or timezone.localdate(),
    )
    console.print(
        f"[green]project[/green] {p.code} — {p.name} "
        f"[dim](owner: {owner_p.name}, lead: {lead_p.name})[/dim]"
    )


@app.command(name="projects")
def projects_list(status: str = typer.Option('open', help="open|active|all|done")):
    qs = Project.objects.select_related('owner', 'tech_lead')
    if status == 'open':
        qs = qs.filter(status__in=['active', 'paused'])
    elif status == 'active':
        qs = qs.filter(status='active')
    elif status == 'done':
        qs = qs.filter(status='done')
    table = Table(title=f"Projects ({status})")
    for col in ("Code", "Name", "Owner", "Lead", "Status", "Target", "Progress"):
        table.add_column(col)
    for p in qs:
        done, total = p.progress()
        table.add_row(
            p.code, p.name, p.owner.name, p.tech_lead.name, p.status,
            p.target_finish_at.isoformat() if p.target_finish_at else '',
            f"{done}/{total}" if total else '—',
        )
    console.print(table)


@app.command(name="project-edit")
def project_edit(
    code: str,
    name: str | None = typer.Option(None, '--name'),
    new_code: str | None = typer.Option(None, '--code'),
    lead: str | None = typer.Option(None, '--lead'),
    owner: str | None = typer.Option(None, '--owner'),
    status: str | None = typer.Option(None, '--status'),
    target: str | None = typer.Option(None, '--target'),
    desc: str | None = typer.Option(None, '--desc'),
):
    p = _find_project(code)
    if name is not None: p.name = name
    if new_code is not None: p.code = new_code
    if lead is not None: p.tech_lead = _find_person(lead)
    if owner is not None: p.owner = _find_person(owner)
    if status is not None: p.status = status
    if target is not None: p.target_finish_at = _parse_date(target)
    if desc is not None: p.description = desc
    p.save()
    console.print(f"[green]project[/green] {p.code} updated")


@app.command(name="project-done")
def project_done(code: str):
    p = _find_project(code)
    p.status = 'done'
    p.finished_at = timezone.localdate()
    p.save()
    console.print(f"[green]✓ project done:[/green] {p.code} — {p.name}")


@app.command(name="milestone-add")
def milestone_add(
    project: str = typer.Argument(..., help="Project code or id"),
    name: str = typer.Argument(...),
    target: str | None = typer.Option(None, '--target'),
    seq: int | None = typer.Option(None, '--seq'),
    desc: str = typer.Option('', '--desc'),
):
    p = _find_project(project)
    if seq is None:
        seq = (p.milestones.order_by('-sequence').values_list('sequence', flat=True).first() or 0) + 1
    m = Milestone.objects.create(
        project=p, name=name, description=desc, sequence=seq,
        target_at=_parse_date(target),
    )
    console.print(
        f"[green]milestone[/green] {p.code}/{m.sequence}: {m.name} "
        f"[dim](target: {m.target_at})[/dim]"
    )


@app.command(name="milestones")
def milestones_list(
    project: str | None = typer.Option(None, '--project'),
    open_only: bool = typer.Option(True, '--open/--all'),
):
    qs = Milestone.objects.select_related('project')
    if project:
        qs = qs.filter(project=_find_project(project))
    if open_only:
        qs = qs.exclude(status__in=['done', 'dropped'])
    table = Table(title="Milestones")
    for col in ("Ref", "Name", "Target", "Status", "Tasks"):
        table.add_column(col)
    for m in qs:
        task_done = m.tasks.filter(status='done').count()
        task_total = m.tasks.count()
        table.add_row(
            f"{m.project.code}/{m.sequence}",
            m.name,
            m.target_at.isoformat() if m.target_at else '',
            m.status,
            f"{task_done}/{task_total}" if task_total else '—',
        )
    console.print(table)


@app.command(name="milestone-edit")
def milestone_edit(
    ref: str,
    name: str | None = typer.Option(None, '--name'),
    target: str | None = typer.Option(None, '--target'),
    status: str | None = typer.Option(None, '--status'),
    seq: int | None = typer.Option(None, '--seq'),
    desc: str | None = typer.Option(None, '--desc'),
):
    m = _find_milestone(ref)
    if name is not None: m.name = name
    if target is not None: m.target_at = _parse_date(target)
    if status is not None: m.status = status
    if seq is not None: m.sequence = seq
    if desc is not None: m.description = desc
    m.save()
    console.print(f"[green]milestone[/green] {m.project.code}/{m.sequence} updated")


@app.command(name="milestone-done")
def milestone_done(ref: str):
    m = _find_milestone(ref)
    m.status = 'done'
    m.completed_at = timezone.localdate()
    m.save()
    console.print(f"[green]✓ milestone done:[/green] {m.project.code}/{m.sequence}: {m.name}")


@app.command(name="label-add")
def label_add(
    name: str,
    desc: str = typer.Option('', '--desc'),
    color: str = typer.Option('cyan', '--color'),
):
    slug = name.strip().lower().replace(' ', '-')
    label, created = Label.objects.get_or_create(
        name=slug, defaults={'description': desc, 'color': color},
    )
    if not created and (desc or color != 'cyan'):
        label.description = desc or label.description
        label.color = color
        label.save()
    console.print(
        f"[green]label[/green] {label.name} "
        f"[dim]({'created' if created else 'updated'})[/dim]"
    )


@app.command(name="labels")
def labels_list():
    table = Table(title="Labels")
    table.add_column("Name"); table.add_column("Description"); table.add_column("Tasks")
    for l in Label.objects.all():
        table.add_row(l.name, l.description, str(l.tasks.count()))
    console.print(table)


@app.command(name="task-edit")
def task_edit(
    task_id: int,
    title: str | None = typer.Option(None, '--title'),
    kind: str | None = typer.Option(None, '--kind'),
    priority: str | None = typer.Option(None, '--priority'),
    estimate: int | None = typer.Option(None, '--est'),
    status: str | None = typer.Option(None, '--status'),
    when: str | None = typer.Option(None, '--when'),
    due: str | None = typer.Option(None, '--due'),
    milestone: str | None = typer.Option(None, '--milestone'),
    details: str | None = typer.Option(None, '--details'),
    add_label: list[str] = typer.Option([], '--add-label'),
    remove_label: list[str] = typer.Option([], '--remove-label'),
):
    t = Task.objects.get(pk=task_id)
    if title is not None: t.title = title
    if kind is not None: t.kind = kind
    if priority is not None: t.priority = priority
    if estimate is not None: t.estimated_minutes = estimate
    if status is not None: t.status = status
    if when is not None: t.scheduled_for = _parse_date(when)
    if due is not None: t.due_at = _parse_when(due)
    if milestone is not None:
        t.milestone = _find_milestone(milestone) if milestone else None
    if details is not None: t.details = details
    t.save()
    if add_label:
        for l in _resolve_labels(add_label):
            t.labels.add(l)
    if remove_label:
        for l in _resolve_labels(remove_label):
            t.labels.remove(l)
    console.print(f"[green]task #{t.id} updated[/green]")


@app.command(name="commitment-edit")
def commitment_edit(
    commitment_id: int,
    title: str | None = typer.Option(None, '--title'),
    by: str | None = typer.Option(None, '--by'),
    stakes: str | None = typer.Option(None, '--stakes'),
    source: str | None = typer.Option(None, '--source'),
    milestone: str | None = typer.Option(None, '--milestone'),
    details: str | None = typer.Option(None, '--details'),
):
    c = Commitment.objects.get(pk=commitment_id)
    if title is not None: c.title = title
    if by is not None: c.due_at = _parse_when(by)
    if stakes is not None: c.stakes = stakes
    if source is not None: c.source = source
    if milestone is not None:
        c.milestone = _find_milestone(milestone) if milestone else None
    if details is not None: c.details = details
    c.save()
    console.print(f"[green]commitment #{c.id} updated[/green]")


@app.command(name="commitment-renegotiate")
def commitment_renegotiate(
    commitment_id: int,
    new_by: str = typer.Option(..., '--new-by'),
    notes: str = typer.Option('', '--notes'),
):
    """Visibly slip a commitment — set status=renegotiated, log note. Use BEFORE the slip."""
    c = Commitment.objects.get(pk=commitment_id)
    old_due = c.due_at
    c.due_at = _parse_when(new_by)
    c.status = 'renegotiated'
    c.save()
    Note.objects.create(
        title=f"Renegotiated: {c.title}",
        body=f"From {old_due} → {c.due_at}. {notes}",
        related_person=c.to_person,
        tags=['commitment', 'renegotiated'],
    )
    console.print(f"[yellow]renegotiated #{c.id} to {c.due_at}[/yellow]")


@app.command(name="commitment-drop")
def commitment_drop(commitment_id: int, notes: str = typer.Option('', '--notes')):
    c = Commitment.objects.get(pk=commitment_id)
    c.status = 'dropped'
    c.save()
    if notes:
        Note.objects.create(
            title=f"Dropped: {c.title}", body=notes,
            related_person=c.to_person, tags=['commitment', 'dropped'],
        )
    console.print(f"[red]✗ dropped commitment #{c.id}[/red]")


@app.command(name="delegation-edit")
def delegation_edit(
    delegation_id: int,
    title: str | None = typer.Option(None, '--title'),
    by: str | None = typer.Option(None, '--by'),
    check_every: int | None = typer.Option(None, '--check-every'),
    milestone: str | None = typer.Option(None, '--milestone'),
    details: str | None = typer.Option(None, '--details'),
):
    d = Delegation.objects.get(pk=delegation_id)
    if title is not None: d.title = title
    if by is not None: d.due_at = _parse_when(by)
    if check_every is not None: d.check_in_every_days = check_every
    if milestone is not None:
        d.milestone = _find_milestone(milestone) if milestone else None
    if details is not None: d.details = details
    d.save()
    console.print(f"[green]delegation #{d.id} updated[/green]")


@app.command(name="delegation-drop")
def delegation_drop(delegation_id: int, notes: str = typer.Option('', '--notes')):
    d = Delegation.objects.get(pk=delegation_id)
    d.status = 'dropped'
    d.save()
    if notes:
        Note.objects.create(
            title=f"Dropped delegation: {d.title}", body=notes,
            related_person=d.to_person, tags=['delegation', 'dropped'],
        )
    console.print(f"[red]✗ dropped delegation #{d.id}[/red]")


@app.command(name="review-edit")
def review_edit(
    review_id: int,
    title: str | None = typer.Option(None, '--title'),
    url: str | None = typer.Option(None, '--url'),
    urgency: str | None = typer.Option(None, '--urgency'),
    estimate: int | None = typer.Option(None, '--est'),
    needed_by: str | None = typer.Option(None, '--needed-by'),
    status: str | None = typer.Option(None, '--status'),
):
    r = ReviewRequest.objects.get(pk=review_id)
    if title is not None: r.title = title
    if url is not None: r.mr_url = url
    if urgency is not None: r.urgency = urgency
    if estimate is not None: r.estimated_minutes = estimate
    if needed_by is not None: r.needed_by = _parse_when(needed_by)
    if status is not None: r.status = status
    r.save()
    console.print(f"[green]review #{r.id} updated[/green]")


@app.command(name="review-decline")
def review_decline(review_id: int, notes: str = typer.Option('', '--notes')):
    r = ReviewRequest.objects.get(pk=review_id)
    r.status = 'declined'
    r.save()
    if notes:
        Note.objects.create(
            title=f"Declined review: {r.title}", body=notes,
            related_person=r.author, tags=['review', 'declined'],
        )
    console.print(f"[yellow]declined review #{r.id}[/yellow]")


@app.command(name="note-edit")
def note_edit(
    note_id: int,
    title: str | None = typer.Option(None, '--title'),
    body: str | None = typer.Option(None, '--body'),
    add_tag: list[str] = typer.Option([], '--add-tag'),
    remove_tag: list[str] = typer.Option([], '--remove-tag'),
):
    n = Note.objects.get(pk=note_id)
    if title is not None: n.title = title
    if body is not None: n.body = body
    tags = set(n.tags or [])
    tags.update(add_tag)
    tags.difference_update(remove_tag)
    n.tags = sorted(tags)
    n.save()
    console.print(f"[green]note #{n.id} updated[/green]")


@app.command(name="note-delete")
def note_delete(note_id: int):
    n = Note.objects.get(pk=note_id)
    title = n.title or n.body[:40]
    n.delete()
    console.print(f"[red]✗ note deleted:[/red] {title}")


@app.command(name="notes")
def notes_list(
    about: str | None = typer.Option(None, '--about'),
    tag: str | None = typer.Option(None, '--tag'),
    limit: int = typer.Option(20, '--limit'),
):
    qs = Note.objects.select_related('related_person').order_by('-created_at')
    if about:
        qs = qs.filter(related_person=_find_person(about))
    if tag:
        qs = qs.filter(tags__contains=[tag])
    table = Table(title="Notes")
    for col in ("ID", "When", "About", "Title/Body", "Tags"):
        table.add_column(col)
    for n in qs[:limit]:
        table.add_row(
            str(n.id),
            n.created_at.strftime('%Y-%m-%d %H:%M'),
            n.related_person.name if n.related_person else '',
            (n.title or n.body)[:60],
            ', '.join(n.tags or []),
        )
    console.print(table)


@app.command(name="person-add")
def person_add(
    name: str,
    role: str = typer.Option('', '--role'),
    squad: str = typer.Option('', '--squad'),
    channel: str = typer.Option('', '--channel'),
    notes: str = typer.Option('', '--notes'),
):
    p = Person.objects.create(name=name, role=role, squad=squad, channel=channel, notes=notes)
    console.print(f"[green]person #{p.id} added:[/green] {p.name}")


@app.command(name="person-edit")
def person_edit(
    name_or_id: str,
    name: str | None = typer.Option(None, '--name'),
    role: str | None = typer.Option(None, '--role'),
    squad: str | None = typer.Option(None, '--squad'),
    channel: str | None = typer.Option(None, '--channel'),
    notes: str | None = typer.Option(None, '--notes'),
    inactive: bool = typer.Option(False, '--inactive'),
):
    p = Person.objects.get(pk=int(name_or_id)) if name_or_id.isdigit() else _find_person(name_or_id)
    if name is not None: p.name = name
    if role is not None: p.role = role
    if squad is not None: p.squad = squad
    if channel is not None: p.channel = channel
    if notes is not None: p.notes = notes
    if inactive: p.is_active = False
    p.save()
    console.print(f"[green]person {p.name} updated[/green]")


@app.command(name="occurrence-add")
def occurrence_add(
    title: str = typer.Argument(...),
    at: str = typer.Option(..., '--at', help="Start datetime"),
    duration: int = typer.Option(60, '--duration'),
    attendee: list[str] = typer.Option([], '--attendee'),
    notes: str = typer.Option('', '--notes'),
):
    """Add an ad-hoc meeting (not recurring)."""
    start = _parse_when(at)
    end = start + timedelta(minutes=duration)
    o = EventOccurrence.objects.create(title=title, start_at=start, end_at=end, notes=notes)
    if attendee:
        o.attendees.set([_find_person(a) for a in attendee])
    console.print(
        f"[green]meeting #{o.id}:[/green] {o.title} "
        f"[dim]{start:%Y-%m-%d %H:%M} ({duration}m)[/dim]"
    )


@app.command(name="event-add")
def event_add(
    name: str = typer.Argument(...),
    weekdays: str = typer.Option(..., '--weekdays', help="CSV weekday names: sat,sun,mon,..."),
    at: str = typer.Option(..., '--at', help="Time HH:MM"),
    duration: int = typer.Option(60, '--duration'),
    importance: int = typer.Option(3, '--importance', help="1..5"),
    desc: str = typer.Option('', '--desc'),
):
    """Add a recurring event template."""
    name_to_num = {'mon': 0, 'tue': 1, 'wed': 2, 'thu': 3, 'fri': 4, 'sat': 5, 'sun': 6}
    nums = []
    for token in weekdays.split(','):
        key = token.strip().lower()[:3]
        if key not in name_to_num:
            raise typer.BadParameter(f"unknown weekday: {token}")
        nums.append(str(name_to_num[key]))
    hh, mm = map(int, at.split(':'))
    from datetime import time as dt_time
    e = RecurringEvent.objects.create(
        name=name, weekdays=','.join(nums), start_time=dt_time(hh, mm),
        duration_minutes=duration, importance=importance, description=desc,
    )
    console.print(f"[green]event #{e.id}:[/green] {e.name}")


@app.command(name="event-edit")
def event_edit(
    event_id: int,
    name: str | None = typer.Option(None, '--name'),
    weekdays: str | None = typer.Option(None, '--weekdays'),
    at: str | None = typer.Option(None, '--at'),
    duration: int | None = typer.Option(None, '--duration'),
    importance: int | None = typer.Option(None, '--importance'),
    desc: str | None = typer.Option(None, '--desc'),
    inactive: bool = typer.Option(False, '--inactive'),
):
    e = RecurringEvent.objects.get(pk=event_id)
    if name is not None: e.name = name
    if weekdays is not None:
        name_to_num = {'mon': 0, 'tue': 1, 'wed': 2, 'thu': 3, 'fri': 4, 'sat': 5, 'sun': 6}
        e.weekdays = ','.join(str(name_to_num[t.strip().lower()[:3]]) for t in weekdays.split(','))
    if at is not None:
        from datetime import time as dt_time
        hh, mm = map(int, at.split(':'))
        e.start_time = dt_time(hh, mm)
    if duration is not None: e.duration_minutes = duration
    if importance is not None: e.importance = importance
    if desc is not None: e.description = desc
    if inactive: e.is_active = False
    e.save()
    console.print(f"[green]event #{e.id} updated[/green]")


@app.command(name="prep-rule-add")
def prep_rule_add(
    event: str = typer.Argument(..., help="Event id or name"),
    title: str = typer.Argument(...),
    before: int = typer.Option(..., '--before', help="Minutes before event start"),
    blocking: bool = typer.Option(True, '--blocking/--non-blocking'),
    desc: str = typer.Option('', '--desc'),
):
    """Add a prep checklist rule to a recurring event."""
    if event.isdigit():
        e = RecurringEvent.objects.get(pk=int(event))
    else:
        e = RecurringEvent.objects.get(name__icontains=event)
    rule = PrepRule.objects.create(
        event=e, title=title, minutes_before=before, is_blocking=blocking, description=desc,
    )
    console.print(f"[green]prep rule:[/green] {e.name} → {rule.title}")


def _handle_integration_error(exc):
    console.print(f"[red]{exc}[/red]")
    if getattr(exc, 'setup_hint', None):
        console.print(f"[yellow]hint:[/yellow] {exc.setup_hint}")
    raise typer.Exit(code=1)


CLAUDE_CMD = os.environ.get('KHADANG_CLAUDE_CMD', 'claude')


def _run_claude_oneshot(prompt: str, timeout: int = 120) -> str:
    """Invoke Claude Code in headless mode (`claude -p ...`) and return stdout.

    Uses Bahram's existing Claude Code subscription (OAuth via keychain) — no
    Anthropic API key needed. The cwd is the khadang project root so CLAUDE.md
    and the project's context are auto-discovered.
    """
    args = [CLAUDE_CMD, '-p', prompt, '--output-format', 'text']
    try:
        result = subprocess.run(
            args, cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=timeout,
        )
    except FileNotFoundError:
        raise RuntimeError(
            f"`{CLAUDE_CMD}` not found in PATH. Install Claude Code CLI or set KHADANG_CLAUDE_CMD."
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"claude timed out after {timeout}s. Try again or simplify the ask.")
    if result.returncode != 0:
        err = (result.stderr or result.stdout)[:400]
        raise RuntimeError(f"claude exited {result.returncode}: {err}")
    return result.stdout.strip()


@app.command()
def chat():
    """Open an interactive khadang chat session.

    Spawns Claude Code with the /khadang-chat skill pre-invoked. Uses your existing
    Claude Code subscription. Talk naturally — khadang updates state for you.
    """
    if not _which(CLAUDE_CMD):
        console.print(f"[red]`{CLAUDE_CMD}` not in PATH.[/red] Install Claude Code first.")
        raise typer.Exit(1)
    os.chdir(PROJECT_ROOT)
    os.execvp(CLAUDE_CMD, [CLAUDE_CMD, '/khadang-chat'])


def _which(cmd):
    from shutil import which
    return which(cmd)


@app.command()
def tell(
    person: str = typer.Argument(..., help="Recipient name (first name OK)"),
    message: list[str] = typer.Argument(..., help="What to convey, free text"),
    via: str = typer.Option('auto', '--via', help="email|teams|telegram|paste|auto"),
    save_note: bool = typer.Option(True, '--save-note/--no-note'),
    save_draft: bool = typer.Option(False, '--save-draft', help="Save as Outlook draft (needs ms365)"),
):
    """Draft a message to someone in your voice.

    Examples:
        khadang tell amirreza APTOS is ready for reviews
        khadang tell mohsen wallet refactor done, no MRs blocking deploy today
        khadang tell hassan need a new aptos full node by friday
    """
    person_obj = _find_person(person)
    intent = ' '.join(message).strip()
    if not intent:
        raise typer.BadParameter("Need a message intent. e.g. `khadang tell amin status on retry logic?`")

    channel = via
    if channel == 'auto':
        channel = (person_obj.channel or 'teams').lower().split()[0]
        if 'mail' in channel or '@' in (person_obj.channel or ''):
            channel = 'email'
        elif 'tele' in channel:
            channel = 'telegram'
        else:
            channel = 'teams'

    state_snippet = _compact_state_for_prompt()
    prompt = f"""You are khadang, Bahram's chief-of-staff. Draft a message FROM Bahram TO {person_obj.name} ({person_obj.role or 'colleague'}).

Bahram's intent (rough words he gave you): "{intent}"

Voice & style rules:
- Direct, professional, no padding. Mirror Tabdeal internal tone.
- Ownership-first: lead with the substance, then context.
- No apology spam ("sorry to bug", "if you have time"). Be respectful but assume they can say no.
- 1-3 sentences for a chat/Teams message. Up to ~6 sentences for email.
- Use first name only. No "Dear", no formal greeting unless email.
- Persian language if both Bahram and {person_obj.name} usually speak Persian; English for written record / cross-functional.

Channel: {channel}

For email channel: also produce a one-line subject prefixed with "Subject: ".
For chat/teams/telegram: do NOT include a subject. Just the message body.

Output the message ONLY. No preamble like "Here's the draft:". No quote marks around it.

Reference context (read-only):
{state_snippet}"""

    console.print(f"[dim]drafting via Claude Code (~10–30s)…[/dim]")
    try:
        draft = _run_claude_oneshot(prompt)
    except Exception as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)

    console.print()
    console.print(
        f"[bold]To {person_obj.name}[/bold] [dim]via {channel} "
        f"({person_obj.channel or '—'})[/dim]"
    )
    console.print(Panel(draft, border_style='magenta'))

    if save_note:
        Note.objects.create(
            title=f"draft → {person_obj.name}: {intent[:60]}",
            body=f"channel: {channel}\n\n{draft}",
            related_person=person_obj,
            tags=['draft', 'tell', channel],
        )

    if save_draft:
        from core.integrations import IntegrationNotConfigured, outlook
        if channel != 'email':
            console.print("[yellow]--save-draft only applies to email channel; skipped[/yellow]")
        else:
            email_addr = _extract_email(person_obj.channel)
            if not email_addr:
                console.print(
                    f"[yellow]no email address on {person_obj.name}. "
                    f"set it via `khadang person-edit {person_obj.name} --channel '<addr>'`[/yellow]"
                )
            else:
                subj, body = _split_subject(draft)
                try:
                    outlook.create_draft(to=[email_addr], subject=subj or intent[:80], body_text=body)
                    console.print("[green]✓ saved to Outlook drafts[/green]")
                except IntegrationNotConfigured as e:
                    _handle_integration_error(e)


@app.command()
def ask(question: list[str] = typer.Argument(..., help="A question about your state")):
    """Ask khadang a question, answered from current state.

    Examples:
        khadang ask what did I promise the CTO this week
        khadang ask which delegations are overdue
        khadang ask how much force work this week
    """
    q = ' '.join(question).strip()
    state_snippet = _compact_state_for_prompt(days_ahead=30, days_back=30, full=True)
    prompt = f"""You are khadang, Bahram's chief-of-staff. Answer this question concisely using ONLY the JSON state below. If the answer isn't in the state, say so plainly — do not guess.

Question: {q}

State:
{state_snippet}

Style:
- 1–3 short sentences, or a compact bullet list if a list is asked for.
- Use milestone refs like aptos/1 when relevant.
- No preamble like "Based on the state…". Just answer.
"""
    console.print(f"[dim]asking khadang (~10–30s)…[/dim]")
    try:
        answer = _run_claude_oneshot(prompt)
    except Exception as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    console.print()
    console.print(answer)


def _compact_state_for_prompt(days_ahead: int = 14, days_back: int = 14, full: bool = False) -> str:
    state = dump_state(days_ahead=days_ahead, days_back=days_back)
    if not full:
        for k in ('notes_recent', 'events_upcoming', 'prep_items_pending'):
            state[k] = state.get(k, [])[:5]
    serialized = json.dumps(state, ensure_ascii=False)
    cap = 12000
    return serialized[:cap] + ('…(truncated)' if len(serialized) > cap else '')


def _extract_email(channel: str) -> str | None:
    if not channel:
        return None
    import re
    m = re.search(r'[\w.+-]+@[\w-]+\.[\w.-]+', channel)
    return m.group(0) if m else None


def _split_subject(text: str) -> tuple[str, str]:
    for line in text.splitlines():
        if line.lower().startswith('subject:'):
            return line.split(':', 1)[1].strip(), text.replace(line, '', 1).lstrip()
    return '', text


@app.command(name="gdrive-auth")
def gdrive_auth():
    """One-time Google OAuth consent flow (opens a browser)."""
    from core.integrations import IntegrationNotConfigured, google_drive
    try:
        google_drive.authenticate_interactive()
    except IntegrationNotConfigured as e:
        _handle_integration_error(e)
    console.print("[green]✓ google auth saved[/green]")


@app.command(name="gdrive-find")
def gdrive_find(query: str, limit: int = typer.Option(10, '--limit')):
    """Search Google Drive by filename substring."""
    from core.integrations import IntegrationNotConfigured, google_drive
    try:
        files = google_drive.find_docs(query, limit=limit)
    except IntegrationNotConfigured as e:
        _handle_integration_error(e)
    table = Table(title=f"Drive matches for '{query}'")
    for col in ("Name", "Type", "Modified", "Link"):
        table.add_column(col)
    for f in files:
        table.add_row(
            f.get('name', ''),
            f.get('mimeType', '').split('/')[-1][:20],
            f.get('modifiedTime', '')[:10],
            f.get('webViewLink', '')[:60],
        )
    console.print(table)


@app.command(name="gdrive-doc")
def gdrive_doc(doc_id: str):
    """Print the plain-text content of a Google Doc (by document id)."""
    from core.integrations import IntegrationNotConfigured, google_drive
    try:
        text = google_drive.read_doc_text(doc_id)
    except IntegrationNotConfigured as e:
        _handle_integration_error(e)
    console.print(text)


@app.command(name="report-yesterday")
def report_yesterday(
    blockers: str = typer.Option('', '--blockers', help="Comma-separated"),
    mrs: str = typer.Option('', '--mrs', help="Comma-separated MR links/IDs"),
    plan_today: str = typer.Option('', '--today-plan', help="Override today's plan"),
):
    """Append yesterday's standup row to the daily report sheet."""
    from core.integrations import IntegrationNotConfigured, google_drive

    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    yesterday_done = list(
        Task.objects.filter(status='done', completed_at__date=yesterday).values_list('title', flat=True)
    )
    if plan_today:
        today_lines = [s.strip() for s in plan_today.split(',') if s.strip()]
    else:
        today_lines = list(
            Task.objects.filter(scheduled_for=today).exclude(status__in=['done', 'abandoned'])
            .order_by('-priority').values_list('title', flat=True)
        )
    try:
        google_drive.append_daily_report_row(
            today.isoformat(),
            yesterday_done,
            today_lines,
            [s.strip() for s in blockers.split(',') if s.strip()],
            [s.strip() for s in mrs.split(',') if s.strip()],
        )
    except IntegrationNotConfigured as e:
        _handle_integration_error(e)
    console.print(
        f"[green]daily report appended[/green] "
        f"[dim](yesterday: {len(yesterday_done)} done, today: {len(today_lines)} planned)[/dim]"
    )


@app.command(name="ms365-auth")
def ms365_auth():
    """One-time Microsoft 365 OAuth (device code flow)."""
    from core.integrations import IntegrationNotConfigured, outlook
    try:
        outlook.authenticate_device_code()
    except IntegrationNotConfigured as e:
        _handle_integration_error(e)
    console.print("[green]✓ ms365 auth saved[/green]")


@app.command(name="inbox")
def inbox(
    top: int = typer.Option(15, '--top'),
    unread: bool = typer.Option(False, '--unread'),
    from_addr: str | None = typer.Option(None, '--from'),
):
    """List recent Outlook inbox messages."""
    from core.integrations import IntegrationNotConfigured, outlook
    try:
        if unread:
            messages = outlook.list_unread(top=top)
        else:
            messages = outlook.list_inbox(top=top, from_address=from_addr)
    except IntegrationNotConfigured as e:
        _handle_integration_error(e)
    table = Table(title="Inbox" + (" (unread)" if unread else ""))
    for col in ("When", "From", "Subject", "Preview"):
        table.add_column(col)
    for m in messages:
        sender = m.get('from', {}).get('emailAddress', {}).get('name') or m.get('from', {}).get('emailAddress', {}).get('address', '')
        unread_mark = ' •' if not m.get('isRead', True) else ''
        table.add_row(
            (m.get('receivedDateTime') or '')[:16].replace('T', ' '),
            sender[:25] + unread_mark,
            m.get('subject', '')[:50],
            (m.get('bodyPreview') or '').replace('\n', ' ')[:50],
        )
    console.print(table)


@app.command(name="draft-email")
def draft_email(
    to: str = typer.Argument(..., help="Comma-separated email addresses"),
    subject: str = typer.Option(..., '--subject'),
    body: str = typer.Option(..., '--body'),
    cc: str = typer.Option('', '--cc'),
):
    """Create a draft message in Outlook (does not send)."""
    from core.integrations import IntegrationNotConfigured, outlook
    try:
        draft = outlook.create_draft(
            to=[s.strip() for s in to.split(',') if s.strip()],
            subject=subject, body_text=body,
            cc=[s.strip() for s in cc.split(',') if s.strip()] or None,
        )
    except IntegrationNotConfigured as e:
        _handle_integration_error(e)
    link = draft.get('webLink', '')
    console.print(f"[green]draft created[/green] [dim]{link}[/dim]")


@app.command(name="calendar-sync")
def calendar_sync(days: int = typer.Option(2, '--days', help="Pull events for next N days")):
    """Pull MS365 calendar events into khadang as ad-hoc EventOccurrences."""
    from core.integrations import IntegrationNotConfigured, outlook

    start = timezone.now()
    end = start + timedelta(days=days)
    try:
        events = outlook.list_calendar_events(start.isoformat(), end.isoformat())
    except IntegrationNotConfigured as e:
        _handle_integration_error(e)

    created, updated = 0, 0
    for ev in events:
        start_at = dateparser.parse(ev['start']['dateTime']).replace(tzinfo=None)
        start_at = timezone.make_aware(start_at, timezone.utc).astimezone(timezone.get_current_timezone())
        end_at = dateparser.parse(ev['end']['dateTime']).replace(tzinfo=None)
        end_at = timezone.make_aware(end_at, timezone.utc).astimezone(timezone.get_current_timezone())
        obj, was_created = EventOccurrence.objects.update_or_create(
            title=ev.get('subject', '(no subject)')[:200],
            start_at=start_at,
            defaults={'end_at': end_at, 'notes': ev.get('webLink', '')},
        )
        if was_created:
            created += 1
        else:
            updated += 1
    console.print(
        f"[green]synced[/green] {created} new, {updated} updated "
        f"[dim](window: {days}d)[/dim]"
    )


if __name__ == '__main__':
    app()
