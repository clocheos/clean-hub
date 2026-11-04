import os

import pytest

from systemcleaner.core import system
from systemcleaner.helper.operations import InvalidRequest, Operations


class FakeRunner:
    def __init__(self, responses=None):
        self.responses = responses or {}
        self.calls = []

    def __call__(self, cmd, env=None):
        self.calls.append(cmd)
        for prefix, response in self.responses.items():
            if tuple(cmd[:len(prefix)]) == prefix:
                return response(cmd) if callable(response) else response
        return 0, ''


INSTALLED = {'bash', 'libold1', 'libold2', 'firefox',
             'linux-image-6.8.0-40-generic', 'linux-image-6.8.0-45-generic',
             'linux-image-6.8.0-47-generic'}


def make_ops(tmp_path, runner=None):
    archives = tmp_path / 'archives'
    archives.mkdir()
    journal = tmp_path / 'journal'
    journal.mkdir()
    return Operations(runner=runner or FakeRunner(),
                      apt_archives=str(archives), journal_dir=str(journal),
                      apt_state=lambda: (INSTALLED, {'libold1', 'libold2'}),
                      running_kernel=lambda: '6.8.0-47')


# APT cache

def test_delete_apt_cache_files(tmp_path):
    ops = make_ops(tmp_path)
    archives = tmp_path / 'archives'
    (archives / 'a_1.0_amd64.deb').write_text('x')
    (archives / 'lock').write_text('x')
    os.symlink('/etc/passwd', archives / 'evil.deb')
    outside = tmp_path / 'outside.deb'
    outside.write_text('x')

    results = ops.delete_apt_cache_files(['a_1.0_amd64.deb', 'missing.deb', 'lock',
                                          'evil.deb', '../outside.deb', '.hidden.deb'])
    ok = {name: ok for name, ok, _ in results}
    assert ok == {'a_1.0_amd64.deb': True, 'missing.deb': True, 'lock': False,
                  'evil.deb': False, '../outside.deb': False, '.hidden.deb': False}
    assert not (archives / 'a_1.0_amd64.deb').exists()
    assert (archives / 'lock').exists() and outside.exists()
    assert os.path.islink(archives / 'evil.deb')


# Packages

def test_remove_packages_allows_unneeded_and_old_kernels(tmp_path):
    runner = FakeRunner({('apt-get', '-s'): (0, 'Purg libold1 [1.0]\nPurg linux-image-6.8.0-40-generic [x]\n')})
    ops = make_ops(tmp_path, runner)
    ok, _ = ops.remove_packages(['libold1', 'linux-image-6.8.0-40-generic'])
    assert ok
    assert runner.calls[-1] == ['apt-get', '-y', '-q', 'purge', 'libold1', 'linux-image-6.8.0-40-generic']


@pytest.mark.parametrize('package', ['bash', 'firefox', 'linux-image-6.8.0-47-generic',
                                     # 6.8.0-45 is the fallback kernel
                                     'linux-image-6.8.0-45-generic'])
def test_remove_packages_refuses_others(tmp_path, package):
    runner = FakeRunner()
    with pytest.raises(InvalidRequest):
        make_ops(tmp_path, runner).remove_packages(['libold1', package])
    assert runner.calls == []


@pytest.mark.parametrize('name', ['-o', '--purge', 'foo;rm', 'Foo', ''])
def test_remove_packages_rejects_bad_names(tmp_path, name):
    with pytest.raises(InvalidRequest):
        make_ops(tmp_path).remove_packages([name])


def test_remove_packages_refuses_when_apt_would_take_more(tmp_path):
    runner = FakeRunner({('apt-get', '-s'): (0, 'Purg libold1 [1.0]\nRemv firefox [1.0]\n')})
    with pytest.raises(InvalidRequest, match='firefox'):
        make_ops(tmp_path, runner).remove_packages(['libold1'])
    assert len(runner.calls) == 1


def test_remove_packages_reports_apt_failure(tmp_path):
    runner = FakeRunner({('apt-get', '-s'): (0, 'Purg libold1\n'),
                         ('apt-get', '-y'): (100, 'E: Could not get lock')})
    ok, output = make_ops(tmp_path, runner).remove_packages(['libold1'])
    assert not ok and 'lock' in output


def test_purge_configs(tmp_path):
    status = 'ii  bash\nrc  oldpkg\nrc  other:i386\n'
    runner = FakeRunner({('dpkg-query',): (0, status)})
    ops = make_ops(tmp_path, runner)
    assert ops.purge_configs(['oldpkg', 'other:i386']) == (True, '')
    assert runner.calls[-1] == ['dpkg', '--purge', 'oldpkg', 'other:i386']

    with pytest.raises(InvalidRequest):
        ops.purge_configs(['bash'])


# Snaps

SNAP_LIST = '''Name     Version   Rev    Tracking         Publisher   Notes
core22   20240111  1122   latest/stable    canonical**  base,disabled
core22   20240408  1380   latest/stable    canonical**  base
firefox  130.0-2   4848   latest/stable/…  mozilla**    disabled
firefox  131.0-1   4955   latest/stable/…  mozilla**    -
'''


def test_parse_disabled_snaps():
    assert system.parse_disabled_snaps(SNAP_LIST) == [('core22', '1122', '20240111'),
                                                      ('firefox', '4848', '130.0-2')]


def test_remove_snap_revisions(tmp_path):
    runner = FakeRunner({('snap', 'list'): (0, SNAP_LIST)})
    results = make_ops(tmp_path, runner).remove_snap_revisions(
        [('firefox', '4848'), ('firefox', '4955'), ('core22', '1122'), ('--evil', '1'), ('core22', '1;x')])
    assert [ok for _, ok, _ in results] == [True, False, True, False, False]
    assert ['snap', 'remove', 'firefox', '--revision=4848'] in runner.calls
    assert ['snap', 'remove', 'firefox', '--revision=4955'] not in runner.calls


# Journal

def test_delete_journal_files(tmp_path):
    ops = make_ops(tmp_path)
    machine = tmp_path / 'journal' / 'abc123'
    machine.mkdir()
    archived = machine / 'system@0001-0002.journal'
    archived.write_text('x')
    active = machine / 'system.journal'
    active.write_text('x')
    dirty = machine / 'user-1000@0001.journal~'
    dirty.write_text('x')
    other = tmp_path / 'other@1.journal'
    other.write_text('x')

    results = ops.delete_journal_files([str(archived), str(active), str(dirty), str(other),
                                        str(machine / '..' / '..' / 'other@1.journal')])
    assert [ok for _, ok, _ in results] == [True, False, True, False, False]
    assert active.exists() and other.exists()
    assert not archived.exists() and not dirty.exists()


def test_list_archived_journal_files(tmp_path):
    machine = tmp_path / 'abc'
    machine.mkdir()
    for name in ('system.journal', 'system@1.journal', 'user-1000@2.journal', 'x.journal~'):
        (machine / name).write_text('xx')
    os.utime(machine / 'user-1000@2.journal', (0, 0))
    os.utime(machine / 'x.journal~', (0, 0))
    found = system.list_archived_journal_files(str(tmp_path), older_than_days=7)
    assert [os.path.basename(path) for path, _ in found] == ['user-1000@2.journal', 'x.journal~']
