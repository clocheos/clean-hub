"""The main window: every plugin in a list, scanned on start, and a Clean
button at the bottom.
"""

import logging
import threading

from gi.repository import Adw, Gio, GLib, Gtk, Pango

from systemcleaner.core import system
from systemcleaner.core.space import disk_overview
from systemcleaner.core.files import format_size
from systemcleaner.helper.client import HelperClient, HelperError, NotAuthorized
from systemcleaner.i18n import _, ngettext
from systemcleaner.plugins import CATEGORIES, get_plugins
from systemcleaner.ui.rows import PluginRow
from systemcleaner.ui.space import SpaceOverview

log = logging.getLogger(__name__)


def run_in_thread(func, *args):
    thread = threading.Thread(target=func, args=args, daemon=True)
    thread.start()
    return thread


def idle(func, *args):
    """Run ``func`` on the main loop. Worker threads must not touch widgets."""
    GLib.idle_add(lambda: func(*args) and False)


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, application, plugins=None, helper_factory=HelperClient):
        super().__init__(application=application, title=_('System Cleaner'),
                         default_width=720, default_height=680)
        self.set_size_request(360, 400)
        self.helper_factory = helper_factory
        self.plugins = plugins if plugins is not None else get_plugins()
        self.rows = []
        self.busy = False

        self.toasts = Adw.ToastOverlay()
        view = Adw.ToolbarView()
        self.toasts.set_child(view)
        self.set_content(self.toasts)

        view.add_top_bar(self._build_header())
        view.set_content(self._build_content())
        view.add_bottom_bar(self._build_bottom_bar())

        self._scanned = False
        self.connect('map', self._on_map)

    def _on_map(self, *args):
        if not self._scanned:
            self.scan()

    # Layout

    def _build_header(self):
        header = Adw.HeaderBar()
        self.window_title = Adw.WindowTitle(title=_('System Cleaner'))
        header.set_title_widget(self.window_title)

        self.rescan_button = Gtk.Button(icon_name='view-refresh-symbolic',
                                        tooltip_text=_('Scan Again'),
                                        action_name='win.rescan')
        header.pack_start(self.rescan_button)

        menu = Gtk.Builder.new_from_string('''
<interface>
  <menu id="menu">
    <section>
      <item><attribute name="label" translatable="yes">_About System Cleaner</attribute>
            <attribute name="action">app.about</attribute></item>
    </section>
  </menu>
</interface>''', -1).get_object('menu')
        header.pack_end(Gtk.MenuButton(icon_name='open-menu-symbolic', menu_model=menu,
                                       primary=True, tooltip_text=_('Main Menu')))

        self.rescan_action = Gio.SimpleAction.new('rescan', None)
        self.rescan_action.connect('activate', lambda *args: self.scan())
        self.add_action(self.rescan_action)
        return header

    def _build_content(self):
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)

        page = Adw.PreferencesPage()
        self.space = SpaceOverview()
        space_group = Adw.PreferencesGroup()
        space_group.add(self.space)
        page.add(space_group)
        self.refresh_space()

        for category, label in CATEGORIES:
            plugins = [p for p in self.plugins if p.category == category]
            if not plugins:
                continue
            group = Adw.PreferencesGroup(title=label)
            for plugin in plugins:
                row = PluginRow(plugin)
                row.connect('selection-changed', lambda *args: self._update_selection())
                group.add(row)
                self.rows.append(row)
            page.add(group)
        self.stack.add_named(page, 'list')

        self.stack.add_named(Adw.StatusPage(
            icon_name='emblem-ok-symbolic',
            title=_('Nothing to Clean'),
            description=_('Your system is already tidy.')), 'empty')
        return self.stack

    def _build_bottom_bar(self):
        bar = self.action_bar = Gtk.ActionBar()
        self.selection_label = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.selection_label.add_css_class('numeric')
        bar.pack_start(self.selection_label)

        self.clean_button = Gtk.Button(label=_('_Clean…'), use_underline=True, sensitive=False)
        self.clean_button.add_css_class('destructive-action')
        self.clean_button.add_css_class('pill')
        self.clean_button.connect('clicked', lambda *args: self.confirm_clean())
        bar.pack_end(self.clean_button)
        self._update_selection()
        return bar

    # Selection

    def selected(self):
        """[(row, items)] for every plugin with something ticked."""
        return [(row, row.selected_items) for row in self.rows if row.selected_items]

    def _update_selection(self):
        selected = self.selected()
        count = sum(len(items) for _row, items in selected)
        size = sum(item.size for _row, items in selected for item in items)
        if count:
            text = ngettext('%d item selected', '%d items selected', count) % count
            if size:
                text = '%s · %s' % (text, format_size(size))
        else:
            text = _('Tick what you want to clean')
        self.selection_label.set_label(text)
        self.clean_button.set_sensitive(bool(count) and not self.busy)

    def _set_busy(self, busy):
        self.busy = busy
        self.rescan_action.set_enabled(not busy)
        for row in self.rows:
            row.set_locked(busy)
        self._update_selection()

    def refresh_space(self):
        items = [item for row in self.rows for item in row.items]
        try:
            self.space.set_disks(disk_overview(items))
        except OSError as e:
            log.warning('Could not read disk usage: %s', e)

    def _update_title(self):
        if self.busy:
            return
        total = sum(item.size for row in self.rows for item in row.items)
        count = sum(len(row.items) for row in self.rows)
        self.window_title.set_subtitle(_('%s can be freed') % format_size(total) if total else '')
        self.stack.set_visible_child_name('list' if count else 'empty')
        self.action_bar.set_revealed(bool(count))

    # Scanning

    def scan(self, rows=None):
        rows = rows if rows is not None else self.rows
        if self.busy or not rows:
            return
        self._scanned = True
        self.stack.set_visible_child_name('list')
        self.action_bar.set_revealed(True)
        self.window_title.set_subtitle(_('Scanning…'))
        for row in rows:
            row.set_scanning()
        self._set_busy(True)
        run_in_thread(self._scan_worker, list(rows))

    def _scan_worker(self, rows):
        # One plugin at a time: the package plugins share apt's cache files.
        for row in rows:
            try:
                items = row.plugin.scan()
            except Exception as e:
                log.exception('Scanning %s failed', row.plugin.id)
                idle(row.set_error, str(e))
            else:
                idle(row.set_items, items)
        idle(self._scan_finished)

    def _scan_finished(self):
        self._set_busy(False)
        self._update_title()
        self.refresh_space()

    # Cleaning

    def confirm_clean(self):
        selected = self.selected()
        if not selected or self.busy:
            return
        count = sum(len(items) for _row, items in selected)
        size = sum(item.size for _row, items in selected for item in items)

        body = [ngettext('%d item will be permanently deleted.',
                         '%d items will be permanently deleted.', count) % count]
        if size:
            body[0] = ngettext('%(count)d item (%(size)s) will be permanently deleted.',
                               '%(count)d items (%(size)s) will be permanently deleted.',
                               count) % {'count': count, 'size': format_size(size)}
        if any(row.plugin.needs_root for row, _items in selected):
            body.append(_('You will be asked for your password.'))
        running = self.running_apps([row.plugin for row, _items in selected])
        if running:
            body.append(_('Close %s first, or it may stop working properly.') % ', '.join(running))

        dialog = Adw.AlertDialog(heading=_('Clean Selected Items?'), body='\n\n'.join(body))
        dialog.add_response('cancel', _('_Cancel'))
        dialog.add_response('clean', _('C_lean'))
        dialog.set_response_appearance('clean', Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response('cancel')
        dialog.set_close_response('cancel')
        dialog.connect('response', lambda _d, response: response == 'clean' and self.clean(selected))
        dialog.present(self)

    @staticmethod
    def running_apps(plugins):
        names = system.running_process_names()
        return [p.app_name for p in plugins
                if any(name in names for name in p.process_names)]

    def clean(self, selected):
        self._set_busy(True)
        self.window_title.set_subtitle(_('Cleaning…'))
        for row, _items in selected:
            row.set_cleaning()
        run_in_thread(self._clean_worker, [(row, list(items)) for row, items in selected])

    def _clean_worker(self, selected):
        helper = None
        freed, failures, cancelled = 0, [], False
        for row, items in selected:
            plugin = row.plugin
            if cancelled and plugin.needs_root:
                continue
            try:
                if plugin.needs_root and helper is None:
                    helper = self.helper_factory()
                results = plugin.clean(items, helper)
            except NotAuthorized:
                cancelled = True
                continue
            except HelperError as e:
                failures.append('%s: %s' % (plugin.title, e))
                continue
            except Exception as e:
                log.exception('Cleaning %s failed', plugin.id)
                failures.append('%s: %s' % (plugin.title, e))
                continue
            freed += sum(r.cruft.size for r in results if r.ok)
            failures.extend('%s: %s' % (r.cruft.name, r.message) for r in results if not r.ok)
        idle(self._clean_finished, [row for row, _items in selected], freed, failures, cancelled)

    def _clean_finished(self, rows, freed, failures, cancelled):
        if failures:
            log.warning('Cleaning problems:\n%s', '\n'.join(failures))
            self.show_error(_('Some items could not be cleaned'), '\n'.join(failures[:10]))
        if cancelled:
            self.toast(_('Cleaning system files was cancelled'))
        elif freed:
            self.toast(_('Freed %s') % format_size(freed))
        elif not failures:
            self.toast(_('Cleaned'))
        self.busy = False
        self.scan(rows)

    # Feedback

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text))

    def show_error(self, heading, body):
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response('close', _('_Close'))
        dialog.present(self)

