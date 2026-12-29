"""新体验能力的单元测试：内容查看、软件回收站、冲突改名覆盖、生成预设。"""

from __future__ import annotations

from pathlib import Path

from core.constants import CREATE_PRESETS, CREATE_PRESET_ORDER
from core.content import inspect_file
from core.create import CreateRule, build_create_preview, parse_folder_lines
from core.rename import RenameRule, build_rename_preview, check_rename_override
from core.scanner import scan_files
from core.trash import move_to_trash, restore_from_trash


def test_inspect_text_file_reads_chinese_content(folder):
    path = folder / "笔记.txt"
    path.write_text("中文内容可以正常查看\n第二行", encoding="utf-8")
    info = inspect_file(path)
    assert info.kind == "text"
    assert "中文内容" in info.text
    assert info.size > 0
    assert info.modified


def test_inspect_gbk_text_file(folder):
    path = folder / "旧文档.txt"
    path.write_bytes("中文内容".encode("gbk"))
    info = inspect_file(path)
    assert info.kind == "text"
    assert "中文内容" in info.text


def test_inspect_image_and_binary_and_missing(folder):
    image = folder / "照片.jpg"
    image.write_bytes(b"\xff\xd8\xff\xe0fake")
    binary = folder / "程序.exe"
    binary.write_bytes(bytes(range(64)))

    assert inspect_file(image).kind == "image"
    binary_info = inspect_file(binary)
    assert binary_info.kind == "binary"
    assert "00 01 02" in binary_info.hex_preview
    missing = inspect_file(folder / "不存在.txt")
    assert missing.kind == "error"
    assert "不存在" in missing.reason


def test_rename_override_applies_and_keeps_original_name(folder, make_file, scan):
    make_file("旧名.txt", b"content")
    files = scan()
    preview = build_rename_preview(
        folder, files, RenameRule(prefix="归档_"), {str(folder / "旧名.txt"): "新名.txt"}
    )
    assert preview.items[0].target_name == "新名.txt"
    assert preview.items[0].status.value == "ready"


def test_rename_override_rejects_illegal_name_and_conflict(folder, make_file, scan):
    first = make_file("a.txt", b"a")
    second = make_file("b.txt", b"b")
    files = scan()

    ok, reason = check_rename_override(folder, files, RenameRule(), {}, first, "合法.txt")
    assert ok is True and reason == ""

    ok, reason = check_rename_override(folder, files, RenameRule(), {}, first, "非法<名>.txt")
    assert ok is False and "不能使用的字符" in reason

    ok, reason = check_rename_override(
        folder, files, RenameRule(), {str(second): "目标.txt"}, first, "目标.txt"
    )
    assert ok is False and ("相同文件名" in reason or "冲突" in reason)


def test_trash_moves_and_restores_file(folder, make_file, monkeypatch, tmp_path):
    import core.trash as trash

    monkeypatch.setattr(trash, "TRASH_DIR", tmp_path / "软件回收站")
    monkeypatch.setattr(trash, "MANIFEST_FILE", tmp_path / "软件回收站" / "清单.json")

    path = make_file("重复文件.txt", "重要内容".encode("utf-8"))
    entry, error = trash.move_to_trash(path)
    assert error == ""
    assert entry is not None
    assert not path.exists()
    assert entry.stored_path.exists()
    assert len(trash.list_trash()) == 1

    restored, reason = trash.restore_from_trash(entry)
    assert restored is True and reason == ""
    assert path.read_bytes() == "重要内容".encode("utf-8")
    assert trash.list_trash() == []


def test_trash_restore_never_overwrites_existing_file(folder, make_file, monkeypatch, tmp_path):
    import core.trash as trash

    monkeypatch.setattr(trash, "TRASH_DIR", tmp_path / "软件回收站")
    monkeypatch.setattr(trash, "MANIFEST_FILE", tmp_path / "软件回收站" / "清单.json")

    path = make_file("同名.txt", "旧内容".encode("utf-8"))
    entry, error = trash.move_to_trash(path)
    assert error == ""
    # 用户后来在原来的位置放了一个新文件
    path.write_bytes("新内容".encode("utf-8"))
    restored, reason = trash.restore_from_trash(entry)
    assert restored is False
    assert "已有同名文件" in reason
    assert path.read_bytes() == "新内容".encode("utf-8")
    assert entry.stored_path.exists()


def test_trash_rejects_missing_file_and_folder(folder, monkeypatch, tmp_path):
    import core.trash as trash

    monkeypatch.setattr(trash, "TRASH_DIR", tmp_path / "软件回收站")
    monkeypatch.setattr(trash, "MANIFEST_FILE", tmp_path / "软件回收站" / "清单.json")

    entry, error = trash.move_to_trash(folder / "不存在.txt")
    assert entry is None and "不存在" in error
    sub = folder / "子文件夹"
    sub.mkdir()
    entry, error = trash.move_to_trash(sub)
    assert entry is None and "单个文件" in error


def test_all_create_presets_are_valid(folder, tmp_path):
    assert len(CREATE_PRESET_ORDER) >= 3
    for name in CREATE_PRESET_ORDER:
        preset = CREATE_PRESETS[name]
        paths, errors = parse_folder_lines(str(preset["folders"]))
        assert errors == [], f"预设 {name} 的文件夹路径不合法：{errors}"
        assert paths, f"预设 {name} 没有文件夹"
        rule = CreateRule(
            folder_text=str(preset["folders"]),
            target_folder=str(preset["target"]),
            name_template=str(preset["template"]),
            name_base=str(preset["base"]),
            count=int(preset["count"]),
            extension=str(preset["extension"]),
        )
        preview = build_create_preview(folder, rule)
        assert not preview.has_blockers, f"预设 {name} 预览有冲突：{preview.warnings}"


def test_sample_folder_is_reusable_and_does_not_overwrite(folder, monkeypatch, tmp_path):
    import core.samples as samples

    monkeypatch.setattr(samples, "DATA_DIR", tmp_path / "软件数据")
    path, error = samples.ensure_sample_folder()
    assert error == "" and path is not None
    first = path / "会议记录_初稿.txt"
    first.write_text("用户自己改过的内容", encoding="utf-8")
    again, error = samples.ensure_sample_folder()
    assert error == "" and again == path
    assert first.read_text(encoding="utf-8") == "用户自己改过的内容"
    assert len(scan_files(path)[0]) >= len(samples.SAMPLE_FILES)

def test_trash_manifest_failure_rolls_back_original(folder, make_file, monkeypatch, tmp_path):
    from unittest.mock import Mock

    import core.trash as trash

    monkeypatch.setattr(trash, "TRASH_DIR", tmp_path / "回收站")
    monkeypatch.setattr(trash, "MANIFEST_FILE", tmp_path / "回收站" / "清单.json")
    write_manifest = Mock(side_effect=PermissionError("目录只读"))
    monkeypatch.setattr(trash, "_write_manifest", write_manifest)
    original = make_file("不能丢.txt", b"valuable")

    entry, error = trash.move_to_trash(original)

    assert entry is None
    assert "已放回原位置" in error
    assert original.read_bytes() == b"valuable"
    write_manifest.assert_called_once()
    recorded = write_manifest.call_args.args[0]
    assert len(recorded) == 1
    assert recorded[0].original_path == original
    assert not recorded[0].stored_path.exists()
