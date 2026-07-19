"""Reliable outbox and filesystem bridge to the Karpathy-style second brain."""

import os
import re
from pathlib import Path

from django.utils import timezone

from core.models import BrainCapture


def brain_root() -> Path:
    return Path(os.environ.get('ALFRED_SECOND_BRAIN', '~/second-brain')).expanduser()


def brain_state() -> dict:
    root = brain_root()
    index = root / 'wiki' / 'index.md'
    articles = sorted((root / 'wiki').glob('*/*.md')) if (root / 'wiki').exists() else []
    raw_files = sorted((root / 'raw').glob('*/*.md')) if (root / 'raw').exists() else []
    return {
        'root': str(root),
        'available': root.exists(),
        'index': index.read_text()[:12000] if index.exists() else '',
        'article_count': len(articles),
        'raw_source_count': len(raw_files),
        'pending_captures': BrainCapture.objects.filter(exported_at__isnull=True).count(),
        'recent_articles': [str(path.relative_to(root)) for path in articles[-10:]],
        'recent_raw_sources': [str(path.relative_to(root)) for path in raw_files[-10:]],
    }


def queue_capture(
    title: str,
    body: str,
    topic: str = 'inbox',
    source: str = 'Alfred conversation capture',
    collected_on=None,
) -> BrainCapture:
    return BrainCapture.objects.create(
        title=title.strip(),
        body=body.strip(),
        topic=_slug(topic)[:60],
        source=source,
        collected_on=collected_on or timezone.localdate(),
    )


def sync_captures(capture_id: int | None = None) -> list[Path]:
    queryset = BrainCapture.objects.filter(exported_at__isnull=True)
    if capture_id is not None:
        queryset = queryset.filter(pk=capture_id)

    exported = []
    for capture in queryset:
        if capture.raw_path:
            path = brain_root() / capture.raw_path
        else:
            path = _capture_path(capture)
            capture.raw_path = str(path.relative_to(brain_root()))
            capture.save(update_fields=['raw_path'])
        path.parent.mkdir(parents=True, exist_ok=True)
        content = _raw_content(capture)
        if not path.exists() or path.read_text() != content:
            _atomic_write(path, content)
        capture.exported_at = timezone.now()
        capture.save(update_fields=['exported_at'])
        exported.append(path)
    return exported


def recall(query: str, limit: int = 8) -> list[dict]:
    root = brain_root()
    wiki = root / 'wiki'
    if not wiki.exists():
        return []
    terms = [term.lower() for term in re.findall(r'[\w-]+', query) if len(term) > 2]
    matches = []
    for path in wiki.glob('*/*.md'):
        text = path.read_text()
        lowered = text.lower()
        score = sum(lowered.count(term) for term in terms)
        if not score:
            continue
        first = min((lowered.find(term) for term in terms if term in lowered), default=0)
        start = max(0, first - 160)
        snippet = ' '.join(text[start:first + 360].split())
        matches.append({'path': str(path.relative_to(root)), 'score': score, 'snippet': snippet})
    return sorted(matches, key=lambda item: (-item['score'], item['path']))[:limit]


def _capture_path(capture: BrainCapture) -> Path:
    filename = f"{capture.collected_on.isoformat()}-{_slug(capture.title)[:50]}-{capture.pk}.md"
    return brain_root() / 'raw' / capture.topic / filename


def _raw_content(capture: BrainCapture) -> str:
    return (
        f"---\n"
        f"Source: {capture.source}\n"
        f"Collected: {capture.collected_on.isoformat()}\n"
        f"Published: Unknown\n"
        f"---\n\n"
        f"# {capture.title}\n\n"
        f"## Source Content\n\n{capture.body}\n"
    )


def _atomic_write(path: Path, content: str) -> None:
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(content)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _slug(value: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', value.lower()).strip('-') or 'inbox'
