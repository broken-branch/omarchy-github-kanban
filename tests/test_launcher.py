import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "bin" / "omarchy-kanban"


class LauncherTest(unittest.TestCase):
    def test_orphaned_child_does_not_keep_instance_lock(self):
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary)
            fake_bin = temp / "bin"
            fake_bin.mkdir()
            orphan_pid_file = temp / "orphan.pid"
            fake_qs = fake_bin / "qs"
            fake_qs.write_text(
                "#!/bin/sh\n"
                "if [ \"${1:-}\" = ipc ]; then\n"
                "    exit 1\n"
                "fi\n"
                "sleep 30 >/dev/null 2>&1 &\n"
                "printf '%s\\n' \"$!\" >\"$ORPHAN_PID_FILE\"\n",
                encoding="utf-8",
            )
            fake_qs.chmod(0o755)
            env = os.environ.copy()
            env.update(
                PATH=f"{fake_bin}:{env['PATH']}",
                XDG_RUNTIME_DIR=str(temp),
                ORPHAN_PID_FILE=str(orphan_pid_file),
            )

            orphan_pids = []
            try:
                first = subprocess.run(
                    [LAUNCHER], env=env, capture_output=True, text=True, timeout=2
                )
                self.assertEqual(first.returncode, 0, first.stderr)
                orphan_pids.append(int(orphan_pid_file.read_text(encoding="utf-8")))
                os.kill(orphan_pids[-1], 0)

                started = time.monotonic()
                second = subprocess.run(
                    [LAUNCHER], env=env, capture_output=True, text=True, timeout=2
                )
                elapsed = time.monotonic() - started
                self.assertEqual(second.returncode, 0, second.stderr)
                self.assertLess(elapsed, 2)
                orphan_pids.append(int(orphan_pid_file.read_text(encoding="utf-8")))
            finally:
                for pid in orphan_pids:
                    try:
                        os.kill(pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass


if __name__ == "__main__":
    unittest.main()
