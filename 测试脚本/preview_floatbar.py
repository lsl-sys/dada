# -*- coding: utf-8 -*-
# 浮窗外观预览：造数据 → 真实弹窗截图到 sandbox\ → 自动退出。
# 运行：D:\anaconda3\python.exe 测试脚本\preview_floatbar.py
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

from src.app import qt_env  # noqa: F401  ICU 预载必须先于 PyQt6
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from src.app.gui import PIXEL_QSS
from src.app.floatbar import FloatBar


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(PIXEL_QSS)  # 与真实入口一致，右键菜单风格也一起验
    bar = FloatBar()
    bar.set_stats(1733, [257, 154, 62, 236, 118, 205, 1733])
    bar.move(200, 200)
    bar.show()

    def snap():
        path = os.path.join(_ROOT, 'sandbox', 'floatbar.png')
        bar.grab().save(path)
        print('saved', path)
        app.quit()

    QTimer.singleShot(600, snap)
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
