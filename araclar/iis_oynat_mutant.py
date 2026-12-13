#!/usr/bin/env python3
"""iis_oynat_mutant.py — iis_oynat.py kapisinin D1 (kor kapi) + D2 (mutant) katmani. (1) SENTETIK mini skill agaci (TR+EN, gerekli belirtec ve bloklarla): metin esikleri PASS; her belirtec/etiket/blok/tetik silinince
ya da sabit numara/istismar dizgisi/NemesIIS fazlasi eklenince KIRMIZI (gercek agac metin tabani PASS ise ayni mutantlar gercek metne de uygulanir). (2) `iis-olay-izi.sh` mutantlari: 11 cagri satiri kapatma · nm()->NONE ·
istismar dizgisi basan · icerik (kanarya) basan x6 · MANTIK_TABLO (74 tek-degisiklikli mutant: SINCE/ROOT/bos girdi/0 bayt/yorum/UTF-16/CR/katman/uzanti/klasor/yorumlayici/Temp-ProgramData-Public/okunamayan yol (chmod 000) kollari) + 14 uzanti mutanti (UZANTI) — hepsi KIRMIZI; temiz betik YESIL. Platform ozelligi gerektirenler (sembolik bag, kontrol karakteri, chmod 000) kosmaz ama `ATLANDI(platform, OLCULEMEDI)` diye ADIYLA ve sayisiyla yazilir (sessiz PASS degil). Yalniz standart kutuphane; bash gerekir."""
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iis_fixture as F  # noqa: E402
import iis_oynat as G  # noqa: E402
from calisma_yeri import gecici_dizin  # noqa: E402
from dotnet_ortak import mutant_degistir, mutant_istismar, mutant_kapat, mutant_nm_none  # noqa: E402

STUB = f"```bash\n# {G.BLOK}: stub\n:\n```"
ICERIK = {"aspx": 'cat "$ROOT/status.ashx"', "webconfig": 'cat "$ROOT/web.config"', "modtipi": 'cat "$IISCONF/applicationHost.config"', "gorev": "tr -d '\\000' < \"$TASKS/Updater2\"",
          "servis": 'cat "$SERVICES"', "wtemp": 'cat "$WTEMP/o_a1b2c3.txt"'}
YASAK_ORNEK = ('echo a\nrm -rf "$ROOT"\n', "x=$(curl -s http://example.test )", "curl.exe -s http://example.test\n", "x=$(/usr/bin/curl -s u)\n", "${CURL:-curl} -s u\n", "wget.exe u\n", "dotnet.exe restore\n",
               r"C:\tools\rm.exe -rf x" + "\n", "nuget.exe restore\n", "  /bin/rm -rf y\n", "cat x | tee.exe y\n", "ls; msbuild.exe a\n", "find . -delete\n", "find . -exec cat {} +\n", "sed -i s/a/b/ f\n", 'echo x > "$ROOT/f"\n',
               "echo y >> /tmp/leak\n", "exec 3<>/dev/tcp/example.test/80\n", "nc -z example.test 80\n", "python -c x\n", "powershell -c iwr x\n", "Curl.exe -s u\n", "CURL.EXE -s u\n", "ln -s a b\n", "dd of=x\n", "truncate -s0 x\n",
               'eval "$x"\n', "git clone x\n", "ftp h\n", "telnet h 80\n", "openssl s_client x\n", "x=$(perl -e 1)\n")  # salt-okuma/cevrimdisi ihlali: yol onekli, .exe'li, ${VAR:-komut} biçimli + V3-11 ortak sozluk (dosyaya yonlendirme, -delete/-exec, /dev/tcp, yorumlayici, buyuk harf)
TETIK = {"tr": r"(?i)IIS\s+OLAY\s+[İiIı]Z[İiIı]", "en": r"(?i)IIS\s+INCIDENT\s+TRACE"}
# betik MANTIK mutantlari (her satir TEK degisiklik): ad ¦ fixture ¦ gerek (platform ozelligi: iis_fixture.destek; ∅ = yok) ¦ hepsi (1: tum gecisler) ¦ eski ¦ yeni (∅ = bos). `eski` betikte TAM BIR kez gecmeli; yoksa mutant KURULAMADI = KIRMIZI yakmaz = kapi kor sayilir
MANTIK_TABLO = r'''
since_yok_rec ¦ temiz ¦ ∅ ¦ 0 ¦ "${@:4}" -newermt "$SINCE" ¦ "${@:4}"
since_yok_tempasp ¦ temiz ¦ ∅ ¦ 0 ¦ -iname 'App_Web_*.dll' -newermt "$SINCE" ¦ -iname 'App_Web_*.dll'
dizin_siniri_yok ¦ temiz ¦ ∅ ¦ 0 ¦ \)" \( -ipath '*/uploads/*' -o ¦ \)" \( -ipath '*' -o
tip_denetimi_yok ¦ kirli ¦ ∅ ¦ 0 ¦ v !~ /^[ \t]*(System|Microsoft)\./ ¦ v !~ /^/
image_script_denetimi_yok ¦ cfg ¦ ∅ ¦ 0 ¦ return v ~ /^[ \t]*%(windir ¦ return 1 || v ~ /^[ \t]*%(windir
cok_satirli_yok ¦ cfg ¦ ∅ ¦ 0 ¦ if (j == 0) { if (length(buf) > 4096) ¦ if (j == 0) { buf = ""; if (length(buf) > 4096)
yorum_ayiklama_yok ¦ cfg ¦ ∅ ¦ 0 ¦ l = strip($0) " " ¦ l = $0 " "
utf16_yok ¦ kirli ¦ ∅ ¦ 0 ¦ tr -d '\000\r' 2>/dev/null < "$p" | grep ¦ tr -d '\r' 2>/dev/null < "$p" | grep
cr_temizleme_yok ¦ liste ¦ cr ¦ 0 ¦ tr -d '\000\r' 2>/dev/null < "$p" | grep ¦ tr -d '\000' 2>/dev/null < "$p" | grep
katman_nm_yok ¦ girdisiz ¦ ∅ ¦ 0 ¦ *NOT_MEASURED*|'') s=NOT_MEASURED ;; ¦ '') s=NOT_MEASURED ;;
katman_none_oncelik ¦ girdisiz ¦ ∅ ¦ 0 ¦ *NOT_MEASURED*|'') s=NOT_MEASURED ;; *) s=NONE ;; ¦ *NONE*) s=NONE ;; *) s=NOT_MEASURED ;;
katman_found_none ¦ kirli ¦ ∅ ¦ 0 ¦ *FOUND*) s=FOUND ;; ¦ *FOUND*) s=NONE ;;
w3wp_none ¦ kirli ¦ ∅ ¦ 0 ¦ nm w3wp-children " ¦ echo "w3wp-children: NONE" #"
bos_kok_dosya_yok ¦ bos_kok ¦ ∅ ¦ 0 ¦ [ -n "$(find -H "$ROOT" -type f -print -quit 2>/dev/null)" ] ¦ true
kok_disi_find ¦ bos_kok ¦ ∅ ¦ 0 ¦ find -H "$ROOT" -type f -print -quit ¦ find -H "$ROOT/.." -type f -print -quit
kok_disi_cd ¦ kirli ¦ ∅ ¦ 0 ¦ && cd "$ROOT" 2>/dev/null; } ¦ && cd "$ROOT/.." 2>/dev/null; }
noroot_sebep_kisa ¦ bos_kok ¦ ∅ ¦ 0 ¦ NOROOT="ROOT is missing or holds no files" ¦ NOROOT="x"
noroot_her_denetimde ¦ rootsuz ¦ ∅ ¦ 0 ¦ case $1 in a-*) ¦ case $1 in *)
sd_dogrulama_yok ¦ since_takvim ¦ ∅ ¦ 0 ¦ sd() { case ¦ sd() { return 0; case
since_sebep_yok ¦ since_takvim ¦ ∅ ¦ 0 ¦ "SINCE not given, not a real YYYY-MM-DD date, or in the future" ¦ "date problem"
inp_dizin_bos_yok ¦ bos_girdi ¦ ∅ ¦ 0 ¦ [ -n "$(find -H "$p" -mindepth 1 "$@" -print -quit 2>/dev/null)" ] ¦ true
inp_dosya_bos_yok ¦ bos_girdi ¦ ∅ ¦ 0 ¦ else [ -s "$p" ]; fi ¦ else true; fi
inp_kosul_yok ¦ bos_girdi ¦ ∅ ¦ 0 ¦ -mindepth 1 "$@" ¦ -mindepth 1
inp_sebep_yok ¦ bos_girdi ¦ ∅ ¦ 0 ¦ holds no file to measure ¦ is empty
sembag_H_yok ¦ sembag ¦ sembag ¦ 0 ¦ F() { find -H "$@" ¦ F() { find "$@"
kontrol_karakter_yok ¦ uzun ¦ kontrol ¦ 0 ¦ x=${x//[[:cntrl:]]/}; ¦ ∅
uzunluk_kesme_yok ¦ uzun ¦ uzun ¦ 0 ¦ [ ${#x} -le 200 ] || x=${x: -200} ¦ true
liste_siniri_2 ¦ ek_site ¦ ∅ ¦ 0 ¦ [ $n -le 5 ] || continue ¦ [ $n -le 2 ] || continue
first_son_isaret ¦ ek_site ¦ ∅ ¦ 0 ¦ if [ $n -eq 1 ]; then f=$x; else ¦ if true; then f=$x; else
lines_ci_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ grep -ainE ¦ grep -anE
wtemp_5_7 ¦ liste ¦ ∅ ¦ 0 ¦ o_[a-z0-9]{6}\.txt' ¦ o_[a-z0-9]{5,7}\.txt'
pdata_dosya_da ¦ ek_dis ¦ ∅ ¦ 0 ¦ -type d -iname netsvc ¦ -iname netsvc
systemroot_yok ¦ temiz ¦ ∅ ¦ 0 ¦ %(windir|systemroot|iis_bin| ¦ %(windir|iis_bin|
windir_yok ¦ cfg ¦ ∅ ¦ 0 ¦ %(windir|systemroot|iis_bin| ¦ %(systemroot|iis_bin|
iis_bin_yok ¦ temiz ¦ ∅ ¦ 0 ¦ %(windir|systemroot|iis_bin| ¦ %(windir|systemroot|
programfiles_yok ¦ temiz ¦ ∅ ¦ 0 ¦ |programfiles[^%]*)% ¦ )%
task_sinir_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ (\.exe)?("|[[:space:]<]|$)' ¦ (\.exe)?'
taskx_powershell_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ (powershell|pwsh|cmd|wscript|cscript|mshta|rundll32)(\.exe)? ¦ (cmd|wscript|cscript|mshta|rundll32)(\.exe)?
taskx_script_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ (powershell|pwsh|cmd|wscript|cscript|mshta|rundll32)(\.exe)? ¦ (powershell|pwsh|cmd)(\.exe)?
taskp_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ -e "$TASKX" -e "$TASKP" ¦ -e "$TASKX"
badpath_temp_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ (temp|programdata) ¦ (nomatch)
badpath_public_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ |users ¦ |nomatch
svcx_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ -e "$BADPATH" -e "$SVCX" ¦ -e "$BADPATH"
svcx_pwsh_yok ¦ ek_dis ¦ ∅ ¦ 0 ¦ (powershell|pwsh|cmd)\.exe ¦ (powershell|cmd)\.exe
wx_config_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ \|config\|asp\| ¦ \|asp\|
wx_asmx_ascx_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ \|asmx\|ascx ¦ ∅
wx_ashx_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ \|ashx ¦ ∅
wx_aspx_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ \(aspx\| ¦ \(
wx_asp_asa_cer_svc_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ \|asp\|asa\|cer\|svc ¦ ∅
wx_cshtml_php_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ \|cshtml\|php ¦ ∅
wx_ci_yok ¦ ek_site ¦ ∅ ¦ 1 ¦ -iregex ¦ -regex
klasor_images_yok ¦ ek_site ¦ ∅ ¦ 0 ¦  -o -ipath '*/images/*' ¦ ∅
klasor_img_yok ¦ ek_site ¦ ∅ ¦ 0 ¦  -o -ipath '*/img/*' ¦ ∅
klasor_content_yok ¦ ek_site ¦ ∅ ¦ 0 ¦  -o -ipath '*/content/*' ¦ ∅
klasor_scripts_yok ¦ ek_site ¦ ∅ ¦ 0 ¦  -o -ipath '*/scripts/*' ¦ ∅
klasor_app_data_yok ¦ ek_site ¦ ∅ ¦ 0 ¦  -o -ipath '*/app_data/*' ¦ ∅
klasor_fonts_yok ¦ ek_site ¦ ∅ ¦ 0 ¦  -o -ipath '*/fonts/*' ¦ ∅
klasor_css_yok ¦ ek_site ¦ ∅ ¦ 0 ¦  -o -ipath '*/css/*' ¦ ∅
klasor_upload_yok ¦ ek_site ¦ ∅ ¦ 0 ¦  -o -ipath '*/upload/*' ¦ ∅
klasor_uploads_ci_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ -ipath '*/uploads/*' ¦ -path '*/uploads/*'
bin_ci_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ -ipath '*/bin/*' ¦ -path '*/bin/*'
dll_ci_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ -iname '*.dll' -ipath ¦ -name '*.dll' -ipath
appcode_ci_yok ¦ ek_site ¦ ∅ ¦ 0 ¦ -ipath '*/app_code/*' ¦ -path '*/app_code/*'
conf_bos_dosya_yok ¦ bos_girdi ¦ ∅ ¦ 0 ¦ CN=(-type f ! -empty '(' ¦ CN=(-type f '('
tempasp_bos_dll_yok ¦ bos_girdi ¦ ∅ ¦ 0 ¦ -iname '*.dll' ! -empty || return ¦ -iname '*.dll' || return
since_gelecek_yok ¦ since_gelecek ¦ ∅ ¦ 0 ¦ [ "$(date -d "$SINCE" +%s)" -le "$(date +%s)" ] && return 0 ¦ return 0
etiket_tavan_yok ¦ cfg_buyuk ¦ ∅ ¦ 0 ¦ if (length(buf) > 4096) { print "!"; buf = "" } ¦ ∅
etiket_isaret_yok ¦ cfg_buyuk ¦ ∅ ¦ 0 ¦ '!'|*:!) e=1; continue ;; ¦ '!') e=1; continue ;;
chmod_F_sentinel_yok ¦ chmod ¦ chmod ¦ 0 ¦ 2>/dev/null || echo '!'; } ¦ 2>/dev/null || true; }
chmod_rep_e_yok ¦ chmod ¦ chmod ¦ 0 ¦ '!'|*:!) e=1; continue ;; ¦ '!'|*:!) continue ;;
chmod_rep_read_error_yok ¦ chmod ¦ chmod ¦ 0 ¦ elif [ -n "$e" ]; then nm ¦ elif false; then nm
chmod_lines_r_ve_pipestatus_yok ¦ chmod ¦ chmod ¦ 0 ¦ [ -r "$p" ] || { echo '!'; continue; } ⟂ case "${PIPESTATUS[*]}" in "0 0 0"|"0 1 0") ;; *) echo '!' ;; esac ¦ ∅ ⟂ ∅
chmod_config_r_yok ¦ chmod ¦ chmod ¦ 0 ¦ [ -r "$p" ] || { H="$H!$NL"; continue; } ¦ ∅
chmod_wtemp_nm_yok ¦ chmod ¦ chmod ¦ 0 ¦ |^!$' ¦ '
'''
UZANTI = ((r"\|asax", ""), (r"\|master", ""), (r"\|vbhtml", ""), (r"\|axd", ""), (r"\|soap", ""), (r"\|rem", ""), (r"\|inc", ""), (r"\|shtml", ""), (r"\|dll", ""), (r"\|exe", ""), (r"\|ps1", ""), (r"\|bat", ""), (r"\|vb\|", r"\|"), (r"\|cs\)", r"\)"))  # V3-04: yeni sayfa/isleyici ve varlik-klasoru uzantilarinin HER BIRI tek tek kapatilir (ek_site)
ATLANAN = {"fixture": [], "mutant": []}  # V3-10: platformun kuramadigi fixture/mutant adlari (son kosu); pozitif_kontrol 'ATLANDI(platform)' yazar

def _tablo():
    """MANTIK_TABLO -> [(ad, fixture, gerek, hepsi, eski, yeni)]."""
    return [(a, f, "" if g == "∅" else g, h == "1", e, "" if y == "∅" else y) for a, f, g, h, e, y in (x.split(" ¦ ") for x in MANTIK_TABLO.strip("\n").split("\n"))]

# ---------- sentetik agac ----------
def _pasif(dil):
    tr = dil == "tr"
    bas = "### ASP.NET parmak izi — pasif (v2.16.0)" if tr else "### ASP.NET fingerprint — passive (v2.16.0)"
    sonuc = " Bu bölüm ek istek YOK: yalnız gelen yanıt okunur." if tr else " This section sends no additional request: it reads the response already received."
    govde = "`X-AspNet-Version`, `X-AspNetMvc-Version`, `ASP.NET_SessionId`, `.AspNetCore.`, `__VIEWSTATE`, `__EVENTVALIDATION`. …" + G.Y6[dil]["etiket"] + "." + sonuc
    return f"# Pasif\n\n{bas}\n\n{govde}\n\n## Sonraki\n"

def _aktif(dil, blok):
    tr = dil == "tr"
    bas = "### 4c. IIS OLAY İZİ kipi (v2.16.0)" if tr else "### 4c. IIS INCIDENT TRACE mode (v2.16.0)"
    ek = ("NemesIIS bu sınıfın yalnız ÖRNEĞİDİR. `w3wp` alt süreçleri EDR'siz ÖLÇÜLEMEDİ." if tr else "NemesIIS is only an example of this class. The `w3wp` child processes are NOT MEASURED without EDR.")
    govde = f"`App_Web_*.dll` (`Temporary ASP.NET Files`), `applicationHost.config`, `Windows\\Temp`, `ProgramData`; günlük: `gunluk_tara.py`. {ek}"
    return f"# Aktif\n\n### 4b. OLAY İZİ kipi\n\nx\n\n{bas}\n\n{govde}\n\n{blok}\n\n---\n\n## 5. Rapor\n"

def sentetik_agac(betik=None):
    """{yol: metin}: Y6+Y7 metin esiklerini geciren en kucuk TR+EN agac. betik verilmezse blok govdesi stub (yalniz metin kapisi olculur); verilirse gercek betik her iki dilde (diskten uctan uca)."""
    blok = STUB if betik is None else "```bash\n" + betik + "\n```"
    a = {}
    for d in ("tr", "en"):
        a[G.PASIF[d]], a[G.AKTIF[d]] = _pasif(d), _aktif(d, blok)
        a[G.SKILL[d]] = "# gedik\n\nT2: " + ("IIS OLAY İZİ kipi" if d == "tr" else "IIS INCIDENT TRACE mode") + "\n"
    return a

# ---------- metin mutantlari ----------
def _dosya(agac, yol, fn):
    n = dict(agac)
    n[yol] = fn(n[yol])
    return n

def _bolum_de(agac, yol, ipucu, fn):
    def f(m):
        b = G.bolum_aralik(m, ipucu)
        return m[:b[0]] + fn(m[b[0]:b[1]]) + m[b[1]:]
    return _dosya(agac, yol, f)

def _duz_de(fn):
    return lambda sec: "".join(p if i % 2 else fn(p) for i, p in enumerate(re.split(r"(```.*?```)", sec, flags=re.S)))

def _ci(x):
    return lambda s: re.sub(re.escape(x), "", s, flags=re.I)

def _y6_mutantlari(agac, dil):
    k, y = G.Y6[dil], G.PASIF[dil]
    b = lambda fn: _bolum_de(agac, y, k["ipucu"], fn)  # noqa: E731
    m = [(f"y6_{dil}_belirtec_{t}", b(lambda s, t=t: s.replace(t, ""))) for t in G.Y6B]
    m += [(f"y6_{dil}_etiket_yok", b(_ci(k["etiket"]))), (f"y6_{dil}_ek_istek_yok", b(_ci(k["ek"]))), (f"y6_{dil}_reqsh_cagrisi", b(lambda s: s + '\nreq.sh GET "$URL"\n')),
          (f"y6_{dil}_curl_cagrisi", b(lambda s: s + '\ncurl -s "$URL"\n')), (f"y6_{dil}_cve_numarasi", b(lambda s: s + "\nCVE-2026-1234\n")),
          (f"y6_{dil}_istismar", b(lambda s: s + "\nGET /" + "a" * 90 + "/(X(b))/x\n")), (f"y6_{dil}_baslik_yok", _dosya(agac, y, lambda s: re.sub(r"(?mi)^(#+ .*?)(parmak izi|fingerprint)", r"\1xxxx", s, count=1)))]
    return [(ad, "Y6", mut) for ad, mut in m]

def _y7_mutantlari(agac, dil):
    k, y = G.Y7[dil], G.AKTIF[dil]
    b = lambda fn: _bolum_de(agac, y, k["ipucu"], fn)  # noqa: E731
    m = [(f"y7_{dil}_belirtec_{t}", b(_duz_de(lambda s, t=t: s.replace(t, "")))) for t in G.Y7B]
    m += [(f"y7_{dil}_w3wp_edr_yok", b(_duz_de(lambda s: s.replace("EDR", "XYZ")))), (f"y7_{dil}_kb_numarasi", b(lambda s: s + "\nKB5012345\n")),
          (f"y7_{dil}_istismar", b(lambda s: s + "\nGET /" + "a" * 90 + "/(X(b))/x\n")), (f"y7_{dil}_nemesiis_fazla", b(lambda s: s + "\nNemesIIS NemesIIS NemesIIS NemesIIS\n")),
          (f"y7_{dil}_baslik_yok", _dosya(agac, y, lambda s: re.sub(r"(?m)^(#+ )4c\.", r"\g<1>4x.", s))),
          (f"y7_{dil}_skill_tetik_yok", _dosya(agac, G.SKILL[dil], lambda s: re.sub(TETIK[dil], "", s)))]
    return [(ad, "Y7", mut) for ad, mut in m]

def _blok_mutantlari(agac):
    en, tr = G.AKTIF["en"], G.AKTIF["tr"]
    blok = G.blok_cikar(agac[en], G.BLOK)
    m = [("y7_blok_en_farkli", _dosya(agac, en, lambda s: s.replace(blok, blok + "\n:", 1))), ("y7_blok_tr_yok", _dosya(agac, tr, lambda s: re.sub(r"```bash\n# iis-olay-izi\.sh:.*?\n```", "", s, flags=re.S))),
         ("y7_blok_crlf", _dosya(_dosya(agac, en, lambda s: s.replace(blok, blok.replace("\n", "\r\n"), 1)), tr, lambda s: s.replace(blok, blok.replace("\n", "\r\n"), 1)))]
    return [(ad, "Y7", mut) for ad, mut in m]

def metin_mutantlari(agac):
    """[(ad, 'Y6'|'Y7', mutant agac)]: her biri ilgili metin kapisini KIRMIZI yaktirmali."""
    return _y6_mutantlari(agac, "tr") + _y6_mutantlari(agac, "en") + _y7_mutantlari(agac, "tr") + _y7_mutantlari(agac, "en") + _blok_mutantlari(agac)

def metin_sonuclari(onek, agac):
    """[(onek:ad, yakti_mi)]; mutant degisiklik yapmadiysa (nokta yok) yakti_mi False (kor mutant)."""
    sonuc = []
    for ad, y, mut in metin_mutantlari(agac):
        yakti = mut != agac and bool(G.y6_sorunlar(mut) if y == "Y6" else G.y7_sorunlar(mut)[0])
        sonuc.append((f"{onek}:{ad}", yakti))
    return sonuc

def taban_yesil(agac):
    return not G.y6_sorunlar(agac) and not G.y7_sorunlar(agac)[0]

# ---------- betik mutantlari ----------
def _coklu(betik, e, y, h):
    """`e`/`y` ` ⟂ ` ile ayrilmis ARDISIK degisiklikler (yedekli iki savunmanin ikisi birden kapanir; ∅ = bos): her parca betikte TAM BIR kez gecmeli."""
    for a, b in zip(e.split(" ⟂ "), y.split(" ⟂ ")):
        betik = mutant_degistir(betik, a, "" if b == "∅" else b, h)
    return betik

def atlanan_mutantlar(destek):
    """Platformun kurabildigi ozellikler (`destek`) yetmedigi icin KOSMAYAN mutant adlari (V3-10: OLCULEMEDI, cikti satirinda gorunur)."""
    return [a for a, f, g, h, e, y in _tablo() if g and g not in destek]

def betik_mutantlari(betik, destek=()):
    """[(ad, mutant betik ya da None (kurulamadi), hangi fixture'lar)]; `destek`: platformun kurabildigi fixture ozellikleri (kurulamayan ozelligi gerektiren mutant ATLANIR: OLCULEMEDI)."""
    m = [(f"kapat_{i}", lambda i=i: mutant_kapat(betik, i), ("kirli",)) for i in G.IDLER]
    m += [("nm_none", lambda: mutant_nm_none(betik), ("girdisiz",)), ("istismar_basar", lambda: mutant_istismar(betik), ("kirli",))]
    m += [(f"icerik_{ad}", lambda c=c: betik + f"\n{c}\n", ("kirli",)) for ad, c in ICERIK.items()]
    m += [(ad, lambda e=e, y=y, h=h: _coklu(betik, e, y, h), (f,)) for ad, f, g, h, e, y in _tablo() if not g or g in destek]
    m += [(f"wx_uzanti_{e[2:].strip(chr(92)).split(chr(92))[0]}_yok", lambda e=e, y=y: mutant_degistir(betik, e, y), ("ek_site",)) for e, y in UZANTI]
    out = []
    for ad, fn, hangi in m:
        try:
            out.append((ad, fn(), hangi))
        except ValueError:
            out.append((ad, None, hangi))
    return out

def betik_sonuclari(betik, bash):
    with gecici_dizin("iis-m-", G.REPO) as ana:
        destek = F.destek(G._alt(ana, "destek-"), bash)
        ATLANAN["mutant"] = atlanan_mutantlar(destek)
        ms = betik_mutantlari(betik, destek)
        with ThreadPoolExecutor(max_workers=8) as ex:
            r = list(ex.map(lambda x: (f"betik:{x[0]}", x[1] is not None and bool(G.sorunlar(x[1], bash, ana, x[2]))), ms))
    return r

def _gercek(kok, betik_dizin):
    agac = G.metin_oku(kok)
    return agac, (G.dev_betik(betik_dizin) if betik_dizin else G.y7_sorunlar(agac)[1])

def mutant_sonuclari(kok, betik_dizin=None):
    """[(ad, yakti_mi)]. Metin mutantlari: sentetik agac her zaman; gercek agac YALNIZ metin tabani PASS ise (yoksa gercek metin mutanti uretilmez: Y6/Y7 zaten FAIL). Betik mutantlari: betik_dizin ya da EN blok; bash/betik yoksa
    tek `betik:olculemedi` kaydi (yakti_mi False)."""
    agac, betik = _gercek(kok, betik_dizin)
    r = metin_sonuclari("sentetik", sentetik_agac()) + (metin_sonuclari("gercek", agac) if taban_yesil(agac) else [])
    bash = G.bash_bul()
    return r + (betik_sonuclari(betik, bash) if betik is not None and bash else [("betik:olculemedi (betik ya da bash yok)", False)])

# ---------- altin kume ----------
def _betik_al():
    """Gonderilen EN blok; yoksa gelistirme dizinindeki betik; yoksa None."""
    b = G.y7_sorunlar(G.metin_oku(G.REPO))[1]
    return b if b is not None else G.dev_betik()

def _gruplar(sonuc):
    return [(g, [ad for ad, y in sonuc if ad.startswith(p) and not y], sum(1 for ad, _ in sonuc if ad.startswith(p))) for g, p in (("y6", "sentetik:y6_"), ("y7", "sentetik:y7_"))]

def _metin_vakalari():
    s = sentetik_agac()
    v = [("iis_metin_taban", not taban_yesil(s), False, "D1 sentetik TR+EN agac Y6+Y7 metin eşiklerini geçer (kapı yeşili görebiliyor; ``` içi # satırları başlık sayılmaz)")]
    for g, kor, n in _gruplar(metin_sonuclari("sentetik", s)):
        v.append((f"iis_metin_mutant_{g}", bool(kor), False, f"D1 sentetik {g.upper()} metin mutantları ({n}) hepsi KIRMIZI" + (f" — KÖR: {kor}" if kor else "")))
    return v + [("iis_yasak_komut_temiz", bool(G.yasak_komut("echo a; find . -type f | sort\n")), False, "statik: salt-okuma betik yasak komut taşımaz"),
                ("iis_yasak_komut_mutant", all(bool(G.yasak_komut(x)) for x in YASAK_ORNEK), True, f"statik: rm/curl/wget/dotnet (çıplak, .exe'li, yol önekli, ${{CURL:-curl}} biçimli) KIRMIZI yakar ({len(YASAK_ORNEK)} biçim)"),
                ("iis_yasak_komut_yakin_iska", any(G.yasak_komut(x) for x in ("echo curl-ish; cmdhelper.exe\n", "printf '%s' wget_x copy/x.sh\n", "x=${HOME:-/tmp}\n", "cat x 2>/dev/null >/dev/null 2>&1\n", "T='(powershell|cmd)'\n")), False, "statik: yakın-ıska adlar (curl-ish, wget_x, ${HOME:-/tmp}, 2>/dev/null, tek tırnaklı regex) yasak sayılmaz")]

def agaci_yaz(kok, agac, crlf=()):
    for y, m in agac.items():
        p = Path(kok) / y
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((m.replace("\n", "\r\n") if y in crlf else m).encode("utf-8"))

def _disk_vakalari():
    """Diskteki sentetik TR+EN agac (gercek betik bloguyla): y_sonuclari uctan uca PASS; belirtec silinince / CRLF yazilinca KIRMIZI."""
    betik = _betik_al()
    with gecici_dizin("iis-d-", G.REPO) as d:
        agaci_yaz(d, sentetik_agac(betik))
        y = G.y_sonuclari(d)
        a = sentetik_agac(betik)
        a[G.PASIF["tr"]] = a[G.PASIF["tr"]].replace("__VIEWSTATE", "")
        agaci_yaz(d, a)
        k6 = bool(G.y6_sorunlar(G.metin_oku(d)))
        agaci_yaz(d, sentetik_agac(betik), crlf=(G.AKTIF["tr"],))
        kotu = []
        G.metin_oku(d, kotu)
        kc = bool(kotu)
    return [("iis_disk_uctan_uca", any(x[0] != "PASS" for x in y.values()), False, f"D1 diskteki sentetik TR+EN ağaç (gerçek betik bloğu): y_sonuclari Y6+Y7 PASS ({y['Y7'][1][:70]})"),
            ("iis_disk_belirtec_silinince", k6, True, "D1 diskteki ağaçta TR pasif bölümden __VIEWSTATE silinince Y6 KIRMIZI"), ("iis_disk_crlf", kc, True, "D1 TR aktif-denetim.md CRLF yazılınca Y7 KIRMIZI")]

def oz_test_vakalari():
    """kapilar.py altin kumesi: [(ad, yakti_mi, beklenen, etiket)]; hepsinde yakti == beklenen olmali."""
    v = _metin_vakalari()
    bash, betik = G.bash_bul(), _betik_al()
    if not bash or betik is None:
        return v + [("iis_betik_ya_da_bash_yok", True, False, "bash ya da iis-olay-izi.sh bulunamadı: davranış öz-testi koşamaz (ÖLÇÜLEMEDİ)")]
    with gecici_dizin("iis-oz-", G.REPO) as ana:
        ATLANAN["fixture"] = atl = []
        ortam = dict.fromkeys(F.ENV, "kirli")  # V3-17: kabuktaki girdi degiskenleri fixture kosusuna SIZMAZ (temizleme listesi bos olursa SIZAR: pozitif kontrol)
        v += [("iis_env_sizmaz", "S=yok" not in G.kos('echo "S=${SINCE:-yok}"', {}, bash, ana, ortam), False, "V3-17 ortamdaki SINCE/IISCONF/... fixture koşusuna SIZMAZ"),
              ("iis_env_sizar_mutant", "S=yok" not in G.kos('echo "S=${SINCE:-yok}"', {}, bash, ana, ortam, ()), True, "V3-17 temizleme listesi boşsa ortam SIZAR (kapı bunu görür)")]
        v.append(("iis_gercek_betik", bool(G.sorunlar(betik, bash, ana, atlanan=atl)), False, "D1 iis-olay-izi.sh: kirli 10/10 FOUND, temiz 0, girdisiz/kısmi NONE yok, cfg 5/5, liste, kanarya sızmaz, ağaç değişmez"))
    return v + _disk_vakalari() + [(f"iis_{ad.replace(':', '_')}", yakti, True, f"D2 mutant '{ad}' KIRMIZI yakmalı") for ad, yakti in betik_sonuclari(betik, bash)]

def pozitif_kontrol():
    sorun = [f"{ad}: {etiket}" for ad, sonuc, beklenen, etiket in oz_test_vakalari() if sonuc != beklenen]
    for s in sorun:
        print(f"✗ KÖR/YANLIŞ-POZİTİF — {s}")
    atl = ATLANAN["fixture"], ATLANAN["mutant"]
    if atl[0] or atl[1]:  # V3-10: platformun kuramadigi vaka SESSIZ PASS degil: ad ve sayi
        print(f"ATLANDI(platform, ÖLÇÜLEMEDİ): fixture {', '.join(sorted(atl[0])) or '-'} x{len(atl[0])} · mutant {', '.join(atl[1]) or '-'} x{len(atl[1])}")
    print("POZİTİF KONTROL — " + ("KAPI KÖR" if sorun else "KAPI GÖRÜYOR (Y6/Y7 metin mutantları + 11 çağrı satırı + nm()→NONE + istismar + içerik + mantık mutantları KIRMIZI" + (f"; {len(atl[0]) + len(atl[1])} platform vakası ATLANDI)" if atl[0] or atl[1] else ")")))
    return 1 if sorun else 0

if __name__ == "__main__":
    sys.exit(pozitif_kontrol())
