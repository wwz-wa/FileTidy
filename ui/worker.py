"""后台工作线程：文件操作不阻塞界面。"""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from core.errors import friendly_error
from core.executor import execute_plan
from core.models import ExecutionRecord, PreviewResult
from core.undo import undo_last_operation


class OperationWorker(QThread):
    """执行整理计划的线程。"""

    progress = Signal(int, int, str)   # 当前序号、总数、文件名
    succeeded = Signal(object)         # ExecutionResult
    crashed = Signal(str)

    def __init__(self, preview: PreviewResult, parent=None):
        super().__init__(parent)
        self._preview = preview

    def run(self) -> None:
        try:
            result = execute_plan(
                self._preview,
                progress_callback=lambda i, n, name: self.progress.emit(i, n, name),
            )
            self.succeeded.emit(result)
        except Exception as exc:  # 兜底：任何意外都不让界面崩溃
            self.crashed.emit(friendly_error(exc))


class UndoWorker(QThread):
    """撤销上一次操作的线程。"""

    progress = Signal(int, int, str)
    succeeded = Signal(object)         # UndoResult
    crashed = Signal(str)

    def __init__(self, record: ExecutionRecord, parent=None):
        super().__init__(parent)
        self._record = record

    def run(self) -> None:
        try:
            result = undo_last_operation(
                self._record,
                progress_callback=lambda i, n, name: self.progress.emit(i, n, name),
            )
            self.succeeded.emit(result)
        except Exception as exc:
            self.crashed.emit(friendly_error(exc))


class CreateWorker(QThread):
    """执行目录与文件生成的线程。"""

    progress = Signal(int, int, str)
    succeeded = Signal(object)         # CreateResult
    crashed = Signal(str)

    def __init__(self, preview, parent=None):
        super().__init__(parent)
        self._preview = preview

    def run(self) -> None:
        try:
            from core.create import execute_create

            result = execute_create(
                self._preview,
                progress_callback=lambda i, n, name: self.progress.emit(i, n, name),
            )
            self.succeeded.emit(result)
        except Exception as exc:
            self.crashed.emit(friendly_error(exc))


class CreateUndoWorker(QThread):
    """撤销目录与文件生成的线程。"""

    progress = Signal(int, int, str)
    succeeded = Signal(object)         # UndoResult
    crashed = Signal(str)

    def __init__(self, record, parent=None):
        super().__init__(parent)
        self._record = record

    def run(self) -> None:
        try:
            from core.create import undo_create

            result = undo_create(
                self._record,
                progress_callback=lambda i, n, name: self.progress.emit(i, n, name),
            )
            self.succeeded.emit(result)
        except Exception as exc:
            self.crashed.emit(friendly_error(exc))
