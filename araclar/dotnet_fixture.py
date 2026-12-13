#!/usr/bin/env python3
"""dotnet_fixture.py — v2.16.0 .NET/IIS triyaj (dotnet-triyaj.sh) ve on-kosul (dotnet-onkosul.sh) betikleri icin SAHTE + ANONIM fixture kurucusu ve altin-kume beklentileri.
Gercek site/gunluk/IP YOK: alan `example.test`, kanarya dizgeleri `CANARY_*` (govdelerde/degerlerde ve TETIK satirlarinin icinde; betik ciktisinda GECMEMELI). Beklentiler fixture kurucusundan (satir no dahil) turetilir, betik ciktisindan DEGIL.
Yalniz standart kutuphane. Anayasa §9 degil: D1 kor kapi + D2 mutant (dotnet_oynat.py)."""
import re
from pathlib import Path

KANARYA = ("CANARY_ASPX_BODY", "CANARY_GLOBAL_BODY", "CANARY_APPCODE_BODY", "CANARY_MACHINEKEY_VALIDATION", "CANARY_MACHINEKEY_DECRYPTION", "CANARY_CONN_PASSWORD",
           "CANARY_APPSETTING_VALUE", "CANARY_APPSETTINGS_SECRET", "CANARY_PROGRAM_BODY", "CANARY_DOCKER_BODY", "CANARY_STATIC_BODY",
           "CANARY_TRIG_SYSWEB", "CANARY_TRIG_HR", "CANARY_TRIG_CO", "CANARY_TRIG_CK", "CANARY_TRIG_SW", "CANARY_TRIG_CSPROJ", "CANARY_TRIG_FROM", "CANARY_TRIG_PROGRAM", "CANARY_TRIG_SDK", "CANARY_TRIG_ASPNETCORE")  # TRIG_* tetik satirinin ICINDE
ASPX = '<%@ Page Language="C#" %>\n<%-- CANARY_ASPX_BODY --%>\n<html><body>example</body></html>\n'
GLOBAL = '<%@ Application Language="C#" %>\n<script runat="server">\n// CANARY_GLOBAL_BODY\n</script>\n'
CS = 'public static class Helper { public const string K = "CANARY_APPCODE_BODY"; }\n'
PACKAGES = '<?xml version="1.0"?>\n<packages>\n  <package id="Example.Lib" version="1.0.0" targetFramework="net45" />\n</packages>\n'
PRECOMP = '<?xml version="1.0"?>\n<precompiledSite version="2" updatable="false" />\n'


def sdk(tf="net8.0", web=True, tfs=False):
    """SDK biçimli csproj; TargetFramework satiri 3 (tetik satiri; kanarya icinde)."""
    t = "TargetFrameworks" if tfs else "TargetFramework"
    return (f'<Project Sdk="Microsoft.NET.Sdk{".Web" if web else ""}">\n  <PropertyGroup>\n    <{t}>{tf}</{t}><Note>CANARY_TRIG_SDK</Note>\n  </PropertyGroup>\n</Project>\n')


def eski_csproj(web=True):
    """Eski biçim csproj; TargetFrameworkVersion satiri 4 (tetik satiri; kanarya icinde). web: System.Web basvurusu (sunucu kaniti)."""
    return ('<?xml version="1.0" encoding="utf-8"?>\n<Project ToolsVersion="15.0">\n  <PropertyGroup>\n    <TargetFrameworkVersion>v4.8</TargetFrameworkVersion><Note>CANARY_TRIG_CSPROJ</Note>\n'
            + ('  </PropertyGroup>\n  <ItemGroup>\n    <Reference Include="System.Web" />\n  </ItemGroup>\n' if web else '    <OutputType>WinExe</OutputType>\n  </PropertyGroup>\n') + '</Project>\n')


APPSETTINGS = '{\n  "ConnectionStrings": { "Main": "Server=db.example.test;Password=CANARY_APPSETTINGS_SECRET" }\n}\n'
PROGRAM = '// CANARY_PROGRAM_BODY\nvar app = WebApplication.CreateBuilder(args).Build(); // CANARY_TRIG_PROGRAM\napp.Run();\n'
KONSOL = 'var host = Host.CreateApplicationBuilder(args); // CANARY_PROGRAM_BODY\nhost.Build().Run();\n'
WC_CORE = ('<?xml version="1.0" encoding="utf-8"?>\n<configuration>\n  <system.webServer>\n    <handlers>\n      <add name="aspNetCore" path="*" verb="*" modules="AspNetCoreModuleV2" />\n'
           '    </handlers>\n    <aspNetCore processPath="dotnet" arguments=".\\Api.dll" hostingModel="inprocess" stdoutLogFile="CANARY_TRIG_ASPNETCORE" />\n  </system.webServer>\n</configuration>\n')
WC_STATIK = '<?xml version="1.0"?>\n<configuration>\n  <system.webServer>\n    <staticContent>\n      <mimeMap fileExtension=".json" mimeType="application/json" />\n    </staticContent>\n  </system.webServer>\n</configuration>\n'
WC_YORUM = '<?xml version="1.0"?>\n<configuration>\n  <!-- <system.web> <compilation targetFramework="4.0" /> -->\n  <system.webServer><staticContent /></system.webServer>\n</configuration>\n'
DOCKER_CORE = "FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base # CANARY_TRIG_FROM\nCOPY . /app\n# CANARY_DOCKER_BODY\n"
DOCKER_FW = "FROM mcr.microsoft.com/dotnet/framework/aspnet:4.8 # CANARY_TRIG_FROM\nCOPY . /inetpub/wwwroot\n# CANARY_DOCKER_BODY\n"
DISLANAN = ("bin", "obj", "node_modules", ".git")
SIG = {"classic-aspnet": (1, 0, 0), "aspnet-core": (0, 1, 0), "static-iis": (0, 0, 1), "mixed": (1, 1, 0), "NOT_MEASURED": (0, 0, 0)}  # sig-classic, sig-core, sig-static FOUND mu
COOKIELESS_ACIK = ("true", "useuri", "autodetect", "usedeviceprofile")
SINIR = {"4.0": "OPEN", "4.5.2": "OPEN", "4.6": "OPEN", "4.6.1": "OPEN", "4.6.2": "REDUCED", "4.7": "REDUCED", "4.8": "REDUCED", "4.8.1": "REDUCED"}
SW = "Switch.System.IO.UseLegacyPathHandling"


def _app_settings(e, m, sw, sw_bol):
    e("  <appSettings>")
    e('    <add key="Title" value="CANARY_APPSETTING_VALUE" />')
    if sw is not None and sw_bol:
        e(f'    <add key="{SW}"', "sw"), e(f'           value="{sw}" />')
        m["sw_deger"] = "unparsed"
    elif sw is not None:
        e(f'    <add key="{SW}" value="{sw}" x="CANARY_TRIG_SW" />', "sw")
        m["sw_deger"] = sw
    e("  </appSettings>")


def _yorum(e):
    e('    <!-- <httpRuntime targetFramework="4.0" /> -->'), e("    <!--"), e('      <sessionState cookieless="UseUri" />')
    e(f'      <add key="{SW}" value="true" />'), e("    -->")


def _hr_ck(e, m, hr, ck, cok_satir, mini):
    """httpRuntime ve sessionState ogeleri (tetik satirlari kanarya tasir); mini: iki oge TEK satirda."""
    hrx = f'<httpRuntime targetFramework="{hr}" requestPathInvalidCharacters="CANARY_TRIG_HR" />' if hr is not None else ""
    ckx = f'<sessionState mode="InProc" cookieless="{ck}" sqlConnectionString="CANARY_TRIG_CK" />' if ck is not None else ""
    if mini and hr is not None and ck is not None:
        e("    " + (hrx + ckx if mini == "hr-ck" else ckx + hrx), "hr")
        m["ck"] = m["hr"]
        return
    if hr is not None:
        for x in (["    <httpRuntime", '      maxRequestLength="4096"'] if cok_satir else []):
            e(x)
        e(f'      targetFramework="{hr}" shutdownTimeout="CANARY_TRIG_HR" />' if cok_satir else "    " + hrx, "hr")
    if ck is not None:
        e("    " + ckx, "ck")


def webconfig(hr=None, ck=None, sw=None, ov=None, yorum=False, cok_satir=False, sw_bol=False, tf="4.5", co_sonra=False, mini=None):
    """Klasik web.config + {anahtar: satir_no, 'sw_deger': ..}. hr: httpRuntime targetFramework; ck: sessionState cookieless; sw: appSettings anahtari; ov: AppContextSwitchOverrides degeri
    (ikisi de varsa ILK kayit kazanir); yorum: yorum satirina alinmis ESKI ogeler; cok_satir: httpRuntime ozniteligi ayri satirda; sw_bol: anahtar adi/degeri AYRI satirlarda ('unparsed');
    tf: compilation targetFramework (None = oznitelik yok); co_sonra: compilation httpRuntime'dan SONRA; mini: 'hr-ck' | 'ck-hr' = iki oge TEK satirda (minified). Tetik satirlari kanarya tasir."""
    s, m = [], {}

    def e(x, k=None):
        s.append(x)
        if k:
            m.setdefault(k, len(s))
    e('<?xml version="1.0"?>'), e("<configuration>"), e("  <connectionStrings>")
    e('    <add name="Main" connectionString="Server=db.example.test;User Id=app;Password=CANARY_CONN_PASSWORD;" />'), e("  </connectionStrings>")
    _app_settings(e, m, sw, sw_bol)
    e('  <system.web xmlns:c="CANARY_TRIG_SYSWEB">', "sysweb")
    co = f'<compilation debug="false"{f" targetFramework={chr(34)}{tf}{chr(34)}" if tf else ""} tempDirectory="CANARY_TRIG_CO" />'
    if not co_sonra:
        e("    " + co, "co")
    if yorum:
        _yorum(e)
    _hr_ck(e, m, hr, ck, cok_satir, mini)
    if co_sonra:
        e("    " + co, "co")
    e('    <machineKey validationKey="CANARY_MACHINEKEY_VALIDATION" decryptionKey="CANARY_MACHINEKEY_DECRYPTION" validation="SHA1" />'), e("  </system.web>")
    if ov is not None:
        e("  <runtime>"), e(f'    <AppContextSwitchOverrides value="{SW}={ov}" x="CANARY_TRIG_SW" />', "sw"), e("  </runtime>")
        m.setdefault("sw_deger", ov)
    e("</configuration>")
    return chr(10).join(s) + chr(10), m


def yuzey(dosyalar):
    """Beklenen derleme yuzeyi: aspx/ascx/ashx/asmx/master/svc/cshtml/vbhtml + App_Code altindaki dosyalar + Global.asax; bin/obj/node_modules/.git (buyuk/kucuk harf fark etmez) DISLANIR."""
    n = 0
    for y in dosyalar:
        p = y.split("/")
        if {x.lower() for x in p[:-1]} & set(DISLANAN):
            continue
        n += bool(re.search(r"\.(aspx|ascx|ashx|asmx|master|svc|cshtml|vbhtml)$|(^|/)global\.asax$", y, re.I) or any(x.lower() == "app_code" for x in p[:-1]))
    return n


def _klasik(aile="classic-aspnet", onek="", rol=None, aspx=True, precompiled=False, crlf=False, utf16=False, ek=None, wcad="web.config", **wc):
    metin, m = webconfig(**wc)
    f = {wcad: metin, "Global.asax": GLOBAL, "packages.config": PACKAGES}
    if aspx:
        f.update({"Default.aspx": ASPX, "Pages/About.aspx": ASPX, "Controls/Nav.ascx": ASPX, "App_Code/Helper.cs": CS})
    if precompiled:
        f["PrecompiledApp.config"] = PRECOMP
    f.update(ek or {})
    f = {onek + y: c for y, c in f.items()}
    kanit = {"sig-classic": [f"{onek}{wcad}:{m['sysweb']}"]}
    meta = {"aile": aile, "rol": rol, "wc": True, "m": m, "hr": wc.get("hr"), "tf": wc.get("tf", "4.5"), "sw": m.get("sw_deger"), "ck": wc.get("ck"), "pre": precompiled, "yuzey": yuzey(f),
            "crlf": crlf, "utf16": utf16, "kanit": kanit, "onek": onek, "wcad": wcad}
    return f, meta


def _site(aile, dosyalar, kanit=None, rol=None, **ek):
    """Klasik web.config'siz fixture'lar (Core, Docker, statik, karma, bos). ek: nm (hepsi NOT_MEASURED beklenir), root (yok|bos|dosyasiz|tanimsiz), kardes ({yol: icerik} kardes klasor), aile_b2."""
    return dosyalar, {"aile": aile, "rol": rol, "wc": any(y.lower().endswith("web.config") for y in dosyalar), "m": {}, "kanit": kanit or {}, "yuzey": yuzey(dosyalar), "pre": False, "hr": None, "sw": None, "ck": None, **ek}


def _nm(root, dosyalar=None, **ek):
    """ROOT olculemeyen fixture'lar: B1 de B2 de (FAMILY=classic-aspnet) her kimlik NOT_MEASURED + sebep beklenir."""
    return _site("NOT_MEASURED", dosyalar or {}, root=root, nm=True, aile_b2="classic-aspnet", **ek)


def _klasik45():
    d = {"Bin/Decoy.ASPX": ASPX, "node_modules/p/Decoy.aspx": ASPX, "docs/owasp/notes.txt": "notes\n", "lib/ecpx/readme.txt": "notes\n", "rdweb-notes.md": "notes\n"}
    return _klasik(hr="4.5", ck="UseUri", ek=d)


def _core8():
    d = {"Api.csproj": sdk(), "Program.cs": PROGRAM, "appsettings.json": APPSETTINGS, "appsettings.Development.json": "{}\n", "web.config": WC_CORE, "wwwroot/css/site.css": "/* CANARY_STATIC_BODY */\n"}
    return _site("aspnet-core", d, {"sig-core": ["Api.csproj:3"]})


def _core(ad, icerik, kanit, **ek):
    return lambda: _site("aspnet-core", {ad: icerik, **ek}, {"sig-core": [kanit]})


def _karma():
    f, m = _klasik(onek="legacy/", hr="4.8")
    c, _ = _core8()
    f.update({"api/" + y: v for y, v in c.items()})
    m["kanit"] = {"sig-classic": [f"legacy/web.config:{m['m']['sysweb']}"], "sig-core": ["api/Api.csproj:3"]}
    m["aile"], m["yuzey"] = "mixed", yuzey(f)
    return f, m


def _alt_klasor(kok="4.8", alt="4.5", ad="legacy/", alt_dusuk=True):
    """Kok web.config `kok`, alt klasorde `alt`: EN DUSUK surum kazanir (muhafazakar); alt_dusuk=False iken kok dusuk olandir (beklenen yol kok)."""
    eski, me = webconfig(hr=alt)
    f, meta = _klasik(hr=kok, ek={ad + "web.config": eski})
    if alt_dusuk:
        meta.update({"hr": alt, "onek": ad, "m": {**meta["m"], "hr": me["hr"], "co": me["co"]}})
    return f, meta


def _rol(onek, ad):
    return lambda: _klasik(onek=onek, rol=ad, hr="4.5", ek={"auth/logon.aspx": ASPX})


def _kapanmamis():
    """legacy/web.config kapanmamis yorum ile httpRuntime 4.0'i gizler; kok 4.8: yorum dosyalar arasi SIZMAMALI (kok 4.8 → REDUCED)."""
    ac = '<configuration>\n<!-- never closed\n<system.web><httpRuntime targetFramework="4.0" /></system.web>\n</configuration>\n'
    return _klasik(hr="4.8", ek={"legacy/web.config": ac})


def _rol_coklu():
    return _klasik(rol="exchange-owa,rd-web-access,wsus", hr="4.5", ek={"owa/web.config": webconfig(hr="4.8")[0], "RDWeb/Pages/x.aspx": ASPX, "ClientWebService/Client.asmx": ASPX})


def _obj_git():
    t = webconfig(hr="4.0")[0]
    return _klasik(hr="4.8", ek={".git/hooks/web.config": t, "Obj/Release/web.config": t, "Obj/Site.csproj": sdk(), "Bin/Dockerfile": DOCKER_CORE, "node_modules/x/web.config": t})


KAZANAN = {"core-net9": ("net9.0", False), "core-net10": ("net10.0", False), "core-netcoreapp31": ("netcoreapp3.1", False), "core-coklu-hedef": ("net8.0;net6.0", True)}
FIXTURELER = {
    "klasik45": _klasik45,
    "klasik45-crlf": lambda: _klasik(hr="4.5", ck="UseUri", crlf=True),
    "klasik48-onderlemeli": lambda: _klasik(hr="4.8", sw="false", precompiled=True),
    "core8": _core8,
    "docker-core": lambda: _site("aspnet-core", {"Dockerfile": DOCKER_CORE}, {"sig-core": ["Dockerfile:1"]}),
    "docker-core-platform": lambda: _site("aspnet-core", {"Dockerfile.prod": "FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build # CANARY_TRIG_FROM\n"}, {"sig-core": ["Dockerfile.prod:1"]}),
    "docker-framework": lambda: _site("classic-aspnet", {"Dockerfile": DOCKER_FW}, {"sig-classic": ["Dockerfile:1"]}),
    "statik": lambda: _site("static-iis", {"web.config": WC_STATIK, "index.html": "<html>CANARY_STATIC_BODY</html>\n", "css/site.css": "body {}\n"}, {"sig-static": ["web.config"]}),
    "karma": _karma,
    "belirsiz": lambda: _site("NOT_MEASURED", {"README.md": "# notes only\n"}),
    "dislanan-tuzak": lambda: _site("NOT_MEASURED", {"README.md": "# notes only\n", "node_modules/p/web.config": webconfig(hr="4.5")[0], "bin/Global.asax": GLOBAL, "obj/Site.csproj": eski_csproj(), ".git/Dockerfile": DOCKER_FW}),
    "owa": _rol("owa/", "exchange-owa"), "rdweb": _rol("RDWeb/Pages/", "rd-web-access"), "wsus": _rol("ClientWebService/", "wsus"),
    "ecp": _rol("ecp/", "exchange-owa"), "simpleauth": _rol("SimpleAuthWebService/", "wsus"), "rol-coklu": _rol_coklu,
    "rol-kaynak-klasoru": lambda: _klasik(hr="4.5", ek={"src/ecp/Class1.cs": CS, "src/owa/Helper.cs": CS}),
    "httpruntime-yok": lambda: _klasik(),
    "hr-compilation-yok": lambda: _klasik(tf=None),
    "compilation-tek-48": lambda: _klasik(tf="4.8"),
    "compilation-hr-sonra": lambda: _klasik(hr="4.8", tf="4.5"),
    "compilation-sonra": lambda: _klasik(hr="4.8", tf="4.5", co_sonra=True),
    "switch-true": lambda: _klasik(hr="4.8", sw="true"),
    "switch-override-true": lambda: _klasik(hr="4.8", ov="true"),
    "switch-true-false": lambda: _klasik(hr="4.8", sw="true", ov="false"),
    "switch-cok-satir": lambda: _klasik(hr="4.8", sw="true", sw_bol=True),
    "hr-bozuk": lambda: _klasik(hr="net48"),
    "alt-klasor-eski": _alt_klasor,
    "alt-klasor-yuksek": lambda: _alt_klasor("4.5", "4.8", "a/", False),
    "yorum-satirli": lambda: _klasik(hr="4.8", yorum=True),
    "kapanmamis-yorum": _kapanmamis,
    "coklu-satir": lambda: _klasik(hr="4.5", cok_satir=True, ck="UseCookies"),
    "minified-hr-ck": lambda: _klasik(hr="4.5", ck="UseUri", mini="hr-ck"),
    "minified-ck-hr": lambda: _klasik(hr="4.5", ck="AutoDetect", mini="ck-hr"),
    "klasik-ile-net8-kutuphane": lambda: _klasik(hr="4.8", ek={"Lib/Lib.csproj": sdk(web=False)}),
    "klasik-webconfigsiz": lambda: _site("classic-aspnet", {"Site.csproj": eski_csproj(), "Default.aspx": ASPX}, {"sig-classic": ["Site.csproj:4"]}),
    "klasik-sdk-net48": lambda: _site("classic-aspnet", {"Site.csproj": sdk("net48", web=False).replace("</PropertyGroup>", '</PropertyGroup>\n  <ItemGroup><Reference Include="System.Web" /></ItemGroup>')}, {"sig-classic": ["Site.csproj:3"]}),
    "klasik-aspx-yalniz": lambda: _site("classic-aspnet", {"Default.aspx": ASPX}, {"sig-classic": ["Default.aspx"]}),
    "klasik-global-yalniz": lambda: _site("classic-aspnet", {"Global.asax": GLOBAL}, {"sig-classic": ["Global.asax"]}),
    "klasik-buyuk-harf": lambda: _klasik(hr="4.5", wcad="Web.config", aspx=False, ek={"DEFAULT.ASPX": ASPX, "PAGES/ABOUT.ASPX": ASPX}),
    "klasik-bosluklu": lambda: _klasik(onek="Site Name/", hr="4.5", ck="UseUri"),
    "klasik-utf16": lambda: _klasik(hr="4.5", ck="UseUri", utf16=True),
    "klasik-obj-git-tuzak": _obj_git,
    "yuzey-ashx-asmx": lambda: _klasik(hr="4.8", aspx=False, ek={"x.ashx": ASPX, "y.asmx": ASPX}),
    "konsol-net48": lambda: _site("NOT_MEASURED", {"App.csproj": eski_csproj(web=False), "Program.cs": CS, "packages.config": PACKAGES}),
    "konsol-net8": lambda: _site("NOT_MEASURED", {"Tool.csproj": sdk(web=False), "Program.cs": KONSOL, "appsettings.json": APPSETTINGS}),
    "core-webconfig-yalniz": lambda: _site("aspnet-core", {"web.config": WC_CORE}, {"sig-core": ["web.config:7"]}),
    "core-program-yalniz": lambda: _site("aspnet-core", {"Program.cs": PROGRAM, "appsettings.json": APPSETTINGS}, {"sig-core": ["Program.cs:2"]}),
    **{ad: _core("Api.csproj", sdk(tf, tfs=tfs), "Api.csproj:3") for ad, (tf, tfs) in KAZANAN.items()},
    "statik-js": lambda: _site("static-iis", {"web.config": WC_STATIK, "app.js": "var a = 1;\n"}, {"sig-static": ["web.config"]}),
    "statik-yorumlu-systemweb": lambda: _site("static-iis", {"web.config": WC_YORUM, "index.html": "<html>CANARY_STATIC_BODY</html>\n"}, {"sig-static": ["web.config"]}),
    "webconfig-yalniz": lambda: _site("NOT_MEASURED", {"web.config": WC_STATIK}),
    "kardes-tuzak": lambda: _site("NOT_MEASURED", {"README.md": "# notes only\n"}, kardes=_klasik(hr="4.0")[0], aile_b2="classic-aspnet"),
    "root-yok": lambda: _nm("yok"), "root-bos": lambda: _nm("bos"), "root-dosyasiz": lambda: _nm("dosyasiz"),
    "root-yalniz-bin": lambda: _nm("", {"bin/App.txt": "x\n", "obj/x.txt": "x\n"}),
    "root-tanimsiz": lambda: _nm("tanimsiz", _klasik(hr="4.0")[0]),
    **{f"sinir-{v}": (lambda v=v: _klasik(hr=v, ck="UseCookies")) for v in SINIR},
    **{f"cookieless-{c.lower()}": (lambda c=c: _klasik(hr="4.8", ck=c)) for c in ("AutoDetect", "UseDeviceProfile", "true")},
}


# ---- metin esikleri (esikler.md §3 + EK 2): bolum basliklari, belirtecler, kilit cumleler (belirtec kumeleri; "a|b" = herhangi biri) ----
BASLIK = {"y1": {"tr": "## T2a — .NET / ASP.NET / IIS imzası", "en": "## T2a — .NET / ASP.NET / IIS signature"},
          "y2": {"tr": "### 2.2 .NET projesi: çalışma zamanı ve paket denetimi (v2.16.0)", "en": "### 2.2 .NET project: runtime and package audit (v2.16.0)"},
          "y3": {"tr": "### 2.2.1 NemesIIS sınıfı ön koşul denetimi", "en": "### 2.2.1 NemesIIS-class precondition audit"}}
DOSYA = {"y1": "triyaj-ve-kapsam.md", "y2": "kod-inceleme-guvenlik.md", "y3": "kod-inceleme-guvenlik.md"}
BETIK = {"y1": "dotnet-triyaj.sh", "y3": "dotnet-onkosul.sh"}
BELIRTEC = {"y1": {"*": ("*.csproj", "*.sln", "packages.config", "packages.lock.json", "web.config", "Global.asax", "*.aspx", "*.ascx", "*.ashx", "*.asmx", "App_Code", "appsettings", "Sdk.Web",
                         "PrecompiledApp.config", "mcr.microsoft.com/dotnet/", "OWA", "RD Web Access", "WSUS", "ASP.NET Core", "<system.web>", "<aspNetCore>"),
                   "tr": ("klasik ASP.NET", "statik IIS", "ÖLÇÜLEMEDİ", "sebep", "T2 .NET: HAYIR"), "en": ("classic ASP.NET", "static-only IIS", "NOT MEASURED", "reason", "T2 .NET: NO")},
            "y2": {"*": ("TargetFramework", "packages.config", "packages.lock.json", "PackageReference", "System.Web.dll", "Get-HotFix", "NuGet"), "tr": ("indirme",), "en": ("download",)},
            "y3": {"*": ("UseLegacyPathHandling", "httpRuntime", "4.6.2", "PrecompiledApp.config", "cookieless", "advisory", "compilation", "needs_validation"), "tr": (), "en": ()}}
KILIT = {"L1": ("y3", {"tr": (".NET 5", "etkilenmez|etkilenmiyor"), "en": (".NET 5", "not affected|unaffected|not vulnerable|outside this class")}),
         "L2": ("y3", {"tr": ("varsayılan", "sunucu düzeyi", "ÖLÇÜLEMEDİ"), "en": ("default", "server level|server-level|server-wide", "NOT MEASURED")}),
         "L3": ("y3", {"tr": ("Windows toplu güncelleme", "ayrı"), "en": ("Windows cumulative update|Windows rollup", "separate|distinct|independent")}),
         "L4": ("y3", {"tr": ("machineKey", "yenile"), "en": ("machineKey", "rotate|renew|regenerate|replace")}),
         "L5": ("y2", {"tr": ("System.Web.dll", "Get-HotFix", "ÖLÇÜLEMEDİ", "tek başına"), "en": ("System.Web.dll", "Get-HotFix", "NOT MEASURED", "alone")}),
         "L6": ("y3", {"tr": ("PoC", "ön koşul", "istismar"), "en": ("PoC", "precondition|pre-condition|prerequisite", "exploit")})}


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
            b = icerik.encode("utf-16" if meta.get("utf16") and yol.lower().endswith("web.config") else "utf-8")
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
    if meta["wc"]:
        return {**b, **_b2_web(meta)}
    return {**b, **{k: ("NOT_MEASURED", []) for k in ("target-framework", "legacy-path-handling", "legacy-switch", "cookieless-session")}}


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
