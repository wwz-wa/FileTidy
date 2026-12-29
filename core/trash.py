"""软件自带回收站：把冲突文件移走，但随时可以恢复。

设计目的：预览发现重名时，用户可能想「删掉其中一个」。本模块**不永久删除**，
而是把文件移动到软件目录内的 ``.trash`` 文件夹，并记录原位置；撤销时原样放回。

安全约束：
- 只接受真实存在的文件，不处理文件夹、链接或目录外的路径。
- 每一项放进独立子目录，避免同名互相覆盖。
- 恢复时若原位置已有文件，会跳过并保留回收站里的副本，绝不覆盖。
- 清单只记录路径与时间，不记录文件内容。
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
import shutil

from core.errors import friendly_error
from core.logger import log_event
from core.paths import PROJECT_ROOT

TRASH_DIR = PROJECT_ROOT / ".trash"
MANIFEST_FILE = TRASH_DIR / "回收清单.json"


@dataclass
class TrashEntry:
    """一次「移到回收站」的记录。"""

    id: str
    name: str
    original: str
    stored: str
    deleted_at: str

    @property
    def original_path(self) -> Path:
        return Path(self.original)

    @property
    def stored_path(self) -> Path:
        candidate = Path(self.stored)
        if not candidate.is_absolute():
            candidate = TRASH_DIR / candidate
        if candidate.exists():
            return candidate
        # 兼容旧清单：整个绿色目录被搬走后，按记录 ID 到当前回收站查找。
        relocated = TRASH_DIR / self.id / self.name
        return relocated if relocated.exists() else candidate


def _read_manifest_state() -> tuple[list[TrashEntry], bool]:
    """返回 ``(有效条目, 是否存在损坏内容)``，坏条目不会导致全部丢失。"""
    if not MANIFEST_FILE.exists():
        return [], False
    try:
        data = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return [], True
    if not isinstance(data, list):
        return [], True
    entries: list[TrashEntry] = []
    damaged = False
    for item in data:
        try:
            entries.append(TrashEntry(**item))
        except (TypeError, ValueError):
            damaged = True
    return entries, damaged


def _read_manifest() -> list[TrashEntry]:
    entries, _damaged = _read_manifest_state()
    return entries


def _write_manifest(entries: list[TrashEntry]) -> None:
    TRASH_DIR.mkdir(parents=True, exist_ok=True)
    payload = json.dumps([asdict(entry) for entry in entries], ensure_ascii=False, indent=2)
    temporary = MANIFEST_FILE.with_suffix(".tmp")
    try:
        temporary.write_text(payload, encoding="utf-8")
        temporary.replace(MANIFEST_FILE)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def list_trash() -> list[TrashEntry]:
    """列出仍可恢复的项目；文件被外部删掉时不再显示失效记录。"""
    entries, _damaged = _read_manifest_state()
    return [entry for entry in entries if entry.stored_path.exists()]


def move_to_trash(path: Path | str) -> tuple[TrashEntry | None, str]:
    """把文件移到软件回收站。返回 ``(记录, 错误原因)``，永不永久删除。"""
    source = Path(path)
    if not source.exists():
        return None, "文件已经不存在，可能已被移动或删除"
    if not source.is_file():
        return None, "只能移走单个文件，文件夹不会被处理"
    if source.is_symlink():
        return None, "快捷方式或链接不会被处理"

    existing, damaged = _read_manifest_state()
    if damaged:
        return None, "回收清单已有损坏内容，为避免覆盖历史记录，请先备份或删除回收清单"

    entry_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8]
    destination_dir = TRASH_DIR / entry_id
    destination = destination_dir / source.name

    try:
        destination_dir.mkdir(parents=True, exist_ok=False)
        shutil.move(str(source), str(destination))
    except OSError as exc:
        reason = friendly_error(exc)
        try:
            if destination_dir.exists() and not any(destination_dir.iterdir()):
                destination_dir.rmdir()
        except OSError:
            pass
        log_event(f"移到回收站失败：{source}；{reason}", 30)
        return None, reason

    entry = TrashEntry(
        id=entry_id,
        name=source.name,
        original=str(source),
        stored=f"{entry_id}/{source.name}",
        deleted_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    )
    existing.append(entry)
    try:
        _write_manifest(existing)
    except OSError as exc:
        # 文件已经移动但清单未能保存时，先尝试完整回滚，避免用户失去恢复入口。
        reason = friendly_error(exc)
        try:
            if destination.exists() and not source.exists():
                shutil.move(str(destination), str(source))
            if destination_dir.exists() and not any(destination_dir.iterdir()):
                destination_dir.rmdir()
            return None, f"回收清单保存失败，文件已放回原位置：{reason}"
        except OSError:
            log_event(f"回收清单保存失败且回滚失败，文件保留在：{destination}", 40)
            return None, f"清单保存失败；文件仍安全保存在 {destination}，请手动放回"
    log_event(f"移到回收站：{source} -> {destination}")
    return entry, ""


def restore_from_trash(entry: TrashEntry) -> tuple[bool, str]:
    """把一项放回原位置。原位置被占用时跳过，不覆盖任何文件。"""
    source = entry.stored_path
    target = entry.original_path
    if not source.exists():
        return False, "回收站里的文件已经不存在，无法恢复"
    if not target.parent.exists():
        return False, "原来的文件夹已经不存在，已保留回收站里的文件"
    if target.exists():
        return False, "原位置已有同名文件，已保留回收站里的文件，没有覆盖"

    try:
        shutil.move(str(source), str(target))
    except OSError as exc:
        reason = friendly_error(exc)
        log_event(f"从回收站恢复失败：{source} -> {target}；{reason}", 30)
        return False, reason

    entries = [item for item in _read_manifest() if item.id != entry.id]
    try:
        _write_manifest(entries)
    except OSError as exc:
        reason = friendly_error(exc)
        log_event(f"文件已恢复但回收清单更新失败：{target}；{reason}", 30)
        return True, f"文件已放回，但回收清单更新失败：{reason}"
    try:
        if source.parent.exists() and not any(source.parent.iterdir()):
            source.parent.rmdir()
    except OSError:
        pass
    log_event(f"从回收站恢复：{source} -> {target}")
    return True, ""
