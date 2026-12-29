"""首次体验与新冲突处理流程的界面集成测试（无头模式）。"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6", reason="未安装 PySide6 时跳过界面测试")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app
    app.quit()


@pytest.fixture
def no_dialogs(monkeypatch):
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: None)


def test_guide_can_open_sample_folder(tmp_path, qapp, no_dialogs, monkeypatch):
    import core.paths
    import core.samples as samples
    from ui.main_window import MainWindow

    monkeypatch.setattr(core.paths, "is_first_run", lambda: True)
    monkeypatch.setattr(core.paths, "mark_first_run_done", lambda: None)
    monkeypatch.setattr(samples, "DATA_DIR", tmp_path / "软件数据")
    window = MainWindow()
    assert not window._guide_body.isHidden()
    assert window._guide_toggle.text() == "收起"

    window._open_sample()
    assert window._folder is not None
    assert window._folder.name == samples.SAMPLE_FOLDER_NAME
    assert window._table.rowCount() == 0
    assert len(window._files) >= len(samples.SAMPLE_FILES)
    assert "示例文件夹" in window._status_label.text()

    window._guide_toggle.click()
    assert window._guide_body.isHidden()
    assert window._guide_toggle.text() == "展开"
    window.close()


def test_quick_folder_buttons_select_folder(tmp_path, qapp, no_dialogs, monkeypatch):
    from ui.main_window import MainWindow

    calls = []
    monkeypatch.setattr(MainWindow, "_set_folder", lambda self, p: calls.append(str(p)))
    window = MainWindow()
    desktop = window.findChildren(type(window._choose_button))
    labels = [button.text() for button in desktop]
    assert "桌面" in labels and "文档" in labels and "下载" in labels
    for button in desktop:
        if button.text() in ("桌面", "文档", "下载"):
            button.click()
    assert len(calls) == 3
    window.close()


def test_conflict_bar_can_trash_and_undo(tmp_path, qapp, no_dialogs, monkeypatch):
    import core.trash as trash
    from ui.main_window import MainWindow

    monkeypatch.setattr(trash, "TRASH_DIR", tmp_path / "软件回收站")
    monkeypatch.setattr(trash, "MANIFEST_FILE", tmp_path / "软件回收站" / "清单.json")

    folder = tmp_path / "资料"
    folder.mkdir()
    (folder / "x.txt").write_text("要移走的内容", encoding="utf-8")
    (folder / "y.txt").write_text("要保留的内容", encoding="utf-8")

    window = MainWindow()
    window._folder = folder
    window._load_files()
    window._find_edit.setText("x")
    window._replace_edit.setText("y")
    window._show_preview()

    assert not window._conflict_bar.isHidden()
    assert window._table.rowCount() == 2
    window._table.selectRow(0)
    assert window._view_button.isEnabled()

    window._trash_selected()
    assert not (folder / "x.txt").exists()
    assert (folder / "y.txt").read_text(encoding="utf-8") == "要保留的内容"
    assert window._undo_button.isEnabled()

    window._undo()
    assert (folder / "x.txt").read_text(encoding="utf-8") == "要移走的内容"
    assert not window._undo_button.isEnabled()
    window.close()


def test_conflict_can_be_fixed_by_renaming(tmp_path, qapp, no_dialogs, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    from ui.main_window import MainWindow

    folder = tmp_path / "资料"
    folder.mkdir()
    (folder / "x.txt").write_text("x", encoding="utf-8")
    (folder / "y.txt").write_text("y", encoding="utf-8")

    window = MainWindow()
    window._folder = folder
    window._load_files()
    window._find_edit.setText("x")
    window._replace_edit.setText("y")
    window._show_preview()
    window._table.selectRow(0)

    monkeypatch.setattr(
        QInputDialog, "getText", lambda *a, **k: ("修复后的名字.txt", True)
    )
    window._fix_selected_name()

    assert not window._preview.has_blockers
    assert any(
        item.target_name == "修复后的名字.txt" for item in window._preview.items
    )
    assert window._conflict_bar.isHidden()
    window.close()


def test_create_tab_preset_fills_form(tmp_path, qapp, no_dialogs):
    from ui.main_window import MainWindow

    window = MainWindow()
    window._folder = tmp_path
    window._load_files()
    window._tabs.setCurrentIndex(2)

    window._preset_combo.setCurrentText("课程学习")
    assert "课程/课件" in window._folder_text.toPlainText()
    assert window._name_template_edit.currentText() == "笔记_{编号}"
    assert window._extension_edit.currentText() == ".md"
    assert window._target_folder_combo.currentText() == "课程/笔记"

    window._show_preview()
    assert not window._preview.has_blockers
    assert any(item.display == "课程/课件" for item in window._preview.items)
    window.close()


def test_file_content_dialog_shows_readonly_text(tmp_path, qapp, no_dialogs):
    from PySide6.QtWidgets import QPlainTextEdit
    from ui.widgets import FileContentDialog

    path = tmp_path / "示例.txt"
    path.write_text("这个文件里写了什么", encoding="utf-8")
    dialog = FileContentDialog(path)
    viewer = dialog.findChild(QPlainTextEdit, "ContentViewer")
    assert viewer is not None
    assert "这个文件里写了什么" in viewer.toPlainText()
    assert viewer.isReadOnly()
    dialog.close()
