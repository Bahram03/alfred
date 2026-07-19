"""Seed Alfred's stable strategic vocabulary."""

from django.core.management.base import BaseCommand

from core.models import Goal, Label


GOALS = [
    {
        'horizon': 'reputation',
        'title': 'Known for ownership, integrity, easy to work with',
        'weight': 5,
        'body': 'Finish what matters, renegotiate before slipping, and communicate without being chased.',
    },
]

LABELS = [
    {'name': 'force', 'description': 'Unplanned forced work', 'color': 'red'},
    {'name': 'klo', 'description': 'Keep the lights on', 'color': 'yellow'},
    {'name': 'learning', 'description': 'Skill building and exploration', 'color': 'blue'},
    {'name': 'biz', 'description': 'Business and non-technical work', 'color': 'magenta'},
    {'name': 'infra', 'description': 'Infrastructure and operations', 'color': 'cyan'},
    {'name': 'review', 'description': 'Code or design review', 'color': 'green'},
]


class Command(BaseCommand):
    help = 'Seed the reputation goal and task labels.'

    def handle(self, *args, **options):
        for spec in GOALS:
            goal, created = Goal.objects.get_or_create(title=spec['title'], defaults=spec)
            self.stdout.write(self._tag(created, f"Goal: {goal.title}"))
        for spec in LABELS:
            label, created = Label.objects.get_or_create(name=spec['name'], defaults=spec)
            self.stdout.write(self._tag(created, f"Label: {label.name}"))
        self.stdout.write(self.style.SUCCESS('seed complete'))

    def _tag(self, created, label):
        return f"  {'+' if created else '.'} {label}"
