"""Base classes for cleaning plugins.

A plugin knows how to find one kind of cruft and how to clean it. Plugins are
plain Python objects: ``scan()`` and ``clean()`` are blocking and are meant to
run on a worker thread, so a front end only has to call them and show the
results.
"""

import logging
import os

from ubuntucleaner.core.cruft import CacheCruft, CleanResult
from ubuntucleaner.core.files import get_size, is_inside, remove_path

log = logging.getLogger(__name__)

SYSTEM = 'system'
PERSONAL = 'personal'
APPLICATION = 'application'
DEVELOPER = 'developer'


class Plugin:
    id = ''
    title = ''
    description = ''
    category = SYSTEM
    icon_name = 'edit-clear-symbolic'
    # Cleaning goes through the root helper and asks for the admin password.
    needs_root = False
    # An app that should be closed before cleaning: its name for the user,
    # and its names in /proc/PID/comm.
    app_name = ''
    process_names = ()

    def is_available(self):
        """False hides the plugin, e.g. when the app it cleans isn't installed."""
        return True

    def scan(self):
        """Return a list of Cruft objects."""
        return []

    def clean(self, items, helper=None):
        """Clean ``items`` and return a CleanResult for each one.

        Plugins that need root go through ``helper`` and let its HelperError
        (NotAuthorized when the password prompt is cancelled) propagate.
        """
        raise NotImplementedError

    def __repr__(self):
        return '<%s %s>' % (type(self).__name__, self.id)


class CachePlugin(Plugin):
    """Cleans the contents of one or more cache directories the user owns.

    Each entry directly inside a root becomes one item. Set ``targets`` to
    only offer some entries, for caches that sit next to settings.
    """
    category = APPLICATION
    icon_name = 'folder-symbolic'
    roots = ()
    targets = ()

    def get_roots(self):
        return [os.path.expanduser(root) for root in self.roots]

    def get_existing_roots(self):
        return [root for root in self.get_roots() if os.path.isdir(root)]

    def is_available(self):
        roots = self.get_existing_roots()
        if self.targets:
            return any(os.path.lexists(os.path.join(root, target))
                       for root in roots for target in self.targets)
        return bool(roots)

    def label_for(self, root, entry):
        if '/snap/' in root:
            return '%s (Snap)' % entry
        return entry

    def scan(self):
        items = []
        for root in self.get_existing_roots():
            try:
                entries = sorted(os.listdir(root))
            except OSError as e:
                log.warning('Cannot list %s: %s', root, e)
                continue
            if self.targets:
                entries = [entry for entry in entries if entry in self.targets]
            for entry in entries:
                path = os.path.join(root, entry)
                items.append(CacheCruft(key=path,
                                        name=self.label_for(root, entry),
                                        size=get_size(path),
                                        description=path))
        return items

    def clean(self, items, helper=None):
        roots = self.get_roots()
        results = []
        for item in items:
            path = item.key
            # Only ever delete things that sit inside one of our own roots.
            if not any(is_inside(path, root) for root in roots):
                results.append(CleanResult(item, False, 'Refusing to delete %s' % path))
                continue
            try:
                remove_path(path)
                results.append(CleanResult(item, True))
            except FileNotFoundError:
                results.append(CleanResult(item, True))
            except OSError as e:
                results.append(CleanResult(item, False, str(e)))
        return results

