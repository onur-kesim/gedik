#!/usr/bin/env python3
"""dotnet_sink_mutant.py — v2.16.0 Y4/Y5 mutantlari (D1 kor kapi + D2 mutant; dotnet_sink.py'nin yardimcisi). Davranis mutantlari: her denetimin cagri satiri kapatilir (19 + 10) · `nm()`→NONE ·
istismar dizgisi basan · satir icerigi basan · dosya govdesi basan (kanarya) · GEVSETME (yakin-iska: bir koruma/istisna kaldirilir, temiz fixture'ta yanlis-pozitif dogmali) · DILIM (chk ve on-gecis
dongusu: 99'luk dilim, +200 adim, `"${P[0]}"`) · KOL (her alternatif kol/anahtar sozcuk tek tek silinir → kollar agacinda n dusmeli) · tuzak (bin/obj/node_modules/.git buyuk-kucuk harf) · ikili dosya (UTF-16).
Metin mutantlari: SENTETIK mini skill agaci (TR+EN, EK 2 basliklari; gercek betikler gomulu) bellekte bozulur: baslik · blok · TR≠EN bayt · bolum disi blok · CRLF · sabit numara · istismar dizgisi ·
NemesIIS ornegi · belirtec silme (BELIRTEC + Y5_BELIRTEC) · trace/elmah/swagger'in pasife/bolume tasinmasi, aktif §4'ten silinmesi, `yerel.sh`/yerel-kopya ve ANLAM (istek ATILMAZ/DENENMEZ) ifadelerinin
silinmesi/tersine cevrilmesi. Hepsi KIRMIZI yakmali. Yalniz standart kutuphane."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dotnet_ortak as O  # noqa: E402
import dotnet_sink as S  # noqa: E402
import dotnet_sink_fixture as F  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402
from saha_oynat import bash_bul  # noqa: E402

ICERIK_ESKI, ICERIK_YENI = "l=${l%%:*}:${b%%:*}", "l=$l"  # rep(): `yol:satir:ICERIK` satiri kirpilmaz → icerik cikar
ICERIK_DOSYA = {"sink": "Data/EfRaw.cs", "yapi": "e/web.config"}
GEVSEK = {  # (ad, eski, yeni): koruma/istisna kaldirilir → yakin-iska fixture'ta yanlis-pozitif → temiz KIRMIZI
    "sink": [("efcore_enterpolasyon_sarti_yok", 'ExecuteSqlRawAsync)\\s*\\(.*$INTERP"', 'ExecuteSqlRawAsync)\\s*\\("'),
             ("yonlendirme_korumasi_yok", "'IsLocalUrl|LocalRedirect'", "'ZZZ_NEVER'"), ("guvenilir_kok_yok", "(WebRootPath|ContentRootPath|BaseDirectory)", "(ZZZ_NEVER)"),
             ("dize_ayiklama_yok", 'gsub(/@?"[^"]*"/, "", l); ', ""), ("gelistirme_korumasi_yok", "DEVGUARD='IsDevelopment|", "DEVGUARD='ZZZ_NEVER|"),
             ("gelistirme_dize_korumasi_yok", "|\"Development\"'", "'"), ("pencere_geri_bakis_yok", 'for (i = FNR - ENVIRON["B"]; i < FNR; i++)', "for (i = FNR; i < FNR; i++)"),
             ("iyi_huylu_ad_yok", "'(Login|Logout|", "'(ZZZ_NEVER|Logout|"), ("antiforgery_korumasi_yok", "'ValidateAntiForgeryToken|AutoValidateAntiforgeryToken'", "'ZZZ_NEVER'"),
             ("cors_kimlik_sarti_yok", "'AllowCredentials' 'every", "'' 'every"), ("cors_true_sarti_yok", "=>\\s*true\\s*\\)", "=>[^)]*\\)"),
             ("cors_anyorigin_tetikler", "'SetIsOriginAllowed\\s*\\([^)]*=>\\s*true\\s*\\)'", "'AllowAnyOrigin'"),
             ("toplu_atama_tek_arguman_yok", "[A-Za-z0-9_.]*\\s*\\)' '' 'model binding", "[A-Za-z0-9_.]*' '' 'model binding"),
             ("jwt_false_sarti_yok", "[:=]\\s*\"?[Ff]alse'", "[:=]\\s*\"?[A-Za-z]*'"), ("process_sabit_arguman_yok", '[^\\")[:space:]]', "[^)[:space:]]"),
             ] + [(f"guvenilir_{g}_yok", e, "") for g, e in (("mappath", "Server\\.MapPath\\(\\)|"), ("temp", "Path\\.GetTempPath\\(\\)|"), ("cwd", "Directory\\.GetCurrentDirectory\\(\\)|"), ("env", "|Environment\\.CurrentDirectory"))],
    "yapi": [("machinekey_otomatik_istisnasi_yok", "(A[^u\\\"']|[^A\\\"']${N})", "${N}${N}"), ("yer_tutucu_istisnasi_yok", "(<|\\{|\\$\\{|%|__|change|your|replace|x{3,}|\\*{3,}|todo|https?:)", "(ZZZ_NEVER)"),
             ("detailed_local_only", "errorMode\\s*=\\s*${Q}Detailed${Q}", "errorMode\\s*=\\s*${Q}Detailed[A-Za-z]*${Q}"), ("debug_false", "debug\\s*=\\s*${Q}[Tt]rue${Q}", "debug\\s*=\\s*${Q}[A-Za-z]*${Q}"),
             ("custom_errors_remoteonly", "mode\\s*=\\s*${Q}[Oo]ff${Q}", "mode\\s*=\\s*${Q}[A-Za-z]*${Q}"), ("key_xml_ad_baslangici_yok", "(^|/)key-[^/]*\\.xml$|", "key-[^/]*\\.xml$|"),
             ("version_header_false", "enableVersionHeader\\s*=\\s*${Q}[Tt]rue${Q}", "enableVersionHeader\\s*=\\s*${Q}[A-Za-z]*${Q}"), ("trace_false", "enabled\\s*=\\s*${Q}[Tt]rue${Q}", "enabled\\s*=\\s*${Q}[A-Za-z]*${Q}"),
             ("pdb_uzanti_sonu_yok", "'\\.pdb$'", "'pdb'"), ("development_disi_ayar", "appsettings\\.development\\.json$", "appsettings\\.[A-Za-z]*\\.json$"),
             ("url_istisnasi_yok", "|https?:)", ")"), ("yorum_ayiklama_yok", 'awk "$STRIP" "${P[@]}" 2>/dev/null | grep -aE', 'grep -nHa \'\' "${P[@]}" 2>/dev/null | grep -aE'),
             ("yorum_cok_satir_sizar", 'if (!i) { l = ""; break }', "if (!i) { break }"),]}

SINIR = {  # pencere/dilim sinirlari: *_kisa → yakin-iska yanlis-pozitif (temiz) · *_uzun → kirli tetik kacar (kirli) · dilim → buyuk (n tam olmali)
    "sink": [("ileri_pencere_kisa", '[ "$m" = x ] && a=3', '[ "$m" = x ] && a=2', "temiz"), ("ileri_pencere_uzun", '[ "$m" = x ] && a=3', '[ "$m" = x ] && a=4', "kirli"),
             ("geri_pencere_kisa", '[ "$m" = w ] && b=4', '[ "$m" = w ] && b=3', "temiz"), ("geri_pencere_uzun", '[ "$m" = w ] && b=4', '[ "$m" = w ] && b=5', "kirli"),
             ("g_modu_ilk_dosya", 'g) R+=$\'\\n\'$(grep -nHaE -- "$t" "${P[@]}"', 'g) R+=$\'\\n\'$(grep -nHaE -- "$t" "${P[0]}"', "buyuk"),
             ("fk_modu_ilk_dosya", 'C=($(grep -laE -- "$t" "${P[@]}"', 'C=($(grep -laE -- "$t" "${P[0]}"', "buyuk"),
             ("wx_modu_ilk_dosya", 'END { fl(1) }\' "${P[@]}")', 'END { fl(1) }\' "${P[0]}")', "buyuk"),
             ("s_modu_ilk_dosya", 'print FILENAME ":" FNR }\' "${P[@]}")', 'print FILENAME ":" FNR }\' "${P[0]}")', "buyuk"), ("fk_ilk_isabet_siniri_yok", 'grep -nHaE -m1 -- "$t" "${W[@]}"', 'grep -nHaE -- "$t" "${W[@]}"', "kollar"),
             ("konum_siniri_alti", '[ "$n" -le 5 ] && s="$s $l"', '[ "$n" -le 6 ] && s="$s $l"', "kollar"),
             ("interp_enterpolasyon_yok", "INTERP='(\\$@?\"|", "INTERP='(", "kollar"), ("interp_sol_birlestirme_yok", "|@?\"\\s*\\+|", "|", "kollar"), ("interp_sag_birlestirme_yok", "|\\+\\s*@?\\$?\"|", "|", "kollar"),
             ("interp_format_yok", "|string\\.Format)'", ")'", "kollar"), ("cs_razor_yok", "CS='\\.(cs|cshtml|razor|", "CS='\\.(cs|cshtml|", "kollar"), ("cs_master_yok", "master|svc)$'", "svc)$'", "kollar"), ("cs_svc_yok", "|svc)$'", ")$'", "kollar"),
             ("bulma_razor_yok", "cshtml|razor|aspx|ascx|ashx|asmx|master|svc|config", "cshtml|aspx|ascx|ashx|asmx|master|svc|config", "kollar"), ("bulma_master_yok", "asmx|master|svc|config|json", "asmx|svc|config|json", "kollar"),
             ("bulma_svc_yok", "master|svc|config|json", "master|config|json", "kollar"), ("interpolasyon_ayiklama_yok", 'gsub(/[$]@?"[^"]*[{][^"]*"/, "V", l); ', "", "kollar")],
    "yapi": [("g_modu_ilk_dosya", 'awk "$STRIP" "${P[@]}"', 'awk "$STRIP" "${P[0]}"', "buyuk"), ("o_modu_ilk_dosya", 'grep -noHaiE -- "$t" "${P[@]}"', 'grep -noHaiE -- "$t" "${P[0]}"', "buyuk"),
             ("konum_siniri_alti", '[ "$n" -le 5 ] && s="$s $l"', '[ "$n" -le 6 ] && s="$s $l"', "kollar"), ("nm_yerine_na", '[ -n "${8:-}" ] && sel \'\\.config$\' && nm "$id" "$8" ||', "false ||", "buyuk"),
             ("e_modu_buyuk_kucuk", 'grep -iE "$3"', 'grep -E "$3"', "kollar"),
             ("yorum_sonrasi_satir_kayip", "l = substr(l, i + 3); c = 0", 'l = ""; c = 0', "kollar"), ("hukum_tum_satira", "grep -noHaiE", "grep -nHaiE", "kollar")]}
ORTAK = [("dilim_dongusu_atlar", "i += 100))", "i += 200))", "buyuk"), ("dilim_99", "${S[@]:i:100}", "${S[@]:i:99}", "buyuk"), ("on_gecis_dilim_atlar", "k += 100))", "k += 200))", "buyuk"),
         ("on_gecis_dilim_99", "${FA[@]:k:100}", "${FA[@]:k:99}", "buyuk"), ("on_gecis_okunabilir_yok", "grep -lI ''", "grep -lI 'ZZNEVER'", "utf16"), ("on_gecis_ikili_listelenmez", '[ -s "$f" ] && FU+=("$f")', ":", "utf16"), ("okunamayan_sayilmaz", "U=$(printf '%s\\n' \"${FU[@]}\" | grep -ciE \"$1\")", "U=0", "utf16"),
         ("okunamayan_none", 'elif [ "$U" -gt 0 ]; then un "$1"; else', 'elif false; then un "$1"; else', "utf16"), ("sel_buyuk_kucuk_harf", 'grep -iE "$1")); U=', 'grep -E "$1")); U=', "kollar"),
         ("bulma_buyuk_kucuk_harf", "| grep -iE '", "| grep -E '", "kollar")]
YEDI = {"sink": [("budama_bin", "-iname bin ", "-name bin "), ("budama_obj", "-iname obj ", "-name obj "), ("budama_node_modules", "-iname node_modules ", "-name node_modules "), ("budama_git", "-iname .git ", "-name .git ")],
        "yapi": [("budama_bin", "-iname bin ", "-name bin "), ("budama_obj", "-iname obj ", "-name obj "), ("budama_node_modules", "-iname node_modules ", "-name node_modules "), ("budama_git", "-iname .git ", "-name .git ")]}
SIRLAR = ("password", "pwd", "passwd", "secret", "apikey", "api_key", "token", "accesskey", "privatekey", "signingkey", "jwtkey", "encryptionkey", "sharedkey")
KOL = {  # kimlik → [(eski, yeni)] CAGRI SATIRINDA TAM BIR kez gecen parca: her kol/alternatif tek tek silinir → kollar agacinda n dusmeli (R5-09)
    "sqli-efcore": [("ExecuteSqlRaw|", ""), ("|ExecuteSqlRawAsync", ""), ("FromSqlRaw|", "")],
    "sqli-sqlcommand": [("OleDb|", ""), ("Odbc|", ""), ("Npgsql|", ""), ("|DataAdapter", ""), ("\\\\\\$@?\\\"|", ""), ("|.*\\\"\\s*\\+", "")],
    "xss-html-raw": [("@?Html\\.Raw\\s*\\(|", ""), ("|Response\\.Write\\s*\\([^;]*Request(\\.|\\[)", ""), ("|<%=[^%]*Request(\\.|\\[)", "")],
    "open-redirect": [("(Permanent)?", ""), ("(\\[[^]]*\\])?", ""), ("(\\s*\\+[^,)]*)?", ""), ("(\\s*,\\s*(true|false))?", "")],
    "authz-no-authorize": [("|ControllerBase", ""), ("|ApiController", ""), ("([A-Za-z0-9_]+\\.)*(Controller", "(Controller")],
    "authz-allowanonymous": [(f"{n}|", "") for n in ("Logout", "SignIn", "SignOut", "Register", "SignUp", "Forgot", "Reset", "Confirm", "AccessDenied", "Error")] + [("|Health", "")],
    "csrf-antiforgery": [("Put|", ""), ("|Delete", ""), ("|Patch", ""), (" '\\[IgnoreAntiforgeryToken'", " ''")],
    "jwt-validation-off": [(f"{n}|", "") for n in ("ValidateIssuerSigningKey", "ValidateLifetime", "RequireHttpsMetadata", "RequireSignedTokens", "ValidateIssuer")] + [("|ValidateAudience", ""), ("[:=]\\s*\"?[Ff]alse", "[:=]\\s*[Ff]alse")],
    "deser-binaryformatter": [(f"|{n}", "") for n in ("LosFormatter", "ObjectStateFormatter", "NetDataContractSerializer", "SoapFormatter")],
    "deser-typenamehandling": [("TypeNameHandling\\.(All|Auto|Objects|Arrays)", "TypeNameHandling\\.(All|Auto)"), ("|[1-4])", ")"), ("\"?(All|Auto|Objects|Arrays|", "\"?(Auto|Objects|Arrays|")],
    "xml-dtd": [("|ProhibitDtd\\s*=\\s*false", ""), ("|XmlResolver\\s*=\\s*new\\s+XmlUrlResolver", "")],
    "process-start": [("Process\\.Start\\s*\\(\\s*[^\\\")[:space:]]|", "")],
    "mass-assignment": [("|UpdateModel|", "|"), ("|UpdateModelAsync)", ")")],  # `Try…` alt'lari `UpdateModel…` ile ZATEN eslesir (esdeger)
    "classic-validaterequest": [("|\\[ValidateInput\\(\\s*false", ""), ("|\\[AllowHtml\\]", ""), ("[Vv]alidateRequest\\s*=\\s*\"[Ff]alse\"|", "")],
    "classic-viewstatemac": [("master|", ""), ("config|", ""), ("|cs)", ")")],
    "custom-errors-off": [("${Q}[Oo]ff${Q}", "\"[Oo]ff\""), ("${Q}[Oo]ff${Q}", "${Q}Off${Q}")], "compilation-debug": [("debug\\s*=\\s*${Q}[Tt]rue${Q}", "debug\\s*=\\s*\"[Tt]rue\"")],
    "trace-enabled": [("enabled\\s*=\\s*${Q}[Tt]rue${Q}", "enabled\\s*=\\s*\"[Tt]rue\"")], "http-errors-detailed": [("${Q}Detailed${Q}", "\"Detailed\"")],
    "machinekey-in-repo": [("(validationKey|decryptionKey)", "(validationKey)"), ("(validationKey|decryptionKey)", "(decryptionKey)"), ("${N}{14,}", "${N}{33,}")],
    "version-header": [("${Q}[Tt]rue${Q}", "\"[Tt]rue\"")],
    "dataprotection-key": [("|(^|/)DataProtection-Keys/", "")]}
YAPI_ONLY = {"custom-errors-off", "compilation-debug", "trace-enabled", "http-errors-detailed", "machinekey-in-repo", "version-header", "dataprotection-key"}


def _dene(fn, *a):
    try:
        return fn(*a)
    except ValueError:
        return None


def _kes(betik, kimlik, eski, yeni):
    """Cagri satirinda `eski` TAM BIR kez gecmeli (yoksa/birden fazlaysa ValueError → kapi sorunu)."""
    satir = O.cagri_satiri(betik, kimlik)
    if satir.count(eski) != 1:
        raise ValueError(f"{kimlik}: {eski!r} {satir.count(eski)} kez")
    return betik.replace(satir, satir.replace(eski, yeni, 1), 1)


def _sirlar(betik):
    """appsettings-secret anahtar sozcukleri tek tek silinir (13) + `Pwd=` kolu + yer tutucu kollari tek tek (9)."""
    m = []
    for i, a in enumerate(SIRLAR):
        e, y = (("(password|pwd|passwd|", "(pwd|passwd|") if i == 0 else ((f"|{a})", ")") if i == len(SIRLAR) - 1 else (f"|{a}|", "|")))
        m.append((f"sir_sozcugu_{a}", _dene(O.mutant_degistir, betik, e, y), ("kollar",)))
    m.append(("sir_pwd_kolu", _dene(O.mutant_degistir, betik, "|(password|pwd)\\s*=\\s*[^;\"[:space:]]+'", "'"), ("kollar",)))
    h = ("(<|", r"|\{|", r"|\$\{|", "|%|", "|__|", "|change|", "|your|", "|replace|", "|x{3,}|", r"|\*{3,}|", "|todo|")
    return m + [(f"yer_tutucu_{i}", _dene(O.mutant_degistir, betik, e, "(" if i == 0 else "|"), ("temiz",)) for i, e in enumerate(h)]


def davranis_mutantlari(betik, ad):
    """[(ad, mutant betik | None, hangi)]: None = mutant uretilemedi (betikte nokta yok) → KAPI SORUNU (yakmadi sayilir)."""
    m = [(f"kapat_{k}", _dene(O.mutant_kapat, betik, k), ("kirli",)) for k in F.KIMLIK[ad]]
    m += [("nm_none", _dene(O.mutant_nm_none, betik), ("girdisiz",)), ("na_yerine_none", _dene(O.mutant_degistir, betik, "NOT_APPLICABLE no file of this type under ROOT", "NONE"), ("girdisiz",)), ("istismar_dizgisi", _dene(O.mutant_istismar, betik), ("kirli",)),
          ("icerik_basar_satir", _dene(O.mutant_degistir, betik, ICERIK_ESKI, ICERIK_YENI, True), ("kirli",)),
          ("icerik_basar_dosya", _dene(O.mutant_icerik, betik, ICERIK_DOSYA[ad]), ("kirli",))]
    m += [(f"gevsek_{g}", _dene(O.mutant_degistir, betik, e, y), ("temiz",)) for g, e, y in GEVSEK[ad]]
    m += [(f"sinir_{g}", _dene(O.mutant_degistir, betik, e, y), (h,)) for g, e, y, h in SINIR[ad]]
    m += [(f"ortak_{g}", _dene(O.mutant_degistir, betik, e, y), (h,)) for g, e, y, h in ORTAK]
    m += [(f"tuzak_{g}", _dene(O.mutant_degistir, betik, e, y, ad == "yapi" and g != "budama_bin"), ("temiz",)) for g, e, y in YEDI[ad]]
    m += [(f"kol_{k}_{i}", _dene(_kes, betik, k, e, y), ("temiz" if k == "authz-allowanonymous" else "kollar",)) for k, kollar in KOL.items() if (k in YAPI_ONLY) == (ad == "yapi") for i, (e, y) in enumerate(kollar)]
    return m + (_sirlar(betik) if ad == "yapi" else [])


def _calistir(is_):
    ad, ad_m, betik_m, hangi, bash = is_
    return f"{S.Y[ad]}_{ad_m}", betik_m is not None and bool(S.sorunlar(betik_m, ad, bash, hangi))


# ---------- sentetik mini skill agaci (metin esikleri) ----------
def _bolumler(dil, ad, betik):
    """(B-NET | E8) bolumu: baslik + duz metin (BELIRTEC + Y5_BELIRTEC) + betik blogu."""
    tr = dil == "tr"
    if ad == "sink":
        giris = ("Bu bölüm örnek bir iskelettir: 19 sink kimliği ölçülür, her satır `yol:satır` taşır, satır içeriği basılmaz. NemesIIS yalnız örnek bir sınıftır. VB.NET kaynakları TARANMAZ; zaman aşımı 600000 ms; UYGULANMAZ satırı mimari-yok yazılır." if tr else
                 "This section is an example skeleton: 19 sink ids are measured, every line carries `path:line`, no line content is printed. NemesIIS is only an example of a class. VB.NET sources are NOT scanned; timeout 600000 ms; a NOT_APPLICABLE line is written as mimari-yok.")
        return f"{S.BASLIK[(ad, dil)]}\n\n{giris}\n\n```bash\n{betik}\n```\n\n{'Kapanış.' if tr else 'Closing.'}"
    giris = ("`customErrors`, `machineKey` (değer basılmaz), `enableVersionHeader` (varsayılan), `appsettings.Development.json`, `.pdb` ve `DataProtection` anahtarları sevk edilmez; kaynak-kod ve artefakt birlikte bakılır; "
             "bağlantı dizeleri okunmaz; UYGULANMAZ satırı mimari-yok yazılır." if tr else "`customErrors`, `machineKey` (value not printed), `enableVersionHeader` (default), `appsettings.Development.json`, `.pdb` and `DataProtection` keys must not ship; "
             "kaynak-kod and artifact are read together; connectionStrings are not read; a NOT_APPLICABLE line is written as mimari-yok.")
    return f"{S.BASLIK[(ad, dil)]}\n\n{giris}\n\n```bash\n{betik}\n```\n\n{'Kapanış.' if tr else 'Closing.'}"


def _aktif(dil):
    tr = dil == "tr"
    madde = ("2. **ASP.NET yerel yoklamaları.** Yalnız yerel kopyada, `yerel.sh` ile `trace.axd`, `elmah.axd` ve `/swagger` istenir; bu yollara istek ATILMAZ canlıda ve pasifte, canlıda DENENMEZ.\n   Ek açıklama satırı."
             if tr else "2. **ASP.NET local probes.** On the local copy only, through `yerel.sh`, `trace.axd`, `elmah.axd` and `/swagger` are requested; no request is sent to these paths on live or in passive mode, and they are NOT tried on live.\n   An extra explanation line.")
    return ("# AKTİF DENETİM\n\n## 1. Kapı\n\nmetin\n\n## 4. YEREL KOPYA kipi\n\n1. **Konum.** metin\n" if tr else "# ACTIVE AUDIT\n\n## 1. Gate\n\ntext\n\n## 4. LOCAL COPY mode\n\n1. **Location.** text\n") + \
        madde + "\n3. Başka madde.\n\n" + ("### 4b. OLAY İZİ kipi\n\nmetin\n\n## 5. Raporlama\n" if tr else "### 4b. INCIDENT TRACE mode\n\ntext\n\n## 5. Report labels\n")


def sentetik(betikler):
    """{(dil, 'references/x.md'): metin}: tum Y4/Y5 metin esiklerini saglayan MINI agac (betikler = {ad: betik})."""
    t = {}
    for dil in ("tr", "en"):
        for ad in S.AD:
            t[(dil, S.DOSYA[ad])] = f"# SERİT\n\n## B20 — önceki\n\nmetin\n\n{_bolumler(dil, ad, betikler[ad])}\n\n## B9 — sonraki\n\nmetin\n"
        t[(dil, "references/aktif-denetim.md")] = _aktif(dil)
        t[(dil, "references/pasif-denetim.md")] = "# PASİF\n\n## 1. Başlıklar\n\n`X-AspNet-Version` başlığı okunur; ek istek yok.\n"
    return t


def sentetik_yaz(hedef, betikler, crlf=None):
    """Sentetik agaci diske `hedef/skills/...` olarak yazar; `crlf` verilirse o (dil, dosya) CRLF yazilir (autocrlf olayi)."""
    for (dil, dosya), metin in sentetik(betikler).items():
        p = Path(hedef) / S.DIL_DIZIN[dil] / dosya
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((metin.replace("\n", "\r\n") if (dil, dosya) == crlf else metin).encode("utf-8"))


def _okuyucu(agac):
    def oku(dil, dosya):
        if (dil, dosya) not in agac:
            raise FileNotFoundError(dosya)
        return agac[(dil, dosya)]
    return oku


def sentetik_sorunlari(betikler):
    """Bozulmamis sentetik agac: bos olmali (D1: metin esikleri PASS verebiliyor)."""
    t = sentetik(betikler)
    return [x for ad in S.AD for x in S.metin_sorunlari(_okuyucu(t), ad)[0]]


def _duz_degistir(metin, eski, yeni):
    """Kod bloklari DISINDAKI satirlarda `eski` → `yeni`."""
    return "\n".join(x if k else x.replace(eski, yeni) for x, k in S.satirlar(metin))


def _baslik_sonrasi(metin, baslik, ek):
    return metin.replace(baslik, baslik + "\n" + ek, 1)


def _metin_mutantlari(ad, dil, tr):
    """[(ad, (dil, dosya), fn(metin)→metin)]: tek dilde bozma."""
    d, b = S.DOSYA[ad], S.BASLIK[(ad, dil)]
    kotu = "GET /" + "a" * 90 + "/(X(b))/Windows/WinSxS/x"
    m = [("baslik_bozuk", d, lambda x: x.replace(" (v2.16.0)", "", 1)), ("blok_yok", d, lambda x: x.replace("```bash", "```text", 1)),
         ("blok_bayt_farki", d, lambda x: x.replace("READ-ONLY", "READ-ONLY.", 1)), ("blok_bolum_disinda", d, lambda x: x.replace("\n```bash\n", "\n---\n\n```bash\n", 1)),
         ("crlf", d, lambda x: x.replace("\n", "\r\n")), ("sabit_numara", d, lambda x: _baslik_sonrasi(x, b, "Örnek CVE-2026-12345.")), ("istismar_dizgisi", d, lambda x: _baslik_sonrasi(x, b, kotu)),
         ("nemesiis_orneksiz", d, lambda x: _baslik_sonrasi(x, b, "NemesIIS sınıfı.")), ("eksen_bolumde", d, lambda x: _baslik_sonrasi(x, b, "trace.axd istenir."))]
    m += [(f"belirtec_sil_{t}", d, lambda x, t=t: _duz_degistir(x, t, "ZZ")) for t in S.BELIRTEC[(ad, dil)] + (S.Y5_BELIRTEC if ad == "yapi" else ())]
    if ad == "yapi":
        n1, n2 = S.NEGATIF[dil]
        m += [("eksen_pasifte", "references/pasif-denetim.md", lambda x: x + "\n`trace.axd` yoklanır.\n"),
              ("eksen_4b_sonrasi", "references/aktif-denetim.md", lambda x: x.replace("trace.axd", "ZZ").replace("### 4b.", "trace.axd\n### 4b.", 1)),
              ("yerel_sh_yok", "references/aktif-denetim.md", lambda x: x.replace("`yerel.sh`", "`req.sh`")),
              ("yerel_kopya_yok", "references/aktif-denetim.md", lambda x: x.replace("yerel kopyada" if tr else "local copy", "sahada" if tr else "the site", 1)),
              ("anlam_istek_atilir", "references/aktif-denetim.md", lambda x: x.replace(n1, "bu yollara istek atılır" if tr else "requests are also sent to these paths")),
              ("anlam_canlida_denenir", "references/aktif-denetim.md", lambda x: x.replace(n2, "canlıda da denenir" if tr else "also tried on live"))]
        m += [(f"eksen_aktifte_yok_{t}", "references/aktif-denetim.md", lambda x, t=t: x.replace(t, "ZZ")) for t in S.EKSEN]
    return m


def metin_mutantlari(betikler):
    """[(ad, yakti_mi)]: her bozma `metin_sorunlari`ni bos olmaktan cikarmali (kor kapi degil)."""
    taban, sonuc = sentetik(betikler), []
    for ad in S.AD:
        for dil in ("tr", "en"):
            for ma, dosya, fn in _metin_mutantlari(ad, dil, dil == "tr"):
                t = dict(taban)
                t[(dil, dosya)] = fn(t[(dil, dosya)])
                degisti = t[(dil, dosya)] != taban[(dil, dosya)]
                sonuc.append((f"{S.Y[ad]}_metin_{dil}_{ma}", degisti and bool(S.metin_sorunlari(_okuyucu(t), ad)[0])))
    return sonuc


def statik_mutantlari(betikler):
    """[(ad, yakti_mi)]: betik METNI bozulur (yurutulmez): `betik_sorunlari` bos olmaktan cikmali."""
    sonuc = []
    for ad in S.AD:
        b, k = betikler[ad], F.KIMLIK[ad][0]
        c = O.cagri_satiri(b, k)
        bozuk = {"uzun_betik": b + "\n# " + "x" * 8000 + "\n", "cagri_satiri_cift": b.replace(c, c + "\n" + c, 1), "nm_satiri_cift": b.replace(O.NM_SATIRI, O.NM_SATIRI + "\n" + O.NM_SATIRI, 1),
                 "turkce_harf": b + "\n# şğ\n", "cr_satir_sonu": b.replace("\n", "\r\n"), "ilk_satir_yok": b.split("\n", 1)[1], "yasak_komut": b + "\ndotnet restore\n",
                 "sabit_numara": b + "\n# CVE-2026-12345\n", "eksen_betikte": b + "\n# trace.axd\n", "istismar_betikte": b + "\n# GET /" + "a" * 90 + "/(X(b))/Windows/WinSxS/x\n"}
        bozuk.update({f"yasak_{n}": b + f"\n{k_}\n" for n, k_ in (("curl_exe", "curl.exe -s x"), ("mutlak_yol", "/usr/bin/curl -s x"), ("degisken", "${CURL:-curl} -s x"), ("dotnet_exe", "dotnet.exe restore"),
                                                                   ("nuget_exe", "nuget.exe restore"), ("rm_exe", "rm.exe -rf x"), ("bin_rm", "/bin/rm -rf x"), ("wget_exe", "wget.exe x"), ("msbuild_exe", "msbuild.exe x"))})
        sonuc += [(f"{S.Y[ad]}_statik_{n}", m != b and bool(S.betik_sorunlari(m, ad))) for n, m in bozuk.items()]
    return sonuc


def ek_vakalar(b):
    """[(ad, yakti_mi, beklenen, etiket)]: (1) --betik-dizin kipi ÖLÇÜLEMEDİ doner (PASS degil) · (2) CRLF'li skill dosyasi diskten okununca KIRMIZI · (3) LF dosya yesil."""
    v = []
    with gecici_dizin("dnsink-ek-", S.REPO) as d:
        for ad in S.AD:
            (d / "b").mkdir(exist_ok=True)
            (d / "b" / S.BETIK[ad]).write_bytes(b[ad].encode("utf-8"))
        eski, S.sorunlar = S.sorunlar, lambda *a, **k: []
        try:
            r = [S._y_bir(S.REPO, ad, str(d / "b"), "bash")[0] for ad in S.AD]
        finally:
            S.sorunlar = eski
        v.append(("dotnet_sink_betik_dizin_olculemedi", r == ["ÖLÇÜLEMEDİ", "ÖLÇÜLEMEDİ"], True, "D4: --betik-dizin kipi metin eşiklerini atlar: sonuç PASS değil ÖLÇÜLEMEDİ"))
        for etiket, crlf, beklenen in (("lf", None, False), ("crlf", ("tr", S.DOSYA["sink"]), True)):
            sentetik_yaz(d / etiket, b, crlf)
            v.append((f"dotnet_sink_disk_{etiket}", bool(S.metin_sorunlari(S.disk_okuyucu(d / etiket), "sink")[0]), beklenen, f"D1 diskten okuma: {etiket.upper()} skill dosyası {'KIRMIZI' if beklenen else 'yeşil'}"))
    return v


def mutant_sonuclari(kok=S.REPO, betik_dizin=None):
    """[(ad, yakti_mi)]: davranis mutantlari (betik) + metin mutantlari (sentetik agac). Hepsi True olmali."""
    bash = bash_bul()
    try:
        b = S.betikler(kok, betik_dizin)
    except (ValueError, OSError):
        return [("betik_yok", False)]
    isler = [(ad, an, bm, h, bash) for ad in S.AD for an, bm, h in davranis_mutantlari(b[ad], ad)]
    with ThreadPoolExecutor(max_workers=6) as ex:
        return list(ex.map(_calistir, isler)) + statik_mutantlari(b) + metin_mutantlari(b)
