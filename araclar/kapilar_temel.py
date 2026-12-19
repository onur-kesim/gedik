#!/usr/bin/env python3
"""kapilar_temel.py — v2.16.1 Y2: kapilar.py'nin 400 satir tavani icin bolunen SAF parca (davranis DEGISMEZ): sabitler (KOD_UZANTI, SIR_DESENLERI, SIR_HARIC, ATLA_KLASOR),
dosya/toml yardimcilari (dosyalar, metin_oku, toml_oku) ve saf kapi islevleri (sir_tara, satir_sayisi, python_karmasiklik, belge_kod_orani, nabiz_gun). kapilar.py bunlari ayni adlarla ice aktarir.
Sablon v0.4.0 (20 Ara 2026) eklemeleri: PROJE_OZEL_BASLIK, DURGUN_ASAMA (BEKLEMEDE), belge_satiri.
Yalniz standart kutuphane."""
import ast
import fnmatch
import os
import re
import subprocess

KOD_UZANTI = {'.py', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx', '.dart', '.kt', '.kts', '.java',
              '.go', '.rs', '.swift', '.cs', '.rb', '.php', '.c', '.cc', '.cpp', '.h', '.hpp',
              '.vue', '.svelte'}
SIR_DESENLERI = [
    ('AWS erişim anahtarı', re.compile(r'\bAKIA[0-9A-Z]{16}\b')),
    ('özel anahtar bloğu', re.compile(r'-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----')),
    ('GitHub token', re.compile(r'\bgh[pousr]_[A-Za-z0-9]{36,}\b')),
    ('sk- türü API anahtarı', re.compile(r'\bsk-[A-Za-z0-9_-]{20,}\b')),
    ('Slack token', re.compile(r'\bxox[baprs]-[A-Za-z0-9-]{10,}\b')),
    ('Google API anahtarı', re.compile(r'\bAIza[0-9A-Za-z_-]{35}\b')),
    ('genel sır ataması', re.compile(r'(?i)\b(api[_-]?key|secret|passwd|password|token)\b\s*[:=]\s*[\'"][^\'"\s]{8,}[\'"]')),
]
SIR_HARIC = ['.env.example', 'araclar/altin_kume/*']
ATLA_KLASOR = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', 'build', 'dist', 'out', '.dart_tool', '.gradle'}
PROJE_OZEL_BASLIK = re.compile(r'^# PROJE-ÖZEL\s*$', re.MULTILINE)
DURGUN_ASAMA = {'kesif': 'KEŞİF aşaması', 'beklemede': 'BEKLEMEDE (insan dondurdu)'}  # bu aşamalarda nabız ölçülmez

# ---------- yardımcılar ----------
def rel(yol, kok):
    return os.path.relpath(yol, kok).replace(os.sep, '/')


def eslesir(rel_yol, desenler):
    return any(fnmatch.fnmatch(rel_yol, d) for d in desenler)


def dosyalar(kok):
    """İzlenen dosyalar: git varsa git ls-files, yoksa yürüyüş (atlanan klasörler hariç)."""
    try:
        cikti = subprocess.run(['git', 'ls-files', '-z'], cwd=kok, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', check=True).stdout
        return [d for d in cikti.split('\0') if d and os.path.isfile(os.path.join(kok, d))]
    except (subprocess.CalledProcessError, FileNotFoundError):
        sonuc = []
        for dizin, altlar, adlar in os.walk(kok):
            altlar[:] = [a for a in altlar if a not in ATLA_KLASOR]
            sonuc.extend(rel(os.path.join(dizin, a), kok) for a in adlar)
        return sonuc


def metin_oku(yol):
    """Metin dosyasını okur; ikili dosya (ilk 8 KB'de NUL) boş sayılır — .py HARİÇ (NUL'lu .py ikili sayılıp 0 ihlal vermesin; ayrıştırılamazsa ÖLÇÜLEMEDİ)."""
    try:
        with open(yol, 'rb') as f:
            ham = f.read()
        if b'\0' in ham[:8192] and not yol.endswith('.py'):
            return ''
        return ham.decode('utf-8', errors='replace')
    except OSError:
        return ''


def toml_oku(kok):
    try:
        import tomllib
    except ImportError:
        return None, 'python >= 3.11 gerekli (tomllib yok)'
    yol = os.path.join(kok, 'proje.toml')
    if not os.path.exists(yol):
        return None, 'proje.toml yok'
    with open(yol, 'rb') as f:
        return tomllib.load(f), None


# ---------- kapı fonksiyonları (saf: girdi → bulgu listesi) ----------
def sir_tara(metin):
    """Metindeki sır desenlerini döndürür: [(ad, satır_no)]."""
    bulgular = []
    for no, satir in enumerate(metin.splitlines(), 1):
        for ad, desen in SIR_DESENLERI:
            if desen.search(satir):
                bulgular.append((ad, no))
    return bulgular


def satir_sayisi(metin):
    return len(metin.splitlines())


def _dugum_agirligi(d):
    if isinstance(d, (ast.If, ast.For, ast.While, ast.AsyncFor, ast.ExceptHandler, ast.IfExp, ast.Assert)):
        return 1
    if isinstance(d, ast.BoolOp):
        return len(d.values) - 1
    if isinstance(d, ast.comprehension):
        return 1 + len(d.ifs)
    if isinstance(d, ast.match_case):
        return 1
    return 0


def python_karmasiklik(metin):
    """En karmaşık fonksiyonu döndürür: (ad, karmaşıklık). Çözümlenemezse (None, -1)."""
    try:
        agac = ast.parse(metin)
    except (SyntaxError, ValueError):
        return None, -1
    en = ('', 0)
    for f in ast.walk(agac):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            k = 1 + sum(_dugum_agirligi(d) for d in ast.walk(f))
            if k > en[1]:
                en = (f.name, k)
    return en


def belge_satiri(rel_yol, metin):
    """CLAUDE.md'de ortak blok + profil şablon metnidir: yalnız '# PROJE-ÖZEL' sonrası sayılır; başlık yoksa tamamı."""
    if rel_yol.rsplit('/', 1)[-1] == 'CLAUDE.md':
        m = PROJE_OZEL_BASLIK.search(metin)
        if m:
            return satir_sayisi(metin[m.end():])
    return satir_sayisi(metin)


def belge_kod_orani(belge_satir, kod_satir):
    return None if kod_satir == 0 else belge_satir / kod_satir


def nabiz_gun(log_metni, desenler, simdi):
    """git log --pretty=format:%ct --name-only çıktısından son ürün commit'inin yaşını (gün) döndürür."""
    zaman = None
    for satir in log_metni.splitlines():
        satir = satir.strip()
        if not satir:
            continue
        if satir.isdigit():
            zaman = int(satir)
        elif zaman is not None and eslesir(satir, desenler):
            return (simdi - zaman) / 86400
    return None
