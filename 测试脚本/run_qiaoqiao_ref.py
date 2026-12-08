# -*- coding: utf-8 -*-
# 参考实现（敲敲原作）只读运行 + UI 截图脚本。
# 用途：用户要求看原作真实界面。不改其任何源码；数据落 sandbox\qiaoqiao-ref-data\，不碰其正式目录。
#
# 用法（三步）：
#   D:\anaconda3\python.exe 测试脚本\run_qiaoqiao_ref.py init   # 建开发库（含成就表结构）
#   D:\anaconda3\python.exe 测试脚本\run_qiaoqiao_ref.py seed   # 造 30 天演示数据
#   D:\anaconda3\python.exe 测试脚本\run_qiaoqiao_ref.py shoot  # 真跑其 UI 并截图到 sandbox\
import ctypes
import os
import sys

# Why：anaconda base 的 icuuc.dll 会劫持 Qt6Core 依赖（见工程记录 2026-12-07），预载修复。
ctypes.CDLL(r'D:\anaconda3\Lib\site-packages\PyQt6\Qt6\bin\icuuc.dll')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '工程管理', '参考资料', 'qiaoqiao-src')
DATA = os.path.join(ROOT, 'sandbox', 'qiaoqiao-ref-data')
SHOTS = os.path.join(ROOT, 'sandbox')
sys.path.insert(0, SRC)

MODE = sys.argv[1] if len(sys.argv) > 1 else 'shoot'


def do_init():
    from pathlib import Path
    from qiaoqiao.storage import Database
    os.makedirs(DATA, exist_ok=True)
    Database(Path(DATA) / 'counts.sqlite3').initialize()
    print('init ok:', DATA)


def do_seed():
    import random
    import sqlite3
    from datetime import date, timedelta
    from qiaoqiao.keys import KEYS
    ids = [k.key_id for k in KEYS if k.key_id]
    hot = ['1c', '39', '2a', '1e', '1f', '20', '21', '24', '25', '26']  # Enter Space ShiftL A S D F J K L
    random.seed(3)
    db = sqlite3.connect(os.path.join(DATA, 'counts.sqlite3'))
    today = date.today()
    n = 0
    for ago in range(29, -1, -1):
        d = (today - timedelta(days=ago)).isoformat()
        for kid in ids:
            if kid in hot:
                c = random.randint(200, 900) + (1200 if ago == 0 and kid == '39' else 0)
            elif random.random() < 0.55:
                c = random.randint(1, 150)
            else:
                continue
            db.execute('INSERT OR REPLACE INTO daily_counts VALUES(?,?,?)', (d, kid, c))
            n += 1
    db.commit()
    db.close()
    print('seed ok:', n, 'rows')


def do_shoot():
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication
    import qiaoqiao.app as qapp

    state = {'step': 0}

    def grab(widget, name):
        path = os.path.join(SHOTS, name)
        widget.grab().save(path)
        print('saved', path, flush=True)

    def advance(ctrl):
        win = ctrl.window
        step = state['step']
        state['step'] += 1
        if step == 0:
            grab(win, 'ref_tab0_heatmap.png')
            win.tabs.setCurrentIndex(1)
        elif step == 1:
            ctrl.refresh()
            grab(win, 'ref_tab1_trends.png')
            win.tabs.setCurrentIndex(2)
        elif step == 2:
            ctrl.refresh()
            grab(win, 'ref_tab2_album.png')
            win.hide()  # 250ms 主定时器会把桌宠切出来
        elif step == 3:
            pet = ctrl.pet
            if pet.isVisible():
                grab(pet, 'ref_pet.png')
            else:
                print('pet not visible yet, retry', flush=True)
                state['step'] -= 1
        else:
            ctrl.request_exit()
            return
        QTimer.singleShot(900, lambda: advance(ctrl))

    orig_start = qapp.Controller.start

    def patched_start(self):
        orig_start(self)
        QTimer.singleShot(2500, lambda: advance(self))

    qapp.Controller.start = patched_start
    sys.argv = ['run.py', '--dev', '--data-dir', DATA]
    raise SystemExit(qapp.main())


if MODE == 'init':
    do_init()
elif MODE == 'seed':
    do_seed()
elif MODE == 'shoot':
    do_shoot()
else:
    raise SystemExit(f'unknown mode: {MODE}')
