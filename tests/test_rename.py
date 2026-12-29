"""重命名规则测试。"""

from __future__ import annotations

from core.models import PlanStatus
from core.rename import RenameRule, build_rename_preview, validate_filename


def statuses(preview):
    return [item.status for item in preview.items]


def targets(preview):
    return [item.target_name for item in preview.items]


def test_prefix_and_suffix(folder, make_file, scan):
    make_file("照片.jpg")
    make_file("笔记.txt")
    preview = build_rename_preview(
        folder, scan(), RenameRule(prefix="假期_", suffix="_备份")
    )
    assert targets(preview) == ["假期_照片_备份.jpg", "假期_笔记_备份.txt"]
    assert all(status == PlanStatus.READY for status in statuses(preview))


def test_replace_text(folder, make_file, scan):
    make_file("报告_初稿.docx")
    preview = build_rename_preview(
        folder, scan(), RenameRule(find_text="初稿", replace_text="终稿")
    )
    assert targets(preview) == ["报告_终稿.docx"]


def test_numbering_start_and_digits(folder, make_file, scan):
    make_file("c.txt")
    make_file("a.txt")
    make_file("b.txt")
    preview = build_rename_preview(
        folder, scan(), RenameRule(numbering=True, start_number=5, digits=3)
    )
    assert targets(preview) == ["005_a.txt", "006_b.txt", "007_c.txt"]


def test_original_extension_is_preserved(folder, make_file, scan):
    make_file("照片.JPG")
    make_file("资料.TXT")
    make_file("无扩展名")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    assert set(targets(preview)) == {"新_照片.JPG", "新_资料.TXT", "新_无扩展名"}


def test_empty_name_is_rejected(folder, make_file, scan):
    make_file("报告.txt")
    preview = build_rename_preview(
        folder, scan(), RenameRule(find_text="报告", replace_text="")
    )
    assert statuses(preview) == [PlanStatus.ERROR]
    assert "空" in preview.items[0].reason
    assert preview.has_blockers


def test_illegal_windows_characters_in_rules_are_rejected(folder, make_file, scan):
    make_file("报告.txt")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="不合?法_"))
    assert statuses(preview) == [PlanStatus.ERROR]
    assert "不能使用的字符" in preview.items[0].reason


def test_illegal_windows_characters_in_generated_name_are_rejected():
    for name in ['a:b.txt', 'a/b.txt', 'a*b.txt', 'a?b.txt', 'a"b.txt', 'a|b.txt']:
        reason = validate_filename(name)
        assert reason is not None and "不能使用的字符" in reason, name


def test_reserved_windows_name_is_rejected(folder, make_file, scan):
    make_file("报告.txt")
    preview = build_rename_preview(
        folder, scan(), RenameRule(find_text="报告", replace_text="CON")
    )
    assert statuses(preview) == [PlanStatus.ERROR]
    assert "保留名称" in preview.items[0].reason


def test_trailing_dot_and_space_are_rejected():
    assert validate_filename("报告.") is not None
    assert validate_filename("报告 ") is not None
    assert validate_filename("正常.txt") is None


def test_duplicate_targets_are_blocked_without_overwrite(folder, make_file, scan):
    source = make_file("x.txt", content=b"original")
    destination = make_file("y.txt", content=b"existing")
    preview = build_rename_preview(
        folder, scan(), RenameRule(find_text="x", replace_text="y")
    )
    # 重名必须阻止执行，且不能覆盖已经存在的目标文件
    assert preview.has_blockers
    assert any(item.status == PlanStatus.CONFLICT for item in preview.items)
    assert "同名文件" in preview.blocked_items[0].reason
    assert source.read_bytes() == b"original"
    assert destination.read_bytes() == b"existing"


def test_existing_target_is_blocked(folder, make_file, scan):
    make_file("已存在.txt")
    make_file("报告.txt")
    preview = build_rename_preview(
        folder, scan(), RenameRule(find_text="报告", replace_text="已存在")
    )
    conflict_items = [item for item in preview.items if item.status == PlanStatus.CONFLICT]
    assert len(conflict_items) == 1
    assert "已有同名文件" in conflict_items[0].reason


def test_case_insensitive_target_conflict(folder, make_file, scan):
    make_file("TARGET.txt")
    make_file("报告.txt")
    preview = build_rename_preview(
        folder, scan(), RenameRule(find_text="报告", replace_text="target")
    )
    assert any(item.status == PlanStatus.CONFLICT for item in preview.items)


def test_unchanged_name_is_skipped(folder, make_file, scan):
    make_file("原样.txt")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix=""))
    assert statuses(preview) == [PlanStatus.SKIPPED]
    assert preview.ready_items == []


def test_invalid_rule_parameters_are_reported(folder, make_file, scan):
    make_file("a.txt")
    preview = build_rename_preview(
        folder,
        scan(),
        RenameRule(numbering=True, start_number=-1, digits=3),
    )
    assert statuses(preview) == [PlanStatus.ERROR]
    assert "起始编号" in preview.items[0].reason

    preview = build_rename_preview(
        folder, scan(), RenameRule(numbering=True, start_number=1, digits=0)
    )
    assert statuses(preview) == [PlanStatus.ERROR]


def test_number_overflow_is_reported(folder, make_file, scan):
    make_file("a.txt")
    make_file("b.txt")
    preview = build_rename_preview(
        folder,
        scan(),
        RenameRule(numbering=True, start_number=9, digits=1),
    )
    assert statuses(preview) == [PlanStatus.READY, PlanStatus.ERROR]
    assert "编号" in preview.items[1].reason


def test_preview_does_not_modify_files(folder, make_file, scan):
    path = make_file("报告.txt", content=b"original content")
    build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    assert path.read_bytes() == b"original content"
    assert path.exists()

def test_recursive_rename_keeps_each_parent_and_allows_same_names(folder, make_file):
    from core.executor import execute_plan
    from core.scanner import scan_files

    first = make_file("同名.txt", b"first")
    second = make_file("子目录/同名.txt", b"second")
    files, errors = scan_files(folder, recursive=True)
    assert errors == []
    preview = build_rename_preview(folder, files, RenameRule(prefix="整理_"))

    assert not preview.has_blockers
    assert [item.target_name for item in preview.items] == ["整理_同名.txt", "子目录\\整理_同名.txt"]
    result = execute_plan(preview)
    assert result.success_count == 2
    assert result.failures == []
    assert (folder / "整理_同名.txt").read_bytes() == b"first"
    assert (folder / "子目录" / "整理_同名.txt").read_bytes() == b"second"
    assert not first.exists()
    assert not second.exists()
