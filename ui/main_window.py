"""主窗口：选择文件夹 → 设置规则 → 预览 → 确认执行 → 撤销。

界面层只调用 core 层提供的函数，自己不执行任何文件操作。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QStandardPaths
from PySide6.QtGui import QBrush, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core import settings as app_settings
from core.classify import build_classify_preview, parse_custom_categories
from core.constants import (
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    CATEGORY_FOLDERS,
    CATEGORY_ORDER,
    CREATE_CUSTOM_LABEL,
    CREATE_EXTENSIONS,
    CREATE_EXTENSION_LABELS,
    CREATE_NAME_TEMPLATES,
    CREATE_PRESETS,
    CREATE_PRESET_ORDER,
    EXTENSION_CATEGORIES,
    FIRST_RUN_TIP,
)
from core.content import inspect_file
from core.logger import log_event
from core.models import (
    CreatePreview,
    ExecutionRecord,
    FileItem,
    OperationType,
    PlanStatus,
    PreviewResult,
    UndoResult,
)
from core.paths import asset_path
from core.rename import RenameRule, build_rename_preview, check_rename_override
from core.samples import ensure_sample_folder
from core.scanner import scan_files
from core.trash import move_to_trash, restore_from_trash
from core.undo import can_undo
from ui.about_dialog import AboutDialog
from ui.style import APP_STYLE
from ui.widgets import FileContentDialog, PresetComboBox, TrashBinDialog
from ui.worker import CreateUndoWorker, CreateWorker, OperationWorker, UndoWorker

STATUS_DISPLAY = {
    PlanStatus.READY: ("可以整理", "#2E7D32", "#EDF8EE"),
    PlanStatus.SKIPPED: ("无需处理", "#788896", "#F3F6F9"),
    PlanStatus.ERROR: ("规则问题", "#B23A2B", "#FDEDEA"),
    PlanStatus.CONFLICT: ("有冲突", "#B23A2B", "#FDEDEA"),
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._folder: Path | None = None
        self._files: list[FileItem] = []
        self._preview: PreviewResult | CreatePreview | None = None
        self._last_record: ExecutionRecord | None = None
        self._last_create_record = None  # 生成操作的撤销记录
        self._last_trash_entry = None    # 最近一次移到回收站的文件
        self._rename_overrides: dict[str, str] = {}  # 用户为冲突文件指定的新名称
        self._worker = None
        self._loading_settings = False

        self._build_ui()
        self._connect_signals()
        self._restore_settings()
        self._set_busy(False)

    # ---------------- 界面构建 ----------------
    @staticmethod
    def _section_title(number: str, text: str) -> QWidget:
        """带圆形编号徽章的小节标题。"""
        bar = QWidget()
        bar_layout = QHBoxLayout(bar)
        bar_layout.setContentsMargins(0, 0, 0, 0)
        bar_layout.setSpacing(9)
        badge = QLabel(number)
        badge.setObjectName("StepBadge")
        label = QLabel(text)
        label.setObjectName("SectionTitle")
        bar_layout.addWidget(badge)
        bar_layout.addWidget(label)
        bar_layout.addStretch(1)
        return bar

    def _build_ui(self) -> None:
        self.setWindowTitle(f"{APP_NAME}　v{APP_VERSION}")
        icon_path = asset_path("app_icon.ico")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setStyleSheet(APP_STYLE)
        self.resize(980, 780)
        self.setMinimumSize(760, 560)

        # 设置与结果区可滚动，预览/确认等关键操作固定在底部，始终可见。
        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(0, 0, 0, 10)
        outer.setSpacing(8)
        self.setCentralWidget(container)

        self._scroll = QScrollArea()
        scroll = self._scroll
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(scroll, stretch=1)

        central = QWidget()
        scroll.setWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        # 标题区（品牌横幅）
        hero = QFrame()
        hero.setObjectName("Hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(18, 14, 16, 14)
        hero_layout.setSpacing(14)

        logo_label = QLabel()
        logo_path = asset_path("app_icon.png")
        if logo_path.exists():
            logo_label.setPixmap(
                QPixmap(str(logo_path)).scaled(
                    52, 52, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        logo_label.setFixedSize(52, 52)
        hero_layout.addWidget(logo_label)

        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title = QLabel(APP_NAME)
        title.setObjectName("Title")
        title_row.addWidget(title)
        version = QLabel(f"v{APP_VERSION}")
        version.setObjectName("VersionBadge")
        title_row.addWidget(version)
        title_row.addStretch(1)
        subtitle = QLabel(APP_TAGLINE)
        subtitle.setObjectName("Subtitle")
        title_box.addLayout(title_row)
        title_box.addWidget(subtitle)
        hero_layout.addLayout(title_box, stretch=1)

        about_button = QPushButton("关于与隐私")
        about_button.clicked.connect(self._show_about)
        hero_layout.addWidget(about_button, alignment=Qt.AlignmentFlag.AlignTop)
        root.addWidget(hero)

        # 新手引导：第一次启动自动展开，之后折叠成一行，随时可以展开
        self._guide = QFrame()
        self._guide.setObjectName("Guide")
        guide_layout = QVBoxLayout(self._guide)
        guide_layout.setContentsMargins(12, 9, 12, 9)
        guide_layout.setSpacing(6)

        guide_head = QHBoxLayout()
        guide_title = QLabel("第一次用？30 秒上手")
        guide_title.setObjectName("SectionTitle")
        guide_head.addWidget(guide_title)
        guide_head.addStretch(1)
        self._guide_toggle = QPushButton("收起")
        self._guide_toggle.setObjectName("Quiet")
        guide_head.addWidget(self._guide_toggle)
        guide_layout.addLayout(guide_head)

        self._guide_body = QWidget()
        body_layout = QVBoxLayout(self._guide_body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(3)
        for step in (
            "1　选文件夹：点「选择文件夹」，也可以直接点下面的桌面 / 文档 / 下载。",
            "2　不知道怎么填？点「用示例试一遍」，软件会准备好一个练习文件夹。",
            "3　点「预览整理结果」，先看清楚每个文件会变成什么，再确认。",
            "4　遇到重名：选中那一行查看文件内容，再决定改名或移到回收站。",
        ):
            label = QLabel(step)
            label.setObjectName("GuideStep")
            body_layout.addWidget(label)

        guide_actions = QHBoxLayout()
        guide_actions.setSpacing(8)
        sample_button = QPushButton("用示例试一遍")
        sample_button.setObjectName("Primary")
        sample_button.setToolTip("在软件自己的数据目录准备练习文件夹，不影响您的资料")
        sample_button.clicked.connect(self._open_sample)
        guide_actions.addWidget(sample_button)
        full_button = QPushButton("查看完整说明")
        full_button.setObjectName("Quiet")
        full_button.clicked.connect(self._show_first_run_tip)
        guide_actions.addWidget(full_button)
        guide_actions.addStretch(1)
        body_layout.addLayout(guide_actions)
        guide_layout.addWidget(self._guide_body)
        root.addWidget(self._guide)

        from core.paths import is_first_run, mark_first_run_done

        first_time = is_first_run()
        self._guide_body.setVisible(first_time)
        self._guide_toggle.setText("收起" if first_time else "展开")
        if first_time:
            mark_first_run_done()
        self._guide_toggle.clicked.connect(self._toggle_guide)

        # 步骤 1：选择文件夹
        folder_card = QFrame()
        self._folder_card = folder_card
        folder_card.setObjectName("Card")
        folder_layout = QVBoxLayout(folder_card)
        folder_layout.setContentsMargins(16, 12, 16, 14)
        folder_layout.setSpacing(9)

        folder_layout.addWidget(self._section_title("1", "选择要整理的文件夹"))

        folder_row = QHBoxLayout()
        self._choose_button = QPushButton("选择文件夹")
        self._path_edit = QLineEdit()
        self._path_edit.setReadOnly(True)
        self._path_edit.setPlaceholderText("尚未选择文件夹")
        self._path_edit.setToolTip("当前选中的文件夹；完整路径显示在这里")
        folder_row.addWidget(self._choose_button)
        folder_row.addWidget(self._path_edit, stretch=1)
        folder_layout.addLayout(folder_row)

        quick_row = QHBoxLayout()
        quick_row.setSpacing(8)
        quick_row.addWidget(QLabel("常用位置："))
        for label, location in (
            ("桌面", QStandardPaths.StandardLocation.DesktopLocation),
            ("文档", QStandardPaths.StandardLocation.DocumentsLocation),
            ("下载", QStandardPaths.StandardLocation.DownloadLocation),
        ):
            location_path = Path(QStandardPaths.writableLocation(location))
            quick_button = QPushButton(label)
            quick_button.setObjectName("Quiet")
            quick_button.setEnabled(location_path.exists())
            quick_button.setToolTip(
                str(location_path) if location_path.exists() else "这个位置在当前电脑上不存在"
            )
            quick_button.clicked.connect(
                lambda checked=False, p=location_path: self._set_folder(p)
            )
            quick_row.addWidget(quick_button)
        quick_row.addStretch(1)
        folder_layout.addLayout(quick_row)

        scope_row = QHBoxLayout()
        scope_row.setSpacing(8)
        self._recursive_check = QCheckBox("包含所有子文件夹")
        self._recursive_check.setToolTip(
            "默认只处理第一层；勾选后会扫描全部子文件夹，但仍会跳过链接，避免越出所选目录"
        )
        scope_row.addWidget(self._recursive_check)
        hint = QLabel("重命名会保留各文件所在目录；按类型归类会移动到所选文件夹下的分类目录。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        scope_row.addWidget(hint, stretch=1)
        folder_layout.addLayout(scope_row)
        root.addWidget(folder_card)

        # 步骤 2：选择整理方式
        operation_card = QFrame()
        operation_card.setObjectName("Card")
        operation_layout = QVBoxLayout(operation_card)
        operation_layout.setContentsMargins(16, 12, 16, 14)
        operation_layout.setSpacing(10)

        operation_layout.addWidget(self._section_title("2", "选择整理方式并设置规则"))

        self._tabs = QTabWidget()
        # 标签页按内容高度显示，避免大窗口下被拉伸出大片空白
        self._tabs.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._tabs.addTab(self._build_rename_tab(), "批量重命名")
        self._tabs.addTab(self._build_classify_tab(), "按类型归类")
        self._tabs.addTab(self._build_create_tab(), "生成目录与文件")
        operation_layout.addWidget(self._tabs)

        root.addWidget(operation_card)

        # 步骤 3：预览
        preview_card = QFrame()
        preview_card.setObjectName("Card")
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(16, 12, 16, 14)
        preview_layout.setSpacing(9)

        preview_layout.addWidget(self._section_title("3", "查看预览结果"))

        legend = QLabel(
            "状态说明：绿色「可以整理」= 可以执行；红色「有冲突/规则问题」= 必须先处理，"
            "不会覆盖文件；灰色「无需处理」= 文件名或位置没有变化。"
        )
        legend.setObjectName("Hint")
        legend.setWordWrap(True)
        preview_layout.addWidget(legend)

        # 冲突处理条：只有预览发现问题才出现
        self._conflict_bar = QFrame()
        self._conflict_bar.setObjectName("ConflictBar")
        conflict_layout = QHBoxLayout(self._conflict_bar)
        conflict_layout.setContentsMargins(10, 8, 10, 8)
        conflict_layout.setSpacing(8)
        self._conflict_text = QLabel("发现问题：")
        self._conflict_text.setObjectName("ConflictText")
        conflict_layout.addWidget(self._conflict_text)
        self._view_button = QPushButton("查看文件内容")
        self._view_button.setToolTip("先看看选中的文件里是什么，再决定怎么处理")
        self._view_button.clicked.connect(self._view_selected_content)
        conflict_layout.addWidget(self._view_button)
        self._fix_name_button = QPushButton("改名解决冲突")
        self._fix_name_button.setToolTip("为选中的文件单独指定一个新文件名")
        self._fix_name_button.clicked.connect(self._fix_selected_name)
        conflict_layout.addWidget(self._fix_name_button)
        self._trash_button = QPushButton("移到回收站")
        self._trash_button.setObjectName("Danger")
        self._trash_button.setToolTip("把选中的文件移到软件回收站，之后可以恢复，不会永久删除")
        self._trash_button.clicked.connect(self._trash_selected)
        conflict_layout.addWidget(self._trash_button)
        conflict_layout.addStretch(1)
        self._conflict_bar.setVisible(False)
        preview_layout.addWidget(self._conflict_bar)

        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(["原文件名", "整理后", "状态", "说明", "内容"])
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._show_table_menu)
        self._table.itemSelectionChanged.connect(self._update_conflict_bar)
        self._tabs.currentChanged.connect(self._on_tab_changed)
        table_header = self._table.horizontalHeader()
        table_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        table_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        table_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        table_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        table_header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(0, 210)
        self._table.setColumnWidth(1, 250)
        self._table.setColumnWidth(2, 92)
        self._table.setColumnWidth(4, 66)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(False)
        self._table.verticalHeader().setVisible(False)
        self._table.setMinimumHeight(200)  # 固定足够的预览数据区高度
        self._table.setSizePolicy(
            self._table.sizePolicy().horizontalPolicy(),
            QSizePolicy.Policy.Fixed,
        )
        preview_layout.addWidget(self._table)
        root.addWidget(preview_card)

        # 步骤 4：确认 / 取消 / 撤销
        action_row = QHBoxLayout()
        action_row.setContentsMargins(18, 0, 18, 0)
        self._cancel_button = QPushButton("清空预览")
        self._cancel_button.setToolTip("只清除预览结果，不会对文件做任何修改")
        self._trash_bin_button = QPushButton("软件回收站")
        self._trash_bin_button.setToolTip("查看所有已移入的文件；重启软件后仍可恢复")
        self._undo_button = QPushButton("撤销上一次操作")
        self._undo_button.setToolTip("完成一次整理后，可以把文件恢复到整理前的位置")
        self._preview_button = QPushButton("预览整理结果")
        self._preview_button.setObjectName("Primary")
        self._preview_button.setToolTip("随时可先预览；设置改变后需要重新预览")
        self._confirm_button = QPushButton("确认整理")
        self._confirm_button.setToolTip("按预览结果改名或移动文件；请先确认预览无误")
        self._confirm_button.setObjectName("Primary")
        action_row.addWidget(self._cancel_button)
        action_row.addWidget(self._trash_bin_button)
        action_row.addStretch(1)
        action_row.addWidget(self._undo_button)
        action_row.addWidget(self._preview_button)
        action_row.addWidget(self._confirm_button)
        outer.addLayout(action_row)

        self._progress = QProgressBar()
        self._progress.setVisible(False)
        outer.addWidget(self._progress)

        self._status_label = QLabel("请先选择文件夹")
        self._status_label.setObjectName("Hint")
        self._status_label.setWordWrap(True)
        self._status_label.setContentsMargins(18, 0, 18, 0)
        outer.addWidget(self._status_label)

    def _build_rename_tab(self) -> QWidget:
        widget = QWidget()
        form = QFormLayout(widget)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._prefix_edit = QLineEdit()
        self._prefix_edit.setPlaceholderText("例如：假期_（留空表示不添加）")
        self._suffix_edit = QLineEdit()
        self._suffix_edit.setPlaceholderText("例如：_备份（留空表示不添加）")
        self._find_edit = QLineEdit()
        self._find_edit.setPlaceholderText("例如：初稿")
        self._replace_edit = QLineEdit()
        self._replace_edit.setPlaceholderText("例如：终稿（留空表示删除查找到的文字）")

        form.addRow("添加前缀：", self._prefix_edit)
        form.addRow("添加后缀：", self._suffix_edit)
        form.addRow("查找文字：", self._find_edit)
        form.addRow("替换为：", self._replace_edit)

        number_row = QHBoxLayout()
        number_row.setSpacing(8)
        self._numbering_check = QCheckBox("添加顺序编号")
        self._start_spin = QSpinBox()
        self._start_spin.setRange(0, 999999)
        self._start_spin.setValue(1)
        self._digits_spin = QSpinBox()
        self._digits_spin.setRange(1, 6)
        self._digits_spin.setValue(3)
        number_row.addWidget(self._numbering_check)
        number_row.addWidget(QLabel("起始编号"))
        number_row.addWidget(self._start_spin)
        number_row.addWidget(QLabel("位数"))
        number_row.addWidget(self._digits_spin)
        number_row.addStretch(1)

        number_widget = QWidget()
        number_widget.setLayout(number_row)
        form.addRow("编号：", number_widget)

        note = QLabel("编号会加在文件名开头，例如 001_报告.docx。原始扩展名会保留。")
        note.setObjectName("Hint")
        note.setWordWrap(True)
        form.addRow("", note)
        return widget

    def _build_create_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        intro = QLabel(
            "选一个现成方案就能直接生成，不用自己想路径和命名；"
            "需要完全按自己的想法来时，选「自定义」。只会新建，不覆盖已有内容。"
        )
        intro.setObjectName("Hint")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()
        form.setSpacing(7)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._preset_combo = QComboBox()
        self._preset_combo.addItems([*CREATE_PRESET_ORDER, CREATE_CUSTOM_LABEL])
        self._preset_combo.setToolTip("选一个方案，下面的内容会自动填好")
        form.addRow("现成方案：", self._preset_combo)

        self._folder_text = QPlainTextEdit()
        self._folder_text.setPlaceholderText("每行一个文件夹，用 / 表示层级")
        self._folder_text.setMinimumHeight(62)
        self._folder_text.setMaximumHeight(70)
        self._folder_text.setSizePolicy(
            self._folder_text.sizePolicy().horizontalPolicy(), QSizePolicy.Policy.Fixed
        )
        self._folder_text.setToolTip("选择「自定义」后可以直接修改这里的文件夹结构")
        form.addRow("文件夹结构：", self._folder_text)

        self._target_folder_combo = PresetComboBox()
        self._target_folder_combo.setEditable(True)
        self._target_folder_combo.setPlaceholderText("留空表示直接放在所选文件夹里")
        form.addRow("指定目录：", self._target_folder_combo)

        self._create_target_mode_combo = QComboBox()
        self._create_target_mode_combo.addItem("仅放到指定目录", "selected")
        self._create_target_mode_combo.addItem("每个末级目录各生成一份（推荐）", "leaf")
        self._create_target_mode_combo.addItem("所有列出的目录（包含父目录）", "all")
        self._create_target_mode_combo.setToolTip(
            "末级目录是没有下一级子目录的目录；每个目录都会从起始编号重新计数"
        )
        form.addRow("生成范围：", self._create_target_mode_combo)

        self._name_template_edit = PresetComboBox()
        self._name_template_edit.setEditable(True)
        self._name_template_edit.addItems(CREATE_NAME_TEMPLATES)
        self._name_template_edit.setToolTip(
            "可用占位符：{编号} 序号、{名称} 固定名称、{日期} 今天日期"
        )
        form.addRow("文件名模板：", self._name_template_edit)

        self._name_base_edit = QLineEdit("需求")
        self._name_base_edit.setToolTip("模板中 {名称} 会被替换成这里填写的文字")
        form.addRow("固定名称：", self._name_base_edit)

        self._create_count_spin = QSpinBox()
        self._create_count_spin.setRange(1, 500)
        self._create_count_spin.setValue(3)
        self._create_count_spin.setToolTip("选择多个目录时，这里表示每个目录生成的文件数")
        form.addRow("每个目录数量：", self._create_count_spin)

        number_row = QHBoxLayout()
        number_row.setSpacing(8)
        self._create_start_spin = QSpinBox()
        self._create_start_spin.setRange(0, 999999)
        self._create_start_spin.setValue(1)
        self._create_digits_spin = QSpinBox()
        self._create_digits_spin.setRange(1, 6)
        self._create_digits_spin.setValue(3)
        number_row.addWidget(QLabel("起始编号"))
        number_row.addWidget(self._create_start_spin)
        number_row.addWidget(QLabel("位数"))
        number_row.addWidget(self._create_digits_spin)
        number_row.addStretch(1)
        number_widget = QWidget()
        number_widget.setLayout(number_row)
        form.addRow("编号设置：", number_widget)

        self._extension_edit = PresetComboBox()
        self._extension_edit.setEditable(True)
        for label, extension in zip(CREATE_EXTENSION_LABELS, CREATE_EXTENSIONS):
            self._extension_edit.addItem(label, extension)
        self._extension_edit.setToolTip(
            "可选常用格式，也可输入 psd、.blend、tar.gz 等合法扩展名；小数点可省略，最后一项为无扩展名"
        )
        form.addRow("扩展名（可自定义）：", self._extension_edit)
        layout.addLayout(form)

        note = QLabel(
            "生成的文件是空白文件（不含内容）。撤销会删除本次新建且仍为空白的文件和空文件夹。"
        )
        note.setObjectName("Hint")
        note.setWordWrap(True)
        layout.addWidget(note)

        # 首屏默认填入第一个方案，用户不需要输入任何内容
        self._preset_combo.blockSignals(True)
        self._apply_create_preset(self._preset_combo.currentText())
        self._preset_combo.blockSignals(False)
        self._preset_combo.currentTextChanged.connect(self._apply_create_preset)
        return widget

    def _apply_create_preset(self, name: str) -> None:
        """选择一个现成方案后自动填好路径、命名模板与扩展名。"""
        if name == CREATE_CUSTOM_LABEL:
            self._folder_text.setReadOnly(False)
            self._folder_text.setPlaceholderText("例如：项目甲/文档\n项目乙/文档")
            self._create_target_mode_combo.setCurrentIndex(1)
            return
        preset = CREATE_PRESETS.get(name)
        if not preset:
            return
        self._folder_text.setReadOnly(True)
        self._folder_text.setPlainText(str(preset["folders"]))
        self._name_template_edit.setText(str(preset["template"]))
        self._name_base_edit.setText(str(preset["base"]))
        self._create_count_spin.setValue(int(preset["count"]))
        self._extension_edit.setText(str(preset["extension"]))
        self._create_target_mode_combo.setCurrentIndex(0)
        self._refresh_target_folders()
        self._target_folder_combo.setText(str(preset["target"]))

    def _refresh_target_folders(self) -> None:
        """把用户填写的文件夹路径放进「文件放到」下拉框，方便直接选用。"""
        current = self._target_folder_combo.currentText()
        options = [""]
        if hasattr(self, "_folder_text"):
            from core.create import parse_folder_lines

            paths, _ = parse_folder_lines(self._folder_text.toPlainText())
            options.extend(paths)
        # 目录结构改变后，旧预设目标不再悄悄沿用；用户仍可手动输入新目录。
        selected = current if current in options else ""
        self._target_folder_combo.blockSignals(True)
        self._target_folder_combo.clear()
        self._target_folder_combo.addItems(options)
        self._target_folder_combo.setCurrentText(selected)
        self._target_folder_combo.blockSignals(False)

    def _build_classify_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        hint = QLabel("按文件扩展名自动分到下面的子文件夹。目标文件已存在时会跳过，不会覆盖。")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        lines = []
        for key in CATEGORY_ORDER:
            extensions = sorted(
                ext for ext, category in EXTENSION_CATEGORIES.items() if category == key
            )
            examples = "、".join(extensions[:8])
            if key == "other":
                examples = "其他未列出的扩展名"
            lines.append(f"● {CATEGORY_FOLDERS[key]}：{examples}")
        mapping = QLabel("\n".join(lines))
        mapping.setObjectName("Hint")
        mapping.setWordWrap(True)
        layout.addWidget(mapping)

        custom_label = QLabel("自定义格式归类（可选，每行一个，会覆盖同扩展名的内置分类）：")
        custom_label.setObjectName("SectionTitle")
        layout.addWidget(custom_label)
        self._custom_categories_edit = QPlainTextEdit()
        self._custom_categories_edit.setPlaceholderText(
            "例如：\n.psd=设计素材\n.blend=素材/三维模型\n.caj=文档/论文"
        )
        self._custom_categories_edit.setToolTip(
            "扩展名可省略小数点；目标支持多级相对文件夹，不能越出所选目录"
        )
        self._custom_categories_edit.setMinimumHeight(70)
        self._custom_categories_edit.setMaximumHeight(88)
        layout.addWidget(self._custom_categories_edit)
        layout.addStretch(1)
        return widget

    # ---------------- 信号连接 ----------------
    def _connect_signals(self) -> None:
        self._choose_button.clicked.connect(self._choose_folder)
        self._recursive_check.toggled.connect(self._on_recursive_toggled)
        self._trash_bin_button.clicked.connect(self._open_trash_bin)
        self._preview_button.clicked.connect(self._show_preview)
        self._confirm_button.clicked.connect(self._confirm)
        self._cancel_button.clicked.connect(self._cancel)
        self._undo_button.clicked.connect(self._undo)
        self._numbering_check.toggled.connect(self._on_numbering_toggled)
        for widget in (
            self._prefix_edit,
            self._suffix_edit,
            self._find_edit,
            self._replace_edit,
        ):
            widget.textChanged.connect(self._on_rename_rule_changed)
        self._numbering_check.toggled.connect(self._on_rename_rule_changed)
        self._start_spin.valueChanged.connect(self._on_rename_rule_changed)
        self._digits_spin.valueChanged.connect(self._on_rename_rule_changed)

        self._preset_combo.currentTextChanged.connect(self._invalidate_preview)
        self._folder_text.textChanged.connect(self._on_folder_structure_changed)
        self._create_target_mode_combo.currentIndexChanged.connect(
            self._on_create_target_mode_changed
        )
        for combo in (
            self._target_folder_combo,
            self._name_template_edit,
            self._extension_edit,
        ):
            combo.currentTextChanged.connect(self._invalidate_preview)
        self._name_template_edit.currentTextChanged.connect(self._update_name_base_state)
        self._name_base_edit.textChanged.connect(self._invalidate_preview)
        self._custom_categories_edit.textChanged.connect(self._invalidate_preview)
        for spin in (
            self._create_count_spin,
            self._create_start_spin,
            self._create_digits_spin,
        ):
            spin.valueChanged.connect(self._invalidate_preview)
        self._on_numbering_toggled(False)
        self._on_create_target_mode_changed()

    def _on_folder_structure_changed(self) -> None:
        self._refresh_target_folders()
        self._invalidate_preview()

    def _on_create_target_mode_changed(self, *args) -> None:
        selected_only = self._create_target_mode_combo.currentData() == "selected"
        self._target_folder_combo.setEnabled(selected_only)
        self._invalidate_preview()

    def _update_name_base_state(self, *args) -> None:
        used = "{名称}" in self._name_template_edit.currentText()
        self._name_base_edit.setEnabled(used)
        self._name_base_edit.setToolTip(
            "模板中 {名称} 会被替换成这里填写的文字"
            if used else "当前模板不含 {名称}，如需使用请先把它加入文件名模板"
        )

    def _on_numbering_toggled(self, checked: bool) -> None:
        self._start_spin.setEnabled(checked)
        self._digits_spin.setEnabled(checked)

    def _on_rename_rule_changed(self, *args) -> None:
        """规则改了，之前为个别文件指定的新名字不再适用。"""
        if self._rename_overrides:
            self._rename_overrides.clear()
            self._set_status("规则已修改，之前单独改名的设置已清除，请重新预览。")
        self._invalidate_preview()

    def _on_tab_changed(self, *args) -> None:
        self._invalidate_preview()
        self._update_conflict_bar()

    def _invalidate_preview(self, *args) -> None:
        """任何规则或标签变化后，禁止继续执行旧预览。"""
        if self._loading_settings or not hasattr(self, "_table"):
            return
        had_preview = self._preview is not None
        self._preview = None
        self._table.setRowCount(0)
        self._conflict_bar.setVisible(False)
        self._update_confirm_state()
        if had_preview:
            self._set_status("设置已修改，请重新预览后再确认。")

    def _update_confirm_state(self) -> None:
        enabled = (
            self._preview is not None
            and not self._preview.has_blockers
            and bool(self._preview.ready_items)
            and not (self._worker is not None and self._worker.isRunning())
        )
        self._confirm_button.setEnabled(enabled)

    def _toggle_guide(self) -> None:
        expanded = self._guide_body.isHidden()
        self._guide_body.setVisible(expanded)
        self._guide_toggle.setText("收起" if expanded else "展开")

    def _set_folder(self, folder: Path | str) -> None:
        """统一设置当前文件夹并扫描，快捷按钮与示例入口都走这里。"""
        self._folder = Path(folder)
        self._path_edit.setText(str(self._folder))
        self._rename_overrides.clear()
        self._load_files()

    def _open_sample(self) -> None:
        folder, error = ensure_sample_folder()
        if error:
            QMessageBox.warning(self, "示例文件夹准备失败", f"无法准备练习文件夹：\n{error}")
            return
        self._set_folder(folder)
        self._tabs.setCurrentIndex(1)
        self._set_status(
            "已打开示例文件夹。直接点「预览整理结果」试试，不会影响您自己的资料。"
        )

    # ---------------- 文件夹与扫描 ----------------
    def _choose_folder(self) -> None:
        start_dir = str(self._folder) if self._folder and self._folder.exists() else ""
        path = QFileDialog.getExistingDirectory(self, "选择要整理的文件夹", start_dir)
        if not path:
            return
        self._set_folder(path)

    def _on_recursive_toggled(self, *args) -> None:
        self._invalidate_preview()
        if not self._loading_settings and self._folder is not None:
            self._load_files()

    def _open_trash_bin(self) -> None:
        dialog = TrashBinDialog(self)
        dialog.restored.connect(self._on_trash_bin_restored)
        dialog.exec()

    def _on_trash_bin_restored(self) -> None:
        self._last_trash_entry = None
        self._undo_button.setEnabled(self._has_undo())
        if self._folder is not None:
            self._load_files()
        self._set_status("文件已放回原位置；预览已清空，请重新预览后再整理。")

    def _load_files(self) -> None:
        if self._folder is None:
            return
        recursive = self._recursive_check.isChecked()
        self._files, errors = scan_files(self._folder, recursive=recursive)
        self._preview = None
        self._table.setRowCount(0)
        self._update_confirm_state()
        if errors:
            QMessageBox.warning(self, "部分位置无法读取", "\n".join(errors))
        from core.scanner import count_subfolders

        sub_count = count_subfolders(self._folder)
        if recursive:
            extra = f"，第一层包含 {sub_count} 个子文件夹" if sub_count else ""
            self._set_status(
                f"已找到 {len(self._files)} 个文件{extra}。已包含所有子文件夹；链接仍会跳过。"
            )
        else:
            extra = f"，另有 {sub_count} 个子文件夹（不会处理）" if sub_count else ""
            self._set_status(
                f"已找到 {len(self._files)} 个文件{extra}。只统计第一层，不含子文件夹里的文件。"
            )
        self._conflict_bar.setVisible(False)
        log_event(
            f"选择文件夹 {self._folder}，发现 {len(self._files)} 个文件，"
            f"递归={recursive}，第一层子文件夹={sub_count}"
        )

    # ---------------- 预览 ----------------
    def _current_rename_rule(self) -> RenameRule:
        return RenameRule(
            prefix=self._prefix_edit.text(),
            suffix=self._suffix_edit.text(),
            find_text=self._find_edit.text(),
            replace_text=self._replace_edit.text(),
            numbering=self._numbering_check.isChecked(),
            start_number=self._start_spin.value(),
            digits=self._digits_spin.value(),
        )

    def _current_extension(self) -> str:
        """下拉选项读取真实值；手动输入时读取文本，支持任意合法扩展名。"""
        index = self._extension_edit.currentIndex()
        text = self._extension_edit.currentText().strip()
        if index >= 0 and text == self._extension_edit.itemText(index):
            return str(self._extension_edit.itemData(index) or "")
        return text

    def _show_preview(self) -> None:
        if self._folder is None:
            QMessageBox.information(
                self, "请先选择文件夹", "请点击「选择文件夹」，挑选一个您想整理的文件夹。"
            )
            return
        current_tab = self._tabs.currentIndex()
        # 生成目录与文件不需要已有文件，空文件夹也可以操作
        if not self._files and current_tab != 2:
            QMessageBox.information(
                self, "没有可整理的文件", "这个文件夹的第一层没有文件，无需整理。"
            )
            return

        if current_tab == 0:
            self._preview = build_rename_preview(
                self._folder, self._files, self._current_rename_rule(), self._rename_overrides
            )
        elif current_tab == 1:
            custom_folders, errors = parse_custom_categories(
                self._custom_categories_edit.toPlainText()
            )
            if errors:
                self._invalidate_preview()
                QMessageBox.warning(self, "自定义分类需要修改", "\n".join(errors))
                return
            self._preview = build_classify_preview(self._folder, self._files, custom_folders)
        else:
            from core.create import CreateRule, build_create_preview

            rule = CreateRule(
                folder_text=self._folder_text.toPlainText(),
                target_folder=self._target_folder_combo.currentText(),
                target_mode=self._create_target_mode_combo.currentData(),
                name_template=self._name_template_edit.text(),
                name_base=self._name_base_edit.text(),
                count=self._create_count_spin.value(),
                start_number=self._create_start_spin.value(),
                digits=self._create_digits_spin.value(),
                extension=self._current_extension(),
            )
            self._preview = build_create_preview(self._folder, rule)

        self._fill_table()
        self._update_conflict_bar()
        self._update_confirm_state()
        ready = len(self._preview.ready_items)
        blocked = len(self._preview.blocked_items)
        skipped = self._preview.total_count - ready - blocked
        if isinstance(self._preview, CreatePreview):
            folder_count = sum(item.kind == "folder" for item in self._preview.ready_items)
            file_count = ready - folder_count
            detail = f"将新建 {folder_count} 个文件夹、{file_count} 个空白文件"
            if blocked:
                self._set_status(
                    f"预览完成：{detail}，另有 {blocked} 个规则或冲突问题。"
                    "请根据红色说明修改生成选项，处理前不会允许执行。"
                )
            else:
                self._set_status(f"预览完成：{detail}，{skipped} 个已存在项目无需处理。")
        elif blocked:
            self._set_status(
                f"预览完成：{ready} 个可整理，{blocked} 个有问题，{skipped} 个无需处理。"
                "选中红色那一行，可以查看文件内容、改名或移到回收站；处理好前不能确认整理。"
            )
        else:
            self._set_status(
                f"预览完成：{ready} 个可整理，{skipped} 个无需处理。"
                "确认无误后可点击「确认整理」。"
            )
        # 每次成功生成预览就保存个性化规则，异常退出也不会丢失最近设置。
        save_error = self._save_settings()
        if save_error:
            self._set_status(f"预览已生成，但个性化设置未能保存：{save_error}")
        self._scroll.ensureWidgetVisible(self._table, 0, 20)

    def _fill_table(self) -> None:
        assert self._preview is not None
        is_create = isinstance(self._preview, CreatePreview)
        headers = (
            ["要创建的项目", "完整位置", "状态", "说明", ""]
            if is_create
            else ["原文件名", "整理后", "状态", "说明", "内容"]
        )
        self._table.setHorizontalHeaderLabels(headers)
        self._table.setColumnHidden(4, is_create)
        self._table.setRowCount(0)
        self._table.setUpdatesEnabled(False)
        try:
            self._table.setRowCount(len(self._preview.items))
            for row, item in enumerate(self._preview.items):
                if is_create:
                    label = ("文件夹　" if item.kind == "folder" else "空白文件　") + item.display
                    first = QTableWidgetItem(label)
                    first.setToolTip(str(item.path))
                    self._table.setItem(row, 0, first)
                    second = QTableWidgetItem(str(item.path))
                    second.setToolTip(str(item.path))
                    self._table.setItem(row, 1, second)
                else:
                    source_item = QTableWidgetItem(item.source_name)
                    source_item.setToolTip(f"原文件完整路径：\n{item.source}")
                    self._table.setItem(row, 0, source_item)
                    target_item = QTableWidgetItem(item.target_name or "—")
                    target_item.setToolTip(f"整理后完整路径：\n{item.target}")
                    self._table.setItem(row, 1, target_item)

                text, foreground, background = STATUS_DISPLAY[item.status]
                status_item = QTableWidgetItem(text)
                status_item.setForeground(QBrush(QColor(foreground)))
                status_item.setBackground(QBrush(QColor(background)))
                self._table.setItem(row, 2, status_item)
                reason_item = QTableWidgetItem(item.reason)
                reason_item.setForeground(QBrush(QColor(foreground)))
                self._table.setItem(row, 3, reason_item)
                if not is_create:
                    view_button = QPushButton("查看")
                    view_button.setObjectName("Quiet")
                    view_button.setToolTip(f"查看「{item.source_name}」的内容（只读）")
                    view_button.clicked.connect(
                        lambda checked=False, p=item.source: self._show_content(p)
                    )
                    self._table.setCellWidget(row, 4, view_button)
        finally:
            self._table.setUpdatesEnabled(True)

    # ---------------- 冲突处理 ----------------
    def _selected_preview_item(self):
        """返回当前选中的预览条目；生成页或没有选中时返回 None。"""
        if not isinstance(self._preview, PreviewResult):
            return None
        row = self._table.currentRow()
        if row < 0 or row >= len(self._preview.items):
            return None
        return self._preview.items[row]

    def _show_content(self, path: Path) -> None:
        FileContentDialog(path, self).exec()

    def _view_selected_content(self) -> None:
        item = self._selected_preview_item()
        if item is None:
            QMessageBox.information(
                self, "请先选中一行", "先在下面的预览表格里选中一个文件，再查看它的内容。"
            )
            return
        self._show_content(item.source)

    def _fix_selected_name(self) -> None:
        """为冲突文件单独指定一个新名字，然后重新预览验证。"""
        item = self._selected_preview_item()
        if item is None:
            QMessageBox.information(self, "请先选中一行", "请先选中一个有问题的文件。")
            return
        if self._tabs.currentIndex() != 0:
            QMessageBox.information(
                self, "改名不适用", "按类型归类的冲突是目标位置已有同名文件，请改用「查看文件内容」后决定是否移到回收站。"
            )
            return

        current = item.target_name or item.source_name
        new_name, accepted = QInputDialog.getText(
            self,
            "换个文件名",
            f"原名：{item.source_name}\n现在想改成什么名字？（请带上扩展名）",
            text=current,
        )
        new_name = new_name.strip()
        if not accepted or not new_name:
            return

        safe, reason = check_rename_override(
            self._folder,
            self._files,
            self._current_rename_rule(),
            self._rename_overrides,
            item.source,
            new_name,
        )
        if not safe:
            QMessageBox.warning(self, "这个名字不能用", reason)
            return

        self._rename_overrides[str(item.source).casefold()] = new_name
        self._show_preview()
        self._set_status(f"已把「{item.source_name}」改名为「{new_name}」，请再次确认预览。")

    def _trash_selected(self) -> None:
        """把冲突文件移到软件回收站（可恢复），绝不永久删除。"""
        item = self._selected_preview_item()
        if item is None:
            QMessageBox.information(self, "请先选中一行", "请先选中一个要移走的文件。")
            return
        path = item.source
        answer = QMessageBox.question(
            self,
            "确认移到回收站",
            f"将「{path.name}」移到软件自带的回收站。\n\n"
            "文件不会永久删除，完成后可以点「撤销上一次操作」放回原来的位置。\n"
            "确定要移走它吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        entry, error = move_to_trash(path)
        if error:
            QMessageBox.warning(self, "没有移走", f"文件保持原样。\n\n原因：{error}")
            return
        self._last_trash_entry = entry
        self._undo_button.setEnabled(True)
        self._load_files()
        self._show_preview()
        self._set_status(
            f"已把「{path.name}」移到回收站，可以点「撤销上一次操作」放回。"
        )

    def _show_table_menu(self, position) -> None:
        item = self._selected_preview_item()
        if item is None:
            return
        menu = QMenu(self)
        view_action = menu.addAction("查看文件内容")
        view_action.triggered.connect(lambda: self._show_content(item.source))
        if item.status in (PlanStatus.ERROR, PlanStatus.CONFLICT):
            if self._tabs.currentIndex() == 0:
                fix_action = menu.addAction("改名解决冲突")
                fix_action.triggered.connect(self._fix_selected_name)
            trash_action = menu.addAction("移到回收站（可恢复）")
            trash_action.triggered.connect(self._trash_selected)
        menu.exec(self._table.viewport().mapToGlobal(position))

    def _update_conflict_bar(self, *args) -> None:
        blocked = self._preview.blocked_items if self._preview is not None else []
        visible = bool(blocked) and isinstance(self._preview, PreviewResult)
        self._conflict_bar.setVisible(visible)
        if not visible:
            return
        self._conflict_text.setText(
            f"发现 {len(blocked)} 个问题：先看内容，再决定改名或移到回收站。"
        )
        selected = self._selected_preview_item()
        self._view_button.setEnabled(selected is not None)
        self._fix_name_button.setEnabled(
            selected is not None and self._tabs.currentIndex() == 0
        )
        self._trash_button.setEnabled(selected is not None)

    # ---------------- 执行 ----------------
    def _preview_is_current(self) -> bool:
        if self._preview is None or self._folder is None or self._preview.root != self._folder:
            return False
        is_create = isinstance(self._preview, CreatePreview)
        return is_create == (self._tabs.currentIndex() == 2)

    def _confirm(self) -> None:
        if self._preview is None:
            QMessageBox.information(
                self, "请先预览", "请先点击「预览整理结果」，看清每个文件的变化后再确认。"
            )
            return
        if not self._preview_is_current():
            self._invalidate_preview()
            QMessageBox.information(self, "请重新预览", "文件夹或整理方式已变化，请重新预览。")
            return
        if self._preview.has_blockers:
            QMessageBox.warning(
                self,
                "暂不能整理",
                f"预览中发现 {len(self._preview.blocked_items)} 个问题（见下方红色说明）。\n"
                "为避免覆盖文件，请先调整规则或处理相关文件，再重新预览。",
            )
            return
        ready = self._preview.ready_items
        if not ready:
            QMessageBox.information(self, "没有需要整理的文件", "预览结果中没有需要改动的文件。")
            return

        is_create = isinstance(self._preview, CreatePreview)
        if is_create:
            action_text = (
                f"即将新建 {len(ready)} 个文件夹和空白文件。\n\n"
                "不会覆盖任何已有内容；完成后可以点击「撤销上一次操作」删除本次新建的内容。\n"
                "请确认您已经查看过上面的预览结果。\n\n确定现在执行吗？"
            )
            title = "确认生成"
        else:
            from core.models import OperationType

            action = (
                "改名为预览中的新文件名"
                if self._preview.operation == OperationType.RENAME
                else "移动到对应的分类文件夹"
            )
            action_text = (
                f"即将把 {len(ready)} 个文件{action}。\n\n"
                "文件不会被删除；整理完成后可以点击「撤销上一次操作」恢复。\n"
                "请确认您已经查看过上面的预览结果。\n\n确定现在执行吗？"
            )
            title = "确认整理"

        answer = QMessageBox.question(
            self,
            title,
            action_text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self._set_busy(True)
        self._progress.setRange(0, len(ready))
        self._progress.setValue(0)
        if is_create:
            self._worker = CreateWorker(self._preview, self)
            self._worker.succeeded.connect(self._on_created)
        else:
            self._worker = OperationWorker(self._preview, self)
            self._worker.succeeded.connect(self._on_executed)
        self._worker.progress.connect(self._on_progress)
        self._worker.crashed.connect(self._on_crashed)
        self._worker.start()
        log_event(f"用户确认{'生成' if is_create else '整理'}，共 {len(ready)} 项")

    def _on_created(self, result) -> None:
        self._set_busy(False)
        self._last_record = None  # 新操作后，之前整理的撤销记录失效
        self._last_trash_entry = None
        if result.record.created_paths:
            self._last_create_record = result.record
        self._undo_button.setEnabled(self._has_undo())

        message = f"生成完成：成功新建 {result.success_count} 项。"
        if result.failure_count:
            details = "\n".join(
                f"· {failure.path.name}：{failure.reason}"
                for failure in result.failures[:8]
            )
            message += f"\n\n有 {result.failure_count} 项未创建：\n{details}"
            QMessageBox.warning(self, "生成结果（部分未完成）", message)
        else:
            QMessageBox.information(self, "生成完成", message)

        self._preview = None
        self._table.setRowCount(0)
        self._load_files()
        self._set_status(
            f"生成结束：成功 {result.success_count} 项，未完成 {result.failure_count} 项。"
        )

    def _on_progress(self, current: int, total: int, name: str) -> None:
        self._progress.setValue(current)
        self._set_status(f"正在处理 {current}/{total}：{name}")

    def _on_executed(self, result) -> None:
        self._set_busy(False)
        self._last_create_record = None  # 新操作后，之前生成的撤销记录失效
        self._last_trash_entry = None
        if result.record.moves:
            self._last_record = result.record
        self._undo_button.setEnabled(self._has_undo())

        message = f"整理完成：成功处理 {result.success_count} 个文件。"
        if result.record.operation == OperationType.CLASSIFY and result.record.moves:
            from collections import Counter

            counts = Counter(move.target.parent.name for move in result.record.moves)
            summary = "、".join(f"{name} {count} 个" for name, count in counts.items())
            message += f"\n\n文件已放到：{summary}"
        if result.failure_count:
            details = "\n".join(
                f"· {failure.source.name}：{failure.reason}"
                for failure in result.failures[:8]
            )
            if result.failure_count > 8:
                details += "\n……"
            message += (
                f"\n\n有 {result.failure_count} 个文件未处理，原文件保持不变：\n{details}"
            )
            QMessageBox.warning(self, "整理结果（部分未处理）", message)
        else:
            QMessageBox.information(self, "整理完成", message)

        self._preview = None
        self._table.setRowCount(0)
        self._load_files()
        self._set_status(f"整理结束：成功 {result.success_count} 个，未处理 {result.failure_count} 个。")

    # ---------------- 撤销 ----------------
    def _restore_trash(self) -> None:
        entry = self._last_trash_entry
        answer = QMessageBox.question(
            self,
            "确认放回文件",
            f"把「{entry.name}」放回原来的位置。\n"
            "如果原位置已经有同名文件，会两边都保留，绝不覆盖。\n\n确定放回吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        restored, reason = restore_from_trash(entry)
        self._last_trash_entry = None
        self._undo_button.setEnabled(self._has_undo())
        if restored:
            if reason:
                QMessageBox.warning(self, "文件已放回，但清单未更新", reason)
            else:
                QMessageBox.information(self, "已放回", f"「{entry.name}」已经回到原来的位置。")
        else:
            QMessageBox.warning(
                self, "没有放回", f"文件仍保存在软件回收站里，没有被覆盖。\n\n原因：{reason}"
            )
        self._preview = None
        self._table.setRowCount(0)
        self._conflict_bar.setVisible(False)
        self._load_files()

    def _undo(self) -> None:
        if not self._has_undo():
            QMessageBox.information(
                self, "没有可撤销的操作", "本次运行中还没有成功完成的操作可以撤销。"
            )
            return

        if self._last_trash_entry is not None:
            self._restore_trash()
            return

        undo_create_record = self._last_create_record
        if undo_create_record is not None:
            prompt = (
                "将删除上一次新建的文件和文件夹。\n"
                "如果文件里已有内容、或文件夹里放入了东西，会保留不删除。\n\n确定撤销吗？"
            )
        else:
            prompt = (
                "将把上一次整理的文件恢复到原来的位置。\n"
                "如果原位置已经有文件，会跳过而不覆盖。\n\n确定撤销吗？"
            )

        answer = QMessageBox.question(
            self,
            "确认撤销",
            prompt,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self._set_busy(True)
        if undo_create_record is not None:
            total = len(undo_create_record.created_paths)
            self._worker = CreateUndoWorker(undo_create_record, self)
            self._worker.succeeded.connect(self._on_created_undone)
        else:
            total = len(self._last_record.moves)
            self._worker = UndoWorker(self._last_record, self)
            self._worker.succeeded.connect(self._on_undone)
        self._progress.setRange(0, total)
        self._progress.setValue(0)
        self._worker.progress.connect(self._on_progress)
        self._worker.crashed.connect(self._on_crashed)
        self._worker.start()
        log_event("用户确认撤销上一次操作")

    def _on_undone(self, result: UndoResult) -> None:
        self._set_busy(False)
        self._last_record = None
        self._last_create_record = None
        self._last_trash_entry = None
        self._undo_button.setEnabled(False)

        message = f"撤销完成：恢复 {result.restored_count} 个文件。"
        if result.skipped_count:
            details = "\n".join(
                f"· {item.source.name}：{item.reason}" for item in result.skipped[:8]
            )
            message += (
                f"\n\n跳过 {result.skipped_count} 个（没有覆盖任何文件）：\n{details}"
            )
        if result.failure_count:
            details = "\n".join(
                f"· {item.source.name}：{item.reason}" for item in result.failures[:8]
            )
            message += f"\n\n失败 {result.failure_count} 个：\n{details}"

        QMessageBox.information(self, "撤销结果", message)
        self._load_files()
        self._set_status(
            f"撤销结束：恢复 {result.restored_count} 个，跳过 {result.skipped_count} 个，"
            f"失败 {result.failure_count} 个。"
        )

    def _on_created_undone(self, result: UndoResult) -> None:
        self._set_busy(False)
        self._last_create_record = None
        self._last_trash_entry = None
        self._undo_button.setEnabled(self._has_undo())

        message = f"撤销完成：删除本次新建的 {result.restored_count} 项。"
        if result.skipped_count:
            details = "\n".join(
                f"· {item.source.name}：{item.reason}" for item in result.skipped[:8]
            )
            message += (
                f"\n\n保留 {result.skipped_count} 项（里面有内容，不会误删）：\n{details}"
            )
        if result.failure_count:
            details = "\n".join(
                f"· {item.source.name}：{item.reason}" for item in result.failures[:8]
            )
            message += f"\n\n失败 {result.failure_count} 项：\n{details}"

        QMessageBox.information(self, "撤销结果", message)
        self._load_files()
        self._set_status(
            f"撤销结束：删除 {result.restored_count} 项，保留 {result.skipped_count} 项，"
            f"失败 {result.failure_count} 项。"
        )

    # ---------------- 本地个性化设置 ----------------
    def _restore_settings(self) -> None:
        data = app_settings.load_settings()
        if not data:
            self._update_name_base_state()
            return
        self._loading_settings = True
        try:
            self._recursive_check.setChecked(
                app_settings.value(data, "general", "recursive", bool, False)
            )
            active_tab = app_settings.value(data, "general", "active_tab", int, 0)
            self._tabs.setCurrentIndex(min(max(active_tab, 0), self._tabs.count() - 1))
            for key, widget in (
                ("prefix", self._prefix_edit),
                ("suffix", self._suffix_edit),
                ("find_text", self._find_edit),
                ("replace_text", self._replace_edit),
            ):
                widget.setText(app_settings.value(data, "rename", key, str, ""))
            self._numbering_check.setChecked(
                app_settings.value(data, "rename", "numbering", bool, False)
            )
            self._start_spin.setValue(
                app_settings.value(data, "rename", "start_number", int, 1)
            )
            self._digits_spin.setValue(
                app_settings.value(data, "rename", "digits", int, 3)
            )

            preset = app_settings.value(
                data, "create", "preset", str, self._preset_combo.currentText()
            )
            valid_presets = [*CREATE_PRESET_ORDER, CREATE_CUSTOM_LABEL]
            self._preset_combo.setCurrentText(
                preset if preset in valid_presets else CREATE_PRESET_ORDER[0]
            )
            self._folder_text.setPlainText(
                app_settings.value(
                    data, "create", "folder_text", str, self._folder_text.toPlainText()
                )
            )
            target_mode = app_settings.value(data, "create", "target_mode", str, "selected")
            mode_index = self._create_target_mode_combo.findData(target_mode)
            self._create_target_mode_combo.setCurrentIndex(max(mode_index, 0))
            self._name_template_edit.setText(
                app_settings.value(data, "create", "name_template", str, "文件_{编号}")
            )
            self._name_base_edit.setText(
                app_settings.value(data, "create", "name_base", str, "文件")
            )
            self._create_count_spin.setValue(
                app_settings.value(data, "create", "count", int, 1)
            )
            self._create_start_spin.setValue(
                app_settings.value(data, "create", "start_number", int, 1)
            )
            self._create_digits_spin.setValue(
                app_settings.value(data, "create", "digits", int, 3)
            )
            self._extension_edit.setText(
                app_settings.value(data, "create", "extension", str, "")
            )
            self._refresh_target_folders()
            self._target_folder_combo.setText(
                app_settings.value(data, "create", "target_folder", str, "")
            )
            self._custom_categories_edit.setPlainText(
                app_settings.value(data, "classify", "custom_categories", str, "")
            )
        finally:
            self._loading_settings = False
        self._on_create_target_mode_changed()
        self._update_name_base_state()

    def _save_settings(self) -> str:
        data = {
            "general": {
                "recursive": self._recursive_check.isChecked(),
                "active_tab": self._tabs.currentIndex(),
            },
            "rename": {
                "prefix": self._prefix_edit.text(),
                "suffix": self._suffix_edit.text(),
                "find_text": self._find_edit.text(),
                "replace_text": self._replace_edit.text(),
                "numbering": self._numbering_check.isChecked(),
                "start_number": self._start_spin.value(),
                "digits": self._digits_spin.value(),
            },
            "create": {
                "preset": self._preset_combo.currentText(),
                "folder_text": self._folder_text.toPlainText(),
                "target_folder": self._target_folder_combo.currentText(),
                "target_mode": self._create_target_mode_combo.currentData(),
                "name_template": self._name_template_edit.currentText(),
                "name_base": self._name_base_edit.text(),
                "count": self._create_count_spin.value(),
                "start_number": self._create_start_spin.value(),
                "digits": self._create_digits_spin.value(),
                "extension": self._current_extension(),
            },
            "classify": {
                "custom_categories": self._custom_categories_edit.toPlainText(),
            },
        }
        return app_settings.save_settings(data)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt 事件接口
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(self, "操作正在进行", "请等待当前操作完成后再关闭软件。")
            event.ignore()
            return
        error = self._save_settings()
        if error:
            self._set_status(f"个性化设置未能保存，但不影响已完成的文件操作：{error}")
        super().closeEvent(event)

    # ---------------- 通用 ----------------
    def _cancel(self) -> None:
        self._invalidate_preview()
        self._rename_overrides.clear()
        self._set_status("已取消预览，没有对文件进行任何修改。")

    def _on_crashed(self, reason: str) -> None:
        self._set_busy(False)
        QMessageBox.critical(
            self, "操作未能完成", f"出现了一个问题，但您的文件没有被删除。\n\n原因：{reason}"
        )
        self._set_status(f"操作未能完成：{reason}")

    def _set_busy(self, busy: bool) -> None:
        self._folder_card.setDisabled(busy)
        self._tabs.setDisabled(busy)
        self._choose_button.setDisabled(busy)
        self._preview_button.setDisabled(busy)
        self._cancel_button.setDisabled(busy)
        self._trash_bin_button.setDisabled(busy)
        self._undo_button.setDisabled(busy or not self._has_undo())
        self._progress.setVisible(busy)
        self._update_confirm_state()

    def _has_undo(self) -> bool:
        return (
            self._last_trash_entry is not None
            or can_undo(self._last_record)
            or self._last_create_record is not None
        )

    def _set_status(self, text: str) -> None:
        self._status_label.setText(text)

    def _show_about(self) -> None:
        AboutDialog(self).exec()

    def _show_first_run_tip(self, only_if_first: bool = False) -> None:
        if only_if_first:
            from core.paths import is_first_run, mark_first_run_done

            if not is_first_run():
                return
            mark_first_run_done()
        QMessageBox.information(self, "快速使用说明", FIRST_RUN_TIP)
