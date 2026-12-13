#!/usr/bin/env python3
"""iis_fixture.py — v2.16.0 IIS olay izi (iis-olay-izi.sh, iis_oynat.py) icin SAHTE + ANONIM fixture kurucusu: `temiz` / `kirli` web koku kopyasi + IIS yapilandirmasi + gorev XML'leri
(biri UTF-16LE+CRLF, gercek Windows disa aktarimi gibi) + servis CSV + Windows\\Temp + ProgramData + Temporary ASP.NET Files. Gercek site/IP/kisi verisi YOK: alan `example.test`, kanarya `CANARY_*`.
Her alt denetim icin kirli agacta TAM BIR isaret vardir (mtime `os.utime` ile SINCE oncesi/sonrasi). Yalniz standart kutuphane. Dosyalar bir `kok` dizinine yazilir (cagiran: calisma_yeri.gecici_dizin)."""
import os
import subprocess
import time
from pathlib import Path

ESKI = time.mktime((2026, 1, 1, 12, 0, 0, 0, 0, -1))
YENI = time.mktime((2026, 9, 10, 12, 0, 0, 0, 0, -1))
SINCE = "2026-09-01"
ENV = ("ROOT", "SINCE", "TEMPASP", "IISCONF", "TASKS", "SERVICES", "WTEMP", "PDATA")  # betigin okudugu girdi degiskenleri (fixture kosusunda kabuktan TEMIZLENIR)
KANARYA = ("CANARY_ASPX_BODY", "CANARY_ASHX_BODY", "CANARY_APPCODE_BODY", "CANARY_MACHINEKEY", "CANARY_CONNPWD", "CANARY_TASK_ARG", "CANARY_MODTYPE", "CANARY_SVC_NAME", "CANARY_WTEMP_BODY", "CANARY_PDATA_BODY")
CONFIG_BEKLENEN = ("v1/web.config:4", "v2/web.config:4", "v3/web.config:4", "v4/web.config:4", "v5/web.config:4")
WEB_CONFIG = ('<?xml version="1.0" encoding="utf-8"?>\n<configuration>\n  <connectionStrings>\n    <add name="Main" connectionString="Server=db.example.test;User Id=app;Password=CANARY_CONNPWD;" />\n'
              '  </connectionStrings>\n  <system.web>\n    <compilation targetFramework="4.8" />\n    <httpRuntime targetFramework="4.8" />\n'
              '    <machineKey validationKey="CANARY_MACHINEKEY" decryptionKey="CANARY_MACHINEKEY" validation="HMACSHA256" />\n  </system.web>\n</configuration>\n')
APPHOST_TEMIZ = ('<?xml version="1.0" encoding="UTF-8"?>\n<configuration>\n  <system.webServer>\n    <globalModules>\n      <add name="HttpCacheModule" image="%IIS_BIN%\\cachhttp.dll" />\n'
                 '      <add name="ManagedEngine64" image="%SystemRoot%\\Microsoft.NET\\Framework64\\v4.0.30319\\webengine4.dll" preCondition="integratedMode" />\n'
                 '      <add name="WinAuth" image="%ProgramFiles%\\IIS\\Windows Authentication\\authsspi.dll" />\n    </globalModules>\n    <handlers>\n'
                 '      <add name="aspx-isapi" path="*.aspx" verb="GET,HEAD,POST" modules="IsapiModule" scriptProcessor="%windir%\\Microsoft.NET\\Framework\\v4.0.30319\\aspnet_isapi.dll" />\n'
                 '      <add name="StaticFile" path="*" verb="*" modules="StaticFileModule,DefaultDocumentModule" resourceType="Either" requireAccess="Read" />\n'
                 '      <add name="TraceHandler" path="trace.axd" verb="GET,HEAD,POST,DEBUG" type="System.Web.Handlers.TraceHandler" preCondition="integratedMode" />\n    </handlers>\n    <modules>\n'
                 '      <add name="DefaultAuthentication" type="System.Web.Security.DefaultAuthenticationModule" preCondition="managedHandler" />\n      <add\n        name="Telemetry"\n'
                 '        type="Microsoft.Web.Example.Module, Microsoft.Web.Example" />\n{EK}    </modules>\n  </system.webServer>\n</configuration>\n')
SITE_WEB_CONFIG = ('<configuration>\n  <connectionStrings>\n    <add name="Main" connectionString="Server=db.example.test;Password=CANARY_CONNPWD;" />\n  </connectionStrings>\n  <system.webServer>\n    <modules>\n'
                   '      <add name="ScriptModule" type="System.Web.Handlers.ScriptModule, System.Web.Extensions" preCondition="integratedMode" />\n    </modules>\n  </system.webServer>\n</configuration>\n')
GOREV = ('<?xml version="1.0" encoding="UTF-16"?>\n<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n  <Actions Context="Author">\n    <Exec>\n'
         '      <Command>{KOMUT}</Command>\n      <Arguments>{ARG}</Arguments>\n      <WorkingDirectory>C:\\Windows\\Temp</WorkingDirectory>\n    </Exec>\n  </Actions>\n</Task>\n')
SERVISLER_TEMIZ = ('"Name","DisplayName","PathName"\r\n"ExampleSvc","Example Service","""C:\\Program Files\\Example\\svc.exe"" -run"\r\n"Spooler","Print Spooler","C:\\Windows\\System32\\spoolsv.exe"\r\n'
                   '"W32Time","Windows Time","C:\\Windows\\system32\\svchost.exe -k LocalService"\r\n"TempCleaner","Temp File Cleaner","C:\\Program Files\\Cleaner\\clean.exe"\r\n')


def _yaz(kok, yol, icerik="x\n", zaman=ESKI):
    p = Path(kok) / yol
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(icerik if isinstance(icerik, bytes) else icerik.encode("utf-8"))
    os.utime(p, (zaman, zaman))


def _utf16(metin):
    """Windows gorev disa aktarimi gibi: BOM + UTF-16LE + CRLF."""
    return b"\xff\xfe" + metin.replace("\n", "\r\n").encode("utf-16-le")


def _site(site, kirli):
    sayfa = '<%@ Page Language="C#" %>\n<html><body>Hello</body></html>\n'
    temiz = {"web.config": WEB_CONFIG, "Default.aspx": sayfa, "About.aspx": sayfa, "Global.asax": '<%@ Application Language="C#" %>\n', "Views/Web.config": "<configuration />\n",
             "App_Code/Helper.cs": "class Helper { }\n", "bin/Site.dll": "MZ-fixture", "Content/site.css": "body{}\n", "Scripts/app.js": "var a=1;\n", "images/logo.png": "PNG-fixture",
             "uploads/photo.jpg": "JPEG-fixture", "uploads/report.aspx.txt": "not a page\n", "fonts/x.woff": "WOFF-fixture", "css/main.css": "p{}\n", "App_Data/notes.txt": "notes\n"}
    for y, v in temiz.items():
        _yaz(site, y, v)
    for y, v in {"uploads/new_photo.jpg": "JPEG-fixture", "Content/site2.css": "p{}\n", "bin/readme.txt": "x\n", "lib/other.dll": "MZ-fixture", "Models/User.cs": "class User { }\n"}.items():
        _yaz(site, y, v, YENI)  # yakin-iska: SINCE'ten yeni ama sayfa/dll/App_Code degil
    if kirli:
        _yaz(site, "uploads/shell1.aspx", '<%@ Page Language="C#" %><%-- CANARY_ASPX_BODY --%>\n')
        _yaz(site, "status.ashx", '<%@ WebHandler Language="C#" Class="S" %> // CANARY_ASHX_BODY\n', YENI)
        _yaz(site, "bin/Contoso.Ext.dll", "MZ-fixture", YENI)
        _yaz(site, "App_Code/Util2.cs", "class U2 { } // CANARY_APPCODE_BODY\n", YENI)


def _dis(dis, kirli, varyant):
    ek = '      <add name="CanaryMod" type="CANARY_MODTYPE.Inject, CANARY_MODTYPE" />\n' if kirli else ""
    _yaz(dis, "conf/applicationHost.config", APPHOST_TEMIZ.replace("{EK}", ek))
    _yaz(dis, "conf/web.config", SITE_WEB_CONFIG)
    _yaz(dis, "tasks/ExampleUpdate", GOREV.format(KOMUT="C:\\Program Files\\Example\\updater.exe", ARG="--check"))
    _yaz(dis, "tasks/Defrag", _utf16(GOREV.format(KOMUT="%windir%\\system32\\defrag.exe", ARG="-c -h")))
    if kirli:
        _yaz(dis, "tasks/Updater2", _utf16(GOREV.format(KOMUT="C:\\Windows\\System32\\cmd.exe", ARG="/c echo CANARY_TASK_ARG")))
    _yaz(dis, "services.csv", SERVISLER_TEMIZ + ('"UpdHelper","CANARY_SVC_NAME","C:\\Users\\Public\\Libraries\\upd.exe"\r\n' if kirli else ""))
    for y in ("sess_1.tmp", "o_abc.txt", "o_abcdefgh.txt", "x_a1b2c3.txt", "o_a1b2c3.log"):
        _yaz(dis, "wtemp/" + y)
    for y in ("Microsoft/Windows/readme.txt", "Example/data.bin", "netsvcs-info.txt"):
        _yaz(dis, "pdata/" + y)
    _yaz(dis, "tempasp/root/a1b2/c3d4/App_Web_aaaa1111.dll", "MZ-fixture")
    _yaz(dis, "tempasp/root/a1b2/c3d4/other.dll", "MZ-fixture", YENI)
    if kirli:
        _yaz(dis, "wtemp/o_a1b2c3.txt", "CANARY_WTEMP_BODY\n")
        _yaz(dis, "pdata/netsvc/svc.dat", "CANARY_PDATA_BODY\n")
        _yaz(dis, "tempasp/root/a1b2/c3d4/App_Web_bbbb2222.dll", "MZ-fixture", YENI)
    if varyant == "liste":  # dizin yerine metin dokumu (dir /b /s benzeri)
        _yaz(dis, "wtemp.txt", "C:\\Windows\\Temp\\sess_1.tmp\r\n" + ("C:\\Windows\\Temp\\o_a1b2c3.txt\r\n" if kirli else "") + "C:\\Windows\\Temp\\o_abcde.txt\r\n" + "C:\\Windows\\Temp\\o_abcdefg.txt\r\n")
        _yaz(dis, "pdata.txt", "C:\\ProgramData\\Microsoft\r\n" + ("C:\\ProgramData\\netsvc\r\n" if kirli else "") + "C:\\ProgramData\\netsvcs\r\n")


def kur(kok, kirli, varyant=None):
    """`kok/site` (web koku) + `kok/dis` (diger girdiler) yazar. Donus: env sozlugu (iis-olay-izi.sh girdileri; degerler POSIX yolu). varyant="liste": WTEMP/PDATA metin dokumu."""
    site, dis = Path(kok) / "site", Path(kok) / "dis"
    _site(site, kirli)
    _dis(dis, kirli, varyant)
    liste = varyant == "liste"
    return {"ROOT": site.as_posix(), "SINCE": SINCE, "TEMPASP": (dis / "tempasp").as_posix(), "IISCONF": (dis / "conf").as_posix(), "TASKS": (dis / "tasks").as_posix(),
            "SERVICES": (dis / "services.csv").as_posix(), "WTEMP": (dis / ("wtemp.txt" if liste else "wtemp")).as_posix(), "PDATA": (dis / ("pdata.txt" if liste else "pdata")).as_posix()}


def yalniz_kok(env):
    """Istege bagli girdilerin HICBIRI verilmemis hali (girdisiz fixture)."""
    return {"ROOT": env["ROOT"]}


def kismi(env):
    """Yalniz ROOT + TEMPASP (SINCE yok): b-tempasp tarih eksikligiyle OLCULEMEDI olmali."""
    return {"ROOT": env["ROOT"], "TEMPASP": env["TEMPASP"]}


def config_varyantlari(kok):
    """c-config-foreign tespit bicimleri: v1 yabanci image · v2 yabanci scriptProcessor · v3 cok satirli etiket · v4 tek tirnak · v5 ayni satirda iki etiket (ikincisi yabanci) · ok = hepsi temiz bicimler · y1/y2 = XML yorumundaki (tek/cok satirli) yabanci etiket SAYILMAZ.
    Donus: env (ROOT + IISCONF). Beklenen yerler CONFIG_BEKLENEN (hepsi 4. satir)."""
    etiket = {"v1": '      <add name="x" image="C:\\inetpub\\ext\\x.dll" />', "v2": '      <add name="x" path="*.xyz" verb="*" modules="IsapiModule" scriptProcessor="C:\\Temp\\run.exe" />',
              "v3": '      <add\n        name="m"\n        type="Example.Mod, Example" />', "v4": "      <add name='m' type='Example.Mod.Single' />",
              "v5": '      <add name="a" type="System.Web.A" /><add name="b" type="Example.B" />', "ok": '      <add name="a" type="Microsoft.Web.A, Microsoft.Web" /><add name="b" image="%windir%\\x.dll" />',
              "y1": '      <!-- <add name="x" type="Evil.Mod" /> -->', "y2": '      <!--\n      <add name="x" type="Evil.Mod" />\n      -->'}
    site, conf = Path(kok) / "site", Path(kok) / "dis" / "conf"
    _yaz(site, "index.html", "<html></html>\n")
    for ad, e in etiket.items():
        _yaz(conf, f"{ad}/web.config", f"<configuration>\n  <system.webServer>\n    <modules>\n{e}\n    </modules>\n  </system.webServer>\n</configuration>\n")
    return {"ROOT": site.as_posix(), "IISCONF": conf.as_posix()}


def _kopya(env, yeni):
    return {**env, **yeni}


def kok_bos(kok):
    """Basarisiz disa aktarim: ROOT dosyasiz bir dizin (+ gecerli SINCE) → hicbir a-* olculemez."""
    d = Path(kok) / "bos_kok"
    d.mkdir(parents=True)
    _yaz(kok, "komsu.aspx")  # ROOT'un USTUNDE dosya var: kok disina bakan bir tarama yanlisla "dosya var" der
    return {"ROOT": d.as_posix(), "SINCE": SINCE}


def kok_yok(kok):
    """ROOT verilmis ama yok."""
    return {"ROOT": (Path(kok) / "olmayan_kok").as_posix(), "SINCE": SINCE}


def rootsuz(env):
    """ROOT HIC verilmemis; kalan girdiler KENDI denetimini acar (b/c/d FOUND, a-* olculemedi)."""
    return {k: v for k, v in env.items() if k != "ROOT"}


def since_bozuk(env, deger):
    """Bicimi dogru ama takvimde olmayan (2026-02-30) ya da bicimi yanlis (yesterday) SINCE."""
    return _kopya(env, {"SINCE": deger})


def bos_girdi(kok):
    """Temiz site + TUM istege bagli girdiler VERILMIS ama bos/ilgisiz (bos dizin, yalniz readme iceren dizin, bos dosya): b/c/d NONE OLAMAZ."""
    env, e = kur(kok, False), Path(kok) / "bos"
    for d in ("tempasp", "conf", "tasks", "wtemp", "pdata"):
        (e / d).mkdir(parents=True)
    _yaz(e, "conf/readme.txt")
    _yaz(e, "conf/web.config", b"")  # V3-02: klasorde TEK dosya var ama 0 bayt: olculemez (tek dosya haliyle ayni sebep)
    _yaz(e, "tempasp/App_Web_bos.dll", b"")
    (e / "services.csv").write_bytes(b"")
    return _kopya(env, {"TEMPASP": (e / "tempasp").as_posix(), "IISCONF": (e / "conf").as_posix(), "TASKS": (e / "tasks").as_posix(), "SERVICES": (e / "services.csv").as_posix(),
                        "WTEMP": (e / "wtemp").as_posix(), "PDATA": (e / "pdata").as_posix()})


EK_BEKLENEN = {"a-webroot-odd-types": 26, "a-webroot-recent": 13, "a-bin-recent": 1, "a-appcode-recent": 1, "d-tasks": 9, "d-services": 6, "d-wtemp": 3, "d-programdata": 2}
EK_VARLIK = ("Mix/UPLOADS/p.cshtml", "Mix/UPLOADS/SHELL.ASPX", "Mix/UPLOAD/q.php", "Mix/IMAGES/i.ashx", "Mix/IMAGES/h.asmx", "Mix/IMG/j.ascx", "Mix/CONTENT/k.config", "Mix/SCRIPTS/l.asp", "Mix/APP_DATA/m.aspx",
             "Mix/FONTS/n.cer", "Mix/CSS/o.svc", "Mix/CSS/r.asa")  # her varlik klasoru ve uzanti kolu icin BUYUK HARFLI (Windows'ta mevcut klasore katilmayan: Mix/ altinda) tam bir isaret
EK_ASAX = ("G.ASAX", "m.MASTER", "v.VBHTML", "a.AXD", "s.SOAP", "r.REM", "i.INC", "sh.SHTML")  # WX yeni turleri: Mix/UPLOADS altinda, YENI zamanli: odd-types + recent
EK_VARLIK_BIN = ("d.DLL", "e.EXE", "p.PS1", "b.BAT", "v.VB", "c.CS")  # yalniz varlik klasorunde: odd-types (recent DEGIL)
EK_YENI = ("Views/Extra/web.config", "handlers/t.asmx", "controls/u.ascx", "Pages/v.cshtml", "old/w.php", "Sub/Bin/EVIL.DLL", "sub/APP_CODE/y.vb")
EK_GOREV = (("C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe", "-nop"), ("pwsh.exe", "-c x"), ("C:\\Windows\\System32\\wscript.exe", "x.js"), ("mshta", "x.hta"), ("cscript.exe", "x.vbs"),
            ("rundll32.exe", "x.dll,Run"), ("C:\\ProgramData\\Foo\\run.exe", "--x"), ("C:\\Program Files\\X\\x.exe", "C:\\Users\\Public\\a.cmd"), ("C:\\Windows\\Temp\\x.exe", "--y"),
            ("C:\\Program Files\\Tools\\cmdtool.exe", "--ok"), ("C:\\Program Files\\Tools\\tool.exe", "C:\\Program Files\\Tools\\data"))  # son ikisi yakin-iska (sayilmaz)
EK_SERVIS = ('"Name","DisplayName","PathName"\r\n"A1","a","C:\\Windows\\Temp\\x.exe"\r\n"A2","b","C:\\ProgramData\\y\\svc.exe -run"\r\n"A3","c","C:\\Users\\Public\\z.exe"\r\n"A4","d","C:\\Windows\\System32\\cmd.exe /c x"\r\n'
             '"A5","e","powershell.exe -nop"\r\n"A6","f","C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\pwsh.exe"\r\n"Spooler","Print Spooler","C:\\Windows\\System32\\spoolsv.exe"\r\n'
             '"Tempo","t","C:\\Program Files\\Tempo\\t.exe"\r\n"Helper","h","C:\\Program Files\\H\\cmdhelper.exe"\r\n')


def kur_ek(kok):
    """Ikinci kol fixture'i: her alt denetimin HER kolu (buyuk/kucuk harf, tekil klasor, yeni uzantilar, yorumlayici listesi, Temp/ProgramData/Public) tam bir isaret + yakin-iska; sayilar EK_BEKLENEN."""
    env, site, dis = kur(kok, False), Path(kok) / "site", Path(kok) / "dis"
    for y in EK_VARLIK:
        _yaz(site, y)
    for y in EK_YENI:
        _yaz(site, y, "x\n", YENI)
    for y in EK_ASAX + EK_VARLIK_BIN:
        _yaz(site, "Mix/UPLOADS/" + y, "x\n", YENI)
    for i, (komut, arg) in enumerate(EK_GOREV):
        _yaz(dis, f"tasks/ek{i:02d}", GOREV.format(KOMUT=komut, ARG=arg))
    _yaz(dis, "ek_services.csv", EK_SERVIS)
    for y in ("O_QWERTY.TXT", "o_123456.txt", "sub/o_aaaaaa.txt", "o_abcde.txt", "o_abcdefg.txt", "o_abcdef.log", "xo_abcdef.txt"):
        _yaz(dis, "wtemp/" + y)
    for y in ("NetSvc/a.dat", "x/netsvc/b.dat", "netsvcs/c.dat", "Microsoft/netsvc"):
        _yaz(dis, "pdata/" + y)
    return _kopya(env, {"SERVICES": (dis / "ek_services.csv").as_posix()})


def kur_uzun(kok):
    """Saldirgan kontrollu uzun yol (3 x 80 karakter) + kontrol karakterli ad: cikti <= 200 karakter, kontrol karakteri YOK. Platform izin vermezse (Windows uzun yol / kontrol karakteri) None (olculemedi)."""
    site = Path(kok) / "site"
    for y in ("uploads/" + "/".join(f"d{i}_" + "x" * 80 for i in range(3)) + "/shell.aspx", "uploads/\x01a\x1bb.aspx"):
        try:
            _yaz(site, y)
        except (OSError, ValueError):
            if "shell.aspx" in y:
                return None
    return {"ROOT": site.as_posix()}


def sembag(kok, env):
    """Komut satirinda sembolik bag olan dizin girdileri (ROOT/TEMPASP/IISCONF/TASKS/WTEMP/PDATA): find bagi izlemeli. Bag kurulamazsa (Windows ayricaligi) None (olculemedi)."""
    ln, yeni = Path(kok) / "ln", {}
    ln.mkdir()
    try:
        for k in ("ROOT", "TEMPASP", "IISCONF", "TASKS", "WTEMP", "PDATA"):
            os.symlink(env[k], ln / k.lower(), target_is_directory=True)
            yeni[k] = (ln / k.lower()).as_posix()
    except (OSError, NotImplementedError):
        return None
    return _kopya(env, yeni)


CHMOD = ("site/uploads", "dis/tasks/ExampleUpdate", "dis/conf/web.config", "dis/services.csv", "dis/wtemp/kilit", "dis/pdata/kilit")  # V3-08: okunamayan yollar (POSIX + root olmayan kullanici)


def izin_geri(kok):
    """chmod 000 yollari tekrar acar (gecici dizin silinebilsin)."""
    for y in CHMOD:
        try:
            os.chmod(Path(kok) / y, 0o755)
        except OSError:
            pass


def kur_chmod(kok):
    """V3-08: temiz agac + her okuma-hatasi kolunun ONCEDEN chmod 000 yolu (uploads klasoru, gorev dosyasi, web.config, servis dosyasi, wtemp/pdata alt klasoru). chmod etkisizse (Windows, root) None (OLCULEMEDI)."""
    env = kur(kok, False)
    for y in ("dis/wtemp/kilit/x.txt", "dis/pdata/kilit/x.txt"):
        _yaz(kok, y)
    for y in CHMOD:
        os.chmod(Path(kok) / y, 0)
    if os.access(Path(kok) / CHMOD[0], os.R_OK):
        izin_geri(kok)
        return None
    return env


def kur_cfg_buyuk(kok):
    """V3-07: kapanmayan `<add ` etiketi + 4096 karakteri asan icerik (kesik/bozuk web.config): c-config-foreign OLCULEMEDI, uzun sure TAKILMAZ."""
    site, conf = Path(kok) / "site", Path(kok) / "dis" / "conf"
    _yaz(site, "index.html", "<html></html>\n")
    _yaz(conf, "web.config", "<configuration><add " + "".join(f"{i:060d}\n" for i in range(120)))
    return {"ROOT": site.as_posix(), "IISCONF": conf.as_posix()}


def destek(kok, bash=None):
    """Platformun kurabildigi/ayirt edebildigi ozellikler: {'sembag', 'kontrol', 'uzun', 'chmod'} (Windows'ta sembolik bag/kontrol karakteri/uzun yol/chmod 000 kisitli; root da chmod 000'u okur) + 'cr' (bash grep `$` CR'den ONCE bitmiyor: MSYS grep CRLF'te CR'yi gizler);
    kurulamayan/ayirt edilemeyen ozelligi gerektiren mutant OLCULEMEDI sayilir (sahte KIRMIZI degil)."""
    d, r = Path(kok) / "destek", set()
    d.mkdir(parents=True)
    if bash and subprocess.run([bash, "-c", "grep -c 'a$'"], input=b"a" + bytes([13, 10]), capture_output=True).stdout.strip() == b"0":
        r.add("cr")
    for ad, fn in (("sembag", lambda: os.symlink(d, d / "ln", target_is_directory=True)), ("kontrol", lambda: _yaz(d, "\x01a")), ("uzun", lambda: _yaz(d, "/".join(["x" * 80] * 4) + "/a"))):
        try:
            fn()
            r.add(ad)
        except (OSError, ValueError, NotImplementedError):
            pass
    _yaz(d, "kilit")
    os.chmod(d / "kilit", 0)
    if not os.access(d / "kilit", os.R_OK):
        r.add("chmod")
    os.chmod(d / "kilit", 0o644)
    return r


# fixture adi -> girdi kurucusu (iis_oynat.FIXTURELER ile ayni adlar); None = platform kuramadi (OLCULEMEDI)
KUR = {"kirli": lambda d: kur(d, True), "temiz": lambda d: kur(d, False), "girdisiz": lambda d: yalniz_kok(kur(d, False)), "girdisiz_kirli": lambda d: yalniz_kok(kur(d, True)),
       "kismi": lambda d: kismi(kur(d, True)), "cfg": config_varyantlari, "liste": lambda d: kur(d, True, "liste"), "bos_kok": kok_bos, "kok_yok": kok_yok, "bos_girdi": bos_girdi,
       "rootsuz": lambda d: rootsuz(kur(d, True)), "since_takvim": lambda d: since_bozuk(kur(d, True), "2026-02-30"), "since_bicim": lambda d: since_bozuk(kur(d, True), "yesterday"),
       "ek": kur_ek, "uzun": kur_uzun, "sembag": lambda d: sembag(d, kur(d, True)), "since_gelecek": lambda d: since_bozuk(kur(d, True), "2099-01-01"), "chmod": kur_chmod, "cfg_buyuk": kur_cfg_buyuk,
       "ek_site": lambda d: {k: v for k, v in kur_ek(d).items() if k in ("ROOT", "SINCE")}, "ek_dis": lambda d: {k: v for k, v in kur_ek(d).items() if k in ("TASKS", "SERVICES", "WTEMP", "PDATA")}}  # ek'in yalniz site / yalniz dis girdileri (hizli mutant kosusu)
