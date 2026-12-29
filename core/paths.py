"""运行期目录管理。

所有日志与数据都写在软件所在目录，绝不写入用户选择的资料目录。
打包成 exe 后，目录会自动改为 exe 所在位置。
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

MAX_WINDOWS_PATH = 260


def _long_paths_enabled() -> bool:
    """读取系统长路径开关；非 Windows 或读取失败时按未开启处理。"""
    if os.name != "nt":
        return True
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\FileSystem",
        ) as key:
            enabled, _kind = winreg.QueryValueEx(key, "LongPathsEnabled")
        return int(enabled) == 1
    except (OSError, ValueError, TypeError):
        return False


@lru_cache(maxsize=1)
def long_paths_enabled() -> bool:
    return _long_paths_enabled()


def windows_path_error(path: Path | str) -> str:
    """预览阶段提示 Windows 未启用长路径时的超长完整路径。"""
    if os.name != "nt" or long_paths_enabled():
        return ""
    if len(str(Path(path))) >= MAX_WINDOWS_PATH:
        return "完整路径太长，请缩短文件夹层级或名称，或启用 Windows 长路径支持"
    return ""


def _project_root() -> Path:
    if getattr(sys, "frozen", False):  # PyInstaller 打包后的运行环境
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = _project_root()
LOG_DIR = PROJECT_ROOT / "logs"
DATA_DIR = PROJECT_ROOT / "data"
LOG_FILE = LOG_DIR / "filetidy.log"
FIRST_RUN_FLAG = DATA_DIR / "已经看过使用说明.txt"


def is_within_root(root: Path | str, path: Path | str) -> bool:
    """解析已有链接后检查路径边界，防止中间目录链接导致越界操作。"""
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
        return True
    except (ValueError, OSError):
        return False


def asset_path(name: str) -> Path:
    """返回界面资源（如图标）的绝对路径，兼容源码运行与 PyInstaller 打包。"""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "assets" / name


def is_first_run() -> bool:
    """是否第一次使用（用于只弹一次新手说明）。"""
    return not FIRST_RUN_FLAG.exists()


def mark_first_run_done() -> None:
    """记录新手说明已经展示过；只读目录下允许跳过该标记。"""
    try:
        ensure_runtime_dirs()
        FIRST_RUN_FLAG.touch()
    except OSError:
        pass


def ensure_runtime_dirs() -> None:
    """确保日志与数据目录存在（只创建，不删除任何内容）。"""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
