"""System-wide cleaning. Everything here except Flatpak goes through the root
helper, which asks for the admin password.
"""

import glob
import logging
import os
import shutil

from ubuntucleaner.core import kernels, system
from ubuntucleaner.core.cruft import CleanResult, Cruft, PackageCruft, SnapRevisionCruft
from ubuntucleaner.core.plugin import SYSTEM, Plugin
from ubuntucleaner.i18n import _

log = logging.getLogger(__name__)


def _results_from_helper(items, helper_results):
    """Match the helper's (key, ok, message) answers back to our items."""
    by_key = {key: (ok, message) for key, ok, message in helper_results}
    results = []
    for item in items:
        ok, message = by_key.get(item.key, (False, 'No answer from the helper'))
        results.append(CleanResult(item, ok, message))
    return results


def _all_or_nothing(items, ok, output):
    message = '' if ok else output.strip()[-2000:]
    return [CleanResult(item, ok, message) for item in items]


def _apt_available():
    try:
        import apt  # noqa: F401
    except ImportError:
        return False
    return True


class AptCachePlugin(Plugin):
    id = 'apt-cache'
    title = _('APT Cache')
    description = _('Downloaded package files that are already installed')
    category = SYSTEM
    icon_name = 'folder-download-symbolic'
    needs_root = True

    archives = system.APT_ARCHIVES

    def is_available(self):
        return os.path.isdir(self.archives)

    def scan(self):
        items = []
        for path in sorted(glob.glob(os.path.join(self.archives, '*.deb'))):
            if os.path.isfile(path) and not os.path.islink(path):
                name = os.path.basename(path)
                items.append(Cruft(key=name, name=name, size=os.path.getsize(path),
                                   icon_name='package-x-generic-symbolic'))
        return items

    def clean(self, items, helper=None):
        return _results_from_helper(items, helper.delete_apt_cache_files([i.key for i in items]))


class _PackagePlugin(Plugin):
    category = SYSTEM
    icon_name = 'package-x-generic-symbolic'
    needs_root = True

    def is_available(self):
        return _apt_available()

    def _open_cache(self):
        import apt
        return apt.Cache()

    def _package_cruft(self, pkg):
        installed = pkg.installed
        return PackageCruft(key=pkg.name, name=pkg.name, size=installed.installed_size,
                            description=installed.summary or '')

    def clean(self, items, helper=None):
        ok, output = helper.remove_packages([item.key for item in items])
        return _all_or_nothing(items, ok, output)


class UnneededPackagesPlugin(_PackagePlugin):
    id = 'unneeded-packages'
    title = _('Unneeded Packages')
    description = _('Packages installed as dependencies that nothing needs any more')

    def scan(self):
        cache = self._open_cache()
        items = []
        for pkg in cache:
            # Kernels are left to the Old Kernels plugin, which keeps a fallback.
            if pkg.is_installed and pkg.is_auto_removable and not kernels.package_version(pkg.name):
                items.append(self._package_cruft(pkg))
        return sorted(items, key=lambda item: item.name)


class OldKernelsPlugin(_PackagePlugin):
    id = 'old-kernels'
    title = _('Old Kernels')
    description = _('Kernels older than the one running, keeping one older kernel as a fallback')

    def scan(self):
        cache = self._open_cache()
        installed = [pkg.name for pkg in cache if pkg.is_installed]
        old = kernels.find_old_kernel_packages(installed, kernels.get_running_version())
        return [self._package_cruft(cache[name]) for name in old]


class PackageConfigsPlugin(Plugin):
    id = 'package-configs'
    title = _('Package Configs')
    description = _('Settings left behind by packages that were removed')
    category = SYSTEM
    icon_name = 'text-x-generic-symbolic'
    needs_root = True

    def is_available(self):
        return bool(shutil.which('dpkg-query'))

    def scan(self):
        return [Cruft(key=name, name=name, icon_name=self.icon_name)
                for name in system.get_config_only_packages()]

    def clean(self, items, helper=None):
        ok, output = helper.purge_configs([item.key for item in items])
        return _all_or_nothing(items, ok, output)


class SnapRevisionsPlugin(Plugin):
    id = 'snap-revisions'
    title = _('Old Snap Revisions')
    description = _('Disabled snap versions kept after an update')
    category = SYSTEM
    icon_name = 'package-x-generic-symbolic'
    needs_root = True

    snaps_dir = system.SNAPS_DIR

    def is_available(self):
        return bool(shutil.which('snap'))

    def scan(self):
        items = []
        for name, revision, version in system.get_disabled_snap_revisions():
            path = os.path.join(self.snaps_dir, '%s_%s.snap' % (name, revision))
            size = os.path.getsize(path) if os.path.isfile(path) else 0
            items.append(SnapRevisionCruft(key='%s/%s' % (name, revision),
                                           name='%s %s' % (name, version),
                                           description=_('Revision %s') % revision,
                                           size=size, snap=name, revision=revision))
        return items

    def clean(self, items, helper=None):
        answers = helper.remove_snap_revisions([(item.snap, item.revision) for item in items])
        return _results_from_helper(items, answers)


class JournalLogsPlugin(Plugin):
    id = 'journal-logs'
    title = _('Old System Logs')
    description = _('Archived system journal files older than a week')
    category = SYSTEM
    icon_name = 'text-x-generic-symbolic'
    needs_root = True

    journal_dir = system.JOURNAL_DIR
    older_than_days = 7

    def is_available(self):
        return os.path.isdir(self.journal_dir)

    def scan(self):
        return [Cruft(key=path, name=os.path.basename(path), size=size,
                      description=path, icon_name=self.icon_name)
                for path, size in system.list_archived_journal_files(self.journal_dir,
                                                                     self.older_than_days)]

    def clean(self, items, helper=None):
        return _results_from_helper(items, helper.delete_journal_files([i.key for i in items]))


class FlatpakUnusedPlugin(Plugin):
    """Runtimes and extensions no installed app uses any more.

    This one doesn't need the root helper: user installations are the
    user's own, and for the system installation flatpak asks polkit itself.
    """
    id = 'flatpak-unused'
    title = _('Unused Flatpak Runtimes')
    description = _('Runtimes and extensions that no installed app uses')
    category = SYSTEM
    icon_name = 'application-x-addon-symbolic'

    def _flatpak(self):
        import gi
        gi.require_version('Flatpak', '1.0')
        from gi.repository import Flatpak
        return Flatpak

    def is_available(self):
        if not shutil.which('flatpak'):
            return False
        try:
            self._flatpak()
        except (ImportError, ValueError):
            return False
        return True

    def _installations(self):
        Flatpak = self._flatpak()
        installations = []
        try:
            installations.append(Flatpak.Installation.new_user(None))
        except Exception as e:
            log.debug('No user flatpak installation: %s', e)
        try:
            installations.extend(Flatpak.get_system_installations(None))
        except Exception as e:
            log.debug('No system flatpak installations: %s', e)
        return installations

    def scan(self):
        items = []
        for installation in self._installations():
            if installation.get_is_user():
                location = '--user'
            elif installation.get_id() == 'default':
                location = '--system'
            else:
                location = '--installation=%s' % installation.get_id()
            for ref in installation.list_unused_refs(None, None):
                ref_name = ref.format_ref()
                items.append(Cruft(key='%s %s' % (location, ref_name),
                                   name=ref.get_name(),
                                   description=ref_name,
                                   size=ref.get_installed_size(),
                                   icon_name=self.icon_name))
        return items

    def clean(self, items, helper=None, runner=system.run):
        by_location = {}
        for item in items:
            location, ref = item.key.split(' ', 1)
            by_location.setdefault(location, []).append((item, ref))

        results = []
        for location, entries in by_location.items():
            code, output = runner(['flatpak', 'uninstall', '--noninteractive', '-y', location] +
                                  [ref for _item, ref in entries])
            results.extend(_all_or_nothing([item for item, _ref in entries], code == 0, output))
        return results


class CrashReportsPlugin(Plugin):
    id = 'crash-reports'
    title = _('Crash Reports')
    description = _('Reports apport saved after apps crashed')
    category = SYSTEM
    icon_name = 'dialog-warning-symbolic'
    needs_root = True

    crash_dir = system.CRASH_DIR

    def is_available(self):
        return os.path.isdir(self.crash_dir)

    def scan(self):
        return [Cruft(key=os.path.basename(path), name=os.path.basename(path), size=size,
                      icon_name='text-x-generic-symbolic')
                for path, size in system.list_crash_reports(self.crash_dir)]

    def clean(self, items, helper=None):
        return _results_from_helper(items, helper.delete_crash_reports([i.key for i in items]))
