#!/usr/bin/env python3
"""paket_butunlugu.py — O2 PAKET BUTUNLUGU (v2.14.2): dagitim_kapisi.py'nin parcasi (kod sagligi: dosya <=400 satir).
Skill metninin andigi her yol (`araclar/*.py|json`, `<araclar-yolu>/...`, `references/*.md`) zip'te VAR; araclarin bagimliliklari (import edilen yerel modul,
kodun actigi sema dosyasi) dahil; fazladan araclar/ uyesi YOK; uye kumesi yalitilmis dizine yazilip araclar CALISTIRILIR.
`try: import x / except ImportError` istege baglidir (zorunlu sayilmaz). Yalniz standart kutuphane."""
import ast
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from calisma_yeri import dizin_ac

REPO = Path(__file__).resolve().parent.parent
ZIP_KOKLER = (".claude-plugin", "skills", "LICENSE", "README.md")  # v2.14.0 yuklemesinde claude.ai'nin KABUL ETTIGI uye kumesi (+ araclar kapanisi)
ARACLAR_KOK = "araclar"  # zip'e YALNIZ skill'in andigi araclar + bagimlilik kapanisi girer (ZIP_KOKLER'e eklenmez: kapanis hesaplanir)
ARACLAR_ANMA = re.compile(r"(?:<araclar-(?:yolu|path)>|\baraclar)/([A-Za-z0-9_][A-Za-z0-9_.-]*\.(?:py|json))")
REFS_ANMA = re.compile(r"\breferences/([A-Za-z0-9_.-]+\.md)")
SKILL_DIZINLERI = ("skills/gedik/", "skills/gedik-tr/")
STDLIB = getattr(sys, "stdlib_module_names", frozenset())
HAM_GECICI = frozenset({"mkdtemp", "mkstemp", "TemporaryDirectory", "NamedTemporaryFile", "SpooledTemporaryFile", "gettempdir", "gettempdirb"})
GECICI_ISTISNA = ("araclar/calisma_yeri.py", "araclar/php_oz_")  # yardimcinin kendisi + ADLI istisna: php_oz_* (v2.14.3 Y3 kapsami disi; olculdu, DURUM'da yazili)


def _import_hatasi_yakalar(h):
    t = h.type
    adlar = list(t.elts) if isinstance(t, ast.Tuple) else [t]
    return t is None or any(isinstance(x, ast.Name) and x.id in ("ImportError", "ModuleNotFoundError", "Exception") for x in adlar)


def _istege_bagli(agac):
    """`try: ... except ImportError` govdelerindeki tum dugumlerin kimlikleri."""
    ids = set()
    for d in ast.walk(agac):
        if isinstance(d, ast.Try) and any(_import_hatasi_yakalar(h) for h in d.handlers):
            ids |= {id(x) for govde in d.body for x in ast.walk(govde)}
    return ids


def _import_adlari(d):
    if isinstance(d, ast.Import):
        return [a.name for a in d.names]
    return [d.module] if d.module and d.level == 0 else []


def py_bag(kaynak):
    """-> (zorunlu yerel modul adlari, json literalleri). `try: import x ... except ImportError` icindeki import ISTEGE BAGLIDIR (sayilmaz)."""
    agac = ast.parse(kaynak)
    istege, mod, lit = _istege_bagli(agac), set(), set()
    for d in ast.walk(agac):
        if isinstance(d, (ast.Import, ast.ImportFrom)) and id(d) not in istege:
            mod |= {a.split(".")[0] for a in _import_adlari(d)}
        elif isinstance(d, ast.Constant) and isinstance(d.value, str) and re.fullmatch(r"[A-Za-z0-9_.-]+\.json", d.value):
            lit.add(d.value)
    return {m for m in mod if m not in STDLIB}, lit


def araclar_kapanisi(basla, oku, repo_araclar):
    """basla: skill metninde anilan araclar/ dosya adlari. oku(yol) -> bytes | None. Donus: (kapanis kumesi, eksik adlar)."""
    gor, eksik, kuyruk = set(), set(), sorted(basla)
    while kuyruk:
        ad = kuyruk.pop()
        if ad in gor:
            continue
        veri = oku(f"{ARACLAR_KOK}/{ad}")
        if veri is None:
            eksik.add(ad)
            continue
        gor.add(ad)
        if ad.endswith(".py"):
            try:
                mod, lit = py_bag(veri.decode("utf-8"))
            except (SyntaxError, UnicodeDecodeError, ValueError):
                eksik.add(f"{ad} (ayrıştırılamadı)")
                continue
            kuyruk += [m + ".py" for m in mod] + [x for x in lit if x in repo_araclar]
    return gor, sorted(eksik)


def skill_metinleri(uyeler):
    return {n: b.decode("utf-8", "replace") for n, b in uyeler.items() if n.startswith("skills/") and n.endswith(".md")}


def anilan_araclar(metinler):
    return {m for t in metinler.values() for m in ARACLAR_ANMA.findall(t)}


def zip_butunluk_ihlalleri(uyeler, repo_araclar):
    """O2: uyeler {ad: bytes}. Skill'in andigi her araclar/ ve references/ dosyasi VAR; araclarin bagimliliklari VAR; fazladan araclar/ uyesi YOK."""
    metinler = skill_metinleri(uyeler)
    gor, eksik = araclar_kapanisi(anilan_araclar(metinler), lambda p: uyeler.get(p), repo_araclar)
    ihlal = [f"skill'in andığı ya da bağımlı olduğu dosya zip'te yok: {ARACLAR_KOK}/{e}" for e in eksik]
    mevcut = {n[len(ARACLAR_KOK) + 1:] for n in uyeler if n.startswith(ARACLAR_KOK + "/")}
    ihlal += [f"zip'te beklenmeyen araç üyesi (skill anmıyor, kimse import etmiyor): {ARACLAR_KOK}/{f}" for f in sorted(mevcut - gor)]
    for dizin in SKILL_DIZINLERI:
        tum = "\n".join(t for n, t in metinler.items() if n.startswith(dizin))
        for r in sorted(set(REFS_ANMA.findall(tum))):
            if f"{dizin}references/{r}" not in uyeler:
                ihlal.append(f"skill metni andığı halde zip'te yok: {dizin}references/{r}")
    return ihlal


def _git(args, kok, binary=False):
    return subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=kok, capture_output=True, **({} if binary else {"text": True, "encoding": "utf-8", "errors": "replace"}))


def repo_araclar_adlari(kok):
    p = _git(["ls-files", "--", ARACLAR_KOK], kok)
    if p.returncode:
        raise OSError("git ls-files başarısız")
    return {x.split("/", 1)[1] for x in p.stdout.split() if "/" in x}


def uyeler_calisma_agacindan(kok):
    """Calisma agacinin zip'e girecek uye kumesi (git izlenen ZIP_KOKLER + araclar kapanisi). Donus: ({ad: bytes}, repo_araclar)."""
    p = _git(["ls-files", "--", *ZIP_KOKLER], kok)
    if p.returncode:
        raise OSError("git ls-files başarısız")
    uyeler = {n: (Path(kok) / n).read_bytes() for n in p.stdout.split() if (Path(kok) / n).is_file()}
    repo_a = repo_araclar_adlari(kok)
    gor, _eksik = araclar_kapanisi(anilan_araclar(skill_metinleri(uyeler)), lambda y: (Path(kok) / y).read_bytes() if (Path(kok) / y).is_file() else None, repo_a)
    for g in gor:
        uyeler[f"{ARACLAR_KOK}/{g}"] = (Path(kok) / ARACLAR_KOK / g).read_bytes()
    return uyeler, repo_a


def uye_calistir_ihlalleri(uyeler, tam=False):
    """Uye kumesini yalitilmis (_calisma/zip-*/) bos dizine yazar ve orada araclari CALISTIRIR: bulgu_kapisi pozitif kontrolu, php_kapisi (tam: pozitif kontrol)."""
    if f"{ARACLAR_KOK}/bulgu_kapisi.py" not in uyeler:
        return ["zip'te araclar/bulgu_kapisi.py yok (araç çalıştırılamaz)"]
    kok = dizin_ac("zip-", REPO)
    ihlal = []
    try:
        for n, b in uyeler.items():
            hedef = kok / n
            hedef.parent.mkdir(parents=True, exist_ok=True)
            hedef.write_bytes(b)
        (kok / "bos-hedef").mkdir()
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}

        def kos(*a):
            p = subprocess.run([sys.executable, "-B", *a], cwd=kok, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
            return p.returncode, (p.stdout or "") + (p.stderr or "")
        rc, c = kos(f"{ARACLAR_KOK}/bulgu_kapisi.py", "--pozitif-kontrol")
        if rc != 0 or "KAPI GÖRÜYOR" not in c:
            ihlal.append(f"açılmış zip'te bulgu_kapisi.py --pozitif-kontrol çıkış {rc}: {c.strip().splitlines()[-1][:100] if c.strip() else '(çıktı yok)'}")
        if f"{ARACLAR_KOK}/php_kapisi.py" in uyeler:
            rc, c = kos(f"{ARACLAR_KOK}/php_kapisi.py", "--hedef", "bos-hedef")
            if rc != 0:
                ihlal.append(f"açılmış zip'te php_kapisi.py --hedef çıkış {rc}: {c.strip().splitlines()[-1][:100] if c.strip() else '(çıktı yok)'}")
            if tam:
                rc, c = kos(f"{ARACLAR_KOK}/php_kapisi.py", "--pozitif-kontrol")
                if rc != 0 or "KAPI GÖRÜYOR" not in c:
                    ihlal.append(f"açılmış zip'te php_kapisi.py --pozitif-kontrol çıkış {rc}: {c.strip().splitlines()[-1][:100] if c.strip() else '(çıktı yok)'}")
    finally:
        shutil.rmtree(kok, ignore_errors=True)
    return ihlal


def _butunluk_uyeleri():
    """Temiz sentetik paket: skill 2 dil, araclar kapanisi (import + json literali + istege bagli import), references."""
    skill = "# GEDIK (v9.9.9)\nRun `python -B <araclar-path>/bulgu_kapisi.py` and `araclar/php_kapisi.py`; see `references/a.md`.\n"
    bulgu = "import json\nSEMA = 'bulgu-semasi.json'\nOUT = 'gedik-bulgular.json'\ntry:\n    import kapilar\nexcept ImportError:\n    pass\n"
    return {"skills/gedik/SKILL.md": skill.encode(), "skills/gedik/references/a.md": b"x",
            "skills/gedik-tr/SKILL.md": skill.encode(), "skills/gedik-tr/references/a.md": b"x",
            "araclar/php_kapisi.py": b"import php_olc\n", "araclar/php_olc.py": b"X = 1\n",
            "araclar/bulgu_kapisi.py": bulgu.encode(), "araclar/bulgu-semasi.json": b"{}"}


_BUTUNLUK_REPO = {"php_kapisi.py", "php_olc.py", "bulgu_kapisi.py", "bulgu-semasi.json", "kapilar.py"}  # gedik-bulgular.json depoda YOK: cikis adi, bagimlilik degil


def gecici_dizin_sorunlari(dosyalar):
    """D1-c: araclar/*.py icinde ham gecici-dizin cagrisi (mkdtemp/TemporaryDirectory/...) yalniz yardimcida ve adli istisnada; baska yer calisma_yeri kullanir (AST: yorum/metin sayilmaz)."""
    sorun = []
    for yol, metin in sorted(dosyalar.items()):
        if yol.startswith(GECICI_ISTISNA):
            continue
        for n in ast.walk(ast.parse(metin)):
            f = n.func if isinstance(n, ast.Call) else None
            ad = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else None)
            if ad in HAM_GECICI:
                sorun.append(f"{yol}:{n.lineno} ham {ad}() — gecici dizin yalniz araclar/calisma_yeri.py uzerinden (sistem gecici dizini yasak)")
    return sorun


def butunluk_vakalari():
    """O2 kor kapi: temiz paket YESIL; her eksik/fazla uye KIRMIZI (v2.14.1 zip'i: araclar/ yok)."""
    t = _butunluk_uyeleri()
    eksik = lambda *adlar: {k: v for k, v in t.items() if k not in adlar}  # noqa: E731
    bozuk = [eksik("araclar/bulgu-semasi.json"), eksik("araclar/php_olc.py"), eksik("araclar/php_kapisi.py"), eksik("araclar/bulgu_kapisi.py"),
             eksik("skills/gedik/references/a.md"), eksik("skills/gedik-tr/references/a.md"), {**t, "araclar/kapilar.py": b"X = 1\n"},
             {k: v for k, v in t.items() if not k.startswith("araclar/")}]
    ham = ["import tempfile\nx = tempfile.mkdtemp(dir='a')\n", "from tempfile import TemporaryDirectory\nwith TemporaryDirectory() as t:\n    pass\n",
           "import tempfile\ntempfile.NamedTemporaryFile()\n", "import tempfile\ny = tempfile.gettempdir()\n", "import tempfile\ntempfile.mkstemp()\n"]
    temiz = "import calisma_yeri\n\"\"\"mkdtemp( yalniz metin\"\"\"\n# TemporaryDirectory() yorum\nd = calisma_yeri.dizin_ac('x-')\n"
    return [("bozuk_gecici", all(gecici_dizin_sorunlari({"araclar/x.py": h}) for h in ham), True, "D1-c ham mkdtemp/TemporaryDirectory/NamedTemporaryFile/gettempdir/mkstemp KIRMIZI"),
            ("temiz_gecici", bool(gecici_dizin_sorunlari({"araclar/x.py": temiz, "araclar/calisma_yeri.py": ham[0], "araclar/php_oz_x.py": ham[1]})), False, "D1-c yanlış-pozitif: yardımcı kullanımı, yorum/metin, yardımcının kendisi, adlı istisna temiz"),
            ("bozuk_butunluk", all(zip_butunluk_ihlalleri(b, _BUTUNLUK_REPO) for b in bozuk), True, "O2 zip bütünlüğü: eksik araç/bağımlılık/şema/references ya da fazladan üye KIRMIZI"),
            ("temiz_butunluk", bool(zip_butunluk_ihlalleri(t, _BUTUNLUK_REPO)), False, "O2 yanlış-pozitif: tam paket (istege bağlı import, çıktı adı json) YEŞİL")]
