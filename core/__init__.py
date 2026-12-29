"""拾整 FileTidy 的核心逻辑层：扫描、规则、预览、执行与撤销。

本包不依赖 PySide6，可独立测试；界面层只调用这里暴露的函数与数据结构。
"""

from core.classify import build_classify_preview, category_of, folder_of
from core.content import describe_file, inspect_file
from core.create import CreateRule, build_create_preview, execute_create, parse_folder_lines
from core.errors import friendly_error
from core.executor import execute_plan
from core.models import (
    ExecutionRecord,
    ExecutionResult,
    FileItem,
    OperationType,
    PlanItem,
    PlanStatus,
    PreviewResult,
    UndoResult,
)
from core.rename import (
    RenameRule,
    build_rename_preview,
    check_rename_override,
    validate_filename,
)
from core.scanner import count_subfolders, scan_files
from core.samples import ensure_sample_folder
from core.trash import list_trash, move_to_trash, restore_from_trash
from core.undo import can_undo, undo_last_operation

__all__ = [
    "CreateRule",
    "ExecutionRecord",
    "ExecutionResult",
    "FileItem",
    "OperationType",
    "PlanItem",
    "PlanStatus",
    "PreviewResult",
    "RenameRule",
    "UndoResult",
    "build_classify_preview",
    "build_create_preview",
    "build_rename_preview",
    "can_undo",
    "category_of",
    "check_rename_override",
    "count_subfolders",
    "describe_file",
    "ensure_sample_folder",
    "execute_create",
    "execute_plan",
    "folder_of",
    "friendly_error",
    "inspect_file",
    "list_trash",
    "move_to_trash",
    "parse_folder_lines",
    "restore_from_trash",
    "scan_files",
    "undo_last_operation",
    "validate_filename",
]
