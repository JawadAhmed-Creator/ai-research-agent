import asyncio
import json
import httpx
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from pydantic import ValidationError

from .agent import chat_with_qwen, coding_agent, run_agent
from .models import ResearchQuery


PROJECT_ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = PROJECT_ROOT / "web"
DATA_FILE = PROJECT_ROOT / "data" / "research.json"


class ResearchHandler(BaseHTTPRequestHandler):
    def send_json(self, status: int, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/" or path == "/index.html":
            self.serve_file(WEB_DIR / "index.html", "text/html; charset=utf-8")
        elif path in ("/styles.css",):
            self.serve_file(WEB_DIR / "styles.css", "text/css; charset=utf-8")
        elif path in ("/app.js",):
            self.serve_file(WEB_DIR / "app.js", "application/javascript; charset=utf-8")
        elif path == "/api/results":
            if DATA_FILE.exists():
                try:
                    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
                    self.send_json(200, payload)
                    return
                except json.JSONDecodeError:
                    pass
            self.send_json(200, [])
        elif path == "/api/model":
            try:
                with httpx.Client(timeout=3) as client:
                    response = client.get("http://127.0.0.1:11434/api/tags")
                    response.raise_for_status()
                    names = [item["name"] for item in response.json().get("models", [])]
                available = "qwen3.5:4b" in names
                self.send_json(200, {
                    "provider": "Ollama",
                    "model": "qwen3.5:4b",
                    "available": available,
                })
            except Exception:
                self.send_json(200, {
                    "provider": "Ollama",
                    "model": "qwen3.5:4b",
                    "available": False,
                })
        else:
            self.send_json(404, {"error": "Not found"})

    def do_DELETE(self):
        if urlparse(self.path).path != "/api/results":
            self.send_json(404, {"error": "Not found"})
            return
        DATA_FILE.write_text("[]", encoding="utf-8")
        self.send_json(200, {"deleted": True})

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in {"/api/research", "/api/chat", "/api/agent"}:
            self.send_json(404, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if path == "/api/research":
                topic = body.get("topic", "").strip()
                query = ResearchQuery(topic=topic, max_results=5)
            elif path in {"/api/chat", "/api/agent"}:
                message = body.get("message", "").strip()
                if len(message) < 2:
                    raise ValueError("Message is too short")
        except (json.JSONDecodeError, UnicodeDecodeError, ValidationError, ValueError) as exc:
            self.send_json(400, {"error": f"Invalid request: {exc}"})
            return

        if path == "/api/research":
            results = asyncio.run(run_agent(query))
            payload = [result.model_dump() for result in results]
            DATA_FILE.parent.mkdir(exist_ok=True)
            DATA_FILE.write_text(json.dumps(payload, indent=4), encoding="utf-8")
            self.send_json(200, payload)
        elif path == "/api/chat":
            history = body.get("history", [])
            reply = asyncio.run(chat_with_qwen(message, history))
            self.send_json(200, {"reply": reply})
        else:
            payload = asyncio.run(coding_agent(message))
            self.send_json(200, payload)

    def serve_file(self, file_path: Path, content_type: str):
        if not file_path.exists():
            self.send_json(404, {"error": "Page not found"})
            return
        body = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print(f"{self.address_string()} - {format % args}")


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 8000), ResearchHandler)
    print("Research web app running at http://127.0.0.1:8000")
    server.serve_forever()


if __name__ == "__main__":
    main()
