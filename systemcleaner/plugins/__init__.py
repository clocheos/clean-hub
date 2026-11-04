"""All the cleaning plugins, in the order they are shown."""

import logging

from systemcleaner.core.plugin import APPLICATION, DEVELOPER, PERSONAL, SYSTEM
from systemcleaner.i18n import _
from systemcleaner.plugins import apps, developer, system

log = logging.getLogger(__name__)

CATEGORIES = (
    (SYSTEM, _('System')),
    (PERSONAL, _('Personal')),
    (APPLICATION, _('Apps')),
    (DEVELOPER, _('Developer Tools')),
)

PLUGIN_CLASSES = (
    system.AptCachePlugin,
    system.UnneededPackagesPlugin,
    system.OldKernelsPlugin,
    system.PackageConfigsPlugin,
    system.SnapRevisionsPlugin,
    system.FlatpakUnusedPlugin,
    system.JournalLogsPlugin,
    system.CrashReportsPlugin,
    apps.ThumbnailCachePlugin,
    apps.TrashPlugin,
    apps.FirefoxCachePlugin,
    apps.ChromeCachePlugin,
    apps.ChromiumCachePlugin,
    apps.EdgeCachePlugin,
    apps.EdgeDevCachePlugin,
    apps.OperaCachePlugin,
    apps.BraveCachePlugin,
    apps.VivaldiCachePlugin,
    apps.ThunderbirdCachePlugin,
    apps.GoogleEarthCachePlugin,
    developer.PipCachePlugin,
    developer.NpmCachePlugin,
    developer.YarnCachePlugin,
    developer.DockerPlugin,
)


def get_plugins(available_only=True):
    plugins = []
    for cls in PLUGIN_CLASSES:
        plugin = cls()
        try:
            if available_only and not plugin.is_available():
                continue
        except Exception:
            log.exception('Checking %s failed', plugin.id)
            continue
        plugins.append(plugin)
    return plugins


def get_plugin(plugin_id):
    for cls in PLUGIN_CLASSES:
        if cls.id == plugin_id:
            return cls()
    raise KeyError(plugin_id)
