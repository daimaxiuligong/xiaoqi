# -*- coding: utf-8 -*-
"""MJPEG HTTP，供浏览器直接预览。默认端口 8081。"""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Optional


FrameProvider = Callable[[], Optional[bytes]]


class _Handler(BaseHTTPRequestHandler):
    get_jpeg: FrameProvider = staticmethod(lambda: None)  # type: ignore
    boundary = "xiaoqi_mjpeg_boundary"

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        return

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            body = (
                "<html><body style='margin:0;background:#111;color:#eee;font-family:sans-serif'>"
                "<h3 style='padding:12px'>小栖视频</h3>"
                "<img src='/stream.mjpg' style='max-width:100%;display:block'/>"
                "</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path.startswith("/snapshot.jpg"):
            jpeg = self.get_jpeg()
            if not jpeg:
                self.send_error(503, "no frame")
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(jpeg)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(jpeg)
            return

        if self.path.startswith("/stream.mjpg"):
            self.send_response(200)
            self.send_header(
                "Content-Type",
                f"multipart/x-mixed-replace; boundary={self.boundary}",
            )
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                while True:
                    jpeg = self.get_jpeg()
                    if not jpeg:
                        time_sleep = __import__("time").sleep
                        time_sleep(0.05)
                        continue
                    self.wfile.write(
                        (
                            f"--{self.boundary}\r\n"
                            f"Content-Type: image/jpeg\r\n"
                            f"Content-Length: {len(jpeg)}\r\n\r\n"
                        ).encode("ascii")
                    )
                    self.wfile.write(jpeg)
                    self.wfile.write(b"\r\n")
                    self.wfile.flush()
                    __import__("time").sleep(0.01)
            except (BrokenPipeError, ConnectionResetError, OSError):
                return

        self.send_error(404)


class MjpegServer:
    """后台线程 HTTP 服务。"""

    def __init__(self, host: str, port: int, get_jpeg: FrameProvider) -> None:
        self._host = host
        self._port = port
        self._get_jpeg = get_jpeg
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def url(self) -> str:
        return f"http://{self._host}:{self._port}/stream.mjpg"

    def start(self) -> None:
        handler = type(
            "XiaoqiMjpegHandler",
            (_Handler,),
            {"get_jpeg": staticmethod(self._get_jpeg)},
        )
        self._httpd = ThreadingHTTPServer((self._host, self._port), handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
