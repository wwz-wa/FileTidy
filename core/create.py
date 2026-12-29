"""按用户要求生成自定义目录结构与批量自动命名文件。

所有路径都限制在所选目录内；只创建空白文件，不覆盖已有内容；撤销仅删除
本次创建且仍为空的对象。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PureWindowsPath

from core.constants import ILLEGAL_FILENAME_CHARS
from core.errors import friendly_error
from core.logger import log_event
from core.models import (
    CreateFailure, CreateItem, CreatePreview, CreateRecord, CreateResult,
    PlanStatus, UndoItem, UndoResult, UndoStatus,
)
from core.paths import is_within_root, windows_path_error
from core.rename import validate_filename

CREATE_TARGET_SELECTED = "selected"
CREATE_TARGET_LEAF = "leaf"
CREATE_TARGET_ALL = "all"
CREATE_TARGET_MODES = frozenset({CREATE_TARGET_SELECTED, CREATE_TARGET_LEAF, CREATE_TARGET_ALL})
MAX_CREATE_FILES = 10000
PLACEHOLDERS = {
    "{编号}": "按起始编号与位数生成的序号",
    "{名称}": "用户填写的固定名称",
    "{日期}": "今天的日期（YYYYMMDD）",
}


@dataclass
class CreateRule:
    folder_text: str = ""
    target_folder: str = ""
    target_mode: str = CREATE_TARGET_SELECTED
    name_template: str = "文件_{编号}"
    name_base: str = "文件"
    count: int = 1
    start_number: int = 1
    digits: int = 3
    extension: str = ""

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.target_mode not in CREATE_TARGET_MODES:
            errors.append("请选择有效的文件生成范围")
        if self.count < 1 or self.count > 500:
            errors.append("每个目录的生成数量需要在 1 到 500 之间")
        if self.start_number < 0:
            errors.append("起始编号不能小于 0")
        if not 1 <= self.digits <= 6:
            errors.append("编号位数需要在 1 到 6 之间")
        if len(str(self.start_number + max(self.count - 1, 0))) > self.digits:
            errors.append("编号位数不足，请增加位数")
        if not self.name_template.strip():
            errors.append("文件名模板不能为空")
        unknown = sorted(set(re.findall(r"\{[^{}]*\}", self.name_template)).difference(PLACEHOLDERS))
        if unknown:
            errors.append("不支持的占位符：" + "、".join(unknown))
        if self.count > 1 and "{编号}" not in self.name_template:
            errors.append("生成多个文件时，文件名模板必须包含 {编号}，否则会产生同名文件")
        extension = normalize_extension(self.extension)
        if extension == ".":
            errors.append("扩展名不能只包含小数点")
        if extension and any(c in ILLEGAL_FILENAME_CHARS or ord(c) < 32 for c in extension):
            errors.append("扩展名包含文件名不能使用的字符")
        if extension.endswith((".", " ")):
            errors.append("扩展名不能以句点或空格结尾")
        return errors


def normalize_extension(text: str) -> str:
    """接受 ``txt`` 或 ``.txt``，统一为核心逻辑使用的扩展名格式。"""
    extension = text.strip()
    if extension and not extension.startswith("."):
        extension = "." + extension
    return extension


def _safe_relative_path(text: str) -> tuple[str | None, str]:
    raw = text.strip()
    if raw.startswith(("/", "\\")) or PureWindowsPath(raw).is_absolute():
        return None, f"路径「{raw}」不能包含盘符或绝对路径"
    value = raw.strip("/\\")
    if not value:
        return None, "路径为空"
    parts = [part for part in value.replace("\\", "/").split("/") if part]
    for part in parts:
        if part in (".", ".."):
            return None, f"路径「{text.strip()}」包含不允许的层级符号「{part}」"
        if PureWindowsPath(part).is_absolute() or ":" in part:
            return None, f"路径「{text.strip()}」不能包含盘符或绝对路径"
        bad = sorted({c for c in part if c in ILLEGAL_FILENAME_CHARS or ord(c) < 32})
        if bad:
            shown = "、".join(f"「{c}」" for c in bad)
            return None, f"路径「{text.strip()}」包含不能使用的字符：{shown}"
        name_error = validate_filename(part)
        if name_error:
            return None, f"文件夹路径「{text.strip()}」不可用：{name_error}"
    return "/".join(parts), ""


def parse_folder_lines(text: str) -> tuple[list[str], list[str]]:
    """解析多行目录文本。空行与 ``#`` 开头的注释行会被忽略。"""
    paths: list[str] = []
    errors: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        normalized, error = _safe_relative_path(line)
        if error:
            errors.append(error)
        elif normalized:
            paths.append(normalized)
    return paths, errors


def render_name(template: str, number: int, digits: int, rule: CreateRule) -> str:
    result = template.replace("{编号}", f"{number:0{digits}d}")
    result = result.replace("{名称}", rule.name_base)
    return result.replace("{日期}", date.today().strftime("%Y%m%d"))


def build_create_preview(root: Path | str, rule: CreateRule) -> CreatePreview:
    """生成创建目录与文件的预览，不修改任何内容。"""
    root = Path(root)
    preview = CreatePreview(root=root)
    rule_errors = rule.validate()
    folder_paths, folder_errors = parse_folder_lines(rule.folder_text)
    all_errors = rule_errors + folder_errors
    target_error = ""
    target_rel = ""
    if rule.target_mode == CREATE_TARGET_SELECTED and rule.target_folder.strip():
        target_rel, target_error = _safe_relative_path(rule.target_folder)
    if all_errors or target_error:
        messages = all_errors + ([target_error] if target_error else [])
        preview.warnings.extend(messages)
        preview.items.append(
            CreateItem(root, "folder", "规则设置", PlanStatus.ERROR, "；".join(messages))
        )
        return preview

    seen: set[Path] = set()
    expanded: list[str] = []
    source_paths = list(folder_paths)
    if rule.target_mode == CREATE_TARGET_SELECTED and target_rel:
        source_paths.append(target_rel)
    for rel in source_paths:
        parts = rel.split("/")
        for depth in range(1, len(parts) + 1):
            partial = "/".join(parts[:depth])
            if partial not in expanded:
                expanded.append(partial)

    for rel in expanded:
        path = root.joinpath(*rel.split("/"))
        if not is_within_root(root, path):
            preview.items.append(
                CreateItem(path, "folder", rel, PlanStatus.ERROR, "目标超出了所选文件夹范围")
            )
            continue
        length_error = windows_path_error(path)
        if length_error:
            preview.items.append(CreateItem(path, "folder", rel, PlanStatus.ERROR, length_error))
            continue
        if path in seen:
            continue
        seen.add(path)
        if path.exists():
            if path.is_dir() and not path.is_symlink():
                preview.items.append(
                    CreateItem(path, "folder", rel, PlanStatus.SKIPPED, "文件夹已存在，不会改动")
                )
            elif path.is_symlink():
                preview.items.append(
                    CreateItem(path, "folder", rel, PlanStatus.CONFLICT, "该位置是链接，为避免越界已阻止")
                )
            else:
                preview.items.append(
                    CreateItem(path, "folder", rel, PlanStatus.CONFLICT, "该位置已有同名文件，无法创建文件夹")
                )
        else:
            preview.items.append(CreateItem(path, "folder", rel, PlanStatus.READY, ""))

    if rule.target_mode == CREATE_TARGET_SELECTED:
        file_targets = [target_rel]
    elif rule.target_mode == CREATE_TARGET_LEAF:
        file_targets = [
            rel for rel in expanded
            if not any(other.startswith(rel + "/") for other in expanded if other != rel)
        ]
    else:
        file_targets = list(expanded)
    if not file_targets:
        file_targets = [""]
    total_files = len(file_targets) * rule.count
    if total_files > MAX_CREATE_FILES:
        message = f"本次将生成 {total_files} 个文件，超过 {MAX_CREATE_FILES} 个，请减少目录或数量"
        preview.warnings.append(message)
        preview.items.append(CreateItem(root, "folder", "规则设置", PlanStatus.ERROR, message))
        return preview

    extension = normalize_extension(rule.extension)
    for file_target in file_targets:
        file_dir = root.joinpath(*file_target.split("/")) if file_target else root
        for index in range(rule.count):
            number = rule.start_number + index
            name = render_name(rule.name_template, number, rule.digits, rule) + extension
            name_error = validate_filename(name)
            # 保持指定目录模式的既有显示格式；多目录模式显示相对路径以方便区分。
            display = f"{file_target}/{name}" if file_target and rule.target_mode != CREATE_TARGET_SELECTED else name
            if name_error:
                preview.items.append(CreateItem(file_dir / name, "file", display, PlanStatus.ERROR, name_error))
                continue
            path = file_dir / name
            if not is_within_root(root, path):
                preview.items.append(
                    CreateItem(path, "file", display, PlanStatus.ERROR, "目标超出了所选文件夹范围")
                )
                continue
            length_error = windows_path_error(path)
            if length_error:
                preview.items.append(CreateItem(path, "file", display, PlanStatus.ERROR, length_error))
                continue
            if path in seen:
                preview.items.append(
                    CreateItem(path, "file", display, PlanStatus.CONFLICT, "多个项目同名，已阻止")
                )
                continue
            seen.add(path)
            if path.exists():
                preview.items.append(
                    CreateItem(path, "file", display, PlanStatus.CONFLICT, "同名文件已存在，不会覆盖")
                )
            else:
                preview.items.append(CreateItem(path, "file", display, PlanStatus.READY, ""))
    return preview


def execute_create(preview: CreatePreview, progress_callback=None) -> CreateResult:
    """只执行已预览项目；执行前再次检查链接和路径边界，绝不覆盖。"""
    record = CreateRecord(root=preview.root)
    failures: list[CreateFailure] = []
    items = preview.ready_items
    total = len(items)
    ordered = sorted(items, key=lambda item: 0 if item.kind == "folder" else 1)
    for index, item in enumerate(ordered, start=1):
        if not is_within_root(preview.root, item.path):
            reason = "目标包含链接或超出所选文件夹，已停止创建这一项"
            failures.append(CreateFailure(item.path, reason))
            log_event(f"新建失败 {item.kind}：{item.path}；{reason}", 30)
        else:
            try:
                if item.kind == "folder":
                    if item.path.exists() or item.path.is_symlink():
                        raise FileExistsError(str(item.path))
                    item.path.mkdir(parents=True, exist_ok=False)
                else:
                    item.path.parent.mkdir(parents=True, exist_ok=True)
                    if not is_within_root(preview.root, item.path):
                        raise PermissionError("目标目录在执行前变成了链接")
                    with open(item.path, "x", encoding="utf-8"):
                        pass
                record.created_paths.append(item.path)
                log_event(f"新建 {item.kind}：{item.path}")
            except OSError as exc:
                reason = friendly_error(exc)
                failures.append(CreateFailure(item.path, reason))
                log_event(f"新建失败 {item.kind}：{item.path}；{reason}", 30)
        if progress_callback is not None:
            progress_callback(index, total, item.display)
    return CreateResult(record=record, failures=failures)


def undo_create(record: CreateRecord, progress_callback=None) -> UndoResult:
    """只删除本次创建且仍为空的对象，用户后来放入的内容一律保留。"""
    result = UndoResult()
    paths = list(reversed(record.created_paths))
    total = len(paths)
    for index, path in enumerate(paths, start=1):
        if not is_within_root(record.root, path):
            result.skipped.append(
                UndoItem(path, path, UndoStatus.SKIPPED, "路径包含链接或超出原目录，已保留")
            )
        elif not path.exists():
            result.skipped.append(UndoItem(path, path, UndoStatus.SKIPPED, "已经不存在，已跳过"))
        elif path.is_symlink():
            result.skipped.append(UndoItem(path, path, UndoStatus.SKIPPED, "路径已变成链接，已保留"))
        elif path.is_dir():
            try:
                if any(path.iterdir()):
                    result.skipped.append(
                        UndoItem(path, path, UndoStatus.SKIPPED, "文件夹里有内容，已保留不删除")
                    )
                else:
                    path.rmdir()
                    result.restored.append(UndoItem(path, path, UndoStatus.RESTORED))
                    log_event(f"撤销新建文件夹：{path}")
            except OSError as exc:
                result.failures.append(UndoItem(path, path, UndoStatus.FAILED, friendly_error(exc)))
        else:
            try:
                if path.stat().st_size > 0:
                    result.skipped.append(
                        UndoItem(path, path, UndoStatus.SKIPPED, "文件里已有内容，已保留不删除")
                    )
                else:
                    path.unlink()
                    result.restored.append(UndoItem(path, path, UndoStatus.RESTORED))
                    log_event(f"撤销新建文件：{path}")
            except OSError as exc:
                result.failures.append(UndoItem(path, path, UndoStatus.FAILED, friendly_error(exc)))
        if progress_callback is not None:
            progress_callback(index, total, path.name)
    return result
