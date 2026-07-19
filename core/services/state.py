"""Project Alfred's operational state into an agent-friendly JSON payload."""

from datetime import timedelta

from django.utils import timezone

from core.models import DailyPlan, Goal, Label, Milestone, PlanItem, Project, Task
from core.services.brain import brain_state
from core.services.planner import due_checkins, planning_recommendations


def dump_state(days_ahead: int = 30, days_back: int = 7) -> dict:
    now = timezone.localtime()
    horizon_end = now + timedelta(days=days_ahead)
    horizon_start = now - timedelta(days=days_back)
    return {
        'now': now.isoformat(),
        'today': now.date().isoformat(),
        'checkins_due': [_plan_item(item) for item in due_checkins(now)],
        'recommendations': planning_recommendations(now.date()),
        'goals': [_goal(goal) for goal in Goal.objects.filter(is_active=True)],
        'projects': [
            _project(project)
            for project in Project.objects.filter(status__in=['active', 'paused']).select_related('goal')
        ],
        'milestones': [
            _milestone(milestone)
            for milestone in Milestone.objects.exclude(status__in=['done', 'dropped']).select_related('project')
        ],
        'labels': [_label(label) for label in Label.objects.all()],
        'tasks': [
            _task(task)
            for task in Task.objects.exclude(status__in=['done', 'dropped'])
            .select_related('goal', 'milestone__project__goal')
            .prefetch_related('labels')
        ],
        'recently_completed': [
            _task(task)
            for task in Task.objects.filter(completed_at__gte=horizon_start, status='done')
            .select_related('goal', 'milestone__project__goal')
            .prefetch_related('labels')
        ],
        'plans': [
            _plan(plan)
            for plan in DailyPlan.objects.filter(
                date__gte=horizon_start.date(), date__lte=horizon_end.date()
            ).prefetch_related('items__task')
        ],
        'second_brain': brain_state(),
    }


def _goal(goal: Goal) -> dict:
    return {
        'id': goal.id,
        'title': goal.title,
        'body': goal.body,
        'horizon': goal.horizon,
        'weight': goal.weight,
        'due_at': goal.due_at.isoformat() if goal.due_at else None,
    }


def _project(project: Project) -> dict:
    done, total = project.progress()
    return {
        'id': project.id,
        'code': project.code,
        'name': project.name,
        'description': project.description,
        'status': project.status,
        'goal_id': project.goal_id,
        'goal': project.goal.title if project.goal else None,
        'target_finish_at': project.target_finish_at.isoformat() if project.target_finish_at else None,
        'milestones_done': done,
        'milestones_total': total,
    }


def _milestone(milestone: Milestone) -> dict:
    return {
        'id': milestone.id,
        'ref': f"{milestone.project.code}/{milestone.sequence}",
        'name': milestone.name,
        'description': milestone.description,
        'status': milestone.status,
        'target_at': milestone.target_at.isoformat() if milestone.target_at else None,
        'days_until_target': milestone.days_until_target(),
    }


def _label(label: Label) -> dict:
    return {'id': label.id, 'name': label.name, 'description': label.description, 'color': label.color}


def _task(task: Task) -> dict:
    goal = task.strategic_goal
    return {
        'id': task.id,
        'title': task.title,
        'details': task.details,
        'kind': task.kind,
        'priority': task.priority,
        'impact': task.impact,
        'status': task.status,
        'estimated_minutes': task.estimated_minutes,
        'due_at': task.due_at.isoformat() if task.due_at else None,
        'scheduled_for': task.scheduled_for.isoformat() if task.scheduled_for else None,
        'goal_id': goal.id if goal else None,
        'goal': goal.title if goal else None,
        'milestone_ref': f"{task.milestone.project.code}/{task.milestone.sequence}" if task.milestone else None,
        'labels': [label.name for label in task.labels.all()],
    }


def _plan(plan: DailyPlan) -> dict:
    return {
        'id': plan.id,
        'date': plan.date.isoformat(),
        'status': plan.status,
        'capacity_minutes': plan.capacity_minutes,
        'planned_minutes': plan.planned_minutes,
        'focus': plan.focus,
        'strategy': plan.strategy,
        'items': [_plan_item(item) for item in plan.items.all()],
    }


def _plan_item(item: PlanItem) -> dict:
    return {
        'id': item.id,
        'plan_id': item.plan_id,
        'task_id': item.task_id,
        'task': item.task.title,
        'start_at': item.start_at.isoformat(),
        'end_at': item.end_at.isoformat(),
        'check_in_at': item.check_in_at.isoformat(),
        'planned_minutes': item.planned_minutes,
        'status': item.status,
        'rationale': item.rationale,
        'status_note': item.status_note,
    }
