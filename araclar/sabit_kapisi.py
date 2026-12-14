#!/usr/bin/env python3
"""sabit_kapisi.py — v2.16.1 Y1b + Y3(a): skill metninde sabit kimlik/esik YOK ve fixture'in sentetik shell dizgileri diskte BIRLESIK degil. Salt-okuma, yalniz standart kutuphane (+ olay_fixture, calisma_yeri).
(1) `skills/` altinda CVE kimligi 0 · GHSA kimligi 0 · surum esigi (`<`/`<=`/`>`/`>=`/`≤`/`≥` + `x.y.z`) 0. Tek istisna: `references/kod-inceleme-guvenlik.md` icinde `old < 4.6.2 <= new` (NemesIIS on kosul SINIF kurali; baska dosya/baglam/surum KIRMIZI).
    Skill'e sabit CVE/GHSA/surum tablosu yazilmaz: eslestirme tarayici ciktisindan ya da ureticinin advisory'sinden yapilir, eslenemezse OLCULEMEDI + sebep. Bilinen sinirlar (EK 1): dogal dilli esik (`before 2.1.163`), iki parcali surum, aralik gosterimi YAKALANMAZ.
(2) Calisma agacinda (dosya YURUYUSU: ignore'lu `__pycache__` dahil, ust duzey `_calisma/` + `.git/` haric) ve `git archive HEAD` zip uyelerinde olay_fixture'in sentetik shell metinlerinin BIRLESIK cekirdegi 0. Dizgiler `olay_fixture.SHELL_PARCALARI`'ndan bellekte kurulur;
    bu dosya birlesik dizgiyi barindirmaz. Birlesme yalniz `olay_fixture.kur()` calisirken `kok` altinda olur. Karar: FAIL (bulgu) > OLCULEMEDI (okunamayan dosya, 0 dosya/uye, git koku degil) > PASS.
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
TIRE = r"[\s_‐-―−﹘﹣－-]"
CVE = re.compile(rf"(?i)\bCVE{TIRE}{{0,3}}\d{{4}}{TIRE}{{1,3}}\d+")
GHSA = re.compile(rf"(?i)\bGHSA(?:{TIRE}[0-9a-z]{{4}}){{3}}\b")
ESIK = re.compile(r"(?i)(?:<=?|>=?|≤|≥|≦|≧|⩽|⩾|＜=?|＞=?|&lt;=?|&gt;=?|&#60;|&#62;)\s*v?(\d+\.\d+\.\d+)")
ISTISNA = ("kod-inceleme-guvenlik.md", "4.6.2", "old < 4.6.2 <= new")  # NemesIIS on kosul SINIF kurali (skills/*/references/, TR + EN)
SKILL_DIR = "skills"
ATLA = ("_calisma", ".git")  # YALNIZ kokun hemen altindaki bu iki dizin


def say(metinler, istisna=ISTISNA):
    """metinler: {yol: metin}. Donus: (cve, ghsa, esik, istisna_sayisi, [yol:satir ...]) — esik istisna DISINDA sayilir."""
    cve = ghsa = esik = ist = 0
    yer = []
    for yol, metin in sorted(metinler.items()):
        p = yol.split("/")
        kural_dosyasi = p[-1] == istisna[0] and p[-2:-1] == ["references"]
        for no, satir in enumerate(metin.split("\n"), 1):
            c, g, e = len(CVE.findall(satir)), len(GHSA.findall(satir)), ESIK.findall(satir)
            kural = sum(1 for v in e if kural_dosyasi and v == istisna[1] and istisna[2] in satir)
            cve, ghsa, esik, ist = cve + c, ghsa + g, esik + len(e) - kural, ist + kural
            yer += [f"{yol}:{no}"] if c or g or len(e) - kural else []
    return cve, ghsa, esik, ist, yer


def skills_oku(kok, oku=Path.read_bytes):
    """{yol: metin} (skills/ altindaki tum dosyalar). Hata: OSError (skills yok/bos ya da bir dosya okunamaz)."""
    taban = Path(kok) / SKILL_DIR
    if not taban.is_dir():
        raise OSError("skills/ yok")
    sonuc = {p.relative_to(kok).as_posix(): oku(p).decode("utf-8", "replace") for p in sorted(taban.rglob("*")) if p.is_file()}
    if not sonuc:
        raise OSError("skills/ bos")
    return sonuc


def imzalar():
    """olay_fixture.SHELL_PARCALARI'ndan bellekte kurulan birlesik CEKIRDEK dizgiler (bayt). Bas parca (`<?php`) ve sondaki satir sonu atilir."""
    return [("".join(p[1:])).rstrip("\n").encode("utf-8") for p in olay_fixture.SHELL_PARCALARI]


def agac_yollari(kok):
    """Calisma agacinin TUM dosyalari (ignore'lu `__pycache__` dahil: AV bytecode'u da tarar); yalniz kokun hemen altindaki `_calisma/` ve `.git/` haric."""
    kok, yollar = Path(kok), []
    for dizin, altlar, adlar in os.walk(kok):
        if Path(dizin) == kok:
            altlar[:] = [a for a in altlar if a not in ATLA]
        yollar += [Path(dizin, a).relative_to(kok).as_posix() for a in adlar]
    return yollar


def bul(ad, veri, imza):
    return [ad] if any(i in veri for i in imza) else []


def agac_tara(kok, imza, oku=Path.read_bytes):
    """Calisma agaci: (dosya sayisi, eslesen dosyalar). Okunamayan dosya OSError firlatir (cagiran OLCULEMEDI yazar)."""
    yollar, es = agac_yollari(kok), []
    for a in yollar:
        es += bul(a, oku(Path(kok) / a), imza)
    return len(yollar), es


def _git_koku_mu(kok):
    """kok, bir git deposunun KOKU mu (ust dizindeki depoya ya da bozuk `.git`'e dusmez)."""
    try:
        t = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=kok, capture_output=True, check=True).stdout.decode("utf-8", "replace").strip()
        return bool(t) and Path(t).resolve() == Path(kok).resolve()
    except (OSError, subprocess.CalledProcessError):
        return False


def zip_tara(kok, imza):
    """`git archive --format=zip HEAD` uyeleri: (uye sayisi, eslesen uyeler) ya da None (git koku degil / arsiv alinamadi: OLCULEMEDI)."""
    if not _git_koku_mu(kok):
        return None
    try:
        z = zipfile.ZipFile(io.BytesIO(subprocess.run(["git", "archive", "--format=zip", "HEAD"], cwd=kok, capture_output=True, check=True).stdout))
    except (OSError, subprocess.CalledProcessError, zipfile.BadZipFile):
        return None
    es = []
    for ad in z.namelist():
        es += bul(ad, z.read(ad), imza)
    return len(z.namelist()), es


def _olculemeyenler(olc, agac, zp):
    """Okuma hatasi sebeplerine (`olc`) ek: ağaçta 0 dosya, zip ölçülemedi / 0 üye (sessiz PASS yok)."""
    olc = olc + (["ağaçta taranan dosya 0"] if not agac[0] and not any("ağaç" in x for x in olc) else [])
    return olc + (["zip ölçülemedi (git deposu kökü değil / arşiv alınamadı)"] if zp is None else ["zip 0 üye"] if not zp[0] else [])


def _karar(ozet, yer, agac, zp, olc):
    """FAIL (bulgu) > ÖLÇÜLEMEDİ (olc dolu) > PASS."""
    sorun = [f"skills'te: " + ", ".join(yer[:3])] if yer else []
    sorun += [f"birleşik dizgi ağaçta: " + ", ".join(agac[1][:3])] if agac[1] else []
    sorun += [f"birleşik dizgi zip'te: " + ", ".join(zp[1][:3])] if zp and zp[1] else []
    return ("FAIL", f"{ozet} · {'; '.join(sorun)}") if sorun else ("ÖLÇÜLEMEDİ", f"{ozet} · {'; '.join(olc)}") if olc else ("PASS", ozet)


def kapi(kok=KOK, imza=None, oku=Path.read_bytes):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit). `imza`/`oku` yalniz oz-test icin (zararsiz deneme imzasi, okuma hatasi taklidi)."""
    imza, olc = imza or imzalar(), []
    try:
        cve, ghsa, esik, ist, yer = say(skills_oku(kok, oku))
    except OSError as e:
        cve = ghsa = esik = ist = 0
        yer = []
        olc.append(f"skills/ okunamadı: {str(e)[:60]}")
    try:
        agac = agac_tara(kok, imza, oku)
    except OSError as e:
        agac = (0, [])
        olc.append(f"ağaç okunamadı: {type(e).__name__} {str(e)[:60]}")
    zp = zip_tara(kok, imza)
    ozet = f"CVE {cve} · GHSA {ghsa} · sürüm eşiği {esik} (istisna {ist}) · birleşik dizgi: ağaç {len(agac[1])}/{agac[0]} dosya, zip " + (f"{len(zp[1])}/{zp[0]} üye" if zp else "ÖLÇÜLEMEDİ")
    return _karar(ozet, yer if cve + ghsa + esik else [], agac, zp, _olculemeyenler(olc, agac, zp))


# ---------- kor kapi oz-testi ----------
def _yakti(metinler, **kw):
    cve, ghsa, esik, _, _ = say(metinler, **kw)
    return cve + ghsa + esik > 0


def _git_depo(d, dosyalar, kayit):
    """`d` altina `dosyalar` {yol: metin} yazar ve YALNIZ `kayit` listesini commit eden GERCEK gecici git deposu kurar (global git yapilandirmasindan bagimsiz)."""
    for y, m in dosyalar.items():
        p = Path(d) / y
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(m.encode("utf-8"))
    for a in (["init", "-q"], ["add", "--", *kayit], ["commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *a], cwd=d, capture_output=True, check=True)


def _kapi_vakalari():
    """kapi() BIRLESIMI ve zip dali gercek git deposunda (zararsiz deneme imzasi): her dal tek basina sinanir (B-01)."""
    deneme, sk = [b"CANARY_SABIT_DENEME"], {"skills/x.md": "temiz\n"}
    with gecici_dizin("sabit-") as d:
        sadece_agac, sadece_zip, temiz, alt = d / "a", d / "b", d / "c", d / "d"
        _git_depo(sadece_agac, {**sk, "araclar/y.txt": "CANARY_SABIT_DENEME"}, ["skills/x.md"])
        _git_depo(sadece_zip, {**sk, "araclar/y.txt": "CANARY_SABIT_DENEME"}, ["skills/x.md", "araclar/y.txt"])
        (sadece_zip / "araclar" / "y.txt").write_bytes(b"temiz")
        _git_depo(temiz, sk, ["skills/x.md"])
        _git_depo(alt, {**sk, "alt/skills/x.md": "temiz\n"}, ["skills/x.md"])
        (alt / "alt" / ".git").mkdir()
        (d / "e" / "skills").mkdir(parents=True)
        (d / "f").mkdir()
        (d / "f" / "skills").mkdir()
        (d / "f" / "skills" / "x.md").write_bytes(b"CVE-2026-12345")
        (d / "g" / "skills").mkdir(parents=True)
        (d / "g" / "skills" / "x.md").write_bytes(b"temiz")
        (d / "g" / "araclar").mkdir()
        (d / "g" / "araclar" / "__pycache__").mkdir()
        (d / "g" / "araclar" / "__pycache__" / "m.pyc").write_bytes(b"x CANARY_SABIT_DENEME y")
        (d / "g" / "__pycache__").mkdir()
        (d / "g" / "__pycache__" / "n.pyc").write_bytes(b"CANARY_SABIT_DENEME")
        (alt / "alt_b" / "skills").mkdir(parents=True)
        (alt / "alt_b" / "skills" / "x.md").write_bytes(b"temiz")

        def hata(_yol):
            raise PermissionError("kilit taklidi")

        def hata_agac(yol):
            if "skills" in Path(yol).parts:
                return Path(yol).read_bytes()
            raise PermissionError("kilit taklidi")
        r = {"agac": kapi(sadece_agac, deneme), "zip": kapi(sadece_zip, deneme), "temiz": kapi(temiz, deneme), "alt": kapi(alt / "alt", deneme), "gitsiz": kapi(d / "g", deneme),
             "alt_dizin": kapi(alt / "alt_b", deneme), "agac_okunamaz": kapi(sadece_agac, deneme, hata_agac), "okunamaz": kapi(temiz, deneme, hata), "bos": kapi(d / "e", deneme), "cve_gitsiz": kapi(d / "f", deneme)}
    return [("sabit_kapi_agac_dali", r["agac"][0] == "FAIL" and "ağaç 1/" in r["agac"][1] and "zip 0/" in r["agac"][1], True, "B-01 imza yalnız ağaçta (commit dışı): FAIL, ağaç 1 · zip 0, özet biçimi korunur"),
            ("sabit_kapi_zip_dali", r["zip"][0] == "FAIL" and "zip 1/" in r["zip"][1] and "ağaç 0/" in r["zip"][1], True, "B-01 imza yalnız commit'te (zip'te): FAIL, zip 1 · ağaç 0"),
            ("sabit_kapi_temiz_pass", r["temiz"][0] == "PASS" and "zip 0/" in r["temiz"][1], True, "B-01 temiz depo PASS (zip ölçüldü, 0 eşleşme)"),
            ("sabit_kapi_git_koku_degil", r["alt"][0] == "ÖLÇÜLEMEDİ" and "zip" in r["alt"][1], True, "B-03 bozuk/boş .git + üst dizinde depo: zip ÖLÇÜLEMEDİ (üst depoya düşmez, 0/0 PASS değil)"),
            ("sabit_kapi_pycache_bulunur", r["gitsiz"][0] == "FAIL" and "ağaç 2/" in r["gitsiz"][1], True, "B-04 ignore'lu __pycache__ altındaki (iç içe VE kökteki) imza ağaç taramasında BULUNUR (git'siz dizinde de FAIL baskındır)"),
            ("sabit_kapi_alt_dizin", r["alt_dizin"][0] == "ÖLÇÜLEMEDİ" and "zip ölçülemedi" in r["alt_dizin"][1], True, "B-03 kök bir deponun ALT dizini (kendi .git'i yok): zip ÖLÇÜLEMEDİ, üst deponun arşivi taranmaz"),
            ("sabit_kapi_agac_okunamaz", r["agac_okunamaz"][0] == "ÖLÇÜLEMEDİ" and "ağaç okunamadı" in r["agac_okunamaz"][1], True, "B-02 yalnız ağaç dosyası okunamazsa (skills okunur) ÖLÇÜLEMEDİ, sebep 'ağaç okunamadı'"),
            ("sabit_kapi_okunamaz", r["okunamaz"][0] == "ÖLÇÜLEMEDİ" and "okunamadı" in r["okunamaz"][1], True, "B-02 okunamayan dosya traceback değil ÖLÇÜLEMEDİ"),
            ("sabit_kapi_skills_bos", r["bos"][0] == "ÖLÇÜLEMEDİ" and "skills/ bos" in r["bos"][1], True, "E-03 skills/ boşsa ÖLÇÜLEMEDİ (sessiz PASS değil)"),
            ("sabit_kapi_fail_baskin", r["cve_gitsiz"][0] == "FAIL" and "CVE 1" in r["cve_gitsiz"][1], True, "B-02 bulgu varken zip ölçülemese de FAIL baskındır (ÖLÇÜLEMEDİ'ye düşmez)")]


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali (kapi() vakalari gecici GERCEK git deposunda; imza vakalari zararsiz deneme dizgisiyle)."""
    sd, ki = f"{SKILL_DIR}/gedik-tr/references/serit-D-yapayzeka.md", f"{SKILL_DIR}/gedik-tr/references/{ISTISNA[0]}"
    temiz = {sd: "| D8.6 | SDK sürümü tarayıcıdan eşlenir | YÜKSEK |\n", ki: "# lowest per kind: " + ISTISNA[2] + "; bad = not a number\n"}
    ek = lambda yol, s: {**temiz, yol: temiz[yol] + s}  # noqa: E731
    v = [("sabit_temiz", _yakti(temiz), False, "Y1b temiz skill (advisory/tarayıcı eşlemesi + 4.6.2 sınıf kuralı) KIRMIZI yakmaz")]
    for ad, yol, s in (("cve_ascii", sd, "CVE-2026-12345"), ("cve_kucuk", sd, "cve-2026-1234"), ("cve_unicode_tire", sd, "CVE‑2026‑12345"), ("cve_eksi_u2212", sd, "CVE−2026−12345"), ("cve_alt_cizgi", sd, "CVE_2026_12345"),
                       ("ghsa", sd, "GHSA-abcd-1234-wxyz"), ("ghsa_alt_cizgi", sd, "GHSA_abcd_1234_wxyz"), ("esik_kucuktur", sd, "<1.2.3"), ("esik_buyukesit", sd, "x >=1.2.3"), ("esik_unicode", sd, "≥ 1.2.3"), ("esik_buyuk_v", sd, "<V1.2.3"),
                       ("esik_html_ham", sd, "&#60;1.2.3"), ("istisna_baska_surum", ki, "< 4.6.3"), ("istisna_baska_baglam", ki, "x < 4.6.2 ise açık"), ("istisna_alt_surum", ki, "old < 4.6.2.1 <= new"), ("istisna_baska_dosya", sd, "< " + ISTISNA[1])):
        v.append((f"sabit_{ad}", _yakti(ek(yol, s)), True, f"Y1b {ad}: sabit kimlik/eşik eklenirse KIRMIZI"))
    v.append(("sabit_istisna_baska_dizin", _yakti({f"{SKILL_DIR}/gedik-tr/{ISTISNA[0]}": temiz[ki]}), True, "EK 1 istisna yalnız references/ altındaki kural dosyasında (başka dizinde aynı ad KIRMIZI)"))
    v.append(("sabit_istisna_yalniz_kural", say(temiz)[3] == 1 and not _yakti(temiz), True, "Y1b 4.6.2 sınıf kuralı sayılır ama KIRMIZI yakmaz (istisna 1)"))
    return v + _kapi_vakalari() + _imza_vakalari()


def _imza_vakalari():
    im = imzalar()
    kaynak = (Path(__file__).resolve().parent / "olay_fixture.py").read_bytes()
    v = [("imza_bellek_bulur", all(bul("x", b"a" + i + b"b", im) for i in im) and len(im) == 3, True, "Y3(a) parçalardan kurulan üç birleşik dizgi bellekte bulunur"),
         ("imza_temiz_bulmaz", bool(bul("x", b"<?php echo 1;", im)), False, "Y3(a) dizgisiz içerik yanlış-pozitif vermez"),
         ("imza_parca_tek_basina", any(bul("x", p.encode("utf-8"), im) for ps in olay_fixture.SHELL_PARCALARI for p in ps), False, "Y3(a) hiçbir parça tek başına birleşik dizgiyi taşımaz"),
         ("imza_olay_fixture_dosyasi", bool(bul("olay_fixture.py", kaynak, im)), False, "Y3(a) olay_fixture.py kaynağında birleşik dizgi YOK (üç dizgi)")]
    with gecici_dizin("sabit-") as d:
        (d / "a.txt").write_bytes(b"x CANARY_SABIT_DENEME y")
        (d / "b.txt").write_bytes(b"temiz")
        (d / "_calisma").mkdir()
        (d / "_calisma" / "c.txt").write_bytes(b"CANARY_SABIT_DENEME")
        (d / "alt" / "_calisma").mkdir(parents=True)
        (d / "alt" / "_calisma" / "e.txt").write_bytes(b"CANARY_SABIT_DENEME")
        n, es = agac_tara(d, [b"CANARY_SABIT_DENEME"])
    v.append(("imza_yuruyus_bulur", n == 3 and sorted(es) == ["a.txt", "alt/_calisma/e.txt"], True, "Y3(a) yürüyüş her dosyayı tarar; yalnız KÖKÜN altındaki _calisma/ atlanır (iç içe _calisma/ taranır)"))
    return v


def pozitif_kontrol():
    sorun = [f"{ad}: {et}" for ad, s, b, et in oz_test_vakalari() if s != b]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (CVE/GHSA/eşik/birleşik dizgi eklenince KIRMIZI — ağaç ve zip dalları ayrı ayrı —, temiz skill YEŞİL, skills/ yok/boş/okunamaz/git koku değil ÖLÇÜLEMEDİ)"))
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
