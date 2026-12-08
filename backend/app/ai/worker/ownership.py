"""OS-backed exclusive worker process ownership.

Uses a single stable lock file (~/.mailmind_ai/worker.lock) with platform-
appropriate exclusive file locking:

- Unix/Linux: fcntl.flock(LOCK_EX | LOCK_NB)
- Windows: msvcrt.locking(LK_NBLCK)

The lock file is never deleted or replaced by a new process. The OS
releases the lock automatically when the owning process terminates.

Lease/heartbeat data is supplementary only and never overrides an
active OS lock.
"""

import logging
import os
import platform
from typing import Optional

logger = logging.getLogger("mailmind.ai.worker.ownership")

_LOCK_FILE_NAME = "worker.lock"


def _is_windows() -> bool:
    return platform.system() == "Windows"


def _get_lock_dir() -> str:
    """Return the lock directory (~/.mailmind_ai), creating it if needed."""
    lock_dir = os.path.join(os.path.expanduser("~"), ".mailmind_ai")
    try:
        os.makedirs(lock_dir, exist_ok=True)
    except OSError:
        pass
    return lock_dir


def _get_lock_path() -> str:
    return os.path.join(_get_lock_dir(), _LOCK_FILE_NAME)


class WorkerLock:
    """OS-backed exclusive worker process ownership.

    Only one process may hold the lock at a time. On process termination
    (crash or normal exit), the OS releases the lock automatically.
    """

    def __init__(self) -> None:
        self.lock_path = _get_lock_path()
        self._lock_fd: Optional[int] = None
        self._owns_lock = False

    def acquire(self) -> bool:
        """Attempt to acquire the exclusive worker lock.

        Returns True if the lock was acquired (this process is the owner),
        False if another process already holds the lock.
        """
        try:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT, 0o644)
        except OSError as exc:
            logger.error("Cannot open worker lock file %s: %s", self.lock_path, exc)
            return False

        try:
            if _is_windows():
                import msvcrt

                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                except (OSError, msvcrt.error):
                    # Lock held by another process
                    try:
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                    except Exception:
                        pass
                    os.close(fd)
                    self._lock_fd = None
                    self._owns_lock = False
                    return False
            else:
                import fcntl

                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except (IOError, OSError):
                    # Lock held by another process
                    try:
                        fcntl.flock(fd, fcntl.LOCK_UN)
                    except Exception:
                        pass
                    os.close(fd)
                    self._lock_fd = None
                    self._owns_lock = False
                    return False

            self._lock_fd = fd
            self._owns_lock = True
            logger.info("Worker lock acquired: %s (pid=%s)", self.lock_path, os.getpid())
            return True

        except Exception:
            if self._lock_fd is not None:
                try:
                    os.close(self._lock_fd)
                except Exception:
                    pass
            self._lock_fd = None
            self._owns_lock = False
            return False

    def release(self) -> None:
        """Release the OS lock and close the file handle.

        The lock file itself is NOT deleted, so other processes can open
        the same file and operate on the same logical lock.
        """
        if self._lock_fd is not None and self._owns_lock:
            try:
                if _is_windows():
                    import msvcrt

                    msvcrt.locking(self._lock_fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
                os.close(self._lock_fd)
            except Exception:
                pass
            self._lock_fd = None
            self._owns_lock = False
            logger.info("Worker lock released: %s", self.lock_path)

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()
        return False
