"""Dump everything khadang knows about Bahram's world.

The dump is the canonical "state" Claude Code reads when invoked through a khadang
skill — it lets Claude reason over the data without the harness needing tool access
to Django. Output is JSON-safe.
"""

from datetime import datetime, timedelta

from django.utils import timezone

from core.models import (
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
    ReviewRequest,
    Task,
)
from core.services.briefing import build_week_schedule


def dump_state(days_ahead: int = 7, days_back: int = 7) -> dict:
    now = timezone.localtime()
    horizon_start = now - timedelta(days=days_back)
    horizon_end = now + timedelta(days=days_ahead)

    return {
        'now': now.isoformat(),
        'today': now.date().isoformat(),
        'people': [_person(p) for p in Person.objects.filter(is_active=True)],
        'goals': [_goal(g) for g in Goal.objects.filter(is_active=True)],
        'projects_open': [
            _project(p) for p in Project.objects.filter(status__in=['active', 'paused'])
            .select_related('owner', 'tech_lead')
        ],
        'milestones_open': [
            _milestone(m) for m in Milestone.objects.exclude(status__in=['done', 'dropped'])
            .select_related('project')
        ],
        'labels': [_label(l) for l in Label.objects.all()],
        'tasks_open': [
            _task(t) for t in Task.objects.exclude(status__in=['done', 'abandoned'])
            .prefetch_related('labels').select_related('milestone__project')
        ],
        'commitments_open': [
            _commitment(c)
            for c in Commitment.objects.filter(status='open').select_related('to_person')
        ],
        'delegations_active': [
            _delegation(d)
            for d in Delegation.objects.filter(
                status__in=['open', 'in_progress', 'blocked']
            ).select_related('to_person')
        ],
        'reviews_pending': [
            _review(r)
            for r in ReviewRequest.objects.filter(
                status__in=['pending', 'in_progress']
            ).select_related('author')
        ],
        'events_upcoming': [
            _occurrence(o)
            for o in EventOccurrence.objects.filter(
                start_at__gte=now, start_at__lte=horizon_end
            ).select_related('recurring')
        ],
        'prep_items_pending': [
            _prep_item(p)
            for p in PrepItem.objects.filter(
                status='pending',
                occurrence__start_at__gte=now - timedelta(days=1),
                occurrence__start_at__lte=horizon_end,
            ).select_related('occurrence')
        ],
        'notes_recent': [
            _note(n)
            for n in Note.objects.filter(created_at__gte=horizon_start).select_related(
                'related_person'
            )[:50]
        ],
        'week_schedule': build_week_schedule(now.date()),
        'tasks_unscheduled_count': Task.objects.exclude(
            status__in=['done', 'abandoned']
        ).filter(scheduled_for__isnull=True).count(),
    }


def _person(p):
    return {
        'id': p.id,
        'name': p.name,
        'role': p.role,
        'squad': p.squad,
        'channel': p.channel,
        'is_self': p.is_self,
    }


def _goal(g):
    return {
        'id': g.id,
        'horizon': g.horizon,
        'title': g.title,
        'body': g.body,
        'due_at': g.due_at.isoformat() if g.due_at else None,
    }


def _task(t):
    milestone_ref = (
        f"{t.milestone.project.code}/{t.milestone.sequence}" if t.milestone else None
    )
    return {
        'id': t.id,
        'title': t.title,
        'kind': t.kind,
        'priority': t.priority,
        'status': t.status,
        'estimated_minutes': t.estimated_minutes,
        'due_at': t.due_at.isoformat() if t.due_at else None,
        'scheduled_for': t.scheduled_for.isoformat() if t.scheduled_for else None,
        'commitment_id': t.related_commitment_id,
        'occurrence_id': t.related_occurrence_id,
        'milestone_ref': milestone_ref,
        'milestone_id': t.milestone_id,
        'labels': [l.name for l in t.labels.all()],
    }


def _project(p):
    done, total = p.progress()
    return {
        'id': p.id,
        'code': p.code,
        'name': p.name,
        'description': p.description,
        'owner': p.owner.name,
        'tech_lead': p.tech_lead.name,
        'status': p.status,
        'target_finish_at': p.target_finish_at.isoformat() if p.target_finish_at else None,
        'milestones_done': done,
        'milestones_total': total,
    }


def _milestone(m):
    return {
        'id': m.id,
        'ref': f"{m.project.code}/{m.sequence}",
        'project_code': m.project.code,
        'sequence': m.sequence,
        'name': m.name,
        'description': m.description,
        'target_at': m.target_at.isoformat() if m.target_at else None,
        'days_until_target': m.days_until_target(),
        'status': m.status,
    }


def _label(l):
    return {'id': l.id, 'name': l.name, 'description': l.description, 'color': l.color}


def _commitment(c):
    return {
        'id': c.id,
        'title': c.title,
        'to': c.to_person.name,
        'to_id': c.to_person_id,
        'due_at': c.due_at.isoformat() if c.due_at else None,
        'stakes': c.stakes,
        'source': c.source,
    }


def _delegation(d):
    return {
        'id': d.id,
        'title': d.title,
        'to': d.to_person.name,
        'to_id': d.to_person_id,
        'status': d.status,
        'due_at': d.due_at.isoformat() if d.due_at else None,
        'last_check_in_at': d.last_check_in_at.isoformat() if d.last_check_in_at else None,
        'check_in_every_days': d.check_in_every_days,
        'days_since_check_in': d.days_since_check_in(),
    }


def _review(r):
    return {
        'id': r.id,
        'title': r.title,
        'author': r.author.name,
        'author_id': r.author_id,
        'mr_url': r.mr_url,
        'urgency': r.urgency,
        'estimated_minutes': r.estimated_minutes,
        'needed_by': r.needed_by.isoformat() if r.needed_by else None,
        'status': r.status,
        'requested_at': r.requested_at.isoformat(),
    }


def _occurrence(o):
    return {
        'id': o.id,
        'title': o.title,
        'start_at': o.start_at.isoformat(),
        'end_at': o.end_at.isoformat(),
        'recurring': o.recurring.name if o.recurring else None,
        'status': o.status,
    }


def _prep_item(p):
    return {
        'id': p.id,
        'title': p.title,
        'occurrence_id': p.occurrence_id,
        'occurrence_title': p.occurrence.title,
        'due_at': p.due_at.isoformat(),
        'is_blocking': p.is_blocking,
    }


def _note(n):
    return {
        'id': n.id,
        'title': n.title,
        'body': n.body,
        'tags': n.tags,
        'related_person': n.related_person.name if n.related_person else None,
        'created_at': n.created_at.isoformat(),
    }
