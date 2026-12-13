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
        return m[1].kapi(kok)
    except (subprocess.TimeoutExpired, OSError) as e:
        return "ÖLÇÜLEMEDİ", f"{m[0]} koşturulamadı: {type(e).__name__}: {str(e)[:100]}"
    except Exception as e:  # noqa: BLE001 — kendi modülümüzün beklenmeyen hatası: FAIL (yutulmaz, görünür)
        return "FAIL", f"{m[0]} modül istisnası: {type(e).__name__}: {str(e)[:100]}"


def _vakalar_koru(m):
    try:
        return m[1].oz_test_vakalari()
    except Exception as e:  # noqa: BLE001
        return [(f"dotnet_kapi_{m[0]}_modul_istisnasi", True, False, f"{m[0]} öz-test vakaları üretilemedi: {type(e).__name__}: {str(e)[:100]}")]  # yakti != beklenen → KIRMIZI


def kapi(kok=REPO):
    """(PASS | FAIL | ÖLÇÜLEMEDİ, kanit): hepsi PASS → PASS; hepsi ÖLÇÜLEMEDİ → ÖLÇÜLEMEDİ; aksi FAIL."""
    with gecici_dizin("dotnet-ust-", REPO), ThreadPoolExecutor(max_workers=len(MODULLER)) as ex:
        sonuc = list(ex.map(lambda m: _kapi_koru(m, kok), MODULLER))
    if all(d == "PASS" for d, _ in sonuc):
        return "PASS", " | ".join(f"{ad}: {k[:140]}" for (ad, _), (_, k) in zip(MODULLER, sonuc))
    durum = "ÖLÇÜLEMEDİ" if all(d == "ÖLÇÜLEMEDİ" for d, _ in sonuc) else "FAIL"
    return durum, " | ".join(f"{ad} {d}: {k[:200]}" for (ad, _), (d, k) in zip(MODULLER, sonuc) if d != "PASS")


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: uc modulun vakalari (paralel uretilir; modul istisnasi KIRMIZI vaka olur)."""
    with gecici_dizin("dotnet-ust-", REPO), ThreadPoolExecutor(max_workers=len(MODULLER)) as ex:
        return [v for liste in ex.map(_vakalar_koru, MODULLER) for v in liste] + koruma_vakalari()


def koruma_vakalari():
    """D1/D2 kapi korlugu: bir modul TimeoutExpired / beklenmeyen istisna atarsa kapi() ÇÖKMEZ ve doğru hükmü verir (modül PASS değil)."""
    def sahte(hata):
        return type("M", (), {"kapi": staticmethod(lambda kok: (_ for _ in ()).throw(hata)), "oz_test_vakalari": staticmethod(lambda: (_ for _ in ()).throw(hata))})
    zaman = _kapi_koru(("Y9", sahte(subprocess.TimeoutExpired("bash", 1))), REPO)
    bozuk = _kapi_koru(("Y9", sahte(ValueError("x"))), REPO)
    vaka = _vakalar_koru(("Y9", sahte(ValueError("x"))))
    return [("dotnet_kapi_timeout_olculemedi", zaman[0] == "ÖLÇÜLEMEDİ", True, "dotnet_kapi: modül zaman aşımı → ÖLÇÜLEMEDİ satırı (traceback değil, PASS değil)"),
            ("dotnet_kapi_istisna_fail", bozuk[0] == "FAIL", True, "dotnet_kapi: modül beklenmeyen istisna → FAIL satırı (traceback değil, PASS değil)"),
            ("dotnet_kapi_vaka_istisna_kirmizi", bool(vaka) and vaka[0][1] != vaka[0][2], True, "dotnet_kapi: modül öz-test üretimi çökerse KIRMIZI vaka (sessiz atlanmaz)")]


if __name__ == "__main__":
    d, k = kapi()
    print(f"{d} — {k}")
    sys.exit(0 if d == "PASS" else 1)
