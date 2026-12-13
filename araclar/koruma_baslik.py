#!/usr/bin/env python3
"""koruma_baslik.py — Y14 (v2.16.0) koruma_kapisi.py parcasi: `yerel.sh` ISARETLEYICI BASLIGI `X-Gedik-Test: GEDIK-TEST-<kosu-id>` (kosu-id = betigin dizin adi `gedik-<id>-yerel`'den).
Neden ayri dosya: koruma_kapisi.py kod sagligi tavaninda (<=400 satir). 72 url/yol/secenek/req vektoru (testler/koruma/vektorler.tsv) DEGISMEZ; bu 8 cagri onlara EK vakadir.
Olculen (127.0.0.1'de baslik kaydeden gecici sunucuya karsi, curl'un gercek istegi): GONDERILEN her istek (GET, GET + kullanici -H, POST, HEAD) basligi TEK kez ve dogru degerle tasir,
kullanici -H basligi korunur; REDDEDILEN istekte (loopback disi host, -x proxy, izin listesi disi secenek) sunucuya istek YOK ve cikis 3; log.tsv 6 / yanit.tsv 3 sutun; kosu-id sabit degil.
D1 kor kapi: mutantlar (baslik satiri silinir · deger sabitlenir · reddedilen de gonderilir) KIRMIZI yakmali. Yalniz standart kutuphane; yalniz 127.0.0.1'e baglanir; gecici dosyalar _calisma/ altinda."""
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from calisma_yeri import dizin_ac

REPO = Path(__file__).resolve().parent.parent
KOSU_ID = "20261213-0100-ab12"
DIGER_ID = "zz9"
CAGRILAR = [("get", ["/x"], True), ("kullanici-h", ["/h", "-H", "X-Foo: bar"], True), ("post", ["/p", "-X", "POST", "-d", "a=b"], True), ("head", ["/i", "-I"], True),
            ("dis-host", ["http://kotu.invalid/x"], False), ("proxy", ["/x", "-x", "http://127.0.0.1:9"], False), ("takip", ["/r", "-L"], False)]  # (ad, argv, gonderilir_mi)
VAKA = len(CAGRILAR) + 1  # + baska kosu-id'li bir cagri. BILINEN SINIR (V4-18): olcum yalniz bu varsayilan cagrilari kapsar; kullanicinin kendi argumaninda `-H 'X-Gedik-Test: ...'` ikinci baslik ekler (dusuk)


class Kayit:
    """127.0.0.1 gecici sunucu: her istegin (yontem, yol, {kucuk harf baslik: [degerler]}) kaydi."""

    def __init__(self):
        self.kayit, kilit, ust = [], threading.Lock(), self

        class H(BaseHTTPRequestHandler):
            def _y(self):
                with kilit:
                    ust.kayit.append((self.command, self.path, {k.lower(): self.headers.get_all(k) for k in self.headers.keys()}))
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(b"ok")

            do_GET = do_POST = do_HEAD = _y

            def log_message(self, *a):
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def kapat(self):
        self.srv.shutdown()
        self.srv.server_close()


def _kos(bash, betik, d, port, argv, env):
    """koruma_kapisi.betik_kos yontemi: betik LF + `base` dosyasi, `bash yerel.sh <argv>`, cwd = kosu dizini (adi gedik-<id>-yerel)."""
    try:
        (d / "yerel.sh").write_bytes(betik.encode("utf-8") + b"\n")
        (d / "base").write_bytes(f"http://127.0.0.1:{port}\n".encode())
        return subprocess.run([bash, "yerel.sh", *argv], cwd=d, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60).returncode
    except (subprocess.TimeoutExpired, OSError):
        return None  # ÖLÇÜLEMEDİ: _cagri_sorunlari bunu temiz saymaz (kapı 60 sn bekleyip çökmez)


def _satirlar(yol):
    p = Path(yol)
    return [x.split("\t") for x in p.read_text(encoding="utf-8", errors="replace").splitlines() if x] if p.is_file() else []


def _cagri_sorunlari(ad, gonderilir, rc, yeni, kosu_id):
    """Bir cagrinin sunucuya dusen istekleri (`yeni`) ve cikis kodu: gonderilen = tam 1 istek + dogru tek baslik; reddedilen = cikis 3 + 0 istek."""
    if rc is None:
        return [f"{ad}: betik koşturulamadı ya da 60 sn zaman aşımı (ÖLÇÜLEMEDİ, temiz sayılmaz)"]
    if not gonderilir:
        return [] if rc == 3 and not yeni else [f"{ad}: reddedilmesi gereken istek (cikis {rc}) sunucuya {len(yeni)} istek gonderdi (cikis 3 ve 0 istek olmali)"]
    baslik = [v.get("x-gedik-test") for _m, _p, v in yeni]
    s = [] if len(yeni) == 1 and baslik == [[f"GEDIK-TEST-{kosu_id}"]] else [f"{ad}: gonderilen istekte 'X-Gedik-Test: GEDIK-TEST-{kosu_id}' (tek baslik) yok: {len(yeni)} istek, baslik {baslik}"]
    if ad == "kullanici-h" and not (yeni and yeni[0][2].get("x-foo") == ["bar"]):
        s.append(f"{ad}: kullanici -H 'X-Foo: bar' basligi sunucuya ulasmadi")
    return s


def _log_sorunlari(d):
    log, yanit = _satirlar(d / "log.tsv"), _satirlar(d / "yanit.tsv")
    red = [x for x in log if len(x) > 5 and x[5].startswith("reddedildi")]
    ok = len(log) == len(CAGRILAR) and {len(x) for x in log} == {6} and len(red) == sum(not g for _a, _v, g in CAGRILAR) and {len(x) for x in yanit} == {3}
    return [] if ok else [f"log.tsv {len(log)} satir sutunlar {sorted({len(x) for x in log})}, reddedildi {len(red)}; yanit.tsv {len(yanit)} satir sutunlar {sorted({len(x) for x in yanit})}"]


def sorunlar(betik, bash, env):
    """Y14 sorunlari (bos liste = temiz): `betik` = yerel.sh blogu metni; env = proxy'siz ortam (koruma_kapisi._env())."""
    ust, srv = dizin_ac("koruma-baslik-", REPO), Kayit()
    s = []
    try:
        d = ust / f"gedik-{KOSU_ID}-yerel"
        d.mkdir()
        for ad, argv, gonderilir in CAGRILAR:
            once = len(srv.kayit)
            rc = _kos(bash, betik, d, srv.port, argv, env)
            s += _cagri_sorunlari(ad, gonderilir, rc, srv.kayit[once:], KOSU_ID)
        s += _log_sorunlari(d)
        d2 = ust / f"gedik-{DIGER_ID}-yerel"  # kosu-id dizin adindan turetilir, sabit degil
        d2.mkdir()
        once = len(srv.kayit)
        rc = _kos(bash, betik, d2, srv.port, ["/x"], env)
        s += [f"diger-id: {x}" for x in _cagri_sorunlari("get", True, rc, srv.kayit[once:], DIGER_ID)]
    finally:
        srv.kapat()
        shutil.rmtree(ust, ignore_errors=True)
    return s


def _degistir(metin, eski, yeni):
    if metin.count(eski) != 1:
        raise ValueError(f"mutant çıpası {metin.count(eski)} kez bulundu: {eski[:40]!r}")
    return metin.replace(eski, yeni)


def mutantlar(betik):
    """(ad, mutant yerel.sh) — her biri KIRMIZI yakmali; GONDERILEN bloktan turetilir (koruma_kapisi m1..m7'nin devami)."""
    return [("m8-baslik-satiri-yok", _degistir(betik, ' -H "X-Gedik-Test: GEDIK-TEST-$RID"', "")),
            ("m9-baslik-sabit-deger", _degistir(betik, "GEDIK-TEST-$RID", "GEDIK-TEST-sabit")),
            ("m10-reddedilen-gider", _degistir(betik, '[ -z "$red" ] || { echo "NOT SENT: $red"; exit 3; }', ":"))]


def oz_test_vakalari(betik, bash, env):
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)] — gonderilen blok YESIL, uc mutant KIRMIZI."""
    muts = mutantlar(betik)
    with ThreadPoolExecutor(max_workers=3) as ex:
        yakti = list(ex.map(lambda m: bool(sorunlar(m[1], bash, env)), muts))
    import koruma_kapisi  # tembel: koruma_kapisi bu modülü içe aktarır
    import saha_oynat
    dogru = [("GET", "/x", {"x-gedik-test": [f"GEDIK-TEST-{KOSU_ID}"]})]  # sunucuya doğru istek ulaşmış olsa bile rc=None (zaman aşımı/OSError) TEMİZ SAYILMAZ
    return [("koruma_baslik_temiz", bool(sorunlar(betik, bash, env)), False, "Y14 gönderilen yerel.sh: işaretleyici başlık gönderilene var, reddedilene yok")] + \
           [(f"koruma_{ad}", y, True, f"Y14 mutant {ad}: işaretleyici başlık/reddi bozulunca KIRMIZI") for (ad, _m), y in zip(muts, yakti)] + \
           [("koruma_baslik_rc_yok_gonderilen", bool(_cagri_sorunlari("get", True, None, dogru, KOSU_ID)), True, "Y14 betik zaman aşımı/OSError (rc=None), istek ulaşmış: temiz sayılmaz"),
            ("koruma_baslik_rc_yok_reddedilen", bool(_cagri_sorunlari("proxy", False, None, [], KOSU_ID)), True, "Y14 reddedilmesi gereken çağrıda rc=None: temiz sayılmaz"),
            ("koruma_cli_ref_arguman_yok", saha_oynat.cikis_kodu(koruma_kapisi.main, ["--ref"]) != 2, False, "koruma CLI: `--ref` argümansız → traceback değil çıkış 2 (ÖLÇÜLEMEDİ)")]
