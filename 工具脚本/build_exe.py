# -*- coding: utf-8 -*-
# 哒哒打包脚本：生成 exe 图标 → PyInstaller onedir 打包到 dist\dada\。
# onedir 而非 onefile：启动快（onefile 每次解压到临时目录，冷启动慢好几秒），
# "解压即用"交付的本来就是一个文件夹。
#
# 2026-12-08 起改用 anaconda 自带的 PyQt6（不再用 PySide6 + venv）：
# PySide6 6.12（conda 与 PyPI 均是）的 Qt6Core.dll 静态 import 无后缀符号的
# icuuc.dll，在 PyInstaller 冻结进程里无论如何都加载失败（126，约 15 轮排障
# 确认与目录/搜索顺序/预载均无关）；PyQt6 的 Qt6Core 自带完整 ICU 且冻结环境
# 实测可加载，PyInstaller 钩子还会自动把 PyQt6\Qt6\bin 的 ICU 收进 _internal。
# 唯一仍需手补的是 ffi.dll：anaconda python 的 _ctypes.pyd 依赖改名后的 ffi.dll，
# PyInstaller 收集不到。详见工程记录 2026-12-08 条目。
#
# 运行：D:/anaconda3/python.exe 工具脚本\build_exe.py
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, 'build')
ICO = os.path.join(BUILD, 'dada.ico')

# 打包解释器：anaconda base（PyQt6 在这里）
PY = r'D:\anaconda3\python.exe'
if not os.path.exists(PY):
    PY = sys.executable


def make_icon():
    """用托盘图标的同款设计（橘圆角块 + 哒字）生成多尺寸 .ico。"""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([16, 16, 240, 240], radius=40,
                        fill=(0xFF, 0xB2, 0x6B), outline=(0x5B, 0x4A, 0x42),
                        width=10)
    font = ImageFont.truetype('msyhbd.ttc', 128)  # 微软雅黑 Bold，系统自带
    d.text((128, 122), '哒', font=font, fill=(0x5B, 0x4A, 0x42), anchor='mm')
    os.makedirs(BUILD, exist_ok=True)
    img.save(ICO, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128),
                         (256, 256)])
    print('icon ->', ICO)


def build():
    cmd = [
        PY, '-m', 'PyInstaller', '--noconfirm', '--clean',
        '--windowed',               # 无黑窗
        '--name', 'dada',
        '--hidden-import', 'pkgutil',  # PyQt6/__init__.py 需要，静态分析漏收
        # anaconda 的 PyQt6 不预载 ICU 就无法 import，PyInstaller 的 Qt 钩子因此
        # 探测不到插件目录 → 手动全量收编 plugins（qwindows.dll 平台插件在里面）。
        '--add-data', r'D:\anaconda3\Lib\site-packages\PyQt6\Qt6\plugins'
                      + os.pathsep + os.path.join('PyQt6', 'Qt6', 'plugins'),
        '--paths', ROOT,            # 让静态分析找到 src.* 包
        '--add-data', os.path.join(ROOT, 'src', 'app', 'layouts')
                      + os.pathsep + os.path.join('src', 'app', 'layouts'),
        '--icon', ICO,
        '--distpath', os.path.join(ROOT, 'dist'),
        '--workpath', os.path.join(BUILD, 'pyinstaller'),
        '--specpath', BUILD,
        os.path.join(ROOT, 'src', 'app', 'gui.py'),
    ]
    print(' '.join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)
    # 唯一补丁类：anaconda 把若干 C 依赖外置到 Library\bin 且改了名，
    # PyInstaller 收不到对应 pyd 的依赖，统一补进 _internal。
    # （PyQt6 的 ICU 由 PyInstaller 钩子自动收编，无需手补。）
    internal = os.path.join(ROOT, 'dist', 'dada', '_internal')
    for f in ('ffi.dll', 'sqlite3.dll', 'libbz2.dll', 'liblzma.dll',
              'libmpdec-4.dll'):
        shutil.copy2(os.path.join(r'D:\anaconda3\Library\bin', f),
                     os.path.join(internal, f))
    print('patched anaconda runtime dlls')
    print('\n完成 →', os.path.join(ROOT, 'dist', 'dada', 'dada.exe'))


if __name__ == '__main__':
    make_icon()
    build()
