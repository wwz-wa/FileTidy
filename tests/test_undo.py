"""撤销测试：能恢复已完成的移动/重命名，且绝不覆盖用户现有文件。"""

from __future__ import annotations

from core.classify import build_classify_preview
from core.executor import execute_plan
from core.models import UndoStatus
from core.rename import RenameRule, build_rename_preview
from core.undo import can_undo, undo_last_operation


def test_can_undo_only_after_successful_changes(folder, make_file, scan):
    make_file("报告.txt")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    result = execute_plan(preview)
    assert result.success_count == 1
    assert can_undo(result.record) is True

    from core.models import ExecutionRecord, OperationType

    assert can_undo(ExecutionRecord(operation=OperationType.RENAME, root=folder)) is False
    assert can_undo(None) is False


def test_undo_restores_rename(folder, make_file, scan):
    original = make_file("报告.txt", content=b"content")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    result = execute_plan(preview)

    undo_result = undo_last_operation(result.record)

    assert undo_result.restored_count == 1
    assert undo_result.skipped_count == 0
    assert original.exists()
    assert original.read_bytes() == b"content"
    assert not (folder / "新_报告.txt").exists()


def test_undo_restores_classify_move(folder, make_file, scan):
    original = make_file("照片.jpg", content=b"image content")
    preview = build_classify_preview(folder, scan())
    result = execute_plan(preview)
    assert (folder / "图片" / "照片.jpg").exists()

    undo_result = undo_last_operation(result.record)

    assert undo_result.restored_count == 1
    assert original.exists()
    assert original.read_bytes() == b"image content"
    assert not (folder / "图片" / "照片.jpg").exists()
    assert (folder / "图片").is_dir()  # 撤销不删除文件夹


def test_undo_skips_when_file_moved_elsewhere(folder, make_file, scan):
    original = make_file("报告.txt", content=b"content")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    result = execute_plan(preview)

    # 用户自己把整理后的文件又改了名字
    (folder / "新_报告.txt").rename(folder / "用户改名.txt")
    undo_result = undo_last_operation(result.record)

    assert undo_result.restored_count == 0
    assert undo_result.skipped_count == 1
    assert "不在整理后的位置" in undo_result.skipped[0].reason
    assert not original.exists()
    assert (folder / "用户改名.txt").exists()


def test_undo_does_not_overwrite_file_in_original_place(folder, make_file, scan):
    original = make_file("报告.txt", content=b"old content")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    result = execute_plan(preview)

    # 用户在原文件名处放了一个新文件
    original.write_bytes(b"new user content")
    undo_result = undo_last_operation(result.record)

    assert undo_result.restored_count == 0
    assert undo_result.skipped_count == 1
    assert "原位置已有文件" in undo_result.skipped[0].reason
    assert original.read_bytes() == b"new user content"
    assert (folder / "新_报告.txt").read_bytes() == b"old content"


def test_undo_partial_when_only_some_files_changed(folder, make_file, scan):
    a = make_file("a.txt", content=b"A")
    b = make_file("b.txt", content=b"B")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    result = execute_plan(preview)

    (folder / "新_b.txt").unlink()  # 其中一个文件不见了
    undo_result = undo_last_operation(result.record)

    assert undo_result.restored_count == 1
    assert undo_result.skipped_count == 1
    assert a.exists() and a.read_bytes() == b"A"
    assert not b.exists()
    assert (folder / "新_b.txt").exists() is False


def test_undo_progress_callback(folder, make_file, scan):
    make_file("a.txt")
    make_file("b.txt")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    result = execute_plan(preview)
    calls = []

    undo_last_operation(result.record, progress_callback=lambda i, n, name: calls.append((i, n, name)))

    assert [call[0] for call in calls] == [1, 2]
    assert all(call[1] == 2 for call in calls)


def test_undo_restores_in_reverse_order(folder, make_file, scan):
    make_file("一个.txt")
    make_file("二个.txt")
    preview = build_rename_preview(folder, scan(), RenameRule(numbering=True, start_number=1, digits=2))
    result = execute_plan(preview)

    undo_result = undo_last_operation(result.record)

    assert undo_result.restored_count == 2
    assert all(item.status == UndoStatus.RESTORED for item in undo_result.restored)
    assert (folder / "一个.txt").exists()
    assert (folder / "二个.txt").exists()
