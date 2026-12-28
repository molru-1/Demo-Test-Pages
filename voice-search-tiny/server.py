"""시험 화면과 검색 API. 파이썬에 들어 있는 HTTP 서버만 쓴다.

  python server.py [영상 목록.json] [포트]      → http://localhost:8010
  GET /api/search?q=김장 김치 담구는 법
"""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from engine import Engine

HERE = Path(__file__).parent
FILES = {
    "/": (HERE / "index.html", "text/html"),
    "/index.js": (HERE / "index.js", "text/javascript"),
    "/stt-lite/listen.js": (HERE.parent / "stt-lite/listen.js", "text/javascript"),
}


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # 기본값 5는 64명이 한꺼번에 오면 연결을 끊는다
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # 연결을 다시 쓴다
    disable_nagle_algorithm = True  # 작은 응답이 40ms씩 늦는 것을 막는다
    engine: Engine
    one_at_a_time = threading.Lock()  # 여러 계산이 CPU를 다투지 않게 차례로 한다

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/api/search":
            start = time.perf_counter()
            with self.one_at_a_time:
                reply = self.engine.search(parse_qs(url.query).get("q", [""])[0])
            reply["ms"] = round((time.perf_counter() - start) * 1000, 2)
            return self.send(200, "application/json", json.dumps(reply, ensure_ascii=False).encode())
        if url.path in FILES:
            path, kind = FILES[url.path]
            return self.send(200, kind, path.read_bytes())
        self.send(404, "text/plain", "없는 주소예요".encode())

    def send(self, status: int, kind: str, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):  # 무엇을 검색했는지 남기지 않는다
        pass


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else HERE.parent / "voice-search-lite/data/videos.sample.json"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8010
    Handler.engine = Engine(json.loads(Path(source).read_text(encoding="utf-8"))["videos"])
    print(f"영상 {len(Handler.engine.videos)}개 · http://localhost:{port}", flush=True)
    Server(("127.0.0.1", port), Handler).serve_forever()
