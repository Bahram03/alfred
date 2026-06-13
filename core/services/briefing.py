"""Build the morning briefing — the structured snapshot of what matters now.

The briefing is a plain dict so it can be:
  - rendered to the terminal by the CLI (Rich)
  - dumped to JSON for Claude Code to read as state
  - fed into a Markdown report
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from django.utils import timezone

from core.models import (
    Commitment,
    Delegation,
    EventOccurrence,
    Goal,
    Milestone,
    PrepItem,
    ReviewRequest,
    Task,
)
from core.services.scheduler import ensure_today_and_tomorrow, is_workday


URGENCY_WEIGHT = {'urgent': 4, 'high': 3, 'med': 2, 'low': 1}
PRIORITY_WEIGHT = {'urgent': 4, 'high': 3, 'med': 2, 'low': 1}

DAY_HEAVY_MINUTES = 360
DAY_OVERLOAD_MINUTES = 480


@dataclass
class Briefing:
    now: datetime
    is_workday: bool
    weekday: str
    do_now: list[dict] = field(default_factory=list)
    today_schedule: list[dict] = field(default_factory=list)
    at_risk: list[dict] = field(default_factory=list)
    waiting_on: list[dict] = field(default_factory=list)
    reviews: list[dict] = field(default_factory=list)
    deep_work_blocks: list[dict] = field(default_factory=list)
    review_windows: list[dict] = field(default_factory=list)
    commitments_open: list[dict] = field(default_factory=list)
    milestones_near: list[dict] = field(default_factory=list)
    goals: list[dict] = field(default_factory=list)
    week_schedule: list[dict] = field(default_factory=list)
    unscheduled_open_tasks: int = 0
    suggestion: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            'now': self.now.isoformat(),
            'is_workday': self.is_workday,
            'weekday': self.weekday,
            'do_now': self.do_now,
            'today_schedule': self.today_schedule,
            'at_risk': self.at_risk,
            'waiting_on': self.waiting_on,
            'reviews': self.reviews,
            'deep_work_blocks': self.deep_work_blocks,
            'review_windows': self.review_windows,
            'commitments_open': self.commitments_open,
            'milestones_near': self.milestones_near,
            'goals': self.goals,
            'week_schedule': self.week_schedule,
            'unscheduled_open_tasks': self.unscheduled_open_tasks,
            'suggestion': self.suggestion,
        }


def build_briefing() -> Briefing:
    ensure_today_and_tomorrow()

    now = timezone.localtime()
    today = now.date()
    end_of_day = now.replace(hour=23, minute=59, second=59, microsecond=0)
    soon = now + timedelta(hours=1)

    workday = is_workday(today)
    b = Briefing(now=now, is_workday=workday, weekday=now.strftime('%A'))

    occurrences = list(
        EventOccurrence.objects.filter(
            start_at__date=today, status='scheduled'
        ).select_related('recurring').order_by('start_at')
    )
    b.today_schedule = [_render_occurrence(o, now) for o in occurrences]

    prep_pending = list(
        PrepItem.objects.filter(
            status='pending',
            occurrence__start_at__date__gte=today,
            occurrence__start_at__lte=end_of_day + timedelta(days=1),
        ).select_related('occurrence', 'occurrence__recurring').order_by('due_at')
    )

    for item in prep_pending:
        if item.due_at <= now and item.is_blocking:
            b.at_risk.append({
                'kind': 'prep_overdue',
                'title': item.title,
                'event': item.occurrence.title,
                'due_at': item.due_at.isoformat(),
                'minutes_overdue': int((now - item.due_at).total_seconds() / 60),
            })
        elif item.due_at <= soon:
            b.do_now.append({
                'kind': 'prep',
                'title': item.title,
                'event': item.occurrence.title,
                'due_in_min': int((item.due_at - now).total_seconds() / 60),
            })

    tasks_today = list(
        Task.objects.filter(
            status__in=['today', 'in_progress', 'backlog'],
        ).filter(
            scheduled_for=today,
        ).prefetch_related('labels').select_related('milestone__project')
        .order_by('-priority', 'due_at')
    )
    for t in tasks_today:
        milestone_ref = (
            f"{t.milestone.project.code}/{t.milestone.sequence}" if t.milestone else None
        )
        entry = {
            'kind': 'task',
            'id': t.id,
            'title': t.title,
            'task_kind': t.get_kind_display(),
            'priority': t.priority,
            'estimated_min': t.estimated_minutes,
            'status': t.status,
            'milestone_ref': milestone_ref,
            'labels': [l.name for l in t.labels.all()],
        }
        if t.status == 'in_progress':
            b.do_now.append(entry)
        elif t.priority in ('urgent', 'high'):
            b.do_now.append(entry)
        else:
            b.today_schedule.append(entry)

    commitments = list(
        Commitment.objects.filter(status='open').select_related('to_person')
    )
    for c in commitments:
        item = {
            'kind': 'commitment',
            'id': c.id,
            'title': c.title,
            'to': c.to_person.name,
            'due_at': c.due_at.isoformat() if c.due_at else None,
            'stakes': c.stakes,
        }
        b.commitments_open.append(item)
        if c.due_at and c.due_at <= now + timedelta(days=1):
            if not c.tasks.filter(status__in=['in_progress', 'today']).exists():
                b.at_risk.append({
                    'kind': 'commitment_due',
                    'title': c.title,
                    'to': c.to_person.name,
                    'due_at': c.due_at.isoformat(),
                    'stakes': c.stakes,
                })

    delegations = list(
        Delegation.objects.filter(
            status__in=['open', 'in_progress', 'blocked']
        ).select_related('to_person')
    )
    for d in delegations:
        if d.needs_check_in():
            b.waiting_on.append({
                'kind': 'delegation',
                'id': d.id,
                'title': d.title,
                'to': d.to_person.name,
                'days_since_check_in': d.days_since_check_in(),
                'status': d.status,
                'due_at': d.due_at.isoformat() if d.due_at else None,
            })

    reviews = list(
        ReviewRequest.objects.filter(status__in=['pending', 'in_progress'])
        .select_related('author')
    )
    reviews.sort(
        key=lambda r: (-URGENCY_WEIGHT.get(r.urgency, 0), r.needed_by or now + timedelta(days=999))
    )
    for r in reviews:
        entry = {
            'kind': 'review',
            'id': r.id,
            'title': r.title,
            'author': r.author.name,
            'urgency': r.urgency,
            'estimated_min': r.estimated_minutes,
            'needed_by': r.needed_by.isoformat() if r.needed_by else None,
            'mr_url': r.mr_url,
            'aging_days': (now - r.requested_at).days,
        }
        b.reviews.append(entry)
        if r.urgency == 'urgent' or (r.needed_by and r.needed_by <= now + timedelta(hours=4)):
            b.do_now.append(entry)

    b.deep_work_blocks, b.review_windows = _compute_time_blocks(now, occurrences)

    near_horizon = (now + timedelta(days=30)).date()
    near_milestones = list(
        Milestone.objects.exclude(status__in=['done', 'dropped'])
        .filter(target_at__lte=near_horizon)
        .select_related('project').order_by('target_at')[:5]
    )
    for m in near_milestones:
        days = m.days_until_target()
        b.milestones_near.append({
            'ref': f"{m.project.code}/{m.sequence}",
            'project': m.project.name,
            'name': m.name,
            'target_at': m.target_at.isoformat() if m.target_at else None,
            'days_until_target': days,
            'is_overdue': days is not None and days < 0,
            'is_at_risk': m.status == 'at_risk' or (days is not None and 0 <= days <= 3),
        })

    b.goals = [
        {'horizon': g.get_horizon_display(), 'title': g.title, 'body': g.body}
        for g in Goal.objects.filter(is_active=True)
    ]

    b.week_schedule = build_week_schedule(today)
    b.unscheduled_open_tasks = Task.objects.exclude(
        status__in=['done', 'abandoned']
    ).filter(scheduled_for__isnull=True).count()

    b.suggestion = _compose_suggestion(b)

    return b


def current_work_week_dates(today: date) -> list[date]:
    """Sat→Wed of the current work week. If today is Thu/Fri, return next week."""
    w = today.weekday()
    if w == 5:
        start = today
    elif w == 6:
        start = today - timedelta(days=1)
    elif w in (0, 1, 2):
        start = today - timedelta(days=2 + w)
    elif w == 3:
        start = today + timedelta(days=2)
    else:
        start = today + timedelta(days=1)
    return [start + timedelta(days=i) for i in range(5)]


def build_week_schedule(today: date) -> list[dict]:
    week_dates = current_work_week_dates(today)
    tasks = list(
        Task.objects.filter(scheduled_for__in=week_dates)
        .exclude(status__in=['done', 'abandoned'])
        .prefetch_related('labels').select_related('milestone__project')
        .order_by('scheduled_for', '-priority', 'created_at')
    )
    by_day: dict[date, list[Task]] = defaultdict(list)
    for t in tasks:
        by_day[t.scheduled_for].append(t)

    schedule = []
    for d in week_dates:
        day_tasks = by_day.get(d, [])
        total = sum(t.estimated_minutes or 0 for t in day_tasks)
        schedule.append({
            'date': d.isoformat(),
            'weekday': d.strftime('%a'),
            'is_today': d == today,
            'is_past': d < today,
            'task_count': len(day_tasks),
            'total_minutes': total,
            'is_heavy': total > DAY_HEAVY_MINUTES,
            'is_overload': total > DAY_OVERLOAD_MINUTES,
            'tasks': [_week_task(t) for t in day_tasks],
        })
    return schedule


def _week_task(t: Task) -> dict:
    milestone_ref = (
        f"{t.milestone.project.code}/{t.milestone.sequence}" if t.milestone else None
    )
    return {
        'id': t.id,
        'title': t.title,
        'kind': t.kind,
        'priority': t.priority,
        'status': t.status,
        'estimated_min': t.estimated_minutes,
        'milestone_ref': milestone_ref,
        'labels': [l.name for l in t.labels.all()],
    }


def _render_occurrence(o: EventOccurrence, now: datetime) -> dict:
    prep_pending = o.prep_items.filter(status='pending').count()
    prep_total = o.prep_items.count()
    return {
        'kind': 'meeting',
        'title': o.title,
        'start_at': o.start_at.isoformat(),
        'end_at': o.end_at.isoformat(),
        'starts_in_min': int((o.start_at - now).total_seconds() / 60),
        'prep_done': prep_total - prep_pending,
        'prep_total': prep_total,
    }


def _compute_time_blocks(now: datetime, occurrences: list[EventOccurrence]) -> tuple[list, list]:
    """Carve the workday into deep-work mornings and review-afternoon windows.

    Default rule (matches Bahram's preference):
      - 09:00 to first morning meeting        -> deep work
      - After daily (10:15) to 11:00          -> quick reviews
      - After lunch (13:30) to 17:00          -> mixed reviews + deep
    """
    today = now.date()
    deep, review = [], []

    def at(h, m):
        return now.replace(hour=h, minute=m, second=0, microsecond=0)

    meeting_times = [(o.start_at, o.end_at) for o in occurrences]

    morning_start = at(9, 0)
    morning_end = at(10, 0)
    if not any(s <= morning_end and e >= morning_start for s, e in meeting_times):
        if morning_end > now:
            deep.append({'label': 'Morning deep work', 'start': morning_start.isoformat(), 'end': morning_end.isoformat()})

    after_daily = at(10, 15)
    pre_arch = at(11, 0)
    if pre_arch > now:
        review.append({'label': 'Post-daily review window', 'start': after_daily.isoformat(), 'end': pre_arch.isoformat()})

    afternoon_start = at(13, 30)
    afternoon_end = at(17, 0)
    if afternoon_end > now:
        review.append({'label': 'Afternoon review block', 'start': afternoon_start.isoformat(), 'end': afternoon_end.isoformat()})

    return deep, review


def _compose_suggestion(b: Briefing) -> str:
    if not b.is_workday:
        return f"{b.weekday} — day off."

    if b.at_risk:
        return f"Fix at-risk: {_short(b.at_risk[0]['title'])}"

    if b.do_now:
        return f"Start: {_short(b.do_now[0].get('title', ''))}"

    urgent_reviews = [r for r in b.reviews if r['urgency'] in ('urgent', 'high')]
    if urgent_reviews:
        r = urgent_reviews[0]
        return f"Review {_short(r['title'])} ({r['author']})"

    return "Clear runway — pick the next deep-work item."


def _short(text: str, width: int = 60) -> str:
    text = (text or '').strip().replace('\n', ' ')
    return text if len(text) <= width else text[: width - 1] + '…'
