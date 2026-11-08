"""Persist the cleaner IDs the user has chosen not to scan."""

import json
import os
import tempfile

from cleanhub.core.history import history_path


def load_excluded():
    try:
        with (history_path().parent / 'settings.json').open(encoding='utf-8') as source:
            data = json.load(source)
        value = data.get('excluded_cleaners', [])
        return {item for item in value if isinstance(item, str)} if isinstance(value, list) else set()
    except (OSError, ValueError, AttributeError):
        return set()


def save_excluded(excluded):
    path = history_path().parent / 'settings.json'
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.settings-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as target:
            json.dump({'excluded_cleaners': sorted(excluded)}, target)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
