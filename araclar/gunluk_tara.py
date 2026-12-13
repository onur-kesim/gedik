#!/usr/bin/env python3
"""gunluk_tara.py — erisim gunlugunde ELE GECIRME desenleri: v2.15.0 Y2 (REST toplu uc + 207, arac/bos UA, uploads'a POST, yabanci .php'ye POST, kisa parametreli GET) + v2.16.0 Y8/Y11 (IIS W3C + NemesIIS-sinifi desenler).
Girdi: common/combined (Apache/nginx/vekil-WAF) YA DA IIS W3C. W3C YALNIZ dosyanin BASINDAKI gercek IIS basligindan (`#Software:` ... `#Fields:`, ilk 8 satir) secilir; sonra yeni `#Fields:` eslemeyi yeniler, `#` direktifleri okunan'a girmez, UA'da `+` -> bosluk; alan ayraci YALNIZ tek ASCII bosluktur (NBSP/U+2028 gibi Unicode bosluk alan sayisini bozmaz). Basliksiz dosyada common/combined okunur ve `#` ile baslayan satirlar VERIDIR (okunan'a/bozuk'a girer; XFF gibi saldirgan kontrollu ilk alan sayimdan DUSMEZ, sahte `#Fields:` modu DEGISTIRMEZ). #Fields'ta olmayan alana (UA, sorgu, c-ip) dayanan sayac "0" degil OLCULEMEDI.
Yeni sayaclar: uzun_yol (COZULMEMIS yolda parca >= 240 ya da toplam >= 250 karakter) · unicode_kodlama (%E2%80%A8 %9C %9D ya da ham U+2028/U+201C/U+201D) · sorgu_ters_bolu (cozulmus sorguda \\..) · cookieless_yol (/(X( /(S(; IIS W3C'de 0 = OLCULEMEDI: IIS parcayi yazmadan soyar, vekil/WAF gunlugu gerekir) · winsxs_yol · o_txt_get (GET o_xxxxxx.txt) · ua_nadir (UA'li >= 20 satirlik gunlukte <= 2 kez gecen, Mozilla/ Opera/ ile baslamayan UA; UA'li satir < 20 ise OLCULEMEDI, 0 DEGIL; bos/yok UA ua_arac_bos'ta). Durum kodu filtresi YOK (ayni desen 200/404/500'de ayni sayilir).
Yalniz SAYI, FIZIKSEL satir NUMARASI (direktifler dahil), ilk/son zaman ve kaynak IP SAYISI basar; HAM GUNLUK SATIRI (IP, yol, UA, yonlendiren) ne ciktiya ne `--json` dosyasina GIRER (G2/G4). Salt-okuma; yalniz standart kutuphane (+ calisma_yeri: kendi oz-testi).
Sinyaldir, hukum DEGIL: sezgiseller gercek ele gecirilmis sitede olculmedi (gercek veride yanlis-pozitif/negatif orani OLCULEMEDI). Kullanim: python -B <araclar-yolu>/gunluk_tara.py --gunluk access.log[.gz] [--json yeni-ozet.json] (var olan dosya, gunlugun kendisi dahil, EZILMEZ)   |   --pozitif-kontrol. Cikis: 0 tarama bitti (bulgu olsa da) · 1 oz-test kirmizi · 2 NOT_MEASURED (dosya yok/bos/hic satir ayristirilamadi/IIS W3C alan eslemesi kurulamadi/--json hedefi zaten var)."""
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

# ---------- kor kapi oz-testi (fixture'lar sahte + anonim: dokumantasyon IP araliklari) ----------
UA0 = "Mozilla/5.0 (X11; Linux x86_64) Firefox/130.0"; NB, LS, LQ, RQ = "\u00a0", "\u2028", "\u201c", "\u201d"  # fixture'larda ham Unicode bosluk/tirnak
W3C_UST = ("#Software: Microsoft Internet Information Services 10.0", "#Version: 1.0", "#Date: 2026-12-01 09:00:00",
           "#Fields: date time s-ip cs-method cs-uri-stem cs-uri-query s-port cs-username c-ip cs(User-Agent) cs(Referer) sc-status sc-substatus sc-win32-status time-taken")
def _l(ip, zaman, yontem, hedef, kod, ua=UA0):  # ua=None: UA'siz common (`"-" "UA"` grubu yok)
    return f'{ip} - - [{zaman}] "{yontem} {hedef} HTTP/1.1" {kod} 512' + ("" if ua is None else f' "-" "{ua}"')
def _w(ip, zaman, yontem, hedef, kod, ua=UA0):
    return f"{zaman} 192.0.2.1 {yontem} {(p := hedef.partition('?'))[0]} {p[2] or '-'} 443 - {ip} {ua.replace(' ', '+')} - {kod} 0 0 15"
def kirli_log():  # (satirlar, beklenen): beklenen = bu kurucunun eklediklerinin sayimi (kurulus geregi dogru)
    t = lambda s: f"09/Sep/2026:10:{s} +0300"  # noqa: E731
    sat = [_l("192.0.2.10", t("00:01"), "GET", "/wp-json/wp/v2/posts", 200, "Mozilla/5.0 CANARY_UA_NORMAL"), _l("198.51.100.7", t("05:00"), "POST", "/wp-json/batch/v1", 207, "python-requests/2.31 CANARY_UA_BATCH"),
           _l("198.51.100.7", t("06:00"), "POST", "/index.php?rest_route=%2Fbatch%2Fv1", 207, "python-requests/2.31"), _l("198.51.100.8", t("07:00"), "POST", "/wp-json/batch/v1", 200, "Mozilla/5.0 CANARY_UA_B3"),
           _l("203.0.113.5", t("08:00"), "POST", "/wp-content/uploads/2026/09/x.php", 200, "-"), _l("203.0.113.5", t("09:00"), "POST", "/shell-CANARY_PATH.php", 200),
           _l("203.0.113.6", t("10:00"), "GET", "/wp-content/themes/t/x.php?px=CANARY_QUERY_VALUE", 200), _l("203.0.113.6", t("11:00"), "GET", "/?px=abc", 200),
           "CANARY_GARBAGE this is not a log line", _l("192.0.2.11", t("12:00"), "GET", "/index.php?p=12", 200)]
    return sat, {"rest_batch": (3, [2, 3, 4], 2, t("05:00"), t("07:00")), "rest_batch_207": (2, [2, 3], 1), "ua_arac_bos": (3, [2, 3, 5], 2), "uploads_post": (1, [5], 1),
                 "yabanci_php_post": (1, [6], 1), "kisa_param_get": (2, [7, 8], 1)}
def temiz_log():
    return [_l(ip, "09/Sep/2026:11:00:00 +0300", *a) for ip, *a in (("192.0.2.20", "GET", "/wp-json/wp/v2/posts", 200), ("192.0.2.20", "GET", "/wp-json/", 200), ("192.0.2.21", "POST", "/wp-login.php", 200),
            ("192.0.2.21", "POST", "/wp-admin/admin-ajax.php", 200), ("192.0.2.22", "GET", "/?s=wordpress", 200), ("192.0.2.22", "GET", "/index.php?p=12", 200), ("192.0.2.23", "GET", "/wp-cron.php?doing_wp_cron=1.2", 200),
            ("192.0.2.24", "POST", "/wp-comments-post.php", 302), ("192.0.2.24", "POST", "/wp-content/plugins/contact/submit.php", 200), ("192.0.2.25", "GET", "/wp-login.php?a=1", 200),
            ("192.0.2.26", "GET", "/wp-json/wp/v2/users/me", 401, "Mozilla/5.0 Googlebot/2.1"))]
def _yol(n, parca=100):  # toplam uzunlugu TAM n, parcalari <= parca karakter olan yol (/aaa/aaa/...)
    return "".join("/" + "a" * min(parca, n - (parca + 1) * i - 1) for i in range(-(-n // (parca + 1))))
# girdi satiri: (etiketler, "YONTEM hedef", durum[, UA]); etiket = o satirin saydirmasi BEKLENEN sayac (beklenen sayi bu etiketlerden turetilir)
YENI = ((("ua_nadir",), "GET /index.php", 200, "wp2shell/1.0"), (("uzun_yol",), "GET " + _yol(250), 500), (("uzun_yol",), "GET " + _yol(298), 200), (("uzun_yol",), "GET /" + "x" * 240, 404),
        (("unicode_kodlama",), "GET /a/CANARY_U/%E2%80%A8x", 500), (("unicode_kodlama",), "GET /a?q=%e2%80%9cx%E2%80%9D", 200), (("unicode_kodlama",), "GET /a%E2%80%9d", 404),
        (("sorgu_ters_bolu",), "GET /a?f=..%5C..%5Cx", 500), (("sorgu_ters_bolu",), "GET /a?f=x\\..\\CANARY_Q", 200), (("sorgu_ters_bolu",), "GET /a?f=%5C..", 404),
        (("cookieless_yol",), "GET /(S(CANARY_SID))/a.aspx", 500), (("cookieless_yol",), "GET /(X(1))/a.aspx", 200), (("cookieless_yol",), "GET /app/(S(x))/b.aspx", 404),
        (("winsxs_yol",), "GET /Windows/WinSxS/x/CANARY_W", 500), (("winsxs_yol",), "GET /windows/winsxs/x", 200), (("winsxs_yol",), "GET /WINDOWS/WINSXS/", 404),
        (("o_txt_get",), "GET /o_ab12cd.txt", 500), (("o_txt_get",), "GET /sub/o_9z8y7x.txt", 200), (("o_txt_get",), "GET /o_aaaaaa.txt", 404),
        (("rest_batch", "rest_batch_207", "ua_arac_bos", "ua_nadir"), "POST /wp-json/batch/v1", 207, "python-requests/2.31 CANARY_UA_B"),
        (("uploads_post",), "POST /wp-content/uploads/2026/12/x.php", 200), (("yabanci_php_post",), "POST /shell.php", 404), (("kisa_param_get",), "GET /t/x.php?px=1", 500),
        (("ua_nadir",), "GET /index.php", 200, "wp2shell/1.0"), ((), "GET /index.html", 200), ((), "GET /a.css", 200), ((), "GET /Windows/WinSxS", 200), ((), "GET /o_abc12.txt", 200), ((), "POST /o_ab12cd.txt", 200),
        (("yabanci_php_post",), "POST /SHELL.PHP", 200), (("rest_batch",), "POST /wp-json/%62atch/v1", 200), (("ua_arac_bos", "ua_nadir"), "GET /p", 200, "Curl/8.0 CANARY_UA_C"), (("ua_arac_bos", "ua_nadir"), "GET /p", 200, "Java/17.0.1"),
        (("unicode_kodlama",), "GET /a/" + LS + "x", 500), (("unicode_kodlama",), "GET /a?q=" + LQ + "x" + RQ, 200), (("uzun_yol",), "GET /a" + NB + "x" * 250, 404), (("ua_nadir",), "GET /index.php", 200, "wp2shell/2.0" + NB + "x"))
SINIR = ((("uzun_yol",), "GET " + _yol(250), 200), (("uzun_yol",), "GET /" + "/".join(["%41" * 30] * 3), 200), ((), "GET " + _yol(249), 200), (("uzun_yol",), "GET /" + "c" * 240, 200), ((), "GET /" + "c" * 239, 200),
         (("uzun_yol",), "GET /" + "%41" * 80, 500), ((), "GET " + _yol(249) + "?q=" + "z" * 400, 200), (("uzun_yol",), "GET " + _yol(251, 60), 404), ((), "GET /index.html", 200))
MESRU = tuple(((), "GET " + h, 200) for h in (_yol(120), _yol(249), _yol(200, 50), "/search?q=" + "x" * 900, "/blog/%C3%A7ay-%C4%B1%C5%9F%C4%B1k-%E2%80%99s-%E2%80%93-g%C3%BCne%C5%9F", "/blog/%E4%BD%A0%E5%A5%BD-%D0%BF%D1%80%D0%B8%D0%B2%D0%B5%D1%82",
              "/Windows/WinSxSx/a", "/o_abc12.txt", "/o_abc1234.txt", "/xo_abc123.txtx", "/(Y(x))/a.aspx", "/a?f=../x", "/a?f=a%5Cb", "/static/app.js", "/wp-json/wp/v2/posts", "/o_ab12cd.txtx", "/wp-content/uploads/2026/12/photo.jpg")) + (
    ((), "GET /h", 200, "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36 Edg/130.0 OPR/115 Brave/1 Vivaldi/7"),)
TEMIZ = tuple(((), i, k) for i, k in (("GET /wp-json/", 200), ("POST /wp-login.php", 200), ("GET /?s=wordpress", 200), ("POST /wp-comments-post.php", 302), ("GET /wp-json/wp/v2/users/me", 401), ("GET /index.php?p=12", 200)))
MUTLAK = ((("yabanci_php_post",), "POST http://example.test/shell.php", 200), ((), "POST http://example.test/wp-login.php", 200), ((), "POST http://example.test/wp-admin/admin-ajax.php", 200),
          (("yabanci_php_post",), "POST /s2.php#top", 404), (("o_txt_get",), "GET /o_ab12cd.txt#x", 200), (("rest_batch",), "GET https://example.test:8443/wp-json/batch/v1?x=1#f", 200))  # common: `sema://konak` ve `#parca` atilir
SAYAC6 = tuple((("uploads_post",), "POST /wp-content/uploads/2026/12/a.jpg", 200) for _ in range(7))  # ilk 5 satir no tavani
UASIZ = (((), "GET /a", 200, None),) * 3  # common/combined, hicbir satirda UA yok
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
    return sat, _ua_bek(girdi, w3c, bek)
def _ua_bek(girdi, w3c, bek):
    """UA'li satir < ESIK[2] → ua_nadir beklenen OLCULEMEDI (V3-13); common'da HICBIR satirda UA yoksa UA'ya dayanan sayaclar OLCULEMEDI (V3-09)."""
    ua = [(r[3:] or (UA0,))[0] for r in girdi]
    return {**bek, **({a: EKSIK_NEDEN.format("cs(User-Agent)") for a in EKSIK[0][1]} if not w3c and all(u is None for u in ua) else {"ua_nadir": UA_AZ} if "ua_nadir" not in bek and sum(u not in (None, "-") for u in ua) < ESIK[2] else {})}
def _eksik_bek():  # #Fields'ta olmayan UA/sorgu alanina dayanan sayaclarin beklenen OLCULEMEDI sebebi
    return {ad: EKSIK_NEDEN.format(f) for f, adlar in EKSIK for ad in adlar}
def _eksik_alan():
    """W3C basligi tam, #Fields yalniz cs-method cs-uri-stem sc-status: rest_batch/207 (yol kolu) + winsxs_yol sayilir, UA/sorgu sayaclari OLCULEMEDI, c-ip yok → kaynak 0."""
    z = ("2026-12-01 10:00:00", "2026-12-01 10:00:01")
    sat = [*W3C_UST[:3], "#Fields: date time cs-method cs-uri-stem sc-status", f"{z[0]} POST /wp-json/batch/v1 207", f"{z[1]} GET /Windows/WinSxS/x 200", "2026-12-01 10:00:02 GET /index.html 200"]
    return sat, {**_eksik_bek(), "rest_batch": (1, [5], 0, z[0], z[0]), "rest_batch_207": (1, [5], 0, z[0], z[0]), "winsxs_yol": (1, [6], 0, z[1], z[1]), "cookieless_yol": COOKIELESS_YOK}
def _diyez():
    """common/combined: ilk satir sahte `#Fields:` (Software yok), ilk alani '#...' olan istekler, ortada sahte `#Fields:`; sayilmasi gereken 3 sayac (satir 2-6; 6. satirin ilk alani NBSP'li)."""
    t = lambda x: f"09/Sep/2026:10:{x} +0300"  # noqa: E731
    sat = ["#Fields: date time cs-method cs-uri-stem sc-status", _l("#203.0.113.9", t("00:01"), "POST", "/wp-json/batch/v1", 207, "python-requests/2.31 CANARY_UA_X"), _l("#198.51.100.4", t("00:02"), "POST", "/shell.php", 200),
           "#Fields: date time cs-method cs-uri-stem sc-status", _l("192.0.2.30", t("00:03"), "GET", "/wp-json/batch/v1", 200),
           _l("198.51.100.5" + NB + "x", t("00:04"), "POST", "/wp-json/batch/v1", 207, "python-requests/2.31 CANARY_UA_X")]
    return sat, {"rest_batch": (3, [2, 5, 6], 3), "rest_batch_207": (2, [2, 6], 2), "ua_arac_bos": (2, [2, 6], 2), "yabanci_php_post": (1, [3], 1)}
def _fixturler():
    """[(ad, etiket, satirlar, beklenen, bozuk)]: eski kirli/temiz (common) + YENI/SINIR/MESRU/TEMIZ/UA (W3C ve common) + #Fields yenileme; her biri `gunluk_<ad>` vakasi."""
    sat, bek = kirli_log()
    F = [("kirli_sayilar", "D2-a kirli günlük: 6 sayaç + satır no + kaynak IP sayısı + ilk/son zaman + bozuk satır no TAM beklenen", sat, bek, (1, [9])),
         ("temiz_yanlis_pozitif", "D2-b temiz günlük (normal REST/login/ajax/?s=/wp-cron/plugin POST): tüm sayaçlar 0", temiz_log(), {}, (0, []))]
    gruplar = (("w3c_kirli", [x for x in YENI if "cookieless_yol" not in x[0]], 1, "kirli IIS W3C: 6 yeni + eski sayaç 500/200/404'te sayılır, cookieless ÖLÇÜLEMEDİ"), ("w3c_cookieless", YENI, 1, "IIS W3C'de cookieless satırı VARSA sayılır"),
               ("common_kirli", YENI, 0, "common/combined kirli: 7 yeni sayaç (cookieless dahil) aynı sayı"), ("w3c_sinir", SINIR, 1, "sınır 249/250 ve 239/240 (+ %41 ham yol)"), ("common_sinir", SINIR, 0, "common sınır aynı"),
               ("w3c_mesru", MESRU, 1, "uzun-ama-meşru + yakın-ıska: yeni sayaçların toplamı 0"), ("common_mesru", MESRU, 0, "common uzun-ama-meşru 0"), ("w3c_temiz", TEMIZ, 1, "temiz IIS W3C: tüm sayaçlar 0"),
               ("common_mutlak", MUTLAK, 0, "V3-09 mutlak URI (`sema://konak`) ve `#parça` atılır: çekirdek PHP'ye mutlak POST sayılmaz"), ("w3c_sayac6", SAYAC6, 1, "V3-09 6+ vuruşlu sayaç: satır no ilk 5"),
               ("common_sayac6", SAYAC6, 0, "V3-09 6+ vuruşlu sayaç (common)"), ("common_uasiz", UASIZ, 0, "V3-09 hiçbir satırda UA yok (common): UA'ya dayanan sayaç 0 değil ÖLÇÜLEMEDİ"))
    F += [(ad, "D2-W " + a, *_kur(g, w), (0, [])) for ad, g, w, a in gruplar]
    F += [(f"w3c_ua_{ad}", f"D2-W5 ua_nadir kenarı '{ad}'", *_kur(_ua_girdi(*a), True), (0, [])) for ad, *a in UA_VAKA] + [("common_ua_tek30", "D2-W5 ua_nadir common/combined'da da", *_kur(_ua_girdi(30, "wp2shell/1.0", 1, 1, 0), False), (0, []))]
    yeni, b = _kur(((("winsxs_yol",), "GET /windows/winsxs/a", 200), ((), "GET /index.html", 200)), True)  # #Fields yenileme: 2. blok farkli sutun duzeni (c-ip/UA yok)
    yeni += ["#Fields: date time cs-method cs-uri-stem sc-status", "2026-12-01 11:00:00 GET /Windows/WinSxS/x 200", "2026-12-01 11:00:01 GET /o_zz99yy.txt 404"]
    b = {**b, "winsxs_yol": (2, [5, 8], 1, "2026-12-01 10:00:00", "2026-12-01 11:00:00"), "o_txt_get": (1, [9], 0, "2026-12-01 11:00:01", "2026-12-01 11:00:01"), **_eksik_bek()}  # 2. blokta UA/sorgu/c-ip yok
    z, w = "2026-12-01 10:00:00", lambda i, s: _w(f"198.51.100.{i}", f"2026-12-01 10:00:0{i}", "GET", s, 200)  # noqa: E731 (V3-09 fixture'lari)
    blok = [*W3C_UST[:3], "#Fields: date time cs-method cs-uri-stem sc-status", f"{z} POST /shell.php 404", W3C_UST[3], w(1, "/index.html")]
    return F + [("w3c_fields_yenileme", "D2-W yeni #Fields satırı eşlemeyi yeniler (sütun düzeni değişir; eksik alana dayanan sayaç ÖLÇÜLEMEDİ)", yeni, b, (0, [])),
                ("w3c_eksik_alan", "R3 UA/sorgu/c-ip alanı #Fields'ta yok: o alana dayanan sayaç 0 değil ÖLÇÜLEMEDİ (yol/yöntem sayaçları ölçülür)", *_eksik_alan(), (0, [])),
                ("common_diyez", "R3 common/combined'da '#' ile başlayan satır (XFF) SAYILIR, sahte #Fields: modu değiştirmez (bozuk no 1, 4)", *_diyez(), (2, [1, 4])),
                ("w3c_sup2", "R3 sc-status '²' (isdigit) çökertmez", *_kur(((("rest_batch",), "POST /wp-json/batch/v1", "²"),), True), (0, [])),
                ("bozuk_6_kucuk_yontem", "V3-09 6+ bozuk satır: ilk 5 no, sayı; küçük harfli yöntem BOZUK", [_l("192.0.2.1", "09/Sep/2026:10:00:00 +0300", "GET", "/a", 200)] + ["garbage"] * 7 + [_l("192.0.2.1", "09/Sep/2026:10:00:01 +0300", "get", "/wp-json/batch/v1", 207)], {}, (8, [2, 3, 4, 5, 6])),
                ("w3c_baslik_9_satirda", "V3-09 #Software 9. satırda (ilk 8 satır penceresi dışı): common/combined, hepsi bozuk", ["#Remark"] * 8 + [W3C_UST[0], W3C_UST[3], w(1, "/a")], {}, (11, [1, 2, 3, 4, 5])),
                ("w3c_eksik_alan_once", "V3-09 ilk #Fields bloğunda UA/sorgu/c-ip yok, sonraki blok tam: sayaçlar yine ÖLÇÜLEMEDİ", blok, {**_eksik_bek(), "yabanci_php_post": (1, [5], 0, z, z), "cookieless_yol": COOKIELESS_YOK}, (0, [])), ("w3c_yalniz_software_fields", "V3-09 yalnız #Software + #Fields (#Version/#Date yok): yine IIS W3C", [W3C_UST[0], W3C_UST[3], w(1, "/Windows/WinSxS/x")], {"winsxs_yol": (1, [3], 1, "2026-12-01 10:00:01", "2026-12-01 10:00:01"), "cookieless_yol": COOKIELESS_YOK}, (0, []))]
MUT = r'''
ua_nadir ¦ d⌁ef _nadir(ua, tavan): ¦ d⌁ef _nadir(ua, tavan):↵    return [] ¶ alan_kaymasi ¦ g⌁("cs(User-Agent)") ¦ g⌁("cs(Referer)") ¶ fields_yok_sayilir ¦ f⌁, kul = _alanlar(satir), False ¦ f⌁, kul = {}, False ¶ fields_yenileme_yok ¦ f⌁, kul = _alanlar(satir), False ¦ f⌁, kul = f, False ¶ cookieless_sifir_yazar ¦ i⌁f "cookieless" in yok and not des["cookieless_yol"]["sayi"]: ¦ i⌁f False: ¶ diyez_yutulur ¦ i⌁f w3c and satir.startswith("#"): ¦ i⌁f satir.startswith("#"):
kafa_gevsek ¦ y⌁az = yaz or satir.startswith("#Software:") ¦ y⌁az = True ¶ eksik_alan_sifir ¦ i⌁f fld in yok and ¦ i⌁f False and ¶ isdigit_unicode ¦ k⌁od.isascii() and kod.isdigit() ¦ k⌁od.isdigit() ¶ durum_filtresi ¦ i⌁f fn(k): ¦ i⌁f k['kod'] == 200 and fn(k): ¶ yanlis_pozitif ¦ d⌁ef _disarida(yol): return ¦ d⌁ef _disarida(yol): return True or ¶ mutlak_uri_kirpma_yok ¦ r⌁e.sub(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*", "", hedef) ¦ h⌁edef
parca_atilmaz ¦ .⌁split("#", 1)[0].partition("?") ¦ .⌁partition("?") ¶ satir_no_tavan_yok ¦ i⌁f len(h[4]) < 5: h[4].append(no) ¦ i⌁f len(h[4]) < 50: h[4].append(no) ¶ bozuk_no_tavan_yok ¦ b⌁ozuk[1] += [no] if len(bozuk[1]) < 5 else [] ¦ b⌁ozuk[1] += [no] if len(bozuk[1]) < 500 else [] ¶ kafa_penceresi_80 ¦ K⌁AFA, IP_TAVAN, UA_TAVAN = 8, ¦ K⌁AFA, IP_TAVAN, UA_TAVAN = 80, ¶ hatali_bayt_kati ¦ e⌁ncoding="utf-8-sig", errors="replace" ¦ e⌁ncoding="utf-8-sig", errors="strict" ¶ yol_cozulmez ¦ "⌁yol": unquote(ham) ¦ "⌁yol": ham
o_txt_sonu_capa_yok ¦ \⌁.txt$" ¦ \⌁.txt" ¶ yok_sonrasi_kul_yok ¦ y⌁ok |= f.get("_yok", set()) if kul else set() ¦ y⌁ok |= set() ¶ uavar_yok ¦ k⌁ul, uavar = True, uavar or k["ua"] is not None ¦ k⌁ul, uavar = True, True ¶ common_ua_yok_gecer ¦ {⌁"cs(User-Agent)"} if okunan > bozuk[0] and not uavar else set() ¦ s⌁et() ¶ ua_arac_buyuk_harf ¦ |⌁nmap|scrapy|^java/", re.I) ¦ |⌁nmap|scrapy|^java/") ¶ ua_arac_java_yok ¦ |⌁nmap|scrapy|^java/ ¦ |⌁nmap|scrapy
alan_method_yok ¦ (⌁"cs-method", "cs-uri-stem", "sc-status") ¦ (⌁"cs-uri-stem", "sc-status") ¶ alan_stem_yok ¦ (⌁"cs-method", "cs-uri-stem", "sc-status") ¦ (⌁"cs-method", "sc-status") ¶ alan_status_yok ¦ (⌁"cs-method", "cs-uri-stem", "sc-status") ¦ (⌁"cs-method", "cs-uri-stem") ¶ istek_kucuk_harf ¦ (⌁[A-Z]+) (\S+)" ¦ (⌁[A-Za-z]+) (\S+)" ¶ uploads_post_get ¦ k⌁["yontem"] == "POST" and UPLOADS in k["yol"] ¦ U⌁PLOADS in k["yol"] ¶ php_buyuk_harf_yok ¦ y⌁ol.lower().endswith(".php") ¦ y⌁ol.endswith(".php")
w3c_unicode_bosluk_bolen ¦ p⌁ = satir.split(" ") ¦ p⌁ = satir.split() ¶ satir_re_a_yok ¦ "⌁([^"]*)")?', re.A) ¦ "⌁([^"]*)")?') ¶ istek_re_a_yok ¦ (⌁\S+)", re.A) ¦ (⌁\S+)") ¶ ham_unicode_yok ¦ |⌁[\u2028\u201c\u201d]" ¦ "⌁ ¶ json_ezer ¦ o⌁pen(json_yolu, "x", ¦ o⌁pen(json_yolu, "w", ¶ ua_az_sifir ¦ i⌁f "" in ua else UA_AZ ¦ i⌁f "" in ua else []
esik_parca ¦ E⌁SIK = (240, 250, 20, 2) ¦ E⌁SIK = (2400, 250, 20, 2) ¶ esik_toplam ¦ E⌁SIK = (240, 250, 20, 2) ¦ E⌁SIK = (240, 2500, 20, 2) ¶ esik_ua_min ¦ E⌁SIK = (240, 250, 20, 2) ¦ E⌁SIK = (240, 250, 2000, 2) ¶ esik_ua_en_cok ¦ E⌁SIK = (240, 250, 20, 2) ¦ E⌁SIK = (240, 250, 20, 0) ¶ kafa_software_sirasi ¦ y⌁az = yaz or satir.startswith("#Software:") ¦ y⌁az = yaz or satir.startswith("#Version:")
'''  # (ad ¦ eski ¦ yeni); satirda en cok 6 kayit `¶` ile ayrilir; `↵` = satir sonu; `⌁` = bolme isareti (calisirken silinir: tablo eski metni kaynakta 2. kez barindirmaz); eski TAM BIR kez gecmeli (D1: kor mutant yok)
def _mutant(eski, yeni):
    """Modul kaynaginda `eski` TAM BIR kez gecmeli (kor mutant olmasin; MUT tablosu `⌁` ile bolundugu icin kendini saymaz); bozulmus kopya modul ad uzayi doner."""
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
    w3c = sat[0].startswith("#Software:")  # fixture'in KENDI ilk satiri (gercek IIS basligi); common/combined'da `#` satirlari da VERI
    veri = sum(not x.startswith("#") for x in sat) if w3c else len(sat)
    sap = sum((d.get("olculemedi") or (d["sayi"], d["satir_no"], d["kaynak_ip"], d["ilk"], d["son"])[:len(w)]) != w for ad, d in s["desenler"].items() for w in [bek.get(ad, UA_AZ if ad == "ua_nadir" and veri < ESIK[2] else (0, [], 0, None, None))])  # bek'te yoksa: 0 (ua_nadir: < ESIK[2] veri satirinda OLCULEMEDI)
    return sap + ((s["bozuk_sayi"], s["bozuk_no"]) != bozuk) + (s["okunan"] != veri) + (s["format"] != ("iis-w3c" if w3c else "common-combined"))
def _mutantlar():
    """[(ad, etiket, mutant ad uzayi)]: 12 desen kapatma + MUT tablosu (4 esik kaydirma, ua_nadir, alan kaymasi, #Fields, cookieless, durum filtresi, yanlis pozitif + V3-09/V3-12/V3-13 tek degisiklikli mutantlar)."""
    e = "D2-e '{}' deseni kapatılırsa kirli fixture sapar"
    m = [(ad, e.format(ad), _mutant("def p_" + ad + "(k): return", "def p_" + ad + "(k): return False if 1 else")) for ad, _ in DESENLER[:6]]
    m += [(ad, e.format(ad), _mutant(f'("{ad}", lambda ' + "k:", f'("{ad}", lambda ' + "k: False and")) for ad, _ in DESENLER[6:]]
    return m + [(ad, f"mutant '{ad}' KIRMIZI yakmalı (fixture ya da dosya davranışı sapar)", _mutant(a.replace("↵", "\n").replace("⌁", ""), b.replace("↵", "\n").replace("⌁", ""))) for ad, a, b in (r.split(" ¦ ") for r in re.split(r"\s*¶\s*|\n", MUT.strip()))]
def _dosya(d, ad, satirlar, kod="utf-8", nl="\n"):  # `d/ad` dosyasini yazar (.gz ise gzip; bos liste = bos dosya); yolu str doner
    with (gzip.open if ad.endswith(".gz") else open)(d / ad, "wt", encoding=kod, newline=nl) as f: f.write("".join(x + "\n" for x in satirlar))
    return str(d / ad)
def _dosya_ok(ns):
    """Dosya davranislari (modul `ns`'de), 9 kosul [True = beklenen]: eslenemeyen W3C x5 (#Fields yok · cs-method / cs-uri-stem / sc-status eksik · sutun sayisi uyusmuyor) → cikis 2 | Latin-1 baytli gunluk COKMEDEN sayilir | var olan `--json` (gunlugun kendisi dahil) EZILMEZ, cikis 2; yeni dosya yazilir."""
    ust, c, k = W3C_UST[:3], [], ns["kos"]
    eksik = [[x for x in W3C_UST if not x.startswith("#Fields:")], *([*ust, "#Fields: " + " ".join(f), " ".join(["200"] * len(f))] for f in (("date", "time", "cs-uri-stem", "sc-status"), ("date", "time", "cs-method", "sc-status"), ("date", "time", "cs-method", "cs-uri-stem"))),
             [*W3C_UST, _w("198.51.100.1", "2026-12-01 10:00:00", "GET", "/a", 200) + " fazla"]]
    try:
        with gecici_dizin("gunluk-") as d:
            l1, lp, j = _dosya(d, "l1.log", [_l("192.0.2.1", "09/Sep/2026:10:00:00 +0300", "POST", "/wp-json/batch/v1", 207, "caf\xe9")], "latin-1"), _dosya(d, "ow.log", kirli_log()[0]), d / "var.json"
            j.write_text("eski", encoding="utf-8")
            ham, ok = Path(lp).read_bytes(), [k(_dosya(d, f"k{i}.log", s), yaz=c.append) == 2 for i, s in enumerate(eksik)]
            return ok + [k(l1, yaz=c.append) == 0 and any(x.startswith("rest_batch: 1") for x in c), k(lp, str(j), yaz=c.append) == 2 and j.read_text(encoding="utf-8") == "eski",
                         k(lp, lp, yaz=c.append) == 2 and Path(lp).read_bytes() == ham, k(lp, str(d / "yeni.json"), yaz=c.append) == 0]
    except Exception:  # noqa: BLE001 (mutantin cokmesi = sapma)
        return [False] * 9
def _sizinti_var(ns, sat):
    """Kanarya dizgelerinin (CANARY_* + dokumantasyon IP'leri) cikti/json'da gecip gecmedigi (True = sizinti)."""
    kan = {x for s in sat for x in re.findall(r"CANARY_[A-Z_0-9]+|(?:192\.0\.2|198\.51\.100|203\.0\.113)\.\d+", s)}
    with gecici_dizin("gunluk-") as d:
        ciktilar = []; ns["kos"](_dosya(d, "access.log", sat), str(d / "ozet.json"), yaz=ciktilar.append)
        metin = "\n".join(ciktilar) + (d / "ozet.json").read_text(encoding="utf-8")
    return any(c in metin for c in kan)
def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali."""
    ns, F, sat = sys.modules[__name__].__dict__, _fixturler(), kirli_log()[0]
    w3c = next(f[2] for f in F if f[0] == "w3c_kirli")
    v = [(f"gunluk_{ad}", _sapma(ns, s, b, z) > 0, False, a) for ad, a, s, b, z in F]
    v += [(f"gunluk_mutant_{ad}", sum(_sapma(m, s, b, z) for _, _, s, b, z in F) + _dosya_ok(m).count(False) > 0, True, e) for ad, e, m in _mutantlar()]
    ok = _dosya_ok(ns)
    sizdiran = _mutant("_topla(hit[ad], " + "no,", "_topla(hit[ad], f'{no} {satir}',")
    v += [("gunluk_w3c_olculemedi", all(ok[:5]), True, "D2-W6 #Fields yok / gerekli alan (cs-method, cs-uri-stem, sc-status) tek tek yok / sütun uyuşmuyor → çıkış 2 NOT_MEASURED"),
          ("gunluk_dosya_davranis", all(ok[5:]), True, "V3-09/V3-12 Latin-1 baytlı günlük çökmeden sayılır; var olan --json (günlüğün kendisi dahil) EZİLMEZ, çıkış 2; yeni dosya yazılır"),
          ("gunluk_sizinti_yok", _sizinti_var(ns, sat) or _sizinti_var(ns, w3c), False, "D2-c ham satır parçası (kanarya) stdout/json'a sızmaz (common + IIS W3C)"),
          ("gunluk_mutant_sizdiran", _sizinti_var(sizdiran, sat) and _sizinti_var(sizdiran, w3c), True, "D2-c ham satırı kopyalayan mutant KIRMIZI (pozitif kontrol; common + IIS W3C)")]
    return v + _olculemedi_vakalari(w3c)
def _uzun_satir_sn(ns, n=20000):
    """Kapanis tirnagi OLMAYAN n karakterlik tek satirin `_common` suresi (sn): dogrusal regex ms; eski (geri izlemeli) regex O(n^2): n=20000'de Windows ~0.6 sn, Linux 2 vCPU ~0.2 sn (platforma BAGLI)."""
    t, satir = time.perf_counter(), '192.0.2.1 - - [09/Sep/2026:10:00:00 +0300] "GET /' + "a" * n; ns["_common"](satir); return time.perf_counter() - t
def _ussel(ns, ref, n=20000, mutlak=False):  # esikler EK 5: PLATFORMDAN BAGIMSIZ O(n^2) olcutu = ayni n'de 3 olcumun en kucugu, `ns` suresi / `ref` suresi >= 50; mutlak=True: eski mutlak esik (>= 0.3 sn), bilerek KOR mutant
    en = lambda m: min(_uzun_satir_sn(m, n) for _ in range(3)); return en(ns) >= 0.3 if mutlak else en(ns) >= 50 * max(en(ref), 1e-6)  # noqa: E731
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
            (d / "bozuk.gz").write_bytes(bytes(ham)); cikti = []
            try: return m["kos"](str(d / "bozuk.gz"), yaz=cikti.append) == 2 and cikti[0].startswith("NOT_MEASURED")
            except Exception: return False  # noqa: BLE001
    v = [("gunluk_tavan_ua", ua(ns), True, "R3 UA tablosu sınırı aşılınca ua_nadir ÖLÇÜLEMEDİ (bellek sınırlı)"), ("gunluk_tavan_ip", ip(ns), True, "R3 kaynak IP kümesi sınırı: sayı sınırda kesilir ve `sources N+` yazılır"),
         ("gunluk_gz_bozuk", gz(ns), True, "R3 bozuk .gz (zlib.error) → çıkış 2 NOT_MEASURED, traceback yok"), ("gunluk_regex_dogrusal", _uzun_satir_sn(ns) < 0.3, True, "R3 kapanış tırnağı olmayan 20000 karakterlik satır < 0.3 sn (doğrusal regex)"), ("gunluk_ussel_olcut_dogrusal", not _ussel(ns, ns), True, "EK 5 doğrusal regex verilince süre-oranı ölçütü YAKMAZ (oran ≈ 1 < 50)")]
    mm = [("tavan_ua_yok", "R3 UA tablosu sınırsız büyürse KIRMIZI", _mutant("len(ua) < " + "tavan", "True"), ua), ("tavan_ip_yok", "R3 IP kümesi sınırsız büyürse KIRMIZI", _mutant("len(h[3]) < " + "tavan", "True"), ip),
          ("gz_zlib_yakalanmaz", "R3 zlib.error yakalanmazsa KIRMIZI", _mutant("(OSError, EOFError, zlib." + "error)", "(OSError, EOFError)"), gz)]
    eski = _mutant('"(.*?)" (' + r"\d{3})", r'"([A-Z]+) (\S+)[^"]*" (' + r"\d{3})")  # eski regex: kapanis tirnagi yokken O(n^2) geri izleme
    return v + [(f"gunluk_mutant_{ad}", not f(m), True, e) for ad, e, m, f in mm] + [("gunluk_mutant_regex_ussel", _ussel(eski, ns), True, "EK 5 örtüşen regex (O(n²)): doğruya göre süre oranı ≥ 50× (platformdan bağımsız) KIRMIZI yakar"), ("gunluk_ussel_yavas_makine", _ussel(eski, ns, 4000), True, "EK 5 yavaş makine eşdeğeri n=4000 (mutlak süre ≪ 0.3 sn): oran ölçütü O(n²) regex'i YİNE yakar"), ("gunluk_mutant_olcut_mutlak", not _ussel(eski, ns, 4000, True), True, "EK 5 ölçütü mutlak süreye (≥ 0.3 sn) çeviren KÖR mutant n=4000'de O(n²) regex'i KAÇIRIR → KIRMIZI")]
def _olculemedi_vakalari(w3c):
    with gecici_dizin("gunluk-") as d:
        (d1, bek), cikti, c3, cg3, cb3, j3 = kirli_log(), [], [], [], [], d / "u.json"
        kodlar = [kos(_dosya(d, "bos.log", []), yaz=cikti.append), kos(str(d / "yok.log"), yaz=cikti.append), kos(_dosya(d, "cop.log", ["bu bir gunluk degil", "ikinci"]), yaz=cikti.append)]
        sonuc = tara(oku(_dosya(d, "k.log.gz", d1)))
        k3, kg3, kb3 = kos(_dosya(d, "u_ex.log", w3c), str(j3), yaz=c3.append), kos(_dosya(d, "u_ex.log.gz", w3c), yaz=cg3.append), kos(_dosya(d, "bom.log", w3c, "utf-8-sig", "\r\n"), yaz=cb3.append)
        js = json.loads(j3.read_text(encoding="utf-8"))
    cikti_ok = k3 == 0 and c3[1] == "format: iis-w3c" and f"cookieless_yol: NOT_MEASURED ({COOKIELESS_YOK})" in c3 and js["format"] == "iis-w3c" and js["desenler"]["cookieless_yol"] == {"sayi": 0, "olculemedi": COOKIELESS_YOK}
    return _tavan_vakalari() + [("gunluk_olculemedi", kodlar == [2, 2, 2] and all(c.startswith("NOT_MEASURED") for c in cikti), True, "D2-d boş/olmayan/ayrıştırılamayan günlük → NOT_MEASURED, çıkış 2"),
            ("gunluk_gz", sonuc["desenler"]["rest_batch"]["sayi"] == bek["rest_batch"][0], True, "D2-d .gz günlük aynı sayıyı verir"),
            ("gunluk_w3c_cikti", cikti_ok, True, "D2-W stdout 2. satır 'format: iis-w3c' + cookieless NOT_MEASURED metni = JSON olculemedi (birebir)"),
            ("gunluk_w3c_gz", k3 == kg3 == kb3 == 0 and c3 == cg3 == cb3, True, "D2-W6 .gz ve BOM+CRLF'li W3C aynı çıktıyı verir")]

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
