#!/bin/bash
# Launch the offline solver at its usual local address on macOS.
set -eu
cd "$(dirname "$0")"
exec python3 - <<'PY'
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import sys
import webbrowser

page = Path("index.html")
address = ("127.0.0.1", 8794)
url = "http://127.0.0.1:8794/index.html"


class Preview(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.serve_page(False)

    def do_GET(self):
        self.serve_page(True)

    def serve_page(self, send_body):
        if urlsplit(self.path).path not in ("/", "/index.html"):
            self.send_error(404)
            return
        content = page.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if send_body:
            self.wfile.write(content)


if not page.is_file():
    sys.exit("Keep the launcher next to index.html.")
try:
    server = ThreadingHTTPServer(address, Preview)
except OSError as error:
    sys.exit(f"Cannot start {url} ({error}). You can open index.html directly.")
with server:
    print(f"Meowdoku is running at {url}\nPress Control+C to stop.")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
PY
