project('ubuntu-cleaner',
  version: '2.0.0',
  meson_version: '>= 1.0',
  license: 'GPL-3.0-or-later',
)

python = import('python').find_installation('python3')
pythondir = python.get_install_dir()
libexecdir = get_option('prefix') / get_option('libexecdir')
datadir = get_option('prefix') / get_option('datadir')

conf = configuration_data()
conf.set('PYTHONDIR', pythondir)
conf.set('LIBEXECDIR', libexecdir)

subdir('ubuntucleaner')
subdir('data')
subdir('bin')

pytest_env = environment()
pytest_env.set('PYTHONPATH', meson.project_source_root())
test('pytest', python,
  args: ['-m', 'pytest', '-q', meson.project_source_root() / 'tests'],
  env: pytest_env,
  workdir: meson.project_source_root(),
  timeout: 120,
)
