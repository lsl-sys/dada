# -*- coding: utf-8 -*-
# 隐藏状态预览：主窗口 hide（模拟 --minimized / 关窗进托盘），
# 截屏幕右下角真实画面（浮窗落点）+ 导出托盘图标大图，存 sandbox\。
# 运行：D:\anaconda3\python.exe 测试脚本\preview_hidden.py
import os
import random
import sys
from datetime import datetime, timedelta

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

from src.app import qt_env  # noqa: F401  ICU 预载必须先于 PyQt6
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import Qt
from PyQt6.QtWidgets import QApplication

from src.app.gui import MainWindow, PIXEL_QSS, make_tray_icon
from src.driver.storage import Storage
from src.service.counter import CounterService

SANDBOX = os.path.join(_ROOT, 'sandbox')
DB = os.path.join(SANDBOX, 'smoke_gui.db')


class _NullHook:
    def drain(self):
        return []

    def stop(self):
        pass


def seed(counter):
    random.seed(7)
    vks = [65, 83, 68, 70, 74, 75, 76, 32, 13, 8, 0xA0, 0xBB, 0xBD,
           0x30, 0x31, 0x32, 0x25, 0x27, 0x26, 0x28]
    today = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
    ev = []
    for ago in range(7, -1, -1):
        day = today - timedelta(days=ago)
        n = random.randint(50, 300) + (1500 if ago == 0 else 0)
        base = day.timestamp()
        for i in range(n):
            ev.append((base + i, random.choice(vks)))
    counter.ingest(ev)


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(PIXEL_QSS)
    if os.path.exists(DB):
        os.remove(DB)
    storage = Storage(DB)
    counter = CounterService(storage)
    seed(counter)

    win = MainWindow(storage, counter, _NullHook())
    win.floatbar.show()
    win.hide()  # 隐藏状态：主窗不在，只剩浮窗

    def snap():
        # 全屏抓取后缩图保存，定位浮窗实际位置（排查右下角小区域没抓到的问题）
        screen = QApplication.primaryScreen()
        g = screen.geometry()
        print('screen geometry:', g, 'available:', screen.availableGeometry())
        print('floatbar geometry:', win.floatbar.geometry(),
              'visible:', win.floatbar.isVisible())
        pm = screen.grabWindow(0)
        print('grab size:', pm.size())
        pm = pm.scaledToWidth(1500, Qt.SmoothTransformation)
        p1 = os.path.join(SANDBOX, 'hidden_full.png')
        pm.save(p1)
        print('saved', p1)
        # 2) 托盘图标放大图（托盘里看到的就是这个"哒"）
        icon_pm = make_tray_icon().pixmap(64, 64).scaled(
            128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p2 = os.path.join(SANDBOX, 'tray_icon.png')
        icon_pm.save(p2)
        print('saved', p2)
        win._timer.stop()
        app.quit()

    QTimer.singleShot(800, snap)
    rc = app.exec()
    storage.close()
    return rc


if __name__ == '__main__':
    sys.exit(main())
