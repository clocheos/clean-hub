"""The disk card at the top: how full the disk is and what can go."""

import gi

gi.require_version('Cloche', '1')

from gi.repository import Cloche, Gtk  # noqa: E402

from ubuntucleaner.core.files import format_size  # noqa: E402
from ubuntucleaner.i18n import _  # noqa: E402


def describe(disk):
    return _('%(used)s of %(total)s used') % {'used': format_size(disk.used),
                                              'total': format_size(disk.total)}


class DiskView(Gtk.Box):
    """One disk: "412 GB of 512 GB used", "7.1 GB can go" and the bar."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        self.add_css_class('cloche-disk')
        top = Gtk.Box(spacing=12)
        self.used_label = Gtk.Label(xalign=0, hexpand=True)
        self.used_label.add_css_class('cloche-disk-used')
        self.cleanable_label = Gtk.Label(xalign=1)
        self.cleanable_label.add_css_class('cloche-secondary')
        self.cleanable_label.add_css_class('numeric')
        top.append(self.used_label)
        top.append(self.cleanable_label)
        self.append(top)
        self.bar = Cloche.UsageBar()
        self.append(self.bar)

    def set_disk(self, disk, name=None):
        text = describe(disk)
        self.used_label.set_label('%s · %s' % (name, text) if name else text)
        self.cleanable_label.set_label(_('%s can go') % format_size(disk.cleanable)
                                       if disk.cleanable else _('Nothing to clean'))
        self.bar.set_property('total', float(disk.total))
        self.bar.set_property('used', float(disk.used))
        self.bar.set_property('highlight', float(disk.cleanable))
        self.bar.update_property([Gtk.AccessibleProperty.LABEL], [text])


class SpaceOverview(Cloche.Card):
    """The card above the list: one bar per disk that holds something found."""

    def __init__(self):
        super().__init__()
        self.add_css_class('cloche-disk-card')
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        self.set_child(self.box)
        self.views = []

    def set_disks(self, disks):
        for view in self.views:
            self.box.remove(view)
        self.views = []
        for disk in disks:
            view = DiskView()
            name = None
            if len(disks) > 1:
                name = _('Home') if disk.is_home else _('System')
            view.set_disk(disk, name)
            self.box.append(view)
            self.views.append(view)
        self.set_visible(bool(disks))
