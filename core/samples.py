"""首次使用体验：准备一个可随意操作的示例文件夹。

示例文件夹只写在软件自己的数据目录，不会碰用户资料；
已存在的文件不会覆盖，用户可以放心反复点击「用示例试一遍」。
"""

from __future__ import annotations

from pathlib import Path

from core.constants import SAMPLE_FOLDER_NAME
from core.errors import friendly_error
from core.logger import log_event
from core.paths import DATA_DIR

SAMPLE_FILES: dict[str, str] = {
    "会议记录_初稿.txt": "这是一份示例文件。\n第一次使用时，可以拿它练习批量重命名或按类型归类。\n",
    "会议记录_终稿.txt": "这是另一份示例文件。\n两个文件名很相似，可以用来练习查看内容后再决定怎么处理。\n",
    "读书笔记.md": "# 示例笔记\n\n用来体验「按类型归类」会把文档放到哪个文件夹。\n",
    "假期照片.jpg": "示例用的占位内容，不是真正的图片。\n",
    "账单.pdf": "示例用的占位内容，不是真正的 PDF。\n",
    "背景音乐.mp3": "示例用的占位内容，不是真正的音频。\n",
}

SUBFOLDER_NAME = "子文件夹_不会被整理"
SUBFILE_NAME = "子文件夹里的文件.txt"


def ensure_sample_folder() -> tuple[Path | None, str]:
    """确保示例文件夹存在，返回 ``(文件夹路径, 错误原因)``。"""
    folder = DATA_DIR / SAMPLE_FOLDER_NAME
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for name, content in SAMPLE_FILES.items():
            path = folder / name
            if not path.exists():
                path.write_text(content, encoding="utf-8")
        subfolder = folder / SUBFOLDER_NAME
        subfolder.mkdir(parents=True, exist_ok=True)
        subfile = subfolder / SUBFILE_NAME
        if not subfile.exists():
            subfile.write_text("这个文件放在子文件夹里，整理时会被安全跳过。\n", encoding="utf-8")
    except OSError as exc:
        reason = friendly_error(exc)
        log_event(f"准备示例文件夹失败：{reason}", 30)
        return None, reason

    log_event(f"打开示例文件夹：{folder}")
    return folder, ""
