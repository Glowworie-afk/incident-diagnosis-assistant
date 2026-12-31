"""Synthetic HTTP service. No production input."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from uuid import uuid4

LOG = Path(os.getenv("LAB_LOG", "/events/requests.log"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path not in ("/ok", "/fail"):
            self.send_error(404)
            return
        failed = self.path == "/fail"
        event = {
            "request_id": uuid4().hex,
            "status": 500 if failed else 200,
            "level": "error" if failed else "info",
            "message": "Synthetic write failure" if failed else "Synthetic write OK",
        }
        line = json.dumps(event)
        with LOG.open("a", encoding="utf-8") as stream:
            stream.write(line + "\n")
        self.send_response(500 if failed else 200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(line.encode())


if __name__ == "__main__":
    LOG.touch()
    HTTPServer((os.getenv("LAB_HOST", "127.0.0.1"), 8080), Handler).serve_forever()
