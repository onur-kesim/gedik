#!/usr/bin/env python3
"""surum_kapisi.py — Release YALNIZ aynı commit'te ÜÇ iş de YEŞİLken açılır: `kapilar` (Linux) + `kapilar-windows` + `kor-kapi` (v2.14.3 Y2: yalnız Linux; v2.16.0 Y10: Windows bacağı ve kor-kapi de). `release.yml` bunu `gh release create`'ten ÖNCE çağırır:
check-runs API'sinden o commit'in üç işini okur, bitmesini bekler. Çıkış: 0 YEŞİL · 1 KIRMIZI (biri success değil) · 2 ÖLÇÜLEMEDİ (kayıt yok / süre doldu / API okunamadı / gh çıktısı ayrıştırılamadı) — 1 ve 2'de Release AÇILMAZ. Sıra: started_at yok = en yeni, sonra id; aynı sırada farklı sonuç = BELİRSİZ → BEKLE.
Statik denetim (workflow_sorunlari) YAML ayrıştırmaz, YORUMSUZ METİN eşler: gate `run:` komutu gerçek çağrı + `--repo "$GITHUB_REPOSITORY" --sha "$GITHUB_SHA"`, `gh release create` ile AYNI işte ve ÖNCE (`needs:` ile iş bölme TANINMAZ: bilinen sınır). Gerçek gh/API davranışı ÖLÇÜLEMEDİ (ağ yok): yalnız sahte subprocess.
`--pozitif-kontrol`: vaka kümesi + üretim kodunun tek-değişiklikli mutantları (kendi kaynağından) KIRMIZI yakmalı. Yalnız standart kütüphane (+ `gh`)."""
import argparse, contextlib, inspect, io, json, re, subprocess, sys, time  # noqa: E401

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


# ---------- kör kapı öz-testi ----------
def _k(ad="kapilar", status="completed", conclusion="success", run="1", t="2026-12-08T10:00:00Z", app="github-actions", job="9", rid=None):
    return {"name": ad, "status": status, "conclusion": conclusion, "app": {"slug": app}, "started_at": t, "id": rid,
            "details_url": f"https://github.com/o/r/actions/runs/{run}/job/{job}"}

def _uclu(ez=None, yok=()):
    """Üç gerekli iş için success kaydı; ez = {iş adı: {alan: değer}} o işin kaydının alanlarını ezer; yok = kaydı hiç olmayan işler."""
    return [_k(ad=a, **(ez or {}).get(a, {})) for a in GEREKLI if a not in yok]

DEVAM = {"status": "in_progress", "conclusion": None}
KIRMIZI_EZ = {"conclusion": "failure"}
GEC = "2026-12-08T11:00:00Z"

def _yeniden_kos(ad, ilk, ikinci, ters=False):
    """Aynı koşuda (run 1) iş `ad`'ın yeniden-koşusu: ilk deneme 10:00, ikincisi 10:30 başlar; diğer iki iş success. ters: listede sıra zamana ters (API sırası garanti değil)."""
    d = [_k(ad=ad, job="1", **ilk), _k(ad=ad, job="2", t="2026-12-08T10:30:00Z", **ikinci)]
    return _uclu(yok=(ad,)) + (d[::-1] if ters else d)

def _fixtureler():
    """(ad, check-run listesi, beklenen karar). v2.14.3'te 'windows-kirmizi-linux-yesil' = YESIL idi; v2.16.0 Y10 ile `kapilar-windows-kirmizi` = KIRMIZI."""
    w = "kapilar-windows"
    f = [("hepsi-yesil", _uclu(), "YESIL"), ("kayit-yok", [], "BEKLE"), ("yalniz-yabanci-app", [_k(app="baska-ci")], "BEKLE"),
         ("kuyrukta", _uclu({"kapilar": {"status": "queued", "conclusion": None}}), "BEKLE"),
         ("yabanci-app-kirmizi", _uclu() + [_k(ad=w, app="baska-ci", conclusion="failure", t=GEC)], "YESIL"),
         ("yabanci-ad-kirmizi", _uclu() + [_k(ad="kapilar-eski", conclusion="failure", t=GEC)], "YESIL"),
         ("iki-kosu-biri-kirmizi", _uclu() + [_k(ad=w, run="2", conclusion="failure", t=GEC)], "KIRMIZI"),
         ("iki-kosu-biri-devam", _uclu() + [_k(ad=w, run="2", t=GEC, **DEVAM)], "BEKLE"),
         ("yeniden-kos-yine-kirmizi", _yeniden_kos(w, KIRMIZI_EZ, KIRMIZI_EZ), "KIRMIZI"), ("yeniden-kos-devam", _yeniden_kos(w, KIRMIZI_EZ, DEVAM), "BEKLE"),
         ("yeniden-kos-ters-sirali", _yeniden_kos(w, KIRMIZI_EZ, {}, ters=True), "YESIL"), ("check-runs-null", None, "BEKLE")]
    kuyruk, rest = {"status": "queued", "conclusion": None, "t": None}, _uclu(yok=(w,))  # kuyruktaki yeniden-koşunun started_at'i YOK (null): sırada başa DÜŞMEMELİ
    f += [("yeniden-kos-kuyrukta-started-yok", rest + [_k(ad=w, job="1", rid=1, **KIRMIZI_EZ), _k(ad=w, job="2", rid=2, **kuyruk)], "BEKLE"),
          ("yeniden-kos-kuyrukta-liste-ters", rest + [_k(ad=w, job="2", rid=2, **kuyruk), _k(ad=w, job="1", rid=1, **KIRMIZI_EZ)], "BEKLE"),
          ("ayni-an-celisen-fail-succ", rest + [_k(ad=w, job="1", **KIRMIZI_EZ), _k(ad=w, job="2")], "BEKLE"), ("ayni-an-celisen-succ-fail", rest + [_k(ad=w, job="2"), _k(ad=w, job="1", **KIRMIZI_EZ)], "BEKLE"),
          ("ayni-an-ayni-sonuc", rest + [_k(ad=w, job="1"), _k(ad=w, job="2")], "YESIL"),
          ("ayni-an-id-yesil", rest + [_k(ad=w, job="2", rid=7), _k(ad=w, job="1", rid=5, **KIRMIZI_EZ)], "YESIL"), ("ayni-an-id-kirmizi", rest + [_k(ad=w, job="1", rid=5), _k(ad=w, job="2", rid=7, **KIRMIZI_EZ)], "KIRMIZI"),
          ("belirsiz-yaninda-baska-kirmizi", _uclu({"kor-kapi": KIRMIZI_EZ}, yok=(w,)) + [_k(ad=w, job="1", **KIRMIZI_EZ), _k(ad=w, job="2")], "KIRMIZI"),
          ("ayri-kosu-eski-kirmizi-yeni-yesil", rest + [_k(ad=w, run="1", job="1", **KIRMIZI_EZ), _k(ad=w, run="2", job="2", t=GEC)], "KIRMIZI")]  # AYRI koşu (tag push) sonradan yeşil olsa da ilk koşunun kırmızısı silinmez; yeniden-koşu DEĞİL
    for ad in GEREKLI:  # her gerekli iş için ayrı: kırmızı / devam / kayıt yok / yeniden-koşu yeşil / her başarısız sonuç türü
        f += [(f"{ad}-kirmizi", _uclu({ad: KIRMIZI_EZ}), "KIRMIZI"), (f"{ad}-devam", _uclu({ad: DEVAM}), "BEKLE"), (f"{ad}-kaydi-yok", _uclu(yok=(ad,)), "BEKLE"),
              (f"{ad}-yeniden-kos-yesil", _yeniden_kos(ad, KIRMIZI_EZ, {}), "YESIL")]
        f += [(f"{ad}-sonuc-{s}", _uclu({ad: {"conclusion": s}}), "KIRMIZI") for s in ("cancelled", "timed_out", "skipped", "neutral")]
    return f

def _mutant(eski, yeni):
    """Üretim kodunun (bu bölümden ÖNCEKİ kaynak) TEK değişiklikli kopyasının ad alanı; `eski` TAM BİR kez geçmeli (kör mutant olmasın)."""
    kaynak = inspect.getsource(sys.modules[__name__]).split("# ---------- kör kapı")[0]
    if kaynak.count(eski) != 1:
        raise ValueError(f"mutant noktası bulunamadı ya da tekil değil: {eski!r}")
    exec(compile(kaynak.replace(eski, yeni), "<mutant>", "exec"), ns := {"__name__": "mutant"})  # noqa: S102 (kendi kaynağımız, yalnız öz-test)
    return ns

def _yakti(ns):  # bozulmuş kod vaka kümesinde bir vakada beklenenden sapar ya da çökerse True (mutant yakalandı)
    try:
        return any(s != b for _, s, b, _ in _vakalar(ns))
    except Exception:  # noqa: BLE001 — çökme = beklenen davranış değil
        return True

def _bekle(m, sn, aralik, *durumlar):
    """m["bekle"]'yi sahte API (çağrı başına sıradaki liste/istisna, sonuncusu kalır) + sahte saat (çağrı başına 30 sn) ile koşar: (durum | çöken hata sınıfı, API çağrı sayısı, uyku süreleri)."""
    s = {"n": 0, "uyku": []}

    def al(repo, sha):
        s["n"] += 1
        sonuc = durumlar[min(s["n"] - 1, len(durumlar) - 1)]
        if isinstance(sonuc, BaseException):
            raise sonuc
        return sonuc
    try:
        d = m["bekle"]("o/r", "x", sn, aralik, al, s["uyku"].append, iter(range(0, 10000, 30)).__next__)[0]
    except Exception as e:  # noqa: BLE001 — bozulmuş kod çöker: sınıf adı karşılaştırılır
        d = type(e).__name__
    return d, s["n"], s["uyku"]

def _gh(m, cikti, rc=0, ist=None):
    """m["_gh_oku"]'yu sahte subprocess.run (stdout / rc / istisna) altında koşar: (kayıtlar | çöken hata sınıfı adı, [(komut, kwargs)])."""
    cagri = []

    def sahte(cmd, **kw):
        cagri.append((cmd, kw))
        if ist:
            raise ist
        return subprocess.CompletedProcess(cmd, rc, stdout=cikti, stderr="HTTP 502")
    eski, subprocess.run = subprocess.run, sahte
    try:
        r = m["_gh_oku"]("o/r", "x")
    except Exception as e:  # noqa: BLE001
        r = type(e).__name__
    finally:
        subprocess.run = eski
    return r, cagri

def _gh_vakalari(m):
    """_gh_oku: komut + JSON AKIŞ ayrıştırma (satır sonu/girinti/BOM/dizi/tek satır/ham U+0085-U+2028) + hata yolları, sahte subprocess ile (gerçek gh/API davranışı ÖLÇÜLEMEDİ: ağ yok)."""
    k, d, ad = json.dumps(_k()), json.dumps(_k(ad="kor-kapi")), (lambda r: [x.get("name") if isinstance(x, dict) else x for x in r] if isinstance(r, list) else r)
    girdi = {"bos_satirli": k + "\n\n" + d + "\n", "crlf": k + "\r\n" + d + "\r\n", "nel_u2028": json.dumps(dict(_k(), t="a\x85b\u2028c"), ensure_ascii=False) + "\n" + d, "bom": "\ufeff" + k + "\n" + d,
             "girintili": json.dumps(_k(), indent=1) + "\n" + json.dumps(_k(ad="kor-kapi"), indent=1), "tek_satirda": k + " " + d, "dizi": f"[{k},{d}]"}
    hata = {"rc1_kismi_stdout": ("\n".join(json.dumps(_k(ad=a)) for a in GEREKLI), 1, None, "OSError"), "bozuk_json": ("<html>502", 0, None, "_Bicim"), "kesik_json": (k[:-9], 0, None, "_Bicim"),
            "timeout": ("", 0, subprocess.TimeoutExpired("gh", 120), "TimeoutExpired")}
    ilk = _gh(m, k)[1][0]
    return [("gh_oku_sayfalama", "--paginate" in ilk[0] and ".check_runs[]" in ilk[0], True, "gh api --paginate + --jq '.check_runs[]' (100'den fazla kayıtta 2. sayfa okunur)"),
            ("gh_oku_timeout", ilk[1].get("timeout") == 120, True, "gh çağrısı zaman aşımlı (asılı gh sonsuza beklemez)")] + [
            (f"gh_oku_akis_{e}", ad(_gh(m, c)[0]) == ["kapilar", "kor-kapi"], True, f"gh çıktısı '{e}': iki kayıt da okunur (biçime bağlı değil)") for e, c in girdi.items()] + [
            (f"gh_oku_{e}", _gh(m, c, rc, ist)[0] == sinif, True, f"gh {e}: _gh_oku {sinif} fırlatır (kısmi/bozuk çıktı ATILIR, kayıt dönmez; bekle() YESIL vermez)") for e, (c, rc, ist, sinif) in hata.items()]

def _bekle_vakalari(m):
    B, kuyruk, w = (lambda *a: _bekle(m, *a)), {"status": "queued", "conclusion": None}, "kapilar-windows"
    a, b, c, d = B(600, 20, _uclu({"kapilar": kuyruk}), _uclu({"kapilar": DEVAM}), _uclu()), B(90, 20, []), B(600, 20, _uclu({"kapilar": KIRMIZI_EZ}), _uclu()), B(600, 20, _uclu({w: DEVAM}), _uclu())
    e, f, g = B(90, 20, _uclu(yok=(w,))), B(600, 20, _uclu({w: KIRMIZI_EZ}), _uclu()), B(90, 20, _uclu(yok=("kor-kapi",)))
    h, i, j, bicim = B(2400, 20, FileNotFoundError("gh")), B(90, 20, None), B(90, 20, [1]), B(90, 20, m["_Bicim"]("x"))
    return _gh_vakalari(m) + [
            ("bekle_gh_yok_hemen_olculemedi", h[:2] == ("OLCULEMEDI", 1), True, "gh kurulu değilse beklemeden OLCULEMEDI (2400 sn boşa beklenmez; YESIL DEĞİL)"),
            ("bekle_bicim_hatasi_hemen", bicim[:2] == ("OLCULEMEDI", 1), True, "gh çıktısı ayrıştırılamıyorsa beklemeden OLCULEMEDI (kalıcı hata; 40 dk boşa beklenmez)"),
            ("bekle_check_runs_null", i[0] == "OLCULEMEDI" and i[1] > 1, True, "API check_runs=null: çökmez, BEKLE → süre dolunca OLCULEMEDI"),
            ("bekle_bozuk_kayit_tipi", j[0] == "OLCULEMEDI", True, "API kayıt dict değil: çökmez (AttributeError yakalanır), OLCULEMEDI"),
            ("bekle_hata_siniflari", all(B(90, 20, x)[:2] == ("OLCULEMEDI", 3) for x in (OSError("rc"), ValueError("x"), TypeError("x"), KeyError("x"), AttributeError("x"), subprocess.TimeoutExpired("gh", 1))), True, "OSError/ValueError/TypeError/KeyError/AttributeError/TimeoutExpired: çökmez, BEKLE → süre dolunca OLCULEMEDI"),
            ("bekle_sinir_ve_uyku", b[:2] == ("OLCULEMEDI", 3) and b[2] == [20, 20], True, "süre sınırı tam: 90 sn/30 sn adım = 3 yoklama, 2 uyku (aralık 20 sn)"),
            ("bekle_sonunda_yesil", a[0] == "YESIL", True, "bekleme: kuyruk → devam → success = YESIL"),
            ("bekle_zaman_asimi", b[0] == "OLCULEMEDI", True, "kayıt hiç gelmezse süre dolunca OLCULEMEDI (Release açılmaz)"),
            ("bekle_kirmizi_hemen", c[:2] == ("KIRMIZI", 1), True, "ilk bitmiş failure'da beklemeden KIRMIZI"),
            ("bekle_windows_bitene_kadar", d[:2] == ("YESIL", 2), True, "Windows devam ederken BEKLE, success olunca YESIL (Linux + kor-kapi yeşil olsa da)"),
            ("bekle_windows_kaydi_yok_olculemedi", e[0] == "OLCULEMEDI", True, "Windows kaydı hiç gelmezse süre dolunca OLCULEMEDI, YESIL DEĞİL"),
            ("bekle_windows_kirmizi_hemen", f[:2] == ("KIRMIZI", 1), True, "Linux + kor-kapi yeşil, Windows failure: beklemeden KIRMIZI"),
            ("bekle_kor_kapi_kaydi_yok_olculemedi", g[0] == "OLCULEMEDI", True, "kor-kapi kaydı hiç gelmezse süre dolunca OLCULEMEDI, YESIL DEĞİL")]

def _main_vakalari(m):
    """main(): süreç çıkış kodu Release'i fiilen açıp kapatan şeydir: YESIL 0 · KIRMIZI 1 · OLCULEMEDI 2; varsayılanlar bekle()'ye gider; --repo/--sha eksik → 2."""
    kod, mesaj, gelen, eksik = {}, {}, [], None
    for d in KOD:
        with contextlib.redirect_stdout(io.StringIO()) as o:
            kod[d] = m["main"](["--repo", "o/r", "--sha", "x"], lambda *a, _d=d: (gelen.append(a), (_d, "s"))[1])
        mesaj[d] = "Release AÇILMAZ." in o.getvalue()
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
        try:
            m["main"](["--repo", "o/r"], lambda *a: ("YESIL", "s"))
        except SystemExit as e:
            eksik = e.code
    return [("main_cikis_kodu", kod == KOD and mesaj == {"YESIL": False, "KIRMIZI": True, "OLCULEMEDI": True}, True, "main(): YESIL 0 · KIRMIZI 1 · OLCULEMEDI 2 (KIRMIZI/OLCULEMEDI'de 0 dönmek Release'i açar); YESIL dışında 'Release AÇILMAZ.' yazılır"),
            ("main_varsayilan_bekle", set(gelen) == {("o/r", "x", 2400, 20)}, True, "varsayılan bekleme 2400 sn, yoklama 20 sn bekle()'ye iletilir"), ("main_arguman_eksik", eksik == 2, True, "--sha eksik: argparse çıkışı 2 (bekleme/Release yok)")]

def _workflow_vakalari(m):
    W = m["workflow_sorunlari"]
    ci_ok = ("jobs:\n  kapilar:\n    name: ${{ matrix.ad }}\n    strategy:\n      matrix:\n        include:\n"
             "          - { os: ubuntu-24.04, ad: kapilar }  # x\n          - { os: windows-latest, ad: kapilar-windows }  # y\n"
             "  kor-kapi:\n    name: kor-kapi\n    runs-on: ubuntu-24.04\n    steps:\n      - run: python -B araclar/kapilar.py --pozitif-kontrol\n")
    kapi_komut = 'python3 -B araclar/surum_kapisi.py --repo "$GITHUB_REPOSITORY" --sha "$GITHUB_SHA" --bekle 2400'
    yml_ok = ("permissions:\n  contents: write\n  checks: read\njobs:\n  surum:\n    steps:\n      - uses: actions/checkout@v7\n"
              f"      - name: kapi\n        env:\n          GH_TOKEN: ${{{{ github.token }}}}\n        run: {kapi_komut}\n      - name: yayin\n        run: gh release create \"$GITHUB_REF_NAME\"\n")
    kapi_adim = yml_ok[yml_ok.index("      - name: kapi"):yml_ok.index("      - name: yayin")]
    ayni_blok = yml_ok.replace(kapi_adim, "").replace('        run: gh release create "$GITHUB_REF_NAME"\n', f'        env:\n          GH_TOKEN: x\n        run: |\n          gh release create "$GITHUB_REF_NAME"\n          {kapi_komut}\n')
    yml_bozuk = [yml_ok.replace(kapi_adim, ""), yml_ok.replace(kapi_adim, "") + kapi_adim,
                 yml_ok.replace("        env:\n", "        continue-on-error: true\n        env:\n", 1),
                 yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA" || true'), yml_ok.replace("  checks: read\n", ""), yml_ok.replace("          GH_TOKEN: ${{ github.token }}\n", ""),
                 yml_ok.replace("        env:\n", "        if: ${{ false }}\n        env:\n", 1), yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA" || exit 0'), yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA"; true'),
                 yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA" | tee kapi.log'), yml_ok.replace(f"        run: {kapi_komut}\n", f"        run: |\n          set +e\n          {kapi_komut}\n"), re.sub(r"(?m)^", "# ", kapi_adim).join(yml_ok.split(kapi_adim)),
                 yml_ok.replace(kapi_adim, "      - name: kapi surum_kapisi.py\n        run: echo ok\n"), yml_ok.replace("      - name: yayin\n", "      - name: yayin\n        if: always()\n"),
                 yml_ok.replace("  surum:\n", "  surum:\n    continue-on-error: true\n"), yml_ok.replace("  surum:\n", "  surum:\n    if: ${{ false }}\n"),
                 yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA" &'), yml_ok.replace(" --bekle 2400\n", " --bekle 2400\n          exit 0\n"), yml_ok.replace(" --bekle 2400", " --bekle 2400 --pozitif-kontrol"),
                 yml_ok.replace('"$GITHUB_REPOSITORY"', "other/repo"), yml_ok.replace("--bekle 2400", "--bekle 0"), yml_ok.replace('"$GITHUB_SHA"', "deadbeef"), yml_ok.replace(kapi_komut, 'echo "araclar/surum_kapisi.py $GITHUB_SHA"'),
                 yml_ok.replace("      - name: yayin\n", "  yayin:\n    steps:\n      - name: yayin\n"), ayni_blok,
                 yml_ok.replace(f"        run: {kapi_komut}\n", f"          NOTE: |\n            {kapi_komut}\n        run: echo ok\n")]  # son üçü: kapı AYRI iş (needs yok) / aynı `run:` bloğunda release ÖNCE / komut yalnız env değerinde
    yml_temiz = [yml_ok.replace("        env:\n", "        continue-on-error: false\n        env:\n", 1), yml_ok.replace("permissions:", "# if: always()  # yorum\npermissions:"),
                 yml_ok.replace("        env:\n", "        # continue-on-error: true\n        env:\n", 1)]  # yanlış-pozitif yok (yorumdaki continue-on-error dahil)
    ci_temiz = [ci_ok.replace("    name: kor-kapi\n", "    name: kor-kapi  # y\n"), ci_ok + "      # - run: python araclar/kapilar.py || true\n"]  # satır sonu yorumu ve yorumdaki `|| true` sorun DEĞİL
    ci_bozuk = {"linux_adi_degisti": ("ad: kapilar }", "ad: x }"), "windows_adi_degisti": ("ad: kapilar-windows }", "ad: x }"), "windows_bacagi_yanlis_os": ("os: windows-latest", "os: macos-latest"), "windows_adi_yalniz_yorumda": ("ad: kapilar-windows }  # y", "ad: x }  # kapilar-windows"),
                "windows_bacagi_silindi": ("          - { os: windows-latest, ad: kapilar-windows }  # y\n", ""), "kor_kapi_adi_degisti": ("    name: kor-kapi\n", "    name: x\n"), "kor_kapi_adi_yalniz_yorumda": ("    name: kor-kapi\n", "    name: x  # name: kor-kapi\n"),
                "matris_ad_ifadesi_degisti": ("${{ matrix.ad }}", "kapilar"), "linux_bacagi_yorumda": ("          - { os: ubuntu-24.04, ad: kapilar }", "          # - { os: ubuntu-24.04, ad: kapilar }"), "windows_bacagi_yorumda": ("          - { os: windows-latest, ad: kapilar-windows }", "          # - { os: windows-latest, ad: kapilar-windows }"),
                "kapilar_isi_if_false": ("  kapilar:\n", "  kapilar:\n    if: false\n"), "kor_kapi_continue_on_error": ("    runs-on: ubuntu-24.04\n", "    runs-on: ubuntu-24.04\n    continue-on-error: true\n"),
                "komut_or_true": ("--pozitif-kontrol\n", "--pozitif-kontrol || true\n"), "komut_noktalivirgul_true": ("--pozitif-kontrol\n", "--pozitif-kontrol; true\n"), "komut_pipe": ("--pozitif-kontrol\n", "--pozitif-kontrol | tee k.log\n")}
    v = [("workflow_temiz", bool(W(yml_ok, ci_ok)) or any(W(y, ci_ok) for y in yml_temiz) or any(W(yml_ok, c) for c in ci_temiz), False, "D2 yanlış-pozitif: kapılı release.yml + üç adlı ci.yml temiz (continue-on-error: false, yorumdaki `if: always()`/continue-on-error/`|| true`, satır sonu yorumu sorun DEĞİL)"),
         ("workflow_bozuk", all(W(b, ci_ok) for b in yml_bozuk), True, "D2 kapı adımı yok/sonra/yorumda/yalnız adda/continue-on-error/if/|| true/exit 0/&/; true/| tee/set +e/always()/iş düzeyi/checks izni/GH_TOKEN yok/--pozitif-kontrol/başka repo/--bekle 0/sabit SHA/echo/AYRI iş/aynı blokta önce/yalnız env: KIRMIZI"),
         ("workflow_ci_kor_kapi_isi_silindi", bool(W(yml_ok, ci_ok[:ci_ok.index("  kor-kapi:")])), True, "D2 ci.yml kor-kapi işi silindi: KIRMIZI")]
    return v + [(f"workflow_ci_{ad}", bool(W(yml_ok, ci_ok.replace(*b))), True, f"D2 ci.yml üç iş adından biri bozuk ({ad}): KIRMIZI") for ad, b in ci_bozuk.items()]

def _vakalar(m):  # vaka kümesi, `m` (gerçek modülün `vars()`'ı ya da mutant ad alanı) üzerinde: [(ad, sonuç, beklenen, etiket)]; hepsinde sonuç == beklenen olmalı
    return [("karar_fixture_dogru", all(m["karar"](r)[0] == b for _, r, b in _fixtureler()), True, f"D2 karar(): {len(_fixtureler())} fixture'ın hepsi beklenen kararı verir")] + _workflow_vakalari(m) + _bekle_vakalari(m) + _main_vakalari(m)

def oz_test_vakalari():
    """kapilar.py altın kümesi için: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmalı."""
    mutantlar = [("conclusion_yok_say", 'r.get("conclusion") != "success"', "False"), ("status_yok_say", 'r.get("status") != "completed"', "False"), ("kayit_yok_yesil", "if yok or bitmedi or belirsiz:", "if bitmedi or belirsiz:"),
                 ("belirsiz_yesil", "if yok or bitmedi or belirsiz:", "if yok or bitmedi:"), ("belirsiz_kirmizi_sayilir", "(a, c) not in belirsiz and ", ""), ("yeniden_kos_gruplamasi_yok", '(r.get("name"), _calisma_id(r))', '(r.get("name"), id(r))'),
                 ("grup_anahtarinda_is_adi_yok", '(r.get("name"), _calisma_id(r))', '("", _calisma_id(r))'), ("calisma_id_sabit", """return m[1] if m else f"?{r.get('id')}\"""", 'return "1"'),
                 ("siralama_yok", 'return (t is None, t or "", r.get("id") or 0)', "return 0"), ("kuyruk_ilk_sayilir", "return (t is None,", "return (t is not None,"), ("id_yok_sayilir", 'r.get("id") or 0)', "0)"),
                 ("null_check_runs_cokuyor", "_son_denemeler(runs or [], isimler)", "_son_denemeler(runs, isimler)"), ("app_denetimi_yok", '(r.get("app") or {}).get("slug") == "github-actions"', "True"),
                 ("ad_on_ek", 'r.get("name") in isimler', 'any(str(r.get("name")).startswith(i) for i in isimler)')]
    mutantlar += [(f"{ad.replace('-', '_')}_gerekli_degil", "isimler=GEREKLI", f'isimler=tuple(i for i in GEREKLI if i != "{ad}")') for ad in GEREKLI]
    mutantlar += [("kod_haritasi_hep_0", '"KIRMIZI": 1, "OLCULEMEDI": 2}', '"KIRMIZI": 0, "OLCULEMEDI": 0}'), ("olculemedi_kodu_0", '"OLCULEMEDI": 2}', '"OLCULEMEDI": 0}'), ("main_hep_0", "return KOD[durum]", "return 0"),
                  ("main_bekle_varsayilan_kisa", "default=2400,", "default=0,"), ("main_repo_sha_kontrolu_yok", 'ap.error("--repo ve --sha gerekli")', "pass"), ("release_acilmaz_mesaji_yok", 'print("Release AÇILMAZ.")', "pass"),
                  ("oserror_yakalanmaz", "except (OSError, ValueError,", "except (ValueError,"), ("valueerror_yakalanmaz", "(OSError, ValueError, KeyError", "(OSError, KeyError"), ("typeerror_yakalanmaz", "KeyError, TypeError, AttributeError", "KeyError, AttributeError"),
                  ("timeout_yakalanmaz", "AttributeError, subprocess.TimeoutExpired)", "AttributeError)"), ("gh_oku_rc_yok_sayilir", "if p.returncode != 0:", "if False:"), ("timeout_gh_yok", "timeout=120)", "timeout=None)"),
                  ("bekle_sinir_esit", "if saat() >= bitis:", "if saat() > bitis:"), ("uyku_aralik_yok", "uyu(aralik_sn)", "uyu(0)"), ("bicim_hatasi_bekler", "except _Bicim as e:", "except ZeroDivisionError as e:"),
                  ("akis_bom_yok", '.lstrip("\\ufeff")', ""), ("akis_dizi_acilmaz", "d if isinstance(d, list) else [d]", "[d]"), ("akis_satir_satir", "return _akis(p.stdout)", "return [json.loads(s) for s in p.stdout.splitlines() if s.strip()]")]
    mutantlar += [("kapi_ayri_is_kabul", "if kapi[0] != yayin[0]:", "if False:"), ("kapi_sonra_kabul", "if not yayin or kapi > yayin:", "if not yayin:"), ("ayni_blokta_sira_yok", "_kosu(a).index(ne))", "0)"), ("komut_gercek_cagri_yok", "    if not m:\n        return", "    if False:\n        return"),
                  ("repo_sabit_yok", 'not re.search(r\'--repo[ =]+"?\\$\\{?GITHUB_REPOSITORY\\b\', a)', "False"), ("sha_sabit_yok", 'not re.search(r\'--sha[ =]+"?\\$\\{?GITHUB_SHA\\b\', a)', "False"),
                  ("pozitif_kontrol_yok", '"--pozitif-kontrol" in a)', "False)"), ("bekle_tabani_yok", "int(b[1]) < 600", "False"), ("gh_token_kontrolu_yok", '"GH_TOKEN" not in a', "False"),
                  ("atlatma_exit0_yok", r'("exit 0", r"exit\s+0")', r'("exit 0", r"exit\s+9999")'), ("atlatma_ampersand_yok", r"|(?<!&)&(?!&))", "|9)"), ("kosu_tum_adim", 'a[m.start():] if (m := re.search(r"(?m)^\\s*run:", a)) else ""', "a"),
                  ("yorumsuz_noop", r'return re.sub(r"(?m)(^|[ \t])#.*$", r"\1", yml)', "return yml"), ("ci_yorumsuz_degil", "    ci = _yorumsuz(ci_yml)\n", "    ci = ci_yml\n"), ("release_yorumsuz_degil", "    yml = _yorumsuz(release_yml)\n", "    yml = release_yml\n")]
    return _vakalar(vars(sys.modules[__name__])) + [(f"mutant_{ad}", _yakti(_mutant(e, y)), True, f"D2 mutant '{ad}' (üretim kodunda tek değişiklik) vaka kümesini KIRMIZI yakmalı") for ad, e, y in mutantlar]


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (üç işten biri kırmızı/eksik CI Release'i engeller, üçü de yeşil izin verir)"))
    return 1 if sorun else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
