"""Run Alfred through Claude Code, Codex, or OpenCode without provider-specific logic in the CLI."""

import os
import shutil
import subprocess
from pathlib import Path

from core.services.brain import brain_root


SUPPORTED_AGENTS = ('claude', 'codex', 'opencode')


def resolve_agent(requested: str = 'auto') -> str:
    configured = os.environ.get('ALFRED_AGENT')
    if requested == 'auto' and configured:
        requested = configured
    if requested != 'auto':
        if requested not in SUPPORTED_AGENTS:
            raise ValueError(f"Unknown agent '{requested}'. Choose claude, codex, or opencode.")
        if not shutil.which(requested):
            raise RuntimeError(f"`{requested}` is not installed or not in PATH.")
        return requested
    for candidate in ('opencode', 'codex', 'claude'):
        if shutil.which(candidate):
            return candidate
    raise RuntimeError('No supported agent found. Install Claude Code, Codex, or OpenCode.')


def run_oneshot(prompt: str, project_root: Path, agent: str = 'auto', timeout: int = 180) -> str:
    selected = resolve_agent(agent)
    command = _oneshot_command(selected, project_root)
    try:
        result = subprocess.run(
            command, cwd=project_root, input=prompt, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{selected} timed out after {timeout}s.") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not run {selected}: {exc}") from exc
    if result.returncode:
        error = (result.stderr or result.stdout).strip()[:800]
        raise RuntimeError(f"{selected} exited {result.returncode}: {error}")
    return result.stdout.strip()


def exec_interactive(prompt: str, project_root: Path, agent: str = 'auto') -> None:
    selected = resolve_agent(agent)
    command = _interactive_command(selected, prompt, project_root)
    os.chdir(project_root)
    os.execvp(command[0], command)


def _oneshot_command(agent: str, project_root: Path) -> list[str]:
    brain = str(brain_root())
    if agent == 'claude':
        return ['claude', '-p', '--output-format', 'text', '--add-dir', brain]
    if agent == 'codex':
        return [
            'codex', 'exec', '-C', str(project_root), '--add-dir', brain,
            '--sandbox', 'read-only', '--ephemeral',
        ]
    return ['opencode', 'run', '--dir', str(project_root)]


def _interactive_command(agent: str, prompt: str, project_root: Path) -> list[str]:
    brain = str(brain_root())
    if agent == 'claude':
        return ['claude', prompt, '--add-dir', brain]
    if agent == 'codex':
        return ['codex', '-C', str(project_root), '--add-dir', brain, prompt]
    return ['opencode', str(project_root), '--prompt', prompt]
