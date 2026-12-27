"""Check what code running inside the document worker could still reach."""

import subprocess
import sys
import unittest
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PROBE = """
import os, socket, subprocess, sys
import encodings.idna  # Connecting loads this, which would hide the network check.
sys.path.insert(0, sys.argv[1])
import worker
target = sys.argv[2]
worker.restrict()
attempts = dict(
    read=lambda: open(target).read(),
    write=lambda: open(target + ".new", "w"),
    delete=lambda: os.unlink(target),
    rename=lambda: os.rename(target, target + ".new"),
    listing=lambda: os.listdir(os.path.dirname(target)),
    touch=lambda: os.utime(target),
    chmod=lambda: os.chmod(target, 0o777),
    program=lambda: subprocess.run(["/bin/echo"]),
    network=lambda: socket.create_connection(("127.0.0.1", 9), 1),
    signal=lambda: os.kill(os.getppid(), 0),
)
if sys.platform == "linux":
    attempts.update(
        memfd=lambda: os.memfd_create("x"),
        mknod=lambda: os.mknod(target + ".node"),
        namespace=lambda: os.unshare(os.CLONE_NEWUSER),
    )
for name, attempt in attempts.items():
    try:
        attempt()
    except PermissionError:
        continue
    except Exception as error:
        print(name, type(error).__name__)
    else:
        print(name, "allowed")
print("done")
"""


@unittest.skipUnless(sys.platform in ("linux", "darwin"), "Sandboxed platforms only")
class Sandbox(unittest.TestCase):
    def test_worker_cannot_reach_the_computer(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "private.txt"
            target.write_text("private")
            result = subprocess.run(
                [sys.executable, "-I", "-c", PROBE, str(ROOT), str(target)],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(result.stdout.split("\n"), ["done", ""], result.stderr)
            self.assertEqual(target.read_text(), "private")

    def test_pdf_reader_has_known_fixes(self):
        # CVE-2026-3308 was fixed in MuPDF 1.28.0. PyPI does not list it.
        version = tuple(int(n) for n in pymupdf.mupdf_version.split(".")[:2])
        self.assertGreaterEqual(version, (1, 28))


if __name__ == "__main__":
    unittest.main()
