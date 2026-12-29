"""撤销上一次整理操作。

撤销会把文件恢复到原始位置。恢复前检查当前文件是否仍在预期位置，
并且确认原位置没有新文件，避免覆盖用户在整理后新增的内容。
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable

from core.errors import friendly_error
from core.logger import log_event
from core.paths import is_within_root
from core.models import ExecutionRecord, OperationType, UndoItem, UndoResult, UndoStatus

ProgressCallback = Callable[[int, int, str], None]


def can_undo(record: ExecutionRecord | None) -> bool:
    """是否存在可以撤销的操作。"""
    return record is not None and bool(record.moves)


def undo_last_operation(
    record: ExecutionRecord, progress_callback: ProgressCallback | None = None
) -> UndoResult:
    """撤销记录中的全部移动，返回逐条结果。"""
    result = UndoResult()
    moves = list(reversed(record.moves))
    total = len(moves)

    for index, move in enumerate(moves, start=1):
        current = move.target
        original = move.source

        if (
            not is_within_root(record.root, current)
            or not is_within_root(record.root, original)
            or current.is_symlink()
        ):
            result.skipped.append(
                UndoItem(current, original, UndoStatus.SKIPPED, "路径包含链接或超出原目录，已跳过")
            )
            log_event(f"撤销跳过（路径越界）：{current} -> {original}", logging.WARNING)
        elif not current.is_file():
            result.skipped.append(
                UndoItem(
                    source=current,
                    target=original,
                    status=UndoStatus.SKIPPED,
                    reason="文件已不在整理后的位置，已跳过",
                )
            )
            log_event(f"撤销跳过（文件不在预期位置）：{current}", logging.WARNING)
        elif original.exists() and not (
            record.operation == OperationType.RENAME
            and str(current) != str(original)
            and str(current).casefold() == str(original).casefold()
        ):
            # 用户可能在原位置放了新文件；仅恢复名称大小写不属于冲突。
            result.skipped.append(
                UndoItem(
                    source=current,
                    target=original,
                    status=UndoStatus.SKIPPED,
                    reason="原位置已有文件，为避免覆盖已跳过",
                )
            )
            log_event(f"撤销跳过（原位置已有文件）：{original}", logging.WARNING)
        else:
            try:
                # 原目录通常仍然存在；这里只创建，不删除任何目录
                original.parent.mkdir(parents=True, exist_ok=True)
                os.rename(current, original)
                result.restored.append(
                    UndoItem(source=current, target=original, status=UndoStatus.RESTORED)
                )
                log_event(f"撤销完成：{current} -> {original}")
            except OSError as exc:
                reason = friendly_error(exc)
                result.failures.append(
                    UndoItem(
                        source=current,
                        target=original,
                        status=UndoStatus.FAILED,
                        reason=reason,
                    )
                )
                log_event(
                    f"撤销失败：{current} -> {original}；{reason}", logging.WARNING
                )

        if progress_callback is not None:
            progress_callback(index, total, current.name)

    return result
