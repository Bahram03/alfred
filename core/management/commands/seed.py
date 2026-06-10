"""Seed Bahram's initial khadang data.

Idempotent: running it twice is safe — it only creates missing rows.
Edit ~/work/khadang/data/seed.yaml to add more later, or use the CLI.
"""

from datetime import time

from django.core.management.base import BaseCommand

from core.models import Goal, Label, Person, PrepRule, RecurringEvent


PEOPLE = [
    {
        'name': 'Bahram',
        'role': 'Senior Backend Engineer',
        'squad': 'Blockchain',
        'channel': 'self',
        'is_self': True,
    },
    {
        'name': 'Amirreza Fathi',
        'role': 'CTO & co-founder',
        'squad': 'Executive',
        'channel': 'Teams',
    },
    {
        'name': 'Mohsen Rahnemaei',
        'role': 'Technical Product Manager',
        'squad': 'Blockchain',
        'channel': 'Teams',
    },
    {
        'name': 'Amin Najjari',
        'role': 'L3 Developer',
        'squad': 'Blockchain',
        'channel': 'Teams',
        'notes': 'Frequent collaborator — pair on most non-trivial work.',
    },
    {
        'name': 'Hassan Farahani',
        'role': 'Co-founder & Head of Infrastructure',
        'squad': 'Infrastructure',
        'channel': 'Teams',
    },
]


WORK_WEEK = '5,6,0,1,2'
EARLY_WEEK = '5,6,0,1'

EVENTS = [
    {
        'name': 'Daily standup',
        'weekdays': WORK_WEEK,
        'start_time': time(10, 0),
        'duration_minutes': 15,
        'importance': 4,
        'description': 'Squad daily — share yesterday/today/blockers.',
        'prep_rules': [
            {
                'title': 'Daily report sheet updated (yesterday/today)',
                'minutes_before': 30,
                'is_blocking': True,
            },
        ],
    },
    {
        'name': 'Architecture & Deploy meeting',
        'weekdays': EARLY_WEEK,
        'start_time': time(11, 0),
        'duration_minutes': 60,
        'importance': 5,
        'description': 'Daily architecture review and deploy gate. Every MR shipping today must be tested, reviewed, and GitLab-approved.',
        'prep_rules': [
            {
                'title': 'All MRs targeted for deploy are GitLab-approved',
                'minutes_before': 60,
                'is_blocking': True,
                'description': 'No tech-lead exceptions — even your own MRs need a second reviewer + approval.',
            },
            {
                'title': 'All MRs targeted for deploy have green CI / tests',
                'minutes_before': 60,
                'is_blocking': True,
            },
            {
                'title': 'Architecture proposals: doc shared in advance',
                'minutes_before': 120,
                'is_blocking': False,
            },
            {
                'title': 'Questions/discussion points drafted',
                'minutes_before': 30,
                'is_blocking': False,
            },
        ],
    },
    {
        'name': 'Weekly retro',
        'weekdays': '2',
        'start_time': time(11, 0),
        'duration_minutes': 60,
        'importance': 4,
        'description': 'Wednesday squad retrospective.',
        'prep_rules': [
            {
                'title': 'Retro points collected (what worked / didn’t / try next)',
                'minutes_before': 60,
                'is_blocking': True,
            },
        ],
    },
    {
        'name': 'Architecture (Wed afternoon)',
        'weekdays': '2',
        'start_time': time(13, 0),
        'duration_minutes': 60,
        'importance': 5,
        'description': 'Wednesday architecture review.',
        'prep_rules': [
            {
                'title': 'Architecture doc finalized & shared',
                'minutes_before': 24 * 60,
                'is_blocking': True,
            },
            {
                'title': 'Questions / decisions list ready',
                'minutes_before': 60,
                'is_blocking': True,
            },
        ],
    },
]


GOALS = [
    {
        'horizon': 'reputation',
        'title': 'Known for ownership, integrity, easy to work with',
        'body': (
            'Reputation north star. Every commitment kept or visibly renegotiated. '
            'No one waits on me without me proactively updating them. '
            'Reviews on others’ code happen on time, with care.'
        ),
    },
]


LABELS = [
    {'name': 'force', 'description': 'Unplanned forced work — incidents, urgent fixes', 'color': 'red'},
    {'name': 'klo',   'description': 'Keep the lights on — operational maintenance',     'color': 'yellow'},
    {'name': 'learning', 'description': 'Skill / exploration / R&D',                     'color': 'blue'},
    {'name': 'biz',   'description': 'Business / non-technical work',                    'color': 'magenta'},
    {'name': 'infra', 'description': 'Infrastructure / DevOps work',                     'color': 'cyan'},
    {'name': 'review', 'description': 'Code review or design review for others',         'color': 'green'},
]


class Command(BaseCommand):
    help = 'Seed Bahram\'s khadang with people, recurring events, and reputation goal.'

    def handle(self, *args, **opts):
        for spec in PEOPLE:
            obj, created = Person.objects.get_or_create(
                name=spec['name'],
                defaults={k: v for k, v in spec.items() if k != 'name'},
            )
            self.stdout.write(self._tag(created, f"Person: {obj.name}"))

        for spec in EVENTS:
            rules = spec.pop('prep_rules', [])
            obj, created = RecurringEvent.objects.get_or_create(
                name=spec['name'],
                defaults=spec,
            )
            self.stdout.write(self._tag(created, f"Event:  {obj.name}"))
            for rule in rules:
                _, rcreated = PrepRule.objects.get_or_create(
                    event=obj,
                    title=rule['title'],
                    defaults=rule,
                )
                self.stdout.write(self._tag(rcreated, f"  Prep: {rule['title']}"))

        for spec in GOALS:
            obj, created = Goal.objects.get_or_create(
                title=spec['title'],
                defaults=spec,
            )
            self.stdout.write(self._tag(created, f"Goal:   {obj.title}"))

        for spec in LABELS:
            obj, created = Label.objects.get_or_create(
                name=spec['name'], defaults=spec,
            )
            self.stdout.write(self._tag(created, f"Label:  {obj.name}"))

        self.stdout.write(self.style.SUCCESS('seed complete'))

    def _tag(self, created, label):
        return f"  {'+' if created else '·'} {label}"
