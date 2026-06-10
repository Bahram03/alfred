from django.contrib import admin

from .models import (
    Commitment,
    Delegation,
    EventOccurrence,
    Goal,
    Note,
    Person,
    PrepItem,
    PrepRule,
    RecurringEvent,
    ReviewRequest,
    Task,
)


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ('name', 'role', 'squad', 'channel', 'is_active', 'is_self')
    search_fields = ('name', 'role', 'squad')


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ('title', 'horizon', 'is_active', 'due_at')
    list_filter = ('horizon', 'is_active')


class PrepRuleInline(admin.TabularInline):
    model = PrepRule
    extra = 1


@admin.register(RecurringEvent)
class RecurringEventAdmin(admin.ModelAdmin):
    list_display = ('name', 'weekdays', 'start_time', 'duration_minutes', 'importance', 'is_active')
    inlines = [PrepRuleInline]


@admin.register(EventOccurrence)
class EventOccurrenceAdmin(admin.ModelAdmin):
    list_display = ('title', 'start_at', 'status')
    list_filter = ('status',)
    date_hierarchy = 'start_at'


@admin.register(PrepItem)
class PrepItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'occurrence', 'due_at', 'status', 'is_blocking')
    list_filter = ('status', 'is_blocking')


@admin.register(Commitment)
class CommitmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'to_person', 'due_at', 'status')
    list_filter = ('status',)


@admin.register(Delegation)
class DelegationAdmin(admin.ModelAdmin):
    list_display = ('title', 'to_person', 'due_at', 'status', 'last_check_in_at')
    list_filter = ('status',)


@admin.register(ReviewRequest)
class ReviewRequestAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'urgency', 'needed_by', 'status')
    list_filter = ('status', 'urgency')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'kind', 'priority', 'status', 'scheduled_for', 'due_at')
    list_filter = ('status', 'kind', 'priority')


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ('title', 'related_person', 'created_at')
    search_fields = ('title', 'body')
