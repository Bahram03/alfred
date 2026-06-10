from django.contrib import admin

from .models import (
    Commitment,
    Delegation,
    EventOccurrence,
    Goal,
    Label,
    Milestone,
    Note,
    Person,
    PrepItem,
    PrepRule,
    Project,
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


class MilestoneInline(admin.TabularInline):
    model = Milestone
    extra = 0
    fields = ('sequence', 'name', 'target_at', 'status', 'completed_at')


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'owner', 'tech_lead', 'status', 'target_finish_at')
    list_filter = ('status',)
    search_fields = ('name', 'code')
    inlines = [MilestoneInline]


@admin.register(Milestone)
class MilestoneAdmin(admin.ModelAdmin):
    list_display = ('project', 'sequence', 'name', 'target_at', 'status')
    list_filter = ('status', 'project')


@admin.register(Label)
class LabelAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'color')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'kind', 'priority', 'status', 'milestone', 'scheduled_for', 'due_at')
    list_filter = ('status', 'kind', 'priority', 'labels')
    filter_horizontal = ('labels',)


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ('title', 'related_person', 'created_at')
    search_fields = ('title', 'body')
