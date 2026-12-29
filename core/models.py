"""核心数据结构。

界面层只负责展示这些结构，不参与任何文件操作，保证 UI 与逻辑彻底分离。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class PlanStatus(str, Enum):
    """预览条目的状态。"""

    READY = "ready"          # 可以执行
    SKIPPED = "skipped"      # 无需处理（例如文件名没有变化）
    ERROR = "error"          # 规则本身有问题（空名称、非法字符等）
    CONFLICT = "conflict"    # 重名或目标已存在，阻止执行


class OperationType(str, Enum):
    RENAME = "rename"
    CLASSIFY = "classify"
    CREATE = "create"


class UndoStatus(str, Enum):
    RESTORED = "restored"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass
class FileItem:
    """扫描得到的第一层文件。"""

    path: Path

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def stem(self) -> str:
        return self.path.stem

    @property
    def suffix(self) -> str:
        return self.path.suffix

    @property
    def suffix_display(self) -> str:
        return self.path.suffix or "（无扩展名）"


@dataclass
class PlanItem:
    """一条「原文件 -> 目标位置」的预览记录。"""

    source: Path
    target: Path
    source_name: str
    target_name: str
    status: PlanStatus
    reason: str = ""


@dataclass
class PreviewResult:
    """一次操作的完整预览结果。"""

    operation: OperationType
    root: Path
    items: list[PlanItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ready_items(self) -> list[PlanItem]:
        return [item for item in self.items if item.status == PlanStatus.READY]

    @property
    def blocked_items(self) -> list[PlanItem]:
        return [
            item
            for item in self.items
            if item.status in (PlanStatus.ERROR, PlanStatus.CONFLICT)
        ]

    @property
    def has_blockers(self) -> bool:
        return bool(self.blocked_items)

    @property
    def total_count(self) -> int:
        return len(self.items)


@dataclass
class MoveRecord:
    """撤销所需的最少路径信息：执行前的原路径与执行后的目标路径。"""

    source: Path
    target: Path


@dataclass
class ExecutionRecord:
    """一次成功执行的记录（仅保存在内存中）。"""

    operation: OperationType
    root: Path
    moves: list[MoveRecord] = field(default_factory=list)


@dataclass
class Failure:
    """单个文件的失败说明。"""

    source: Path
    target: Path
    reason: str


@dataclass
class ExecutionResult:
    record: ExecutionRecord
    failures: list[Failure] = field(default_factory=list)

    @property
    def success_count(self) -> int:
        return len(self.record.moves)

    @property
    def failure_count(self) -> int:
        return len(self.failures)


@dataclass
class UndoItem:
    """一条撤销结果。"""

    source: Path  # 文件当前所在位置（整理后的位置）
    target: Path  # 要恢复到的原始位置
    status: UndoStatus
    reason: str = ""


@dataclass
class UndoResult:
    restored: list[UndoItem] = field(default_factory=list)
    skipped: list[UndoItem] = field(default_factory=list)
    failures: list[UndoItem] = field(default_factory=list)

    @property
    def restored_count(self) -> int:
        return len(self.restored)

    @property
    def skipped_count(self) -> int:
        return len(self.skipped)

    @property
    def failure_count(self) -> int:
        return len(self.failures)


# ---------------- 自定义生成目录与文件 ----------------


@dataclass
class CreateItem:
    """一项待创建的对象（文件夹或空白文件）。"""

    path: Path
    kind: str  # "folder" 或 "file"
    display: str  # 预览中显示的名称
    status: PlanStatus
    reason: str = ""


@dataclass
class CreatePreview:
    """生成目录与文件的完整预览。"""

    root: Path
    items: list[CreateItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ready_items(self) -> list[CreateItem]:
        return [item for item in self.items if item.status == PlanStatus.READY]

    @property
    def blocked_items(self) -> list[CreateItem]:
        return [
            item
            for item in self.items
            if item.status in (PlanStatus.ERROR, PlanStatus.CONFLICT)
        ]

    @property
    def has_blockers(self) -> bool:
        return bool(self.blocked_items)

    @property
    def total_count(self) -> int:
        return len(self.items)


@dataclass
class CreateRecord:
    """一次成功创建操作的记录，仅保存在内存中，用于撤销。"""

    root: Path
    created_paths: list[Path] = field(default_factory=list)  # 本次新建的路径


@dataclass
class CreateFailure:
    path: Path
    reason: str


@dataclass
class CreateResult:
    record: CreateRecord
    failures: list[CreateFailure] = field(default_factory=list)

    @property
    def success_count(self) -> int:
        return len(self.record.created_paths)

    @property
    def failure_count(self) -> int:
        return len(self.failures)
