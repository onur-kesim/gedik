#!/usr/bin/env python3
"""dagitim_kapisi.py — dagitim ve iz kapisi (v2.14.2). Alti sey:
  1. claude.ai yukleme sinirlari: eklenti aciklamasi <=500, her SKILL.md `description` <=1024 karakter
     (O40 olcumu: v2.14.0 zip'i 533/1111/1109 ile REDDEDILDI; Cowork'un olctugu uc sinir, baska kural bilinmiyor).
  2. Surum esitligi: plugin.json = marketplace.json = SKILL.md TR+EN baslik (vX.Y.Z); SKILL.md'de kilitli rapor satiri.
  3. README x2'de "yuklenen kopya kendiliginden guncellenmez" kurulum cumlesi.
  4. Iz: skills/** icinde python cagrilari `-B`; mktemp / TMPDIR / /tmp/ yok (calisma dizini = projenin _calisma/gedik-<id>/).
  5. Release zip'i: git archive (eklenti kokleri + skill'in cagirdigi araclar/ KAPANISI; _calisma ve .github GIRMEZ) + ayni denetim.
  6. PAKET BUTUNLUGU (v2.14.2 O2): skill metninin andigi her yol (`araclar/*.py|json`, `<araclar-yolu>/...`, `references/*.md`) zip'te VAR; araclarin
     bagimliliklari (import edilen yerel modul, kodun actigi sema dosyasi) dahil; fazladan araclar/ uyesi YOK; zip yalitilmis dizine acilip araclar CALISIR
     (bulgu_kapisi.py --pozitif-kontrol; --tam ile php_kapisi.py --pozitif-kontrol da). `try: import x / except ImportError` istege baglidir (zorunlu sayilmaz).
Kullanim (depo kokunde):
  python -B araclar/dagitim_kapisi.py                           depoyu denetler (0 PASS, 1 FAIL, 2 olculemedi)
  python -B araclar/dagitim_kapisi.py --pozitif-kontrol         kor kapi oz-testi (bozuk girdi KIRMIZI yakmali)
  python -B araclar/dagitim_kapisi.py --zip-uret REF CIKTI.zip --beklenen X.Y.Z    zip uretir + denetler
  python -B araclar/dagitim_kapisi.py --zip-denetle CIKTI.zip --beklenen X.Y.Z     var olan zip'i denetler (+ yalitilmis dizinde araclari calistirir; --tam: php pozitif kontrolu de, ~45 sn)
Yalniz standart kutuphane; diskte yalniz --zip-uret CIKTI dosyasini ve _calisma/zip-*/ gecici dizinini (bitince silinir) yazar.
"""
import ast
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

import surum_kapisi  # noqa: E402
from paket_butunlugu import (ARACLAR_KOK, ZIP_KOKLER, _git, anilan_araclar, araclar_kapanisi, butunluk_vakalari, gecici_dizin_sorunlari,  # noqa: E402
                             repo_araclar_adlari, skill_metinleri, uye_calistir_ihlalleri, uyeler_calisma_agacindan, zip_butunluk_ihlalleri)
REPO = Path(__file__).resolve().parent.parent
SINIR_PLUGIN, SINIR_SKILL = 500, 1024
YASAK_UYE = ("_calisma", ".github")
PLUGIN, MARKET = ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"
SKILL_EN, SKILL_TR = "skills/gedik/SKILL.md", "skills/gedik-tr/SKILL.md"
RAPOR_SATIRI = {SKILL_EN: "gedik version: <x.y.z>", SKILL_TR: "gedik sürümü: <x.y.z>"}
README_CUMLE = {"README.md": "does not update itself", "README.tr.md": "kendiliğinden güncellenmez"}
BASLIK_SURUM = re.compile(r"^# .*\(v(\d+\.\d+\.\d+)\)\s*$", re.M)
PY_CAGRI = re.compile(r"\bpython3?\b((?:\s+-X\s+\S+|\s+-[A-Za-z]+)*)\s+(?:<[^>\s]*>|[^\s`\"']*\.py\b)")
SAHIPTE_IZ = re.compile(r"mktemp|\$\{?TMPDIR|/tmp/")


def aciklama_oku(metin):
    """SKILL.md on bilgisindeki `description:` degeri (tek satir + girintili devam satirlari); yoksa None."""
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", metin, re.S)
    satirlar = m.group(1).splitlines() if m else []
    for i, s in enumerate(satirlar):
        if s.startswith("description:"):
            deger = [s[len("description:"):].strip()]
            for devam in satirlar[i + 1:]:
                if not devam.startswith((" ", "\t")):
                    break
                deger.append(devam.strip())
            return " ".join(d for d in deger if d)
    return None


def _surum_ve_aciklamalar(m):
    """m: {yol: metin} -> ({yer: surum}, {yer: aciklama}); okunamayan manifest KeyError/ValueError firlatir."""
    p, mk = json.loads(m[PLUGIN]), json.loads(m[MARKET])
    surum = {"plugin.json": p.get("version"), "marketplace.json": mk["plugins"][0].get("version")}
    aciklama = {"plugin.json": p.get("description")}
    for yol, ad in ((SKILL_EN, "SKILL EN"), (SKILL_TR, "SKILL TR")):
        sv = BASLIK_SURUM.findall(m[yol])
        surum[f"{ad} başlık"] = sv[0] if sv else None
        aciklama[ad] = aciklama_oku(m[yol])
    return surum, aciklama


def changelog_ihlalleri(changelog, surum):
    """release.yml Release notlarini CHANGELOG.md'deki `## [x.y.z]` bolumunden alir (AYNI duzenli ifade); surumun bolumu YOKSA ya da BOSSA ihlal (yoksa Release govdesi 'bolum yok - OLCULEMEDI' olur, is yesil biter; v2.16.0 V4-19)."""
    m = re.search(r"^## \[" + re.escape(surum) + r"\][^\n]*\n(.*?)(?=^## \[|\Z)", changelog, re.S | re.M)
    return [] if m and m.group(1).strip() else [f"CHANGELOG.md'de `## [{surum}]` bölümü yok ya da boş (Release notları buradan gelir; yoksa gövde 'bölüm yok - OLCULEMEDI' olur, iş yeşil biter)"]


def manifest_ihlalleri(m, beklenen=None):
    """Aciklama sinirlari (500/1024 karakter) + surum esitligi (+ `CHANGELOG.md` anahtari verilmisse surumun bolumu). Donus: (ihlaller, surumler)."""
    try:
        surum, aciklama = _surum_ve_aciklamalar(m)
    except (KeyError, ValueError, IndexError, TypeError, AttributeError) as e:
        return [f"manifest/SKILL okunamadı: {type(e).__name__} {str(e)[:60]}"], {}
    ihlal = []
    for yer, sinir in (("plugin.json", SINIR_PLUGIN), ("SKILL EN", SINIR_SKILL), ("SKILL TR", SINIR_SKILL)):
        a = aciklama.get(yer)
        if a is None:
            ihlal.append(f"{yer}: description yok")
        elif len(a) > sinir:
            ihlal.append(f"{yer}: description {len(a)} karakter > {sinir} (claude.ai yüklemeyi REDDEDER)")
    degerler = set(surum.values())
    if "CHANGELOG.md" in m and len(degerler) == 1 and None not in degerler:
        ihlal += changelog_ihlalleri(m["CHANGELOG.md"], next(iter(degerler)))
    if None in degerler:
        ihlal.append("sürüm okunamadı: " + ", ".join(y for y, v in surum.items() if v is None))
    elif len(degerler) > 1:
        ihlal.append("sürüm eşit değil: " + ", ".join(f"{y}={v}" for y, v in surum.items()))
    elif beklenen and degerler != {beklenen}:
        ihlal.append(f"sürüm {degerler.pop()} ≠ beklenen {beklenen}")
    return ihlal, surum


def rapor_ve_readme_ihlalleri(skill_metin, readme_metin):
    """SKILL.md'de kilitli rapor satiri, README x2'de kurulum cumlesi. Girdi: {yol: metin}."""
    ihlal = [f"{y}: '{s}' satırı yok" for y, s in RAPOR_SATIRI.items() if s not in skill_metin.get(y, "")]
    ihlal += [f"{y}: '{s}' cümlesi yok" for y, s in README_CUMLE.items() if s not in readme_metin.get(y, "")]
    return ihlal


def py_cagri_ihlali(satir):
    """`python [secenekler] <betik.py | <yol>>` cagrisi `-B` (ya da PYTHONDONTWRITEBYTECODE=1) olmadan mi?"""
    for m in PY_CAGRI.finditer(satir):
        harfler = "".join(t[1:] for t in m.group(1).split() if t.startswith("-") and t != "-X")
        if "B" not in harfler and "PYTHONDONTWRITEBYTECODE=1" not in satir:
            return True
    return False


def iz_ihlalleri(dosyalar):
    """dosyalar: {yol: metin} (skills/**). Sahibin makinesinde iz birakan kalip: -B'siz python, mktemp, TMPDIR, /tmp/."""
    ihlal = []
    for yol, metin in dosyalar.items():
        for no, satir in enumerate(metin.splitlines(), 1):
            if py_cagri_ihlali(satir):
                ihlal.append(f"{yol}:{no} python -B yok")
            if SAHIPTE_IZ.search(satir):
                ihlal.append(f"{yol}:{no} mktemp/TMPDIR//tmp/ (çalışma dizini projenin _calisma/gedik-<id>/ olmalı)")
    return ihlal


def zip_uye_ihlalleri(adlar):
    ihlal = []
    for n in adlar:
        ilk = n.split("/")[0]
        if ilk in YASAK_UYE:
            ihlal.append(f"yasak üye: {n}")
        elif ilk not in ZIP_KOKLER + (ARACLAR_KOK,):
            ihlal.append(f"beklenmeyen üye (sarmalayıcı dizin mi?): {n}")
    return ihlal


def zip_ihlalleri(kaynak, beklenen, calistir=False, tam=False):
    """kaynak: zip yolu ya da dosya benzeri. Donus: ihlal listesi (bos = temiz). calistir: acilmis zip'te araclari da calistirir."""
    with zipfile.ZipFile(kaynak) as z:
        adlar = z.namelist()
        uyeler = {n: z.read(n) for n in adlar if not n.endswith("/")}
    metin = {n: uyeler[n].decode("utf-8") for n in (PLUGIN, MARKET, SKILL_EN, SKILL_TR) if n in uyeler}
    eksik = [n for n in (PLUGIN, MARKET, SKILL_EN, SKILL_TR) if n not in metin]
    if eksik:
        return zip_uye_ihlalleri(adlar) + [f"zip'te yok: {n}" for n in eksik]
    ihlal = zip_uye_ihlalleri(adlar) + manifest_ihlalleri(metin, beklenen)[0]
    ihlal += zip_butunluk_ihlalleri(uyeler, repo_araclar_adlari(REPO))
    if calistir:
        ihlal += uye_calistir_ihlalleri(uyeler, tam)
    return ihlal


def zip_uret(ref, cikti, kok=REPO):
    """git archive: ZIP_KOKLER + skill'in andigi araclar/ KAPANISI (kapanis ref'in KENDI icerigindeki metinlerden hesaplanir)."""
    # core.autocrlf=false: Windows'ta (autocrlf=true) `git archive` uyeleri CRLF yazar; CI (Linux) LF yazar. Zip her yerde ayni olsun (D4 ilk tur, 2026-12-07).
    taban = _git(["archive", "--format=zip", ref, "--", *ZIP_KOKLER], kok, binary=True)
    if taban.returncode:
        return taban.returncode, (taban.stderr or b"").decode("utf-8", "replace").strip()
    with zipfile.ZipFile(io.BytesIO(taban.stdout)) as z:
        uyeler = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    ls = _git(["ls-tree", "--name-only", ref, f"{ARACLAR_KOK}/"], kok)
    repo_a = {x.split("/", 1)[1] for x in ls.stdout.split() if "/" in x}

    def oku(yol):
        p = _git(["show", f"{ref}:{yol}"], kok, binary=True)
        return p.stdout if p.returncode == 0 else None
    gor, _eksik = araclar_kapanisi(anilan_araclar(skill_metinleri(uyeler)), oku, repo_a)
    p = _git(["archive", "--format=zip", "-o", str(cikti), ref, "--", *ZIP_KOKLER, *[f"{ARACLAR_KOK}/{g}" for g in sorted(gor)]], kok)
    return p.returncode, (p.stderr or "").strip()


def _oku(kok, yol):
    return (Path(kok) / yol).read_text(encoding="utf-8", errors="replace")


def repo_ihlalleri(kok):
    m = {y: _oku(kok, y) for y in (PLUGIN, MARKET, SKILL_EN, SKILL_TR, "CHANGELOG.md")}
    ihlal, surum = manifest_ihlalleri(m)
    skill = {y: m[y] for y in RAPOR_SATIRI}
    ihlal += rapor_ve_readme_ihlalleri(skill, {y: _oku(kok, y) for y in README_CUMLE})
    uyeler, repo_a = uyeler_calisma_agacindan(kok)  # O2: calisma agacinin zip uye kumesi
    ihlal += zip_butunluk_ihlalleri(uyeler, repo_a) + uye_calistir_ihlalleri(uyeler)
    ihlal += surum_kapisi.workflow_sorunlari(_oku(kok, ".github/workflows/release.yml"), _oku(kok, ".github/workflows/ci.yml"))  # v2.14.3 Y2: Release kirmizi CI ile acilamaz
    ihlal += gecici_dizin_sorunlari({p.relative_to(kok).as_posix(): p.read_text(encoding="utf-8", errors="replace") for p in sorted(Path(kok, "araclar").glob("*.py"))})  # v2.14.3 Y1/Y3
    dosyalar = {p.relative_to(kok).as_posix(): p.read_text(encoding="utf-8", errors="replace")
                for p in sorted(Path(kok, "skills").rglob("*.md"))}
    return ihlal + iz_ihlalleri(dosyalar), surum, len(dosyalar)


def kapi(kok):
    """kapilar.py zinciri icin: (PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    try:
        ihlal, surum, adet = repo_ihlalleri(kok)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "ÖLÇÜLEMEDİ", f"dosya okunamadı / araç çalıştırılamadı: {type(e).__name__}"
    if ihlal:
        return "FAIL", f"{len(ihlal)} ihlal: " + "; ".join(ihlal[:3])
    return "PASS", f"sürüm {next(iter(set(surum.values())))} dört yerde eşit · açıklama ≤{SINIR_PLUGIN}/{SINIR_SKILL} · {adet} skill dosyasında iz 0 · zip bütünlüğü (araç kapanışı + references) + açılmış dizinde araçlar çalışır"


# ---------- kor kapi oz-testi (D1) ----------
def _sentetik(plugin_n=500, skill_n=1024, surum="9.9.9", **ez):
    """Temiz sentetik manifest kumesi; ez: yol -> metin ezmeleri (bozuk varyant)."""
    def skill(ad, n):
        return f"---\nname: {ad}\ndescription: {'a' * n}\n---\n# GEDIK — Test (v{surum})\n"
    m = {PLUGIN: json.dumps({"version": surum, "description": "p" * plugin_n}),
         MARKET: json.dumps({"plugins": [{"version": surum}]}), SKILL_EN: skill("gedik", skill_n), SKILL_TR: skill("gedik-tr", skill_n)}
    m.update(ez)
    return m


def _zip_bellek(uyeler):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for ad, icerik in uyeler.items():
            z.writestr(ad, icerik)
    b.seek(0)
    return b


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali."""
    m = _sentetik()
    bozuk = [_sentetik(plugin_n=501), _sentetik(skill_n=1025),
             _sentetik(**{SKILL_TR: m[SKILL_TR].replace("a" * 1024, "a" * 1025)}),
             _sentetik(**{SKILL_EN: m[SKILL_EN].replace("v9.9.9", "v9.9.8")}),
             _sentetik(**{MARKET: json.dumps({"plugins": [{"version": "9.9.8"}]})})]
    skill_tam = {y: s + "\n" for y, s in RAPOR_SATIRI.items()}
    readme_tam = dict(README_CUMLE)
    bozuk_rapor = [rapor_ve_readme_ihlalleri({**skill_tam, y: "x"}, readme_tam) for y in RAPOR_SATIRI]
    bozuk_readme = [rapor_ve_readme_ihlalleri(skill_tam, {**readme_tam, y: "x"}) for y in README_CUMLE]
    iz_bozuk = ["python <araclar-path>/bulgu_kapisi.py --dosya x", "python3 -X utf8 araclar/kapilar.py", 'T="$(mktemp -d)"',
                'R="${TMPDIR:-/tmp}/gedik-$ID"', "cp x /tmp/gedik-1"]
    iz_temiz = ["python -B <araclar-path>/bulgu_kapisi.py --dosya x", "python3 -BX utf8 araclar/kapilar.py",
                "PYTHONDONTWRITEBYTECODE=1 python x.py", "`python -c`, `tee` ile aynı sonuç", "python is not assumed", "R=\"$PWD/_calisma/gedik-$ID\""]
    ihlalli = lambda satir: bool(iz_ihlalleri({"x.md": satir}))  # noqa: E731
    zip_ok = {PLUGIN: m[PLUGIN], MARKET: m[MARKET], SKILL_EN: m[SKILL_EN], SKILL_TR: m[SKILL_TR], "LICENSE": "x"}
    zip_bozuk = [{**zip_ok, "_calisma/x.md": "y"}, {**zip_ok, ".github/w.yml": "y"}, {"gedik-9/" + n: v for n, v in zip_ok.items()},
                 {**zip_ok, PLUGIN: json.dumps({"version": "9.9.8", "description": "p"})}]
    cl_bozuk = ["# x\n## [9.9.8]\n- y\n", "# x\n## [9.9.9] — taslak\n\n## [9.9.8]\n- y\n", "# x\n## [9.9.90]\n- y\n", "# x\n## [9x9x9]\n- y\n", "# x\n## [Unreleased]\n- y\n", ""]
    cl_temiz = "# x\n## [Unreleased]\n\n## [9.9.9] — 2026-01-01 (TASLAK)\n### a\n- y\n\n## [9.9.8]\n- z\n"
    return butunluk_vakalari() + surum_kapisi.oz_test_vakalari() + [("bozuk_aciklama_surum", all(manifest_ihlalleri(b)[0] for b in bozuk), True, "H1 açıklama 501/1025 ve sürüm ayrımı: KIRMIZI"),
            ("temiz_aciklama_sinir", bool(manifest_ihlalleri(m, "9.9.9")[0]), False, "H1 yanlış-pozitif: tam 500/1024 + eşit sürüm temiz"),
            ("bozuk_rapor_readme", all(bozuk_rapor + bozuk_readme), True, "H1 rapor satırı / README cümlesi silinince KIRMIZI"),
            ("temiz_rapor_readme", bool(rapor_ve_readme_ihlalleri(skill_tam, readme_tam)), False, "H1 yanlış-pozitif"),
            ("bozuk_iz", all(ihlalli(s) for s in iz_bozuk), True, "H5 -B'siz python / mktemp / TMPDIR / /tmp/ KIRMIZI"),
            ("temiz_iz", any(ihlalli(s) for s in iz_temiz), False, "H5 yanlış-pozitif (-B, düz yazı, _calisma)"),
            ("bozuk_zip", all(zip_ihlalleri(_zip_bellek(z), "9.9.9") for z in zip_bozuk), True, "H1 zip: _calisma/.github/sarmalayıcı/sürüm KIRMIZI"),
            ("temiz_zip", bool(zip_ihlalleri(_zip_bellek(zip_ok), "9.9.9")), False, "H1 zip yanlış-pozitif"),
            ("bozuk_changelog", all(manifest_ihlalleri(_sentetik(**{"CHANGELOG.md": c}))[0] for c in cl_bozuk), True, "V4-19 CHANGELOG'da sürüm bölümü yok / boş / başka sürüm (9.9.90; 9x9x9: nokta joker değil) / yalnız [Unreleased]: KIRMIZI"),
            ("temiz_changelog", bool(manifest_ihlalleri(_sentetik(**{"CHANGELOG.md": cl_temiz}))[0]), False, "V4-19 yanlış-pozitif: taslak başlıklı ama gövdesi dolu bölüm temiz")]


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (bozuk girdi KIRMIZI, temiz girdi YEŞİL)"))
    return 1 if sorun else 0


def _arg(argv, ad):
    return argv[argv.index(ad) + 1] if ad in argv and argv.index(ad) + 1 < len(argv) else None


def _konumlu(argv, bayrak, n):
    """bayraktan sonraki ilk `--`e kadar n konumlu arguman; eksikse None."""
    ek = []
    for a in argv[argv.index(bayrak) + 1:]:
        if a.startswith("--"):
            break
        ek.append(a)
    return ek[:n] if len(ek) >= n else None


def zip_komutu(argv):
    uret = "--zip-uret" in argv
    ek = _konumlu(argv, "--zip-uret" if uret else "--zip-denetle", 2 if uret else 1)
    beklenen = _arg(argv, "--beklenen")
    if not ek or not beklenen:
        print("kullanım: --zip-uret REF CIKTI.zip --beklenen X.Y.Z  |  --zip-denetle ZIP --beklenen X.Y.Z")
        return 2
    yol = ek[-1]
    if uret:
        rc, hata = zip_uret(*ek)
        if rc:
            print(f"ÖLÇÜLEMEDİ — git archive başarısız (çıkış {rc}): {hata[:120]}")
            return 2
    ihlal = zip_ihlalleri(yol, beklenen, calistir=True, tam="--tam" in argv)
    print(f"zip {yol}: {'FAIL — ' + str(len(ihlal)) + ' ihlal' if ihlal else 'PASS — sürüm ' + beklenen + ', _calisma/.github yok, açıklama sınırları sağlandı, araç kapanışı + references tam, açılmış dizinde araçlar çalışıyor'}")
    for i in ihlal:
        print("  " + i)
    return 1 if ihlal else 0


def main(argv):
    if "--pozitif-kontrol" in argv:
        return pozitif_kontrol()
    if "--zip-uret" in argv or "--zip-denetle" in argv:
        return zip_komutu(argv)
    sonuc, kanit = kapi(REPO)
    print(f"{sonuc} — {kanit}")
    return {"PASS": 0, "FAIL": 1}.get(sonuc, 2)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
