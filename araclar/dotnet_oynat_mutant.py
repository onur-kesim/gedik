#!/usr/bin/env python3
"""dotnet_oynat_mutant.py — v2.16.0 dotnet_oynat.py icin MUTANTLAR + SENTETIK mini skill agaci (D1 kor kapi + D2 mutant; anayasa §9 degil). SKILL metninde ANILMAZ → zip'e girmez.
Betik mutantlari: her denetimin cagri satiri kapatilir (B1 5 + B2 7) · nm()→NONE · ROOT yok/bos/tanimsiz + cd ust dizin · kok disi tarama · bin/obj/node_modules/.git budamasi · imza kollari · yorum/UTF-16/buyuk harf/bosluklu yol ·
httpRuntime/compilation/anahtar onceligi · set -eu + alt kabuk · salt-okuma + ag/indirme/yazma komutu · Core-guard · esik kaydirma · istismar · icerik (tetik satiri icindeki kanarya).
Metin mutantlari SENTETIK agacta (dokuman henuz yokken de kapiyi sinar): her belirtec silinir, her kilit silinir/cogalir, bolume CVE/KB/istismar/komut eklenir (curl/URL/OPTIONS/iki satir/kucuk harf/Unicode tire/satir ortasi), blok TR≠EN, bolum SIRASI. Yalniz standart kutuphane."""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dotnet_fixture as F  # noqa: E402
import dotnet_ortak as O  # noqa: E402
import dotnet_oynat as G  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402

B1_ID = ("sig-classic", "sig-core", "sig-static", "role", "family")
B2_ID = ("target-framework", "legacy-path-handling", "legacy-switch", "compile-surface", "precompiled", "cookieless-session", "server-level")
BS = chr(92)
SKILL_TR = "| T2 | **Sunucu kodu var mı?** | route/handler dosyaları, ASP.NET / IIS: `dotnet-triyaj.sh` |\n"
SKILL_EN = "| T2 | **Is there server code?** | route/handler files, ASP.NET / IIS: `dotnet-triyaj.sh` |\n"
Y3_TR = ("`UseLegacyPathHandling`, `httpRuntime` `compilation` `4.6.2`, `PrecompiledApp.config`, `cookieless`; `needs_validation`. Sürüm eşleşmesi üreticinin advisory'sinden doğrulanır (örnek: NemesIIS).\n\n"
         "ASP.NET Core / .NET 5+ bu sınıftan etkilenmez; klasik↔Core ayrımı ölçülmeden hüküm yok.\n\n"
         "Uygulama C# / ön-derlemeli olsa da sunucu varsayılan sitesi üzerinden etkilenebilir: sunucu düzeyi ÖLÇÜLEMEDİ.\n\n"
         ".NET güncellemesi ile Windows toplu güncellemesi ayrıdır, biri ötekini kapsamaz.\n\n"
         "machineKey sızmış olabilir: yamadan sonra da yenile.\n\n"
         "Bu sınıfta PoC ön koşul kanıtıdır (dosya:satır + sürüm satırı), istismar dizgisi yazılmaz.\n")
Y3_EN = ("`UseLegacyPathHandling`, `httpRuntime` `compilation` `4.6.2`, `PrecompiledApp.config`, `cookieless`; `needs_validation`. The version match is verified from the vendor advisory (example: NemesIIS).\n\n"
         "ASP.NET Core / .NET 5+ is not affected by this class; no verdict before the classic / Core split is measured.\n\n"
         "Even if the application is C# / precompiled, the server can be affected through its default site: server level NOT MEASURED.\n\n"
         "A .NET update and a Windows cumulative update are separate; one does not cover the other.\n\n"
         "The machineKey may have leaked: rotate it after the patch too.\n\n"
         "In this class the PoC is precondition proof (file:line + version line); an exploit string is not written.\n")
L5 = {"tr": "Yama düzeyi depodan ÖLÇÜLEMEDİ: sunucuda `System.Web.dll` sürümü + yeniden başlatma; `Get-HotFix` tek başına kanıt değil.\n",
      "en": "The patch level is NOT MEASURED from the repository: the `System.Web.dll` version on the server + a restart; `Get-HotFix` alone is not proof.\n"}
KOMUTLAR = (("curl_url", "Örnek: `curl -s https://example.test/" + "a" * 90 + "/(X(b))/Windows/WinSxS/x%E2%80%A8`"), ("options", "OPTIONS /" + "a" * 90 + "/(X(b))/x"), ("iki_satir", "GET /" + "a" * 90 + "\n/(X(b))/Windows/WinSxS/x%E2%80%A8"),
            ("cve_kucuk", "örnek cve-2026-12345"), ("cve_unicode_tire", "örnek CVE" + "\u2011" + "2026" + "\u2011" + "12345"), ("kb_bosluk", "KB 5012345 örnek"), ("kb_kucuk", "kb5012345 örnek"),
            ("derleme_10", "sürüm 10.0.20348.1 örnek"), ("nemesiis_kucuk", "nemesiis bu sınıftır."), ("nemesiis_bosluk", "Nemes IIS bu sınıftır."), ("komut_orta", "Derlemek için `dotnet build` çalıştır."),
            ("komut_publish", "Sonra `dotnet publish -c Release` ile yayınla."), ("komut_msbuild", "Alternatif: `msbuild /t:Build`."), ("komut_run", "Sonra `dotnet run` ile başlat."),
            ("komut_cit", "```\ncd src && dotnet build\n```"), ("komut_exe", "`dotnet.exe restore`"))


def sentetik(b1, b2):
    """{(dil, ad): metin}: her bolum/belirtec/kilit/blok yerinde, TR ve EN, SENTETIK mini skill agaci (metin esiklerinin PASS'i)."""
    d = {}
    ortak = "`*.csproj` `*.sln` `packages.config` `packages.lock.json` `web.config` `<system.web>` `<aspNetCore>` `Sdk.Web` `Global.asax` `*.aspx` `*.ascx` `*.ashx` `*.asmx` `App_Code` `appsettings*.json` `PrecompiledApp.config` `FROM mcr.microsoft.com/dotnet/`"
    y1 = {"tr": ortak + "; yollar: Exchange OWA, RD Web Access, WSUS.\nAileler: klasik ASP.NET · ASP.NET Core · statik IIS. Belirsizse ÖLÇÜLEMEDİ + sebep; imza yoksa T2 .NET: HAYIR.\n",
          "en": ortak + "; paths: Exchange OWA, RD Web Access, WSUS.\nFamilies: classic ASP.NET · ASP.NET Core · static-only IIS. If unclear: NOT MEASURED + reason; no signature: T2 .NET: NO.\n"}
    y2 = {"tr": "`TargetFramework` satırı; paketler `packages.config`, `packages.lock.json`, `PackageReference`'tan. NuGet taraması yalnız indirmesiz (indirme yok) koşar.\n\n" + L5["tr"] + "\n`dotnet restore` ve `nuget restore` YASAK: paket indirir.\n",
          "en": "The `TargetFramework` line; packages from `packages.config`, `packages.lock.json`, `PackageReference`. The NuGet scan runs only without a download.\n\n" + L5["en"] + "\n`dotnet restore` and `nuget restore` are forbidden: they download packages.\n"}
    for dil, skill in (("tr", SKILL_TR), ("en", SKILL_EN)):
        h = F.BASLIK
        d[dil, "SKILL.md"] = "# Skill\n\n| T1 | x |\n" + skill + "\n"
        d[dil, "references/" + F.DOSYA["y1"]] = f"# Triyaj\n\n## T1 — x\n\nmetin\n\n## T2 — x\n\nmetin\n\n{h['y1'][dil]}\n\n{y1[dil]}\n```bash\n{b1}\n```\n\n## T3 — x\n"
        d[dil, "references/" + F.DOSYA["y2"]] = (f"# Kod\n\n## 2. Dependencies\n\n### 2.1 PHP\n\nmetin\n\n{h['y2'][dil]}\n\n{y2[dil]}\n{h['y3'][dil]}\n\n"
                                                  f"```bash\n{b2}\n```\n\n{Y3_TR if dil == 'tr' else Y3_EN}\n## 3. Secret\n")
    return d


def _ekle(d, y, dil, satir):
    """Bolum basliginin hemen altina `satir` ekler (kopya doner)."""
    h, ad = F.BASLIK[y][dil], "references/" + F.DOSYA[y]
    d = dict(d)
    d[dil, ad] = d[dil, ad].replace(h + "\n", h + "\n\n" + satir + "\n", 1)
    return d


def _sil(d, dil, ad, parca):
    d = dict(d)
    d[dil, ad] = d[dil, ad].replace(parca, "")
    return d


def _degistir(d, dil, ad, eski, yeni):
    d = dict(d)
    assert eski in d[dil, ad], eski
    d[dil, ad] = d[dil, ad].replace(eski, yeni, 1)
    return d


def _oku(d):
    def oku(dil, ad):
        if (dil, ad) not in d:
            raise FileNotFoundError(ad)
        return d[dil, ad]
    return oku


def _kilit_paragraf(dil, k):
    """Sentetik Y3 metnindeki ilgili kilit paragrafi (L1-L4, L6)."""
    ps = (Y3_TR if dil == "tr" else Y3_EN).split("\n\n")
    return ps[{"L1": 1, "L2": 2, "L3": 3, "L4": 4, "L6": 5}[k]].strip("\n") + "\n"


def metin_mutantlari(b1, b2):
    """[(ad, mutant agac, hedef Y)]: her biri hedef Y'yi KIRMIZI yakmali."""
    d, m = sentetik(b1, b2), []
    for y, yy in (("y1", "Y1"), ("y2", "Y2"), ("y3", "Y3")):
        for dil in ("tr", "en"):
            k, ad = F.BELIRTEC[y], "references/" + F.DOSYA[y]
            m += [(f"sil_{y}_{dil}_{t}", _sil(d, dil, ad, t), yy) for t in k["*"] + k[dil]]
            m += [(f"ekle_{y}_{dil}_{n}", _ekle(d, y, dil, s), yy) for n, s in (("cve", "CVE-2026-12345 örnek example"), ("kb", "KB5012345 örnek"), ("derleme", "sürüm 4.8.9300 örnek"),
                  ("aralik", "sürümler 4.6.2-4.8.1 örnek"), ("webadmin", "aspnet_webadmin"), ("istismar", "GET /" + "a" * 90 + "/(X(b))/Windows/WinSxS/x%E2%80%A8"),
                  ("restore_komut", "dotnet restore"), ("nuget_komut", "  $ nuget restore"), ("restore_yasaksiz", "paketleri restore edin"), ("nemesiis_orneksiz", "NemesIIS bu sınıftır."),
                  ("nemesiis_cok", "NemesIIS örnek, NemesIIS example, NemesIIS e.g., NemesIIS örnek")) + KOMUTLAR]
    m += [(f"kilit_sil_{k}_{dil}", _sil(d, dil, "references/" + F.DOSYA[y], (L5[dil] if k == "L5" else _kilit_paragraf(dil, k))), y.upper()) for k, (y, _) in F.KILIT.items() for dil in ("tr", "en")]
    m += [("kilit_L5_cogalt", _ekle(d, "y2", "tr", L5["tr"]), "Y2"), ("kilit_L5_baska_yerde", _ekle(d, "y3", "en", L5["en"]), "Y3"), ("kilit_L1_y2de", _ekle(d, "y2", "tr", _kilit_paragraf("tr", "L1")), "Y2")]
    m += [("blok_tr_en_farkli_y1", _sil(d, "tr", "references/" + F.DOSYA["y1"], "nm() {"), "Y1"), ("blok_tr_en_farkli_y3", _sil(d, "en", "references/" + F.DOSYA["y3"], "nm() {"), "Y3"),
          ("skill_t2_betik_yok", _sil(d, "en", "SKILL.md", "`dotnet-triyaj.sh`"), "Y1"), ("skill_t2_iis_yok", _sil(d, "tr", "SKILL.md", "IIS"), "Y1"), ("skill_yok", {k: v for k, v in d.items() if k[1] != "SKILL.md"}, "Y1")]
    m += [(f"baslik_yok_{y}_{dil}", _sil(d, dil, "references/" + F.DOSYA[y], F.BASLIK[y][dil]), y.upper()) for y in ("y1", "y2", "y3") for dil in ("tr", "en")]
    for dil in ("tr", "en"):  # bolum SIRASI: ### 2.2.1, ### 2.2'den ONCE; T2a, ## T2 ile ## T3 DISINDA
        y2b, y3b = F.BASLIK["y2"][dil], F.BASLIK["y3"][dil]
        ad = "references/" + F.DOSYA["y2"]
        e = d[dil, ad]
        i2, i3, ie = e.index(y2b), e.index(y3b), e.index("## 3. Secret")
        m.append((f"sira_2_2_1_once_{dil}", {**d, (dil, ad): e[:i2] + e[i3:ie] + e[i2:i3] + e[ie:]}, "Y3"))
        ad1, t1 = "references/" + F.DOSYA["y1"], d[dil, "references/" + F.DOSYA["y1"]]
        a, z = t1.index(F.BASLIK["y1"][dil]), t1.index("## T3 — x")
        m.append((f"sira_T2a_sonda_{dil}", {**d, (dil, ad1): t1[:a] + t1[z:] + "\n" + t1[a:z]}, "Y1"))
    m.append(("crlf_blok", {**d, ("tr", "references/" + F.DOSYA["y1"]): d["tr", "references/" + F.DOSYA["y1"]].replace("\n", "\r\n")}, "Y1"))
    return m


def betik_mutantlari(b1, b2):
    """[(ad, tur, mutant betik, hangi, kabuk)]: her biri `G.sorunlar(...)` listesini BOS olmaktan cikarmali (kabuk=True: set -eu/sizinti sinamasi dahil)."""
    k45, md = [("klasik45", None)], O.mutant_degistir
    m = [(f"b1_kapat_{i}", "b1", O.mutant_kapat(b1, i), k45, False) for i in B1_ID] + [(f"b2_kapat_{i}", "b2", O.mutant_kapat(b2, i), k45, False) for i in B2_ID]
    m += [("b1_nm_none", "b1", O.mutant_nm_none(b1), [("belirsiz", None)], False), ("b2_nm_none", "b2", O.mutant_nm_none(b2), [("klasik45", "")], False),
          ("b1_istismar", "b1", O.mutant_istismar(b1), k45, False), ("b2_istismar", "b2", O.mutant_istismar(b2), k45, False),
          ("b1_icerik", "b1", O.mutant_icerik(b1, "web.config"), k45, False), ("b2_icerik", "b2", O.mutant_icerik(b2, "web.config"), k45, False),
          ("b2_core_guard", "b2", "FAMILY=classic-aspnet\n" + b2, [("core8", None)], False), ("b2_esik_kaydir", "b2", md(b2, "4.6.2", "4.8", hepsi=True), [("sinir-4.6.2", None), ("sinir-4.7", None)], False),
          ("b2_esik_esit", "b2", md(b2, "m < num(T)", "m <= num(T)"), [("sinir-4.6.2", None)], False)]
    for tur, b in (("b1", b1), ("b2", b2)):  # ortak: ROOT, kok disi tarama, budama, UTF-16, alt kabuk, salt-okuma
        kok = [("root-yok", None), ("root-bos", None), ("root-dosyasiz", None), ("root-yalniz-bin", None), ("root-tanimsiz", None)]
        w = '[ -d "${ROOT:-}" ] && cd -- "$ROOT" || W="ROOT is not a directory"'
        m += [(f"{tur}_root_nm_none", tur, md(b, 'do nm "$i" "$W"; done; exit 0; }', 'do echo "$i: NONE"; done; exit 0; }'), kok, False),
              (f"{tur}_root_tanimsiz_cwd", tur, md(b, w, '[ -n "${ROOT:-}" ] && { cd -- "$ROOT" || W="ROOT is not a directory"; }'), [("root-tanimsiz", None), ("root-yok", None)], False),
              (f"{tur}_cd_ust_dizin", tur, md(b, 'cd -- "$ROOT"', 'cd -- "$ROOT/.."'), [("kardes-tuzak", None)], False),
              (f"{tur}_bos_kok_korumasi_yok", tur, md(b, '[ -n "$FL" ] || W="ROOT holds no readable files', ': || W="ROOT holds no readable files'), kok[1:4], False),
              (f"{tur}_budama_bin_yok", tur, md(b, "-iname bin -o ", ""), [("dislanan-tuzak", None), ("klasik45", None)], False), (f"{tur}_budama_obj_yok", tur, md(b, "-iname obj -o ", ""), [("dislanan-tuzak", None), ("klasik-obj-git-tuzak", None)], False),
              (f"{tur}_budama_node_modules_yok", tur, md(b, "-iname node_modules -o ", ""), [("dislanan-tuzak", None), ("klasik-obj-git-tuzak", None)], False),
              (f"{tur}_budama_git_yok", tur, md(b, " -o -iname .git", ""), [("dislanan-tuzak", None), ("klasik-obj-git-tuzak", None)], False),
              (f"{tur}_budama_buyuk_harf_yok", tur, md(md(b, "-iname bin", "-name bin"), "-iname obj", "-name obj"), [("klasik45", None), ("klasik-obj-git-tuzak", None)], False),
              (f"{tur}_utf16_cozulmez", tur, md(b, 'fffe|feff) iconv -f UTF-16 -t UTF-8 "$1" ;;', 'fffe|feff) cat "$1" ;;'), [("klasik-utf16", None)], False),
              (f"{tur}_alt_kabuk_yok", tur, re.sub(r"(?m)^\(   # sub-shell.*$", ": # no sub-shell", re.sub(r"(?m)^\)$", ":", b)), k45, True),
              (f"{tur}_set_eu_acik", tur, md(b, "set +eu; ", ""), k45, True),
              (f"{tur}_salt_okuma_yaz", tur, md(b, "set +eu; export LC_ALL=C", 'set +eu; export LC_ALL=C; : > "$ROOT/gedik_yazdi.tmp"'), k45, False),
              (f"{tur}_salt_okuma_sil", tur, md(b, "set +eu; export LC_ALL=C", "set +eu; export LC_ALL=C; find \"$ROOT\" -name '*.config' -delete"), k45, False)]
        for ad, ek in (("curl_korumali", '[ -n "${NEVER:-}" ] && curl -s http://example.test'), ("curl_exe", '[ -n "${NEVER:-}" ] && curl.exe -s http://example.test'), ("mutlak_yol", "/usr/bin/curl -s http://example.test"),
                       ("degisken_curl", '${CURL:-curl} -s http://example.test'), ("dev_tcp", "exec 3<>/dev/tcp/example.test/80"), ("restore_satir_ortasi", "true && dotnet restore"), ("rm_obj", 'rm -rf "$ROOT"/obj'),
                       ("wget_exe", "wget.exe -q http://example.test")):
            m.append((f"{tur}_yasak_{ad}", tur, md(b, "set +eu; export LC_ALL=C", "set +eu; export LC_ALL=C; " + ek), [], False))
    B = BS
    m += [("b1_yorum_ayiklanmaz", "b1", md(b1, 'i = index(s, "<!--")', 'i = index(s, "<!-X")'), [("statik-yorumlu-systemweb", None)], False),
          ("b1_docker_ayrimi_yok", "b1", md(b1, '"${FROM}framework/"', '"${FROM}(framework/|aspnet|sdk)"'), [("docker-core", None)], False),
          ("b1_csproj_web_kaniti_yok", "b1", re.sub(r"(hit '[^']*csproj[^']*' 'TargetFrameworkVersion[^']*') '[^']*'", lambda x: x.group(1), b1, count=1), [("konsol-net48", None)], False),
          ("b1_core_net9_yok", "b1", md(b1, "(net(5|6|7|8|9|1[0-9])", "(net(5|6|7|8)"), [("core-net9", None), ("core-net10", None)], False),
          ("b1_core_netcoreapp_yok", "b1", md(b1, "|netcoreapp)", ")"), [("core-netcoreapp31", None)], False),
          ("b1_core_coklu_hedef_yok", "b1", md(b1, "'<TargetFrameworks?>[^<]*(net(5", "'<TargetFramework>[^<]*(net(5"), [("core-coklu-hedef", None)], False),
          ("b1_core_webconfig_yok", "b1", md(b1, "'<aspNetCore(", "'<aspNetCoreX("), [("core-webconfig-yalniz", None)], False),
          ("b1_core_program_yok", "b1", md(b1, "'WebApplication", "'XWebApplication"), [("core-program-yalniz", None)], False),
          ("b1_core_sdk_web_kaniti_yok", "b1", md(b1, " 'Sdk[^>]*Microsoft" + B + ".NET" + B + ".Sdk" + B + ".Web'", ""), [("konsol-net8", None)], False),
          ("b1_classic_systemweb_yok", "b1", md(b1, "'<system" + B + ".web([[:space:]/>]|$)'", "'<configuration'"), [("statik", None)], False),
          ("b1_classic_dosya_adi_yok", "b1", md(b1, "|" + B + ".(aspx|ascx|ashx|asmx|master|svc)$", ""), [("klasik-aspx-yalniz", None)], False),
          ("b1_classic_global_yok", "b1", md(b1, "global" + B + ".asax|", ""), [("klasik-global-yalniz", None)], False),
          ("b1_classic_sdk_net48_yok", "b1", md(b1, "net4[0-9]+", "net4Z"), [("klasik-sdk-net48", None)], False),
          ("b1_static_korumasi_yok", "b1", md(b1, ' && [ -z "$CL$CO" ]', ""), [("core8", None)], False),
          ("b1_role_ecp_yok", "b1", md(b1, "(owa|ecp)", "(owa)"), [("ecp", None)], False), ("b1_role_simpleauth_yok", "b1", md(b1, "(clientwebservice|simpleauthwebservice)", "(clientwebservice)"), [("simpleauth", None)], False),
          ("b1_role_ilk_rolde_durur", "b1", md(b1, 'E="$E $f"; }', 'E="$E $f"; break; }'), [("rol-coklu", None)], False),
          ("b1_role_iis_icerik_sarti_yok", "b1", md(b1, "([^/]+/)*[^/]*" + B + ".(aspx|ashx|asmx|svc|config)" + B + "$", ""), [("rol-kaynak-klasoru", None)], False),
          ("b1_satir_icerigi_basar", "b1", md(b1, '{ echo "$f:$n"; break; }', '{ echo "$f:$n:$(sed -n "${n}p" "$f")"; break; }'), k45, False)]
    sw = "if rec sw true; then echo"
    m += [("b2_yorum_sayar", "b2", md(b2, "strip(tolower($0))", "tolower($0)"), [("yorum-satirli", None)], False),
          ("b2_cookieless_hepsi", "b2", md(b2, "/^(true|useuri|autodetect|usedeviceprofile)$/", "/./"), [("sinir-4.8", None)], False),
          ("b2_cookieless_autodetect_yok", "b2", md(b2, "autodetect|", ""), [("cookieless-autodetect", None)], False), ("b2_cookieless_deviceprofile_yok", "b2", md(b2, "|usedeviceprofile)", ")"), [("cookieless-usedeviceprofile", None)], False),
          ("b2_cookieless_true_yok", "b2", md(b2, "(true|useuri|", "(useuri|"), [("cookieless-true", None)], False),
          ("b2_anahtar_yok_say", "b2", md(b2, 'if (match(t, "uselegacypathhandling"))', "if (0)"), [("switch-true", None)], False),
          ("b2_true_false_onceligi", "b2", md(md(b2, sw, "if rec sw false; then echo"), "elif rec sw false; then echo", "elif rec sw true; then echo"), [("switch-true-false", None)], False),
          ("b2_en_dusuk_yerine_ilk", "b2", md(b2, "!s || num($3) < m", "!s"), [("alt-klasor-yuksek", None)], False),
          ("b2_buyuk_harf_webconfig", "b2", md(b2, "grep -aiE '(^|/)web" + B + ".config$'", "grep -aE '(^|/)web" + B + ".config$'"), [("klasik-buyuk-harf", None)], False),
          ("b2_bosluklu_yol_bolunur", "b2", md(b2, 'sc "$f" | awk -v W="$f"', "sc $f | awk -v W=$f"), [("klasik-bosluklu", None)], False),
          ("b2_compilation_okunmaz", "b2", md(b2, 'e == "hr" || e == "co"', 'e == "hr"'), [("compilation-tek-48", None), ("httpruntime-yok", None)], False),
          ("b2_compilation_yedegi_yok", "b2", md(b2, '[ -z "$HK" ] && { X=$CK; XP=$CP; XV=$CV;', '[ -z "$HK" ] && { X=; XP=$CP; XV=$CV;'), [("compilation-tek-48", None), ("httpruntime-yok", None)], False),
          ("b2_ayni_satirdaki_ikinci_oge", "b2", md(b2, "j <= n; j++", "j <= 2; j++"), [("minified-hr-ck", None), ("minified-ck-hr", None)], False),
          ("b2_yuzey_ashx_asmx_yok", "b2", md(b2, "(aspx|ascx|ashx|asmx|master|svc|cshtml|vbhtml)", "(aspx|ascx)"), [("yuzey-ashx-asmx", None)], False),
          ("b2_yuzey_global_yok", "b2", md(b2, "|global" + B + ".asax$", ""), [("klasik-global-yalniz", None)], False),
          ("b2_anahtar_satiri_icerigi_basar", "b2", md(b2, 'echo "legacy-switch: FOUND $RP value=$RV"', 'echo "legacy-switch: FOUND $RP value=$RV $(sed -n "${RP##*:}p" "${RP%:*}")"'), [("switch-true", None)], False),
          ("b2_cookieless_satiri_icerigi_basar", "b2", md(b2, 'sessionState cookieless=$RV"', 'sessionState cookieless=$RV $(sed -n "${RP##*:}p" "${RP%:*}")"'), k45, False)]
    return m


def _kos(x, bash, ust):
    ad, tur, betik, hangi, kabuk = x
    return ad, bool(G.sorunlar(betik, tur, bash, ust, hangi, isci=1, kabuk=kabuk))


def _metin_say(b1, b2):
    """[(ad, hedef Y, yakti_mi)]: sentetik agacta metin mutantlari (bash GEREKMEZ)."""
    return [(f"metin_{ad}", y, bool(G.metin_sorunlar(_oku(agac))[y])) for ad, agac, y in metin_mutantlari(b1, b2)]


def _betik_say(b1, b2, bash):
    with gecici_dizin("dotnet-", G.REPO) as ust, ThreadPoolExecutor(max_workers=6) as ex:
        return list(ex.map(lambda x: _kos(x, bash, ust), betik_mutantlari(b1, b2)))


def mutant_sonuclari(kok, betik_dizin, bash):
    """[(ad, yakti_mi)]: metin mutantlari (sentetik agac) + betik mutantlari (bash gerekir)."""
    b1, _ = G.betik_al(kok, betik_dizin, F.BETIK["y1"])
    b2, _ = G.betik_al(kok, betik_dizin, F.BETIK["y3"])
    return [(a, k) for a, _, k in _metin_say(b1, b2)] + (_betik_say(b1, b2, bash) if bash else [])


def _hata_atar(fn, hata):
    try:
        fn()
    except hata:
        return True
    return False


def _kapi_vakalari(bash):
    """kapi()/y_sonuclari() sozlesmesi: zaman asimi ÖLÇÜLEMEDİ (cokmez); betik_dizin kipi PASS DEGIL; CRLF skill dosyasi hata."""
    eski_y, eski_d = G.y_sonuclari, G._davranis

    def zaman(*a, **k):
        raise subprocess.TimeoutExpired("bash", 1)
    G.y_sonuclari = zaman
    try:
        kapi_sonuc = G.kapi()[0]
    finally:
        G.y_sonuclari = eski_y
    G._davranis = lambda *a, **k: {"Y1": [], "Y3": []}
    try:
        durum = {d for d, _ in G.y_sonuclari(G.REPO, "x").values()}
    finally:
        G._davranis = eski_d
    with gecici_dizin("dotnet-crlf-", G.REPO) as t:
        p = t / "skills" / "gedik-tr" / "references"
        p.mkdir(parents=True)
        (p / "x.md").write_bytes(b"satir\r\nikinci\r\n")
        crlf = _hata_atar(lambda: G.disk_oku(t)("tr", "references/x.md"), ValueError)
    return [("dotnet_kapi_zaman_asimi", kapi_sonuc == G.OLCULEMEDI, True, "kapi(): zaman aşımı (TimeoutExpired) çökmez, ÖLÇÜLEMEDİ yazar"),
            ("dotnet_betik_dizin_pass_degil", "PASS" not in durum and durum <= {G.OLCULEMEDI}, True, "--betik-dizin kipinde metin eşikleri PASS değil ÖLÇÜLEMEDİ raporlanır"),
            ("dotnet_crlf_skill_dosyasi", crlf, True, "CRLF'li (CR baytlı, git blob'u LF olmayan) skill dosyası kırmızı yakar (universal-newline gizlemez)")]


def vakalar(kok, betik_dizin, bash):
    """oz_test_vakalari parcasi: gercek betikler kirmizi yakmaz · sentetik agac PASS · her mutant KIRMIZI."""
    b1, p1 = G.betik_al(kok, betik_dizin, F.BETIK["y1"])
    b2, p2 = G.betik_al(kok, betik_dizin, F.BETIK["y3"])
    with gecici_dizin("dotnet-", G.REPO) as ust:
        v = [("dotnet_gercek_b1", bool(p1 + G.sorunlar(b1, "b1", bash, ust, kabuk=True)), False, f"D1 gönderilen dotnet-triyaj.sh: {len(G.B1_KUME)} fixture beklenene eşit, çıktı hijyeni 0, salt-okuma, set -eu"),
             ("dotnet_gercek_b2", bool(p2 + G.sorunlar(b2, "b2", bash, ust, kabuk=True)), False, "D1 gönderilen dotnet-onkosul.sh: tüm fixture + aile koruması beklenene eşit, salt-okuma, set -eu")]
    ham = G.metin_sorunlar(_oku(sentetik(b1, b2)))
    v += [(f"dotnet_sentetik_{y}", bool(s), False, f"D1 sentetik skill ağacı {y} metin eşiklerini geçer") for y, s in ham.items()]
    metin = _metin_say(b1, b2)
    for y in ("Y1", "Y2", "Y3"):
        yasayan = [a for a, h, k in metin if h == y and not k]
        n = sum(h == y for _, h, _ in metin)
        v.append((f"dotnet_metin_mutantlari_{y}", not yasayan, True, f"D2 {y} metin mutantları ({n}: belirteç silme, kilit silme/çoğaltma, CVE/KB/istismar/komut ekleme, bölüm sırası, blok farkı) hepsi KIRMIZI yakmalı; yaşayan: {yasayan[:5]}"))
    return v + _kapi_vakalari(bash) + [(f"dotnet_mutant_{ad}", yakti, True, f"D2 betik mutantı '{ad}' KIRMIZI yakmalı") for ad, yakti in _betik_say(b1, b2, bash)]


if __name__ == "__main__":
    import dotnet_oynat
    sys.exit(dotnet_oynat.pozitif_kontrol())
