#!/usr/bin/env python3
"""olay_oynat.py — v2.15.0 OLAY IZI KIPI altin kumesi (anayasa §9 degil; D1 kor kapi + D2 mutant): skill metnindeki `olay-izi.sh` blogu (EN ve TR bayt esit) SAHTE+ANONIM
fixture'lara karsi calistirilir (olay_fixture.py): KIRLI agac 9/9 alt denetim FOUND, TEMIZ agac yanlis-pozitif 0, girdisiz agac NOT_MEASURED (asla NONE); her alt denetim tek tek
kapatilinca ilgili kirli satir kacar (mutant); cikti dosya govdesi/DB degeri BASMAZ (kanarya); yeni bolumlerde sabit CVE tablosu YOK. Yalniz standart kutuphane; bash gerekir.
Kullanim: python -B araclar/olay_oynat.py [--pozitif-kontrol]"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gunluk_tara  # noqa: E402
import olay_fixture as F  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402
from saha_oynat import bash_bul  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
AKTIF_EN, AKTIF_TR = "skills/gedik/references/aktif-denetim.md", "skills/gedik-tr/references/aktif-denetim.md"
SKILL_EN, SKILL_TR = "skills/gedik/SKILL.md", "skills/gedik-tr/SKILL.md"
BOLUM_EN, BOLUM_TR = "INCIDENT TRACE mode", "OLAY İZİ kipi"
KATMAN = {"a": ("a-core", "a-uploads", "a-plugins", "a-recent"), "b": ("b-mu",), "c": ("c-wpcron", "c-crontab"), "d": ("d-options", "d-admins")}
ALT = tuple(x for v in KATMAN.values() for x in v)
DEGISKEN = {"a-core": "nCORE", "a-uploads": "nUP", "a-plugins": "nPL", "a-recent": "nREC", "b-mu": "nMU", "c-wpcron": "nWC", "c-crontab": "nCT", "d-options": "nOPT", "d-admins": "nADM"}
OLCULEMEZ = ("a-core", "a-recent", "c-wpcron", "c-crontab", "d-options", "d-admins")  # girdisiz fixture'ta NOT_MEASURED beklenenler
SATIR_ALT = re.compile(r"^([a-d]-[a-z]+): (FOUND|NONE|NOT_MEASURED)\b(.*)$", re.M)
SATIR_KATMAN = re.compile(r"^LAYER ([a-d]): (\S+)$", re.M)
CVE = re.compile(r"CVE-\d{4}-\d+|\d+\.\d+(?:\.\d+)?\s*[–-]\s*\d+\.\d+")


def blok_cikar(metin):
    m = re.findall(r"```bash\n(# olay-izi\.sh:.*?)\n```", metin, re.S)
    if len(m) != 1:
        raise ValueError(f"olay-izi.sh bloğu {len(m)} kez bulundu (1 olmalı)")
    return m[0]


def bolum_cikar(metin, baslik):
    """Basligi `baslik` iceren satirdan sonraki `---` ya da `## ` satirina kadar metin; yoksa ValueError."""
    i = next((k for k, s in enumerate(metin.splitlines()) if s.startswith("#") and baslik in s), None)
    if i is None:
        raise ValueError(f"bölüm bulunamadı: {baslik!r}")
    govde = []
    for s in metin.splitlines()[i + 1:]:
        if s.startswith(("---", "## ")):
            break
        govde.append(s)
    return "\n".join(govde)


def kos(script, env, bash):
    p = subprocess.run([bash, "-c", script], env={**os.environ, **env}, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    return (p.stdout or "") + (p.stderr or "")


def kos_fixture(script, bash, kirli, tam=True):
    """Donus: (alt{ad: (hukum, aciklama)}, katman{harf: hukum}, ham cikti)."""
    with gecici_dizin("olay-") as d:
        env = F.kur(d, kirli)
        cikti = kos(script, env if tam else F.yalniz_kok(env), bash)
    return {a: (v, t.strip()) for a, v, t in SATIR_ALT.findall(cikti)}, dict(SATIR_KATMAN.findall(cikti)), cikti


def _kirli(script, bash):
    ka, kk, kc = kos_fixture(script, bash, True)
    s = [f"kirli: {a} FOUND değil ({ka.get(a, ('yok',))[0]})" for a in ALT if ka.get(a, ("",))[0] != "FOUND"]
    return s + [f"kirli: katman {k} FOUND değil ({kk.get(k)})" for k in KATMAN if kk.get(k) != "FOUND"], kc


def _temiz(script, bash):
    ta, tk, tc = kos_fixture(script, bash, False)
    s = [f"temiz: {a} NONE değil ({ta.get(a, ('yok',))[0]}) — yanlış-pozitif" for a in ALT if ta.get(a, ("",))[0] != "NONE"]
    return s + [f"temiz: katman {k} NONE değil ({tk.get(k)})" for k in KATMAN if tk.get(k) != "NONE"], tc


def _girdisiz(script, bash):
    oa, ok, oc = kos_fixture(script, bash, False, tam=False)
    s = [f"girdisiz: {a} NOT_MEASURED + sebep değil ({oa.get(a)})" for a in OLCULEMEZ if oa.get(a, ("", ""))[0] != "NOT_MEASURED" or len(oa[a][1]) < 5]
    return s + [f"girdisiz: katman {k} NOT_MEASURED değil ({ok.get(k)})" for k in "acd" if ok.get(k) != "NOT_MEASURED"], oc


def sorunlar(script, bash, hangi=("kirli", "temiz", "girdisiz")):
    """D1-a/b/c/e: kirli 9/9 + 4/4, temiz 0, girdisiz NOT_MEASURED, kanarya sizmaz. `hangi`: yalniz bu fixture'lar kosulur (mutantlar hizli). Donus: sorun listesi."""
    s, cikti = [], ""
    for ad, fn in (("kirli", _kirli), ("temiz", _temiz), ("girdisiz", _girdisiz)):
        if ad in hangi:
            sn, c = fn(script, bash)
            s, cikti = s + sn, cikti + c
    return s + [f"çıktıda kanarya geçti: {c}" for c in F.KANARYA if c in cikti]


def _mutant(script, eski, yeni):
    if script.count(eski) != 1:
        raise ValueError(f"mutant noktası {script.count(eski)} kez bulundu (1 olmalı): {eski!r}")
    return script.replace(eski, yeni)


def mutantlar(script):
    """(ad, mutant betik, oynatilacak fixture'lar): her biri `sorunlar()` listesini BOS olmaktan cikarmali. Her nokta betikte TAM BIR kez gecer."""
    m = [(f"kapat_{a}", _mutant(script, f'yn {a} "${v}"', f"yn {a} 0"), ("kirli",)) for a, v in DEGISKEN.items()]
    m += [(f"olculemeyeni_yok_say_{a}", _mutant(script, f'nm {a} "{e}', f'r {a} "NONE {e}'), ("girdisiz",)) for a, e in
          (("a-core", "no checksum"), ("c-wpcron", "needs the plain"), ("d-options", "needs the plain"))]
    m.append(("icerik_basar", _mutant(script, 'echo "  uploads: ${f#"$ROOT"/}"', 'echo "  uploads: ${f#"$ROOT"/} $(head -c 200 "$f")"'), ("kirli",)))
    return m


def cve_var(bolum):
    return bool(CVE.search(bolum))


def gercek_sorunlar(kok):
    """Gonderilen skill metni: blok EN = TR bayt esit, bolum + tetik var, CVE tablosu yok, gunluk_tara anilir. Donus: (sorun listesi, EN betigi)."""
    en, tr = ((Path(kok) / y).read_text(encoding="utf-8") for y in (AKTIF_EN, AKTIF_TR))
    s = []
    try:
        b_en, b_tr = blok_cikar(en), blok_cikar(tr)
        s += [] if b_en == b_tr else ["olay-izi.sh bloğu EN ve TR'de bayt eşit değil"]
        bolumler = [(bolum_cikar(en, BOLUM_EN), "EN"), (bolum_cikar(tr, BOLUM_TR), "TR")]
    except ValueError as e:
        return [str(e)], None
    s += [f"{dil} olay izi bölümünde sabit CVE tablosu / sürüm aralığı var" for b, dil in bolumler if cve_var(b)]
    s += [f"{dil} olay izi bölümü gunluk_tara.py'yi anmıyor" for b, dil in bolumler if "gunluk_tara.py" not in b]
    s += [f"{y} içinde olay izi tetiği yok" for y, t in ((SKILL_EN, BOLUM_EN), (SKILL_TR, BOLUM_TR)) if t not in (Path(kok) / y).read_text(encoding="utf-8")]
    return s, b_en


def kapi(kok=REPO):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    bash = bash_bul()
    if not bash:
        return "ÖLÇÜLEMEDİ", "bash bulunamadı (Git Bash / bash gerekli)"
    try:
        s, betik = gercek_sorunlar(kok)
        if betik is not None:
            s += sorunlar(betik, bash)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "ÖLÇÜLEMEDİ", f"koşturulamadı: {type(e).__name__}"
    if s:
        return "FAIL", f"{len(s)} sorun: " + "; ".join(s[:3])
    return "PASS", f"olay izi: kirli 9/9 alt denetim + 4/4 katman FOUND · temiz yanlış-pozitif 0 · girdisiz {len(OLCULEMEZ)} alt denetim NOT_MEASURED (NONE yok) · çıktıda kanarya 0 · blok EN=TR · CVE tablosu 0"


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali."""
    bash = bash_bul()
    if not bash:
        return [("olay_bash_yok", True, False, "bash bulunamadı: olay izi öz-testi koşamaz (ÖLÇÜLEMEDİ)")]
    betik = blok_cikar((REPO / AKTIF_EN).read_text(encoding="utf-8"))
    bolum = bolum_cikar((REPO / AKTIF_EN).read_text(encoding="utf-8"), BOLUM_EN)
    with ThreadPoolExecutor(max_workers=4) as ex:
        sonuc = list(ex.map(lambda x: (x[0], bool(sorunlar(x[1], bash, x[2]))), mutantlar(betik)))
    v = [("olay_gercek_betik", bool(sorunlar(betik, bash)), False, "D1 gönderilen olay-izi.sh: kirli 9/9 FOUND, temiz 0, girdisiz NOT_MEASURED, kanarya sızmaz")]
    v += [(f"olay_mutant_{ad}", yakti, True, f"D1-d mutant '{ad}' KIRMIZI yakmalı") for ad, yakti in sonuc]
    v += [("olay_cve_yok", cve_var(bolum), False, "D1-f olay izi bölümünde CVE kimliği/sürüm aralığı yok"),
          ("olay_cve_mutant", cve_var(bolum + "\n| CVE-2026-12345 | 6.1-6.3 |"), True, "D1-f bölüme CVE tablosu eklenirse KIRMIZI")]
    return v + gunluk_tara.oz_test_vakalari()


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "KAPI GÖRÜYOR (9 alt denetim mutantı + sızıntı + CVE + günlük mutantları KIRMIZI)"))
    return 1 if sorun else 0


if __name__ == "__main__":
    if "--pozitif-kontrol" in sys.argv[1:]:
        sys.exit(pozitif_kontrol())
    d, k = kapi()
    print(f"{d} — {k}")
    sys.exit(0 if d == "PASS" else 1)
