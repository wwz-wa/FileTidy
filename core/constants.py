"""产品常量与文件分类映射的集中管理位置。

需要改名或调整分类规则时，只需修改本文件，界面与核心逻辑会自动跟随。
"""

from __future__ import annotations

# ---------- 产品信息（集中管理，方便以后改名） ----------
APP_NAME = "拾整 FileTidy"
APP_NAME_SHORT = "拾整"
APP_VERSION = "1.2.1"
APP_TAGLINE = "在本机安全地整理文件 · 不联网 · 不上传"
APP_DESCRIPTION = (
    "拾整是一款完全在本机运行的文件夹整理工具。您可以先预览批量重命名或按类型归类的结果，"
    "确认无误后再执行；整理完成后还可以一键撤销上一次操作。"
)

PRIVACY_TEXT = (
    "关于与隐私\n\n"
    "· 所有文件扫描、内容查看、重命名和归类都在您的电脑本机完成。\n"
    "· 本软件没有账号、服务器、联网、遥测或在线 AI 功能，不会上传任何文件。\n"
    "· 只处理您明确选择的文件夹中的内容，默认仅处理该文件夹的第一层文件。\n"
    "· 不会永久删除文件：您主动选择移走的冲突文件会放进软件自带的回收站，可以恢复。\n"
    "· 不修改注册表、不申请管理员权限，也不调用系统命令执行文件操作。\n"
    "· 日志只记录必要的文件路径与操作结果，不保存文件内容，并且只写在软件所在目录的 logs 文件夹。\n"
    "· 撤销记录只保存在内存中，关闭软件后即消失；回收站清单只记录路径，不记录内容。\n"
    "· 目标位置已有同名文件时会跳过并报告，绝不静默覆盖。"
)

FIRST_RUN_TIP = (
    "第一次使用？最快的上手方法：\n\n"
    "1. 选择文件夹——也可以直接点「桌面 / 文档 / 下载」快捷按钮。\n"
    "2. 不知道怎么填？点「用示例试一遍」，软件会准备好一个练习文件夹。\n"
    "3. 选一种整理方式，点「预览整理结果」，先看清楚每个文件会变成什么。\n"
    "4. 有重名冲突时，选中那一行可以「查看文件内容」，再决定改名还是移到回收站。\n"
    "5. 确认无误后点「确认整理」；做错了可以点「撤销上一次操作」。\n\n"
    "生成目录与文件已经内置常用方案，直接选一个即可，不需要自己写路径。"
)

# ---------- 新手引导 ----------
SAMPLE_FOLDER_NAME = "示例文件夹_可以随便试"

# ---------- 生成目录与文件：预设方案（集中维护，界面自动读取） ----------
CREATE_PRESETS: dict[str, dict[str, object]] = {
    "项目资料": {
        "folders": "项目/需求\n项目/设计\n项目/开发\n项目/测试\n项目/交付",
        "target": "项目/需求",
        "template": "需求_{编号}",
        "base": "需求",
        "extension": ".docx",
        "count": 3,
    },
    "课程学习": {
        "folders": "课程/课件\n课程/笔记\n课程/作业\n课程/资料",
        "target": "课程/笔记",
        "template": "笔记_{编号}",
        "base": "笔记",
        "extension": ".md",
        "count": 5,
    },
    "摄影素材": {
        "folders": "素材/原图\n素材/修图\n素材/导出\n素材/备份",
        "target": "素材/原图",
        "template": "照片_{编号}",
        "base": "照片",
        "extension": ".jpg",
        "count": 5,
    },
    "小说写作": {
        "folders": "写作/大纲\n写作/章节\n写作/人物\n写作/素材",
        "target": "写作/章节",
        "template": "第{编号}章",
        "base": "章节",
        "extension": ".docx",
        "count": 5,
    },
    "家庭资料": {
        "folders": "家庭/证件\n家庭/合同\n家庭/账单\n家庭/照片",
        "target": "家庭/证件",
        "template": "资料_{编号}",
        "base": "资料",
        "extension": ".pdf",
        "count": 3,
    },
}

CREATE_PRESET_ORDER = ("项目资料", "课程学习", "摄影素材", "小说写作", "家庭资料")
CREATE_CUSTOM_LABEL = "自定义（自己填写）"
CREATE_NAME_TEMPLATES = ("文档_{编号}", "需求_{编号}", "笔记_{编号}", "照片_{编号}", "第{编号}章", "{名称}_{编号}")
CREATE_EXTENSIONS = (".docx", ".txt", ".md", ".xlsx", ".pdf", ".jpg", ".png", "")
CREATE_EXTENSION_LABELS = (".docx", ".txt", ".md", ".xlsx", ".pdf", ".jpg", ".png", "（无扩展名）")

# ---------- 分类规则（集中维护，便于修改） ----------
CATEGORY_FOLDERS = {
    "image": "图片",
    "document": "文档",
    "video": "视频",
    "audio": "音频",
    "archive": "压缩包",
    "other": "其他",
}

# 分类展示顺序，用于界面提示
CATEGORY_ORDER = ("image", "document", "video", "audio", "archive", "other")

EXTENSION_CATEGORIES = {
    # 图片
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".gif": "image",
    ".bmp": "image", ".webp": "image", ".svg": "image", ".ico": "image",
    ".tif": "image", ".tiff": "image", ".heic": "image", ".raw": "image",
    # 文档
    ".doc": "document", ".docx": "document", ".pdf": "document",
    ".txt": "document", ".md": "document", ".xls": "document",
    ".xlsx": "document", ".ppt": "document", ".pptx": "document",
    ".csv": "document", ".rtf": "document", ".odt": "document",
    ".epub": "document", ".wps": "document",
    # 视频
    ".mp4": "video", ".avi": "video", ".mkv": "video", ".mov": "video",
    ".wmv": "video", ".flv": "video", ".webm": "video", ".m4v": "video",
    ".mpg": "video", ".mpeg": "video",
    # 音频
    ".mp3": "audio", ".wav": "audio", ".flac": "audio", ".aac": "audio",
    ".ogg": "audio", ".m4a": "audio", ".wma": "audio", ".ape": "audio",
    # 压缩包
    ".zip": "archive", ".rar": "archive", ".7z": "archive", ".tar": "archive",
    ".gz": "archive", ".bz2": "archive", ".xz": "archive",
}

# ---------- Windows 文件名规则 ----------
ILLEGAL_FILENAME_CHARS = frozenset('<>:"/\\|?*')
WINDOWS_RESERVED_NAMES = frozenset(
    ["CON", "PRN", "AUX", "NUL"]
    + [f"COM{i}" for i in range(1, 10)]
    + [f"LPT{i}" for i in range(1, 10)]
)
MAX_FILENAME_LENGTH = 255  # 按 UTF-16 码元计算，Windows 限制
