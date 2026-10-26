"""The disk space overview shown above the list."""

import math

from gi.repository import Gdk, Gtk

from ubuntucleaner.core.files import format_size
from ubuntucleaner.i18n import _

# GNOME's blue, the same as the tick boxes, for what can be freed.
CLEANABLE_COLOR = Gdk.RGBA()
CLEANABLE_COLOR.parse('#3584e4')


def _fg(widget, alpha):
    color = widget.get_color()
    return color.red, color.green, color.blue, alpha


def _rounded_rect(cr, x, y, width, height, radius):
    radius = min(radius, height / 2, width / 2)
    cr.new_sub_path()
    cr.arc(x + width - radius, y + radius, radius, -math.pi / 2, 0)
    cr.arc(x + width - radius, y + height - radius, radius, 0, math.pi / 2)
    cr.arc(x + radius, y + height - radius, radius, math.pi / 2, math.pi)
    cr.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
    cr.close_path()


class UsageBar(Gtk.DrawingArea):
    def __init__(self):
        super().__init__(content_height=12, hexpand=True)
        self.disk = None
        self.set_draw_func(self._draw)

    def set_disk(self, disk):
        self.disk = disk
        self.update_property([Gtk.AccessibleProperty.DESCRIPTION], [describe(disk)])
        self.queue_draw()

    def _draw(self, area, cr, width, height):
        if not self.disk or not self.disk.total:
            return
        _rounded_rect(cr, 0, 0, width, height, height / 2)
        cr.clip()
        cr.set_source_rgba(*_fg(self, 0.1))
        cr.paint()

        other = width * self.disk.other_used / self.disk.total
        cleanable = width * self.disk.cleanable / self.disk.total
        cr.set_source_rgba(*_fg(self, 0.45))
        cr.rectangle(0, 0, other, height)
        cr.fill()
        if cleanable:
            cr.set_source_rgba(CLEANABLE_COLOR.red, CLEANABLE_COLOR.green, CLEANABLE_COLOR.blue, 1)
            cr.rectangle(other, 0, max(cleanable, 2), height)
            cr.fill()


class LegendDot(Gtk.DrawingArea):
    def __init__(self, rgba_func):
        super().__init__(content_width=10, content_height=10, valign=Gtk.Align.CENTER)
        self.rgba_func = rgba_func
        self.set_draw_func(self._draw)

    def _draw(self, area, cr, width, height):
        cr.set_source_rgba(*self.rgba_func(self))
        cr.arc(width / 2, height / 2, min(width, height) / 2, 0, 2 * math.pi)
        cr.fill()


def describe(disk):
    return _('%(free)s free of %(total)s, %(cleanable)s can be freed') % {
        'free': format_size(disk.free), 'total': format_size(disk.total),
        'cleanable': format_size(disk.cleanable)}


class DiskView(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        top = Gtk.Box(spacing=12)
        self.title = Gtk.Label(xalign=0, hexpand=True)
        self.title.add_css_class('heading')
        self.summary = Gtk.Label(xalign=1)
        self.summary.add_css_class('dim-label')
        self.summary.add_css_class('numeric')
        top.append(self.title)
        top.append(self.summary)
        self.append(top)

        self.bar = UsageBar()
        self.append(self.bar)

        legend = Gtk.Box(spacing=6)
        legend.add_css_class('caption')
        self.legend_labels = []
        for color, name in ((lambda w: _fg(w, 0.45), _('Used')),
                            (lambda w: (CLEANABLE_COLOR.red, CLEANABLE_COLOR.green,
                                        CLEANABLE_COLOR.blue, 1), _('Can be freed')),
                            (lambda w: _fg(w, 0.1), _('Free'))):
            legend.append(LegendDot(color))
            label = Gtk.Label(margin_end=12)
            label.add_css_class('numeric')
            legend.append(label)
            self.legend_labels.append((name, label))
        self.append(legend)

    def set_disk(self, disk, show_name):
        if show_name:
            self.title.set_label(_('Home Disk') if disk.is_home else _('System Disk'))
        else:
            self.title.set_label(_('Disk Space'))
        self.summary.set_label(_('%(free)s free of %(total)s') % {
            'free': format_size(disk.free), 'total': format_size(disk.total)})
        self.bar.set_disk(disk)
        for (name, label), value in zip(self.legend_labels,
                                        (disk.other_used, disk.cleanable, disk.free)):
            label.set_label('%s %s' % (name, format_size(value)))


class SpaceOverview(Gtk.Box):
    """A card with one usage bar per disk."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.add_css_class('card')
        for side in ('top', 'bottom', 'start', 'end'):
            getattr(self, 'set_margin_%s' % side)(0)
        self.inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                             margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self.append(self.inner)
        self.views = []

    def set_disks(self, disks):
        while len(self.views) < len(disks):
            view = DiskView()
            self.inner.append(view)
            self.views.append(view)
        for view in self.views[len(disks):]:
            view.set_visible(False)
        for view, disk in zip(self.views, disks):
            view.set_visible(True)
            view.set_disk(disk, show_name=len(disks) > 1)
