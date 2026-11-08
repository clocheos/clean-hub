"""Disk space figures for the overview at the top of the window."""

import os
import shutil
from dataclasses import dataclass

from cleanhub.core.cruft import CacheCruft


@dataclass
class DiskSpace:
    path: str
    total: int
    used: int
    free: int
    cleanable: int = 0
    is_home: bool = False

    @property
    def other_used(self):
        """Used space that cleaning won't give back."""
        return max(self.used - self.cleanable, 0)


def _device(path):
    # The item may already be gone; fall back to the nearest folder that exists.
    while path and path != os.sep:
        try:
            return os.stat(path).st_dev
        except OSError:
            path = os.path.dirname(path)
    return os.stat(os.sep).st_dev


def disk_overview(items, home=None, usage=shutil.disk_usage, device=_device):
    """One DiskSpace for the system disk, plus one for /home if it's separate.

    ``items`` are Cruft objects. Cache items count towards the disk they sit
    on; everything else (packages, logs, the APT cache) is on the system disk.
    """
    home = home or os.path.expanduser('~')
    root_dev = device(os.sep)
    home_dev = device(home)

    disks = {root_dev: DiskSpace(os.sep, *usage(os.sep))}
    if home_dev != root_dev:
        disks[home_dev] = DiskSpace(home, *usage(home), is_home=True)

    for item in items:
        dev = device(item.path) if isinstance(item, CacheCruft) else root_dev
        disk = disks.get(dev)
        if disk:
            disk.cleanable += item.size

    for disk in disks.values():
        disk.cleanable = min(disk.cleanable, disk.used)
    return list(disks.values())


def free_space_snapshot(home=None, usage=shutil.disk_usage, stat=os.stat):
    """Observe root and home, deduplicated by device; never scan other mounts."""
    home = home or os.path.expanduser('~')
    result = {}
    for path in (os.sep, home):
        try:
            dev = stat(path).st_dev
            if dev not in result:
                result[dev] = (path, usage(path).free)
        except OSError:
            continue
    return result


def free_space_changes(before, after):
    return [(path, after[dev][1] - free) for dev, (path, free) in before.items()
            if dev in after and after[dev][0] == path]
