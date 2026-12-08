# -*- coding: utf-8 -*-
# 哒哒 M1 视图层（像素风）：热力图 / 趋势视图 / 月历 / 排行，全部 QPainter 手绘。
# 像素风要点：硬边（不开 Antialiasing）、深棕描边、顶/左高光 + 底/右暗边的假立体斜面、暖奶油底色。
#
# 配色走 THEMES 预设（用户要求浅色柔和热端 + 键帽配色可切换）：
# 主文字深棕 INK、次要文字灰棕 SUBINK、大数字用主题 accent —— "浅色里有深色，但不全深色"。
import json
import math
import os

from src.app import qt_env  # noqa: F401  必须先于 PyQt6 完成 ICU 预载
from PyQt6.QtCore import Qt, QRect, QRectF, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QToolTip,
                               QVBoxLayout, QWidget)

from src.driver.kbd_hook import VK_MOUSE_L, VK_MOUSE_R, VK_MOUSE_M

MOUSE_NAMES = {
    VK_MOUSE_L: '鼠标左键',
    VK_MOUSE_R: '鼠标右键',
    VK_MOUSE_M: '鼠标中键',
}
MOUSE_VKS = tuple(MOUSE_NAMES)

# 热力图右侧的像素风小鼠标：6×9 像素剪影（阶梯角勾出弧度），
# L/R 区按左右键热力着色，M 块按中键，掌托区中性色（滚轮只记按下，滚动不计）。
# 与键盘的间距 1.2 单位，宽度按 3.6 单位参与整体缩放。
MOUSE_GAP_U = 1.2
MOUSE_W_U = 3.6
MOUSE_H_U = 5.4
_MOUSE_PIXELS = [
    '.LLRR.',
    'LLMMRR',
    'LLMMRR',
    'LLLRRR',
    'LLLRRR',
    'BBBBBB',
    'BBBBBB',
    'BBBBBB',
    '.BBBB.',
]
_MOUSE_REGION_VK = {'L': VK_MOUSE_L, 'R': VK_MOUSE_R, 'M': VK_MOUSE_M}
# 悬停 tooltip 的命中区（c0, r0, 宽, 高, vk），单位 = 像素格；
# M 放最前——它与 L/R 的外接框有重叠，命中测试按序先匹配
_MOUSE_REGIONS = [
    (2, 1, 2, 2, VK_MOUSE_M),
    (0, 0, 3, 5, VK_MOUSE_L),
    (3, 0, 3, 5, VK_MOUSE_R),
]

# 布局 JSON 路径：打包后从 PyInstaller 解包目录读（--add-data 带进去），开发态读源码目录
import sys as _sys
if getattr(_sys, 'frozen', False):
    LAYOUT_DIR = os.path.join(_sys._MEIPASS, 'src', 'app', 'layouts')
else:
    LAYOUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'layouts')

# 像素风调色板（与主题无关的骨架色）
INK = QColor(0x5B, 0x4A, 0x42)        # 深棕：描边 + 主文字
SUBINK = QColor(0x8A, 0x7A, 0x6E)     # 灰棕：次要文字（轴标签、卡片标题）
BG = QColor(0xFF, 0xF7, 0xEA)         # 奶油底
DOT = QColor(0xEF, 0xE3, 0xCE)        # 背景点阵
GRID = QColor(0xE8, 0xDC, 0xC8)       # 参考线

DEFAULT_THEME = '蜜桃橘'

# 4 套配色预设：stops 为热力图冷→热 5 段色标（全部偏浅柔和），
# bar = 柱状填充，line = 折线，accent = 大数字 / 强调文字（深、压得住奶油底）。
THEMES = {
    '蜜桃橘': {
        'stops': [(0.00, (0xF3, 0xEA, 0xD9)), (0.25, (0xFF, 0xE9, 0xA8)),
                  (0.50, (0xFF, 0xCF, 0x8F)), (0.75, (0xFF, 0xB3, 0x77)),
                  (1.00, (0xFF, 0x96, 0x71))],
        'bar': '#FFB377', 'line': '#FF9E5E', 'accent': '#D96C2C',
    },
    '樱花粉': {
        'stops': [(0.00, (0xF3, 0xEA, 0xD9)), (0.25, (0xFF, 0xE3, 0xEE)),
                  (0.50, (0xFF, 0xC2, 0xD6)), (0.75, (0xFF, 0x9E, 0xBB)),
                  (1.00, (0xFF, 0x7B, 0xA9))],
        'bar': '#FF9EBB', 'line': '#FF7BA9', 'accent': '#D84F7A',
    },
    '薄荷绿': {
        'stops': [(0.00, (0xF3, 0xEA, 0xD9)), (0.25, (0xDF, 0xF5, 0xE3)),
                  (0.50, (0xB9, 0xE9, 0xC7)), (0.75, (0x82, 0xD9, 0xA8)),
                  (1.00, (0x4E, 0xC9, 0x8A))],
        'bar': '#82D9A8', 'line': '#4EC98A', 'accent': '#2E9E6F',
    },
    '天空蓝': {
        'stops': [(0.00, (0xF3, 0xEA, 0xD9)), (0.25, (0xE0, 0xEE, 0xFC)),
                  (0.50, (0xBB, 0xD9, 0xFA)), (0.75, (0x8B, 0xBF, 0xF8)),
                  (1.00, (0x5E, 0xA4, 0xF5))],
        'bar': '#8BBFF8', 'line': '#5EA4F5', 'accent': '#3A7BD5',
    },
}


def heat_color(ratio, theme=DEFAULT_THEME):
    """ratio∈[0,1] → QColor，按主题色标段间线性插值。"""
    stops = THEMES.get(theme, THEMES[DEFAULT_THEME])['stops']
    r = max(0.0, min(1.0, ratio))
    for i in range(1, len(stops)):
        if r <= stops[i][0]:
            t0, c0 = stops[i - 1]
            t1, c1 = stops[i]
            f = 0.0 if t1 == t0 else (r - t0) / (t1 - t0)
            return QColor(*[round(c0[k] + (c1[k] - c0[k]) * f) for k in range(3)])
    return QColor(*stops[-1][1])


def _hex(color_hex):
    return QColor(color_hex)


def draw_bevel(p, rect, fill, border=2):
    """像素斜面块：填色 + 顶/左高光 + 底/右暗边 + 深棕描边。rect 取整，硬边。"""
    r = rect.toRect() if isinstance(rect, QRectF) else QRect(rect)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawRect(r)
    hl = fill.lighter(115)
    sh = fill.darker(118)
    p.setBrush(hl)
    p.drawRect(r.x(), r.y(), r.width(), border)                 # 顶高光
    p.drawRect(r.x(), r.y(), border, r.height())                # 左高光
    p.setBrush(sh)
    p.drawRect(r.x(), r.bottom() - border + 1, r.width(), border)   # 底暗边
    p.drawRect(r.right() - border + 1, r.y(), border, r.height())   # 右暗边
    p.setPen(QPen(INK, border))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(r.adjusted(1, 1, -1, -1))


def paint_bg(p, w, h):
    """奶油底 + 12px 点阵，像素世界的"墙纸"。"""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(BG)
    p.drawRect(0, 0, w, h)
    p.setBrush(DOT)
    for y in range(6, h, 12):
        for x in range(6, w, 12):
            p.drawRect(x, y, 2, 2)


def load_layouts():
    """按文件名序加载全部布局 JSON → [layout_dict]"""
    layouts = []
    for fn in sorted(os.listdir(LAYOUT_DIR)):
        if fn.endswith('.json'):
            with open(os.path.join(LAYOUT_DIR, fn), 'r', encoding='utf-8') as f:
                layouts.append(json.load(f))
    return layouts


def build_vk_names(layouts):
    """从布局并集构建 vk→显示名，供排行等视图查表；并入鼠标虚拟键名。"""
    names = {}
    for lay in layouts:
        for k in lay['keys']:
            names.setdefault(k['vk'], k['label'])
    names.update(MOUSE_NAMES)
    return names


def _font(name='Microsoft YaHei', size=12, bold=True):
    f = QFont(name)
    f.setBold(bold)
    f.setPixelSize(size)
    return f


class HeatmapWidget(QWidget):
    """按布局画键帽，颜色 = count / max_count 的 sqrt 缩放（小差距也能看出层次）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = None
        self._counts = {}
        self._theme = DEFAULT_THEME
        self._cells = []  # paint 时缓存 (QRect, key)，供 tooltip 命中
        self.setMouseTracking(True)
        self.setMinimumHeight(220)

    def set_layout(self, layout):
        self._layout = layout
        self.update()

    def set_counts(self, counts):
        self._counts = counts or {}
        self.update()

    def set_theme(self, theme):
        self._theme = theme
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)  # 像素风：不开 Antialiasing，全部硬边
        paint_bg(p, self.width(), self.height())
        self._cells = []
        if not self._layout:
            p.end()
            return
        lw, lh = self._layout['width'], self._layout['height']
        # 键盘右侧带一只小鼠标：宽度一并参与缩放计算
        total_w = lw + MOUSE_GAP_U + MOUSE_W_U
        scale = int(min((self.width() - 24) / total_w, (self.height() - 24) / lh))
        if scale < 8:
            scale = 8
        ox = (self.width() - total_w * scale) / 2
        oy = (self.height() - lh * scale) / 2
        vmax = max(self._counts.values()) if self._counts else 0
        p.setFont(_font('Consolas', max(9, int(scale * 0.36))))
        for k in self._layout['keys']:
            rect = QRect(round(ox + k['x'] * scale) + 1, round(oy + k['y'] * scale) + 1,
                         round(k['w'] * scale) - 2, round(k['h'] * scale) - 2)
            self._cells.append((rect, k))
            cnt = self._counts.get(k['vk'], 0)
            ratio = math.sqrt(cnt / vmax) if vmax else 0.0
            draw_bevel(p, rect, heat_color(ratio, self._theme), border=max(1, scale // 14))
            p.setPen(INK)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, k['label'])
        self._paint_mouse(p, ox + (lw + MOUSE_GAP_U) * scale, oy, scale)
        p.end()

    def _paint_mouse(self, p, mx, oy, scale):
        """键盘右侧的像素风小鼠标：6×9 剪影，先描深棕轮廓再填色。
        鼠标点击量级与键盘不同，单独用自己的 vmax，避免左键把键盘热区全压平。"""
        rows = _MOUSE_PIXELS
        cs = max(3, int(scale * 0.40))            # 单像素边长（6×9 ≈ 2.4×3.6 键位单位）
        mh = len(rows) * cs
        my = oy + (self._layout['height'] * scale - mh) / 2
        mvmax = max((self._counts.get(vk, 0) for vk in MOUSE_VKS), default=0)
        body = QColor(0xF3, 0xEA, 0xD9)           # 掌托区中性色（= 热力冷端）

        def filled(r, c):
            return 0 <= r < len(rows) and 0 <= c < 6 and rows[r][c] != '.'

        # 第一遍：填色格的八邻域空格补 INK，勾出像素剪影轮廓
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(INK)
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch == '.':
                    continue
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if not filled(r + dr, c + dc):
                            p.drawRect(round(mx + (c + dc) * cs),
                                       round(my + (r + dr) * cs), cs, cs)
        # 第二遍：填色（L/R/M 按各自热力，掌托中性色）
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch == '.':
                    continue
                vk = _MOUSE_REGION_VK.get(ch)
                if vk is None:
                    color = body
                else:
                    cnt = self._counts.get(vk, 0)
                    ratio = math.sqrt(cnt / mvmax) if mvmax else 0.0
                    color = heat_color(ratio, self._theme)
                p.setBrush(color)
                p.drawRect(round(mx + c * cs), round(my + r * cs), cs, cs)
        # 悬停命中区（tooltip 复用 _cells 机制）
        for c0, r0, cw, rh, vk in _MOUSE_REGIONS:
            rect = QRect(round(mx + c0 * cs), round(my + r0 * cs),
                         cw * cs, rh * cs)
            self._cells.append((rect, {'vk': vk, 'label': MOUSE_NAMES[vk]}))
        # 图注（避开剪影外圈的一圈描边像素）
        p.setPen(SUBINK)
        p.setFont(_font(size=max(9, int(scale * 0.30))))
        p.drawText(QRect(round(mx) - cs, round(my + mh) + cs + 2,
                         8 * cs, 16),
                   Qt.AlignmentFlag.AlignCenter, '鼠标')

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        for rect, k in self._cells:
            if rect.contains(pos):
                cnt = self._counts.get(k['vk'], 0)
                QToolTip.showText(event.globalPosition().toPoint(),
                                  f"{k['label']}：{cnt} 次", self)
                break
        super().mouseMoveEvent(event)


class LineChartWidget(QWidget):
    """近 7 天双折线：键盘（主题色主线）+ 鼠标（灰棕细线），左上角带图例。
    data: [(day, total|None)]；历史日无记录 = None（断线 + 下方标"无记录"），
    今天无记录由调用方填 0 —— 学原作"无记录"语义，但不把今天画成断点。
    键盘/鼠标共用同一纵轴刻度（诚实比较，不各归各的）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []        # 键盘序列
        self._data2 = []       # 鼠标序列
        self._line = _hex(THEMES[DEFAULT_THEME]['line'])
        self._accent = _hex(THEMES[DEFAULT_THEME]['accent'])
        self.setMinimumHeight(190)

    def set_theme(self, theme):
        t = THEMES.get(theme, THEMES[DEFAULT_THEME])
        self._line = _hex(t['line'])
        self._accent = _hex(t['accent'])
        self.update()

    def set_data(self, data, data2=None):
        self._data = data
        self._data2 = data2 or []
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        paint_bg(p, self.width(), self.height())
        known = [t for _, t in self._data if t is not None]
        known2 = [t for _, t in self._data2 if t is not None]
        if not known and not known2:
            p.setPen(SUBINK)
            p.setFont(_font(size=13))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, '暂无数据')
            p.end()
            return
        n = len(self._data)
        vmax = max(known + known2) or 1
        left, right, top, bottom = 48, 28, 40, 48
        w = self.width() - left - right
        h = self.height() - top - bottom
        slot = w / n

        # 图例：■ 键盘（主题折线色）  ■ 鼠标（灰棕）
        p.setFont(_font(size=11))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._line)
        p.drawRect(left, 8, 10, 10)
        p.setBrush(SUBINK)
        p.drawRect(left + 66, 8, 10, 10)
        p.setPen(INK)
        p.drawText(QRect(left + 14, 4, 48, 18), Qt.AlignmentFlag.AlignVCenter, '键盘')
        p.drawText(QRect(left + 80, 4, 48, 18), Qt.AlignmentFlag.AlignVCenter, '鼠标')

        # 像素虚线参考线（25/50/75/100%）
        p.setPen(QPen(GRID, 2, Qt.PenStyle.DashLine))
        for f in (0.25, 0.5, 0.75, 1.0):
            y = int(top + h * (1 - f))
            p.drawLine(left, y, left + int(w), y)

        def px(i):
            return int(left + i * slot + slot / 2)

        def py(v):
            return int(top + h * (1 - v / vmax))

        # 鼠标折线先画（压在底层）：灰棕细线 + 小方块点，不标数字
        if self._data2:
            p.setPen(QPen(SUBINK, 2))
            for i in range(n - 1):
                a, b = self._data2[i][1], self._data2[i + 1][1]
                if a is not None and b is not None:
                    p.drawLine(px(i), py(a), px(i + 1), py(b))
            for i, (_, total) in enumerate(self._data2):
                if total is None:
                    continue
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(SUBINK)
                p.drawRect(px(i) - 4, py(total) - 4, 8, 8)

        # 键盘折线（None 处断开）
        p.setPen(QPen(self._line, 4))
        for i in range(n - 1):
            a, b = self._data[i][1], self._data[i + 1][1]
            if a is not None and b is not None:
                p.drawLine(px(i), py(a), px(i + 1), py(b))

        today_idx = n - 1  # 调用方保证最后一天是今天
        for i, (day, total) in enumerate(self._data):
            cx = px(i)
            is_today = (i == today_idx)
            # 日期标签：次要灰棕；今天用强调色
            p.setFont(_font(size=11, bold=is_today))
            p.setPen(self._accent if is_today else SUBINK)
            p.drawText(QRect(int(left + i * slot), top + h + 6, int(slot), 16),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, ('今天 ' if is_today else '') + day[5:])
            if total is None:
                p.setFont(_font(size=10, bold=False))
                p.setPen(SUBINK)
                p.drawText(QRect(int(left + i * slot), top + h + 24, int(slot), 14),
                           Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, '无记录')
                continue
            # 像素方块数据点：今天用强调色，其余用折线色
            half = 7 if is_today else 6
            fill = self._accent if is_today else self._line
            draw_bevel(p, QRect(cx - half, py(total) - half, half * 2, half * 2),
                       fill, border=2)
            p.setFont(_font('Consolas', 12, bold=True))
            p.setPen(INK if is_today else SUBINK)
            p.drawText(QRect(cx - int(slot / 2), py(total) - 32, int(slot), 18),
                       Qt.AlignmentFlag.AlignCenter, str(total))
        # 像素地线
        p.setPen(QPen(INK, 2))
        p.drawLine(left, top + h + 2, left + int(w), top + h + 2)
        p.end()


class WeekdayBarWidget(QWidget):
    """星期几分布：周一..周日 7 根像素柱，历史总量口径。"""

    LABELS = ['一', '二', '三', '四', '五', '六', '日']

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = [0] * 7
        self._bar = _hex(THEMES[DEFAULT_THEME]['bar'])
        self.setMinimumHeight(170)

    def set_theme(self, theme):
        self._bar = _hex(THEMES.get(theme, THEMES[DEFAULT_THEME])['bar'])
        self.update()

    def set_data(self, data):
        self._data = list(data)[:7] if data else [0] * 7
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        paint_bg(p, self.width(), self.height())
        vmax = max(self._data) if self._data else 0
        if not vmax:
            p.setPen(SUBINK)
            p.setFont(_font(size=13))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, '暂无数据')
            p.end()
            return
        n = 7
        left, right, top, bottom = 40, 24, 34, 34
        w = self.width() - left - right
        h = self.height() - top - bottom
        slot = w / n
        p.setPen(QPen(GRID, 2, Qt.PenStyle.DashLine))
        for f in (0.5, 1.0):
            y = int(top + h * (1 - f))
            p.drawLine(left, y, left + int(w), y)
        p.setFont(_font(size=11))
        for i in range(n):
            total = self._data[i]
            bw = int(slot * 0.5)
            x = int(left + i * slot + (slot - bw) / 2)
            bh = int(h * total / vmax)
            draw_bevel(p, QRect(x, top + h - bh, bw, max(bh, 4)), self._bar, border=2)
            p.setPen(SUBINK)
            p.setFont(_font('Consolas', 11, bold=True))
            p.drawText(QRect(x - int(slot * 0.2), top + h - bh - 20,
                             bw + int(slot * 0.4), 16), Qt.AlignmentFlag.AlignCenter, str(total))
            p.setPen(INK)
            p.setFont(_font(size=11))
            p.drawText(QRect(int(left + i * slot), top + h + 8, int(slot), 20),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, self.LABELS[i])
        p.setPen(QPen(INK, 2))
        p.drawLine(left, top + h + 2, left + int(w), top + h + 2)
        p.end()


class CalendarWidget(QWidget):
    """GitHub 风格月度热力日历（像素格子），自带 ‹ › 翻月。"""

    month_changed = pyqtSignal(int, int)  # (year, month)，MainWindow 据此重取数据

    def __init__(self, parent=None):
        super().__init__(parent)
        from datetime import date
        today = date.today()
        self._year, self._month = today.year, today.month
        self._counts = {}  # {'YYYY-MM-DD': total}
        self._theme = DEFAULT_THEME
        self.setMinimumHeight(220)

    def shift_month(self, delta):
        m = self._month + delta
        y = self._year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        self._year, self._month = y, m
        self.month_changed.emit(y, m)
        self.update()

    def current_month_prefix(self):
        return f'{self._year:04d}-{self._month:02d}'

    def set_counts(self, counts):
        self._counts = counts or {}
        self.update()

    def set_theme(self, theme):
        self._theme = theme
        self.update()

    def paintEvent(self, event):
        import calendar as cal
        p = QPainter(self)
        paint_bg(p, self.width(), self.height())
        p.setFont(_font(size=15))
        p.setPen(INK)
        p.drawText(QRect(0, 10, self.width(), 26), Qt.AlignmentFlag.AlignCenter,
                   f'{self._year} 年 {self._month} 月')
        # 7 列网格，周一开头
        first_wd, ndays = cal.monthrange(self._year, self._month)  # first_wd: 周一=0
        rows = (first_wd + ndays + 6) // 7
        top = 52
        cell = int(min((self.width() - 60) / 7,
                       (self.height() - top - 20) / max(rows, 1), 52.0))
        ox = (self.width() - cell * 7) // 2
        p.setFont(_font(size=11))
        p.setPen(SUBINK)
        for i, wd in enumerate(['一', '二', '三', '四', '五', '六', '日']):
            p.drawText(QRect(ox + i * cell, top - 20, cell, 16), Qt.AlignmentFlag.AlignCenter, wd)
        vmax = max(self._counts.values()) if self._counts else 0
        for d in range(1, ndays + 1):
            idx = first_wd + d - 1
            cx, cy = ox + (idx % 7) * cell, top + (idx // 7) * cell
            day_str = f'{self._year:04d}-{self._month:02d}-{d:02d}'
            total = self._counts.get(day_str, 0)
            ratio = math.sqrt(total / vmax) if vmax else 0.0
            fill = heat_color(ratio, self._theme) if total else QColor(0xF9, 0xF3, 0xE7)
            draw_bevel(p, QRect(cx + 3, cy + 3, cell - 6, cell - 6), fill, border=2)
            p.setPen(INK)
            p.drawText(QRect(cx, cy, cell, cell), Qt.AlignmentFlag.AlignCenter, str(d))
        p.end()


class RankWidget(QWidget):
    """热门键 TOP N 像素横向条形图。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []  # [(label, total)]
        self._bar = _hex(THEMES[DEFAULT_THEME]['bar'])
        self.setMinimumHeight(200)

    def set_theme(self, theme):
        self._bar = _hex(THEMES.get(theme, THEMES[DEFAULT_THEME])['bar'])
        self.update()

    def set_data(self, rows):
        self._rows = rows
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        paint_bg(p, self.width(), self.height())
        if not self._rows:
            p.setPen(SUBINK)
            p.setFont(_font(size=13))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, '暂无数据')
            p.end()
            return
        vmax = self._rows[0][1] or 1
        top = 16
        row_h = min(32.0, (self.height() - 24) / len(self._rows))
        label_w = 110
        bar_w = self.width() - label_w - 110
        p.setFont(_font(size=12))
        for i, (label, total) in enumerate(self._rows):
            y = int(top + i * row_h)
            p.setPen(INK)
            p.drawText(QRect(10, y, label_w, int(row_h)),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, f'{i + 1}. {label}')
            bh = max(6, int(row_h * 0.62))
            by = y + (int(row_h) - bh) // 2
            bw = max(4, int(bar_w * total / vmax))
            draw_bevel(p, QRect(label_w + 24, by, bw, bh), self._bar, border=2)
            p.setPen(SUBINK)
            p.setFont(_font('Consolas', 12, bold=True))
            p.drawText(QRect(label_w + 32 + bw, y, 80, int(row_h)),
                       Qt.AlignmentFlag.AlignVCenter, str(total))
            p.setFont(_font(size=12))
        p.end()


class StatCard(QFrame):
    """趋势页顶部统计卡：标题（灰棕小字）+ 大数字（主题强调色 Consolas）。"""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName('card')
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 12)
        v.setSpacing(2)
        t = QLabel(title)
        t.setObjectName('cardTitle')
        self._value = QLabel('—')
        self._value.setObjectName('cardValue')
        self._sub = QLabel('')       # 副行：鼠标计数等小字
        self._sub.setObjectName('cardTitle')
        v.addWidget(t)
        v.addWidget(self._value)
        v.addWidget(self._sub)

    def set_value(self, text):
        self._value.setText(text)

    def set_sub(self, text):
        self._sub.setText(text)

    def set_accent(self, color_hex):
        # 强调色随主题变化，只能内联注入（QSS 全局表里没有主题变量）
        self._value.setStyleSheet(
            f"font-family: Consolas; font-size: 22px; font-weight: bold;"
            f"color: {color_hex};")


class TrendPage(QWidget):
    """趋势视图复合页（向原作的多图表排版看齐）：
    上排 4 张统计卡（今日/本周/本月/本月单日最高）；
    左列 7 天折线 + 星期几分布；右列本周 TOP 10。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = DEFAULT_THEME

        self.card_today = StatCard('今日键盘')
        self.card_week = StatCard('本周键盘')
        self.card_month = StatCard('本月键盘')
        self.card_peak = StatCard('本月单日最高')
        cards = QHBoxLayout()
        cards.setSpacing(12)
        for c in (self.card_today, self.card_week, self.card_month, self.card_peak):
            cards.addWidget(c, 1)

        self.line = LineChartWidget()
        self.weekday = WeekdayBarWidget()
        self.top10 = RankWidget()

        left = QVBoxLayout()
        left.setSpacing(6)
        left.addWidget(self._section('近 7 天趋势（键盘 / 鼠标）'))
        left.addWidget(self.line, 3)
        left.addWidget(self._section('星期几分布（键盘）'))
        left.addWidget(self.weekday, 2)

        right = QVBoxLayout()
        right.setSpacing(6)
        right.addWidget(self._section('本周 TOP 10'))
        right.addWidget(self.top10, 1)

        body = QHBoxLayout()
        body.setSpacing(16)
        body.addLayout(left, 3)
        body.addLayout(right, 2)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        root.addLayout(cards)
        root.addLayout(body, 1)

        self.set_theme(self._theme)  # 初始化子控件颜色

    @staticmethod
    def _section(text):
        lab = QLabel(text)
        lab.setObjectName('sectionTitle')
        return lab

    def set_theme(self, theme):
        t = THEMES.get(theme, THEMES[DEFAULT_THEME])
        self._theme = theme
        self.line.set_theme(theme)
        self.weekday.set_theme(theme)
        self.top10.set_theme(theme)
        for c in (self.card_today, self.card_week, self.card_month, self.card_peak):
            c.set_accent(t['accent'])

    def set_snapshot(self, snap):
        """snap: {today_total, week_total, month_total, peak:(day,total)|None,
                  today_mouse, week_mouse, month_mouse,
                  recent7:[(day,total|None)], recent7_mouse:[(day,total|None)],
                  weekday:[7], top10:[(label,n)]}
        口径约定：xxx_total 为键盘数，鼠标数单独给。"""
        self.card_today.set_value(str(snap['today_total']))
        self.card_today.set_sub(f"鼠标 {snap.get('today_mouse', 0)}")
        self.card_week.set_value(str(snap['week_total']))
        self.card_week.set_sub(f"鼠标 {snap.get('week_mouse', 0)}")
        self.card_month.set_value(str(snap['month_total']))
        self.card_month.set_sub(f"鼠标 {snap.get('month_mouse', 0)}")
        peak = snap.get('peak')
        self.card_peak.set_value(f"{peak[1]}  ({peak[0][5:]})" if peak else '—')
        self.card_peak.set_sub('键盘口径')
        self.line.set_data(snap['recent7'], snap.get('recent7_mouse'))
        self.weekday.set_data(snap['weekday'])
        self.top10.set_data(snap['top10'])
