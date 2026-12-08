# -*- coding: utf-8 -*-
# 生成 6 套键盘布局 JSON 到 src/app/layouts/。
# 坐标单位是"键位 u"（1u = 标准键帽宽度），几何为手绘近似——热力图看重 vk 映射正确，不追求键帽级精度。
#
# 运行：D:\anaconda3\python.exe 工具脚本\gen_layouts.py
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, 'src', 'app', 'layouts')

ESC = 0x1B
BACKSPACE = 0x08
TAB = 0x09
ENTER = 0x0D
CAPS = 0x14
SPACE = 0x20
PRTSC = 0x2C
SCROLL = 0x91
PAUSE = 0x13
INS = 0x2D
DEL = 0x2E
HOME = 0x24
END = 0x23
PGUP = 0x21
PGDN = 0x22
UP, LEFT, DOWN, RIGHT = 0x26, 0x25, 0x28, 0x27
LSHIFT, RSHIFT = 0xA0, 0xA1
LCTRL, RCTRL = 0xA2, 0xA3
LALT, RALT = 0xA4, 0xA5
LWIN, RWIN = 0x5B, 0x5C
MENU = 0x5D
NUMLOCK = 0x90


def K(label, vk, w=1.0, h=1.0):
    return (label, vk, w, h)


def GAP(w):
    return (None, None, w, 1.0)


def place(out, keys, x, y):
    for label, vk, w, h in keys:
        if vk is not None:
            out.append({'vk': vk, 'label': label, 'x': x, 'y': y, 'w': w, 'h': h})
        x += w


def f_keys():  # Esc + F1..F12，无间隙（紧凑行）
    return [K('Esc', ESC)] + [K(f'F{i}', 0x6F + i) for i in range(1, 13)]


def digits_row():
    keys = [K('`', 0xC0)]
    keys += [K(str(i), 0x30 + i) for i in range(1, 10)]
    keys += [K('0', 0x30), K('-', 0xBD), K('=', 0xBB), K('Backspace', BACKSPACE, 2.0)]
    return keys  # 共 15u


def q_row():
    keys = [K('Tab', TAB, 1.5)]
    keys += [K(c, ord(c)) for c in 'QWERTYUIOP']
    keys += [K('[', 0xDB), K(']', 0xDD), K('\\', 0xDC, 1.5)]
    return keys  # 15u


def a_row():
    keys = [K('Caps', CAPS, 1.75)]
    keys += [K(c, ord(c)) for c in 'ASDFGHJKL']
    keys += [K(';', 0xBA), K("'", 0xDE), K('Enter', ENTER, 2.25)]
    return keys  # 15u


def z_row(rshift_w=2.75):
    keys = [K('Shift', LSHIFT, 2.25)]
    keys += [K(c, ord(c)) for c in 'ZXCVBNM']
    keys += [K(',', 0xBC), K('.', 0xBE), K('/', 0xBF), K('Shift', RSHIFT, rshift_w)]
    return keys  # 15u（rshift_w=2.75 时）


def bottom_row():
    return [K('Ctrl', LCTRL, 1.25), K('Win', LWIN, 1.25), K('Alt', LALT, 1.25),
            K('Space', SPACE, 6.25), K('Alt', RALT, 1.25), K('Win', RWIN, 1.25),
            K('Menu', MENU, 1.25), K('Ctrl', RCTRL, 1.25)]  # 15u


def numpad(out, x0, y0):
    """标准小键盘 4 列 × 5 行，+ 和 Enter 占两行高。"""
    place(out, [K('Num', NUMLOCK), K('/', 0x6F), K('*', 0x6A), K('-', 0x6D)], x0, y0)
    place(out, [K('7', 0x67), K('8', 0x68), K('9', 0x69), K('+', 0x6B, 1.0, 2.0)], x0, y0 + 1)
    place(out, [K('4', 0x64), K('5', 0x65), K('6', 0x66)], x0, y0 + 2)
    place(out, [K('1', 0x61), K('2', 0x62), K('3', 0x63), K('Enter', ENTER, 1.0, 2.0)], x0, y0 + 3)
    place(out, [K('0', 0x60, 2.0), K('.', 0x6E)], x0, y0 + 4)


def layout_full104():
    out = []
    place(out, f_keys()[:1] + [GAP(1)] + f_keys()[1:5] + [GAP(0.5)] + f_keys()[5:9]
          + [GAP(0.5)] + f_keys()[9:13] + [GAP(0.25),
          K('PrtSc', PRTSC), K('ScrLk', SCROLL), K('Pause', PAUSE)], 0, 0)
    place(out, digits_row(), 0, 1)
    place(out, [K('Ins', INS), K('Home', HOME), K('PgUp', PGUP)], 15.25, 1)
    place(out, q_row(), 0, 2)
    place(out, [K('Del', DEL), K('End', END), K('PgDn', PGDN)], 15.25, 2)
    place(out, a_row(), 0, 3)
    place(out, z_row(), 0, 4)
    place(out, [K('↑', UP)], 16.25, 4)
    place(out, bottom_row(), 0, 5)
    place(out, [K('←', LEFT), K('↓', DOWN), K('→', RIGHT)], 15.25, 5)
    numpad(out, 18.75, 1)
    return {'id': 'full104', 'name': '全尺寸 104', 'width': 22.75, 'height': 6, 'keys': out}


def layout_tkl87():
    full = layout_full104()
    keys = [k for k in full['keys'] if k['x'] < 18.5]  # 砍掉小键盘
    return {'id': 'tkl87', 'name': 'TKL 87', 'width': 18.25, 'height': 6, 'keys': keys}


def layout_p75():
    out = []
    place(out, f_keys() + [K('PrtSc', PRTSC)], 0, 0)
    place(out, [K('Del', DEL)], 15, 0)
    place(out, digits_row(), 0, 1)
    place(out, [K('Home', HOME)], 15, 1)
    place(out, q_row(), 0, 2)
    place(out, [K('PgUp', PGUP)], 15, 2)
    place(out, a_row(), 0, 3)
    place(out, [K('PgDn', PGDN)], 15, 3)
    place(out, z_row(rshift_w=1.75), 0, 4)          # 14u
    place(out, [K('↑', UP)], 14, 4)
    place(out, [K('End', END)], 15, 4)
    place(out, [K('Ctrl', LCTRL, 1.25), K('Win', LWIN, 1.25), K('Alt', LALT, 1.25),
                K('Space', SPACE, 5.0), K('Alt', RALT), K('Menu', MENU), K('Ctrl', RCTRL),
                GAP(0.25), K('←', LEFT), K('↓', DOWN), K('→', RIGHT)], 0, 5)
    return {'id': 'p75', 'name': '75% 配列', 'width': 16, 'height': 6, 'keys': out}


def layout_p65():
    out = []
    place(out, digits_row(), 0, 0)
    place(out, [K('Home', HOME)], 15, 0)
    place(out, q_row(), 0, 1)
    place(out, [K('PgUp', PGUP)], 15, 1)
    place(out, a_row(), 0, 2)
    place(out, [K('PgDn', PGDN)], 15, 2)
    place(out, z_row(rshift_w=1.75), 0, 3)
    place(out, [K('↑', UP)], 14, 3)
    place(out, [K('End', END)], 15, 3)
    place(out, [K('Ctrl', LCTRL, 1.25), K('Win', LWIN, 1.25), K('Alt', LALT, 1.25),
                K('Space', SPACE, 5.25), K('Alt', RALT), K('Menu', MENU), K('Ctrl', RCTRL),
                K('←', LEFT), K('↓', DOWN), K('→', RIGHT)], 0, 4)
    return {'id': 'p65', 'name': '65% 配列', 'width': 16, 'height': 5, 'keys': out}


def layout_p60():
    out = []
    place(out, digits_row(), 0, 0)
    place(out, q_row(), 0, 1)
    place(out, a_row(), 0, 2)
    place(out, z_row(), 0, 3)
    place(out, bottom_row(), 0, 4)
    return {'id': 'p60', 'name': '60% 配列', 'width': 15, 'height': 5, 'keys': out}


def layout_p96():
    out = []
    place(out, f_keys() + [K('Del', DEL), K('PrtSc', PRTSC)], 0, 0)
    place(out, [K('Home', HOME), K('End', END), K('PgUp', PGUP), K('PgDn', PGDN)], 15, 0)
    place(out, digits_row(), 0, 1)
    place(out, q_row(), 0, 2)
    place(out, a_row(), 0, 3)
    place(out, z_row(rshift_w=1.75), 0, 4)
    place(out, [K('↑', UP)], 14, 4)
    place(out, [K('Ctrl', LCTRL, 1.25), K('Win', LWIN, 1.25), K('Alt', LALT, 1.25),
                K('Space', SPACE, 5.25), K('Alt', RALT), K('Menu', MENU), K('Ctrl', RCTRL),
                K('←', LEFT), K('↓', DOWN), K('→', RIGHT)], 0, 5)
    numpad(out, 15, 1)
    return {'id': 'p96', 'name': '96 键紧凑', 'width': 19, 'height': 6, 'keys': out}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    layouts = [layout_full104(), layout_tkl87(), layout_p75(),
               layout_p65(), layout_p60(), layout_p96()]
    for lay in layouts:
        path = os.path.join(OUT_DIR, lay['id'] + '.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(lay, f, ensure_ascii=False, separators=(',', ':'))
        print(f"{lay['id']:8s} {lay['name']:8s} keys={len(lay['keys'])}")


if __name__ == '__main__':
    main()
