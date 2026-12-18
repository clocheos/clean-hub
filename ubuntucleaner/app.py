"""Ubuntu Cleaner's GTK 4 application."""

import logging
import sys

import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('Cloche', '1')

from gi.repository import Adw, Cloche, Gio, GLib, Gtk  # noqa: E402

from ubuntucleaner import __version__  # noqa: E402
from ubuntucleaner.i18n import _  # noqa: E402

APP_ID = 'com.ubuntu_cleaner.UbuntuCleaner'
WEBSITE = 'https://github.com/phlthydelphya/ubuntu-cleaner'

log = logging.getLogger('ubuntu-cleaner')


class Application(Cloche.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        GLib.set_application_name(_('Clean Hub'))
        self.add_main_option('debug', ord('d'), GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             _('Show debugging messages'), None)
        self.add_main_option('version', 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             _('Show the version and quit'), None)

        for name, callback, accels in (('about', self.on_about, []),
                                       ('quit', lambda *args: self.quit(), ['<Control>q'])):
            action = Gio.SimpleAction.new(name, None)
            action.connect('activate', callback)
            self.add_action(action)
            if accels:
                self.set_accels_for_action('app.%s' % name, accels)
        self.set_accels_for_action('win.rescan', ['<Control>r', 'F5'])
        self.set_accels_for_action('window.close', ['<Control>w'])

    def do_handle_local_options(self, options):
        if options.contains('version'):
            print(__version__)
            return 0
        logging.basicConfig(level=logging.DEBUG if options.contains('debug') else logging.WARNING,
                            format='%(name)s: %(message)s')
        return -1

    def do_activate(self):
        window = self.get_active_window()
        if window is None:
            from ubuntucleaner.ui.window import MainWindow
            window = MainWindow(self)
        window.present()

    def on_about(self, *args):
        about = Adw.AboutDialog(
            application_name=_('Clean Hub'),
            application_icon=APP_ID,
            version=__version__,
            comments=_('Free up disk space and remove private data from your Ubuntu system.'),
            website=WEBSITE,
            issue_url=WEBSITE + '/issues',
            developer_name='Gerard Puig',
            developers=['Gerard Puig https://github.com/gerardpuig',
                        _('Ubuntu Cleaner contributors')],
            copyright='© Gerard Puig and contributors',
            license_type=Gtk.License.GPL_3_0_ONLY,
        )
        about.add_credit_section(_('Based on'), ['Ubuntu Tweak by Tualatrix Chou'])
        about.present(self.get_active_window())


def main(argv=None):
    return Application().run(argv if argv is not None else sys.argv)


if __name__ == '__main__':
    sys.exit(main())
