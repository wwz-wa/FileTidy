"""文件夹扫描：默认只读第一层，可按用户选择递归，绝不修改内容。"""

from __future__ import annotations

import os
from pathlib import Path

from core.errors import friendly_error
from core.models import FileItem


def scan_files(folder: Path | str, recursive: bool = False) -> tuple[list[FileItem], list[str]]:
    """扫描文件并返回 ``(文件列表, 错误提示列表)``。

    默认只扫描第一层。递归模式也不会跟随符号链接或目录联接，避免越过用户
    选择的安全边界；单个目录无法读取时会报告并继续扫描其他目录。
    """
    folder = Path(folder)
    if not folder.exists():
        return [], [f"文件夹不存在：{folder}"]
    if not folder.is_dir():
        return [], [f"您选择的不是文件夹：{folder}"]

    items: list[FileItem] = []
    errors: list[str] = []
    pending = [folder]
    while pending:
        current = pending.pop()
        try:
            with os.scandir(current) as iterator:
                entries = sorted(iterator, key=lambda entry: entry.name.casefold())
        except OSError as exc:
            errors.append(f"无法读取文件夹「{current}」：{friendly_error(exc)}")
            continue

        for entry in entries:
            try:
                # is_symlink 同时识别符号链接；不跟随链接，防止扫描所选目录之外的内容。
                if entry.is_symlink():
                    continue
                if entry.is_file(follow_symlinks=False):
                    items.append(FileItem(path=Path(entry.path)))
                elif recursive and entry.is_dir(follow_symlinks=False):
                    pending.append(Path(entry.path))
            except OSError as exc:
                errors.append(f"无法检查「{entry.name}」：{friendly_error(exc)}")

    items.sort(key=lambda item: str(item.path.relative_to(folder)).casefold())
    return items, errors


def count_subfolders(folder: Path | str) -> int:
    """只读统计第一层子文件夹数量，用于向用户解释扫描范围。"""
    folder = Path(folder)
    try:
        return sum(
            1
            for entry in folder.iterdir()
            if entry.is_dir() and not entry.is_symlink()
        )
    except OSError:
        return 0
