# -*- coding: utf-8 -*-
# 哒哒 M1 沙箱冒烟：QT_QPA_PLATFORM=offscreen 下构建主窗口，
# 验 6 套布局加载、范围切换、四视图刷新、托盘缺失时降级，不弹真实窗口。
#
# 运行：D:\anaconda3\python.exe 测试脚本\test_m1_gui.py -v
import os
import sys
import tempfile
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

from src.app import qt_env  # noqa: F401  ICU 预载必须先于 PyQt6
from PyQt6.QtWidgets import QApplication

from src.app.gui import MainWindow
from src.app.widgets import load_layouts, build_vk_names, heat_color
from src.driver.kbd_hook import KeyboardHook
from src.driver.storage import Storage
from src.service.counter import CounterService


class _NullHook:
    """不装真钩子的桩：GUI 测试不需要驱动。"""

    def drain(self):
        return []

    def stop(self):
        pass


class TestLayouts(unittest.TestCase):
    def test_six_layouts_loaded(self):
        layouts = load_layouts()
        self.assertEqual(len(layouts), 6)
        for lay in layouts:
            self.assertTrue(lay['keys'], lay['id'])
            for k in lay['keys']:
                self.assertGreater(k['w'], 0)
                self.assertGreater(k['h'], 0)
        counts = {lay['id']: len(lay['keys']) for lay in layouts}
        self.assertEqual(counts['full104'], 104)
        self.assertEqual(counts['tkl87'], 87)

    def test_vk_names_and_heat_color(self):
        names = build_vk_names(load_layouts())
        self.assertEqual(names[0x41], 'A')
        self.assertEqual(names[0x20], 'Space')
        # 鼠标虚拟键也在名称表里（排行/提示用）
        from src.driver.kbd_hook import (VK_MOUSE_L, VK_MOUSE_R, VK_MOUSE_M,
                                         VK_MOUSE_WHEEL)
        self.assertEqual(names[VK_MOUSE_L], '鼠标左键')
        self.assertEqual(names[VK_MOUSE_R], '鼠标右键')
        self.assertEqual(names[VK_MOUSE_M], '鼠标中键')
        self.assertEqual(names[VK_MOUSE_WHEEL], '滚轮滚动')
        # 默认主题（蜜桃橘）：冷端奶油、热端柔和橘（不再是刺眼大红）
        self.assertEqual(heat_color(0.0).name(), '#f3ead9')
        self.assertEqual(heat_color(1.0).name(), '#ff9671')
        self.assertEqual(heat_color(1.0, '天空蓝').name(), '#5ea4f5')
        heat_color(2.0)  # 越界不炸即可

    def test_wheel_ticks(self):
        from src.driver.kbd_hook import wheel_ticks
        self.assertEqual(wheel_ticks(120 << 16), 1)    # 上滚一格
        self.assertEqual(wheel_ticks(((-120) & 0xFFFF) << 16), 1)  # 下滚一格（DWORD 无符号）
        self.assertEqual(wheel_ticks(240 << 16), 2)    # 一次两格
        self.assertEqual(wheel_ticks(40 << 16), 1)     # 高分辨率滚轮不足一格按 1 计


class TestMainWindowOffscreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.storage = Storage(os.path.join(self.tmp.name, 't.db'))
        self.counter = CounterService(self.storage)
        # 自启动测试不碰真实注册表：打桩成内存标志位
        import src.service.autostart as auto
        self._auto_state = {'on': False}
        self._orig_set, self._orig_is = auto.set_enabled, auto.is_enabled
        auto.set_enabled = lambda on: self._auto_state.update(on=bool(on)) or True
        auto.is_enabled = lambda: self._auto_state['on']
        self.win = MainWindow(self.storage, self.counter, _NullHook())

    def tearDown(self):
        import src.service.autostart as auto
        auto.set_enabled, auto.is_enabled = self._orig_set, self._orig_is
        self.win._timer.stop()
        self.win.floatbar.close()
        self.win.close()
        self.win.deleteLater()
        self.storage.close()
        self.tmp.cleanup()

    def _feed(self):
        # 用"今天"造数，保证趋势页/今日累计断言与运行日期无关
        from datetime import datetime, time, date
        ts = datetime.combine(date.today(), time(10, 0, 0)).timestamp()
        self.counter.ingest([(ts, 65), (ts + 1, 65), (ts + 2, 32)])

    def test_window_builds_and_refreshes(self):
        self._feed()
        for i in range(self.win.tabs.count()):
            self.win.tabs.setCurrentIndex(i)
            self.win.refresh_views()  # 每个页签刷新不炸
        self.assertEqual(self.win.layout_combo.count(), 6)
        self.assertEqual(self.win.range_combo.count(), 3)

    def test_layout_switch_persists(self):
        for i in range(6):
            self.win.layout_combo.setCurrentIndex(i)
            self.assertEqual(self.storage.get_setting('layout'),
                             self.win.layout_combo.itemData(i))

    def test_range_switch(self):
        self._feed()
        for i in range(3):
            self.win.range_combo.setCurrentIndex(i)  # 今日/近7天/全部 不炸
        self.assertIn('今日累计：', self.win.today_label.text())

    def test_calendar_shift_month(self):
        y0 = self.win.calendar._year
        self.win.calendar.shift_month(-1)
        self.win.calendar.shift_month(1)
        self.assertEqual(self.win.calendar._year, y0)

    def test_tick_with_null_hook(self):
        self.win._tick()  # 空事件流：不刷新、不炸

    def test_autostart_sync(self):
        # 打桩后的内存自启动：勾选框 ⇄ 浮窗菜单双向同步
        self.assertFalse(self.win.autostart_chk.isChecked())
        self.win.autostart_chk.setChecked(True)
        self.assertTrue(self._auto_state['on'])
        self.assertTrue(self.win.floatbar._autostart_on)
        self.win._on_autostart_toggled(False)
        self.assertFalse(self.win.autostart_chk.isChecked())
        self.assertFalse(self.win.floatbar._autostart_on)

    def test_floatbar_stats(self):
        self._feed()  # 今天打 3 键
        self.win.refresh_views()
        self.assertEqual(self.win.floatbar._today, 3)
        self.assertEqual(len(self.win.floatbar._week), 7)
        self.assertEqual(self.win.floatbar._week[-1], 3)

    def test_floatbar_click_semantics(self):
        # 单击浮窗 → 关闭主窗口；双击浮窗 → 打开主窗口（信号接线验证）
        self.win.show()
        self.win.floatbar.hide_main.emit()
        self.assertFalse(self.win.isVisible())
        self.win.floatbar.open_main.emit()
        self.assertTrue(self.win.isVisible())
        self.win.hide()

    def test_floatbar_doubleclick_not_swallowed(self):
        # 回归：Qt 双击序列 release→doubleClick→release，末次 release 必须被吞掉，
        # 否则主窗口"刚打开又消失"（2026-12-08 用户实测 bug）
        from PyQt6.QtCore import QEvent, QPointF, Qt
        from PyQt6.QtGui import QMouseEvent
        fb = self.win.floatbar
        self.win.show()
        pos, btn = QPointF(5, 5), Qt.MouseButton.LeftButton
        rel = QMouseEvent(QEvent.Type.MouseButtonRelease, pos, btn, btn, Qt.KeyboardModifier.NoModifier)
        dbl = QMouseEvent(QEvent.Type.MouseButtonDblClick, pos, btn, btn, Qt.KeyboardModifier.NoModifier)
        fb.mouseReleaseEvent(rel)          # 第一次松开（会 hide 一次，正常）
        self.assertFalse(self.win.isVisible())
        fb.mouseDoubleClickEvent(dbl)      # 双击 → 打开
        self.assertTrue(self.win.isVisible())
        fb.mouseReleaseEvent(rel)          # 双击序列的末次松开 → 必须被吞掉
        self.assertTrue(self.win.isVisible())
        self.win.hide()

    def test_theme_switch_persists(self):
        self.assertEqual(self.win.theme_combo.count(), 4)
        for i in range(4):
            self.win.theme_combo.setCurrentIndex(i)
            name = self.win.theme_combo.itemText(i)
            self.assertEqual(self.storage.get_setting('theme'), name)
            self.assertEqual(self.win.heatmap._theme, name)

    def test_trend_snapshot(self):
        self._feed()  # 2026-12-08（周二）打 3 键
        self.win.tabs.setCurrentIndex(1)
        self.win.refresh_views()
        snap = self.win.trend
        self.assertEqual(snap.card_today._value.text(), '3')
        # 今天打 3 键 → weekday 分布里"今天对应的星期几"为 3
        from datetime import date
        self.assertEqual(self.storage.weekday_totals()[date.today().weekday()], 3)
        # 7 天窗口内只有今天有数据：前 6 天 None（无记录），今天 0→3
        line_data = snap.line._data
        self.assertEqual(len(line_data), 7)
        self.assertTrue(all(v is None for _, v in line_data[:-1]))
        self.assertEqual(line_data[-1][1], 3)

    def test_heatmap_mouse_cells(self):
        # 喂鼠标事件：热力图出现 4 个鼠标格，顶栏今日累计拆出鼠标数
        from datetime import datetime, time, date
        from src.driver.kbd_hook import (VK_MOUSE_L, VK_MOUSE_R, VK_MOUSE_M,
                                         VK_MOUSE_WHEEL)
        ts = datetime.combine(date.today(), time(10, 0, 0)).timestamp()
        self.counter.ingest([(ts, VK_MOUSE_L), (ts + 1, VK_MOUSE_L),
                             (ts + 2, VK_MOUSE_WHEEL)])
        self.win.tabs.setCurrentIndex(0)
        self.win.range_combo.setCurrentIndex(0)  # 今日
        self.win.refresh_views()
        self.win.show()
        self.win.heatmap.grab()  # 强制渲染一帧（offscreen 下 repaint 不触发 paintEvent）
        cell_vks = {k['vk'] for _, k in self.win.heatmap._cells}
        self.assertLessEqual({VK_MOUSE_L, VK_MOUSE_R, VK_MOUSE_M,
                              VK_MOUSE_WHEEL}, cell_vks)
        self.assertIn('鼠标 3', self.win.today_label.text())
        self.win.hide()


if __name__ == '__main__':
    unittest.main(verbosity=2)
