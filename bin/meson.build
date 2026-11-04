configure_file(
  input: 'system-cleaner-helper.in',
  output: 'system-cleaner-helper',
  configuration: conf,
  install: true,
  install_dir: libexecdir,
  install_mode: 'rwxr-xr-x',
)

configure_file(
  input: 'system-cleaner-cli.in',
  output: 'system-cleaner-cli',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)

configure_file(
  input: 'system-cleaner.in',
  output: 'system-cleaner',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)
