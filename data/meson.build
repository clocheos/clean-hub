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
