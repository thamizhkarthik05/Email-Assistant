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


def main():
    # Process A: acquire lock, exit without release (no sleep)
    pa_script = (
        "import sys\n"
        "sys.path.insert(0, r'" + backend_dir + "')\n"
        "from app.services.email_processing.sync_service import SyncLock\n"
        "lock = SyncLock('recovery_accnt', 'INBOX')\n"
        "acquired = lock.acquire(timeout=5.0)\n"
        "print('A_acquired:' + str(acquired))\n"
        "if acquired:\n"
        "    # Do NOT call release() - just exit, letting OS release the lock\n"
        "    pass\n"
        "print('A_exiting_without_release')"
    )

    # Process B: try to acquire same lock after A terminates
    pb_script = (
        "import sys\n"
        "sys.path.insert(0, r'" + backend_dir + "')\n"
        "from app.services.email_processing.sync_service import SyncLock\n"
        "lock = SyncLock('recovery_accnt', 'INBOX')\n"
        "acquired = lock.acquire(timeout=5.0)\n"
        "print('B_acquired:' + str(acquired))\n"
        "if acquired:\n"
        "    lock.release()\n"
        "print('B_done')"
    )

    print("=== Starting Lock Recovery Test ===")
    print("Process A: acquiring lock, holding, exiting without release...")
    pa = subprocess.Popen([sys.executable, "-c", pa_script], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    time.sleep(1)  # Ensure Process A has time to acquire the lock

    print("Process B: attempting to acquire same lock after A terminates...")
    pb = subprocess.Popen([sys.executable, "-c", pb_script], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    pa.wait()
    pb.wait()

    pa_stdout, pa_stderr = pa.communicate()
    pb_stdout, pb_stderr = pb.communicate()

    pa_output = pa_stdout.decode('utf-8', errors='replace').strip()
    pb_output = pb_stdout.decode('utf-8', errors='replace').strip()

    print()
    print("Process A output:", pa_output)
    print("Process B output:", pb_output)
    print()

    # Verify
    passed = "B_acquired:True" in pb_output

    # Print result
    result_line = "Test PASSED" if passed else "Test FAILED"
    print(result_line + ": OS-level lock was released when Process A terminated")
    if passed:
        print("Process B could acquire the same mailbox lock successfully")
    else:
        print("Process B could not acquire the lock")
        print("(Process A may have released, or lock path issue)")


if __name__ == "__main__":
    main()