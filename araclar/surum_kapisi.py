#!/usr/bin/env python3
"""surum_kapisi.py — v2.14.3 Y2: Release YALNIZ aynı commit'te `kapilar` (Linux) YEŞİLken açılır (v2.14.2: kırmızı CI ile Release açılmıştı).
`release.yml` bu betiği `gh release create`'ten ÖNCE çağırır: GitHub check-runs API'sinden o commit'in `kapilar` işini okur, bitmesini bekler.
Çıkış: 0 YEŞİL (Release açılabilir) · 1 KIRMIZI · 2 ÖLÇÜLEMEDİ (kayıt yok / süre doldu / API okunamadı) — 1 ve 2'de Release AÇILMAZ.
`--pozitif-kontrol`: karar fixture'ları + bozulmuş kopyalar + release.yml statik denetimi KIRMIZI yakmalı. Yalnız standart kütüphane (+ `gh`)."""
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

ISIM = "kapilar"  # ci.yml matrisinde Linux bacağının iş adı (dal korumasındaki zorunlu kontrol)
KOD = {"YESIL": 0, "KIRMIZI": 1, "OLCULEMEDI": 2}
CI_BACAK = re.compile(r"\{\s*os:\s*ubuntu[-\w.]*,\s*ad:\s*kapilar\s*\}")


def _calisma_id(r):
    m = re.search(r"/actions/runs/(\d+)", r.get("details_url") or "")
    return m[1] if m else f"?{r.get('id')}"


def karar(runs, isim=ISIM):
    """check-run listesi → (YESIL | KIRMIZI | BEKLE, neden). Aynı iş akışı koşusunun yeniden-koşusunda SONUNCU deneme sayılır."""
    benim = [r for r in runs if r.get("name") == isim and (r.get("app") or {}).get("slug") == "github-actions"]
    if not benim:
        return "BEKLE", f"'{isim}' kaydı yok (henüz başlamadı ya da hiç koşmadı)"
    son = {}
    for r in sorted(benim, key=lambda r: r.get("started_at") or ""):
        son[_calisma_id(r)] = r
    bekleyen = [i for i, r in son.items() if r.get("status") != "completed"]
    if bekleyen:
        return "BEKLE", f"{len(bekleyen)}/{len(son)} koşu bitmedi"
    kotu = [f"koşu {i}: {r.get('conclusion')}" for i, r in son.items() if r.get("conclusion") != "success"]
    if kotu:
        return "KIRMIZI", "; ".join(kotu)
    return "YESIL", f"'{isim}' {len(son)} koşu: success"


def _gh_oku(repo, sha):
    p = subprocess.run(["gh", "api", f"repos/{repo}/commits/{sha}/check-runs?per_page=100"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    if p.returncode != 0:
        raise OSError((p.stderr or p.stdout or "gh api başarısız").strip()[:160])
    return json.loads(p.stdout)["check_runs"]


def bekle(repo, sha, bekle_sn, aralik_sn, al=_gh_oku, uyu=time.sleep, saat=time.monotonic):
    """YESIL/KIRMIZI olunca hemen döner; süre dolarsa ya da API okunamazsa OLCULEMEDI. Dönüş: (durum, neden)."""
    bitis = saat() + bekle_sn
    while True:
        try:
            durum, neden = karar(al(repo, sha))
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as e:
            durum, neden = "BEKLE", f"API okunamadı: {type(e).__name__}: {e}"
        if durum != "BEKLE":
            return durum, neden
        if saat() >= bitis:
            return "OLCULEMEDI", f"süre doldu ({bekle_sn} sn): {neden}"
        uyu(aralik_sn)


def workflow_sorunlari(release_yml, ci_yml):
    """release.yml statik denetimi: kapı adımı VAR, `gh release create`'ten ÖNCE, atlatılamaz; token + izin; ci.yml'de Linux bacağı `kapilar` adlı."""
    adimlar = re.split(r"(?m)^ {6}- ", release_yml)[1:]
    kapi = [i for i, a in enumerate(adimlar) if "surum_kapisi.py" in a]
    yayin = [i for i, a in enumerate(adimlar) if "gh release create" in a]
    sorun = []
    if not kapi:
        sorun.append("release.yml'de surum_kapisi.py adımı yok (Release kırmızı CI ile açılabilir)")
    elif not yayin or kapi[0] > yayin[0]:
        sorun.append("surum_kapisi.py adımı `gh release create`'ten ÖNCE değil")
    else:
        a = adimlar[kapi[0]]
        for ad, kotu in (("continue-on-error", "continue-on-error" in a), ("|| true/echo/:", re.search(r"\|\|\s*(true|echo|:)", a) is not None),
                         ("GH_TOKEN yok", "GH_TOKEN" not in a), ("GITHUB_SHA yok", "GITHUB_SHA" not in a)):
            if kotu:
                sorun.append(f"kapı adımı atlatılabilir/eksik: {ad}")
    if not re.search(r"(?m)^\s+checks:\s*read\s*(#.*)?$", release_yml):
        sorun.append("release.yml permissions: checks: read yok (GITHUB_TOKEN check-runs'ı okuyamaz)")
    if not CI_BACAK.search(ci_yml):
        sorun.append("ci.yml'de Linux bacağı `ad: kapilar` değil (kapı iş adını bulamaz)")
    return sorun


# ---------- kör kapı öz-testi ----------
def _k(ad="kapilar", status="completed", conclusion="success", run="1", t="2026-12-08T10:00:00Z", app="github-actions", job="9"):
    return {"name": ad, "status": status, "conclusion": conclusion, "app": {"slug": app}, "started_at": t,
            "details_url": f"https://github.com/o/r/actions/runs/{run}/job/{job}"}


def _fixtureler():
    """(ad, check-run listesi, beklenen karar)."""
    bitmedi = {"status": "in_progress", "conclusion": None}
    f = [("yesil", [_k()], "YESIL"), ("kirmizi", [_k(conclusion="failure")], "KIRMIZI"), ("devam", [_k(**bitmedi)], "BEKLE"),
         ("kuyrukta", [_k(status="queued", conclusion=None)], "BEKLE"), ("kayit-yok", [], "BEKLE"),
         ("windows-kirmizi-linux-yesil", [_k(ad="kapilar-windows", conclusion="failure", t="2026-12-08T11:00:00Z"), _k()], "YESIL"),
         ("yeniden-kos-yesil", [_k(conclusion="failure", job="1"), _k(t="2026-12-08T10:30:00Z", job="2")], "YESIL"),
         ("iki-kosu-biri-kirmizi", [_k(), _k(run="2", conclusion="failure")], "KIRMIZI"),
         ("iki-kosu-biri-devam", [_k(), _k(run="2", **bitmedi)], "BEKLE"),
         ("yabanci-app-kirmizi", [_k(app="baska-ci", conclusion="failure", t="2026-12-08T11:00:00Z"), _k()], "YESIL"),
         ("yalniz-yabanci-app", [_k(app="baska-ci")], "BEKLE")]
    return f + [(f"sonuc-{s}", [_k(conclusion=s)], "KIRMIZI") for s in ("cancelled", "timed_out", "skipped", "neutral")]


def _karar_mutanti(eski, yeni):
    """karar() kaynağında `eski` TAM BİR kez geçmeli (kör mutant olmasın); bozulmuş kopya döner."""
    kaynak = inspect.getsource(karar)
    if kaynak.count(eski) != 1:
        raise ValueError(f"mutant noktası karar() içinde bulunamadı ya da tekil değil: {eski!r}")
    ns = {"re": re, "_calisma_id": _calisma_id, "ISIM": ISIM}
    exec(compile(kaynak.replace(eski, yeni), "<mutant>", "exec"), ns)  # noqa: S102 (kendi kaynağımız, yalnız öz-test)
    return ns["karar"]


def _yakti(fn):
    return any(fn(runs)[0] != beklenen for _, runs, beklenen in _fixtureler())


def _bekle_vakalari():
    s = {"n": 0}
    def sirali(*durumlar):
        def al(repo, sha):
            s["n"] += 1
            return durumlar[min(s["n"] - 1, len(durumlar) - 1)]
        return al
    sinyal = lambda **ek: [_k(**ek)]  # noqa: E731
    gitti = lambda sn: None  # noqa: E731
    saat = iter(range(0, 10000, 30)).__next__
    a = bekle("o/r", "x", 600, 20, sirali(sinyal(status="queued", conclusion=None), sinyal(status="in_progress", conclusion=None), sinyal()), gitti, saat)
    s["n"] = 0
    b = bekle("o/r", "x", 90, 20, sirali([]), gitti, iter(range(0, 10000, 30)).__next__)
    s["n"] = 0
    c = bekle("o/r", "x", 600, 20, sirali(sinyal(conclusion="failure"), sinyal()), gitti, iter(range(0, 10000, 30)).__next__)
    return [("bekle_sonunda_yesil", a[0] == "YESIL", True, "bekleme: kuyruk → devam → success = YESIL"),
            ("bekle_zaman_asimi", b[0] == "OLCULEMEDI", True, "kayıt hiç gelmezse süre dolunca OLCULEMEDI (Release açılmaz)"),
            ("bekle_kirmizi_hemen", c[0] == "KIRMIZI" and s["n"] == 1, True, "ilk bitmiş failure'da beklemeden KIRMIZI")]


def oz_test_vakalari():
    """kapilar.py altın kümesi için: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmalı."""
    ci_ok = "          - { os: ubuntu-24.04, ad: kapilar }  # x\n          - { os: windows-latest, ad: kapilar-windows }\n"
    yml_ok = ("permissions:\n  contents: write\n  checks: read\njobs:\n  surum:\n    steps:\n      - uses: actions/checkout@v7\n"
              "      - name: kapi\n        env:\n          GH_TOKEN: ${{ github.token }}\n        run: python3 -B araclar/surum_kapisi.py --repo x --sha \"$GITHUB_SHA\"\n"
              "      - name: yayin\n        run: gh release create \"$GITHUB_REF_NAME\"\n")
    kapi_adim = yml_ok[yml_ok.index("      - name: kapi"):yml_ok.index("      - name: yayin")]
    yml_bozuk = [yml_ok.replace(kapi_adim, ""), yml_ok.replace(kapi_adim, "") + kapi_adim,
                 yml_ok.replace("        env:\n", "        continue-on-error: true\n        env:\n", 1),
                 yml_ok.replace('"$GITHUB_SHA"', '"$GITHUB_SHA" || true'), yml_ok.replace("  checks: read\n", ""), yml_ok.replace("          GH_TOKEN: ${{ github.token }}\n", "")]
    mutantlar = [("conclusion_yok_say", 'r.get("conclusion") != "success"', "False"), ("status_yok_say", 'r.get("status") != "completed"', "False"),
                 ("yeniden_kos_gruplamasi_yok", "son[_calisma_id(r)] = r", "son[id(r)] = r"),
                 ("app_denetimi_yok", '(r.get("app") or {}).get("slug") == "github-actions"', "True"),
                 ("ad_on_ek", 'r.get("name") == isim', 'str(r.get("name")).startswith(isim)')]
    v = [("karar_fixture_dogru", _yakti(karar), False, "D2 karar(): 15 fixture'ın hepsi beklenen kararı verir")]
    v += [(f"karar_mutant_{ad}", _yakti(_karar_mutanti(e, y)), True, f"D2 mutant '{ad}' fixture kümesini KIRMIZI yakmalı") for ad, e, y in mutantlar]
    v += [("workflow_temiz", bool(workflow_sorunlari(yml_ok, ci_ok)), False, "D2 yanlış-pozitif: kapılı release.yml temiz"),
          ("workflow_bozuk", all(workflow_sorunlari(b, ci_ok) for b in yml_bozuk) and bool(workflow_sorunlari(yml_ok, ci_ok.replace("ad: kapilar }", "ad: x }", 1))), True,
           "D2 kapı adımı yok/sonra/continue-on-error/|| true/checks izni/GH_TOKEN yok + ci.yml bacak adı: KIRMIZI")]
    return v + _bekle_vakalari()


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (kırmızı CI Release'i engeller, yeşil izin verir)"))
    return 1 if sorun else 0


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="surum_kapisi.py", allow_abbrev=False, description="Release kapısı: aynı commit'te kapilar (Linux) yeşil mi")
    ap.add_argument("--repo", help="owner/ad")
    ap.add_argument("--sha", help="commit SHA")
    ap.add_argument("--bekle", type=int, default=2400, help="en çok bekleme (sn), varsayılan 2400")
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
