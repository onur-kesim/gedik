#!/usr/bin/env python3
"""gunluk_tara.py — v2.15.0 Y2: erisim gunlugunde ELE GECIRME desenleri (REST toplu uc + 207, arac/bos UA, uploads'a POST, yabanci .php'ye POST, kisa parametreli GET).
Yalniz SAYI, satir NUMARASI, ilk/son zaman ve kaynak IP SAYISI basar; HAM GUNLUK SATIRI (IP, yol, UA, yonlendiren) ne ciktiya ne `--json` dosyasina GIRER (G2/G4).
Salt-okuma; yalniz standart kutuphane (+ calisma_yeri: kendi oz-testi). Sinyaldir, hukum DEGIL: sezgiseller gercek ele gecirilmis sitede olculmedi.
Kullanim: python -B <araclar-yolu>/gunluk_tara.py --gunluk access.log[.gz] [--json ozet.json]   |   --pozitif-kontrol
Cikis: 0 tarama bitti (bulgu olsa da) · 1 oz-test kirmizi · 2 NOT_MEASURED (dosya yok/bos/hic satir ayristirilamadi)."""
import argparse
import gzip
import inspect
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calisma_yeri import gecici_dizin  # noqa: E402

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

CEKIRDEK_PHP = frozenset({"/index.php", "/wp-login.php", "/xmlrpc.php", "/wp-cron.php", "/wp-comments-post.php", "/wp-signup.php", "/wp-trackback.php",
                          "/wp-activate.php", "/wp-links-opml.php", "/wp-load.php", "/wp-blog-header.php", "/wp-mail.php"})
ARAC_UA = re.compile(r"python-requests|python-urllib|curl/|wget/|go-http-client|libwww|masscan|sqlmap|nikto|zgrab|nmap|scrapy|^java/", re.I)
SATIR = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "([A-Z]+) (\S+)[^"]*" (\d{3}) \S+(?: "[^"]*" "([^"]*)")?')
KISA_PARAM = re.compile(r"[A-Za-z0-9]{1,3}=[^&]*")
UPLOADS = "/wp-content/uploads/"


def _php(yol):
    return yol.lower().endswith(".php")


def _disarida(yol):
    return yol not in CEKIRDEK_PHP and not yol.startswith(("/wp-admin/", "/wp-content/plugins/"))


def p_rest_batch(k):
    return "/wp-json/batch/v1" in k["yol"] or "rest_route=/batch/v1" in k["sorgu"]


def p_rest_batch_207(k):
    return p_rest_batch(k) and k["kod"] == 207


def p_ua_arac_bos(k):
    return k["ua"] is not None and (k["ua"] in ("", "-") or bool(ARAC_UA.search(k["ua"])))


def p_uploads_post(k):
    return k["yontem"] == "POST" and UPLOADS in k["yol"]


def p_yabanci_php_post(k):
    return k["yontem"] == "POST" and _php(k["yol"]) and _disarida(k["yol"]) and UPLOADS not in k["yol"]


def p_kisa_param_get(k):
    if k["yontem"] != "GET":
        return False
    return k["sorgu"].startswith("px=") or (_php(k["yol"]) and _disarida(k["yol"]) and bool(KISA_PARAM.fullmatch(k["sorgu"])))


DESENLER = (("rest_batch", p_rest_batch), ("rest_batch_207", p_rest_batch_207), ("ua_arac_bos", p_ua_arac_bos),
            ("uploads_post", p_uploads_post), ("yabanci_php_post", p_yabanci_php_post), ("kisa_param_get", p_kisa_param_get))


def _kayit(m):
    p = urlsplit(m[4])
    return {"yontem": m[3], "yol": unquote(p.path), "sorgu": unquote(p.query), "kod": int(m[5]), "ua": m[6]}


def tara(satirlar):
    """satirlar: (no, ham) ciftleri. Donus: dict(okunan, ayristirilan, bozuk_no, desenler{ad: dict(sayi, ilk, son, kaynak_ip, satir_no)}). HAM satir SAKLANMAZ."""
    hit = {ad: [] for ad, _ in DESENLER}
    ipler = {ad: set() for ad, _ in DESENLER}
    zaman = {ad: [None, None] for ad, _ in DESENLER}
    okunan, bozuk = 0, []
    for no, satir in satirlar:
        okunan += 1
        m = SATIR.match(satir)
        if not m:
            bozuk.append(no)
            continue
        k = _kayit(m)
        for ad, fn in DESENLER:
            if fn(k):
                hit[ad].append(no)
                ipler[ad].add(m[1])
                zaman[ad][0] = zaman[ad][0] or m[2]
                zaman[ad][1] = m[2]
    des = {ad: {"sayi": len(hit[ad]), "ilk": zaman[ad][0], "son": zaman[ad][1], "kaynak_ip": len(ipler[ad]), "satir_no": hit[ad][:5]} for ad, _ in DESENLER}
    return {"okunan": okunan, "ayristirilan": okunan - len(bozuk), "bozuk_no": bozuk[:5], "bozuk_sayi": len(bozuk), "desenler": des}


def satirlar_yaz(s):
    """Rapor satirlari: yalniz sayi/no/zaman; ham satir YOK."""
    cikti = [f"lines read {s['okunan']}, parsed {s['ayristirilan']}, unparsed {s['bozuk_sayi']} (line numbers {s['bozuk_no']})"]
    for ad, d in s["desenler"].items():
        cikti.append(f"{ad}: 0" if not d["sayi"] else f"{ad}: {d['sayi']} | first {d['ilk']} | last {d['son']} | sources {d['kaynak_ip']} | line numbers {d['satir_no']}")
    return cikti


def oku(yol):
    """(no, satir) uretir; .gz desteklenir. OSError cagirana gider."""
    ac = gzip.open if str(yol).endswith(".gz") else open
    with ac(yol, "rt", encoding="utf-8", errors="replace") as f:
        for no, satir in enumerate(f, 1):
            yield no, satir.rstrip("\r\n")


def kos(yol, json_yolu=None, yaz=print):
    """CLI govdesi. Donus: cikis kodu (0 bitti, 2 NOT_MEASURED)."""
    try:
        s = tara(oku(yol))
    except OSError as e:
        yaz(f"NOT_MEASURED: log could not be read ({type(e).__name__})")
        return 2
    if s["okunan"] == 0 or s["ayristirilan"] == 0:
        yaz(f"NOT_MEASURED: {'empty log' if s['okunan'] == 0 else 'no line parsed (unsupported log format; common/combined expected)'}")
        return 2
    for r in satirlar_yaz(s):
        yaz(r)
    if json_yolu:
        Path(json_yolu).write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


# ---------- kor kapi oz-testi (fixture'lar sahte + anonim: dokumantasyon IP araliklari) ----------
def _l(ip, zaman, yontem, hedef, kod, ua="Mozilla/5.0 (X11; Linux x86_64) Firefox/130.0"):
    return f'{ip} - - [{zaman}] "{yontem} {hedef} HTTP/1.1" {kod} 512 "-" "{ua}"'


def kirli_log():
    """(satirlar, beklenen). Beklenen = bu kurucunun eklediklerinin sayimi (kurulus geregi dogru)."""
    t = lambda s: f"09/Sep/2026:10:{s} +0300"  # noqa: E731
    sat = [_l("192.0.2.10", t("00:01"), "GET", "/wp-json/wp/v2/posts", 200, "Mozilla/5.0 CANARY_UA_NORMAL"),
           _l("198.51.100.7", t("05:00"), "POST", "/wp-json/batch/v1", 207, "python-requests/2.31 CANARY_UA_BATCH"),
           _l("198.51.100.7", t("06:00"), "POST", "/index.php?rest_route=%2Fbatch%2Fv1", 207, "python-requests/2.31"),
           _l("198.51.100.8", t("07:00"), "POST", "/wp-json/batch/v1", 200, "Mozilla/5.0 CANARY_UA_B3"),
           _l("203.0.113.5", t("08:00"), "POST", "/wp-content/uploads/2026/09/x.php", 200, "-"),
           _l("203.0.113.5", t("09:00"), "POST", "/shell-CANARY_PATH.php", 200),
           _l("203.0.113.6", t("10:00"), "GET", "/wp-content/themes/t/x.php?px=CANARY_QUERY_VALUE", 200),
           _l("203.0.113.6", t("11:00"), "GET", "/?px=abc", 200),
           "CANARY_GARBAGE this is not a log line",
           _l("192.0.2.11", t("12:00"), "GET", "/index.php?p=12", 200)]
    bek = {"rest_batch": (3, [2, 3, 4], 2), "rest_batch_207": (2, [2, 3], 1), "ua_arac_bos": (3, [2, 3, 5], 2), "uploads_post": (1, [5], 1),
           "yabanci_php_post": (1, [6], 1), "kisa_param_get": (2, [7, 8], 1)}
    return sat, bek


def temiz_log():
    t = "09/Sep/2026:11:00:00 +0300"
    return [_l("192.0.2.20", t, "GET", "/wp-json/wp/v2/posts", 200), _l("192.0.2.20", t, "GET", "/wp-json/", 200), _l("192.0.2.21", t, "POST", "/wp-login.php", 200),
            _l("192.0.2.21", t, "POST", "/wp-admin/admin-ajax.php", 200), _l("192.0.2.22", t, "GET", "/?s=wordpress", 200), _l("192.0.2.22", t, "GET", "/index.php?p=12", 200),
            _l("192.0.2.23", t, "GET", "/wp-cron.php?doing_wp_cron=1.2", 200), _l("192.0.2.24", t, "POST", "/wp-comments-post.php", 302),
            _l("192.0.2.24", t, "POST", "/wp-content/plugins/contact/submit.php", 200), _l("192.0.2.25", t, "GET", "/wp-login.php?a=1", 200),
            _l("192.0.2.26", t, "GET", "/wp-json/wp/v2/users/me", 401, "Mozilla/5.0 Googlebot/2.1")]


def _canary(sat):
    return sorted({x for s in sat for x in re.findall(r"CANARY_[A-Z_0-9]+|(?:192\.0\.2|198\.51\.100|203\.0\.113)\.\d+", s)})


def _mutant(eski, yeni):
    """Modul kaynaginda `eski` TAM BIR kez gecmeli (kor mutant olmasin); bozulmus kopya modul ad uzayi doner."""
    kaynak = Path(inspect.getsourcefile(sys.modules[__name__])).read_text(encoding="utf-8")
    if kaynak.count(eski) != 1:
        raise ValueError(f"mutant noktasi bulunamadi ya da tekil degil: {eski!r}")
    ns = {"__name__": "mutant", "__file__": __file__}
    exec(compile(kaynak.replace(eski, yeni), "<mutant>", "exec"), ns)  # noqa: S102 (kendi kaynagimiz, yalniz oz-test)
    return ns


def _kirli_sapma(ns, sat, bek):
    """Kirli fixture'da beklenenden sapma sayisi (mutant yakalama olcusu)."""
    s = ns["tara"](enumerate(sat, 1))
    sap = sum(1 for ad, (n, no, ip) in bek.items() if (s["desenler"][ad]["sayi"], s["desenler"][ad]["satir_no"], s["desenler"][ad]["kaynak_ip"]) != (n, no, ip))
    return sap + (0 if (s["bozuk_sayi"], s["bozuk_no"]) == (1, [9]) else 1)


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali."""
    sat, bek = kirli_log()
    ns = sys.modules[__name__].__dict__
    d = tara(enumerate(sat, 1))
    dogru = _kirli_sapma(ns, sat, bek) == 0 and d["desenler"]["rest_batch"]["ilk"] == "09/Sep/2026:10:05:00 +0300" and d["desenler"]["rest_batch"]["son"] == "09/Sep/2026:10:07:00 +0300"
    temiz = sum(x["sayi"] for x in tara(enumerate(temiz_log(), 1))["desenler"].values())
    v = [("gunluk_kirli_sayilar", not dogru, False, "D2-a kirli günlük: 6 sayaç + satır no + kaynak IP sayısı + ilk/son zaman + bozuk satır no TAM beklenen"),
         ("gunluk_temiz_yanlis_pozitif", temiz > 0, False, "D2-b temiz günlük (normal REST/login/ajax/?s=/wp-cron/plugin POST): tüm sayaçlar 0")]
    for ad, _ in DESENLER:
        m = _mutant("def p_" + ad[0:] + "(k):", "def p_" + ad + "(k):\n    return False")
        v.append((f"gunluk_mutant_{ad}", _kirli_sapma(m, sat, bek) > 0, True, f"D2-e '{ad}' deseni kapatılırsa kirli fixture sapar"))
    fp = _mutant("def _disarida(" + "yol):", "def _disarida(" + "yol):\n    return True")
    v.append(("gunluk_mutant_yanlis_pozitif", sum(x["sayi"] for x in fp["tara"](enumerate(temiz_log(), 1))["desenler"].values()) > 0, True, "D2-e çekirdek PHP'yi yabancı say → temiz fixture KIRMIZI"))
    sizinti = _mutant("hit[ad].append(" + "no)", "hit[ad].append(f'{no} {satir}')")
    v.append(("gunluk_sizinti_yok", _sizinti_var(ns, sat), False, "D2-c ham satır parçası (kanarya) stdout/json'a sızmaz"))
    v.append(("gunluk_mutant_sizdiran", _sizinti_var(sizinti, sat), True, "D2-c ham satırı kopyalayan mutant KIRMIZI (pozitif kontrol)"))
    return v + _olculemedi_vakalari()


def _sizinti_var(ns, sat):
    """Kanarya dizgelerinin cikti/json'da gecip gecmedigi (True = sizinti)."""
    kan = _canary(sat)
    with gecici_dizin("gunluk-") as d:
        g, j = d / "access.log", d / "ozet.json"
        g.write_text("\n".join(sat) + "\n", encoding="utf-8")
        ciktilar = []
        ns["kos"](str(g), str(j), yaz=ciktilar.append)
        metin = "\n".join(ciktilar) + j.read_text(encoding="utf-8")
    return any(c in metin for c in kan)


def _olculemedi_vakalari():
    with gecici_dizin("gunluk-") as d:
        bos, gz, gec = d / "bos.log", d / "k.log.gz", d / "yok.log"
        bos.write_text("", encoding="utf-8")
        d1, bek = kirli_log()
        with gzip.open(gz, "wt", encoding="utf-8") as f:
            f.write("\n".join(d1) + "\n")
        (d / "cop.log").write_text("bu bir gunluk degil\nikinci\n", encoding="utf-8")
        cikti = []
        kodlar = [kos(str(bos), yaz=cikti.append), kos(str(gec), yaz=cikti.append), kos(str(d / "cop.log"), yaz=cikti.append)]
        sonuc = tara(oku(gz))
    return [("gunluk_olculemedi", kodlar == [2, 2, 2] and all(c.startswith("NOT_MEASURED") for c in cikti), True, "D2-d boş/olmayan/ayrıştırılamayan günlük → NOT_MEASURED, çıkış 2"),
            ("gunluk_gz", sonuc["desenler"]["rest_batch"]["sayi"] == bek["rest_batch"][0], True, "D2-d .gz günlük aynı sayıyı verir")]


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "KAPI GÖRÜYOR (kirli günlük sayılır, temiz günlük 0, ham satır sızmaz)"))
    return 1 if sorun else 0


def main(argv):
    ap = argparse.ArgumentParser(prog="gunluk_tara.py", allow_abbrev=False, description="erişim günlüğünde ele geçirme desenleri (yalnız sayı; ham satır YOK)")
    ap.add_argument("--gunluk", help="erişim günlüğü (common/combined; .gz olabilir)")
    ap.add_argument("--json", help="özet JSON dosyası (yalnız sayı/no/zaman)")
    ap.add_argument("--pozitif-kontrol", action="store_true")
    a = ap.parse_args(argv)
    if a.pozitif_kontrol:
        return pozitif_kontrol()
    if not a.gunluk:
        ap.error("--gunluk gerekli")
    return kos(a.gunluk, a.json)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
