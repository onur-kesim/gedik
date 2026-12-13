#!/usr/bin/env python3
"""dotnet_sink.py — v2.16.0 Y4 + Y5 kapisi (anayasa §9 degil; D1 kor kapi + D2 mutant): `dotnet-sink.sh` (B3, 19 kimlik; serit-B-sunucu.md B-NET) ve `dotnet-yapilandirma.sh` (B4, 10 kimlik;
serit-E-artefakt.md E8) SAHTE+ANONIM fixture'lara karsi kosulur (dotnet_sink_fixture.py): kirli 19/19 + 10/10 FOUND (`yol:satir`, kimlik basina TEK tetik, capraz tetik 0), temiz (yakin-iska) 29/29 NONE,
girdisiz NOT_MEASURED (asla NONE), cikti satir icerigi/sir degeri/kanarya BASMAZ, istismar dizgisi ve sabit CVE/KB/derleme numarasi yok, agac salt-okuma. Metin esikleri esikler.md §3 Y4/Y5 + EK 2.
Mutantlar (dotnet_sink_mutant.py): cagri satiri kapat · nm→NONE · istismar dizgisi · icerik basar · gevsetme (yakin-iska) · metin (belirtec silme, trace.axd'yi pasife tasima).
Arayuz (EK 1): y_sonuclari(kok, betik_dizin=None) -> {"Y4": (PASS|FAIL|ÖLÇÜLEMEDİ, kanit), "Y5": ...} · kapi(kok) · oz_test_vakalari() · mutant_sonuclari(kok, betik_dizin=None) · pozitif_kontrol().
Kipler: tam (skill metninden; PASS verebilir) · --betik-dizin (yalniz davranis; metin esikleri ATLANIR → ÖLÇÜLEMEDİ, cikis 3). Fixture agaclari: kirli · temiz · girdisiz · buyuk (dilim sinirlari) · kollar (alternatif kollar) · utf16 (3 dosya = sayi 3) · sozlesme (konum birebir: dosya-sonu tetik, -m1, bosluklu yol) · netyuzey (.cs yok + .NET var) · okunamaz (izin reddi; etkisizse ATLANDI).
SKILL metninde ANILMAZ → zip'e girmez. Yalniz standart kutuphane; bash gerekir.
Kullanim: python -B araclar/dotnet_sink.py [--pozitif-kontrol] [--betik-dizin DIZIN] [--kok KOK]"""
import re
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dotnet_ortak as O  # noqa: E402
import dotnet_sink_fixture as F  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402
from saha_oynat import bash_bul  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
AD = ("sink", "yapi")
BETIK = {"sink": "dotnet-sink.sh", "yapi": "dotnet-yapilandirma.sh"}
Y = {"sink": "Y4", "yapi": "Y5"}
DOSYA = {"sink": "references/serit-B-sunucu.md", "yapi": "references/serit-E-artefakt.md"}
DIL_DIZIN = {"tr": "skills/gedik-tr", "en": "skills/gedik"}
BASLIK = {("sink", "tr"): "### B-NET — ASP.NET / ASP.NET Core sink envanteri (v2.16.0)", ("sink", "en"): "### B-NET — ASP.NET / ASP.NET Core sink inventory (v2.16.0)",
          ("yapi", "tr"): "## E8 — ASP.NET / IIS yapılandırma ve artefakt hijyeni (v2.16.0)", ("yapi", "en"): "## E8 — ASP.NET / IIS configuration and artifact hygiene (v2.16.0)"}
Y5_BELIRTEC = ("customErrors", "machineKey", "enableVersionHeader", "appsettings.Development.json", ".pdb", "DataProtection")
EKSEN = ("trace.axd", "elmah.axd", "/swagger")
YEREL = {"tr": "yerel kopya", "en": "local copy"}
MADDE = re.compile(r"^(\d+\.|[-*])\s")
TR_HARF = re.compile("[çğıöşüÇĞİÖŞÜ]")
BETIK_TAVAN = 7700  # `bash -c <metin>` ~8180 karakterde SESSIZCE kesilir (2026-12-12 Windows/Git Bash'te ölçüldü: 8100 tamam, 8180 boş çıktı); tavan = sınır - ~480 pay
KOMUT = ("dotnet", "nuget", "msbuild", "curl", "wget", "npm", "npx", "pip", "pip3", "rm", "mv", "cp", "tee", "touch", "mkdir", "chmod", "chown", "ln", "dd", "install", "truncate", "shred", "nc", "ncat", "netcat", "ssh", "scp", "sftp", "ftp", "telnet", "socat",
         "openssl", "apt", "apt-get", "yum", "dnf", "apk", "brew", "choco", "winget", "powershell", "pwsh", "iwr", "irm", "invoke-webrequest", "invoke-restmethod", "python", "python3", "perl", "ruby", "node", "php", "tar", "unzip", "gunzip", "eval", "exec", "source", "xargs", "sudo")
YASAK = re.compile(r"(?<![A-Za-z0-9_.])(?:" + "|".join(map(re.escape, KOMUT)) + r"|git\s+(?:clone|fetch|pull|push)|sed\s+-i|(?:ba|z|da)?sh\s+-c)(?:\.exe)?(?![A-Za-z0-9_.-])"
                   r"|/dev/(?:tcp|udp)/|\s-(?:delete|exec|execdir|ok|okdir|fprint0?|fls)\b", re.I)  # F1 ortak sozlugu + ag/yazma/yurutme; yol oneki (/usr/bin/curl), .exe ve ${X:-curl} dahil (yanlis-pozitif 0: gercek betikler); her KOMUT icin mutant var
YONLEN = re.compile(r"(?<![-=<^])>>?(?!&)\s*(?!/dev/null)\S")  # herhangi bir dosyaya yonlendirme (tirnak ici regex/awk/mesaj ayiklandiktan sonra; `2>&1` ve `/dev/null` serbest)
TIRNAK = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")
NEGATIF = {"tr": ("bu yollara istek ATILMAZ", "canlıda DENENMEZ"), "en": ("no request is sent to these paths", "NOT tried on live")}  # trace.axd/elmah.axd//swagger: ANLAM (tersine ceviren metin KIRMIZI)
BELIRTEC = {("sink", "tr"): ("VB.NET", "TARANMAZ", "zaman aşımı", "UYGULANMAZ", "mimari-yok"), ("sink", "en"): ("VB.NET", "NOT scanned", "timeout", "NOT_APPLICABLE", "mimari-yok"),
            ("yapi", "tr"): ("kaynak-kod", "varsayılan", "bağlantı dizeleri", "UYGULANMAZ", "mimari-yok"), ("yapi", "en"): ("kaynak-kod", "default", "connectionStrings", "NOT_APPLICABLE", "mimari-yok")}  # duz metinde bulunmali (kod citi disi)


# ---------- metin esikleri (EK 2) ----------
def satirlar(metin):
    """[(satir, kod_blogu_icinde_mi)]: ``` satirlari ve aralarindaki satirlar kod blogudur (icindeki `# ...` bash yorumlari baslik DEGILDIR)."""
    ic, c = False, []
    for s in metin.split("\n"):
        kapi = s.lstrip().startswith("```")
        c.append((s, ic or kapi))
        ic = ic != kapi
    return c

def _duzey(s):
    m = re.match(r"^(#{1,6})\s", s)
    return len(m.group(1)) if m else 0

def _baslik_eslesir(s, baslik, bas_re):
    return bool((baslik and s.strip() == baslik) or (bas_re and re.match(bas_re, s)))

def _bolum_sonu(sat, bas, erken):
    dz = _duzey(sat[bas][0])
    for j in range(bas + 1, len(sat)):
        s, k = sat[j]
        if not k and (s.strip() == "---" or 0 < _duzey(s) <= dz or (erken and re.match(erken, s))):
            return j
    return len(sat)

def bolum(metin, baslik=None, bas_re=None, erken=None):
    """EK 2: baslik satirindan, ayni ya da daha az '#'li sonraki basliga (kod blogu disinda), `---`ye ya da `erken` desenine kadar satirlar; baslik yoksa ValueError."""
    sat = satirlar(metin)
    bas = next((i for i, (s, k) in enumerate(sat) if not k and _baslik_eslesir(s, baslik, bas_re)), None)
    if bas is None:
        raise ValueError(f"bölüm başlığı bulunamadı: {baslik or bas_re}")
    return [s for s, _ in sat[bas:_bolum_sonu(sat, bas, erken)]]

def _birim(sat, i):
    """i. satirin paragraf/madde birimi (EK 2 yorumu): bos satira ya da sifirinci sutunda yeni madde basina kadar."""
    b, e = i, i
    while b > 0 and sat[b].strip() and not MADDE.match(sat[b]) and sat[b - 1].strip():
        b -= 1
    while e + 1 < len(sat) and sat[e + 1].strip() and not MADDE.match(sat[e + 1]):
        e += 1
    return "\n".join(sat[b:e + 1])

def _hijyen(metin, etiket):
    """Yeni bolumde: sabit numara 0 · istismar dizgisi 0 · trace/elmah/swagger yolu YOK (yalniz aktif §4) · NemesIIS yalniz 'ornek' satirinda."""
    s = [f"{etiket}: sabit numara {t} {m!r}" for t, m in O.sabit_numara(metin)]
    s += [f"{etiket}: istismar dizgisi"] if O.istismar_var(metin) else []
    s += [f"{etiket}: '{t}' yalnız aktif-denetim §4'te olmalı" for t in EKSEN if t in metin.lower()]
    return s + [f"{etiket}: NemesIIS 'örnek/example/e.g.' taşımayan satırda" for x in metin.split("\n") if "NemesIIS" in x and not re.search(r"örnek|example|e\.g\.", x, re.I)]

def _bolum_sorunlari(metin, ad, dil):
    """(sorunlar, betik blogu | None): baslik · blok bolumun icinde · hijyen · (Y5) belirtecler bolum DUZ METNINDE."""
    if "\r" in metin:
        return [f"{dil}: {DOSYA[ad]} CR içeriyor (LF olmalı; CRLF blok eşitliğini gizler)"], None
    try:
        sec = "\n".join(bolum(metin, BASLIK[(ad, dil)]))
    except ValueError as e:
        return [f"{dil}: {e}"], None
    s = _hijyen(sec, f"{dil} {Y[ad]} bölümü")
    try:
        blok = O.blok_cikar(metin, BETIK[ad])
    except ValueError as e:
        return s + [f"{dil}: {e}"], None
    s += [] if blok in sec else [f"{dil}: {BETIK[ad]} bloğu bölüm başlığının altında değil"]
    duz = "\n".join(x for x, k in satirlar(sec) if not k)
    s += [f"{dil}: {Y[ad]} düz metninde '{t}' yok" for t in BELIRTEC[(ad, dil)] + (Y5_BELIRTEC if ad == "yapi" else ()) if t not in duz]
    return s, blok

def _aktif_sorunlari(metin, dil):
    """trace.axd / elmah.axd / /swagger: `## 4.` gövdesinde (### 4b.'den önce), `yerel.sh` + yerel kopya ifadesi taşıyan maddede."""
    try:
        g = bolum(metin, bas_re=r"^## 4\.", erken=r"^### 4b\.")
    except ValueError as e:
        return [f"{dil} aktif-denetim: {e}"]
    s = []
    for t in EKSEN:
        b = [_birim(g, i) for i, x in enumerate(g) if t in x.lower()]
        if not b:
            s.append(f"{dil} aktif §4: '{t}' yok")
        elif not any("yerel.sh" in u and YEREL[dil] in u.lower() and all(n in u for n in NEGATIF[dil]) for u in b):
            s.append(f"{dil} aktif §4: '{t}' yerel.sh + '{YEREL[dil]}' + canlıda/pasifte istek YOK ifadesi taşıyan maddede değil")
    return s

def _eksen_sorunlari(oku):
    s = []
    for dil in ("tr", "en"):
        try:
            s += _aktif_sorunlari(oku(dil, "references/aktif-denetim.md"), dil)
            s += [f"{dil} pasif-denetim: '{t}' var (pasifte HİÇ olmamalı)" for t in EKSEN if t in oku(dil, "references/pasif-denetim.md").lower()]
        except OSError as e:
            s.append(f"{dil}: {Path(getattr(e, 'filename', '') or '?').name} okunamadı")
    return s

def metin_sorunlari(oku, ad):
    """Y4/Y5 metin esikleri; `oku(dil, 'references/x.md')` metni verir (disk ya da bellek). Donus: (sorun listesi, EN betik blogu | None)."""
    s, bloklar = [], {}
    for dil in ("tr", "en"):
        try:
            metin = oku(dil, DOSYA[ad])
        except OSError:
            s.append(f"{dil} {DOSYA[ad]} okunamadı")
            continue
        sn, bloklar[dil] = _bolum_sorunlari(metin, ad, dil)
        s += sn
    if bloklar.get("tr") and bloklar.get("en") and bloklar["tr"] != bloklar["en"]:
        s.append("betik bloğu TR ≠ EN (bayt eşit değil)")
    if ad == "yapi":
        s += _eksen_sorunlari(oku)
    return s, bloklar.get("en")

def disk_okuyucu(kok):
    """Bayt-dogru okur (read_text CRLF'i gizler); CRLF blob'u (ya da izlenmeyen CRLF) ham dondurulur → `CR içeriyor` KIRMIZI. autocrlf=true calisma agaci (blob LF) tolere edilir."""
    def oku(dil, dosya):
        p = Path(kok) / DIL_DIZIN[dil] / dosya
        metin, kotu = O.metin_oku_lf(p)
        return p.read_bytes().decode("utf-8", errors="replace") if kotu else metin
    return oku


# ---------- betik davranisi ----------
def _cagri_sorunlari(betik, ad):
    s = []
    for k in F.KIMLIK[ad]:
        try:
            O.cagri_satiri(betik, k)
        except ValueError as e:
            s.append(str(e))
    return s

def betik_sorunlari(betik, ad, tavan=BETIK_TAVAN):
    """Betik metni: ilk satir · LF · Ingilizce · uzunluk (tavan; mutantlar kendi kuralini yalitmak icin buyuk verir) · nm() TAM BIR · her cagri satiri TAM BIR · istismar/sabit numara/yasak komut yok."""
    s = [] if betik.startswith(f"# {BETIK[ad]}:") else [f"ilk satır '# {BETIK[ad]}:' yorumu değil"]
    s += ["betik CR içeriyor (LF olmalı)"] if chr(13) in betik else []
    s += [f"betik {len(betik)} karakter: `bash -c` sınırına (≈8180) yakın; en çok {tavan}"] if len(betik) > tavan else []
    s += ["betikte Türkçe harf var (İngilizce olmalı)"] if TR_HARF.search(betik) else []
    s += [] if betik.count(O.NM_SATIRI) == 1 else [f"nm() satırı {betik.count(O.NM_SATIRI)} kez (1 olmalı)"]
    s += _cagri_sorunlari(betik, ad) + (["betikte istismar dizgisi"] if O.istismar_var(betik) else [])
    s += [f"betikte sabit numara {t}" for t, _ in O.sabit_numara(betik)]
    kod = "\n".join(x for x in betik.split("\n") if not x.lstrip().startswith("#"))
    s += [f"betikte yasak komut {m.group(0).strip()!r}" for m in YASAK.finditer(kod)] + [f"betikte dosyaya yönlendirme {m.group(0)!r}" for m in YONLEN.finditer(TIRNAK.sub('""', kod))]
    return s + [f"betikte '{t}' (yalnız aktif-denetim §4'te olmalı)" for t in EKSEN if t in betik.lower()]

def kos(betik, kok, bash):
    return O.betik_kos(betik, {"ROOT": Path(kok).resolve().as_posix()}, bash)

def _bulgu_sorunlari(k, ayr, dosya):
    """FOUND ayrintisi: tek isabet, yolu o kimligin dosyasi (capraz tetik yok), satir-tabanliysa `yol:satir`; deger yazmayanlarda '(value not printed)'."""
    m = re.match(r"n=(\d+) at (.*?) - ", ayr)
    if not m:
        return [f"kirli: {k} ayrıntı biçimi bozuk"]
    jeton = m.group(2).split()
    s = [] if m.group(1) == "1" and len(jeton) == 1 else [f"kirli: {k} tek tetik değil (n={m.group(1)}, {m.group(2)})"]
    beklenen = re.fullmatch(re.escape(dosya) + (r"" if k in F.DOSYA_VAR else r":\d+"), jeton[0]) if jeton else None
    s += [] if beklenen else [f"kirli: {k} yol:satır/yol {dosya} değil ({m.group(2)})"]
    return s + ([] if (k not in F.DEGER_YAZILMAZ or "value not printed" in ayr) else [f"kirli: {k} '(value not printed)' yok"])

def _kirli(betik, ad, bash, d):
    kok = F.kur(d, ad, True)
    once = F.anlik(kok)
    cikti = kos(betik, kok, bash)
    r = O.ayristir(cikti)
    s = [f"kirli: tanımsız kimlik {k}" for k in r if k not in F.KIMLIK[ad]]
    for k in F.KIMLIK[ad]:
        hum, ayr = r.get(k, ("YOK", ""))
        sayi = len(re.findall("^" + re.escape(k) + ": ", cikti, re.M))
        s += [f"kirli: {k} satırı {sayi} kez (1 olmalı)"] if sayi != 1 else []
        s += _bulgu_sorunlari(k, ayr, F.beklenen_dosya(ad)[k]) if hum == "FOUND" else [f"kirli: {k} FOUND değil ({hum})"]
    return s + ([] if F.anlik(kok) == once else ["salt-okuma ihlali: betik ağacı değiştirdi"]), cikti

def _temiz(betik, ad, bash, d):
    kok = F.kur(d, ad, False)
    once = F.anlik(kok)
    cikti = kos(betik, kok, bash)
    r = O.ayristir(cikti)
    s = [f"temiz: {k} NONE değil ({r.get(k, ('YOK',))[0]}) — yanlış-pozitif" for k in F.KIMLIK[ad] if r.get(k, ("",))[0] != "NONE"]
    return s + ([] if F.anlik(kok) == once else ["salt-okuma ihlali: betik ağacı değiştirdi"]), cikti

def _girdisiz(betik, ad, bash, d):
    """Girdisiz/kismi girdi: bos agac ve olmayan ROOT → hepsi NOT_MEASURED + sebep; yalniz JSON agaci → o turlere bagli denetimler NOT_APPLICABLE (asla NONE)."""
    s, cikti = [], ""
    for etiket, kok, bek in (("boş ağaç", F.bos(d), None), ("olmayan ROOT", F.yok(d), None), ("yalnız JSON ağacı", F.yalniz_json(d), F.JSON_BEKLENEN[ad])):
        c = kos(betik, kok, bash)
        r, cikti = O.ayristir(c), cikti + c
        for k in F.KIMLIK[ad]:
            hum, ayr = r.get(k, ("YOK", ""))
            beklenen = bek[k] if bek else "NOT_MEASURED"
            if hum != beklenen or (beklenen != "NONE" and len(ayr) < 5):
                s.append(f"girdisiz ({etiket}): {k} {beklenen} + sebep değil ({hum} {ayr[:40]})")
    return s, cikti

def _konum_tamam(ayr, n, at):
    """`n=<say> at <konumlar> - ...`: n esit; at verilmisse konum dizgisi BIREBIR (bosluklu yol), yoksa konum sayisi min(n, 5) + (n > 5: `...`)."""
    m, t = re.match(r"n=(\d+)", ayr), re.match(r"n=\d+ at (.*?) - ", ayr)
    if not (m and t and int(m.group(1)) == n):
        return False
    return t.group(1) == at if at else len(t.group(1).split()) == min(n, 5) + (n > 5)

def _bek_sorunlari(r, bek, etiket):
    """r = ayristirilmis cikti; bek = {kimlik: (hukum, n, at, sebep)} (sondaki None'lar yazilmaz): hukum eslesmeli · n verilmisse `_konum_tamam` · sebep int ise `<say> path(s)` ile baslar, str ise regex · NOT_MEASURED sebebi >= 5 karakter."""
    s = []
    for k, v in bek.items():
        h, n, at, nd = (tuple(v) + (None,) * 3)[:4]
        hum, ayr = r.get(k, ("YOK", ""))
        if not (hum == h and (n is None or _konum_tamam(ayr, n, at)) and (nd is None or re.search(rf"^{nd} path\(s\)" if isinstance(nd, int) else nd, ayr))):
            s.append(f"{etiket}: {k} beklenen {h}{'' if n is None else f' n={n}'}{'' if nd is None else f' sebep={nd}'}, ölçülen {hum} {ayr[:60]}")
        elif h == "NOT_MEASURED" and len(ayr) < 5:
            s.append(f"{etiket}: {k} NOT_MEASURED sebebi yok")
    return s

def _agaclar(isim):
    """`F.<isim>(d, ad)` → [(ROOT, bek)]: her agac betikle kosulur, `_bek_sorunlari` ile karsilastirilir (buyuk: dilim sinirlari · kollar: alternatif kollar · utf16: sayi · sozlesme: konum/-m1/bosluklu yol · netyuzey: .cs yok, .NET var)."""
    def calis(betik, ad, bash, d):
        s, cikti = [], ""
        for kok, bek in getattr(F, isim)(d, ad):
            c = kos(betik, kok, bash)
            s, cikti = s + _bek_sorunlari(O.ayristir(c), bek, f"{isim} {Path(kok).name}"), cikti + c
        return s, cikti
    return calis

def _okunamaz(betik, ad, bash, d):
    """V2-01: izin reddi (dosya + dizin) → ilgili kimlikler NOT_MEASURED `<say> path(s)`, FOUND korunur. Izin reddi etkisiz platformda (root, ACL yok) vaka ATLANDI olur: `_y_bir` kanitinda ve mutant adinda gorunur (sessiz PASS yok)."""
    kok, bek, kilit = F.okunamaz(d, ad)
    with F.kilitle(kilit) as etkili:
        c = kos(betik, kok, bash) if etkili else ""
    OKUNAMAZ.atlandi = not etkili  # EK 6: TEK "izin reddi etkili mi" yoklamasi (F.kilitle yield'i); temel vaka, mutant kosucusu ve kanit satiri BU bayragi okur
    return (_bek_sorunlari(O.ayristir(c), bek, f"okunamaz {ad}") if etkili else []), c


OKUNAMAZ = threading.local()  # son _okunamaz cagrisinin yoklamasi: atlandi=True → izin reddi etkisiz (iş parçacığı yerel: mutantlar ThreadPool'da)
FIKSTUR = {"kirli": _kirli, "temiz": _temiz, "girdisiz": _girdisiz, **{i: _agaclar(i) for i in ("buyuk", "kollar", "utf16", "sozlesme", "netyuzey")}, "okunamaz": _okunamaz}

def sorunlar(betik, ad, bash, hangi=("statik",) + tuple(FIKSTUR)):
    """Davranis + betik hijyeni sorun listesi (bos = temiz). `hangi`: yalniz bu bolumler kosulur (mutantlar hizli ve 'statik'siz: kor davranisi yakalamak icin)."""
    s = betik_sorunlari(betik, ad) if "statik" in hangi else []
    cikti = ""
    with gecici_dizin("dnsink-", REPO) as d:
        for h in FIKSTUR:
            if h in hangi:
                sn, c = FIKSTUR[h](betik, ad, bash, d)
                s, cikti = s + sn, cikti + c
    s += [f"çıktıda kanarya geçti: {k}" for k in F.kanarya(ad) if k in cikti]
    return s + (["çıktıda istismar dizgisi"] if O.istismar_var(cikti) else [])


# ---------- arayuz ----------
def betikler(kok=REPO, betik_dizin=None):
    """{ad: betik}: betik_dizin verilirse oradan (bayt-dogru); yoksa skill metninden (EN blok); bulunamazsa ValueError (iç çalışma dizini YEDEĞİ YOK: skill bloğu yoksa FAIL)."""
    cikti = {}
    for ad in AD:
        p = Path(betik_dizin or ".") / BETIK[ad]
        b = p.read_bytes().decode("utf-8") if betik_dizin is not None and p.exists() else (None if betik_dizin is not None else metin_sorunlari(disk_okuyucu(kok), ad)[1])
        if b is None:
            raise ValueError(f"{BETIK[ad]} bulunamadı (skill bloğu / betik dizini yok)")
        cikti[ad] = b
    return cikti

def _y_bir(kok, ad, betik_dizin, bash):
    try:
        if betik_dizin is not None:
            p = Path(betik_dizin) / BETIK[ad]
            s, betik = [], (p.read_bytes().decode("utf-8") if p.exists() else None)
            s += [] if betik is not None else [f"{BETIK[ad]} betik dizininde yok"]
        else:
            s, betik = metin_sorunlari(disk_okuyucu(kok), ad)
        OKUNAMAZ.atlandi = False
        s += sorunlar(betik, ad, bash) if betik is not None else []
    except (OSError, subprocess.TimeoutExpired) as e:
        return "FAIL", f"ÖLÇÜLEMEDİ — koşturulamadı: {type(e).__name__}"
    n = len(F.KIMLIK[ad])
    if s:
        return "FAIL", f"{len(s)} sorun: " + "; ".join(s[:3])
    atl = f"ATLANDI(platform: izin reddi etkisiz; okunamaz-{ad}, 1 vaka SINANMADI) · " if OKUNAMAZ.atlandi else ""  # kanitin BASINDA: kapilar.py satir kirpmasi gizlemesin
    kanit = (f"{atl}{BETIK[ad]}: kirli {n}/{n} FOUND (yol:satır, tek tetik, çapraz tetik 0) · temiz {n}/{n} NONE (yakın-ıska + bin/obj/node_modules/.git tuzakları) · girdisiz {n}/{n} NOT_MEASURED (NONE yok) · "
             f"dilim sınırları (0 99 100 199 200 249) n tam · alternatif kollar n tam · UTF-16 NOT_MEASURED (3 dosya = 3) · sözleşmeler (konum birebir: dosya-sonu tetik, -m1, boşluklu yol, yorum sıfırlama) · .cs yok + .NET var → NOT_MEASURED (yalnız B3) · "
             f"okunamayan dosya+dizin NOT_MEASURED ({'ATLANDI' if atl else 'koştu'}) · çıktıda kanarya 0 · istismar dizgisi 0 · sabit numara 0 · yasak komut/yönlendirme 0 · ağaç salt-okuma")
    if betik_dizin is not None:
        return "ÖLÇÜLEMEDİ", kanit + " · ÖLÇÜLEMEDİ: metin eşikleri (blok TR=EN, bölüm, hijyen) ATLANDI (--betik-dizin kipi yalnız davranışı ölçer)"
    return "PASS", kanit + " · blok TR=EN + bölüm + hijyen"

def y_sonuclari(kok=REPO, betik_dizin=None):
    """{"Y4": (PASS|FAIL|ÖLÇÜLEMEDİ, kanit), "Y5": ...}. betik_dizin verilirse betik `<dizin>/<ad>.sh`'tan okunur, metin esikleri ATLANIR ve davranis temizse sonuc PASS DEGIL ÖLÇÜLEMEDİ olur."""
    bash = bash_bul()
    if not bash:
        return {Y[ad]: ("FAIL", "ÖLÇÜLEMEDİ — bash bulunamadı") for ad in AD}
    return {Y[ad]: _y_bir(kok, ad, betik_dizin, bash) for ad in AD}

def kapi(kok=REPO):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    if not bash_bul():
        return "ÖLÇÜLEMEDİ", "bash bulunamadı (Git Bash / bash gerekli)"
    r = y_sonuclari(kok)
    kotu = {y: k for y, (d, k) in r.items() if d != "PASS"}
    if not kotu:
        return "PASS", " | ".join(f"{y}: {k}" for y, (_, k) in r.items())
    durum = "ÖLÇÜLEMEDİ" if all(k.startswith("ÖLÇÜLEMEDİ") for k in kotu.values()) else "FAIL"
    return durum, " | ".join(f"{y}: {k}" for y, k in kotu.items())

def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali (D1)."""
    import dotnet_sink_mutant as M
    bash = bash_bul()
    if not bash:
        return [("dotnet_sink_bash_yok", True, False, "bash bulunamadı: Y4/Y5 öz-testi koşamaz (ÖLÇÜLEMEDİ)")]
    try:
        b = betikler()
    except (ValueError, OSError):
        return [("dotnet_sink_betik_yok", True, False, "dotnet-sink.sh / dotnet-yapilandirma.sh bulunamadı (skill bloğu yok)")]
    v = [(f"dotnet_{ad}_gercek_betik", bool(sorunlar(b[ad], ad, bash)), False, f"D1 {BETIK[ad]}: kirli FOUND, temiz NONE, girdisiz NOT_MEASURED, kanarya/istismar yok") for ad in AD]
    v.append(("dotnet_sentetik_agac", bool(M.sentetik_sorunlari(b)), False, "D1 sentetik mini skill ağacı (TR+EN, gerçek betikler gömülü) Y4/Y5 metin eşiklerini GEÇER"))
    v += M.ek_vakalar(b)
    return v + [(f"dotnet_mutant_{ad}", yakti, True, f"D1/D2 mutant '{ad}' KIRMIZI yakmalı") for ad, yakti in M.mutant_sonuclari(REPO)]

def mutant_sonuclari(kok=REPO, betik_dizin=None):
    import dotnet_sink_mutant as M
    return M.mutant_sonuclari(kok, betik_dizin)

def pozitif_kontrol():
    v = oz_test_vakalari()
    sorun, atl = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in v if sonuc != beklenen], [ad for ad, *_ in v if "ATLANDI(platform)" in ad]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    if atl:
        print(f"ATLANDI(platform: izin reddi etkisiz) — {len(atl)} vaka SINANMADI (PASS değil): " + ", ".join(atl))
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "KAPI GÖRÜYOR (dotnet-sink/yapılandırma: çağrı-kapat + nm→NONE + istismar + içerik + gevşetme + metin mutantları KIRMIZI)"))
    return 1 if sorun else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--pozitif-kontrol" in a:
        sys.exit(pozitif_kontrol())
    sonuc = y_sonuclari(Path(a[a.index("--kok") + 1]) if "--kok" in a else REPO, a[a.index("--betik-dizin") + 1] if "--betik-dizin" in a else None)
    for y, (d, k) in sonuc.items():
        print(f"{y} {d} — {k}")
    kod = {d for d, _ in sonuc.values()}
    sys.exit(0 if kod == {"PASS"} else (3 if "FAIL" not in kod else 1))  # 3 = ÖLÇÜLEMEDİ (betik-dizin kipi: metin eşikleri atlandı)
