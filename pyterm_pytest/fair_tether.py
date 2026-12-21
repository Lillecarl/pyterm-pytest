"""
tether's hello and silence timeouts in fair time, for a suite.

On a loaded machine a server can wait for a CPU longer than tether's
hello and silence timeouts, which count wall seconds, and a dialer took
the live server for a dead one. Here they forgive what this process and
the process at the other end of a Unix socket waited for a CPU, ten
times the seconds at most (fairclock's `MOST`). A runtime keeps wall
time: fairclock is test equipment. Lillecarl/pyterm#1147.

`install()` puts it in place in this process. A suite also sets
`ENVIRONMENT`, and the `.pth` file this package installs calls
`install()` in every python that starts with it set: the servers and
commands a suite runs as processes of their own.
"""

from __future__ import annotations

import socket
import struct
import time

from fairclock import MOST, Clock
from tether import timing

__all__ = ["ENVIRONMENT", "FairPatience", "install", "peer_pids"]

#: Set in a suite's environment to install this in every python it starts.
ENVIRONMENT = "PYTERM_FAIR_TETHER"

_UCRED = struct.Struct("3i")


def peer_pids(carrier: object) -> list[int]:
    """
    The process at the other end of a Unix socket, as the kernel names it:
    the one that last called `listen()` on the listening end. Nothing for
    another carrier, or where the kernel keeps no such record.
    """
    if not isinstance(carrier, socket.socket) or carrier.family != socket.AF_UNIX:
        return []
    option = getattr(socket, "SO_PEERCRED", None)
    if option is None:
        return []
    try:
        pid, _uid, _gid = _UCRED.unpack(carrier.getsockopt(socket.SOL_SOCKET, option, _UCRED.size))
    except OSError:
        return []
    return [pid] if pid > 0 else []


class FairPatience(timing.Patience):
    "`left` forgives what this process and the peer waited for a CPU since the mark."

    def __init__(self, carrier: object = None) -> None:
        super().__init__(carrier)
        # Not the peer's tree: a server's panes run under it, and their wait is not its own.
        self._clock = Clock(peer_pids(carrier), tree=False).start()

    def mark(self) -> timing.Mark:
        self._clock.sample()
        return timing.Mark(time.monotonic(), self._clock.stalled(read=False))

    def left(self, since: timing.Mark, seconds: float) -> float:
        elapsed = time.monotonic() - since.at
        if elapsed < seconds:
            return seconds - elapsed
        forgiven = self._clock.stalled() - since.waited
        return min(seconds + forgiven, seconds * MOST) - elapsed


def install() -> None:
    "Count every tether dialer's timeouts in this process fairly."
    timing.Patience = FairPatience
