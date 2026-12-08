# 哒哒 存储层：SQLite 单文件，按天 × 按键聚合
import sqlite3
import threading

_SCHEMA = """
CREATE TABLE IF NOT EXISTS keystrokes (
  day    TEXT NOT NULL,
  vk     INTEGER NOT NULL,
  count  INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, vk)
);
CREATE TABLE IF NOT EXISTS settings (
  key   TEXT PRIMARY KEY,
  value TEXT
);
"""


class Storage:
    """线程安全：所有写经一把锁串行化。读查询按需调用方自己注意时机。"""

    def __init__(self, path):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.executescript(_SCHEMA)

    def close(self):
        with self._lock:
            self._conn.close()

    def add_counts(self, counts):
        """counts: {(day_str, vk): n}，累加进库。"""
        rows = [(d, v, n) for (d, v), n in counts.items()]
        if not rows:
            return
        with self._lock:
            with self._conn:
                self._conn.executemany(
                    "INSERT INTO keystrokes(day, vk, count) VALUES(?,?,?) "
                    "ON CONFLICT(day, vk) DO UPDATE SET count = count + excluded.count",
                    rows)

    def day_counts(self, day):
        """某天 {vk: count}"""
        cur = self._conn.execute(
            "SELECT vk, count FROM keystrokes WHERE day = ?", (day,))
        return dict(cur.fetchall())

    # 键盘/鼠标分口径：鼠标虚拟键 ≥0x1000（见 driver.kbd_hook），查询按 vk 区间过滤
    _KIND_SQL = {'all': '', 'kbd': ' AND vk < 4096', 'mouse': ' AND vk >= 4096'}

    def _kind(self, kind):
        return self._KIND_SQL.get(kind, '')

    def day_total(self, day, kind='all'):
        cond = self._kind(kind)
        cur = self._conn.execute(
            "SELECT COALESCE(SUM(count), 0) FROM keystrokes WHERE day = ?" + cond,
            (day,))
        return cur.fetchone()[0]

    def range_totals(self, start_day, end_day, kind='all'):
        """[start, end] 闭区间 [(day, total)]，供 7 天趋势。"""
        cond = self._kind(kind)
        cur = self._conn.execute(
            "SELECT day, SUM(count) FROM keystrokes WHERE day BETWEEN ? AND ?" + cond +
            " GROUP BY day ORDER BY day", (start_day, end_day))
        return cur.fetchall()

    def month_counts(self, month_prefix, kind='all'):
        """month_prefix='YYYY-MM' → {day: total}，供热力日历。"""
        cond = self._kind(kind)
        cur = self._conn.execute(
            "SELECT day, SUM(count) FROM keystrokes WHERE day LIKE ?" + cond +
            " GROUP BY day", (month_prefix + '-%',))
        return dict(cur.fetchall())

    def top_keys(self, day=None, limit=10):
        """热门键 [(vk, total)]；day=None 表示全部时间。"""
        if day is None:
            cur = self._conn.execute(
                "SELECT vk, SUM(count) AS t FROM keystrokes "
                "GROUP BY vk ORDER BY t DESC LIMIT ?", (limit,))
        else:
            cur = self._conn.execute(
                "SELECT vk, count FROM keystrokes WHERE day = ? "
                "ORDER BY count DESC LIMIT ?", (day, limit))
        return cur.fetchall()

    def range_key_counts(self, start_day, end_day):
        """[start, end] 闭区间 {vk: total}，供热力图"近 7 天"档。"""
        cur = self._conn.execute(
            "SELECT vk, SUM(count) FROM keystrokes WHERE day BETWEEN ? AND ? "
            "GROUP BY vk", (start_day, end_day))
        return dict(cur.fetchall())

    def all_key_counts(self):
        """全部时间 {vk: total}，供热力图"全部"档。"""
        cur = self._conn.execute(
            "SELECT vk, SUM(count) FROM keystrokes GROUP BY vk")
        return dict(cur.fetchall())

    def weekday_totals(self, kind='all'):
        """按星期几聚合历史总量 [周一..周日]，供趋势页"星期几分布"图。"""
        cond = self._kind(kind)
        cur = self._conn.execute(
            "SELECT CAST(strftime('%w', day) AS INTEGER) w, SUM(count) "
            "FROM keystrokes WHERE 1=1" + cond + " GROUP BY w")
        out = [0] * 7
        for w, t in cur.fetchall():
            out[(w + 6) % 7] = t  # sqlite %w: 0=周日 → 转成周一开头
        return out

    def get_setting(self, key, default=None):
        cur = self._conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,))
        row = cur.fetchone()
        return row[0] if row else default

    def set_setting(self, key, value):
        with self._lock:
            with self._conn:
                self._conn.execute(
                    "INSERT INTO settings(key, value) VALUES(?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, value))
