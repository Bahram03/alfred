"""Compact one-screen briefing renderer.

Design rule: the entire output must fit in ~25 lines so Bahram never scrolls.
Anything verbose (full descriptions, goal bodies, stakes text) is truncated.
Full detail is one CLI call away (`khadang tasks`, `khadang reviews`, etc.).
"""

from datetime import datetime

from django.utils import timezone as djtz
from rich.console import Console


URGENCY_COLOR = {
    'urgent': 'bold red',
    'high': 'bold yellow',
    'med': 'cyan',
    'low': 'dim',
}

_MAX_LIST = 5
_TITLE_WIDTH = 60


def render_briefing(briefing, console: Console | None = None):
    console = console or Console()
    b = briefing if isinstance(briefing, dict) else briefing.to_dict()

    _header(console, b)
    if b['suggestion']:
        console.print(f"  [italic magenta]» {b['suggestion']}[/italic magenta]")

    _section(console, b['do_now'], '⚡ NOW', 'bold red', _line_now)
    _section(console, b['at_risk'], '⏰ AT RISK', 'bold yellow', _line_risk)
    _section(console, b['today_schedule'], '📅 TODAY', 'bold cyan', _line_today)
    _section(console, b['reviews'], f"👀 REVIEWS ({len(b['reviews'])})", 'bold blue', _line_review)
    _section(console, b['waiting_on'], f"📨 WAITING ON ({len(b['waiting_on'])})", 'bold green', _line_waiting)

    risky_commitments = _risky_commitments(b)
    if risky_commitments:
        _section(console, risky_commitments, '🤝 COMMITMENTS', 'bold white', _line_commitment)

    if b.get('milestones_near'):
        _section(console, b['milestones_near'], '🎯 MILESTONES', 'bold magenta', _line_milestone)

    _week_section(console, b)

    _time_blocks_line(console, b)


def _header(console, b):
    now = datetime.fromisoformat(b['now'])
    tag = 'workday' if b['is_workday'] else 'day off'
    counts = (
        f"{len(b['do_now'])} now · {len(b['at_risk'])} risk · "
        f"{len(b['reviews'])} reviews · {len(b['waiting_on'])} waiting"
    )
    console.print(
        f"[bold magenta]khadang[/bold magenta] · {now:%a %d %b · %H:%M}  "
        f"[dim]{tag}[/dim]  [dim]{counts}[/dim]"
    )


def _section(console, items, title, style, line_fn):
    if not items:
        return
    console.print()
    console.print(f"[{style}]{title}[/{style}]")
    for item in items[:_MAX_LIST]:
        console.print(f"  {line_fn(item)}")
    if len(items) > _MAX_LIST:
        console.print(f"  [dim]+ {len(items) - _MAX_LIST} more[/dim]")


def _line_now(item):
    k = item.get('kind')
    if k == 'prep':
        return f"prep [{item['event']}] {_trunc(item['title'])} [dim]({item['due_in_min']}m)[/dim]"
    if k == 'task':
        return f"[{_kind_tag(item)}] {_trunc(item['title'])}{_task_tags(item)} [dim]({item['estimated_min']}m)[/dim]"
    if k == 'review':
        return _line_review(item)
    if k == 'meeting':
        return f"{item['title']} [dim]starts in {item['starts_in_min']}m[/dim]"
    return _trunc(item.get('title', str(item)))


def _task_tags(item):
    fragments = []
    if item.get('milestone_ref'):
        fragments.append(f"[bold magenta]{item['milestone_ref']}[/bold magenta]")
    for label in item.get('labels', []):
        fragments.append(f"[dim]#{label}[/dim]")
    return ' ' + ' '.join(fragments) if fragments else ''


def _line_risk(item):
    k = item.get('kind')
    if k == 'prep_overdue':
        return (
            f"[red]prep [{item['event']}] {_trunc(item['title'])} "
            f"(overdue {_dur(item['minutes_overdue'])})[/red]"
        )
    if k == 'commitment_due':
        return (
            f"[red]{_trunc(item['title'])} → {item['to']} "
            f"by {_t(item['due_at'])}[/red] [dim]· {_trunc(item.get('stakes', ''), 30)}[/dim]"
        )
    return _trunc(item.get('title', str(item)))


def _line_today(item):
    k = item.get('kind')
    if k == 'meeting':
        prep = ''
        if item['prep_total']:
            done, total = item['prep_done'], item['prep_total']
            mark = '⚠' if done < total else '✓'
            color = 'yellow' if done < total else 'dim'
            prep = f" [{color}]prep {done}/{total} {mark}[/{color}]"
        return f"[bold]{_t(item['start_at'])}[/bold] {item['title']}{prep}"
    if k == 'task':
        return f"      [{_kind_tag(item)}] {_trunc(item['title'])}{_task_tags(item)} [dim]({item['estimated_min']}m)[/dim]"
    return _trunc(item.get('title', str(item)))


def _line_milestone(item):
    days = item.get('days_until_target')
    color = 'red' if item.get('is_overdue') else 'yellow' if item.get('is_at_risk') else ''
    if days is None:
        when = '[dim]no target[/dim]'
    elif days < 0:
        when = f"[bold red]{-days}d overdue[/bold red]"
    elif days == 0:
        when = "[bold red]today[/bold red]"
    elif days <= 3:
        when = f"[bold yellow]{days}d left[/bold yellow]"
    else:
        when = f"[dim]{days}d left[/dim]"
    ref = f"[bold magenta]{item['ref']}[/bold magenta]"
    return f"{ref} {_trunc(item['name'], 45)} {when}"


def _line_review(item):
    urgency = item['urgency']
    style = URGENCY_COLOR.get(urgency, '')
    aging = item.get('aging_days', 0)
    aging_str = f"{aging}d aging" if aging >= 1 else 'today'
    needed = f" · by {_t(item['needed_by'])}" if item.get('needed_by') else ''
    return (
        f"[{style}]{urgency:<6}[/{style}] {item['author']} — {_trunc(item['title'], 40)} "
        f"[dim]({item['estimated_min']}m, {aging_str}{needed})[/dim]"
    )


def _line_waiting(item):
    ago = item['days_since_check_in']
    color = 'red' if ago >= 3 else 'yellow' if ago >= 2 else ''
    age = f"[{color}]{ago}d[/{color}]" if color else f"{ago}d"
    return f"{item['to']} — {_trunc(item['title'], 45)} [dim]({age} since check-in, {item['status']})[/dim]"


def _line_commitment(item):
    due = _t(item['due_at']) if item['due_at'] else 'no deadline'
    return f"{_trunc(item['title'], 45)} → {item['to']} [dim]({due})[/dim]"


def _risky_commitments(b):
    now = datetime.fromisoformat(b['now'])
    out = []
    for c in b['commitments_open']:
        if not c['due_at']:
            continue
        due = datetime.fromisoformat(c['due_at'])
        delta_h = (due - now).total_seconds() / 3600
        if delta_h <= 72:
            out.append(c)
    return out


def _week_section(console, b):
    week = b.get('week_schedule') or []
    unscheduled = b.get('unscheduled_open_tasks', 0)
    if not week and not unscheduled:
        return
    console.print()
    title = '📆 WEEK'
    if unscheduled:
        title += f"  [dim]({unscheduled} unscheduled)[/dim]"
    console.print(f"[bold magenta]{title}[/bold magenta]")
    for day in week:
        console.print(f"  {_line_week_day(day)}")


def _line_week_day(day):
    d = datetime.fromisoformat(day['date']).date()
    label = d.strftime('%a %d %b')
    count = day['task_count']
    total = day['total_minutes']
    marker = ''
    if day['is_today']:
        marker = ' [bold cyan]← today[/bold cyan]'
    elif day['is_past']:
        label = f"[dim]{label}[/dim]"

    if not count:
        return f"{label}  [dim]— empty[/dim]{marker}"

    suffix = ''
    if day['is_overload']:
        suffix = ' [bold red](overload)[/bold red]'
    elif day['is_heavy']:
        suffix = ' [yellow](heavy)[/yellow]'

    return (
        f"{label}  {count} task{'s' if count != 1 else ''} · "
        f"{_dur(total)}{suffix}{marker}"
    )


def _time_blocks_line(console, b):
    fragments = []
    for blk in b['deep_work_blocks']:
        fragments.append(f"deep {_t(blk['start'])}–{_t(blk['end'])}")
    for blk in b['review_windows']:
        fragments.append(f"rev {_t(blk['start'])}–{_t(blk['end'])}")
    if fragments:
        console.print()
        console.print(f"[dim magenta]🧱 {'  ·  '.join(fragments)}[/dim magenta]")


def _kind_tag(item):
    return item.get('task_kind') or item.get('kind', 'task')


def _trunc(text, width=_TITLE_WIDTH):
    if not text:
        return ''
    text = str(text).strip().replace('\n', ' ')
    if len(text) <= width:
        return text
    return text[: width - 1] + '…'


def _dur(minutes):
    minutes = int(minutes)
    if minutes < 60:
        return f"{minutes}m"
    h, m = divmod(minutes, 60)
    if h < 24:
        return f"{h}h{m:02d}m"
    d, h = divmod(h, 24)
    return f"{d}d{h}h"


def _t(iso):
    if not iso:
        return ''
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is not None:
        dt = djtz.localtime(dt)
    today = djtz.localdate()
    if dt.date() == today:
        return dt.strftime('%H:%M')
    return dt.strftime('%a %H:%M')
