from unittest import mock

from ubuntucleaner.core.cruft import Cruft
from ubuntucleaner.core.plugin import Plugin
from ubuntucleaner.plugins import PLUGIN_CLASSES, get_plugin, get_plugins, system


def test_plugin_ids_are_unique_and_complete():
    ids = [cls.id for cls in PLUGIN_CLASSES]
    assert len(ids) == len(set(ids))
    assert all(ids) and all(cls.title for cls in PLUGIN_CLASSES)


def test_get_plugin():
    assert isinstance(get_plugin('apt-cache'), system.AptCachePlugin)


def test_get_plugins_skips_broken_availability_checks():
    with mock.patch.object(system.AptCachePlugin, 'is_available', side_effect=RuntimeError):
        ids = [p.id for p in get_plugins(available_only=True)]
    assert 'apt-cache' not in ids
    assert len(get_plugins(available_only=False)) == len(PLUGIN_CLASSES)


def test_apt_cache_scan_and_clean(tmp_path):
    (tmp_path / 'a_1_all.deb').write_bytes(b'x' * 10)
    (tmp_path / 'lock').write_text('')
    plugin = system.AptCachePlugin()
    plugin.archives = str(tmp_path)
    items = plugin.scan()
    assert [(i.key, i.size) for i in items] == [('a_1_all.deb', 10)]

    helper = mock.Mock()
    helper.delete_apt_cache_files.return_value = [('a_1_all.deb', False, 'busy')]
    [result] = plugin.clean(items, helper)
    assert not result.ok and result.message == 'busy'


def test_package_clean_is_all_or_nothing():
    items = [Cruft('liba', 'liba'), Cruft('libb', 'libb')]
    helper = mock.Mock()
    helper.remove_packages.return_value = (False, 'E: Could not get lock')
    results = system.UnneededPackagesPlugin().clean(items, helper)
    helper.remove_packages.assert_called_once_with(['liba', 'libb'])
    assert [r.ok for r in results] == [False, False]
    assert 'lock' in results[0].message


def test_snap_scan(tmp_path):
    (tmp_path / 'firefox_4848.snap').write_bytes(b'x' * 7)
    plugin = system.SnapRevisionsPlugin()
    plugin.snaps_dir = str(tmp_path)
    with mock.patch('ubuntucleaner.core.system.get_disabled_snap_revisions',
                    return_value=[('firefox', '4848', '130')]):
        [item] = plugin.scan()
    assert (item.snap, item.revision, item.size) == ('firefox', '4848', 7)


def _fake_ref(name, ref, size):
    r = mock.Mock()
    r.get_name.return_value = name
    r.format_ref.return_value = ref
    r.get_installed_size.return_value = size
    return r


def test_flatpak_scan_and_clean_per_installation():
    user = mock.Mock()
    user.get_is_user.return_value = True
    user.list_unused_refs.return_value = [_fake_ref('org.gnome.Platform', 'runtime/org.gnome.Platform/x86_64/45', 100)]
    system_inst = mock.Mock()
    system_inst.get_is_user.return_value = False
    system_inst.get_id.return_value = 'default'
    system_inst.list_unused_refs.return_value = [
        _fake_ref('org.kde.Platform', 'runtime/org.kde.Platform/x86_64/5.15', 200)]

    plugin = system.FlatpakUnusedPlugin()
    with mock.patch.object(plugin, '_installations', return_value=[user, system_inst]):
        items = plugin.scan()
    assert [i.size for i in items] == [100, 200]

    runner = mock.Mock(return_value=(0, ''))
    results = plugin.clean(items, runner=runner)
    assert all(r.ok for r in results)
    assert runner.call_args_list == [
        mock.call(['flatpak', 'uninstall', '--noninteractive', '-y', '--user',
                   'runtime/org.gnome.Platform/x86_64/45']),
        mock.call(['flatpak', 'uninstall', '--noninteractive', '-y', '--system',
                   'runtime/org.kde.Platform/x86_64/5.15']),
    ]


def test_base_plugin_defaults():
    plugin = Plugin()
    assert plugin.is_available() and plugin.scan() == []
