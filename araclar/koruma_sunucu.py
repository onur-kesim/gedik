#!/usr/bin/env python3
"""koruma_sunucu.py — v2.16.1 Y2: koruma_kapisi.py'nin 400 satir tavani icin bolunen SUNUCU parcasi (davranis DEGISMEZ): kabul ettigi BAGLANTILARI sayan loopback sunucusu (Say),
AYNI portta 127.0.0.1 + 127.0.0.2 cifti (cift_sunucu) ve kapali port (kapali_port). Yalniz standart kutuphane; yalniz 127.0.0.0/8'e baglanir."""
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Say:
    """Kabul ettigi BAGLANTILARI sayan sunucu (TLS/bozuk istek de sayilir)."""

    def __init__(self, adres, port=0):
        self.n, self.kilit = 0, threading.Lock()
        ust = self

        class H(BaseHTTPRequestHandler):
            def _y(self):
                b = b"ok"
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(b)

            do_GET = do_POST = do_HEAD = _y

            def log_message(self, *a):
                pass

        class S(ThreadingHTTPServer):
            daemon_threads = True

            def process_request(self, request, client_address):
                with ust.kilit:
                    ust.n += 1
                super().process_request(request, client_address)

        self.srv = S((adres, port), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def kapat(self):
        self.srv.shutdown()
        self.srv.server_close()


def cift_sunucu():
    """A = 127.0.0.1:P, B = 127.0.0.2:P (AYNI port). B kurulamazsa (A, None)."""
    for _ in range(25):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        try:
            a = Say("127.0.0.1", port)
        except OSError:
            continue
        try:
            return a, Say("127.0.0.2", port)
        except OSError:
            a.kapat()
    return None, None


def kapali_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p
