# 哒哒 计数服务：事件流 → (天, 键) 聚合并落库
from collections import Counter
from datetime import datetime


def _day_of(ts):
    return datetime.fromtimestamp(ts).strftime('%Y-%m-%d')


class CounterService:
    def __init__(self, storage):
        self._storage = storage

    def ingest(self, events):
        """events: [(ts, vk)]。日切分在入库时按事件时间戳取本地日期，跨午夜不错账。"""
        if not events:
            return 0
        agg = Counter()
        for ts, vk in events:
            agg[(_day_of(ts), vk)] += 1
        self._storage.add_counts(dict(agg))
        return len(events)
