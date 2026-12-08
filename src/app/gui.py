# -*- coding: utf-8 -*-
# 哒哒 GUI 入口：主窗口（热力图 / 趋势 / 月历 / 排行）+ 托盘常驻。
#
# 运行：D:\anaconda3\python.exe src\app\gui.py
# 注意：第一行可执行代码必须是 ICU 预载（见 qt_env.py 注释），否则 QtCore DLL 加载失败。
import os
import sys
from datetime import date, timedelta

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from src.app import qt_env  # noqa: F401  ICU 预载，必须先于 PyQt6
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (QApplication, QCheckBox, QComboBox, QHBoxLayout,
                               QLabel, QMainWindow, QMenu, QPushButton,
                               QSystemTrayIcon, QTabWidget, QVBoxLayout, QWidget)

from src.app.floatbar import FloatBar
from src.app.widgets import (CalendarWidget, HeatmapWidget, RankWidget,
                             TrendPage, THEMES, DEFAULT_THEME, MOUSE_NAMES,
                             build_vk_names, load_layouts)
from src.driver.kbd_hook import KeyboardHook
from src.driver.storage import Storage
from src.service import autostart
from src.service.counter import CounterService

# 打包后数据库落在 exe 同级 data\（便携，随文件夹整体搬走）；开发态落项目根 data\
_BASE = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else _ROOT
DB_PATH = os.path.join(_BASE, 'data', 'keystrokes.db')
RANGES = ['今日', '近 7 天', '全部']


PIXEL_QSS = """
* { font-family: 'Microsoft YaHei'; color: #5B4A42; }
QMainWindow, QWidget { background: #FFF7EA; }
QTabWidget::pane { border: 3px solid #5B4A42; top: -3px; background: #FFF7EA; }
QTabBar::tab {
  background: #F3EAD9; border: 3px solid #5B4A42; border-bottom: none;
  padding: 6px 18px; margin-right: 4px; font-weight: bold;
}
QTabBar::tab:selected { background: #FFC46B; }
QTabBar::tab:hover:!selected { background: #FFE9A8; }
QComboBox, QPushButton {
  background: #FFFDF8; border: 3px solid #5B4A42;
  padding: 4px 12px; font-weight: bold; min-height: 20px;
}
QComboBox:hover, QPushButton:hover { background: #FFE9A8; }
QPushButton:pressed { background: #FFC46B; }
QComboBox QAbstractItemView {
  background: #FFFDF8; border: 3px solid #5B4A42;
  selection-background-color: #FFC46B; selection-color: #5B4A42;
}
QLabel { font-weight: bold; background: transparent; }
QCheckBox { font-weight: bold; spacing: 6px; background: transparent; }
QCheckBox::indicator {
  width: 16px; height: 16px; border: 3px solid #5B4A42; background: #FFFDF8;
}
QCheckBox::indicator:checked { background: #FFC46B; }
QFrame#card { background: #FFFDF8; border: 3px solid #5B4A42; }
QLabel#cardTitle { color: #8A7A6E; font-size: 12px; }
QLabel#sectionTitle { font-size: 14px; padding-left: 2px; }
QToolTip {
  background: #FFFDF8; color: #5B4A42; border: 2px solid #5B4A42;
  padding: 4px 8px; font-weight: bold;
}
"""


def make_tray_icon():
    """程序生成托盘图标，避免引入图片资源文件。"""
    from PyQt6.QtGui import QPen
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(0xFF, 0xB2, 0x6B))
    p.setPen(QPen(QColor(0x5B, 0x4A, 0x42), 3))
    p.drawRoundedRect(6, 6, 52, 52, 10, 10)
    f = p.font()
    f.setPixelSize(28)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, '哒')
    p.end()
    return QIcon(pm)


class MainWindow(QMainWindow):
    def __init__(self, storage, counter, hook):
        super().__init__()
        self._storage = storage
        self._counter = counter
        self._hook = hook
        self._layouts = load_layouts()
        self._vk_names = build_vk_names(self._layouts)

        self.setWindowTitle('哒哒 — 键鼠敲击统计')
        self.resize(980, 560)

        # 顶栏：布局切换 + 统计范围 + 今日累计
        self.layout_combo = QComboBox()
        for lay in self._layouts:
            self.layout_combo.addItem(lay['name'], lay['id'])
        saved = self._storage.get_setting('layout', 'full104')
        idx = self.layout_combo.findData(saved)
        self.layout_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.layout_combo.currentIndexChanged.connect(self._on_layout_changed)

        self.range_combo = QComboBox()
        self.range_combo.addItems(RANGES)
        self.range_combo.currentIndexChanged.connect(self.refresh_views)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(list(THEMES.keys()))
        saved_theme = self._storage.get_setting('theme', DEFAULT_THEME)
        idx = self.theme_combo.findText(saved_theme)
        self.theme_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.theme_combo.currentTextChanged.connect(self._on_theme_changed)

        self.autostart_chk = QCheckBox('开机自启')
        self.autostart_chk.setChecked(autostart.is_enabled())
        self.autostart_chk.toggled.connect(self._on_autostart_toggled)

        self.today_label = QLabel()
        calendar_hint = QLabel('翻月：')
        self.prev_btn = QPushButton('‹')
        self.next_btn = QPushButton('›')
        self.prev_btn.setFixedWidth(32)
        self.next_btn.setFixedWidth(32)
        self.prev_btn.clicked.connect(lambda: self.calendar.shift_month(-1))
        self.next_btn.clicked.connect(lambda: self.calendar.shift_month(1))

        top = QHBoxLayout()
        top.addWidget(QLabel('布局：'))
        top.addWidget(self.layout_combo)
        top.addSpacing(12)
        top.addWidget(QLabel('范围：'))
        top.addWidget(self.range_combo)
        top.addSpacing(12)
        top.addWidget(QLabel('配色：'))
        top.addWidget(self.theme_combo)
        top.addSpacing(12)
        top.addWidget(self.autostart_chk)
        top.addStretch(1)
        top.addWidget(calendar_hint)
        top.addWidget(self.prev_btn)
        top.addWidget(self.next_btn)
        top.addSpacing(12)
        top.addWidget(self.today_label)

        # 四个视图页
        self.heatmap = HeatmapWidget()
        self.trend = TrendPage()
        self.calendar = CalendarWidget()
        self.rank = RankWidget()
        self.calendar.month_changed.connect(self._refresh_calendar)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.heatmap, '热力图')
        self.tabs.addTab(self.trend, '趋势视图')
        self.tabs.addTab(self.calendar, '月历')
        self.tabs.addTab(self.rank, '按键排行')
        self.tabs.currentChanged.connect(self.refresh_views)

        central = QWidget()
        vbox = QVBoxLayout(central)
        vbox.addLayout(top)
        vbox.addWidget(self.tabs, 1)
        self.setCentralWidget(central)

        # 迷你浮窗：与主窗口平级的常驻入口
        self.floatbar = FloatBar()
        self.floatbar.open_main.connect(self._show_main)
        self.floatbar.hide_main.connect(self.hide)
        self.floatbar.quit_app.connect(QApplication.quit)
        self.floatbar.toggle_autostart.connect(self._on_autostart_toggled)
        self.floatbar.set_autostart(self.autostart_chk.isChecked())

        self._apply_theme(self.theme_combo.currentText())
        # 下拉框初始值不触发 changed 信号，初始主题需显式落库一次
        self._storage.set_setting('theme', self.theme_combo.currentText())
        self._on_layout_changed()  # 初始加载布局 + 全量刷新

        # 计数管线：1s 定时 drain → ingest → 刷新
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ---- 数据刷新 ----

    def _today(self):
        return date.today().strftime('%Y-%m-%d')

    def _counts_for_range(self):
        """顶栏"范围"作用于热力图与排行。"""
        r = self.range_combo.currentIndex()
        if r == 0:
            return self._storage.day_counts(self._today())
        if r == 1:
            start = (date.today() - timedelta(days=6)).strftime('%Y-%m-%d')
            return self._storage.range_key_counts(start, self._today())
        return self._storage.all_key_counts()

    def _on_layout_changed(self):
        lay = self._layouts[self.layout_combo.currentIndex()]
        self.heatmap.set_layout(lay)
        self._storage.set_setting('layout', lay['id'])
        self.refresh_views()

    def _on_theme_changed(self, theme):
        self._storage.set_setting('theme', theme)
        self._apply_theme(theme)

    def _apply_theme(self, theme):
        for w in (self.heatmap, self.calendar, self.rank, self.trend):
            w.set_theme(theme)
        self.floatbar.set_theme(theme)

    def _on_autostart_toggled(self, on):
        # 顶栏勾选框与浮窗右键菜单双向同步；写注册表失败（非 Windows）则回滚勾选
        ok = autostart.set_enabled(bool(on))
        if not ok:
            on = False
        self.autostart_chk.blockSignals(True)
        self.autostart_chk.setChecked(bool(on))
        self.autostart_chk.blockSignals(False)
        self.floatbar.set_autostart(bool(on))

    def _show_main(self):
        self.showNormal()
        self.activateWindow()

    def _toggle_visible(self):
        if self.isVisible():
            self.hide()
        else:
            self._show_main()

    def _refresh_heatmap(self):
        self.heatmap.set_counts(self._counts_for_range())

    def _refresh_trend(self):
        today = date.today()
        today_s = today.strftime('%Y-%m-%d')
        # 近 7 天：键盘/鼠标两条序列；历史日无记录 → None（折线断点），今天无记录 → 0
        start7 = today - timedelta(days=6)

        def series(kind):
            totals = dict(self._storage.range_totals(
                start7.strftime('%Y-%m-%d'), today_s, kind=kind))
            out = []
            for i in range(7):
                d = (start7 + timedelta(days=i)).strftime('%Y-%m-%d')
                v = totals.get(d)
                out.append((d, 0 if (v is None and d == today_s) else v))
            return out

        recent7 = series('kbd')
        recent7_mouse = series('mouse')
        # 本周（周一起）/ 本月（自然月）：键盘、鼠标分开合计
        week_start = (today - timedelta(days=today.weekday())).strftime('%Y-%m-%d')
        week_total = sum(t for _, t in self._storage.range_totals(week_start, today_s, kind='kbd'))
        week_mouse = sum(t for _, t in self._storage.range_totals(week_start, today_s, kind='mouse'))
        month = self._storage.month_counts(today_s[:7], kind='kbd')
        month_mouse = sum(self._storage.month_counts(today_s[:7], kind='mouse').values())
        month_total = sum(month.values())
        peak = max(month.items(), key=lambda kv: kv[1]) if month else None
        # 本周 TOP 10（键鼠混排，名称可辨）
        wk = self._storage.range_key_counts(week_start, today_s)
        top = sorted(wk.items(), key=lambda kv: kv[1], reverse=True)[:10]
        self.trend.set_snapshot({
            'today_total': self._storage.day_total(today_s, kind='kbd'),
            'today_mouse': self._storage.day_total(today_s, kind='mouse'),
            'week_total': week_total,
            'week_mouse': week_mouse,
            'month_total': month_total,
            'month_mouse': month_mouse,
            'peak': peak,
            'recent7': recent7,
            'recent7_mouse': recent7_mouse,
            'weekday': self._storage.weekday_totals(kind='kbd'),
            'top10': [(self._vk_names.get(vk, f'0x{vk:02X}'), n) for vk, n in top],
        })

    def _refresh_calendar(self):
        # 月历热力按键盘口径（鼠标量小且会染色失真）
        self.calendar.set_counts(
            self._storage.month_counts(self.calendar.current_month_prefix(),
                                       kind='kbd'))

    def _refresh_rank(self):
        counts = self._counts_for_range()
        top = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:15]
        self.rank.set_data([(self._vk_names.get(vk, f'0x{vk:02X}'), n)
                            for vk, n in top])

    def refresh_views(self):
        self._refresh_floatbar()
        today_counts = self._storage.day_counts(self._today())
        kbd_total = sum(n for vk, n in today_counts.items() if vk not in MOUSE_NAMES)
        mouse_total = sum(n for vk, n in today_counts.items() if vk in MOUSE_NAMES)
        self.today_label.setText(f"今日：键盘 {kbd_total} · 鼠标 {mouse_total}")
        idx = self.tabs.currentIndex()
        if idx == 0:
            self._refresh_heatmap()
        elif idx == 1:
            self._refresh_trend()
        elif idx == 2:
            self._refresh_calendar()
        else:
            self._refresh_rank()

    def _refresh_floatbar(self):
        """浮窗数据与主窗口共用一次刷新时机（1s tick）。
        口径：大数字与近 7 天柱 = 键盘；鼠标今日数小字另标。"""
        end = date.today()
        start = end - timedelta(days=6)
        totals = dict(self._storage.range_totals(
            start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d'), kind='kbd'))
        week = [totals.get((start + timedelta(days=i)).strftime('%Y-%m-%d'), 0)
                for i in range(7)]
        today_s = end.strftime('%Y-%m-%d')
        self.floatbar.set_stats(self._storage.day_total(today_s, kind='kbd'),
                                week,
                                self._storage.day_total(today_s, kind='mouse'))

    def _tick(self):
        n = self._counter.ingest(self._hook.drain())
        if n:
            self.refresh_views()

    # ---- 托盘 / 关闭 ----

    def closeEvent(self, event):
        # 有关闭按钮时藏到托盘而不是退出（托盘菜单里的"退出"才真退）
        if getattr(self, '_tray', None) is not None:
            event.ignore()
            self.hide()
        else:
            super().closeEvent(event)


def _trace(msg):
    if os.environ.get('DADA_DEBUG'):
        print('[dada]', msg, flush=True)


def main():
    _trace('main: enter')
    app = QApplication(sys.argv)
    _trace('QApplication created')
    app.setQuitOnLastWindowClosed(False)  # 关窗进托盘，进程由托盘"退出"结束
    app.setStyleSheet(PIXEL_QSS)

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    _trace('makedirs ok -> ' + os.path.dirname(DB_PATH))
    storage = Storage(DB_PATH)
    _trace('storage ok -> ' + DB_PATH)
    counter = CounterService(storage)
    hook = KeyboardHook()
    hook.start()
    _trace('hook started')

    win = MainWindow(storage, counter, hook)
    win.setWindowIcon(make_tray_icon())

    tray = None
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray = QSystemTrayIcon(make_tray_icon(), app)
        menu = QMenu()
        act_show = QAction('显示主界面', menu)
        act_float = QAction('浮窗', menu)
        act_float.setCheckable(True)
        act_float.setChecked(True)  # 启动时浮窗默认可见
        act_quit = QAction('退出', menu)
        act_show.triggered.connect(lambda: (win.showNormal(), win.activateWindow()))
        act_float.toggled.connect(
            lambda on: win.floatbar.show() if on else win.floatbar.hide())
        win.floatbar.hidden_by_menu.connect(
            lambda: act_float.setChecked(False))
        act_quit.triggered.connect(app.quit)
        menu.addAction(act_show)
        menu.addAction(act_float)
        menu.addAction(act_quit)
        tray.setContextMenu(menu)
        tray.activated.connect(
            lambda reason: (win.showNormal(), win.activateWindow())
            if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        tray.setToolTip('哒哒 — 键盘敲击统计')
        tray.show()
        win._tray = tray

    win.show()  # 主窗口必须显式 show，否则进程活着但用户什么都看不到
    win.floatbar.show()
    _trace('windows shown')
    if '--minimized' in sys.argv:
        # 开机自启场景：主窗静默藏起，留浮窗 + 托盘作入口
        win.hide()
    rc = app.exec()
    hook.stop()
    storage.close()
    return rc


if __name__ == '__main__':
    sys.exit(main())
