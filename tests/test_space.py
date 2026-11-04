from collections import namedtuple

from systemcleaner.core.cruft import CacheCruft, Cruft
from systemcleaner.core.space import disk_overview

Usage = namedtuple('Usage', 'total used free')
USAGE = {'/': Usage(100, 60, 40), '/home/me': Usage(500, 100, 400)}


def device_same(path):
    return 1


def device_split(path):
    return 2 if path.startswith('/home') else 1


def test_single_disk_counts_everything():
    items = [Cruft('pkg', 'pkg', 5), CacheCruft('/home/me/.cache/x', 'x', 7)]
    [disk] = disk_overview(items, home='/home/me', usage=USAGE.get, device=device_same)
    assert (disk.path, disk.cleanable, disk.other_used, disk.free) == ('/', 12, 48, 40)


def test_separate_home_disk():
    items = [Cruft('pkg', 'pkg', 5), CacheCruft('/home/me/.cache/x', 'x', 7)]
    root, home = disk_overview(items, home='/home/me', usage=USAGE.get, device=device_split)
    assert (root.cleanable, home.cleanable, home.is_home) == (5, 7, True)


def test_cleanable_never_exceeds_used():
    [disk] = disk_overview([Cruft('big', 'big', 999)], home='/home/me',
                           usage=USAGE.get, device=device_same)
    assert disk.cleanable == 60 and disk.other_used == 0
