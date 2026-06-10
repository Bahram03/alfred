"""External-system integrations.

Each integration is isolated to its own module and depends on credentials
under ~/.config/khadang/. If credentials aren't configured, a friendly
`IntegrationNotConfigured` is raised instead of a cryptic auth error.
"""

import os
from pathlib import Path


KHADANG_CONFIG_DIR = Path(os.environ.get('KHADANG_CONFIG_DIR', Path.home() / '.config' / 'khadang'))
KHADANG_CONFIG_DIR.mkdir(parents=True, exist_ok=True)


class IntegrationNotConfigured(RuntimeError):
    """Raised when a required credential / config file is missing."""

    def __init__(self, message: str, setup_hint: str = ''):
        super().__init__(message)
        self.setup_hint = setup_hint
