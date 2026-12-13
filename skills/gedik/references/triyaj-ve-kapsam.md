# Triage and Scope — command patterns

Purpose: to **measure the architecture** before scanning begins. Every command in this file
answers a T-question. Write the answers into the report verbatim (command + output summary).

---

## T1 — Is there a network?

**Web/JS side**
```
rg -n "fetch\(|XMLHttpRequest|new WebSocket|sendBeacon|EventSource|navigator\.connection" <kaynak>
rg -n "https?://" <kaynak> | rg -v "w3\.org|schema\.org"     # SVG/XML ad alanları hariç
rg -n "import\s*\(" <kaynak>                                  # dinamik import uzak URL olabilir
```
**Android artifact (authority: aapt, not the string pool)**
```
aapt dump permissions <apk>
aapt dump badging <apk>
```
If the `INTERNET` permission is ABSENT and the web side has 0 network APIs → T1 = NO. This alone
closes off **the entire server-side class** (SQLi, SSRF, CSRF, session hijacking, TLS).

> Note: even without the `INTERNET` permission, `data:`/`blob:`/`file:`/`content:` schemes and
> opening external apps (`intent:`, `market:`, browser) are still attack surface — handled in Lane A.

---

## T2 — Is there server code?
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

**If a PHP signature is found** (`composer.json`, `artisan`, `wp-config.php`/`wp-content/`, a
root `index.php`, a `php-fpm` pool file, `.htaccess` with a PHP handler, `FROM php:`), T2 = YES
(PHP): Lane B opens, and the runtime version and package audit run
(`references/kod-inceleme-guvenlik.md` §2.1). If there is a WordPress signature (`wp-config.php`/`wp-content/`), the core version is also read in that same
section from the `$wp_version` line in `wp-includes/version.php`. The `"php": ">=x"` constraint in `composer.json`
does not show the running version. If only `composer.json` exists (no server entry point or framework), it may be a library:
Lane B's server items may not apply, but the version and package audit still run.

## T2a — .NET / ASP.NET / IIS signature

T2 also looks for a .NET signature (next to the PHP signature). The script below is **read-only**: it prints one line per signature, the evidence is only a file path or `path:line`; a file BODY and any embedded value (password, key) enter neither the output nor the report. `bin/`, `obj/`, `node_modules/` and `.git/` are not scanned. The family decision needs one piece of WEB EVIDENCE; a project or package file alone is not enough:
- project and package files: `*.csproj`, `*.sln`, `packages.config`, `packages.lock.json` and a `*.deps.json`/`*.runtimeconfig.json` that does not carry `Microsoft.AspNetCore` — a .NET TRACE but NOT family or server evidence (console, desktop and library projects carry them too); with only these the family stays NOT MEASURED. `appsettings*.json` is not family evidence either (console and worker projects carry it too): with only that, `family: NOT_MEASURED` is written with the reason `appsettings only: runtime unknown` (NOT `T2 .NET: NO`)
- classic ASP.NET: `web.config` (holding `<system.web>`), `Global.asax`, `*.aspx`, `*.ascx`, `*.ashx`, `*.asmx`, `*.master`, `*.svc`, `App_Code/`, `PrecompiledApp.config`; a `*.csproj` only when it carries `TargetFrameworkVersion`/`net4x` together with a `System.Web` reference (or the web project type) (a `System.Web` reference also occurs in WinForms and console projects: the family is a SIGNAL)
- ASP.NET Core: a `*.csproj` with the `Sdk.Web` SDK (`netcoreapp` or `net5.0` and later), `<aspNetCore>` inside the IIS `web.config`, a `Program.cs` that holds a web builder (`WebApplication`, `UseStartup`; any `Microsoft.AspNetCore` namespace also matches: the family is a SIGNAL), and in published output (a Linux publish may have no `web.config`) `Microsoft.AspNetCore` inside `*.deps.json` or `*.runtimeconfig.json`
- container: `FROM mcr.microsoft.com/dotnet/` in a Dockerfile (`framework/aspnet` is classic, `aspnet`/`sdk` is Core)
- server roles: Exchange OWA (`owa/`, `ecp/`), RD Web Access (`RDWeb/`), WSUS (`ClientWebService/`, `SimpleAuthWebService/`) directory paths (the directory name must match EXACTLY and IIS content must sit under it: `*.aspx`/`*.ashx`/`*.asmx`/`*.svc`/`*.config`; a folder like `src/ecp/` that holds only source code is not a role; the `*.config` match is loose: a file such as `src/ecp/App.config` matches too, so the `role:` line is a SIGNAL)

Run the script in the same Bash call with `ROOT=<root>` set (the root: the repository, or a copy of the deployed site):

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

Output format `<id>: <VERDICT> <detail>`; in a Turkish-language report the labels `FOUND` / `NONE` / `NOT_MEASURED` become `BULUNDU` / `YOK` / `ÖLÇÜLEMEDİ — sebep`. **The last line, `family:`, gives the family; the three families are SEPARATE lines and none is written in place of another:**
- `family: classic-aspnet` = **classic ASP.NET** (`System.Web`, .NET Framework)
- `family: aspnet-core` = **ASP.NET Core** (.NET 5 and later)
- `family: static-iis` = **static-only IIS** (`web.config` + static content, no .NET server code; NOT written when server code of another stack (`.php`/`.asp`/`.cgi`/`.pl`/`.py`/`.jsp`) or an unreadable path is next to it: `NOT_MEASURED` + reason; the label does not claim that an iisnode/Node or PHP-FastCGI site has no non-.NET server code)
- `family: mixed` = classic and Core signatures together: no single family is written, the script is run once per project folder
- `family: NOT_MEASURED <reason>` = **NOT MEASURED + reason** (the script writes the reason without parentheses), the family is never GUESSED. The cases are told apart only by the REASON string the script writes; **only a reason that carries the `(T2 .NET: NO)` marker is a negative result, and no other reason ever carries it**: (1) the tree is empty, `ROOT` is not a directory or a path cannot be read (`N path(s) unreadable …`): NOT MEASURED; (2) there is NO .NET signature at all (`no .NET / ASP.NET / IIS signature … (T2 .NET: NO)`): the report says **T2 .NET: NO (no signature)**, which is a negative result, not NOT MEASURED; (3) there is only a project/package file (`project or package file … without a web signature`), only `appsettings*.json` (`appsettings only: runtime unknown`), or only a `web.config` and server code of another stack (`web.config … without a classic, Core or static-content signature`): it was not shown to be a server, or which server, so NOT MEASURED is written and the T2 .NET decision is made by hand (it may be a console, desktop or library project, or another stack)

**If a .NET signature is found** (`classic-aspnet`, `aspnet-core`, `mixed`), T2 = YES (.NET): Lane B opens; the runtime and package audit (`references/kod-inceleme-guvenlik.md` §2.2) and the sink inventory (`references/serit-B-sunucu.md`) run. The §2.2.1 script runs for all four families (`aspnet-core`: six checks `NOT_APPLICABLE` and `server-level`; `static-iis`: only `compile-surface`; `mixed`: per project folder). If it is `static-iis` there is no .NET server code: Lane B's .NET server items do not apply; configuration and incident trace (`references/aktif-denetim.md` §4c) still do. Lane E's E8 arm opens when: T9 is YES OR the T2a family is classic-aspnet|aspnet-core|static-iis|mixed (when the .NET signature is in a source tree it also runs, labeled with the source label; the label is `kaynak-kod`). When a file or directory cannot be read the script writes `NOT_MEASURED` instead of the matching `NONE` (with the count in the reason; while any path is unreadable `static-iis` is NOT written either), decodes a UTF-16 (BOM) `web.config`, ignores XML comments, skips `bin/ obj/ node_modules/ .git/` whatever the letter case, and runs in a sub-shell (the caller's variables and directory do not change). **Read limits (measured):** a symbolic link inside the tree is not followed and not entered (a link at the root itself is followed; a release directory reached through a link such as `current -> releases/N` is not scanned, give the real directory as `ROOT`); a directory or file whose name starts with `-` is taken for an option and its evidence is lost silently; UTF-16 without a BOM is not decoded and, without `iconv`, decoding silently comes out empty; because of signatures the script does not count (`Startup.cs`, `*.cshtml`/`*.razor`, `*.fsproj`/`*.vbproj`, a `FROM ${BASE}` with a variable) "no signature" only means "none of the signatures the script counts": before `T2 .NET: NO (no signature)` is written the tree is scanned by hand once. If the `role:` line finds an OWA / RD Web Access / WSUS path, these are Microsoft server roles whose code is not ours: only configuration and version evidence are measured, and the patch verdict is left to the vendor advisory.

## T3 — Is there a database?
```
rg -n -i "SELECT .* FROM|INSERT INTO|UPDATE .* SET|DELETE FROM"
rg -n "prisma|sequelize|typeorm|knex|mongoose|sqlalchemy|psycopg|mysql2|better-sqlite3|DbContext|SqlClient|Dapper"
fd -e sql
rg -n -i "(postgres|mysql|mongodb|redis)://"
```

## T4 — Is there an account/identity system?
```
rg -n -i "password|passwd|bcrypt|argon2|scrypt|pbkdf2|jsonwebtoken|jwt\.|session|passport|oauth|FormsAuthentication|IdentityUser"
rg -n "type=[\"']password[\"']"
```

## T5 — Untrusted input paths (THE MOST CRITICAL OUTPUT)

This is not a search, it is an **inventory**. Ask this question for every input: *can this
value be determined by the outside world (a user, another app, a file, the network)?*

Sources to search:
```
rg -n "\.value|FormData|addEventListener\(['\"](paste|drop|message)|clipboard"
rg -n "JSON\.parse|parseFloat|parseInt|decodeURI|atob|TextDecoder"
rg -n "location\.(search|hash|href)|URLSearchParams|getIntent|getData\(\)"
rg -n "<input|<textarea|type=[\"']file[\"']"
rg -n "postMessage|onmessage|BroadcastChannel"
```
On the Android side, additionally:
```
rg -n "intent-filter" AndroidManifest.xml -A6
rg -n "exported=" AndroidManifest.xml
```

Output format (verbatim into the report):

| # | Input path | Source | Who controls it | Sanitized? |
|---|---|---|---|---|
| G-1 | ... | file:line | user / another app / network | yes+where / no |

**Rule:** if the inventory comes out with 0 input paths, the inventory is WRONG — every
application has at least one input. Search again.

## T6 — Secrets and signing material

**Working tree**
```
fd -H -e jks -e keystore -e p12 -e pfx -e pem -e key -e env -e pubxml -e publishsettings
fd -H -g NuGet.config -g secrets.json
rg -n -i "(api[_-]?key|secret|token|password|passwd|private[_-]?key|BEGIN [A-Z ]*PRIVATE KEY)" \
   -g '!node_modules' -g '!*.lock'
```
**The ENTIRE git history (persists even if deleted)**
```
git log --all --diff-filter=A --name-only --pretty=format: | sort -u \
  | rg -i "\.(jks|keystore|p12|pfx|pem|key)$|(^|/)\.env"
git rev-list --objects --all | rg -i "\.(jks|keystore|p12|pfx)$"
```
**`.gitignore` coverage**
```
rg -n "keystore|jks|key\.properties|signing|\.env|\.apk|\.aab" .gitignore
```

**Interpretation rule:** a pattern match ≠ a secret. `storePassword=<user enters>` is a
placeholder, not a secret. OPEN and read every match; write into the report "N matches,
all/this many are placeholders" — do not just give the raw count.

---

## T7 — Is there BaaS / a direct-to-client database?

**How to measure:** in dependencies, `@supabase/supabase-js`, `firebase`, `firebase-admin`,
`appwrite`, `pocketbase`, `@aws-amplify/*` · in environment variables, `SUPABASE_URL`,
`FIREBASE_CONFIG`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` · in code, `createClient(`,
`initializeApp(`, `.from('<table>').select(` · in the repo, a `supabase/` folder,
`firestore.rules`, `storage.rules`, `firebase.json`.

**If YES → LANE C is mandatory** (`references/serit-C-baas-rls.md`).
In this architecture the client talks DIRECTLY to the database; there is no server to enforce
authorization, RLS/rules are the only authorization layer. Even if T2 (server code) is NO, Lane C
still opens — the inference "no server, therefore no server vulnerability" is WRONG in this
architecture.

## T8 — Is there an AI / LLM surface?

**How to measure:** in dependencies, `openai`, `@anthropic-ai/sdk`, `langchain`,
`llamaindex`, `@google/generative-ai`, `ollama`, `transformers`, `Azure.AI.OpenAI`, `Microsoft.SemanticKernel` · in environment
variables, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or similar · in code, `chat.completions`,
`messages.create`, `embeddings`, `vectorStore`, a `tools:`/`functions:` definition ·
prompt template files (`prompts/`, `*.prompt`, system prompt strings).

**If YES → LANE D is mandatory** (`references/serit-D-yapayzeka.md`).
An LLM call is the one place where **text written by an attacker can be read as an
instruction**; if the model has tools, that instruction turns into action. Lane D does not
replace Lane B — the LLM endpoint is also an API endpoint (identity, rate limiting, cost →
B2/B9).

**Additional measurement for T8 — vector/agent surface (opens D7/D8):** in dependencies,
`pgvector`, `@pinecone-database/pinecone`, `weaviate-client`, `chromadb`, `qdrant-client`,
`faiss` · in code, `embeddings.create`, `.similaritySearch(`, `.upsert(`, `.query(vector` ·
an MCP server connection or an MCP SDK dependency (`mcpServers`, `@modelcontextprotocol/*`, PyPI `mcp`) · an agent framework
(LangChain agent, LlamaIndex agent, AutoGen, CrewAI) · persistent memory (`memory`, vector
memory, conversation history persistence). If any one of these is YES, D7 (vector/embedding)
and/or D8 (tool/MCP supply-chain trust, agent memory) additionally run **inside** the lane —
no new T is needed, since Lane D is already open because T8 is YES. An MCP server connection or an MCP SDK dependency makes T8 YES BY ITSELF (even with no LLM SDK: a tool server is an AI surface).

**Note — iOS detection:** Lane A **always** runs (no new T needed); if `Info.plist`,
`*.xcodeproj`/`*.xcworkspace`, a Capacitor `ios/` folder, or `.ipa` is present, Lane A's iOS
column (`serit-A-istemci.md` §A8) also runs. It is not repeated here — this is a single
cross-reference line.

---

## T11 — Is there a reverse proxy / CDN / multi-layer setup?

```
fd "nginx\.conf|haproxy\.cfg"
rg -n -i "cloudflare|fastly|akamai|cloudfront" -g '!node_modules'
rg -n -i "x-forwarded-(for|host|proto)" -g '!node_modules'
rg -n -i "listen\s+.*\bhttp2\b|^\s*http2\s+on|(image:|FROM)\s+['\"]?(--\S+\s+)*(\S+/)*nginx[a-z-]*:" -g '*.conf*' -g '*.template' -g 'Dockerfile*' -g '*.y*ml'
```
If both a front end (reverse proxy/CDN) **and** a back end (application server) are present,
YES. `X-Forwarded-*` handling code and HTTP/2-3 usage are also signals. The last command finds `http2` in `nginx.conf` and an `nginx:<version>` image tag: a version found is
written WITH its source (`file:line`); the vulnerability match comes from a scanner/advisory (a verdict from memory is FORBIDDEN); if the tag does not give the patch level (`nginx:latest`, `stable`, `mainline`, `alpine`, `1.27`) the version is written NOT MEASURED (the branch if it is known).

**If YES → Lane B goes deeper** (`references/serit-B-sunucu.md`): request smuggling (B16),
host header injection (B17), cache poisoning/deception (B18). Note: subdomain takeover (B19)
is triggered separately — T1 (network) + a deployment artifact (CNAME/DNS) is enough, T11 is
not required.

## T12 — Is there IaC / cloud configuration?

```
fd -e tf -e tfvars
fd "serverless\.(yml|yaml)|Dockerfile|docker-compose\.(yml|yaml)"
rg -l "kind:\s*(Deployment|Pod|StatefulSet|DaemonSet)" -g '*.yaml' -g '*.yml'
rg -n -i "cloudformation|pulumi" -g '!node_modules'
rg -n -i "^\s*FROM\s+(--\S+\s+)*(\S+/)*php:|image:\s*['\"]?(\S+/)*php:" -g 'Dockerfile*' -g 'Containerfile*' -g '*.[Dd]ockerfile' -g '*.[Cc]ontainerfile' -g '*compose*.y*ml'
```
If `*.tf`/`*.tfvars`, a CloudFormation/Pulumi template, a k8s manifest (`kind:`), `Dockerfile`
content, or a cloud SDK dependency is present, YES.

**If YES → the container/IaC hardening section opens in the CI/CD lane**
(`references/cicd-depo-ve-kurtarma.md` §6).

## Lane decision — examples

| Project | T1 | T2 | T3 | T4 | Decision |
|---|---|---|---|---|---|
| Offline Capacitor application | No | No | No | No | Lane A only |
| Static marketing site (no form) | Yes (CDN) | No | No | No | Lane A (narrow) + supply chain |
| Next.js + Postgres + login | Yes | Yes | Yes | Yes | Lane A + Lane B (full) |
| Laravel + MySQL + login (PHP) | Yes | Yes (PHP) | Yes | Yes | Lane A + Lane B (full) + PHP runtime/package audit |
| ASP.NET (classic) + IIS + SQL Server + login | Yes | Yes (.NET) | Yes | Yes | Lane A + Lane B (full) + .NET runtime/package audit |
| Local desktop tool, reads files | No | No | No | No | Lane A (file/deserialization-heavy) |

For a serverless project, the report closes out Lane B **in a single line**:

> **Lane B (server/API/DB/identity): ARCHITECTURALLY ABSENT.** T1–T4 measurement: no
> INTERNET permission (aapt), 0 network APIs, no server code, no DB, no accounts. The SQL
> injection, SSRF, CSRF, session hijacking, and authorization-bypass classes are
> **structurally inapplicable** — an item-by-item N/A list was not written out.
