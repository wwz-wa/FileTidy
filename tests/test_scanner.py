"""扫描测试：只处理第一层文件，不递归，不修改任何内容。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.scanner import scan_files


def test_scan_only_first_level(folder, make_file, scan):
    make_file("照片.jpg")
    make_file("报告.docx")
    sub = folder / "子文件夹"
    make_file("深层文件.txt", parent=sub)

    items = scan()

    assert {item.name for item in items} == {"照片.jpg", "报告.docx"}
    assert all(item.path.parent == folder for item in items)


def test_scan_ignores_subdirectories(folder, make_file, scan):
    (folder / "空子文件夹").mkdir()
    make_file("顶层.txt")

    assert [item.name for item in scan()] == ["顶层.txt"]


def test_scan_empty_folder(folder, scan):
    assert scan() == []


def test_scan_sorted_case_insensitive(folder, make_file, scan):
    make_file("beta.txt")
    make_file("Alpha.txt")
    make_file("中间.txt")

    assert [item.name for item in scan()] == ["Alpha.txt", "beta.txt", "中间.txt"]


def test_scan_nonexistent_folder(tmp_path):
    items, errors = scan_files(tmp_path / "不存在的文件夹")
    assert items == []
    assert errors and "不存在" in errors[0]


def test_scan_file_instead_of_folder(folder, make_file):
    target = make_file("这是个文件.txt")
    items, errors = scan_files(target)
    assert items == []
    assert errors and "不是文件夹" in errors[0]


def test_scan_does_not_modify_files(folder, make_file, scan):
    path = make_file("原样保留.txt", content=b"original content")
    before = path.read_bytes()
    scan()
    assert path.read_bytes() == before
    assert path.exists()


def test_scan_skips_symlink(folder, make_file, scan):
    target = make_file("真实文件.txt")
    link = folder / "快捷方式.lnk"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("当前环境不允许创建符号链接")
    assert [item.name for item in scan()] == ["真实文件.txt"]

def test_recursive_scan_reads_all_nested_files_in_stable_order(folder, make_file):
    make_file("根目录.txt", b"root")
    make_file("甲/第二层.txt", b"second")
    make_file("甲/深层/第三层.txt", b"third")
    make_file("乙/另一个.txt", b"other")

    items, errors = scan_files(folder, recursive=True)

    assert errors == []
    relative = [str(item.path.relative_to(folder)) for item in items]
    assert set(relative) == {
        "根目录.txt",
        "甲\\第二层.txt",
        "甲\\深层\\第三层.txt",
        "乙\\另一个.txt",
    }
    assert relative == sorted(relative, key=str.casefold)
