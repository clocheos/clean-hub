from cleanhub.core import settings


def test_excluded_cleaners_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path))
    assert settings.load_excluded() == set()
    settings.save_excluded({'firefox', 'apt-cache'})
    assert settings.load_excluded() == {'firefox', 'apt-cache'}
    assert (tmp_path / 'clean-hub' / 'settings.json').stat().st_mode & 0o777 == 0o600


def test_invalid_settings_are_ignored(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path))
    path = tmp_path / 'clean-hub' / 'settings.json'
    path.parent.mkdir()
    path.write_text('{invalid')
    assert settings.load_excluded() == set()
