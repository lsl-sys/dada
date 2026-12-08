# 哒哒 M0 输入钩子驱动层：键盘 + 鼠标（左/右/中键点击、滚轮格数）
#
# 纪律（QuickStart 9.2 精神）：钩子回调里只做内存自增，
# 禁止 IO / 打印 / 锁竞争——回调拖慢会被 Windows 按 LowLevelHooksTimeout 摘钩子。
import ctypes
import threading
import time
from collections import deque
from ctypes import wintypes

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
HC_ACTION = 0
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012
WM_LBUTTONDOWN = 0x0201
WM_RBUTTONDOWN = 0x0204
WM_MBUTTONDOWN = 0x0207
WM_MOUSEWHEEL = 0x020A

# 鼠标事件借用 vk 通道入库：取 ≥0x1000 的虚拟码，与真实键盘 VK（≤0xFE）永不冲突
VK_MOUSE_L = 0x1001
VK_MOUSE_R = 0x1002
VK_MOUSE_M = 0x1003
VK_MOUSE_WHEEL = 0x1004

_MOUSE_BUTTON_VK = {
    WM_LBUTTONDOWN: VK_MOUSE_L,
    WM_RBUTTONDOWN: VK_MOUSE_R,
    WM_MBUTTONDOWN: VK_MOUSE_M,
}


def wheel_ticks(mouse_data):
    """WM_MOUSEWHEEL 的 mouseData 高 16 位是带符号 delta（一格 = 120）。
    方向不计（上滚下滚都算滚了），高分辨率滚轮一次事件不足一格时按 1 格计。"""
    delta = ctypes.c_int16(mouse_data >> 16).value
    return max(1, abs(delta) // 120)

user32 = ctypes.WinDLL('user32', use_last_error=True)
kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ('vkCode', wintypes.DWORD),
        ('scanCode', wintypes.DWORD),
        ('flags', wintypes.DWORD),
        ('time', wintypes.DWORD),
        ('dwExtraInfo', ctypes.c_size_t),
    ]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ('pt', wintypes.POINT),
        ('mouseData', wintypes.DWORD),
        ('flags', wintypes.DWORD),
        ('time', wintypes.DWORD),
        ('dwExtraInfo', ctypes.c_size_t),
    ]


# QuickStart 6.5：64 位下 LRESULT/HHOOK 是 64 位指针，restype/argtypes 必须显式配齐，
# 否则指针被截断成 32 位直接跳飞。
HOOKPROC = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.SetWindowsHookExW.argtypes = (ctypes.c_int, HOOKPROC, ctypes.c_void_p, wintypes.DWORD)
user32.CallNextHookEx.restype = ctypes.c_ssize_t
user32.CallNextHookEx.argtypes = (ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
user32.UnhookWindowsHookEx.argtypes = (ctypes.c_void_p,)
user32.PostThreadMessageW.restype = wintypes.BOOL
user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
kernel32.GetModuleHandleW.restype = ctypes.c_void_p
kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)


class KeyPressDetector:
    """把 keydown/keyup 消息流折成"一次敲击"：按住连发只算一次。

    纯逻辑无 Win32 依赖，供单元测试直接喂假消息。
    """

    def __init__(self):
        self._down = bytearray(256)

    def feed(self, msg, vk):
        """返回 True 表示产生了新的一次敲击。"""
        if vk >= 256:
            return False
        if msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
            if not self._down[vk]:
                self._down[vk] = 1
                return True
            return False
        if msg in (WM_KEYUP, WM_SYSKEYUP):
            self._down[vk] = 0
        return False


class KeyboardHook:
    """WH_KEYBOARD_LL + WH_MOUSE_LL 双全局钩子，共用一条事件队列与钩子线程。
    事件先进 deque，由上层定时 drain，回调不做任何重活。"""

    def __init__(self):
        self._events = deque()
        self._detector = KeyPressDetector()
        self._hook = None
        self._mouse_hook = None
        self._thread = None
        self._tid = None
        self._proc = HOOKPROC(self._hook_proc)  # 持引用防 GC 回收回调
        self._mouse_proc = HOOKPROC(self._mouse_hook_proc)

    def _hook_proc(self, nCode, wParam, lParam):
        if nCode == HC_ACTION:
            kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if self._detector.feed(wParam, kb.vkCode):
                self._events.append((time.time(), int(kb.vkCode)))
        return user32.CallNextHookEx(None, nCode, wParam, lParam)

    def _mouse_hook_proc(self, nCode, wParam, lParam):
        if nCode == HC_ACTION:
            vk = _MOUSE_BUTTON_VK.get(wParam)
            if vk is not None:
                # 鼠标没有连发，一次 DOWN 就是一次点击
                self._events.append((time.time(), vk))
            elif wParam == WM_MOUSEWHEEL:
                ms = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                n = wheel_ticks(ms.mouseData)
                ts = time.time()
                for _ in range(n):
                    self._events.append((ts, VK_MOUSE_WHEEL))
        return user32.CallNextHookEx(None, nCode, wParam, lParam)

    def _loop(self):
        self._tid = kernel32.GetCurrentThreadId()
        hmod = kernel32.GetModuleHandleW(None)
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, hmod, 0)
        # 鼠标钩子装不上不致命：键盘统计照常，只丢鼠标数据
        self._mouse_hook = user32.SetWindowsHookExW(
            WH_MOUSE_LL, self._mouse_proc, hmod, 0)
        if not self._hook:
            self._tid = None
            raise OSError(ctypes.get_last_error(), 'SetWindowsHookExW failed')
        msg = wintypes.MSG()
        # LL 钩子只在装它的线程跑消息循环时才被调用
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
        user32.UnhookWindowsHookEx(self._hook)
        if self._mouse_hook:
            user32.UnhookWindowsHookEx(self._mouse_hook)
        self._hook = None
        self._mouse_hook = None
        self._tid = None

    def start(self):
        if self._thread is not None:
            raise RuntimeError('hook already started')
        self._thread = threading.Thread(target=self._loop, daemon=True, name='kbd-hook')
        self._thread.start()
        # 等钩子真正装上再返回，调用方立刻敲键才不丢
        while self._tid is None and self._thread.is_alive():
            time.sleep(0.01)
        if self._tid is None:
            raise RuntimeError('hook thread failed to install')

    def stop(self):
        if self._thread is None:
            return
        if self._tid is not None:
            user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
        self._thread.join(timeout=3)
        self._thread = None

    def drain(self):
        """取走并清空缓冲的事件 [(ts, vk), ...]。deque.popleft 单操作原子，不加锁。"""
        out = []
        while True:
            try:
                out.append(self._events.popleft())
            except IndexError:
                return out
