"""Read-only file finder window."""

import os
import threading

from gi.repository import Adw, Gio, GLib, Gtk

from cleanhub.core.files import format_size
from cleanhub.core.finder import find_files, parse_extensions
from cleanhub.i18n import _


class FinderWindow(Adw.Window):
    def __init__(self, parent):
        super().__init__(title=_('Find Files'), transient_for=parent,
                         default_width=720, default_height=620)
        self.folder = None
        self.stop = threading.Event()
        self.connect('close-request', self._close)

        view = Adw.ToolbarView()
        self.set_content(view)
        view.add_top_bar(Adw.HeaderBar())
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                          margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        view.set_content(content)
        self.folder_button = Gtk.Button(label=_('Choose Folder…'))
        self.folder_button.connect('clicked', self._choose_folder)
        content.append(self.folder_button)
        self.extensions = Gtk.Entry(placeholder_text=_('Extensions, e.g. jpg, png, pdf (optional)'))
        content.append(self.extensions)
        self.duplicates = Gtk.CheckButton(label=_('Find duplicate files'))
        content.append(self.duplicates)
        self.scan_button = Gtk.Button(label=_('Find Files'), sensitive=False)
        self.scan_button.connect('clicked', self._scan)
        content.append(self.scan_button)
        self.status = Gtk.Label(xalign=0, wrap=True)
        content.append(self.status)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.results = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.results.add_css_class('boxed-list')
        scroll.set_child(self.results)
        content.append(scroll)

    def _close(self, *_args):
        self.stop.set()
        return False

    def _choose_folder(self, *_args):
        chooser = Gtk.FileChooserNative(title=_('Choose a Folder'), transient_for=self,
                                        action=Gtk.FileChooserAction.SELECT_FOLDER,
                                        accept_label=_('_Choose'), cancel_label=_('_Cancel'))
        chooser.connect('response', self._folder_chosen)
        chooser.show()

    def _folder_chosen(self, chooser, response):
        if response == Gtk.ResponseType.ACCEPT:
            folder = chooser.get_file()
            self.folder = folder.get_path() if folder else None
            self.folder_button.set_label(self.folder or _('Choose a local folder'))
            self.scan_button.set_sensitive(bool(self.folder))
        chooser.destroy()

    def _scan(self, *_args):
        if not self.folder:
            return
        self.stop.clear()
        self.scan_button.set_sensitive(False)
        self.folder_button.set_sensitive(False)
        self.extensions.set_sensitive(False)
        self.duplicates.set_sensitive(False)
        while child := self.results.get_first_child():
            self.results.remove(child)
        self.status.set_label(_('Scanning… Closing this window cancels the scan.'))
        folder, extensions, duplicates = self.folder, parse_extensions(self.extensions.get_text()), self.duplicates.get_active()

        def worker():
            try:
                results, skipped = find_files(folder, extensions, duplicates, self.stop.is_set)
                error = ''
            except (OSError, ValueError) as exc:
                results, skipped, error = [], 0, str(exc)
            if not self.stop.is_set():
                GLib.idle_add(self._finished, results, skipped, duplicates, error)

        threading.Thread(target=worker, daemon=True).start()

    def _finished(self, results, skipped, duplicates, error):
        if self.stop.is_set():
            return False
        for widget in (self.scan_button, self.folder_button, self.extensions, self.duplicates):
            widget.set_sensitive(True)
        if error:
            self.status.set_label(_('Could not scan: %s') % error)
            return False
        if duplicates:
            summary = _('%d duplicate groups found.') % len(results)
            for group in results:
                self.results.append(Adw.ActionRow(title=_('Matching files · %s each') %
                                                  format_size(group[0].size)))
                for entry in group:
                    self._add_file(entry)
        else:
            summary = _('%d files shown, largest first (maximum 200).') % len(results)
            for entry in results:
                self._add_file(entry)
        if skipped:
            summary += ' ' + _('%d files or folders could not be read or changed during scanning.') % skipped
        self.status.set_label(summary)
        return False

    def _add_file(self, entry):
        row = Adw.ActionRow(title=os.path.basename(entry.path), subtitle=entry.path,
                            use_markup=False)
        button = Gtk.Button(icon_name='folder-open-symbolic', valign=Gtk.Align.CENTER,
                            tooltip_text=_('Open containing folder'))
        button.connect('clicked', self._open_folder, entry.path)
        row.add_suffix(Gtk.Label(label=format_size(entry.size)))
        row.add_suffix(button)
        self.results.append(row)

    def _open_folder(self, _button, path):
        try:
            uri = Gio.File.new_for_path(os.path.dirname(path)).get_uri()
            Gio.AppInfo.launch_default_for_uri(uri, None)
        except GLib.Error as exc:
            self.status.set_label(_('Could not open folder: %s') % exc.message)
