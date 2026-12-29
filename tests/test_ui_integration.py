"""界面与核心逻辑的端到端集成测试（无头模式，不需要真实显示器）。"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6", reason="未安装 PySide6 时跳过界面测试")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from core.models import PlanStatus  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app
    app.quit()


@pytest.fixture
def no_dialogs(monkeypatch):
    """自动确认所有问答框，抑制结果提示框。"""
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args, **kwargs: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args, **kwargs: None)


def _wait_for_worker(qapp, window, timeout=8000):
    worker = window._worker
    assert worker is not None
    assert worker.wait(timeout), "后台线程未在规定时间内完成"
    qapp.processEvents()


def test_ui_preview_execute_and_undo(tmp_path, qapp, no_dialogs):
    from ui.main_window import MainWindow

    folder = tmp_path / "资料"
    folder.mkdir()
    source = folder / "报告.txt"
    source.write_bytes(b"content")

    window = MainWindow()
    window._folder = folder
    window._load_files()

    # 设置重命名规则并预览
    window._prefix_edit.setText("新_")
    window._show_preview()
    assert window._table.rowCount() == 1
    assert window._table.item(0, 1).text() == "新_报告.txt"
    assert window._table.item(0, 2).text() == "可以整理"
    assert window._preview is not None
    assert window._preview.items[0].status == PlanStatus.READY

    # 确认执行
    window._confirm()
    _wait_for_worker(qapp, window)
    target = folder / "新_报告.txt"
    assert target.exists()
    assert target.read_bytes() == b"content"
    assert not source.exists()
    assert window._undo_button.isEnabled()

    # 撤销
    window._undo()
    _wait_for_worker(qapp, window)
    assert source.exists()
    assert source.read_bytes() == b"content"
    assert not target.exists()
    assert not window._undo_button.isEnabled()
    window.close()


def test_ui_blocks_conflicted_preview(tmp_path, qapp, no_dialogs):
    from ui.main_window import MainWindow

    folder = tmp_path / "资料"
    folder.mkdir()
    (folder / "x.txt").write_bytes(b"x")
    (folder / "y.txt").write_bytes(b"y")

    window = MainWindow()
    window._folder = folder
    window._load_files()
    # 把 x.txt 改成 y.txt，目标已存在 -> 冲突
    window._find_edit.setText("x")
    window._replace_edit.setText("y")
    window._show_preview()

    assert window._preview is not None
    assert window._preview.has_blockers
    assert window._table.item(0, 2).text() == "有冲突"
    assert (folder / "x.txt").exists()
    assert (folder / "y.txt").exists()
    window.close()


def test_ui_cancel_clears_preview(tmp_path, qapp, no_dialogs):
    from ui.main_window import MainWindow

    folder = tmp_path / "资料"
    folder.mkdir()
    (folder / "报告.txt").write_bytes(b"content")

    window = MainWindow()
    window._folder = folder
    window._load_files()
    window._prefix_edit.setText("新_")
    window._show_preview()
    assert window._table.rowCount() == 1

    window._cancel()
    assert window._table.rowCount() == 0
    assert window._preview is None
    assert (folder / "报告.txt").exists()
    window.close()


def test_ui_create_folders_and_files_then_undo(tmp_path, qapp, no_dialogs):
    """第三个标签页：自定义生成目录与文件，然后撤销。"""
    from ui.main_window import MainWindow

    folder = tmp_path / "资料"
    folder.mkdir()

    window = MainWindow()
    window._folder = folder
    window._load_files()
    window._tabs.setCurrentIndex(2)
    window._folder_text.setPlainText("项目/需求\n项目/设计")
    window._target_folder_combo.setCurrentText("项目/需求")
    window._name_template_edit.setText("任务_{编号}")
    window._create_count_spin.setValue(2)
    window._extension_edit.setText(".docx")

    window._show_preview()
    assert window._preview is not None
    assert window._table.horizontalHeaderItem(0).text() == "要创建的项目"
    assert window._table.rowCount() == 5  # 项目、项目/需求、项目/设计 + 2 个文件

    window._confirm()
    _wait_for_worker(qapp, window)
    assert (folder / "项目" / "设计").is_dir()
    assert (folder / "项目" / "需求" / "任务_001.docx").exists()
    assert (folder / "项目" / "需求" / "任务_002.docx").exists()
    assert window._undo_button.isEnabled()

    window._undo()
    _wait_for_worker(qapp, window)
    assert not (folder / "项目").exists()
    assert not window._undo_button.isEnabled()
    window.close()


def test_ui_shows_subfolder_hint(tmp_path, qapp, no_dialogs):
    from ui.main_window import MainWindow

    folder = tmp_path / "资料"
    folder.mkdir()
    (folder / "子文件夹").mkdir()
    (folder / "报告.txt").write_bytes(b"content")

    window = MainWindow()
    window._folder = folder
    window._load_files()
    assert "子文件夹（不会处理）" in window._status_label.text()
    window.close()


def test_cancel_button_has_explicit_label(qapp, no_dialogs):
    from ui.main_window import MainWindow

    window = MainWindow()
    assert window._cancel_button.text() == "清空预览"
    assert window._cancel_button.toolTip()
    assert window._undo_button.toolTip()
    window.close()

def test_recursive_option_updates_scan_and_rename_preview(tmp_path, qapp, no_dialogs):
    from ui.main_window import MainWindow

    folder = tmp_path / "资料"
    (folder / "子目录").mkdir(parents=True)
    (folder / "根文件.txt").write_bytes(b"root")
    (folder / "子目录" / "嵌套.txt").write_bytes(b"nested")
    window = MainWindow()
    window._set_folder(folder)
    assert len(window._files) == 1

    window._recursive_check.setChecked(True)
    assert len(window._files) == 2
    assert "已包含所有子文件夹" in window._status_label.text()
    window._prefix_edit.setText("新_")
    window._show_preview()
    mapping = {item.source_name: item.target_name for item in window._preview.items}
    assert mapping == {
        "根文件.txt": "新_根文件.txt",
        "子目录\\嵌套.txt": "子目录\\新_嵌套.txt",
    }
    window._recursive_check.setChecked(False)
    assert len(window._files) == 1
    assert window._preview is None
    window.close()


def test_settings_restore_recursive_tab_and_real_empty_extension(tmp_path, qapp, no_dialogs):
    from ui.main_window import MainWindow

    window = MainWindow()
    window._recursive_check.setChecked(True)
    window._tabs.setCurrentIndex(2)
    last = window._extension_edit.count() - 1
    window._extension_edit.setCurrentIndex(last)
    assert window._current_extension() == ""
    assert window._save_settings() == ""
    window.close()

    restored = MainWindow()
    assert restored._recursive_check.isChecked() is True
    assert restored._tabs.currentIndex() == 2
    assert restored._current_extension() == ""
    restored.close()


def test_trash_dialog_restores_persisted_entry(tmp_path, qapp, no_dialogs, monkeypatch):
    import core.trash as trash
    from ui.widgets import TrashBinDialog

    monkeypatch.setattr(trash, "TRASH_DIR", tmp_path / "回收站")
    monkeypatch.setattr(trash, "MANIFEST_FILE", tmp_path / "回收站" / "清单.json")
    original = tmp_path / "重要.txt"
    original.write_bytes(b"important")
    entry, error = trash.move_to_trash(original)
    assert error == "" and entry is not None

    dialog = TrashBinDialog()
    events = []
    dialog.restored.connect(lambda: events.append("restored"))
    assert dialog._table.rowCount() == 1
    assert dialog._table.item(0, 0).text() == "重要.txt"
    dialog._restore_selected()

    assert original.read_bytes() == b"important"
    assert trash.list_trash() == []
    assert events == ["restored"]
    assert dialog._table.rowCount() == 0
    assert "已放回" in dialog._status.text()
    dialog.close()


def test_primary_actions_stay_visible_at_minimum_window(qapp, no_dialogs):
    from ui.main_window import MainWindow

    window = MainWindow()
    window.resize(760, 560)
    window.show()
    qapp.processEvents()

    container = window.centralWidget()
    for button in (window._preview_button, window._confirm_button):
        assert button.isVisible()
        geometry = button.geometry()
        assert geometry.left() >= 0
        assert geometry.top() >= 0
        assert geometry.right() < container.width()
        assert geometry.bottom() < container.height()
    window.close()
