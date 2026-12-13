#!/usr/bin/env python3
"""paket_butunlugu.py — O2 PAKET BUTUNLUGU (v2.14.2): dagitim_kapisi.py'nin parcasi (kod sagligi: dosya <=400 satir).
Skill metninin andigi her yol (`araclar/*.py|json`, `<araclar-yolu>/...`, `references/*.md`) zip'te VAR; araclarin bagimliliklari (import edilen yerel modul,
kodun actigi sema dosyasi) dahil; fazladan araclar/ uyesi YOK; uye kumesi yalitilmis dizine yazilip araclar CALISTIRILIR.
`try: import x / except ImportError` istege baglidir (zorunlu sayilmaz). Yalniz standart kutuphane."""
import ast
import contextlib
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from calisma_yeri import dizin_ac

REPO = Path(__file__).resolve().parent.parent
ZIP_KOKLER = (".claude-plugin", "skills", "LICENSE", "README.md")  # v2.14.0 yuklemesinde claude.ai'nin KABUL ETTIGI uye kumesi (+ araclar kapanisi)
ARACLAR_KOK = "araclar"  # zip'e YALNIZ skill'in andigi araclar + bagimlilik kapanisi girer (ZIP_KOKLER'e eklenmez: kapanis hesaplanir)
ARACLAR_ANMA = re.compile(r"(?:<araclar-(?:yolu|path)>|\baraclar)/([A-Za-z0-9_][A-Za-z0-9_.-]*\.(?:py|json))")
REFS_ANMA = re.compile(r"\breferences/([A-Za-z0-9_.-]+\.md)")
SKILL_DIZINLERI = ("skills/gedik/", "skills/gedik-tr/")
STDLIB = getattr(sys, "stdlib_module_names", frozenset())
HAM_GECICI = frozenset({"mkdtemp", "mkstemp", "mktemp", "TemporaryDirectory", "TemporaryFile", "NamedTemporaryFile", "SpooledTemporaryFile", "gettempdir", "gettempdirb", "tempdir"})
ORTAM_GECICI = frozenset({"TEMP", "TMP", "TMPDIR"})  # os.environ[...] / os.environ.get(...) / os.getenv(...) ile sistem gecici dizinine dolanmak da ham sayilir
GECICI_ISTISNA = ("araclar/calisma_yeri.py",)  # yalniz yardimcinin kendisi (v2.16.0 Y9: php_oz_* adli istisnasi KALDIRILDI; php_oz_* da calisma_yeri kullanir)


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
        def dene(ad, *arg, kor=True):
            rc, c = kos(f"{ARACLAR_KOK}/{ad}", *arg)
            if rc != 0 or (kor and "KAPI GÖRÜYOR" not in c):
                ihlal.append(f"açılmış zip'te {ad} {' '.join(arg)} çıkış {rc}: {c.strip().splitlines()[-1][:100] if c.strip() else '(çıktı yok)'}")
        dene("bulgu_kapisi.py", "--pozitif-kontrol")
        if f"{ARACLAR_KOK}/php_kapisi.py" in uyeler:
            dene("php_kapisi.py", "--hedef", "bos-hedef", kor=False)
            if tam:
                dene("php_kapisi.py", "--pozitif-kontrol")
        if f"{ARACLAR_KOK}/gunluk_tara.py" in uyeler:  # v2.15.0 Y2: erisim gunlugu tarayicisi zip'ten acilmis dizinde de kor degil
            dene("gunluk_tara.py", "--pozitif-kontrol")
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


def _sabit(n):
    return n.value if isinstance(n, ast.Constant) else None


def _tempfile_adlari(dugum):
    """Kodda tempfile modulunu gosteren adlar: `tempfile`, `import tempfile as X`, `T = tempfile` (bir kademe)."""
    modul = {"tempfile"}
    for n in dugum:  # takma adlar once toplanir (ast.walk sirasi kaynak sirasi degildir)
        if isinstance(n, ast.Import):
            modul |= {a.asname or a.name for a in n.names if a.name == "tempfile"}
        elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and n.value.id in modul:
            modul |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return modul


def _cagri_ham(n, modul):
    a, f = n.args, (n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", None))
    if f == "getattr" and len(a) > 1 and isinstance(a[0], ast.Name) and a[0].id in modul and _sabit(a[1]) in HAM_GECICI | {None}:
        return [(n.lineno, f"getattr(tempfile, {_sabit(a[1])!r})" if _sabit(a[1]) else "getattr(tempfile, <dinamik>)")]
    if f in ("__import__", "import_module") and a and _sabit(a[0]) == "tempfile":
        return [(n.lineno, f"{f}('tempfile')")]
    return [(n.lineno, f"ortam {_sabit(a[0])}")] if f in ("get", "getenv", "pop", "setdefault") and a and _sabit(a[0]) in ORTAM_GECICI else []


def _dugum_ham(n, modul):
    if isinstance(n, ast.ImportFrom) and n.module == "tempfile" and n.level == 0:
        return [(n.lineno, "from tempfile import " + a.name) for a in n.names if a.name == "*" or a.name in HAM_GECICI]
    if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in modul and n.attr in HAM_GECICI:
        return [(n.lineno, n.attr)]
    if isinstance(n, ast.Call):
        return _cagri_ham(n, modul)
    return [(n.lineno, f"ortam {_sabit(n.slice)}")] if isinstance(n, ast.Subscript) and _sabit(n.slice) in ORTAM_GECICI else []


def _ham_kullanimlar(agac):
    """[(satir, ne)]: tempfile'in ham gecici-dizin API'si. AST + TAKMA AD izleme: `import tempfile as tf`, `t = tempfile`, `from tempfile import X [as Y]` (ice aktarma KENDISI sorun),
    `from tempfile import *`, `tempfile.X` (cagrilmasa da), `getattr(tempfile, 'X' | degisken)`, `__import__/import_module('tempfile')`, os.environ[TEMP|TMP|TMPDIR] / .get / os.getenv.
    BILINEN SINIR (V4-16, olculdu: 32 dolayli denemenin 20'si kacti): `self.t = tempfile`, demet atama, walrus, `vars(tempfile)`, dinamik `import_module('temp' + 'file')`, exec/eval dizgesi, `sys.modules`, `expandvars('%TEMP%')`, '/tmp/x' dizgesi, `tempfile._get_default_tempdir` -> ham AST tarayici HEURISTIKTIR, kazara kullanimi yakalar, kasitli dolanmayi degil."""
    dugum = list(ast.walk(agac))
    modul = _tempfile_adlari(dugum)
    return sorted({x for n in dugum for x in _dugum_ham(n, modul)})


def gecici_dizin_sorunlari(dosyalar):
    """D1-c: araclar/*.py icinde ham gecici-dizin kullanimi (mkdtemp/TemporaryDirectory/mktemp/tempdir/ortam TEMP... takma ad, getattr, from-import dahil) yalniz yardimcida
    (php_oz_* DAHIL baska hicbir yerde); baska yer calisma_yeri kullanir (AST: yorum/metin sayilmaz). `import tempfile` tek basina sorun DEGIL (kullanilmayan import zararsiz)."""
    sorun = []
    for yol, metin in sorted(dosyalar.items()):
        if yol.startswith(GECICI_ISTISNA):
            continue
        try:
            agac = ast.parse(metin)
        except (SyntaxError, ValueError) as e:  # ayristirilamayan dosya sessizce temiz sayilmaz
            sorun.append(f"{yol}: ayrıştırılamadı ({type(e).__name__}) — geçici dizin kullanımı ÖLÇÜLEMEDİ")
            continue
        sorun += [f"{yol}:{no} ham {ne} — gecici dizin yalniz araclar/calisma_yeri.py uzerinden (sistem gecici dizini yasak)" for no, ne in _ham_kullanimlar(agac)]
    return sorun


def _cy_olc(cy, ust):
    """calisma_yeri.py davranislari -> {ad: DOGRU mu}. Kilit: baska parcacigin temizligi mkdtemp ARASINDA `_calisma`yi silemez (kilit yoksa temizlik hemen biter); olusturdugunu siler;
    var olani silmez; ic ice; paralel yaris yok."""
    s, k1, k2, k3, k4 = {}, *(ust / f"k{i}" for i in range(1, 5))
    for k in (k1, k2, k4):
        k.mkdir()
    (k3 / "_calisma").mkdir(parents=True)
    (k3 / "_calisma" / ".gitignore").write_text("*\n", encoding="utf-8")
    gercek, olay, ger_mod = cy.tempfile.mkdtemp, threading.Event(), cy.tempfile

    def mk(**kw):
        if "th" in s:  # yalniz ILK mkdtemp'te baska parcacik temizlik yarisi dener
            return gercek(**kw)
        th = threading.Thread(target=lambda: (cy._temizle(k1 / "_calisma"), olay.set()), daemon=True)
        th.start()
        time.sleep(0.2)
        s["kilit"], s["th"] = not olay.is_set(), th
        try:
            return gercek(**kw)
        except FileNotFoundError:  # kilit yoksa temizlik `_calisma`yi mkdtemp'ten once sildi: ilk deneme patlar (calisma_yeri yeniden dener)
            s["ilk_patladi"] = True
            raise
    cy.tempfile = types.SimpleNamespace(mkdtemp=mk)
    try:
        with cy.gecici_dizin("a-", k1) as d:
            s["dizin_var"] = d.is_dir()
    finally:
        cy.tempfile = ger_mod
    s["th"].join(5)
    with cy.gecici_dizin("b-", k2):
        pass
    with cy.gecici_dizin("c-", k3):
        pass
    with cy.gecici_dizin("o-", k4) as o:
        with cy.gecici_dizin("i-", k4):
            pass
        ic = o.is_dir() and (k4 / "_calisma").is_dir()
    hata = []

    def is_(i, kok):
        try:
            with cy.gecici_dizin("p-", kok):
                pass
        except OSError as e:
            hata.append(e)
    for r in range(6):
        kok = ust / f"p{r}"
        kok.mkdir()
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda i: is_(i, kok), range(32)))
    k5 = ust / "k5"
    (k5 / "a").mkdir(parents=True)
    with cy.gecici_dizin("d-", k5 / "a" / ".."):  # `..` iceren kok
        pass
    cwd = os.getcwd()
    os.chdir(k5)
    try:
        with cy.gecici_dizin("g-", "."):  # goreli kok: temizlik mutlak mkdtemp yoluyla eslesmeli
            pass
    finally:
        os.chdir(cwd)
    return {"kilit": s["kilit"], "dizin_var": s["dizin_var"], "yol_esitligi": sorted(x.name for x in k5.iterdir()) == ["a"], "olusturdugunu_siler": not (k2 / "_calisma").exists(), "olani_silmez": (k3 / "_calisma").is_dir(),
            "ic_ice": ic and not (k4 / "_calisma").exists(), "paralel_yarissiz": not hata}


def _cy_kos(**mut):
    """Mutant: `mut` {calisma_yeri alani: bozuk deger} (kilit yok / her yol 'ben' / temizlik yok) altinda _cy_olc; bos = gercek modul."""
    import calisma_yeri as cy
    ust, eski = cy.dizin_ac("cy-", REPO), {a: getattr(cy, a) for a in mut}
    for a, v in mut.items():
        setattr(cy, a, v)
    try:
        return _cy_olc(cy, ust)
    finally:
        for a, v in eski.items():
            setattr(cy, a, v)
        shutil.rmtree(ust, ignore_errors=True)


class _Her(set):
    def __contains__(self, x):
        return True


def calisma_yeri_vakalari():
    """D1/D2 calisma_yeri.py: cok parcacikli yaris kapali (kilit), olusturdugunu siler, var olani SILMEZ; her biri kendi mutantiyla KIRMIZI (kilit yok · her yol 'ben' · temizlik yok)."""
    temiz, kilitsiz = _cy_kos(), _cy_kos(_KILIT=contextlib.nullcontext())
    benli, temizliksiz = _cy_kos(_BEN=_Her()), _cy_kos(_temizle=lambda taban: None)
    eski_taban = _cy_kos(_taban=lambda kok: Path(kok if kok is not None else os.getcwd()) / "_calisma")  # v2.14.3 davranisi: goreli/`..` kok `_BEN`le eslesmez
    return [("cy_temiz", not all(temiz.values()), False, f"calisma_yeri: kilit + olusturdugunu siler + var olani silmez + ic ice + 8 parcacik yarissiz {sorted(temiz)}"),
            ("cy_mutant_kilit_yok", not kilitsiz["kilit"], True, "calisma_yeri mutantı: kilit yok → baska parcacigin temizligi mkdtemp arasina girer (kilit=False) KIRMIZI"),
            ("cy_mutant_her_yol_ben", not benli["olani_silmez"], True, "calisma_yeri mutantı: var olan _calisma da 'ben olusturdum' sayilir → silinir, KIRMIZI"),
            ("cy_mutant_temizlik_yok", not temizliksiz["olusturdugunu_siler"], True, "calisma_yeri mutantı: temizlik yok → _calisma artigi kalir, KIRMIZI"),
            ("cy_mutant_goreli_kok", not eski_taban["yol_esitligi"], True, "calisma_yeri mutantı (V4-15): _taban mutlaklastirilmaz → goreli kok `.` / `..` icerenle _calisma artigi kalir, KIRMIZI")]


def butunluk_vakalari():
    """O2 kor kapi: temiz paket YESIL; her eksik/fazla uye KIRMIZI (v2.14.1 zip'i: araclar/ yok)."""
    t = _butunluk_uyeleri()
    eksik = lambda *adlar: {k: v for k, v in t.items() if k not in adlar}  # noqa: E731
    bozuk = [eksik("araclar/bulgu-semasi.json"), eksik("araclar/php_olc.py"), eksik("araclar/php_kapisi.py"), eksik("araclar/bulgu_kapisi.py"),
             eksik("skills/gedik/references/a.md"), eksik("skills/gedik-tr/references/a.md"), {**t, "araclar/kapilar.py": b"X = 1\n"},
             {k: v for k, v in t.items() if not k.startswith("araclar/")}]
    ham = ["import tempfile\nx = tempfile.mkdtemp(dir='a')\n", "from tempfile import TemporaryDirectory\nwith TemporaryDirectory() as t:\n    pass\n",
           "import tempfile\ntempfile.NamedTemporaryFile()\n", "import tempfile\ny = tempfile.gettempdir()\n", "import tempfile\ntempfile.mkstemp()\n"]
    ham_gizli = ["from tempfile import TemporaryDirectory as TD\nwith TD() as t:\n    pass\n", "import tempfile\nd = getattr(tempfile, 'mkdtemp')()\n", "import tempfile\ntempfile.mktemp()\n",
                 "import tempfile\ntempfile.tempdir = 'x'\n", "import tempfile as tf\ntf.mkdtemp()\n", "import tempfile\nt = tempfile\nt.mkdtemp()\n",
                 "import tempfile\nn = 'mk' + 'dtemp'\ngetattr(tempfile, n)()\n", "from tempfile import *\nmkdtemp()\n", "m = __import__('tempfile')\nm.mkdtemp()\n",
                 "import importlib\nm = importlib.import_module('tempfile')\nm.mkdtemp()\n", "import os\nd = os.environ['TEMP']\n", "import os\nd = os.environ.get('TMPDIR', '/x')\n",
                 "import os\nd = os.getenv('TMP')\n", "from tempfile import mkdtemp as mk\nmk()\n", "def f(:\n"]
    temiz = "import calisma_yeri\n\"\"\"mkdtemp( yalniz metin\"\"\"\n# TemporaryDirectory() yorum\nd = calisma_yeri.dizin_ac('x-')\n"
    temiz2 = "import tempfile\nONEK = tempfile.gettempprefix()\nAD = ['TEMP', 'TMP']\nimport os\nx = os.environ.get('HOME')\n"  # kullanilmayan/zararsiz tempfile + ortam adlari liste icinde
    return [("bozuk_gecici", all(gecici_dizin_sorunlari({"araclar/x.py": h}) for h in ham), True, "D1-c ham mkdtemp/TemporaryDirectory/NamedTemporaryFile/gettempdir/mkstemp KIRMIZI"),
            ("bozuk_gecici_php_oz", all(gecici_dizin_sorunlari({f"araclar/{ad}": h}) for ad in ("php_oz_x.py", "php_oz_blok.py") for h in ham), True, "D1-c v2.16.0 Y9: php_oz_* içinde ham geçici dizin çağrısı KIRMIZI (adlı istisna yok)"),
            ("temiz_gecici", bool(gecici_dizin_sorunlari({"araclar/x.py": temiz, "araclar/y.py": temiz2, "araclar/calisma_yeri.py": ham[0], "araclar/php_oz_x.py": temiz})), False, "D1-c yanlış-pozitif: yardımcı kullanımı, yorum/metin, kullanılmayan import tempfile, yardımcının kendisi temiz"),
            *[(f"bozuk_gecici_gizli_{i}", bool(gecici_dizin_sorunlari({"araclar/x.py": h})), True, f"D1-c AST: {ne} KIRMIZI") for i, (h, ne) in enumerate(zip(ham_gizli, (
                "from tempfile import X as TD; TD()", "getattr(tempfile, 'mkdtemp')", "tempfile.mktemp()", "tempfile.tempdir", "import tempfile as tf; tf.mkdtemp()", "t = tempfile; t.mkdtemp()",
                "getattr(tempfile, <değişken>)", "from tempfile import *", "__import__('tempfile')", "importlib.import_module('tempfile')", "os.environ['TEMP']", "os.environ.get('TMPDIR')",
                "os.getenv('TMP')", "from tempfile import mkdtemp as mk", "sözdizimi hatalı dosya ÖLÇÜLEMEDİ (temiz sayılmaz)")))],
            ("bozuk_butunluk", all(zip_butunluk_ihlalleri(b, _BUTUNLUK_REPO) for b in bozuk), True, "O2 zip bütünlüğü: eksik araç/bağımlılık/şema/references ya da fazladan üye KIRMIZI"),
            ("temiz_butunluk", bool(zip_butunluk_ihlalleri(t, _BUTUNLUK_REPO)), False, "O2 yanlış-pozitif: tam paket (istege bağlı import, çıktı adı json) YEŞİL")] + calisma_yeri_vakalari()
