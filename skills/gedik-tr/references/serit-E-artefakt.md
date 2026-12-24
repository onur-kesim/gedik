# ŞERİT E — SEVK EDİLEN ARTEFAKT HİJYENİ

**Ne zaman koşar:** T9 EVET ise (sevk edilen bir artefakt var); tek istisna E8'in açılış koşuludur (E8'e bak).

**Ekseni:** Kaynakta ne yazdığı değil, **sevk edilen dosyada ne olduğu.** Kullanıcının
eline geçen şey artefakttır; kaynak değildir. Bu yüzden *"kaynakta düzelttim"* bir bulguyu
kapatmaz — ölçüm sevk edilen artefaktta yapılır ve orada tekrarlanır.

> **Devir sınırı.** Android/Play'e özgü paket sökümü, imza zinciri, dex-diff ve mağaza
> politikası uyumu ilgili **build QA** aracının işidir. Bu şeritteki
> maddeler **platformdan bağımsızdır**. Aynı bulguyu iki yerde raporlama; hangisinin koştuğunu
> raporun 0. bölümünde tek satırla yaz.

---

## E0 — ARTEFAKTI TESPİT ET VE AÇ

Artefakt türleri: web bundle (`dist/`, `build/`, `.next/`, `out/`) · APK / AAB ·
exe / dmg / AppImage / MSI · container imajı · npm tarball · `.whl` / `.jar` / `.nupkg` ·
tarayıcı eklentisi `.zip` / `.crx` · sunucusuz fonksiyon paketi.

Zip tabanlıysa aç ve **dosya envanteri çıkar**: ad, boyut, adet. Envanter olmadan tarama olmaz —
neyin taranmadığını bilmeyen tarama "temiz" diyemez.

Kaynak ağacındaki dosyaya bakmak bu şeridin işi **değildir**; o ŞERİT A/B ve kod incelemesinin
işidir. Buradaki her bulgu artefaktın içinden çıkar; tek istisna E8'dir: kaynak ağacında .NET imzası varsa E8 betiği `kaynak-kod` etiketiyle koşar ve bu satırlar artefakt yerine SAYILMAZ.

---

## E1 — SIR SIZMASI (artefaktta)

**Ara:** API anahtarı desenleri (`AKIA`, `sk-`, `ghp_`, `AIza`, `xox[baprs]-`,
`-----BEGIN * PRIVATE KEY-----`) · JWT (`eyJ`) · bağlantı dizesi (`://kullanıcı:parola@`) ·
`.env` içeriği · keystore / p12 / pem · pakete sızmış `.git` klasörü ya da kaynak arşivi.
Ayrıca **yüksek entropi taraması**: base64/hex, uzunluk ≥ 20, sözlük dışı.

> **K3 gereği:** "Sır yok" demek için desen aramak yetmez. Ya gömülü dizge envanterini tam
> çıkar ve sayısını ver, ya `ÖLÇÜLMEDİ` yaz.

**Kör kapı (K4):** Artefaktın **kopyasına** sahte bir anahtar göm (`AKIA` + rastgele dizi) ve
taramayı koş. Isırmıyorsa tarama kördür — alan temiz değil, **ölçüm yok** demektir.

**Yanlış alarm ayrımı — önemli.** İstemciye giden her anahtar bulgu değildir: Firebase web
`apiKey`, Supabase `anon` anahtarı ve benzerleri tasarımı gereği herkese açıktır ve tek başına
yetki taşımaz. Bulgu, **yetkisi olan** anahtardır: `service_role`, secret key, private key,
admin/CI token'ı, imzalama anahtarı. Anahtarın kapsamını ölç ve raporda yaz; ölçemiyorsan
"kapsam ÖLÇÜLMEDİ" de, "kritik" deme.

Bir sır bulunduğunda **dosyadan silmek bulguyu kapatmaz.** Döndürme (rotation) sırası
`cicd-depo-ve-kurtarma.md` içindedir ve bulgu ancak döndürme yapılınca kapanır.

---

## E2 — DEBUG / GELİŞTİRME BAYRAĞI

`debuggable=true` · `NODE_ENV` production değil · `__DEV__` · `DEBUG=1` · geliştirici menüsü ·
hot-reload sunucusu adresi · test hesabı ya da arka kapı · kullanıcıya çıkan yığın izi (stack
trace) · açık React/Vue DevTools kancası · üretime kalmış `assert` · token ya da kişisel veri
yazan log satırı.

Kanıt: bayrağın artefaktta geçtiği yer **artı** davranışın gözlemi. Yalnız dizgeyi bulmak
yeterli değildir; mümkünse artefaktı çalıştır ve davranışı gör. Çalıştıramıyorsan bunu yaz.

---

## E3 — SOURCE MAP VE KAYNAK YENİDEN İNŞASI

Kontrol: `*.map` dosyaları pakette mi · üretim bundle'ında `//# sourceMappingURL=` var mı ve
hedefi erişilebilir mi · `.ts`/`.jsx` kaynağı pakete girmiş mi · `sourcesContent` gömülü mü.

**Etki:** Kaynak yeniden inşa edilir; iç mantık, yorumlar, kalan sırlar ve saldırı yüzeyi
ifşa olur.

**Ölçüm:** Map varsa **fiilen bir dosyayı geri çöz** ve kaç kaynak dosyanın kurtarıldığını yaz.
Bulgu "map var" değildir; bulgu *"map ile 214 kaynak dosya kurtarıldı"*dır.

---

## E4 — TEST / STAGING KALINTISI

Sabit kodlu `localhost`, `127.0.0.1`, `10.0.2.2`, `*.ngrok*`, `staging.`, `test.`, `dev.`
hostları · iç ağ IP'leri · düz metin `http://` uçlar · sertifika sabitlemesinin devre dışı
olması · Android `network_security_config` içinde `cleartextTrafficPermitted="true"` ya da
`debug-overrides` · iOS `NSAllowsArbitraryLoads`.

**Etki iki yönlüdür:** (a) üretim istemcisi test ortamına konuşabilir, (b) test ortamının
adresi saldırgana verilmiş olur — test ortamları genellikle daha az korunur.

---

## E5 — GENİŞ YETKİ / GEVŞEK YAPILANDIRMA

Platformdan bağımsız soru: **artefakt, işini yapmak için gerekenden fazla ne isteyebiliyor?**

- **Mobil:** beyan edilen izinler ↔ fiilen kullanılan API'ler · izin taşımayan `exported=true`
  bileşen · geniş intent-filter · `android:allowBackup=true` (yedekten veri çekme)
- **Masaüstü / Electron:** `nodeIntegration:true` · `contextIsolation:false` ·
  `webSecurity:false` · uzak içerik yükleyen pencere
- **Tarayıcı eklentisi:** `<all_urls>` · `tabs` · `cookies` · `webRequest` — gerekli mi
- **Container:** `USER root` · `--privileged` · gereksiz capability · sırların `ENV` ile
  gömülmesi (imaj katmanında kalır, `docker history` ile okunur)
- **Paket (npm/pip):** `files` / `MANIFEST.in` kapsamı — testler, `.env`, iç betikler pakete
  girmiş mi · `postinstall` betiği var mı ve ne yapıyor

Kural (SKILL.md §4): *"arayüzde göstermiyoruz"* bir savunma değildir. Yetki artefaktta ölçülür.

---

## E6 — ARTEFAKT ↔ KAYNAK EŞLEŞMESİ

Üç soru: Sevk edilen artefakt **hangi commit'ten** üretildi? **Hash'i** kaydedildi mi? Aynı
kaynaktan yeniden üretilince aynı mı çıkıyor (ya da en azından aynı sürüm dizesi ve manifest)?

**Ölçüm:** artefaktın SHA-256'sı + üretildiği commit + üretim komutu. Üçünden biri yoksa sonuç
**ÖLÇÜLMEDİ**'dir ve bu kendi başına bir bulgudur: teslim edilen şeyin ne olduğu kanıtlanamıyor.

Önceki sürüm elinizdeyse iki artefakt arasında **dosya envanteri farkı** çıkar. Sürüm notunda
geçmeyen yeni bir dosya, kütüphane ya da izin, açıklanmamış bir değişikliktir.

---

## E7 — GÖMÜLÜ BAĞIMLILIK AYAK İZİ

Beyan edilen bağımlılıklar ↔ artefakta **fiilen giren** kütüphaneler. Sızmış analitik / reklam /
telemetri SDK'sı, beklenmeyen ağ istemcisi, geçişli bağımlılıkla gelen izin.

Python artefaktında (wheel, sdist, imaj katmanı, gömülü sanal ortam) `*.pth` içinde `import` ile başlayan satır ya da
`sitecustomize.py`/`usercustomize.py` = beyan edilmeyen başlangıç kancası: ayak izine yazılır, kuralı ve tespit komutu `kod-inceleme-guvenlik.md` §2'dedir
(çalıştırmadan).

Bu, gizlilik beyanının doğruluğunu da etkiler — **ama beyan formu uyumu build QA'nın işidir.**
Burada yalnız "artefaktta ne var" ölçülür, sonuç oraya devredilir.

---

## E8 — ASP.NET / IIS yapılandırma ve artefakt hijyeni (v2.16.0)

**Ne zaman:** E8: T9 EVET YA DA T2a ailesi `classic-aspnet|aspnet-core|static-iis|mixed` ise açılır (kaynak ağacında .NET imzası varsa `kaynak-kod` etiketiyle de koşar). **Ölçüm yeri sevk edilen artefakttır:** yayın çıktısı (IIS'e kopyalanan klasör; `.zip`/`.nupkg` önce yerel bir dizine açılır, betik yalnız dizin kabul eder) `ROOT` olarak verilir; kaynak ağacında koşan betik satırları `kaynak-kod` etiketiyle yazılır ve artefakt yerine SAYILMAZ. Klasik projede `Web.Release.config` dönüşümü yayın çıktısındaki `web.config`'i kaynaktakinden farklı yapabilir: kaynak ile artefakt AYRI ölçülür ve "kaynakta düzelttim" bulguyu kapatmaz (bu şeridin ekseni).

Betik `ROOT` altında `*.config` (XML yorumları ayıklanır) ve `*.json` dosyalarının İÇERİĞİNİ (dosya adları büyük/küçük harfe bakmaz; `bin/`, `obj/`, `node_modules/`, `.git/` atlanır) ve üç denetimde dosyanın yalnız ADINI (`bin/` içi dahil, `obj/` atlanır; içerik okunmaz) tarar; on bir denetimin her biri için TEK satır basar: `FOUND n=<isabet> at <yol:satır>` (ada bakan üç denetimde yalnız `<yol>`), `NONE`, `NOT_APPLICABLE` ya da `NOT_MEASURED` + sebep. Türkçe raporda etiketler `BULUNDU` / `YOK` / `UYGULANMAZ` / `ÖLÇÜLEMEDİ — sebep` olur.

| Kimlik | Ne arar | Neden önemli |
|---|---|---|
| `custom-errors-off` | `web.config`'te `customErrors mode="Off"` | Hata ayrıntısı (yığın izi, dosya yolu, sürüm) her istemciye gider (B5.1). Güvenli kalıp: `RemoteOnly` ya da `On` |
| `compilation-debug` | `<compilation debug="true">` | Üretimde hata ayıklama derlemesi: hata ayrıntısını artırır, zaman aşımı ve derleme davranışını değiştirir. Güvenli kalıp: `false` |
| `trace-enabled` | `<trace enabled="true">` | ASP.NET izleme çıktısı (istek, oturum, çerez, sunucu değişkenleri) açıksa okunabilir; `localOnly` değeri ayrıca elle okunur |
| `http-errors-detailed` | `<httpErrors errorMode="Detailed">` | IIS'in ayrıntılı hata sayfası uzak istemciye de gider. Güvenli kalıp: `DetailedLocalOnly` ya da `Custom` |
| `machinekey-in-repo` | Depoda ya da yayın çıktısında sabit `machineKey` (`validationKey` / `decryptionKey`, 16+ karakter; `AutoGenerate` ile `#{…}#`, `${…}`, `%…%`, `<…>`, `@Microsoft.KeyVault(…)` gibi yer tutucular sayılmaz) | **DEĞER BASILMAZ.** Dosyadaki anahtar sızmış sayılır: onunla imzalanan ve şifrelenen ViewState ve kimlik doğrulama çerezi üretilebilir. Döndür (`kod-inceleme-guvenlik.md` §2.2.1) |
| `version-header` | `enableVersionHeader="true"` (öznitelik hiç yazılı değilse varsayılan `true`'dur) | Yanıt başlığı ASP.NET sürümünü duyurur (canlıda yanıt başlığı olarak `pasif-denetim.md`'de görülür). Güvenli kalıp: `false` |
| `extended-protection-off` | `<extendedProtection tokenChecking="None">` ya da aynı satırda kapanan etkin `<windowsAuthentication … />` (`extendedProtection` alt öğesi yok: varsayılan `None`'dır) | Kanal bağlama denetimi yoksa ele geçirilen NTLM/Kerberos kimlik doğrulaması siteye aktarılabilir (relay). Güvenli kalıp: zorunlu TLS ile birlikte `Require` (`Allow` yalnız destekleyen istemciyi korur) |
| `appsettings-secret` | `appsettings*.json` içinde bağlantı dizesi parolası (`Password=`/`Pwd=`/`AccountKey=`/`SharedAccessKey=`, `mongodb://kullanıcı:parola@`) ya da adında `password`/`pwd`/`passphrase`/`secret`/`apikey`/`token`/`accountkey`/`signingkey`/`jwtkey` gibi bir sözcük geçen alanda gerçek görünümlü değer (boş ve TAM değeri yer tutucu olan — `<…>`, `${…}`, `$(…)`, `#{…}#`, `@Microsoft.KeyVault(…)`, `changeme`, kimlik bilgisi taşımayan `https://…` — sayılmaz; dışlama adın değil TAM DEĞERİN yer tutucu olmasına bakar: `TodoApiKey` anahtarı ya da `Changelog_Admin#99` değeri gerçek sırdır; `PasswordPolicy`, `TokenType`, `TokenLifetime`, `SecretName`, `…Endpoint` gibi sır olmayan adlar sayılmaz) | **DEĞER BASILMAZ.** Sır depoya ve yayın çıktısına girmez: ortam değişkeni ya da gizli kasa; bulunduysa döndür (E1) |
| `ship-development-settings` | Ağaçta `appsettings.Development.json` adlı dosya (içeriği okunmaz) | Geliştirme ayarı sevk edilmez (E2): ayrıntılı günlük, geliştirme uçları, yerel bağlantı dizesi |
| `ship-pdb` | Ağaçta `*.pdb` dosyası (adıyla; `bin/` içi dahil) | Sembol dosyası kaynak yollarını ve yöntem adlarını açığa çıkarır (E3 gibi iç mantık sızıntısı); sevk edilmez |
| `dataprotection-key` | Ağaçta `key-*.xml` dosyası ya da `DataProtection-Keys/` yolu (içeriği okunmaz) | ASP.NET Core DataProtection anahtarı çerez, antiforgery ve token korumasının anahtarıdır; sevk edilen ya da depoya giren anahtar sızmış sayılır, döndür |

**Nasıl okunur (hepsi SİNYALDİR, hüküm DEĞİL).**
1. **DEĞER BASILMAZ.** `machineKey` ve `appsettings` sır satırlarında betik `(value not printed)` yazar ve yalnız `yol:satır` basar; rapora da değer girmez, konum ve "değer var" yeter. Rapor satırında `kanıt` alanı `yol:satır`dır. E1'deki "ilk 4 ve son 2 karakter" maskeleme paragrafı E8'e UYGULANMAZ: bu sırlarda değer (kısmi maskeli bile) hiç yazılmaz.
2. **`NONE`, "bu dosyada yok" demektir, "temiz" DEĞİL.** `web.config`'te bir ayarın bulunmaması varsayılana ya da kalıtılan değere düşer (üst klasördeki `web.config`, `machine.config`, `applicationHost.config`); bunlar artefaktta yoksa sunucu düzeyi ÖLÇÜLEMEDİ yazılır. `version-header` için varsayılan `enableVersionHeader="true"`'dur (başlık gönderilir): `NONE` "başlık kapalı" DEMEK DEĞİL, "açıkça `true` yazılı değil" demektir; kapalı olması için `enableVersionHeader="false"` yazılı olmalıdır. `extended-protection-off` için: `<providers>` gibi alt öğeleri olan ama `<extendedProtection>` taşımayan etkin `<windowsAuthentication>` GÖRÜNMEZ ve bölüm çoğunlukla `applicationHost.config`'tedir: `NONE` "korumalı" DEMEK DEĞİL. `FOUND` yalnız o konumda Windows kimlik doğrulaması gerçekten etkinse ve üst düzey `extendedProtection` yazmıyorsa geçerlidir: ikisini elle oku.
3. **Dosya türü yoksa `NOT_APPLICABLE`** (ör. `*.config` ve `appsettings*.json` yok; `UYGULANMAZ`): yapısaldır, madde madde liste yazılmaz, tek satırda toplanır; JSON'da `kapsam` `mimari-yok` yalnız yüzeydeki HER denetim `NOT_APPLICABLE` iken yazılır, herhangi biri `NOT_MEASURED` ise yüzey TEK `olculmedi` satırıdır; ÖLÇÜLMEYENLER'e girmez. `NOT_MEASURED` ise ÖLÇÜLEMEDİ'dir ve oraya girer. Dosya yokluğu mimari yokluğu DEĞİLDİR: ağaçta başka .NET dosyaları (`.dll`, `.cs`, `.aspx` …) varsa ve beklenen yapılandırma dosyası yoksa (Core/Linux yayınında `web.config` olmayabilir; sevk edilmemiş de olabilir) nedeni T2a ailesinden oku; aileden anlaşılmıyorsa ÖLÇÜLEMEDİ yaz.
4. **Yalnız dosya okunur.** Çalışan sunucuda hata, izleme ya da API şema sayfası yoklamak canlıda YAPILMAZ (yalnız yerel kopyada, `aktif-denetim.md` §4): bu satırlar "ayar var" der, "ayar etkili" DEMEZ.
5. **Satır tabanlı sınır.** Öznitelikler tek satırda ve çift ya da tek tırnaklı aranır; birkaç satıra bölünmüş bir öznitelik (`<compilation` bir satırda, `debug="true"` sonrakinde) GÖRÜNMEZ ve `NONE` "temiz" DEĞİLDİR; o `.config` dosyası elle okunur. XML yorumları (`<!-- … -->`) ayıklanır: yorumdaki ayar sayılmaz. Bir dizenin ya da `<![CDATA[` bölümünün içindeki `<!--` yorum başı sayılır ve sonraki satırları yutabilir: o `.config` elle okunur. Tümü büyük harfli değerler (`debug="TRUE"`) aranmaz (yalnız `true`/`True`). `web.config.bak`/`.old` gibi yedekler ve `local.settings.json`/`secrets.json` taranmaz; ağaç içi sembolik bağlar izlenmez.
6. **`web.config` sırları BU betikte ölçülmez.** bağlantı dizeleri (`<connectionStrings>`) parolaları ve `<appSettings>` anahtarları (klasik ASP.NET'te sırların asıl yeri) okunmaz: elle ya da gizli-anahtar tarayıcısıyla oku, bulunduğunu sayıyla yaz, değeri yazma. `appsettings*.json` yoksa ama `*.config` varsa `appsettings-secret` `NOT_APPLICABLE` değil `NOT_MEASURED` basar ("sır yok" demek DEĞİLDİR). Adında `password`/`secret`/`token` gibi bir sözcük geçen her alan sır adayıdır; ilke adı gibi sır olmayan bir değer yanlış-pozitif verebilir: elle bak. Adı yalnız `Key` olan alan (ör. `Jwt:Key`) sır adayı sayılmaz (yanlış-negatif): elle bak.
7. **Okunamayan dosya sessizce atlanmaz.** UTF-16 (BOM'lu) ya da ikili dosya okunmaz: o dosya türüne bağlı kimlik `NONE` değil `NOT_MEASURED` yazar ve sebepte okunamayan yol sayısı bulunur (`N path(s) unreadable or not text`); izin reddi (okuma izni olmayan dosya ya da dizin) aynı kuraldır; dosya UTF-8'e çevrilip ya da izin verilip yeniden koşulmadan "temiz" denmez.

**Betik** (İngilizce; her denetimin çağrı satırı bir kez geçer; bash gerekir, `ROOT` aynı Bash çağrısında verilir):

```bash
# dotnet-yapilandirma.sh: READ-ONLY ASP.NET / IIS configuration and shipped-artifact check over a source tree or a published folder; one line per check (11); it prints only file:line (or the file), NEVER a value (machineKey, passwords, secrets: "value not printed")
# set before running (same Bash call): ROOT=<source root or published folder>; content checks read *.config (XML comments removed) and *.json (bin/ obj/ node_modules/ .git/ skipped; names case-insensitive); file checks (appsettings.Development.json, *.pdb, data-protection keys) also look inside bin/ (obj/ skipped); an unreadable, UTF-16 or binary file is never read (NOT_MEASURED, never NONE); an attribute split over several lines is NOT seen; web.config connectionStrings and appSettings are NOT read
(
export LC_ALL=C
nm() { printf '%s: NOT_MEASURED %s\n' "$1" "$2"; }
un() { nm "$1" "$U path(s) unreadable or not text (UTF-16, binary), not scanned"; }
FA=(); FB=(); FR=(); FU=(); NO=""; UD=0; UE=0; [ -n "${ROOT:-}" ] && cd "$ROOT" 2>/dev/null || NO="ROOT is not set or not a directory"
[ -n "$NO" ] || while IFS= read -r f; do case $f in find:*) UD=$((UD+1)) ;; *) FA+=("$f") ;; esac; done < <(find . \( -iname bin -o -iname obj -o -iname node_modules -o -iname .git \) -prune -o -type f -print 2>&1 | grep -iE '\.(config|json)$|^find:' | sort)
[ -n "$NO" ] || while IFS= read -r f; do case $f in find:*) UE=$((UE+1)) ;; *) FB+=("$f") ;; esac; done < <(find . \( -iname obj -o -iname node_modules -o -iname .git \) -prune -o -type f -print 2>&1 | sort)
[ -n "$NO" ] || [ "${#FB[@]}" -gt 0 ] || NO="no file under ROOT"
set -f
for ((k = 0; k < ${#FA[@]}; k += 100)); do P=("${FA[@]:k:100}"); while IFS= read -r f; do case $f in grep:*) f=${f#grep: }; FU+=("${f%: *}") ;; *) FR+=("$f") ;; esac; done < <(grep -lI '' "${P[@]}" 2>&1); while IFS= read -r f; do [ -s "$f" ] && FU+=("$f"); done < <(grep -LI '' "${P[@]}" 2>/dev/null); done
sel() { S=($(printf '%s\n' "${FR[@]}" | grep -iE "$1")); U=$(( $(printf '%s\n' "${FU[@]}" | grep -ciE "$1") + UD )); [ "${#S[@]}" -gt 0 ]; }
rep() { local n=0 s="" l p="" b IFS=$'\n'; for l in $R; do case $l in *:*) b=${l#*:}; l=${l%%:*}:${b%%:*} ;; esac; l=${l#./}; [ "$l" != "$p" ] || continue; p=$l; n=$((n+1)); [ "$n" -le 5 ] && s="$s $l"; done; [ "$n" -gt 5 ] && s="$s ..."; if [ "$n" -gt 0 ]; then printf '%s: FOUND n=%s at%s - %s%s\n' "$1" "$n" "$s" "$2" "${3:-}"; elif [ "$U" -gt 0 ]; then un "$1"; else printf '%s: NONE\n' "$1"; fi; }
STRIP='FNR == 1 { c = 0 } { l = $0; o = ""; while (1) { if (c) { i = index(l, "-->"); if (!i) { l = ""; break } l = substr(l, i + 3); c = 0 } i = index(l, "<!--"); if (!i) break; o = o substr(l, 1, i - 1); l = substr(l, i + 4); c = 1 } print FILENAME ":" FNR ":" o l }'
# chk <id> <mode> <file regex> <trigger> <exclusion> <description> [note] [reason when only *.config files exist]; modes: g line of a *.config with XML comments removed | o each matched value of a *.json, case-insensitive, minus matches of the exclusion | e a file whose NAME matches (content is never read)
chk() { local id=$1 m=$2 t=$4 g=$5 d=$6 x=${7:-} i f P IFS=$'\n'; R=""; U=0; S=()
  [ -z "$NO" ] || { nm "$id" "$NO"; return; }
  if [ "$m" = e ]; then R+=$'\n'$(printf '%s\n' "${FB[@]}" | grep -iE "$3"); U=$UE; rep "$id" "$d"; return; fi
  sel "$3" || { [ "$U" -gt 0 ] && un "$id" || { [ -n "${8:-}" ] && sel '\.config$' && nm "$id" "$8" || printf '%s: NOT_APPLICABLE no file of this type under ROOT\n' "$id"; }; return; }
  for ((i = 0; i < ${#S[@]}; i += 100)); do P=("${S[@]:i:100}")
    case $m in
      g) R+=$'\n'$(awk "$STRIP" "${P[@]}" 2>/dev/null | grep -aE -- "$t") ;;
      o) R+=$'\n'$(grep -noHaiE -- "$t" "${P[@]}" 2>/dev/null | grep -viE -- "$g") ;;
    esac
  done; rep "$id" "$d" "$x"; }
Q="[\"']"; N="[^\"']"
KW='password|pwd|passwd|passphrase|secret|api[-_]?key|token|accesskey|accountkey|privatekey|signingkey|jwtkey|encryptionkey|sharedkey|primarykey|secondarykey'
SECRET='"[A-Za-z0-9_.:-]*('"$KW"')[A-Za-z0-9_.:-]*"\s*:\s*"[^"]+"|(password|pwd|accountkey|sharedaccesskey)\s*=\s*(<[^>"]*>|[^;"[:space:]]+)|mongodb(\+srv)?://[^:/@"[:space:]]+:[^@"[:space:]]+@'
HOLDER='("\s*:\s*"|(password|pwd|accountkey|sharedaccesskey)\s*=\s*|://[^:/@"[:space:]]+:)(<[^>"]*>|\$\{[^}"]*\}|\$\([^)"]*\)|#\{[^}"]*\}#?|%[^%"]+%|\{\{[^}"]*\}\}|\[\[[^]"]*\]\]|@Microsoft\.KeyVault\([^"]*\)|(change|replace)[-_ ]?me|your[-_ a-z]*|todo|x{3,}|\*{3,}|__[a-z0-9_]+__|https?://[^@"[:space:]]*)["@]?$|:"[A-Za-z0-9_.:-]*('"$KW"')(policy|type|lifetime|name|length|expir[a-z]*|endpoint|header)[A-Za-z0-9_.:-]*"\s*:'
chk custom-errors-off g '\.config$' "customErrors[^>]*mode\s*=\s*${Q}[Oo]ff${Q}" '' 'customErrors mode is Off: error details reach every client'
chk compilation-debug g '\.config$' "<compilation[^>]*debug\s*=\s*${Q}[Tt]rue${Q}" '' 'compilation debug is true: a debug build in production'
chk trace-enabled g '\.config$' "<trace\s[^>]*enabled\s*=\s*${Q}[Tt]rue${Q}" '' 'ASP.NET tracing is enabled'
chk http-errors-detailed g '\.config$' "httpErrors[^>]*errorMode\s*=\s*${Q}Detailed${Q}" '' 'IIS httpErrors errorMode is Detailed (not DetailedLocalOnly)'
chk machinekey-in-repo g '\.config$' "(validationKey|decryptionKey)\s*=\s*${Q}(A[^u\"']|[^A\"'#\$%{<[@]${N})${N}{14,}${Q}" '' 'a fixed machineKey is in the tree: treat it as leaked and rotate it' ' (value not printed)'
chk version-header g '\.config$' "enableVersionHeader\s*=\s*${Q}[Tt]rue${Q}" '' 'enableVersionHeader is true: the framework version is announced'
chk extended-protection-off g '\.config$' "<extendedProtection[^>]*tokenChecking\s*=\s*${Q}None${Q}|<windowsAuthentication\s([^>]*\s)?enabled\s*=\s*${Q}[Tt]rue${Q}[^>]*/>" '' 'Windows authentication without Extended Protection (tokenChecking None or not written): NTLM relay surface'
chk appsettings-secret o '(^|/)appsettings[^/]*\.json$' "$SECRET" "$HOLDER" 'a secret or a connection-string password with a real-looking value' ' (value not printed)' 'no appsettings*.json, but web.config connectionStrings and appSettings are NOT read here: read them by hand'
chk ship-development-settings e '(^|/)appsettings\.development\.json$' '' '' 'appsettings.Development.json is in the tree (it must not ship)'
chk ship-pdb e '\.pdb$' '' '' 'a .pdb symbol file is in the tree (it must not ship)'
chk dataprotection-key e '(^|/)key-[^/]*\.xml$|(^|/)DataProtection-Keys/' '' '' 'an ASP.NET Core data-protection key file is in the tree (a key must not ship or be committed)'
)
```

---

## KÖR KAPI (K4) — bu şeritte zorunlu

En az iki mutant, artefaktın **kopyasına**:

1. Sahte anahtar göm (E1) → tarama ısırmalı
2. `debuggable` / `__DEV__` bayrağını aç (E2) → tarama ısırmalı
3. ASP.NET / IIS yapılandırması varsa (E8): bilerek kirli bir yapılandırma kur (ör. `customErrors mode="Off"` ve bir `*.pdb` dosyası) → `dotnet-yapilandirma.sh` ilgili kimliklerde `FOUND` vermeli; temiz kopyada `NONE` kalmalı. `FOUND` vermiyorsa betik kördür: alan temiz değil, **ölçüm yok**.

Isırmıyorsa alan temiz değil, **ölçüm yok**. Temiz kopyada da koş — yanlış-pozitif üretmemeli.

---

## RAPOR SATIRI

```
G-n · <E maddesi> — <artefakt>/<yol>
  kanıt          : <birebir bulunan dizge ya da komut çıktısı — sır MASKELİ>
  tekrar üretim  : <komut>
  etki           : <mimarinin izin verdiği tavana göre>
  şiddet         : ...
  yama           : ...
```

**Sır maskeleme:** Bulunan anahtarın ilk 4 ve son 2 karakteri dışı maskelenir; tam değer
rapora yazılmaz.

---

## SINIRLAR

- Artefakt açılamıyorsa (şifreli, imzalı kapalı biçim, ticari paketleyici) **ÖLÇÜLMEDİ**
  yazılır; "temiz" denmez.
- Ticari paketleyici ya da obfuscator kırılmaz.
- Bulunan sır **kullanılmaz**: geçerli olup olmadığı canlı servise istek atılarak sınanmaz
  (SKILL.md §0 kapsam kilidi).
