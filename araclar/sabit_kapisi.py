#!/usr/bin/env python3
"""sabit_kapisi.py — v2.16.1 Y1b + Y3(a): skill metninde sabit kimlik/esik YOK ve fixture'in sentetik shell dizgisi diskte BIRLESIK degil. Salt-okuma, yalniz standart kutuphane (+ olay_fixture, calisma_yeri).
(1) `skills/` altinda CVE kimligi 0 · GHSA kimligi 0 · surum esigi (`<`/`<=`/`>`/`>=`/`≤`/`≥` + `x.y.z`) 0. Tek istisna: `kod-inceleme-guvenlik.md` icindeki `4.6.2` (NemesIIS on kosul SINIF kurali; baska dosyada ya da baska surumde KIRMIZI). Skill'e sabit CVE/GHSA/surum tablosu yazilmaz:
    surum eslemesi ureticinin advisory'sinden ya da tarayici ciktisindan yapilir, eslenemezse OLCULEMEDI + sebep.
(2) Calisma agacinda (izlenen + izlenmeyen-ama-ignore-edilmeyen dosyalar; `_calisma/` ve `.git/` haric) ve `git archive HEAD` zip uyelerinde olay_fixture'in sentetik shell metninin BIRLESIK cekirdegi 0. Dizgi `olay_fixture.SHELL_PARCALARI`'ndan bellekte kurulur;
    bu dosya birlesik dizgiyi hicbir yerde barindirmaz (kendi kendini isaretlemez). Birlesme yalniz `olay_fixture.kur()` calisirken `kok` altinda olur.
Kullanim (depo kokunde): python -B araclar/sabit_kapisi.py [--kok DIR] [--pozitif-kontrol]   (0 PASS, 1 FAIL, 2 olculemedi)"""
import contextlib
import io
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    with contextlib.suppress(AttributeError, ValueError):
        _s.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import olay_fixture  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402

KOK = Path(__file__).resolve().parent.parent
TIRE = r"[\s‑–—-]"
CVE = re.compile(rf"(?i)\bCVE{TIRE}{{0,3}}\d{{4}}{TIRE}{{1,3}}\d+")
GHSA = re.compile(r"(?i)\bGHSA(?:-[0-9a-z]{4}){3}\b")
ESIK = re.compile(r"(?:<=?|>=?|≤|≥|&lt;=?|&gt;=?)\s*v?(\d+\.\d+\.\d+)")
ISTISNA = ("kod-inceleme-guvenlik.md", "4.6.2")  # NemesIIS on kosul SINIF kurali (skills/*/references/kod-inceleme-guvenlik.md, TR + EN)
SKILL_DIR = "skills"
ATLA = ("_calisma/", ".git/")


def say(metinler, istisna=ISTISNA):
    """metinler: {yol: metin}. Donus: (cve, ghsa, esik, istisna_sayisi, [yol:satir ...]) — esik istisna DISINDA sayilir."""
    cve = ghsa = esik = ist = 0
    yer = []
    for yol, metin in sorted(metinler.items()):
        for no, satir in enumerate(metin.split("\n"), 1):
            c, g, e = len(CVE.findall(satir)), len(GHSA.findall(satir)), ESIK.findall(satir)
            kural = sum(1 for v in e if (os.path.basename(yol), v) == istisna)
            cve, ghsa, esik, ist = cve + c, ghsa + g, esik + len(e) - kural, ist + kural
            yer += [f"{yol}:{no}"] if c or g or len(e) - kural else []
    return cve, ghsa, esik, ist, yer


def skills_oku(kok):
    """{yol: metin} (skills/ altindaki tum dosyalar). Hata: OSError (skills yok ya da okunamaz)."""
    taban = Path(kok) / SKILL_DIR
    if not taban.is_dir():
        raise OSError("skills/ yok")
    sonuc = {p.relative_to(kok).as_posix(): p.read_bytes().decode("utf-8", "replace") for p in sorted(taban.rglob("*")) if p.is_file()}
    if not sonuc:
        raise OSError("skills/ bos")
    return sonuc


def imzalar():
    """olay_fixture.SHELL_PARCALARI'ndan bellekte kurulan birlesik CEKIRDEK dizgiler (bayt). Bas parca (`<?php`) ve sondaki satir sonu atilir."""
    return [("".join(p[1:])).rstrip("\n").encode("utf-8") for p in olay_fixture.SHELL_PARCALARI]


def agac_yollari(kok):
    """git deposu KOKUYSA (kok/.git var) izlenen + izlenmeyen-ama-ignore-edilmeyen dosyalar; degilse tum dosyalar (ust dizindeki bir depoya DUSMEZ)."""
    ad = None
    if (Path(kok) / ".git").exists():
        try:
            ad = [x for x in subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=kok, capture_output=True, check=True).stdout.decode("utf-8", "replace").split("\0") if x]
        except (OSError, subprocess.CalledProcessError):
            ad = None
    if ad is None:
        ad = [p.relative_to(kok).as_posix() for p in Path(kok).rglob("*") if p.is_file()]
    return [a for a in ad if not a.startswith(ATLA) and "__pycache__" not in a and (Path(kok) / a).is_file()]


def bul(ad, veri, imza):
    return [ad] if any(i in veri for i in imza) else []


def agac_tara(kok, imza):
    """Calisma agaci: (dosya sayisi, eslesen dosyalar)."""
    yollar, es = agac_yollari(kok), []
    for a in yollar:
        es += bul(a, (Path(kok) / a).read_bytes(), imza)
    return len(yollar), es


def zip_tara(kok, imza):
    """`git archive --format=zip HEAD` uyeleri: (uye sayisi, eslesen uyeler) ya da None (git/arsiv yok: OLCULEMEDI)."""
    if not (Path(kok) / ".git").exists():
        return None
    try:
        p = subprocess.run(["git", "archive", "--format=zip", "HEAD"], cwd=kok, capture_output=True, check=True)
        z = zipfile.ZipFile(io.BytesIO(p.stdout))
    except (OSError, subprocess.CalledProcessError, zipfile.BadZipFile):
        return None
    es = []
    for ad in z.namelist():
        es += bul(ad, z.read(ad), imza)
    return len(z.namelist()), es


def kapi(kok=KOK):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    try:
        cve, ghsa, esik, ist, yer = say(skills_oku(kok))
    except OSError as e:
        return "ÖLÇÜLEMEDİ", f"skills/ okunamadı: {str(e)[:60]}"
    imza = imzalar()
    agac, zp = agac_tara(kok, imza), zip_tara(kok, imza)
    sorun = [f"CVE {cve} · GHSA {ghsa} · sürüm eşiği {esik}: " + ", ".join(yer[:3])] if cve + ghsa + esik else []
    sorun += [f"birleşik dizgi çalışma ağacında {len(agac[1])} dosyada: " + ", ".join(agac[1][:3])] if agac[1] else []
    sorun += [f"birleşik dizgi zip'te {len(zp[1])} üyede: " + ", ".join(zp[1][:3])] if zp and zp[1] else []
    ozet = f"CVE {cve} · GHSA {ghsa} · sürüm eşiği {esik} (istisna {ist}) · birleşik dizgi: ağaç {len(agac[1])}/{agac[0]} dosya, zip " + (f"{len(zp[1])}/{zp[0]} üye" if zp else "ÖLÇÜLEMEDİ (git arşivi yok)")
    return ("FAIL", "; ".join(sorun)) if sorun else ("PASS" if zp else "ÖLÇÜLEMEDİ", ozet)


def _yakti(metinler, **kw):
    cve, ghsa, esik, _, _ = say(metinler, **kw)
    return cve + ghsa + esik > 0


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali (saf bellek; yalniz yuruyus vakasi gecici dizine ZARARSIZ dosya yazar)."""
    sd, ki = f"{SKILL_DIR}/gedik-tr/references/serit-D-yapayzeka.md", f"{SKILL_DIR}/gedik-tr/references/{ISTISNA[0]}"
    temiz = {sd: "| D8.6 | SDK sürümü üreticinin advisory'si ile eşlenir | YÜKSEK |\n", ki: "# lowest per kind: old < " + ISTISNA[1] + " <= new\n"}
    ek = lambda yol, s: {**temiz, yol: temiz[yol] + s}  # noqa: E731
    v = [("sabit_temiz", _yakti(temiz), False, "Y1b temiz skill (advisory eşlemesi + 4.6.2 sınıf kuralı) KIRMIZI yakmaz")]
    for ad, yol, s in (("cve_ascii", sd, "CVE-2026-12345"), ("cve_kucuk", sd, "cve-2026-1234"), ("cve_unicode_tire", sd, "CVE‑2026‑12345"), ("ghsa", sd, "GHSA-abcd-1234-wxyz"), ("esik_kucuktur", sd, "<1.2.3"),
                       ("esik_buyukesit", sd, "x >=1.2.3"), ("esik_unicode", sd, "≥ 1.2.3"), ("istisna_baska_surum", ki, "< 4.6.3"), ("istisna_baska_dosya", sd, "< " + ISTISNA[1])):
        v.append((f"sabit_{ad}", _yakti(ek(yol, s)), True, f"Y1b {ad}: sabit kimlik/eşik eklenirse KIRMIZI"))
    v.append(("sabit_istisna_yalniz_kural", say(temiz)[3] == 1 and not _yakti(temiz), True, "Y1b 4.6.2 sınıf kuralı sayılır ama KIRMIZI yakmaz (istisna 1)"))
    with gecici_dizin("sabit-") as d:
        sonuc = kapi(d)
    v.append(("sabit_skills_yok_olculemedi", sonuc[0] == "ÖLÇÜLEMEDİ", True, "Y1b skills/ yoksa ÖLÇÜLEMEDİ (sessiz PASS değil)"))
    return v + _imza_vakalari()


def _imza_vakalari():
    im = imzalar()
    kaynak = (Path(__file__).resolve().parent / "olay_fixture.py").read_bytes()
    v = [("imza_bellek_bulur", all(bul("x", b"a" + i + b"b", im) for i in im) and len(im) == 2, True, "Y3(a) parçalardan kurulan iki birleşik dizgi bellekte bulunur"),
         ("imza_temiz_bulmaz", bool(bul("x", b"<?php echo 1;", im)), False, "Y3(a) dizgisiz içerik yanlış-pozitif vermez"),
         ("imza_parca_tek_basina", any(bul("x", p.encode("utf-8"), im) for ps in olay_fixture.SHELL_PARCALARI for p in ps), False, "Y3(a) hiçbir parça tek başına birleşik dizgiyi taşımaz"),
         ("imza_olay_fixture_dosyasi", bool(bul("olay_fixture.py", kaynak, im)), False, "Y3(a) olay_fixture.py kaynağında birleşik dizgi YOK")]
    zararsiz = [b"CANARY_SABIT_DENEME"]
    with gecici_dizin("sabit-") as d:
        (d / "a.txt").write_bytes(b"x CANARY_SABIT_DENEME y")
        (d / "b.txt").write_bytes(b"temiz")
        n, es = agac_tara(d, zararsiz)
    v.append(("imza_yuruyus_bulur", n == 2 and es == ["a.txt"], True, "Y3(a) dosya yürüyüşü her dosyayı tarar ve eşleşeni bulur (zararsız deneme dizgisi)"))
    return v


def pozitif_kontrol():
    sorun = [f"{ad}: {et}" for ad, s, b, et in oz_test_vakalari() if s != b]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (CVE/GHSA/eşik/birleşik dizgi eklenince KIRMIZI, temiz skill YEŞİL, skills/ yoksa ÖLÇÜLEMEDİ)"))
    return 1 if sorun else 0


def main(argv):
    if "--pozitif-kontrol" in argv:
        return pozitif_kontrol()
    kok = Path(argv[argv.index("--kok") + 1]) if "--kok" in argv and argv.index("--kok") + 1 < len(argv) else KOK
    sonuc, kanit = kapi(kok)
    print(f"{sonuc} — {kanit}")
    return {"PASS": 0, "FAIL": 1}.get(sonuc, 2)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
