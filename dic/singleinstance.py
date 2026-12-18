"""Single instance guard: a named mutex, like the sibling Write app."""

import ctypes

MUTEX_NAME = "Local\\Dic.SingleInstance.v1"
ERROR_ALREADY_EXISTS = 183


def acquire() -> bool:
    """Try to become the single running copy. False if one is already up."""
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.GetLastError.restype = ctypes.c_uint32
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if not handle:
            return True  # fail open: better two copies than none
        return kernel32.GetLastError() != ERROR_ALREADY_EXISTS
    except Exception:
        return True
