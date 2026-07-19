"""The compact operational model behind Alfred's planning loop."""

from datetime import timedelta

from django.db import models
from django.utils import timezone


class Goal(models.Model):
    HORIZON_CHOICES = [
        ('week', 'This Week'),
        ('month', 'This Month'),
        ('quarter', '3 Months'),
        ('half', '6 Months'),
        ('year', '1 Year'),
        ('reputation', 'Reputation (always-on)'),
    ]

    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    horizon = models.CharField(max_length=20, choices=HORIZON_CHOICES)
    weight = models.PositiveSmallIntegerField(default=3, help_text='1=useful, 5=north star')
    is_active = models.BooleanField(default=True)
    due_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-weight', 'due_at', '-created_at']

    def __str__(self):
        return f"[{self.get_horizon_display()}] {self.title}"


class Project(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('done', 'Done'),
        ('dropped', 'Dropped'),
    ]

    name = models.CharField(max_length=200)
    code = models.SlugField(
        max_length=40, unique=True,
        help_text="Short slug for CLI reference, e.g. 'aptos', 'wallet-redesign'",
    )
    description = models.TextField(blank=True)
    goal = models.ForeignKey(
        Goal, on_delete=models.SET_NULL, null=True, blank=True, related_name='projects'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    started_at = models.DateField(null=True, blank=True)
    target_finish_at = models.DateField(null=True, blank=True)
    finished_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['status', 'target_finish_at', '-created_at']
        indexes = [models.Index(fields=['status'])]

    def __str__(self):
        return f"{self.code} - {self.name}"

    def open_milestones(self):
        return self.milestones.exclude(status__in=['done', 'dropped'])

    def progress(self):
        total = self.milestones.count()
        done = self.milestones.filter(status='done').count()
        return done, total


class Milestone(models.Model):
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('at_risk', 'At Risk'),
        ('done', 'Done'),
        ('dropped', 'Dropped'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='milestones')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    sequence = models.PositiveSmallIntegerField(default=1, help_text='Order within project (1 = first)')
    target_at = models.DateField(
        null=True, blank=True, help_text='Committed deadline shared with tech lead'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    completed_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['project', 'sequence', 'target_at']
        indexes = [models.Index(fields=['target_at'])]

    def __str__(self):
        return f"{self.project.code}/{self.sequence}: {self.name}"

    def days_until_target(self):
        if not self.target_at:
            return None
        return (self.target_at - timezone.localdate()).days


class Label(models.Model):
    name = models.SlugField(max_length=40, unique=True)
    description = models.CharField(max_length=200, blank=True)
    color = models.CharField(
        max_length=20, default='cyan',
        help_text='Rich color for the renderer (e.g. red, yellow, cyan, magenta)',
    )

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class BrainCapture(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField()
    topic = models.SlugField(max_length=60, default='inbox')
    source = models.CharField(max_length=200, default='Alfred conversation capture')
    collected_on = models.DateField(default=timezone.localdate)
    raw_path = models.CharField(max_length=500, blank=True)
    exported_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return self.title


class Task(models.Model):
    STATUS_CHOICES = [
        ('backlog', 'Backlog'),
        ('planned', 'Planned'),
        ('in_progress', 'In progress'),
        ('blocked', 'Blocked'),
        ('done', 'Done'),
        ('dropped', 'Dropped'),
    ]
    KIND_CHOICES = [
        ('deep', 'Deep work'),
        ('review', 'Review'),
        ('admin', 'Admin'),
        ('prep', 'Preparation'),
        ('followup', 'Follow-up'),
        ('writing', 'Writing'),
        ('learning', 'Learning'),
    ]
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('med', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]
    IMPACT_CHOICES = [
        ('low', 'Low'),
        ('med', 'Medium'),
        ('high', 'High'),
    ]

    title = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default='deep')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='med')
    impact = models.CharField(max_length=20, choices=IMPACT_CHOICES, default='med')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='backlog')
    estimated_minutes = models.PositiveIntegerField(default=30)
    due_at = models.DateTimeField(null=True, blank=True)
    scheduled_for = models.DateField(null=True, blank=True)
    goal = models.ForeignKey(
        Goal, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks'
    )
    milestone = models.ForeignKey(
        Milestone, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks'
    )
    labels = models.ManyToManyField(Label, blank=True, related_name='tasks')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['scheduled_for', '-priority', 'due_at', 'created_at']
        indexes = [models.Index(fields=['status', 'scheduled_for'], name='core_task_status_sched_idx')]

    def __str__(self):
        return self.title

    @property
    def strategic_goal(self):
        if self.goal:
            return self.goal
        if self.milestone and self.milestone.project.goal:
            return self.milestone.project.goal
        return None

    def close(self, status: str):
        if status not in ('done', 'dropped'):
            raise ValueError('Task can only close as done or dropped.')
        now = timezone.now()
        plan_ids = list(
            self.plan_items.filter(status__in=['planned', 'in_progress', 'blocked']).values_list('plan_id', flat=True)
        )
        item_status = 'done' if status == 'done' else 'skipped'
        self.plan_items.filter(status__in=['planned', 'in_progress', 'blocked']).update(
            status=item_status,
            status_note='Task completed directly.' if status == 'done' else 'Task dropped.',
            completed_at=now if status == 'done' else None,
        )
        self.status = status
        self.scheduled_for = None if status == 'dropped' else self.scheduled_for
        self.completed_at = now if status == 'done' else None
        self.save()
        for plan in DailyPlan.objects.filter(id__in=plan_ids):
            if not plan.items.filter(status__in=['planned', 'in_progress']).exists():
                plan.status = 'closed'
                plan.closed_at = now
                plan.save()


class DailyPlan(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('closed', 'Closed'),
    ]

    date = models.DateField(unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    capacity_minutes = models.PositiveIntegerField(default=300)
    focus = models.CharField(max_length=240, blank=True)
    strategy = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.date}: {self.focus or self.status}"

    @property
    def planned_minutes(self):
        cached = getattr(self, '_prefetched_objects_cache', {}).get('items')
        items = cached if cached is not None else self.items.all()
        return sum(item.planned_minutes for item in items if item.status != 'skipped')


class PlanItem(models.Model):
    STATUS_CHOICES = [
        ('planned', 'Planned'),
        ('in_progress', 'In progress'),
        ('done', 'Done'),
        ('blocked', 'Blocked'),
        ('slipped', 'Slipped'),
        ('skipped', 'Skipped'),
    ]

    plan = models.ForeignKey(DailyPlan, on_delete=models.CASCADE, related_name='items')
    task = models.ForeignKey(Task, on_delete=models.PROTECT, related_name='plan_items')
    position = models.PositiveSmallIntegerField()
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    check_in_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='planned')
    rationale = models.CharField(max_length=300, blank=True)
    status_note = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['start_at', 'position']
        indexes = [models.Index(fields=['status', 'check_in_at'], name='core_planit_status_check_idx')]

    def __str__(self):
        return f"{self.start_at:%H:%M} {self.task.title}"

    @property
    def planned_minutes(self):
        return int((self.end_at - self.start_at).total_seconds() / 60)

    def needs_check_in(self, now=None):
        now = now or timezone.now()
        return self.status in ('planned', 'in_progress') and self.check_in_at <= now

    def report(self, status: str, note: str = '', rescheduled_for=None):
        if self.status in ('done', 'slipped', 'skipped'):
            raise ValueError(f"Plan item is already {self.status} and cannot be updated again.")
        now = timezone.now()
        if status == 'done':
            self.status = 'done'
            self.completed_at = now
            self.task.status = 'done'
            self.task.completed_at = now
        elif status == 'working':
            self.status = 'in_progress'
            self.check_in_at = now + timedelta(minutes=45)
            self.completed_at = None
            self.task.status = 'in_progress'
            self.task.completed_at = None
        elif status == 'blocked':
            self.status = 'blocked'
            self.task.status = 'blocked'
        elif status == 'slipped':
            self.status = 'slipped'
            self.task.status = 'planned' if rescheduled_for else 'backlog'
            self.task.scheduled_for = rescheduled_for
        else:
            raise ValueError('Status must be done, working, blocked, or slipped.')

        self.status_note = note
        self.save()
        self.task.save()
        if status == 'working':
            self.plan.status = 'active'
            self.plan.closed_at = None
            self.plan.save()
        if not self.plan.items.filter(status__in=['planned', 'in_progress']).exists():
            self.plan.status = 'closed'
            self.plan.closed_at = now
            self.plan.save()
