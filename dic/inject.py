"""Text insertion into the focused window: paste via clipboard or typing.

Pure ctypes, no third-party Win32 wrappers. Works in any window that
accepts Ctrl+V (paste) or unicode keystrokes (typing).
"""

import ctypes
import ctypes.wintypes as wt
import time

from .log import log

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008

VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_MENU = 0x12
VK_RETURN = 0x0D
VK_TAB = 0x09
VK_V = 0x56
SCAN_V = 0x2F

_map_virtual_mods = (VK_SHIFT, VK_CONTROL, VK_MENU)


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wt.ULONG)),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wt.ULONG)),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUT(ctypes.Structure):
    # The union must contain the LARGEST member (mouse) as well: SendInput
    # requires cbSize == sizeof(INPUT) (40 on x64); a keyboard-only union
    # made the struct 32 bytes and every SendInput call fail with 0.
    class _U(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]

    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _U)]


def _send(inputs: list[_INPUT]) -> bool:
    if not inputs:
        return True
    arr = (_INPUT * len(inputs))(*inputs)
    user32 = ctypes.windll.user32
    user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]
    user32.SendInput.restype = wt.UINT
    sent = user32.SendInput(len(inputs), arr, ctypes.sizeof(_INPUT))
    if sent != len(inputs):
        log("inject:", "SendInput отправил", sent, "из", len(inputs))
    return sent == len(inputs)


def _key(vk: int, flags: int = 0, scan: int = 0) -> _INPUT:
    return _INPUT(type=INPUT_KEYBOARD, ki=_KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=None))


def modifiers_down() -> set[str]:
    """Physical modifier state at this moment: {"shift", "ctrl", "alt"}."""
    state = set()
    try:
        if ctypes.windll.user32.GetAsyncKeyState(VK_SHIFT) & 0x8000:
            state.add("shift")
        if ctypes.windll.user32.GetAsyncKeyState(VK_CONTROL) & 0x8000:
            state.add("ctrl")
        if ctypes.windll.user32.GetAsyncKeyState(VK_MENU) & 0x8000:
            state.add("alt")
    except Exception:
        pass
    return state


def wait_modifiers_released(timeout_ms: int = 400) -> bool:
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        if not modifiers_down():
            return True
        time.sleep(0.02)
    return not modifiers_down()


# --- clipboard ------------------------------------------------------------


def get_clipboard_text() -> str | None:
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.OpenClipboard.argtypes = [wt.HWND]
        user32.OpenClipboard.restype = wt.BOOL
        user32.GetClipboardData.argtypes = [wt.UINT]
        user32.GetClipboardData.restype = ctypes.c_void_p
        user32.CloseClipboard.restype = wt.BOOL
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        if not user32.OpenClipboard(None):
            return None
        try:
            handle = user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return None
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return None
            try:
                return ctypes.wstring_at(ptr)
            finally:
                kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
    except Exception as exc:
        log("inject:", "чтение буфера не удалось:", exc)
        return None


def set_clipboard_text(text: str) -> bool:
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.OpenClipboard.argtypes = [wt.HWND]
        user32.OpenClipboard.restype = wt.BOOL
        user32.EmptyClipboard.restype = wt.BOOL
        user32.SetClipboardData.argtypes = [wt.UINT, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p
        user32.CloseClipboard.restype = wt.BOOL
        kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
        data = text.encode("utf-16-le") + b"\x00\x00"
        for _attempt in range(5):  # clipboard can be briefly locked by others
            if user32.OpenClipboard(None):
                break
            time.sleep(0.05)
        else:
            return False
        try:
            user32.EmptyClipboard()
            handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if not handle:
                return False
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return False
            ctypes.memmove(ptr, data, len(data))
            kernel32.GlobalUnlock(handle)
            if not user32.SetClipboardData(CF_UNICODETEXT, handle):
                kernel32.GlobalFree(handle)
                return False
            return True
        finally:
            user32.CloseClipboard()
    except Exception as exc:
        log("inject:", "запись в буфер не удалась:", exc)
        return False


# --- insertion methods -----------------------------------------------------


def type_text(text: str, on_progress=None, chunk_pause_ms: float = 1.5) -> bool:
    """Посимвольная печать: unicode-нажатия в целевое окно.

    on_progress(отправлено, всего) зовётся после каждой пачки событий —
    по этому плашка печатает текст вслед за настоящей вставкой.
    """
    inputs: list[_INPUT] = []
    for ch in text:
        if ch == "\n":
            inputs.append(_key(VK_RETURN, 0, scan=0x1C))
            inputs.append(_key(VK_RETURN, KEYEVENTF_KEYUP, scan=0x1C))
        elif ch == "\t":
            inputs.append(_key(VK_TAB, 0, scan=0x0F))
            inputs.append(_key(VK_TAB, KEYEVENTF_KEYUP, scan=0x0F))
        else:
            code = ord(ch)
            inputs.append(_key(0, KEYEVENTF_UNICODE, scan=code))
            inputs.append(_key(0, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, scan=code))
    total = len(text)
    sent = 0
    for i in range(0, len(inputs), 256):
        batch = inputs[i : i + 256]
        if not _send(batch):
            return False
        sent += len(batch) // 2  # down+up на каждый знак
        if on_progress is not None:
            try:
                on_progress(sent, total)
            except Exception:
                pass
        if chunk_pause_ms > 0:
            time.sleep(chunk_pause_ms / 1000.0)
    return True


SCAN_CTRL = 0x1D


def press_ctrl_v() -> bool:
    inputs = [
        _key(VK_CONTROL, KEYEVENTF_SCANCODE, scan=SCAN_CTRL),
        _key(VK_V, KEYEVENTF_SCANCODE, scan=SCAN_V),
        _key(VK_V, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP, scan=SCAN_V),
        _key(VK_CONTROL, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP, scan=SCAN_CTRL),
    ]
    return _send(inputs)


def paste_text(text: str, paste_delay_ms: int = 120) -> bool:
    """Put text on the clipboard and press Ctrl+V in the focused window."""
    if not set_clipboard_text(text):
        log("inject:", "буфер недоступен, перехожу на посимвольный ввод")
        return type_text(text)
    time.sleep(max(0, paste_delay_ms) / 1000.0)
    if not wait_modifiers_released(400):
        log("inject:", "модификаторы зажаты - не рискую Ctrl+V, печатаю посимвольно")
        return type_text(text)
    return press_ctrl_v()


def restore_clipboard_text(text: str | None) -> None:
    if text is None:
        return
    set_clipboard_text(text)
