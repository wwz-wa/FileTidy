"""pytest 公共夹具。测试全部使用临时目录，不会碰用户的真实文件。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """每个测试使用独立设置文件，避免污染真实用户偏好。"""
    import core.settings as settings

    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "应用设置")
    monkeypatch.setattr(settings, "SETTINGS_FILE", tmp_path / "应用设置" / "settings.json")


@pytest.fixture
def folder(tmp_path):
    """一个模拟的用户资料文件夹。"""
    root = tmp_path / "资料文件夹"
    root.mkdir()
    return root


@pytest.fixture
def make_file(folder):
    """在资料文件夹（或其子目录）中创建测试文件。"""

    def _make(name: str, content: bytes = b"test content", parent: Path | None = None):
        base = parent if parent is not None else folder
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    return _make


@pytest.fixture
def scan(folder):
    """扫描并返回第一层文件列表，同时断言扫描过程无错误。"""

    def _scan(path: Path | None = None):
        from core.scanner import scan_files

        items, errors = scan_files(path if path is not None else folder)
        assert errors == []
        return items

    return _scan
