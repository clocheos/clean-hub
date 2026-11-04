import os

import pytest

from systemcleaner.helper.operations import Operations
from systemcleaner.plugins import apps, developer, system


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('HOME', str(tmp_path))
    return tmp_path


def test_trash_removes_file_and_info(home):
    trash = home / '.local/share/Trash'
    (trash / 'files/folder').mkdir(parents=True)
    (trash / 'files/folder/a.txt').write_text('hello')
    (trash / 'files/b.txt').write_text('bye')
    (trash / 'info').mkdir()
    (trash / 'info/folder.trashinfo').write_text('[Trash Info]')
    (trash / 'info/b.txt.trashinfo').write_text('[Trash Info]')

    plugin = apps.TrashPlugin()
    assert plugin.is_available()
    items = plugin.scan()
    assert [i.name for i in items] == ['b.txt', 'folder']
    assert all(r.ok for r in plugin.clean(items))
    assert os.listdir(trash / 'files') == [] and os.listdir(trash / 'info') == []


def test_trash_refuses_outside_paths(home):
    (home / '.local/share/Trash/files').mkdir(parents=True)
    keep = home / 'keep.txt'
    keep.write_text('x')
    from systemcleaner.core.cruft import CacheCruft
    [result] = apps.TrashPlugin().clean([CacheCruft(key=str(keep), name='keep.txt')])
    assert not result.ok and keep.exists()


def test_brave_and_npm_targets(home):
    (home / '.cache/BraveSoftware/Brave-Browser/Default/Cache').mkdir(parents=True)
    (home / '.npm/_cacache').mkdir(parents=True)
    (home / '.npm/_logs').mkdir(parents=True)
    assert [i.name for i in apps.BraveCachePlugin().scan()] == ['Default']
    assert [i.name for i in developer.NpmCachePlugin().scan()] == ['_cacache']


@pytest.mark.parametrize('text,size', [('1.2GB', 1_200_000_000), ('532.1MB (40%)', 532_100_000),
                                       ('0B', 0), ('12kB', 12_000), ('nonsense', 0)])
def test_parse_docker_size(text, size):
    assert developer.parse_docker_size(text) == size


class FakeDocker:
    def __init__(self):
        self.calls = []

    def __call__(self, cmd, env=None, timeout=None):
        self.calls.append(cmd)
        if cmd[:3] == ['docker', 'image', 'ls']:
            return 0, 'sha256abc\t2 weeks ago\t120MB\n'
        if cmd[:3] == ['docker', 'system', 'df']:
            return 0, 'Images\t1GB (50%)\nBuild Cache\t2.5GB\n'
        return 0, ''


def test_docker_scan_and_clean():
    runner = FakeDocker()
    plugin = developer.DockerPlugin(runner=runner)
    items = plugin.scan()
    assert [(i.key, i.size) for i in items] == [('sha256abc', 120_000_000), ('build-cache', 2_500_000_000)]
    assert all(r.ok for r in plugin.clean(items))
    assert ['docker', 'image', 'rm', 'sha256abc'] in runner.calls
    assert ['docker', 'builder', 'prune', '--force'] in runner.calls


def test_crash_reports_scan(tmp_path):
    (tmp_path / '_usr_bin_foo.1000.crash').write_text('x' * 5)
    (tmp_path / '_usr_bin_foo.1000.upload').write_text('')
    (tmp_path / 'notes.txt').write_text('')
    plugin = system.CrashReportsPlugin()
    plugin.crash_dir = str(tmp_path)
    assert [(i.key, i.size) for i in plugin.scan()] == [('_usr_bin_foo.1000.crash', 5),
                                                        ('_usr_bin_foo.1000.upload', 0)]


def test_helper_deletes_only_crash_reports(tmp_path):
    crash = tmp_path / 'crash'
    crash.mkdir()
    (crash / 'a.crash').write_text('x')
    (crash / 'keep.txt').write_text('x')
    os.symlink('/etc/passwd', crash / 'evil.crash')
    ops = Operations(crash_dir=str(crash))
    results = ops.delete_crash_reports(['a.crash', 'keep.txt', 'evil.crash', '../x.crash', '.hidden.crash'])
    assert [ok for _, ok, _ in results] == [True, False, False, False, False]
    assert (crash / 'keep.txt').exists() and os.path.islink(crash / 'evil.crash')
