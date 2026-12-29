"""本地个性化设置：仅保存规则，不记录用户选择的资料目录。"""

from __future__ import annotations

import json

from typing import Any

from core.paths import DATA_DIR

SETTINGS_VERSION = 1
SETTINGS_FILE = DATA_DIR / "settings.json"


def load_settings() -> dict[str, Any]:
    """读取设置；文件缺失、损坏或版本不兼容时安全回退到默认值。"""
    if not SETTINGS_FILE.exists():
        return {}
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("version") != SETTINGS_VERSION:
            return {}
        return data
    except (OSError, ValueError, TypeError):
        return {}


def save_settings(settings: dict[str, Any]) -> str:
    """原子保存设置，返回错误原因；保存失败不影响整理功能。"""
    temporary = SETTINGS_FILE.with_suffix(".tmp")
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        payload = dict(settings)
        payload["version"] = SETTINGS_VERSION
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporary.replace(SETTINGS_FILE)
        return ""
    except OSError as exc:
        return str(exc)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def value(data: dict[str, Any], section: str, key: str, expected_type: type, default: Any) -> Any:
    """按类型读取一项设置，避免损坏配置进入界面控件。"""
    section_data = data.get(section, {})
    if not isinstance(section_data, dict):
        return default
    result = section_data.get(key, default)
    if expected_type is bool:
        return result if isinstance(result, bool) else default
    if expected_type is int:
        return result if isinstance(result, int) and not isinstance(result, bool) else default
    return result if isinstance(result, expected_type) else default