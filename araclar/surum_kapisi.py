#!/usr/bin/env python3
"""surum_kapisi.py — Release YALNIZ aynı commit'te ÜÇ iş de YEŞİLken açılır: `kapilar` (Linux) + `kapilar-windows` + `kor-kapi`
(v2.14.3 Y2: yalnız Linux — v2.14.2'de kırmızı CI ile Release açılmıştı; v2.16.0 Y10: Windows bacağı ve kor-kapi de bekleniyor).
`release.yml` bu betiği `gh release create`'ten ÖNCE çağırır: GitHub check-runs API'sinden o commit'in üç işini okur, hepsinin bitmesini bekler.
Çıkış: 0 YEŞİL (Release açılabilir) · 1 KIRMIZI (üçünden biri success değil) · 2 ÖLÇÜLEMEDİ (kayıt yok / süre doldu / API okunamadı) — 1 ve 2'de Release AÇILMAZ.
v2.16.0 hakemlik (R3-12/13): statik denetim YORUMSUZ metinde ve YAPIDAN (gate adımı `run:` içinde; if/continue-on-error/`|| true`/`; true`/`| tee`/`set +e`/`exit 0`/always() yakalanır); sıra (started_at yok = en yeni, sonra id),
aynı sırada farklı sonuç = BELİRSİZ → BEKLE (KIRMIZI değil), check_runs null/`gh` yok/bozuk kayıt çökmez (gh yok → hemen OLCULEMEDI); `gh api --paginate` (gerçek gh/API davranışı ÖLÇÜLEMEDİ: bu oturumda ağ yok, yalnız sahte subprocess).
`--pozitif-kontrol`: karar fixture'ları + bozulmuş kopyalar + release.yml / ci.yml statik denetimi KIRMIZI yakmalı. Yalnız standart kütüphane (+ `gh`)."""
import inspect
import json
import re
import subprocess
import sys
import time
from pathlib import Path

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
    """(son, belirsiz): GitHub Actions'ın gerekli işlere ait kayıtları {(iş adı, iş akışı koşusu): kayıt}; aynı anahtarda (yeniden-koşu) en yeni deneme kalır.
    belirsiz = en yeni iki deneme AYNI sırada (started_at + id) ama durumu/sonucu farklı olan anahtarlar: hangisinin son olduğu bilinemez."""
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
    """check-run listesi → (YESIL | KIRMIZI | BEKLE, neden). Üç gerekli iş (Linux + Windows + kor-kapi) AYRI AYRI aranır; üçü de bulunup success bitmeden YESIL yok.
    Bitmiş ama success olmayan (failure/cancelled/timed_out/skipped/neutral) = KIRMIZI, diğer işleri beklemeden; kayıt yok ya da bitmedi = BEKLE."""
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


def _gh_oku(repo, sha):
    """check-runs, TÜM sayfalar (`--paginate --jq '.check_runs[]'` = satır başına bir kayıt; 100'den fazla kayıtta gerekli iş 2. sayfada kalmasın). gh yoksa FileNotFoundError."""
    p = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/commits/{sha}/check-runs?per_page=100", "--jq", ".check_runs[]"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    if p.returncode != 0:
        raise OSError((p.stderr or p.stdout or "gh api başarısız").strip()[:160])
    return [json.loads(satir) for satir in p.stdout.splitlines() if satir.strip()]


def bekle(repo, sha, bekle_sn, aralik_sn, al=_gh_oku, uyu=time.sleep, saat=time.monotonic):
    """YESIL/KIRMIZI olunca hemen döner; süre dolarsa ya da API okunamazsa OLCULEMEDI; `gh` hiç yoksa beklemeden OLCULEMEDI (2400 sn boşa beklenmez). Dönüş: (durum, neden)."""
    bitis = saat() + bekle_sn
    while True:
        try:
            durum, neden = karar(al(repo, sha))
        except FileNotFoundError as e:
            return "OLCULEMEDI", f"gh çalıştırılamadı (kurulu değil / PATH'te yok): {e}"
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
    """Adım/iş metninde çıkış kodunu yutan ya da adımı koşulsuz atlayan kalıplar: continue-on-error (false hariç), herhangi bir `if:` (kapı adımı koşulsuz olmalı), `set +e`, `exit 0`,
    komuttan SONRA `||` `;` `|` `&` (|| true / ; true / | tee / arka plan). `cikis_komutu` = kapı komutunun adı (surum_kapisi.py / kapilar.py)."""
    kalip = [("continue-on-error", r"continue-on-error:\s*(?!false\b)\S"), ("if: koşulu", r"(?m)^\s*if:"), ("set +e", r"set\s+\+e"), ("exit 0", r"exit\s+0")]
    kalip += [("|| / ; / | / & ile çıkış kodu yutulur", re.escape(cikis_komutu) + r"[\s\S]*?(?:\|\||;|(?<!\|)\|(?!\|)|(?<!&)&(?!&))")] if cikis_komutu else []
    return [ad for ad, rx in kalip if re.search(rx, metin)]


def _ci_sorunlari(ci_yml):
    """ci.yml'de kapının beklediği üç iş adı yerinde mi (YORUMSUZ metinde; yorum satırındaki bacak/ad sayılmaz); biri silinir/yorumlanırsa sessiz kalınmaz.
    ci.yml'de ayrıca: continue-on-error, `if: false`, kapilar.py komutunda `|| true` / `; true` / `| tee` (job başarısız ama Release kapısı yeşil görür)."""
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


def _kapi_adimi_sorunlari(adimlar):
    """Gate adımı (`run:` içinde surum_kapisi.py) VAR, `gh release create`'ten ÖNCE, atlatılamaz, token + SHA taşır."""
    kosu = lambda a: a[m.start():] if (m := re.search(r"(?m)^\s*run:", a)) else ""  # noqa: E731 — adımın `run:` anahtarından sonrası
    kapi = [i for i, a in enumerate(adimlar) if "surum_kapisi.py" in kosu(a)]
    yayin = [i for i, a in enumerate(adimlar) if "gh release create" in kosu(a)]
    if not kapi:
        return ["release.yml'de surum_kapisi.py adımı yok (Release kırmızı CI ile açılabilir)"]
    if not yayin or kapi[0] > yayin[0]:
        return ["surum_kapisi.py adımı `gh release create`'ten ÖNCE değil"]
    a = adimlar[kapi[0]]
    return [f"kapı adımı atlatılabilir/eksik: {ad}" for ad in _atlatma(a, "surum_kapisi.py")] + [
        f"kapı adımı atlatılabilir/eksik: {ad}" for ad, kotu in (("GH_TOKEN yok", "GH_TOKEN" not in a), ("GITHUB_SHA yok", "GITHUB_SHA" not in a)) if kotu]


def workflow_sorunlari(release_yml, ci_yml):
    """release.yml statik denetimi (YORUMSUZ metinde): kapı adımı VAR (`run:` içinde surum_kapisi.py; yalnız ad/yorumda anılan sayılmaz), `gh release create`'ten ÖNCE, atlatılamaz
    (if/continue-on-error/|| true/; true/| tee/set +e/exit 0, iş düzeyinde de); sonraki adımda always()/failure()/cancelled(); token + izin; ci.yml'de üç iş adı yerinde."""
    yml = _yorumsuz(release_yml)
    sorun = _kapi_adimi_sorunlari(re.split(r"(?m)^ {6}- ", yml)[1:])
    sorun += [f"release.yml iş düzeyi atlatma: {ad}" for ad in _atlatma(re.split(r"(?m)^ {4}steps:", yml)[0]) if ad in ("continue-on-error", "if: koşulu")]
    sorun += ["release.yml'de adım always()/failure()/cancelled() koşuluyla kapıdan bağımsız koşar (Release kırmızıda açılır)"] if re.search(r"(?m)^\s*if:[^\n]*(?:always|failure|cancelled)\s*\(", yml) else []
    if not re.search(r"(?m)^\s+checks:\s*read\s*$", yml):
        sorun.append("release.yml permissions: checks: read yok (GITHUB_TOKEN check-runs'ı okuyamaz)")
    return sorun + _ci_sorunlari(ci_yml)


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
          ("belirsiz-yaninda-baska-kirmizi", _uclu({"kor-kapi": KIRMIZI_EZ}, yok=(w,)) + [_k(ad=w, job="1", **KIRMIZI_EZ), _k(ad=w, job="2")], "KIRMIZI")]
    for ad in GEREKLI:  # her gerekli iş için ayrı: kırmızı / devam / kayıt yok / yeniden-koşu yeşil / her başarısız sonuç türü
        f += [(f"{ad}-kirmizi", _uclu({ad: KIRMIZI_EZ}), "KIRMIZI"), (f"{ad}-devam", _uclu({ad: DEVAM}), "BEKLE"), (f"{ad}-kaydi-yok", _uclu(yok=(ad,)), "BEKLE"),
              (f"{ad}-yeniden-kos-yesil", _yeniden_kos(ad, KIRMIZI_EZ, {}), "YESIL")]
        f += [(f"{ad}-sonuc-{s}", _uclu({ad: {"conclusion": s}}), "KIRMIZI") for s in ("cancelled", "timed_out", "skipped", "neutral")]
    return f


def _karar_mutanti(eski, yeni):
    """karar() ve yardımcıları _sira/_son_denemeler kaynağında `eski` TAM BİR kez geçmeli (kör mutant olmasın); bozulmuş karar() döner."""
    kaynak = "\n".join(inspect.getsource(f) for f in (_sira, _son_denemeler, karar))
    if kaynak.count(eski) != 1:
        raise ValueError(f"mutant noktası karar()/_son_denemeler içinde bulunamadı ya da tekil değil: {eski!r}")
    ns = {"_calisma_id": _calisma_id, "_bekle_nedeni": _bekle_nedeni, "GEREKLI": GEREKLI}
    exec(compile(kaynak.replace(eski, yeni), "<mutant>", "exec"), ns)  # noqa: S102 (kendi kaynağımız, yalnız öz-test)
    return ns["karar"]


def _yakti(fn):
    def donus(runs):
        try:
            return fn(runs)[0]
        except (TypeError, AttributeError):  # çökme = beklenen karar değil (mutant yakalanır)
            return "COKTU"
    return any(donus(runs) != beklenen for _, runs, beklenen in _fixtureler())


def _bekle(sn, aralik, *durumlar):
    """bekle()'yi sahte API (çağrı başına sıradaki liste, sonuncusu kalır) + sahte saat (çağrı başına 30 sn) ile koşar; (durum, API çağrı sayısı)."""
    s = {"n": 0}

    def al(repo, sha):
        s["n"] += 1
        sonuc = durumlar[min(s["n"] - 1, len(durumlar) - 1)]
        if isinstance(sonuc, BaseException):
            raise sonuc
        return sonuc
    d, _ = bekle("o/r", "x", sn, aralik, al, lambda sn_: None, iter(range(0, 10000, 30)).__next__)
    return d, s["n"]


def _gh_vakalari():
    """_gh_oku: sahte subprocess.run ile `--paginate --jq '.check_runs[]'` komutu + satır başına bir JSON kaydı ayrıştırması (gerçek gh/API davranışı ÖLÇÜLEMEDİ: ağ yok)."""
    cagri = []

    def sahte(cmd, **kw):
        cagri.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(_k()) + "\n\n" + json.dumps(_k(ad="kor-kapi")) + "\n", stderr="")
    eski, subprocess.run = subprocess.run, sahte
    try:
        r = _gh_oku("o/r", "x")
    finally:
        subprocess.run = eski
    return [("gh_oku_sayfalama", bool(cagri) and "--paginate" in cagri[0] and ".check_runs[]" in cagri[0], True, "gh api --paginate + --jq '.check_runs[]' (100'den fazla kayıtta 2. sayfa okunur)"),
            ("gh_oku_satir_basina_kayit", [x["name"] for x in r] == ["kapilar", "kor-kapi"], True, "gh çıktısı satır başına bir JSON kaydı: ikisi de okunur (boş satır atlanır)")]


def _bekle_vakalari():
    kuyruk = {"status": "queued", "conclusion": None}
    a = _bekle(600, 20, _uclu({"kapilar": kuyruk}), _uclu({"kapilar": DEVAM}), _uclu())
    b = _bekle(90, 20, [])
    c = _bekle(600, 20, _uclu({"kapilar": KIRMIZI_EZ}), _uclu())
    d = _bekle(600, 20, _uclu({"kapilar-windows": DEVAM}), _uclu())
    e = _bekle(90, 20, _uclu(yok=("kapilar-windows",)))
    f = _bekle(600, 20, _uclu({"kapilar-windows": KIRMIZI_EZ}), _uclu())
    g = _bekle(90, 20, _uclu(yok=("kor-kapi",)))
    h, i, j = _bekle(2400, 20, FileNotFoundError("gh")), _bekle(90, 20, None), _bekle(90, 20, [1])
    return _gh_vakalari() + [
            ("bekle_gh_yok_hemen_olculemedi", h == ("OLCULEMEDI", 1), True, "gh kurulu değilse beklemeden OLCULEMEDI (2400 sn boşa beklenmez; YESIL DEĞİL)"),
            ("bekle_check_runs_null", i[0] == "OLCULEMEDI" and i[1] > 1, True, "API check_runs=null: çökmez, BEKLE → süre dolunca OLCULEMEDI"),
            ("bekle_bozuk_kayit_tipi", j[0] == "OLCULEMEDI", True, "API kayıt dict değil: çökmez (AttributeError yakalanır), OLCULEMEDI"),
            ("bekle_sonunda_yesil", a[0] == "YESIL", True, "bekleme: kuyruk → devam → success = YESIL"),
            ("bekle_zaman_asimi", b[0] == "OLCULEMEDI", True, "kayıt hiç gelmezse süre dolunca OLCULEMEDI (Release açılmaz)"),
            ("bekle_kirmizi_hemen", c[0] == "KIRMIZI" and c[1] == 1, True, "ilk bitmiş failure'da beklemeden KIRMIZI"),
            ("bekle_windows_bitene_kadar", d == ("YESIL", 2), True, "Windows devam ederken BEKLE, success olunca YESIL (Linux + kor-kapi yeşil olsa da)"),
            ("bekle_windows_kaydi_yok_olculemedi", e[0] == "OLCULEMEDI", True, "Windows kaydı hiç gelmezse süre dolunca OLCULEMEDI, YESIL DEĞİL"),
            ("bekle_windows_kirmizi_hemen", f == ("KIRMIZI", 1), True, "Linux + kor-kapi yeşil, Windows failure: beklemeden KIRMIZI"),
            ("bekle_kor_kapi_kaydi_yok_olculemedi", g[0] == "OLCULEMEDI", True, "kor-kapi kaydı hiç gelmezse süre dolunca OLCULEMEDI, YESIL DEĞİL")]


def _workflow_vakalari():
    ci_ok = ("jobs:\n  kapilar:\n    name: ${{ matrix.ad }}\n    strategy:\n      matrix:\n        include:\n"
             "          - { os: ubuntu-24.04, ad: kapilar }  # x\n          - { os: windows-latest, ad: kapilar-windows }  # y\n"
             "  kor-kapi:\n    name: kor-kapi\n    runs-on: ubuntu-24.04\n    steps:\n      - run: python -B araclar/kapilar.py --pozitif-kontrol\n")
    yml_ok = ("permissions:\n  contents: write\n  checks: read\njobs:\n  surum:\n    steps:\n      - uses: actions/checkout@v7\n"
              "      - name: kapi\n        env:\n          GH_TOKEN: ${{ github.token }}\n        run: python3 -B araclar/surum_kapisi.py --repo x --sha \"$GITHUB_SHA\"\n"
              "      - name: yayin\n        run: gh release create \"$GITHUB_REF_NAME\"\n")
    kapi_adim = yml_ok[yml_ok.index("      - name: kapi"):yml_ok.index("      - name: yayin")]
    yml_bozuk = [yml_ok.replace(kapi_adim, ""), yml_ok.replace(kapi_adim, "") + kapi_adim,
                 yml_ok.replace("        env:\n", "        continue-on-error: true\n        env:\n", 1),
                 yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA" || true'), yml_ok.replace("  checks: read\n", ""), yml_ok.replace("          GH_TOKEN: ${{ github.token }}\n", ""),
                 yml_ok.replace("        env:\n", "        if: ${{ false }}\n        env:\n", 1), yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA" || exit 0'), yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA"; true'),
                 yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA" | tee kapi.log'), yml_ok.replace("run: python3", "run: set +e; python3"), re.sub(r"(?m)^", "# ", kapi_adim).join(yml_ok.split(kapi_adim)),
                 yml_ok.replace(kapi_adim, "      - name: kapi surum_kapisi.py\n        run: echo ok\n"), yml_ok.replace("      - name: yayin\n", "      - name: yayin\n        if: always()\n"),
                 yml_ok.replace("  surum:\n", "  surum:\n    continue-on-error: true\n"), yml_ok.replace("  surum:\n", "  surum:\n    if: ${{ false }}\n")]
    yml_temiz = [yml_ok.replace("        env:\n", "        continue-on-error: false\n        env:\n", 1), yml_ok.replace("permissions:", "# if: always()  # yorum\npermissions:")]  # yanlış-pozitif yok
    ci_bozuk = {"linux_adi_degisti": ci_ok.replace("ad: kapilar }", "ad: x }", 1), "windows_adi_degisti": ci_ok.replace("ad: kapilar-windows }", "ad: x }", 1),
                "windows_adi_yalniz_yorumda": ci_ok.replace("ad: kapilar-windows }  # y", "ad: x }  # kapilar-windows"),
                "windows_bacagi_silindi": ci_ok.replace("          - { os: windows-latest, ad: kapilar-windows }  # y\n", ""),
                "kor_kapi_adi_degisti": ci_ok.replace("    name: kor-kapi\n", "    name: x\n"),
                "kor_kapi_adi_yalniz_yorumda": ci_ok.replace("    name: kor-kapi\n", "    name: x  # name: kor-kapi\n"),
                "kor_kapi_isi_silindi": ci_ok[:ci_ok.index("  kor-kapi:")],
                "matris_ad_ifadesi_degisti": ci_ok.replace("${{ matrix.ad }}", "kapilar"),
                "linux_bacagi_yorumda": ci_ok.replace("          - { os: ubuntu-24.04, ad: kapilar }", "          # - { os: ubuntu-24.04, ad: kapilar }"),
                "windows_bacagi_yorumda": ci_ok.replace("          - { os: windows-latest, ad: kapilar-windows }", "          # - { os: windows-latest, ad: kapilar-windows }"),
                "kapilar_isi_if_false": ci_ok.replace("  kapilar:\n", "  kapilar:\n    if: false\n", 1), "kor_kapi_continue_on_error": ci_ok.replace("    runs-on: ubuntu-24.04\n", "    runs-on: ubuntu-24.04\n    continue-on-error: true\n"),
                "komut_or_true": ci_ok.replace("--pozitif-kontrol\n", "--pozitif-kontrol || true\n"), "komut_noktalivirgul_true": ci_ok.replace("--pozitif-kontrol\n", "--pozitif-kontrol; true\n"),
                "komut_pipe": ci_ok.replace("--pozitif-kontrol\n", "--pozitif-kontrol | tee k.log\n")}
    v = [("workflow_temiz", bool(workflow_sorunlari(yml_ok, ci_ok)) or any(workflow_sorunlari(y, ci_ok) for y in yml_temiz), False, "D2 yanlış-pozitif: kapılı release.yml + üç adlı ci.yml temiz (continue-on-error: false ve yorumdaki `if: always()` sorun DEĞİL)"),
         ("workflow_bozuk", all(workflow_sorunlari(b, ci_ok) for b in yml_bozuk), True, "D2 kapı adımı yok/sonra/yorumda/yalnız adda/continue-on-error/if/|| true/exit 0/; true/| tee/set +e/always()/iş düzeyi/checks izni/GH_TOKEN yok: KIRMIZI")]
    return v + [(f"workflow_ci_{ad}", bool(workflow_sorunlari(yml_ok, b)), True, f"D2 ci.yml üç iş adından biri bozuk ({ad}): KIRMIZI") for ad, b in ci_bozuk.items()]


def oz_test_vakalari():
    """kapilar.py altın kümesi için: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmalı."""
    def cikar(ad):
        return "isimler=GEREKLI", f'isimler=tuple(i for i in GEREKLI if i != "{ad}")'
    mutantlar = [("conclusion_yok_say", 'r.get("conclusion") != "success"', "False"), ("status_yok_say", 'r.get("status") != "completed"', "False"),
                 ("kayit_yok_yesil", "if yok or bitmedi or belirsiz:", "if bitmedi or belirsiz:"), ("belirsiz_yesil", "if yok or bitmedi or belirsiz:", "if yok or bitmedi:"),
                 ("belirsiz_kirmizi_sayilir", "(a, c) not in belirsiz and ", ""),
                 ("yeniden_kos_gruplamasi_yok", '(r.get("name"), _calisma_id(r))', '(r.get("name"), id(r))'),
                 ("grup_anahtarinda_is_adi_yok", '(r.get("name"), _calisma_id(r))', '("", _calisma_id(r))'),
                 ("siralama_yok", 'return (t is None, t or "", r.get("id") or 0)', "return 0"), ("kuyruk_ilk_sayilir", "return (t is None,", "return (t is not None,"),
                 ("id_yok_sayilir", 'r.get("id") or 0)', "0)"), ("null_check_runs_cokuyor", "_son_denemeler(runs or [], isimler)", "_son_denemeler(runs, isimler)"),
                 ("app_denetimi_yok", '(r.get("app") or {}).get("slug") == "github-actions"', "True"),
                 ("ad_on_ek", 'r.get("name") in isimler', 'any(str(r.get("name")).startswith(i) for i in isimler)')]
    mutantlar += [(f"{ad.replace('-', '_')}_gerekli_degil", *cikar(ad)) for ad in GEREKLI]
    v = [("karar_fixture_dogru", _yakti(karar), False, f"D2 karar(): {len(_fixtureler())} fixture'ın hepsi beklenen kararı verir")]
    v += [(f"karar_mutant_{ad}", _yakti(_karar_mutanti(e, y)), True, f"D2 mutant '{ad}' fixture kümesini KIRMIZI yakmalı") for ad, e, y in mutantlar]
    return v + _workflow_vakalari() + _bekle_vakalari()


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (üç işten biri kırmızı/eksik CI Release'i engeller, üçü de yeşil izin verir)"))
    return 1 if sorun else 0


def main(argv):
    import argparse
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
    durum, neden = bekle(a.repo, a.sha, a.bekle, a.aralik)
    print(f"surum kapısı: {durum} — {neden}")
    if durum != "YESIL":
        print("Release AÇILMAZ.")
    return KOD[durum]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
