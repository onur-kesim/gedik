#!/usr/bin/env python3
"""saha_tur.py — O1 (saha_oynat.py) parcasi: `kind()` ve `fam()` (v2.14.2 hakemlik 1. tur DUZELT) satirlari pasif ornek akista ve req.sh'te AYNI olmali;
gonderilen satirlarin davranisi tabloyla birebir (uzantisiz yol = unknown; esdeger MIME ciftleri TEK aile).
v2.16.0 Y12: fam() ailesi genisledi (text/x-javascript · application/ecmascript · text/ecmascript → javascript; application|text/*+xml → xml; application|text/*+json → json;
image/svg+xml ana tur `image` kalir). Uc yer AYNI olmali: pasif ornek akis, req.sh, FAM_BEKLENEN. Her yeni ailenin KOLU (FAM_KOLLARI/KOL_CIPA) uc yerde ayri ayri silinince
KIRMIZI yanmali (fam_mutant_vakalari). Yalniz standart kutuphane."""
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from calisma_yeri import gecici_dizin

REPO = Path(__file__).resolve().parent.parent
KIND_BEKLENEN = {"/": "unknown", "/wp-json/": "unknown", "/s1/": "unknown", "": "unknown", "/dir.js/": "unknown", "/robots.txt": "text", "/sitemap.xml": "xml",
                 "/a/b.css?ver=1": "css", "/a/x.JS?v=2": "js", "/f.woff2": "font", "/i.png#x": "image", "/m.js.map": "json", "/d.json": "json",
                 "/index.html": "page", "/a.php": "page", "/a.htm?q=1": "page"}
FAM_TEMEL = {"text/javascript": "javascript", "application/javascript": "javascript", "application/x-javascript": "javascript", "Text/JavaScript": "javascript",
             "APPLICATION/X-JAVASCRIPT": "javascript", "text/javascript; charset=utf-8": "javascript", "application/javascript;charset=UTF-8": "javascript",
             "text/xml": "xml", "application/xml": "xml", "Application/XML": "xml", "text/xml; charset=utf-8": "xml",
             "application/json": "json", "text/json": "json", "APPLICATION/JSON": "json", "application/json; charset=utf-8": "json",
             "text/html": "text", "text/html; charset=UTF-8": "text", "TEXT/HTML": "text", "text/plain": "text", "text/css": "text",
             "image/png": "image", "image/svg+xml": "image", "IMAGE/SVG+XML; charset=utf-8": "image", "font/woff2": "font",
             "application/octet-stream": "application", "application/pdf": "application", "application/x-www-form-urlencoded": "application",
             "application/xml-dtd": "application", "application/jsonl": "application", "multipart/form-data; boundary=x": "multipart", "": "none"}
FAM_KOLLARI = {  # v2.16.0 Y12: her yeni ailenin kolu (anahtar -> aile); KOL_CIPA ile fam() satirindaki case kolu bire bir eslesir
    "js-x-ecma": {"text/x-javascript": "javascript", "application/ecmascript": "javascript", "text/ecmascript": "javascript", "TEXT/ECMASCRIPT": "javascript",
                  "text/x-javascript; Charset=UTF-8": "javascript", "application/ecmascript; charset=utf-8": "javascript"},
    "xml-sonek": {"application/atom+xml": "xml", "application/rss+xml": "xml", "text/foo+xml": "xml", "application/xhtml+xml": "xml", "application/soap+xml": "xml",
                  "APPLICATION/ATOM+XML": "xml", "application/atom+xml; charset=utf-8": "xml"},
    "json-sonek": {"application/ld+json": "json", "application/vnd.api+json": "json", "text/foo+json": "json", "application/problem+json": "json",
                   "APPLICATION/LD+JSON": "json", "application/ld+json; charset=utf-8": "json"}}
FAM_BEKLENEN = {**FAM_TEMEL, **{k: v for kol in FAM_KOLLARI.values() for k, v in kol.items()}}
KOL_CIPA = {"js-x-ecma": "text/x-javascript|application/ecmascript|text/ecmascript) echo javascript;; ",
            "xml-sonek": "application/*+xml|text/*+xml) echo xml;; ", "json-sonek": "application/*+json|text/*+json) echo json;; "}


def tirnak(y):
    return "'" + y.replace("'", "'\\''") + "'"


def req_blogu(aktif_metin):
    m = re.findall(r"```bash\n(# req\.sh:.*?)\n```", aktif_metin, re.S)
    if len(m) != 1:
        raise ValueError(f"req.sh bloğu {len(m)} kez bulundu (1 olmalı)")
    return m[0]


def _bash_kos(bash, metin):
    """Betigi DOSYAYA yazip `bash <dosya>` ile kosar (`bash -c` Windows'ta ~8180 karakterde sessizce keser: esikler EK 3 madde 1); gecici dizin _calisma/ altindadir."""
    with gecici_dizin("tur-", REPO) as d:
        (d / "t.sh").write_bytes(metin.encode("utf-8"))
        p = subprocess.run([bash, "t.sh"], cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return p.stdout or ""


def _islev_sorunlari(ad, tablo, akis, req, bash):
    sat = [re.search(rf"^\s*{ad}\(\) \{{[^\n]*$", m, re.M) for m in (akis, req)]
    if not all(sat):
        return [f"{ad}() satırı bulunamadı (pasif akış ya da req.sh)"]
    govde = [re.match(rf"\s*({ad}\(\) \{{.*esac; \}})", s[0])[1] for s in sat]  # satir sonu aciklamasi hesaba katilmaz ('#' ${1%%[?#]*} icinde de gecer)
    sorun = [] if govde[0] == govde[1] else [f"{ad}() pasif akışta ve req.sh'te AYNI değil"]
    girdi = "".join(f"printf '%s\\t%s\\n' {tirnak(y)} \"$({ad} {tirnak(y)})\"\n" for y in tablo)
    olcum = dict(x.split("\t", 1) for x in _bash_kos(bash, govde[0] + "\n" + girdi).splitlines() if "\t" in x)
    return sorun + [f"{ad}({y!r}) = {olcum.get(y)!r}, beklenen {t!r}" for y, t in tablo.items() if olcum.get(y) != t]


def fam_kapsam_sorunlari(tablo):
    """Y12 kapsama kurali: tabloda text/x-javascript + application/ecmascript (javascript), bir +xml (xml) ve bir +json (json) anahtari MUTLAKA olmali."""
    def sonek(ek, aile):
        return any(re.fullmatch(rf"(application|text)/[^;\s]+\+{ek}", k) and v == aile for k, v in tablo.items())
    gerek = {"text/x-javascript": tablo.get("text/x-javascript") == "javascript", "application/ecmascript": tablo.get("application/ecmascript") == "javascript",
             "+xml soneki": sonek("xml", "xml"), "+json soneki": sonek("json", "json")}
    return [f"FAM_BEKLENEN tablosunda {ad} girdisi yok (Y12 kapsama kuralı)" for ad, ok in gerek.items() if not ok]


def fam_sorunlari(akis, req, bash, tablo=None):
    """(d) ailesi: fam() pasif akista = req.sh'te, tabloyla birebir ve tablo yeni aileleri kapsar. `tablo` verilmezse FAM_BEKLENEN."""
    tablo = FAM_BEKLENEN if tablo is None else tablo
    return _islev_sorunlari("fam", tablo, akis, req, bash) + fam_kapsam_sorunlari(tablo)


def tur_sorunlari(akis, req, bash, tablo=None):
    """Y2 + (d) ailesi: `kind()` ve `fam()` pasif akista = req.sh; gonderilen satir tabloyla birebir."""
    return _islev_sorunlari("kind", KIND_BEKLENEN, akis, req, bash) + fam_sorunlari(akis, req, bash, tablo)


def _kol_sil(metin, kol):
    if metin.count(KOL_CIPA[kol]) != 1:
        raise ValueError(f"fam() kolu '{kol}' {metin.count(KOL_CIPA[kol])} kez bulundu (1 olmalı)")
    return metin.replace(KOL_CIPA[kol], "")


def _kol_mutant(akis, req, bash, kol, yer):
    if yer == "pasif":
        return fam_sorunlari(_kol_sil(akis, kol), req, bash)
    if yer == "req":
        return fam_sorunlari(akis, _kol_sil(req, kol), bash)
    return fam_sorunlari(akis, req, bash, {k: v for k, v in FAM_BEKLENEN.items() if k not in FAM_KOLLARI[kol]})


def fam_mutant_vakalari(akis, req, bash):
    """Y12 mutantlari: her yeni ailenin kolu UC yerde (pasif akis, req.sh, FAM_BEKLENEN) ayri ayri silinir (3 kol x 3 yer = 9) -> hepsi KIRMIZI.
    Donus: [(ad, yakti_mi, beklenen, etiket)] (kapilar.py altin kumesi bicimi). Ust `_calisma` dizini once burada acilir (is parcaciklari ayni dizini yarismasiz paylasir)."""
    isler = [(kol, yer) for kol in KOL_CIPA for yer in ("pasif", "req", "tablo")]
    with gecici_dizin("tur-ust-", REPO), ThreadPoolExecutor(max_workers=4) as ex:
        sorunlar = list(ex.map(lambda x: _kol_mutant(akis, req, bash, *x), isler))
    return [(f"fam_{yer}_{kol}_mutant", bool(s), True, f"Y12 {kol} kolu {yer}'de silinirse KIRMIZI") for (kol, yer), s in zip(isler, sorunlar)]
