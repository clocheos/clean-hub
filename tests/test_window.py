"""Builds the real window with fake plugins. Needs a display (xvfb-run works)."""

import os
import time
from types import SimpleNamespace

import pytest

if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
    pytest.skip('needs a display', allow_module_level=True)

import gi  # noqa: E402

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, GLib  # noqa: E402

from cleanhub.core.cruft import CleanResult, Cruft  # noqa: E402
from cleanhub.core.plugin import APPLICATION, SYSTEM, Plugin  # noqa: E402
from cleanhub.helper.client import NotAuthorized  # noqa: E402
from cleanhub.ui.window import MainWindow  # noqa: E402
from cleanhub.ui.finder import FinderWindow  # noqa: E402
from cleanhub.core.finder import FileEntry  # noqa: E402
import cleanhub.ui.window as window_module  # noqa: E402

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
def isolated_history(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_STATE_HOME', str(tmp_path))


@pytest.fixture
def win(plugins, isolated_history):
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
    assert '350' in win.window_title.get_subtitle()


def test_excluded_cleaner_is_not_scanned_and_can_be_restored(plugins, isolated_history):
    window_module.settings.save_excluded({'sys'})
    plugins[0].fail_scan = True
    window = MainWindow(None, plugins=plugins, helper_factory=FakeHelper)
    window.scan()
    wait_idle(window)
    assert row(window, 'sys').get_subtitle() == 'Excluded from scanning'
    assert not row(window, 'sys').items
    assert not row(window, 'sys').has_css_class('error')
    plugins[0].fail_scan = False
    window.excluded.clear()
    window.scan()
    wait_idle(window)
    assert len(row(window, 'sys').items) == 2
    assert not row(window, 'sys').selected_items
    window.destroy()


def test_selecting_a_plugin_selects_its_items(win):
    row(win, 'sys').check.set_active(True)
    assert [i.key for i in row(win, 'sys').selected_items] == ['a', 'b']
    assert win.clean_button.get_sensitive()
    assert win.selection_label.get_label().startswith('2 items selected')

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


def test_worker_reports_cleaned_failed_and_skipped(win, plugins, monkeypatch):
    class FailingPlugin(FakePlugin):
        def clean(self, items, helper=None):
            return [CleanResult(items[0], False, 'permission denied')]

    failed = FailingPlugin('failed', APPLICATION, [Cruft('d', 'd', 10)])
    failed_row = type('Row', (), {'plugin': failed})()
    captured = []
    monkeypatch.setattr(window_module, 'idle', lambda func, *args: captured.append(args))
    FakeHelper.authorized = False
    win._clean_worker([(row(win, 'sys'), row(win, 'sys').items),
                       (row(win, 'app'), row(win, 'app').items),
                       (failed_row, failed.scan())])
    _rows, estimated, successes, failures, skipped, _changes, history_error = captured[0]
    assert estimated == 50
    assert successes == ['app: c']
    assert failures == ['failed: d — permission denied']
    assert skipped == ['sys: a', 'sys: b']
    assert not history_error
    saved = window_module.history.load_history()[0]
    assert saved['cleaners']['sys']['skipped'] == 2
    assert saved['cleaners']['failed']['failed'] == 1
    assert 'permission denied' not in str(saved)


def test_preview_lists_selection_and_cancel_does_not_clean(win, plugins, monkeypatch):
    dialogs = []

    class FakeDialog:
        def __init__(self, **kwargs):
            self.body = kwargs['body']
            dialogs.append(self)

        def set_extra_child(self, child):
            self.child = child

        def add_response(self, *args):
            pass

        def set_response_appearance(self, *args):
            pass

        def set_default_response(self, *args):
            pass

        def set_close_response(self, *args):
            pass

        def connect(self, _signal, callback):
            self.callback = callback

        def present(self, _window):
            pass

    monkeypatch.setattr(window_module, 'Adw', SimpleNamespace(
        AlertDialog=FakeDialog, ResponseAppearance=Adw.ResponseAppearance))
    row(win, 'sys').item_rows[1].check.set_active(True)
    win.confirm_clean()
    dialog = dialogs[0]
    box = dialog.child.get_child().get_child()
    assert box.get_first_child().get_label() == 'sys'
    assert 'b' in box.get_last_child().get_label()
    assert 'password' in dialog.body
    dialog.callback(dialog, 'cancel')
    assert plugins[0].cleaned == []


def test_history_dialog_shows_saved_cleaner_summary(win, monkeypatch):
    window_module.history.save_history(50, {
        'app': {'cleaned': 1, 'failed': 0, 'skipped': 0}})
    dialogs = []

    class FakeDialog:
        def __init__(self, **kwargs):
            dialogs.append(self)

        def set_extra_child(self, child):
            self.child = child

        def add_response(self, *args):
            pass

        def present(self, _window):
            pass

    monkeypatch.setattr(window_module, 'Adw', SimpleNamespace(AlertDialog=FakeDialog))
    win.show_history()
    box = dialogs[0].child.get_child().get_child()
    assert 'app: 1 cleaned, 0 failed, 0 skipped' == box.get_last_child().get_label()


def test_file_finder_displays_large_and_duplicate_results(win):
    finder = FinderWindow(win)
    first = FileEntry('/tmp/a.txt', 10, ())
    second = FileEntry('/tmp/b.txt', 10, ())
    finder._finished([first], 0, False, '')
    assert '1 files' in finder.status.get_label()
    assert finder.results.get_first_child().get_title() == 'a.txt'
    finder.results.remove(finder.results.get_first_child())
    finder._finished([[first, second]], 1, True, '')
    assert '1 duplicate groups' in finder.status.get_label()
    assert '1 files or folders' in finder.status.get_label()
    assert finder.results.get_first_child().get_next_sibling().get_title() == 'a.txt'
    finder.close()


def test_everything_clean_shows_status_page(plugins):
    window = MainWindow(None, plugins=[plugins[3]], helper_factory=FakeHelper)
    window.scan()
    wait_idle(window)
    assert window.stack.get_visible_child_name() == 'empty'
    assert not window.action_bar.get_revealed()
    window.destroy()
