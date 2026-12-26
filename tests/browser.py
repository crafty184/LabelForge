"""Optional browser smoke test with temporary state and a synthetic PDF."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from waitress import create_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server
from test_app import sheet

with tempfile.TemporaryDirectory() as folder:
    server.STATE = Path(folder)
    server.initialize()
    sample = server.STATE / "Example return.pdf"
    sample.write_bytes(sheet())
    http = create_server(server.app, host="127.0.0.1", port=0)
    server.ORIGIN = f"http://127.0.0.1:{http.effective_port}"
    threading.Thread(target=http.run, daemon=True).start()
    try:
        subprocess.run(
            ["node", str(Path(__file__).with_suffix(".cjs"))],
            env=dict(os.environ, TEST_URL=server.ORIGIN, TEST_SHEET=str(sample)),
            check=True,
        )
    finally:
        http.task_dispatcher.shutdown()
