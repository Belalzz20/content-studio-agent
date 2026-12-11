import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from brief import BriefError, validate_brief
from main import export_results, run_pipeline


ROOT = Path(__file__).resolve().parent
FILES = {
    "content_pack.md": "text/markdown",
    "tool_calls.json": "application/json",
    "review_report.json": "application/json",
}
DOWNLOAD = re.compile(r"/download/([\w-]+)/([\w.]+)", re.ASCII)
GENERATING = Lock()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, status, data):
        self.respond(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json")

    def local_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        if not self.local_host():
            self.send_error(403)
            return
        if self.path == "/":
            self.respond(200, (ROOT / "web.html").read_bytes(), "text/html")
            return
        match = DOWNLOAD.fullmatch(self.path)
        if match and match[2] in FILES:
            output = ROOT / "output"
            folder = output / match[1]
            file = folder / match[2]
            if file.is_file() and file.resolve().parent.parent == output.resolve():
                self.respond(200, file.read_bytes(), FILES[file.name], file.name)
                return
        self.send_error(404)

    def do_POST(self):
        if not self.local_host() or self.headers.get("Origin") not in {
            None, f"http://{self.headers.get('Host')}",
        }:
            self.send_json(403, {"error": "Open the demo from its local address."})
            return
        if self.path != "/generate":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < length <= 8192:
                raise ValueError
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError
            brief = validate_brief(**{key: data.get(key) for key in ("brand", "audience", "topic")})
        except BriefError as error:
            self.send_json(400, {"error": str(error)})
            return
        except (ValueError, UnicodeError):
            self.send_json(400, {"error": "Enter a brand, audience, and topic (up to 200 characters each)."})
            return
        if not GENERATING.acquire(blocking=False):
            self.send_json(409, {"error": "A content pack is already generating. Try again when it finishes."})
            return
        try:
            result = run_pipeline(**brief,
                                  model=self.server.model, web_search=True)
            output = export_results(result["content_pack"], result["research"],
                                    result["review"], result["tool_calls"])
            self.send_json(200, {**result, "downloads": {
                name: f"/download/{output.name}/{name}" for name in FILES
            }})
        except RuntimeError as error:
            self.send_json(502, {"error": str(error)})
        except OSError:
            self.send_json(500, {"error": "Could not save the results. Check access to the output folder."})
        finally:
            GENERATING.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start the local content agent demo.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--model", default="qwen2.5:1.5b")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.model = args.model
        print(f"Content Studio: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
