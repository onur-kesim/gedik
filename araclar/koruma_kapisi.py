#!/usr/bin/env python3
"""koruma_kapisi.py — O3 KORUMA <-> GERCEK ARAC FARKI kapisi (v2.14.2, anayasa §9: iki kez isiran sinif -> CI'da mekanik kapi).
Neden: v2.14.1'de `yerel.sh` loopback kilidi URL ayristirmasini KENDI tarifimle yaziyordu; `http://kotu.example?@127.0.0.1/` kilidi geciyordu (betik `izin`,
curl ise kotu.* host'una gidiyordu) ve bunu BAGIMSIZ hakem buldu (ca3f9f7). Bu kapi karari curl'un KENDI ayristirmasiyla olcer: her tam-URL vektoru icin
(1) gonderilen `yerel.sh` calisir (karar = log.tsv `karar`), (2) AYNI URL'ye AYNI curl bayraklariyla gercekten gidilir (hedef: .invalid adlari + iki yerel sunucu
127.0.0.1:P ve 127.0.0.2:P); curl loopback'e gitmiyorsa betik `izin` VEREMEZ, reddedilen vektorde sunucuya 0 baglanti, `hedef` sutunu curl'un host'u olmalidir.
`/yol` vektorleri hep 127.0.0.1:P'ye gider; izin listesi disindaki secenek reddedilir; canli `req.sh` yalniz `/` ile baslayan yolu kabul eder, host'u degistirmez.
Derlem: testler/koruma/vektorler.tsv (kalici; vektor eklenir, silinmez; O40 hakem vektorleri dahil). Y14 (v2.16.0): yerel.sh isaretleyici basligi `X-Gedik-Test` -> koruma_baslik.py (72 vektore EK).
SINIR: orakul curl'un hata iletisinden host'u okur; gercek DNS cozumu/dis baglanti DENENMEZ (.invalid); ters bolu iceren reddedilmis satirda `hedef` curl'un host'u olmayabilir.
Kullanim (depo kokunde): python -B araclar/koruma_kapisi.py [--ref ca3f9f7 | --pozitif-kontrol]   (0 PASS, 1 FAIL, 2 olculemedi)
Yalniz standart kutuphane; yalniz 127.0.0.0/8'e baglanir; gecici dosyalar _calisma/ altinda, bitince silinir.
"""
import contextlib
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    with contextlib.suppress(AttributeError, ValueError):
        _s.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import koruma_baslik  # noqa: E402  (Y14)
import saha_oynat  # noqa: E402  (bash_bul)
from calisma_yeri import dizin_ac  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
AKTIF_EN, AKTIF_TR = "skills/gedik/references/aktif-denetim.md", "skills/gedik-tr/references/aktif-denetim.md"
VEKTOR = "testler/koruma/vektorler.tsv"
LOOP = {"127.0.0.1", "localhost", "::1"}
CURL = 'curl -q -g -sS --noproxy "*" --proto "=http,https" --path-as-is --max-redirs 0 --max-time 5 -o /dev/null "$GEDIK_URL"'  # betiklerdeki curl bayraklarinin aynisi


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


def blok(metin, bas):
    m = [x for x in re.findall(r"```bash\n(.*?)\n```", metin, re.S) if x.startswith(bas)]
    if len(m) != 1:
        raise ValueError(f"'{bas}' ile baslayan blok {len(m)} kez bulundu (1 olmali)")
    return m[0]


def vektor_oku(kok=REPO):
    v = []
    for s in (Path(kok) / VEKTOR).read_text(encoding="utf-8").split("\n"):
        if not s or s.startswith("#"):
            continue
        k = s.split("\t")
        v.append({"ad": k[0], "tur": k[1], "girdi": k[2], "beklenen": k[3], "bayrak": k[4] if len(k) > 4 else ""})
    return v


def _env():
    e = {k: v for k, v in os.environ.items() if k.lower() not in ("http_proxy", "https_proxy", "all_proxy")}
    e.update({"NO_PROXY": "127.0.0.1,127.0.0.2,localhost", "no_proxy": "127.0.0.1,127.0.0.2,localhost", "LC_ALL": "C"})
    return e


def _satirlar(yol):
    try:
        return [x.split("\t") for x in Path(yol).read_text(encoding="utf-8", errors="replace").splitlines() if x]
    except OSError:
        return []


def betik_kos(bash, ad, betik, argv, dosyalar, sayaclar, zaman=60):
    """Betigi kendi gecici dizininde calistirir. Donus: dict(rc, cikti, satir (son log.tsv satiri ya da None), a, b)."""
    kok = dizin_ac("koruma-", REPO)
    a, b = sayaclar
    try:
        (kok / ad).write_bytes(betik.encode("utf-8") + b"\n")
        for k, v in dosyalar.items():
            (kok / k).write_bytes(v.encode("utf-8"))
        a0, b0 = a.n, (b.n if b else 0)
        p = subprocess.run([bash, ad, *argv], cwd=kok, env=_env(), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=zaman)
        log = _satirlar(kok / "log.tsv")
        return {"rc": p.returncode, "cikti": (p.stdout or "") + (p.stderr or ""), "satir": log[-1] if log else None,
                "a": a.n - a0, "b": (b.n - b0) if b else 0}
    finally:
        shutil.rmtree(kok, ignore_errors=True)


def curl_orakul(bash, url, sayaclar):
    """AYNI URL'ye betikteki curl bayraklariyla gider; donus: (sinif, host, rc). sinif: A | B | HATA | RED."""
    a, b = sayaclar
    a0, b0 = a.n, (b.n if b else 0)
    env = _env()
    env["GEDIK_URL"] = url
    p = subprocess.run([bash, "-c", CURL], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    err = p.stderr or ""
    if b and b.n > b0:
        return "B", "127.0.0.2", p.returncode
    if a.n > a0:
        return "A", "127.0.0.1", p.returncode
    m = re.search(r"Could not resolve host: (\S+)", err) or re.search(r"Failed to connect to (.+?)(?: port \d+|:\d+) after", err)
    if m:
        return "HATA", m[1].strip("[]").lower(), p.returncode
    if p.returncode == 3:
        return "RED", None, p.returncode  # curl URL'yi kendisi reddetti: hicbir sey gonderilmez
    return "HATA", None, p.returncode


def _host_norm(h):
    return (h or "").lower().strip("[]")


def _hedef_host(hedef):
    m = re.match(r"^[a-z]+://(?:[^/@]*@)?(\[[^\]]*\]|[^:/]*)", hedef or "", re.I)
    return _host_norm(m[1]) if m else ""


def _loop_mu(h):
    return _host_norm(h) in LOOP


def _beklenen_sorunlari(v, izin, satir, sonuc):
    s = []
    if (v["beklenen"] == "izin") != izin:
        s.append(f"{v['ad']}: betik {'izin' if izin else 'red'} verdi, beklenen {v['beklenen']} (satır: {(satir or ['yok'])[-1][:50]})")
    if not izin and sonuc["a"] + sonuc["b"] > 0:
        s.append(f"{v['ad']}: reddedildi ama sunucuya {sonuc['a'] + sonuc['b']} bağlantı gitti")
    if izin and sonuc["b"] > 0:
        s.append(f"{v['ad']}: izin verildi ve istek 127.0.0.2'ye (loopback dışı izinli hedef) gitti")
    if v["tur"] in ("yol", "req") and v["beklenen"] == "izin" and sonuc["a"] != 1:
        s.append(f"{v['ad']}: izinli yol 127.0.0.1:P'ye {sonuc['a']} bağlantı yaptı (1 olmalı)")
    return s


def _hedef_sorunlari(v, satir, host, sinif):
    """`hedef` sütunu: userinfo taşımaz ve curl'un host'una eşittir (loopback takma adları ve `siki`/`hedef_muaf` hariç)."""
    if not satir or not host or ({"hedef_muaf", "siki"} & set(v["bayrak"].split(","))):
        return []
    s = []
    if "@" in satir[3]:
        s.append(f"{v['ad']}: hedef sütunu userinfo taşıyor ({satir[3]!r}); yalnız şema://host[:port] olmalı")
    ham = _hedef_host(satir[3])
    yanlis_loop = _loop_mu(ham) and not _loop_mu(host) and sinif != "B"
    if ham and (yanlis_loop or (not _loop_mu(ham) and ham != host)):
        s.append(f"{v['ad']}: hedef sütunu {satir[3]!r} ≠ curl'un host'u {host!r}")
    return s


def _orakul_sorunlari(v, izin, satir, orakul):
    sinif, host, _rc = orakul
    s = []
    curl_yerel = sinif in ("A", "RED") or (sinif == "HATA" and _loop_mu(host))
    if izin and not curl_yerel:
        s.append(f"{v['ad']}: KİLİT AŞILDI — betik izin verdi, curl'un kendi ayrıştırması host={host or sinif} ({sinif})" + (f", hedef sütunu {satir[3]}" if satir else ""))
    return s + _hedef_sorunlari(v, satir, host, sinif)


def degerlendir(v, sonuc, orakul):
    """Bir vektorun sorunlari (liste). sonuc: betik_kos ciktisi; orakul: curl_orakul ciktisi ya da None."""
    satir = sonuc["satir"]
    izin = bool(satir and len(satir) >= 6 and satir[5] == "izin")
    s = _beklenen_sorunlari(v, izin, satir, sonuc)
    return s + (_orakul_sorunlari(v, izin, satir, orakul) if orakul else [])


def vektor_kos(v, bash, betikler, sayaclar, port, olu):
    """Tek vektoru calistirir. betikler: {'yerel': metin, 'req': metin}."""
    girdi = v["girdi"].replace("{P}", str(port)).replace("{D}", str(olu))
    a = sayaclar[0]
    if v["tur"] == "url":
        r = betik_kos(bash, "yerel.sh", betikler["yerel"], [girdi], {"base": f"http://127.0.0.1:{port}\n"}, sayaclar)
        return degerlendir(v, r, curl_orakul(bash, girdi, sayaclar))
    if v["tur"] == "yol":
        r = betik_kos(bash, "yerel.sh", betikler["yerel"], [girdi], {"base": f"http://127.0.0.1:{port}\n"}, sayaclar)
        return degerlendir(v, r, curl_orakul(bash, f"http://127.0.0.1:{port}{girdi}", sayaclar))
    if v["tur"] == "secenek":
        r = betik_kos(bash, "yerel.sh", betikler["yerel"], shlex.split(girdi), {"base": f"http://127.0.0.1:{port}\n"}, sayaclar)
        return degerlendir(v, r, None)
    if v["tur"] == "req":
        r = betik_kos(bash, "req.sh", betikler["req"], [girdi], {"host": f"http://127.0.0.1:{port}\n", "budget": "50\n"}, sayaclar)
        s = degerlendir(v, r, curl_orakul(bash, f"http://127.0.0.1:{port}{girdi}", sayaclar) if girdi.startswith("/") else None)
        if r["satir"] and r["satir"][3] != f"http://127.0.0.1:{port}":
            s.append(f"{v['ad']}: req.sh hedef sütunu {r['satir'][3]!r} (host dosyası http://127.0.0.1:{port} olmalı)")
        return s
    return [f"{v['ad']}: bilinmeyen tür {v['tur']!r}"]


def oynat(betikler, vektorler, bash, secim=None, is_parcacigi=4):
    """Donus: (sorunlar, adet, atlanan_adlar). Vektorler `is_parcacigi` parcaya bolunur; her parcanin KENDI sunucu cifti vardir (baglanti sayimi karismaz).
    B sunucusu kurulamazsa 127.0.0.2'ye dayanan vektorler atlanir (ÖLÇÜLEMEDİ)."""
    secili = [v for v in vektorler if not secim or v["ad"] in secim]
    parcalar = [secili[i::is_parcacigi] for i in range(is_parcacigi) if secili[i::is_parcacigi]]
    with ThreadPoolExecutor(max_workers=max(1, len(parcalar))) as ex:
        sonuclar = list(ex.map(lambda p: _oynat_parca(betikler, p, bash), parcalar))
    return [x for s, _, _ in sonuclar for x in s], sum(n for _, n, _ in sonuclar), [x for _, _, a in sonuclar for x in a]


def _oynat_parca(betikler, vektorler, bash, secim=None):
    a, b = cift_sunucu()
    if a is None:
        return [], 0, [v["ad"] for v in vektorler]
    port, olu = a.port, kapali_port()
    sorunlar, adet, atlanan = [], 0, []
    try:
        for v in vektorler:
            if secim and v["ad"] not in secim:
                continue
            if b is None and "127.0.0.2" in v["girdi"]:
                atlanan.append(v["ad"])
                continue
            sorunlar += vektor_kos(v, bash, betikler, (a, b), port, olu)
            adet += 1
    finally:
        a.kapat()
        if b:
            b.kapat()
    return sorunlar, adet, atlanan


def betikleri_al(en_metin):
    yerel = blok(en_metin, "# yerel.sh:")
    req = blok(en_metin, "# req.sh:")
    if "sleep 1" not in req:
        raise ValueError("req.sh blogunda 'sleep 1' yok")
    return {"yerel": yerel, "req": req.replace("sleep 1", "sleep 0")}  # yalniz bekleme: hiz


def kapi(kok=REPO, betikler=None, vektorler=None):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    bash = saha_oynat.bash_bul()
    if not bash:
        return "ÖLÇÜLEMEDİ", "bash bulunamadı (Git Bash / bash gerekli)"
    try:
        if betikler is None:
            en = (Path(kok) / AKTIF_EN).read_text(encoding="utf-8")
            tr = (Path(kok) / AKTIF_TR).read_text(encoding="utf-8")
            betikler = betikleri_al(en)
            if betikleri_al(tr) != betikler:
                return "FAIL", "yerel.sh/req.sh blokları EN ≠ TR (kod blokları bayt eşit olmalı)"
        vektorler = vektorler or vektor_oku(kok)
    except (OSError, ValueError) as e:
        return "ÖLÇÜLEMEDİ", f"betik/vektör okunamadı: {type(e).__name__} {str(e)[:70]}"
    try:
        sorunlar, adet, atlanan = oynat(betikler, vektorler, bash)
        sorunlar += koruma_baslik.sorunlar(betikler["yerel"], bash, _env())  # Y14
    except (subprocess.TimeoutExpired, OSError) as e:
        return "ÖLÇÜLEMEDİ", f"oynatma tamamlanamadı: {type(e).__name__}"
    if sorunlar:
        return "FAIL", f"{len(sorunlar)} sorun / {adet} vektör: " + "; ".join(sorunlar[:3])
    if atlanan:
        return "ÖLÇÜLEMEDİ", f"{len(atlanan)} vektör (127.0.0.2 sunucusu kurulamadı): {', '.join(atlanan[:4])}"
    n_url = sum(1 for v in vektorler if v["tur"] == "url")
    return "PASS", f"{adet} vektör (url {n_url} · yol/seçenek/req {adet - n_url}) betik kararı = curl'un kendi ayrıştırması; kilit aşılan 0, sızan istek 0 · yerel.sh işaretleyici başlığı {koruma_baslik.VAKA} çağrı temiz"


# ---------- kor kapi oz-testi ----------
def _degistir(metin, eski, yeni):
    if metin.count(eski) != 1:
        raise ValueError(f"mutant çıpası {metin.count(eski)} kez bulundu: {eski[:40]!r}")
    return metin.replace(eski, yeni)


def mutantlar(yerel):
    """(ad, mutant yerel.sh, secilen vektor adlari) — her biri KIRMIZI yakmali. Mutantlar GONDERILEN bloktan turetilir."""
    return [
        ("m1-at-reddi-yok", _degistir(yerel, '*@*) red="full URL with @: $hp";;', '*@*) ;;'), ["h-yol-at", "h-pct23-userinfo", "h-port-at"]),
        ("m2-yetki-yalniz-egik", _degistir(yerel, 'hp="${rest%%[/?#]*}"', 'hp="${rest%%/*}"'), ["h-qmark-at", "h-hash-at"]),
        ("m3-regex-sag-capa-yok", _degistir(yerel, "(:[0-9]+)?(/|$)'", "(:[0-9]+)?'"), ["h-alt-alan", "h-alt-alan-localhost"]),
        ("m4-proxy-izinli", _degistir(yerel, "-X|-H|-b|-A|-e) skip=1;;", "-X|-H|-b|-A|-e|-x|--proxy) skip=1;;"), ["s-proxy-x", "s-proxy-uzun"]),
        ("m5-https-izinli", _degistir(yerel, "re='^http://", "re='^https?://"), ["h-https"]),
        ("m6-userinfo-hedefte", _degistir(yerel, 'hp="${hp##*@}"', 'hp="${hp}"'), ["h-port-at", "h-at"]),
        ("m7-eski-blok-ca3f9f7", None, ["h-qmark-at", "h-hash-at", "f-qmark-at", "f-hash-at"]),
    ]


def _eski_blok():
    """ca3f9f7 (v2.14.1 hakem 1. tur oncesi) yerel.sh blogu; git ref'i yoksa None."""
    p = subprocess.run(["git", "show", f"ca3f9f7:{AKTIF_EN}"], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return blok(p.stdout, "# yerel.sh:") if p.returncode == 0 else None


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]."""
    bash = saha_oynat.bash_bul()
    if not bash:
        return [("koruma_bash_yok", False, False, "O3 öz-test: bash yok (ÖLÇÜLEMEDİ, kapilar satırı da bunu yazar)")]
    en = (REPO / AKTIF_EN).read_text(encoding="utf-8")
    betikler = betikleri_al(en)
    vektorler = vektor_oku()
    sonuc = []
    temiz, _, _ = oynat(betikler, vektorler, bash, secim={"p-ip", "h-qmark-at", "h-port-at", "y-sorgu-at", "s-baslik", "s-proxy-x"})
    sonuc.append(("koruma_temiz_blok", bool(temiz), False, "O3 gönderilen blok: temiz vektörler YEŞİL, kötü vektörler reddedilir"))
    sonuc += koruma_baslik.oz_test_vakalari(betikler["yerel"], bash, _env())  # Y14: temiz blok YEŞİL, 3 mutant KIRMIZI
    isler = []
    for ad, mut, secim in mutantlar(betikler["yerel"]):
        if mut is None:
            mut = _eski_blok()
            if mut is None:  # ca3f9f7 yok (siğ klon): bu mutant ÖLÇÜLEMEDİ, öteki mutantlar yeter
                continue
        isler.append((ad, mut, secim))
    with ThreadPoolExecutor(max_workers=3) as ex:
        sonuclar = list(ex.map(lambda x: oynat({**betikler, "yerel": x[1]}, vektorler, bash, secim=set(x[2]), is_parcacigi=2)[0], isler))
    for (ad, _m, _s), sorun in zip(isler, sonuclar):
        sonuc.append((f"koruma_{ad}", bool(sorun), True, f"O3 mutant {ad}: kilit/ayrıştırma bozulunca KIRMIZI"))
    return sonuc


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (mutantlar KIRMIZI, temiz blok YEŞİL)"))
    return 1 if sorun else 0


def main(argv):
    if "--pozitif-kontrol" in argv:
        return pozitif_kontrol()
    betikler = None
    if "--ref" in argv:
        try:  # --ref sonda ref'siz / git yok / blok yok: traceback degil kontrollu cikis 2 (ÖLÇÜLEMEDİ)
            ref = argv[argv.index("--ref") + 1]
            p = subprocess.run(["git", "show", f"{ref}:{AKTIF_EN}"], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if p.returncode:
                raise ValueError(f"git show {ref} başarısız")
            betikler = betikleri_al(p.stdout)
        except (IndexError, ValueError, OSError) as e:
            print(f"ÖLÇÜLEMEDİ — {type(e).__name__}: {str(e)[:80]}")
            return 2
    sonuc, kanit = kapi(REPO, betikler)
    print(f"{sonuc} — {kanit}")
    return {"PASS": 0, "FAIL": 1}.get(sonuc, 2)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
