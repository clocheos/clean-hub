import json
from types import SimpleNamespace

from cleanhub.core import history
from cleanhub.core.space import free_space_changes, free_space_snapshot


def test_history_is_private_bounded_and_preserves_summaries(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path))
    for number in range(102):
        history.save_history(number, {'cache': {'cleaned': 1, 'failed': 0, 'skipped': 0}})
    entries = history.load_history()
    assert len(entries) == 100
    assert entries[0]['estimated_bytes'] == 2
    assert entries[-1]['cleaners']['cache']['cleaned'] == 1
    assert history.history_path().stat().st_mode & 0o777 == 0o600
    assert json.loads(history.history_path().read_text()) == entries


def test_free_space_changes_deduplicate_and_ignore_unavailable_mounts():
    devices = {'/': 1, '/home/user': 2}
    values = {'/': 100, '/home/user': 200}
    stat = lambda path: SimpleNamespace(st_dev=devices[path])
    usage = lambda path: SimpleNamespace(free=values[path])
    before = free_space_snapshot('/home/user', usage, stat)
    values['/'] = 120
    values['/home/user'] = 190
    after = free_space_snapshot('/home/user', usage, stat)
    assert free_space_changes(before, after) == [('/', 20), ('/home/user', -10)]
    devices['/home/user'] = 1
    assert len(free_space_snapshot('/home/user', usage, stat)) == 1
    assert free_space_changes(before, {}) == []
