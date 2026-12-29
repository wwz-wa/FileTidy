"""执行阶段测试：不覆盖、不崩溃、不递归。"""

from __future__ import annotations

from core.classify import build_classify_preview
from core.executor import execute_plan
from core.models import OperationType
from core.rename import RenameRule, build_rename_preview


def test_execute_rename_moves_file_and_keeps_content(folder, make_file, scan):
    original = make_file("报告.txt", content=b"important content")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))

    result = execute_plan(preview)

    assert result.success_count == 1
    assert result.failure_count == 0
    assert not original.exists()
    assert (folder / "新_报告.txt").read_bytes() == b"important content"
    assert result.record.operation == OperationType.RENAME
    assert result.record.moves[0].source == original
    assert result.record.moves[0].target == folder / "新_报告.txt"


def test_execute_classify_creates_folder_and_moves_file(folder, make_file, scan):
    original = make_file("照片.jpg", content=b"image content")
    preview = build_classify_preview(folder, scan())

    result = execute_plan(preview)

    assert result.success_count == 1
    assert not original.exists()
    assert (folder / "图片" / "照片.jpg").read_bytes() == b"image content"
    assert (folder / "图片").is_dir()
    assert folder.is_dir()  # 原文件夹没有被删除


def test_target_created_after_preview_is_not_overwritten(folder, make_file, scan):
    source = make_file("报告.txt", content=b"original content")
    target = folder / "新_报告.txt"
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    target.write_bytes(b"file created by user")  # 预览之后才出现

    result = execute_plan(preview)

    assert result.success_count == 0
    assert result.failure_count == 1
    assert "跳过" in result.failures[0].reason
    assert source.read_bytes() == b"original content"
    assert target.read_bytes() == b"file created by user"


def test_missing_source_does_not_crash(folder, make_file, scan):
    source = make_file("消失.txt")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    source.unlink()

    result = execute_plan(preview)

    assert result.success_count == 0
    assert result.failure_count == 1
    assert "不存在" in result.failures[0].reason


def test_one_failure_does_not_stop_other_files(folder, make_file, scan):
    lost = make_file("消失.txt")
    keep = make_file("保留.txt", content=b"kept content")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    lost.unlink()

    result = execute_plan(preview)

    assert result.success_count == 1
    assert result.failure_count == 1
    assert (folder / "新_保留.txt").read_bytes() == b"kept content"


def test_progress_callback_is_called_for_every_file(folder, make_file, scan):
    make_file("a.txt")
    make_file("b.txt")
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    calls = []

    execute_plan(preview, progress_callback=lambda i, n, name: calls.append((i, n, name)))

    assert [call[0] for call in calls] == [1, 2]
    assert all(call[1] == 2 for call in calls)
    assert {call[2] for call in calls} == {"a.txt", "b.txt"}


def test_execute_does_not_touch_subfolder_files(folder, make_file, scan):
    sub = folder / "子文件夹"
    nested = make_file("子文件.txt", parent=sub)
    make_file("顶层.txt")

    preview = build_classify_preview(folder, scan())
    result = execute_plan(preview)

    assert result.success_count == 1
    assert nested.exists()
    assert not (sub / "文档").exists()


def test_no_files_executes_safely(folder, scan):
    preview = build_rename_preview(folder, scan(), RenameRule(prefix="新_"))
    result = execute_plan(preview)
    assert result.success_count == 0
    assert result.failure_count == 0


def test_execute_does_not_delete_folders(folder, make_file, scan):
    sub = folder / "重要子文件夹"
    make_file("里面的文件.txt", parent=sub)
    make_file("照片.jpg")
    preview = build_classify_preview(folder, scan())

    execute_plan(preview)

    assert sub.exists()
    assert (sub / "里面的文件.txt").exists()
