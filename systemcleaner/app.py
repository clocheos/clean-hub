"""System Cleaner's GTK 4 application."""

import logging
import sys

import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')

from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from systemcleaner import __version__  # noqa: E402
from systemcleaner.i18n import _  # noqa: E402

APP_ID = 'io.github.phlthydelphya.SystemCleaner'
WEBSITE = 'https://github.com/phlthydelphya/system-cleaner'

log = logging.getLogger('system-cleaner')


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        GLib.set_application_name(_('System Cleaner'))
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
            from systemcleaner.ui.window import MainWindow
            window = MainWindow(self)
        window.present()

    def on_about(self, *args):
        about = Adw.AboutDialog(
            application_name=_('System Cleaner'),
            application_icon=APP_ID,
            version=__version__,
            comments=_('Free up disk space and remove private data from your Ubuntu system.'),
            website=WEBSITE,
            issue_url=WEBSITE + '/issues',
            developer_name='Gerard Puig',
            developers=['Gerard Puig https://github.com/gerardpuig',
                        _('Ubuntu Cleaner and System Cleaner contributors')],
            copyright='© Gerard Puig and contributors',
            license_type=Gtk.License.GPL_3_0_ONLY,
        )
        about.add_credit_section(_('Based on'), [
            'Ubuntu Cleaner by Gerard Puig https://github.com/gerardpuig/ubuntu-cleaner',
            'Ubuntu Tweak by Tualatrix Chou'])
        about.present(self.get_active_window())


def main(argv=None):
    return Application().run(argv if argv is not None else sys.argv)


if __name__ == '__main__':
    sys.exit(main())
