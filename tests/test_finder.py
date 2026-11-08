import os

import pytest

from cleanhub.core.finder import find_files, parse_extensions


def test_extensions_and_large_files(tmp_path):
    (tmp_path / 'one.JPG').write_bytes(b'1234')
    (tmp_path / 'two.jpg').write_bytes(b'12')
    (tmp_path / 'other.txt').write_bytes(b'123456')
    extensions = parse_extensions(' .jpg, PNG, , . ')
    assert extensions == ('.jpg', '.png')
    results, skipped = find_files(tmp_path, extensions)
    assert [os.path.basename(item.path) for item in results] == ['one.JPG', 'two.jpg']
    assert skipped == 0


def test_duplicates_compare_content_and_ignore_links(tmp_path):
    (tmp_path / 'a.txt').write_bytes(b'abc')
    (tmp_path / 'b.txt').write_bytes(b'abc')
    (tmp_path / 'c.txt').write_bytes(b'xyz')
    (tmp_path / 'ignored.jpg').write_bytes(b'abc')
    (tmp_path / 'link.txt').symlink_to(tmp_path / 'a.txt')
    os.link(tmp_path / 'a.txt', tmp_path / 'hardlink.txt')
    groups, skipped = find_files(tmp_path, ('.txt',), duplicates=True)
    assert len(groups) == 1
    assert len(groups[0]) == 2
    assert {open(item.path, 'rb').read() for item in groups[0]} == {b'abc'}
    assert skipped == 0


def test_cancel_and_root_symlink(tmp_path):
    (tmp_path / 'data').write_text('data')
    assert find_files(tmp_path, cancelled=lambda: True)[0] == []
    link = tmp_path.parent / (tmp_path.name + '-link')
    link.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError):
        find_files(link)
