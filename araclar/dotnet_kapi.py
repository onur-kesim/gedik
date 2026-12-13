#!/usr/bin/env python3
"""dotnet_kapi.py — v2.16.0: .NET/IIS kapilarini (dotnet_oynat Y1-Y3 · dotnet_sink Y4-Y5 · iis_oynat Y6-Y7) kapilar.py'de TEK satira toplar (uc kapi paralel kosar).
Anayasa §9 degil: D1 kor kapi + D2 mutant her modulun kendi oz-testinde. SKILL metninde ANILMAZ → zip'e girmez. Yalniz standart kutuphane; bash gerekir.
Dayaniklilik (v2.16.0 hakemlik): bir modulun istisnasi (subprocess.TimeoutExpired dahil) kapiyi traceback ile COKERTMEZ — o modulun satiri olur (zaman asimi/OS hatasi =
ÖLÇÜLEMEDİ, baska istisna = FAIL); `_calisma/` ust dizini paralel baslamadan once acilir (calisma_yeri zaten kilitli; kemer + pantolon)."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dotnet_oynat  # noqa: E402
import dotnet_sink  # noqa: E402
import iis_oynat  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
MODULLER = (("Y1-Y3", dotnet_oynat), ("Y4-Y5", dotnet_sink), ("Y6-Y7", iis_oynat))


def _kapi_koru(m, kok):
    """Modulun kapi()'si; istisna → (ÖLÇÜLEMEDİ | FAIL, sebep) satiri (kapi cokmez)."""
    try:
        r = m[1].kapi(kok)
    except (subprocess.TimeoutExpired, OSError) as e:
        return "ÖLÇÜLEMEDİ", f"{m[0]} koşturulamadı: {type(e).__name__}: {str(e)[:100]}"
    except Exception as e:  # noqa: BLE001 — kendi modülümüzün beklenmeyen hatası: FAIL (yutulmaz, görünür)
        return "FAIL", f"{m[0]} modül istisnası: {type(e).__name__}: {str(e)[:100]}"
    ok = isinstance(r, tuple) and len(r) == 2 and r[0] in ("PASS", "FAIL", "ÖLÇÜLEMEDİ")
    return r if ok else ("FAIL", f"{m[0]} geçersiz dönüş (PASS/FAIL/ÖLÇÜLEMEDİ, kanıt) çifti değil: {str(r)[:100]}")


def _vakalar_koru(m):
    try:
        return m[1].oz_test_vakalari()
    except Exception as e:  # noqa: BLE001
        return [(f"dotnet_kapi_{m[0]}_modul_istisnasi", True, False, f"{m[0]} öz-test vakaları üretilemedi: {type(e).__name__}: {str(e)[:100]}")]  # yakti != beklenen → KIRMIZI


def kapi(kok=REPO):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit): hepsi PASS → PASS; biri FAIL → FAIL (kusur ölçülemeyenle örtülmez); FAIL yok ama biri ÖLÇÜLEMEDİ → ÖLÇÜLEMEDİ (kusur DEĞİL, temiz de DEĞİL)."""
    with gecici_dizin("dotnet-ust-", REPO), ThreadPoolExecutor(max_workers=len(MODULLER)) as ex:
        sonuc = list(ex.map(lambda m: _kapi_koru(m, kok), MODULLER))
    if all(d == "PASS" for d, _ in sonuc):
        return "PASS", " | ".join(f"{ad}: {k[:140]}" for (ad, _), (_, k) in zip(MODULLER, sonuc))
    durum = "FAIL" if any(d == "FAIL" for d, _ in sonuc) else "ÖLÇÜLEMEDİ"
    return durum, " | ".join(f"{ad} {d}: {k[:200]}" for (ad, _), (d, k) in zip(MODULLER, sonuc) if d != "PASS")


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: uc modulun vakalari (paralel uretilir; modul istisnasi KIRMIZI vaka olur)."""
    with gecici_dizin("dotnet-ust-", REPO), ThreadPoolExecutor(max_workers=len(MODULLER)) as ex:
        return [v for liste in ex.map(_vakalar_koru, MODULLER) for v in liste] + koruma_vakalari()


def _kapi_ile(*sonuclar):
    """kapi()'yi sahte modüllerle (her biri verilen dönüşü / istisnayı üretir) koşar → (durum, kanit); kapi() çökerse (hata sınıfı adı, '')."""
    def mod(s):
        def k(kok):
            if isinstance(s, BaseException):
                raise s
            return s
        return type("M", (), {"kapi": staticmethod(k)})
    eski, globals()["MODULLER"] = MODULLER, tuple((f"Y{i}", mod(s)) for i, s in enumerate(sonuclar))
    try:
        return kapi()
    except Exception as e:  # noqa: BLE001 — çökme = beklenen hüküm değil
        return type(e).__name__, ""
    finally:
        globals()["MODULLER"] = eski


def koruma_vakalari():
    """D1/D2 kapi korlugu: bir modul TimeoutExpired / beklenmeyen istisna atarsa kapi() ÇÖKMEZ ve doğru hükmü verir (modül PASS değil); toplu hüküm: FAIL önce, sonra ÖLÇÜLEMEDİ, hepsi PASS ise PASS."""
    def sahte(hata):
        return type("M", (), {"kapi": staticmethod(lambda kok: (_ for _ in ()).throw(hata)), "oz_test_vakalari": staticmethod(lambda: (_ for _ in ()).throw(hata))})
    zaman = _kapi_koru(("Y9", sahte(subprocess.TimeoutExpired("bash", 1))), REPO)
    bozuk = _kapi_koru(("Y9", sahte(ValueError("x"))), REPO)
    vaka = _vakalar_koru(("Y9", sahte(ValueError("x"))))
    P, O = ("PASS", "ok"), ("ÖLÇÜLEMEDİ", "bash yok")
    toplu = (("PASS_PASS_zaman_asimi", (P, P, subprocess.TimeoutExpired("bash", 1)), "ÖLÇÜLEMEDİ"), ("PASS_PASS_None", (P, P, None), "FAIL"), ("PASS_OLCULEMEDI_FAIL", (P, O, ("FAIL", "x")), "FAIL"),
             ("hepsi_PASS", (P, P, P), "PASS"), ("hepsi_OLCULEMEDI", (O, O, O), "ÖLÇÜLEMEDİ"), ("gecersiz_durum", (P, P, ("ATLANDI", "x")), "FAIL"))
    return [("dotnet_kapi_timeout_olculemedi", zaman[0] == "ÖLÇÜLEMEDİ", True, "dotnet_kapi: modül zaman aşımı → ÖLÇÜLEMEDİ satırı (traceback değil, PASS değil)"),
            ("dotnet_kapi_istisna_fail", bozuk[0] == "FAIL", True, "dotnet_kapi: modül beklenmeyen istisna → FAIL satırı (traceback değil, PASS değil)"),
            ("dotnet_kapi_vaka_istisna_kirmizi", bool(vaka) and vaka[0][1] != vaka[0][2], True, "dotnet_kapi: modül öz-test üretimi çökerse KIRMIZI vaka (sessiz atlanmaz)")] + [
            (f"dotnet_kapi_toplu_{ad}", _kapi_ile(*g)[0] == h, True, f"dotnet_kapi: {ad} → toplu hüküm {h} (FAIL önce, sonra ÖLÇÜLEMEDİ; traceback yok)") for ad, g, h in toplu]


if __name__ == "__main__":
    d, k = kapi()
    print(f"{d} — {k}")
    sys.exit(0 if d == "PASS" else 1)
