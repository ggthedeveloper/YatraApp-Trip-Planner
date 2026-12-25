"""
YatraApp AI/ML & Static Studio Server.
Serves the frontend + /api/health, /api/optimize-route, /api/predict-crowd, and /api/concierge.
"""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from config import DEFAULT_HOST, DEFAULT_PORT
from ml_engine import CROWD_MODEL, ask_gemini_concierge, optimize_route_2opt

ROOT_DIR = Path(__file__).resolve().parent.parent


class YatraRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._send_json({"status": "ok", "engine": "yatra-ai-ml-v1", "ml_model": "GradientBoostingRegressor"})
            return

        if path in ("/", "/index.html"):
            self._serve_file(ROOT_DIR / "index.html", "text/html; charset=utf-8")
            return

        # Serve static assets safely inside ROOT_DIR (block backend/.env/git access)
        rel = path.lstrip("/")
        if rel.startswith("backend") or rel.startswith("."):
            self.send_error(403, "Forbidden")
            return

        target = (ROOT_DIR / rel).resolve()
        if not str(target).startswith(str(ROOT_DIR.resolve())) or not target.is_file():
            self.send_error(404, "Not found")
            return

        mime, _ = mimetypes.guess_type(str(target))
        self._serve_file(target, mime or "application/octet-stream")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"

        try:
            body = json.loads(raw)
        except Exception:
            self._send_json({"status": "error", "message": "Invalid JSON"}, status=400)
            return

        if parsed.path == "/api/optimize-route":
            stops = body.get("stops", [])
            res = optimize_route_2opt(stops)
            self._send_json({"status": "success", **res})
            return

        if parsed.path == "/api/predict-crowd":
            stops = body.get("stops", [])
            is_weekend = bool(body.get("is_weekend", False))
            month = int(body.get("month", 12))
            preds = {}
            for s in stops:
                sid = s.get("id") or s.get("name")
                preds[sid] = CROWD_MODEL.predict_stop(
                    cat=s.get("cat", "Heritage"),
                    hour=int(s.get("hour", 11)),
                    is_weekend=is_weekend,
                    month=month,
                    score=float(s.get("score", 85)),
                )
            self._send_json({"status": "success", "predictions": preds})
            return

        if parsed.path == "/api/concierge":
            itinerary = body.get("itinerary", {})
            question = body.get("question", "Give local food, transport, and timing tips for this itinerary.")
            res = ask_gemini_concierge(itinerary, question)
            self._send_json({"status": "success", **res})
            return

        self.send_error(404, "Endpoint not found")

    def _serve_file(self, path: Path, content_type: str) -> None:
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, data: dict, status: int = 200) -> None:
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args) -> None:
        pass


def main() -> None:
    server = ThreadingHTTPServer((DEFAULT_HOST, DEFAULT_PORT), YatraRequestHandler)
    print("YatraApp AI/ML Backend running at http://127.0.0.1:8502/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
