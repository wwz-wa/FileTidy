"""把系统异常转换成普通用户能看懂的中文提示。"""

from __future__ import annotations

import errno


def friendly_error(exc: BaseException) -> str:
    """返回一个简洁、易懂、面向普通用户的错误说明。"""
    if isinstance(exc, PermissionError):
        return "没有权限操作该文件，可能正被其他程序占用"
    if isinstance(exc, FileExistsError):
        return "目标位置已经有同名文件，为避免覆盖已跳过"
    if isinstance(exc, FileNotFoundError):
        return "找不到该文件，可能已被移动或删除"
    if isinstance(exc, IsADirectoryError):
        return "目标位置是一个文件夹，无法作为文件使用"
    if isinstance(exc, NotADirectoryError):
        return "路径中包含的不是文件夹"
    if isinstance(exc, OSError):
        if exc.errno == errno.ENAMETOOLONG:
            return "文件名或路径太长"
        if exc.errno == errno.ENOSPC:
            return "磁盘空间不足"
        detail = exc.strerror or str(exc)
        return f"系统操作失败：{detail}"
    return f"出现未知问题：{exc}"
