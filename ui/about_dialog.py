"""「关于与隐私」说明窗口。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.constants import APP_DESCRIPTION, APP_NAME, APP_VERSION, PRIVACY_TEXT
from core.legal import EULA_TEXT, EULA_TITLE, THIRD_PARTY_TEXT, THIRD_PARTY_TITLE


class TermsDialog(QDialog):
    """展示最终用户条款与第三方组件许可。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("许可与条款")
        self.resize(720, 540)
        self.setMinimumSize(520, 360)
        self.setModal(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        tabs = QTabWidget()
        for title, text in ((EULA_TITLE, EULA_TEXT), (THIRD_PARTY_TITLE, THIRD_PARTY_TEXT)):
            viewer = QPlainTextEdit()
            viewer.setReadOnly(True)
            viewer.setPlainText(text)
            tabs.addTab(viewer, title)
        layout.addWidget(tabs, stretch=1)
        close_button = QPushButton("关闭")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignRight)


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("关于与隐私")
        self.resize(520, 460)
        self.setMinimumWidth(420)
        self.setModal(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(12)

        # 内容放进滚动区，小屏幕也能看全
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(6, 6, 12, 6)
        layout.setSpacing(12)

        title = QLabel(f"{APP_NAME}　版本 {APP_VERSION}")
        title.setObjectName("Title")
        layout.addWidget(title)

        description = QLabel(APP_DESCRIPTION)
        description.setWordWrap(True)
        layout.addWidget(description)

        privacy = QLabel(PRIVACY_TEXT)
        privacy.setWordWrap(True)
        privacy.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(privacy)
        layout.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll, stretch=1)

        button_row = QHBoxLayout()
        terms_button = QPushButton("许可与条款")
        terms_button.clicked.connect(lambda: TermsDialog(self).exec())
        button_row.addWidget(terms_button)
        button_row.addStretch(1)
        close_button = QPushButton("我知道了")
        close_button.clicked.connect(self.accept)
        button_row.addWidget(close_button)
        outer.addLayout(button_row)
