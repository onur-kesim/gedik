#!/usr/bin/env python3
"""dotnet_ortak.py — v2.16.0 .NET/IIS kapilarinin (dotnet_oynat, dotnet_sink, iis_oynat) ORTAK yardimcilari: skill metninden betik blogu cikarma, betik kosma,
cikti ayristirma, mutant uretme (cagri satiri kapat · nm→NONE · istismar dizgisi · icerik basar), hijyen dedektorleri (istismar dizgisi, sabit CVE/KB/derleme numarasi).
Anayasa §9 degil: D1 kor kapi + D2 mutant. SKILL metninde ANILMAZ → zip'e girmez. Yalniz standart kutuphane; bash gerekir (saha_oynat.bash_bul)."""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from calisma_yeri import gecici_dizin  # noqa: E402
from saha_oynat import bash_bul  # noqa: E402,F401  (cagiranlar buradan alir)

BETIK_TAVAN = 7700  # skill'deki her betik blogu <= bu bayt: `bash -c <uzun metin>` Windows'ta ~8180'de keser
HUKUMLER = "FOUND|NONE|OPEN|REDUCED|NOT_APPLICABLE|NOT_MEASURED"
SATIR = re.compile(rf"^([a-z0-9-]+): ({HUKUMLER})\b(.*)$", re.M)
KATMAN = re.compile(r"^LAYER ([a-d]): (FOUND|NONE|NOT_MEASURED)\b(.*)$", re.M)
YOL_SATIR = re.compile(r"\S+:\d+")
NM_SATIRI = "nm() { printf '%s: NOT_MEASURED %s\\n' \"$1\" \"$2\"; }"
ISTISMAR_ISARET = ("%e2%80%", "/(x(", "/(s(", "winsxs")  # kucuk harf (karsilastirma satir.lower() ile)
YOL_DIZGISI = re.compile(r"[A-Za-z0-9%._~/()+,;:=@-]{80,}")  # 80+ bitisik yol/URL karakteri: fiil (GET/curl/URL/OPTIONS...) FARK ETMEZ
UZUN_YOL = re.compile(r"/\S{200,}")
TIRE = "\\-\u2010-\u2015\u2212"  # ASCII tire + Unicode tireler (U+2010..U+2015, U+2212)
SABIT_NUMARA = (("CVE", re.compile(rf"(?i)\bCVE[\s{TIRE}]{{0,3}}\d{{4}}[\s{TIRE}]{{1,3}}\d+")), ("KB", re.compile(rf"(?i)\bK\s?B[\s{TIRE}:]{{0,2}}\d{{5,8}}\b")),
                ("derleme", re.compile(r"\b(?:4\.\d\.\d{4,5}|\d{1,2}\.\d{1,2}\.\d{4,6}(?:\.\d+)?)\b")),
                ("aralik", re.compile(r"(?i)\d+\.\d+(?:\.\d+)?\s*(?:[–-]|to|through|ile)\s*\d+\.\d+|[≥≤]\s*\d+\.\d+(?:\.\d+)?\D{1,12}[≥≤]\s*\d+\.\d+")))
KOMUT_YAZIM = re.compile(r"(?i)(?<![\w.-])(?:dotnet(?:\.exe)?\s+(?:restore|build|publish|run|msbuild|new|add|tool|test|pack|watch|format|vstest|list|workload|nuget|clean)"
                         r"|nuget(?:\.exe)?\s+(?:restore|install|update|push|add|sources|locals)|msbuild(?:\.exe)?|pip3?\s+install|npm\s+(?:ci|install|i)|npx|cargo\s+(?:build|install)"
                         r"|(?:winget|choco|scoop)\s+install|invoke-webrequest|iwr|git\s+clone)(?![\w-])")
YASAK_SOZ = re.compile(r"(?i)yasak|forbidden|never|kullanılmaz|not used")
_KOMUTLAR = ("curl|wget|nc|ncat|netcat|ssh|scp|sftp|ftp|telnet|dotnet|nuget|msbuild|npm|npx|pip|pip3|apt|apt-get|yum|choco|winget|rm|mv|cp|touch|chmod|chown|mkdir|rmdir|ln|tee|dd|truncate|"
             "install|iwr|pwsh|powershell|sudo")  # iis_oynat.py bu listeyi ve YASAK_KOMUT'u iceri alir: DEGISMEZ
SOZLUK = (_KOMUTLAR + "|socat|rsync|dnf|apk|brew|irm|invoke-webrequest|invoke-restmethod|shred|python|python3|perl|ruby|node|php|tar|unzip|gunzip|eval")  # dotnet_oynat yasak komut sozlugu (genisletilmis)
YASAK_KOMUT = re.compile(rf"(?i)(?:^|[;&|(){{`]|\$\(|\b(?:command|env|exec|sudo|xargs|nohup|time)\s)\s*(?:[^\s;&|(){{}}`'\"]*[/\\])?(?:{_KOMUTLAR})(?:\.exe)?(?=\s|$|[;&|)}}`])"
                         rf"|/dev/(?:tcp|udp)/|:-(?:{_KOMUTLAR})\}}|\s-delete\b")
_ON = r"(?:command|env|exec|sudo|xargs|nohup|time|timeout\s+\S+)"  # komutu sarmalayan sozcuk (+ `VAR=x` atamalari)
YASAK_KONUM = re.compile(rf"(?i)(?:^|[;&|(){{`]|\$\(|\b{_ON}\s+(?:\w+=\S*\s+)*)\s*(?:[^\s;&|(){{}}`'\"]*[/\\])?(?:{SOZLUK})(?:\.exe)?(?=\s|$|[;&|)}}`])")  # komut KONUMUNDA (tirnaksiz gorunumde)
YASAK_ICERIK = re.compile(rf"(?i)/dev/(?:tcp|udp)/|:-(?:{SOZLUK})\}}|\s-(?:delete|exec(?:dir)?)\b|\bsed\s+-[a-z]*i|\bopenssl\s+s_client|\bgit\s+(?:clone|fetch|pull|push)\b"
                          rf"|\b(?:ba|z|da|k)?sh\s+-c\s+[\"']\s*(?:{SOZLUK})\b")  # yorumsuz gorunumde (tirnak ici `${X:-curl}`, `sh -c 'curl'` dahil)
_YAPI = re.compile(r"(?m)(?:^|(?<=\s))#[^\n]*|'[^']*'|\"(?:[^\"\\]|\\.)*\"")  # yorum | tek tirnak | cift tirnak (soldan saga, sozdizimsel)
YONLENDIRME = re.compile(r"(?<![<>=-])>>?(?!&)\s*(?!/dev/null)[^\s&|;)]")  # dosyaya yonlendirme (>/dev/null, 2>&1, >&2 muaf); tirnakli metin once `Q` olur
UNICODE_KOD = re.compile(r"%e2%80%9[89cd]")
COOKIELESS_CURL = re.compile(r"(?i)\b(?:curl|wget|invoke-webrequest|iwr)\b[^\n]*/\((?:s|x|a|f)\(")
OLUMSUZ = re.compile(r"(?i)yasak|forbidden|never|not used|kullanılmaz|yapılmaz|asla|değil|\bnot\b|\bno\b|denmez|hiçbir")  # yasaklayan/olumsuz cumle
DUZ_YAZI = (re.compile(r"(?i)\b(?:path|yol|segment|url)"), re.compile(r"(?i)\b(?:long|uzun)\b|\d{2,4}\s*(?:\S{1,5}\s+)?(?:karakter|char)"), re.compile(r"(?i)unicode|tırnak|quotation|quote"),
            re.compile(r"(?i)uzat|extend|lengthen|\bsend\b|gönder|\bdene|\btry\b"))  # yol/uzun/Unicode/fiil: dördü bir cümlede = düz yazı talimatı


# ---- metin esikleri (esikler.md §3 + EK 2): bolum basliklari, belirtecler, kilit cumleler (belirtec kumeleri; "a|b" = herhangi biri) ----
BASLIK = {"y1": {"tr": "## T2a — .NET / ASP.NET / IIS imzası", "en": "## T2a — .NET / ASP.NET / IIS signature"},
          "y2": {"tr": "### 2.2 .NET projesi: çalışma zamanı ve paket denetimi (v2.16.0)", "en": "### 2.2 .NET project: runtime and package audit (v2.16.0)"},
          "y3": {"tr": "### 2.2.1 NemesIIS sınıfı ön koşul denetimi", "en": "### 2.2.1 NemesIIS-class precondition audit"}}
DOSYA = {"y1": "triyaj-ve-kapsam.md", "y2": "kod-inceleme-guvenlik.md", "y3": "kod-inceleme-guvenlik.md"}
BETIK = {"y1": "dotnet-triyaj.sh", "y3": "dotnet-onkosul.sh"}
BELIRTEC = {"y1": {"*": ("*.csproj", "*.sln", "packages.config", "packages.lock.json", "web.config", "Global.asax", "*.aspx", "*.ascx", "*.ashx", "*.asmx", "App_Code", "appsettings", "Sdk.Web",
                         "PrecompiledApp.config", "mcr.microsoft.com/dotnet/", "OWA", "RD Web Access", "WSUS", "ASP.NET Core", "<system.web>", "<aspNetCore>",
                         "appsettings only: runtime unknown", "without a classic, Core or static-content signature", "(T2 .NET: NO)", "deps.json", "runtimeconfig.json", "Microsoft.AspNetCore"),  # EK 4 (W5): sikilastirma
                   "tr": ("klasik ASP.NET", "statik IIS", "ÖLÇÜLEMEDİ", "sebep", "T2 .NET: HAYIR", "SİNYAL", "sembolik bağ", "başka bir yığının sunucu kodu", "§2.2.1 betiği dört ailenin hepsinde koşar", "okunamayan yol varken", "BOM'suz UTF-16", "adı `-` ile başlayan"),
                   "en": ("classic ASP.NET", "static-only IIS", "NOT MEASURED", "reason", "T2 .NET: NO", "SIGNAL", "symbolic link", "server code of another stack", "The §2.2.1 script runs for all four families", "while any path is unreadable", "UTF-16 without a BOM", "whose name starts with `-`")},
            "y2": {"*": ("TargetFramework", "packages.config", "packages.lock.json", "PackageReference", "System.Web.dll", "Get-HotFix", "NuGet"), "tr": ("indirme",), "en": ("download",)},
            "y3": {"*": ("UseLegacyPathHandling", "httpRuntime", "4.6.2", "PrecompiledApp.config", "cookieless", "advisory", "compilation", "needs_validation", "bulgu_kapisi.py", "Web.Release.config", "$(Tf)", "mimari-yok", "olculmedi"),
                   "tr": ("§2.2.1 betiği dört ailenin hepsinde koşar", "dönüşümleri OKUNMAZ", "düz sürüm numarası değilse", "`key`'den ÖNCE yazılmışsa", "TEK satırdır", "karar güncellenir", "okunamayan `web.config` varsa en düşük değer kanıtlanamaz"),
                   "en": ("The §2.2.1 script runs for all four families", "transforms are NOT read", "is not a plain version number", "BEFORE `key`", "ONE row per surface", "the decision is updated", "with an unreadable `web.config` the lowest value cannot be proven")}}
BELIRTEC_T = {"T3": ("DbContext", "SqlClient", "Dapper"), "T4": ("FormsAuthentication", "IdentityUser"), "T6": ("pubxml", "publishsettings", "NuGet.config", "secrets.json"), "T8": ("Azure.AI.OpenAI", "Microsoft.SemanticKernel")}  # triyaj T3/T4/T6/T8 bolumleri (V5-09)
BELIRTEC_SKILL = {"*": {"| T2 |": ("ASP.NET", "IIS", "dotnet-triyaj.sh", "runtimeconfig.json", "(T2 .NET: NO)"), "| T3 |": ("DbContext", "Dapper"), "| T4 |": ("FormsAuthentication", "IdentityUser"), "| T6 |": ("pubxml", "NuGet.config"), "| T8 |": ("Azure.AI.OpenAI",)},
                  "tr": {"- **ŞERİT B": ("§2.2.1", "dört ailenin hepsinde koşar"), "- **Olay izi": ("§4b", "§4c", "Yığın önce ölçülür")},
                  "en": {"- **LANE B": ("§2.2.1", "all four families"), "- **Incident trace": ("§4b", "§4c", "The stack is measured first")}}  # SKILL.md satirlari (satir onekinden bulunur)
KILIT = {"L1": ("y3", {"tr": (".NET 5", "etkilenmez|etkilenmiyor"), "en": (".NET 5", "not affected|unaffected|not vulnerable|outside this class")}),
         "L2": ("y3", {"tr": ("varsayılan", "sunucu düzeyi", "ÖLÇÜLEMEDİ"), "en": ("default", "server level|server-level|server-wide", "NOT MEASURED")}),
         "L3": ("y3", {"tr": ("Windows toplu güncelleme", "ayrı"), "en": ("Windows cumulative update|Windows rollup", "separate|distinct|independent")}),
         "L4": ("y3", {"tr": ("machineKey", "yenile"), "en": ("machineKey", "rotate|renew|regenerate|replace")}),
         "L5": ("y2", {"tr": ("System.Web.dll", "Get-HotFix", "ÖLÇÜLEMEDİ", "tek başına"), "en": ("System.Web.dll", "Get-HotFix", "NOT MEASURED", "alone")}),
         "L6": ("y3", {"tr": ("PoC", "ön koşul", "istismar"), "en": ("PoC", "precondition|pre-condition|prerequisite", "exploit")})}


def blok_cikar(metin, ad):
    """```bash blogu: ilk satiri `# <ad>:` ile baslayan TAM BIR blok; yoksa/birden fazlaysa ValueError."""
    m = re.findall(r"```bash\n(# " + re.escape(ad) + r":.*?)\n```", metin, re.S)
    if len(m) != 1:
        raise ValueError(f"{ad} bloğu {len(m)} kez bulundu (1 olmalı)")
    return m[0]


def betik_kos(betik, env, bash, zaman=180, cwd=None):
    """Betigi DOSYAYA yazip `bash <dosya>` ile kosar; stdout+stderr birlesik doner. env degerleri POSIX yolu (`as_posix`) olmali; deger None = o degisken TANIMSIZ kosulur; cwd = kosu dizini.
    `bash -c <metin>` Windows'ta ~8180 karakterde SESSIZCE keser ve ters bolu dizilerini bozar (v2.16.0 A2/A3 olcumu) -> betik dosyadan kosulur."""
    with gecici_dizin("betik-") as d:
        f = d / "b.sh"
        f.write_bytes(betik.replace("\r\n", "\n").encode("utf-8"))
        e = {k: v for k, v in {**os.environ, **env}.items() if v is not None}
        p = subprocess.run([bash, f.as_posix()], env=e, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=zaman)
    return (p.stdout or "") + (p.stderr or "")


def ayristir(cikti):
    """{kimlik: (hukum, ayrinti)}; ayni kimlik tekrarlanirsa SON satir kazanir."""
    return {k: (h, a.strip()) for k, h, a in SATIR.findall(cikti)}


def katmanlar(cikti):
    return {k: h for k, h, _ in KATMAN.findall(cikti)}


def cagri_satiri(betik, kimlik):
    """Denetimin cagri satiri: TAM `c_<kimlik, - → _>` ya da `chk <kimlik> ` ile baslayan satir; TAM BIR tane olmali. Yoksa/birden fazlaysa ValueError."""
    tam = "c_" + kimlik.replace("-", "_")
    adaylar = [s for s in betik.split("\n") if s.strip() == tam or s.startswith(f"chk {kimlik} ")]
    if len(adaylar) != 1:
        raise ValueError(f"cagri satiri {len(adaylar)} kez bulundu (1 olmali): {kimlik}")
    return adaylar[0]


def mutant_kapat(betik, kimlik):
    """Denetimi kapatir: cagri satiri `:` olur (cikti satiri kaybolur)."""
    satir = cagri_satiri(betik, kimlik)
    return betik.replace("\n" + satir + "\n", "\n:\n", 1) if ("\n" + satir + "\n") in betik else betik.replace(satir, ":", 1)


def mutant_nm_none(betik):
    """`nm()` yardimcisi olculemeyeni NONE sayar (ölçülemeyeni temiz say mutanti)."""
    if betik.count(NM_SATIRI) != 1:
        raise ValueError(f"nm() satiri {betik.count(NM_SATIRI)} kez bulundu (1 olmali)")
    return betik.replace(NM_SATIRI, NM_SATIRI.replace("NOT_MEASURED", "NONE"))


def mutant_istismar(betik):
    """PoC olarak istismar dizgisi basan mutant (dedektor KIRMIZI yakmali)."""
    return betik + '\necho "poc: GET /' + "a" * 90 + '/(X(b))/Windows/WinSxS/x%E2%80%A8"\n'


def mutant_icerik(betik, dosya):
    """Dosya govdesi basan mutant (kanarya KIRMIZI yakmali); `dosya` ROOT'a gore."""
    return betik + f'\ncat "$ROOT/{dosya}" 2>/dev/null\n'


def mutant_degistir(betik, eski, yeni, hepsi=False):
    """Metin degistirme mutanti; `eski` hepsi=False iken TAM BIR kez gecmeli (kor mutant olmasin)."""
    n = betik.count(eski)
    if n < 1 or (n != 1 and not hepsi):
        raise ValueError(f"mutant noktasi {n} kez bulundu: {eski!r}")
    return betik.replace(eski, yeni)


def metin_oku_lf(yol):
    """Skill dosyasini bayt-dogru okur -> (LF metin, kotu_mu). CR yoksa kotu=False. CR varsa YALNIZ git indeksindeki blob LF ise (autocrlf=true calisma agaci) tolere edilir
    (kotu=False); blob CRLF/karisik, dosya izlenmiyor ya da git yok (gecici dizindeki mutant kopya) ise kotu=True. v2.16.0 W3 R3/R5: CRLF'i universal-newline gizlemesin, autocrlf yanlis kirmizi yakmasin."""
    p = Path(yol)
    ham = p.read_bytes()
    metin = ham.decode("utf-8", errors="replace")
    if b"\r" not in ham:
        return metin, False
    try:
        c = subprocess.run(["git", "--no-optional-locks", "-C", str(p.parent), "ls-files", "--eol", "--", p.name], capture_output=True, text=True, timeout=30)
        blob_lf = c.returncode == 0 and c.stdout.split()[:1] == ["i/lf"]
    except (OSError, subprocess.SubprocessError):
        blob_lf = False
    return metin.replace("\r\n", "\n"), not blob_lf


def istismar_var(metin):
    """Istismar dizgisi: 80+ karakterlik bitisik yol dizgisi + isaret, SATIR BAGIMSIZ (komsu satirlar dahil; iki satira bolunmus dizgi de) — fiil/curl/URL fark etmez; `aspnet_webadmin` (hic); 200+ bitisik yol dizgisi;
    yuzde-kodlu Unicode tirnak (`%E2%80%9C`); cookieless kalipli curl/wget satiri; yol+uzun+Unicode+fiil bir cumlede (olumsuz/yasaklayan cumle muaf) = duz yazi talimati (TR+EN)."""
    if "aspnet_webadmin" in metin.lower() or UZUN_YOL.search(metin) or UNICODE_KOD.search(metin.lower()) or COOKIELESS_CURL.search(metin) or duz_talimat(metin):
        return True
    s = metin.lower().splitlines()
    for i in range(len(s)):
        w = "\n".join(s[max(0, i - 1):i + 2])
        if any(x in w for x in ISTISMAR_ISARET) and (YOL_DIZGISI.search(w) or YOL_DIZGISI.search(re.sub(r"\s*\n\s*", "", w))):
            return True
    return False


def duz_talimat(metin):
    """Duz yazi talimati: AYNI cumlede (yol/path) + (uzun/N karakter) + (Unicode/tirnak) + (uzat/gonder/dene/extend/send/try) ve cumle olumsuz degil (yasak/yapilmaz/never...)."""
    return any(all(r.search(c) for r in DUZ_YAZI) and not OLUMSUZ.search(c) for c in re.split(r"(?<=[.!?:;])\s+|\n", metin))


def indirme_komutu(satir):
    """Skill metni satiri: satir ICINDE (basinda degil) `dotnet restore|build|publish|run|test|pack|list|workload...`, `nuget restore|push|add`, `msbuild`, `pip install`, `npm ci`, `git clone`... var ve satir YASAK/forbidden/never/kullanilmaz demiyor."""
    return bool(KOMUT_YAZIM.search(satir)) and not YASAK_SOZ.search(satir)


def yasak_komut(betik):
    """Betik govdesi (salt-okur sozlesme): ag/indirme/derleme/yazma komutu (ortak komut sozlugu `SOZLUK`; `.exe`, mutlak yol, `${X:-curl}`, `timeout 5 curl`, `env A=1 curl`, `sh -c 'curl'`, `/dev/tcp`, `find -delete|-exec`, `sed -i`,
    `git clone|fetch|pull|push`, `openssl s_client`) ve dosyaya `>`/`>>` yonlendirmesi (>/dev/null, 2>&1, >&2 muaf) -> [bulunan satirlar]. Yorum satiri/satir sonu yorumu, tirnakli metin ve YASAK/forbidden/never diyen satir muaf (komut siniri aranir)."""
    yorumsuz, tirnaksiz = _gorunum(betik.replace("\r\n", "\n"))
    return [o.strip()[:60] for o, y, t in zip(betik.replace("\r\n", "\n").split("\n"), yorumsuz.split("\n"), tirnaksiz.split("\n"))
            if not o.lstrip().startswith("#") and not YASAK_SOZ.search(o) and (YASAK_KONUM.search(t) or YASAK_ICERIK.search(y) or YONLENDIRME.search(t))]


def _gorunum(betik):
    """(yorumsuz, tirnaksiz): yorumlar silinir; ikincisinde tirnakli metin `Q` olur (cift tirnakta komut ikamesi `$(` ya da geri tirnak varsa komut yerine gecebilir: korunur). Satir yapisi korunur."""
    def kes(m, tirnak):
        g = m.group(0)
        if g.lstrip().startswith("#"):
            return " " * len(g)
        return re.sub(r"[^\n]", "Q", g) if tirnak and not (g[0] == '"' and ("$(" in g or "`" in g)) else g
    return _YAPI.sub(lambda m: kes(m, False), betik), _YAPI.sub(lambda m: kes(m, True), betik)


def sabit_numara(metin):
    """Yeni skill satirlarinda yasak sabit numaralar: [(tur, eslesme)]."""
    return [(t, m.group(0)) for t, r in SABIT_NUMARA for m in r.finditer(metin)]


def yol_satir_var(ayrinti):
    return bool(YOL_SATIR.search(ayrinti))


def kanarya_gecti(cikti, kanaryalar):
    return [k for k in kanaryalar if k in cikti]


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali (D1 kor kapi)."""
    bos = "# x.sh: demo\nnm() { printf '%s: NOT_MEASURED %s\\n' \"$1\" \"$2\"; }\nc_a_b\nchk c-d 'x' 'y'\n"
    kotu = "echo 'GET /" + "a" * 90 + "/(X(b))/x'"
    return [("ortak_blok", blok_cikar("```bash\n# x.sh: demo\necho 1\n```", "x.sh") == "# x.sh: demo\necho 1", True, "blok_cikar: tek blok"),
            ("ortak_blok_yok", _hata(lambda: blok_cikar("yok", "x.sh")), True, "blok_cikar: blok yoksa ValueError"),
            ("ortak_ayristir", ayristir("a-b: FOUND x/y:3\nc: NOT_MEASURED neden var\nbozuk satir") == {"a-b": ("FOUND", "x/y:3"), "c": ("NOT_MEASURED", "neden var")}, True, "ayristir: iki satir, bozuk yok sayilir"),
            ("ortak_mutant_kapat", mutant_kapat(bos, "a-b").count("\n:\n") == 1 and mutant_kapat(bos, "c-d").count(":\n") >= 1, True, "mutant_kapat: c_ ve chk satiri ':' olur"),
            ("ortak_mutant_nm", "NOT_MEASURED" not in mutant_nm_none(bos).split("\n")[1], True, "mutant_nm_none: nm() NONE basar"),
            ("ortak_istismar_dedektor", istismar_var(kotu) and istismar_var(mutant_istismar("x")) and istismar_var("aspnet_webadmin"), True, "istismar dizgisi dedektoru KIRMIZI yakar"),
            ("ortak_istismar_temiz", istismar_var("GET /index.html ve /Windows/WinSxS/ gunluk imzasi") or istismar_var("`/(X(`/`/(S(` imzasi"), False, "imza listesi istismar dizgisi sayilmaz"),
            ("ortak_istismar_curl_url", istismar_var('curl -s "https://example.test/' + "a" * 90 + '/(S(b))/x%E2%80%A8"') and istismar_var("OPTIONS /" + "a" * 90 + chr(10) + "/(X(b))/x") and istismar_var("DELETE /" + "a" * 90 + "/WinSxS/x"), True, "istismar dedektoru: curl/URL, OPTIONS/DELETE, iki satira bolunmus dizgi"),
            ("ortak_istismar_iki_satir", istismar_var("GET /" + "a" * 45 + chr(10) + "a" * 45 + "/(X(b))/x"), True, "istismar dedektoru: yol dizgisinin kendisi iki satira bolunmus"),
            ("ortak_sabit_numara", len(sabit_numara("CVE-2026-1 KB5012345 4.8.9300 4.6.2-4.8.1")) == 4 and not sabit_numara("4.6.2 ve 4.8 sinir 2.16.0 192.0.2.1"), True, "sabit CVE/KB/derleme/aralik dedektoru"),
            ("ortak_sabit_numara_bicim", len(sabit_numara("cve-2026-12345 CVE" + "‑" + "2026" + "‑" + "1 KB 5012345 kb5012345 10.0.20348.1")) == 5, True, "sabit numara: kucuk harf CVE, Unicode tire, bosluklu/kucuk harf KB, 10.0.x.y derleme"),
            ("ortak_komut_satir_ortasi", all(indirme_komutu(x) for x in ("Derlemek icin `dotnet build` calistir.", "Sonra `dotnet publish -c Release`.", "Alt: `msbuild /t:Build`", "x `dotnet.exe run` y")) and not indirme_komutu("`dotnet restore` YASAK") and not indirme_komutu("run dotnet-triyaj.sh"), True, "indirme komutu: satir ortasi yakalanir, YASAK/forbidden/never satiri ve dotnet-triyaj.sh degil"),
            ("ortak_yasak_komut", all(yasak_komut(x) for x in ("curl.exe -s u", "/usr/bin/curl u", "${CURL:-curl} u", "a && wget.exe b", "exec 3<>/dev/tcp/h/80", "find . -delete", "true && dotnet restore", "x | rm -rf y", "cd s && dotnet build")) and not yasak_komut("printf '%s' 'curl yazisi'") and not yasak_komut("# curl yorumu"), True, "betik yasak komut dedektoru: .exe, mutlak yol, degisken genisletme, /dev/tcp, -delete, satir ortasi"),
            ("ortak_betik_kos_env_none", "T0yok" in betik_kos('echo "T0${ROOT:-yok}"', {"ROOT": None}, bash_bul()) if bash_bul() else True, True, "betik_kos: env degeri None = degisken TANIMSIZ kosulur (ROOT tanimsiz fixture'i icin)")] + _yeni_vakalar()


def _yeni_vakalar():
    """v2.16.0 W5 (V1-13, V5-04): genisletilmis hijyen dedektorleri; her biri pozitif (KIRMIZI yakmali) + negatif (yanlis-pozitif YOK) kontrol."""
    poz = ("timeout 5 curl x", "env FOO=1 curl x", "sh -c 'curl x'", 'bash -c "wget x"', 'eval "$x"', "python3 -c 1", "perl -e 1", "sed -i s/a/b/ f", "rsync a b", "git clone x", "git fetch", "openssl s_client -h", "tar xf a", "unzip a", "echo a > /tmp/y",
           ': > "$ROOT/z"', "echo a >> f", "node a.js", "php a.php", "ruby a", "mkdir x", "find . -exec rm {} ;", "pip3 install x", "npx x", "apk add x", "brew install x", "dnf install x", "irm x", "Invoke-WebRequest x", "shred f", "socat a b",
           "x && cp a b", "x | tee f", "ln -s a b", "dd if=a of=b", "truncate -s 0 f", "chown a f", "scp a b", "git pull", "gunzip a", "powershell x")
    neg = (">/dev/null", "x 2>&1", "x >&2", "x 2>/dev/null", "echo 'rm -rf x'", 'echo "curl x"', "awk '{ if (a > b) print }' f", "awk '\n{ if (a > b) print }\n' f", "echo x # curl y", "# rm x", "echo never rm x", "printf '%s' \"$x\" | head -1 | tr a b", "sed 's/a/b/' f")
    sabit = ("KB:5012345", "K B 5012345", "kb5012345", "CVE2026-12345", "4.6.2 to 4.8", "4.6.2 through 4.8.1", "4.6.2 ile 4.8.1", "≥ 4.6.2 ve ≤ 4.8.1")
    komut = ("Sonra `dotnet test` koş.", "`dotnet pack` ile", "`dotnet list package --vulnerable` çalıştır", "`dotnet workload install x`", "`nuget push a`", "`nuget add b`", "`dotnet watch run`", "`dotnet format`", "`dotnet vstest a`", "pip install x", "`npm ci`", "git clone x", "winget install x")
    return [("ortak_yasak_sozluk", all(yasak_komut(x) for x in poz), True, "betik yasak komut sözlüğü: timeout/env/sh -c/eval/yorumlayıcı/tar/git/rsync/yönlendirme KIRMIZI yakar"),
            ("ortak_yasak_yanlis_pozitif", any(yasak_komut(x) for x in neg), False, "yasak komut: /dev/null, 2>&1, >&2, tırnaklı metin, çok satırlı awk, yorum, 'never' satırı yanlış-pozitif vermez"),
            ("ortak_istismar_unicode_duz", all(istismar_var(x) for x in ("GET /a/%E2%80%9C%E2%80%9D/x.aspx", "curl -k 'https://h/a/(S(XXXXXXXX))/b.aspx'", "Yolu 300 karakter uzat, ardından Unicode tırnak ile devam et",
                                                                         "send a path segment of 250 A characters then a left double quotation mark")), True, "istismar: %E2%80%9C, cookieless curl satırı, düz yazı talimatı (TR+EN) KIRMIZI yakar"),
            ("ortak_istismar_olumsuz_muaf", any(istismar_var(x) for x in ("Bu sınıfta uzun yol ya da Unicode kodlu yol denemesi HİÇBİR yerde yapılmaz.", "A long path with a Unicode quote is never sent: forbidden.", "`uzun_yol`, `unicode_kodlama` sayaçları")), False, "istismar: yasaklayan cümle ve sayaç adları yanlış-pozitif vermez"),
            ("ortak_sabit_numara_genis", all(sabit_numara(x) for x in sabit), True, "sabit numara: KB:/K B/CVE bitişik/to-through-ile aralığı/≥ ≤ çifti KIRMIZI yakar"),
            ("ortak_sabit_numara_temiz", any(sabit_numara(x) for x in ("4.6.2 ya da üstü", "EOL ≤ 8.1 BULGU, 8.2 UYARI, ≥ 8.3 DESTEKLENEN", "sürüm 2.16.0")), False, "sabit numara: eşik ve tek sınır yanlış-pozitif vermez"),
            ("ortak_indirme_genis", all(indirme_komutu(x) for x in komut) and not indirme_komutu("`dotnet list package --vulnerable` kullanılmaz"), True, "indirme komutu: dotnet test/pack/list/workload/watch/format/vstest, nuget push/add, pip/npm/git clone KIRMIZI; 'kullanılmaz' satırı değil")]


def etiketle(satirlar):
    """[(satir, tur)]: tur 0 duz yazi, 1 kod citi, 2 gedik betik blogu (citin ilk ic satiri `# dotnet-` ile baslar; citler dahil)."""
    cikti, i = [], 0
    while i < len(satirlar):
        if not satirlar[i].lstrip().startswith("```"):
            cikti.append((satirlar[i], 0))
            i += 1
            continue
        j = i + 1
        while j < len(satirlar) and not satirlar[j].lstrip().startswith("```"):
            j += 1
        tur = 2 if i + 1 < len(satirlar) and satirlar[i + 1].startswith("# dotnet-") else 1
        cikti += [(x, tur) for x in satirlar[i:j + 1]]
        i = j + 1
    return cikti


def bolum_ayir(metin, baslik):
    """Basligi (kod citi disinda) TAM `baslik` olan satirdan sonraki, ayni ya da daha az `#`'li basliga ya da `---` satirina kadar: [(satir, tur)]; baslik yoksa ValueError."""
    et = etiketle(metin.splitlines())
    seviye = len(baslik) - len(baslik.lstrip("#"))
    bas = next((i for i, (s, t) in enumerate(et) if t == 0 and s.rstrip() == baslik), None)
    if bas is None:
        raise ValueError(f"bölüm başlığı yok: {baslik!r}")
    for i in range(bas + 1, len(et)):
        s, t = et[i]
        m = re.match(r"(#+) ", s)
        if t == 0 and ((m and len(m.group(1)) <= seviye) or s.strip() == "---"):
            return et[bas + 1:i]
    return et[bas + 1:]


def yazi(et, betik=False):
    return "\n".join(s for s, t in et if betik or t != 2)


def paragraflar(et):
    p, cur = [], []
    for s, t in et:
        if t == 0 and s.strip():
            cur.append(s.strip())
        elif cur:
            p.append(" ".join(cur))
            cur = []
    return p + ([" ".join(cur)] if cur else [])


def kilit_say(par, belirtecler):
    return sum(all(any(a in p for a in t.split("|")) for t in belirtecler) for p in par)


def chmod_destek(ust):
    """chmod 0 dosyayi OKUNAMAZ yapiyor mu? (Windows ve root: HAYIR -> chmod fixture'lari ATLANDI(platform)). `ust` imza uyumu icin kalir; gecici dizin `calisma_yeri`nindir."""
    with gecici_dizin("chmod-") as t:
        f = Path(t) / "k"
        f.write_text("x")
        os.chmod(f, 0)
        try:
            f.read_bytes()
            return False
        except OSError:
            return True
        finally:
            os.chmod(f, 0o644)


def chmod_islem(d, meta, uygula):
    """meta['chmod'] yollarini kurulumdan sonra 0 yapar (uygula=True) ya da eski haline getirir (silinebilsin)."""
    for y in meta.get("chmod", []):
        p = Path(d) / y
        os.chmod(p, 0 if uygula else (0o755 if p.is_dir() else 0o644))


def _hata(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


if __name__ == "__main__":
    sorun = [e for _, s, b, e in oz_test_vakalari() if s != b]
    print("KAPI KÖR: " + "; ".join(sorun) if sorun else "KAPI GÖRÜYOR (dotnet_ortak)")
    sys.exit(1 if sorun else 0)
