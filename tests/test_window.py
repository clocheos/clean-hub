"""Builds the real window with fake plugins. Needs a display (xvfb-run works)."""

import os
import time

import pytest

if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
    pytest.skip('needs a display', allow_module_level=True)

import gi  # noqa: E402

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, GLib  # noqa: E402

from ubuntucleaner.core.cruft import CleanResult, Cruft  # noqa: E402
from ubuntucleaner.core.plugin import APPLICATION, SYSTEM, Plugin  # noqa: E402
from ubuntucleaner.helper.client import NotAuthorized  # noqa: E402
from ubuntucleaner.ui.window import MainWindow  # noqa: E402

Adw.init()


class FakePlugin(Plugin):
    def __init__(self, id, category, items, needs_root=False, fail_scan=False):
        self.id = self.title = id
        self.category = category
        self.needs_root = needs_root
        self._items = items
        self.fail_scan = fail_scan
        self.cleaned = []

    def scan(self):
        if self.fail_scan:
            raise RuntimeError('boom')
        return list(self._items)

    def clean(self, items, helper=None):
        if self.needs_root:
            helper.check()
        self.cleaned.extend(items)
        self._items = [i for i in self._items if i not in items]
        return [CleanResult(i, True) for i in items]


class FakeHelper:
    authorized = True

    def check(self):
        if not FakeHelper.authorized:
            raise NotAuthorized('cancelled')


def wait_idle(win, timeout=5):
    end = time.time() + timeout
    ctx = GLib.MainContext.default()
    while time.time() < end:
        while ctx.pending():
            ctx.iteration(False)
        if not win.busy:
            return
        time.sleep(0.01)
    raise AssertionError('window stayed busy')


@pytest.fixture
def plugins():
    return [
        FakePlugin('sys', SYSTEM, [Cruft('a', 'a', 100), Cruft('b', 'b', 200)], needs_root=True),
        FakePlugin('app', APPLICATION, [Cruft('c', 'c', 50)]),
        FakePlugin('broken', APPLICATION, [], fail_scan=True),
        FakePlugin('empty', APPLICATION, []),
    ]


@pytest.fixture
def win(plugins):
    FakeHelper.authorized = True
    window = MainWindow(None, plugins=plugins, helper_factory=FakeHelper)
    window.scan()
    wait_idle(window)
    yield window
    window.destroy()


def row(win, plugin_id):
    return next(r for r in win.rows if r.plugin.id == plugin_id)


def test_scan_fills_rows(win):
    assert len(row(win, 'sys').items) == 2
    assert row(win, 'broken').has_css_class('error')
    assert not row(win, 'empty').get_enable_expansion()
    assert row(win, 'sys').get_enable_expansion()
    details = {g.id: g.nav_row.get_detail() for g in win.groups}
    assert details == {'system': '300 bytes', 'apps': '50 bytes'}


def test_selecting_a_plugin_selects_its_items(win):
    row(win, 'sys').check.set_active(True)
    assert [i.key for i in row(win, 'sys').selected_items] == ['a', 'b']
    assert win.clean_button.get_sensitive()
    assert win.selection_label.get_label().startswith('2 ticked')
    assert win.clean_button.get_label() == 'Clean 300 bytes'

    row(win, 'sys').item_rows[0].check.set_active(False)
    assert row(win, 'sys').check.get_inconsistent()


def test_clean_runs_plugins_and_rescans(win, plugins):
    row(win, 'sys').item_rows[1].check.set_active(True)
    row(win, 'app').check.set_active(True)
    win.clean(win.selected())
    wait_idle(win)
    assert [i.key for i in plugins[0].cleaned] == ['b']
    assert [i.key for i in plugins[1].cleaned] == ['c']
    assert [i.key for i in row(win, 'sys').items] == ['a']
    assert not win.clean_button.get_sensitive()


def test_cancelled_password_skips_root_plugins(win, plugins):
    FakeHelper.authorized = False
    row(win, 'sys').check.set_active(True)
    row(win, 'app').check.set_active(True)
    win.clean(win.selected())
    wait_idle(win)
    assert plugins[0].cleaned == []
    assert [i.key for i in plugins[1].cleaned] == ['c']
    assert len(row(win, 'sys').items) == 2


def test_groups_and_search(win):
    assert win.page_title.get_label() == 'Apps'
    assert win.section_label.get_label() == 'APPS · 1 FOUND'
    win.shell.select_id('system')
    assert win.group.id == 'system'
    assert win.section_label.get_label() == 'SYSTEM · 1 FOUND'
    win.shell.select_id('apps')
    # Only rows that found something, or failed, are listed.
    visible = [r.plugin.id for r in win.group.rows if win._row_visible(r)]
    assert visible == ['app', 'broken']
    win.search.get_entry().set_text('brok')
    assert [r.plugin.id for r in win.group.rows if win._row_visible(r)] == ['broken']


def test_everything_clean_shows_status_page(plugins):
    window = MainWindow(None, plugins=[plugins[3]], helper_factory=FakeHelper)
    window.scan()
    wait_idle(window)
    assert window.stack.get_visible_child_name() == 'empty'
    assert not window.action_bar.get_reveal_child()
    window.destroy()
