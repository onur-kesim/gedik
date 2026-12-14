#!/usr/bin/env python3
"""surum_kapisi.py — Release YALNIZ aynı commit'te ÜÇ iş de YEŞİLken açılır: `kapilar` (Linux) + `kapilar-windows` + `kor-kapi` (v2.14.3 Y2: yalnız Linux; v2.16.0 Y10: Windows bacağı ve kor-kapi de). `release.yml` bunu `gh release create`'ten ÖNCE çağırır:
check-runs API'sinden o commit'in üç işini okur, bitmesini bekler. Çıkış: 0 YEŞİL · 1 KIRMIZI (biri success değil) · 2 ÖLÇÜLEMEDİ (kayıt yok / süre doldu / API okunamadı / gh çıktısı ayrıştırılamadı) — 1 ve 2'de Release AÇILMAZ. Sıra: started_at yok = en yeni, sonra id; aynı sırada farklı sonuç = BELİRSİZ → BEKLE.
Statik denetim (workflow_sorunlari) YAML ayrıştırmaz, YORUMSUZ METİN eşler: gate `run:` komutu gerçek çağrı + `--repo "$GITHUB_REPOSITORY" --sha "$GITHUB_SHA"`, `gh release create` ile AYNI işte ve ÖNCE (`needs:` ile iş bölme TANINMAZ: bilinen sınır). Gerçek gh/API davranışı ÖLÇÜLEMEDİ (ağ yok): yalnız sahte subprocess.
`--pozitif-kontrol`: vaka kümesi + üretim kodunun tek-değişiklikli mutantları (kendi kaynağından) KIRMIZI yakmalı. Yalnız standart kütüphane (+ `gh`)."""
import argparse, json, os, re, subprocess, sys, time  # noqa: E401

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

KOD = {"YESIL": 0, "KIRMIZI": 1, "OLCULEMEDI": 2}
# ci.yml'de Release kapısının beklediği üç check-run adı; her biri YAPIDAN aranır (yorum satırındaki ad sayılmaz). `kapilar` = dal korumasındaki zorunlu kontrol.
CI_BACAK = re.compile(r"(?m)^[ \t]*-[ \t]*\{\s*os:\s*ubuntu[-\w.]*,\s*ad:\s*kapilar\s*\}")  # satır başında çıpalı (yorumsuz metinde aranır)
CI_WINDOWS = re.compile(r"(?m)^[ \t]*-[ \t]*\{\s*os:\s*windows[-\w.]*,\s*ad:\s*kapilar-windows\s*\}")
CI_KOR = re.compile(r"(?m)^[ \t]+name:[ \t]*kor-kapi[ \t\r]*$")
CI_MATRIS_AD = re.compile(r"(?m)^[ \t]+name:[ \t]*\$\{\{[ \t]*matrix\.ad[ \t]*\}\}[ \t\r]*$")  # matris bacaklarının check-run adı = matrix.ad
CI_ADLAR = (("kapilar", CI_BACAK, "Linux bacağı `ad: kapilar`"), ("kapilar-windows", CI_WINDOWS, "Windows bacağı `ad: kapilar-windows`"),
            ("kor-kapi", CI_KOR, "iş adı `name: kor-kapi`"))
GEREKLI = tuple(ad for ad, _, _ in CI_ADLAR)


def _calisma_id(r):
    m = re.search(r"/actions/runs/(\d+)", r.get("details_url") or "")
    return m[1] if m else f"?{r.get('id')}"


def _sira(r):
    """Deneme sırası: started_at'i OLMAYAN (kuyrukta bekleyen yeniden-koşu) EN YENİ sayılır; sonra started_at, sonra id. API'nin liste sırasına güvenilmez."""
    t = r.get("started_at")
    return (t is None, t or "", r.get("id") or 0)


def _son_denemeler(runs, isimler):
    """(son, belirsiz): GitHub Actions'ın gerekli işlere ait kayıtları {(iş adı, iş akışı koşusu): kayıt}; aynı anahtarda (yeniden-koşu) en yeni deneme kalır. belirsiz = en yeni iki deneme AYNI sırada (started_at + id) ama durumu/sonucu farklı olan anahtarlar: hangisinin son olduğu bilinemez."""
    benim = sorted((r for r in runs if r.get("name") in isimler and (r.get("app") or {}).get("slug") == "github-actions"), key=_sira)
    gruplar = {}
    for r in benim:
        gruplar.setdefault((r.get("name"), _calisma_id(r)), []).append(r)
    ayni = lambda a, b: _sira(a) == _sira(b) and (a.get("status"), a.get("conclusion")) != (b.get("status"), b.get("conclusion"))  # noqa: E731
    return {k: g[-1] for k, g in gruplar.items()}, {k for k, g in gruplar.items() if len(g) > 1 and ayni(g[-1], g[-2])}


def _bekle_nedeni(yok, bitmedi, belirsiz=()):
    """BEKLE kararının nedeni: yalnız dolu olan parça yazılır."""
    parca = [f"kayıt yok (henüz başlamadı ya da hiç koşmadı): {', '.join(yok)}"] if yok else []
    parca += [f"deneme sırası belirsiz (aynı started_at, farklı sonuç): {', '.join(f'{a} koşu {c}' for a, c in sorted(belirsiz))}"] if belirsiz else []
    return "; ".join(parca + ([f"bitmedi: {', '.join(bitmedi)}"] if bitmedi else []))


def karar(runs, isimler=GEREKLI):
    """check-run listesi → (YESIL | KIRMIZI | BEKLE, neden). Üç gerekli iş (Linux + Windows + kor-kapi) AYRI AYRI aranır; üçü de bulunup success bitmeden YESIL yok. Bitmiş ama success olmayan (failure/cancelled/timed_out/skipped/neutral) = KIRMIZI, diğer işleri beklemeden; kayıt yok ya da bitmedi = BEKLE."""
    son, belirsiz = _son_denemeler(runs or [], isimler)  # check_runs null/yok = kayıt yok
    gorulen = {a for a, _ in son}
    yok = [i for i in isimler if i not in gorulen]
    bitmedi = [f"{a} koşu {c}" for (a, c), r in son.items() if r.get("status") != "completed"]
    kotu = [f"{a} koşu {c}: {r.get('conclusion')}" for (a, c), r in son.items() if (a, c) not in belirsiz and r.get("status") == "completed" and r.get("conclusion") != "success"]
    if kotu:
        return "KIRMIZI", "; ".join(kotu)
    if yok or bitmedi or belirsiz:
        return "BEKLE", _bekle_nedeni(yok, bitmedi, belirsiz)
    return "YESIL", f"{', '.join(isimler)}: {len(son)} koşu success"

class _Bicim(ValueError): """gh çıktısı ayrıştırılamadı: biçim hatası kalıcıdır (beklemek düzeltmez) → bekle() doğrudan OLCULEMEDI döner."""

def _akis(metin):
    """gh çıktısı = JSON değer AKIŞI (`--jq '.check_runs[]'`): satır sonu/girinti/BOM/tek satırda çok nesne/ham U+0085-U+2028 fark etmez; JSON dizisi öğelerine açılır."""
    ayir, i, kayit, metin = json.JSONDecoder(), 0, [], metin.lstrip("\ufeff")
    while (i := re.compile(r"\s*").match(metin, i).end()) < len(metin):
        d, i = ayir.raw_decode(metin, i)
        kayit += d if isinstance(d, list) else [d]
    return kayit


def _gh_oku(repo, sha):
    """check-runs, TÜM sayfalar (`--paginate --jq '.check_runs[]'`; 100'den fazla kayıtta gerekli iş 2. sayfada kalmasın). gh yoksa FileNotFoundError; rc != 0 → OSError (KISMI stdout ATILIR); ayrıştırılamazsa _Bicim."""
    p = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/commits/{sha}/check-runs?per_page=100", "--jq", ".check_runs[]"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if p.returncode != 0:
        raise OSError((p.stderr or p.stdout or "gh api başarısız").strip()[:160])
    try:
        return _akis(p.stdout)
    except ValueError as e:
        raise _Bicim(f"gh çıktısı ayrıştırılamadı: {e}") from e


def bekle(repo, sha, bekle_sn, aralik_sn, al=_gh_oku, uyu=time.sleep, saat=time.monotonic):
    """YESIL/KIRMIZI olunca hemen döner; süre dolarsa ya da API okunamazsa OLCULEMEDI; `gh` hiç yoksa ya da çıktısı ayrıştırılamıyorsa beklemeden OLCULEMEDI (2400 sn boşa beklenmez). Dönüş: (durum, neden)."""
    bitis = saat() + bekle_sn
    while True:
        try:
            durum, neden = karar(al(repo, sha))
        except FileNotFoundError as e:
            return "OLCULEMEDI", f"gh çalıştırılamadı (kurulu değil / PATH'te yok): {e}"
        except _Bicim as e:
            return "OLCULEMEDI", str(e)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as e:  # TypeError/AttributeError: beklenmeyen API biçimi (null alan)
            durum, neden = "BEKLE", f"API okunamadı: {type(e).__name__}: {e}"
        if durum != "BEKLE":
            return durum, neden
        if saat() >= bitis:
            return "OLCULEMEDI", f"süre doldu ({bekle_sn} sn): {neden}"
        uyu(aralik_sn)


def _yorumsuz(yml):
    """YAML yorumlarını (`#` satır başında ya da boşluktan sonra) ayıklar: yorum satırına alınan bacak/adım/ad sayılmaz."""
    return re.sub(r"(?m)(^|[ \t])#.*$", r"\1", yml)


def _atlatma(metin, cikis_komutu=None):
    """Adım/iş metninde çıkış kodunu yutan ya da adımı koşulsuz atlayan kalıplar: continue-on-error (false hariç), herhangi bir `if:` (kapı adımı koşulsuz olmalı), `set +e`, `exit 0`, komuttan SONRA `||` `;` `|` `&` (|| true / ; true / | tee / arka plan). `cikis_komutu` = kapı komutunun adı (surum_kapisi.py / kapilar.py)."""
    kalip = [("continue-on-error", r"continue-on-error:\s*(?!false\b)\S"), ("if: koşulu", r"(?m)^\s*if:"), ("set +e", r"set\s+\+e"), ("exit 0", r"exit\s+0")]
    kalip += [("|| / ; / | / & ile çıkış kodu yutulur", re.escape(cikis_komutu) + r"[\s\S]*?(?:\|\||;|(?<!\|)\|(?!\|)|(?<!&)&(?!&))")] if cikis_komutu else []
    return [ad for ad, rx in kalip if re.search(rx, metin)]


def _ci_sorunlari(ci_yml):
    """ci.yml'de kapının beklediği üç iş adı yerinde mi (YORUMSUZ metinde; yorum satırındaki bacak/ad sayılmaz); biri silinir/yorumlanırsa sessiz kalınmaz. ci.yml'de ayrıca: continue-on-error, `if: false`, kapilar.py komutunda `|| true` / `; true` / `| tee` (job başarısız ama Release kapısı yeşil görür)."""
    ci = _yorumsuz(ci_yml)
    sorun = [f"ci.yml'de {yer} yok (kapı '{ad}' check-run'ını bulamaz)" for ad, rx, yer in CI_ADLAR if not rx.search(ci)]
    if not CI_MATRIS_AD.search(ci):
        sorun.append("ci.yml'de matris iş adı `name: ${{ matrix.ad }}` değil (bacakların check-run adı `kapilar`/`kapilar-windows` olmaz)")
    if re.search(r"continue-on-error:\s*(?!false\b)\S", ci):
        sorun.append("ci.yml'de continue-on-error: kırmızı iş Release kapısına yeşil görünebilir")
    if re.search(r"(?m)^\s*if:\s*(?:\$\{\{\s*)?(?:false|0)\b", ci):
        sorun.append("ci.yml'de `if: false`: iş/adım hiç koşmaz")
    if re.search(r"(?m)kapilar\.py[^\n]*?(?:\|\||;|(?<!\|)\|(?!\|))", ci):
        sorun.append("ci.yml'de kapilar.py komutundan sonra `||` `;` `|`: çıkış kodu yutulur")
    return sorun

def _kosu(a):  # adımın `run:` anahtarından sonrası (adda/yorumda/env'de anılan komut SAYILMAZ)
    return a[m.start():] if (m := re.search(r"(?m)^\s*run:", a)) else ""

def _konum(isler, ne):
    """`ne`nin `run:` içinde İLK geçtiği (iş, adım, konum) — demet sırası = yürütme sırası (aynı `run:` bloğunda da); yok → None."""
    return min(((i, j, _kosu(a).index(ne)) for i, adimlar in enumerate(isler) for j, a in enumerate(adimlar) if ne in _kosu(a)), default=None)

def _komut_sorunlari(kosu):
    """Kapı komutu satır başında GERÇEK çağrı (`python3 [-B] araclar/surum_kapisi.py`; echo/değişken/başka komut DEĞİL), `--repo "$GITHUB_REPOSITORY" --sha "$GITHUB_SHA"` taşır, `--pozitif-kontrol` yok, `--bekle` >= 600 sn."""
    m = re.search(r"(?m)^[ \t]*(?:run:[ \t]*)?python3?[ \t]+(?:\S+[ \t]+)*?araclar/surum_kapisi\.py([^\n]*)", re.sub(r"\\\r?\n", " ", kosu))
    if not m:
        return ["komut `python3 araclar/surum_kapisi.py` değil"]
    a, b = m[1], re.search(r"--bekle[ =]+(\d+)", m[1])
    return [ad for ad, kotu in (('--repo "$GITHUB_REPOSITORY" değil', not re.search(r'--repo[ =]+"?\$\{?GITHUB_REPOSITORY\b', a)), ('--sha "$GITHUB_SHA" değil', not re.search(r'--sha[ =]+"?\$\{?GITHUB_SHA\b', a)),
            ("--pozitif-kontrol", "--pozitif-kontrol" in a), ("--bekle < 600 sn", bool(b) and int(b[1]) < 600)) if kotu]

def _kapi_adimi_sorunlari(isler):
    """Gate adımı (`run:` içinde surum_kapisi.py) VAR, `gh release create` ile AYNI işte ve ÖNCE (aynı `run:` bloğunda da), atlatılamaz, gerçek komut + sabit argüman, token taşır. isler = iş başına adım metinleri."""
    kapi, yayin = _konum(isler, "surum_kapisi.py"), _konum(isler, "gh release create")
    if not kapi:
        return ["release.yml'de surum_kapisi.py adımı yok (Release kırmızı CI ile açılabilir)"]
    if not yayin or kapi > yayin:
        return ["surum_kapisi.py adımı `gh release create`'ten ÖNCE değil"]
    if kapi[0] != yayin[0]:
        return ["surum_kapisi.py adımı `gh release create` ile AYNI işte değil (iş sırası/needs güvence vermez)"]
    a = isler[kapi[0]][kapi[1]]
    return [f"kapı adımı atlatılabilir/eksik: {ad}" for ad in _atlatma(a, "surum_kapisi.py") + _komut_sorunlari(_kosu(a)) + (["GH_TOKEN yok"] if "GH_TOKEN" not in a else [])]


def workflow_sorunlari(release_yml, ci_yml):
    """release.yml statik denetimi (YORUMSUZ metinde): kapı adımı VAR (`run:` içinde surum_kapisi.py; yalnız ad/yorumda anılan sayılmaz), `gh release create` ile aynı işte ve ÖNCE, atlatılamaz (if/continue-on-error/|| true/; true/| tee/set +e/exit 0, iş düzeyinde de), sabit argümanlı gerçek komut; sonraki adımda always()/failure()/cancelled(); token + izin; ci.yml'de üç iş adı yerinde."""
    yml = _yorumsuz(release_yml)
    sorun = _kapi_adimi_sorunlari([re.split(r"(?m)^ {6}- ", j)[1:] for j in re.split(r"(?m)^ {2}(?=[\w-]+:[ \t\r]*$)", yml)])
    sorun += [f"release.yml iş düzeyi atlatma: {ad}" for ad in _atlatma(re.split(r"(?m)^ {4}steps:", yml)[0]) if ad in ("continue-on-error", "if: koşulu")]
    sorun += ["release.yml'de adım always()/failure()/cancelled() koşuluyla kapıdan bağımsız koşar (Release kırmızıda açılır)"] if re.search(r"(?m)^\s*if:[^\n]*(?:always|failure|cancelled)\s*\(", yml) else []
    if not re.search(r"(?m)^\s+checks:\s*read\s*$", yml):
        sorun.append("release.yml permissions: checks: read yok (GITHUB_TOKEN check-runs'ı okuyamaz)")
    return sorun + _ci_sorunlari(ci_yml)


def main(argv, bekle_fn=None):
    ap = argparse.ArgumentParser(prog="surum_kapisi.py", allow_abbrev=False, description="Release kapısı: aynı commit'te kapilar (Linux) + kapilar-windows + kor-kapi yeşil mi")
    ap.add_argument("--repo", help="owner/ad")
    ap.add_argument("--sha", help="commit SHA")
    ap.add_argument("--bekle", type=int, default=2400, help="en çok bekleme (sn), varsayılan 2400 (üç işin en yavaşı Windows bacağı)")
    ap.add_argument("--aralik", type=int, default=20, help="yoklama aralığı (sn)")
    ap.add_argument("--pozitif-kontrol", action="store_true")
    a = ap.parse_args(argv)
    if a.pozitif_kontrol:
        return pozitif_kontrol()
    if not (a.repo and a.sha):
        ap.error("--repo ve --sha gerekli")
    durum, neden = (bekle_fn or bekle)(a.repo, a.sha, a.bekle, a.aralik)
    print(f"surum kapısı: {durum} — {neden}")
    if durum != "YESIL":
        print("Release AÇILMAZ.")
    return KOD[durum]


def oz_test_vakalari():  # v2.16.1 Y2: kor kapi oz-testi surum_kapisi_oz.py'de (400 satir tavani); dagitim_kapisi bunu buradan cagirir
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I: yalitilmis kipte betik dizini sys.path'te degildir (P0'daki tek dosya davranisi)
    import surum_kapisi_oz
    return surum_kapisi_oz.oz_test_vakalari()


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (üç işten biri kırmızı/eksik CI Release'i engeller, üçü de yeşil izin verir)"))
    return 1 if sorun else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
