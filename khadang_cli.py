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
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import django
import typer
from dateutil import parser as dateparser
from rich.console import Console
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
    Note,
    Person,
    PrepItem,
    RecurringEvent,
    ReviewRequest,
    Task,
)
from core.services.briefing import build_briefing  # noqa: E402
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
    )
    console.print(f"[green]task #{t.id} added:[/green] {t.title}")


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


@app.command()
def commit(
    title: str = typer.Argument(...),
    to: str = typer.Option(..., '--to'),
    by: str | None = typer.Option(None, '--by'),
    stakes: str = typer.Option('', '--stakes'),
    source: str = typer.Option('', '--source'),
    details: str = typer.Option('', '--details'),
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


if __name__ == '__main__':
    app()
