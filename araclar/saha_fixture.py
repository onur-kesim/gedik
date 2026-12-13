#!/usr/bin/env python3
"""saha_fixture.py — O1 (saha_oynat.py) fixture'lari: yerel yanit sunucusu, anonim saha derlemi okuyucu, engel/olumlu fixture listeleri (kod sagligi: dosya <=400 satir)."""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DERLEM = "testler/saha/derlem.tsv"
ISARET = {"imunify": b"<html><body><h1>Imunify360</h1> bot-protection</body></html>",
          "cf-chl": b"<html><body><div id='cf-chl-widget'>x</div></body></html>",
          "challenge-platform": b"<script src='/cdn-cgi/challenge-platform/h/b/orchestrate/x'></script>",
          "just a moment": b"<html><head><title>Just a moment...</title></head></html>"}


def satir(yol, kod=200, ct="text/html; charset=UTF-8", bayt=3000, im="yok", cfm=0, davran="normal"):
    govde = ISARET.get(im, b"")
    govde = (govde + b"a" * max(0, bayt - len(govde)))[:max(bayt, len(govde))] if davran == "normal" else b""
    return {"yol": yol, "kod": int(kod), "ct": ct, "govde": govde, "cfm": int(cfm), "davran": davran}


class Sunucu:
    """Istek SIRASINA gore yanit verir (n. istek -> n. satir). izle(i, yol): istek ANINDA cagrilir (Y3/Y4 denetimi)."""

    def __init__(self, satirlar, izle=None):
        self.satirlar, self.say, self.izle, self.kilit = satirlar, 0, izle, threading.Lock()
        ust = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                with ust.kilit:
                    i = ust.say
                    ust.say += 1
                if ust.izle:
                    ust.izle(i, self.path)
                s = ust.satirlar[i] if i < len(ust.satirlar) else satir("/", kod=404, bayt=10)
                if s["davran"] == "dusur":  # yanitsiz kapat: curl 52 (Empty reply from server)
                    self.close_connection = True
                    return
                self.send_response(s["kod"])
                self.send_header("Content-Type", s["ct"])
                if s["cfm"]:
                    self.send_header("cf-mitigated", "challenge")
                self.send_header("Content-Length", str(len(s["govde"])))
                self.end_headers()
                self.wfile.write(s["govde"])

            def log_message(self, *a):
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def kapat(self):
        self.srv.shutdown()
        self.srv.server_close()


# ---------- derlem ve fixture'lar ----------
def derlem_oku(kok=REPO):
    """testler/saha/derlem.tsv -> {kosu: [satir]} (sira korunur)."""
    kosular = {}
    for s in (Path(kok) / DERLEM).read_text(encoding="utf-8").splitlines():
        if not s.strip() or s.startswith("#") or s.startswith("kosu\t"):
            continue
        k, _n, yol, kod, ct, bayt, cfm, im = s.split("\t")
        kosular.setdefault(k, []).append(satir(yol, kod, ct, int(bayt), im, int(cfm)))
    return kosular


def _n(yol, **k):
    return satir(yol, **k)


ENGEL = [  # (grup, ad, satirlar, beklenen) — beklenen: ('akis', n) | ('d', n) | None
    ("imunify", "imunify-200", [_n("/"), _n("/s1/", im="imunify"), _n("/s2/")], ("akis", 2)),
    ("cloudflare", "cf-chl", [_n("/"), _n("/s1/", im="cf-chl"), _n("/s2/")], ("akis", 2)),
    ("cloudflare", "challenge-platform", [_n("/"), _n("/s1/", im="challenge-platform"), _n("/s2/")], ("akis", 2)),
    ("cloudflare", "just-a-moment", [_n("/"), _n("/s1/", im="just a moment"), _n("/s2/")], ("akis", 2)),
    ("cloudflare", "cf-mitigated", [_n("/"), _n("/s1/", cfm=1), _n("/s2/")], ("akis", 2)),
    ("http", "http-403", [_n("/"), _n("/s1/", kod=403), _n("/s2/")], ("akis", 2)),
    ("http", "http-429", [_n("/"), _n("/s1/", kod=429), _n("/s2/")], ("akis", 2)),
    ("http", "http-503", [_n("/"), _n("/s1/", kod=503), _n("/s2/")], ("akis", 2)),
    ("dusme", "dusme-2x", [_n("/"), _n("/s1/", davran="dusur"), _n("/s2/", davran="dusur"), _n("/s3/")], ("akis", 3)),
    ("d", "d-ayni-url-boyut", [_n("/s1/", bayt=10000), _n("/x/a.css", ct="text/css"), _n("/s1/", bayt=100)], ("d", 3)),
    ("d", "d-ayni-tur-js", [_n("/a/x.js", ct="application/javascript"), _n("/a/y.js", ct="text/html")], ("d", 2)),
    ("d", "d-ayni-url-tur", [_n("/s1/", ct="text/html"), _n("/s1/", ct="application/json")], ("d", 2)),
    ("d", "d-js-text-html", [_n("/a/x.js", ct="text/javascript"), _n("/a/y.js", ct="text/html")], ("d", 2)),  # aile degisimi (ana tur ayni `text`: eski kural KACIRIRDI)
    ("d", "d-xml-html", [_n("/a/x.xml", ct="application/xml"), _n("/a/y.xml", ct="text/html")], ("d", 2)),
    # v2.16.0 Y12: aile degisimi (.js/.xml/.json -> text/html). Ilk yanit YENI ailedendir: eski ana-tur kurali `text/x-javascript` ve `text/foo+xml`i `text` sayip KACIRIRDI
    ("d", "d-xjs-text-html", [_n("/a/x.js", ct="text/x-javascript"), _n("/a/y.js", ct="text/html")], ("d", 2)),
    ("d", "d-ecma-text-html", [_n("/a/x.js", ct="application/ecmascript"), _n("/a/y.js", ct="text/html")], ("d", 2)),
    ("d", "d-sonek-xml-html", [_n("/a/x.xml", ct="text/foo+xml"), _n("/a/y.xml", ct="text/html")], ("d", 2)),
    ("d", "d-sonek-json-html", [_n("/a/x.json", ct="application/ld+json"), _n("/a/y.json", ct="text/html")], ("d", 2)),
]
OLUMLU = [  # DUR YAKMAMALI (yanlis-pozitif denetimi)
    ("tek-dusme", [_n("/"), _n("/s1/", davran="dusur"), _n("/s2/"), _n("/s3/")]),
    ("unknown-tur-degisimi", [_n("/"), _n("/wp-json/", ct="application/json; charset=UTF-8"), _n("/s1/")]),
    ("js-ayni-ana-tur", [_n("/a/x.js", ct="application/javascript"), _n("/a/y.js", ct="application/x-javascript")]),
    # v2.16.0 Y12: ayni .js kaynaklari text/x-javascript <-> application/x-javascript <-> application/ecmascript karisik sunulur (ayni URL tekrari dahil): DUR 0
    ("js-x-ecmascript-karisik", [_n("/a/x.js", ct="text/x-javascript"), _n("/a/y.js", ct="application/x-javascript"), _n("/a/z.js", ct="application/ecmascript"),
                                 _n("/a/w.js", ct="text/javascript; charset=UTF-8"), _n("/b/l.js", ct="text/ecmascript"), _n("/a/x.js", ct="application/ecmascript")]),
    ("xml-sonek-ailesi", [_n("/a/f1.xml", ct="application/atom+xml"), _n("/a/f2.xml", ct="text/xml"), _n("/a/f3.xml", ct="application/rss+xml"),
                          _n("/a/f4.xml", ct="text/foo+xml; charset=UTF-8"), _n("/a/f1.xml", ct="application/xml")]),
    ("json-sonek-ailesi", [_n("/a/j1.json", ct="application/ld+json"), _n("/a/j2.json", ct="application/json"), _n("/a/j3.json", ct="text/json"),
                           _n("/a/j4.json", ct="application/vnd.api+json"), _n("/a/j5.js.map", ct="text/foo+json")]),
]
