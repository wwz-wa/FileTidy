"""生成「拾整 FileTidy」应用图标（ICO 多尺寸 + PNG）。

图标为矢量绘制，风格与界面一致：蓝色圆角底 + 白色文件夹 + 整理线条 + 绿色对勾。
运行：python tools/make_icon.py
"""

from __future__ import annotations

import os
import struct
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QBuffer, QIODevice, QPointF, QRectF
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPen

OUT_DIR = Path(__file__).resolve().parent.parent / "assets"


def render(size: int) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256.0, size / 256.0)

    # 圆角渐变底
    grad = QLinearGradient(0, 0, 256, 256)
    grad.setColorAt(0.0, QColor("#4A9BDB"))
    grad.setColorAt(1.0, QColor("#1C5789"))
    p.setBrush(QBrush(grad))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(QRectF(10, 10, 236, 236), 54, 54)

    # 文件夹后片与标签
    p.setBrush(QColor("#D9EAF7"))
    p.drawRoundedRect(QRectF(46, 74, 164, 112), 14, 14)
    p.drawRoundedRect(QRectF(46, 62, 86, 32), 12, 12)

    # 文件夹前片
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(36, 100, 184, 104), 14, 14)

    # 整理好的两行文件
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#5B9BD5"), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(64, 134), QPointF(150, 134))
    p.setPen(QPen(QColor("#9CC8E8"), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(64, 160), QPointF(124, 160))

    # 完成对勾
    p.setPen(QPen(QColor("#2FA36B"), 13, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPolyline([QPointF(146, 178), QPointF(166, 198), QPointF(204, 150)])

    p.end()
    return img


def png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return data


def make_ico(images: dict[int, bytes]) -> bytes:
    sizes = sorted(images)
    out = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    offset = 6 + 16 * len(sizes)
    for size in sizes:
        dim = 0 if size >= 256 else size
        out += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(images[size]), offset)
        offset += len(images[size])
    for size in sizes:
        out += images[size]
    return bytes(out)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sizes = (16, 24, 32, 48, 64, 128, 256)
    pngs = {size: png_bytes(render(size)) for size in sizes}
    (OUT_DIR / "app_icon.ico").write_bytes(make_ico(pngs))
    (OUT_DIR / "app_icon.png").write_bytes(pngs[256])
    print("已生成：", OUT_DIR / "app_icon.ico", OUT_DIR / "app_icon.png")


if __name__ == "__main__":
    main()
