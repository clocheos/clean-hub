configure_file(
  input: 'clean-hub-helper.in',
  output: 'clean-hub-helper',
  configuration: conf,
  install: true,
  install_dir: libexecdir,
  install_mode: 'rwxr-xr-x',
)

configure_file(
  input: 'clean-hub-cli.in',
  output: 'clean-hub-cli',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)

configure_file(
  input: 'clean-hub.in',
  output: 'clean-hub',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)
