"""执行整理计划。

执行前会再次检查原文件与目标位置，绝不静默覆盖文件；
单个文件失败不会影响其他文件，也不会导致程序崩溃。
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable

from core.errors import friendly_error
from core.logger import log_event
from core.paths import is_within_root
from core.models import (
    ExecutionRecord,
    ExecutionResult,
    Failure,
    MoveRecord,
    OperationType,
    PreviewResult,
)

ProgressCallback = Callable[[int, int, str], None]


def execute_plan(
    preview: PreviewResult, progress_callback: ProgressCallback | None = None
) -> ExecutionResult:
    """执行预览中状态为「可执行」的条目。

    ``progress_callback(当前序号, 总数, 文件名)`` 会在每个文件处理完成后调用。
    """
    record = ExecutionRecord(operation=preview.operation, root=preview.root)
    failures: list[Failure] = []
    items = preview.ready_items
    total = len(items)

    for index, item in enumerate(items, start=1):
        if not is_within_root(preview.root, item.source) or not is_within_root(preview.root, item.target):
            failures.append(
                Failure(item.source, item.target, "路径包含链接或超出所选文件夹，已跳过")
            )
            log_event(f"跳过（路径越界）：{item.source} -> {item.target}", logging.WARNING)
        elif item.source.is_symlink():
            failures.append(Failure(item.source, item.target, "原位置已变成链接，已跳过"))
            log_event(f"跳过（原文件是链接）：{item.source}", logging.WARNING)
        elif not item.source.is_file():
            failures.append(
                Failure(item.source, item.target, "原文件已不存在，可能已被移动或删除")
            )
            log_event(f"跳过（原文件不存在）：{item.source}", logging.WARNING)
        elif item.target.exists() and not (
            preview.operation == OperationType.RENAME
            and str(item.source) != str(item.target)
            and str(item.source).casefold() == str(item.target).casefold()
        ):
            # 预览之后目标可能刚被创建；仅改变自身名称大小写不属于冲突。
            failures.append(
                Failure(item.source, item.target, "目标位置已有同名文件，已跳过以避免覆盖")
            )
            log_event(f"跳过（目标已存在）：{item.target}", logging.WARNING)
        else:
            try:
                if preview.operation == OperationType.CLASSIFY:
                    # 只创建目标文件夹，不删除任何文件夹
                    item.target.parent.mkdir(parents=True, exist_ok=True)
                os.rename(item.source, item.target)
                record.moves.append(MoveRecord(source=item.source, target=item.target))
                log_event(f"完成 {preview.operation.value}：{item.source} -> {item.target}")
            except OSError as exc:
                reason = friendly_error(exc)
                failures.append(Failure(item.source, item.target, reason))
                log_event(
                    f"失败 {preview.operation.value}：{item.source} -> {item.target}；{reason}",
                    logging.WARNING,
                )

        if progress_callback is not None:
            progress_callback(index, total, item.source_name)

    return ExecutionResult(record=record, failures=failures)
