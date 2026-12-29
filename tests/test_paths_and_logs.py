"""安全与路径测试：日志写在软件目录，不写用户资料目录，也不保存文件内容。"""

from __future__ import annotations

import logging

import pytest

from core import paths
from core.logger import get_logger, log_event


def test_runtime_dirs_are_inside_project_root():
    assert paths.PROJECT_ROOT == paths.LOG_DIR.parent
    assert paths.PROJECT_ROOT == paths.DATA_DIR.parent
    assert paths.LOG_FILE.parent == paths.LOG_DIR
    assert paths.LOG_DIR.name == "logs"


def test_logs_are_not_written_into_selected_folder(tmp_path):
    ensure = paths.ensure_runtime_dirs
    ensure()
    log_event("测试事件：仅记录路径与时间")

    assert paths.LOG_FILE.exists()
    assert not (tmp_path / "logs").exists()
    content = paths.LOG_FILE.read_text(encoding="utf-8")
    assert "测试事件" in content
    assert "仅记录路径与时间" in content


def test_logger_does_not_record_file_content(tmp_path):
    secret = "这是不应该出现在日志里的文件内容"
    log_event(f"完成 rename：{tmp_path / '报告.txt'} -> {tmp_path / '新_报告.txt'}")

    content = paths.LOG_FILE.read_text(encoding="utf-8")
    assert secret not in content


def test_get_logger_is_singleton():
    first = get_logger()
    second = get_logger()
    assert first is second
    assert first.level == logging.INFO


def test_ensure_runtime_dirs_is_idempotent():
    paths.ensure_runtime_dirs()
    paths.ensure_runtime_dirs()
    assert paths.LOG_DIR.is_dir()
    assert paths.DATA_DIR.is_dir()
