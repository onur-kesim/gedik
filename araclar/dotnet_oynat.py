#!/usr/bin/env python3
"""dotnet_oynat.py — v2.16.0 .NET/ASP.NET/IIS triyaj (Y1) + NemesIIS-sinifi on-kosul (Y3) + .NET kod-inceleme bolumu (Y2) altin kumesi (anayasa §9 degil; D1 kor kapi + D2 mutant).
Skill metnindeki `dotnet-triyaj.sh` (T2a) ve `dotnet-onkosul.sh` (§2.2.1) bloklari (TR ve EN BAYT ESIT) SAHTE+ANONIM fixture'lara (dotnet_fixture.py) karsi calistirilir; metin esikleri
(esikler.md §3 + EK 2) bolum bazinda, betik blogu belirtec aramasina KATILMADAN olculur. `betik_dizin` verilirse betik oradan okunur ve metin esikleri ATLANIR (sonuc PASS DEGIL ÖLÇÜLEMEDİ, cikis kodu 3). Davranis: ROOT yok/bos/dosyasiz/tanimsiz, kardes klasor, set -eu + alt kabuk, salt-okuma (agac ozeti) ve ag/indirme/yazma komutu da olculur. Yalniz standart kutuphane; bash gerekir.
Kullanim: python -B araclar/dotnet_oynat.py [--pozitif-kontrol] [--kok DIZIN] [--betik-dizin DIZIN]"""
import hashlib
import itertools
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dotnet_fixture as F  # noqa: E402
import dotnet_ortak as O  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OLCULEMEDI = "ÖLÇÜLEMEDİ"
B1_KUME = ("klasik45", "klasik45-crlf", "klasik48-onderlemeli", "core8", "docker-core", "docker-core-platform", "docker-framework", "statik", "karma", "belirsiz", "dislanan-tuzak",
           "owa", "rdweb", "wsus", "ecp", "simpleauth", "rol-coklu", "rol-kaynak-klasoru", "klasik-ile-net8-kutuphane", "klasik-webconfigsiz", "klasik-sdk-net48", "klasik-aspx-yalniz", "klasik-global-yalniz",
           "klasik-buyuk-harf", "klasik-bosluklu", "klasik-utf16", "klasik-obj-git-tuzak", "konsol-net48", "konsol-net8", "core-webconfig-yalniz", "core-program-yalniz", "core-net9", "core-net10",
           "core-netcoreapp31", "core-coklu-hedef", "statik-js", "statik-yorumlu-systemweb", "webconfig-yalniz", "kardes-tuzak", "root-yok", "root-bos", "root-dosyasiz", "root-yalniz-bin", "root-tanimsiz")
B2_DISI = ("ecp", "simpleauth", "rol-kaynak-klasoru", "core-net9", "core-net10", "core-netcoreapp31", "core-coklu-hedef", "core-webconfig-yalniz", "core-program-yalniz", "konsol-net48", "konsol-net8",
           "statik-js", "statik-yorumlu-systemweb", "webconfig-yalniz", "klasik-sdk-net48", "klasik-aspx-yalniz", "docker-core", "docker-core-platform", "dislanan-tuzak", "owa", "rdweb", "wsus")  # yalniz B1'i ilgilendirir
B2_EK = (("klasik45", ""), ("klasik45", "NOT_MEASURED"), ("klasik45", "mixed"), ("klasik45", "family: classic-aspnet"))
YASAK_SOZ = re.compile(r"(?i)\b(closed|clean|safe|secure|patched|fixed)\b|kapalı|temiz|güvenli")
SATIR_BICIM = re.compile(r"^[a-z0-9-]+: \S")
YOLLU = ("target-framework", "legacy-path-handling", "legacy-switch", "cookieless-session")
_SAYAC = itertools.count()


# ---------------- metin esikleri ----------------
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


def _yazi(et, betik=False):
    return "\n".join(s for s, t in et if betik or t != 2)


def _belirtec(on, et, kume):
    m = _yazi(et)
    return [f"{on}: belirteç yok: {t!r}" for t in kume if t not in m]


def _hijyen(on, et):
    """Yeni bolumde sabit numara / istismar dizgisi / indirme yapan komut satiri / `restore` satirinda YASAK-forbidden-never yoksa sorun."""
    tum = _yazi(et, True)
    s = [f"{on}: sabit {t} numarası {m!r}" for t, m in O.sabit_numara(tum)] + ([f"{on}: istismar dizgisi var"] if O.istismar_var(tum) else [])
    for x, _ in et:
        s += [f"{on}: indirme yapan komut satırı {x.strip()[:30]!r}"] if O.indirme_komutu(x) else []
        s += [f"{on}: 'restore' geçen satırda YASAK/forbidden/never yok"] if "restore" in x.lower() and not re.search(r"(?i)yasak|forbidden|never", x) else []
    return s


def _nemesiis(on, et):
    ad = re.compile("nemes[ ]?iis", re.I)  # NemesIIS / nemesiis / Nemes IIS
    ls = [x for x, t in et if ad.search(x)]
    sayi = sum(len(ad.findall(x)) for x in ls)
    kotu = [x for x in ls if not re.search(r"(?i)örnek|example|e\.g\.", x)]
    return ([f"{on}: NemesIIS {sayi} geçiş (en çok 3)"] if sayi > 3 else []) + ([f"{on}: NemesIIS 'örnek/example/e.g.' taşımayan satırda"] if kotu else []), sayi


def _paragraflar(et):
    p, cur = [], []
    for s, t in et:
        if t == 0 and s.strip():
            cur.append(s.strip())
        elif cur:
            p.append(" ".join(cur))
            cur = []
    return p + ([" ".join(cur)] if cur else [])


def _kilit_say(par, belirtecler):
    return sum(all(any(a in p for a in t.split("|")) for t in belirtecler) for p in par)


def _kilitler(on, y, dil, et):
    """L1-L4+L6 `### 2.2.1`de, L5 `### 2.2`de TEK yerde (duz yazi paragrafi); baska bolumde TEKRAR YOK."""
    par, s = _paragraflar(et), []
    for k, (hedef, d) in F.KILIT.items():
        n = _kilit_say(par, d[dil])
        s += [f"{on}: kilit {k} yok"] if (y == hedef and n == 0) else []
        s += [f"{on}: kilit {k} {n} yerde (TEK olmalı)"] if (y == hedef and n > 1) else []
        s += [f"{on}: kilit {k} bu bölümde de var (yalnız {hedef.upper()}'te olmalı)"] if (y in ("y2", "y3") and y != hedef and n > 0) else []
    return s


def _blok_esit(bol, y):
    try:
        b = {dil: O.blok_cikar(_yazi(bol[y, dil], True), F.BETIK[y]) for dil in ("tr", "en")}
    except (KeyError, ValueError) as e:
        return [f"{F.BETIK[y]} bloğu: {str(e)[:60]}"]
    return [] if b["tr"] == b["en"] else [f"{F.BETIK[y]} bloğu TR ve EN'de bayt eşit değil"]


def _sira(oku):
    """Bolum SIRASI (esikler.md EK 2): `### 2.2`, `### 2.2.1`den ONCE; T2a, `## T2` ile `## T3` ARASINDA (her iki dilde)."""
    s = {"Y1": [], "Y3": []}
    for dil in ("tr", "en"):
        for y, dosya, kosul in (("Y1", F.DOSYA["y1"], (("## T2 ", F.BASLIK["y1"][dil]), (F.BASLIK["y1"][dil], "## T3 "))), ("Y3", F.DOSYA["y3"], ((F.BASLIK["y2"][dil], F.BASLIK["y3"][dil]),))):
            try:
                satir = [x.rstrip() for x, t in etiketle(oku(dil, "references/" + dosya).splitlines()) if t == 0]
            except (OSError, ValueError):
                continue
            ilk = lambda b: next((i for i, x in enumerate(satir) if x == b or (b.endswith(" ") and x.startswith(b))), None)
            s[y] += [f"{dil} {y}: bölüm sırası bozuk ({a.strip()!r} → {b.strip()!r})" for a, b in kosul if None not in (ilk(a), ilk(b)) and ilk(a) > ilk(b)]
    return s


def _skill_t2(oku):
    s = []
    for dil in ("tr", "en"):
        try:
            satir = next((x for x in oku(dil, "SKILL.md").splitlines() if x.startswith("| T2 |")), "")
        except (OSError, ValueError) as e:
            s.append(f"{dil}: SKILL.md okunamadı ({type(e).__name__})")
            continue
        s += [f"{dil}: SKILL.md T2 satırında {t!r} yok" for t in ("ASP.NET", "IIS", "dotnet-triyaj.sh") if t not in satir]
    return s


def metin_sorunlar(oku):
    """oku(dil, ad) -> metin (OSError atabilir). Donus {'Y1','Y2','Y3': [sorun]}; eksik dosya/bolum sorun sayilir (cokme yok)."""
    sn, bol = {"Y1": [], "Y2": [], "Y3": []}, {}
    for y, dil in itertools.product(("y1", "y2", "y3"), ("tr", "en")):
        try:
            t = oku(dil, "references/" + F.DOSYA[y])
            if chr(13) in t:
                raise ValueError("CR baytı var (CRLF)")
            bol[y, dil] = bolum_ayir(t, F.BASLIK[y][dil])
        except (OSError, ValueError) as e:
            sn[y.upper()].append(f"{dil}: {str(e)[:70]}")
    toplam = {"tr": 0, "en": 0}
    for (y, dil), et in bol.items():
        on, k = f"{dil} {y.upper()}", F.BELIRTEC[y]
        sn[y.upper()] += _belirtec(on, et, k["*"] + k[dil]) + _hijyen(on, et) + (_kilitler(on, y, dil, et) if y != "y1" else [])
        s, n = _nemesiis(on, et)
        sn[y.upper()] += s
        toplam[dil] += n
    sn["Y1"] += _skill_t2(oku) + (_blok_esit(bol, "y1") if all(("y1", d) in bol for d in ("tr", "en")) else [])
    sn["Y3"] += _blok_esit(bol, "y3") if all(("y3", d) in bol for d in ("tr", "en")) else []
    sn["Y3"] += [f"{d}: NemesIIS toplam {n} geçiş (üç bölümde en çok 3)" for d, n in toplam.items() if n > 3]
    for y, ek in _sira(oku).items():
        sn[y] += ek
    return sn


def disk_oku(kok):
    """Bayt-dogru okuma (CRLF'i universal-newline gizlemez): CR varsa ve git blob'u LF degilse ValueError (sorun sayilir)."""
    def oku(dil, ad):
        metin, kotu = O.metin_oku_lf(Path(kok) / "skills" / ("gedik-tr" if dil == "tr" else "gedik") / ad)
        if kotu:
            raise ValueError(f"{dil} {ad}: CRLF (CR bayti var)")
        return metin
    return oku


# ---------------- betik davranisi ----------------
def betik_al(kok, betik_dizin, ad):
    """(betik, sorunlar): betik_dizin verilirse dosyadan; yoksa skill'in TR ve EN bolumlerinden (BAYT ESIT olmali). Yoksa ValueError/OSError."""
    if betik_dizin:
        return (Path(betik_dizin) / ad).read_text(encoding="utf-8"), []
    y = "y1" if ad == F.BETIK["y1"] else "y3"
    b = {dil: O.blok_cikar(_yazi(bolum_ayir(disk_oku(kok)(dil, "references/" + F.DOSYA[y]), F.BASLIK[y][dil]), True), ad) for dil in ("tr", "en")}
    return b["en"], ([] if b["tr"] == b["en"] else [f"{ad} bloğu TR ve EN'de bayt eşit değil"])


def _ozet(d):
    """`d` agacinin {yol: (boyut, sha1)} ozeti (salt-okuma olcumu: kosu oncesi = kosu sonrasi)."""
    return {p.relative_to(d).as_posix(): (p.stat().st_size, hashlib.sha1(p.read_bytes()).hexdigest()) if p.is_file() else (-1, "") for p in sorted(Path(d).rglob("*"))}


def kos_fixture(betik, tur, ad, bash, ust, aile=None):
    """Fixture'i `ust/<n>` altina kurar (kardes klasor, ROOT yok/bos/tanimsiz dahil) ve betigi kosar. Donus: (cikti, meta); meta['degisti'] = kosu agaci degistirdi mi."""
    d = Path(ust) / str(next(_SAYAC))
    d.mkdir()
    env, meta = F.kur(d, ad)
    env = {"ROOT": env["ROOT"]} if tur == "b1" else {"ROOT": env["ROOT"], "FAMILY": env["FAMILY"] if aile is None else aile}
    once = _ozet(d)
    cikti = O.betik_kos(betik, {"MSYS_NO_PATHCONV": "1", **env}, bash, cwd=meta.get("cwd"))
    meta["degisti"] = _ozet(d) != once
    return cikti, meta


def kabuk_sorunlari(betik, tur, bash, ust):
    """Cagiranin `set -eu`'si betigi durdurmaz; degisken ve cd cagirana SIZMAZ (alt kabuk): cikti normal kosuyla ayni, sizinti satiri `LEAK:|same`."""
    d = Path(ust) / str(next(_SAYAC))
    d.mkdir()
    env, _ = F.kur(d, "klasik45")
    e = {"MSYS_NO_PATHCONV": "1", "ROOT": env["ROOT"], **({} if tur == "b1" else {"FAMILY": env["FAMILY"]})}
    nl = chr(10)
    sar = O.betik_kos("set -eu" + nl + "P0=$PWD" + nl + betik + nl + 'echo "LEAK:${CL:-}${CO:-}${FL:-}${REC:-}${HK:-}${W1:-}|$([ "$PWD" = "$P0" ] && echo same || echo moved)"' + nl, e, bash)
    ana, _, son = sar.rpartition("LEAK:")
    return [] if ana == O.betik_kos(betik, e, bash) and son.strip() == "|same" else [f"{tur}: set -eu altında erken çıkış ya da değişken/cd sızıntısı ({son.strip()[:30]!r})"]


def _karsilastir(on, bek, a):
    s = []
    for k, (h, parca) in bek.items():
        g = a.get(k)
        if g is None:
            s.append(f"{on}: {k} satırı yok")
            continue
        s += [f"{on}: {k} {g[0]} (beklenen {h})"] if g[0] != h else [f"{on}: {k} ayrıntısında {p!r} yok" for p in parca if p not in g[1]]
        s += [f"{on}: {k} NOT_MEASURED sebebi 5 karakterden kısa"] if g[0] == "NOT_MEASURED" and len(g[1]) < 5 else []
        s += [f"{on}: {k} {g[0]} satırı yol:satır taşımıyor"] if k in YOLLU and g[0] in ("FOUND", "OPEN", "REDUCED") and not (O.yol_satir_var(g[1]) or "absent" in g[1]) else []
    return s + [f"{on}: beklenmeyen kimlik {k}" for k in a if k not in bek]


def _cikti_hijyen(on, cikti):
    s = [f"{on}: çıktıda kanarya {k}" for k in O.kanarya_gecti(cikti, F.KANARYA)] + [f"{on}: sabit {t} numarası" for t, _ in O.sabit_numara(cikti)]
    s += [f"{on}: çıktıda istismar dizgisi"] if O.istismar_var(cikti) else []
    s += [f"{on}: yasak sözcük {m.group(0)!r}" for m in YASAK_SOZ.finditer(cikti)]
    return s + [f"{on}: sözleşme dışı satır {x[:40]!r}" for x in cikti.splitlines() if x.strip() and not SATIR_BICIM.match(x)]


def _b1(on, cikti, meta):
    a = {k: v for k, v in O.ayristir(cikti).items() if k != "family"}
    s = _karsilastir(on, {k: v for k, v in F.b1_beklenen(meta).items() if k != "family"}, a)
    f = re.search(r"^family: (\S+)(.*)$", cikti, re.M)
    if f is None or f.group(1) != meta["aile"]:
        s.append(f"{on}: family {f.group(1) if f else 'satırı yok'} (beklenen {meta['aile']})")
    elif meta["aile"] == "NOT_MEASURED" and len(f.group(2).strip()) < 5:
        s.append(f"{on}: family NOT_MEASURED sebebi 5 karakterden kısa")
    son = [x for x in cikti.splitlines() if x.strip()]
    return s + ([] if son and son[-1].startswith("family:") else [f"{on}: son satır family değil"]) + _cikti_hijyen(on, cikti)


def _b2(on, cikti, meta, aile):
    return _karsilastir(on, F.b2_beklenen(meta, aile), O.ayristir(cikti)) + _cikti_hijyen(on, cikti)


def sorunlar(betik, tur, bash, ust, hangi=None, isci=6, kabuk=False):
    """Betigi fixture kumesinde kosar, beklenenle karsilastirir; betik govdesinde ag/indirme/yazma komutu (O.yasak_komut) ve kosu agacinin degismesi de sorun. hangi: [(fixture, aile|None)] (None = tum kume). kabuk: set -eu/sizinti sinamasi. Donus: sorun listesi."""
    if hangi is None:  # None = tum kume; [] = fixture kosusu YOK (yalniz statik betik taramasi)
        hangi = [(a, None) for a in B1_KUME] if tur == "b1" else [(a, None) for a in F.FIXTURELER if a not in B2_DISI] + list(B2_EK)

    def bir(x):
        ad, aile = x
        cikti, meta = kos_fixture(betik, tur, ad, bash, ust, aile)
        on = f"{tur} {ad}" + (f"[FAMILY={aile!r}]" if aile is not None else "")
        s = _b1(on, cikti, meta) if tur == "b1" else _b2(on, cikti, meta, meta.get("aile_b2", meta["aile"]) if aile is None else aile)
        return s + ([f"{on}: kosu agaci DEGISTI (salt-okuma ihlali)"] if meta["degisti"] else [])
    with ThreadPoolExecutor(max_workers=isci) as ex:
        return [f"{tur}: yasak komut {k!r}" for k in O.yasak_komut(betik)] + [s for sl in ex.map(bir, hangi) for s in sl] + (kabuk_sorunlari(betik, tur, bash, ust) if kabuk else [])


# ---------------- kapi ----------------
def _davranis(kok, betik_dizin, bash, ust):
    """{'Y1': [...], 'Y3': [...]}: betik cikarma + davranis sorunlari."""
    sn = {}
    for y, tur in (("Y1", "b1"), ("Y3", "b2")):
        try:
            betik, s = betik_al(kok, betik_dizin, F.BETIK[y.lower()])
            sn[y] = s + sorunlar(betik, tur, bash, ust, kabuk=True)
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            sn[y] = [f"{F.BETIK[y.lower()]} alınamadı: {str(e)[:70]}"]
    return sn


def y_sonuclari(kok, betik_dizin=None):
    """{'Y1','Y2','Y3': ('PASS'|'FAIL', kanit)}. betik_dizin kipinde metin esikleri ATLANIR (Y2 yalniz metindir: ATLANDI = olculmedi). Skill dosyasi/bolum yoksa FAIL (cokme yok). bash yoksa FAIL + 'ÖLÇÜLEMEDİ'."""
    bash = O.bash_bul()
    metin = {y: [] for y in ("Y1", "Y2", "Y3")} if betik_dizin else metin_sorunlar(disk_oku(kok))
    if bash is None:
        dav = {y: [f"{OLCULEMEDI}: bash bulunamadı"] for y in ("Y1", "Y3")}
    else:
        with gecici_dizin("dotnet-", REPO) as ust:
            dav = _davranis(kok, betik_dizin, bash, ust)
    sonuc = {}
    for y in ("Y1", "Y2", "Y3"):
        s = metin[y] + dav.get(y, [])
        atla = " · metin eşikleri ÖLÇÜLEMEDİ (betik_dizin kipi: ATLANDI)" if betik_dizin else ""
        pas = {"Y1": f"triyaj: {len(B1_KUME)} fixture beklenene eşit, çıktı hijyeni 0", "Y2": "§2.2 metin eşikleri + kilit L5 + indirme yapan komut 0",
               "Y3": f"ön koşul: {len(F.FIXTURELER) - len(B2_DISI) + len(B2_EK)} koşu beklenene eşit (Core'a OPEN/REDUCED/FOUND/NONE satırı yok)"}[y]
        if not s and betik_dizin and y == "Y2":
            pas, atla = "Y2 yalnız metin eşiğidir", " (betik_dizin kipi: ÖLÇÜLEMEDİ)"
        sonuc[y] = ("FAIL", f"{len(s)} sorun: " + "; ".join(s[:3])) if s else ((OLCULEMEDI if betik_dizin else "PASS"), pas + atla)
    return sonuc


def kapi(kok=REPO):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    if O.bash_bul() is None:
        return OLCULEMEDI, "bash bulunamadı (Git Bash / bash gerekli)"
    try:
        r = y_sonuclari(kok)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return OLCULEMEDI, f"koşturulamadı: {type(e).__name__}"
    kotu = {y: k for y, (d, k) in r.items() if d != "PASS"}
    return ("FAIL", " | ".join(f"{y}: {k}" for y, k in kotu.items())) if kotu else ("PASS", " · ".join(f"{y}: {k}" for y, (_, k) in r.items()))


def oz_test_vakalari(betik_dizin=None):
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali. Mutantlar dotnet_oynat_mutant.py'de."""
    import dotnet_oynat_mutant as M
    bash = O.bash_bul()
    if not bash:
        return [("dotnet_bash_yok", True, False, "bash bulunamadı: .NET öz-testi koşamaz (ÖLÇÜLEMEDİ)")]
    try:
        v = M.vakalar(REPO, betik_dizin, bash)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return [("dotnet_betik_yok", True, False, f"betikler alınamadı ({str(e)[:60]}): kapı doğrulanamaz")]
    return v + O.oz_test_vakalari() + F.oz_test_vakalari()


def mutant_sonuclari(kok, betik_dizin=None):
    """[(ad, yakti_mi)]: betik mutantlari + metin mutantlari (hepsi yakti=True olmali). Betik skill'den ya da betik_dizin'den alinir."""
    import dotnet_oynat_mutant as M
    return M.mutant_sonuclari(kok, betik_dizin, O.bash_bul())


def pozitif_kontrol(betik_dizin=None):
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari(betik_dizin) if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "KAPI GÖRÜYOR (çağrı satırı + nm→NONE + Core-guard + eşik kaydırma + istismar + içerik + metin mutantları KIRMIZI)"))
    return 1 if sorun else 0


def _arg(ad):
    a = sys.argv[1:]
    return a[a.index(ad) + 1] if ad in a and a.index(ad) + 1 < len(a) else None


if __name__ == "__main__":
    if "--pozitif-kontrol" in sys.argv[1:]:
        sys.exit(pozitif_kontrol(_arg("--betik-dizin")))
    sonuc = y_sonuclari(Path(_arg("--kok") or REPO), _arg("--betik-dizin"))
    for y, (d, k) in sonuc.items():
        print(f"{y}: {d} — {k}")
    sys.exit(1 if any(d == "FAIL" for d, _ in sonuc.values()) else (0 if all(d == "PASS" for d, _ in sonuc.values()) else 3))  # 3 = ÖLÇÜLEMEDİ (betik_dizin kipi), PASS DEĞİL
