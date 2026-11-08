"""Small local history of cleanup summaries; never stores individual items."""

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def history_path():
    state = os.environ.get('XDG_STATE_HOME')
    root = Path(state) if state and os.path.isabs(state) else Path.home() / '.local/state'
    return root / 'clean-hub' / 'history.json'


def load_history():
    try:
        with history_path().open(encoding='utf-8') as source:
            entries = json.load(source)
        return entries if isinstance(entries, list) else []
    except (OSError, ValueError):
        return []


def save_history(estimated, outcomes):
    """Store counts per cleaner, retaining the most recent 100 runs."""
    path = history_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    entries = load_history()
    entries.append({'time': datetime.now(timezone.utc).isoformat(),
                    'estimated_bytes': estimated, 'cleaners': outcomes})
    fd, name = tempfile.mkstemp(prefix='.history-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as target:
            json.dump(entries[-100:], target)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)
