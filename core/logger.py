"""本地日志。

只记录操作过的路径与结果，不记录文件内容，不联网，日志只写在软件目录的 logs 文件夹。
"""

from __future__ import annotations

import logging

from core.paths import LOG_FILE, ensure_runtime_dirs

_LOGGER_NAME = "filetidy"


def get_logger() -> logging.Logger:
    logger = logging.getLogger(_LOGGER_NAME)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    try:
        ensure_runtime_dirs()
        handler = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
    except OSError:
        # 程序位于只读目录时，日志降级为空处理器，不能影响文件整理。
        logger.addHandler(logging.NullHandler())
        logger.propagate = False
        return logger
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def log_event(message: str, level: int = logging.INFO) -> None:
    """记录一条纯文本事件（不要传入文件内容）。"""
    get_logger().log(level, message)
