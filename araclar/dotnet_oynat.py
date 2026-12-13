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
           "core-netcoreapp31", "core-coklu-hedef", "statik-js", "statik-yorumlu-systemweb", "webconfig-yalniz", "kardes-tuzak", "root-yok", "root-bos", "root-dosyasiz", "root-yalniz-bin", "root-tanimsiz",
           "core-yayin-linux", "core-yayin-deps", "yayin-net-yalniz", "appsettings-yalniz", "sln-yalniz", "packages-lock-yalniz", "statik-php", "statik-asp", "webconfig-yorum-yalniz", "statik-yorum-cok-satir",
           "klasik-csproj-guid", "klasik-iisexpress", "klasik-aspnet-paket", "klasik-master-yalniz", "klasik-svc-yalniz", "core-program-usestartup", "core-program-configurewebhost", "core-program-usekestrel",
           "klasik-utf16-be", "klasik-bom", "oku-yok-webconfig", "oku-yok-kardes", "oku-yok-dizin", "oku-yok-dizin-statik")  # son satirlar: v2.16.0 W5 (imza kollari, okunamayan yol, yayin ciktisi)
B2_DISI = ("ecp", "simpleauth", "rol-kaynak-klasoru", "core-net9", "core-net10", "core-netcoreapp31", "core-coklu-hedef", "core-webconfig-yalniz", "core-program-yalniz", "konsol-net48", "konsol-net8",
           "statik-js", "statik-yorumlu-systemweb", "webconfig-yalniz", "klasik-sdk-net48", "klasik-aspx-yalniz", "docker-core", "docker-core-platform", "dislanan-tuzak", "owa", "rdweb", "wsus",
           "core-yayin-linux", "core-yayin-deps", "yayin-net-yalniz", "appsettings-yalniz", "sln-yalniz", "packages-lock-yalniz", "statik-php", "statik-asp", "webconfig-yorum-yalniz", "statik-yorum-cok-satir",
           "klasik-csproj-guid", "klasik-iisexpress", "klasik-aspnet-paket", "klasik-master-yalniz", "klasik-svc-yalniz", "core-program-usestartup", "core-program-configurewebhost", "core-program-usekestrel",
           "oku-yok-dizin-statik")  # yalniz B1'i ilgilendirir
B2_EK = (("klasik45", ""), ("klasik45", "NOT_MEASURED"), ("klasik45", "mixed"), ("klasik45", "family: classic-aspnet"))
YASAK_SOZ = re.compile(r"(?i)\b(closed|clean|safe|secure|patched|fixed)\b|kapalı|temiz|güvenli")
SATIR_BICIM = re.compile(r"^[a-z0-9-]+: \S")
YOLLU = ("target-framework", "legacy-path-handling", "legacy-switch", "cookieless-session")
_SAYAC = itertools.count()
ATLANAN = set()  # `tur:fixture` / `mutant:ad`: platform chmod'u etkisiz (Windows, root): vaka ATLANDI(platform) — sessiz PASS DEGIL, cikti satirinda adiyla gorunur
_CHMOD = {}


def chmod_var(ust):
    """chmod 0 bu platformda dosyayi OKUNAMAZ yapiyor mu (bir kez olculur)."""
    if "v" not in _CHMOD:
        _CHMOD["v"] = O.chmod_destek(ust)
    return _CHMOD["v"]


# ---------------- metin esikleri ----------------
def _belirtec(on, et, kume):
    m = O.yazi(et)
    return [f"{on}: belirteç yok: {t!r}" for t in kume if t not in m]


def _hijyen(on, et):
    """Yeni bolumde sabit numara / istismar dizgisi / indirme yapan komut satiri / `restore` satirinda YASAK-forbidden-never yoksa sorun."""
    tum = O.yazi(et, True)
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


def _kilitler(on, y, dil, et):
    """L1-L4+L6 `### 2.2.1`de, L5 `### 2.2`de TEK yerde (duz yazi paragrafi); baska bolumde TEKRAR YOK."""
    par, s = O.paragraflar(et), []
    for k, (hedef, d) in O.KILIT.items():
        n = O.kilit_say(par, d[dil])
        s += [f"{on}: kilit {k} yok"] if (y == hedef and n == 0) else []
        s += [f"{on}: kilit {k} {n} yerde (TEK olmalı)"] if (y == hedef and n > 1) else []
        s += [f"{on}: kilit {k} bu bölümde de var (yalnız {hedef.upper()}'te olmalı)"] if (y in ("y2", "y3") and y != hedef and n > 0) else []
    return s


def _blok_esit(bol, y):
    try:
        b = {dil: O.blok_cikar(O.yazi(bol[y, dil], True), O.BETIK[y]) for dil in ("tr", "en")}
    except (KeyError, ValueError) as e:
        return [f"{O.BETIK[y]} bloğu: {str(e)[:60]}"]
    return [] if b["tr"] == b["en"] else [f"{O.BETIK[y]} bloğu TR ve EN'de bayt eşit değil"]


def _sira(oku):
    """Bolum SIRASI (esikler.md EK 2): `### 2.2`, `### 2.2.1`den ONCE; T2a, `## T2` ile `## T3` ARASINDA (her iki dilde)."""
    s = {"Y1": [], "Y3": []}
    for dil in ("tr", "en"):
        for y, dosya, kosul in (("Y1", O.DOSYA["y1"], (("## T2 ", O.BASLIK["y1"][dil]), (O.BASLIK["y1"][dil], "## T3 "))), ("Y3", O.DOSYA["y3"], ((O.BASLIK["y2"][dil], O.BASLIK["y3"][dil]),))):
            try:
                satir = [x.rstrip() for x, t in O.etiketle(oku(dil, "references/" + dosya).splitlines()) if t == 0]
            except (OSError, ValueError):
                continue
            ilk = lambda b: next((i for i, x in enumerate(satir) if x == b or (b.endswith(" ") and x.startswith(b))), None)
            s[y] += [f"{dil} {y}: bölüm sırası bozuk ({a.strip()!r} → {b.strip()!r})" for a, b in kosul if None not in (ilk(a), ilk(b)) and ilk(a) > ilk(b)]
    return s


def _skill(oku):
    """SKILL.md satirlari (T2/T3/T4/T6/T8, Serit B, olay izi) ve triyaj T3/T4/T6/T8 bolumleri belirtecleri (V1-15, V5-06, V5-07, V5-09)."""
    s = []
    for dil in ("tr", "en"):
        try:
            skill, tri = oku(dil, "SKILL.md").splitlines(), oku(dil, "references/" + O.DOSYA["y1"])
        except (OSError, ValueError) as e:
            s.append(f"{dil}: SKILL.md/triyaj okunamadı ({type(e).__name__})")
            continue
        for onek, kume in {**O.BELIRTEC_SKILL["*"], **O.BELIRTEC_SKILL[dil]}.items():
            satir = next((x for x in skill if x.startswith(onek)), "")
            s += [f"{dil}: SKILL.md {onek!r} satırında {t!r} yok" for t in kume if t not in satir]
        for no, kume in O.BELIRTEC_T.items():
            bas = next((x.rstrip() for x in tri.splitlines() if x.startswith(f"## {no} ")), None)
            govde = O.yazi(O.bolum_ayir(tri, bas), True) if bas else ""
            s += [f"{dil}: triyaj {no} bölümünde {t!r} yok" for t in kume if t not in govde]
    return s


def metin_sorunlar(oku):
    """oku(dil, ad) -> metin (OSError atabilir). Donus {'Y1','Y2','Y3': [sorun]}; eksik dosya/bolum sorun sayilir (cokme yok)."""
    sn, bol = {"Y1": [], "Y2": [], "Y3": []}, {}
    for y, dil in itertools.product(("y1", "y2", "y3"), ("tr", "en")):
        try:
            t = oku(dil, "references/" + O.DOSYA[y])
            if chr(13) in t:
                raise ValueError("CR baytı var (CRLF)")
            bol[y, dil] = O.bolum_ayir(t, O.BASLIK[y][dil])
        except (OSError, ValueError) as e:
            sn[y.upper()].append(f"{dil}: {str(e)[:70]}")
    toplam = {"tr": 0, "en": 0}
    for (y, dil), et in bol.items():
        on, k = f"{dil} {y.upper()}", O.BELIRTEC[y]
        sn[y.upper()] += _belirtec(on, et, k["*"] + k[dil]) + _hijyen(on, et) + (_kilitler(on, y, dil, et) if y != "y1" else [])
        s, n = _nemesiis(on, et)
        sn[y.upper()] += s
        toplam[dil] += n
    sn["Y1"] += _skill(oku) + (_blok_esit(bol, "y1") if all(("y1", d) in bol for d in ("tr", "en")) else [])
    sn["Y3"] += _blok_esit(bol, "y3") if all(("y3", d) in bol for d in ("tr", "en")) else []
    sn["Y3"] += [f"{d}: NemesIIS toplam {n} geçiş (üç bölümde en çok 3)" for d, n in toplam.items() if n > 3]
    for y, ek in _sira(oku).items():
        sn[y] += ek
    return sn


def boyut_sorunu(betik, tur):
    """Skill'deki her betik blogu <= O.BETIK_TAVAN bayt (`bash -c <uzun metin>` Windows'ta ~8180'de keser; V1-14)."""
    n = len(betik.replace("\r\n", "\n").rstrip("\n").encode("utf-8"))
    return [f"{tur}: betik {n} bayt > {O.BETIK_TAVAN} (tavan)"] if n > O.BETIK_TAVAN else []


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
    y = "y1" if ad == O.BETIK["y1"] else "y3"
    b = {dil: O.blok_cikar(O.yazi(O.bolum_ayir(disk_oku(kok)(dil, "references/" + O.DOSYA[y]), O.BASLIK[y][dil]), True), ad) for dil in ("tr", "en")}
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
    O.chmod_islem(d / ad, meta, True)  # yollar fixture kokune gore
    try:
        cikti = O.betik_kos(betik, {"MSYS_NO_PATHCONV": "1", **env}, bash, cwd=meta.get("cwd"))
    finally:
        O.chmod_islem(d / ad, meta, False)  # silinebilsin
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


def _aile_satiri(on, meta, f):
    """`family:` satiri: aile + SEBEP dizgesi (V5-16): `(T2 .NET: NO)` ibaresi YALNIZ 'imza yok' sebebinde; meta['sebep'] o sebepte gececek alt dizge."""
    if f is None or f.group(1) != meta["aile"]:
        return [f"{on}: family {f.group(1) if f else 'satırı yok'} (beklenen {meta['aile']})"]
    sb, r = meta.get("sebep"), f.group(2)
    return ([f"{on}: family sebebinde {sb!r} yok"] if sb and sb not in r else []) + ([f"{on}: {F.NO!r} ibaresi yalnız 'imza yok' sebebinde olmalı (V5-16)"] if (F.NO in r) != (sb == F.NO) else []) \
        + ([f"{on}: family NOT_MEASURED sebebi 5 karakterden kısa"] if meta["aile"] == "NOT_MEASURED" and len(r.strip()) < 5 else [])


def _b1(on, cikti, meta):
    a = {k: v for k, v in O.ayristir(cikti).items() if k != "family"}
    s = _karsilastir(on, {k: v for k, v in F.b1_beklenen(meta).items() if k != "family"}, a) + _aile_satiri(on, meta, re.search(r"^family: (\S+)(.*)$", cikti, re.M))
    son = [x for x in cikti.splitlines() if x.strip()]
    return s + ([] if son and son[-1].startswith("family:") else [f"{on}: son satır family değil"]) + _cikti_hijyen(on, cikti)


def _b2(on, cikti, meta, aile):
    return _karsilastir(on, F.b2_beklenen(meta, aile), O.ayristir(cikti)) + _cikti_hijyen(on, cikti)


def tum_kume(tur):
    """[(fixture, aile|None)]: B1 = B1_KUME; B2 = B2'ye uygun tum fixture'lar + B2_EK (ayni fixture'a verilen baska FAMILY degerleri)."""
    return [(a, None) for a in B1_KUME] if tur == "b1" else [(a, None) for a in F.FIXTURELER if a not in B2_DISI] + list(B2_EK)


def atla(tur, ad, ust):
    """chmod'u etkisiz platformda (Windows, root) chmod fixture'i ATLANDI(platform): sessiz PASS degil, adiyla kayda girer."""
    ata = ad in F.CHMOD_GEREKEN and not chmod_var(ust)
    if ata:
        ATLANAN.add(f"{tur}:{ad}")
    return ata


def sorunlar(betik, tur, bash, ust, hangi=None, isci=6, kabuk=False):
    """Betigi fixture kumesinde kosar, beklenenle karsilastirir; betik govdesinde ag/indirme/yazma komutu (O.yasak_komut) ve kosu agacinin degismesi de sorun. hangi: [(fixture, aile|None)] (None = tum kume). kabuk: set -eu/sizinti sinamasi. Donus: sorun listesi."""
    hangi = tum_kume(tur) if hangi is None else hangi  # None = tum kume; [] = fixture kosusu YOK (yalniz statik betik taramasi)

    def bir(x):
        ad, aile = x
        if atla(tur, ad, ust):
            return []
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
            betik, s = betik_al(kok, betik_dizin, O.BETIK[y.lower()])
            sn[y] = s + sorunlar(betik, tur, bash, ust, kabuk=True) + boyut_sorunu(betik, tur)
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            sn[y] = [f"{O.BETIK[y.lower()]} alınamadı: {str(e)[:70]}"]
    return sn


def _atlandi(tur):
    """ATLANDI(platform) kanit oneki: sayi + adlar (cikti satirinin BASINDA: kisaltmada kaybolmaz); atlanan yoksa bos."""
    k = sorted(a.split(":", 1)[1] for a in ATLANAN if a.startswith(tur + ":"))
    return f"ATLANDI(platform) {len(k)}: {', '.join(k)}; " if k else ""


def y_sonuclari(kok, betik_dizin=None):
    """{'Y1','Y2','Y3': ('PASS'|'FAIL', kanit)}. betik_dizin kipinde metin esikleri ATLANIR (Y2 yalniz metindir: ATLANDI = olculmedi). Skill dosyasi/bolum yoksa FAIL (cokme yok). bash yoksa FAIL + 'ÖLÇÜLEMEDİ'."""
    bash = O.bash_bul()
    ATLANAN.clear()
    metin = {y: [] for y in ("Y1", "Y2", "Y3")} if betik_dizin else metin_sorunlar(disk_oku(kok))
    if bash is None:
        dav = {y: [f"{OLCULEMEDI}: bash bulunamadı"] for y in ("Y1", "Y3")}
    else:
        with gecici_dizin("dotnet-", REPO) as ust:
            dav = _davranis(kok, betik_dizin, bash, ust)
    sonuc = {}
    for y in ("Y1", "Y2", "Y3"):
        s = metin[y] + dav.get(y, [])
        atl = _atlandi({"Y1": "b1", "Y3": "b2"}.get(y, ""))
        atla = " · metin eşikleri ÖLÇÜLEMEDİ (betik_dizin kipi: ATLANDI)" if betik_dizin else ""
        pas = {"Y1": f"{atl}triyaj: {len(B1_KUME)} fixture beklenene eşit, çıktı hijyeni 0", "Y2": "§2.2 metin eşikleri + kilit L5 + indirme yapan komut 0",
               "Y3": f"{atl}ön koşul: {len(F.FIXTURELER) - len(B2_DISI) + len(B2_EK)} koşu beklenene eşit (Core'a OPEN/REDUCED/FOUND/NONE satırı yok)"}[y]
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
