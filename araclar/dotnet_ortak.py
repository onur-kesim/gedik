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

HUKUMLER = "FOUND|NONE|OPEN|REDUCED|NOT_APPLICABLE|NOT_MEASURED"
SATIR = re.compile(rf"^([a-z0-9-]+): ({HUKUMLER})\b(.*)$", re.M)
KATMAN = re.compile(r"^LAYER ([a-d]): (FOUND|NONE|NOT_MEASURED)\b(.*)$", re.M)
YOL_SATIR = re.compile(r"\S+:\d+")
NM_SATIRI = "nm() { printf '%s: NOT_MEASURED %s\\n' \"$1\" \"$2\"; }"
ISTISMAR_ISARET = ("%e2%80%", "/(x(", "/(s(", "winsxs")  # kucuk harf (karsilastirma satir.lower() ile)
YOL_DIZGISI = re.compile(r"[A-Za-z0-9%._~/()+,;:=@-]{80,}")  # 80+ bitisik yol/URL karakteri: fiil (GET/curl/URL/OPTIONS...) FARK ETMEZ
UZUN_YOL = re.compile(r"/\S{200,}")
TIRE = "\\-\u2010-\u2015\u2212"  # ASCII tire + Unicode tireler (U+2010..U+2015, U+2212)
SABIT_NUMARA = (("CVE", re.compile(rf"(?i)\bCVE[\s{TIRE}]{{1,3}}\d{{4}}[\s{TIRE}]{{1,3}}\d+")), ("KB", re.compile(rf"(?i)\bKB[\s{TIRE}]?\d{{5,8}}\b")),
                ("derleme", re.compile(r"\b(?:4\.\d\.\d{4,5}|\d{1,2}\.\d{1,2}\.\d{4,6}(?:\.\d+)?)\b")), ("aralik", re.compile(r"\d+\.\d+(?:\.\d+)?\s*[–-]\s*\d+\.\d+")))
KOMUT_YAZIM = re.compile(r"(?i)(?<![\w.-])(?:dotnet(?:\.exe)?\s+(?:restore|build|publish|run|msbuild|new|add|tool)|nuget(?:\.exe)?\s+(?:restore|install|update)|msbuild(?:\.exe)?)(?![\w-])")
YASAK_SOZ = re.compile(r"(?i)yasak|forbidden|never|kullanılmaz|not used")
_KOMUTLAR = ("curl|wget|nc|ncat|netcat|ssh|scp|sftp|ftp|telnet|dotnet|nuget|msbuild|npm|npx|pip|pip3|apt|apt-get|yum|choco|winget|rm|mv|cp|touch|chmod|chown|mkdir|rmdir|ln|tee|dd|truncate|"
             "install|iwr|pwsh|powershell|sudo")
YASAK_KOMUT = re.compile(rf"(?i)(?:^|[;&|(){{`]|\$\(|\b(?:command|env|exec|sudo|xargs|nohup|time)\s)\s*(?:[^\s;&|(){{}}`'\"]*[/\\])?(?:{_KOMUTLAR})(?:\.exe)?(?=\s|$|[;&|)}}`])"
                         rf"|/dev/(?:tcp|udp)/|:-(?:{_KOMUTLAR})\}}|\s-delete\b")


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
    """Istismar dizgisi: 80+ karakterlik bitisik yol dizgisi + isaret, SATIR BAGIMSIZ (komsu satirlar dahil; iki satira bolunmus dizgi de) — fiil/curl/URL fark etmez; `aspnet_webadmin` (hic); 200+ bitisik yol dizgisi."""
    if "aspnet_webadmin" in metin.lower() or UZUN_YOL.search(metin):
        return True
    s = metin.lower().splitlines()
    for i in range(len(s)):
        w = "\n".join(s[max(0, i - 1):i + 2])
        if any(x in w for x in ISTISMAR_ISARET) and (YOL_DIZGISI.search(w) or YOL_DIZGISI.search(re.sub(r"\s*\n\s*", "", w))):
            return True
    return False


def indirme_komutu(satir):
    """Skill metni satiri: satir ICINDE (basinda degil) `dotnet restore|build|publish|run`, `nuget restore`, `msbuild` var ve satir YASAK/forbidden/never demiyor."""
    return bool(KOMUT_YAZIM.search(satir)) and not YASAK_SOZ.search(satir)


def yasak_komut(betik):
    """Betik govdesi: ag/indirme/derleme/yazma komutu (curl/wget/dotnet/nuget/msbuild/rm/mv/touch/...; `.exe` ve mutlak yol, `${X:-curl}`, `/dev/tcp`, `find -delete` dahil) -> [bulunan satirlar]. Yorum satiri ve tirnakli metin icindeki sozcukler komut sayilmaz (komut siniri aranir)."""
    return [s.strip()[:60] for s in betik.splitlines() if not s.lstrip().startswith("#") and YASAK_KOMUT.search(s)]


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
            ("ortak_betik_kos_env_none", "T0yok" in betik_kos('echo "T0${ROOT:-yok}"', {"ROOT": None}, bash_bul()) if bash_bul() else True, True, "betik_kos: env degeri None = degisken TANIMSIZ kosulur (ROOT tanimsiz fixture'i icin)")]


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
