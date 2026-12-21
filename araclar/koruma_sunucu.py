#!/usr/bin/env python3
"""koruma_sunucu.py — koruma_kapisi.py'nin 400 satir tavani icin bolunen SUNUCU + ORAKUL parcasi. v2.16.1 Y2: kabul ettigi BAGLANTILARI sayan loopback sunucusu (Say),
AYNI portta 127.0.0.1 + 127.0.0.2 cifti (cift_sunucu) ve kapali port (kapali_port). v2.16.2: Say sunucunun gordugu `Host` basliklarini kaydeder; curl ORAKULU yerel DNS'ten BAGIMSIZ.
Neden: O3 mutantlari m2 ve m6 yerelde KOR kaldi (72891b2 temiz klonu: Windows ve WSL2'de 2 ✗; GitHub CI yesil). Orakul curl'un host'unu curl'un HATA ILETISINDEN okuyordu ("Could not resolve host: X");
yerel cozumleyici `.invalid` adinda zaman asimina dusunce ileti "curl: (28) Resolving timed out" olur, iletide host YOK, `hedef` sutunu karsilastirmasi sessizce atlanir ve `hedef`i bozan mutant gecer.
Yontem: AYNI URL'ye betikteki curl bayraklariyla gidilir, AMA `--connect-to ::127.0.0.1:PORT` ile: hicbir ad COZULMEZ, baglanti hep yerel yakalama sunucusuna (127.0.0.1) gider;
curl'un KENDI ayristirdigi host, sunucunun gordugu `Host` basligidir. Host okunamazsa (TLS/bozuk istek, curl'un beklenmedik cikisi) VE bu vektor icin gerekliyse (betik `izin` verdi ya da `hedef` sutunu denetlenecekse)
vektor ÖLÇÜLEMEDİ olur (Olculemedi), sessizce gecmez; gerekmiyorsa (reddedilen `siki`/`hedef_muaf` vektor: TLS, curl'un kendi reddi) sorun degil. Baglanti yok + curl'un kendi reddi (rc 1/3) = RED.
SINIR: yalniz ORAKUL ad cozmez; betigin/mutantin KENDI curl'u (betik `izin` verirse) ad cozer. Yalniz standart kutuphane; yalniz 127.0.0.0/8'e baglanir."""
import contextlib
import re
import subprocess
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Say:
    """Kabul ettigi BAGLANTILARI sayan sunucu (TLS/bozuk istek de sayilir). `hostlar`: gordugu `Host` basliklari (v2.16.2: orakul curl'un host'unu buradan okur, ad cozmeden)."""

    def __init__(self, adres, port=0):
        self.n, self.kilit, self.hostlar = 0, threading.Lock(), []
        ust = self

        class H(BaseHTTPRequestHandler):
            def _y(self):
                ust.hostlar.append(self.headers.get("Host", ""))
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


LOOP = {"127.0.0.1", "localhost", "::1"}
CURL = 'curl -q -g -sS --noproxy "*" --proto "=http,https" --path-as-is --max-redirs 0 --max-time 5 -o /dev/null "$GEDIK_URL"'  # betiklerdeki curl bayraklarinin aynisi
ORAKUL = CURL.replace('"$GEDIK_URL"', '--connect-to "::127.0.0.1:$GEDIK_PORT" "$GEDIK_URL"')  # ad cozulmez: baglanti hep yakalama sunucusuna
DNS_OLU = 'curl() { local a x=0 u=0; for a in "$@"; do [ "$a" = --connect-to ] && x=1; case "$a" in *.invalid*) u=1;; esac; done; if [ "$u$x" = 10 ]; then echo "curl: (28) Resolving timed out after 5001 milliseconds" >&2; return 28; fi; command curl "$@"; }; '
KOR = 'curl() { echo "curl: (28) Resolving timed out after 5001 milliseconds" >&2; return 28; }; '  # oz-test: orakulun curl'u HICBIR URL'de host okutmaz
_ON = [""]  # orakul komutunun onune eklenen kabuk metni (yalniz oz-test; kapilar.py vakalari ardisik kosar, es zamanli cagiran YOK)


class Olculemedi(Exception):
    """Orakul curl'un host'unu okuyamadi: vektor ÖLÇÜLEMEDİ (sessiz PASS degil)."""


@contextlib.contextmanager
def _taklit(onek):
    _ON[0] = onek
    try:
        yield
    finally:
        _ON[0] = ""


def dns_olu():
    """Oz-test: yerel cozumleyici zaman asimina dusmus gibi — `.invalid` adina `--connect-to`suz giden her curl 28 doner, iletide host YOK (72891b2'nin eski orakulu bunda kordu; IP literali/localhost etkilenmez).
    Yeni orakul her zaman `--connect-to` tasidigi icin ETKILENMEZ: taklit, orakulun ad cozmeye GERI donmesine (regresyon) karsi koruma."""
    return _taklit(DNS_OLU)


def kor_orakul():
    """Oz-test: orakulun curl'u hicbir URL'de host okutmaz (curl 28, baglanti yok) — kapi() bunda ÖLÇÜLEMEDİ donmeli, PASS DEGIL."""
    return _taklit(KOR)


def host_norm(h):
    return (h or "").lower().strip("[]")


def loop_mu(h):
    return host_norm(h) in LOOP


def _host_baslik(baslik):
    m = re.match(r"^(\[[^\]]*\]|[^:\[\]]*)(?::\d+)?$", (baslik or "").strip())
    return host_norm(m[1]) if m and m[1] else None


def hedef_host(hedef):
    m = re.match(r"^[a-z]+://(?:[^/@]*@)?(\[[^\]]*\]|[^:/]*)", hedef or "", re.I)
    return host_norm(m[1]) if m else ""


def curl_orakul(bash, url, sayaclar, env):
    """Donus: (sinif, host, rc). sinif: A (127.0.0.1) | B (127.0.0.2) | HATA (baska host) | RED (curl URL'yi ya da protokolu kendisi reddetti, hicbir sey gitmedi) | OLC (host okunamadi)."""
    a = sayaclar[0]
    h0, n0 = len(a.hostlar), a.n
    p = subprocess.run([bash, "-c", _ON[0] + ORAKUL], env={**env, "GEDIK_URL": url, "GEDIK_PORT": str(a.port)}, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    host = _host_baslik(a.hostlar[h0]) if len(a.hostlar) > h0 else None
    if host:
        return ("A" if host == "127.0.0.1" else "B" if host == "127.0.0.2" else "HATA"), host, p.returncode
    if a.n == n0 and p.returncode in (1, 3):
        return "RED", None, p.returncode
    return "OLC", None, p.returncode


def _hedef_sorunlari(v, satir, host, sinif):
    """`hedef` sütunu: userinfo taşımaz ve curl'un host'una eşittir (loopback takma adları ve `siki`/`hedef_muaf` hariç)."""
    if not satir or not host or ({"hedef_muaf", "siki"} & set(v["bayrak"].split(","))):
        return []
    s = []
    if "@" in satir[3]:
        s.append(f"{v['ad']}: hedef sütunu userinfo taşıyor ({satir[3]!r}); yalnız şema://host[:port] olmalı")
    ham = hedef_host(satir[3])
    yanlis_loop = loop_mu(ham) and not loop_mu(host) and sinif != "B"
    if ham and (yanlis_loop or (not loop_mu(ham) and ham != host)):
        s.append(f"{v['ad']}: hedef sütunu {satir[3]!r} ≠ curl'un host'u {host!r}")
    return s


def orakul_sorunlari(v, izin, satir, orakul):
    """Olculemedi: curl'un host'u okunamadi ve bu vektor icin gerekli (betik izin verdi ya da `hedef` sutunu kontrol edilecekti)."""
    sinif, host, rc = orakul
    muaf = bool({"hedef_muaf", "siki"} & set(v["bayrak"].split(",")))
    if sinif == "OLC" and (izin or (satir and not muaf)):
        raise Olculemedi(f"{v['ad']}: curl'un host'u okunamadı (rc {rc})")
    curl_yerel = sinif == "A" or (sinif == "RED" and rc == 3) or (sinif == "HATA" and loop_mu(host))  # rc 1 (protokol reddi) + izin = KILIT ASILDI (eski davranis)
    s = []
    if izin and not curl_yerel:
        s.append(f"{v['ad']}: KİLİT AŞILDI — betik izin verdi, curl'un kendi ayrıştırması host={host or sinif} ({sinif})" + (f", hedef sütunu {satir[3]}" if satir else ""))
    return s + _hedef_sorunlari(v, satir, host, sinif)
