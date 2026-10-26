"""Caches of desktop apps. All of these live in the user's home folder."""

from ubuntucleaner.core.plugin import PERSONAL, CachePlugin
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
