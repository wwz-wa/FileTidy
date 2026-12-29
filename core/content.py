"""只读文件内容预览。

用途：用户在处理重名/冲突文件时，常常不记得文件里是什么，需要看一眼再决定
保留哪一个。本模块只读取文件开头的一小段内容，绝不修改文件、绝不执行文件。

安全约束：
- 只读打开，且限制读取字节数，避免大文件拖慢界面。
- 文本按 UTF-8 → GBK → 替换字符的顺序解码，覆盖常见中文文档。
- 图片只返回信息，由界面层用 QPixmap 自行缩放显示。
- 其他二进制只给出十六进制开头与文件信息，不猜测、不执行。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.errors import friendly_error

# 常见纯文本扩展名（小写）
TEXT_EXTENSIONS = frozenset(
    {
        ".txt", ".md", ".log", ".csv", ".json", ".xml", ".yaml", ".yml",
        ".ini", ".cfg", ".conf", ".py", ".js", ".ts", ".html", ".htm",
        ".css", ".sql", ".bat", ".ps1", ".sh", ".rtf", ".text", ".txt2",
    }
)

# 常见图片扩展名（小写）
IMAGE_EXTENSIONS = frozenset(
    {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".ico", ".tif", ".tiff"}
)

MAX_TEXT_BYTES = 256 * 1024   # 文本最多预览 256 KB
MAX_HEX_BYTES = 512           # 二进制最多预览 512 字节


@dataclass
class FileContentInfo:
    """一次文件内容查看的结果（全部为只读信息）。"""

    path: Path
    kind: str              # text / image / binary / error
    size: int = 0
    modified: str = ""
    text: str = ""
    hex_preview: str = ""
    truncated: bool = False
    reason: str = ""

    @property
    def type_label(self) -> str:
        return {
            "text": "文本内容",
            "image": "图片文件",
            "binary": "二进制文件",
            "error": "无法读取",
        }.get(self.kind, "文件")


def _format_size(size: int) -> str:
    if size < 1024:
        return f"{size} 字节"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.1f} MB"


def inspect_file(path: Path | str) -> FileContentInfo:
    """读取文件开头内容用于展示；返回 FileContentInfo，任何异常都会被转成友好提示。"""
    path = Path(path)
    info = FileContentInfo(path=path, kind="error")

    try:
        if not path.exists():
            info.reason = "文件已经不存在，可能已被移动或删除"
            return info
        if not path.is_file():
            info.reason = "这不是一个普通文件，无法预览内容"
            return info

        stat = path.stat()
        info.size = stat.st_size
        info.modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        suffix = path.suffix.lower()

        # 图片：只读文件大小与类型，界面用 QPixmap 加载缩略图
        if suffix in IMAGE_EXTENSIONS:
            info.kind = "image"
            return info

        with path.open("rb") as handle:
            raw = handle.read(MAX_TEXT_BYTES + 1)
        info.truncated = len(raw) > MAX_TEXT_BYTES
        raw = raw[:MAX_TEXT_BYTES]

        if suffix in TEXT_EXTENSIONS:
            decoded = None
            for encoding in ("utf-8", "gbk"):
                try:
                    decoded = raw.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            info.kind = "text"
            info.text = decoded if decoded is not None else raw.decode("utf-8", errors="replace")
            return info

        # 其他二进制：给出十六进制开头，帮助用户识别类型
        info.kind = "binary"
        chunk = raw[:MAX_HEX_BYTES]
        lines = []
        for offset in range(0, len(chunk), 16):
            piece = chunk[offset:offset + 16]
            hex_part = " ".join(f"{byte:02X}" for byte in piece)
            text_part = "".join(chr(byte) if 32 <= byte < 127 else "." for byte in piece)
            lines.append(f"{offset:04X}  {hex_part:<47}  {text_part}")
        info.hex_preview = "\n".join(lines)
        return info

    except OSError as exc:
        info.reason = friendly_error(exc)
        return info
    except Exception as exc:  # 兜底：查看内容绝不能让程序崩溃
        info.reason = friendly_error(exc)
        return info


def describe_file(path: Path | str) -> str:
    """生成一行文件信息，用于对话框标题或提示。"""
    info = inspect_file(path)
    if info.kind == "error":
        return f"{Path(path).name}（{info.reason}）"
    return (
        f"{info.path.name}　｜　{info.type_label}　｜　"
        f"{_format_size(info.size)}　｜　修改于 {info.modified}"
    )
