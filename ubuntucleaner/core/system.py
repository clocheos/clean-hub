"""Read-only queries about packages, snaps and logs.

Both the plugins (running as the user) and the root helper (checking a
request again before acting on it) use these.
"""

import logging
import os
import re
import subprocess
import time

log = logging.getLogger(__name__)

APT_ARCHIVES = '/var/cache/apt/archives'
JOURNAL_DIR = '/var/log/journal'
SNAPS_DIR = '/var/lib/snapd/snaps'
CRASH_DIR = '/var/crash'

ARCHIVED_JOURNAL_RE = re.compile(r'^[^/]+@[^/]+\.journal~?$|^[^/]+\.journal~$')
CRASH_REPORT_RE = re.compile(r'^[^/.][^/]*\.(crash|upload|uploaded)$')


def run(cmd, env=None, timeout=None):
    """Run a command, return (returncode, stdout and stderr together)."""
    full_env = dict(os.environ, LC_ALL='C.UTF-8', LANG='C.UTF-8')
    if env:
        full_env.update(env)
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, text=True, env=full_env, timeout=timeout)
    except OSError as e:
        return 127, str(e)
    except subprocess.TimeoutExpired:
        return 124, '%s timed out' % cmd[0]
    return proc.returncode, proc.stdout


def get_apt_state():
    """Return (installed package names, auto-removable package names)."""
    import apt

    cache = apt.Cache()
    installed, removable = set(), set()
    for pkg in cache:
        if pkg.is_installed:
            installed.add(pkg.name)
            if pkg.is_auto_removable:
                removable.add(pkg.name)
    return installed, removable


def get_config_only_packages(runner=run):
    """Packages that were removed but still have config files (dpkg 'rc')."""
    code, output = runner(['dpkg-query', '-W', '-f=${db:Status-Abbrev} ${binary:Package}\n'])
    if code != 0:
        log.warning('dpkg-query failed: %s', output)
        return []
    packages = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == 'rc':
            packages.append(parts[1])
    return sorted(packages)


def parse_disabled_snaps(output):
    """(name, revision, version) for each disabled revision in `snap list --all`."""
    revisions = []
    lines = output.splitlines()
    for line in lines[1:]:
        parts = line.split()
        # Name Version Rev Tracking Publisher Notes
        if len(parts) >= 6 and 'disabled' in parts[-1].split(','):
            revisions.append((parts[0], parts[2], parts[1]))
    return revisions


def get_disabled_snap_revisions(runner=run):
    code, output = runner(['snap', 'list', '--all'])
    if code != 0:
        return []
    return parse_disabled_snaps(output)


def list_archived_journal_files(journal_dir=JOURNAL_DIR, older_than_days=7, now=None):
    """Archived journal files (never the ones journald is writing to)."""
    now = now if now is not None else time.time()
    cutoff = now - older_than_days * 86400
    files = []
    try:
        machine_dirs = os.listdir(journal_dir)
    except OSError:
        return files
    for machine in sorted(machine_dirs):
        machine_dir = os.path.join(journal_dir, machine)
        try:
            names = sorted(os.listdir(machine_dir))
        except OSError:
            continue
        for name in names:
            path = os.path.join(machine_dir, name)
            if not ARCHIVED_JOURNAL_RE.match(name):
                continue
            try:
                st = os.lstat(path)
            except OSError:
                continue
            if os.path.isfile(path) and not os.path.islink(path) and st.st_mtime < cutoff:
                files.append((path, st.st_size))
    return files


def running_process_names(proc='/proc'):
    """Short names (/proc/PID/comm) of everything the system is running."""
    names = set()
    try:
        pids = [entry for entry in os.listdir(proc) if entry.isdigit()]
    except OSError:
        return names
    for pid in pids:
        try:
            with open(os.path.join(proc, pid, 'comm')) as f:
                names.add(f.read().strip())
        except OSError:
            pass
    return names


def list_crash_reports(crash_dir=CRASH_DIR):
    """(path, size) of crash reports apport left in /var/crash."""
    reports = []
    try:
        names = sorted(os.listdir(crash_dir))
    except OSError:
        return reports
    for name in names:
        path = os.path.join(crash_dir, name)
        if CRASH_REPORT_RE.match(name) and os.path.isfile(path) and not os.path.islink(path):
            try:
                reports.append((path, os.lstat(path).st_size))
            except OSError:
                pass
    return reports
