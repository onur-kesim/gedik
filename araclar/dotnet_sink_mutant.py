#!/usr/bin/env python3
"""dotnet_sink_mutant.py — v2.16.0 Y4/Y5 mutantlari (D1 kor kapi + D2 mutant; dotnet_sink.py'nin yardimcisi). Davranis mutantlari: her denetimin cagri satiri kapatilir (19 + 11) · `nm()`→NONE ·
istismar dizgisi basan · satir icerigi basan · dosya govdesi basan (kanarya) · GEVSETME (yakin-iska: bir koruma/istisna kaldirilir, temiz fixture'ta yanlis-pozitif dogmali) · DILIM (chk ve on-gecis
dongusu: 99'luk dilim, +200 adim, `"${P[0]}"`) · KOL (her alternatif kol/anahtar sozcuk tek tek silinir → kollar agacinda n dusmeli) · tuzak (bin/obj/node_modules/.git buyuk-kucuk harf) · ikili dosya (UTF-16).
Metin mutantlari: SENTETIK mini skill agaci (TR+EN, EK 2 basliklari; gercek betikler gomulu) bellekte bozulur: baslik · blok · TR≠EN bayt · bolum disi blok · CRLF · sabit numara · istismar dizgisi ·
NemesIIS ornegi · belirtec silme (BELIRTEC + Y5_BELIRTEC) · trace/elmah/swagger'in pasife/bolume tasinmasi, aktif §4'ten silinmesi, `yerel.sh`/yerel-kopya ve ANLAM (istek ATILMAZ/DENENMEZ) ifadelerinin
silinmesi/tersine cevrilmesi. Hepsi KIRMIZI yakmali. Yalniz standart kutuphane."""
import contextlib
import re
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
_MK = "[^A\\\"'#\\$%{<[@]"  # machineKey yer tutucu baslangic sinifi: her karakter ayri silinir (mk/web.config'te her biri icin ornek var)
HOLDER_MUTANT = [(f"machinekey_yer_tutucu_{n}", _MK, _MK.replace(c, y, 1)) for n, c, y in (("diyez", "#", ""), ("dolar", "\\$", ""), ("yuzde", "%", ""), ("suslu", "{", ""), ("aci", "<", ""), ("koseli", "[@", "@"), ("monya", "@", ""))] + [
    (f"yer_tutucu_{n}", e, y) for n, e, y in (  # HOLDER: TAM deger yer tutucusu dallari ve anahtar-soneki dallari tek tek silinir → temiz fixture'ta yanlis-pozitif (V2-09/V2-10/V5-08)
        ("aci", r'(<[^>"]*>|\$\{[^}"]*\}|', r'(\$\{[^}"]*\}|'), ("dolar_suslu", r'\$\{[^}"]*\}|\$\(', r'\$\('), ("dolar_parantez", r'\$\([^)"]*\)|#\{', r'#\{'), ("diyez", r'#\{[^}"]*\}#?|%[^%', r'%[^%'), ("yuzde", r'%[^%"]+%|\{\{', r'\{\{'),
        ("cift_suslu", r'\{\{[^}"]*\}\}|\[\[', r'\[\['), ("cift_koseli", r'\[\[[^]"]*\]\]|@Microsoft', "@Microsoft"), ("keyvault", r'@Microsoft\.KeyVault\([^"]*\)|(change', "(change"), ("changeme", "(change|replace)[-_ ]?me|your", "your"),
        ("your", "your[-_ a-z]*|todo", "todo"), ("todo", "todo|x{3,}", "x{3,}"), ("xxx", r"x{3,}|\*{3,}", r"\*{3,}"), ("yildiz", r"\*{3,}|__", "__"), ("alt_cizgi", "__[a-z0-9_]+__|https?", "https?"), ("url", r'|https?://[^@"[:space:]]*)', ")"),
        ("esittir_pwd", r'\s*:\s*"|(password|pwd|accountkey', r'\s*:\s*"|(password|accountkey'), ("esittir_accountkey", r'\s*:\s*"|(password|pwd|accountkey|', r'\s*:\s*"|(password|pwd|'),
        ("esittir_sharedaccesskey", r"|sharedaccesskey)\s*=\s*|://", r")\s*=\s*|://"), ("kimlik_url_kolu", r'|://[^:/@"[:space:]]+:)(', ")("),
        ("ad_policy", "(policy|type|", "(type|"), ("ad_type", "|type|lifetime|", "|lifetime|"), ("ad_lifetime", "|lifetime|name|", "|name|"), ("ad_name", "|name|length|", "|length|"), ("ad_length", "|length|expir[a-z]*|", "|expir[a-z]*|"),
        ("ad_expir", "|expir[a-z]*|endpoint|", "|endpoint|"), ("ad_endpoint", "|endpoint|header)", "|header)"), ("ad_header", "|endpoint|header)", "|endpoint)"))]
SIR_KOL = (("pwd_kolu", r'|(password|pwd|accountkey|sharedaccesskey)\s*=\s*(<[^>"]*>|[^;"[:space:]]+)', "", "kollar"), ("accountkey_kolu", r'(password|pwd|accountkey|sharedaccesskey)\s*=\s*(<[^>"]*>|', r'(password|pwd|sharedaccesskey)\s*=\s*(<[^>"]*>|', "kollar"),
           ("sharedaccesskey_kolu", r'(password|pwd|accountkey|sharedaccesskey)\s*=\s*(<[^>"]*>|', r'(password|pwd|accountkey)\s*=\s*(<[^>"]*>|', "kollar"), ("aci_deger_yok", r'\s*=\s*(<[^>"]*>|[^;"[:space:]]+)', r'\s*=\s*([^;"[:space:]]+)', "temiz"),
           ("mongo_kolu", r'|mongodb(\+srv)?://[^:/@"[:space:]]+:[^@"[:space:]]+@', "", "kollar"), ("mongo_srv_yok", r"mongodb(\+srv)?://", "mongodb://", "kollar"))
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
    "yapi": [("machinekey_otomatik_istisnasi_yok", "(A[^u\\\"']|[^A\\\"'#\\$%{<[@]${N})", "${N}${N}"), *HOLDER_MUTANT,
             ("detailed_local_only", "errorMode\\s*=\\s*${Q}Detailed${Q}", "errorMode\\s*=\\s*${Q}Detailed[A-Za-z]*${Q}"), ("debug_false", "debug\\s*=\\s*${Q}[Tt]rue${Q}", "debug\\s*=\\s*${Q}[A-Za-z]*${Q}"),
             ("custom_errors_remoteonly", "mode\\s*=\\s*${Q}[Oo]ff${Q}", "mode\\s*=\\s*${Q}[A-Za-z]*${Q}"), ("key_xml_ad_baslangici_yok", "(^|/)key-[^/]*\\.xml$|", "key-[^/]*\\.xml$|"),
             ("version_header_false", "enableVersionHeader\\s*=\\s*${Q}[Tt]rue${Q}", "enableVersionHeader\\s*=\\s*${Q}[A-Za-z]*${Q}"), ("trace_false", "<trace\\s[^>]*enabled\\s*=\\s*${Q}[Tt]rue${Q}", "<trace\\s[^>]*enabled\\s*=\\s*${Q}[A-Za-z]*${Q}"),
             ("ep_deger_sarti_yok", "tokenChecking\\s*=\\s*${Q}None${Q}", "tokenChecking\\s*=\\s*${Q}[A-Za-z]*${Q}"), ("ep_flags_none", "<extendedProtection[^>]*tokenChecking\\s*=", "<extendedProtection[^>]*="),
             ("ep_kapali_auth", "?enabled\\s*=\\s*${Q}[Tt]rue${Q}[^>]*/>", "?enabled\\s*=\\s*${Q}[A-Za-z]*${Q}[^>]*/>"), ("ep_ayni_satir_kapanis_yok", "[Tt]rue${Q}[^>]*/>", "[Tt]rue${Q}[^>]*>"),
             ("pdb_uzanti_sonu_yok", "'\\.pdb$'", "'pdb'"), ("development_disi_ayar", "appsettings\\.development\\.json$", "appsettings\\.[A-Za-z]*\\.json$"),
             ("yorum_ayiklama_yok", 'awk "$STRIP" "${P[@]}" 2>/dev/null | grep -aE', 'grep -nHa \'\' "${P[@]}" 2>/dev/null | grep -aE'),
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
             ("interp_format_yok", r"[Ss]tring\.(Format|Concat|Join))'", r"[Ss]tring\.(Concat|Join))'", "kollar"), ("interp_concat_yok", "(Format|Concat|Join))'", "(Format|Join))'", "kollar"),
             ("interp_join_yok", "(Format|Concat|Join))'", "(Format|Concat))'", "kollar"), ("interp_buyuk_s_yok", r"[Ss]tring\.(Format|Concat|Join))'", r"string\.(Format|Concat|Join))'", "kollar"),
             ("process_arti_yok", r'(\+|$INTERP)"', '($INTERP)"', "kollar"), ("cs_razor_yok", "CS='\\.(cs|cshtml|razor|", "CS='\\.(cs|cshtml|", "kollar"), ("cs_master_yok", "master|svc)$'", "svc)$'", "kollar"), ("cs_svc_yok", "|svc)$'", ")$'", "kollar"),
             ("bulma_razor_yok", "cshtml|razor|aspx|ascx|ashx|asmx|master|svc|config", "cshtml|aspx|ascx|ashx|asmx|master|svc|config", "kollar"), ("bulma_master_yok", "asmx|master|svc|config|vb", "asmx|svc|config|vb", "kollar"),
             ("bulma_svc_yok", "master|svc|config|vb", "master|config|vb", "kollar"), ("interpolasyon_ayiklama_yok", 'gsub(/[$]@?"[^"]*[{][^"]*"/, "V", l); ', "", "kollar"),
             ("bulma_buyuk_kucuk_harf", '| grep -iE "\\.($NE|json)\\$|^find:"', '| grep -E "\\.($NE|json)\\$|^find:"', "kollar"),  # .NET yuzeyi (V2-02): `.cs` yok + .vb/.vbhtml/.dll/.exe var → NOT_MEASURED
             ("x_say_yok", '[ "$X" -gt 0 ] && nm', "false && nm", "netyuzey"), ("x_hesabi_yok", "X=$(printf '%s\\n' \"${FA[@]}\" | grep -ciE \"\\.($NE)\\$\")", "X=0", "netyuzey"), ("ne_vb_yok", "config|vb|vbhtml|dll|exe'", "config|vbhtml|dll|exe'", "netyuzey"),
             ("ne_vbhtml_yok", "|vb|vbhtml|", "|vb|", "netyuzey"), ("ne_dll_yok", "|vbhtml|dll|", "|vbhtml|", "netyuzey"), ("ne_exe_yok", "|dll|exe'", "|dll'", "netyuzey"),
             ("fl1_yok", "FNR == 1 { fl(1); fn = FILENAME", "FNR == 1 { fn = FILENAME", "sozlesme"), ("u_grep_m1_yok", 'grep -nHaE -m1 -- "$u"', 'grep -nHaE -- "$u"', "sozlesme"), ("chk_ifs_yok", "P C W IFS=$'\\n'; R=", "P C W; R=", "sozlesme")],  # V2-16
    "yapi": [("g_modu_ilk_dosya", 'awk "$STRIP" "${P[@]}"', 'awk "$STRIP" "${P[0]}"', "buyuk"), ("o_modu_ilk_dosya", 'grep -noHaiE -- "$t" "${P[@]}"', 'grep -noHaiE -- "$t" "${P[0]}"', "buyuk"),
             ("konum_siniri_alti", '[ "$n" -le 5 ] && s="$s $l"', '[ "$n" -le 6 ] && s="$s $l"', "kollar"), ("nm_yerine_na", '[ -n "${8:-}" ] && sel \'\\.config$\' && nm "$id" "$8" ||', "false ||", "buyuk"),
             ("e_modu_buyuk_kucuk", 'grep -iE "$3"', 'grep -E "$3"', "kollar"),
             ("yorum_sonrasi_satir_kayip", "l = substr(l, i + 3); c = 0", 'l = ""; c = 0', "kollar"), ("hukum_tum_satira", "grep -noHaiE", "grep -nHaiE", "kollar"),
             ("bulma_buyuk_kucuk_harf", "| grep -iE '\\.(config|json)$|^find:'", "| grep -E '\\.(config|json)$|^find:'", "kollar"), ("yorum_sifirlama_yok", "FNR == 1 { c = 0 } ", "", "sozlesme"), ("chk_ifs_yok", "i f P IFS=$'\\n'; R=", "i f P; R=", "sozlesme"),
             ("okunamaz_find_b", "-print 2>&1 | sort)", "-print 2>/dev/null | sort)", "okunamaz"), ("okunamaz_ue_yok", "U=$UE;", "U=0;", "okunamaz")]}
ORTAK = [("dilim_dongusu_atlar", "i += 100))", "i += 200))", "buyuk"), ("dilim_99", "${S[@]:i:100}", "${S[@]:i:99}", "buyuk"), ("on_gecis_dilim_atlar", "k += 100))", "k += 200))", "buyuk"),
         ("on_gecis_dilim_99", "${FA[@]:k:100}", "${FA[@]:k:99}", "buyuk"), ("on_gecis_okunabilir_yok", "grep -lI ''", "grep -lI 'ZZNEVER'", "utf16"), ("on_gecis_ikili_listelenmez", '[ -s "$f" ] && FU+=("$f")', ":", "utf16"), ("okunamayan_sayilmaz", "$(printf '%s\\n' \"${FU[@]}\" | grep -ciE \"$1\")", "0", "utf16"),
         ("un_sabit_1", "$U path(s) unreadable", "1 path(s) unreadable", "utf16"), ("okunamaz_grep_stderr", '"${P[@]}" 2>&1);', '"${P[@]}" 2>/dev/null);', "okunamaz"), ("okunamaz_find_a", "-print 2>&1 | grep -iE", "-print 2>/dev/null | grep -iE", "okunamaz"),
         ("okunamaz_ud_say", "find:*) UD=$((UD+1)) ;;", "find:*) : ;;", "okunamaz"), ("okunamaz_fu_hata", 'FU+=("${f%: *}") ;;', ": ;;", "okunamaz"), ("okunamaz_sel_ud", "+ UD ));", "+ 0 ));", "okunamaz"),
         ("okunamayan_none", 'elif [ "$U" -gt 0 ]; then un "$1"; else', 'elif false; then un "$1"; else', "utf16"), ("sel_buyuk_kucuk_harf", 'grep -iE "$1")); U=', 'grep -E "$1")); U=', "kollar")]
YEDI = {"sink": [("budama_bin", "-iname bin ", "-name bin "), ("budama_obj", "-iname obj ", "-name obj "), ("budama_node_modules", "-iname node_modules ", "-name node_modules "), ("budama_git", "-iname .git ", "-name .git ")],
        "yapi": [("budama_bin", "-iname bin ", "-name bin "), ("budama_obj", "-iname obj ", "-name obj "), ("budama_node_modules", "-iname node_modules ", "-name node_modules "), ("budama_git", "-iname .git ", "-name .git ")]}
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
    "extended-protection-off": [("tokenChecking\\s*=\\s*${Q}None${Q}", "tokenChecking\\s*=\\s*\"None\""), ("|<windowsAuthentication\\s([^>]*\\s)?enabled\\s*=\\s*${Q}[Tt]rue${Q}[^>]*/>", ""), ("([^>]*\\s)?", ""), ("${Q}[Tt]rue${Q}", "${Q}true${Q}")],
    "dataprotection-key": [("|(^|/)DataProtection-Keys/", "")]}
YASAK_MUTANT = tuple((f"y_{w}", f"{w} x") for w in S.KOMUT) + (  # V2-08: S.KOMUT'taki HER sozcuk + ozel bicimler (ag, indirme, yazma, yurutme, ROOT'a yonlendirme) statik kapida KIRMIZI (sebep: yasak komut/yonlendirme)
    ("y_dev_tcp", "exec 3<>/dev/tcp/192.0.2.1/80"), ("y_dev_udp", "echo x >/dev/udp/192.0.2.1/9"), ("y_git_clone", "git clone x"), ("y_git_fetch", "git fetch x"), ("y_git_pull", "git pull x"), ("y_git_push", "git push x"), ("y_sed_i", "sed -i s/a/b/ x"),
    ("y_bash_c", "bash -c x"), ("y_sh_c", "sh -c x"), ("y_find_delete", "find . -delete"), ("y_find_exec", "find . -exec x {} ;"), ("y_find_execdir", "find . -execdir x {} ;"), ("y_yonlendirme", 'echo "$ROOT" > /tmp/dump'),
    ("y_yonlendirme_ekle", 'printf x >> "$ROOT/f"'), ("y_yonlendirme_fd", "echo x 1>y"), ("y_yonlendirme_bitisik", "echo x>y"), ("y_yonlendirme_hepsi", "echo x &> y"), ("y_openssl_baglan", "openssl s_client -connect x:443"))
YAPI_ONLY = {"custom-errors-off", "compilation-debug", "trace-enabled", "http-errors-detailed", "machinekey-in-repo", "version-header", "extended-protection-off", "dataprotection-key"}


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
    """appsettings-secret: `KW` anahtar sozcukleri BETIKTEN okunup tek tek silinir (+ `api[-_]?key` yari kollari) + `=`/mongodb kollari (SIR_KOL); yer tutucu kollari GEVSEK'te (temiz)."""
    satir = next(x for x in betik.split("\n") if x.startswith("KW='"))
    kw = satir[4:-1].split("|")
    m = [(f"sir_sozcugu_{re.sub('[^a-z0-9]', '', w)}", _dene(O.mutant_degistir, betik, satir, "KW='" + "|".join(x for x in kw if x != w) + "'"), ("kollar",)) for w in kw]
    m += [(f"sir_{n}", _dene(O.mutant_degistir, betik, satir, satir.replace("api[-_]?key", y)), ("kollar",)) for n, y in (("api_tire_yok", "api[_]?key"), ("api_alt_cizgi_yok", "api[-]?key"))]
    return m + [(f"sir_{n}", _dene(O.mutant_degistir, betik, e, y), (h,)) for n, e, y, h in SIR_KOL]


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


def _calistir(is_, yoklama=True):
    """yoklama=False YALNIZ pozitif kontrolde: yoklamayi yok sayan (CI'da 12 KOR veren) kosucu."""
    ad, ad_m, betik_m, hangi, bash = is_
    S.OKUNAMAZ.atlandi = False
    yakti = betik_m is not None and bool(S.sorunlar(betik_m, ad, bash, hangi))
    if yoklama and hangi == ("okunamaz",) and S.OKUNAMAZ.atlandi:  # EK 6: temel vakanin AYNI yoklamasi etkisiz dedi (root/ACL/runner): mutant sinanamaz → adiyla ATLANDI (KOR degil, sessiz PASS degil; pozitif_kontrol sayar)
        return f"{S.Y[ad]}_{ad_m}_ATLANDI(platform)", True
    return f"{S.Y[ad]}_{ad_m}", yakti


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
                                                                   ("nuget_exe", "nuget.exe restore"), ("rm_exe", "rm.exe -rf x"), ("bin_rm", "/bin/rm -rf x"), ("wget_exe", "wget.exe x"), ("msbuild_exe", "msbuild.exe x"), *YASAK_MUTANT)})
        sonuc += [(f"{S.Y[ad]}_statik_{n}", m != b and bool(S.betik_sorunlari(m, ad, S.BETIK_TAVAN if n == "uzun_betik" else 10 ** 9))) for n, m in bozuk.items()]  # uzunluk kurali yalniz uzun_betik'te: sink 12 bayt payda; baska mutanti uzunluk kirmizi yapmasin (yanlis sebep)
    return sonuc


@contextlib.contextmanager
def _yoklama(etkili):
    """F.kilitle yerine SAHTE yoklama (kilit UYGULAMAZ, yalniz `etkili` yield eder): etkisiz/etkili platformu taklit eder (EK 6)."""
    gercek = F.kilitle

    @contextlib.contextmanager
    def sahte(yollar):
        yield etkili
    F.kilitle = sahte
    try:
        yield
    finally:
        F.kilitle = gercek


def yoklama_vakalari(b):
    """EK 6 (CI 0cf06de: 12 okunamaz mutanti KOR): (a) yoklama etkisiz → hepsi ATLANDI(platform) · (b) etkili → hicbiri ATLANDI degil, hepsi KIRMIZI · (c) yoklamayi yok sayan kosucu etkisizde KOR birakir (a'yi KIRMIZI yakar)."""
    isler = [(ad, an, bm, h, bash_bul()) for ad in S.AD for an, bm, h in davranis_mutantlari(b[ad], ad) if h == ("okunamaz",)]

    def kos(etkili, yoklama=True):
        with _yoklama(etkili), ThreadPoolExecutor(max_workers=6) as ex:
            return list(ex.map(lambda i: _calistir(i, yoklama), isler))
    tamam = lambda r: len(r) == len(isler) >= 12  # noqa: E731 (beklenen 12 = Y4 5 + Y5 7; sayi koddan turetilir)
    a, e, c = kos(False), kos(True), kos(False, False)
    return [("dotnet_sink_yoklama_etkisiz_atlandi", tamam(a) and all("ATLANDI(platform)" in n and y for n, y in a), True, "EK 6 yoklama etkisiz → okunamaz mutantlarının HEPSİ ATLANDI(platform), hiçbiri KÖR değil"),
            ("dotnet_sink_yoklama_etkili_kirmizi", tamam(e) and all("ATLANDI" not in n and y for n, y in e), True, "EK 6 yoklama etkili → hiçbiri ATLANDI değil, hepsi KIRMIZI yakar"),
            ("dotnet_sink_mutant_yoklama_yok_sayilir", tamam(c) and not any(y for _, y in c), True, "EK 6 yoklamayı yok sayan koşucu etkisiz platformda 12 mutantı KÖR bırakır (CI belirtisi) → etkisiz-atlandı denetimi onu KIRMIZI yakar")]


def ek_vakalar(b):
    """[(ad, yakti_mi, beklenen, etiket)]: (1) --betik-dizin kipi ÖLÇÜLEMEDİ doner (PASS degil) · (2) CRLF'li skill dosyasi diskten okununca KIRMIZI · (3) LF dosya yesil."""
    v = yoklama_vakalari(b)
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
