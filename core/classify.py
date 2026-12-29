"""按扩展名归类：分类映射与安全预览生成，不修改任何文件。"""

from __future__ import annotations

from collections import Counter
from pathlib import Path, PureWindowsPath

from core.constants import CATEGORY_FOLDERS, EXTENSION_CATEGORIES
from core.models import FileItem, OperationType, PlanItem, PlanStatus, PreviewResult
from core.paths import is_within_root, windows_path_error
from core.rename import validate_filename


def parse_custom_categories(text: str) -> tuple[dict[str, str], list[str]]:
    """解析 ``.扩展名=目标文件夹`` 行，支持自定义扩展名和多级目录。"""
    mapping: dict[str, str] = {}
    errors: list[str] = []
    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.count("=") != 1:
            errors.append(f"第 {line_number} 行应写成 .psd=设计素材")
            continue
        extension, folder_text = (part.strip() for part in line.split("=", 1))
        extension = extension.lower()
        if extension and not extension.startswith("."):
            extension = "." + extension
        if len(extension) < 2 or validate_filename("文件" + extension):
            errors.append(f"第 {line_number} 行的扩展名不可用")
            continue
        parts = [part for part in folder_text.replace("\\", "/").split("/") if part]
        if (
            not parts
            or folder_text.startswith(("/", "\\"))
            or any(part in (".", "..") for part in parts)
            or PureWindowsPath(folder_text).is_absolute()
            or any(validate_filename(part) for part in parts)
        ):
            errors.append(f"第 {line_number} 行的目标文件夹不可用")
            continue
        if extension in mapping:
            errors.append(f"第 {line_number} 行的 {extension} 重复设置，请只保留一行")
            continue
        mapping[extension] = "/".join(parts)
    return mapping, errors


def category_of(extension: str) -> str:
    """根据扩展名返回内置分类键；未知扩展名归入「其他」。"""
    return EXTENSION_CATEGORIES.get(extension.lower(), "other")


def folder_of(extension: str, custom_folders: dict[str, str] | None = None) -> str:
    """优先使用用户自定义目录，否则返回内置分类文件夹。"""
    custom = (custom_folders or {}).get(extension.lower())
    return custom if custom else CATEGORY_FOLDERS[category_of(extension)]


def build_classify_preview(
    root: Path | str,
    files: list[FileItem],
    custom_folders: dict[str, str] | None = None,
) -> PreviewResult:
    """生成归类预览，检查路径边界、已有目标和多来源同名冲突。"""
    root = Path(root)
    result = PreviewResult(operation=OperationType.CLASSIFY, root=root)
    targets: dict[str, Path] = {}
    folder_names: dict[str, str] = {}
    for file in files:
        folder_name = folder_of(file.suffix, custom_folders)
        folder_names[str(file.path)] = folder_name
        targets[str(file.path)] = root.joinpath(*folder_name.split("/")) / file.name
    target_counts = Counter(str(target).casefold() for target in targets.values())

    for file in files:
        key = str(file.path)
        folder_name = folder_names[key]
        target = targets[key]
        target_dir = target.parent
        same_path = target == file.path

        if not is_within_root(root, file.path) or not is_within_root(root, target):
            status, reason = PlanStatus.CONFLICT, "目标包含链接或超出所选文件夹，为避免误操作已跳过"
        elif windows_path_error(target):
            status, reason = PlanStatus.CONFLICT, windows_path_error(target)
        elif target_dir.is_symlink():
            status, reason = (
                PlanStatus.CONFLICT,
                f"「{folder_name}」是一个快捷方式，为避免误操作已跳过",
            )
        elif same_path:
            status, reason = PlanStatus.SKIPPED, "文件已经在目标分类位置，无需处理"
        elif target_dir.exists() and not target_dir.is_dir():
            status, reason = (
                PlanStatus.CONFLICT,
                f"无法创建「{folder_name}」文件夹：该位置已有同名文件",
            )
        elif target.exists():
            status, reason = (
                PlanStatus.CONFLICT,
                f"「{folder_name}」文件夹中已有同名文件，为避免覆盖已跳过",
            )
        elif target_counts[str(target).casefold()] > 1:
            status, reason = PlanStatus.CONFLICT, "多个来源将生成同名文件，请手动调整后再整理"
        else:
            status, reason = PlanStatus.READY, ""

        result.items.append(
            PlanItem(
                source=file.path,
                target=target,
                source_name=str(file.path.relative_to(root)) if is_within_root(root, file.path) else file.name,
                target_name=str(target.relative_to(root)),
                status=status,
                reason=reason,
            )
        )
    return result
