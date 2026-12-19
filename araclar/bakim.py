#!/usr/bin/env python3
"""bakim.py — hafıza dosyalarının boyutunu ölçer, taşanı arşive indirir, çekirdek bloğu şablondan günceller.

Kullanım (depo kökünde):
  python araclar/bakim.py                       ölç + arşiv planı (KURU KOŞU: hiçbir dosya değişmez)
  python araclar/bakim.py --yaz                 planı uygular: eski DEVİR'ler ve eski kararlar belgeler/arsiv/ altına iner
  python araclar/bakim.py --bolum "TEMA" [--yaz]  başlığı '## TEMA' ile başlayan bölümleri de arşive indirir (yinelenebilir)
  python araclar/bakim.py blok <şablon CLAUDE.md> [--yaz]   GENEL ESASLAR bloğunu şablondakiyle değiştirir
Hiçbir satır silinmez: taşınan her satır arşiv dosyasında durur. Yalnız standart kütüphane.
kapilar.py bu dosyayı içe aktarır ('hafıza boyutu' kapısı + altın küme vakaları); ikisi birlikte kopyalanır.
"""
import os
import re
import sys
import time

DEVIR_RE = re.compile(r'^##\s+(?:ÖNCEKİ\s+)?DEVİR\b')
GUNLUK_RE = re.compile(r'^##\s+KARAR\s+G')
BLOK_RE = re.compile(r'<!-- GENEL ESASLAR v[^\n]*?BAŞLA.*?<!-- GENEL ESASLAR v[^\n]*?BİTİR -->', re.S)
SURUM_RE = re.compile(r'GENEL ESASLAR (v[0-9.]+)')
ARSIV_ONEK = '- arşiv:'
ARSIV_SATIRI = ARSIV_ONEK + ' daha eski kararlar `belgeler/arsiv/KARAR-<yıl>.md` dosyalarında (taşındı, silinmedi)\n'
VARSAYILAN = {'durum_bayt_tavan': 32000, 'devir_bayt_tavan': 2000, 'dilim_bayt_tavan': 8000}
HEDEF_ORAN = 0.8   # arşivleme tavanın %80'ine indirir: her yeni satırda yeniden taşmasın
KORU = 10          # günlükte en az bu kadar yeni karar kalır


# ---------- saf işlevler (girdi → çıktı; dosyaya dokunmaz) ----------
def duz(metin):
    """Satır sonunu LF'e indirir: Windows (CRLF) ve Linux aynı baytı ölçsün."""
    return metin.replace('\r\n', '\n')


def bayt(metin):
    return len(duz(metin).encode('utf-8'))


def bolumle(metin):
    """Metni '## ' başlıklarından böler; parçaların birleşimi metnin aynısıdır."""
    return [p for p in re.split(r'(?m)^(?=## )', metin) if p]


def esik(cfg, ad):
    return (cfg or {}).get(ad, VARSAYILAN[ad])


def olc(durum, dilim, cfg=None):
    """Boyut ihlallerini döndürür: [bulgu metni]. dilim None ise DILIM.md ölçülmez."""
    bulgular = []
    tavan = esik(cfg, 'durum_bayt_tavan')
    if bayt(durum) > tavan:
        bulgular.append(f'DURUM.md {bayt(durum)} bayt > {tavan}')
    devirler = [p for p in bolumle(duz(durum)) if DEVIR_RE.match(p)]
    if len(devirler) > 1:
        bulgular.append(f'{len(devirler)} DEVİR bloğu (tek olmalı; eskisi arşive)')
    if devirler and bayt(devirler[0]) > esik(cfg, 'devir_bayt_tavan'):
        bulgular.append(f"DEVİR bloğu {bayt(devirler[0])} bayt > {esik(cfg, 'devir_bayt_tavan')}")
    if dilim is not None and bayt(dilim) > esik(cfg, 'dilim_bayt_tavan'):
        bulgular.append(f"DILIM.md {bayt(dilim)} bayt > {esik(cfg, 'dilim_bayt_tavan')}")
    return bulgular


def gunluk_ayir(bolum):
    """Karar günlüğü bölümünü (baş, girdiler) olarak ayırır; girdi = '- ' ile başlayan satır + devam satırları."""
    bas, girdiler = [], []
    for satir in bolum.splitlines(keepends=True):
        if satir.startswith('- '):
            girdiler.append(satir)
        elif girdiler:
            girdiler[-1] += satir
        else:
            bas.append(satir)
    return ''.join(bas), girdiler


def girdi_yili(girdi):
    m = re.search(r'20\d\d', girdi[:40])
    return m.group(0) if m else 'tarihsiz'


def gunluk_indir(bolum, fazla, koru=KORU):
    """En eski kararları (dosyada üstte) 'fazla' bayt kadar çıkarır; son 'koru' karar kalır.
    Dönüş: (yeni bölüm, {yıl: taşınan metin}, taşınan girdi sayısı)."""
    bas, girdiler = gunluk_ayir(bolum)
    isaret = [g for g in girdiler if g.startswith(ARSIV_ONEK)]
    adaylar = [g for g in girdiler if not g.startswith(ARSIV_ONEK)]
    tasinan, alinan = {}, 0
    while alinan < len(adaylar) - koru and fazla > 0:
        g = adaylar[alinan]
        tasinan[girdi_yili(g)] = tasinan.get(girdi_yili(g), '') + (g if g.endswith('\n') else g + '\n')
        fazla -= bayt(g)
        alinan += 1
    if not alinan:
        return bolum, {}, 0
    return bas + ''.join(isaret[:1] or [ARSIV_SATIRI]) + ''.join(adaylar[alinan:]), tasinan, alinan


def planla(durum, cfg=None, koru=KORU, ekler=()):
    """Arşiv planı: ilk DEVİR dışındaki DEVİR blokları, başlığı 'ekler' öneklerinden biriyle başlayan bölümler
    ve (tavan aşılıyorsa) en eski kararlar taşınır.
    Dönüş sözlüğü: yeni (DURUM metni, LF) · devir (arşive eklenecek metin) · karar ({yıl: metin}) · sayılar."""
    parcalar, kalan, eski, ilk = bolumle(duz(durum)), [], [], False
    for p in parcalar:
        devir = bool(DEVIR_RE.match(p))
        if (devir and ilk) or any(p.startswith('## ' + onek) for onek in ekler if onek):
            eski.append(p if p.endswith('\n') else p + '\n')
            continue
        ilk = ilk or devir
        kalan.append(p)
    tavan, karar, sayi = esik(cfg, 'durum_bayt_tavan'), {}, 0
    fazla = bayt(''.join(kalan)) - int(tavan * HEDEF_ORAN)
    if bayt(''.join(kalan)) > tavan:
        for i, p in enumerate(kalan):
            if GUNLUK_RE.match(p):
                kalan[i], karar, sayi = gunluk_indir(p, fazla, koru)
                break
    return {'yeni': ''.join(kalan), 'devir': ''.join(eski), 'karar': karar,
            'devir_sayisi': len(eski), 'karar_sayisi': sayi}


def blok_degistir(hedef, sablon):
    """Hedef CLAUDE.md'deki GENEL ESASLAR bloğunu şablondakiyle değiştirir.
    Dönüş: (yeni metin, eski sürüm, yeni sürüm). Blok tam bir kez bulunmazsa ValueError."""
    h, s = BLOK_RE.findall(duz(hedef)), BLOK_RE.findall(duz(sablon))
    if len(h) != 1 or len(s) != 1:
        raise ValueError(f'GENEL ESASLAR bloğu hedefte {len(h)}, şablonda {len(s)} kez bulundu (1 olmalı)')
    surum = [(SURUM_RE.search(b) or [None, '?'])[1] for b in (h[0], s[0])]
    return duz(hedef).replace(h[0], s[0]), surum[0], surum[1]


# ---------- altın küme vakaları (kapilar.py öz-testine eklenir) ----------
def _ornek(devir_bayt=200, eski_devir=0, karar=3, karar_boyu=60, ek=''):
    devir = '## DEVİR  O5 · 2026-01-02 · yazan: Code\n' + 'a' * max(0, devir_bayt - 45) + '\n\n'
    eskiler = ''.join(f'## ÖNCEKİ DEVİR  O{4 - i} · 2026-01-01\neski devir {i} gövdesi\n\n' for i in range(eski_devir))
    gunluk = '## KARAR GÜNLÜĞÜ (sona eklenir, silinmez)\n' + ''.join(
        f'- 20{25 + i % 2}-03-{1 + i % 28:02d} — karar {i} ' + 'k' * karar_boyu + '\n' for i in range(karar))
    return '# DURUM — örnek\n\n' + devir + eskiler + '## GUNCEL DURUM\nson yapılan: x\n\n' + ek + gunluk


def _satirlar(*metinler):
    return sorted(s for m in metinler for s in duz(m).splitlines() if s.strip() and not s.startswith(ARSIV_ONEK))


def vakalar():
    """(ad, sonuç, beklenen, etiket) dörtlüleri — kapilar.altin_kume() bunları kendi listesine ekler."""
    v, temiz = [], _ornek()
    v.append(('bozuk_durum_sisik', bool(olc(_ornek(karar=400, karar_boyu=100), None)), True, 'H DURUM tavanı'))
    v.append(('bozuk_iki_devir', bool(olc(_ornek(eski_devir=1), None)), True, 'H tek DEVİR'))
    v.append(('bozuk_devir_uzun', bool(olc(_ornek(devir_bayt=3500), None)), True, 'H DEVİR tavanı'))
    v.append(('bozuk_dilim_sisik', bool(olc(temiz, 'x' * 9000)), True, 'H DILIM tavanı'))
    v.append(('temiz_iskelet', bool(olc(temiz, 'x' * 2000)), False, 'H yanlış-pozitif'))
    sinirda = _ornek(karar=0, ek='y\n' * 15800)            # LF ile 31,8 KB; CRLF ile 47 KB olurdu
    v.append(('temiz_crlf', bool(olc(sinirda.replace('\n', '\r\n'), None)), False, 'H CRLF aynı ölçülür'))
    sisik = _ornek(eski_devir=3, karar=300, karar_boyu=200)
    p = planla(sisik)
    kayipsiz = _satirlar(sisik) == _satirlar(p['yeni'], p['devir'], *p['karar'].values())
    v.append(('arsiv_kayipsiz', kayipsiz, True, 'H arşiv satır kaybetmez'))
    v.append(('arsiv_tavana_iner', bool(olc(p['yeni'], None)), False, 'H arşiv sonrası temiz'))
    son = [g for g in gunluk_ayir(bolumle(p['yeni'])[-1])[1] if not g.startswith(ARSIV_ONEK)]
    v.append(('arsiv_yeniyi_korur', len(son) >= KORU and 'karar 299 ' in son[-1], True, 'H son kararlar kalır'))
    ekli = planla(_ornek(ek='## TEMA 1\ntema gövdesi\n\n'), ekler=('TEMA',))
    v.append(('arsiv_adli_bolum', 'tema gövdesi' in ekli['devir'] and 'tema gövdesi' not in ekli['yeni'], True, 'H adlı bölüm arşive'))
    arada = _ornek(karar=140, karar_boyu=180)             # hedef (%80) ile tavan arası: ihlal yok, dokunulmaz
    v.append(('arsiv_temiz_kalir', bool(olc(arada, None)) or planla(arada)['yeni'] != arada or bayt(arada) < 26000, False, 'H tavan altı dosya değişmez'))
    eski_blok = 'ön\n<!-- GENEL ESASLAR v2.2 (x) BAŞLA -->\neski\n<!-- GENEL ESASLAR v2.2 BİTİR -->\n# PROJE-ÖZEL\nbana ait\n'
    yeni_blok = '<!-- GENEL ESASLAR v2.3 (y) BAŞLA -->\nyeni\n<!-- GENEL ESASLAR v2.3 BİTİR -->\nşablonun kendi alt kısmı\n'
    sonuc = blok_degistir(eski_blok, yeni_blok)
    v.append(('blok_degisir', sonuc == ('ön\n' + yeni_blok.split('şablonun')[0] + '# PROJE-ÖZEL\nbana ait\n', 'v2.2', 'v2.3'),
              True, 'H blok değişir, proje-özel kalır'))
    try:
        blok_degistir('blok yok', yeni_blok)
        bloksuz = False
    except ValueError:
        bloksuz = True
    v.append(('blok_yoksa_reddeder', bloksuz, True, 'H bloksuz dosyaya yazmaz'))
    return v


# ---------- dosya katmanı ----------
def oku(yol):
    try:
        with open(yol, 'rb') as f:
            return f.read().decode('utf-8', errors='replace').lstrip('\ufeff')
    except OSError:
        return None


def yaz(yol, metin, crlf=False):
    os.makedirs(os.path.dirname(yol) or '.', exist_ok=True)
    with open(yol, 'w', encoding='utf-8', newline='') as f:
        f.write(duz(metin).replace('\n', '\r\n') if crlf else duz(metin))


def arsive_ekle(yol, baslik, metin, crlf):
    onceki = oku(yol)
    damga = f"\n<!-- taşındı: {time.strftime('%Y-%m-%d')} (bakim.py) -->\n"
    yaz(yol, (onceki if onceki is not None else f'# {baslik}\nDURUM.md\'den taşındı; hiçbir satır silinmedi. En yeni taşıma sonda.\n') + damga + metin, crlf)


def toml_kapilar(kok):
    try:
        import tomllib
        with open(os.path.join(kok, 'proje.toml'), 'rb') as f:
            return tomllib.load(f).get('kapilar', {})
    except (ImportError, OSError, ValueError):
        return {}


def kapi(kok, cfg):
    """kapilar.py'nin çağırdığı kapı: ('hafıza boyutu', PASS/FAIL/ATLANDI, kanıt)."""
    durum = oku(os.path.join(kok, 'DURUM.md'))
    if durum is None:
        return ('hafıza boyutu', 'ATLANDI', 'DURUM.md yok (dört dosya düzeninde değil)')
    dilim = oku(os.path.join(kok, 'DILIM.md'))
    bulgular = olc(durum, dilim, cfg)
    if bulgular:
        return ('hafıza boyutu', 'FAIL', '; '.join(bulgular) + ' → python araclar/bakim.py')
    return ('hafıza boyutu', 'PASS', f"DURUM {bayt(durum)}/{esik(cfg, 'durum_bayt_tavan')} · DILIM {bayt(dilim or '')}/{esik(cfg, 'dilim_bayt_tavan')} bayt · tek DEVİR")


def uygula(kok, durum, plan):
    """Önce arşiv dosyaları, en son DURUM.md: yarıda kesilirse satır kaybolmaz, en kötü çift kalır."""
    crlf, arsiv = '\r\n' in durum, os.path.join(kok, 'belgeler', 'arsiv')
    if plan['devir']:
        arsive_ekle(os.path.join(arsiv, 'DURUM-ARSIV.md'), 'DURUM ARŞİVİ — eski DEVİR blokları ve bölümler', plan['devir'], crlf)
    for yil, metin in sorted(plan['karar'].items()):
        arsive_ekle(os.path.join(arsiv, f'KARAR-{yil}.md'), f'KARAR ARŞİVİ — {yil}', metin, crlf)
    yaz(os.path.join(kok, 'DURUM.md'), plan['yeni'], crlf)


def arsiv_raporu(kok, cfg, yazilsin, ekler=()):
    durum = oku(os.path.join(kok, 'DURUM.md'))
    if durum is None:
        print('ÖLÇÜLEMEDİ — DURUM.md yok (depo kökünde koş)')
        return 2
    dilim, plan = oku(os.path.join(kok, 'DILIM.md')), planla(durum, cfg, ekler=ekler)
    print(f"ÖNCE : DURUM.md {bayt(durum)} bayt · " + ('; '.join(olc(durum, dilim, cfg)) or 'ihlal yok'))
    print(f"PLAN : {plan['devir_sayisi']} bölüm (eski DEVİR + --bolum) → belgeler/arsiv/DURUM-ARSIV.md · {plan['karar_sayisi']} eski karar → "
          + (', '.join(f'KARAR-{y}.md' for y in sorted(plan['karar'])) or '—'))
    kalan = olc(plan['yeni'], dilim, cfg)
    print(f"SONRA: DURUM.md {bayt(plan['yeni'])} bayt · " + ('; '.join(kalan) or 'ihlal yok'))
    if kalan:
        print('KALAN (araç açık DEVİR\'i ve bölüm gövdesini KESMEZ: elle kısalt ya da bölümü --bolum "<başlık öneki>" ile arşive indir):')
        for p in sorted(bolumle(plan['yeni']), key=bayt, reverse=True)[:6]:
            print(f"  {bayt(p):>7} bayt  {p.splitlines()[0][:70]}")
    if not yazilsin:
        print('KURU KOŞU — hiçbir dosya değişmedi. Uygulamak için: python araclar/bakim.py --yaz')
    elif plan['yeni'] == duz(durum):
        print('Taşınacak bir şey yok; dosyalar değişmedi.')
    else:
        uygula(kok, durum, plan)
        print('YAZILDI — git diff ile bak; geri almak için: git checkout -- DURUM.md (arşiv dosyaları yeni, silinebilir)')
    return 1 if kalan else 0


def blok_raporu(kok, sablon_yolu, yazilsin):
    hedef_yolu = os.path.join(kok, 'CLAUDE.md')
    hedef, sablon = oku(hedef_yolu), oku(sablon_yolu)
    if hedef is None or sablon is None:
        print(f"ÖLÇÜLEMEDİ — okunamadı: {'CLAUDE.md' if hedef is None else sablon_yolu}")
        return 2
    try:
        yeni, eski_s, yeni_s = blok_degistir(hedef, sablon)
    except ValueError as hata:
        print(f'REDDEDİLDİ — {hata}')
        return 2
    degisti = yeni != duz(hedef)
    print(f"GENEL ESASLAR {eski_s} → {yeni_s} · {'değişecek' if degisti else 'zaten aynı'} · blok dışı {bayt(yeni) - bayt(BLOK_RE.findall(yeni)[0])} bayt korunur")
    if degisti and yazilsin:
        yaz(hedef_yolu, yeni, '\r\n' in hedef)
        print('YAZILDI — git diff CLAUDE.md ile bak')
    elif degisti:
        print('KURU KOŞU — uygulamak için aynı komutun sonuna --yaz ekle')
    return 0


def main(argv):
    for akis in (sys.stdout, sys.stderr):
        try:
            akis.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError):
            pass
    kok, yazilsin = os.getcwd(), '--yaz' in argv
    kalan = [a for a in argv if a != '--yaz']
    if kalan[:1] == ['blok'] and len(kalan) == 2:
        return blok_raporu(kok, kalan[1], yazilsin)
    ekler = [kalan[i + 1] for i in range(0, len(kalan) - 1, 2) if kalan[i] == '--bolum']
    if len(kalan) != 2 * len(ekler):
        print(__doc__)
        return 2
    return arsiv_raporu(kok, toml_kapilar(kok), yazilsin, ekler)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
