@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "dist\拾整FileTidy\拾整FileTidy.exe" (
    start "" "dist\拾整FileTidy\拾整FileTidy.exe"
) else if exist "dist\拾整FileTidy.exe" (
    start "" "dist\拾整FileTidy.exe"
) else (
    echo.
    echo   找不到程序文件 dist\拾整FileTidy\拾整FileTidy.exe
    echo   请先运行 python tools\build_release.py 生成绿色离线版。
    echo.
    pause
)
