"""The things a plugin finds and can clean up.

These are plain data objects with no GTK in them, so plugins can be scanned
from a worker thread and the same objects can be shown by any front end.
"""

import os
from dataclasses import dataclass, field

from systemcleaner.core.files import format_size


@dataclass(eq=False)
class Cruft:
    """One item that can be cleaned.

    ``key`` is what the cleaning code acts on (a path, a package name...),
    ``name`` is what the user sees.
    """
    key: str
    name: str
    size: int = 0
    description: str = ''
    icon_name: str = 'edit-clear-symbolic'

    def get_size_display(self):
        return format_size(self.size) if self.size else ''


@dataclass(eq=False)
class CacheCruft(Cruft):
    """A file or directory in a cache that the user owns."""
    icon_name: str = 'folder-symbolic'

    @property
    def path(self):
        return self.key

    def is_dir(self):
        return os.path.isdir(self.key) and not os.path.islink(self.key)


@dataclass(eq=False)
class PackageCruft(Cruft):
    """An installed package, removed through the root helper."""
    icon_name: str = 'package-x-generic-symbolic'

    @property
    def package_name(self):
        return self.key


@dataclass(eq=False)
class SnapRevisionCruft(Cruft):
    """A disabled snap revision that snapd keeps around."""
    snap: str = ''
    revision: str = ''
    icon_name: str = 'package-x-generic-symbolic'


@dataclass
class CleanResult:
    """What happened when one item was cleaned."""
    cruft: Cruft
    ok: bool
    message: str = ''


@dataclass
class ScanResult:
    plugin_id: str
    items: list = field(default_factory=list)
    error: str = ''

    @property
    def total_size(self):
        return sum(item.size for item in self.items)
