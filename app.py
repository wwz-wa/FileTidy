"""拾整 FileTidy 程序入口。

全部在本机运行：不联网、不上传、不需要账号。
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from core.constants import APP_NAME
from core.logger import log_event


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(True)

    from ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    log_event("程序启动")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
