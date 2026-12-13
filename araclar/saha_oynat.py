#!/usr/bin/env python3
"""saha_oynat.py — O1 SAHA YENIDEN OYNATMA kapisi (v2.14.2, anayasa §9: iki kez isiran sinif -> CI'da mekanik kapi).

Neden: v2.14.1'de DUR (engel sayfasi) kurali hep DUZELTMENIN KENDI tarifinden yazilan testle olculdu; ayni sinif iki kez isirdi
(`.js?ver=` 12-07, `/wp-json/` 12-08; ikincisi 12-07 saha gunlugunde 9. istek olarak DURUYORDU). Bu kapi iki GERCEK saha kosusunun
anonim derlemini (testler/saha/derlem.tsv) yerel bir sunucudan, skill'in GONDERILEN orneginin KENDISIYLE (pasif-denetim.md ornek akisi, bash)
yeniden oynatir:
  - saha derlemi: yanlis DUR 0 (iki kosu, 23 + 23 istek tamam);
  - engel fixture'lari (Imunify, cf-chl/challenge-platform/just a moment, cf-mitigated, 403/429/503, ardisik 2 baglanti dusmesi): DUR 1 ve DUR'dan sonra 0 istek;
  - (d) karari (ana tur / boyut) akisin bastigi kind/type/bytes satirlarindan Python'da verilir (skill'de bu karar MODELIN; kural metni pasif-denetim.md §4 (d));
  - v2.16.0 Y12: fam() ailesi (x-javascript/ecmascript, +xml, +json) karisik sunulunca DUR 0, aile degisimi DUR 1 (saha_fixture OLUMLU/ENGEL); her yeni kol silinirse KIRMIZI (m11-m13 + saha_tur.fam_mutant_vakalari: 9);
  - Y3 (istek listesi plan.txt'ye koşudan ONCE yazilir, sira degismez) ve Y4 (log.tsv satiri ISTEKTEN ONCE, hedef sutunu dolu) sunucu tarafindan istek ANINDA denetlenir.
SINIR: derlem tek siteden iki kosudur; sentetik engel fixture'lari skill'in kendi isaret listesinden kurulur (o kisim 'kendi tarifinden test' riskini tasir).
Kullanim (depo kokunde):
  python -B araclar/saha_oynat.py                       depoyu oynatir (0 PASS, 1 FAIL, 2 olculemedi)
  python -B araclar/saha_oynat.py --ref v2.14.1         ayni oynatma, akis git etiketinden (P0: eski akis KIRMIZI olmali)
  python -B araclar/saha_oynat.py --pozitif-kontrol     kor kapi oz-testi (bozuk akis mutantlari KIRMIZI yakmali)
Yalniz standart kutuphane; yalniz 127.0.0.1'e baglanir; gecici dosyalar _calisma/ altinda, bitince silinir.
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

for _s in (sys.stdout, sys.stderr):  # Windows konsolu cp1254 olabilir (bkz. CLAUDE.md)
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saha_fixture import ENGEL, OLUMLU, Sunucu, derlem_oku, satir  # noqa: E402,F401
from saha_tur import KOL_CIPA, fam_mutant_vakalari, req_blogu as _req_blogu, tur_sorunlari  # noqa: E402
from calisma_yeri import dizin_ac  # noqa: E402
REPO = Path(__file__).resolve().parent.parent
PASIF_EN = "skills/gedik/references/pasif-denetim.md"
PASIF_TR = "skills/gedik-tr/references/pasif-denetim.md"
AKTIF_EN = "skills/gedik/references/aktif-denetim.md"
BLOK_BASI = "# 1 req/s, keep a counter"
YANIT_SATIRI = re.compile(r"^--- request (\d+) (\S+) HTTP (\d+) bytes=(\d+) kind=(\S+) type=(\S*)(?: fam=(\S+))?", re.M)
DUR_SATIRI = re.compile(r"^challenge page: (.*), run stopped \(request (\d+), ", re.M)


# ---------- akis cikarma ve yama ----------
def akis_cikar(metin):
    m = re.findall(r"```bash\n(" + re.escape(BLOK_BASI) + r".*?)\n```", metin, re.S)
    if len(m) != 1:
        raise ValueError(f"pasif ornek akis blogu {len(m)} kez bulundu (1 olmali)")
    return m[0]


def _tirnak(y):
    return "'" + y.replace("'", "'\\''") + "'"


def yama(akis, port, yollar):
    """Gonderilen akisi yerel sunucuya yoneltir: ORNEK.ALAN -> 127.0.0.1:PORT, istek listesi -> derlem, sleep 1 -> sleep 0 (yalniz bekleme)."""
    if akis.count("https://ORNEK.ALAN") != 1:
        raise ValueError("akista 'https://ORNEK.ALAN' tam 1 kez olmali")
    a = akis.replace("https://ORNEK.ALAN", f"http://127.0.0.1:{port}")
    liste = " ".join(_tirnak(y) for y in yollar)
    m = re.search(r"^printf '%s\\n' [^\n]*? > \"\$T/plan\.txt\"", a, re.M)
    if m:
        a = a[:m.start()] + "printf '%s\\n' " + liste + ' > "$T/plan.txt"' + a[m.end():]
    else:
        m = re.search(r"^for yol in [^\n]*; do$", a, re.M)
        if not m:
            raise ValueError("akista istek listesi satiri (plan.txt printf ya da for yol in) bulunamadi")
        a = a[:m.start()] + f"for yol in {liste}; do" + a[m.end():]
    if "sleep 1" not in a:
        raise ValueError("akista 'sleep 1' yok")
    return a.replace("sleep 1", "sleep 0")


def bash_bul():
    e = os.environ.get("GEDIK_BASH")
    if e and Path(e).exists():
        return e
    if os.name == "nt":  # System32\bash.exe WSL baslaticisi olabilir: once Git for Windows'un bash'i
        g = shutil.which("git")
        if g:
            p = Path(g).resolve()
            for ust in list(p.parents)[:3]:
                for alt in (ust / "bin" / "bash.exe", ust / "usr" / "bin" / "bash.exe"):
                    if alt.exists():
                        return str(alt)
    return shutil.which("bash")


# ---------- koşu ----------
def _okuma(yol):
    try:
        return Path(yol).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


def kos(akis, satirlar, bash, zaman=180):
    """Akisi yerel sunucuya karsi calistirir. Donus: dict(cikti, istek, ihlal, log, plan, rc). Tum gecici dosyalar _calisma/saha-*/ altindadir, sonunda silinir."""
    kok = dizin_ac("saha-", REPO)
    ihlal = []

    def izle(i, yol):  # Y3/Y4: istek varirken plan.txt VAR ve log.tsv satiri (hedef dolu) ZATEN yazilmis olmali
        d = sorted((kok / "_calisma").glob("gedik-*"))
        plan, log = (_okuma(d[0] / "plan.txt"), _okuma(d[0] / "log.tsv")) if d else ([], [])
        if i == 0 and not plan:
            ihlal.append("plan.txt ilk istekten ÖNCE yazılmamış")
        if len(log) < i + 1:
            ihlal.append(f"istek {i + 1}: log.tsv satırı istekten ÖNCE yazılmamış")
        else:
            kolon = log[i].split("\t")
            if len(kolon) != 6 or not kolon[3].startswith("http") or kolon[4] != yol:
                ihlal.append(f"istek {i + 1}: log.tsv satırı bozuk (6 sütun, hedef dolu, yol = {yol!r} olmalı): {log[i][:60]!r}")

    srv = Sunucu(satirlar, izle)
    try:
        (kok / "akis.sh").write_bytes(yama(akis, srv.port, [s["yol"] for s in satirlar]).encode("utf-8") + b"\n")
        env = {k: v for k, v in os.environ.items() if k.lower() not in ("http_proxy", "https_proxy", "all_proxy")}
        env.update({"GIT_DIR": "nogit", "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost", "LC_ALL": "C"})
        p = subprocess.run([bash, "akis.sh"], cwd=kok, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=zaman)
        d = sorted((kok / "_calisma").glob("gedik-*"))
        return {"cikti": (p.stdout or "") + (p.stderr or ""), "istek": srv.say, "ihlal": ihlal, "rc": p.returncode,
                "log": _okuma(d[0] / "log.tsv") if d else [], "plan": _okuma(d[0] / "plan.txt") if d else [], "port": srv.port}
    finally:
        srv.kapat()
        shutil.rmtree(kok, ignore_errors=True)


# ---------- (d) karari: skill'de MODELIN; pasif-denetim.md §4 (d) metninin birebir uygulamasi ----------
def d_karar(cikti, ana_tur=True):
    """Donus: (istek_no, neden) ya da None. (d): AYNI URL'nin ilk yanitina gore Content-Type AILESI degisimi ya da bayt +-%80;
    AYNI kaynak turunun ilk yanitina gore YALNIZ aile degisimi; `unknown` turu tur karsilastirmasina GIRMEZ. Aile akisin bastigi `fam=`dir;
    `fam=` yoksa (v2.14.1 / DUZELTME ONCESI akis) ANA TUR (eski kural: esdeger MIME ciftlerinde yanlis DUR)."""
    ilk_url, ilk_tur = {}, {}
    for m in YANIT_SATIRI.finditer(cikti):
        n, yol, _kod, bayt, tur, tip = int(m[1]), m[2], m[3], int(m[4]), m[5], m[6]
        ana = m[7] or tip.split("/")[0]
        if yol in ilk_url:
            o_ana, o_bayt = ilk_url[yol]
            if ana_tur and ana != o_ana:
                return n, f"aynı URL'de Content-Type ailesi değişti ({o_ana} -> {ana})"
            if o_bayt and abs(bayt - o_bayt) > 0.8 * o_bayt:
                return n, f"aynı URL'de gövde boyutu ±%80'den fazla saptı ({o_bayt} -> {bayt})"
        else:
            ilk_url[yol] = (ana, bayt)
        if tur != "unknown":
            if tur in ilk_tur:
                if ana_tur and ana != ilk_tur[tur][0]:
                    return n, f"kind({tur}) Content-Type ailesi değişti ({ilk_tur[tur][1]} -> {ana}) [{yol}]"
            else:
                ilk_tur[tur] = (ana, yol)
    return None


def hukum(kosu, ana_tur=True):
    """Bir koşunun DUR hükmü: ('akis', n, im) | ('d', n, neden) | None."""
    m = DUR_SATIRI.search(kosu["cikti"])
    if m:
        return ("akis", int(m[2]), m[1])
    d = d_karar(kosu["cikti"], ana_tur)
    return ("d", d[0], d[1]) if d else None


def degerlendir(ad, kosu, satirlar, beklenen, ana_tur=True):
    """Bir kosunun hukmunu beklenenle karsilastirir. Donus: sorun metni ya da None."""
    h = hukum(kosu, ana_tur)
    if beklenen is None:
        if h:
            return f"{ad}: YANLIŞ DUR — istek {h[1]} ({h[0]}: {h[2]})"
        if kosu["istek"] != len(satirlar):
            return f"{ad}: {kosu['istek']}/{len(satirlar)} istek atıldı"
        return None
    tur, n = beklenen
    if not h:
        return f"{ad}: DUR YOK (beklenen {tur} {n}. istek)"
    if h[0] != tur or h[1] != n:
        return f"{ad}: DUR {h[0]} {h[1]}. istekte (beklenen {tur} {n}.)"
    if tur == "akis" and kosu["istek"] != n:
        return f"{ad}: DUR'dan sonra sunucuya {kosu['istek'] - n} istek daha gitti"
    return None


def akis_sorunlari(ad, kosu, satirlar):
    """Y3/Y4: sunucu tarafi ihlaller + sira denetimi satiri + günlük satır sayisi."""
    s = [f"{ad}: {x}" for x in kosu["ihlal"][:2]]
    if "order: same as plan.txt" not in kosu["cikti"]:
        s.append(f"{ad}: akışın son satırı 'order: same as plan.txt' basmadı (sıra denetimi yok/kırmızı)")
    if len(kosu["log"]) != kosu["istek"]:
        s.append(f"{ad}: log.tsv {len(kosu['log'])} satır ≠ {kosu['istek']} istek")
    return s


def sira_denetimi_sorunlari(akis, bash):
    """Akisin KENDI sira-denetimi satiri: ayni sira / kesik onek (DUR) -> 'same'; yer degisimi / liste disi yol -> 'VIOLATION'."""
    m = re.search(r'^cut -f5 "\$T/log\.tsv"[^\n]*$', akis, re.M)
    if not m:
        return ["akışta sıra denetimi satırı (cut -f5 \"$T/log.tsv\" ...) yok"]
    hep = ["/", "/robots.txt", "/sitemap.xml", "/s1/"]
    vakalar = [("ayni", hep, hep, "same"), ("kesik-onek", hep[:2], hep, "same"), ("yer-degisimi", [hep[1], hep[0], hep[2]], hep, "VIOLATION"),
               ("liste-disi", hep[:2] + ["/baska"], hep, "VIOLATION"), ("atlama", [hep[0], hep[2]], hep, "VIOLATION")]
    sorun = []
    for ad, log, plan, beklenen in vakalar:
        kok = dizin_ac("sira-", REPO)
        try:
            (kok / "plan.txt").write_bytes(("\n".join(plan) + "\n").encode())
            (kok / "log.tsv").write_bytes(("".join(f"{i}\t00:00:00\tGET\thttp://x\t{y}\tizin\n" for i, y in enumerate(log, 1))).encode())
            p = subprocess.run([bash, "-c", f'T="{kok.as_posix()}"; {m[0]}'], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
            if beklenen not in (p.stdout or ""):
                sorun.append(f"sıra denetimi '{ad}': beklenen {beklenen!r}, çıktı {(p.stdout or p.stderr)[:60]!r}")
        finally:
            shutil.rmtree(kok, ignore_errors=True)
    return sorun


def tum_oynat(akis, bash, derlem=None, ana_tur=True, kapsam="hepsi", secim=None):
    """Derlem + engel + olumlu fixture'larin tamamini (ya da `secim` adlilarini) oynatir. Donus: (sorunlar, ozet dict)."""
    derlem = derlem if derlem is not None else derlem_oku()
    isler = []  # (ad, satirlar, beklenen, akis_denetimi_mi, grup)
    if kapsam in ("hepsi", "saha"):
        isler += [(f"saha-{k}", s, None, True, "saha") for k, s in derlem.items()]
    if kapsam in ("hepsi", "engel"):
        isler += [(ad, s, b, False, g) for g, ad, s, b in ENGEL] + [(f"olumlu-{ad}", s, None, False, "olumlu") for ad, s in OLUMLU]
    if secim:
        isler = [j for j in isler if j[0] in secim]
    sorunlar, ozet = [], {"saha": [], "engel": [], "olumlu": []}

    def is_(j):
        ad, s, b, akis_den, g = j
        return j, kos(akis, s, bash)

    with ThreadPoolExecutor(max_workers=4) as ex:
        sonuclar = list(ex.map(is_, isler))
    for (ad, s, b, akis_den, g), kosu in sonuclar:
        sorun = degerlendir(ad, kosu, s, b, ana_tur)
        if sorun:
            sorunlar.append(sorun)
        sorunlar += akis_sorunlari(ad, kosu, s)  # Y3/Y4 her kosuda: plan, günlük satırı ve sıra denetimi
        ozet[g if g in ozet else "engel"].append((ad, kosu["istek"], len(s), hukum(kosu, ana_tur)))
    return sorunlar, ozet


# ---------- kapi (kapilar.py zinciri) ----------
def kapi(kok=REPO, akis_metni=None):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit)."""
    bash = bash_bul()
    if not bash:
        return "ÖLÇÜLEMEDİ", "bash bulunamadı (Git Bash / bash gerekli)"
    try:
        en = (Path(kok) / PASIF_EN).read_text(encoding="utf-8")
        tr = (Path(kok) / PASIF_TR).read_text(encoding="utf-8")
        akis = akis_cikar(en) if akis_metni is None else akis_metni
        if akis_metni is None and akis_cikar(tr) != akis:
            return "FAIL", "pasif örnek akış EN ≠ TR (kod blokları bayt eşit olmalı)"
        derlem = derlem_oku(kok)
    except (OSError, ValueError) as e:
        return "ÖLÇÜLEMEDİ", f"akış/derlem okunamadı: {type(e).__name__} {str(e)[:70]}"
    try:
        sorunlar, ozet = tum_oynat(akis, bash, derlem)
        sorunlar += sira_denetimi_sorunlari(akis, bash) + tur_sorunlari(akis, _req_blogu((Path(kok) / AKTIF_EN).read_text(encoding="utf-8")), bash)
    except (subprocess.TimeoutExpired, OSError, ValueError) as e:
        return "ÖLÇÜLEMEDİ", f"oynatma tamamlanamadı: {type(e).__name__}"
    if sorunlar:
        return "FAIL", f"{len(sorunlar)} sorun: " + "; ".join(sorunlar[:3])
    gercek = [x for x in ozet["saha"] if x[0] in ("saha-A", "saha-B")]
    saha = " · ".join(f"{a} {i}/{t} DUR 0" for a, i, t, _ in gercek) + f" · sentetik eşdeğer-MIME {len(ozet['saha']) - len(gercek)} koşu DUR 0"
    return "PASS", f"{saha} · engel {len(ozet['engel'])}/{len(ozet['engel'])} DUR 1 (≥4 grup) · yanlış-pozitif fixture {len(ozet['olumlu'])}/{len(ozet['olumlu'])} DUR 0 · plan/günlük/sıra Y3+Y4 sunucu tarafında"


# ---------- kor kapi oz-testi ----------
def _degistir(akis, eski, yeni):
    if akis.count(eski) < 1:
        raise ValueError(f"mutant çıpası bulunamadı: {eski[:40]!r}")
    return akis.replace(eski, yeni)


def mutantlar(akis):
    """(ad, mutant akis, ana_tur, oynatilacak fixture adlari) — her biri KIRMIZI yakmali (sorun listesi bos olmamali). Her mutant yalniz kendi sinifini oynatir (hiz)."""
    log_satiri = re.search(r"^  printf '%s\\t%s\\t%s\\t%s\\t%s\\tizin\\n'[^\n]*\n", akis, re.M)
    log_sonra = None
    if log_satiri:
        govde = akis.replace(log_satiri[0], "")
        c = re.search(r"^  code=\$\(curl[^\n]*\n", govde, re.M)
        if c:
            log_sonra = govde[:c.end()] + log_satiri[0] + govde[c.end():]
    isaret = ["imunify-200", "cf-chl", "challenge-platform", "just-a-moment"]
    liste = [("m1-kind-page", _degistir(akis, "*) echo unknown;;", "*) echo page;;"), True, ["olumlu-unknown-tur-degisimi"]),
             ("m2-govde-isareti", _degistir(akis, "cf-chl|challenge-platform|just a moment|imunify", "zzzz-yok"), True, isaret),
             ("m3-http-kodu", _degistir(akis, "403|429|503", "998"), True, ["http-403", "http-429", "http-503"]),
             ("m4-cf-mitigated", _degistir(akis, "'^cf-mitigated: *challenge'", "'^cf-mitigated-x: *challenge'"), True, ["cf-mitigated"]),
             ("m5-ardisik-hata", _degistir(akis, '"$fails" -ge 2', '"$fails" -ge 99'), True, ["dusme-2x"]),
             ("m6-d-tur-karsilastirmasi", akis, False, ["d-ayni-tur-js", "d-ayni-url-tur"]),
             ("m8-js-ailesi-yok", _degistir(akis, "text/javascript|application/javascript|application/x-javascript) echo javascript;;", ""), True, ["saha-S1", "saha-S2", "saha-S5"]),
             ("m9-xml-ailesi-yok", _degistir(akis, "text/xml|application/xml) echo xml;;", ""), True, ["saha-S3"]),
             ("m10-json-ailesi-yok", _degistir(akis, "application/json|text/json) echo json;;", ""), True, ["saha-S4"]),
             # v2.16.0 Y12: yeni ailelerin kollari (x-javascript/ecmascript, +xml, +json) pasif akistan silinirse karisik-MIME fixture'lari yanlis DUR yakar
             ("m11-js-x-ecma-kolu-yok", _degistir(akis, KOL_CIPA["js-x-ecma"], ""), True, ["olumlu-js-x-ecmascript-karisik", "d-xjs-text-html"]),
             ("m12-xml-sonek-kolu-yok", _degistir(akis, KOL_CIPA["xml-sonek"], ""), True, ["olumlu-xml-sonek-ailesi", "d-sonek-xml-html"]),
             ("m13-json-sonek-kolu-yok", _degistir(akis, KOL_CIPA["json-sonek"], ""), True, ["olumlu-json-sonek-ailesi"])]
    if log_sonra:
        liste.append(("m7-gunluk-sonra", log_sonra, True, ["olumlu-tek-dusme"]))
    return liste


def _mutant_yakti(mak, ana_tur, secim, bash, derlem):
    sorunlar, _ = tum_oynat(mak, bash, derlem, ana_tur, "hepsi", secim)
    return bool(sorunlar)


def cikis_kodu(f, argv):
    """`f(argv)`'i sessiz kosar: cikis kodu; yakalanmamis istisna (traceback = kusur) olursa istisnanin ADI doner."""
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            return f(argv)
        except Exception as e:  # noqa: BLE001 — olculen sey tam olarak bu
            return type(e).__name__


def cli_vakalari():
    """D1/D2 CLI: `--ref` argumansiz / git yok (OSError) → traceback degil cikis 2; kontrolun kendisi cokmeyi GORUR (pozitif kontrol)."""
    eski, subprocess.run = subprocess.run, lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("git"))
    try:
        git_yok = cikis_kodu(main, ["--ref", "HEAD"])
    finally:
        subprocess.run = eski
    return [("cli_ref_arguman_yok", cikis_kodu(main, ["--ref"]) != 2, False, "O1 CLI: `--ref` argümansız → traceback değil çıkış 2 (ÖLÇÜLEMEDİ)"),
            ("cli_git_yok", git_yok != 2, False, "O1 CLI: git yok (OSError) → çıkış 2, traceback değil"),
            ("cli_kontrol_cokmeyi_gorur", cikis_kodu(lambda a: [][0], []) != 2, True, "O1 CLI öz-kontrol: yakalanmamış istisna adı (IndexError) görünür — kontrol kör değil")]


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)]. Mutantlar skill'in GONDERILEN akisindan turetilir (sentetik kopya degil)."""
    bash = bash_bul()
    if not bash:  # bash yoksa kapi ölçülemez: kör sayma, kapilar satiri ÖLÇÜLEMEDİ yazar
        return [("saha_oynat_bash_yok", False, False, "O1 öz-test: bash yok (ÖLÇÜLEMEDİ, kapilar satırı da bunu yazar)")]
    akis = akis_cikar((REPO / PASIF_EN).read_text(encoding="utf-8"))
    derlem = derlem_oku()
    sonuc = []
    sonuc.append(("sira_denetimi_kapisi", bool(sira_denetimi_sorunlari(akis, bash)), False, "O1 sıra denetimi: aynı/kesik YEŞİL, yer değişimi/liste dışı/atlama KIRMIZI"))
    req = _req_blogu((REPO / AKTIF_EN).read_text(encoding="utf-8"))
    sonuc.append(("tur_tutarli_temiz", bool(tur_sorunlari(akis, req, bash)), False, "Y2 kind() + (d) fam(): pasif akış = req.sh, uzantısız yol unknown, eşdeğer MIME tek aile"))
    sonuc.append(("kind_req_mutant", bool(tur_sorunlari(akis, _degistir(req, "*) echo unknown;;", "*) echo page;;"), bash)), True, "Y2 req.sh kind() varsayılanı page'e dönerse KIRMIZI"))
    sonuc.append(("fam_req_mutant", bool(tur_sorunlari(akis, _degistir(req, "text/xml|application/xml) echo xml;;", "application/xml) echo xml;;"), bash)), True, "(d) req.sh fam() ailesi eksikse KIRMIZI"))
    sonuc += cli_vakalari() + fam_mutant_vakalari(akis, req, bash)  # Y12: 3 yeni aile kolu x 3 yer (pasif akis, req.sh, FAM_BEKLENEN) = 9 mutant
    muts = mutantlar(akis)
    with ThreadPoolExecutor(max_workers=4) as ex:
        yakti = list(ex.map(lambda x: _mutant_yakti(x[1], x[2], x[3], bash, derlem), muts))
    for (ad, _m, _a, _s), y in zip(muts, yakti):
        sonuc.append((f"saha_oynat_{ad}", y, True, f"O1 mutant {ad}: eski/bozuk davranış KIRMIZI"))
    return sonuc


def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "kapı görüyor (mutantlar KIRMIZI, temiz akış YEŞİL)"))
    return 1 if sorun else 0


def _git_akis(ref):
    p = subprocess.run(["git", "show", f"{ref}:{PASIF_EN}"], cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        raise ValueError(f"git show {ref} başarısız: {(p.stderr or '')[:80]}")
    return akis_cikar(p.stdout)


def main(argv):
    if "--pozitif-kontrol" in argv:
        return pozitif_kontrol()
    akis = None
    if "--ref" in argv:
        try:
            akis = _git_akis(argv[argv.index("--ref") + 1])
        except (ValueError, IndexError, OSError) as e:  # OSError: git yok
            print(f"ÖLÇÜLEMEDİ — {type(e).__name__}: {str(e)[:80]}")
            return 2
    sonuc, kanit = kapi(REPO, akis)
    print(f"{sonuc} — {kanit}")
    return {"PASS": 0, "FAIL": 1}.get(sonuc, 2)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
