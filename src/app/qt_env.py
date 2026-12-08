# -*- coding: utf-8 -*-
# Qt 环境预载：任何 import PyQt6 之前必须先 import 本模块。
# Why：Qt 6.12 的 Qt6Core.dll 静态 import icuuc.dll（无后缀符号），而 Windows 10+
# System32 自带的 icuuc 符号不全（dev 下会 127）；anaconda 的 PyQt6 在
# PyQt6\Qt6\bin 自带双符号 ICU，提前按全路径预载即可让 Qt6Core 命中已驻留模块。
# 打包后 PyInstaller 的 PyQt6 钩子会把这三个 ICU DLL 收进 _internal\PyQt6\Qt6\bin，
# 同样在此预载。注意必须用 kernel32.LoadLibraryExW 原始 API（flags=0x1100），
# 不要用 ctypes.CDLL —— PyInstaller 冻结环境会改写 ctypes 的加载行为（pyimod03_ctypes）。
# 排障全过程见工程记录 2026-12-08 条目。
import os
import sys


def _preload_icu():
    import ctypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.LoadLibraryExW.restype = ctypes.c_void_p
    if getattr(sys, 'frozen', False):
        icu_dir = os.path.join(sys._MEIPASS, 'PyQt6', 'Qt6', 'bin')
        # 插件目录是构建时手动 --add-data 收编的（anaconda PyQt6 不预载 ICU 就
        # 无法 import，PyInstaller 钩子探测不到），这里显式指给 Qt，双保险。
        os.environ.setdefault(
            'QT_PLUGIN_PATH',
            os.path.join(sys._MEIPASS, 'PyQt6', 'Qt6', 'plugins'))
    else:
        icu_dir = r'D:\anaconda3\Lib\site-packages\PyQt6\Qt6\bin'
    for name in ('icudt73.dll', 'icuuc.dll'):
        p = os.path.join(icu_dir, name)
        if os.path.exists(p):
            # 0x1100 = LOAD_LIBRARY_SEARCH_DEFAULT_DIRS | LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR
            k32.LoadLibraryExW(p, None, 0x1100)


_preload_icu()
