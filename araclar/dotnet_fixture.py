#!/usr/bin/env python3
"""dotnet_fixture.py — v2.16.0 .NET/IIS triyaj (dotnet-triyaj.sh) ve on-kosul (dotnet-onkosul.sh) betikleri icin SAHTE + ANONIM fixture kurucusu ve altin-kume beklentileri.
Gercek site/gunluk/IP YOK: alan `example.test`, kanarya dizgeleri `CANARY_*` (govdelerde/degerlerde ve TETIK satirlarinin icinde; betik ciktisinda GECMEMELI). Beklentiler fixture kurucusundan (satir no dahil) turetilir, betik ciktisindan DEGIL.
Yalniz standart kutuphane. Anayasa §9 degil: D1 kor kapi + D2 mutant (dotnet_oynat.py)."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I: yalitilmis kipte betik dizini sys.path'te degildir (P0'daki tek dosya davranisi)
from dotnet_fixture_veri import CHMOD_GEREKEN, COOKIELESS_ACIK, FIXTURELER, KANARYA, NO, SIG, SINIR  # noqa: E402,F401  (v2.16.1 Y2: veri parcasi ayri modul; F.<ad> disaridan eskisi gibi)



def _kodla(meta, yol, icerik):
    """web.config icin kodlama: utf16 (BOM'lu LE), utf16be (BOM'lu BE), bom (UTF-8 BOM); digerleri UTF-8."""
    wc = yol.lower().endswith("web.config")
    if wc and meta.get("utf16be"):
        return b"\xfe\xff" + icerik.encode("utf-16-be")
    return (b"\xef\xbb\xbf" if wc and meta.get("bom") else b"") + icerik.encode("utf-16" if wc and meta.get("utf16") else "utf-8")


def kur(kok, ad):
    """`kok/<ad>` altina fixture'i yazar. Donus: (env {ROOT, FAMILY}, meta). ROOT None = tanimsiz (meta['cwd'] = kosu dizini); root='yok' dizini HIC olusturmaz. Dosyalar LF (crlf meta'si varsa CRLF + web.config icin BOM; utf16: web.config UTF-16 BOM'lu)."""
    dosyalar, meta = FIXTURELER[ad]()
    d, root = Path(kok) / ad, meta.get("root")
    if root != "yok":
        d.mkdir(parents=True, exist_ok=True)
    if root == "dosyasiz":
        (d / "a" / "b").mkdir(parents=True)
    for taban, kume in ((d, dosyalar), (Path(kok) / (ad + "-kardes"), meta.get("kardes") or {})):
        for yol, icerik in kume.items():
            p = taban / yol
            p.parent.mkdir(parents=True, exist_ok=True)
            b = _kodla(meta, yol, icerik)
            if meta.get("crlf"):
                b = (b"\xef\xbb\xbf" if yol.endswith("web.config") else b"") + b.replace(b"\n", b"\r\n")
            p.write_bytes(b)
    if root == "tanimsiz":
        meta["cwd"] = d.as_posix()
    return {"ROOT": None if root == "tanimsiz" else d.as_posix(), "FAMILY": meta.get("aile_b2", meta["aile"])}, meta


def b1_beklenen(meta):
    """{kimlik: (hukum, [ayrinti parcalari])}; family satiri 'family' anahtarinda (hukum = aile ya da NOT_MEASURED)."""
    if meta.get("nm"):
        return {k: ("NOT_MEASURED", []) for k in ("sig-classic", "sig-core", "sig-static", "role", "family")}
    c, o, st = SIG[meta["aile"]]
    kn = meta["kanit"]
    b = {k: ("FOUND" if v else "NONE", kn.get(k, [])) for k, v in (("sig-classic", c), ("sig-core", o), ("sig-static", st))}
    b["role"] = ("FOUND", [meta["rol"]]) if meta["rol"] else ("NONE", [])
    b["family"] = (meta["aile"], [])
    b.update(meta.get("b1x", {}))
    return b


def _surum(v):
    return tuple((list(map(int, v.split("."))) + [0, 0, 0])[:3])


def _b2_tf(meta, wf):
    """target-framework beklentisi: httpRuntime varsa o, yoksa compilation, ikisi de yoksa NONE; sayi olmayan httpRuntime NOT_MEASURED."""
    m, hr, tf = meta["m"], meta["hr"], meta.get("tf")
    if hr is not None and not re.fullmatch(r"\d+(\.\d+)*", hr):
        return ("NOT_MEASURED", [f"{wf}:{m['hr']}"])
    if hr:
        return ("FOUND", [f"{wf}:{m['hr']}", f"targetFramework={hr}"])
    if hr is None and tf and not re.fullmatch(r"\d+(\.\d+)*", tf):
        return ("NOT_MEASURED", [f"{wf}:{m['co']}"])
    return ("FOUND", [f"{wf}:{m['co']}", f"compilation targetFramework={tf}"]) if tf else ("NONE", [wf, "no httpRuntime or compilation"])


def _b2_yol(meta, wf):
    """legacy-path-handling beklentisi: anahtar (true > unparsed > false) once; sonra httpRuntime, yoksa compilation; ikisi de yoksa OPEN (needs validation)."""
    m, hr, tf, sw = meta["m"], meta["hr"], meta.get("tf"), meta["sw"]
    kayit = {"true": ("OPEN", "UseLegacyPathHandling=true"), "false": ("REDUCED", "UseLegacyPathHandling=false")}
    if sw == "unparsed":
        return ("NOT_MEASURED", [f"{wf}:{m['sw']}"])
    if sw in kayit:
        return (kayit[sw][0], [f"{wf}:{m['sw']}", kayit[sw][1]])
    if hr is not None and not re.fullmatch(r"\d+(\.\d+)*", hr):
        return ("NOT_MEASURED", [f"{wf}:{m['hr']}"])
    if hr is None and tf and not re.fullmatch(r"\d+(\.\d+)*", tf):
        return ("NOT_MEASURED", [f"{wf}:{m['co']}"])
    if hr is None and tf is None:
        return ("OPEN", [wf, "no version line", "needs validation"])
    if hr is None:
        return ("OPEN" if _surum(tf) < (4, 6, 2) else "REDUCED", [f"{wf}:{m['co']}", f"targetFramework={tf}", "compilation", "httpRuntime is absent"])
    return ("OPEN" if _surum(hr) < (4, 6, 2) else "REDUCED", [f"{wf}:{m['hr']}", f"targetFramework={hr}"])


def _b2_web(meta):
    """Klasik aile + web.config'li fixture: {kimlik: (hukum, [parcalar])}. httpRuntime yoksa compilation targetFramework hukum verir; ikisi de yoksa OPEN (needs_validation)."""
    m, wf = meta["m"], meta.get("onek", "") + meta.get("wcad", "web.config")
    sw, ck = meta["sw"], meta["ck"]
    return {"target-framework": _b2_tf(meta, wf), "legacy-path-handling": _b2_yol(meta, wf),
            "legacy-switch": ("FOUND", [f"{wf}:{m['sw']}", f"value={sw}"]) if sw else ("NONE", [wf]),
            "cookieless-session": ("FOUND", [f"{wf}:{m['ck']}", f"cookieless={meta['ck'].lower()}"]) if (ck or "").lower() in COOKIELESS_ACIK else ("NONE", [wf])}


def b2_beklenen(meta, aile):
    """B2 beklentisi: FAMILY=`aile` ile. Core -> alti NOT_APPLICABLE; statik -> legacy-path-handling NOT_APPLICABLE + compile-surface NONE; bos/NOT_MEASURED/mixed -> yedisi NOT_MEASURED; server-level HER ZAMAN NOT_MEASURED."""
    kimlikler = ("target-framework", "legacy-path-handling", "legacy-switch", "compile-surface", "precompiled", "cookieless-session")
    aile, b = aile.replace("family: ", "").split(" ")[0], {"server-level": ("NOT_MEASURED", [])}
    if meta.get("nm"):
        return {**b, **{k: ("NOT_MEASURED", []) for k in kimlikler}}
    if aile == "aspnet-core":
        return {**b, **{k: ("NOT_APPLICABLE", []) for k in kimlikler}}
    if aile == "static-iis":
        return {**b, **{k: ("NOT_APPLICABLE", []) for k in kimlikler if k != "compile-surface"}, "compile-surface": ("NONE", [])}
    if aile != "classic-aspnet":
        return {**b, **{k: ("NOT_MEASURED", []) for k in kimlikler}}
    b["compile-surface"] = ("FOUND", [f"{meta['yuzey']} file"]) if meta["yuzey"] else ("NONE", [])
    b["precompiled"] = ("FOUND", ["PrecompiledApp.config", "does NOT clear the server"]) if meta["pre"] else ("NONE", [])
    b.update(_b2_web(meta) if meta["wc"] else {k: ("NOT_MEASURED", []) for k in ("target-framework", "legacy-path-handling", "legacy-switch", "cookieless-session")})
    return _b2_un(b) if meta.get("un") else b


def _b2_un(b):
    """Okunamayan dosya/dizin (V1-03): OPEN/FOUND kanitlari kalir; `NONE`, `REDUCED`, `target-framework FOUND` ve 'needs validation' OPEN'i NOT_MEASURED olur."""
    f = {"target-framework": ("NONE", "FOUND"), "legacy-path-handling": ("REDUCED",), "legacy-switch": ("NONE",), "compile-surface": ("NONE",), "precompiled": ("NONE",), "cookieless-session": ("NONE",)}
    nv = "needs validation" in b["legacy-path-handling"][1]
    return {k: (("NOT_MEASURED", []) if (h in f.get(k, ()) or (k == "legacy-path-handling" and nv)) else (h, p)) for k, (h, p) in b.items()}


def oz_test_vakalari():
    """kapilar.py altin kumesi icin: [(ad, yakti_mi, beklenen, etiket)] — fixture/beklenti kurucusunun kendi sagligi."""
    f, m = FIXTURELER["klasik45"]()
    b1, b2 = b1_beklenen(m), b2_beklenen(m, "classic-aspnet")
    kitle = "".join(c for g in FIXTURELER.values() for c in g()[0].values())
    sinir = {v: b2_beklenen(FIXTURELER[f"sinir-{v}"]()[1], "classic-aspnet")["legacy-path-handling"][0] for v in SINIR}
    comp = [b2_beklenen(FIXTURELER[a]()[1], "classic-aspnet")["legacy-path-handling"][0] for a in ("httpruntime-yok", "compilation-tek-48", "hr-compilation-yok", "switch-true-false")]
    return [("dotnet_fixture_klasik45", b1["family"][0] == "classic-aspnet" and b2["legacy-path-handling"][0] == "OPEN" and m["yuzey"] == 5, True, "klasik45 beklentisi: classic-aspnet, OPEN, yuzey 5"),
            ("dotnet_fixture_sinir", sinir == SINIR, True, "sinir surumleri: 4.6.2 alti OPEN, 4.6.2 ve ustu REDUCED"),
            ("dotnet_fixture_compilation", comp == ["OPEN", "REDUCED", "OPEN", "OPEN"], True, "httpRuntime yokken compilation hukum verir; ikisi de yoksa OPEN; true+false birlikte OPEN"),
            ("dotnet_fixture_kanarya", all(k in kitle for k in KANARYA), True, "her kanarya dizgesi (tetik satiri icindekiler dahil) en az bir fixture govdesinde var"),
            ("dotnet_fixture_core", set(h for h, _ in b2_beklenen(FIXTURELER["core8"]()[1], "aspnet-core").values()) == {"NOT_APPLICABLE", "NOT_MEASURED"}, True, "Core beklentisi yalniz NOT_APPLICABLE/NOT_MEASURED"),
            ("dotnet_fixture_nm", {h for h, _ in b2_beklenen(FIXTURELER["root-yok"]()[1], "classic-aspnet").values()} == {"NOT_MEASURED"}, True, "olculemeyen ROOT: yedi kimlik NOT_MEASURED")]


if __name__ == "__main__":
    import sys
    sorun = [e for _, s, b, e in oz_test_vakalari() if s != b]
    print("KAPI KÖR: " + "; ".join(sorun) if sorun else "KAPI GÖRÜYOR (dotnet_fixture)")
    sys.exit(1 if sorun else 0)
