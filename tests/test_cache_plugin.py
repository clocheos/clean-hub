import os

import pytest

from systemcleaner.core.cruft import CacheCruft
from systemcleaner.core.plugin import CachePlugin
from systemcleaner.plugins import apps


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    return tmp_path


def write(path, size):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'x' * size)


def test_scan_lists_entries_with_sizes(home):
    write(home / '.cache/thumbnails/normal/a.png', 100)
    write(home / '.cache/thumbnails/normal/b.png', 50)
    write(home / '.cache/thumbnails/large/c.png', 10)

    plugin = apps.ThumbnailCachePlugin()
    assert plugin.is_available()
    items = plugin.scan()
    assert [i.name for i in items] == ['large', 'normal']
    assert items[1].size >= 150


def test_not_available_without_cache(home):
    assert not apps.ChromeCachePlugin().is_available()


def test_snap_root_is_labelled(home):
    write(home / '.cache/mozilla/firefox/abc.default/cache2/x', 1)
    write(home / 'snap/firefox/common/.cache/mozilla/firefox/def.default/cache2/x', 1)
    names = [i.name for i in apps.FirefoxCachePlugin().scan()]
    assert names == ['abc.default', 'def.default (Snap)']


def test_targets_only(home):
    write(home / '.googleearth/Cache/dbCache.dat', 10)
    write(home / '.googleearth/myplaces.kml', 10)
    plugin = apps.GoogleEarthCachePlugin()
    assert plugin.is_available()
    assert [i.name for i in plugin.scan()] == ['Cache']


def test_clean_removes_files_and_dirs(home):
    write(home / '.cache/chromium/Default/Cache/data', 10)
    write(home / '.cache/chromium/stray-file', 10)
    plugin = apps.ChromiumCachePlugin()
    results = plugin.clean(plugin.scan())
    assert all(r.ok for r in results)
    assert os.listdir(home / '.cache/chromium') == []


def test_clean_does_not_follow_symlinks(home):
    precious = home / 'Documents/precious.txt'
    write(precious, 10)
    (home / '.cache/thumbnails').mkdir(parents=True)
    os.symlink(home / 'Documents', home / '.cache/thumbnails/link')

    plugin = apps.ThumbnailCachePlugin()
    results = plugin.clean(plugin.scan())
    assert all(r.ok for r in results)
    assert precious.exists()
    assert not (home / '.cache/thumbnails/link').exists()


def test_clean_refuses_paths_outside_roots(home):
    precious = home / 'precious.txt'
    write(precious, 10)
    (home / '.cache/thumbnails').mkdir(parents=True)

    plugin = apps.ThumbnailCachePlugin()
    for path in (str(precious), str(home / '.cache/thumbnails/../../precious.txt'),
                 str(home / '.cache/thumbnails')):
        [result] = plugin.clean([CacheCruft(key=path, name='x')])
        assert not result.ok
    assert precious.exists()


class _Plugin(CachePlugin):
    roots = ('~/c',)


def test_missing_entry_counts_as_cleaned(home):
    (home / 'c').mkdir()
    [result] = _Plugin().clean([CacheCruft(key=str(home / 'c/gone'), name='gone')])
    assert result.ok
