"""批量重命名规则、文件名校验与预览生成，不修改任何文件。"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from core.constants import ILLEGAL_FILENAME_CHARS, MAX_FILENAME_LENGTH, WINDOWS_RESERVED_NAMES
from core.models import FileItem, OperationType, PlanItem, PlanStatus, PreviewResult
from core.paths import windows_path_error


@dataclass
class RenameRule:
    """重命名规则。编号会添加在名称开头，格式如 ``001_``。"""

    prefix: str = ""
    suffix: str = ""
    find_text: str = ""
    replace_text: str = ""
    numbering: bool = False
    start_number: int = 1
    digits: int = 3

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.numbering:
            if self.start_number < 0:
                errors.append("起始编号不能小于 0")
            if not 1 <= self.digits <= 6:
                errors.append("编号位数需要在 1 到 6 之间")
        find_bad = sorted({c for c in self.find_text if c in ILLEGAL_FILENAME_CHARS})
        if find_bad:
            shown = "、".join(f"「{c}」" for c in find_bad)
            errors.append(f"要查找的文字包含不能使用的字符：{shown}")
        affix_bad = sorted({c for c in self.prefix + self.suffix if c in ILLEGAL_FILENAME_CHARS})
        if affix_bad:
            shown = "、".join(f"「{c}」" for c in affix_bad)
            errors.append(f"前缀或后缀包含不能使用的字符：{shown}")
        return errors


def validate_filename(name: str) -> str | None:
    """返回不可用的原因；返回 ``None`` 表示这是合法的 Windows 文件名。"""
    if not name:
        return "生成的文件名为空"
    if name in (".", ".."):
        return "文件名无效"
    if not name.strip():
        return "文件名只有空格"
    if name.endswith(".") or name.endswith(" "):
        return "文件名不能以句点或空格结尾（Windows 不允许）"
    bad_chars = sorted({c for c in name if c in ILLEGAL_FILENAME_CHARS or ord(c) < 32})
    if bad_chars:
        shown = "、".join(f"「{c}」" if ord(c) >= 32 else f"字符{c}" for c in bad_chars)
        return f"文件名包含不能使用的字符：{shown}"
    base = name.partition(".")[0].rstrip(" ").upper()
    if base in WINDOWS_RESERVED_NAMES:
        return f"「{base}」是 Windows 保留名称，不能作为文件名"
    if len(name.encode("utf-16-le")) // 2 > MAX_FILENAME_LENGTH:
        return "文件名太长（超过 255 个字符）"
    return None


def _build_target_name(file: FileItem, rule: RenameRule, index: int) -> tuple[str | None, str]:
    stem = file.stem
    if rule.find_text:
        stem = stem.replace(rule.find_text, rule.replace_text)
    number_part = ""
    if rule.numbering:
        number = rule.start_number + index
        if len(str(number)) > rule.digits:
            return None, f"编号 {number} 超过 {rule.digits} 位，请增加编号位数"
        number_part = f"{number:0{rule.digits}d}_"
    new_stem = f"{rule.prefix}{number_part}{stem}{rule.suffix}"
    if not new_stem.strip():
        return None, "生成的文件名为空，请检查重命名规则"
    return new_stem + file.suffix, None


def build_rename_preview(
    root: Path | str,
    files: list[FileItem],
    rule: RenameRule,
    overrides: dict[str, str] | None = None,
) -> PreviewResult:
    """生成重命名预览；递归扫描时保留每个文件原来的父目录。"""
    root = Path(root)
    result = PreviewResult(operation=OperationType.RENAME, root=root)
    fixed = {str(key).casefold(): value for key, value in (overrides or {}).items()}
    rule_errors = rule.validate()
    if rule_errors:
        reason = "；".join(rule_errors)
        for file in files:
            result.items.append(
                PlanItem(file.path, file.path, file.name, file.name, PlanStatus.ERROR, reason)
            )
        return result

    computed: list[tuple[FileItem, Path | None, str]] = []
    for index, file in enumerate(files):
        name, error = _build_target_name(file, rule, index)
        override = fixed.get(str(file.path).casefold())
        if override is not None:
            name = override
            error = None if name.strip() else "文件名不能为空"
        if error is None:
            error = validate_filename(name or "")
        target = file.path.parent / name if name is not None else None
        if error is None and target is not None:
            error = windows_path_error(target)
        computed.append((file, target, error or ""))

    # 不同文件夹下的同名文件互不冲突；同一目标路径的多个来源必须全部阻止。
    counts = Counter(
        str(target).casefold()
        for _file, target, error in computed
        if target is not None and not error
    )
    for file, target, error in computed:
        target_name = target.name if target is not None else ""
        if target is not None:
            try:
                target_name = str(target.relative_to(root))
            except ValueError:
                pass
        same_path = target is not None and str(target) == str(file.path)
        case_only = (
            target is not None
            and str(target).casefold() == str(file.path).casefold()
            and not same_path
        )
        if error:
            status, reason = PlanStatus.ERROR, error
        elif same_path:
            status, reason = PlanStatus.SKIPPED, "文件名没有变化，已跳过"
        elif target is not None and target.exists() and not case_only:
            status, reason = PlanStatus.CONFLICT, "目标位置已有同名文件，为避免覆盖已阻止"
        elif target is not None and counts[str(target).casefold()] > 1:
            status, reason = PlanStatus.CONFLICT, "多个文件将得到相同文件名，为避免覆盖已阻止"
        else:
            status, reason = PlanStatus.READY, ""
        result.items.append(
            PlanItem(
                source=file.path,
                target=target if target is not None else file.path,
                source_name=str(file.path.relative_to(root)),
                target_name=target_name,
                status=status,
                reason=reason,
            )
        )
    return result


def check_rename_override(
    root: Path | str,
    files: list[FileItem],
    rule: RenameRule,
    overrides: dict[str, str] | None,
    source: Path | str,
    new_name: str,
) -> tuple[bool, str]:
    """试算单独指定的新名称，不修改文件，也不绕过合法性与冲突检查。"""
    trial = dict(overrides or {})
    trial[str(source).casefold()] = new_name
    preview = build_rename_preview(root, files, rule, trial)
    target_key = str(source).casefold()
    for item in preview.items:
        if str(item.source).casefold() == target_key:
            if item.status in (PlanStatus.READY, PlanStatus.SKIPPED):
                return True, ""
            return False, item.reason
    return False, "找不到要修改的文件，请重新预览"
