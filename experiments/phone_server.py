"""Central server for the Android experiment.

Serves the phone page and models, answers POST /central with the random-forest
prediction (and how long the server spent computing it), and saves the phone's
measurements from POST /results into results_phone/.

Bound to 127.0.0.1 only. The phone reaches it through `adb reverse tcp:8000 tcp:8000`
over the wireless-debugging link, so traffic crosses Wi-Fi without opening a port.

Run: uv run python experiments/phone_server.py
"""

from __future__ import annotations

import json
import socket
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import onnxruntime as ort

ROOT = Path(__file__).resolve().parents[1]
PHONE = ROOT / "phone"
OUT = ROOT / "results_phone"
PORT = 8000

opts = ort.SessionOptions()
opts.intra_op_num_threads = 1
CENTRAL = ort.InferenceSession(str(ROOT / "artifacts" / "central_rf.onnx"), opts, providers=["CPUExecutionProvider"])
CIN = CENTRAL.get_inputs()[0].name


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # keep-alive: one connection reused, as a real client would
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".wasm": "application/wasm",
                      ".mjs": "text/javascript", ".js": "text/javascript", ".onnx": "application/octet-stream"}

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(PHONE), **kw)

    def log_message(self, fmt, *args):  # keep the console quiet during thousands of requests
        if "/central" not in (str(args[0]) if args else ""):
            super().log_message(fmt, *args)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/central":
            t0 = time.perf_counter()
            p = CENTRAL.run(None, {CIN: np.asarray([data["x"]], dtype=np.float32)})[1][0]
            self._json({"probs": p.tolist(), "server_ms": (time.perf_counter() - t0) * 1000})
        elif self.path == "/results":
            OUT.mkdir(exist_ok=True)
            f = OUT / f"phone_run_{time.strftime('%Y%m%d_%H%M%S')}.json"
            f.write_text(json.dumps(data))
            print("saved", f)
            self._json({"saved": f.name})
        else:
            self._json({"error": "unknown endpoint"}, 404)


class Server6(ThreadingHTTPServer):
    address_family = socket.AF_INET6


if __name__ == "__main__":
    # Loopback only, on both IPv4 and IPv6: "localhost" tries ::1 first, and a server
    # listening on IPv4 alone adds a connection-fallback delay to every request.
    print(f"serving {PHONE} on http://localhost:{PORT}/  (phone: adb reverse tcp:{PORT} tcp:{PORT})")
    threading.Thread(target=Server6(("::1", PORT), Handler).serve_forever, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
