# -*- coding: utf-8 -*-
# 迷你浮窗「计数条」：桌面右下角常驻小条，像素风。
# 显示今日次数 + 近 7 天迷你趋势。
# 交互：拖动移位；双击 → 打开主窗口；单击 → 关闭（隐藏）主窗口；
# 右键菜单：打开主界面 / 隐藏浮窗（托盘菜单可再唤出）/ 开机自启动 / 退出。
#
# 为什么不用托盘气泡而做浮窗：托盘图标信息量约等于零，用户要求"方便打开 UI"
# 的同时能瞟一眼今日数据；浮窗贴边后占地 230×64，存在感低于桌宠。
from src.app import qt_env  # noqa: F401  ICU 预载，必须先于 PyQt6
from PyQt6.QtCore import Qt, QPoint, QRect, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QMenu, QWidget

from src.app.widgets import (INK, SUBINK, BG, THEMES, DEFAULT_THEME,
                             _font)

W, H = 230, 64


class FloatBar(QWidget):
    """无边框置顶小条。drag 与 click 用位移阈值区分（<6px 视为点击）。"""

    open_main = pyqtSignal()   # 双击：打开主窗口
    hide_main = pyqtSignal()   # 单击：关闭（隐藏）主窗口
    quit_app = pyqtSignal()    # 右键菜单"退出"
    toggle_autostart = pyqtSignal(bool)  # 右键菜单"开机自启"
    hidden_by_menu = pyqtSignal()    # 右键菜单"隐藏浮窗"：托盘勾选态需要联动取消

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool)  # Tool: 不进任务栏、Alt+Tab 不可见
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setFixedSize(W, H)
        self._today = 0
        self._mouse = 0
        self._week = []      # [int]，近 7 天总量（无记录日补 0，迷你图不区分断线）
        self._theme = THEMES[DEFAULT_THEME]
        self._press_pos = None
        self._moved = False
        self._skip_next_release = False  # 双击后置位，吞掉紧随的 release（见 mouseReleaseEvent）
        self._autostart_on = False
        self._dock_bottom_right()

    # ---- 对外接口 ----

    def set_stats(self, today, week, mouse=0):
        self._today = today      # 键盘口径
        self._mouse = mouse      # 鼠标今日（小字另标）
        self._week = list(week)  # 键盘口径
        self.update()

    def set_theme(self, theme):
        self._theme = THEMES.get(theme, THEMES[DEFAULT_THEME])
        self.update()

    def set_autostart(self, on):
        self._autostart_on = on

    # ---- 初始位置：主屏右下角，留 24px 边距避让任务栏 ----

    def _dock_bottom_right(self):
        screen = QApplication.primaryScreen()
        if screen:
            g = screen.availableGeometry()
            self.move(g.right() - W - 24, g.bottom() - H - 24)

    # ---- 交互 ----

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._press_pos = e.globalPosition().toPoint()
            self._moved = False

    def mouseMoveEvent(self, e):
        if self._press_pos is not None and e.buttons() & Qt.MouseButton.LeftButton:
            delta = e.globalPosition().toPoint() - self._press_pos
            if abs(delta.x()) + abs(delta.y()) > 6:
                self._moved = True
            if self._moved:
                self.move(self.pos() + delta)
                self._press_pos = e.globalPosition().toPoint()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            # Qt 双击序列是 press→release→doubleClick→release：
            # 末次 release 会紧跟在 doubleClick 后，必须吞掉，否则"刚打开又被关掉"
            if self._skip_next_release:
                self._skip_next_release = False
                self._press_pos = None
                return
            if not self._moved:
                self.hide_main.emit()  # 原地单击 → 关闭（隐藏）主窗口
            self._press_pos = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._skip_next_release = True
            self.open_main.emit()  # 双击 → 打开主窗口

    def contextMenuEvent(self, e):
        m = QMenu(self)
        act_open = m.addAction('打开主界面')
        act_hide = m.addAction('隐藏浮窗')
        act_auto = m.addAction('开机自启动')
        act_auto.setCheckable(True)
        act_auto.setChecked(self._autostart_on)
        m.addSeparator()
        act_quit = m.addAction('退出')
        chosen = m.exec(e.globalPos())
        if chosen is act_open:
            self.open_main.emit()
        elif chosen is act_hide:
            self.hide()          # 浮窗隐藏；托盘菜单「浮窗」勾选可再唤出
            self.hidden_by_menu.emit()
        elif chosen is act_auto:
            self.toggle_autostart.emit(act_auto.isChecked())
        elif chosen is act_quit:
            self.quit_app.emit()

    # ---- 绘制（像素风：硬边、深棕描边、假立体）----

    def paintEvent(self, event):
        p = QPainter(self)  # 不开抗锯齿，硬边
        accent = QColor(self._theme['accent'])
        bar = QColor(self._theme['bar'])
        # 外框：奶油底 + 3px 深棕边 + 顶部 2px 高光（与主窗口像素块同语言）
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(BG)
        p.drawRect(0, 0, W, H)
        p.setBrush(QColor(0xFF, 0xFD, 0xF8))
        p.drawRect(3, 3, W - 6, 3)
        p.setPen(QPen(INK, 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(1, 1, W - 3, H - 3)

        # 今日大数字（主题强调色）
        p.setFont(_font('Consolas', 24, bold=True))
        p.setPen(accent)
        p.drawText(QRect(12, 6, 110, 34), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   f'{self._today:,}')
        p.setFont(_font('Microsoft YaHei', 11, bold=True))
        p.setPen(SUBINK)
        p.drawText(QRect(12, 40, 116, 18), Qt.AlignmentFlag.AlignLeft,
                   f'今日键盘  鼠 {self._mouse}')

        # 近 7 天迷你趋势：2px 间隔小柱，贴着右半边底部
        # sqrt 缩放（与热力图同规则）：否则"今天爆量"的日子会把前几天压成看不见的小点
        if self._week:
            import math
            vmax = max(self._week) or 1
            bx, bw, gap = 128, 11, 3
            base_y = H - 12
            for i, v in enumerate(self._week[-7:]):
                bh = max(3, int(30 * math.sqrt(v / vmax)))
                x = bx + i * (bw + gap)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(bar if i < len(self._week[-7:]) - 1 else accent)
                p.drawRect(x, base_y - bh, bw, bh)
                p.setPen(QPen(INK, 1))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRect(x, base_y - bh, bw, bh)
        p.setFont(_font('Microsoft YaHei', 10, bold=True))
        p.setPen(SUBINK)
        p.drawText(QRect(126, 6, W - 136, 16), Qt.AlignmentFlag.AlignLeft, '近 7 天')
        p.end()
