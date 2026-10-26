"""Caches of desktop apps. All of these live in the user's home folder."""

import os

from ubuntucleaner.core.cruft import CacheCruft, CleanResult
from ubuntucleaner.core.files import get_size, remove_path
from ubuntucleaner.core.plugin import PERSONAL, CachePlugin, Plugin
from ubuntucleaner.i18n import _


class ChromeCachePlugin(CachePlugin):
    id = 'chrome-cache'
    title = _('Chrome Cache')
    icon_name = 'web-browser-symbolic'
    app_name = 'Chrome'
    process_names = ('chrome',)
    roots = ('~/.cache/google-chrome',)


class ChromiumCachePlugin(CachePlugin):
    id = 'chromium-cache'
    title = _('Chromium Cache')
    icon_name = 'web-browser-symbolic'
    app_name = 'Chromium'
    process_names = ('chromium', 'chromium-browse')
    roots = ('~/.cache/chromium',
             '~/snap/chromium/common/.cache/chromium')


class EdgeCachePlugin(CachePlugin):
    id = 'edge-cache'
    title = _('Edge Cache')
    icon_name = 'web-browser-symbolic'
    app_name = 'Edge'
    process_names = ('msedge',)
    roots = ('~/.cache/microsoft-edge',)


class EdgeDevCachePlugin(CachePlugin):
    id = 'edge-dev-cache'
    title = _('Edge Dev Cache')
    icon_name = 'web-browser-symbolic'
    app_name = 'Edge Dev'
    process_names = ('msedge',)
    roots = ('~/.cache/microsoft-edge-dev',)


class OperaCachePlugin(CachePlugin):
    id = 'opera-cache'
    title = _('Opera Cache')
    icon_name = 'web-browser-symbolic'
    app_name = 'Opera'
    process_names = ('opera',)
    roots = ('~/.cache/opera',)


class FirefoxCachePlugin(CachePlugin):
    # One folder per profile under the cache root. Ubuntu ships Firefox as a
    # snap, which keeps its cache inside ~/snap.
    id = 'firefox-cache'
    title = _('Firefox Cache')
    icon_name = 'web-browser-symbolic'
    app_name = 'Firefox'
    process_names = ('firefox', 'firefox-bin')
    roots = ('~/.cache/mozilla/firefox',
             '~/snap/firefox/common/.cache/mozilla/firefox')


class ThunderbirdCachePlugin(CachePlugin):
    id = 'thunderbird-cache'
    title = _('Thunderbird Cache')
    icon_name = 'mail-unread-symbolic'
    app_name = 'Thunderbird'
    process_names = ('thunderbird', 'thunderbird-bin')
    roots = ('~/.cache/thunderbird',
             '~/snap/thunderbird/common/.cache/thunderbird')


class GoogleEarthCachePlugin(CachePlugin):
    # ~/.googleearth also holds settings, so only offer the cache folders.
    id = 'google-earth-cache'
    title = _('Google Earth Cache')
    icon_name = 'globe-symbolic'
    app_name = 'Google Earth'
    process_names = ('googleearth-bin',)
    roots = ('~/.googleearth',)
    targets = ('Cache', 'unified_cache_leveldb_leveldb2')


class ThumbnailCachePlugin(CachePlugin):
    id = 'thumbnail-cache'
    title = _('Thumbnail Cache')
    category = PERSONAL
    icon_name = 'image-x-generic-symbolic'
    roots = ('~/.cache/thumbnails',)


class BraveCachePlugin(CachePlugin):
    id = 'brave-cache'
    title = _('Brave Cache')
    icon_name = 'web-browser-symbolic'
    app_name = 'Brave'
    process_names = ('brave',)
    roots = ('~/.cache/BraveSoftware/Brave-Browser',
             '~/snap/brave/common/.cache/BraveSoftware/Brave-Browser')


class VivaldiCachePlugin(CachePlugin):
    id = 'vivaldi-cache'
    title = _('Vivaldi Cache')
    icon_name = 'web-browser-symbolic'
    app_name = 'Vivaldi'
    process_names = ('vivaldi-bin',)
    roots = ('~/.cache/vivaldi',)


class TrashPlugin(Plugin):
    """Files in the Trash. Each item removes the file and its .trashinfo."""
    id = 'trash'
    title = _('Trash')
    description = _('Files you moved to the Trash')
    category = PERSONAL
    icon_name = 'user-trash-symbolic'
    trash_dir = '~/.local/share/Trash'

    def _dirs(self):
        root = os.path.expanduser(self.trash_dir)
        return os.path.join(root, 'files'), os.path.join(root, 'info')

    def is_available(self):
        return os.path.isdir(self._dirs()[0])

    def scan(self):
        files_dir, _info = self._dirs()
        items = []
        for name in sorted(os.listdir(files_dir)):
            path = os.path.join(files_dir, name)
            items.append(CacheCruft(key=path, name=name, size=get_size(path),
                                    icon_name='text-x-generic-symbolic'))
        return items

    def clean(self, items, helper=None):
        files_dir, info_dir = self._dirs()
        results = []
        for item in items:
            name = os.path.basename(item.key)
            if os.path.dirname(os.path.abspath(item.key)) != files_dir or name in ('', '.', '..'):
                results.append(CleanResult(item, False, 'Not in the Trash'))
                continue
            try:
                if os.path.lexists(item.key):
                    remove_path(item.key)
                info = os.path.join(info_dir, name + '.trashinfo')
                if os.path.lexists(info):
                    os.remove(info)
                results.append(CleanResult(item, True))
            except OSError as e:
                results.append(CleanResult(item, False, str(e)))
        return results
