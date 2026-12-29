"""界面通用控件：可编辑下拉框、只读内容查看器与软件回收站。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.content import describe_file, inspect_file
from core.trash import list_trash, restore_from_trash


class PresetComboBox(QComboBox):
    """首选下拉、仍可手动输入的下拉框。"""

    def setText(self, value: str) -> None:  # noqa: N802 - 兼容 QLineEdit 风格调用
        self.setCurrentText(value)

    def text(self) -> str:  # noqa: N802
        return self.currentText()


class FileContentDialog(QDialog):
    """只读查看文件内容，帮助用户在处理冲突前认出文件。"""

    def __init__(self, path: Path | str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("查看文件内容")
        self.resize(760, 540)
        self.setMinimumSize(480, 320)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title = QLabel(describe_file(path))
        title.setObjectName("SectionTitle")
        title.setWordWrap(True)
        layout.addWidget(title)
        info = inspect_file(path)
        if info.kind == "error":
            label = QLabel(info.reason)
            label.setWordWrap(True)
            layout.addWidget(label)
        elif info.kind == "image":
            image_label = QLabel()
            pixmap = QPixmap(str(path))
            if pixmap.isNull():
                image_label.setText("图片无法加载，文件没有被修改。")
            else:
                image_label.setPixmap(
                    pixmap.scaled(
                        700, 400, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(image_label, stretch=1)
            note = QLabel("这里只显示缩略预览，原文件不会被修改。")
            note.setObjectName("Hint")
            layout.addWidget(note)
        else:
            viewer = QPlainTextEdit()
            viewer.setReadOnly(True)
            if info.kind == "text":
                viewer.setPlainText(info.text)
                if info.truncated:
                    note = QLabel("文件较大，这里只显示开头 256 KB 内容。")
                    note.setObjectName("Hint")
                    layout.addWidget(note)
            else:
                viewer.setPlainText(
                    "这是二进制文件，无法直接显示文字内容。\n"
                    "下面是文件开头的十六进制内容，便于辨认文件类型：\n\n"
                    + info.hex_preview
                )
            viewer.setObjectName("ContentViewer")
            layout.addWidget(viewer, stretch=1)

        button_row = QHBoxLayout()
        button_row.addStretch(1)
        close_button = QPushButton("关闭")
        close_button.clicked.connect(self.accept)
        button_row.addWidget(close_button)
        layout.addLayout(button_row)


class TrashBinDialog(QDialog):
    """列出全部回收站记录，重启软件后仍可单独恢复，不提供永久删除。"""

    restored = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("软件回收站")
        self.resize(780, 430)
        self.setMinimumSize(560, 320)
        self._entries = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(9)

        hint = QLabel("这里只保存您主动移入的文件。选中一项可放回原位置；原位置被占用时不会覆盖。")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self._table = QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels(["文件名", "原位置", "移入时间"])
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.itemSelectionChanged.connect(self._update_state)
        layout.addWidget(self._table, stretch=1)
        self._status = QLabel()
        self._status.setObjectName("Hint")
        layout.addWidget(self._status)

        buttons = QHBoxLayout()
        self._restore_button = QPushButton("放回原位置")
        self._restore_button.setObjectName("Primary")
        self._restore_button.clicked.connect(self._restore_selected)
        refresh_button = QPushButton("刷新")
        refresh_button.clicked.connect(self.refresh)
        close_button = QPushButton("关闭")
        close_button.clicked.connect(self.accept)
        buttons.addWidget(self._restore_button)
        buttons.addWidget(refresh_button)
        buttons.addStretch(1)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)
        self.refresh()

    def refresh(self) -> None:
        self._entries = list_trash()
        self._table.setRowCount(len(self._entries))
        for row, entry in enumerate(self._entries):
            for column, text in enumerate((entry.name, entry.original, entry.deleted_at)):
                cell = QTableWidgetItem(text)
                cell.setToolTip(text)
                self._table.setItem(row, column, cell)
        if self._entries:
            self._table.selectRow(0)
            self._status.setText(f"共 {len(self._entries)} 个文件；不会自动清空，也不会永久删除。")
        else:
            self._status.setText("回收站是空的。")
        self._update_state()

    def _update_state(self) -> None:
        self._restore_button.setEnabled(0 <= self._table.currentRow() < len(self._entries))

    def _restore_selected(self) -> None:
        row = self._table.currentRow()
        if not 0 <= row < len(self._entries):
            return
        entry = self._entries[row]
        answer = QMessageBox.question(
            self,
            "确认放回文件",
            f"把「{entry.name}」放回：\n{entry.original}\n\n如果原位置已有同名文件，会保留两边，绝不覆盖。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        restored, reason = restore_from_trash(entry)
        if not restored:
            QMessageBox.warning(self, "没有放回", reason)
            return
        self.restored.emit()
        self.refresh()
        if reason:
            QMessageBox.warning(self, "文件已放回，但清单未更新", reason)
        self._status.setText(f"已放回：{entry.name}")
