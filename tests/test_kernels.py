from unittest import mock

from ubuntucleaner.core import kernels

INSTALLED = [
    'linux-image-6.8.0-40-generic', 'linux-modules-6.8.0-40-generic',
    'linux-headers-6.8.0-40', 'linux-headers-6.8.0-40-generic',
    'linux-image-6.8.0-45-generic', 'linux-modules-6.8.0-45-generic',
    'linux-modules-extra-6.8.0-45-generic', 'linux-hwe-6.8-tools-6.8.0-45',
    'linux-image-6.8.0-47-generic', 'linux-modules-6.8.0-47-generic',
    'linux-image-6.8.0-49-generic',
    'linux-image-generic', 'linux-generic', 'linux-firmware', 'linux-base',
    'bash',
]


def test_package_version():
    assert kernels.package_version('linux-image-6.8.0-45-generic') == '6.8.0-45'
    assert kernels.package_version('linux-headers-6.8.0-45') == '6.8.0-45'
    assert kernels.package_version('linux-hwe-6.8-tools-6.8.0-45') == '6.8.0-45'
    assert kernels.package_version('linux-image-unsigned-6.11.0-9-lowlatency') == '6.11.0-9'
    assert kernels.package_version('linux-image-generic') is None
    assert kernels.package_version('linux-firmware') is None
    assert kernels.package_version('libfoo-1.2.3-4') is None


def test_versions_compare_numerically():
    assert kernels.version_key('6.8.0-100') > kernels.version_key('6.8.0-99')
    assert kernels.version_key('6.10.0-1') > kernels.version_key('6.9.0-50')


def test_keeps_running_newer_and_one_fallback():
    old = kernels.find_old_kernel_packages(INSTALLED, '6.8.0-47')
    # 6.8.0-45 is kept as the fallback, 6.8.0-49 is newer than running.
    assert old == ['linux-headers-6.8.0-40', 'linux-headers-6.8.0-40-generic',
                   'linux-image-6.8.0-40-generic', 'linux-modules-6.8.0-40-generic']


def test_without_fallback():
    old = kernels.find_old_kernel_packages(INSTALLED, '6.8.0-47', keep_fallback=False)
    assert 'linux-image-6.8.0-45-generic' in old
    assert 'linux-hwe-6.8-tools-6.8.0-45' in old
    assert not any('6.8.0-47' in name or '6.8.0-49' in name for name in old)


def test_only_running_kernel():
    assert kernels.find_old_kernel_packages(['linux-image-6.8.0-47-generic'], '6.8.0-47') == []


def test_unknown_running_kernel_removes_nothing():
    assert kernels.find_old_kernel_packages(INSTALLED, None) == []


def test_running_version_from_uname():
    with mock.patch('os.uname') as uname:
        uname.return_value.release = '6.8.0-45-generic'
        assert kernels.get_running_version() == '6.8.0-45'
        uname.return_value.release = '6.6.1-arch1'
        assert kernels.get_running_version() is None
