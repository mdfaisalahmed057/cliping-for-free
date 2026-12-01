"""Cross-platform subset of :mod:`fcntl` used by the video pipeline.

The project supports local installation on Windows, where ``fcntl`` does not
exist. On POSIX this module re-exports the real calls and constants. On Windows
the advisory locks become no-ops: the studio runs a single local backend
worker, and ffmpeg writes to separate temporary files before an atomic
``os.replace``.
"""

from __future__ import annotations

import os

if os.name == "nt":  # pragma: no cover - exercised on Windows only
    LOCK_SH = 1
    LOCK_EX = 2
    LOCK_NB = 4
    LOCK_UN = 8
    F_SETPIPE_SZ = 1031

    def flock(handle, operation: int) -> None:
        return None

    def fcntl(fd: int, operation: int, argument: int = 0) -> int:
        return 0
else:
    import fcntl as _fcntl

    LOCK_SH = _fcntl.LOCK_SH
    LOCK_EX = _fcntl.LOCK_EX
    LOCK_NB = _fcntl.LOCK_NB
    LOCK_UN = _fcntl.LOCK_UN
    F_SETPIPE_SZ = getattr(_fcntl, "F_SETPIPE_SZ", 1031)

    def flock(handle, operation: int) -> None:
        _fcntl.flock(handle, operation)

    def fcntl(fd: int, operation: int, argument: int = 0) -> int:
        return _fcntl.fcntl(fd, operation, argument)
