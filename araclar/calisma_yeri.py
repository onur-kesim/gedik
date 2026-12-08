#!/usr/bin/env python3
"""calisma_yeri.py — gecici dizinin TEK evi (v2.14.3 Y1/Y3): `<kok>/_calisma/<onek>XXXX`; sistem gecici dizini KULLANILMAZ (v2.14.1 Y5 ilkesi).
`_calisma/` gitignore'ludur, temiz checkout'ta YOKTUR (v2.14.2 CI kirmizisinin koku) → burada olusturulur. `kok` verilmezse CAGIRANIN calisma dizini (cwd).
`_calisma/`'yi bu yardimci olusturduysa icine `*` iceren `.gitignore` yazar (sahibin projesine iz birakmaz). Yalniz standart kutuphane."""
import contextlib
import os
import shutil
import tempfile
from pathlib import Path


def _ac(onek, kok):
    taban = Path(kok if kok is not None else os.getcwd()) / "_calisma"
    yeni = not taban.exists()
    taban.mkdir(parents=True, exist_ok=True)
    if yeni:
        (taban / ".gitignore").write_text("*\n", encoding="utf-8")
    return Path(tempfile.mkdtemp(prefix=onek, dir=taban)), yeni


def dizin_ac(onek, kok=None):
    """Yeni bos dizin acar ve Path doner; SILMEK cagiranindir (`shutil.rmtree`) ya da `gecici_dizin` kullanilir."""
    return _ac(onek, kok)[0]


@contextlib.contextmanager
def gecici_dizin(onek, kok=None):
    """`with gecici_dizin("x-") as d:` — cikista dizin silinir; `_calisma/`'yi BU cagri olusturduysa (ve baska girdi yoksa) o da kaldirilir."""
    d, yeni = _ac(onek, kok)
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)
        if yeni:
            with contextlib.suppress(OSError):
                if [x.name for x in d.parent.iterdir()] == [".gitignore"]:
                    (d.parent / ".gitignore").unlink()
                    d.parent.rmdir()
