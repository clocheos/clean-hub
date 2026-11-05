"""Talking to the root helper from the app."""

import logging

from gi.repository import Gio, GLib

from cleanhub.helper import (BUS_NAME, ERROR_ACCESS_DENIED, INTERFACE,
                                  OBJECT_PATH)

log = logging.getLogger(__name__)


class HelperError(Exception):
    pass


class NotAuthorized(HelperError):
    """The user cancelled the password prompt or isn't an admin."""


class HelperClient:
    def __init__(self, bus_type=None, connection=None):
        self.bus_type = bus_type if bus_type is not None else Gio.BusType.SYSTEM
        # A bus connection to use instead of GIO's shared one for bus_type
        # (tests: GIO keeps the first system bus it opened for the process).
        self.connection = connection
        self._proxy = None

    @property
    def proxy(self):
        if self._proxy is None:
            try:
                flags = (Gio.DBusProxyFlags.DO_NOT_LOAD_PROPERTIES |
                         Gio.DBusProxyFlags.DO_NOT_CONNECT_SIGNALS)
                if self.connection is not None:
                    self._proxy = Gio.DBusProxy.new_sync(
                        self.connection, flags, None, BUS_NAME, OBJECT_PATH, INTERFACE, None)
                else:
                    self._proxy = Gio.DBusProxy.new_for_bus_sync(
                        self.bus_type, flags, None, BUS_NAME, OBJECT_PATH, INTERFACE, None)
            except GLib.Error as e:
                raise HelperError(e.message) from e
        return self._proxy

    def _call(self, method, signature=None, *args):
        params = GLib.Variant('(%s)' % signature, args) if signature else None
        try:
            # Removing packages can take minutes, and the password prompt
            # waits on the user, so never time out.
            result = self.proxy.call_sync(method, params,
                                          Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION,
                                          GLib.MAXINT, None)
        except GLib.Error as e:
            remote = Gio.DBusError.get_remote_error(e)
            message = e.message
            if remote and message.startswith('GDBus.Error:%s: ' % remote):
                message = message[len('GDBus.Error:%s: ' % remote):]
            if remote == ERROR_ACCESS_DENIED:
                raise NotAuthorized(message) from e
            raise HelperError(message) from e
        return result.unpack()

    def get_version(self):
        return self._call('GetVersion')[0]

    def delete_apt_cache_files(self, file_names):
        return self._call('DeleteAptCacheFiles', 'as', list(file_names))[0]

    def remove_packages(self, packages):
        return self._call('RemovePackages', 'as', list(packages))

    def purge_configs(self, packages):
        return self._call('PurgeConfigs', 'as', list(packages))

    def remove_snap_revisions(self, revisions):
        return self._call('RemoveSnapRevisions', 'a(ss)', [tuple(r) for r in revisions])[0]

    def delete_crash_reports(self, file_names):
        return self._call('DeleteCrashReports', 'as', list(file_names))[0]

    def delete_journal_files(self, paths):
        return self._call('DeleteJournalFiles', 'as', list(paths))[0]
