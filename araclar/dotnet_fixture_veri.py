#!/usr/bin/env python3
"""dotnet_fixture_veri.py — v2.16.1 Y2: dotnet_fixture.py'nin VERI parcasi (400 satir tavani icin bolundu, davranis DEGISMEZ): sabit govdeler (ASPX, GLOBAL, CS, ...), web.config/csproj kurucu islevleri,
KLASIK + FIXTURELER tablolari. Saf (yalniz standart kutuphane), baska araca bagimli degil; dotnet_fixture.py bunlari ayni adlarla ice aktarir (F.FIXTURELER vb. disaridan eskisi gibi erisilir)."""
import re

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


def eski_csproj(web=True, ozellik="", oge=""):
    """Eski biçim csproj; TargetFrameworkVersion satiri 4 (tetik satiri; kanarya icinde). web: System.Web basvurusu (sunucu kaniti); ozellik / oge: ek PropertyGroup / ItemGroup satiri (proje turu GUID'i, UseIISExpress, paket)."""
    grup = ('  </PropertyGroup>\n  <ItemGroup>\n    <Reference Include="System.Web" />\n  </ItemGroup>\n' if web else
            '    <OutputType>WinExe</OutputType>\n  </PropertyGroup>\n' + (f'  <ItemGroup>\n    {oge}\n  </ItemGroup>\n' if oge else ''))
    return ('<?xml version="1.0" encoding="utf-8"?>\n<Project ToolsVersion="15.0">\n  <PropertyGroup>\n    <TargetFrameworkVersion>v4.8</TargetFrameworkVersion><Note>CANARY_TRIG_CSPROJ</Note>\n'
            + (f'    {ozellik}\n' if ozellik else '') + grup + '</Project>\n')


APPSETTINGS = '{\n  "ConnectionStrings": { "Main": "Server=db.example.test;Password=CANARY_APPSETTINGS_SECRET" }\n}\n'
PROGRAM = '// CANARY_PROGRAM_BODY\nvar app = WebApplication.CreateBuilder(args).Build(); // CANARY_TRIG_PROGRAM\napp.Run();\n'
KONSOL = 'var host = Host.CreateApplicationBuilder(args); // CANARY_PROGRAM_BODY\nhost.Build().Run();\n'
WC_CORE = ('<?xml version="1.0" encoding="utf-8"?>\n<configuration>\n  <system.webServer>\n    <handlers>\n      <add name="aspNetCore" path="*" verb="*" modules="AspNetCoreModuleV2" />\n'
           '    </handlers>\n    <aspNetCore processPath="dotnet" arguments=".\\Api.dll" hostingModel="inprocess" stdoutLogFile="CANARY_TRIG_ASPNETCORE" />\n  </system.webServer>\n</configuration>\n')
WC_STATIK = '<?xml version="1.0"?>\n<configuration>\n  <system.webServer>\n    <staticContent>\n      <mimeMap fileExtension=".json" mimeType="application/json" />\n    </staticContent>\n  </system.webServer>\n</configuration>\n'
WC_YORUM = '<?xml version="1.0"?>\n<configuration>\n  <!-- <system.web> <compilation targetFramework="4.0" /> -->\n  <system.webServer><staticContent /></system.webServer>\n</configuration>\n'
WC_YORUM_COK = '<?xml version="1.0"?>\n<configuration>\n  <!--\n  <system.web>\n    <compilation targetFramework="4.0" />\n  </system.web>\n  -->\n  <system.webServer><staticContent /></system.webServer>\n</configuration>\n'
RC_CORE = '{\n  "runtimeOptions": {\n    "framework": { "name": "Microsoft.AspNetCore.App", "version": "8.0.0" }\n  }\n}\n'  # eslesen satir 3
DEPS_ASP = '{\n  "libraries": {\n    "Microsoft.AspNetCore.Http/2.2.0": { "type": "package" }\n  }\n}\n'  # eslesen satir 3
HTML = "<html>CANARY_STATIC_BODY</html>\n"
DOCKER_CORE = "FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base # CANARY_TRIG_FROM\nCOPY . /app\n# CANARY_DOCKER_BODY\n"
DOCKER_FW = "FROM mcr.microsoft.com/dotnet/framework/aspnet:4.8 # CANARY_TRIG_FROM\nCOPY . /inetpub/wwwroot\n# CANARY_DOCKER_BODY\n"
DISLANAN = ("bin", "obj", "node_modules", ".git")
SIG = {"classic-aspnet": (1, 0, 0), "aspnet-core": (0, 1, 0), "static-iis": (0, 0, 1), "mixed": (1, 1, 0), "NOT_MEASURED": (0, 0, 0)}  # sig-classic, sig-core, sig-static FOUND mu
COOKIELESS_ACIK = ("true", "useuri", "autodetect", "usedeviceprofile")
SINIR = {"4.0": "OPEN", "4.5.2": "OPEN", "4.6": "OPEN", "4.6.1": "OPEN", "4.6.2": "REDUCED", "4.7": "REDUCED", "4.8": "REDUCED", "4.8.1": "REDUCED"}
SW = "Switch.System.IO.UseLegacyPathHandling"
NO, PJ, WO = "(T2 .NET: NO)", "project or package file", "web.config without a classic, Core or static-content signature"  # family: NOT_MEASURED sebep dizgeleri (yalniz NO olumsuz sonuc)


def _prog(govde):
    """Program.cs: WebApplication. / Microsoft.AspNetCore YOK, yalniz TEK web kurucusu imzasi (satir 2)."""
    return f"// CANARY_PROGRAM_BODY\nvar b = new B(); b.{govde}; // CANARY_TRIG_PROGRAM\n"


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


def webconfig(hr=None, ck=None, sw=None, ov=None, yorum=False, cok_satir=False, sw_bol=False, tf="4.5", co_sonra=False, mini=None, tuzak=False, metin=False, bicim=None):
    """Klasik web.config + {anahtar: satir_no, 'sw_deger': ..}. hr: httpRuntime targetFramework; ck: sessionState cookieless; sw: appSettings anahtari; ov: AppContextSwitchOverrides degeri
    (ikisi de varsa ILK kayit kazanir); yorum: yorum satirina alinmis ESKI ogeler; cok_satir: httpRuntime ozniteligi ayri satirda; sw_bol: anahtar adi/degeri AYRI satirlarda ('unparsed');
    tf: compilation targetFramework (None = oznitelik yok); co_sonra: compilation httpRuntime'dan SONRA; mini: 'hr-ck' | 'ck-hr' = iki oge TEK satirda (minified); tuzak: `<httpRuntimeX>` / `<compilationX>` / `<sessionStateX>` benzer-etiket tuzaklari; metin: httpRuntime'dan sonra oge DISI satir; bicim: 'tek' = tek tirnakli oznitelik, 'esit' = '=' etrafinda bosluk. Tetik satirlari kanarya tasir."""
    s, m = [], {}

    def e(x, k=None):
        s.append(x)
        if k:
            m.setdefault(k, len(s))
    e('<?xml version="1.0"?>'), e("<configuration>"), e("  <connectionStrings>")
    e('    <add name="Main" connectionString="Server=db.example.test;User Id=app;Password=CANARY_CONN_PASSWORD;" />'), e("  </connectionStrings>")
    _app_settings(e, m, sw, sw_bol)
    e('  <system.web xmlns:c="CANARY_TRIG_SYSWEB">', "sysweb")
    if tuzak:
        e('    <httpRuntimeX targetFramework="4.0" />'), e('    <compilationX targetFramework="4.0" />'), e('    <sessionStateX cookieless="UseUri" />')
    co = f'<compilation debug="false"{f" targetFramework={chr(34)}{tf}{chr(34)}" if tf else ""} tempDirectory="CANARY_TRIG_CO" />'
    if not co_sonra:
        e("    " + co, "co")
    if yorum:
        _yorum(e)
    _hr_ck(e, m, hr, ck, cok_satir, mini)
    if metin:
        e('    targetFramework="4.0"')
    if co_sonra:
        e("    " + co, "co")
    e('    <machineKey validationKey="CANARY_MACHINEKEY_VALIDATION" decryptionKey="CANARY_MACHINEKEY_DECRYPTION" validation="SHA1" />'), e("  </system.web>")
    if ov is not None:
        e("  <runtime>"), e(f'    <AppContextSwitchOverrides value="{SW}={ov}" x="CANARY_TRIG_SW" />', "sw"), e("  </runtime>")
        m.setdefault("sw_deger", ov)
    e("</configuration>")
    cikti = chr(10).join(s) + chr(10)
    if bicim:
        cikti = cikti.replace(f'<httpRuntime targetFramework="{hr}"', f"<httpRuntime targetFramework='{hr}'" if bicim == "tek" else f'<httpRuntime targetFramework = "{hr}"')
        cikti = cikti.replace(f'cookieless="{ck}"', f"cookieless='{ck}'") if bicim == "tek" else cikti
    return cikti, m


def yuzey(dosyalar):
    """Beklenen derleme yuzeyi: aspx/ascx/ashx/asmx/master/svc/cshtml/vbhtml + App_Code altindaki dosyalar + Global.asax; bin/obj/node_modules/.git (buyuk/kucuk harf fark etmez) DISLANIR."""
    n = 0
    for y in dosyalar:
        p = y.split("/")
        if {x.lower() for x in p[:-1]} & set(DISLANAN):
            continue
        n += bool(re.search(r"\.(aspx|ascx|ashx|asmx|master|svc|cshtml|vbhtml)$|(^|/)global\.asax$", y, re.I) or any(x.lower() == "app_code" for x in p[:-1]))
    return n


def _klasik(aile="classic-aspnet", onek="", rol=None, aspx=True, precompiled=False, crlf=False, utf16=False, ek=None, wcad="web.config", utf16be=False, bom=False, **wc):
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
            "crlf": crlf, "utf16": utf16, "utf16be": utf16be, "bom": bom, "kanit": kanit, "onek": onek, "wcad": wcad}
    return f, meta


def _site(aile, dosyalar, kanit=None, rol=None, **ek):
    """Klasik web.config'siz fixture'lar (Core, Docker, statik, karma, bos). ek: nm (hepsi NOT_MEASURED beklenir), root (yok|bos|dosyasiz|tanimsiz), kardes ({yol: icerik} kardes klasor), aile_b2."""
    return dosyalar, {"aile": aile, "rol": rol, "wc": any(y.lower().endswith("web.config") for y in dosyalar), "m": {}, "kanit": kanit or {}, "yuzey": yuzey(dosyalar), "pre": False, "hr": None, "sw": None, "ck": None, **ek}

def _nm(root, dosyalar=None, **ek):
    """ROOT olculemeyen fixture'lar: B1 de B2 de (FAMILY=classic-aspnet) her kimlik NOT_MEASURED + sebep beklenir."""
    return _site("NOT_MEASURED", dosyalar or {}, root=root, nm=True, aile_b2="classic-aspnet", **ek)

def _core8():
    d = {"Api.csproj": sdk(), "Program.cs": PROGRAM, "appsettings.json": APPSETTINGS, "appsettings.Development.json": "{}\n", "web.config": WC_CORE, "wwwroot/css/site.css": "/* CANARY_STATIC_BODY */\n"}
    return _site("aspnet-core", d, {"sig-core": ["Api.csproj:3"]})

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

def _okuyamaz(kuruculu, yollar, b1x=None, **ek):
    """Okunamayan yol fixture'i (POSIX + root olmayan; baska yerde ATLANDI(platform)): `yollar` kurulumdan SONRA chmod 0 olur; b1x: B1 beklenti ezmeleri; un: B2'de okunamayan dosya var."""
    d, m = kuruculu()
    m.update({"chmod": yollar, "un": True, "b1x": b1x or {}, **ek})
    return d, m


NMU = ("NOT_MEASURED", ["unreadable"])
KARDES = {"legacy/web.config": webconfig(sw="true")[0]}
CHMOD_GEREKEN = frozenset({"oku-yok-webconfig", "oku-yok-kardes", "oku-yok-kardes-open", "oku-yok-kardes-false", "oku-yok-dizin", "oku-yok-dizin-statik"})
KAZANAN = {"core-net9": ("net9.0", False), "core-net10": ("net10.0", False), "core-netcoreapp31": ("netcoreapp3.1", False), "core-coklu-hedef": ("net8.0;net6.0", True)}
AC = '<configuration>\n<!-- never closed\n<system.web><httpRuntime targetFramework="4.0" /></system.web>\n</configuration>\n'  # kapanmamis yorum httpRuntime 4.0'i gizler; kok 4.8: yorum dosyalar arasi SIZMAMALI
T40, ROL = webconfig(hr="4.0")[0], dict(hr="4.5", ek={"auth/logon.aspx": ASPX})
KLASIK = {"klasik45": dict(hr="4.5", ck="UseUri", ek={"Bin/Decoy.ASPX": ASPX, "node_modules/p/Decoy.aspx": ASPX, "docs/owasp/notes.txt": "notes\n", "lib/ecpx/readme.txt": "notes\n", "rdweb-notes.md": "notes\n"}),
          "kapanmamis-yorum": dict(hr="4.8", ek={"legacy/web.config": AC}), "owa": dict(onek="owa/", rol="exchange-owa", **ROL), "rdweb": dict(onek="RDWeb/Pages/", rol="rd-web-access", **ROL),
          "wsus": dict(onek="ClientWebService/", rol="wsus", **ROL), "ecp": dict(onek="ecp/", rol="exchange-owa", **ROL), "simpleauth": dict(onek="SimpleAuthWebService/", rol="wsus", **ROL),
          "rol-coklu": dict(rol="exchange-owa,rd-web-access,wsus", hr="4.5", ek={"owa/web.config": webconfig(hr="4.8")[0], "RDWeb/Pages/x.aspx": ASPX, "ClientWebService/Client.asmx": ASPX}),
          "klasik-obj-git-tuzak": dict(hr="4.8", ek={".git/hooks/web.config": T40, "Obj/Release/web.config": T40, "Obj/Site.csproj": sdk(), "Bin/Dockerfile": DOCKER_CORE, "node_modules/x/web.config": T40}),
          "klasik45-crlf": dict(hr="4.5", ck="UseUri", crlf=True), "klasik48-onderlemeli": dict(hr="4.8", sw="false", precompiled=True),
    "rol-kaynak-klasoru": dict(hr="4.5", ek={"src/ecp/Class1.cs": CS, "src/owa/Helper.cs": CS}), "httpruntime-yok": {}, "hr-compilation-yok": dict(tf=None), "compilation-tek-48": dict(tf="4.8"),
    "compilation-hr-sonra": dict(hr="4.8", tf="4.5"), "compilation-sonra": dict(hr="4.8", tf="4.5", co_sonra=True), "switch-true": dict(hr="4.8", sw="true"),
    "switch-override-true": dict(hr="4.8", ov="true"), "switch-true-false": dict(hr="4.8", sw="true", ov="false"), "switch-cok-satir": dict(hr="4.8", sw="true", sw_bol=True),
    "hr-bozuk": dict(hr="net48"), "yorum-satirli": dict(hr="4.8", yorum=True), "coklu-satir": dict(hr="4.5", cok_satir=True, ck="UseCookies"),
    "minified-hr-ck": dict(hr="4.5", ck="UseUri", mini="hr-ck"), "minified-ck-hr": dict(hr="4.5", ck="AutoDetect", mini="ck-hr"),
    "klasik-ile-net8-kutuphane": dict(hr="4.8", ek={"Lib/Lib.csproj": sdk(web=False)}),
    "klasik-buyuk-harf": dict(hr="4.5", wcad="Web.config", aspx=False, ek={"DEFAULT.ASPX": ASPX, "PAGES/ABOUT.ASPX": ASPX}), "klasik-bosluklu": dict(onek="Site Name/", hr="4.5", ck="UseUri"),
    "klasik-utf16": dict(hr="4.5", ck="UseUri", utf16=True), "yuzey-ashx-asmx": dict(hr="4.8", aspx=False, ek={"x.ashx": ASPX, "y.asmx": ASPX, "z.master": ASPX, "w.svc": ASPX}),
    "yuzey-cshtml": dict(hr="4.8", aspx=False, ek={"Views/Index.cshtml": ASPX, "Views/Mail.vbhtml": ASPX}), "klasik-utf16-be": dict(hr="4.5", ck="UseUri", utf16be=True),
    "klasik-bom": dict(hr="4.5", ck="UseUri", bom=True), "klasik-tek-tirnak": dict(hr="4.5", ck="UseUri", bicim="tek"), "klasik-esit-bosluk": dict(hr="4.5", ck="UseUri", bicim="esit"),
    "hr-benzer-etiket": dict(tf="4.8", tuzak=True), "hr-sonrasi-metin": dict(hr="4.8", metin=True), "compilation-bozuk": dict(tf="net48"), "hr-degisken": dict(hr="$(Tf)"), "hr-bos": dict(hr=""),
    "hr-bosluk-basta": dict(hr=" 4.5"),}
FIXTURELER = {
    **{ad: (lambda kw=kw: _klasik(**kw)) for ad, kw in KLASIK.items()},
    "core8": _core8,
    "docker-core": lambda: _site("aspnet-core", {"Dockerfile": DOCKER_CORE}, {"sig-core": ["Dockerfile:1"]}),
    "docker-core-platform": lambda: _site("aspnet-core", {"Dockerfile.prod": "FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build # CANARY_TRIG_FROM\n"}, {"sig-core": ["Dockerfile.prod:1"]}),
    "docker-framework": lambda: _site("classic-aspnet", {"Dockerfile": DOCKER_FW}, {"sig-classic": ["Dockerfile:1"]}),
    "statik": lambda: _site("static-iis", {"web.config": WC_STATIK, "index.html": "<html>CANARY_STATIC_BODY</html>\n", "css/site.css": "body {}\n"}, {"sig-static": ["web.config"]}),
    "karma": _karma,
    "belirsiz": lambda: _site("NOT_MEASURED", {"README.md": "# notes only\n"}, sebep=NO),
    "dislanan-tuzak": lambda: _site("NOT_MEASURED", {"README.md": "# notes only\n", "node_modules/p/web.config": webconfig(hr="4.5")[0], "bin/Global.asax": GLOBAL, "obj/Site.csproj": eski_csproj(), ".git/Dockerfile": DOCKER_FW}, sebep=NO),
    "alt-klasor-eski": _alt_klasor,
    "alt-klasor-yuksek": lambda: _alt_klasor("4.5", "4.8", "a/", False),
    "klasik-webconfigsiz": lambda: _site("classic-aspnet", {"Site.csproj": eski_csproj(), "Default.aspx": ASPX}, {"sig-classic": ["Site.csproj:4"]}),
    "klasik-sdk-net48": lambda: _site("classic-aspnet", {"Site.csproj": sdk("net48", web=False).replace("</PropertyGroup>", '</PropertyGroup>\n  <ItemGroup><Reference Include="System.Web" /></ItemGroup>')}, {"sig-classic": ["Site.csproj:3"]}),
    "klasik-aspx-yalniz": lambda: _site("classic-aspnet", {"Default.aspx": ASPX}, {"sig-classic": ["Default.aspx"]}),
    "klasik-global-yalniz": lambda: _site("classic-aspnet", {"Global.asax": GLOBAL}, {"sig-classic": ["Global.asax"]}),
    "konsol-net48": lambda: _site("NOT_MEASURED", {"App.csproj": eski_csproj(web=False), "Program.cs": CS, "packages.config": PACKAGES}, sebep=PJ),
    "konsol-net8": lambda: _site("NOT_MEASURED", {"Tool.csproj": sdk(web=False), "Program.cs": KONSOL, "appsettings.json": APPSETTINGS}, sebep=PJ),
    "core-webconfig-yalniz": lambda: _site("aspnet-core", {"web.config": WC_CORE}, {"sig-core": ["web.config:7"]}),
    "core-program-yalniz": lambda: _site("aspnet-core", {"Program.cs": PROGRAM, "appsettings.json": APPSETTINGS}, {"sig-core": ["Program.cs:2"]}),
    **{ad: (lambda tf=tf, tfs=tfs: _site("aspnet-core", {"Api.csproj": sdk(tf, tfs=tfs)}, {"sig-core": ["Api.csproj:3"]})) for ad, (tf, tfs) in KAZANAN.items()},
    "statik-js": lambda: _site("static-iis", {"web.config": WC_STATIK, "app.js": "var a = 1;\n"}, {"sig-static": ["web.config"]}),
    "statik-yorumlu-systemweb": lambda: _site("static-iis", {"web.config": WC_YORUM, "index.html": "<html>CANARY_STATIC_BODY</html>\n"}, {"sig-static": ["web.config"]}),
    "webconfig-yalniz": lambda: _site("NOT_MEASURED", {"web.config": WC_STATIK}, sebep=WO),
    "kardes-tuzak": lambda: _site("NOT_MEASURED", {"README.md": "# notes only\n"}, kardes=_klasik(hr="4.0")[0], aile_b2="classic-aspnet", sebep=NO),
    "root-yok": lambda: _nm("yok"), "root-bos": lambda: _nm("bos"), "root-dosyasiz": lambda: _nm("dosyasiz"),
    "root-yalniz-bin": lambda: _nm("", {"bin/App.txt": "x\n", "obj/x.txt": "x\n"}),
    "root-tanimsiz": lambda: _nm("tanimsiz", _klasik(hr="4.0")[0]),
    # ---- v2.16.0 W5: imza kollari, okuma/ayrisma sinirlari (V1-02/04/06/08, V5-01/02)
    "core-yayin-linux": lambda: _site("aspnet-core", {"App.dll": "x\n", "App.deps.json": "{}\n", "App.runtimeconfig.json": RC_CORE, "appsettings.json": APPSETTINGS}, {"sig-core": ["App.runtimeconfig.json:3"]}),
    "core-yayin-deps": lambda: _site("aspnet-core", {"App.deps.json": DEPS_ASP, "appsettings.json": APPSETTINGS}, {"sig-core": ["App.deps.json:3"]}),
    "yayin-net-yalniz": lambda: _site("NOT_MEASURED", {"App.dll": "x\n", "App.deps.json": "{}\n", "App.runtimeconfig.json": RC_CORE.replace("AspNetCore", "NETCore"), "appsettings.json": APPSETTINGS}, sebep=PJ),
    "appsettings-yalniz": lambda: _site("NOT_MEASURED", {"appsettings.json": APPSETTINGS, "appsettings.Development.json": "{}\n"}, sebep="appsettings only: runtime unknown"),
    "sln-yalniz": lambda: _site("NOT_MEASURED", {"App.sln": "x\n"}, sebep=PJ), "packages-lock-yalniz": lambda: _site("NOT_MEASURED", {"packages.lock.json": "{}\n"}, sebep=PJ),
    "statik-php": lambda: _site("NOT_MEASURED", {"web.config": WC_STATIK, "index.php": "<?php\n", "style.css": "body {}\n"}, sebep="other server code (index.php)"),
    "statik-asp": lambda: _site("NOT_MEASURED", {"web.config": WC_STATIK, "default.asp": "x\n", "app.js": "var a = 1;\n"}, sebep="other server code (default.asp)"),
    "webconfig-yorum-yalniz": lambda: _site("NOT_MEASURED", {"web.config": WC_YORUM}, sebep=WO),
    "statik-yorum-cok-satir": lambda: _site("static-iis", {"web.config": WC_YORUM_COK, "index.html": HTML}, {"sig-static": ["web.config"]}),
    "klasik-csproj-guid": lambda: _site("classic-aspnet", {"Site.csproj": eski_csproj(False, "<ProjectTypeGuids>{349C5851-65DF-11DA-9384-00065B846F21}</ProjectTypeGuids>")}, {"sig-classic": ["Site.csproj:4"]}),
    "klasik-iisexpress": lambda: _site("classic-aspnet", {"Site.csproj": eski_csproj(False, "<UseIISExpress>true</UseIISExpress>")}, {"sig-classic": ["Site.csproj:4"]}),
    "klasik-aspnet-paket": lambda: _site("classic-aspnet", {"Site.csproj": eski_csproj(False, "", '<PackageReference Include="Microsoft.AspNet.Mvc" Version="5.2.9" />')}, {"sig-classic": ["Site.csproj:4"]}),
    "klasik-master-yalniz": lambda: _site("classic-aspnet", {"Site.master": ASPX}, {"sig-classic": ["Site.master"]}), "klasik-svc-yalniz": lambda: _site("classic-aspnet", {"Service.svc": ASPX}, {"sig-classic": ["Service.svc"]}),
    **{f"core-program-{ad}": (lambda g=g: _site("aspnet-core", {"Program.cs": _prog(g)}, {"sig-core": ["Program.cs:2"]})) for ad, g in (("usestartup", "UseStartup<Startup>()"), ("configurewebhost", "ConfigureWebHost(x => { })"), ("usekestrel", "UseKestrel()"))},
    "hr-bozuk-kardes": lambda: _alt_klasor("4.8", "$(Tf)", "a/"), "hr-bozuk-kardes-eski": lambda: _alt_klasor("4.5", "$(Tf)", "a/", False),
    "oku-yok-webconfig": lambda: _okuyamaz(lambda: _site("NOT_MEASURED", {"web.config": WC_CORE, "index.html": "<html/>\n"}, wc=False, aile_b2="classic-aspnet", sebep="unreadable"), ["web.config"], {"sig-classic": NMU, "sig-core": NMU, "sig-static": NMU}),
    "oku-yok-kardes": lambda: _okuyamaz(lambda: _klasik(hr="4.8", ek=KARDES), ["legacy/web.config"], {"sig-core": NMU, "sig-static": NMU}),
    "oku-yok-kardes-open": lambda: _okuyamaz(lambda: _klasik(hr="4.5", ek=KARDES), ["legacy/web.config"], {"sig-core": NMU, "sig-static": NMU}),
    "oku-yok-kardes-false": lambda: _okuyamaz(lambda: _klasik(hr="4.5", sw="false", ek=KARDES), ["legacy/web.config"], {"sig-core": NMU, "sig-static": NMU}),
    "oku-yok-dizin": lambda: _okuyamaz(lambda: _klasik(hr="4.8", ek=KARDES), ["legacy"], {"sig-core": NMU, "sig-static": NMU, "role": NMU}),
    "oku-yok-dizin-statik": lambda: _okuyamaz(lambda: _site("NOT_MEASURED", {"web.config": WC_STATIK, "index.html": HTML, "sub/x.txt": "x\n"}, wc=False, sebep="unreadable"), ["sub"], {k: NMU for k in ("sig-classic", "sig-core", "sig-static", "role")}),
    **{f"sinir-{v}": (lambda v=v: _klasik(hr=v, ck="UseCookies")) for v in SINIR},
    **{f"cookieless-{c.lower()}": (lambda c=c: _klasik(hr="4.8", ck=c)) for c in ("AutoDetect", "UseDeviceProfile", "true")},
}
