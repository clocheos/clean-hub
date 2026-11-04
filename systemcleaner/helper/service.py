"""The root helper's D-Bus service.

D-Bus starts it on demand as root (see data/io.github.phlthydelphya.SystemCleaner.Helper.service)
and it quits again after a few idle minutes. Each call is checked with polkit,
which shows the password prompt, and then runs on a worker thread so the
service stays responsive while apt is busy.
"""

import argparse
import logging
import sys
import threading

from gi.repository import Gio, GLib

from systemcleaner import __version__
from systemcleaner.helper import (BUS_NAME, ERROR_ACCESS_DENIED, ERROR_FAILED,
                                  ERROR_INVALID_ARGS,
                                  INTROSPECTION_XML, OBJECT_PATH,
                                  POLKIT_ACTION)
from systemcleaner.helper.operations import InvalidRequest, Operations

log = logging.getLogger('system-cleaner-helper')

POLKIT_FLAG_ALLOW_USER_INTERACTION = 1


class AccessDenied(Exception):
    pass


class HelperService:
    def __init__(self, loop, operations=None, idle_timeout=300):
        self.loop = loop
        self.operations = operations or Operations()
        self.idle_timeout = idle_timeout
        self.node = Gio.DBusNodeInfo.new_for_xml(INTROSPECTION_XML)
        self.connection = None
        self._active_calls = 0
        self._idle_source = None
        self._methods = {
            'GetVersion': (lambda: (__version__,), '(s)', False),
            'DeleteAptCacheFiles': (lambda names: (self.operations.delete_apt_cache_files(names),), '(a(sbs))', True),
            'RemovePackages': (self.operations.remove_packages, '(bs)', True),
            'PurgeConfigs': (self.operations.purge_configs, '(bs)', True),
            'RemoveSnapRevisions': (lambda revs: (self.operations.remove_snap_revisions(revs),), '(a(sbs))', True),
            'DeleteCrashReports': (lambda names: (self.operations.delete_crash_reports(names),), '(a(sbs))', True),
            'DeleteJournalFiles': (lambda paths: (self.operations.delete_journal_files(paths),), '(a(sbs))', True),
        }

    def own_name(self, bus_type=Gio.BusType.SYSTEM):
        Gio.bus_own_name(bus_type, BUS_NAME, Gio.BusNameOwnerFlags.NONE,
                         self._on_bus_acquired, None, self._on_name_lost)
        self._schedule_idle_exit()

    def _on_bus_acquired(self, connection, name):
        self.connection = connection
        connection.register_object(OBJECT_PATH, self.node.interfaces[0],
                                   self._on_method_call, None, None)

    def _on_name_lost(self, connection, name):
        log.error('Could not own %s on the bus', name)
        self.loop.quit()

    def _schedule_idle_exit(self):
        if self._idle_source:
            GLib.source_remove(self._idle_source)
            self._idle_source = None
        if self.idle_timeout and not self._active_calls:
            self._idle_source = GLib.timeout_add_seconds(self.idle_timeout, self._on_idle)

    def _on_idle(self):
        log.info('Idle, quitting')
        self._idle_source = None
        self.loop.quit()
        return GLib.SOURCE_REMOVE

    def _on_method_call(self, connection, sender, path, interface, method, params, invocation):
        self._active_calls += 1
        self._schedule_idle_exit()
        thread = threading.Thread(target=self._handle_call, daemon=True,
                                  args=(connection, sender, method, params.unpack(), invocation))
        thread.start()

    def _handle_call(self, connection, sender, method, args, invocation):
        try:
            func, signature, needs_auth = self._methods[method]
            if needs_auth:
                self.check_authorization(connection, sender)
            invocation.return_value(GLib.Variant(signature, func(*args)))
        except AccessDenied as e:
            invocation.return_dbus_error(ERROR_ACCESS_DENIED, str(e))
        except InvalidRequest as e:
            invocation.return_dbus_error(ERROR_INVALID_ARGS, str(e))
        except Exception as e:
            log.exception('%s failed', method)
            invocation.return_dbus_error(ERROR_FAILED, str(e))
        finally:
            GLib.idle_add(self._call_finished)

    def _call_finished(self):
        self._active_calls -= 1
        self._schedule_idle_exit()
        return GLib.SOURCE_REMOVE

    def check_authorization(self, connection, sender):
        subject = ('system-bus-name', {'name': GLib.Variant('s', sender)})
        try:
            result = connection.call_sync(
                'org.freedesktop.PolicyKit1',
                '/org/freedesktop/PolicyKit1/Authority',
                'org.freedesktop.PolicyKit1.Authority',
                'CheckAuthorization',
                GLib.Variant('((sa{sv})sa{ss}us)',
                             (subject, POLKIT_ACTION, {}, POLKIT_FLAG_ALLOW_USER_INTERACTION, '')),
                GLib.VariantType('((bba{ss}))'),
                Gio.DBusCallFlags.NONE, GLib.MAXINT, None)
        except GLib.Error as e:
            raise AccessDenied('Could not check authorization: %s' % e.message) from e

        is_authorized, _is_challenge, _details = result.unpack()[0]
        if not is_authorized:
            raise AccessDenied('Not authorized')


def main(argv=None):
    parser = argparse.ArgumentParser(prog='system-cleaner-helper')
    parser.add_argument('--idle-timeout', type=int, default=300,
                        help='quit after this many idle seconds, 0 to never quit')
    parser.add_argument('--debug', action='store_true')
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.debug else logging.INFO,
                        format='%(name)s: %(message)s')

    loop = GLib.MainLoop()
    service = HelperService(loop, idle_timeout=args.idle_timeout)
    service.own_name()
    loop.run()
    return 0


if __name__ == '__main__':
    sys.exit(main())
