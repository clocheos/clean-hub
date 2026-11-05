configure_file(
  input: 'io.github.phlthydelphya.CleanHub.Helper.service.in',
  output: 'io.github.phlthydelphya.CleanHub.Helper.service',
  configuration: conf,
  install: true,
  install_dir: datadir / 'dbus-1' / 'system-services',
)

install_data('io.github.phlthydelphya.CleanHub.Helper.conf',
  install_dir: datadir / 'dbus-1' / 'system.d')

install_data('io.github.phlthydelphya.CleanHub.policy',
  install_dir: datadir / 'polkit-1' / 'actions')

desktop_file = files('io.github.phlthydelphya.CleanHub.desktop')
install_data(desktop_file, install_dir: datadir / 'applications')

desktop_validate = find_program('desktop-file-validate', required: false)
if desktop_validate.found()
  test('validate-desktop', desktop_validate, args: [desktop_file])
endif

foreach size : ['32x32', '48x48', '64x64', '128x128']
  install_data('icons' / size / 'apps' / 'io.github.phlthydelphya.CleanHub.png',
    install_dir: datadir / 'icons' / 'hicolor' / size / 'apps')
endforeach
install_data('icons' / 'scalable' / 'apps' / 'io.github.phlthydelphya.CleanHub.svg',
  install_dir: datadir / 'icons' / 'hicolor' / 'scalable' / 'apps')

metainfo_file = files('io.github.phlthydelphya.CleanHub.metainfo.xml')
install_data(metainfo_file, install_dir: datadir / 'metainfo')

appstreamcli = find_program('appstreamcli', required: false)
if appstreamcli.found()
  test('validate-metainfo', appstreamcli, args: ['validate', '--no-net', metainfo_file])
endif

install_man('clean-hub.1', 'clean-hub-cli.1')
