"""The main window: the kinds of things to clean down the side, what was
found for the chosen kind in a card, and a Clean button under it.
"""

import logging
import threading

import gi

gi.require_version('Cloche', '1')

from gi.repository import Adw, Cloche, Gio, GLib, Gtk, Pango  # noqa: E402

from ubuntucleaner.core import system  # noqa: E402
from ubuntucleaner.core.plugin import DEVELOPER, SYSTEM  # noqa: E402
from ubuntucleaner.core.space import disk_overview  # noqa: E402
from ubuntucleaner.core.files import format_size  # noqa: E402
from ubuntucleaner.helper.client import HelperClient, HelperError, NotAuthorized  # noqa: E402
from ubuntucleaner.i18n import _, ngettext  # noqa: E402
from ubuntucleaner.plugins import get_plugins  # noqa: E402
from ubuntucleaner.ui.rows import PluginRow  # noqa: E402
from ubuntucleaner.ui.space import SpaceOverview  # noqa: E402

log = logging.getLogger(__name__)

APP_NAME = _('Clean Hub')

# The sidebar: (id, label, glyph). Each plugin goes in one of these.
GROUPS = (
    ('browsers', _('Browsers'), 'browser'),
    ('apps', _('Apps'), 'apps'),
    ('packages', _('Packages'), 'package'),
    ('system', _('System'), 'system'),
    ('developer', _('Developer'), 'developer'),
    ('trash', _('Trash'), 'trash'),
)

BROWSER_PLUGINS = {'firefox-cache', 'chrome-cache', 'chromium-cache', 'edge-cache',
                   'edge-dev-cache', 'opera-cache', 'brave-cache', 'vivaldi-cache',
                   'thunderbird-cache'}
PACKAGE_PLUGINS = {'apt-cache', 'unneeded-packages', 'old-kernels', 'package-configs',
                   'snap-revisions', 'flatpak-unused'}


def group_of(plugin):
    if plugin.id in BROWSER_PLUGINS:
        return 'browsers'
    if plugin.id in PACKAGE_PLUGINS:
        return 'packages'
    if plugin.id == 'trash':
        return 'trash'
    if plugin.category == DEVELOPER:
        return 'developer'
    if plugin.category == SYSTEM:
        return 'system'
    return 'apps'


def run_in_thread(func, *args):
    thread = threading.Thread(target=func, args=args, daemon=True)
    thread.start()
    return thread


def idle(func, *args):
    """Run ``func`` on the main loop. Worker threads must not touch widgets."""
    GLib.idle_add(lambda: func(*args) and False)


MENU = '''
<interface>
  <menu id="menu">
    <section>
      <item><attribute name="label" translatable="yes">_Scan Again</attribute>
            <attribute name="action">win.rescan</attribute></item>
    </section>
    <section>
      <item><attribute name="label" translatable="yes">_About Clean Hub</attribute>
            <attribute name="action">app.about</attribute></item>
    </section>
  </menu>
</interface>'''


class Group:
    """One sidebar entry: its row, its card and list, and its plugin rows."""

    def __init__(self, id, label, glyph):
        self.id = id
        self.label = label
        self.nav_row = Cloche.SidebarRow.new(id, label, glyph)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class('cloche-check-list')
        scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True,
                                      hscrollbar_policy=Gtk.PolicyType.NEVER,
                                      propagate_natural_height=True)
        self.card = Cloche.Card()
        self.card.set_child(scroller)
        self.card.set_valign(Gtk.Align.START)
        self.rows = []

    @property
    def found(self):
        return [row for row in self.rows if row.items]

    @property
    def total(self):
        return sum(item.size for row in self.rows for item in row.items)


class MainWindow(Cloche.Window):
    def __init__(self, application, plugins=None, helper_factory=HelperClient):
        super().__init__(application=application, title=APP_NAME,
                         default_width=1120, default_height=720)
        Cloche.StyleManager.get_default().ensure()
        self.set_size_request(720, 480)
        self.helper_factory = helper_factory
        self.plugins = plugins if plugins is not None else get_plugins()
        self.rows = []
        self.groups = []
        self.group = None
        self.busy = False

        self.shell = Cloche.Shell(title=APP_NAME)
        self.shell.set_menu_model(Gtk.Builder.new_from_string(MENU, -1).get_object('menu'))
        self.set_body(self.shell)

        self.rescan_action = Gio.SimpleAction.new('rescan', None)
        self.rescan_action.connect('activate', lambda *args: self.scan())
        self.add_action(self.rescan_action)

        self._build_header()
        self._build_groups()
        self.shell.set_content(self._build_content())
        self._update_selection()

        self._scanned = False
        self.connect('map', self._on_map)
        if self.groups:
            self.shell.select_id(self.groups[0].id)

    def _on_map(self, *args):
        if not self._scanned:
            self.scan()

    # Layout

    def _build_header(self):
        self.page_title = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.page_title.add_css_class('cloche-page-title')


        self.shell.pack_start(self.page_title)

        self.search = Cloche.SearchPill.new(_('Search what was found'))
        self.search.set_size_request(220, -1)
        self.search.get_entry().connect('search-changed', lambda *_: self._filter())
        self.search.watch_keys(self)
        self.shell.pack_end(self.search)

    def _build_groups(self):
        by_id = {}
        for id, label, glyph in GROUPS:
            plugins = [p for p in self.plugins if group_of(p) == id]
            if not plugins:
                continue
            group = Group(id, label, glyph)
            group.list.set_filter_func(self._row_visible)
            for plugin in plugins:
                row = PluginRow(plugin)
                row.connect('selection-changed', lambda *args: self._update_selection())
                group.list.append(row)
                group.rows.append(row)
                self.rows.append(row)
            self.shell.add_row(group.nav_row)
            self.groups.append(group)
            by_id[id] = group
        self._groups_by_id = by_id
        self.shell.get_nav().connect('row-selected', self._on_group_selected)

    def _build_content(self):
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.space = SpaceOverview()
        page.append(self.space)
        self.shell.link(self.space)
        self.refresh_space()

        self.section_label = Gtk.Label(xalign=0)
        self.section_label.add_css_class('cloche-label')
        self.section_label.add_css_class('cloche-section-label')
        page.append(self.section_label)

        self.group_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                                     vexpand=True, vhomogeneous=False)
        for group in self.groups:
            self.group_stack.add_named(group.card, group.id)
        page.append(self.group_stack)

        page.append(self._build_footer())
        self.stack.add_named(page, 'list')

        empty = Cloche.EmptyState.new(_('Nothing to Clean'),
                                      _('Your system is already tidy.'), 'check')
        self.stack.add_named(empty, 'empty')
        return self.stack

    def _build_footer(self):
        bar = Gtk.Box(spacing=12)
        bar.add_css_class('cloche-footer')
        self.selection_label = Gtk.Label(xalign=0, hexpand=True,
                                         ellipsize=Pango.EllipsizeMode.END)
        self.selection_label.add_css_class('cloche-secondary')
        self.selection_label.add_css_class('numeric')
        bar.append(self.selection_label)

        self.clean_button = Gtk.Button(label=_('Clean'), sensitive=False,
                                       valign=Gtk.Align.CENTER)
        self.clean_button.add_css_class('cloche-primary')
        self.clean_button.set_size_request(140, -1)
        self.clean_button.connect('clicked', lambda *args: self.confirm_clean())
        bar.append(self.clean_button)

        self.action_bar = Gtk.Revealer(child=bar, reveal_child=True,
                                       transition_type=Gtk.RevealerTransitionType.CROSSFADE)
        return self.action_bar

    # Groups and search

    def _on_group_selected(self, _nav, nav_row):
        group = self._groups_by_id.get(nav_row.props.id) if isinstance(nav_row, Cloche.SidebarRow) else None
        if group is None or group is self.group:
            return
        if self.group is not None:
            self.shell.unlink(self.group.card)
        self.group = group
        self.group_stack.set_visible_child_name(group.id)
        self.shell.link(group.card)
        self.page_title.set_label(group.label)
        self._update_section()

    def _row_visible(self, row):
        query = self.search.get_entry().get_text().strip().casefold()
        return row.found and row.matches(query)

    def _filter(self):
        for group in self.groups:
            group.list.invalidate_filter()
        self._update_section()
        self.shell.get_line().refresh()

    def _update_section(self):
        group = self.group
        if group is None:
            self.section_label.set_label('')
            return
        if any(row.scanning for row in group.rows):
            text = _('%s · scanning') % group.label
        else:
            count = len(group.found)
            text = ngettext('%(group)s · %(count)d found', '%(group)s · %(count)d found',
                            count) % {'group': group.label, 'count': count}
        self.section_label.set_label(text.upper())
        for row in group.rows:
            row.changed()

    def _update_groups(self):
        for group in self.groups:
            total = group.total
            group.nav_row.set_detail(format_size(total) if total else None)
        self._update_section()

    # Selection

    def selected(self):
        """[(row, items)] for every plugin with something ticked."""
        return [(row, row.selected_items) for row in self.rows if row.selected_items]

    def _update_selection(self):
        selected = self.selected()
        count = sum(len(items) for _row, items in selected)
        size = sum(item.size for _row, items in selected for item in items)
        if count:
            text = ngettext('%d ticked', '%d ticked', count) % count
            if size:
                text = '%s · %s' % (text, format_size(size))
        else:
            text = _('Tick what you want to clean')
        self.selection_label.set_label(text)
        self.clean_button.set_label(_('Clean %s') % format_size(size) if size else _('Clean'))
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
        count = sum(len(row.items) for row in self.rows)
        self._update_groups()
        self.stack.set_visible_child_name('list' if count else 'empty')
        self.action_bar.set_reveal_child(bool(count))
        self._filter()

    # Scanning

    def scan(self, rows=None):
        rows = rows if rows is not None else self.rows
        if self.busy or not rows:
            return
        self._scanned = True
        self.stack.set_visible_child_name('list')
        self.action_bar.set_reveal_child(True)
        for row in rows:
            row.set_scanning()
        self._set_busy(True)
        self._filter()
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
            idle(self._update_section)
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
        self.show_toast(text, None, None, 5)

    def show_error(self, heading, body):
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response('close', _('_Close'))
        dialog.present(self)
