#!/usr/bin/env python3
"""gunluk_tara.py — erisim gunlugunde ELE GECIRME desenleri: v2.15.0 Y2 (REST toplu uc + 207, arac/bos UA, uploads'a POST, yabanci .php'ye POST, kisa parametreli GET) + v2.16.0 Y8/Y11 (IIS W3C + NemesIIS-sinifi desenler).
Girdi: common/combined (Apache/nginx/vekil-WAF) YA DA IIS W3C. W3C YALNIZ dosyanin BASINDAKI gercek IIS basligindan (`#Software:` ... `#Fields:`, ilk 8 satir) secilir; sonra yeni `#Fields:` eslemeyi yeniler, `#` direktifleri okunan'a girmez, UA'da `+` -> bosluk. Basliksiz dosyada common/combined okunur ve `#` ile baslayan satirlar VERIDIR (okunan'a/bozuk'a girer; XFF gibi saldirgan kontrollu ilk alan sayimdan DUSMEZ, sahte `#Fields:` modu DEGISTIRMEZ). #Fields'ta olmayan alana (UA, sorgu, c-ip) dayanan sayac "0" degil OLCULEMEDI.
Yeni sayaclar: uzun_yol (COZULMEMIS yolda parca >= 240 ya da toplam >= 250 karakter) · unicode_kodlama (%E2%80%A8 %9C %9D) · sorgu_ters_bolu (cozulmus sorguda \\..) · cookieless_yol (/(X( /(S(; IIS W3C'de 0 = OLCULEMEDI: IIS parcayi yazmadan soyar, vekil/WAF gunlugu gerekir) · winsxs_yol · o_txt_get (GET o_xxxxxx.txt) · ua_nadir (UA'li >= 20 satirlik gunlukte <= 2 kez gecen, Mozilla/ Opera/ ile baslamayan UA; bos/yok UA ua_arac_bos'ta). Durum kodu filtresi YOK (ayni desen 200/404/500'de ayni sayilir).
Yalniz SAYI, FIZIKSEL satir NUMARASI (direktifler dahil), ilk/son zaman ve kaynak IP SAYISI basar; HAM GUNLUK SATIRI (IP, yol, UA, yonlendiren) ne ciktiya ne `--json` dosyasina GIRER (G2/G4). Salt-okuma; yalniz standart kutuphane (+ calisma_yeri: kendi oz-testi).
Sinyaldir, hukum DEGIL: sezgiseller gercek ele gecirilmis sitede olculmedi (gercek veride yanlis-pozitif/negatif orani OLCULEMEDI). Kullanim: python -B <araclar-yolu>/gunluk_tara.py --gunluk access.log[.gz] [--json ozet.json]   |   --pozitif-kontrol
Cikis: 0 tarama bitti (bulgu olsa da) · 1 oz-test kirmizi · 2 NOT_MEASURED (dosya yok/bos/hic satir ayristirilamadi/IIS W3C alan eslemesi kurulamadi)."""
import argparse, contextlib, gzip, inspect, json, re, sys, time, zlib  # noqa: E401
from itertools import chain, islice
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calisma_yeri import gecici_dizin  # noqa: E402

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    with contextlib.suppress(AttributeError, ValueError):
        _s.reconfigure(encoding="utf-8", errors="replace")

CEKIRDEK_PHP = frozenset({"/index.php", "/wp-login.php", "/xmlrpc.php", "/wp-cron.php", "/wp-comments-post.php", "/wp-signup.php", "/wp-trackback.php",
                          "/wp-activate.php", "/wp-links-opml.php", "/wp-load.php", "/wp-blog-header.php", "/wp-mail.php"})
ARAC_UA = re.compile(r"python-requests|python-urllib|curl/|wget/|go-http-client|libwww|masscan|sqlmap|nikto|zgrab|nmap|scrapy|^java/", re.I)
SATIR = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(.*?)" (\d{3}) \S+(?: "[^"]*" "([^"]*)")?')  # istek `(.*?)`: DOGRUSAL (eski `(\S+)[^"]*"` kapanis tirnagi yokken O(n^2)); `\"` iceren istek de ayristirilir
ISTEK = re.compile(r"([A-Z]+) (\S+)")
KISA_PARAM = re.compile(r"[A-Za-z0-9]{1,3}=[^&]*")
UPLOADS = "/wp-content/uploads/"
ESIK = (240, 250, 20, 2)  # uzun parca · uzun toplam yol · ua_nadir icin en az UA'li satir · UA en cok kac kez (esikler.md section 4; kosudan once sabit)
COOKIELESS_YOK = "IIS W3C strips the segment before logging; needs a proxy/WAF log"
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
            ("unicode_kodlama", lambda k: bool(re.search(r"%E2%80%(?:A8|9C|9D)", k["ham"] + "?" + k["ham_sorgu"], re.I))),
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
    p = satir.split()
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
def _nadir(ua):
    """UA'li satir >= ESIK[2] ise: <= ESIK[3] kez gecen ve Mozilla/ Opera/ ile baslamayan UA'li satirlar (no'ya gore sirali); UA tablosu tastiysa None (OLCULEMEDI)."""
    if "" in ua:
        return None
    if sum(e[0] for e in ua.values()) < ESIK[2]:
        return []
    return sorted(x for u, e in ua.items() if e[0] <= ESIK[3] and not u.startswith(("Mozilla/", "Opera/")) for x in e[1])
def _topla(h, no, ip, z, tavan):
    """Sayac birikimi h = [sayi, ilk, son, ip kumesi (<= tavan), ilk 5 satir no]: isabet basina bellek SABIT."""
    h[0], h[1], h[2] = h[0] + 1, z if h[0] == 0 else h[1], z
    if ip and len(h[3]) < tavan: h[3].add(ip)
    if len(h[4]) < 5: h[4].append(no)
def _ozet(h, tavan):
    return {"sayi": h[0], "ilk": h[1], "son": h[2], "kaynak_ip": len(h[3]), "ip_tavan": len(h[3]) >= tavan, "satir_no": h[4]}
def _olculemeyen(des, yok, ua_n, ua_tavan):
    """Logda olmayan alana dayanan sayac 0 ise OLCULEMEDI (sayi > 0 ise alt sinir olarak kalir); UA tablosu tastiysa ua_nadir; IIS W3C'de cookieless 0 = OLCULEMEDI (cagiran w3c ise `yok`a 'cookieless' koyar)."""
    for fld, adlar in EKSIK:
        for ad in [a for a in adlar if fld in yok and not des[a]["sayi"]]: des[ad] = {"sayi": 0, "olculemedi": EKSIK_NEDEN.format(fld)}
    if ua_n is None:
        des["ua_nadir"] = {"sayi": 0, "olculemedi": f"more than {ua_tavan} distinct user-agents seen (table full)"}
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
    des, n, h = {ad: _ozet(x, tavan[0]) for ad, x in hit.items()}, _nadir(ua), [0, None, None, set(), []]
    for x in n or (): _topla(h, *x, tavan[0])
    des["ua_nadir"] = _ozet(h, tavan[0])
    _olculemeyen(des, yok | ({"cookieless"} if w3c else set()), n, tavan[1])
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
        if json_yolu: Path(json_yolu).write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    except (OSError, EOFError, zlib.error) as e:
        yaz(f"NOT_MEASURED: log could not be read or the JSON summary written ({type(e).__name__})")
        return 2
    for r in satirlar_yaz(s): yaz(r)
    return 0

# ---------- kor kapi oz-testi (fixture'lar sahte + anonim: dokumantasyon IP araliklari) ----------
UA0 = "Mozilla/5.0 (X11; Linux x86_64) Firefox/130.0"
W3C_UST = ("#Software: Microsoft Internet Information Services 10.0", "#Version: 1.0", "#Date: 2026-12-01 09:00:00",
           "#Fields: date time s-ip cs-method cs-uri-stem cs-uri-query s-port cs-username c-ip cs(User-Agent) cs(Referer) sc-status sc-substatus sc-win32-status time-taken")

def _l(ip, zaman, yontem, hedef, kod, ua=UA0):
    return f'{ip} - - [{zaman}] "{yontem} {hedef} HTTP/1.1" {kod} 512 "-" "{ua}"'
def _w(ip, zaman, yontem, hedef, kod, ua=UA0):
    yol, _, sorgu = hedef.partition("?")
    return f"{zaman} 192.0.2.1 {yontem} {yol} {sorgu or '-'} 443 - {ip} {ua.replace(' ', '+')} - {kod} 0 0 15"

def kirli_log():
    """(satirlar, beklenen). Beklenen = bu kurucunun eklediklerinin sayimi (kurulus geregi dogru)."""
    t = lambda s: f"09/Sep/2026:10:{s} +0300"  # noqa: E731
    sat = [_l("192.0.2.10", t("00:01"), "GET", "/wp-json/wp/v2/posts", 200, "Mozilla/5.0 CANARY_UA_NORMAL"), _l("198.51.100.7", t("05:00"), "POST", "/wp-json/batch/v1", 207, "python-requests/2.31 CANARY_UA_BATCH"),
           _l("198.51.100.7", t("06:00"), "POST", "/index.php?rest_route=%2Fbatch%2Fv1", 207, "python-requests/2.31"), _l("198.51.100.8", t("07:00"), "POST", "/wp-json/batch/v1", 200, "Mozilla/5.0 CANARY_UA_B3"),
           _l("203.0.113.5", t("08:00"), "POST", "/wp-content/uploads/2026/09/x.php", 200, "-"), _l("203.0.113.5", t("09:00"), "POST", "/shell-CANARY_PATH.php", 200),
           _l("203.0.113.6", t("10:00"), "GET", "/wp-content/themes/t/x.php?px=CANARY_QUERY_VALUE", 200), _l("203.0.113.6", t("11:00"), "GET", "/?px=abc", 200),
           "CANARY_GARBAGE this is not a log line", _l("192.0.2.11", t("12:00"), "GET", "/index.php?p=12", 200)]
    bek = {"rest_batch": (3, [2, 3, 4], 2, t("05:00"), t("07:00")), "rest_batch_207": (2, [2, 3], 1), "ua_arac_bos": (3, [2, 3, 5], 2), "uploads_post": (1, [5], 1),
           "yabanci_php_post": (1, [6], 1), "kisa_param_get": (2, [7, 8], 1)}
    return sat, bek

def temiz_log():
    return [_l(ip, "09/Sep/2026:11:00:00 +0300", *a) for ip, *a in (("192.0.2.20", "GET", "/wp-json/wp/v2/posts", 200), ("192.0.2.20", "GET", "/wp-json/", 200), ("192.0.2.21", "POST", "/wp-login.php", 200),
            ("192.0.2.21", "POST", "/wp-admin/admin-ajax.php", 200), ("192.0.2.22", "GET", "/?s=wordpress", 200), ("192.0.2.22", "GET", "/index.php?p=12", 200), ("192.0.2.23", "GET", "/wp-cron.php?doing_wp_cron=1.2", 200),
            ("192.0.2.24", "POST", "/wp-comments-post.php", 302), ("192.0.2.24", "POST", "/wp-content/plugins/contact/submit.php", 200), ("192.0.2.25", "GET", "/wp-login.php?a=1", 200),
            ("192.0.2.26", "GET", "/wp-json/wp/v2/users/me", 401, "Mozilla/5.0 Googlebot/2.1"))]

def _yol(n, parca=100):  # toplam uzunlugu TAM n, parcalari <= parca karakter olan yol (/aaa/aaa/...)
    s = ""
    while len(s) < n:
        s += "/" + "a" * min(parca, n - len(s) - 1)
    return s

# girdi satiri: (etiketler, "YONTEM hedef", durum[, UA]); etiket = o satirin saydirmasi BEKLENEN sayac (beklenen sayi bu etiketlerden turetilir)
YENI = ((("ua_nadir",), "GET /index.php", 200, "wp2shell/1.0"), (("uzun_yol",), "GET " + _yol(250), 500), (("uzun_yol",), "GET " + _yol(298), 200), (("uzun_yol",), "GET /" + "x" * 240, 404),
        (("unicode_kodlama",), "GET /a/CANARY_U/%E2%80%A8x", 500), (("unicode_kodlama",), "GET /a?q=%e2%80%9cx%E2%80%9D", 200), (("unicode_kodlama",), "GET /a%E2%80%9d", 404),
        (("sorgu_ters_bolu",), "GET /a?f=..%5C..%5Cx", 500), (("sorgu_ters_bolu",), "GET /a?f=x\\..\\CANARY_Q", 200), (("sorgu_ters_bolu",), "GET /a?f=%5C..", 404),
        (("cookieless_yol",), "GET /(S(CANARY_SID))/a.aspx", 500), (("cookieless_yol",), "GET /(X(1))/a.aspx", 200), (("cookieless_yol",), "GET /app/(S(x))/b.aspx", 404),
        (("winsxs_yol",), "GET /Windows/WinSxS/x/CANARY_W", 500), (("winsxs_yol",), "GET /windows/winsxs/x", 200), (("winsxs_yol",), "GET /WINDOWS/WINSXS/", 404),
        (("o_txt_get",), "GET /o_ab12cd.txt", 500), (("o_txt_get",), "GET /sub/o_9z8y7x.txt", 200), (("o_txt_get",), "GET /o_aaaaaa.txt", 404),
        (("rest_batch", "rest_batch_207", "ua_arac_bos", "ua_nadir"), "POST /wp-json/batch/v1", 207, "python-requests/2.31 CANARY_UA_B"),
        (("uploads_post",), "POST /wp-content/uploads/2026/12/x.php", 200), (("yabanci_php_post",), "POST /shell.php", 404), (("kisa_param_get",), "GET /t/x.php?px=1", 500),
        (("ua_nadir",), "GET /index.php", 200, "wp2shell/1.0"), ((), "GET /index.html", 200), ((), "GET /a.css", 200), ((), "GET /Windows/WinSxS", 200), ((), "GET /o_abc12.txt", 200), ((), "POST /o_ab12cd.txt", 200))
SINIR = ((("uzun_yol",), "GET " + _yol(250), 200), (("uzun_yol",), "GET /" + "/".join(["%41" * 30] * 3), 200), ((), "GET " + _yol(249), 200), (("uzun_yol",), "GET /" + "c" * 240, 200), ((), "GET /" + "c" * 239, 200),
         (("uzun_yol",), "GET /" + "%41" * 80, 500), ((), "GET " + _yol(249) + "?q=" + "z" * 400, 200), (("uzun_yol",), "GET " + _yol(251, 60), 404), ((), "GET /index.html", 200))
MESRU = tuple(((), "GET " + h, 200) for h in (_yol(120), _yol(249), _yol(200, 50), "/search?q=" + "x" * 900, "/blog/%C3%A7ay-%C4%B1%C5%9F%C4%B1k-%E2%80%99s-%E2%80%93-g%C3%BCne%C5%9F", "/blog/%E4%BD%A0%E5%A5%BD-%D0%BF%D1%80%D0%B8%D0%B2%D0%B5%D1%82",
              "/Windows/WinSxSx/a", "/o_abc12.txt", "/o_abc1234.txt", "/xo_abc123.txtx", "/(Y(x))/a.aspx", "/a?f=../x", "/a?f=a%5Cb", "/static/app.js", "/wp-json/wp/v2/posts")) + (
    ((), "GET /h", 200, "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36 Edg/130.0 OPR/115 Brave/1 Vivaldi/7"),)
TEMIZ = tuple(((), i, k) for i, k in (("GET /wp-json/", 200), ("POST /wp-login.php", 200), ("GET /?s=wordpress", 200), ("POST /wp-comments-post.php", 302), ("GET /wp-json/wp/v2/users/me", 401), ("GET /index.php?p=12", 200)))
UA_VAKA = (("tek30", 30, "wp2shell/1.0", 1, 1, 0), ("mozilla_tek", 30, "Mozilla/5.0 CANARY_RARE", 1, 0, 0), ("opera_tek", 30, "Opera/9.80 CANARY_RARE", 1, 0, 0), ("on_satir", 10, "wp2shell/1.0", 1, 0, 0),
           ("arac3", 30, "wp2shell/1.0", 3, 0, 0), ("iki", 30, "wp2shell/1.0", 2, 1, 0), ("sinir20", 20, "wp2shell/1.0", 1, 1, 0), ("sinir19", 19, "wp2shell/1.0", 1, 0, 0), ("tire22", 22, "wp2shell/1.0", 1, 0, 4))

def _ua_girdi(n, ua, k, hit, bos):  # n satir: k tanesi `ua` (hit = ua_nadir beklenir), `bos` tanesi UA '-' (ua_arac_bos), kalani Mozilla
    return [(("ua_nadir",) if hit else (), "GET /p", 200, ua)] * k + [((), "GET /m", 200)] * (n - k - bos) + [(("ua_arac_bos",), "GET /e", 200, "-")] * bos

def _kur(girdi, w3c):
    """(satirlar, beklenen{ad: (sayi, satir_no, kaynak_ip, ilk, son)}); W3C'de cookieless 0 ise beklenen = OLCULEMEDI sebebi."""
    sat, h = list(W3C_UST if w3c else ()), {}
    for i, (et, istek, kod, *ua) in enumerate(girdi):
        ip, (yontem, hedef), hms = f"198.51.100.{i % 4 + 1}", istek.split(" ", 1), f"10:{i // 60:02d}:{i % 60:02d}"
        z = f"2026-12-01 {hms}" if w3c else f"09/Sep/2026:{hms} +0300"
        sat.append((_w if w3c else _l)(ip, z, yontem, hedef, kod, *ua))
        for ad in et:
            h.setdefault(ad, []).append((len(sat), ip, z))
    bek = {ad: (len(v), [x[0] for x in v[:5]], len({x[1] for x in v}), v[0][2], v[-1][2]) for ad, v in h.items()}
    if w3c and "cookieless_yol" not in bek:
        bek["cookieless_yol"] = COOKIELESS_YOK
    return sat, bek
def _eksik_bek():  # #Fields'ta olmayan UA/sorgu alanina dayanan sayaclarin beklenen OLCULEMEDI sebebi
    return {ad: EKSIK_NEDEN.format(f) for f, adlar in EKSIK for ad in adlar}
def _eksik_alan():
    """W3C basligi tam, #Fields yalniz cs-method cs-uri-stem sc-status: rest_batch/207 (yol kolu) + winsxs_yol sayilir, UA/sorgu sayaclari OLCULEMEDI, c-ip yok → kaynak 0."""
    z = ("2026-12-01 10:00:00", "2026-12-01 10:00:01")
    sat = [*W3C_UST[:3], "#Fields: date time cs-method cs-uri-stem sc-status", f"{z[0]} POST /wp-json/batch/v1 207", f"{z[1]} GET /Windows/WinSxS/x 200", "2026-12-01 10:00:02 GET /index.html 200"]
    return sat, {**_eksik_bek(), "rest_batch": (1, [5], 0, z[0], z[0]), "rest_batch_207": (1, [5], 0, z[0], z[0]), "winsxs_yol": (1, [6], 0, z[1], z[1]), "cookieless_yol": COOKIELESS_YOK}
def _diyez():
    """common/combined: ilk satir sahte `#Fields:` (Software yok), ilk alani '#...' olan istekler, ortada sahte `#Fields:`; sayilmasi gereken 3 sayac (satir 2-5)."""
    t = lambda x: f"09/Sep/2026:10:{x} +0300"  # noqa: E731
    sat = ["#Fields: date time cs-method cs-uri-stem sc-status", _l("#203.0.113.9", t("00:01"), "POST", "/wp-json/batch/v1", 207, "python-requests/2.31 CANARY_UA_X"), _l("#198.51.100.4", t("00:02"), "POST", "/shell.php", 200),
           "#Fields: date time cs-method cs-uri-stem sc-status", _l("192.0.2.30", t("00:03"), "GET", "/wp-json/batch/v1", 200)]
    return sat, {"rest_batch": (2, [2, 5], 2), "rest_batch_207": (1, [2], 1), "ua_arac_bos": (1, [2], 1), "yabanci_php_post": (1, [3], 1)}

def _fixturler():
    """[(ad, etiket, satirlar, beklenen, bozuk)]: eski kirli/temiz (common) + YENI/SINIR/MESRU/TEMIZ/UA (W3C ve common) + #Fields yenileme; her biri `gunluk_<ad>` vakasi."""
    sat, bek = kirli_log()
    F = [("kirli_sayilar", "D2-a kirli günlük: 6 sayaç + satır no + kaynak IP sayısı + ilk/son zaman + bozuk satır no TAM beklenen", sat, bek, (1, [9])),
         ("temiz_yanlis_pozitif", "D2-b temiz günlük (normal REST/login/ajax/?s=/wp-cron/plugin POST): tüm sayaçlar 0", temiz_log(), {}, (0, []))]
    gruplar = (("w3c_kirli", [x for x in YENI if "cookieless_yol" not in x[0]], 1, "kirli IIS W3C: 6 yeni + eski sayaç 500/200/404'te sayılır, cookieless ÖLÇÜLEMEDİ"), ("w3c_cookieless", YENI, 1, "IIS W3C'de cookieless satırı VARSA sayılır"),
               ("common_kirli", YENI, 0, "common/combined kirli: 7 yeni sayaç (cookieless dahil) aynı sayı"), ("w3c_sinir", SINIR, 1, "sınır 249/250 ve 239/240 (+ %41 ham yol)"), ("common_sinir", SINIR, 0, "common sınır aynı"),
               ("w3c_mesru", MESRU, 1, "uzun-ama-meşru + yakın-ıska: yeni sayaçların toplamı 0"), ("common_mesru", MESRU, 0, "common uzun-ama-meşru 0"), ("w3c_temiz", TEMIZ, 1, "temiz IIS W3C: tüm sayaçlar 0"))
    F += [(ad, "D2-W " + a, *_kur(g, w), (0, [])) for ad, g, w, a in gruplar]
    F += [(f"w3c_ua_{ad}", f"D2-W5 ua_nadir kenarı '{ad}'", *_kur(_ua_girdi(*a), True), (0, [])) for ad, *a in UA_VAKA] + [("common_ua_tek30", "D2-W5 ua_nadir common/combined'da da", *_kur(_ua_girdi(30, "wp2shell/1.0", 1, 1, 0), False), (0, []))]
    yeni, b = _kur(((("winsxs_yol",), "GET /windows/winsxs/a", 200), ((), "GET /index.html", 200)), True)  # #Fields yenileme: 2. blok farkli sutun duzeni (c-ip/UA yok)
    yeni += ["#Fields: date time cs-method cs-uri-stem sc-status", "2026-12-01 11:00:00 GET /Windows/WinSxS/x 200", "2026-12-01 11:00:01 GET /o_zz99yy.txt 404"]
    b = {**b, "winsxs_yol": (2, [5, 8], 1, "2026-12-01 10:00:00", "2026-12-01 11:00:00"), "o_txt_get": (1, [9], 0, "2026-12-01 11:00:01", "2026-12-01 11:00:01"), **_eksik_bek()}  # 2. blokta UA/sorgu/c-ip yok
    return F + [("w3c_fields_yenileme", "D2-W yeni #Fields satırı eşlemeyi yeniler (sütun düzeni değişir; eksik alana dayanan sayaç ÖLÇÜLEMEDİ)", yeni, b, (0, [])),
                ("w3c_eksik_alan", "R3 UA/sorgu/c-ip alanı #Fields'ta yok: o alana dayanan sayaç 0 değil ÖLÇÜLEMEDİ (yol/yöntem sayaçları ölçülür)", *_eksik_alan(), (0, [])),
                ("common_diyez", "R3 common/combined'da '#' ile başlayan satır (XFF) SAYILIR, sahte #Fields: modu değiştirmez (bozuk no 1, 4)", *_diyez(), (2, [1, 4])),
                ("w3c_sup2", "R3 sc-status '²' (isdigit) çökertmez", *_kur(((("rest_batch",), "POST /wp-json/batch/v1", "²"),), True), (0, []))]

def _mutant(eski, yeni):
    """Modul kaynaginda `eski` TAM BIR kez gecmeli (kor mutant olmasin); bozulmus kopya modul ad uzayi doner."""
    kaynak = Path(inspect.getsourcefile(sys.modules[__name__])).read_text(encoding="utf-8")
    if kaynak.count(eski) != 1:
        raise ValueError(f"mutant noktasi bulunamadi ya da tekil degil: {eski!r}")
    ns = {"__name__": "mutant", "__file__": __file__}
    exec(compile(kaynak.replace(eski, yeni), "<mutant>", "exec"), ns)  # noqa: S102 (kendi kaynagimiz, yalniz oz-test)
    return ns
def _sapma(ns, sat, bek, bozuk=(0, [])):
    """Fixture'da beklenenden sapma sayisi (mutant yakalama olcusu): sayac (sayi, satir_no, kaynak_ip[, ilk, son]) ya da OLCULEMEDI sebebi; bek'te olmayan sayac 0; bozuk + okunan + format."""
    try:
        s = ns["tara"](enumerate(sat, 1))
    except Exception:  # noqa: BLE001 (mutantin cokmesi = sapma)
        return 99
    sap = sum((d.get("olculemedi") or (d["sayi"], d["satir_no"], d["kaynak_ip"], d["ilk"], d["son"])[:len(w)]) != w for ad, d in s["desenler"].items() for w in [bek.get(ad, (0, [], 0, None, None))])
    w3c = sat[0].startswith("#Software:")  # fixture'in KENDI ilk satiri (gercek IIS basligi); common/combined'da `#` satirlari da VERI
    veri = sum(not x.startswith("#") for x in sat) if w3c else len(sat)
    return sap + ((s["bozuk_sayi"], s["bozuk_no"]) != bozuk) + (s["okunan"] != veri) + (s["format"] != ("iis-w3c" if w3c else "common-combined"))

def _mutantlar():
    """[(ad, etiket, mutant ad uzayi)]: 12 desen kapatma + ua_nadir kapatma + 4 esik kaydirma + alan kaymasi + #Fields yok sayma/yenileme + cookieless sifir + durum filtresi + yanlis pozitif."""
    e = "D2-e '{}' deseni kapatılırsa kirli fixture sapar"
    m = [(ad, e.format(ad), _mutant("def p_" + ad + "(k): return", "def p_" + ad + "(k): return False if 1 else")) for ad, _ in DESENLER[:6]]
    m += [(ad, e.format(ad), _mutant(f'("{ad}", lambda ' + "k:", f'("{ad}", lambda ' + "k: False and")) for ad, _ in DESENLER[6:]]
    m.append(("ua_nadir", "D2-W8 'ua_nadir' kapatılırsa UA fixture'ları sapar", _mutant("def _nadir(" + "ua):", "def _nadir(" + "ua):\n    return []")))
    for i, (ad, yeni) in enumerate((("esik_parca", 2400), ("esik_toplam", 2500), ("esik_ua_min", 2000), ("esik_ua_en_cok", 0))):
        m.append((ad, f"D2-W8 eşik kaydırılırsa ({ESIK[i]} → {yeni}) sınır/UA fixture'ı sapar", _mutant("ESIK = " + str(ESIK), "ESIK = " + str(ESIK[:i] + (yeni,) + ESIK[i + 1:]))))
    return m + [("alan_kaymasi", "EK1 UA yerine Referer sütunu okunursa W3C fixture'ı sapar", _mutant('g("cs(User-' + 'Agent)")', 'g("cs(Refe' + 'rer)")')),
                ("fields_yok_sayilir", "D2-W8 #Fields eşlemesi yok sayılırsa W3C fixture'ı sapar", _mutant("f, kul = _alanlar(" + "satir), False", "f, kul = {}, False")),
                ("fields_yenileme_yok", "yeni #Fields satırı eşlemeyi yenilemezse sapar", _mutant("f, kul = _alanlar(" + "satir), False", "f, kul = f, False")),
                ("cookieless_sifir_yazar", "D2-W8 cookieless sıfırı ÖLÇÜLEMEDİ yerine 0 yazarsa sapar", _mutant('if "cookieless" in yok and not des[' + '"cookieless_yol"]["sayi"]:', "if False:")),
                ("diyez_yutulur", "R3 common/combined'da '#' satırı yutulursa (HEAD'e gerileme) sapar", _mutant("if w3c and satir." + 'startswith("#"):', 'if satir.startswith("#"):')),
                ("kafa_gevsek", "R3 #Software olmadan gelen sahte #Fields: modu W3C'ye çevirirse sapar", _mutant('yaz = yaz or satir.startswith("#Soft' + 'ware:")', "yaz = True")),
                ("eksik_alan_sifir", "R3 eksik alana dayanan sayaç ÖLÇÜLEMEDİ yerine 0 yazarsa sapar", _mutant("if fld in yok " + "and", "if False and")),
                ("isdigit_unicode", "R3 sc-status '²' int() çökertirse sapar", _mutant("kod.isascii() and " + "kod.isdigit()", "kod.isdigit()")),
                ("durum_filtresi", "D2-W8 yalnız 200 sayan durum kodu filtresi eklenirse sapar", _mutant("if fn(" + "k):", "if k['kod'] == 200 and fn(" + "k):")),
                ("yanlis_pozitif", "D2-e çekirdek PHP'yi yabancı say → temiz fixture KIRMIZI", _mutant("def _disarida(" + "yol): return", "def _disarida(" + "yol): return True or"))]
def _dosya(d, ad, satirlar, kod="utf-8", nl="\n"):  # `d/ad` dosyasini yazar (.gz ise gzip; bos liste = bos dosya); yolu str doner
    with (gzip.open if ad.endswith(".gz") else open)(d / ad, "wt", encoding=kod, newline=nl) as f:
        f.write("".join(x + "\n" for x in satirlar))
    return str(d / ad)
def _sizinti_var(ns, sat):
    """Kanarya dizgelerinin (CANARY_* + dokumantasyon IP'leri) cikti/json'da gecip gecmedigi (True = sizinti)."""
    kan = {x for s in sat for x in re.findall(r"CANARY_[A-Z_0-9]+|(?:192\.0\.2|198\.51\.100|203\.0\.113)\.\d+", s)}
    with gecici_dizin("gunluk-") as d:
        ciktilar = []
        ns["kos"](_dosya(d, "access.log", sat), str(d / "ozet.json"), yaz=ciktilar.append)
        metin = "\n".join(ciktilar) + (d / "ozet.json").read_text(encoding="utf-8")
    return any(c in metin for c in kan)

def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali."""
    ns, F, sat = sys.modules[__name__].__dict__, _fixturler(), kirli_log()[0]
    w3c = next(f[2] for f in F if f[0] == "w3c_kirli")
    v = [(f"gunluk_{ad}", _sapma(ns, s, b, z) > 0, False, a) for ad, a, s, b, z in F]
    v += [(f"gunluk_mutant_{ad}", sum(_sapma(m, s, b, z) for _, _, s, b, z in F) > 0, True, e) for ad, e, m in _mutantlar()]
    sizdiran = _mutant("_topla(hit[ad], " + "no,", "_topla(hit[ad], f'{no} {satir}',")
    v += [("gunluk_sizinti_yok", _sizinti_var(ns, sat) or _sizinti_var(ns, w3c), False, "D2-c ham satır parçası (kanarya) stdout/json'a sızmaz (common + IIS W3C)"),
          ("gunluk_mutant_sizdiran", _sizinti_var(sizdiran, sat) and _sizinti_var(sizdiran, w3c), True, "D2-c ham satırı kopyalayan mutant KIRMIZI (pozitif kontrol; common + IIS W3C)")]
    return v + _olculemedi_vakalari(w3c)
def _w3c_olculemedi(d, w3c, yaz):  # eslenemeyen W3C (#Fields yok / gerekli alan yok / sutun sayisi uyusmuyor) -> kos() cikis kodlari
    kotu = (("fieldsiz", [x for x in w3c if not x.startswith("#Fields:")]), ("eksik", ["#Fields: date time cs-method cs-uri-stem", "2026-12-01 10:00:00 GET /Windows/WinSxS/a"]), ("kolon", [x if x.startswith("#") else x + " fazla" for x in w3c]))
    return [kos(_dosya(d, ad + ".log", s), yaz=yaz) for ad, s in kotu]
def _uzun_satir_sn(ns, n=20000):
    """Kapanis tirnagi OLMAYAN n karakterlik tek satirin `_common` suresi (sn): dogrusal regex ms; eski (geri izlemeli) regex n=20000'de ~1 sn (O(n^2))."""
    t, satir = time.perf_counter(), '192.0.2.1 - - [09/Sep/2026:10:00:00 +0300] "GET /' + "a" * n
    ns["_common"](satir)
    return time.perf_counter() - t
def _tavan_vakalari():
    """R3 bellek sinirlari + bozuk .gz + regex suresi (D1: her biri bozulmus kopyayla KIRMIZI)."""
    z, ns = "09/Sep/2026:10:00:00 +0300", sys.modules[__name__].__dict__
    ua = lambda m: "olculemedi" in m["tara"](enumerate([_l("192.0.2.1", z, "GET", "/p", 200, f"tool{i % 10}/1.0") for i in range(30)], 1), ua_tavan=4)["desenler"]["ua_nadir"]  # noqa: E731 (10 nadir UA, sinir 4)

    def ip(m):  # 6 farkli kaynak IP, sinir 3 → kaynak_ip 3 ve `sources 3+`
        s = m["tara"](enumerate([_l(f"198.51.100.{i}", z, "POST", "/wp-json/batch/v1", 200) for i in range(6)], 1), ip_tavan=3)
        return s["desenler"]["rest_batch"]["kaynak_ip"] == 3 and any("sources 3+" in x for x in m["satirlar_yaz"](s))

    def gz(m):  # bozuk .gz: cikis 2 + NOT_MEASURED, traceback YOK
        ham = bytearray(gzip.compress("".join(_l(f"192.0.2.{i % 250}", z, "GET", f"/p{i}", 200) + "\n" for i in range(3000)).encode()))
        ham[40:48] = bytes(b ^ 0xFF for b in ham[40:48])
        with gecici_dizin("gunluk-") as d:
            (d / "bozuk.gz").write_bytes(bytes(ham))
            cikti = []
            try:
                return m["kos"](str(d / "bozuk.gz"), yaz=cikti.append) == 2 and cikti[0].startswith("NOT_MEASURED")
            except Exception:  # noqa: BLE001
                return False
    v = [("gunluk_tavan_ua", ua(ns), True, "R3 UA tablosu sınırı aşılınca ua_nadir ÖLÇÜLEMEDİ (bellek sınırlı)"), ("gunluk_tavan_ip", ip(ns), True, "R3 kaynak IP kümesi sınırı: sayı sınırda kesilir ve `sources N+` yazılır"),
         ("gunluk_gz_bozuk", gz(ns), True, "R3 bozuk .gz (zlib.error) → çıkış 2 NOT_MEASURED, traceback yok"), ("gunluk_regex_dogrusal", _uzun_satir_sn(ns) < 0.3, True, "R3 kapanış tırnağı olmayan 20000 karakterlik satır < 0.3 sn (doğrusal regex)")]
    mm = [("tavan_ua_yok", "R3 UA tablosu sınırsız büyürse KIRMIZI", _mutant("len(ua) < " + "tavan", "True"), ua), ("tavan_ip_yok", "R3 IP kümesi sınırsız büyürse KIRMIZI", _mutant("len(h[3]) < " + "tavan", "True"), ip),
          ("gz_zlib_yakalanmaz", "R3 zlib.error yakalanmazsa KIRMIZI", _mutant("(OSError, EOFError, zlib." + "error)", "(OSError, EOFError)"), gz)]
    eski = _mutant('"(.*?)" (' + r"\d{3})", r'"([A-Z]+) (\S+)[^"]*" (' + r"\d{3})")  # eski regex: kapanis tirnagi yokken O(n^2) geri izleme
    return v + [(f"gunluk_mutant_{ad}", not f(m), True, e) for ad, e, m, f in mm] + [("gunluk_mutant_regex_ussel", _uzun_satir_sn(eski) >= 0.3, True, "R3 örtüşen regex (O(n²)) 20000 karakterde ≥ 0.3 sn: süre ölçüsü bunu KIRMIZI yakar")]

def _olculemedi_vakalari(w3c):
    with gecici_dizin("gunluk-") as d:
        d1, bek = kirli_log()
        cikti, c3, cg3, cb3, j3 = [], [], [], [], d / "u.json"
        kodlar = [kos(_dosya(d, "bos.log", []), yaz=cikti.append), kos(str(d / "yok.log"), yaz=cikti.append), kos(_dosya(d, "cop.log", ["bu bir gunluk degil", "ikinci"]), yaz=cikti.append)]
        sonuc = tara(oku(_dosya(d, "k.log.gz", d1)))
        k3, kg3, kb3 = kos(_dosya(d, "u_ex.log", w3c), str(j3), yaz=c3.append), kos(_dosya(d, "u_ex.log.gz", w3c), yaz=cg3.append), kos(_dosya(d, "bom.log", w3c, "utf-8-sig", "\r\n"), yaz=cb3.append)
        js, w3c_kod = json.loads(j3.read_text(encoding="utf-8")), _w3c_olculemedi(d, w3c, cikti.append)
    cikti_ok = k3 == 0 and c3[1] == "format: iis-w3c" and f"cookieless_yol: NOT_MEASURED ({COOKIELESS_YOK})" in c3 and js["format"] == "iis-w3c" and js["desenler"]["cookieless_yol"] == {"sayi": 0, "olculemedi": COOKIELESS_YOK}
    return _tavan_vakalari() + [("gunluk_olculemedi", kodlar == [2, 2, 2] and all(c.startswith("NOT_MEASURED") for c in cikti), True, "D2-d boş/olmayan/ayrıştırılamayan günlük → NOT_MEASURED, çıkış 2"),
            ("gunluk_gz", sonuc["desenler"]["rest_batch"]["sayi"] == bek["rest_batch"][0], True, "D2-d .gz günlük aynı sayıyı verir"),
            ("gunluk_w3c_cikti", cikti_ok, True, "D2-W stdout 2. satır 'format: iis-w3c' + cookieless NOT_MEASURED metni = JSON olculemedi (birebir)"),
            ("gunluk_w3c_gz", k3 == kg3 == kb3 == 0 and c3 == cg3 == cb3, True, "D2-W6 .gz ve BOM+CRLF'li W3C aynı çıktıyı verir"),
            ("gunluk_w3c_olculemedi", w3c_kod == [2, 2, 2], True, "D2-W6 #Fields yok / gerekli alan yok / sütun uyuşmuyor → çıkış 2 NOT_MEASURED")]

def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    print("".join(f"✗ KÖR/YANLIŞ-POZİTİF — {s}\n" for s in sorun) + "POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "KAPI GÖRÜYOR (kirli günlük + IIS W3C sayılır, temiz/uzun-ama-meşru günlük 0, mutantlar KIRMIZI, ham satır sızmaz)"))
    return 1 if sorun else 0

def main(argv):
    ap = argparse.ArgumentParser(prog="gunluk_tara.py", allow_abbrev=False, description="erişim günlüğünde ele geçirme + IIS/NemesIIS sınıfı desenleri (yalnız sayı; ham satır YOK)")
    ap.add_argument("--gunluk", help="erişim günlüğü: IIS W3C (#Software/#Fields başlıklı) ya da common/combined; .gz olabilir"), ap.add_argument("--json", help="özet JSON dosyası (yalnız sayı/no/zaman; format anahtarı dahil)")
    ap.add_argument("--pozitif-kontrol", action="store_true")
    a = ap.parse_args(argv)
    if a.pozitif_kontrol:
        return pozitif_kontrol()
    if not a.gunluk:
        ap.error("--gunluk gerekli")
    return kos(a.gunluk, a.json)

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
