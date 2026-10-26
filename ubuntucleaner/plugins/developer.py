"""Caches left by developer tools."""

import re
import shutil

from ubuntucleaner.core import system
from ubuntucleaner.core.cruft import CleanResult, Cruft
from ubuntucleaner.core.plugin import DEVELOPER, CachePlugin, Plugin
from ubuntucleaner.i18n import _


class PipCachePlugin(CachePlugin):
    id = 'pip-cache'
    title = _('pip Cache')
    description = _('Python packages pip downloaded')
    category = DEVELOPER
    roots = ('~/.cache/pip',)


class NpmCachePlugin(CachePlugin):
    id = 'npm-cache'
    title = _('npm Cache')
    description = _('JavaScript packages npm downloaded')
    category = DEVELOPER
    roots = ('~/.npm',)
    targets = ('_cacache', '_npx')


class YarnCachePlugin(CachePlugin):
    id = 'yarn-cache'
    title = _('Yarn Cache')
    description = _('JavaScript packages Yarn downloaded')
    category = DEVELOPER
    roots = ('~/.cache/yarn',)


DOCKER_SIZE_RE = re.compile(r'^([\d.]+)\s*([kKMGT]?B)$')
DOCKER_UNITS = {'B': 1, 'kB': 1000, 'KB': 1000, 'MB': 1000 ** 2, 'GB': 1000 ** 3, 'TB': 1000 ** 4}
BUILD_CACHE_KEY = 'build-cache'


def parse_docker_size(text):
    """Docker prints sizes like '1.2GB' or '532.1MB (40%)', in powers of 1000."""
    match = DOCKER_SIZE_RE.match(text.split(' (')[0].strip())
    if not match:
        return 0
    return int(float(match.group(1)) * DOCKER_UNITS[match.group(2)])


class DockerPlugin(Plugin):
    """Untagged images and the build cache. Only offered when the user can
    talk to Docker without root (they're in the docker group).
    """
    id = 'docker'
    title = _('Docker')
    description = _('Untagged images and the build cache')
    category = DEVELOPER
    icon_name = 'package-x-generic-symbolic'

    def __init__(self, runner=system.run):
        self.run = runner

    def is_available(self):
        if not shutil.which('docker'):
            return False
        code, _output = self.run(['docker', 'info', '--format', '{{.ServerVersion}}'], timeout=5)
        return code == 0

    def scan(self):
        items = []
        code, output = self.run(['docker', 'image', 'ls', '--filter', 'dangling=true',
                                 '--format', '{{.ID}}\t{{.CreatedSince}}\t{{.Size}}'], timeout=30)
        if code == 0:
            for line in output.splitlines():
                parts = line.split('\t')
                if len(parts) == 3:
                    image_id, created, size = parts
                    items.append(Cruft(key=image_id, name=_('Untagged image %s') % image_id,
                                       description=_('Created %s') % created,
                                       size=parse_docker_size(size), icon_name=self.icon_name))

        code, output = self.run(['docker', 'system', 'df', '--format', '{{.Type}}\t{{.Reclaimable}}'],
                                timeout=30)
        if code == 0:
            for line in output.splitlines():
                kind, _sep, reclaimable = line.partition('\t')
                size = parse_docker_size(reclaimable)
                if kind == 'Build Cache' and size:
                    items.append(Cruft(key=BUILD_CACHE_KEY, name=_('Build cache'), size=size,
                                       icon_name='folder-symbolic'))
        return items

    def clean(self, items, helper=None):
        results = []
        images = [item for item in items if item.key != BUILD_CACHE_KEY]
        if images:
            code, output = self.run(['docker', 'image', 'rm'] + [item.key for item in images],
                                    timeout=300)
            results.extend(CleanResult(item, code == 0, '' if code == 0 else output.strip())
                           for item in images)
        for item in items:
            if item.key == BUILD_CACHE_KEY:
                code, output = self.run(['docker', 'builder', 'prune', '--force'], timeout=600)
                results.append(CleanResult(item, code == 0, '' if code == 0 else output.strip()))
        return results
