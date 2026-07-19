from django.contrib import admin

from .models import BrainCapture, DailyPlan, Goal, Label, Milestone, PlanItem, Project, Task


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ('title', 'horizon', 'weight', 'is_active', 'due_at')
    list_filter = ('horizon', 'is_active')


class MilestoneInline(admin.TabularInline):
    model = Milestone
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'goal', 'status', 'target_finish_at')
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


@admin.register(BrainCapture)
class BrainCaptureAdmin(admin.ModelAdmin):
    list_display = ('title', 'topic', 'source', 'collected_on', 'exported_at')
    list_filter = ('topic', 'exported_at')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'kind', 'priority', 'impact', 'status', 'milestone', 'scheduled_for', 'due_at')
    list_filter = ('status', 'kind', 'priority', 'impact', 'labels')
    filter_horizontal = ('labels',)


class PlanItemInline(admin.TabularInline):
    model = PlanItem
    extra = 0


@admin.register(DailyPlan)
class DailyPlanAdmin(admin.ModelAdmin):
    list_display = ('date', 'status', 'focus', 'capacity_minutes', 'activated_at')
    inlines = [PlanItemInline]


@admin.register(PlanItem)
class PlanItemAdmin(admin.ModelAdmin):
    list_display = ('task', 'plan', 'start_at', 'end_at', 'status', 'check_in_at')
    list_filter = ('status',)
