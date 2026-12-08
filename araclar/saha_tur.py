#!/usr/bin/env python3
"""saha_tur.py — O1 (saha_oynat.py) parcasi: `kind()` ve `fam()` (v2.14.2 hakemlik 1. tur DUZELT) satirlari pasif ornek akista ve req.sh'te AYNI olmali;
gonderilen satirlarin davranisi tabloyla birebir (uzantisiz yol = unknown; esdeger MIME ciftleri TEK aile). Yalniz standart kutuphane."""
import re
import subprocess

KIND_BEKLENEN = {"/": "unknown", "/wp-json/": "unknown", "/s1/": "unknown", "": "unknown", "/dir.js/": "unknown", "/robots.txt": "text", "/sitemap.xml": "xml",
                 "/a/b.css?ver=1": "css", "/a/x.JS?v=2": "js", "/f.woff2": "font", "/i.png#x": "image", "/m.js.map": "json", "/d.json": "json",
                 "/index.html": "page", "/a.php": "page", "/a.htm?q=1": "page"}
FAM_BEKLENEN = {"text/javascript": "javascript", "application/javascript": "javascript", "application/x-javascript": "javascript", "text/xml": "xml",
                "application/xml": "xml", "application/json": "json", "text/json": "json", "text/html": "text", "text/plain": "text", "text/css": "text",
                "image/png": "image", "font/woff2": "font", "application/octet-stream": "application", "": "none"}


def tirnak(y):
    return "'" + y.replace("'", "'\\''") + "'"


def req_blogu(aktif_metin):
    m = re.findall(r"```bash\n(# req\.sh:.*?)\n```", aktif_metin, re.S)
    if len(m) != 1:
        raise ValueError(f"req.sh bloğu {len(m)} kez bulundu (1 olmalı)")
    return m[0]


def _islev_sorunlari(ad, tablo, akis, req, bash):
    sat = [re.search(rf"^\s*{ad}\(\) \{{[^\n]*$", m, re.M) for m in (akis, req)]
    if not all(sat):
        return [f"{ad}() satırı bulunamadı (pasif akış ya da req.sh)"]
    govde = [re.match(rf"\s*({ad}\(\) \{{.*esac; \}})", s[0])[1] for s in sat]  # satir sonu aciklamasi hesaba katilmaz ('#' ${1%%[?#]*} icinde de gecer)
    sorun = [] if govde[0] == govde[1] else [f"{ad}() pasif akışta ve req.sh'te AYNI değil"]
    girdi = "".join(f"printf '%s\t%s\n' {tirnak(y)} \"$({ad} {tirnak(y)})\"\n" for y in tablo)
    p = subprocess.run([bash, "-c", govde[0] + "\n" + girdi], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    olcum = dict(x.split("\t", 1) for x in (p.stdout or "").splitlines() if "\t" in x)
    return sorun + [f"{ad}({y!r}) = {olcum.get(y)!r}, beklenen {t!r}" for y, t in tablo.items() if olcum.get(y) != t]


def tur_sorunlari(akis, req, bash):
    """Y2 + (d) ailesi: `kind()` ve `fam()` pasif akista = req.sh; gonderilen satir tabloyla birebir."""
    return _islev_sorunlari("kind", KIND_BEKLENEN, akis, req, bash) + _islev_sorunlari("fam", FAM_BEKLENEN, akis, req, bash)
