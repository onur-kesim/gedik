# Triyaj ve Kapsam — komut kalıpları

Amaç: taramaya başlamadan önce **mimariyi ölçmek**. Bu dosyadaki her komut bir
T-sorusunu cevaplar. Cevapları rapora aynen (komut + çıktı özeti) yaz.

---

## T1 — Ağ var mı?

**Web/JS tarafı**
```
rg -n "fetch\(|XMLHttpRequest|new WebSocket|sendBeacon|EventSource|navigator\.connection" <kaynak>
rg -n "https?://" <kaynak> | rg -v "w3\.org|schema\.org"     # SVG/XML ad alanları hariç
rg -n "import\s*\(" <kaynak>                                  # dinamik import uzak URL olabilir
```
**Android artefaktı (otorite: aapt, string-pool değil)**
```
aapt dump permissions <apk>
aapt dump badging <apk>
```
`INTERNET` izni YOKSA ve web tarafında ağ API'si 0 ise → T1 = HAYIR. Bu tek başına
**sunucu tarafı tüm sınıfı** (SQLi, SSRF, CSRF, oturum kaçırma, TLS) kapatır.

> Not: `INTERNET` izni yoksa bile `data:`/`blob:`/`file:`/`content:` şemaları ve harici
> uygulama açma (`intent:`, `market:`, tarayıcı) hâlâ yüzeydir — Şerit A'da işlenir.

---

## T2 — Sunucu kodu var mı?
```
fd -t d "^(api|server|routes|handlers|controllers|functions)$"
rg -n "express\(|fastify\(|Flask\(|FastAPI\(|createServer|app\.(get|post|put|delete)\("
fd "serverless\.(yml|yaml)|Dockerfile|docker-compose\.(yml|yaml)|Procfile"
fd -H -i "^(composer\.(json|lock)|artisan|wp-config\.php|\.php-version|\.htaccess|index\.php)$|php-fpm.*\.conf"
fd -H -t d "^(wp-content|wp-includes|php-fpm\.d)$"
rg -n "laravel/framework|symfony/|slim/slim|wordpress" composer.json
rg -n --hidden "AddHandler|SetHandler|x-httpd|php_(value|flag)" -g .htaccess
rg -n -i "^\s*FROM\s+(--\S+\s+)*(\S+/)*php:|image:\s*['\"]?(\S+/)*php:" -g 'Dockerfile*' -g 'Containerfile*' -g '*.[Dd]ockerfile' -g '*.[Cc]ontainerfile' -g '*compose*.y*ml'
```

**PHP imzası bulunursa** (`composer.json`, `artisan`, `wp-config.php`/`wp-content/`, kökte
`index.php`, `php-fpm` havuz dosyası, PHP işleyicili `.htaccess`, `FROM php:`) T2 = EVET (PHP):
Şerit B açılır; çalışma zamanı sürümü ve paket denetimi koşar
(`references/kod-inceleme-guvenlik.md` §2.1). WordPress imzası (`wp-config.php`/`wp-content/`) varsa çekirdek sürümü de aynı bölümde
`wp-includes/version.php` içindeki `$wp_version` satırından okunur. `composer.json`'daki `"php": ">=x"` kısıtı
çalışan sürümü göstermez. Yalnız `composer.json` varsa (sunucu giriş noktası ya da çatı yoksa) kütüphane olabilir:
Şerit B'nin sunucu maddeleri uygulanmayabilir, sürüm ve paket denetimi yine koşar.

## T2a — .NET / ASP.NET / IIS imzası

T2'de .NET imzası da aranır (PHP imzasının yanında). Aşağıdaki betik **salt-okumadır**: her imza için bir satır basar, kanıt yalnız dosya yolu ya da `yol:satır`'dır; dosya GÖVDESİ ve gömülü değer (parola, anahtar) ne çıktıya ne rapora girer. `bin/`, `obj/`, `node_modules/` ve `.git/` taranmaz. Aile kararı için bir WEB KANITI yeter; proje ya da paket dosyası tek başına yetmez:
- proje ve paket dosyaları: `*.csproj`, `*.sln`, `packages.config`, `packages.lock.json` ve `Microsoft.AspNetCore` taşımayan `*.deps.json`/`*.runtimeconfig.json` — bir .NET İZİDİR ama aile ya da sunucu kanıtı DEĞİLDİR (konsol, masaüstü ve kütüphane projeleri de taşır); yalnız bunlar varsa aile ÖLÇÜLEMEDİ kalır. `appsettings*.json` da aile kanıtı değildir (konsol ve worker projeleri de taşır): yalnız o varsa `family: NOT_MEASURED` ve sebep `appsettings only: runtime unknown` olur (`T2 .NET: HAYIR` DEĞİL)
- klasik ASP.NET: `web.config` (`<system.web>` içeren), `Global.asax`, `*.aspx`, `*.ascx`, `*.ashx`, `*.asmx`, `*.master`, `*.svc`, `App_Code/`, `PrecompiledApp.config`; `*.csproj` ise yalnız `System.Web` başvurusu (ya da web proje türü) ile birlikte `TargetFrameworkVersion`/`net4x` taşıyorsa (`System.Web` başvurusu WinForms ve konsol projelerinde de bulunabilir: aile bir SİNYALDİR)
- ASP.NET Core: `Sdk.Web` SDK'lı `*.csproj` (`netcoreapp` ya da `net5.0` ve üstü), IIS'te `web.config` içinde `<aspNetCore>`, web kurucusu (`WebApplication`, `UseStartup`) taşıyan `Program.cs` (herhangi bir `Microsoft.AspNetCore` ad alanı da eşleşir: aile bir SİNYALDİR), yayın çıktısında (Linux'ta `web.config` olmayabilir) `*.deps.json` ya da `*.runtimeconfig.json` içinde `Microsoft.AspNetCore`
- kapsayıcı: Dockerfile'da `FROM mcr.microsoft.com/dotnet/` (`framework/aspnet` klasik, `aspnet`/`sdk` Core)
- sunucu rolleri: Exchange OWA (`owa/`, `ecp/`), RD Web Access (`RDWeb/`), WSUS (`ClientWebService/`, `SimpleAuthWebService/`) dizin yolları (dizin adı TAM eşleşir ve altında IIS içeriği bulunur: `*.aspx`/`*.ashx`/`*.asmx`/`*.svc`/`*.config`; yalnız kaynak kodu taşıyan `src/ecp/` gibi bir klasör rol sayılmaz; `*.config` eşleşmesi gevşektir: `src/ecp/App.config` gibi bir dosya da eşleşir, `role:` satırı bir SİNYALDİR)

Betiği aynı Bash çağrısında `ROOT=<kök>` vererek çalıştır (kök: depo ya da yayındaki sitenin kopyası):

```bash
# dotnet-triyaj.sh: READ-ONLY .NET / ASP.NET / IIS triage; one line per signature, evidence is a path or path:line (never a file body); the LAST line is the family
# set before running (same Bash call): ROOT=<repository root, or a copy of the deployed site>
(   # sub-shell: no variable, cd or shell option leaks into the caller; set -e / -u of the caller cannot stop it early
set +eu; export LC_ALL=C; UT=0; UL=""
nm() { printf '%s: NOT_MEASURED %s\n' "$1" "$2"; }
W=""; [ -d "${ROOT:-}" ] && cd -- "$ROOT" || W="ROOT is not a directory"
[ -n "$W" ] || { FA=$(find . -mindepth 1 \( -type d \( -iname bin -o -iname obj -o -iname node_modules -o -iname .git \) -prune \) -o -type f -print 2>&1)
  UE=$(printf '%s\n' "$FA" | grep -ac '^find:'); FL=$(printf '%s\n' "$FA" | grep -a '^\./' | sed 's|^\./||' | sort)   # UE = paths find could not read
  [ -n "$FL" ] || W="ROOT holds no readable files (nothing to read)"; }
[ -z "$W" ] || { for i in sig-classic sig-core sig-static role family; do nm "$i" "$W"; done; exit 0; }
fl() { printf '%s\n' "$FL" | grep -aiE "$1"; }   # files whose path matches
sc() { case "$(head -c2 "$1" | od -An -tx1 | tr -d ' \n')" in fffe|feff) iconv -f UTF-16 -t UTF-8 "$1" ;; *) cat "$1" ;; esac 2>/dev/null |   # UTF-16 decoded; XML comments dropped, line numbers kept
  awk '{ s = $0; o = ""; while (s != "") { if (c) { i = index(s, "-->"); if (!i) break; s = substr(s, i + 3); c = 0 } else { i = index(s, "<!--"); if (!i) { o = o s; break }; o = o substr(s, 1, i - 1); s = substr(s, i + 4); c = 1 } } print o }'; }
hit() { fl "$1" | while IFS= read -r f; do [ -r "$f" ] || { echo "!$f"; continue; }   # first file:line whose body matches $2 (and $3); "!file" = unreadable
    T=$(sc "$f" 2>/dev/null); [ -z "${3:-}" ] || printf '%s\n' "$T" | grep -qaEi -- "$3" || continue
    n=$(printf '%s\n' "$T" | grep -naEi -m1 -- "$2" | cut -d: -f1); [ -n "$n" ] && { echo "$f:$n"; break; }; done; }
rp() { V=$(printf '%s\n' "$2" | grep -av '^!' | grep -a .); UL=$(printf '%s\n%s\n' "$UL" "$2" | grep -a '^!' | sort -u); UT=$(( $(printf '%s\n' "$UL" | grep -ac .) + UE ))   # UT = distinct unreadable paths seen so far
  if [ -n "$V" ]; then printf '%s: FOUND %s\n' "$1" "$(printf '%s\n' "$V" | head -4 | tr '\n' ' ' | sed 's/ $//')"
  elif [ "$UT" -gt 0 ]; then nm "$1" "$UT path(s) unreadable under ROOT: no hit is not proof"; else echo "$1: NONE"; fi; }
DF='(^|/)([^/]*\.)?dockerfile[^/]*$'; FROM='^[[:space:]]*FROM[[:space:]]+(--[^[:space:]]+[[:space:]]+)?mcr\.microsoft\.com/dotnet/'
c_sig_classic() { CL=$({ hit '(^|/)web\.config$' '<system\.web([[:space:]/>]|$)'   # web evidence is required: a bare .csproj may be a console or desktop app
    hit '\.csproj$' 'TargetFrameworkVersion|<TargetFrameworks?>[^<]*net4[0-9]+' 'Include="System\.Web[",.]|349C5851-65DF-11DA-9384-00065B846F21|<UseIISExpress|Microsoft\.AspNet\.(Mvc|WebApi|WebPages|Web)'
    hit "$DF" "${FROM}framework/"
    fl '(^|/)(global\.asax|precompiledapp\.config)$|\.(aspx|ascx|ashx|asmx|master|svc)$|(^|/)app_code/' | head -3; }); rp sig-classic "$CL"; CL=$V; }
c_sig_core() { CO=$({ hit '\.csproj$' '<TargetFrameworks?>[^<]*(net(5|6|7|8|9|1[0-9])\.[0-9]|netcoreapp)' 'Sdk[^>]*Microsoft\.NET\.Sdk\.Web'
    hit '(^|/)web\.config$' '<aspNetCore([[:space:]/>]|$)'
    hit "$DF" "${FROM}(aspnet|sdk)"
    hit '(^|/)program\.cs$' 'WebApplication\.|Microsoft\.AspNetCore|UseStartup|ConfigureWebHost|UseKestrel'
    hit '\.(deps|runtimeconfig)\.json$' 'Microsoft\.AspNetCore'; }); rp sig-core "$CO"; CO=$V; }   # published output (no web.config on Linux)
c_sig_static() { W=$(fl '(^|/)web\.config$' | head -1); S=$(fl '\.(html?|css|js)$' | head -1); X=$(fl '\.(php[0-9]?|phtml|asp|cgi|pl|py|jsp|jspx|cfm)$' | head -1); ST=""
  # static only: a web.config plus static content, NO classic / Core signature, NO other server code, nothing unreadable (else rp prints NOT_MEASURED)
  [ -n "$W" ] && [ -n "$S" ] && [ -z "$CL$CO$X" ] && [ "$UT" -eq 0 ] && ST=$(printf '%s\n%s\n' "$W" "$S"); rp sig-static "$ST"; ST=$V; }
c_role() { R=""; E=""   # a role directory counts only with IIS content inside (.aspx/.ashx/.asmx/.svc/.config), not a source folder of that name
  for d in 'exchange-owa:(^|/)(owa|ecp)/' 'rd-web-access:(^|/)rdweb/' 'wsus:(^|/)(clientwebservice|simpleauthwebservice)/'; do
    f=$(fl "${d#*:}([^/]+/)*[^/]*\.(aspx|ashx|asmx|svc|config)\$" | head -1); [ -n "$f" ] && { R="$R,${d%%:*}"; E="$E $f"; }
  done
  if [ -n "$R" ]; then echo "role: FOUND ${R#,}$E"; elif [ "$UE" -gt 0 ]; then nm role "$UE path(s) unreadable under ROOT: no hit is not proof"; else echo "role: NONE"; fi; }
c_family() { PJ=$(fl '\.(csproj|sln)$|(^|/)packages\.(config|lock\.json)$|\.(deps|runtimeconfig)\.json$' | head -1); AP=$(fl '(^|/)appsettings[^/]*\.json$' | head -1)
  if [ -n "$CL" ] && [ -n "$CO" ]; then F=mixed; elif [ -n "$CL" ]; then F=classic-aspnet; elif [ -n "$CO" ]; then F=aspnet-core; elif [ -n "$ST" ]; then F=static-iis
  elif [ "$UT" -gt 0 ]; then nm family "$UT path(s) unreadable under ROOT: no family can be ruled out"; return
  elif [ -n "$PJ" ]; then nm family "project or package file $PJ without a web signature (console, desktop or library?): not shown to be a server"; return
  elif [ -n "$AP" ]; then nm family "appsettings only: runtime unknown ($AP)"; return
  elif [ -n "$W" ]; then nm family "web.config ${X:+and other server code ($X) }without a classic, Core or static-content signature: IIS site type not shown"; return
  else nm family "no .NET / ASP.NET / IIS signature under ROOT (T2 .NET: NO)"; return; fi   # only this reason is a negative result
  echo "family: $F"; }
c_sig_classic
c_sig_core
c_sig_static
c_role
c_family
)
```

Çıktı biçimi `<kimlik>: <HÜKÜM> <ayrıntı>`; Türkçe raporda `FOUND` / `NONE` / `NOT_MEASURED` etiketleri `BULUNDU` / `YOK` / `ÖLÇÜLEMEDİ — sebep` olur. **Son satır `family:` aileyi verir; üç aile AYRI satırdır ve biri ötekinin yerine yazılmaz:**
- `family: classic-aspnet` = **klasik ASP.NET** (`System.Web`, .NET Framework)
- `family: aspnet-core` = **ASP.NET Core** (.NET 5 ve üstü)
- `family: static-iis` = **statik IIS** (`web.config` + statik içerik, .NET sunucu kodu yok; yanında `.php`/`.asp`/`.cgi`/`.pl`/`.py`/`.jsp` gibi başka bir yığının sunucu kodu ya da okunamayan yol varsa YAZILMAZ: `NOT_MEASURED` + sebep; iisnode/Node ve PHP-FastCGI sitelerinde .NET dışı sunucu kodunun yokluğu bu etiketle söylenmez)
- `family: mixed` = klasik ve Core imzası birlikte: tek aile yazılmaz, her proje klasörü için betik ayrı koşulur
- `family: NOT_MEASURED <sebep>` = **ÖLÇÜLEMEDİ + sebep** (betik sebebi parantezsiz yazar), aile TAHMİN edilmez. Durumlar yalnız betiğin yazdığı SEBEP dizgesiyle ayrılır; **yalnız `(T2 .NET: NO)` ibaresini taşıyan sebep olumsuz sonuçtur, başka hiçbir sebepte bu ibare geçmez**: (1) ağaç boş, `ROOT` dizin değil ya da okunamayan yol var (`N path(s) unreadable …`): ÖLÇÜLEMEDİ; (2) HİÇ .NET imzası yok (`no .NET / ASP.NET / IIS signature … (T2 .NET: NO)`): raporda **T2 .NET: HAYIR (imza yok)** yazılır, bu ÖLÇÜLEMEDİ değil olumsuz bir sonuçtur; (3) yalnız proje/paket dosyası (`project or package file … without a web signature`), yalnız `appsettings*.json` (`appsettings only: runtime unknown`) ya da yalnız `web.config` ve başka yığının sunucu kodu (`web.config … without a classic, Core or static-content signature`): sunucu olduğu ya da hangi sunucu olduğu gösterilmedi, ÖLÇÜLEMEDİ yazılır ve T2 .NET kararı elle verilir (konsol, masaüstü, kütüphane ya da başka yığın olabilir)

**.NET imzası (`classic-aspnet`, `aspnet-core`, `mixed`) bulunursa** T2 = EVET (.NET): Şerit B açılır; çalışma zamanı ve paket denetimi (`references/kod-inceleme-guvenlik.md` §2.2) ve sink envanteri (`references/serit-B-sunucu.md`) koşar. §2.2.1 betiği dört ailenin hepsinde koşar (`aspnet-core`: altı denetim `NOT_APPLICABLE` ve `server-level`; `static-iis`: yalnız `compile-surface`; `mixed`: proje klasörü başına). `static-iis` ise .NET sunucu kodu yoktur: Şerit B'nin .NET sunucu maddeleri uygulanmaz; yapılandırma ve olay izi (`references/aktif-denetim.md` §4c) yine geçerlidir. Şerit E'nin E8 kolu şu durumda açılır: T9 EVET YA DA T2a ailesi classic-aspnet|aspnet-core|static-iis|mixed ise (kaynak ağacında .NET imzası varsa kaynak etiketiyle de koşar; etiket `kaynak-kod`). Betik okunamayan dosya ya da dizin bulursa ilgili `NONE` yerine `NOT_MEASURED` yazar (sebepte sayı; okunamayan yol varken `static-iis` de YAZILMAZ), UTF-16 (BOM'lu) `web.config` dosyasını çözer, XML yorumlarını yok sayar, `bin/ obj/ node_modules/ .git/` dizinlerini büyük/küçük harf fark etmeden atlar ve alt kabukta koşar (çağıranın değişkenleri ve dizini değişmez). **Okuma sınırları (ölçüldü):** ağaç içindeki sembolik bağlar izlenmez ve içlerine inilmez (kökün kendisi bağ ise izlenir; `current -> releases/N` gibi bağlı bir yayın dizini taranmaz, gerçek dizin `ROOT` olarak verilir); adı `-` ile başlayan dizin ya da dosya seçenek sanılır ve kanıtı sessizce kaybolur; BOM'suz UTF-16 çözülmez ve `iconv` yoksa çözme sessizce boş kalır; betiğin saymadığı imzalar (`Startup.cs`, `*.cshtml`/`*.razor`, `*.fsproj`/`*.vbproj`, değişkenli `FROM ${BASE}`) yüzünden "imza yok" yalnız "betiğin saydığı imzalar yok" demektir: `T2 .NET: HAYIR (imza yok)` yazılmadan önce ağaç elle bir kez taranır. `role:` satırı OWA / RD Web Access / WSUS yolu bulursa bunlar kodu bize ait olmayan Microsoft sunucu rolleridir: yalnız yapılandırma ve sürüm kanıtı ölçülür, yama hükmü üreticinin advisory'sine bırakılır.

## T3 — Veritabanı var mı?
```
rg -n -i "SELECT .* FROM|INSERT INTO|UPDATE .* SET|DELETE FROM"
rg -n "prisma|sequelize|typeorm|knex|mongoose|sqlalchemy|psycopg|mysql2|better-sqlite3|DbContext|SqlClient|Dapper"
fd -e sql
rg -n -i "(postgres|mysql|mongodb|redis)://"
```

## T4 — Hesap/kimlik var mı?
```
rg -n -i "password|passwd|bcrypt|argon2|scrypt|pbkdf2|jsonwebtoken|jwt\.|session|passport|oauth|FormsAuthentication|IdentityUser"
rg -n "type=[\"']password[\"']"
```

## T5 — Güvenilmeyen girdi yolları (EN KRİTİK ÇIKTI)

Bu bir arama değil, bir **envanterdir**. Şu soruyu her giriş için sor: *bu değeri
dış dünya (kullanıcı, başka uygulama, dosya, ağ) belirleyebiliyor mu?*

Aranacak kaynaklar:
```
rg -n "\.value|FormData|addEventListener\(['\"](paste|drop|message)|clipboard"
rg -n "JSON\.parse|parseFloat|parseInt|decodeURI|atob|TextDecoder"
rg -n "location\.(search|hash|href)|URLSearchParams|getIntent|getData\(\)"
rg -n "<input|<textarea|type=[\"']file[\"']"
rg -n "postMessage|onmessage|BroadcastChannel"
```
Android tarafında ayrıca:
```
rg -n "intent-filter" AndroidManifest.xml -A6
rg -n "exported=" AndroidManifest.xml
```

Çıktı formatı (rapora aynen):

| # | Giriş yolu | Kaynak | Kim kontrol ediyor | Sanitize var mı |
|---|---|---|---|---|
| G-1 | ... | dosya:satır | kullanıcı / başka uygulama / ağ | evet+nerede / hayır |

**Kural:** envanterde 0 giriş yolu çıkıyorsa envanter YANLIŞTIR — her uygulamanın en
az bir girdisi vardır. Tekrar ara.

## T6 — Sır ve imza malzemesi

**Çalışma ağacı**
```
fd -H -e jks -e keystore -e p12 -e pfx -e pem -e key -e env -e pubxml -e publishsettings
fd -H -g NuGet.config -g secrets.json
rg -n -i "(api[_-]?key|secret|token|password|passwd|private[_-]?key|BEGIN [A-Z ]*PRIVATE KEY)" \
   -g '!node_modules' -g '!*.lock'
```
**Git geçmişinin TAMAMI (silinmiş olsa bile kalır)**
```
git log --all --diff-filter=A --name-only --pretty=format: | sort -u \
  | rg -i "\.(jks|keystore|p12|pfx|pem|key)$|(^|/)\.env"
git rev-list --objects --all | rg -i "\.(jks|keystore|p12|pfx)$"
```
**`.gitignore` kapsamı**
```
rg -n "keystore|jks|key\.properties|signing|\.env|\.apk|\.aab" .gitignore
```

**Yorumlama kuralı:** desen eşleşmesi ≠ sır. `storePassword=<kullanıcı girer>` bir yer
tutucudur, sır değildir. Her eşleşmeyi AÇ ve oku; rapora "N eşleşme, hepsi/şu kadarı
yer tutucu" diye yaz — ham sayı verme.

---

## T7 — BaaS / doğrudan-istemci veritabanı var mı?

**Nasıl ölçülür:** bağımlılıklarda `@supabase/supabase-js`, `firebase`, `firebase-admin`,
`appwrite`, `pocketbase`, `@aws-amplify/*` · ortam değişkenlerinde `SUPABASE_URL`,
`FIREBASE_CONFIG`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` · kodda `createClient(`,
`initializeApp(`, `.from('<tablo>').select(` · repoda `supabase/` klasörü,
`firestore.rules`, `storage.rules`, `firebase.json`.

**EVET ise → ŞERİT C zorunlu** (`references/serit-C-baas-rls.md`).
Bu mimaride istemci veritabanıyla DOĞRUDAN konuşur; yetkiyi uygulayacak sunucu yoktur,
RLS/kurallar tek yetkilendirme katmanıdır. T2 (sunucu kodu) HAYIR olsa bile Şerit C açılır —
"sunucu yok, o hâlde sunucu açığı yok" çıkarımı bu mimaride YANLIŞTIR.

## T8 — Yapay zekâ / LLM yüzeyi var mı?

**Nasıl ölçülür:** bağımlılıklarda `openai`, `@anthropic-ai/sdk`, `langchain`,
`llamaindex`, `@google/generative-ai`, `ollama`, `transformers`, `Azure.AI.OpenAI`, `Microsoft.SemanticKernel` · ortam
değişkenlerinde `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` benzeri · kodda `chat.completions`,
`messages.create`, `embeddings`, `vectorStore`, `tools:`/`functions:` tanımı ·
istem şablonu dosyaları (`prompts/`, `*.prompt`, sistem istemi dizgeleri).

**EVET ise → ŞERİT D zorunlu** (`references/serit-D-yapayzeka.md`).
LLM çağrısı, **saldırganın yazdığı metnin talimat olarak okunabildiği** tek yerdir;
modelin araçları varsa o talimat eyleme dönüşür. Şerit D, Şerit B'nin yerini almaz —
LLM ucu da bir API ucudur (kimlik, hız sınırı, maliyet → B2/B9).

**T8'e ek ölçüm — vektör/ajan yüzeyi (D7/D8'i açar):** bağımlılıklarda `pgvector`,
`@pinecone-database/pinecone`, `weaviate-client`, `chromadb`, `qdrant-client`, `faiss` ·
kodda `embeddings.create`, `.similaritySearch(`, `.upsert(`, `.query(vector` · MCP
sunucu bağlantısı ya da MCP SDK bağımlılığı (`mcpServers`, `@modelcontextprotocol/*`, PyPI `mcp`) · ajan çerçevesi (LangChain
agent, LlamaIndex agent, AutoGen, CrewAI) · kalıcı hafıza (`memory`, vektör-hafıza,
konuşma geçmişi kalıcılığı). Bunlardan biri EVET ise D7 (vektör/embedding) ve/veya D8
(araç/MCP tedarik güveni, ajan hafızası) şeridin **içinde** ayrıca koşar — yeni T
gerekmez, zaten T8 EVET olduğu için Şerit D açık. MCP sunucu bağlantısı ya da MCP SDK bağımlılığı T8'i KENDİ BAŞINA EVET yapar (LLM SDK'sı olmasa da: araç sunucusu bir YZ yüzeyidir).

**Not — iOS tespiti:** Şerit A **her zaman** koşar (yeni T gerekmez); `Info.plist`,
`*.xcodeproj`/`*.xcworkspace`, Capacitor `ios/` klasörü veya `.ipa` varsa Şerit A'nın
iOS kolonu (`serit-A-istemci.md` §A8) da koşar. Burada tekrar edilmez, tek satır
çapraz-referanstır.

---

## T11 — Ters vekil / CDN / çok-katman var mı?

```
fd "nginx\.conf|haproxy\.cfg"
rg -n -i "cloudflare|fastly|akamai|cloudfront" -g '!node_modules'
rg -n -i "x-forwarded-(for|host|proto)" -g '!node_modules'
rg -n -i "listen\s+.*\bhttp2\b|^\s*http2\s+on|(image:|FROM)\s+['\"]?(--\S+\s+)*(\S+/)*nginx[a-z-]*:" -g '*.conf*' -g '*.template' -g 'Dockerfile*' -g '*.y*ml'
```
Ön-uç (ters vekil/CDN) **ve** arka-uç (uygulama sunucusu) ikilisi varsa EVET.
`X-Forwarded-*` işleme kodu, HTTP/2-3 kullanımı da işaret. Son komut `nginx.conf`'ta `http2` ve `nginx:<sürüm>` imaj etiketini bulur: bulunan sürüm
KAYNAĞIYLA (`dosya:satır`) yazılır; açık eşleşmesi tarayıcı/advisory'den gelir (ezber hüküm YASAK); etiket yama düzeyini vermiyorsa (`nginx:latest`, `stable`, `mainline`, `alpine`, `1.27`) sürüm ÖLÇÜLEMEDİ yazılır (dal belliyse dal).

**EVET ise → Şerit B derinleşir** (`references/serit-B-sunucu.md`): request smuggling
(B16), host header injection (B17), cache poisoning/deception (B18). Not: subdomain
takeover (B19) ayrı tetiklenir — T1 (ağ) + dağıtım artefaktı (CNAME/DNS) yeterlidir,
T11 şart değildir.

## T12 — IaC / bulut yapılandırması var mı?

```
fd -e tf -e tfvars
fd "serverless\.(yml|yaml)|Dockerfile|docker-compose\.(yml|yaml)"
rg -l "kind:\s*(Deployment|Pod|StatefulSet|DaemonSet)" -g '*.yaml' -g '*.yml'
rg -n -i "cloudformation|pulumi" -g '!node_modules'
rg -n -i "^\s*FROM\s+(--\S+\s+)*(\S+/)*php:|image:\s*['\"]?(\S+/)*php:" -g 'Dockerfile*' -g 'Containerfile*' -g '*.[Dd]ockerfile' -g '*.[Cc]ontainerfile' -g '*compose*.y*ml'
```
`*.tf`/`*.tfvars`, CloudFormation/Pulumi şablonu, k8s manifest (`kind:`), `Dockerfile`
içeriği ya da bulut SDK bağımlılığı varsa EVET.

**EVET ise → CI/CD şeridinde konteyner/IaC sertleştirme bölümü açılır**
(`references/cicd-depo-ve-kurtarma.md` §6).

## Şerit kararı — örnekler

| Proje | T1 | T2 | T3 | T4 | Karar |
|---|---|---|---|---|---|
| Offline Capacitor uygulaması | Hayır | Hayır | Hayır | Hayır | Yalnız Şerit A |
| Statik tanıtım sitesi (form yok) | Evet (CDN) | Hayır | Hayır | Hayır | Şerit A (dar) + tedarik zinciri |
| Next.js + Postgres + giriş | Evet | Evet | Evet | Evet | Şerit A + Şerit B (tam) |
| Laravel + MySQL + giriş (PHP) | Evet | Evet (PHP) | Evet | Evet | Şerit A + Şerit B (tam) + PHP çalışma zamanı/paket denetimi |
| ASP.NET (klasik) + IIS + SQL Server + giriş | Evet | Evet (.NET) | Evet | Evet | Şerit A + Şerit B (tam) + .NET çalışma zamanı/paket denetimi |
| Yerel masaüstü aracı, dosya okur | Hayır | Hayır | Hayır | Hayır | Şerit A (dosya/deserileştirme ağırlıklı) |

Sunucusuz projede rapor Şerit B'yi **tek satırda** kapatır:

> **Şerit B (sunucu/API/DB/kimlik): MİMARİ OLARAK YOK.** T1–T4 ölçümü: INTERNET izni
> yok (aapt), ağ API'si 0, sunucu kodu yok, DB yok, hesap yok. SQL injection, SSRF,
> CSRF, oturum kaçırma, yetkilendirme atlatma sınıfları **yapısal olarak
> uygulanamaz** — madde madde N/A listesi yazılmadı.
