import django.db.models.deletion
from django.db import migrations, models
import django.utils.timezone


def preserve_actionable_work(apps, schema_editor):
    Task = apps.get_model('core', 'Task')
    Commitment = apps.get_model('core', 'Commitment')
    ReviewRequest = apps.get_model('core', 'ReviewRequest')
    PrepItem = apps.get_model('core', 'PrepItem')
    Note = apps.get_model('core', 'Note')
    Person = apps.get_model('core', 'Person')
    Project = apps.get_model('core', 'Project')
    BrainCapture = apps.get_model('core', 'BrainCapture')

    for commitment in Commitment.objects.filter(status='open'):
        details = '\n\n'.join(
            part for part in [
                commitment.details,
                f"Originally promised to: {commitment.to_person.name}",
                f"Stakes: {commitment.stakes}" if commitment.stakes else '',
                f"Source: {commitment.source}" if commitment.source else '',
            ] if part
        )
        Task.objects.create(
            title=commitment.title,
            details=details,
            kind='followup',
            priority='high',
            impact='high',
            status='backlog',
            estimated_minutes=30,
            due_at=commitment.due_at,
            milestone=commitment.milestone,
        )

    for review in ReviewRequest.objects.filter(status__in=['pending', 'in_progress']):
        details = '\n\n'.join(
            part for part in [
                review.description,
                f"Author: {review.author.name}",
                f"MR: {review.mr_url}" if review.mr_url else '',
            ] if part
        )
        Task.objects.create(
            title=review.title,
            details=details,
            kind='review',
            priority='urgent' if review.urgency == 'urgent' else review.urgency,
            impact='med',
            status='backlog',
            estimated_minutes=review.estimated_minutes,
            due_at=review.needed_by,
        )

    for prep in PrepItem.objects.filter(status='pending'):
        Task.objects.create(
            title=f"{prep.occurrence.title}: {prep.title}",
            details=prep.notes,
            kind='prep',
            priority='high' if prep.is_blocking else 'med',
            impact='med',
            status='backlog',
            estimated_minutes=30,
            due_at=prep.due_at,
        )

    for project in Project.objects.select_related('owner', 'tech_lead'):
        context = f"Legacy owner: {project.owner.name}. Legacy tech lead: {project.tech_lead.name}."
        project.description = '\n\n'.join(part for part in [project.description, context] if part)
        project.save(update_fields=['description'])

    for person in Person.objects.order_by('name'):
        title = f"Person context: {person.name}"
        details = '\n'.join(part for part in [
            f"Role: {person.role}" if person.role else '',
            f"Squad: {person.squad}" if person.squad else '',
            f"Channel: {person.channel}" if person.channel else '',
            f"Self: {'yes' if person.is_self else 'no'}",
            person.notes,
        ] if part)
        BrainCapture.objects.create(
            title=title,
            body=details,
            topic='alfred-import',
            source=f"Alfred legacy person #{person.pk}",
            collected_on=person.created_at.date(),
        )

    for note in Note.objects.order_by('created_at'):
        title = note.title or note.body[:60] or f"note-{note.pk}"
        context = []
        if note.tags:
            context.append(f"Tags: {', '.join(note.tags)}")
        if note.related_person_id:
            context.append(f"Related person: {note.related_person.name}")
        if note.related_occurrence_id:
            context.append(f"Related event: {note.related_occurrence.title}")
        body = '\n\n'.join(part for part in ['\n'.join(context), note.body] if part)
        BrainCapture.objects.create(
            title=title,
            body=body,
            topic='alfred-import',
            source=f"Alfred legacy note #{note.pk}",
            collected_on=note.created_at.date(),
        )

    Task.objects.filter(status='today').update(status='planned')
    Task.objects.filter(status='abandoned').update(status='dropped')
class Migration(migrations.Migration):
    dependencies = [('core', '0002_label_project_milestone_commitment_milestone_and_more')]

    operations = [
        migrations.AddField(
            model_name='goal',
            name='weight',
            field=models.PositiveSmallIntegerField(default=3, help_text='1=useful, 5=north star'),
        ),
        migrations.AddField(
            model_name='project',
            name='goal',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='projects', to='core.goal',
            ),
        ),
        migrations.AddField(
            model_name='task',
            name='goal',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                related_name='tasks', to='core.goal',
            ),
        ),
        migrations.AddField(
            model_name='task',
            name='impact',
            field=models.CharField(
                choices=[('low', 'Low'), ('med', 'Medium'), ('high', 'High')],
                default='med', max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='task',
            name='updated_at',
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.CreateModel(
            name='DailyPlan',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('date', models.DateField(unique=True)),
                ('status', models.CharField(choices=[('draft', 'Draft'), ('active', 'Active'), ('closed', 'Closed')], default='draft', max_length=20)),
                ('capacity_minutes', models.PositiveIntegerField(default=300)),
                ('focus', models.CharField(blank=True, max_length=240)),
                ('strategy', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('activated_at', models.DateTimeField(blank=True, null=True)),
                ('closed_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={'ordering': ['-date']},
        ),
        migrations.CreateModel(
            name='BrainCapture',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=200)),
                ('body', models.TextField()),
                ('topic', models.SlugField(default='inbox', max_length=60)),
                ('source', models.CharField(default='Alfred conversation capture', max_length=200)),
                ('collected_on', models.DateField(default=django.utils.timezone.localdate)),
                ('raw_path', models.CharField(blank=True, max_length=500)),
                ('exported_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'ordering': ['created_at']},
        ),
        migrations.CreateModel(
            name='PlanItem',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('position', models.PositiveSmallIntegerField()),
                ('start_at', models.DateTimeField()),
                ('end_at', models.DateTimeField()),
                ('check_in_at', models.DateTimeField()),
                ('status', models.CharField(choices=[('planned', 'Planned'), ('in_progress', 'In progress'), ('done', 'Done'), ('blocked', 'Blocked'), ('slipped', 'Slipped'), ('skipped', 'Skipped')], default='planned', max_length=20)),
                ('rationale', models.CharField(blank=True, max_length=300)),
                ('status_note', models.TextField(blank=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('completed_at', models.DateTimeField(blank=True, null=True)),
                ('plan', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='items', to='core.dailyplan')),
                ('task', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='plan_items', to='core.task')),
            ],
            options={'ordering': ['start_at', 'position']},
        ),
        migrations.RunPython(preserve_actionable_work, migrations.RunPython.noop),
        migrations.RemoveField(model_name='task', name='related_commitment'),
        migrations.RemoveField(model_name='task', name='related_occurrence'),
        migrations.RemoveField(model_name='project', name='owner'),
        migrations.RemoveField(model_name='project', name='tech_lead'),
        migrations.AlterField(
            model_name='task', name='status',
            field=models.CharField(choices=[('backlog', 'Backlog'), ('planned', 'Planned'), ('in_progress', 'In progress'), ('blocked', 'Blocked'), ('done', 'Done'), ('dropped', 'Dropped')], default='backlog', max_length=20),
        ),
        migrations.AlterField(
            model_name='task', name='kind',
            field=models.CharField(choices=[('deep', 'Deep work'), ('review', 'Review'), ('admin', 'Admin'), ('prep', 'Preparation'), ('followup', 'Follow-up'), ('writing', 'Writing'), ('learning', 'Learning')], default='deep', max_length=20),
        ),
        migrations.AlterModelOptions(
            name='goal', options={'ordering': ['-weight', 'due_at', '-created_at']},
        ),
        migrations.AlterModelOptions(
            name='task', options={'ordering': ['scheduled_for', '-priority', 'due_at', 'created_at']},
        ),
        migrations.AddIndex(
            model_name='task', index=models.Index(fields=['status', 'scheduled_for'], name='core_task_status_sched_idx'),
        ),
        migrations.AddIndex(
            model_name='planitem', index=models.Index(fields=['status', 'check_in_at'], name='core_planit_status_check_idx'),
        ),
        migrations.DeleteModel(name='Delegation'),
        migrations.DeleteModel(name='ReviewRequest'),
        migrations.DeleteModel(name='Commitment'),
        migrations.DeleteModel(name='Note'),
        migrations.DeleteModel(name='PrepItem'),
        migrations.DeleteModel(name='PrepRule'),
        migrations.DeleteModel(name='EventOccurrence'),
        migrations.DeleteModel(name='RecurringEvent'),
        migrations.DeleteModel(name='Person'),
    ]
