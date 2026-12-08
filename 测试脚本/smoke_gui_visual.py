# -*- coding: utf-8 -*-
# 真实窗口可视化冒烟：真平台（非 offscreen）弹窗 → 逐页签截图到 sandbox\ → 自动退出。
# 种子数据写入 sandbox\smoke_gui.db，不碰 data\ 真实库。
#
# 运行：D:\anaconda3\python.exe 测试脚本\smoke_gui_visual.py
import os
import random
import sys
from datetime import datetime, timedelta

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

from src.app import qt_env  # noqa: F401  ICU 预载必须先于 PyQt6
from PyQt6.QtCore import QTimer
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
    """造 30 天假数据：今天重、越早越轻，让四个视图都有内容。"""
    from src.driver.kbd_hook import (VK_MOUSE_L, VK_MOUSE_R, VK_MOUSE_M,
                                     VK_MOUSE_WHEEL)
    random.seed(7)
    vks = [65, 83, 68, 70, 74, 75, 76, 32, 13, 8, 0xA0, 0xBB, 0xBD,
           0x30, 0x31, 0x32, 0x25, 0x27, 0x26, 0x28]
    mouse_plan = [  # 鼠标四项各自的日量级（左键最多）
        (VK_MOUSE_L, 180, 520), (VK_MOUSE_R, 30, 140),
        (VK_MOUSE_M, 4, 26), (VK_MOUSE_WHEEL, 90, 420),
    ]
    today = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
    ev = []
    for ago in range(30, -1, -1):
        day = today - timedelta(days=ago)
        n = random.randint(50, 300) + (1500 if ago == 0 else 0)
        base = day.timestamp()
        for i in range(n):
            ev.append((base + i, random.choice(vks)))
        for vk, lo, hi in mouse_plan:
            m = random.randint(lo, hi) + (600 if ago == 0 and vk == VK_MOUSE_L else 0)
            for i in range(m):
                ev.append((base + 3600 + i, vk))
    counter.ingest(ev)


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(PIXEL_QSS)  # 与真实入口一致，连 QSS 一起验
    os.makedirs(SANDBOX, exist_ok=True)
    if os.path.exists(DB):
        os.remove(DB)
    storage = Storage(DB)
    counter = CounterService(storage)
    seed(counter)

    win = MainWindow(storage, counter, _NullHook())
    win.resize(1000, 600)
    win.setWindowIcon(make_tray_icon())
    win.show()

    state = {'tab': 0}

    def snap():
        tab = state['tab']
        win.tabs.setCurrentIndex(tab)
        win.refresh_views()
        path = os.path.join(SANDBOX, f'gui_tab{tab}.png')
        win.grab().save(path)
        print('saved', path)
        state['tab'] += 1
        if state['tab'] >= win.tabs.count():
            # 加验配色切换：换"樱花粉"再截热力图与趋势页
            win.theme_combo.setCurrentText('樱花粉')
            win.tabs.setCurrentIndex(0)
            win.refresh_views()
            win.grab().save(os.path.join(SANDBOX, 'gui_theme_pink_heat.png'))
            win.tabs.setCurrentIndex(1)
            win.refresh_views()
            win.grab().save(os.path.join(SANDBOX, 'gui_theme_pink_trend.png'))
            print('saved theme shots')
            win._timer.stop()
            app.quit()
        else:
            QTimer.singleShot(400, snap)

    QTimer.singleShot(600, snap)
    rc = app.exec()
    storage.close()
    return rc


if __name__ == '__main__':
    sys.exit(main())
