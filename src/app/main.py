# 哒哒 M0 命令行入口【用户手动复核用】
#
# 真实键盘冒烟：运行后正常打字，每 2 秒落一次库并打印今日总数，Ctrl+C 结束。
# 自动化测试不走这里（合成输入禁令，QuickStart 6.5/7.2），这里靠真人敲。
import os
import sys
import time
from datetime import datetime

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _ROOT)

from src.driver.kbd_hook import KeyboardHook
from src.driver.storage import Storage
from src.service.counter import CounterService

VK_NAMES = {32: 'Space', 13: 'Enter', 8: 'Backspace', 9: 'Tab'}


def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_ROOT, 'data', 'stats.db')
    storage = Storage(db_path)
    counter = CounterService(storage)
    hook = KeyboardHook()
    hook.start()
    print(f'[dada] hook on, db={db_path}')
    print('[dada] 随便敲键盘，Ctrl+C 结束')
    try:
        while True:
            time.sleep(2)
            n = counter.ingest(hook.drain())
            if n:
                today = datetime.now().strftime('%Y-%m-%d')
                total = storage.day_total(today)
                print(f'[dada] +{n} 次，今日累计 {total}')
    except KeyboardInterrupt:
        pass
    finally:
        hook.stop()
        n = counter.ingest(hook.drain())
        today = datetime.now().strftime('%Y-%m-%d')
        counts = storage.day_counts(today)
        top = sorted(counts.items(), key=lambda kv: -kv[1])[:5]
        top_str = ', '.join(f'{VK_NAMES.get(vk, chr(vk) if 32 <= vk < 127 else hex(vk))}={c}'
                            for vk, c in top)
        print(f'[dada] 结束。本次收尾 +{n}，今日总 {storage.day_total(today)}，TOP5: {top_str}')
        storage.close()


if __name__ == '__main__':
    main()
