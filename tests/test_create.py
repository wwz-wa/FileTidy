"""自定义生成目录与文件的测试。"""

from __future__ import annotations

from core.constants import APP_NAME
from core.create import (
    CreateRule,
    build_create_preview,
    execute_create,
    parse_folder_lines,
    render_name,
    undo_create,
)
from core.models import PlanStatus


def test_parse_folder_lines_supports_both_separators_and_comments():
    paths, errors = parse_folder_lines(
        "项目/需求\n项目\\设计\n# 注释行\n\n素材/图片/手机"
    )
    assert paths == ["项目/需求", "项目/设计", "素材/图片/手机"]
    assert errors == []


def test_parse_folder_lines_rejects_escape_and_absolute_paths():
    paths, errors = parse_folder_lines("../外部\nC:/Windows\n项目/..\\越界")
    assert paths == []
    assert len(errors) == 3


def test_placeholder_rendering():
    rule = CreateRule(name_base="报告", start_number=7, digits=3)
    assert render_name("文件_{编号}", 7, 3, rule) == "文件_007"
    assert render_name("{名称}_{编号}", 7, 3, rule) == "报告_007"
    assert len(render_name("{日期}", 7, 3, rule)) == 8


def test_preview_expands_nested_folders_and_names_files(folder):
    rule = CreateRule(
        folder_text="项目/需求\n项目/设计/详细",
        target_folder="项目/需求",
        name_template="需求_{编号}",
        count=3,
        start_number=1,
        digits=2,
        extension=".docx",
    )
    preview = build_create_preview(folder, rule)

    folders = [item.display for item in preview.items if item.kind == "folder"]
    files = [item.display for item in preview.items if item.kind == "file"]
    assert folders == ["项目", "项目/需求", "项目/设计", "项目/设计/详细"]
    assert files == ["需求_01.docx", "需求_02.docx", "需求_03.docx"]
    assert all(item.status == PlanStatus.READY for item in preview.items)


def test_existing_folder_is_skipped_not_overwritten(folder, make_file):
    (folder / "项目").mkdir()
    make_file("项目/需求_001.docx")
    rule = CreateRule(
        folder_text="项目",
        target_folder="项目",
        name_template="需求_{编号}",
        count=1,
        extension=".docx",
    )
    preview = build_create_preview(folder, rule)

    folder_item = [i for i in preview.items if i.kind == "folder"][0]
    file_item = [i for i in preview.items if i.kind == "file"][0]
    assert folder_item.status == PlanStatus.SKIPPED
    assert file_item.status == PlanStatus.CONFLICT
    assert preview.has_blockers


def test_execute_creates_folders_and_empty_files(folder):
    rule = CreateRule(
        folder_text="资料/图片",
        target_folder="资料",
        name_template="记录_{编号}",
        count=2,
        extension=".txt",
    )
    preview = build_create_preview(folder, rule)
    result = execute_create(preview)

    assert result.success_count == 4  # 资料、资料/图片 两个文件夹 + 两个文件
    assert (folder / "资料" / "图片").is_dir()
    assert (folder / "资料" / "记录_001.txt").read_text(encoding="utf-8") == ""
    assert (folder / "资料" / "记录_002.txt").exists()


def test_execute_does_not_overwrite_file_created_after_preview(folder):
    rule = CreateRule(name_template="新文件_{编号}", count=1)
    preview = build_create_preview(folder, rule)
    target = folder / "新文件_001"
    target.write_text("用户内容", encoding="utf-8")  # 预览后出现

    result = execute_create(preview)

    assert result.success_count == 0
    assert result.failure_count == 1
    assert target.read_text(encoding="utf-8") == "用户内容"


def test_undo_removes_only_created_empty_items(folder, make_file):
    rule = CreateRule(folder_text="项目/子目录", name_template="空_{编号}", count=2, extension=".txt")
    preview = build_create_preview(folder, rule)
    result = execute_create(preview)
    assert (folder / "项目" / "子目录").is_dir()
    assert (folder / "空_001.txt").exists()

    undo_result = undo_create(result.record)

    assert undo_result.restored_count == 4
    assert not (folder / "项目").exists()
    assert not (folder / "空_001.txt").exists()
    assert not (folder / "空_002.txt").exists()


def test_undo_keeps_items_with_user_content(folder, make_file):
    rule = CreateRule(folder_text="项目", name_template="文件_{编号}", count=1, extension=".txt")
    result = execute_create(build_create_preview(folder, rule))

    # 用户往其中一个空白文件和文件夹里放入内容
    (folder / "文件_001.txt").write_text("用户写的", encoding="utf-8")
    (folder / "项目").mkdir(exist_ok=True)
    make_file("项目/用户文件.txt")

    undo_result = undo_create(result.record)

    assert undo_result.skipped_count == 2
    assert (folder / "文件_001.txt").read_text(encoding="utf-8") == "用户写的"
    assert (folder / "项目" / "用户文件.txt").exists()


def test_invalid_rules_are_reported(folder):
    preview = build_create_preview(
        folder,
        CreateRule(name_template="文件_{编号}", count=0, start_number=1, digits=2),
    )
    assert preview.has_blockers
    assert "数量" in preview.items[0].reason

    preview = build_create_preview(
        folder,
        CreateRule(name_template="文件_{编号}", count=3, start_number=99, digits=2),
    )
    assert preview.has_blockers
    assert "位数" in preview.items[0].reason


def test_paths_cannot_escape_selected_folder(folder):
    preview = build_create_preview(
        folder, CreateRule(folder_text="../外部", name_template="文件_{编号}", count=1)
    )
    assert preview.has_blockers


def test_product_name_is_centralized():
    assert APP_NAME == "拾整 FileTidy"

def test_leaf_mode_generates_for_every_independent_root(folder):
    rule = CreateRule(
        folder_text="项目甲/文档\n项目甲/设计/初稿\n项目乙/文档",
        target_mode="leaf",
        name_template="任务_{编号}",
        count=1,
        extension="txt",
    )
    preview = build_create_preview(folder, rule)

    expected = {
        "项目甲/文档/任务_001.txt",
        "项目甲/设计/初稿/任务_001.txt",
        "项目乙/文档/任务_001.txt",
    }
    file_items = [item for item in preview.ready_items if item.kind == "file"]
    assert {item.display for item in file_items} == expected
    result = execute_create(preview)
    assert result.failure_count == 0
    for relative in expected:
        path = folder.joinpath(*relative.split("/"))
        assert path.is_file()
        assert path.read_bytes() == b""
    assert not (folder / "任务_001.txt").exists()


def test_all_mode_includes_parent_and_child_directories(folder):
    preview = build_create_preview(
        folder,
        CreateRule(
            folder_text="甲/子\n乙/子",
            target_mode="all",
            name_template="资料_{编号}",
            count=1,
            extension=".md",
        ),
    )
    actual = {item.display for item in preview.ready_items if item.kind == "file"}
    assert actual == {
        "甲/资料_001.md",
        "甲/子/资料_001.md",
        "乙/资料_001.md",
        "乙/子/资料_001.md",
    }


def test_custom_extension_normalization_and_template_validation(folder):
    preview = build_create_preview(
        folder,
        CreateRule(name_template="模型_{编号}", count=1, extension="blend"),
    )
    assert not preview.has_blockers
    assert preview.ready_items[0].path.name == "模型_001.blend"

    duplicate = build_create_preview(
        folder,
        CreateRule(name_template="固定名称", count=2, extension=".txt"),
    )
    assert duplicate.has_blockers
    assert "必须包含 {编号}" in duplicate.items[0].reason

    unknown = build_create_preview(
        folder,
        CreateRule(name_template="资料_{序号}", count=1),
    )
    assert unknown.has_blockers
    assert "{序号}" in unknown.items[0].reason
