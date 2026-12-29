"""分类规则测试。"""

from __future__ import annotations

from core.classify import build_classify_preview, category_of, folder_of
from core.constants import CATEGORY_FOLDERS
from core.models import PlanStatus


def test_category_mapping_is_centralized_and_correct():
    expected = {
        ".jpg": "图片",
        ".docx": "文档",
        ".mp4": "视频",
        ".mp3": "音频",
        ".zip": "压缩包",
        ".xyz": "其他",
    }
    for extension, folder_name in expected.items():
        assert folder_of(extension) == folder_name
    assert category_of(".PDF") == "document"
    assert set(CATEGORY_FOLDERS.values()) == {"图片", "文档", "视频", "音频", "压缩包", "其他"}


def test_classify_preview_targets(folder, make_file, scan):
    make_file("照片.jpg")
    make_file("合同.pdf")
    make_file("电影.mp4")
    make_file("音乐.mp3")
    make_file("资料.zip")
    make_file("未知扩展.abc")

    preview = build_classify_preview(folder, scan())
    mapping = {item.source_name: item.target_name for item in preview.items}

    assert mapping == {
        "照片.jpg": "图片\\照片.jpg",
        "合同.pdf": "文档\\合同.pdf",
        "电影.mp4": "视频\\电影.mp4",
        "音乐.mp3": "音频\\音乐.mp3",
        "资料.zip": "压缩包\\资料.zip",
        "未知扩展.abc": "其他\\未知扩展.abc",
    }
    assert all(item.status == PlanStatus.READY for item in preview.items)


def test_uppercase_extension_uses_same_category(folder, make_file, scan):
    make_file("照片.JPG")
    preview = build_classify_preview(folder, scan())
    assert preview.items[0].target_name == "图片\\照片.JPG"


def test_existing_target_file_is_conflict_and_will_be_skipped(folder, make_file, scan):
    make_file("照片.jpg")
    make_file("照片.jpg", parent=folder / "图片")

    preview = build_classify_preview(folder, scan())
    assert preview.items[0].status == PlanStatus.CONFLICT
    assert "已有同名文件" in preview.items[0].reason
    assert preview.ready_items == []


def test_folder_name_occupied_by_file_is_conflict(folder, make_file, scan):
    make_file("照片.jpg")
    make_file("图片")  # 与分类文件夹同名的文件，没有扩展名

    preview = build_classify_preview(folder, scan())
    conflict = [item for item in preview.items if item.source_name == "照片.jpg"][0]
    assert conflict.status == PlanStatus.CONFLICT
    assert "已有同名文件" in conflict.reason


def test_preview_does_not_create_folders(folder, make_file, scan):
    make_file("照片.jpg")
    build_classify_preview(folder, scan())
    assert not (folder / "图片").exists()


def test_custom_mapping_can_be_changed(monkeypatch):
    """分类映射集中维护，修改后立刻生效。"""
    monkeypatch.setitem(
        __import__("core.constants", fromlist=["EXTENSION_CATEGORIES"]).EXTENSION_CATEGORIES,
        ".abc",
        "video",
    )
    assert category_of(".abc") == "video"

def test_custom_formats_override_builtin_and_support_nested_folder(folder, make_file, scan):
    from core.classify import parse_custom_categories

    make_file("设计.psd")
    make_file("论文.caj")
    mapping, errors = parse_custom_categories("psd=素材/设计源文件\n.caj=文档/论文")
    assert errors == []
    preview = build_classify_preview(folder, scan(), mapping)

    assert [item.target_name for item in preview.items] == [
        "文档\\论文\\论文.caj",
        "素材\\设计源文件\\设计.psd",
    ]
    assert all(item.status == PlanStatus.READY for item in preview.items)


def test_recursive_classify_blocks_duplicate_target_before_moving(folder, make_file, scan):
    make_file("甲/报告.txt", b"first")
    make_file("乙/报告.txt", b"second")

    from core.scanner import scan_files
    files, errors = scan_files(folder, recursive=True)
    assert errors == []

    preview = build_classify_preview(folder, files)

    assert preview.ready_items == []
    assert len(preview.blocked_items) == 2
    assert all("多个来源" in item.reason for item in preview.blocked_items)
    assert (folder / "甲" / "报告.txt").read_bytes() == b"first"
    assert (folder / "乙" / "报告.txt").read_bytes() == b"second"


def test_already_classified_file_is_skipped(folder, make_file):
    from core.models import FileItem

    path = make_file("文档/报告.txt")
    preview = build_classify_preview(folder, [FileItem(path)])
    assert preview.ready_items == []
    assert preview.items[0].status == PlanStatus.SKIPPED
    assert "无需处理" in preview.items[0].reason
