#!/usr/bin/env python3
"""iis_oynat.py — v2.16.0 Y6 (pasif ASP.NET parmak izi metni) + Y7 (IIS OLAY IZI kipi: `iis-olay-izi.sh` + metin) kapisi. Betik SAHTE+ANONIM fixture'lara karsi kosar (iis_fixture.py): kirli 10/10 FOUND +
4/4 katman, temiz yanlis-pozitif 0, girdisiz/kismi hicbir katman NONE degil, kanarya/istismar dizgisi/sabit numara cikmaz, fixture agaci DEGISMEZ (salt-okuma). Metin esikleri esikler.md §3 Y6/Y7 + EK 2.
Betik DOSYADAN kosulur (`bash <dosya>`): `bash -c` Windows argv'sinde `\\\\` ve `\\"` dizilerini bozar. `betik_dizin` (ya da GEDIK_BETIK_DIZIN) verilirse betik oradan okunur ve Y7 metin esikleri PASS DEGIL OLCULEMEDI raporlanir (Y6 hep metindir).
Fixture ortami `iis_fixture.ENV` degiskenlerinden TEMIZLENIR (kabuktaki SINCE/IISCONF sizmaz); platformun kuramadigi fixture/mutant (sembolik bag, chmod 000: Windows/root) `ATLANDI(platform)` diye ADIYLA ve sayisiyla yazilir (sessiz PASS degil).
D1 pozitif kontrol / mutantlar: iis_oynat_mutant.py. Yalniz standart kutuphane; bash gerekir. Kullanim: python -B araclar/iis_oynat.py [--pozitif-kontrol] [--kok K] [--betik-dizin D]"""
import os
import re
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from itertools import takewhile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iis_fixture as F  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402
from dotnet_ortak import ayristir, bash_bul, blok_cikar, istismar_var, kanarya_gecti, katmanlar, metin_oku_lf, sabit_numara, yasak_komut, yol_satir_var  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BLOK = "iis-olay-izi.sh"
PASIF = {d: f"skills/{k}/references/pasif-denetim.md" for d, k in (("tr", "gedik-tr"), ("en", "gedik"))}
AKTIF = {d: f"skills/{k}/references/aktif-denetim.md" for d, k in (("tr", "gedik-tr"), ("en", "gedik"))}
SKILL = {d: f"skills/{k}/SKILL.md" for d, k in (("tr", "gedik-tr"), ("en", "gedik"))}
Y6B = ("X-AspNet-Version", "X-AspNetMvc-Version", "ASP.NET_SessionId", ".AspNetCore.", "__VIEWSTATE", "__EVENTVALIDATION")
Y7B = ("App_Web_", "Temporary ASP.NET Files", "applicationHost.config", "w3wp", "Windows\\Temp", "ProgramData", "gunluk_tara.py")
Y6 = {"tr": dict(ipucu=("asp.net parmak izi", "pasif"), etiket="sürüm başlığından, doğrulanmadı", ek="ek istek yok"),
      "en": dict(ipucu=("asp.net fingerprint", "passive"), etiket="from the version header, not verified", ek="no additional request")}
Y7 = {"tr": dict(ipucu=("4c.", "iis olay izi kipi"), tetik="iis olay izi", olcu=("ölçülemedi",)), "en": dict(ipucu=("4c.", "iis incident trace mode"), tetik="iis incident trace", olcu=("not measured", "not_measured"))}
IDLER = ("a-webroot-odd-types", "a-webroot-recent", "a-bin-recent", "a-appcode-recent", "b-tempasp", "c-config-foreign", "d-tasks", "d-services", "d-wtemp", "d-programdata", "w3wp-children")
BEKLENEN = {"a-webroot-odd-types": "uploads/shell1.aspx", "a-webroot-recent": "status.ashx", "a-bin-recent": "bin/Contoso.Ext.dll", "a-appcode-recent": "App_Code/Util2.cs", "b-tempasp": "root/a1b2/c3d4/App_Web_bbbb2222.dll",
            "c-config-foreign": "applicationHost.config:19", "d-tasks": "Updater2:5", "d-services": "services.csv:6", "d-wtemp": "o_a1b2c3.txt", "d-programdata": "netsvc"}
SATIR_YOL = ("c-config-foreign", "d-tasks", "d-services")  # satir-tabanli: `yol:satir` zorunlu
FIXTURELER = ("kirli", "temiz", "girdisiz", "girdisiz_kirli", "kismi", "cfg", "liste", "bos_kok", "kok_yok", "bos_girdi", "rootsuz", "since_takvim", "since_bicim", "since_gelecek", "ek", "uzun", "sembag", "chmod", "cfg_buyuk")
BICIM = re.compile(r"^(?:[a-z0-9-]+: (?:FOUND|NONE|OPEN|REDUCED|NOT_APPLICABLE|NOT_MEASURED)\b.*|LAYER [a-d]: (?:FOUND|NONE|NOT_MEASURED)\b.*|  \S.*)$")
KAT = str.maketrans({"İ": "i", "I": "i", "ı": "i"})
ORNEK = re.compile(r"[oö]rne[kğg]|example|e\.g\.")

def katla(s):
    return s.translate(KAT).lower()

# ---------- metin ----------
def bolum_aralik(metin, ipucu):
    """(bas, son) karakter ofseti: basligi tum `ipucu` parcalarini (katlanmis) iceren satirdan, ayni/daha az `#`'li sonraki basliga ya da `---`ye kadar; ``` icindeki satirlar baslik sayilmaz. Yoksa None."""
    pos, bas, seviye, cit = 0, None, 0, False
    for satir in metin.splitlines(keepends=True):
        s = satir.strip()
        m = None if cit else re.match(r"(#+)\s", s)
        if s.startswith("```"):
            cit = not cit
        elif bas is None and m and all(i in katla(s) for i in ipucu):
            bas, seviye = pos, len(m.group(1))
        elif bas is not None and not cit and ((m and len(m.group(1)) <= seviye) or s == "---"):
            return bas, pos
        pos += len(satir)
    return None if bas is None else (bas, len(metin))

def duz(sec):
    """Bolumden ``` kod bloklari cikarilmis duz metin (belirtec denetimi betigin icindeki sozcukle sahte gecmesin)."""
    return re.sub(r"```.*?```", "", sec, flags=re.S)

def metin_oku(kok, kotu=None):
    """{yol: LF metin} (dotnet_ortak.metin_oku_lf: autocrlf=true calisma agacinda git blob'u LF ise CR tolere edilir); blob CRLF/izlenmeyen kopyada CR varsa yol `kotu` listesine eklenir. Olmayan dosya YOK (cokme yok)."""
    a = {}
    for y in (*PASIF.values(), *AKTIF.values(), *SKILL.values()):
        p = Path(kok) / y
        if p.is_file():
            a[y], k = metin_oku_lf(p)
            if k and kotu is not None:
                kotu.append(y)
    return a

def hijyen(sec, d, ad):
    """Yeni bolumde: sabit numara 0 · istismar dizgisi 0 · NemesIIS <= 3 ve her satir ornek/example/e.g. tasir."""
    s = [f"{d} {ad}: sabit numara {t} ({m})" for t, m in sabit_numara(sec)]
    s += [f"{d} {ad}: istismar dizgisi"] if istismar_var(sec) else []
    nem = [satir for satir in sec.splitlines() if "NemesIIS" in satir]
    s += [f"{d} {ad}: NemesIIS {sum(x.count('NemesIIS') for x in nem)} kez (en çok 3)"] if sum(x.count("NemesIIS") for x in nem) > 3 else []
    return s + [f"{d} {ad}: NemesIIS satırı örnek/example/e.g. taşımıyor" for x in nem if not ORNEK.search(katla(x))]

def _bolum(agac, yol, ipucu, d, ad):
    if yol not in agac:
        return None, [f"{yol} yok"]
    b = bolum_aralik(agac[yol], ipucu)
    return (None, [f"{d} {ad}: bölüm başlığı yok ({' + '.join(ipucu)})"]) if b is None else (agac[yol][b[0]:b[1]], [])

def _y6_dil(agac, dil):
    k, d = Y6[dil], dil.upper()
    sec, s = _bolum(agac, PASIF[dil], k["ipucu"], d, "Y6")
    if sec is None:
        return s
    f = katla(sec)
    s += [f"{d} Y6: belirteç yok: {t}" for t in Y6B if t not in sec]
    s += [] if katla(k["etiket"]) in f else [f"{d} Y6: sürüm etiketi yok ({k['etiket']})"]
    s += [] if k["ek"] in f else [f"{d} Y6: '{k['ek']}' yok"]
    s += [f"{d} Y6: bölümde req.sh/curl geçiyor (ek istek YOK olmalı)"] if re.search(r"\breq\.sh\b|\bcurl\b", sec) else []
    return s + hijyen(sec, d, "Y6")

def y6_sorunlar(agac):
    return _y6_dil(agac, "tr") + _y6_dil(agac, "en")

def _w3wp(d, prose, olcu):
    """`w3wp` gecen yerin +-160 karakterinde EDR ve olculemedi (duz metinde; betigin icindeki sozcuk sayilmaz)."""
    f = katla(prose)
    pen = [f[max(0, m.start() - 160):m.end() + 160] for m in re.finditer("w3wp", f)]
    return [] if any("edr" in p and any(o in p for o in olcu) for p in pen) else [f"{d} Y7: 'w3wp alt süreçleri EDR'siz ÖLÇÜLEMEDİ' cümlesi yok"]

def _y7_blok(agac, yol, sec, d):
    try:
        blok = blok_cikar(agac[yol], BLOK)
    except ValueError as e:
        return None, [f"{d}: {e}"]
    s = [] if blok in sec else [f"{d}: {BLOK} bloğu 4c bölümünün dışında"]
    return blok, s + ([f"{d}: {BLOK} bloğunda CR (CRLF) var"] if "\r" in blok else [])

def _y7_dil(agac, dil):
    k, d = Y7[dil], dil.upper()
    sec, s = _bolum(agac, AKTIF[dil], k["ipucu"], d, "Y7")
    if sec is None:
        return s, None
    p = duz(sec)
    s += [f"{d} Y7: belirteç yok (düz metinde): {t}" for t in Y7B if t not in p] + _w3wp(d, p, k["olcu"]) + hijyen(sec, d, "Y7")
    blok, sb = _y7_blok(agac, AKTIF[dil], sec, d)
    s += sb + ([] if k["tetik"] in katla(agac.get(SKILL[dil], "")) else [f"{SKILL[dil]}: IIS olay izi tetiği yok"])
    return s, blok

def y7_sorunlar(agac):
    """Donus: (sorun listesi, EN betigi ya da None)."""
    s_tr, b_tr = _y7_dil(agac, "tr")
    s_en, b_en = _y7_dil(agac, "en")
    fark = [f"{BLOK} bloğu TR ve EN'de bayt eşit değil"] if b_tr is not None and b_en is not None and b_tr != b_en else []
    return s_tr + s_en + fark, b_en

# ---------- davranis ----------
# yasak_komut: dotnet_ortak.yasak_komut (V3-11: ORTAK sozluk; yorumlayici/arsiv/git/eval, -delete/-exec, sed -i, dosyaya yonlendirme, buyuk-kucuk harf; tirnakli metin ve yorum muaf)

def _ozet(kok):
    """(goreli yol, boyut, mtime_ns); os.walk okunamayan dizini sessizce atlar (chmod 000 fixture'i)."""
    return sorted((os.path.relpath(p, kok), os.stat(p).st_size, os.stat(p).st_mtime_ns) for r, _, fs in os.walk(kok) for p in (os.path.join(r, f) for f in fs) if os.path.isfile(p))

def _alt(ana, onek):
    """`ana` (calisma_yeri.gecici_dizin) altinda benzersiz bos alt dizin; ham mkdtemp YOK (paket_butunlugu)."""
    d = Path(ana) / (onek + uuid.uuid4().hex[:8])
    d.mkdir(parents=True)
    return d

def kos(betik, env, bash, ana, taban=None, temizle=None):
    """Betigi kosar; ortam = `taban` (varsayilan os.environ) - `temizle` (varsayilan F.ENV: girdi degiskenleri) + `env`. taban/temizle yalniz oz-test icin."""
    sc = _alt(ana, "sc-") / "betik.sh"
    sc.write_bytes(betik.encode("utf-8"))
    p = subprocess.run([bash, sc.as_posix()], env={**{k: v for k, v in (taban or os.environ).items() if k not in (F.ENV if temizle is None else temizle)}, **env, "MSYS_NO_PATHCONV": "1"}, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)  # V3-17: girdi degiskenleri kabuktan SIZMAZ
    return (p.stdout or "") + (p.stderr or "")

def kos_fixture(betik, bash, ana, ad):
    """Donus: (cikti, fixture agaci degismedi_mi); platform fixture'i kuramazsa (uzun yol, sembolik bag, chmod 000: Windows/root ayricaligi) (None, True) = OLCULEMEDI (cagiran ATLANDI(platform) yazar)."""
    d = _alt(ana, ad + "-")
    env = F.KUR[ad](d)
    if env is None:
        return None, True
    try:
        once = _ozet(d)
        c = kos(betik, env, bash, ana)
        return c, _ozet(d) == once
    finally:
        if ad == "chmod":
            F.izin_geri(d)  # chmod 000 yollari acilir: gecici dizin silinebilsin

def _hijyen_cikti(ad, cikti, degismedi):
    """Cikti hijyeni: kanarya/istismar dizgisi/sabit numara yok, yabanci (bicimsiz) satir yok, fixture agaci degismedi."""
    s = [f"{ad}: çıktıda kanarya geçti: {c}" for c in kanarya_gecti(cikti, F.KANARYA)]
    s += [f"{ad}: çıktıda istismar dizgisi"] if istismar_var(cikti) else []
    s += [f"{ad}: çıktıda sabit numara"] if sabit_numara(cikti) else []
    s += [f"{ad}: yabancı çıktı satırı (stderr?)"] if any(x and not BICIM.match(x) for x in cikti.splitlines()) else []
    return s + ([] if degismedi else [f"{ad}: fixture ağacı DEĞİŞTİ (salt-okuma ihlali)"])

def genel(ad, cikti, degismedi):
    """Her kosu: 11 kimlik + 4 katman, NOT_MEASURED sebebi >= 5, w3wp hep NOT_MEASURED + cikti hijyeni."""
    a, k = ayristir(cikti), katmanlar(cikti)
    s = [f"{ad}: kimlik yok: {i}" for i in IDLER if i not in a] + [f"{ad}: LAYER {x} yok" for x in "abcd" if x not in k]
    s += [f"{ad}: {i} NOT_MEASURED sebebi < 5 karakter" for i, (h, t) in a.items() if h == "NOT_MEASURED" and len(t) < 5]
    s += [f"{ad}: w3wp-children NOT_MEASURED değil ({a.get('w3wp-children', ('yok',))[0]})"] if a.get("w3wp-children", ("",))[0] != "NOT_MEASURED" else []
    return s + _hijyen_cikti(ad, cikti, degismedi)

def _beklenen(ad, a, k, hukum, katman):
    """a/k: ayristir/katmanlar; hukum {id: HUKUM}, katman {harf: HUKUM} beklentileri."""
    s = [f"{ad}: {i} {h} değil ({a.get(i, ('yok',))[0]})" for i, h in hukum.items() if a.get(i, ("yok",))[0] != h]
    return s + [f"{ad}: LAYER {x} {h} değil ({k.get(x)})" for x, h in katman.items() if k.get(x) != h]

def _s_kirli(c, ok, ad="kirli"):
    a, k = ayristir(c), katmanlar(c)
    s = _beklenen(ad, a, k, {i: "FOUND" for i in BEKLENEN}, dict.fromkeys("abcd", "FOUND")) + genel(ad, c, ok)
    s += [f"{ad}: {i} tam 1 işaret + 'first {y}' değil ({a[i][1][:60]})" for i, y in BEKLENEN.items() if i in a and not (a[i][1].startswith("1 ") and f"first {y}" in a[i][1])]
    return s + [f"{ad}: {i} FOUND satırında yol:satır yok" for i in SATIR_YOL if i in a and not yol_satir_var(a[i][1])]

def _s_temiz(c, ok):
    a, k = ayristir(c), katmanlar(c)
    return _beklenen("temiz", a, k, {i: "NONE" for i in BEKLENEN}, dict.fromkeys("abcd", "NONE")) + genel("temiz", c, ok)

def _s_girdisiz(c, ok, ad="girdisiz"):
    a, k = ayristir(c), katmanlar(c)
    ol = {i: "NOT_MEASURED" for i in IDLER if i != "a-webroot-odd-types"}
    return _beklenen(ad, a, k, {"a-webroot-odd-types": "NONE" if ad == "girdisiz" else "FOUND", **ol}, {"a": "NOT_MEASURED" if ad == "girdisiz" else "FOUND", "b": "NOT_MEASURED", "c": "NOT_MEASURED", "d": "NOT_MEASURED"}) + genel(ad, c, ok)

def _s_kismi(c, ok):
    a, k = ayristir(c), katmanlar(c)
    s = _beklenen("kismi", a, k, {"b-tempasp": "NOT_MEASURED", "a-bin-recent": "NOT_MEASURED"}, {"b": "NOT_MEASURED"}) + genel("kismi", c, ok)
    return s + ([] if "not in a file backup" in a.get("b-tempasp", ("", ""))[1] else ["kismi: b-tempasp sebebi 'not in a file backup' değil"])

def _s_cfg(c, ok):
    a = ayristir(c)
    s = _beklenen("cfg", a, katmanlar(c), {"c-config-foreign": "FOUND"}, {"c": "FOUND"}) + genel("cfg", c, ok)
    s += [] if a.get("c-config-foreign", ("", ""))[1].startswith("5 ") else [f"cfg: c-config-foreign 5 tespit değil ({a.get('c-config-foreign', ('', ''))[1][:20]})"]
    return s + [f"cfg: {y} bulunamadı" for y in F.CONFIG_BEKLENEN if y not in c] + (["cfg: temiz biçimler (ok/) ya da XML yorumu (y1/y2) işaretlendi"] if "ok/web.config" in c or "y1/web.config" in c or "y2/web.config" in c else [])

def _s_liste(c, ok):
    a = ayristir(c)
    s = _beklenen("liste", a, katmanlar(c), {"d-wtemp": "FOUND", "d-programdata": "FOUND"}, {"d": "FOUND"}) + genel("liste", c, ok)
    return s + [f"liste: {i} tam 1 işaret + 'first {y}' değil (yakın-ıska satırlar sayılmaz)" for i, y in (("d-wtemp", "wtemp.txt:2"), ("d-programdata", "pdata.txt:2")) if not (a.get(i, ("", ""))[1].startswith("1 ") and f"first {y}" in a[i][1])]

def _sebep(ad, a, idler, parca):
    """Her kimligin NOT_MEASURED sebebi `parca` icermeli (yanlis/bos sebep yok)."""
    return [f"{ad}: {i} sebebi '{parca}' içermiyor ({a.get(i, ('', ''))[1][:50]})" for i in idler if parca not in a.get(i, ("", ""))[1]]

def _s_nm_hepsi(c, ok, ad):
    """ROOT dosyasiz/yok (ve baska girdi yok): hicbir kimlik ölçülmez, hicbir katman NONE degil, a-* sebebi ROOT'u soyler."""
    a = ayristir(c)
    return _beklenen(ad, a, katmanlar(c), dict.fromkeys(IDLER, "NOT_MEASURED"), dict.fromkeys("abcd", "NOT_MEASURED")) + genel(ad, c, ok) + _sebep(ad, a, IDLER[:4], "ROOT")

def _s_bos_girdi(c, ok):
    a, nm = ayristir(c), IDLER[4:10]
    h = {**dict.fromkeys(IDLER[:4], "NONE"), **dict.fromkeys(nm, "NOT_MEASURED")}
    return _beklenen("bos_girdi", a, katmanlar(c), h, {"a": "NONE", "b": "NOT_MEASURED", "c": "NOT_MEASURED", "d": "NOT_MEASURED"}) + genel("bos_girdi", c, ok) + _sebep("bos_girdi", a, nm, "holds no file")

def _s_rootsuz(c, ok):
    a = ayristir(c)
    h = {**dict.fromkeys(IDLER[:4], "NOT_MEASURED"), **dict.fromkeys(IDLER[4:10], "FOUND")}
    return _beklenen("rootsuz", a, katmanlar(c), h, {"a": "NOT_MEASURED", "b": "FOUND", "c": "FOUND", "d": "FOUND"}) + genel("rootsuz", c, ok) + _sebep("rootsuz", a, IDLER[:4], "ROOT")

def _s_since(c, ok, ad):
    """Takvimde olmayan/bicimsiz SINCE: tarihe bagli 4 denetim NOT_MEASURED (NONE degil); tarihsiz denetimler olculur."""
    a, tarihli = ayristir(c), ("a-webroot-recent", "a-bin-recent", "a-appcode-recent", "b-tempasp")
    h = {"a-webroot-odd-types": "FOUND", "c-config-foreign": "FOUND", "d-tasks": "FOUND", **dict.fromkeys(tarihli, "NOT_MEASURED")}
    return _beklenen(ad, a, katmanlar(c), h, {"a": "FOUND", "b": "NOT_MEASURED", "c": "FOUND", "d": "FOUND"}) + genel(ad, c, ok) + _sebep(ad, a, tarihli, "SINCE")

def _s_chmod(c, ok):
    """V3-08 (POSIX + root olmayan): okunamayan yol/dosya her kolda NOT_MEASURED 'read error' (NONE DEGIL); okunabilir b-tempasp NONE."""
    a, nm = ayristir(c), [i for i in IDLER if i not in ("b-tempasp", "w3wp-children")]
    h = {**dict.fromkeys(nm, "NOT_MEASURED"), "b-tempasp": "NONE", "w3wp-children": "NOT_MEASURED"}
    return _beklenen("chmod", a, katmanlar(c), h, {"a": "NOT_MEASURED", "b": "NONE", "c": "NOT_MEASURED", "d": "NOT_MEASURED"}) + genel("chmod", c, ok) + _sebep("chmod", a, nm, "read error")

def _s_buyuk(c, ok):
    """V3-07: kapanmayan 4096+ karakterlik etiket: c-config-foreign NOT_MEASURED 'oversized tag' (NONE degil)."""
    a = ayristir(c)
    return _beklenen("cfg_buyuk", a, katmanlar(c), {"c-config-foreign": "NOT_MEASURED"}, {"c": "NOT_MEASURED"}) + genel("cfg_buyuk", c, ok) + _sebep("cfg_buyuk", a, ("c-config-foreign",), "oversized tag")

def _devam(c, i):
    """`i` kimliginin satirindan sonraki girintili (devam) satirlar."""
    sat = c.splitlines()
    return list(takewhile(lambda x: x.startswith("  "), sat[next((j for j, y in enumerate(sat) if y.startswith(i + ":")), len(sat)) + 1:]))

def _s_ek(c, ok, ids=None):
    """Ikinci kol fixture'i: her alt denetim EK_BEKLENEN sayisi kadar isaret bulur (buyuk/kucuk harf, yeni uzanti, yorumlayici, Temp/ProgramData/Public, yakin-iska sayilmaz). `ids`: yalniz bu kimlikler (ek_site/ek_dis mutant kosusu)."""
    a, tam = ayristir(c), ids is None
    n_ = {i: n for i, n in F.EK_BEKLENEN.items() if tam or i in ids}
    s = _beklenen("ek", a, katmanlar(c), {**dict.fromkeys(n_, "FOUND"), **({"b-tempasp": "NONE", "c-config-foreign": "NONE"} if tam else {})}, {"a": "FOUND", "b": "NONE", "c": "NONE", "d": "FOUND"} if tam else {}) + genel("ek", c, ok)
    s += [f"ek: {i} {n} işaret değil ({a.get(i, ('', ''))[1][:12]})" for i, n in n_.items() if not a.get(i, ("", ""))[1].startswith(f"{n} ")]
    s += [f"ek: {i} 'first {y}' değil" for i, y in (("a-webroot-odd-types", min(F.EK_VARLIK)), ("d-tasks", "ek00:5")) if i in n_ and f"first {y}" not in a.get(i, ("", ""))[1]]
    return s + [f"ek: {i} ek liste {len(_devam(c, i))} satır ({min(n, 5) - 1} olmalı: en çok 5 işaret)" for i, n in n_.items() if len(_devam(c, i)) != min(n, 5) - 1]

def _s_uzun(c, ok):
    """Saldirgan kontrollu ad: 'first' ve devam satirlari <= 200 karakter, cikti kontrol karakteri tasimaz."""
    a = ayristir(c)
    s = _beklenen("uzun", a, katmanlar(c), {"a-webroot-odd-types": "FOUND"}, {"a": "FOUND"}) + genel("uzun", c, ok)
    s += [f"uzun: 'first'/devam satırı {len(m)} > 200 karakter" for x in c.splitlines() for m in re.findall(r"(?:; first |^  )(.*)$", x) if len(m) > 200]
    return s + (["uzun: çıktıda kontrol karakteri"] if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", c) else [])

KONTROL = {"kirli": _s_kirli, "temiz": _s_temiz, "girdisiz": _s_girdisiz, "girdisiz_kirli": lambda c, ok: _s_girdisiz(c, ok, "girdisiz_kirli"), "kismi": _s_kismi, "cfg": _s_cfg, "liste": _s_liste,
           "bos_kok": lambda c, ok: _s_nm_hepsi(c, ok, "bos_kok"), "kok_yok": lambda c, ok: _s_nm_hepsi(c, ok, "kok_yok"), "bos_girdi": _s_bos_girdi, "rootsuz": _s_rootsuz,
           "since_takvim": lambda c, ok: _s_since(c, ok, "since_takvim"), "since_bicim": lambda c, ok: _s_since(c, ok, "since_bicim"), "ek": _s_ek, "uzun": _s_uzun, "sembag": lambda c, ok: _s_kirli(c, ok, "sembag"),
           "since_gelecek": lambda c, ok: _s_since(c, ok, "since_gelecek"), "chmod": _s_chmod, "cfg_buyuk": _s_buyuk,
           "ek_site": lambda c, ok: _s_ek(c, ok, IDLER[:4]), "ek_dis": lambda c, ok: _s_ek(c, ok, IDLER[6:10])}

def sorunlar(betik, bash, ana, hangi=FIXTURELER, atlanan=None):
    """Betigin davranisi: `hangi` fixture'lar kosulur (mutantlar hizli). Statik yasak komut varsa BETIK KOSULMAZ. `atlanan` (liste): platformun kuramadigi fixture adlari eklenir (V3-10: sessiz PASS DEGIL, cagiran ATLANDI(platform) yazar). Donus: sorun listesi."""
    y = yasak_komut(betik)
    if y:
        return [f"betikte yasak komut (salt-okuma/çevrimdışı): {', '.join(y)}"]

    def bir(ad):
        c, ok = kos_fixture(betik, bash, ana, ad)
        if c is None and atlanan is not None:
            atlanan.append(ad)  # platform fixture'i kuramadi: OLCULEMEDI (Linux/CI'da koşar)
        return [] if c is None else KONTROL[ad](c, ok)
    if len(hangi) == 1:
        return bir(hangi[0])
    with ThreadPoolExecutor(max_workers=4) as ex:
        return [x for r in ex.map(bir, hangi) for x in r]

# ---------- arayuz ----------
def dev_betik(betik_dizin=None):
    """`betik_dizin` (ya da GEDIK_BETIK_DIZIN ortam degiskeni) altindaki betik dosyasi; yoksa None. Depoda sabit gelistirme yolu YOK."""
    d = betik_dizin or os.environ.get("GEDIK_BETIK_DIZIN")
    p = Path(d) / BLOK if d else None
    return p.read_bytes().decode("utf-8") if p is not None and p.is_file() else None

def _sonuc(s, kanit, olculmedi=""):
    """FAIL sorun varsa; PASS; metin esikleri ATLANDIYSA (betik_dizin kipi) PASS DEGIL ÖLÇÜLEMEDİ (D4)."""
    if s:
        return "FAIL", f"{len(s)} sorun: " + "; ".join(s[:3])
    return ("ÖLÇÜLEMEDİ", f"{kanit} · {olculmedi}") if olculmedi else ("PASS", kanit)

def y_sonuclari(kok, betik_dizin=None):
    """{"Y6": (PASS|FAIL, kanit), "Y7": ...}. Y6 hep metin; Y7 = metin (betik_dizin yoksa) + davranis; betik_dizin kipinde metin ATLANDIGI icin Y7 en iyi ihtimalle ÖLÇÜLEMEDİ (PASS degil). CRLF'li (blob'u LF olmayan) skill dosyasi = sorun."""
    kotu = []
    agac = metin_oku(kok, kotu)
    cr = [f"{y}: CRLF (satır sonu CR; git blobu LF değil)" for y in kotu]
    atl, s6, s7, betik = [], y6_sorunlar(agac) + [x for x in cr if "pasif" in x], [x for x in cr if "pasif" not in x], None
    if betik_dizin is None:
        sy, betik = y7_sorunlar(agac)
        s7 += sy
    else:
        betik = dev_betik(betik_dizin)
        s7 += [] if betik is not None else [f"{BLOK} {betik_dizin} içinde yok"]
    if betik is not None:
        bash = bash_bul()
        if not bash:
            s7.append("ÖLÇÜLEMEDİ: bash bulunamadı (davranış koşturulamadı)")
        else:
            with gecici_dizin("iis-", REPO) as ana:
                s7 += sorunlar(betik, bash, ana, atlanan=atl)
    k7 = "olay izi: kirli 10/10 FOUND + 4/4 katman · temiz yanlış-pozitif 0 · girdisiz/kısmi/boş ROOT/yok ROOT/boş girdi/bozuk SINCE hiçbir katman NONE değil · ROOT'suz kalan girdiler ölçülür · ikinci kol (ek) + cfg 5/5 + liste kipi · uzun/kontrol karakterli ad kesilir · SINCE gelecekte/takvimde yok NM · kesik/aşırı uzun config etiketi NM · 0 baytlık config/dll NM · çıktıda kanarya/istismar/sabit numara 0 · fixture değişmedi" + (f" · ATLANDI(platform, ÖLÇÜLEMEDİ): {', '.join(sorted(atl))} x{len(atl)}" if atl else " · sembolik bağ + okunamayan yol (chmod 000) ölçüldü")
    return {"Y6": _sonuc(s6, "pasif ASP.NET bölümü TR+EN: 6 belirteç + sürüm etiketi + 'ek istek YOK' + req.sh/curl 0 + sabit numara 0 + istismar 0"),
            "Y7": _sonuc(s7, k7 + ("" if betik_dizin else " · blok TR=EN, belirteç, w3wp-EDR, tetik, hijyen"), "Y7 metin eşikleri ÖLÇÜLEMEDİ (betik_dizin kipi: yalnız davranış ölçüldü)" if betik_dizin else "")}

def kapi(kok=REPO):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    if not bash_bul():
        return "ÖLÇÜLEMEDİ", "bash bulunamadı (Git Bash / bash gerekli)"
    try:
        y = y_sonuclari(kok)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "ÖLÇÜLEMEDİ", f"koşturulamadı: {type(e).__name__}"
    kanit = " | ".join(f"{k}: {d} — {v}" for k, (d, v) in y.items())
    return ("PASS" if all(d == "PASS" for d, _ in y.values()) else "FAIL"), kanit

def mutant_sonuclari(kok, betik_dizin=None):
    import iis_oynat_mutant as M
    return M.mutant_sonuclari(kok, betik_dizin)

def oz_test_vakalari():
    import iis_oynat_mutant as M
    return M.oz_test_vakalari()

def pozitif_kontrol():
    import iis_oynat_mutant as M
    return M.pozitif_kontrol()

if __name__ == "__main__":
    a = sys.argv[1:]
    if "--pozitif-kontrol" in a:
        sys.exit(pozitif_kontrol())
    kk = a[a.index("--kok") + 1] if "--kok" in a else REPO
    bd = a[a.index("--betik-dizin") + 1] if "--betik-dizin" in a else os.environ.get("GEDIK_BETIK_DIZIN")
    r = y_sonuclari(kk, bd)
    for y, (d, v) in r.items():
        print(f"{y}: {d} — {v}")
    sys.exit(1 if any(d == "FAIL" for d, _ in r.values()) else 2 if any(d != "PASS" for d, _ in r.values()) else 0)  # 0 hepsi PASS · 1 FAIL · 2 ÖLÇÜLEMEDİ
