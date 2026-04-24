from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from logic_agent import agent_engine

BASE_DIR = Path(__file__).parent
PUBLIC_DIR = BASE_DIR / "public"
INDEX_PATH = PUBLIC_DIR / "index.html"
STATIC_PREFIX = "/static/"


def _chat_response(user_input: str) -> dict:
    response = agent_engine.respond(user_input)
    return {
        "output": response.message,
        "tool_calls": response.tool_calls_as_dicts(),
    }


class RetailRequestHandler(BaseHTTPRequestHandler):
    server_version = "RetailAssistantHTTP/1.0"

    def do_GET(self) -> None:
        if self.path in {"/", ""}:
            self._serve_file(INDEX_PATH)
            return

        if self.path.startswith(STATIC_PREFIX):
            relative = unquote(self.path[len(STATIC_PREFIX):]).lstrip("/\\")
            file_path = (PUBLIC_DIR / relative).resolve()
            try:
                file_path.relative_to(PUBLIC_DIR.resolve())
            except ValueError:
                self._send_json({"detail": "Invalid static path."}, status=HTTPStatus.BAD_REQUEST)
                return

            if not file_path.exists() or not file_path.is_file():
                self._send_json({"detail": "Static file not found."}, status=HTTPStatus.NOT_FOUND)
                return

            self._serve_file(file_path)
            return

        self._send_json({"detail": "Not found."}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if self.path != "/api/chat":
            self._send_json({"detail": "Not found."}, status=HTTPStatus.NOT_FOUND)
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length)
            payload = json.loads(raw_body.decode("utf-8") or "{}")
            user_input = str(payload.get("input", "")).strip()
            if not user_input:
                self._send_json({"detail": "The 'input' field is required."}, status=HTTPStatus.BAD_REQUEST)
                return

            self._send_json(_chat_response(user_input))
        except json.JSONDecodeError:
            self._send_json({"detail": "Invalid JSON payload."}, status=HTTPStatus.BAD_REQUEST)
        except Exception as exc:  # pragma: no cover - runtime guard
            self._send_json({"detail": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def log_message(self, format: str, *args) -> None:  # pragma: no cover - quiet default logging
        return

    def _serve_file(self, file_path: Path) -> None:
        mime_type, _ = mimetypes.guess_type(str(file_path))
        content_type = mime_type or "application/octet-stream"
        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    httpd = ThreadingHTTPServer((host, port), RetailRequestHandler)
    print(f"Retail AI Assistant running at http://{host}:{port}")
    httpd.serve_forever()


app = "builtin-http-server"


if __name__ == "__main__":
    run_server()
