# -*- coding: utf-8 -*-
# 开机自启动：HKCU\...\Run 注册表读写。
# 为什么用注册表而不是启动文件夹快捷方式：不需要管理员权限、增删即改即生效、
# 卸载时删一个值就干净；启动文件夹方式在打包成 exe 后还得处理快捷方式图标，麻烦。
#
# 键名 'DaDa'；值为可执行路径（开发态 = python.exe + gui.py，打包后 = exe 自身），
# 追加 --minimized 让开机后静默进托盘，不弹主窗打扰。
import os
import sys

_RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
_APP_NAME = 'DaDa'


def _launch_command():
    """返回写入注册表的启动命令。打包后 sys.frozen 为真，启动 exe 自身。"""
    if getattr(sys, 'frozen', False):
        return f'"{sys.executable}" --minimized'
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    gui = os.path.join(root, 'src', 'app', 'gui.py')
    return f'"{sys.executable}" "{gui}" --minimized'


def is_enabled():
    """查注册表：自启动是否已开。无 winreg（非 Windows）时恒 False。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            winreg.QueryValueEx(k, _APP_NAME)
        return True
    except (ImportError, FileNotFoundError, OSError):
        return False


def set_enabled(on):
    """开/关自启动。返回是否成功（失败多半是非 Windows 环境）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, _APP_NAME, 0, winreg.REG_SZ, _launch_command())
            else:
                try:
                    winreg.DeleteValue(k, _APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except (ImportError, OSError):
        return False
