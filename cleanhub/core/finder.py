"""Read-only large and duplicate file discovery on one filesystem."""

import hashlib
import os
import stat
from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class FileEntry:
    path: str
    size: int
    identity: tuple


def parse_extensions(text):
    return tuple('.' + part.strip().lower().lstrip('.') for part in text.split(',')
                 if part.strip().lstrip('.'))


def find_files(folder, extensions=(), duplicates=False, cancelled=lambda: False):
    """Return (results, skipped count). Duplicate groups contain verified hashes.

    Directory and file symlinks are ignored, as are other filesystems and
    hardlinks to an already visited inode. Files that change while read are skipped.
    """
    root = os.path.abspath(folder)
    root_stat = os.lstat(root)
    if not stat.S_ISDIR(root_stat.st_mode):
        raise ValueError('Choose a folder that is not a symbolic link')
    device = root_stat.st_dev
    entries, seen = [], set()
    errors = 0

    def onerror(_error):
        nonlocal errors
        errors += 1

    for current, dirs, files in os.walk(root, topdown=True, followlinks=False, onerror=onerror):
        if cancelled():
            return [], errors
        kept = []
        for name in dirs:
            try:
                info = os.lstat(os.path.join(current, name))
                if stat.S_ISDIR(info.st_mode) and info.st_dev == device:
                    kept.append(name)
            except OSError:
                errors += 1
        dirs[:] = kept
        for name in files:
            if cancelled():
                return [], errors
            if extensions and not name.lower().endswith(extensions):
                continue
            path = os.path.join(current, name)
            try:
                info = os.lstat(path)
            except OSError:
                errors += 1
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_dev != device:
                continue
            inode = (info.st_dev, info.st_ino)
            if inode in seen:
                continue
            seen.add(inode)
            entries.append(FileEntry(path, info.st_size,
                                     (info.st_dev, info.st_ino, info.st_size,
                                      info.st_mtime_ns, info.st_ctime_ns)))
    if not duplicates:
        return sorted(entries, key=lambda entry: (-entry.size, entry.path))[:200], errors

    by_size = defaultdict(list)
    for entry in entries:
        by_size[entry.size].append(entry)
    groups = []
    for candidates in by_size.values():
        if len(candidates) < 2:
            continue
        by_hash = defaultdict(list)
        for entry in candidates:
            if cancelled():
                return [], errors
            try:
                digest = hashlib.sha256()
                flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
                with os.fdopen(os.open(entry.path, flags), 'rb') as stream:
                    before = os.fstat(stream.fileno())
                    identity = (before.st_dev, before.st_ino, before.st_size,
                                before.st_mtime_ns, before.st_ctime_ns)
                    if not stat.S_ISREG(before.st_mode) or identity != entry.identity:
                        raise OSError('file changed')
                    while chunk := stream.read(1024 * 1024):
                        if cancelled():
                            return [], errors
                        digest.update(chunk)
                    after = os.fstat(stream.fileno())
                    if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != identity[2:]:
                        raise OSError('file changed')
                by_hash[digest.digest()].append(entry)
            except OSError:
                errors += 1
        groups.extend(group for group in by_hash.values() if len(group) > 1)
    groups.sort(key=lambda group: (-group[0].size, group[0].path))
    return groups, errors
