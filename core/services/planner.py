"""Score work, build realistic daily plans, and surface accountability gaps."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from core.models import DailyPlan, PlanItem, Task


PRIORITY_SCORE = {'urgent': 80, 'high': 50, 'med': 25, 'low': 5}
IMPACT_SCORE = {'high': 35, 'med': 15, 'low': 0}
DEEP_KINDS = {'deep', 'writing', 'learning'}


@dataclass(frozen=True)
class RankedTask:
    task: Task
    score: int
    rationale: str


def is_workday(day: date) -> bool:
    return day.weekday() in {5, 6, 0, 1, 2}


def next_workday(day: date) -> date:
    candidate = day
    while not is_workday(candidate):
        candidate += timedelta(days=1)
    return candidate


def work_windows(day: date, now: datetime | None = None) -> list[tuple[datetime, datetime]]:
    if not is_workday(day):
        return []

    local_now = timezone.localtime(now) if now else timezone.localtime()
    tz = timezone.get_current_timezone()
    raw_windows = [(time(9), time(10)), (time(10, 15), time(11))]
    raw_windows.append((time(14), time(17)) if day.weekday() == 2 else (time(13, 30), time(17)))

    windows = []
    for start, end in raw_windows:
        start_at = timezone.make_aware(datetime.combine(day, start), tz)
        end_at = timezone.make_aware(datetime.combine(day, end), tz)
        if day == local_now.date() and local_now > start_at:
            rounded_minute = ((local_now.minute + 14) // 15) * 15
            rounded = local_now.replace(second=0, microsecond=0)
            if rounded_minute == 60:
                rounded = rounded.replace(minute=0) + timedelta(hours=1)
            else:
                rounded = rounded.replace(minute=rounded_minute)
            start_at = max(start_at, rounded)
        if start_at < end_at:
            windows.append((start_at, end_at))
    return windows


def rank_open_tasks(day: date) -> list[RankedTask]:
    now = timezone.localtime()
    tasks = list(
        Task.objects.exclude(status__in=['done', 'dropped', 'blocked'])
        .exclude(plan_items__status__in=['planned', 'in_progress'])
        .select_related('goal', 'milestone__project__goal')
        .prefetch_related('labels')
        .distinct()
    )
    ranked = [_rank_task(task, day, now) for task in tasks]
    return sorted(ranked, key=lambda item: (-item.score, item.task.due_at or _far_future(now), item.task.created_at))


def _rank_task(task: Task, day: date, now: datetime) -> RankedTask:
    score = PRIORITY_SCORE[task.priority] + IMPACT_SCORE[task.impact]
    reasons = [f"{task.priority} priority", f"{task.impact} impact"]

    if task.status == 'in_progress':
        score += 100
        reasons.append('already in progress')
    if task.scheduled_for:
        if task.scheduled_for < day:
            score += 70
            reasons.append('carried over')
        elif task.scheduled_for == day:
            score += 35
            reasons.append('committed today')
        else:
            score -= min(50, (task.scheduled_for - day).days * 10)
    if task.due_at:
        due_day = timezone.localtime(task.due_at).date()
        days = (due_day - day).days
        if days < 0:
            score += 160
            reasons.append('overdue')
        elif days == 0:
            score += 120
            reasons.append('due today')
        elif days <= 3:
            score += 70 - days * 10
            reasons.append(f"due in {days}d")

    goal = task.strategic_goal
    if goal and goal.is_active:
        score += goal.weight * 12
        reasons.append(f"serves {goal.title}")
    elif task.priority in ('high', 'urgent'):
        score -= 15
        reasons.append('not tied to a goal')

    if task.milestone and task.milestone.target_at:
        days = (task.milestone.target_at - day).days
        if days < 0:
            score += 90
            reasons.append(f"{task.milestone} overdue")
        elif days <= 7:
            score += max(10, 60 - days * 7)
            reasons.append(f"{task.milestone} due in {days}d")

    return RankedTask(task=task, score=score, rationale=', '.join(reasons))


@transaction.atomic
def create_daily_plan(day: date, capacity_minutes: int = 300) -> DailyPlan:
    if not is_workday(day):
        raise ValueError(f"{day:%A} is a day off. Alfred will not schedule work there.")

    now = timezone.now()
    outstanding = due_checkins(now)
    if outstanding.exists():
        raise ValueError(
            f"Resolve {outstanding.count()} overdue plan check-in(s) before creating another plan."
        )
    plan, _ = DailyPlan.objects.get_or_create(date=day)
    superseded_task_ids = list(
        plan.items.filter(status__in=['planned', 'in_progress']).values_list('task_id', flat=True)
    )
    plan.items.filter(status__in=['planned', 'in_progress']).update(
        status='skipped', status_note='Superseded by a new plan.'
    )
    Task.objects.filter(id__in=superseded_task_ids, status__in=['planned', 'in_progress']).update(
        status='backlog', scheduled_for=None
    )

    windows = work_windows(day, now)
    available = sum(int((end - start).total_seconds() / 60) for start, end in windows)
    if not available:
        raise ValueError(f"No work windows remain on {day}. Plan the next workday instead.")
    capacity = min(capacity_minutes, available)
    ranked = rank_open_tasks(day)
    chosen = _fit_tasks(ranked, windows, capacity)

    for position, (ranked_task, start_at, end_at) in enumerate(chosen, 1):
        PlanItem.objects.create(
            plan=plan,
            task=ranked_task.task,
            position=position,
            start_at=start_at,
            end_at=end_at,
            check_in_at=end_at,
            rationale=ranked_task.rationale[:300],
        )
        ranked_task.task.scheduled_for = day
        ranked_task.task.status = 'planned'
        ranked_task.task.save(update_fields=['scheduled_for', 'status', 'updated_at'])

    plan.capacity_minutes = capacity
    plan.status = 'active'
    plan.activated_at = now
    plan.focus = chosen[0][0].task.title if chosen else 'Protect capacity; no executable work fits.'
    plan.strategy = _strategy_summary(chosen, capacity)
    plan.save()
    return plan


def _fit_tasks(
    ranked: list[RankedTask], windows: list[tuple[datetime, datetime]], capacity: int
) -> list[tuple[RankedTask, datetime, datetime]]:
    remaining = capacity
    unscheduled = list(ranked)
    chosen = []
    for window_start, window_end in windows:
        cursor = window_start
        morning = window_start.hour < 12
        while unscheduled and remaining > 0:
            room = min(remaining, int((window_end - cursor).total_seconds() / 60))
            candidates = [item for item in unscheduled if item.task.estimated_minutes <= room]
            if not candidates:
                break
            candidates.sort(key=lambda item: (
                -(item.score + (20 if (item.task.kind in DEEP_KINDS) == morning else 0)),
                item.task.estimated_minutes,
            ))
            selected = candidates[0]
            end_at = cursor + timedelta(minutes=selected.task.estimated_minutes)
            chosen.append((selected, cursor, end_at))
            unscheduled.remove(selected)
            remaining -= selected.task.estimated_minutes
            cursor = end_at
    return chosen


def due_checkins(now: datetime | None = None):
    now = now or timezone.now()
    return (
        PlanItem.objects.filter(status__in=['planned', 'in_progress'], check_in_at__lte=now)
        .select_related('plan', 'task')
        .order_by('check_in_at')
    )


def planning_recommendations(day: date | None = None) -> list[str]:
    day = day or timezone.localdate()
    recommendations = []
    checkins = list(due_checkins())
    if checkins:
        recommendations.append(
            f"Resolve {len(checkins)} overdue plan check-in(s) before adding or planning more work."
        )

    overdue = Task.objects.exclude(status__in=['done', 'dropped']).filter(due_at__lt=timezone.now()).count()
    if overdue:
        recommendations.append(f"Renegotiate, finish, or drop {overdue} overdue task(s) today.")

    unaligned = Task.objects.filter(priority__in=['high', 'urgent'], goal__isnull=True, milestone__isnull=True).exclude(
        status__in=['done', 'dropped']
    ).count()
    if unaligned:
        recommendations.append(f"Challenge {unaligned} high-priority task(s) that serve no recorded goal or project.")

    if is_workday(day) and not DailyPlan.objects.filter(date=day).exists():
        recommendations.append("Create today's plan before accepting new work.")

    blocked = Task.objects.filter(status='blocked').count()
    if blocked:
        recommendations.append(f"Decide the next unblock action for {blocked} blocked task(s).")
    return recommendations[:5]


def _strategy_summary(chosen, capacity: int) -> str:
    if not chosen:
        return 'No open task fits the remaining work windows. Break large tasks down or replan tomorrow.'
    planned = sum(item.task.estimated_minutes for item, _, _ in chosen)
    projects = []
    for item, _, _ in chosen:
        if item.task.milestone and item.task.milestone.project.code not in projects:
            projects.append(item.task.milestone.project.code)
    scope = f" across {', '.join(projects)}" if projects else ''
    spare = max(0, capacity - planned)
    return f"Planned {planned}m{scope}; protected {spare}m for interruption, recovery, and unplanned work."


def _far_future(now: datetime) -> datetime:
    return now + timedelta(days=3650)
