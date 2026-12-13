#!/usr/bin/env python3
"""calisma_yeri.py — gecici dizinin TEK evi (v2.14.3 Y1/Y3): `<kok>/_calisma/<onek>XXXX`; sistem gecici dizini KULLANILMAZ (v2.14.1 Y5 ilkesi).
`_calisma/` gitignore'ludur, temiz checkout'ta YOKTUR (v2.14.2 CI kirmizisinin koku) → burada olusturulur. `kok` verilmezse CAGIRANIN calisma dizini (cwd).
`_calisma/`'yi bu yardimci olusturduysa icine `*` iceren `.gitignore` yazar (sahibin projesine iz birakmaz) ve YALNIZ onu (bu surecte olusturduguysa, icinde baska girdi
kalmadiysa) kaldirir: var olan `_calisma/` ASLA silinmez. v2.16.0: cok is parcacigi yarisi KAPALI — exists/mkdir/mkdtemp ve temizlik tek kilit altinda (bir parcacigin
cikis temizligi otekinin mkdtemp'inden once `_calisma`yi silemez); baska SUREC silerse mkdtemp yeniden dener. Yalniz standart kutuphane."""
import contextlib
import os
import shutil
import tempfile
import threading
from pathlib import Path

_KILIT = threading.RLock()
_BEN = set()  # `_calisma/`'yi BU surecte bu yardimci olusturduysa tam yolu (temizlikte yalniz bunlar kaldirilir)


def _taban(kok):
    """`<kok>/_calisma`, MUTLAK ve normalize (goreli kok / `..` dahil): `_BEN` yol esitligi mkdtemp'in mutlak donusuyle tutar, temizlik atlanmaz (v2.16.0 V4-15)."""
    return Path(kok if kok is not None else os.getcwd()).resolve() / "_calisma"


def _ac(onek, kok):
    taban, yeni = _taban(kok), False
    with _KILIT:
        for deneme in range(3):  # baska surec `_calisma`yi mkdtemp'ten hemen once kaldirabilir
            if not taban.exists():
                yeni = True
                taban.mkdir(parents=True, exist_ok=True)
                _BEN.add(taban)
                (taban / ".gitignore").write_text("*\n", encoding="utf-8")
            try:
                return Path(tempfile.mkdtemp(prefix=onek, dir=taban)), yeni
            except FileNotFoundError:
                if deneme == 2:
                    raise
    raise AssertionError("ulasilamaz")  # pragma: no cover


def _temizle(taban):
    """`_calisma/`'yi bu yardimci olusturduysa ve icinde yalniz `.gitignore` kaldiysa kaldirir; rmdir basarisizsa (baska surec dizin actiysa) `.gitignore` geri yazilir."""
    with _KILIT, contextlib.suppress(OSError):
        if taban in _BEN and [x.name for x in taban.iterdir()] == [".gitignore"]:
            (taban / ".gitignore").unlink()
            try:
                taban.rmdir()
                _BEN.discard(taban)
            except OSError:
                (taban / ".gitignore").write_text("*\n", encoding="utf-8")


def dizin_ac(onek, kok=None):
    """Yeni bos dizin acar ve Path doner; SILMEK cagiranindir (`shutil.rmtree`) ya da `gecici_dizin` kullanilir."""
    return _ac(onek, kok)[0]


@contextlib.contextmanager
def gecici_dizin(onek, kok=None):
    """`with gecici_dizin("x-") as d:` — cikista dizin silinir; `_calisma/`'yi BU yardimci olusturduysa (ve baska girdi kalmadiysa) o da kaldirilir (kilit altinda)."""
    d, _ = _ac(onek, kok)
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)
        _temizle(d.parent)
