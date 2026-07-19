import os
import tempfile
from datetime import datetime, time, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from django.test import TestCase
from django.utils import timezone
from typer.testing import CliRunner

from alfred_cli import _parse_date, app
from core.models import BrainCapture, Goal, PlanItem, Project, Task
from core.services.brain import brain_state, queue_capture, recall, sync_captures
from core.services.agents import _interactive_command, _oneshot_command, run_oneshot
from core.services.planner import create_daily_plan, due_checkins, next_workday, planning_recommendations
from core.services.state import dump_state


class PlannerTests(TestCase):
    def setUp(self):
        self.goal = Goal.objects.create(
            title='Ship reliable systems', horizon='quarter', weight=5
        )
        self.project = Project.objects.create(name='Wallet reliability', code='wallet', goal=self.goal)
        self.plan_day = next_workday(timezone.localdate() + timedelta(days=1))

    def test_plan_prioritizes_high_impact_goal_work(self):
        strategic = Task.objects.create(
            title='Design retry boundary', kind='deep', priority='high', impact='high',
            estimated_minutes=60, goal=self.goal,
        )
        Task.objects.create(
            title='Clean old dashboard', kind='admin', priority='med', impact='low',
            estimated_minutes=30,
        )

        plan = create_daily_plan(self.plan_day, capacity_minutes=120)

        first = plan.items.order_by('start_at').first()
        self.assertEqual(first.task, strategic)
        self.assertEqual(timezone.localtime(first.start_at).hour, 9)
        self.assertEqual(plan.status, 'active')
        self.assertIn('protected', plan.strategy)

    def test_plan_refuses_day_off(self):
        thursday = self.plan_day
        while thursday.weekday() != 3:
            thursday += timedelta(days=1)

        with self.assertRaisesMessage(ValueError, 'day off'):
            create_daily_plan(thursday)

    def test_urgency_outweighs_morning_kind_preference(self):
        Task.objects.create(
            title='Low-value exploration', kind='deep', priority='low', impact='low', estimated_minutes=60,
        )
        urgent = Task.objects.create(
            title='Deploy-gate review', kind='review', priority='urgent', impact='high',
            estimated_minutes=60,
            due_at=timezone.make_aware(datetime.combine(self.plan_day, time(18))),
        )

        plan = create_daily_plan(self.plan_day, capacity_minutes=60)

        self.assertEqual(plan.items.get().task, urgent)

    def test_due_checkin_blocks_more_planning(self):
        task = Task.objects.create(title='Investigate timeout', estimated_minutes=30)
        plan = create_daily_plan(self.plan_day, capacity_minutes=60)
        item = plan.items.get(task=task)
        item.check_in_at = timezone.now() - timedelta(minutes=1)
        item.save()

        self.assertEqual(list(due_checkins()), [item])
        self.assertIn('Resolve 1 overdue plan check-in', planning_recommendations()[0])
        with self.assertRaisesMessage(ValueError, 'Resolve 1 overdue plan check-in'):
            create_daily_plan(self.plan_day, capacity_minutes=60)

    def test_state_exposes_plans_checkins_and_strategy(self):
        task = Task.objects.create(title='Write migration plan', estimated_minutes=30, goal=self.goal)
        plan = create_daily_plan(self.plan_day, capacity_minutes=60)
        item = plan.items.get(task=task)
        item.check_in_at = timezone.now() - timedelta(minutes=1)
        item.save()

        payload = dump_state()

        self.assertEqual(payload['checkins_due'][0]['task_id'], task.id)
        self.assertEqual(payload['projects'][0]['goal'], self.goal.title)
        self.assertIn('second_brain', payload)

    def test_plan_item_report_updates_task_and_closes_plan(self):
        task = Task.objects.create(title='Finish design', estimated_minutes=30, goal=self.goal)
        plan = create_daily_plan(self.plan_day, capacity_minutes=60)
        item = plan.items.get(task=task)

        item.report('done', 'Reviewed and shared.')

        task.refresh_from_db()
        plan.refresh_from_db()
        self.assertEqual(task.status, 'done')
        self.assertEqual(plan.status, 'closed')
        self.assertEqual(item.status_note, 'Reviewed and shared.')
        with self.assertRaisesMessage(ValueError, 'already done'):
            item.report('working')

    def test_task_is_not_planned_twice_across_future_days(self):
        task = Task.objects.create(title='Single block', estimated_minutes=30, goal=self.goal)
        first = create_daily_plan(self.plan_day, capacity_minutes=60)
        second_day = next_workday(self.plan_day + timedelta(days=1))

        second = create_daily_plan(second_day, capacity_minutes=60)

        self.assertEqual(first.items.filter(task=task, status='planned').count(), 1)
        self.assertEqual(second.items.filter(task=task).count(), 0)

    def test_replan_resets_task_that_no_longer_fits(self):
        task = Task.objects.create(title='Growing investigation', estimated_minutes=30, goal=self.goal)
        create_daily_plan(self.plan_day, capacity_minutes=60)
        task.estimated_minutes = 400
        task.save()

        replacement = create_daily_plan(self.plan_day, capacity_minutes=60)

        task.refresh_from_db()
        self.assertEqual(replacement.items.exclude(status='skipped').count(), 0)
        self.assertEqual(task.status, 'backlog')
        self.assertIsNone(task.scheduled_for)

    def test_direct_task_completion_closes_plan(self):
        task = Task.objects.create(title='Finish directly', estimated_minutes=30, goal=self.goal)
        plan = create_daily_plan(self.plan_day, capacity_minutes=60)

        task.close('done')

        plan.refresh_from_db()
        self.assertEqual(plan.status, 'closed')
        self.assertEqual(plan.items.get().status, 'done')


class BrainTests(TestCase):
    def setUp(self):
        self.previous_root = os.environ.get('ALFRED_SECOND_BRAIN')
        self.temporary_directory = tempfile.TemporaryDirectory()
        os.environ['ALFRED_SECOND_BRAIN'] = self.temporary_directory.name
        root = Path(self.temporary_directory.name)
        (root / 'wiki' / 'work').mkdir(parents=True)
        (root / 'wiki' / 'index.md').write_text('# Knowledge Base Index\n')
        (root / 'wiki' / 'work' / 'retry-design.md').write_text(
            '# Retry Design\n\nBound retries at service ownership boundaries.\n'
        )

    def tearDown(self):
        if self.previous_root is None:
            os.environ.pop('ALFRED_SECOND_BRAIN', None)
        else:
            os.environ['ALFRED_SECOND_BRAIN'] = self.previous_root
        self.temporary_directory.cleanup()

    def test_capture_is_immutable_and_recall_searches_compiled_wiki(self):
        first_capture = queue_capture('Retry decision', 'Use bounded retries.', 'work')
        second_capture = queue_capture('Retry decision', 'Use bounded retries.', 'work')
        first = sync_captures(first_capture.id)[0]
        second = sync_captures(second_capture.id)[0]

        self.assertNotEqual(first, second)
        self.assertIn('Use bounded retries.', first.read_text())
        self.assertEqual(recall('ownership retry')[0]['path'], 'wiki/work/retry-design.md')
        self.assertEqual(brain_state()['article_count'], 1)
        self.assertEqual(BrainCapture.objects.filter(exported_at__isnull=True).count(), 0)

    def test_sync_repairs_partial_pending_file_atomically(self):
        queued = queue_capture('Atomic capture', 'Complete source body.', 'work')
        relative = Path('raw') / 'work' / f"{queued.collected_on}-atomic-capture-{queued.id}.md"
        queued.raw_path = str(relative)
        queued.save(update_fields=['raw_path'])
        path = Path(self.temporary_directory.name) / relative
        path.parent.mkdir(parents=True)
        path.write_text('partial')

        sync_captures(queued.id)

        queued.refresh_from_db()
        self.assertIn('Complete source body.', path.read_text())
        self.assertIsNotNone(queued.exported_at)


class AgentCommandTests(TestCase):
    def test_claude_prompt_is_not_consumed_by_add_dir(self):
        root = Path('/workspace/alfred')

        self.assertEqual(
            _interactive_command('claude', 'be alfred', root),
            ['claude', 'be alfred', '--add-dir', str(Path('~/second-brain').expanduser())],
        )
        self.assertEqual(
            _oneshot_command('claude', root),
            ['claude', '-p', '--output-format', 'text', '--add-dir', str(Path('~/second-brain').expanduser())],
        )

    @patch('core.services.agents.resolve_agent', return_value='codex')
    @patch('core.services.agents.subprocess.run')
    def test_large_oneshot_prompt_is_sent_through_stdin(self, run, resolve):
        run.return_value = Mock(returncode=0, stdout='ok', stderr='')
        prompt = 'x' * 200000

        result = run_oneshot(prompt, Path('/workspace/alfred'))

        self.assertEqual(result, 'ok')
        self.assertEqual(run.call_args.kwargs['input'], prompt)
        self.assertNotIn(prompt, run.call_args.args[0])


class CliTests(TestCase):
    def setUp(self):
        self.runner = CliRunner()

    def test_explicit_offset_is_converted_to_tehran_date(self):
        self.assertEqual(_parse_date('2026-07-20T22:00:00Z').isoformat(), '2026-07-21')

    def test_milestone_sequence_uses_max_and_rejects_new_duplicates(self):
        project = Project.objects.create(name='Wallet', code='wallet')
        project.milestones.create(name='First', sequence=1)
        project.milestones.create(name='Legacy gap', sequence=3)

        result = self.runner.invoke(app, ['milestone-add', 'wallet', 'Next'])
        duplicate = self.runner.invoke(app, ['milestone-add', 'wallet', 'Duplicate', '--seq', '3'])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertTrue(project.milestones.filter(sequence=4, name='Next').exists())
        self.assertNotEqual(duplicate.exit_code, 0)
        self.assertIn('already exists', duplicate.output)
