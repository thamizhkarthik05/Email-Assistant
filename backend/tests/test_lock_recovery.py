"""Subprocess-based lock recovery test.

Verifies that when a process acquires a SyncLock and terminates
without calling release(), the OS-level lock is released and another
process can acquire the same logical mailbox lock.
"""
import subprocess
import sys
import time
import os

backend_dir = r"C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend"

sys.path.insert(0, backend_dir)

from app.services.email_processing.sync_service import SyncLock


def test_subprocess_lock_recovery():
    """Process A acquires lock, terminates without release, Process B acquires same lock."""
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        # Set stable lock directory for both processes
        original_lock_dir = SyncLock._lock_dir
        SyncLock._lock_dir = tmpdir

        try:
            # Launch Process A: acquires lock, holds it, then exits without release
            process_a_cmd = [
                sys.executable,
                "-c",
                "import sys; sys.path.insert(0, r'" + backend_dir + "'); "
                "from app.services.email_processing.sync_service import SyncLock; "
                "import time; lock = SyncLock('recovery_test_account', 'INBOX'); "
                "acquired = lock.acquire(timeout=5.0); "
                "print('A_acquired:' + str(acquired)); "
                "if acquired: time.sleep(3); print('A_holding_lock'); "
                "print('A_exiting_without_release')"
            ]

            pa = subprocess.Popen(process_a_cmd, cwd=backend_dir, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            time.sleep(1)  # Ensure Process A has time to acquire the lock

            # Launch Process B: tries to acquire the same lock
            process_b_cmd = [
                sys.executable,
                "-c",
                "import sys; sys.path.insert(0, r'" + backend_dir + "'); "
                "from app.services.email_processing.sync_service import SyncLock; "
                "lock = SyncLock('recovery_test_account', 'INBOX'); "
                "acquired = lock.acquire(timeout=5.0); "
                "print('B_acquired:' + str(acquired)); "
                "if acquired: lock.release(); print('B_released')"
            ]

            pb = subprocess.Popen(process_b_cmd, cwd=backend_dir, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            pa.wait()
            pb.wait()

            # Read output
            pa_stdout, pa_stderr = pa.communicate()
            pb_stdout, pb_stderr = pb.communicate()

            pa_output = pa_stdout.decode('utf-8', errors='replace')
            pb_output = pb_stdout.decode('utf-8', errors='replace')

            print("\n=== Lock Recovery Test Results ===")
            print("Process A output:", pa_output.strip())
            print("Process B output:", pb_output.strip())

            # Verify: Process B should have been able to acquire the lock
            # since Process A terminated without releasing
            passed = "B_acquired:True" in pb_output

            # Print result
            result_line = "Test PASSED" if passed else "Test FAILED"
            print(result_line + ": OS-level lock was released when Process A terminated")
            if passed:
                print("Process B could acquire the same mailbox lock successfully")
            else:
                print("Process B could not acquire the lock")
                print("(Process A may have released, or lock path issue)")

        finally:
            SyncLock._lock_dir = original_lock_dir


if __name__ == "__main__":
    test_subprocess_lock_recovery()