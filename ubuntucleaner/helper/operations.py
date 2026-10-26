"""What the root helper actually does.

Every request is checked again here, as root, so a caller can only ever
delete what the app itself would have offered: .deb files in the APT cache,
auto-removable packages, old kernels, leftover package configs, disabled snap
revisions, crash reports in /var/crash and archived journal files.
"""

import logging
import os
import re

from ubuntucleaner.core import kernels, system

log = logging.getLogger(__name__)

PACKAGE_RE = re.compile(r'^[a-z0-9][a-z0-9+.-]+(:[a-z0-9-]+)?$')
SNAP_NAME_RE = re.compile(r'^[a-z0-9](?:-?[a-z0-9])*$')
SNAP_REVISION_RE = re.compile(r'^x?[0-9]+$')
APT_SIMULATE_RE = re.compile(r'^(?:Remv|Purg) (\S+)')


class InvalidRequest(Exception):
    pass


class Operations:
    def __init__(self, runner=system.run, apt_archives=system.APT_ARCHIVES,
                 journal_dir=system.JOURNAL_DIR, crash_dir=system.CRASH_DIR,
                 apt_state=system.get_apt_state,
                 running_kernel=kernels.get_running_version):
        self.run = runner
        self.apt_archives = apt_archives
        self.journal_dir = journal_dir
        self.crash_dir = crash_dir
        self.apt_state = apt_state
        self.running_kernel = running_kernel

    # APT cache

    def delete_apt_cache_files(self, file_names):
        results = []
        for name in file_names:
            if '/' in name or name.startswith('.') or not name.endswith('.deb'):
                results.append((name, False, 'Not a package file in the APT cache'))
                continue
            path = os.path.join(self.apt_archives, name)
            if os.path.islink(path) or (os.path.exists(path) and not os.path.isfile(path)):
                results.append((name, False, 'Not a regular file'))
                continue
            try:
                os.remove(path)
                results.append((name, True, ''))
            except FileNotFoundError:
                results.append((name, True, ''))
            except OSError as e:
                results.append((name, False, str(e)))
        return results

    # Packages

    def removable_packages(self):
        installed, auto_removable = self.apt_state()
        old_kernels = kernels.find_old_kernel_packages(installed, self.running_kernel())
        return set(auto_removable) | set(old_kernels)

    def remove_packages(self, packages):
        packages = sorted(set(packages))
        if not packages:
            return True, ''
        self._check_package_names(packages)

        allowed = self.removable_packages()
        refused = [p for p in packages if p not in allowed]
        if refused:
            raise InvalidRequest('Not unneeded packages or old kernels: %s' % ', '.join(refused))

        # Make sure apt wouldn't take anything else with it.
        code, output = self.run(['apt-get', '-s', '-q', 'purge'] + packages)
        if code != 0:
            return False, output
        would_remove = {m.group(1).split(':')[0] for m in map(APT_SIMULATE_RE.match, output.splitlines()) if m}
        extra = sorted(would_remove - {p.split(':')[0] for p in packages})
        if extra:
            raise InvalidRequest('Removing these would also remove: %s' % ', '.join(extra))

        code, output = self.run(['apt-get', '-y', '-q', 'purge'] + packages,
                                env={'DEBIAN_FRONTEND': 'noninteractive'})
        return code == 0, output

    def purge_configs(self, packages):
        packages = sorted(set(packages))
        if not packages:
            return True, ''
        self._check_package_names(packages)

        config_only = set(system.get_config_only_packages(self.run))
        refused = [p for p in packages if p not in config_only]
        if refused:
            raise InvalidRequest('Not removed packages with leftover configs: %s' % ', '.join(refused))

        code, output = self.run(['dpkg', '--purge'] + packages,
                                env={'DEBIAN_FRONTEND': 'noninteractive'})
        return code == 0, output

    def _check_package_names(self, packages):
        bad = [p for p in packages if not PACKAGE_RE.match(p)]
        if bad:
            raise InvalidRequest('Invalid package names: %s' % ', '.join(bad))

    # Snaps

    def remove_snap_revisions(self, revisions):
        disabled = {(name, rev) for name, rev, _version in system.get_disabled_snap_revisions(self.run)}
        results = []
        for name, revision in revisions:
            key = '%s/%s' % (name, revision)
            if not SNAP_NAME_RE.match(name) or not SNAP_REVISION_RE.match(revision):
                results.append((key, False, 'Invalid snap or revision'))
            elif (name, revision) not in disabled:
                results.append((key, False, 'Not a disabled revision'))
            else:
                code, output = self.run(['snap', 'remove', name, '--revision=%s' % revision])
                results.append((key, code == 0, output.strip() if code else ''))
        return results

    # Crash reports

    def delete_crash_reports(self, file_names):
        results = []
        for name in file_names:
            path = os.path.join(self.crash_dir, name)
            if '/' in name or not system.CRASH_REPORT_RE.match(name):
                results.append((name, False, 'Not a crash report'))
            elif os.path.islink(path) or (os.path.exists(path) and not os.path.isfile(path)):
                results.append((name, False, 'Not a regular file'))
            else:
                try:
                    os.remove(path)
                    results.append((name, True, ''))
                except FileNotFoundError:
                    results.append((name, True, ''))
                except OSError as e:
                    results.append((name, False, str(e)))
        return results

    # Journal

    def delete_journal_files(self, paths):
        root = os.path.realpath(self.journal_dir)
        results = []
        for path in paths:
            name = os.path.basename(path)
            machine_dir = os.path.dirname(os.path.abspath(path))
            if (os.path.realpath(os.path.dirname(machine_dir)) != root
                    or os.path.islink(machine_dir)
                    or not system.ARCHIVED_JOURNAL_RE.match(name)):
                results.append((path, False, 'Not an archived journal file'))
                continue
            if os.path.islink(path) or (os.path.exists(path) and not os.path.isfile(path)):
                results.append((path, False, 'Not a regular file'))
                continue
            try:
                os.remove(path)
                results.append((path, True, ''))
            except FileNotFoundError:
                results.append((path, True, ''))
            except OSError as e:
                results.append((path, False, str(e)))
        return results
