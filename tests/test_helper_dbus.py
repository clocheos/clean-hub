"""Runs the real helper service on a private system bus with a fake polkit,
and talks to it with the real client.
"""

import os
import subprocess
import sys
import time

import dbus
import dbusmock
import pytest
from gi.repository import Gio, GLib

from cleanhub import __version__
from cleanhub.helper import BUS_NAME, POLKIT_ACTION
from cleanhub.helper.client import HelperClient, HelperError, NotAuthorized

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Bus(dbusmock.DBusTestCase):
    pass


def deny_all(polkit):
    polkit.SetAllowed(dbus.Array([], signature='s'))


@pytest.fixture(scope='module')
def system_bus():
    Bus.start_system_bus()
    polkit, polkit_obj = Bus.spawn_server_template('polkitd', {}, stdout=subprocess.DEVNULL)
    helper = subprocess.Popen([sys.executable, '-m', 'cleanhub.helper.service', '--idle-timeout', '0'],
                              cwd=ROOT, env=dict(os.environ, PYTHONPATH=ROOT))
    # The private bus by its address: Gio.bus_get_sync() would return the
    # real system bus if anything earlier in the run (the window tests) had
    # opened it, since GIO keeps one per process.
    bus = Gio.DBusConnection.new_for_address_sync(
        os.environ['DBUS_SYSTEM_BUS_ADDRESS'],
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
        Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
        None, None)
    # The test bus goes away at the end; don't let GIO SIGTERM us for it.
    bus.set_exit_on_close(False)
    for _ in range(100):
        owner = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                              'NameHasOwner', GLib.Variant('(s)', (BUS_NAME,)),
                              None, Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
        if owner:
            break
        time.sleep(0.1)
    else:
        pytest.fail('helper did not start')

    yield polkit_obj, bus

    bus.close_sync(None)
    helper.terminate()
    helper.wait()
    polkit.terminate()
    polkit.wait()
    Bus.tearDownClass()


def test_version_needs_no_auth(system_bus):
    deny_all(system_bus[0])
    assert HelperClient(connection=system_bus[1]).get_version() == __version__


def test_denied_without_polkit_permission(system_bus):
    deny_all(system_bus[0])
    with pytest.raises(NotAuthorized):
        HelperClient(connection=system_bus[1]).delete_apt_cache_files(['nothing-here_1.0_all.deb'])


def test_allowed_with_polkit_permission(system_bus):
    system_bus[0].SetAllowed([POLKIT_ACTION])
    results = HelperClient(connection=system_bus[1]).delete_apt_cache_files(['nothing-here_1.0_all.deb', '../etc/passwd'])
    assert results == [('nothing-here_1.0_all.deb', True, ''),
                       ('../etc/passwd', False, 'Not a package file in the APT cache')]


def test_invalid_request_is_reported(system_bus):
    system_bus[0].SetAllowed([POLKIT_ACTION])
    with pytest.raises(HelperError, match='Invalid package names'):
        HelperClient(connection=system_bus[1]).remove_packages(['--force-yes'])
