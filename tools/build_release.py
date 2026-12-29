"""一键构建 Windows 绿色免安装版、签名并生成精简离线 ZIP。"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
PACKAGE_NAME = "拾整FileTidy"
RUNTIME_DIRECTORIES = {"data", "logs", ".trash"}
PACKAGE_DOCUMENTS = ("LICENSE", "THIRD_PARTY_NOTICES.txt")
SIGN_SCRIPT = ROOT / "tools" / "sign_release.ps1"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_runtime_file(relative: Path) -> bool:
    return bool(relative.parts and relative.parts[0] in RUNTIME_DIRECTORIES)


def write_version_info(version: str) -> None:
    """把 pyproject 版本同步到 Windows EXE 版本资源，避免产物与文件名不一致。"""
    numbers = [int(part) for part in version.split(".") if part.isdigit()]
    numbers = (numbers + [0, 0, 0, 0])[:4]
    version_tuple = ", ".join(str(number) for number in numbers)
    content = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({version_tuple}),
    prodvers=({version_tuple}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '080404b0',
        [
          StringStruct('CompanyName', '拾整 FileTidy 项目'),
          StringStruct('FileDescription', '拾整 FileTidy 本地文件整理工具'),
          StringStruct('FileVersion', '{version}.0'),
          StringStruct('InternalName', 'FileTidy'),
          StringStruct('LegalCopyright', 'Copyright (C) 2026 拾整 FileTidy 项目作者。保留所有权利。'),
          StringStruct('OriginalFilename', '{PACKAGE_NAME}.exe'),
          StringStruct('ProductName', '拾整 FileTidy'),
          StringStruct('ProductVersion', '{version}.0')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"""
    (ROOT / "version_info.txt").write_text(content, encoding="utf-8")


def sign_executable(executable: Path) -> None:
    """生成或复用自签名证书，对 EXE 签名并导出公钥证书。"""
    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SIGN_SCRIPT),
            "-ExePath",
            str(executable),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.stdout:
        print(result.stdout.strip())
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"代码签名失败：{message}")


def copy_package_documents(package_dir: Path) -> None:
    for name in PACKAGE_DOCUMENTS:
        shutil.copy2(ROOT / name, package_dir / name)
    shutil.copytree(ROOT / "LICENSES", package_dir / "LICENSES", dirs_exist_ok=True)


def main() -> int:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        version = tomllib.load(handle)["project"]["version"]
    write_version_info(version)
    spec = ROOT / "拾整FileTidy.spec"
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment.pop("PYTHONHOME", None)
    environment["PYTHONNOUSERSITE"] = "1"
    command = [
        sys.executable,
        "-s",
        "-E",
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--log-level",
        "INFO",
        str(spec),
    ]

    if "--package-only" not in sys.argv:
        subprocess.run(command, cwd=ROOT, env=environment, check=True)

    package_dir = DIST / PACKAGE_NAME
    executable = package_dir / f"{PACKAGE_NAME}.exe"
    if not executable.is_file():
        raise FileNotFoundError(f"打包未生成：{executable}")

    if "--skip-sign" not in sys.argv:
        sign_executable(executable)
    copy_package_documents(package_dir)

    guide = f"""拾整 FileTidy {version} - Windows x64 绿色离线版

使用方法：
1. 先把压缩包完整解压到一个可写文件夹，例如桌面。
2. 保留“{PACKAGE_NAME}”文件夹里的全部文件，双击其中的“{PACKAGE_NAME}.exe”。
3. 无需安装 Python、无需联网、无需账号；每次启动无需重新解压。
4. 选择文件夹，设置规则，先预览，再确认；默认只处理第一层文件。
5. 如需处理子文件夹，请主动勾选“包含所有子文件夹”。
6. 软件回收站支持重启后恢复；撤销上一次操作仅在本次运行中有效。

许可与签名：
· 本软件按“免费个人非商业使用”授权，完整条款见 LICENSE。
· 第三方组件与开源许可证见 THIRD_PARTY_NOTICES.txt 和 LICENSES 目录。
· EXE 使用本机自签名证书签名，仅用于校验文件完整性和签名者名称。
· 该证书未经公共证书颁发机构认证，Windows 默认不信任；如自行核对哈希后
  愿意信任发布者，可查看“签名信息.txt”并安装随包公钥证书。
· SHA256 以“签名信息.txt”记录为准，请勿使用来源不明的修改版。

个性化设置、日志和回收站保存在程序同目录的 data、logs 和 .trash 中。
请从可写目录运行，不要只复制 EXE 或直接在 ZIP 预览窗口中运行。
本程序不会上传文件，也不会永久删除您移入软件回收站的文件。
"""
    (package_dir / "使用说明.txt").write_text(guide, encoding="utf-8-sig")
    archive = DIST / f"拾整FileTidy_{version}_Windows_x64_离线版.zip"
    packaged_files = [
        path
        for path in package_dir.rglob("*")
        if path.is_file() and not is_runtime_file(path.relative_to(package_dir))
    ]
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        for path in packaged_files:
            relative = path.relative_to(package_dir).as_posix()
            package.write(path, arcname=f"{PACKAGE_NAME}/{relative}")

    unpacked_size = sum(path.stat().st_size for path in packaged_files)
    zip_hash = file_sha256(archive)
    checksum_file = archive.with_name(archive.name + ".sha256")
    checksum_file.write_text(f"{zip_hash} *{archive.name}\n", encoding="utf-8")
    print(f"主程序：{executable}")
    print(f"主程序大小：{executable.stat().st_size / 1024 / 1024:.2f} MB")
    print(f"解压后总大小：{unpacked_size / 1024 / 1024:.2f} MB")
    print(f"离线包：{archive}")
    print(f"离线包大小：{archive.stat().st_size / 1024 / 1024:.2f} MB")
    print(f"文件数量：{len(packaged_files)}")
    print(f"ZIP SHA256：{zip_hash}")
    print(f"校验文件：{checksum_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())