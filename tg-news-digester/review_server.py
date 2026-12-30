"""Loopback-only browser adapter for the shared YAML review cache."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import threading

from review import ReviewError, digest, generate, view

STATIC = Path(__file__).parent / "review_ui"


class ReviewServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, cache, port=8765):
        super().__init__(("127.0.0.1", port), Handler)
        self.cache = cache
        self.token = secrets.token_urlsafe(32)
        self.origin = f"http://127.0.0.1:{self.server_port}"
        self.lock = threading.RLock()
        self.busy = False
        self.error = ""

    def snapshot(self):
        with self.lock:
            return {**view(self.cache.read()), "busy": self.busy, "error": self.error,
                    "token": self.token, "cache_path": str(self.cache.path)}

    def finish_revision(self, requested):
        try:
            messages = generate(requested)
            with self.lock:
                self.cache.replace(digest(requested), messages, requested["pending_instructions"])
        except (ValueError, OSError) as exc:
            with self.lock:
                self.error = str(exc)
        finally:
            with self.lock:
                self.busy = False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # Do not log editorial instructions or query strings.

    def reply(self, status, body, kind="application/json; charset=utf-8", attachment=False):
        raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if attachment:
            self.send_header("Content-Disposition", 'attachment; filename="reviewed-post.json"')
        self.end_headers()
        self.wfile.write(raw)

    def valid_host(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.reply(403, {"error": "Откройте локальный адрес, напечатанный в терминале."})
            return False
        return True

    def do_GET(self):
        if not self.valid_host():
            return
        try:
            if self.path == "/api/state":
                self.reply(200, self.server.snapshot())
            elif self.path == "/api/export":
                self.reply(200, self.server.cache.bundle(), attachment=True)
            elif self.path in {"/", "/app.js", "/style.css"}:
                file, mime = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                              "/style.css": ("style.css", "text/css")}[self.path]
                self.reply(200, (STATIC / file).read_bytes(), mime + "; charset=utf-8")
            else:
                self.reply(404, {"error": "Страница не найдена."})
        except (OSError, ValueError) as exc:
            self.reply(409, {"error": str(exc)})

    def do_POST(self):
        if not self.valid_host():
            return
        if (self.headers.get("Origin") != self.server.origin
                or self.headers.get("X-Review-Token") != self.server.token):
            self.reply(403, {"error": "Запрос разрешён только из локального редактора."})
            return
        if self.headers.get("Content-Type") != "application/json":
            self.reply(415, {"error": "Нужен JSON."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 128000:
                raise ReviewError("Недопустимый размер запроса.")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or not isinstance(data.get("digest"), str):
                raise ReviewError("Нужен digest просмотренной версии.")
            with self.server.lock:
                if self.server.busy:
                    raise ReviewError("Дождитесь завершения текущей AI-правки.")
                cache = self.server.cache
                if self.path == "/api/revise":
                    requested = cache.feedback(data["digest"], data.get("instructions"))
                    self.server.error = ""
                    self.server.busy = True
                    threading.Thread(target=self.server.finish_revision, args=(requested,), daemon=True).start()
                elif self.path == "/api/save":
                    cache.replace(data["digest"], data.get("messages"), "Ручная правка в браузере")
                    self.server.error = ""
                elif self.path == "/api/feedback":
                    cache.feedback(data["digest"], data.get("instructions"))
                    self.server.error = ""
                elif self.path == "/api/approve":
                    cache.approve(data["digest"])
                else:
                    self.reply(404, {"error": "Действие не найдено."})
                    return
                self.reply(200, self.server.snapshot())
        except (ValueError, OSError) as exc:
            self.reply(409, {"error": str(exc)})


def serve(cache, port, open_browser=False):
    cache.read()
    with ReviewServer(cache, port) as server:
        print(f"Редактор: {server.origin}\nYAML-прекэш: {cache.path}\nCtrl+C — остановить.", flush=True)
        if open_browser:
            import webbrowser
            if not webbrowser.open(server.origin):
                print("Не удалось открыть браузер автоматически; откройте адрес выше вручную.", flush=True)
        server.serve_forever()
