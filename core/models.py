"""khadang domain model.

The model is built around a single owner (Bahram) and the work he must stay on top of:
people he works with, recurring meetings, commitments he made, delegations he gave out,
review requests he owes, ad-hoc tasks, and notes from conversations.
"""

from django.db import models
from django.utils import timezone


class Person(models.Model):
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=160, blank=True)
    squad = models.CharField(max_length=80, blank=True)
    channel = models.CharField(
        max_length=200,
        blank=True,
        help_text="How to reach: e.g. 'Telegram @amin', 'Teams: a.najjari', 'email'",
    )
    notes = models.TextField(blank=True)
    is_self = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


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
    is_active = models.BooleanField(default=True)
    due_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['horizon', '-created_at']

    def __str__(self):
        return f"[{self.get_horizon_display()}] {self.title}"


class RecurringEvent(models.Model):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    weekdays = models.CharField(
        max_length=20,
        help_text="Comma-separated weekday numbers (Mon=0..Sun=6). E.g. '5,6,0,1,2' for Sat-Wed",
    )
    start_time = models.TimeField()
    duration_minutes = models.PositiveIntegerField(default=30)
    is_active = models.BooleanField(default=True)
    importance = models.PositiveSmallIntegerField(
        default=3,
        help_text="1=low ... 5=cannot-miss",
    )

    class Meta:
        ordering = ['start_time']

    def __str__(self):
        return self.name

    def weekday_set(self):
        return {int(x) for x in self.weekdays.split(',') if x.strip()}

    def occurs_on(self, date):
        return date.weekday() in self.weekday_set()


class PrepRule(models.Model):
    event = models.ForeignKey(
        RecurringEvent, on_delete=models.CASCADE, related_name='prep_rules'
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    minutes_before = models.PositiveIntegerField(
        help_text="Must be satisfied this many minutes before the event starts"
    )
    is_blocking = models.BooleanField(
        default=True,
        help_text="If True, an unmet prep item gets surfaced loudly in the briefing",
    )

    class Meta:
        ordering = ['-minutes_before']

    def __str__(self):
        return f"{self.event.name} :: {self.title}"


class EventOccurrence(models.Model):
    STATUS_CHOICES = [
        ('scheduled', 'Scheduled'),
        ('done', 'Done'),
        ('skipped', 'Skipped'),
        ('cancelled', 'Cancelled'),
    ]

    recurring = models.ForeignKey(
        RecurringEvent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='occurrences',
    )
    title = models.CharField(max_length=200)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled')
    notes = models.TextField(blank=True)
    attendees = models.ManyToManyField(Person, blank=True, related_name='events')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['start_at']
        indexes = [models.Index(fields=['start_at'])]

    def __str__(self):
        return f"{self.title} @ {self.start_at:%Y-%m-%d %H:%M}"


class PrepItem(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('done', 'Done'),
        ('waived', 'Waived'),
    ]

    occurrence = models.ForeignKey(
        EventOccurrence, on_delete=models.CASCADE, related_name='prep_items'
    )
    rule = models.ForeignKey(
        PrepRule, on_delete=models.SET_NULL, null=True, blank=True
    )
    title = models.CharField(max_length=200)
    due_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True)
    is_blocking = models.BooleanField(default=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['due_at']

    def __str__(self):
        return f"[{self.occurrence.title}] {self.title}"


class Commitment(models.Model):
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('delivered', 'Delivered'),
        ('dropped', 'Dropped'),
        ('renegotiated', 'Renegotiated'),
    ]

    title = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    to_person = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name='commitments_to'
    )
    due_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    stakes = models.TextField(
        blank=True,
        help_text="Why this matters; reputation cost if missed",
    )
    source = models.CharField(
        max_length=200, blank=True, help_text="Where committed (meeting/Slack/Telegram/etc.)"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['due_at', '-created_at']

    def __str__(self):
        return f"{self.title} -> {self.to_person.name}"


class Delegation(models.Model):
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('blocked', 'Blocked'),
        ('done', 'Done'),
        ('dropped', 'Dropped'),
    ]

    title = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    to_person = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name='delegations_received'
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField(null=True, blank=True)
    check_in_every_days = models.PositiveSmallIntegerField(default=2)
    last_check_in_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    related_commitment = models.ForeignKey(
        Commitment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='delegations',
    )

    class Meta:
        ordering = ['due_at', 'requested_at']

    def __str__(self):
        return f"{self.title} -> {self.to_person.name}"

    def days_since_check_in(self):
        anchor = self.last_check_in_at or self.requested_at
        return (timezone.now() - anchor).days

    def needs_check_in(self):
        if self.status not in ('open', 'in_progress', 'blocked'):
            return False
        return self.days_since_check_in() >= self.check_in_every_days


class ReviewRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('done', 'Done'),
        ('declined', 'Declined'),
    ]
    URGENCY_CHOICES = [
        ('low', 'Low'),
        ('med', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent (deploy today)'),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    author = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name='review_requests_authored'
    )
    mr_url = models.URLField(blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    needed_by = models.DateTimeField(null=True, blank=True)
    urgency = models.CharField(max_length=20, choices=URGENCY_CHOICES, default='med')
    estimated_minutes = models.PositiveIntegerField(default=20)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-urgency', 'needed_by', 'requested_at']

    def __str__(self):
        return f"review: {self.title} (by {self.author.name})"


class Task(models.Model):
    STATUS_CHOICES = [
        ('backlog', 'Backlog'),
        ('today', 'Planned for today'),
        ('in_progress', 'In progress'),
        ('blocked', 'Blocked'),
        ('done', 'Done'),
        ('abandoned', 'Abandoned'),
    ]
    KIND_CHOICES = [
        ('deep', 'Deep work'),
        ('review', 'Code review'),
        ('admin', 'Admin / chores'),
        ('prep', 'Meeting prep'),
        ('followup', 'Follow-up'),
        ('writing', 'Writing / docs'),
    ]
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('med', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]

    title = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default='deep')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='med')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='backlog')
    estimated_minutes = models.PositiveIntegerField(default=30)
    due_at = models.DateTimeField(null=True, blank=True)
    scheduled_for = models.DateField(null=True, blank=True)
    related_occurrence = models.ForeignKey(
        EventOccurrence,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tasks',
    )
    related_commitment = models.ForeignKey(
        Commitment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tasks',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['scheduled_for', '-priority', 'created_at']

    def __str__(self):
        return self.title


class Note(models.Model):
    title = models.CharField(max_length=200, blank=True)
    body = models.TextField()
    tags = models.JSONField(default=list, blank=True)
    related_person = models.ForeignKey(
        Person, on_delete=models.SET_NULL, null=True, blank=True, related_name='journal'
    )
    related_occurrence = models.ForeignKey(
        EventOccurrence,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='journal',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title or self.body[:60]
