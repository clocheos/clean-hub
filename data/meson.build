configure_file(
  input: 'com.ubuntu_cleaner.daemon.service.in',
  output: 'com.ubuntu_cleaner.daemon.service',
  configuration: conf,
  install: true,
  install_dir: datadir / 'dbus-1' / 'system-services',
)

install_data('com.ubuntu_cleaner.daemon.conf',
  install_dir: datadir / 'dbus-1' / 'system.d')

install_data('com.ubuntu-cleaner.daemon.policy',
  install_dir: datadir / 'polkit-1' / 'actions')

desktop_file = files('com.ubuntu_cleaner.UbuntuCleaner.desktop')
install_data(desktop_file, install_dir: datadir / 'applications')

desktop_validate = find_program('desktop-file-validate', required: false)
if desktop_validate.found()
  test('validate-desktop', desktop_validate, args: [desktop_file])
endif

foreach size : ['32x32', '48x48', '64x64', '128x128']
  install_data('icons' / size / 'apps' / 'com.ubuntu_cleaner.UbuntuCleaner.png',
    install_dir: datadir / 'icons' / 'hicolor' / size / 'apps')
endforeach

metainfo_file = files('com.ubuntu_cleaner.UbuntuCleaner.metainfo.xml')
install_data(metainfo_file, install_dir: datadir / 'metainfo')

appstreamcli = find_program('appstreamcli', required: false)
if appstreamcli.found()
  test('validate-metainfo', appstreamcli, args: ['validate', '--no-net', metainfo_file])
endif

install_man('ubuntu-cleaner.1', 'ubuntu-cleaner-cli.1')
