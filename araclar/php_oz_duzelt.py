"""php_oz_duzelt.py — gedik v2.8.0: PHP olcumu (php_olc) golden/dedektor-mutant vakalari + oz-test dosyalarinin `__main__` vakalari.

php_oz_test.oz_test_vakalari() bunu tembel ice aktarir (php_oz_test.py <= 400 satir kapisi icin ayri modul). Fixture ve dedektor mutantlari
golden'i KIRMIZI yakmali; rapor BLOGU vakalari php_oz_blok.py'de.
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
from datetime import date, timedelta

import php_kapisi as pk
import php_olc
import php_oz_test as t
from calisma_yeri import gecici_dizin  # v2.16.0 Y9: sistem gecici dizini yerine <cwd>/_calisma/php-oz-XXXX

ML = '{\n  "name": "acme/app",\n  "require": {"php": ">=7.4"},\n  "config": {\n    "platform": {\n      "php": "8.1.5"\n    }\n  }\n}\n'  # platform.php = 6. satir
FX = {
    'dosya_df': dict(t.LARAVEL, **{'docker/php.Dockerfile': 'FROM php:7.4-fpm\n'}),
    'dockerio': dict(t.LARAVEL, Dockerfile='FROM docker.io/php:8.1-fpm\n'),
    'plat_cok': {'composer.json': ML, 'index.php': '<?php\n'},
    'v81tam': dict(t.LARAVEL, Dockerfile='FROM php:8.1.20-fpm\n'),
    'plat64': {'composer.json': '{\n "config": {\n  "platform": {\n   "php-64bit": "8.1.5"\n  }\n }\n}\n', 'index.php': '<?php\n'},
    'plat_str': {'composer.json': '{"config": {"platform": "x"}}\n', 'index.php': '<?php\n'},
}
HT = 'AddHandler application/x-httpd-ea-php81 .php\n'
KOPYA_AD = ('a/.htaccess.bak', 'b/htaccess.old', 'c/.htaccess-prod', 'd/site.htaccess', 'e/.htaccess_orig', 'f/.HTACCESS.Bak', 'g/.htaccess.20240101', 'h/.htaccess.disabled', 'i/.htaccess.bak.1', 'j/old.htaccess')  # v2.16.0 Y13a: kopya adlari (ayri dizinler: Windows'ta buyuk/kucuk harf ayni dosya)
YANLIS_AD = ('htaccessor.py', 'my_htaccess_helper.php', 'xhtaccess', 'htaccessx', 'myhtaccess', 'src/htaccess_rules.ts', 'convert-htaccess.js.map', 'docs/htaccess.md', 'htaccess.json', 'htaccess.txt',
             'htaccess.html', 'lib/htaccess.go', 'nginx.htaccess.conf', 'htaccess.conf', 'htaccess.ini', 'htaccess.swift', 'htaccess.dart', 'htaccess.docx', 'htaccess.j2', 'htaccess.pyi', 'htaccess.mdx', 'htaccess.jar')  # ayni icerik ama .htaccess ADI degil (v2.16.0 R3-05: kod/belge dosyalari kopya SAYILMAZ)
PLAT7 = '{"config": {"platform": {"php": "7.4"}}}\n'
ATLA_YOL = ('_calisma/x/composer.json', 'node_modules/p/composer.json', '.git/hooks/composer.json', 'venv/lib/composer.json', '.venv/lib/composer.json',
            '.svn/x/composer.json', '__pycache__/composer.json', 'vendor/q/composer.json')  # v2.16.0 Y13c: varsayilan ATLA kumesi (8 ad)
HT7 = 'AddHandler application/x-httpd-ea-php74 .php\n'
FX.update({'htaccess_kopya': {y: HT for y in KOPYA_AD}, 'htaccess_yanlis': {y: HT for y in YANLIS_AD},
           'htaccess_etkin_kopya': {'.htaccess': 'AddHandler application/x-httpd-ea-php83 .php\n', '.htaccess.bak': HT7, 'backup/htaccess.old': HT7},  # etkin 8.3 + yedek 7.4: yedek EOL'u dogurmaz
           'atla_uygulama': {'_calisma/uygulama/index.php': '<?php\n', '_calisma/uygulama/composer.json': PLAT7},  # PHP uygulamasi dislanan dizinde: PASS DEGIL
           'atla_node': {'package.json': '{}\n', 'node_modules/x/a.php': '<?php\n', 'vendor/y/artisan': '<?php\n'},  # bagimlilik agaclarinda php: node projesi, uygulanmaz
           'atla_venv': {'main.py': 'x = 1\n', 'venv/lib/x/ornek.php': '<?php\n'},
           'atla': {'index.php': '<?php\n', **{y: PLAT7 for y in ATLA_YOL}, 'a/node_modules/q/artisan': '<?php\n', 'b/c/node_modules/r/artisan': '<?php\n', 'vendor/y/artisan': '<?php\n'}})
GOLDEN = {
    # yalniz KOPYA adli .htaccess: imza + kaynak kaydi VAR ama calisan degil → surum/EOL hukmu YOK (OLCULEMEDI), ipucu kopya_surumleri'nde (v2.16.0 R3-06)
    'htaccess_kopya': {'php': True, 'isaretler': ['.htaccess (PHP işleyici)'], 'imza_dosyalari': list(KOPYA_AD), 'surum': None, 'kaynak': None, 'yuzen': None, 'eol': None, 'en_eski': None,
                       'surumler': [], 'kopya_surumleri': ['8.1'], 'celiski': False, 'dislanan': {}},
    'htaccess_etkin_kopya': {'php': True, 'surum': '8.3', 'kaynak': '.htaccess:1', 'surumler': ['8.3'], 'en_eski': '8.3', 'eol': 'tamam', 'celiski': False, 'kopya_surumleri': ['7.4']},
    'atla_uygulama': {'php': False, 'dislanan': {'_calisma': 1}, 'dislanan_imza': ['_calisma/uygulama/index.php'], 'dislanan_kesildi': False},
    'atla_node': {'php': False, 'dislanan': {'node_modules': 1, 'vendor': 1}, 'dislanan_imza': [], 'dislanan_kesildi': False},  # node_modules/vendor TARANMAZ (belgeli sinir)
    'atla_venv': {'php': False, 'dislanan': {'venv': 1}, 'dislanan_imza': ['venv/lib/x/ornek.php'], 'dislanan_kesildi': False},
    'htaccess_yanlis': {'isaretler': ['*.php dosyası'], 'imza_dosyalari': ['my_htaccess_helper.php'], 'kaynaklar': [], 'surum': None},
    'atla': {'isaretler': ['*.php dosyası', 'index.php (kök)'], 'imza_dosyalari': ['index.php'], 'kaynaklar': [], 'surum': None,
             'dislanan': {'.git': 1, '.svn': 1, '.venv': 1, '__pycache__': 1, '_calisma': 1, 'node_modules': 3, 'vendor': 1, 'venv': 1}},  # node_modules her derinlikte (kok, a/, b/c/)
    'plat64': {'surum': '8.1.5', 'kaynak': 'composer.json:4', 'eol': 'yok_yama'},
    'plat_str': {'php': True, 'surum': None, 'yuzen': None},
    'dosya_df': {'php': True, 'surum': '7.4', 'kaynak': 'docker/php.Dockerfile:1', 'eol': 'yok_yama'},
    'dockerio': {'surum': '8.1', 'kaynak': 'Dockerfile:1', 'eol': 'yok_yama'},
    'plat_cok': {'surum': '8.1.5', 'kaynak': 'composer.json:6', 'eol': 'yok_yama'},
    'v81tam': {'surum': '8.1.20', 'tam': True, 'eol': 'yok_yama', 'en_eski': '8.1.20'},
}
IMZA_AD = ('artisan', 'symfony.lock', 'wp-config.php', 'a.phtml', 'b.php5')  # PROBE_IMZA turleri: dislanan venv/ altinda her biri imza sayilir (V4-08)
FX.update({'dockerfile_tire': dict(t.LARAVEL, **{'Dockerfile-prod': 'FROM php:7.4-fpm\n'}), 'dockerfile_alt': dict(t.LARAVEL, **{'docker/Dockerfile_php': 'FROM php:7.4-fpm\n'}),  # V4-09
           'composer_derin': {'composer.json': '[' * 100000, 'index.php': '<?php\n'}, 'composer_bozuk': {'composer.json': '{bozuk', 'index.php': '<?php\n'},  # V4-11 / bozuk JSON yutulur
           'atla_nokta_venv': {'main.py': 'x = 1\n', '.venv/lib/x/ornek.php': '<?php\n'}, 'atla_svn': {'main.py': 'x = 1\n', '.svn/x/a.php': '<?php\n'},
           'atla_cok_imza': {'main.py': 'x = 1\n', **{f'venv/p/f{i}.php': '<?php\n' for i in range(7)}}, 'atla_php_var': {'index.php': '<?php\n', 'venv/lib/x.php': '<?php\n'},
           'atla_kesik': {'main.py': 'x = 1\n', **{f'venv/{c}.txt': 'x\n' for c in 'abc'}}, **{f'atla_imza_{i}': {'main.py': 'x = 1\n', f'venv/lib/{a}': '<?php\n'} for i, a in enumerate(IMZA_AD)}})
GOLDEN.update({'dockerfile_tire': {'surum': '7.4', 'kaynak': 'Dockerfile-prod:1', 'eol': 'yok_yama'}, 'dockerfile_alt': {'surum': '7.4', 'kaynak': 'docker/Dockerfile_php:1', 'eol': 'yok_yama'},
               'composer_derin': {'php': True, 'surum': None, 'okunamayan': ['composer.json: JSON çok derin (ayrıştırılamadı)']}, 'composer_bozuk': {'php': True, 'surum': None, 'okunamayan': []},
               'atla_nokta_venv': {'php': False, 'dislanan': {'.venv': 1}, 'dislanan_imza': ['.venv/lib/x/ornek.php']}, 'atla_svn': {'php': False, 'dislanan': {'.svn': 1}, 'dislanan_imza': ['.svn/x/a.php']},
               'atla_cok_imza': {'php': False, 'dislanan_imza': [f'venv/p/f{i}.php' for i in range(5)], 'dislanan_kesildi': False}, 'atla_php_var': {'php': True, 'dislanan_imza': [], 'dislanan_kesildi': False},
               **{f'atla_imza_{i}': {'php': False, 'dislanan_imza': [f'venv/lib/{a}']} for i, a in enumerate(IMZA_AD)}})
OZ_DOSYALARI = ('php_oz_test', 'php_oz_duzelt', 'php_oz_blok', 'php_oz_sabit', 'php_oz_denetim', 'php_oz_denetci', 'php_oz_gerileme')  # her biri doğrudan çalıştırılınca vakaları KOŞAR (sessiz yeşil yok)


def sapma3(fx, dosyalar=None):
    return bool(pk.golden_kontrol(t.olc_fx(dosyalar or FX[fx]), GOLDEN[fx]))


def sessiz_yesil(modul, kaynak):
    """`modul`un kaynagini gecici dizinde `python <modul>.py` ile kosar -> (cikis, cikti). `__main__` yoksa cikis 0 ama cikti BOS: sahte yesil."""
    yer = os.path.dirname(os.path.abspath(__file__))
    with gecici_dizin('php-oz-s-') as d:
        for ad in ('php_olc.py', 'php_kapisi.py', 'calisma_yeri.py', 'sabit_cumleler.json', *(m + '.py' for m in OZ_DOSYALARI)):
            shutil.copy(os.path.join(yer, ad), d)
        with open(os.path.join(d, modul + '.py'), 'w', encoding='utf-8', newline='') as f:
            f.write(kaynak)
        env = dict(os.environ, GEDIK_PHP_ALT='1', PYTHONIOENCODING='utf-8')  # cocuk surec bu vektorleri atlar (sonsuz ozyineleme olmasin)
        try:
            p = subprocess.run([sys.executable, modul + '.py'], cwd=d, env=env, capture_output=True, timeout=300)
        except subprocess.TimeoutExpired:
            return None, ''
        return p.returncode, p.stdout.decode('utf-8', errors='replace')


def main_vakalari():
    if os.environ.get('GEDIK_PHP_ALT'):
        return []
    sahte = lambda s: not (s[0] == 0 and '✓' in s[1])  # noqa: E731 — kosmadan rc=0 donen ya da kirmizi dosya
    sonuc = []
    for modul in OZ_DOSYALARI:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), modul + '.py'), encoding='utf-8') as f:
            kaynak = f.read()
        bozuk = kaynak.split("\nif __name__ == '__main__':")[0] + '\n'
        sonuc += [(f'main_kosuyor_{modul}', sahte(sessiz_yesil(modul, kaynak)), False, f'PHP öz-test dosyası {modul} doğrudan çalıştırılınca vakaları koşar, rc=0'),
                  (f'main_yok_{modul}', sahte(sessiz_yesil(modul, bozuk)), True, f'PHP öz-test dosyası {modul} `__main__` bloğu olmadan: hiçbir şey koşmadan rc=0 → KIRMIZI')]
    return sonuc


def golden_vakalari():
    ml1 = {'composer.json': '{"config": {"platform": {"php": "8.1.5"}}}\n', 'index.php': '<?php\n'}  # bozuk kopya: tek satir -> kaynak :1
    aralik = [k['aralik'] for k in t.olc_fx(FX['plat_cok'])['kaynaklar']]
    return [(f'golden_{k}', sapma3(k), False, f'PHP DÜZELT golden: {k}') for k in GOLDEN] + [
        ('golden_plat_cok_aralik', aralik != [(4, 6)], False, 'PHP composer.json platform satır aralığı config..php = 4..6'),
        ('fx_dosya_df_adsiz', sapma3('dosya_df', {'docker/php.df': 'FROM php:7.4-fpm\n', 'index.php': '<?php\n'}), True, 'PHP php.Dockerfile adı bozulunca golden KIRMIZI'),
        ('fx_dockerio_ucuncu', sapma3('dockerio', {'Dockerfile': 'FROM myreg.io/php:8.1-fpm\n', 'index.php': '<?php\n'}), True, 'PHP docker.io yerine üçüncü taraf kayıt: golden KIRMIZI'),
        ('fx_plat_cok_tek_satir', sapma3('plat_cok', ml1), True, 'PHP composer.json tek satıra inince kaynak :1 olur: golden KIRMIZI')]


def dedektor_vakalari():
    def eski_etiket(imaj):
        m = re.match(r'^(?:(?:[\w.\-]+(?::\d+)?/)*library/)?php[:@](.*)$', imaj, re.I)
        return m.group(1) if m else None
    with t.dedektor_mutanti('IMAJ_DOSYASI', re.compile(r'^(Dockerfile.*|Containerfile.*|(docker-)?compose[\w.\-]*\.ya?ml)$', re.I)):
        a = sapma3('dosya_df')
    with t.dedektor_mutanti('imaj_etiketi', eski_etiket):
        b = sapma3('dockerio')
    with t.dedektor_mutanti('platform_satiri', lambda metin, anahtar: (1, 1)):
        c = sapma3('plat_cok')
    with t.dedektor_mutanti('IMAJ_DOSYASI', re.compile(r'^((.*[.\-_])?(Dockerfile|Containerfile)(\..*)?|(docker-)?compose[\w.\-]*\.ya?ml)$', re.I)):  # v2.16.0 ilk hali: yalniz `.` sonekli
        e, f = sapma3('dockerfile_tire'), sapma3('dockerfile_alt')
    return [('mutant_imaj_dosyasi_tire_alt', e and f, True, 'PHP dedektör mutantı (V4-09): `Dockerfile-prod` / `Dockerfile_php` tanınmıyor → golden KIRMIZI'),
            ('mutant_imaj_dosyasi_eski', a, True, 'PHP dedektör mutantı: `*.Dockerfile` tanınmıyor → golden KIRMIZI'),
            ('mutant_imaj_etiketi_eski', b, True, 'PHP dedektör mutantı: `docker.io/php:` tanınmıyor → golden KIRMIZI'),
            ('mutant_platform_satiri_1', c, True, 'PHP dedektör mutantı: composer.json platform satırı hep :1 → golden KIRMIZI')]


def bayat_uyari(gun):
    """EOL verisi `gun` gunlukken bayatlik_uyarisi dolu mu; pk.date gecici olarak sabitlenir."""
    bugun = date.fromisoformat(php_olc.EOL_OLCUM_TARIHI) + timedelta(days=gun)

    class Sabit(date):
        @classmethod
        def today(cls):
            return bugun
    eski, pk.date = pk.date, Sabit
    try:
        return bool(pk.bayatlik_uyarisi({'eol_olcum_tarihi': php_olc.EOL_OLCUM_TARIHI}))
    finally:
        pk.date = eski


def ek_vakalar():
    """Mutasyon olcumunun hayatta biraktigi davranis farklari: her biri bir mutanti oldurur."""
    return [('major7_tam', [k['tam'] for k in t.olc_fx(t.FX['major7'])['kaynaklar']] != [False], False, 'PHP yüzen etiket (7-apache) tam sürüm sayılmaz'),
            ('bayat_120', bayat_uyari(120), False, 'PHP EOL verisi tam 120 günlük: bayatlık uyarısı yok (sınır > 120)'),
            ('bayat_121', bayat_uyari(121), True, 'PHP EOL verisi 121 günlük: bayatlık uyarısı çıkar'),
            ('cli_json_utf8', 'index.php (kök)' in t.cli_vaka('c', 'x', cikti=True), True, 'PHP CLI JSON çıktısı Türkçe karakteri kaçışsız yazar (ensure_ascii=False)')]


def htaccess_vakalari():
    """v2.16.0 Y13a: `.htaccess` kopya adlari imza + platform surumu kaynagi (kopya_adi=True); `htaccessor.py` vb. tanimaz; yalniz `== '.htaccess'` ya da gevsek ad KIRMIZI."""
    kopya = t.olc_fx(FX['htaccess_kopya'])['kaynaklar']
    etkin = t.olc_fx(t.FX['htaccess'])['kaynaklar']
    kopya_ok = len(kopya) == len(KOPYA_AD) and all(k['kopya_adi'] is True and k['surum'] == '8.1' and php_olc.KOPYA_NOTU == k['kopya_notu'] for k in kopya)
    with t.dedektor_mutanti('htaccess_adi', lambda ad: ad.lower() == '.htaccess'):
        a = sapma3('htaccess_kopya')
    with t.dedektor_mutanti('HTACCESS_AD', re.compile(r'^(.*[._-])?\.?htaccess([._-].*)?$', re.I)):  # kod uzantisi dislamasi yok
        b = sapma3('htaccess_yanlis')
    with t.dedektor_mutanti('HTACCESS_AD', re.compile(r'.*htaccess', re.I)):  # ad sinirsiz: xhtaccess, htaccessx, htaccessor.py
        c = sapma3('htaccess_yanlis')
    return [('htaccess_kopya_alani', not kopya_ok, False, 'PHP .htaccess kopya adı kaynağı: kopya_adi=True + not + platform sürümü 8.1 (10/10 ad)'),
            ('htaccess_etkin_alansiz', not (etkin and all(not k.get('kopya_adi') for k in etkin)), False, 'PHP etkin .htaccess kaynağında kopya_adi alanı yok'),
            ('mutant_htaccess_yalniz_etkin', a, True, "PHP dedektör mutantı: yalnız `== '.htaccess'` → kopya adları tanınmıyor, golden KIRMIZI"),
            ('mutant_htaccess_kod_uzantisi', b, True, 'PHP dedektör mutantı: kod uzantısı dışlaması yok (my_htaccess_helper.php tanınır) → golden KIRMIZI'),
            ('mutant_htaccess_gevsek_ad', c, True, 'PHP dedektör mutantı: ad sınırsız (xhtaccess, htaccessx, htaccessor.py tanınır) → golden KIRMIZI')]


def kopya_vakalari():
    """v2.16.0 R3-05/06: kod/belge uzantili adlar (htaccess_rules.ts, convert-htaccess.js.map, htaccess.md ...) kopya SAYILMAZ; kopya adi kaynagi etkin kaynak varken surum/EOL hukmunu BELIRLEMEZ
    (yedek 7.4, etkin 8.3 → 8.3/tamam), yalniz-kopya durumunda surum/EOL = ÖLÇÜLEMEDİ. Her biri kendi mutantiyla KIRMIZI."""
    eski_ad = re.compile(r'^(?!.*\.(?:php\d?|phtml|py|js|rb|sh)$)(.*[._-])?\.?htaccess([._-].*)?$', re.I)  # v2.16.0 oncesi: yalniz 6 uzanti dislanir
    kayit = php_olc.kayit
    with t.dedektor_mutanti('HTACCESS_AD', eski_ad):
        a = sapma3('htaccess_yanlis')
    with t.dedektor_mutanti('kayit', lambda *a_, **k: dict(kayit(*a_, **k), calisan=True)):  # kopya da calisan sayilir (R3-06 kusuru)
        b, c = sapma3('htaccess_etkin_kopya'), sapma3('htaccess_kopya')
    ad_ok = [php_olc.htaccess_adi(x) for x in ('.htaccess', '.htaccess.bak', 'htaccess.old', '.htaccess~', '.htaccess.orig', '.htaccess.save', '.htaccess.1', '.htaccess.copy', '.htaccess.tmp')]
    with t.dedektor_mutanti('HTACCESS_AD', re.compile(r'^(.*[._-])?\.?htaccess(?:~|(?:[._-][^.]+)+~?)?$', re.I)):  # her `htaccess.<sonek>` kopya: htaccess.conf / .swift / .docx ...
        g = sapma3('htaccess_yanlis')
    return [('mutant_htaccess_beyaz_liste_yok', g, True, 'PHP dedektör mutantı (V4-12): bilinen-yedek-eki listesi yok (htaccess.conf, nginx.htaccess.conf, htaccess.swift ... kopya sayılır) → golden KIRMIZI'),
            ('htaccess_kod_belge_adi_degil', sapma3('htaccess_yanlis'), False, 'PHP .htaccess kopya adı: htaccess_rules.ts / convert-htaccess.js.map / htaccess.md|json|txt|html|go imza ÜRETMEZ'),
            ('htaccess_gercek_yedek_adlari', not all(ad_ok), False, 'PHP .htaccess gerçek yedek adları (.bak .old .orig .save .tmp ~ .1 .copy) tanınır'),
            ('htaccess_etkin_ustun', sapma3('htaccess_etkin_kopya'), False, 'PHP etkin .htaccess 8.3 + yedek 7.4: sürüm 8.3, EOL tamam; yedek yalnız kopya_surumleri'),
            ('htaccess_yalniz_kopya_olculemedi', sapma3('htaccess_kopya'), False, 'PHP yalnız kopya adlı .htaccess: sürüm/EOL ÖLÇÜLEMEDİ (surum None, eol None), ipucu kopya_surumleri'),
            ('mutant_htaccess_eski_uzanti_listesi', a, True, 'PHP dedektör mutantı: yalnız 6 uzantı dışlanır (htaccess_rules.ts tanınır) → golden KIRMIZI'),
            ('mutant_kopya_calisan', b, True, 'PHP dedektör mutantı: kopya da çalışan sayılır (yedek 7.4 etkin 8.3\'ü ezer, EOL yok_yama) → golden KIRMIZI'),
            ('mutant_kopya_calisan_yalniz', c, True, 'PHP dedektör mutantı: yalnız-kopya yedek sürümü hükme girer → golden KIRMIZI')]


def kos3(fx, rapor=None, ek=()):
    """php_kapisi CLI'yi FX[fx] uzerinde kosar → (cikis, cikti)."""
    with gecici_dizin('php-oz-k-') as d:
        for yol, ic in FX[fx].items():
            os.makedirs(os.path.dirname(os.path.join(d, *yol.split('/'))), exist_ok=True)
            with open(os.path.join(d, *yol.split('/')), 'w', encoding='utf-8', newline='') as f:
                f.write(ic)
        if rapor is not None:
            with open(os.path.join(d, 'rapor.md'), 'w', encoding='utf-8', newline='') as f:
                f.write(rapor)
        return t.cli_cikti(['--hedef', str(d), *(['--rapor', os.path.join(d, 'rapor.md')] if rapor is not None else []), *ek])


def dislanan_vakalari():
    """v2.16.0 R3-07: PHP imzasi yok AMA varsayilan dislanan uygulama-benzeri dizinde (_calisma/venv/.venv/.svn) imza var → ÖLÇÜLEMEDİ (cikis 3), PASS DEGIL;
    node_modules/vendor TARANMAZ (node projesi 'uygulanmaz' = cikis 0); tarama siniri asilirsa kesildi=True (ÖLÇÜLEMEDİ). Mutantlar: tarama yok · sebep yok → KIRMIZI."""
    (k1, c1), (k2, c2), (k3, c3), (k4, c4) = (kos3('atla_uygulama', '# rapor\n'), kos3('atla_uygulama'), kos3('atla_node', '# rapor\n'), kos3('atla_venv'))
    with gecici_dizin('php-oz-s-') as d:
        os.makedirs(os.path.join(d, '_calisma'))
        for i in range(5):
            open(os.path.join(d, '_calisma', f'f{i}.txt'), 'w').close()
        yollar = []
        php_olc.dosyalar(str(d), None, yollar)
        kesik = php_olc.dislanan_tara(str(d), yollar, sinir=2)
    with t.dedektor_mutanti('dislanan_tara', lambda kok, yollar, sinir=0: ([], False)):
        m_tara = (sapma3('atla_uygulama'), kos3('atla_uygulama', '# rapor\n')[0] != 3)
    eski, pk.olculemedi_sebep = pk.olculemedi_sebep, lambda o: ''
    try:
        m_sebep = kos3('atla_uygulama', '# rapor\n')[0] != 3
    finally:
        pk.olculemedi_sebep = eski
    eski, pk.rapor_oku = pk.rapor_oku, lambda yol: (_ for _ in ()).throw(PermissionError('izin yok'))  # okunamayan rapor: traceback degil ÖLÇÜLEMEDİ
    try:
        okunmaz = kos3('atla_node', '# rapor\n')
    except OSError:
        okunmaz = ('COKTU', '')
    finally:
        pk.rapor_oku = eski
    return [('dislanan_rapor_olculemedi', k1 != 3 or 'ÖLÇÜLEMEDİ' not in c1 or 'PASS' in c1, False, 'PHP uygulaması _calisma/ altında + --rapor: ÖLÇÜLEMEDİ, çıkış 3, PASS DEĞİL'),
            ('dislanan_olcum_olculemedi', k2 != 3 or 'ÖLÇÜLEMEDİ' not in c2 or 'excluded: _calisma=1' not in c2, False, 'PHP --rapor yok: ÖLÇÜLEMEDİ satırı + excluded satırı, çıkış 3'),
            ('dislanan_node_uygulanmaz', k3 != 0 or 'PASS (PHP imzası yok' not in c3, False, 'PHP node_modules/vendor içindeki .php node projesini ÖLÇÜLEMEDİ yapmaz: PASS (uygulanmaz), çıkış 0'),
            ('dislanan_venv_olculemedi', k4 != 3 or 'venv/lib/x/ornek.php' not in c4, False, 'PHP venv/ altında .php: ÖLÇÜLEMEDİ, imza yolu yazılır'),
            ('dislanan_tarama_siniri', kesik != ([], True), False, 'PHP tarama sınırı aşılırsa kesildi=True (imza yok ama ÖLÇÜLEMEDİ, temiz sayılmaz)'),
            ('rapor_okunamaz_olculemedi', okunmaz[0] != 3 or 'ÖLÇÜLEMEDİ (rapor okunamadı' not in okunmaz[1], False, 'PHP --rapor okunamazsa (PermissionError) traceback değil ÖLÇÜLEMEDİ, çıkış 3'),
            ('mutant_dislanan_tarama_yok', all(m_tara), True, 'PHP dedektör mutantı: dislanan dizin taranmaz → golden ve CLI KIRMIZI'),
            ('mutant_olculemedi_sebep_yok', m_sebep, True, 'PHP kapı mutantı: ÖLÇÜLEMEDİ sebebi yok → çıkış 3 değil (PASS) → KIRMIZI')]


def buyuk_olc(n):
    """Ayni n dosyali `buyuk/` agaci (+ `nm/`): (haricsiz olcum, haric=['buyuk','nm'] ile olcum)."""
    with gecici_dizin('php-oz-b-') as d:
        for k in range(n // 100 + 1):
            os.makedirs(os.path.join(d, 'buyuk', f'd{k:02d}'), exist_ok=True)
        os.makedirs(os.path.join(d, 'nm', 'x'))
        for yol in ['index.php', 'nm/x/y.txt'] + [f'buyuk/d{i // 100:02d}/f{i % 100:03d}.txt' for i in range(n)]:
            with open(os.path.join(d, *yol.split('/')), 'w', newline='') as f:
                f.write('<?php\n' if yol.endswith('.php') else 'x\n')
        return php_olc.olc(str(d), t.TEST_BUGUN), php_olc.olc(str(d), t.TEST_BUGUN, haric=['buyuk', 'nm'])


def haric_ok(n):
    """haric ile ziyaret edilen dosya < 100 ve buyuk/ listede yok; dislanan = {buyuk: 1, nm: 1}; haricsiz: n dosya ziyaret, dislanan {}."""
    tam, dis = buyuk_olc(n)
    return (len(tam['dosya_listesi']) >= n and not tam['dislanan'] and len(dis['dosya_listesi']) < 100
            and not any(x.startswith('buyuk/') for x in dis['dosya_listesi']) and dis['dislanan'] == {'buyuk': 1, 'nm': 1})


def haric_cli():
    """CLI: --haric tekrarlanabilir + `excluded:` satiri (sirali); --haric'siz varsayilan atlanan da satirda; atlanan yoksa satir YOK; yol/bilinmeyen/kisaltilmis bayrak cikis 2."""
    dosyalar = {'index.php': '<?php\n', 'buyuk/a.txt': 'x\n', 'nm/b.txt': 'x\n', 'node_modules/c/artisan': '<?php\n'}
    with gecici_dizin('php-oz-c-') as d, gecici_dizin('php-oz-c0-') as bos:
        for yol, ic in dosyalar.items():
            os.makedirs(os.path.join(d, os.path.dirname(yol)), exist_ok=True)
            with open(os.path.join(d, *yol.split('/')), 'w', newline='') as f:
                f.write(ic)
        with open(os.path.join(bos, 'index.php'), 'w', newline='') as f:
            f.write('<?php\n')
        satir = lambda c: (re.search(r'^excluded: (.+)$', c, re.M) or [None, None])[1]  # noqa: E731
        (k1, c1), (k2, c2), (k3, c3) = (t.cli_cikti(['--hedef', str(h), *a]) for h, a in ((d, ['--haric', 'buyuk', '--haric', 'nm/']), (d, []), (bos, [])))
        return {'haric': k1 == 0 and satir(c1) == 'buyuk=1, nm=1, node_modules=1', 'varsayilan': k2 == 0 and satir(c2) == 'node_modules=1', 'satir_yok': k3 == 0 and satir(c3) is None,
                'kullanim': [t.cli(['--hedef', str(d), *a]) for a in (['--haric', 'a/b'], ['--har', 'x'], ['--bilinmeyen-bayrak'], ['--haric', '/'], ['--haric', 'a\\b'])]}


def haric_vakalari():
    """v2.16.0 Y13c: olc(kok, haric=) + dislanan + php_kapisi --haric; varsayilan ATLA 8 ad. Mutantlar: dislanan hep {}, haric yok sayilir, ATLA bos/eski -> KIRMIZI."""
    n = 150 if os.environ.get('GEDIK_PHP_ALT') else 3000  # cocuk surecler (7 oz-test dosyasi) kucuk agacla kosar: ayni mantik, < 100 sinirini yine asar
    gercek = php_olc.dosyalar
    with t.dedektor_mutanti('dosyalar', lambda kok, haric=None, yollar=None: (lambda r: (r[0], r[1], {}))(gercek(kok, haric, yollar))):  # atlanani sayma
        m_bos, m_cli = not haric_ok(150), not all(haric_cli()[x] for x in ('haric', 'varsayilan'))
        m_atla1 = sapma3('atla')
    with t.dedektor_mutanti('dosyalar', lambda kok, haric=None, yollar=None: gercek(kok, None, yollar)):  # haric yok sayilir
        m_yok = not haric_ok(150)
    with t.dedektor_mutanti('ATLA', set()):  # bos dislama listesi
        m_atla2 = sapma3('atla')
    with t.dedektor_mutanti('ATLA', {'.git', 'node_modules', 'vendor', '__pycache__', '.venv'}):  # v2.15 listesi: venv .svn _calisma eksik
        m_atla3 = sapma3('atla')
    cli = haric_cli()
    return [('haric_buyuk', not haric_ok(n), False, f'PHP --haric: {n} dosyalı buyuk/ ağacı atlanır (ziyaret < 100), dislanan = {{buyuk: 1, nm: 1}}'),
            ('haric_cli_satiri', not cli['haric'], False, 'PHP CLI: --haric tekrarlanabilir (yol sonundaki / atılır); `excluded: buyuk=1, nm=1, node_modules=1`'),
            ('haric_cli_varsayilan', not cli['varsayilan'], False, 'PHP CLI: --haric yokken varsayılan atlanan dizin de `excluded:` satırında (sessiz değil)'),
            ('haric_cli_satir_yok', not cli['satir_yok'], False, 'PHP CLI: atlanan dizin yoksa `excluded:` satırı YOK (gürültü yok)'),
            ('haric_cli_kullanim', cli['kullanim'] != [2] * 5, False, 'PHP CLI: --haric yol (a/b, a\\b), kısaltılmış (--har), bilinmeyen bayrak, kök (/) → çıkış 2'),
            ('mutant_dislanan_bos', m_bos and m_atla1, True, 'PHP dedektör mutantı: dislanan hep {} → --haric vakası ve golden KIRMIZI'),
            ('mutant_dislanan_bos_cli', m_cli, True, 'PHP dedektör mutantı: dislanan hep {} → `excluded:` satırı yok, CLI vakası KIRMIZI'),
            ('mutant_haric_yok_sayilir', m_yok, True, 'PHP dedektör mutantı: haric yok sayılır → buyuk/ ziyaret edilir, vaka KIRMIZI'),
            ('mutant_atla_bos', m_atla2, True, 'PHP dedektör mutantı: boş dışlama listesi → node_modules/vendor/.git imza üretir, golden KIRMIZI'),
            ('mutant_atla_eski', m_atla3, True, 'PHP dedektör mutantı: v2.15 listesi (venv .svn _calisma yok) → golden KIRMIZI')]


def probe_vakalari():
    """V4-08 (Y13c/D3): dislanan-dizin PHP taramasi — varsayilan sinir (belgeli 20000), kesildi → CLI cikis 3, `--haric` kacisi, php VARKEN ÖLÇÜLEMEDİ yok, `excluded:` sirasi, (kısmi) sayi.
    Imza turleri/PROBE_AD/5'lik sinir golden'da (atla_*); 20001 dosya yaratmadan kesilme yolu `dislanan_tara(sinir=2)` ile (gercek dosya sayisi davranisi ÖLÇÜLMEDİ: 20001 dosya yavas)."""
    gercek = php_olc.dislanan_tara
    with t.dedektor_mutanti('dislanan_tara', lambda kok, yollar: gercek(kok, yollar, sinir=2)):
        (k1, c1), (k2, c2), (k3, c3) = kos3('atla_kesik'), kos3('atla_venv', ek=('--haric', 'venv')), kos3('atla_php_var')
    o2 = t.olc_fx({'Dockerfile': 'FROM php:8.3.30-fpm\n' + '#' * 1_000_100, 'index.php': '<?php\n'})
    with gecici_dizin('php-oz-r-') as dizin, contextlib.redirect_stdout(io.StringIO()) as kismi:
        (dizin / 'r.md').write_text('# rapor\n', encoding='utf-8')
        pk._rapor_denetle(o2, str(dizin / 'r.md'))
    with contextlib.redirect_stdout(io.StringIO()) as sira:
        pk._olcum_yaz(dict(t.olc_fx({'index.php': '<?php\n'}), dislanan={'zz': 1, 'aa': 2}))
    sebep = pk.olculemedi_sebep({'php': True, 'dislanan_imza': ['venv/x.php'], 'dislanan_kesildi': True, 'dislanan': {'venv': 1}})
    return [('probe_sinir_20000', php_olc.PROBE_SINIR != 20000 or php_olc.dislanan_tara.__defaults__ != (20000,), False, 'PHP dışlanan-dizin tarama sınırı 20000 dosya (belgeli; varsayılan parametre dahil)'),
            ('probe_kesildi_cli_3', k1 != 3 or 'ÖLÇÜLEMEDİ' not in c1 or 'kesildi' not in c1, False, 'PHP tarama kesilirse (imza yok) CLI çıkış 3 + ÖLÇÜLEMEDİ satırı: PASS DEĞİL'),
            ('probe_haric_kacis', k2 != 0 or 'excluded: venv=1' not in c2 or 'kapsam dışı dizin' in c2, False, 'PHP `--haric venv`: kullanıcının açıkça dışladığı dizin taranmaz → çıkış 0, excluded satırı'),
            ('probe_php_var_olculemedi_degil', k3 != 0 or 'kapsam dışı dizin' in c3, False, 'PHP imzası VAR (index.php) + venv/ içinde .php: ÖLÇÜLEMEDİ değil, çıkış 0'),
            ('probe_sebep_php_iken_bos', bool(sebep), False, 'PHP olculemedi_sebep: php=True iken (dislanan_imza/kesildi dolu olsa da) sebep boş'),
            ('excluded_sirali', 'excluded: aa=2, zz=1' not in sira.getvalue(), False, 'PHP CLI `excluded:` satırı ada göre sıralı (dosya sistemi sırasına bağlı değil)'),
            ('kismi_sayi_satiri', f"(kısmi): {len(o2['okunamayan'])} dosya" not in kismi.getvalue() or not o2['okunamayan'], False, 'PHP --rapor: okunamayan/kesilen dosya sayısı sonuç satırında `ÖLÇÜLEMEDİ (kısmi): N dosya`')]


def vakalar():
    return golden_vakalari() + dedektor_vakalari() + ek_vakalar() + htaccess_vakalari() + kopya_vakalari() + dislanan_vakalari() + haric_vakalari() + probe_vakalari() + main_vakalari()


if __name__ == '__main__':  # dogrudan calistirilinca vakalari KOSAR (sessiz yesil olmasin)
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sonuc = vakalar()
    for ad, yakti, beklenen, etiket in sonuc:
        print(f"  {'✓' if yakti == beklenen else '✗'} {ad:<34} {etiket}")
    sys.exit(0 if all(y == b for _, y, b, _ in sonuc) else 1)
