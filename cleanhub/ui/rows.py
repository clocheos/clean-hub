"""List rows for plugins and the items they find."""

from gi.repository import Adw, GObject, Gtk

from cleanhub.core.files import format_size
from cleanhub.i18n import _, ngettext


class ItemRow(Adw.ActionRow):
    __gsignals__ = {'toggled': (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, item):
        super().__init__(title=item.name, subtitle=item.description, use_markup=False)
        self.item = item

        self.check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
        self.check.update_property([Gtk.AccessibleProperty.LABEL], [item.name])
        self.check.connect('toggled', lambda *_: self.emit('toggled'))
        self.add_prefix(self.check)
        self.set_activatable_widget(self.check)

        if item.size:
            size = Gtk.Label(label=format_size(item.size), valign=Gtk.Align.CENTER)
            size.add_css_class('dim-label')
            size.add_css_class('numeric')
            self.add_suffix(size)

    @property
    def selected(self):
        return self.check.get_active()


class PluginRow(Adw.ExpanderRow):
    """One plugin: a check box for all its items, and the items inside."""

    __gsignals__ = {'selection-changed': (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, plugin):
        super().__init__(title=plugin.title, use_markup=False)
        self.plugin = plugin
        self.items = []
        self.item_rows = []
        self._updating = False

        self.check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
        self.check.update_property([Gtk.AccessibleProperty.LABEL],
                                   [_('Select all of %s') % plugin.title])
        self.check.connect('toggled', self._on_check_toggled)
        self.add_prefix(self.check)

        self.spinner = Gtk.Spinner(valign=Gtk.Align.CENTER)
        self.add_suffix(self.spinner)

        self.size_label = Gtk.Label(valign=Gtk.Align.CENTER)
        self.size_label.add_css_class('numeric')
        self.add_suffix(self.size_label)

        if plugin.needs_root:
            lock = Gtk.Image(icon_name='system-lock-screen-symbolic', valign=Gtk.Align.CENTER,
                             tooltip_text=_('Needs your password to clean'))
            lock.add_css_class('dim-label')
            self.add_suffix(lock)

        self.set_scanning()

    # States

    def _set_busy(self, busy, subtitle):
        self.spinner.set_visible(busy)
        self.spinner.set_spinning(busy)
        self.set_subtitle(subtitle)

    def set_scanning(self):
        self._clear_items()
        self.size_label.set_label('')
        self.check.set_sensitive(False)
        self.set_enable_expansion(False)
        self._set_busy(True, _('Scanning…'))

    def set_excluded(self):
        self._clear_items()
        self.remove_css_class('error')
        self.size_label.set_label('')
        self.check.set_sensitive(False)
        self.set_enable_expansion(False)
        self._set_busy(False, _('Excluded from scanning'))

    def set_cleaning(self):
        self.check.set_sensitive(False)
        for row in self.item_rows:
            row.set_sensitive(False)
        self._set_busy(True, _('Cleaning…'))

    def set_error(self, message):
        self._clear_items()
        self.size_label.set_label('')
        self.check.set_sensitive(False)
        self.set_enable_expansion(False)
        self._set_busy(False, _('Could not scan: %s') % message)
        self.add_css_class('error')

    def set_items(self, items):
        self._clear_items()
        self.remove_css_class('error')
        self.items = items
        for item in items:
            row = ItemRow(item)
            row.connect('toggled', self._on_item_toggled)
            self.add_row(row)
            self.item_rows.append(row)

        total = sum(item.size for item in items)
        if items:
            summary = ngettext('%d item', '%d items', len(items)) % len(items)
            if self.plugin.description:
                summary = '%s · %s' % (summary, self.plugin.description)
            self.size_label.set_label(format_size(total) if total else '')
        else:
            summary = _('Nothing to clean')
            self.size_label.set_label('')
        self._set_busy(False, summary)

        self.check.set_sensitive(bool(items))
        self.set_enable_expansion(bool(items))
        # Enabling expansion also expands the row; start folded.
        self.set_expanded(False)
        self._sync_check()

    def _clear_items(self):
        for row in self.item_rows:
            self.remove(row)
        self.item_rows = []
        self.items = []
        self._sync_check()

    # Selection

    @property
    def selected_items(self):
        return [row.item for row in self.item_rows if row.selected]

    def set_locked(self, locked):
        """Stop the user changing the selection while cleaning."""
        self.check.set_sensitive(not locked and bool(self.item_rows))
        for row in self.item_rows:
            row.set_sensitive(not locked)

    def _on_check_toggled(self, check):
        if self._updating:
            return
        active = check.get_active() or check.get_inconsistent()
        self._updating = True
        check.set_inconsistent(False)
        check.set_active(active)
        for row in self.item_rows:
            row.check.set_active(active)
        self._updating = False
        self.emit('selection-changed')

    def _on_item_toggled(self, row):
        if self._updating:
            return
        self._sync_check()
        self.emit('selection-changed')

    def _sync_check(self):
        selected = sum(1 for row in self.item_rows if row.selected)
        self._updating = True
        self.check.set_inconsistent(0 < selected < len(self.item_rows))
        self.check.set_active(bool(self.item_rows) and selected == len(self.item_rows))
        self._updating = False
