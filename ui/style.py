"""界面样式：现代、清爽、层次清晰的浅色主题。

设计原则：主色稳重不刺眼，卡片留白充足，重要按钮突出，状态色语义明确。
"""

from __future__ import annotations

APP_STYLE = """
QWidget {
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 13px;
    color: #33475B;
}
QLabel { background: transparent; }
QMainWindow { background-color: #F3F6FA; }
QScrollArea { background-color: #F3F6FA; }

/* ---------- 卡片 ---------- */
QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #E1E8F0;
    border-radius: 12px;
}
QFrame#Tip {
    background-color: #EBF5FD;
    border: 1px solid #CFE4F5;
    border-radius: 10px;
}
QFrame#Hero {
    background-color: #FFFFFF;
    border: 1px solid #E1E8F0;
    border-radius: 12px;
}
QFrame#Guide {
    background-color: #F0F8FF;
    border: 1px solid #CFE4F5;
    border-radius: 10px;
}
QFrame#ConflictBar {
    background-color: #FFF4F1;
    border: 1px solid #F3CFC7;
    border-radius: 9px;
}

/* ---------- 文字层级 ---------- */
QLabel#Title { font-size: 22px; font-weight: 700; color: #17324D; }
QLabel#Subtitle { font-size: 12px; color: #7A8B9C; }
QLabel#SectionTitle { font-size: 14px; font-weight: 700; color: #1D4E79; }
QLabel#TipText { color: #2F6FA8; }
QLabel#Hint { color: #7A8B9C; font-size: 12px; }
QLabel#StepBadge {
    font-size: 13px; font-weight: 700; color: #FFFFFF;
    background-color: #2F6FA8; border-radius: 11px;
    min-width: 22px; max-width: 22px; min-height: 22px; max-height: 22px;
    qproperty-alignment: AlignCenter;
}
QLabel#VersionBadge {
    font-size: 11px; color: #2F6FA8; background-color: #EAF3FB;
    border: 1px solid #CFE4F5; border-radius: 9px; padding: 2px 8px;
}

/* ---------- 按钮 ---------- */
QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #CBD8E5;
    border-radius: 7px;
    padding: 7px 15px;
    color: #33475B;
    min-height: 19px;
}
QPushButton:hover { background-color: #F0F6FC; border-color: #8FB7D9; color: #1D4E79; }
QPushButton:pressed { background-color: #E3EFF9; }
QPushButton:disabled { background-color: #F3F6F9; color: #AAB6C2; border-color: #E4EAF0; }
QPushButton#Primary {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3B83C4, stop:1 #2A6397);
    border: 1px solid #255A8A;
    color: #FFFFFF;
    font-weight: 700;
    padding: 9px 20px;
}
QPushButton#Primary:hover {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #4490D3, stop:1 #2F6FA8);
}
QPushButton#Primary:pressed { background: #255A8A; }
QPushButton#Primary:disabled {
    background: #B9C9D7; border-color: #AEBECC; color: #FFFFFF;
}
QPushButton#Quiet {
    background-color: transparent;
    border: 1px solid transparent;
    color: #2F6FA8;
    padding: 5px 10px;
    font-weight: 600;
}
QPushButton#Quiet:hover { background-color: #E3F0FB; border-color: #CFE4F5; }

/* ---------- 输入控件 ---------- */
QLineEdit, QSpinBox, QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD8E5;
    border-radius: 7px;
    padding: 6px 10px;
    min-height: 21px;
    selection-background-color: #C7E0F5;
}
QLineEdit:hover, QSpinBox:hover, QComboBox:hover { border-color: #9FBED8; }
QLineEdit:read-only { background-color: #F7FAFC; color: #4A5D6E; }
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {
    border-color: #4A90CC;
}
QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD8E5;
    border-radius: 7px;
    padding: 8px 10px;
}
QComboBox::drop-down { border: none; width: 22px; }
QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #6B8299;
    margin-right: 8px;
}

/* ---------- 标签页 ---------- */
QTabWidget::pane {
    border: 1px solid #E1E8F0;
    border-radius: 9px;
    background-color: #FAFCFE;
    top: -1px;
}
QTabBar::tab {
    background-color: #EDF2F7;
    border: 1px solid #E1E8F0;
    padding: 9px 20px;
    color: #5A6C7D;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    margin-right: 2px;
}
QTabBar::tab:hover { background-color: #E4EEF7; color: #1D4E79; }
QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #2F6FA8;
    font-weight: 700;
    border-bottom-color: #FFFFFF;
}

/* ---------- 表格 ---------- */
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FBFE;
    border: 1px solid #E1E8F0;
    border-radius: 9px;
    gridline-color: #EEF3F8;
    selection-background-color: #DCEAF6;
    selection-color: #17324D;
}
QHeaderView::section {
    background-color: #F0F5FA;
    color: #3C556C;
    border: none;
    border-bottom: 1px solid #DCE6EF;
    padding: 9px 10px;
    font-weight: 700;
}
QTableWidget::item { padding: 6px 8px; }
QTableWidget::item:selected { padding: 6px 8px; }

/* ---------- 进度与状态 ---------- */
QProgressBar {
    border: 1px solid #DCE6EF;
    border-radius: 7px;
    background-color: #EDF2F7;
    text-align: center;
    min-height: 19px;
    color: #33475B;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #3B83C4, stop:1 #2FA36B);
    border-radius: 6px;
}
QLabel#StatusOk { color: #2E7D32; font-weight: 600; }
QLabel#StatusWarn { color: #B23A2B; font-weight: 600; }
QLabel#ConflictText { color: #A4392A; font-weight: 600; }
QLabel#GuideStep { color: #4A5D6E; }
QPlainTextEdit#ContentViewer {
    font-family: Consolas, "Microsoft YaHei UI", monospace;
    font-size: 12px;
}
QPushButton#Danger {
    background-color: #FFFFFF;
    border: 1px solid #E0B3AA;
    color: #A4392A;
}
QPushButton#Danger:hover { background-color: #FDEDEA; border-color: #C98070; }

QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border: 1px solid #CBD8E5;
    border-radius: 4px;
    background-color: #FFFFFF;
}
QCheckBox::indicator:checked {
    background-color: #2F6FA8;
    border-color: #2F6FA8;
}
QCheckBox::indicator:hover { border-color: #8FB7D9; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical {
    background: #C9D7E4; border-radius: 5px; min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: #A9C1D6; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #C9D7E4; border-radius: 5px; min-width: 30px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
"""
