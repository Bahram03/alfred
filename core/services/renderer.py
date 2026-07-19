"""Render the accountability-first daily briefing."""

from datetime import datetime

from django.utils import timezone
from rich.console import Console

from core.models import DailyPlan, Milestone, Task
from core.services.planner import due_checkins, planning_recommendations


def render_briefing(console: Console | None = None) -> None:
    console = console or Console()
    now = timezone.localtime()
    checkins = list(due_checkins(now))
    plan = DailyPlan.objects.filter(date=now.date()).prefetch_related('items__task').first()
    recommendations = planning_recommendations(now.date())

    console.print(
        f"[bold magenta]alfred[/bold magenta] | {now:%a %d %b | %H:%M}  "
        f"[dim]{len(checkins)} check-ins due | {Task.objects.filter(status='blocked').count()} blocked[/dim]"
    )

    if checkins:
        console.print("\n[bold red]UPDATE REQUIRED[/bold red]")
        for item in checkins[:5]:
            console.print(
                f"  [red]#{item.id}[/red] {_time(item.start_at)}-{_time(item.end_at)} "
                f"{item.task.title} [dim]({item.status})[/dim]"
            )
        console.print("  [bold]Report done, working, blocked, or slipped before replanning.[/bold]")

    if plan:
        heading = 'TODAY' if plan.status == 'active' else 'PLAN CLOSED'
        console.print(f"\n[bold cyan]{heading} | {plan.planned_minutes}/{plan.capacity_minutes}m[/bold cyan]")
        console.print(f"  [bold]Focus:[/bold] {plan.focus}")
        for item in [candidate for candidate in plan.items.all() if candidate.status != 'skipped'][:8]:
            line = f"{_time(item.start_at)}-{_time(item.end_at)} #{item.id} {item.task.title} ({item.status})"
            console.print(f"  [dim]{line}[/dim]" if item.status in ('done', 'slipped') else f"  {line}")
        console.print(f"  [dim]{plan.strategy}[/dim]")
    else:
        console.print("\n[bold yellow]NO ACTIVE PLAN[/bold yellow]  Run `alfred plan-day`.")

    risks = list(
        Milestone.objects.exclude(status__in=['done', 'dropped'])
        .filter(target_at__lte=now.date()).select_related('project')[:5]
    )
    overdue = list(
        Task.objects.exclude(status__in=['done', 'dropped']).filter(due_at__lt=now).order_by('due_at')[:5]
    )
    if risks or overdue:
        console.print("\n[bold yellow]AT RISK[/bold yellow]")
        for task in overdue:
            console.print(f"  [red]task #{task.id} overdue[/red] {task.title}")
        for milestone in risks:
            console.print(f"  [yellow]{milestone.project.code}/{milestone.sequence}[/yellow] {milestone.name}")

    if recommendations:
        console.print("\n[bold magenta]STRATEGIST[/bold magenta]")
        for recommendation in recommendations[:3]:
            console.print(f"  - {recommendation}")


def _time(value: datetime) -> str:
    return timezone.localtime(value).strftime('%H:%M')
