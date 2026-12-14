#!/usr/bin/env python3
"""gunluk_tara.py — erisim gunlugunde ELE GECIRME desenleri: v2.15.0 Y2 (REST toplu uc + 207, arac/bos UA, uploads'a POST, yabanci .php'ye POST, kisa parametreli GET) + v2.16.0 Y8/Y11 (IIS W3C + NemesIIS-sinifi desenler).
Girdi: common/combined (Apache/nginx/vekil-WAF) YA DA IIS W3C. W3C YALNIZ dosyanin BASINDAKI gercek IIS basligindan (`#Software:` ... `#Fields:`, ilk 8 satir) secilir; sonra yeni `#Fields:` eslemeyi yeniler, `#` direktifleri okunan'a girmez, UA'da `+` -> bosluk; alan ayraci YALNIZ tek ASCII bosluktur (NBSP/U+2028 gibi Unicode bosluk alan sayisini bozmaz). Basliksiz dosyada common/combined okunur ve `#` ile baslayan satirlar VERIDIR (okunan'a/bozuk'a girer; XFF gibi saldirgan kontrollu ilk alan sayimdan DUSMEZ, sahte `#Fields:` modu DEGISTIRMEZ). #Fields'ta olmayan alana (UA, sorgu, c-ip) dayanan sayac "0" degil OLCULEMEDI.
Yeni sayaclar: uzun_yol (COZULMEMIS yolda parca >= 240 ya da toplam >= 250 karakter) · unicode_kodlama (%E2%80%A8 %9C %9D ya da ham U+2028/U+201C/U+201D) · sorgu_ters_bolu (cozulmus sorguda \\..) · cookieless_yol (/(X( /(S(; IIS W3C'de 0 = OLCULEMEDI: IIS parcayi yazmadan soyar, vekil/WAF gunlugu gerekir) · winsxs_yol · o_txt_get (GET o_xxxxxx.txt) · ua_nadir (UA'li >= 20 satirlik gunlukte <= 2 kez gecen, Mozilla/ Opera/ ile baslamayan UA; UA'li satir < 20 ise OLCULEMEDI, 0 DEGIL; bos/yok UA ua_arac_bos'ta). Durum kodu filtresi YOK (ayni desen 200/404/500'de ayni sayilir).
Yalniz SAYI, FIZIKSEL satir NUMARASI (direktifler dahil), ilk/son zaman ve kaynak IP SAYISI basar; HAM GUNLUK SATIRI (IP, yol, UA, yonlendiren) ne ciktiya ne `--json` dosyasina GIRER (G2/G4). Salt-okuma; yalniz standart kutuphane (+ calisma_yeri: kendi oz-testi).
Sinyaldir, hukum DEGIL: sezgiseller gercek ele gecirilmis sitede olculmedi (gercek veride yanlis-pozitif/negatif orani OLCULEMEDI). Kullanim: python -B <araclar-yolu>/gunluk_tara.py --gunluk access.log[.gz] [--json yeni-ozet.json] (var olan dosya, gunlugun kendisi dahil, EZILMEZ)   |   --pozitif-kontrol. Cikis: 0 tarama bitti (bulgu olsa da) · 1 oz-test kirmizi · 2 NOT_MEASURED (dosya yok/bos/hic satir ayristirilamadi/IIS W3C alan eslemesi kurulamadi/--json hedefi zaten var)."""
import argparse, contextlib, gzip, json, re, sys, zlib  # noqa: E401
from itertools import chain, islice
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    with contextlib.suppress(AttributeError, ValueError):
        _s.reconfigure(encoding="utf-8", errors="replace")

CEKIRDEK_PHP = frozenset({"/index.php", "/wp-login.php", "/xmlrpc.php", "/wp-cron.php", "/wp-comments-post.php", "/wp-signup.php", "/wp-trackback.php",
                          "/wp-activate.php", "/wp-links-opml.php", "/wp-load.php", "/wp-blog-header.php", "/wp-mail.php"})
ARAC_UA = re.compile(r"python-requests|python-urllib|curl/|wget/|go-http-client|libwww|masscan|sqlmap|nikto|zgrab|nmap|scrapy|^java/", re.I)
SATIR = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(.*?)" (\d{3}) \S+(?: "[^"]*" "([^"]*)")?', re.A)  # re.A: `\S` yalniz ASCII bosluga kadar (NBSP/U+2028 alani bolmez); istek `(.*?)`: DOGRUSAL (eski `(\S+)[^"]*"` kapanis tirnagi yokken O(n^2)); `\"` iceren istek de ayristirilir
ISTEK = re.compile(r"([A-Z]+) (\S+)", re.A)
KISA_PARAM = re.compile(r"[A-Za-z0-9]{1,3}=[^&]*")
UPLOADS = "/wp-content/uploads/"
ESIK = (240, 250, 20, 2)  # uzun parca · uzun toplam yol · ua_nadir icin en az UA'li satir · UA en cok kac kez (esikler.md section 4; kosudan once sabit)
COOKIELESS_YOK = "IIS W3C strips the segment before logging; needs a proxy/WAF log"; UA_AZ = f"fewer than {ESIK[2]} user-agent lines"
KAFA, IP_TAVAN, UA_TAVAN = 8, 100000, 50000  # IIS basligi aranan ilk satir sayisi · sayac basina saklanan en cok farkli IP (asilirsa `sources N+`) · en cok farkli UA (asilirsa ua_nadir OLCULEMEDI)
EKSIK = (("cs(User-Agent)", ("ua_arac_bos", "ua_nadir")), ("cs-uri-query", ("rest_batch", "rest_batch_207", "kisa_param_get", "unicode_kodlama", "sorgu_ters_bolu")))  # logda olmayan alana dayanan sayaclar
EKSIK_NEDEN = "{} is not in the log (#Fields or common/combined format)"

def _php(yol): return yol.lower().endswith(".php")
def _disarida(yol): return yol not in CEKIRDEK_PHP and not yol.startswith(("/wp-admin/", "/wp-content/plugins/"))
def p_rest_batch(k): return "/wp-json/batch/v1" in k["yol"] or "rest_route=/batch/v1" in k["sorgu"]
def p_rest_batch_207(k): return p_rest_batch(k) and k["kod"] == 207
def p_ua_arac_bos(k): return k["ua"] is not None and (k["ua"] in ("", "-") or bool(ARAC_UA.search(k["ua"])))
def p_uploads_post(k): return k["yontem"] == "POST" and UPLOADS in k["yol"]
def p_yabanci_php_post(k): return k["yontem"] == "POST" and _php(k["yol"]) and _disarida(k["yol"]) and UPLOADS not in k["yol"]
def p_kisa_param_get(k): return k["yontem"] == "GET" and (k["sorgu"].startswith("px=") or (_php(k["yol"]) and _disarida(k["yol"]) and bool(KISA_PARAM.fullmatch(k["sorgu"]))))

DESENLER = (("rest_batch", p_rest_batch), ("rest_batch_207", p_rest_batch_207), ("ua_arac_bos", p_ua_arac_bos), ("uploads_post", p_uploads_post), ("yabanci_php_post", p_yabanci_php_post), ("kisa_param_get", p_kisa_param_get),
            ("uzun_yol", lambda k: len(k["ham"]) >= ESIK[1] or max(map(len, k["ham"].split("/"))) >= ESIK[0]),
            ("unicode_kodlama", lambda k: bool(re.search(r"%E2%80%(?:A8|9C|9D)|[\u2028\u201c\u201d]", k["ham"] + "?" + k["ham_sorgu"], re.I))),
            ("sorgu_ters_bolu", lambda k: "\\.." in k["sorgu"]),
            ("cookieless_yol", lambda k: "/(X(" in k["yol"] or "/(S(" in k["yol"]),
            ("winsxs_yol", lambda k: "/windows/winsxs/" in k["yol"].lower()),
            ("o_txt_get", lambda k: k["yontem"] == "GET" and bool(re.search(r"/o_[a-z0-9]{6}\.txt$", k["yol"]))))
def _bol(hedef):
    """Istek hedefi -> (ham yol, ham sorgu). Mutlak URI'nin `sema://konak` kismi atilir; `//x` netloc sayilmaz, bozuk URI cokertmez (urlsplit KULLANILMAZ)."""
    yol, _, sorgu = re.sub(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*", "", hedef).split("#", 1)[0].partition("?")
    return yol, sorgu
def _kayit(yontem, ham, ham_sorgu, kod, ua, ip, zaman):
    return {"yontem": yontem, "ham": ham, "ham_sorgu": ham_sorgu, "yol": unquote(ham), "sorgu": unquote(ham_sorgu), "kod": kod, "ua": ua, "ip": ip, "zaman": zaman}
def _common(satir):
    m = SATIR.match(satir)
    r = m and ISTEK.match(m[3])
    return _kayit(r[1], *_bol(r[2]), int(m[4]), m[5], m[1], m[2]) if r else None
def _alanlar(satir):
    """`#Fields:` satirindan {alan: sutun no, '_n': sutun sayisi, '_yok': logda olmayan bagimli alanlar}; gerekli alanlar (cs-method cs-uri-stem sc-status) yoksa {} (eslenemeyen)."""
    ad = satir[len("#Fields:"):].split()
    f = {a: i for i, a in enumerate(ad)}
    return {**f, "_n": len(ad), "_yok": frozenset(a for a in ("cs(User-Agent)", "cs-uri-query", "c-ip") if a not in f)} if all(a in f for a in ("cs-method", "cs-uri-stem", "sc-status")) else {}
def _kafa(bas):
    """Dosya BASINDAKI ardisik `#` satirlari (<= KAFA) gercek IIS basligiysa (`#Software:` sonra `#Fields:`) alan esleme sozlugu ({} = eslenemeyen), degilse None → common/combined (`#` satirlari VERI)."""
    yaz = False
    for _, satir in bas:
        yaz = yaz or satir.startswith("#Software:")
        if not satir.startswith("#"): return None
        if yaz and satir.startswith("#Fields:"): return _alanlar(satir)
    return None
def _w3c(satir, f):
    p = satir.split(" ")
    if not f or len(p) != f["_n"]:
        return None
    g = lambda a: p[f[a]] if a in f else None  # noqa: E731
    ua, sorgu, kod = g("cs(User-Agent)"), g("cs-uri-query"), g("sc-status")
    return _kayit(g("cs-method"), g("cs-uri-stem"), "" if sorgu in (None, "-") else sorgu, int(kod) if kod.isascii() and kod.isdigit() else 0, ua and ua.replace("+", " "), g("c-ip"), " ".join(x for x in (g("date"), g("time")) if x) or None)
def _ua_say(ua, k, no, tavan):
    """UA degerleri YALNIZ bellekte sayilir (<= tavan farkli; tasarsa `""` anahtari tasan satirlari sayar → ua_nadir OLCULEMEDI); en cok ESIK[3] gecis saklanir."""
    u = k["ua"]
    if u and u != "-":
        e = ua.get(u) or ua.setdefault(u if len(ua) < tavan else "", [0, []])
        e[0] += 1
        if u in ua and e[0] <= ESIK[3]:
            e[1].append((no, k["ip"], k["zaman"]))
def _nadir(ua, tavan):
    """UA'li satir >= ESIK[2] ise: <= ESIK[3] kez gecen ve Mozilla/ Opera/ ile baslamayan UA'li satirlar (no'ya gore sirali); UA tablosu tastiysa ya da UA'li satir < ESIK[2] ise OLCULEMEDI sebebi (str)."""
    if "" in ua or sum(e[0] for e in ua.values()) < ESIK[2]:
        return f"more than {tavan} distinct user-agents seen (table full)" if "" in ua else UA_AZ
    return sorted(x for u, e in ua.items() if e[0] <= ESIK[3] and not u.startswith(("Mozilla/", "Opera/")) for x in e[1])
def _topla(h, no, ip, z, tavan):
    """Sayac birikimi h = [sayi, ilk, son, ip kumesi (<= tavan), ilk 5 satir no]: isabet basina bellek SABIT."""
    h[0], h[1], h[2] = h[0] + 1, z if h[0] == 0 else h[1], z
    if ip and len(h[3]) < tavan: h[3].add(ip)
    if len(h[4]) < 5: h[4].append(no)
def _ozet(h, tavan):
    return {"sayi": h[0], "ilk": h[1], "son": h[2], "kaynak_ip": len(h[3]), "ip_tavan": len(h[3]) >= tavan, "satir_no": h[4]}
def _olculemeyen(des, yok, ua_n):
    """Logda olmayan alana dayanan sayac 0 ise OLCULEMEDI (sayi > 0 ise alt sinir olarak kalir); `ua_n` str ise (UA tablosu tasti / UA'li satir < ESIK[2]) ua_nadir OLCULEMEDI (alan logda yoksa daha ozgul sebep yazilir); IIS W3C'de cookieless 0 = OLCULEMEDI (cagiran w3c ise `yok`a 'cookieless' koyar)."""
    if isinstance(ua_n, str):
        des["ua_nadir"] = {"sayi": 0, "olculemedi": ua_n}
    for fld, adlar in EKSIK:
        for ad in [a for a in adlar if fld in yok and not des[a]["sayi"]]: des[ad] = {"sayi": 0, "olculemedi": EKSIK_NEDEN.format(fld)}
    if "cookieless" in yok and not des["cookieless_yol"]["sayi"]:
        des["cookieless_yol"] = {"sayi": 0, "olculemedi": COOKIELESS_YOK}

def tara(satirlar, ip_tavan=IP_TAVAN, ua_tavan=UA_TAVAN):
    """satirlar: (no, ham) ciftleri. Donus: dict(format, okunan, ayristirilan, bozuk_no, bozuk_sayi, eksik_alan, desenler{ad: dict(sayi, ilk, son, kaynak_ip, ip_tavan, satir_no) | dict(sayi, olculemedi)}). HAM satir SAKLANMAZ; W3C modunda '#' direktifleri okunan'a girmez."""
    bas = list(islice(it := iter(satirlar), KAFA))
    w3c = (f := _kafa(bas)) is not None
    hit, ua, okunan, bozuk, yok, kul, uavar = {ad: [0, None, None, set(), []] for ad, _ in DESENLER}, {}, 0, [0, []], set(), False, False
    for no, satir in chain(bas, it):
        if w3c and satir.startswith("#"):
            if satir.startswith("#Fields:"):
                yok |= f.get("_yok", set()) if kul else set()
                f, kul = _alanlar(satir), False
            continue
        okunan += 1
        k = _w3c(satir, f) if w3c else _common(satir)
        if not k:
            bozuk[0] += 1
            bozuk[1] += [no] if len(bozuk[1]) < 5 else []
            continue
        kul, uavar = True, uavar or k["ua"] is not None
        for ad, fn in DESENLER:
            if fn(k):
                _topla(hit[ad], no, k["ip"], k["zaman"], ip_tavan)
        _ua_say(ua, k, no, ua_tavan)
    return _sonuc(w3c, f, okunan, bozuk, yok, kul, uavar, hit, ua, (ip_tavan, ua_tavan))

def _sonuc(w3c, f, okunan, bozuk, yok, kul, uavar, hit, ua, tavan):
    """Dongu sonu: kalan #Fields blogunun (ya da UA'siz common/combined'in) eksik alanlari + sayac ozetleri + OLCULEMEDI kararlari."""
    yok = yok | ((f.get("_yok", set()) if kul else set()) if w3c else {"cs(User-Agent)"} if okunan > bozuk[0] and not uavar else set())
    des, n, h = {ad: _ozet(x, tavan[0]) for ad, x in hit.items()}, _nadir(ua, tavan[1]), [0, None, None, set(), []]
    for x in (n if isinstance(n, list) else ()): _topla(h, *x, tavan[0])
    des["ua_nadir"] = _ozet(h, tavan[0])
    _olculemeyen(des, yok | ({"cookieless"} if w3c else set()), n)
    return {"format": "iis-w3c" if w3c else "common-combined", "okunan": okunan, "ayristirilan": okunan - bozuk[0], "bozuk_no": bozuk[1], "bozuk_sayi": bozuk[0], "eksik_alan": sorted(yok), "desenler": des}

def satirlar_yaz(s):
    """Rapor satirlari: yalniz sayi/no/zaman; ham satir YOK."""
    cikti = [f"lines read {s['okunan']}, parsed {s['ayristirilan']}, unparsed {s['bozuk_sayi']} (line numbers {s['bozuk_no']})", f"format: {s['format']}"]
    for ad, d in s["desenler"].items():
        src = "NOT_MEASURED" if "c-ip" in s["eksik_alan"] else f"{d.get('kaynak_ip')}{'+' if d.get('ip_tavan') else ''}"
        cikti.append(f"{ad}: NOT_MEASURED ({d['olculemedi']})" if "olculemedi" in d else f"{ad}: 0" if not d["sayi"] else f"{ad}: {d['sayi']} | first {d['ilk']} | last {d['son']} | sources {src} | line numbers {d['satir_no']}")
    return cikti
def oku(yol):
    """(no, satir) uretir (no = FIZIKSEL satir, 1'den); .gz desteklenir, BOM atilir. OSError/EOFError/zlib.error cagirana gider."""
    ac = gzip.open if str(yol).endswith(".gz") else open
    with ac(yol, "rt", encoding="utf-8-sig", errors="replace") as f:
        for no, satir in enumerate(f, 1):
            yield no, satir.rstrip("\r\n")

def kos(yol, json_yolu=None, yaz=print):
    """CLI govdesi. Donus: cikis kodu (0 bitti, 2 NOT_MEASURED)."""
    try:
        s = tara(oku(yol))
        if s["okunan"] == 0 or s["ayristirilan"] == 0:
            yaz("NOT_MEASURED: " + ("empty log" if s["okunan"] == 0 else "no line parsed (unsupported log format; IIS W3C needs the #Software ... #Fields header at the start of the file with cs-method, cs-uri-stem, sc-status matching the data columns, or common/combined)"))
            return 2
        if json_yolu:
            with open(json_yolu, "x", encoding="utf-8") as f:  # "x": var olan dosya (gunlugun kendisi dahil) EZILMEZ → FileExistsError → cikis 2
                f.write(json.dumps(s, ensure_ascii=False, indent=1))
    except (OSError, EOFError, zlib.error) as e:
        yaz(f"NOT_MEASURED: log could not be read or the JSON summary written; an existing --json file is never overwritten ({type(e).__name__})")
        return 2
    for r in satirlar_yaz(s): yaz(r)
    return 0

def oz_test_vakalari():  # v2.16.1 Y2: kor kapi oz-testi gunluk_tara_oz.py'de (400 satir tavani); kapilar.py/olay_oynat bunu buradan cagirir
    import gunluk_tara_oz
    return gunluk_tara_oz.oz_test_vakalari()

def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    print("".join(f"✗ KÖR/YANLIŞ-POZİTİF — {s}\n" for s in sorun) + "POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "KAPI GÖRÜYOR (kirli günlük + IIS W3C sayılır, temiz/uzun-ama-meşru günlük 0, mutantlar KIRMIZI, ham satır sızmaz)"))
    return 1 if sorun else 0

def main(argv):
    ap = argparse.ArgumentParser(prog="gunluk_tara.py", allow_abbrev=False, description="erişim günlüğünde ele geçirme + IIS/NemesIIS sınıfı desenleri (yalnız sayı; ham satır YOK)")
    ap.add_argument("--gunluk", help="erişim günlüğü: IIS W3C (#Software/#Fields başlıklı) ya da common/combined; .gz olabilir"), ap.add_argument("--json", help="özet JSON dosyası (yalnız sayı/no/zaman; format anahtarı dahil)"), ap.add_argument("--pozitif-kontrol", action="store_true")
    a = ap.parse_args(argv)
    if a.pozitif_kontrol:
        return pozitif_kontrol()
    if not a.gunluk:
        ap.error("--gunluk gerekli")
    return kos(a.gunluk, a.json)

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
