from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
import json
import os
import sys

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR.parent))

from scraper_runtime.real_extractor import RealExtractionError, extract_reviews


class ScraperRuntimeHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def _send(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Connection", "close")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send({"status": "ok", "service": "local-scraper-runtime"})
            return
        self._send({"detail": "not found"}, status=404)

    def do_POST(self) -> None:
        if self.path == "/extract-reviews":
            payload = self._read_json()
            try:
                self._send(extract_reviews(payload))
            except RealExtractionError as exc:
                self._send(
                    {
                        "success": False,
                        "failure_type": exc.failure_type,
                        "review_system": "unknown",
                        "raw_errors": exc.raw_errors or {
                            "exception_type": type(exc).__name__,
                            "exception_message": str(exc),
                        },
                    }
                )
            return
        self._send({"detail": "not found"}, status=404)


def main() -> None:
    port = int(os.environ.get("SCRAPER_RUNTIME_PORT", "8765"))
    server = ThreadingHTTPServer(("127.0.0.1", port), ScraperRuntimeHandler)
    print(f"local scraper runtime listening on http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
