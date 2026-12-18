"""Network killswitch: every outbound socket operation dies here.

Dic has nothing to say to the world: models are already on disk, updates
are fetched by humans, text never leaves the machine. To make that a
structural fact rather than a promise, we replace the socket primitives
themselves. Any library - onnxruntime, Qt, urllib, requests, httpx,
asyncio - ends up in these functions sooner or later, and every road
leads to the same dead end.

Loopback is blocked too: the app does not even talk to itself over TCP.
"""

import errno
import socket
import threading

from .log import log


class NetworkBlockedError(OSError):
    """Raised instead of letting a socket operation reach the wire."""

    def __init__(self, op: str):
        super().__init__(errno.EPERM, f"Dic: сеть отключена наглухо ({op})")
        self.op = op


_stats_lock = threading.Lock()
_blocked_attempts = 0

_originals: dict[str, object] = {}


def blocked_attempts() -> int:
    with _stats_lock:
        return _blocked_attempts


def _count(op: str) -> None:
    global _blocked_attempts
    with _stats_lock:
        _blocked_attempts += 1
    log("netlock:", "заблокирована попытка:", op)


def _deny(op: str):
    def inner(*args: object, **kwargs: object):
        _count(op)
        raise NetworkBlockedError(op)

    return inner


def install() -> None:
    """Patch socket primitives. Call once at program start."""
    if _originals:
        return  # already installed

    socket_cls = socket.socket

    # getattr-guarded: socket.sendmsg does not exist on Windows, and a
    # missing primitive must be skipped, not crash the app at startup.
    _raw = {
        ("socket", "connect"): lambda: socket_cls.connect,
        ("socket", "connect_ex"): lambda: socket_cls.connect_ex,
        ("socket", "sendto"): lambda: socket_cls.sendto,
        ("socket", "sendmsg"): lambda: socket_cls.sendmsg,
        ("socket", "sendfile"): lambda: socket_cls.sendfile,
        ("socket", "bind"): lambda: socket_cls.bind,
        ("module", "create_connection"): lambda: socket.create_connection,
        ("module", "create_server"): lambda: socket.create_server,
        ("module", "getaddrinfo"): lambda: socket.getaddrinfo,
        ("module", "gethostbyname"): lambda: socket.gethostbyname,
        ("module", "gethostbyname_ex"): lambda: socket.gethostbyname_ex,
        ("module", "gethostbyaddr"): lambda: socket.gethostbyaddr,
    }
    patches = {}
    for _key, _get in _raw.items():
        try:
            patches[_key] = _get()
        except AttributeError:
            pass

    for (kind, name), original in patches.items():
        _originals[f"{kind}.{name}"] = original
        replacement = _deny(name)
        if kind == "socket":
            setattr(socket_cls, name, replacement)
        else:
            setattr(socket, name, replacement)

    # Discourage offline-ignorant helpers even before they try anything.
    import os

    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

    log("netlock:", "сеть запечатана; исходящих соединений не будет")


def uninstall() -> None:
    """Restore originals. For tests only."""
    global _blocked_attempts
    socket_cls = socket.socket
    for key, original in list(_originals.items()):
        kind, name = key.split(".", 1)
        if kind == "socket":
            setattr(socket_cls, name, original)
        else:
            setattr(socket, name, original)
    _originals.clear()
    _blocked_attempts = 0
