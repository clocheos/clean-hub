import os
import shutil

from systemcleaner.i18n import _, ngettext


def format_size(size):
    """Format a byte count like '13 bytes', '4.1 MB'."""
    try:
        size = float(size)
    except (TypeError, ValueError):
        size = 0

    if size < 1024:
        return ngettext('%(size)d byte', '%(size)d bytes', int(size)) % {'size': size}
    if size < 1024 ** 2:
        return _('%.1f KB') % (size / 1024)
    if size < 1024 ** 3:
        return _('%.1f MB') % (size / 1024 ** 2)
    return _('%.1f GB') % (size / 1024 ** 3)


def get_size(path):
    """Disk usage of a file or a whole tree in bytes, without following links."""
    try:
        st = os.lstat(path)
    except OSError:
        return 0

    if not os.path.isdir(path) or os.path.islink(path):
        return st.st_size

    total = 0
    for root, dirs, files in os.walk(path, onerror=lambda e: None):
        for name in files + dirs:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def is_inside(path, root):
    """True when ``path`` is strictly inside ``root`` once both are resolved."""
    root = os.path.realpath(root)
    parent = os.path.realpath(os.path.dirname(os.path.abspath(path)))
    return parent == root or parent.startswith(root + os.sep)


def remove_path(path):
    """Delete a file, a symlink or a directory tree."""
    if os.path.islink(path) or not os.path.isdir(path):
        os.remove(path)
    else:
        shutil.rmtree(path)
