"""List rows for plugins and the items they find.

Each plugin is one 60px row in a card: a tick box, its name and what it
cleans, and the size found. A plugin that found more than one thing has a
chevron that opens the items, each with a tick box of its own.
"""

import gi

gi.require_version('Cloche', '1')

from gi.repository import Cloche, GObject, Gtk, Pango  # noqa: E402

from ubuntucleaner.core.files import format_size  # noqa: E402
from ubuntucleaner.i18n import _, ngettext  # noqa: E402


def _labels(title, subtitle):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True)
    title_label = Gtk.Label(label=title, xalign=0, ellipsize=Pango.EllipsizeMode.END)
    title_label.add_css_class('cloche-row-title')
    subtitle_label = Gtk.Label(label=subtitle or '', xalign=0, visible=bool(subtitle),
                               ellipsize=Pango.EllipsizeMode.END)
    subtitle_label.add_css_class('cloche-secondary')
    box.append(title_label)
    box.append(subtitle_label)
    return box, title_label, subtitle_label


def _size_label(text=''):
    label = Gtk.Label(label=text, valign=Gtk.Align.CENTER)
    label.add_css_class('cloche-row-value')
    label.add_css_class('numeric')
    return label


def _tick(child, accessible_label):
    check = Gtk.CheckButton(child=child, hexpand=True)
    check.add_css_class('cloche-tick')
    check.update_property([Gtk.AccessibleProperty.LABEL], [accessible_label])
    return check


class ItemRow(Gtk.ListBoxRow):
    """One thing a plugin found."""

    __gsignals__ = {'toggled': (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, item):
        super().__init__(activatable=False, selectable=False)
        self.add_css_class('cloche-check-row')
        self.item = item

        content = Gtk.Box(spacing=14)
        labels, _title, _subtitle = _labels(item.name, item.description)
        content.append(labels)
        if item.size:
            content.append(_size_label(format_size(item.size)))

        self.check = _tick(content, item.name)
        self.check.connect('toggled', lambda *_: self.emit('toggled'))
        self.set_child(self.check)

    @property
    def selected(self):
        return self.check.get_active()


class PluginRow(Gtk.ListBoxRow):
    """One plugin: a tick box for all its items, and the items under it."""

    __gsignals__ = {'selection-changed': (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, plugin):
        super().__init__(activatable=False, selectable=False)
        self.add_css_class('cloche-check-row')
        self.plugin = plugin
        self.items = []
        self.item_rows = []
        self.scanning = False
        self._updating = False
        self._enable_expansion = False

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(box)

        header = Gtk.Box(spacing=14)
        header.add_css_class('cloche-row-main')
        box.append(header)

        content = Gtk.Box(spacing=14)
        labels, self.title_label, self.subtitle_label = _labels(plugin.title, '')
        content.append(labels)
        self.spinner = Gtk.Spinner(valign=Gtk.Align.CENTER)
        content.append(self.spinner)
        self.size_label = _size_label()
        content.append(self.size_label)

        self.check = _tick(content, _('Select all of %s') % plugin.title)
        if plugin.needs_root:
            self.check.set_tooltip_text(_('Needs your password to clean'))
        self.check.connect('toggled', self._on_check_toggled)
        header.append(self.check)

        self.expand_button = Cloche.IconButton.new('go-next', _('Show what was found'))
        self.expand_button.add_css_class('cloche-row-expand')
        self.expand_button.set_valign(Gtk.Align.CENTER)
        self.expand_button.connect('clicked', lambda *_: self.set_expanded(not self.get_expanded()))
        header.append(self.expand_button)

        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class('cloche-sublist')
        self.revealer = Gtk.Revealer(child=self.list,
                                     transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN)
        box.append(self.revealer)

        self.set_scanning()

    # Expanding, named as Adw.ExpanderRow names it

    def get_enable_expansion(self):
        return self._enable_expansion

    def set_enable_expansion(self, enable):
        self._enable_expansion = enable
        self.expand_button.set_visible(enable)
        if not enable:
            self.set_expanded(False)

    def get_expanded(self):
        return self.revealer.get_reveal_child()

    def set_expanded(self, expanded):
        expanded = expanded and self._enable_expansion
        self.revealer.set_reveal_child(expanded)
        if expanded:
            self.expand_button.add_css_class('expanded')
            self.expand_button.set_tooltip_text(_('Hide what was found'))
        else:
            self.expand_button.remove_css_class('expanded')
            self.expand_button.set_tooltip_text(_('Show what was found'))

    def set_subtitle(self, text):
        self.subtitle_label.set_label(text or '')
        self.subtitle_label.set_visible(bool(text))

    def get_subtitle(self):
        return self.subtitle_label.get_label()

    @property
    def found(self):
        """Whether the row has anything to show in the list."""
        return self.scanning or bool(self.items) or self.has_css_class('error')

    def matches(self, query):
        if not query:
            return True
        texts = [self.plugin.title, self.plugin.description or '']
        texts += [item.name for item in self.items]
        return any(query in text.casefold() for text in texts)

    # States

    def _set_busy(self, busy, subtitle):
        self.spinner.set_visible(busy)
        self.spinner.set_spinning(busy)
        self.set_subtitle(subtitle)

    def set_scanning(self):
        self._clear_items()
        self.scanning = True
        self.size_label.set_label('')
        self.check.set_sensitive(False)
        self.set_enable_expansion(False)
        self._set_busy(True, _('Scanning…'))
        self.changed()

    def set_cleaning(self):
        self.check.set_sensitive(False)
        for row in self.item_rows:
            row.set_sensitive(False)
        self._set_busy(True, _('Cleaning…'))

    def set_error(self, message):
        self._clear_items()
        self.scanning = False
        self.size_label.set_label('')
        self.check.set_sensitive(False)
        self.set_enable_expansion(False)
        self._set_busy(False, _('Could not scan: %s') % message)
        self.add_css_class('error')
        self.changed()

    def set_items(self, items):
        self._clear_items()
        self.scanning = False
        self.remove_css_class('error')
        self.items = items
        for item in items:
            row = ItemRow(item)
            row.connect('toggled', self._on_item_toggled)
            self.list.append(row)
            self.item_rows.append(row)

        total = sum(item.size for item in items)
        if not items:
            summary = _('Nothing to clean')
        elif len(items) == 1:
            summary = self.plugin.description or items[0].name
        else:
            summary = ngettext('%d item', '%d items', len(items)) % len(items)
            if self.plugin.description:
                summary = '%s · %s' % (self.plugin.description, summary)
        self.size_label.set_label(format_size(total) if total else '')
        self._set_busy(False, summary)

        self.check.set_sensitive(bool(items))
        self.set_enable_expansion(len(items) > 1)
        self._sync_check()
        self.changed()

    def _clear_items(self):
        for row in self.item_rows:
            self.list.remove(row)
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
