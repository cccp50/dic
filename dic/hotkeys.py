"""Global dictation key via a low-level keyboard hook (WH_KEYBOARD_LL).

One mode only: hold a key to record, release to stop and transcribe.
Клавиша по умолчанию — правый контроль.

Runs in its own thread; callbacks are marshalled onto a dispatcher thread
so the hook itself stays fast (the OS hates slow hooks).
"""

import ctypes
import ctypes.wintypes as wt
import queue
import sys
import threading
import time

from .log import log

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012
LLKHF_INJECTED = 0x10

VK_CAPITAL = 0x14
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_SPACE = 0x20
VK_PAUSE = 0x13
VK_SCROLL = 0x91
VK_F9 = 0x78

KEY_CHOICES: dict[str, int | None] = {
    "rctrl": VK_RCONTROL,
    "lctrl": VK_LCONTROL,
    "capslock": VK_CAPITAL,
    "rshift": VK_RSHIFT,
    "ralt": VK_RMENU,
    "pause": VK_PAUSE,
    "scrolllock": VK_SCROLL,
    "f9": VK_F9,
    "none": None,
}

TAP_MS = 260  # shorter than this = accidental tap


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wt.DWORD),
        ("scanCode", wt.DWORD),
        ("flags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wt.ULONG)),
    ]


if sys.platform == "win32":
    _HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM)
else:  # non-Windows (tests): the hook never starts, imports stay clean
    _HOOKPROC = None


def _async_down(vk: int) -> bool:
    try:
        return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return False


class HotkeyServer:
    """Owns the hook thread and dispatches press/release to callbacks."""

    def __init__(
        self,
        ptt_key: str = "rctrl",
        on_ptt_start=lambda: None,
        on_ptt_stop=lambda seconds: None,
    ):
        self.ptt_key = ptt_key
        self.on_ptt_start = on_ptt_start
        self.on_ptt_stop = on_ptt_stop

        self._events: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._dispatcher: threading.Thread | None = None
        self._tid = 0
        self._hook = None
        self._proc_ref = None
        self._ptt_down = False
        self._ptt_t0 = 0.0
        self._stop_flag = threading.Event()
        self.running = False
        self.last_error = ""

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        self._stop_flag.clear()
        self._dispatcher = threading.Thread(target=self._dispatch_loop, name="dic-hotkeys-dispatch", daemon=True)
        self._dispatcher.start()
        self._thread = threading.Thread(target=self._hook_loop, name="dic-hotkeys", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_flag.set()
        if self._tid:
            try:
                ctypes.windll.kernel32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        self._events.put(None)
        if self._thread:
            self._thread.join(timeout=2.0)
        self.running = False

    # -- threads -----------------------------------------------------------

    def _dispatch_loop(self) -> None:
        while True:
            item = self._events.get()
            if item is None:
                return
            kind, payload = item
            try:
                if kind == "ptt_start":
                    self.on_ptt_start()
                elif kind == "ptt_stop":
                    self.on_ptt_stop(payload)
            except Exception as exc:
                log("hotkeys:", "ошибка обработки:", exc)

    def _hook_loop(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.SetWindowsHookExW.restype = ctypes.c_void_p
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, ctypes.c_void_p, wt.DWORD]
        user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wt.WPARAM, wt.LPARAM]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), ctypes.c_void_p, wt.UINT, wt.UINT]
        kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
        kernel32.GetModuleHandleW.restype = ctypes.c_void_p
        self._tid = kernel32.GetCurrentThreadId()

        def proc(code: int, wparam: int, lparam: int) -> int:
            try:
                return self._on_event(code, wparam, lparam)
            except Exception as exc:
                log("hotkeys:", "исключение в хуке:", exc)
                return user32.CallNextHookEx(None, code, wparam, lparam)

        self._proc_ref = _HOOKPROC(proc)  # keep alive
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc_ref, kernel32.GetModuleHandleW(None), 0)
        if not self._hook:
            self.last_error = "не удалось установить клавиатурный хук"
            log("hotkeys:", self.last_error)
            self.running = False
            return
        self.running = True
        log("hotkeys:", "хук установлен; ptt:", self.ptt_key)
        msg = wt.MSG()
        while not self._stop_flag.is_set():
            result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if result <= 0:  # WM_QUIT or error
                break
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
        self.running = False
        log("hotkeys:", "хук снят")

    # -- hook logic ----------------------------------------------------------

    def _on_event(self, code: int, wparam: int, lparam: int) -> int:
        user32 = ctypes.windll.user32
        if code != 0:
            return user32.CallNextHookEx(None, code, wparam, lparam)
        info = ctypes.cast(lparam, ctypes.POINTER(_KBDLLHOOKSTRUCT)).contents
        if info.flags & LLKHF_INJECTED:
            return user32.CallNextHookEx(None, code, wparam, lparam)

        vk = int(info.vkCode)
        msg = int(wparam)
        down = msg in (WM_KEYDOWN, WM_SYSKEYDOWN)

        ptt_vk = KEY_CHOICES.get(self.ptt_key) or -1

        if down:
            if vk == ptt_vk:
                if not self._ptt_down:
                    self._ptt_down = True
                    self._ptt_t0 = time.monotonic()
                    self._events.put(("ptt_start", None))
                    log("hotkeys:", "PTT DOWN", self.ptt_key)
                return 1  # swallow downs and auto-repeats
        else:  # key up
            if vk == ptt_vk and self._ptt_down:
                self._ptt_down = False
                held_ms = int((time.monotonic() - self._ptt_t0) * 1000)
                self._events.put(("ptt_stop", held_ms))
                log("hotkeys:", "PTT UP", self.ptt_key, "held_ms:", held_ms)
                if held_ms < TAP_MS and ptt_vk == VK_CAPITAL:
                    self._emulate_capslock()
                return 1  # swallow the up too
        return user32.CallNextHookEx(None, code, wparam, lparam)

    @staticmethod
    def _emulate_capslock() -> None:
        """Replay a real Caps Lock press so a short tap still toggles caps."""
        try:
            from .inject import _key, _send

            _send([_key(VK_CAPITAL), _key(VK_CAPITAL, 0x0002)])
        except Exception as exc:
            log("hotkeys:", "эмуляция capslock не удалась:", exc)
