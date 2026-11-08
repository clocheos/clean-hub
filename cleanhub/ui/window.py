"""The main window: every plugin in a list, scanned on start, and a Clean
button at the bottom.
"""

import logging
import threading

from gi.repository import Adw, Gio, GLib, Gtk, Pango

from cleanhub.core import history
from cleanhub.core import settings, system
from cleanhub.core.space import disk_overview, free_space_changes, free_space_snapshot
from cleanhub.core.files import format_size
from cleanhub.helper.client import HelperClient, HelperError, NotAuthorized
from cleanhub.i18n import _, ngettext
from cleanhub.plugins import CATEGORIES, get_plugins
from cleanhub.ui.rows import PluginRow
from cleanhub.ui.space import SpaceOverview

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
        super().__init__(application=application, title=_('Clean Hub'),
                         default_width=720, default_height=680)
        self.set_size_request(360, 400)
        self.helper_factory = helper_factory
        self.plugins = plugins if plugins is not None else get_plugins()
        self.excluded = settings.load_excluded()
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
        self.window_title = Adw.WindowTitle(title=_('Clean Hub'))
        header.set_title_widget(self.window_title)

        self.rescan_button = Gtk.Button(icon_name='view-refresh-symbolic',
                                        tooltip_text=_('Scan Again'),
                                        action_name='win.rescan')
        header.pack_start(self.rescan_button)

        menu = Gtk.Builder.new_from_string('''
<interface>
  <menu id="menu">
    <section>
      <item><attribute name="label" translatable="yes">_Find Files</attribute>
            <attribute name="action">win.find-files</attribute></item>
      <item><attribute name="label" translatable="yes">Choose _Cleaners</attribute>
            <attribute name="action">win.choose-cleaners</attribute></item>
      <item><attribute name="label" translatable="yes">Cleanup _History</attribute>
            <attribute name="action">win.history</attribute></item>
      <item><attribute name="label" translatable="yes">_About Clean Hub</attribute>
            <attribute name="action">app.about</attribute></item>
    </section>
  </menu>
</interface>''', -1).get_object('menu')
        header.pack_end(Gtk.MenuButton(icon_name='open-menu-symbolic', menu_model=menu,
                                       primary=True, tooltip_text=_('Main Menu')))

        self.rescan_action = Gio.SimpleAction.new('rescan', None)
        self.rescan_action.connect('activate', lambda *args: self.scan())
        self.add_action(self.rescan_action)
        history_action = Gio.SimpleAction.new('history', None)
        history_action.connect('activate', lambda *args: self.show_history())
        self.add_action(history_action)
        self.choose_action = Gio.SimpleAction.new('choose-cleaners', None)
        self.choose_action.connect('activate', lambda *args: self.choose_cleaners())
        self.add_action(self.choose_action)
        find_action = Gio.SimpleAction.new('find-files', None)
        find_action.connect('activate', self._open_finder)
        self.add_action(find_action)
        return header

    def _open_finder(self, *_args):
        from cleanhub.ui.finder import FinderWindow
        FinderWindow(self).present()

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
        self.choose_action.set_enabled(not busy)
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
        self.stack.set_visible_child_name('list' if count or self.excluded else 'empty')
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
            if row.plugin.id in self.excluded:
                row.set_excluded()
            else:
                row.set_scanning()
        self._set_busy(True)
        run_in_thread(self._scan_worker,
                      [row for row in rows if row.plugin.id not in self.excluded])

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

    def choose_cleaners(self):
        if self.busy:
            return
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        checks = {}
        for plugin in self.plugins:
            check = Gtk.CheckButton(label=plugin.title, active=plugin.id not in self.excluded)
            box.append(check)
            checks[plugin.id] = check
        scroll = Gtk.ScrolledWindow(min_content_height=120, max_content_height=300,
                                    propagate_natural_height=True,
                                    hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(box)
        dialog = Adw.AlertDialog(heading=_('Choose Cleaners'),
                                 body=_('Only enabled cleaners will be scanned. '
                                        'Items must still be selected before cleaning.'))
        dialog.set_extra_child(scroll)
        dialog.add_response('cancel', _('_Cancel'))
        dialog.add_response('apply', _('_Apply'))
        dialog.set_default_response('cancel')
        dialog.set_close_response('cancel')

        def respond(_dialog, response):
            if response != 'apply':
                return
            excluded = {key for key, check in checks.items() if not check.get_active()}
            # Preserve preferences for cleaners unavailable on this machine today.
            excluded.update(self.excluded - checks.keys())
            try:
                settings.save_excluded(excluded)
            except OSError as e:
                self.show_error(_('Could not save cleaner choices'), str(e))
                return
            self.excluded = excluded
            self.scan()

        dialog.connect('response', respond)
        dialog.present(self)

    @staticmethod
    def _details_widget(sections):
        """Show potentially long item lists without making dialogs unbounded."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for title, lines in sections:
            # WORD_CHAR: package file names have no spaces, and an unbroken
            # line would set the dialog's minimum width past a narrow window
            heading = Gtk.Label(label=title, xalign=0, wrap=True,
                                wrap_mode=Pango.WrapMode.WORD_CHAR)
            heading.add_css_class('heading')
            box.append(heading)
            for line in lines:
                # not focusable: the first selectable label would take focus
                # and open with all its text selected; mouse selection still works
                label = Gtk.Label(label=line, xalign=0, wrap=True, selectable=True,
                                  wrap_mode=Pango.WrapMode.WORD_CHAR, focusable=False)
                box.append(label)
        scroll = Gtk.ScrolledWindow(min_content_height=120, max_content_height=300,
                                    propagate_natural_height=True,
                                    hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(box)
        return scroll

    def confirm_clean(self):
        selected = self.selected()
        if not selected or self.busy:
            return
        count = sum(len(items) for _row, items in selected)
        size = sum(item.size for _row, items in selected for item in items)

        body = [ngettext('%d item selected for cleaning.',
                         '%d items selected for cleaning.', count) % count]
        if size:
            body[0] = ngettext('%(count)d item selected · %(size)s estimated.',
                               '%(count)d items selected · %(size)s estimated.',
                               count) % {'count': count, 'size': format_size(size)}
        body.append(_('Selected items will be permanently removed. Caches may be rebuilt.'))
        if any(row.plugin.needs_root for row, _items in selected):
            body.append(_('You will be asked for your password.'))
        running = self.running_apps([row.plugin for row, _items in selected])
        if running:
            body.append(_('Close %s first, or it may stop working properly.') % ', '.join(running))

        dialog = Adw.AlertDialog(heading=_('Clean Selected Items?'), body='\n\n'.join(body))
        sections = []
        for row, items in selected:
            lines = []
            if row.plugin.description:
                lines.append(row.plugin.description)
            for item in items:
                details = [item.name]
                if item.description:
                    details.append(item.description)
                if item.key not in details:
                    details.append(item.key)
                if item.size:
                    details.append(format_size(item.size))
                lines.append(' · '.join(details))
            sections.append((row.plugin.title, lines))
        dialog.set_extra_child(self._details_widget(sections))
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
        freed, successes, failures, skipped, cancelled = 0, [], [], [], False
        before = free_space_snapshot()
        outcomes = {}
        for row, items in selected:
            plugin = row.plugin
            counts = outcomes.setdefault(plugin.id, {'cleaned': 0, 'failed': 0, 'skipped': 0})
            if cancelled and plugin.needs_root:
                skipped.extend('%s: %s' % (plugin.title, item.name) for item in items)
                counts['skipped'] += len(items)
                continue
            try:
                if plugin.needs_root and helper is None:
                    helper = self.helper_factory()
                results = plugin.clean(items, helper)
            except NotAuthorized:
                cancelled = True
                skipped.extend('%s: %s' % (plugin.title, item.name) for item in items)
                counts['skipped'] += len(items)
                continue
            except HelperError as e:
                failures.extend('%s: %s — %s' % (plugin.title, item.name, e) for item in items)
                counts['failed'] += len(items)
                continue
            except Exception as e:
                log.exception('Cleaning %s failed', plugin.id)
                failures.extend('%s: %s — %s' % (plugin.title, item.name, e) for item in items)
                counts['failed'] += len(items)
                continue
            freed += sum(r.cruft.size for r in results if r.ok)
            counts['cleaned'] += sum(1 for r in results if r.ok)
            counts['failed'] += sum(1 for r in results if not r.ok)
            successes.extend('%s: %s' % (plugin.title, r.cruft.name) for r in results if r.ok)
            failures.extend('%s: %s — %s' % (plugin.title, r.cruft.name, r.message)
                            for r in results if not r.ok)
        changes = free_space_changes(before, free_space_snapshot())
        try:
            history.save_history(freed, outcomes)
            history_error = False
        except OSError:
            log.exception('Could not save cleanup history')
            history_error = True
        idle(self._clean_finished, [row for row, _items in selected], freed,
             successes, failures, skipped, changes, history_error)

    def _clean_finished(self, rows, freed, successes, failures, skipped, changes, history_error):
        if failures:
            log.warning('Cleaning problems:\n%s', '\n'.join(failures))
        body = _('Estimated size of cleaned items: %s') % format_size(freed)
        if changes:
            body += '\n\n' + _('Free-space change during cleanup (other activity also affects this):')
            for path, delta in changes:
                sign = '+' if delta >= 0 else '−'
                body += '\n%s: %s%s' % (path, sign, format_size(abs(delta)))
            body += '\n' + _('Only the system and home filesystems are measured.')
        if history_error:
            body += '\n\n' + _('Could not save cleanup history.')
        if skipped:
            body += '\n\n' + _('System cleaning was cancelled; these items were skipped.')
        sections = []
        for title, items in ((_('Cleaned'), successes), (_('Failed'), failures),
                             (_('Skipped'), skipped)):
            if items:
                sections.append((title, items))
        dialog = Adw.AlertDialog(heading=_('Cleaning Results'), body=body)
        dialog.set_extra_child(self._details_widget(sections))
        dialog.add_response('close', _('_Close'))
        dialog.present(self)
        self.busy = False
        self.scan(rows)

    def show_history(self):
        entries = history.load_history()
        names = {plugin.id: plugin.title for plugin in self.plugins}
        sections = []
        for entry in reversed(entries):
            lines = [_('Estimated size of cleaned items: %s') %
                     format_size(entry.get('estimated_bytes', 0))]
            for plugin_id, counts in entry.get('cleaners', {}).items():
                lines.append(_('%(name)s: %(cleaned)d cleaned, %(failed)d failed, '
                               '%(skipped)d skipped') % {
                                   'name': names.get(plugin_id, plugin_id), **counts})
            sections.append((entry.get('time', ''), lines))
        dialog = Adw.AlertDialog(heading=_('Cleanup History'),
                                 body=_('The last 100 cleanups are stored locally without filenames.')
                                 if entries else _('No cleanup history yet.'))
        if sections:
            dialog.set_extra_child(self._details_widget(sections))
        dialog.add_response('close', _('_Close'))
        dialog.present(self)

    # Feedback

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text))

    def show_error(self, heading, body):
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response('close', _('_Close'))
        dialog.present(self)

