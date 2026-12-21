#!/usr/bin/env python3
"""koruma_kapisi.py — O3 KORUMA <-> GERCEK ARAC FARKI kapisi (v2.14.2, anayasa §9: iki kez isiran sinif -> CI'da mekanik kapi).
Neden: v2.14.1'de `yerel.sh` loopback kilidi URL ayristirmasini KENDI tarifimle yaziyordu; `http://kotu.example?@127.0.0.1/` kilidi geciyordu (betik `izin`,
curl ise kotu.* host'una gidiyordu) ve bunu BAGIMSIZ hakem buldu (ca3f9f7). Bu kapi karari curl'un KENDI ayristirmasiyla olcer: her tam-URL vektoru icin
(1) gonderilen `yerel.sh` calisir (karar = log.tsv `karar`), (2) AYNI URL'ye AYNI curl bayraklariyla (+ `--connect-to`, asagi) curl'un KENDI ayristirmasi olculur; betigin kendi isteklerinin hedefi: .invalid adlari + iki yerel sunucu
127.0.0.1:P ve 127.0.0.2:P; curl loopback'e gitmiyorsa betik `izin` VEREMEZ, reddedilen vektorde sunucuya 0 baglanti, `hedef` sutunu curl'un host'u olmalidir.
`/yol` vektorleri hep 127.0.0.1:P'ye gider; izin listesi disindaki secenek reddedilir; canli `req.sh` yalniz `/` ile baslayan yolu kabul eder, host'u degistirmez.
Derlem: testler/koruma/vektorler.tsv (kalici; vektor eklenir, silinmez; O40 hakem vektorleri dahil). Y14 (v2.16.0): yerel.sh isaretleyici basligi `X-Gedik-Test` -> koruma_baslik.py (72 vektore EK).
v2.16.2: orakul curl'un host'unu hata iletisinden DEGIL, `--connect-to ::127.0.0.1:P` ile sunucunun gordugu `Host` basligindan okur (koruma_sunucu.py): ad COZULMEZ, yerel DNS cevabina/suresine bagli degil; host okunamazsa VE gerekliyse vektor ÖLÇÜLEMEDİ (kapi 2).
SINIR: yalniz orakul ad cozmez, betigin/mutantin KENDI curl'u (betik `izin` verirse) .invalid adini cozer; ters bolu iceren reddedilmis satirda `hedef` curl'un host'u olmayabilir.
Kullanim (depo kokunde): python -B araclar/koruma_kapisi.py [--ref ca3f9f7 | --pozitif-kontrol]   (0 PASS, 1 FAIL, 2 olculemedi)
Yalniz standart kutuphane; yalniz 127.0.0.0/8'e baglanir; gecici dosyalar _calisma/ altinda, bitince silinir.
"""
import contextlib
import os
import re
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    with contextlib.suppress(AttributeError, ValueError):
        _s.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import koruma_baslik  # noqa: E402  (Y14)
import saha_oynat  # noqa: E402  (bash_bul)
from calisma_yeri import dizin_ac  # noqa: E402
from koruma_sunucu import Olculemedi, cift_sunucu, curl_orakul, dns_olu, kapali_port, kor_orakul, orakul_sorunlari  # noqa: E402  (v2.16.1 Y2: sunucu parcasi; v2.16.2: + orakul)

REPO = Path(__file__).resolve().parent.parent
AKTIF_EN, AKTIF_TR = "skills/gedik/references/aktif-denetim.md", "skills/gedik-tr/references/aktif-denetim.md"
VEKTOR = "testler/koruma/vektorler.tsv"


def blok(metin, bas):
    m = [x for x in re.findall(r"```bash\n(.*?)\n```", metin, re.S) if x.startswith(bas)]
    if len(m) != 1:
        raise ValueError(f"'{bas}' ile baslayan blok {len(m)} kez bulundu (1 olmali)")
    return m[0]


def vektor_oku(kok=REPO):
    v = []
    for s in (Path(kok) / VEKTOR).read_text(encoding="utf-8").split("\n"):
        if not s or s.startswith("#"):
            continue
        k = s.split("\t")
        v.append({"ad": k[0], "tur": k[1], "girdi": k[2], "beklenen": k[3], "bayrak": k[4] if len(k) > 4 else ""})
    return v


def _env():
    e = {k: v for k, v in os.environ.items() if k.lower() not in ("http_proxy", "https_proxy", "all_proxy")}
    e.update({"NO_PROXY": "127.0.0.1,127.0.0.2,localhost", "no_proxy": "127.0.0.1,127.0.0.2,localhost", "LC_ALL": "C"})
    return e


def _satirlar(yol):
    try:
        return [x.split("\t") for x in Path(yol).read_text(encoding="utf-8", errors="replace").splitlines() if x]
    except OSError:
        return []


def betik_kos(bash, ad, betik, argv, dosyalar, sayaclar, zaman=60):
    """Betigi kendi gecici dizininde calistirir. Donus: dict(rc, cikti, satir (son log.tsv satiri ya da None), a, b)."""
    kok = dizin_ac("koruma-", REPO)
    a, b = sayaclar
    try:
        (kok / ad).write_bytes(betik.encode("utf-8") + b"\n")
        for k, v in dosyalar.items():
            (kok / k).write_bytes(v.encode("utf-8"))
        a0, b0 = a.n, (b.n if b else 0)
        p = subprocess.run([bash, ad, *argv], cwd=kok, env=_env(), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=zaman)
        log = _satirlar(kok / "log.tsv")
        return {"rc": p.returncode, "cikti": (p.stdout or "") + (p.stderr or ""), "satir": log[-1] if log else None,
                "a": a.n - a0, "b": (b.n - b0) if b else 0}
    finally:
        shutil.rmtree(kok, ignore_errors=True)


def _beklenen_sorunlari(v, izin, satir, sonuc):
    s = []
    if (v["beklenen"] == "izin") != izin:
        s.append(f"{v['ad']}: betik {'izin' if izin else 'red'} verdi, beklenen {v['beklenen']} (satır: {(satir or ['yok'])[-1][:50]})")
    if not izin and sonuc["a"] + sonuc["b"] > 0:
        s.append(f"{v['ad']}: reddedildi ama sunucuya {sonuc['a'] + sonuc['b']} bağlantı gitti")
    if izin and sonuc["b"] > 0:
        s.append(f"{v['ad']}: izin verildi ve istek 127.0.0.2'ye (loopback dışı izinli hedef) gitti")
    if v["tur"] in ("yol", "req") and v["beklenen"] == "izin" and sonuc["a"] != 1:
        s.append(f"{v['ad']}: izinli yol 127.0.0.1:P'ye {sonuc['a']} bağlantı yaptı (1 olmalı)")
    return s


def degerlendir(v, sonuc, orakul):
    """Bir vektorun sorunlari (liste); Olculemedi: orakul host'u okuyamadi ve bulgu yok. sonuc: betik_kos ciktisi; orakul: curl_orakul ciktisi ya da None."""
    satir = sonuc["satir"]
    izin = bool(satir and len(satir) >= 6 and satir[5] == "izin")
    s = _beklenen_sorunlari(v, izin, satir, sonuc)
    if orakul:
        try:
            s += orakul_sorunlari(v, izin, satir, orakul)
        except Olculemedi:
            if not s:  # betik kararindan zaten bulgu varsa o durur; yoksa sessizce PASS DEGIL
                raise
    return s


def vektor_kos(v, bash, betikler, sayaclar, port, olu):
    """Tek vektoru calistirir. betikler: {'yerel': metin, 'req': metin}."""
    girdi = v["girdi"].replace("{P}", str(port)).replace("{D}", str(olu))
    a = sayaclar[0]
    if v["tur"] == "url":
        r = betik_kos(bash, "yerel.sh", betikler["yerel"], [girdi], {"base": f"http://127.0.0.1:{port}\n"}, sayaclar)
        return degerlendir(v, r, curl_orakul(bash, girdi, sayaclar, _env()))
    if v["tur"] == "yol":
        r = betik_kos(bash, "yerel.sh", betikler["yerel"], [girdi], {"base": f"http://127.0.0.1:{port}\n"}, sayaclar)
        return degerlendir(v, r, curl_orakul(bash, f"http://127.0.0.1:{port}{girdi}", sayaclar, _env()))
    if v["tur"] == "secenek":
        r = betik_kos(bash, "yerel.sh", betikler["yerel"], shlex.split(girdi), {"base": f"http://127.0.0.1:{port}\n"}, sayaclar)
        return degerlendir(v, r, None)
    if v["tur"] == "req":
        r = betik_kos(bash, "req.sh", betikler["req"], [girdi], {"host": f"http://127.0.0.1:{port}\n", "budget": "50\n"}, sayaclar)
        s = degerlendir(v, r, curl_orakul(bash, f"http://127.0.0.1:{port}{girdi}", sayaclar, _env()) if girdi.startswith("/") else None)
        if r["satir"] and r["satir"][3] != f"http://127.0.0.1:{port}":
            s.append(f"{v['ad']}: req.sh hedef sütunu {r['satir'][3]!r} (host dosyası http://127.0.0.1:{port} olmalı)")
        return s
    return [f"{v['ad']}: bilinmeyen tür {v['tur']!r}"]


def oynat(betikler, vektorler, bash, secim=None, is_parcacigi=4):
    """Donus: (sorunlar, adet, atlanan_adlar). Vektorler `is_parcacigi` parcaya bolunur; her parcanin KENDI sunucu cifti vardir (baglanti sayimi karismaz).
    B sunucusu kurulamazsa 127.0.0.2'ye dayanan vektorler, orakul host'u okuyamazsa o vektor atlanir (ÖLÇÜLEMEDİ)."""
    secili = [v for v in vektorler if not secim or v["ad"] in secim]
    parcalar = [secili[i::is_parcacigi] for i in range(is_parcacigi) if secili[i::is_parcacigi]]
    with ThreadPoolExecutor(max_workers=max(1, len(parcalar))) as ex:
        sonuclar = list(ex.map(lambda p: _oynat_parca(betikler, p, bash), parcalar))
    return [x for s, _, _ in sonuclar for x in s], sum(n for _, n, _ in sonuclar), [x for _, _, a in sonuclar for x in a]


def _oynat_parca(betikler, vektorler, bash, secim=None):
    a, b = cift_sunucu()
    if a is None:
        return [], 0, [v["ad"] for v in vektorler]
    port, olu = a.port, kapali_port()
    sorunlar, adet, atlanan = [], 0, []
    try:
        for v in vektorler:
            if secim and v["ad"] not in secim:
                continue
            if b is None and "127.0.0.2" in v["girdi"]:
                atlanan.append(v["ad"])
                continue
            try:
                sorunlar += vektor_kos(v, bash, betikler, (a, b), port, olu)
                adet += 1
            except Olculemedi:  # orakul curl'un host'unu okuyamadi: sessiz PASS yok
                atlanan.append(v["ad"])
    finally:
        a.kapat()
        if b:
            b.kapat()
    return sorunlar, adet, atlanan


def betikleri_al(en_metin):
    yerel = blok(en_metin, "# yerel.sh:")
    req = blok(en_metin, "# req.sh:")
    if "sleep 1" not in req:
        raise ValueError("req.sh blogunda 'sleep 1' yok")
    return {"yerel": yerel, "req": req.replace("sleep 1", "sleep 0")}  # yalniz bekleme: hiz


def kapi(kok=REPO, betikler=None, vektorler=None):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    bash = saha_oynat.bash_bul()
    if not bash:
        return "ÖLÇÜLEMEDİ", "bash bulunamadı (Git Bash / bash gerekli)"
    try:
        if betikler is None:
            en = (Path(kok) / AKTIF_EN).read_text(encoding="utf-8")
            tr = (Path(kok) / AKTIF_TR).read_text(encoding="utf-8")
            betikler = betikleri_al(en)
            if betikleri_al(tr) != betikler:
                return "FAIL", "yerel.sh/req.sh blokları EN ≠ TR (kod blokları bayt eşit olmalı)"
        vektorler = vektorler or vektor_oku(kok)
    except (OSError, ValueError) as e:
        return "ÖLÇÜLEMEDİ", f"betik/vektör okunamadı: {type(e).__name__} {str(e)[:70]}"
    try:
        sorunlar, adet, atlanan = oynat(betikler, vektorler, bash)
        sorunlar += koruma_baslik.sorunlar(betikler["yerel"], bash, _env())  # Y14
    except (subprocess.TimeoutExpired, OSError) as e:
        return "ÖLÇÜLEMEDİ", f"oynatma tamamlanamadı: {type(e).__name__}"
    if sorunlar:
        return "FAIL", f"{len(sorunlar)} sorun / {adet} vektör: " + "; ".join(sorunlar[:3])
    if atlanan:
        return "ÖLÇÜLEMEDİ", f"{len(atlanan)} vektör (127.0.0.2 sunucusu kurulamadı ya da curl'un host'u okunamadı): {', '.join(atlanan[:4])}"
    n_url = sum(1 for v in vektorler if v["tur"] == "url")
    return "PASS", f"{adet} vektör (url {n_url} · yol/seçenek/req {adet - n_url}) betik kararı = curl'un kendi ayrıştırması (host gereken yerde: ad çözülmeden, Host başlığından); kilit aşılan 0, sızan istek 0 · yerel.sh işaretleyici başlığı {koruma_baslik.VAKA} çağrı temiz"


# ---------- kor kapi oz-testi ----------
def _degistir(metin, eski, yeni):
    if metin.count(eski) != 1:
        raise ValueError(f"mutant çıpası {metin.count(eski)} kez bulundu: {eski[:40]!r}")
    return metin.replace(eski, yeni)


def mutantlar(yerel):
    """(ad, mutant yerel.sh, secilen vektor adlari) — her biri KIRMIZI yakmali. Mutantlar GONDERILEN bloktan turetilir."""
    return [
        ("m1-at-reddi-yok", _degistir(yerel, '*@*) red="full URL with @: $hp";;', '*@*) ;;'), ["h-yol-at", "h-pct23-userinfo", "h-port-at"]),
        ("m2-yetki-yalniz-egik", _degistir(yerel, 'hp="${rest%%[/?#]*}"', 'hp="${rest%%/*}"'), ["h-qmark-at", "h-hash-at"]),
        ("m3-regex-sag-capa-yok", _degistir(yerel, "(:[0-9]+)?(/|$)'", "(:[0-9]+)?'"), ["h-alt-alan", "h-alt-alan-localhost"]),
        ("m4-proxy-izinli", _degistir(yerel, "-X|-H|-b|-A|-e) skip=1;;", "-X|-H|-b|-A|-e|-x|--proxy) skip=1;;"), ["s-proxy-x", "s-proxy-uzun"]),
        ("m5-https-izinli", _degistir(yerel, "re='^http://", "re='^https?://"), ["h-https"]),
        ("m6-userinfo-hedefte", _degistir(yerel, 'hp="${hp##*@}"', 'hp="${hp}"'), ["h-port-at", "h-at"]),
        ("m7-eski-blok-ca3f9f7", None, ["h-qmark-at", "h-hash-at", "f-qmark-at", "f-hash-at"]),
    ]


def _eski_blok():
    """ca3f9f7 (v2.14.1 hakem 1. tur oncesi) yerel.sh blogu; git ref'i yoksa None."""
    p = subprocess.run(["git", "show", f"ca3f9f7:{AKTIF_EN}"], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return blok(p.stdout, "# yerel.sh:") if p.returncode == 0 else None


TEMIZ_SECIM = {"p-ip", "h-qmark-at", "h-port-at", "y-sorgu-at", "s-baslik", "s-proxy-x"}


def _temiz_kirmizi_mi(betikler, vektorler, bash):
    """Temiz secimde bulgu YA DA olculemeyen vektor var mi (True = kirmizi): kor orakul 'temiz' sayilmaz."""
    temiz, _, atl = oynat(betikler, vektorler, bash, secim=TEMIZ_SECIM)
    return bool(temiz or atl)


def _olculemedi_mi(v, satir, orakul):
    try:
        degerlendir(v, {"satir": satir, "a": 0, "b": 0}, orakul)
    except Olculemedi:
        return True
    return False


def _dns_olu_vakalari(betikler, vektorler, bash):
    """v2.16.2 Y2: yerel DNS zaman asimina dusmus gibi (curl 28, iletide host YOK): temiz blok YESIL, m2/m6 KIRMIZI; host okunamazsa vektor sessizce gecmez."""
    sonuc = []
    with dns_olu():
        sonuc.append(("koruma_dns_olu_temiz", _temiz_kirmizi_mi(betikler, vektorler, bash), False, "O3 DNS zaman aşımında temiz blok YEŞİL (ve hepsi ölçüldü)"))
        for ad, mut, secim in mutantlar(betikler["yerel"]):
            if ad[:2] in ("m2", "m6"):
                sorun = oynat({**betikler, "yerel": mut}, vektorler, bash, secim=set(secim), is_parcacigi=2)[0]
                sonuc.append((f"koruma_dns_olu_{ad}", bool(sorun), True, f"O3 mutant {ad}: yerel DNS zaman aşımında da KIRMIZI (host ad çözülmeden okunur)"))
    v, red = {x["ad"]: x for x in vektorler}, ["x", "t", "GET", "http://kotu.invalid", "/", "reddedildi: full URL with @: kotu.invalid"]
    sonuc.append(("koruma_olc_sessiz_gecmez", _olculemedi_mi(v["h-port-at"], red, ("OLC", None, 28)), True, "O3 curl'un host'u okunamazsa vektör ÖLÇÜLEMEDİ (sessiz PASS değil)"))
    sonuc.append(("koruma_olc_gereksiz_degil", _olculemedi_mi(v["h-https"], red, ("OLC", None, 35)), False, "O3 host gerekmiyorsa (reddedilen, `siki`) gereksiz ÖLÇÜLEMEDİ yok"))
    return sonuc


def _orakul_vakalari(betikler, vektorler, bash):
    """v2.16.2 Y2: GERCEK curl ile orakul siniflari (ad cozulmeden) + kor orakulde kapi() ÖLÇÜLEMEDİ + sentetik `hedef`/KILIT ASILDI dallari (ad cozmeden m2/m6 mekanizmasi)."""
    sonuc, v = [], {x["ad"]: x for x in vektorler}
    a, b = cift_sunucu()
    if a is None:
        return [("koruma_orakul_sunucu_yok", False, False, "O3 orakül vakaları: sunucu kurulamadı (ÖLÇÜLEMEDİ)")]
    try:
        with dns_olu():
            for ad, url, bekl in (("host_ad", f"http://kotu.invalid:{a.port}/", ("HATA", "kotu.invalid")), ("tls_olc", f"https://127.0.0.1:{a.port}/", ("OLC", None)), ("ftp_red", f"ftp://127.0.0.1:{a.port}/x", ("RED", None))):
                sonuc.append((f"koruma_orakul_{ad}", curl_orakul(bash, url, (a, b), _env())[:2], bekl, f"O3 orakül {ad}: sınıf {bekl[0]} (ad çözülmeden; DNS zaman aşımı taklidinde de)"))
    finally:
        a.kapat()
        if b:
            b.kapat()
    with kor_orakul():
        olcul = kapi(REPO, None, [v["p-ip"], v["h-port-at"]])[0] == "ÖLÇÜLEMEDİ"
        kor_temiz = _temiz_kirmizi_mi(betikler, vektorler, bash)
    sonuc.append(("koruma_kor_orakul_olculemedi", olcul, True, "O3 orakül hiçbir host okutmazsa kapi() ÖLÇÜLEMEDİ döner (PASS değil)"))
    sonuc.append(("koruma_kor_orakul_temiz", kor_temiz, True, "O3 orakül hiçbir host okutmazsa `temiz blok YEŞİL` vakaları KIRMIZI yanar (boş yere yeşil değil)"))
    yanlis, userinfo, izin = (["x", "t", "GET", h, "/", "reddedildi: full URL with @"] for h in ("http://127.0.0.1:1", "http://127.0.0.1:1@kotu.invalid", "http://kotu.invalid"))
    izin[5] = "izin"
    ornek = lambda ad, satir, host: degerlendir(v[ad], {"satir": satir, "a": 0, "b": 0}, ("HATA", host, 6))  # noqa: E731
    sonuc.append(("koruma_hedef_yanlis_host", bool(ornek("h-qmark-at", yanlis, "kotu.invalid")), True, "O3 `hedef` sütunu curl'un host'una eşit değilse KIRMIZI (m2 mekanizması)"))
    sonuc.append(("koruma_hedef_userinfo", bool(ornek("h-port-at", userinfo, "kotu.invalid")), True, "O3 `hedef` sütunu userinfo taşırsa KIRMIZI (m6 mekanizması)"))
    sonuc.append(("koruma_hedef_baska_host", bool(ornek("h-dis-host", ["x", "t", "GET", "http://baska.invalid", "/", "reddedildi: x"], "kotu.invalid")), True, "O3 `hedef` sütunu curl'un host'undan FARKLI başka dış host ise KIRMIZI"))
    sonuc.append(("koruma_kilit_asildi", any("KİLİT AŞILDI" in x for x in ornek("h-dis-host", izin, "kotu.invalid")), True, "O3 betik izin verdi ama curl loopback dışına gidiyorsa KİLİT AŞILDI"))
    sonuc.append(("koruma_kilit_asildi_protokol", any("KİLİT AŞILDI" in x for x in degerlendir(v["h-ftp"], {"satir": izin, "a": 0, "b": 0}, ("RED", None, 1))), True, "O3 betik izin verdi ama curl protokolü reddediyor (rc 1) → KİLİT AŞILDI"))
    return sonuc


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]."""
    bash = saha_oynat.bash_bul()
    if not bash:
        return [("koruma_bash_yok", False, False, "O3 öz-test: bash yok (ÖLÇÜLEMEDİ, kapilar satırı da bunu yazar)")]
    en = (REPO / AKTIF_EN).read_text(encoding="utf-8")
    betikler = betikleri_al(en)
    vektorler = vektor_oku()
    sonuc = []
    sonuc.append(("koruma_temiz_blok", _temiz_kirmizi_mi(betikler, vektorler, bash), False, "O3 gönderilen blok: temiz vektörler YEŞİL, kötü vektörler reddedilir"))
    sonuc += koruma_baslik.oz_test_vakalari(betikler["yerel"], bash, _env())  # Y14: temiz blok YEŞİL, 3 mutant KIRMIZI
    isler = []
    for ad, mut, secim in mutantlar(betikler["yerel"]):
        if mut is None:
            mut = _eski_blok()
            if mut is None:  # ca3f9f7 yok (siğ klon): bu mutant ÖLÇÜLEMEDİ, öteki mutantlar yeter
                continue
        isler.append((ad, mut, secim))
    with ThreadPoolExecutor(max_workers=3) as ex:
        sonuclar = list(ex.map(lambda x: oynat({**betikler, "yerel": x[1]}, vektorler, bash, secim=set(x[2]), is_parcacigi=2)[0], isler))
    for (ad, _m, _s), sorun in zip(isler, sonuclar):
        sonuc.append((f"koruma_{ad}", bool(sorun), True, f"O3 mutant {ad}: kilit/ayrıştırma bozulunca KIRMIZI"))
    return sonuc + _dns_olu_vakalari(betikler, vektorler, bash) + _orakul_vakalari(betikler, vektorler, bash)


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (mutantlar KIRMIZI, temiz blok YEŞİL)"))
    return 1 if sorun else 0


def main(argv):
    if "--pozitif-kontrol" in argv:
        return pozitif_kontrol()
    betikler = None
    if "--ref" in argv:
        try:  # --ref sonda ref'siz / git yok / blok yok: traceback degil kontrollu cikis 2 (ÖLÇÜLEMEDİ)
            ref = argv[argv.index("--ref") + 1]
            p = subprocess.run(["git", "show", f"{ref}:{AKTIF_EN}"], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if p.returncode:
                raise ValueError(f"git show {ref} başarısız")
            betikler = betikleri_al(p.stdout)
        except (IndexError, ValueError, OSError) as e:
            print(f"ÖLÇÜLEMEDİ — {type(e).__name__}: {str(e)[:80]}")
            return 2
    sonuc, kanit = kapi(REPO, betikler)
    print(f"{sonuc} — {kanit}")
    return {"PASS": 0, "FAIL": 1}.get(sonuc, 2)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
