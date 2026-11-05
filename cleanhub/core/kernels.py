"""Working out which installed kernel packages are old.

This is shared by the Old Kernels plugin, which lists packages, and by the
root helper, which checks the list again before it removes anything.
"""

import os
import re

# A versioned kernel package carries the ABI version, e.g.
#   linux-image-6.8.0-45-generic, linux-modules-extra-6.8.0-45-generic,
#   linux-headers-6.8.0-45, linux-hwe-6.8-tools-6.8.0-45
# Meta packages such as linux-image-generic have no version and never match.
KERNEL_VERSION_RE = re.compile(r'-(\d+\.\d+\.\d+-\d+)(?:-[a-z0-9]+)*$')
RUNNING_VERSION_RE = re.compile(r'^(\d+\.\d+\.\d+-\d+)')


def get_running_version():
    """ABI version of the running kernel, e.g. '6.8.0-45'."""
    match = RUNNING_VERSION_RE.match(os.uname().release)
    return match.group(1) if match else None


def package_version(name):
    """Kernel ABI version in a package name, or None when it has none."""
    if not name.startswith('linux-'):
        return None
    match = KERNEL_VERSION_RE.search(name)
    return match.group(1) if match else None


def version_key(version):
    return tuple(int(part) for part in re.split(r'[.-]', version))


def find_old_kernel_packages(installed_names, running_version, keep_fallback=True):
    """Pick the kernel packages that are safe to remove.

    Never picks the running kernel or anything newer than it (a newer one may
    be waiting for a reboot). With ``keep_fallback`` the newest kernel older
    than the running one is also kept, so there is still something to boot
    if the running kernel breaks.
    """
    if not running_version:
        return []

    running = version_key(running_version)
    versions = {}
    for name in installed_names:
        version = package_version(name)
        if version:
            versions.setdefault(version, []).append(name)

    older = sorted((v for v in versions if version_key(v) < running), key=version_key)
    if keep_fallback and older:
        older = older[:-1]

    return sorted(name for version in older for name in versions[version])
