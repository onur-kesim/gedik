#!/usr/bin/env python3
"""dagitim_kapisi.py — dagitim ve iz kapisi (v2.14.1). Bes sey:
  1. claude.ai yukleme sinirlari: eklenti aciklamasi <=500, her SKILL.md `description` <=1024 karakter
     (O40 olcumu: v2.14.0 zip'i 533/1111/1109 ile REDDEDILDI; Cowork'un olctugu uc sinir, baska kural bilinmiyor).
  2. Surum esitligi: plugin.json = marketplace.json = SKILL.md TR+EN baslik (vX.Y.Z); SKILL.md'de kilitli rapor satiri.
  3. README x2'de "yuklenen kopya kendiliginden guncellenmez" kurulum cumlesi.
  4. Iz: skills/** icinde python cagrilari `-B`; mktemp / TMPDIR / /tmp/ yok (calisma dizini = projenin _calisma/gedik-<id>/).
  5. Release zip'i: git archive (yalniz eklenti kokleri; _calisma ve .github GIRMEZ) + ayni denetim.
Kullanim (depo kokunde):
  python -B araclar/dagitim_kapisi.py                           depoyu denetler (0 PASS, 1 FAIL, 2 olculemedi)
  python -B araclar/dagitim_kapisi.py --pozitif-kontrol         kor kapi oz-testi (bozuk girdi KIRMIZI yakmali)
  python -B araclar/dagitim_kapisi.py --zip-uret REF CIKTI.zip --beklenen X.Y.Z    zip uretir + denetler
  python -B araclar/dagitim_kapisi.py --zip-denetle CIKTI.zip --beklenen X.Y.Z     var olan zip'i denetler
Yalniz standart kutuphane; diskte yalniz --zip-uret CIKTI dosyasini yazar.
"""
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

REPO = Path(__file__).resolve().parent.parent
SINIR_PLUGIN, SINIR_SKILL = 500, 1024
ZIP_KOKLER = (".claude-plugin", "skills", "LICENSE", "README.md")  # v2.14.0 yuklemesinde claude.ai'nin KABUL ETTIGI uye kumesi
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


def manifest_ihlalleri(m, beklenen=None):
    """Aciklama sinirlari (500/1024 karakter) + surum esitligi. Donus: (ihlaller, surumler)."""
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
        elif ilk not in ZIP_KOKLER:
            ihlal.append(f"beklenmeyen üye (sarmalayıcı dizin mi?): {n}")
    return ihlal


def zip_ihlalleri(kaynak, beklenen):
    """kaynak: zip yolu ya da dosya benzeri. Donus: ihlal listesi (bos = temiz)."""
    with zipfile.ZipFile(kaynak) as z:
        adlar = z.namelist()
        metin = {n: z.read(n).decode("utf-8") for n in (PLUGIN, MARKET, SKILL_EN, SKILL_TR) if n in adlar}
    eksik = [n for n in (PLUGIN, MARKET, SKILL_EN, SKILL_TR) if n not in metin]
    if eksik:
        return zip_uye_ihlalleri(adlar) + [f"zip'te yok: {n}" for n in eksik]
    return zip_uye_ihlalleri(adlar) + manifest_ihlalleri(metin, beklenen)[0]


def zip_uret(ref, cikti, kok=REPO):
    # core.autocrlf=false: Windows'ta (autocrlf=true) `git archive` uyeleri CRLF yazar; CI (Linux) LF yazar. Zip her yerde ayni olsun (D4 ilk tur, 2026-12-07).
    p = subprocess.run(["git", "-c", "core.autocrlf=false", "archive", "--format=zip", "-o", str(cikti), ref, "--", *ZIP_KOKLER], cwd=kok,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stderr or "").strip()


def _oku(kok, yol):
    return (Path(kok) / yol).read_text(encoding="utf-8", errors="replace")


def repo_ihlalleri(kok):
    m = {y: _oku(kok, y) for y in (PLUGIN, MARKET, SKILL_EN, SKILL_TR)}
    ihlal, surum = manifest_ihlalleri(m)
    skill = {y: m[y] for y in RAPOR_SATIRI}
    ihlal += rapor_ve_readme_ihlalleri(skill, {y: _oku(kok, y) for y in README_CUMLE})
    dosyalar = {p.relative_to(kok).as_posix(): p.read_text(encoding="utf-8", errors="replace")
                for p in sorted(Path(kok, "skills").rglob("*.md"))}
    return ihlal + iz_ihlalleri(dosyalar), surum, len(dosyalar)


def kapi(kok):
    """kapilar.py zinciri icin: (PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    try:
        ihlal, surum, adet = repo_ihlalleri(kok)
    except OSError as e:
        return "ÖLÇÜLEMEDİ", f"dosya okunamadı: {type(e).__name__}"
    if ihlal:
        return "FAIL", f"{len(ihlal)} ihlal: " + "; ".join(ihlal[:3])
    return "PASS", f"sürüm {next(iter(set(surum.values())))} dört yerde eşit · açıklama ≤{SINIR_PLUGIN}/{SINIR_SKILL} · {adet} skill dosyasında iz 0"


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
    return [("bozuk_aciklama_surum", all(manifest_ihlalleri(b)[0] for b in bozuk), True, "H1 açıklama 501/1025 ve sürüm ayrımı: KIRMIZI"),
            ("temiz_aciklama_sinir", bool(manifest_ihlalleri(m, "9.9.9")[0]), False, "H1 yanlış-pozitif: tam 500/1024 + eşit sürüm temiz"),
            ("bozuk_rapor_readme", all(bozuk_rapor + bozuk_readme), True, "H1 rapor satırı / README cümlesi silinince KIRMIZI"),
            ("temiz_rapor_readme", bool(rapor_ve_readme_ihlalleri(skill_tam, readme_tam)), False, "H1 yanlış-pozitif"),
            ("bozuk_iz", all(ihlalli(s) for s in iz_bozuk), True, "H5 -B'siz python / mktemp / TMPDIR / /tmp/ KIRMIZI"),
            ("temiz_iz", any(ihlalli(s) for s in iz_temiz), False, "H5 yanlış-pozitif (-B, düz yazı, _calisma)"),
            ("bozuk_zip", all(zip_ihlalleri(_zip_bellek(z), "9.9.9") for z in zip_bozuk), True, "H1 zip: _calisma/.github/sarmalayıcı/sürüm KIRMIZI"),
            ("temiz_zip", bool(zip_ihlalleri(_zip_bellek(zip_ok), "9.9.9")), False, "H1 zip yanlış-pozitif")]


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
    ihlal = zip_ihlalleri(yol, beklenen)
    print(f"zip {yol}: {'FAIL — ' + str(len(ihlal)) + ' ihlal' if ihlal else 'PASS — sürüm ' + beklenen + ', _calisma/.github yok, açıklama sınırları sağlandı'}")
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
