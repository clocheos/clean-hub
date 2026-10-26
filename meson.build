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
pytest_env.set('GTK_A11Y', 'none')
pytest_args = ['-m', 'pytest', '-q', '-p', 'no:cacheprovider',
               meson.project_source_root() / 'tests']
# The window tests need a display; they are skipped without one.
xvfb_run = find_program('xvfb-run', required: false)
if xvfb_run.found()
  pytest_env.set('GDK_BACKEND', 'x11')
  pytest_exe = xvfb_run
  pytest_args = ['-a', python.full_path()] + pytest_args
else
  pytest_exe = python
endif
test('pytest', pytest_exe,
  args: pytest_args,
  env: pytest_env,
  workdir: meson.project_source_root(),
  timeout: 120,
)
