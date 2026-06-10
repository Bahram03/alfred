"""Auto-generate occurrences and prep items for recurring events.

The briefing assumes occurrences and their prep items already exist in the DB
for the day(s) it covers. This module is the gardener that keeps them in sync.
"""

from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.utils import timezone

from core.models import EventOccurrence, PrepItem, RecurringEvent


def is_workday(d: date) -> bool:
    return d.weekday() in set(settings.KHADANG_WORK_WEEK)


def next_workday(start: date) -> date:
    d = start
    for _ in range(14):
        if is_workday(d):
            return d
        d += timedelta(days=1)
    return start


def ensure_occurrences_for_range(start: date, end: date) -> list[EventOccurrence]:
    """Create EventOccurrence rows for any active RecurringEvent that fires in [start, end]."""
    created = []
    tz = timezone.get_current_timezone()

    for event in RecurringEvent.objects.filter(is_active=True):
        wdays = event.weekday_set()
        d = start
        while d <= end:
            if d.weekday() in wdays:
                start_dt = timezone.make_aware(
                    datetime.combine(d, event.start_time), tz
                )
                end_dt = start_dt + timedelta(minutes=event.duration_minutes)
                obj, was_created = EventOccurrence.objects.get_or_create(
                    recurring=event,
                    start_at=start_dt,
                    defaults={'title': event.name, 'end_at': end_dt},
                )
                if was_created:
                    created.append(obj)
                _ensure_prep_items_for(obj)
            d += timedelta(days=1)

    return created


def _ensure_prep_items_for(occurrence: EventOccurrence):
    if not occurrence.recurring:
        return
    for rule in occurrence.recurring.prep_rules.all():
        due = occurrence.start_at - timedelta(minutes=rule.minutes_before)
        PrepItem.objects.get_or_create(
            occurrence=occurrence,
            rule=rule,
            defaults={
                'title': rule.title,
                'due_at': due,
                'is_blocking': rule.is_blocking,
            },
        )


def ensure_today_and_tomorrow():
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)
    return ensure_occurrences_for_range(today, tomorrow)
