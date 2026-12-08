# 哒哒 M0 沙箱单测：只验确定性逻辑（合成消息流，不发真实/合成键盘输入）
#
# 运行：D:\anaconda3\python.exe 测试脚本\test_m0_counter.py -v
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

from src.driver.kbd_hook import (
    KeyPressDetector, KeyboardHook, WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP)
from src.driver.storage import Storage
from src.service.counter import CounterService


class TestKeyPressDetector(unittest.TestCase):
    def test_press_release_press_counts_two(self):
        d = KeyPressDetector()
        self.assertTrue(d.feed(WM_KEYDOWN, 65))    # 按下 A → 1 次
        self.assertFalse(d.feed(WM_KEYDOWN, 65))   # 按住连发 → 不算
        self.assertFalse(d.feed(WM_KEYDOWN, 65))
        d.feed(WM_KEYUP, 65)
        self.assertTrue(d.feed(WM_KEYDOWN, 65))    # 再按 → 第 2 次

    def test_syskey_and_distinct_keys(self):
        d = KeyPressDetector()
        self.assertTrue(d.feed(WM_SYSKEYDOWN, 18))  # Alt
        self.assertTrue(d.feed(WM_KEYDOWN, 32))     # Space 同时按下互不干扰
        d.feed(WM_SYSKEYUP, 18)
        self.assertTrue(d.feed(WM_SYSKEYDOWN, 18))

    def test_out_of_range_vk_ignored(self):
        d = KeyPressDetector()
        self.assertFalse(d.feed(WM_KEYDOWN, 300))


class TestStorageAndCounter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.storage = Storage(os.path.join(self.tmp.name, 't.db'))
        self.counter = CounterService(self.storage)

    def tearDown(self):
        self.storage.close()
        self.tmp.cleanup()

    def test_upsert_accumulates(self):
        self.storage.add_counts({('2026-12-08', 65): 3})
        self.storage.add_counts({('2026-12-08', 65): 2})
        self.assertEqual(self.storage.day_counts('2026-12-08'), {65: 5})
        self.assertEqual(self.storage.day_total('2026-12-08'), 5)

    def test_day_boundary_split(self):
        # 跨午夜：同一键在 23:59:59 和 00:00:01 必须落两天
        t1 = datetime(2026, 12, 7, 23, 59, 59).timestamp()
        t2 = datetime(2026, 12, 8, 0, 0, 1).timestamp()
        n = self.counter.ingest([(t1, 65), (t1, 65), (t2, 65)])
        self.assertEqual(n, 3)
        self.assertEqual(self.storage.day_counts('2026-12-07'), {65: 2})
        self.assertEqual(self.storage.day_counts('2026-12-08'), {65: 1})

    def test_queries(self):
        self.counter.ingest([
            (datetime(2026, 12, 1).timestamp(), 32),
            (datetime(2026, 12, 3).timestamp(), 32),
            (datetime(2026, 12, 3).timestamp(), 65),
        ])
        self.assertEqual(self.storage.range_totals('2026-12-01', '2026-12-07'),
                         [('2026-12-01', 1), ('2026-12-03', 2)])
        self.assertEqual(self.storage.month_counts('2026-12'),
                         {'2026-12-01': 1, '2026-12-03': 2})
        self.assertEqual(self.storage.top_keys(), [(32, 2), (65, 1)])
        self.assertEqual(self.storage.top_keys(day='2026-12-03'), [(32, 1), (65, 1)])

    def test_ingest_empty(self):
        self.assertEqual(self.counter.ingest([]), 0)


class TestHookLifecycle(unittest.TestCase):
    """真机装/摘钩子（不注入任何按键），验驱动在本机可用。"""

    def test_start_stop(self):
        hook = KeyboardHook()
        hook.start()
        self.assertTrue(hook._thread.is_alive())
        time.sleep(0.2)
        thread = hook._thread          # stop() 会清空 _thread，先存引用再验线程退出
        hook.stop()
        self.assertFalse(thread.is_alive())
        self.assertEqual(hook.drain(), [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
