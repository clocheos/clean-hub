configure_file(
  input: 'ubuntu-cleaner-helper.in',
  output: 'ubuntu-cleaner-helper',
  configuration: conf,
  install: true,
  install_dir: libexecdir,
  install_mode: 'rwxr-xr-x',
)

configure_file(
  input: 'ubuntu-cleaner-cli.in',
  output: 'ubuntu-cleaner-cli',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)

configure_file(
  input: 'ubuntu-cleaner.in',
  output: 'ubuntu-cleaner',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)
