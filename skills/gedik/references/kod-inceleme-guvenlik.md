# Security-Focused Code Review

> **This file is not a "general code review."** Readability, architectural elegance,
> performance tuning, naming, test coverage → those are `engineering:code-review`'s
> job; NOT done here. Here we look only for **correctness bugs with security impact**:
> bugs that, when they misbehave, open a door for an attacker, leak data, escape
> authorization, or make the system stoppable.

> **The distinguishing test:** "Could an attacker trigger this bug on purpose, and if
> they did, what would they gain?" If the answer is "nothing, it just gets
> ugly/slow" → hand it off, don't write it here.

---

## 0. How to read — backward from the sink

Reading file by file, start to finish, wastes time and misses things. **Start from
the sink, walk backward toward the input** (taint tracing):

1. List the dangerous sinks (query, `exec`, file path, HTML output, `fetch(url)`,
   deserialization, redirect, log).
2. For each sink: where did this value come from? Follow the call chain **all the
   way to the input point**.
3. Is there validation/escaping anywhere in the chain? If so, **does that validation
   actually run** (is it conditional, behind `if (config.strict)`, disabled in
   tests)?
4. If you can't reach the input point → `NOT MEASURED`, don't guess.

**Give a number:** "N sinks found, M of them touch untrusted data, K of them have
unconditional validation." Without an inventory, there is no review.

---

## 1. Correctness bugs with security impact

### 1.1 Control flow
- **Missing early return:** authorization check `if (!authorized) { log(); }` — no
  `return`, flow continues. Classic and lethal.
- **Negative/default-allow:** `if (role === "banned") deny;` — an unknown role is
  accepted. The correct approach is a **whitelist**: everything except a known
  permitted role is DENIED.
- **Caught-and-swallowed error:** `try { validate() } catch {}` — validation blows
  up, the flow is assumed "successful." A silent `catch` block is a CRITICAL
  candidate.
- **Forgotten async/await:** `if (userAuthorized(x))` — the function returns a
  Promise, a Promise is always truthy → **the check never runs**. Search these one
  by one in JS/TS.
- **Short-circuit mistake:** `a || b` confused with `a ?? b`; `0`, `""`, `false`
  values falling through to the default (e.g. `limit = req.query.limit || 1000`).

### 1.2 Type and coercion
- **Loose comparison:** `==` with type coercion (`"0" == false`), `parseInt`
  without a radix.
- **Numeric overflow / floating point:** `float` in money and quota math; negative
  quantity accepted (`quantity: -5` → balance goes up).
- **JSON type confusion:** expected `string`, received `{"$ne":null}` or an array.
  **Is there schema validation, or is there not even a `typeof` check?**

### 1.3 Concurrency and state
- **TOCTOU:** can state change between the check and the use (balance check →
  debit; file exists → open)?
- **Non-atomic counter:** if a quota/attempt counter is updated with
  read-increment-write, there's a race condition; that's how rate limits get
  bypassed.
- **Shared mutable state:** per-request data (user context) held at module scope →
  leakage across requests.
- **Idempotency:** what happens if a payment/creation endpoint is called twice?

### 1.4 Bounds and resources
- No upper bound on pagination/limit → pulling the entire table in one request.
- Unbounded loop/recursion depth fed by user data.
- File/buffer size loaded into memory without validation.

### 1.5 Crypto and randomness hygiene
- `Math.random()`, `rand()`, a timestamp used for a token/password-reset/session ID
  → **predictable**. `crypto.randomBytes` / `secrets` is required.
- Fixed IV, ECB mode, homegrown encryption, a hardcoded string used as a secret key.
- **Timing-safe comparison:** is the token/HMAC comparison done with `===` (timing
  leak), or with `timingSafeEqual`?
- Hashing: a fast hash (MD5/SHA) for passwords → CRITICAL.

### 1.6 User enumeration and leakage
- Different error message: "user does not exist" vs. "wrong password" → user
  enumeration.
- Different response time: bcrypt runs for an existing user, doesn't run for a
  nonexistent one.
- Sequential/predictable ID (auto-increment) + weak authorization = bulk data
  scraping.

---

## 2. Dependencies and supply chain

- **CVE scan:** `npm audit` / `pip-audit` / `osv-scanner` — write the output in the
  report **as a count** (number of critical/high). If not run, `NOT MEASURED`. `pip-audit -r` INSTALLS the target's dependencies; only with `--no-deps --disable-pip` and on a fully pinned/hashed file, otherwise `osv-scanner`.
- **Lock file:** is `package-lock.json` / `poetry.lock` in the repo; is install done
  with `ci`/`--frozen` (otherwise versions drift)?
- **`postinstall` scripts:** dependencies running code at install time.
- **Python start-up hook (`.pth`, `sitecustomize.py`, `usercustomize.py`):** when Python starts, the `site` module executes every line that starts with `import` in the
  `*.pth` files inside `site-packages`: with the package never `import`ed, on every interpreter start (pip itself included). `sitecustomize.py` and `usercustomize.py` are
  also loaded on every start. A `.pth` file with a line starting with `import`, or either of those two files, in the repo, in an embedded virtual environment, in an image layer
  or inside a wheel/sdist = a **finding candidate** (legitimate packages use them too: tell the source apart from `*.dist-info/RECORD` and the purpose from the line's
  content; never give a "harmless" or "malicious" verdict from memory). Severity: `exec`/`eval`/`compile`/`base64`/`subprocess`/`socket`/`urllib`/`os.system`/`os.popen` in the line, or a pattern that reads from another file and runs it → CRITICAL; `__import__`, a single line over 120 characters, or a `.pth` not listed in any `dist-info/RECORD` → HIGH; any other `import` line → MEDIUM (what the line does and its source are written). **A RECORD entry is NOT proof of legitimacy** (a malicious wheel writes its own `.pth` into RECORD); it only tells the source. NO fixed file-name/IOC list is kept: the signature is the mechanism. Detection, running nothing:

```bash
# Python start-up hooks: list file:line only and RUN NOTHING (a .pth line starting with "import" executes on every interpreter start)
grep -rnE --include='*.pth' --exclude-dir=.git '^[[:space:]]*import[[:space:]]' . 2>/dev/null
find . \( -name sitecustomize.py -o -name usercustomize.py \) -not -path '*/.git/*' -not -path '*/node_modules/*' -print 2>/dev/null
```

  **PoC (K2, without running):** `file:line` + the first 120 characters of the line + the reason "runs at interpreter start". **FORBIDDEN:**
  starting a `python`/`pip` that uses that `site-packages` (it TRIGGERS the hook), `python -m site`, installing it (the SKILL.md §1 K2 install ban) or `import`ing the package. **Inside archives:** `.pth` files in a wheel/sdist and in image tarballs are read without extracting (`unzip -l <whl>` for member names, `unzip -p <whl> '*.pth'` for the lines; `tar -tzf`/`tar -xzOf` for an sdist); without the tool the inside of the archive is NOT MEASURED. `2>/dev/null` in the commands hides unreadable directories: an empty output is NOT "clean", and if a directory/archive could not be read write "NOT MEASURED (<reason>)".
- **Typosquatting / ownership:** is a newly added package name a spelling variant of
  a popular package; is it maintenance-abandoned (date of last release)?
- **License:** the user's red line — a new dependency = license + CVE check.

### 2.1 PHP project: runtime version and package audit (v2.8.0)

This section runs when T2 finds a PHP signature. **No fixed CVE table is kept** (it goes stale):
the match for a known vulnerability comes from a scanner database; only the EOL-branch rule
is fixed here.

**Runtime version — source order.** Every version found is written into the report WITH ITS
SOURCE (`8.3.30 — Dockerfile:1`); a comment line (`#`) is not a source:
1. Dockerfile / docker-compose image tag (`FROM php:8.3.30-fpm`, `image: php:…`; the default
   value if given through `ARG`)
2. `.php-version`
3. `composer.json` → `config.platform.php` (a dependency-resolution target, which may not be
   what runs; say so)
4. CI: `setup-php` / matrix (`php-version:`) — a matrix lists tested versions, which may not
   be what runs in production; say so
5. Buildpack/platform file (`.platform.app.yaml` `type: php:…`, `app.yaml` `runtime: php…`,
   `.htaccess` with a PHP handler)

- In a multi-stage Dockerfile the LAST `FROM php:` stage is the runtime; earlier stages are written separately.
- If sources disagree (e.g. compose `php:7.4`, Dockerfile `php:8.3.30`), every version is written
  with its source and the disagreement is stated; the EOL rule applies to the oldest runtime source.
- `"require": {"php": ">=8.1"}` in `composer.json` is a **lower bound and does NOT count as the running version**.
- If the tag does not give the patch level (`php:8.3-fpm`, `php:8-apache`, `latest`), write the
  tag + source (the branch, if the tag gives one) and mark the missing level NOT MEASURED; the
  source EXISTS, so the fixed "not in the repository" line below is not written.
- If only `composer.json` (or only `*.php`) exists and there is no server entry point, framework or
  image, the project may be a library: write "library — the runtime belongs to the consumer" on that
  line; the fixed "not in the repository" line and `MEASURE FIRST` are not required (a
  `config.platform.php`, if present, is still written with its source).
- If the version is nowhere in the repository (shared hosting, a file backup), write **this
  fixed line** into the report and do NOT say "clean": "PHP runtime version is not in the repository — NOT MEASURED; check it on the server/hosting panel."
  This result is also written to the report's NOT MEASURED section and to a `kapsam` row in the
  JSON (`olculmedi`, `sebep`); the verdict becomes `MEASURE FIRST`.

**WordPress core version (if T2 finds a `wp-config.php`/`wp-content/` signature).** The core version is read from the `$wp_version = '…';` line in `wp-includes/version.php`
and written WITH its source (`wp-includes/version.php:<line>`); if the file is not in the repo (a theme/plugin-only repo) write **"WordPress core: NONE"** and count the core version
NOT MEASURED. The vulnerability match (classes such as the core upgrade window included) comes from an advisory or a scanner; without one write **"NOT MEASURED — WordPress version
matching needs a scanner/advisory"**; a verdict from memory is FORBIDDEN and no fixed CVE table is kept. In the report block (`SKILL.md` LANE B) this is the OPTIONAL
`WordPress core` line; the mechanical gate does NOT verify that line.

**EOL rule** (measured 2026-10-22, php.net `supported-versions` and `eol.php`; **re-verify**):
PHP ≤ 8.1 no longer receives official security patches → finding (the distribution's/LTS
vendor's backport may exist; ask separately, do not assume). PHP 8.2's security support ends
on 2026-12-31 → warning; after that date 8.2 is a finding too. Report mapping: a ≤ 8.1 finding is
`confirmed`, evidence type STATIC (`poc_girdi` = the `file:line` of the tag, `gozlenen` = the
version), severity MEDIUM — or the severity of a critical/high CVE that scanner output matches to
that version; the 8.2 warning is INFO.

**Package and image scan** (output into the report **as a count**): if `composer.lock` exists at
any depth (excluding `vendor/`), `composer audit` (if composer is missing or the package database
is unreachable, NOT MEASURED + reason); if `composer.json` exists but `composer.lock` does not,
"composer.lock missing — composer audit does not run, NOT MEASURED". The image scan covers only a
PUBLIC base-image tag (`php:…`): `trivy image <tag>` / `grype <tag>` (if the tool is installed;
pulling an image needs network — no tool or network, NOT MEASURED). For an image in the target's
own/private registry write "NOT MEASURED — no authorization (§0.1)". CVEs that hit the version
found, and the versions that fix them, are written **from scanner output**; with no scanner,
write "comparison with the current patched version NOT MEASURED".

**Report block (v2.8.0).** The PHP finding is not free text but the FIXED-FIELD block in `SKILL.md` LANE B (`### PHP runtime`). The mechanical gate `php_kapisi.py` compares every field with the `php_olc` measurement one to one: T2 PHP, version+`file:line` (a real source; case included), patch level, EOL, composer audit (a count, or not-measured+reason, or n/a), image-scan format. What the gate CANNOT verify: (1) whether the numbers (composer N, scanner N) are true; (2) the content of the `NOT MEASURED (<reason>)` / `N/A (<reason>)` reason text (only ≥ 3 characters); (3) the free text as a whole — only the `PHP x.y … file:line` pattern is checked (a version without a source, "Dockerfile line 2", a line without the word `php`, a line containing a constraint word slip through; on a line with a scanner word only the version is exempt, the `file:line` must be real; field-labelled lines outside the block fall under this pattern too, but a field VALUE contradiction — e.g. `EOL: SUPPORTED` outside the region — is not checked). Block region: from the heading to the first blank line; "clean/safe/no risk" is forbidden on ALL lines of the region; a "Notes:" below it does not count as a field; the `T2 PHP` evidence must be a list of files/directories that exist in the target and include at least one PHP signature file.

Optional mechanical check: `python -B <araclar-path>/php_kapisi.py --hedef <dir> --rapor <report.md>` (`<araclar-path>`: `kanit-ve-rapor.md` §4.1).
Exit codes: 0 PASS · 1 FAIL · 2 usage error · 3 NOT MEASURED (the report could not be read; or there is no PHP signature but a PHP signature exists under `_calisma`/`venv`/`.venv`/`.svn`, or the scan was cut at 20000 files: "no PHP" is NOT said and it is not a PASS). `node_modules`, `vendor`, `.git` and `__pycache__` are not scanned (a limit). A copy-named `.htaccess` (such as `.htaccess.bak`, `.htaccess.old`) is only a hint (`kopya_surumleri`): the active source gives the version and EOL verdict; without an active source the version stays NOT MEASURED. To leave out a directory you do not want scanned, exclude it BY NAME: `--haric <name>` (at every depth, repeatable; a name, not a path); the skipped directories are written on an `excluded: <name>=<n>, …` line of the output, they are not silent.

### 2.2 .NET project: runtime and package audit (v2.16.0)

This section runs when T2a finds the `classic-aspnet`, `aspnet-core` or `mixed` family; for the `static-iis` family only the §2.2.1 script runs (`compile-surface` is measured, the target-framework and package audit does not apply). **No fixed CVE/KB/build number and no version table is kept** (they go stale): the match for a known vulnerability comes from a scanner database or the vendor advisory; only the measurement rules are fixed here.

**Target framework — source order.** Every value found is written into the report WITH ITS SOURCE (`file:line`); a commented-out line (`<!-- -->`) is not a source:
1. `*.csproj` → `TargetFramework` / `TargetFrameworks` (SDK style: `net48`, `net8.0`) or `TargetFrameworkVersion` (old style: `v4.8`)
2. `web.config` → the `targetFramework` value of the `httpRuntime` and `compilation` elements (classic ASP.NET; both are written, and a disagreement is stated; if `httpRuntime` is absent ASP.NET uses the `compilation` value in its place)
3. `packages.config` → the `targetFramework` on the package lines (the PROJECT's target framework recorded when the package was installed; it may have changed since and may not be the one the application runs on; say so)
4. the Dockerfile `FROM mcr.microsoft.com/dotnet/…` tag (`framework/aspnet` is classic; `aspnet`/`sdk` is Core)

A `TargetFramework` line states the TARGET framework; it does not state the runtime that runs on the server. If none exists in the repository (a compiled site copy only), write "target framework is not in the repository — NOT MEASURED" and do NOT say "clean".

The patch level is NOT MEASURED from the repository: read the `System.Web.dll` version on the server and the version loaded after a restart; `Get-HotFix` alone is not proof. The NDP `Release` registry value gives the .NET Framework version, not the patch level. This result goes into the report's NOT MEASURED section and into a `kapsam` row in the JSON (`olculmedi`, `sebep`); "patched", "safe" or "clean" is NEVER written. Until this is measured on the server the verdict is `MEASURE FIRST` (the same rule as in the PHP section): the report cannot reach an "adequate" verdict.

**Packages.** Package name + version + SOURCE (`file:line`) are taken from `packages.config` (old style), `packages.lock.json` (the lock file) and the `PackageReference` lines in `*.csproj`. If a `PackageReference` version is a range or a variable (`1.*`, `$(...)`) the resolved version is NOT MEASURED; with no `packages.lock.json` write "no lock file — resolved version NOT MEASURED" (the lock-file rule in §2 applies).

**NuGet open-vulnerability scan** runs ONLY when it downloads nothing: if `osv-scanner` is installed it reads the lock/package file locally and the network is used only for the open vulnerability database; the output goes into the report **as a count** (critical/high). If the tool is missing, cannot read the file format, or running it needs a download, write **NOT MEASURED + reason** (`dotnet list package --vulnerable` contacts the package source and needs a restore: it is never used). `restore`, build, `publish`, `run` and `msbuild` calls are FORBIDDEN on the target and on every copy of it (SKILL.md §1 K2 install ban; the only exception is the local-copy mode of `references/aktif-denetim.md` §4).

### 2.2.1 NemesIIS-class precondition audit

This section measures, in a classic ASP.NET (`System.Web`) source tree, the preconditions of the CLASS that the incident known by the name NemesIIS (an example) stands for; it does NOT verify the incident or that a patch was applied. **No fixed CVE/KB/build number and no table of affected versions:** the version scope and the patch come from the vendor advisory, and no number is written into the report.

ASP.NET Core and .NET 5+ are not affected by this class; no verdict is written until classic ASP.NET and Core have been told apart by measurement. This holds for the application runtime: if the same IIS server also loads a classic component the server can be affected, so `NOT_APPLICABLE` means "the application is outside this class", NOT "the server is outside it" (the server level stays NOT MEASURED on the `server-level` line). The inputs are `ROOT` and `FAMILY` (`FAMILY` = the `family:` line of `dotnet-triyaj.sh`, T2a): The §2.2.1 script runs for all four families: for `aspnet-core` six checks write `NOT_APPLICABLE` (no `OPEN`/`REDUCED`/`FOUND`/`NONE` line can be written for Core) and `server-level` stays NOT MEASURED, for `static-iis` only `compile-surface` is measured, for `classic-aspnet` all seven are measured; for `mixed` the script runs once per project folder with that folder's own `family:` value (run with `mixed` or `NOT_MEASURED` it writes NOT MEASURED for all seven).

The script (read-only; it prints only `path:line` and NEVER a file body or a `machineKey`/connection-string value; give `ROOT` and `FAMILY` in the same Bash call):

```bash
# dotnet-onkosul.sh: READ-ONLY precondition check for the classic ASP.NET (System.Web) legacy-path-handling class; one line per check, evidence is path:line only (never file bodies or secrets)
# set before running (same Bash call): ROOT=<site or repository root>  FAMILY=<the family: line of dotnet-triyaj.sh>
(   # sub-shell: nothing leaks out; caller's set -e / -u cannot stop it
set +eu; export LC_ALL=C
nm() { printf '%s: NOT_MEASURED %s\n' "$1" "$2"; }
FAMILY=${FAMILY:-}; FAMILY=${FAMILY#family: }; FAMILY=${FAMILY%% *}   # the whole family: line is accepted
W=""; [ -d "${ROOT:-}" ] && cd -- "$ROOT" || W="ROOT is not a directory"
[ -n "$W" ] || { FA=$(find . -mindepth 1 \( -type d \( -iname bin -o -iname obj -o -iname node_modules -o -iname .git \) -prune \) -o -type f -print 2>&1)
  UE=$(printf '%s\n' "$FA" | grep -ac '^find:'); FL=$(printf '%s\n' "$FA" | grep -a '^\./' | sed 's|^\./||' | sort); [ -n "$FL" ] || W="ROOT holds no readable files"; }
[ -z "$W" ] || { for i in target-framework legacy-path-handling legacy-switch compile-surface precompiled cookieless-session server-level; do nm "$i" "$W"; done; exit 0; }
WCS=$(printf '%s\n' "$FL" | grep -aiE '(^|/)web\.config$'); W1=$(printf '%s\n' "$WCS" | head -1)
sc() { case "$(head -c2 "$1" | od -An -tx1 | tr -d ' \n')" in fffe|feff) iconv -f UTF-16 -t UTF-8 "$1" ;; *) cat "$1" ;; esac 2>/dev/null; }
REC=$(printf '%s\n' "$WCS" | while IFS= read -r f; do [ -n "$f" ] || continue; [ -r "$f" ] || { printf 'un\t%s\t-\n' "$f"; continue; }
  sc "$f" | awk -v W="$f" '
function strip(s,  o, i) { o = ""; while (s != "") {   # comments dropped
    if (c) { i = index(s, "-->"); if (!i) return o; s = substr(s, i + 3); c = 0 }
    else { i = index(s, "<!--"); if (!i) return o s; o = o substr(s, 1, i - 1); s = substr(s, i + 4); c = 1 } } return o }
function val(s, k,  r) { if (!match(s, k "[ ]*=[ ]*.[a-z0-9.]+")) return ""; r = substr(s, RSTART, RLENGTH); sub(/.*=[ ]*./, "", r); return r }
BEGIN { OFS = "\t" }
{ n = split(strip(tolower($0)), g, "<")   # one segment per element
  for (j = 1; j <= n; j++) { t = g[j]
    if (j > 1) { e = ""; if (t ~ "^httpruntime([ \t/>]|$)") e = "hr"; else if (t ~ "^compilation([ \t/>]|$)") e = "co"; else if (t ~ "^sessionstate([ \t/>]|$)") e = "ck" }
    if ((e == "hr" || e == "co") && index(t, "targetframework")) print e, W ":" NR, ((v = val(t, "targetframework")) != "" ? v : "?")   # no number: bad
    if (e == "ck" && (v = val(t, "cookieless")) ~ /^(true|useuri|autodetect|usedeviceprofile)$/) print "ck", W ":" NR, v
    if (match(t, "uselegacypathhandling")) { u = substr(t, RSTART); print "sw", W ":" NR, (match(u, "true|false") ? substr(u, RSTART, RLENGTH) : "unparsed") }
    if (index(t, ">")) e = "" } }'; done)
UN=$(( $(printf '%s\n' "$REC" | grep -ac '^un') + UE ))   # unreadable files/dirs: absence is not proof
# lowest per kind (hr httpRuntime, co compilation): old < 4.6.2 <= new; bad = not a number
low() { printf '%s\n' "$REC" | awk -F'\t' -v K="$1" -v T=4.6.2 'function num(x,  p) { split(x, p, "."); return p[1] * 10000 + p[2] * 100 + p[3] }
  $1 == K { if ($3 !~ /^[0-9]+([.][0-9]+)*$/) u = $2; else if (!s || num($3) < m) { m = num($3); s = $2; v = $3 } }
  END { if (s && (!u || m < num(T))) print (m < num(T) ? "old" : "new") "\t" s "\t" v; else if (u) print "bad\t" u "\t-" }'; }
IFS=$'\t' read -r HK HP HV <<<"$(low hr)"; IFS=$'\t' read -r CK CP CV <<<"$(low co)"
[ "$CK" = bad ] && { [ -z "$HK" ] && HK=bad HP=$CP; CK=; }
rec() { R=$(printf '%s\n' "$REC" | awk -F'\t' -v K="$1" -v X="${2:-}" '$1 == K && (X == "" || $3 == X) { print $2 "\t" $3; exit }'); RP=${R%%$'\t'*}; RV=${R#*$'\t'}; [ -n "$R" ]; }
ua() { [ "$UN" -gt 0 ] && nm "$1" "$UN path(s) unreadable: an unread file may differ"; }   # every verdict except OPEN needs all files readable
skip() { case "$FAMILY" in   # 2nd arg w = reads web.config
    classic-aspnet) [ "${2:-}" = w ] && [ -z "$WCS" ] && { ua "$1" || nm "$1" "no web.config under ROOT"; } ;;
    aspnet-core) printf '%s: NOT_APPLICABLE the Core / .NET 5+ application runtime is outside this class (server level: see server-level)\n' "$1" ;;
    static-iis) [ "$1" = compile-surface ] && return 1; printf '%s: NOT_APPLICABLE static-only IIS site has no ASP.NET code (server level: see server-level)\n' "$1" ;;
    *) nm "$1" "family is '${FAMILY:-unset}': no verdict before one family is measured (per project folder if mixed)" ;;
  esac; }
c_target_framework() { skip target-framework w && return
  if [ "$HK" = bad ]; then nm target-framework "targetFramework at $HP is not a plain version number"
  elif [ -n "$HK$CK" ]; then ua target-framework || echo "target-framework: FOUND ${HK:+$HP httpRuntime targetFramework=$HV}${HK:+${CK:+; }}${CK:+$CP compilation targetFramework=$CV}"
  else ua target-framework || echo "target-framework: NONE $W1 has no httpRuntime or compilation targetFramework"; fi; }
c_legacy_path_handling() { skip legacy-path-handling w && return
  X=$HK; XP=$HP; XV=$HV; XN="httpRuntime"; [ -z "$HK" ] && { X=$CK; XP=$CP; XV=$CV; XN="compilation (httpRuntime is absent)"; }
  if rec sw true; then echo "legacy-path-handling: OPEN $RP switch UseLegacyPathHandling=true (old handling forced on)"
  elif rec sw unparsed; then nm legacy-path-handling "switch value at $RP is not on that line: read by hand"
  elif rec sw false; then ua legacy-path-handling || echo "legacy-path-handling: REDUCED $RP switch UseLegacyPathHandling=false (risk reduced, not removed)"
  else case "$X" in
    old) echo "legacy-path-handling: OPEN $XP $XN targetFramework=$XV is below 4.6.2 (old path handling precondition holds)" ;;
    new) ua legacy-path-handling || echo "legacy-path-handling: REDUCED $XP $XN targetFramework=$XV is 4.6.2 or newer (risk reduced, not removed)" ;;
    bad) nm legacy-path-handling "targetFramework at $XP is not a plain version number" ;;
    *) ua legacy-path-handling || echo "legacy-path-handling: OPEN $W1 httpRuntime and compilation targetFramework absent (treated as below 4.6.2; no version line: needs validation)" ;;
  esac; fi; }
c_legacy_switch() { skip legacy-switch w && return
  if rec sw; then echo "legacy-switch: FOUND $RP value=$RV"; else ua legacy-switch || echo "legacy-switch: NONE $W1 has no UseLegacyPathHandling switch"; fi; }
c_compile_surface() { skip compile-surface && return
  S=$(printf '%s\n' "$FL" | grep -aiE '\.(aspx|ascx|ashx|asmx|master|svc|cshtml|vbhtml)$|(^|/)(app_code/|global\.asax$)'); n=$(printf '%s' "$S" | grep -ac .)
  if [ "$n" -gt 0 ]; then echo "compile-surface: FOUND $n file(s) compiled at run time (aspx, ashx, asmx, cshtml, App_Code, ...), first: $(printf '%s\n' "$S" | head -1)"
  else ua compile-surface || echo "compile-surface: NONE 0 run-time compiled files"; fi; }
c_precompiled() { skip precompiled && return
  P=$(printf '%s\n' "$FL" | grep -aiE '(^|/)precompiledapp\.config$' | head -1)
  if [ -n "$P" ]; then echo "precompiled: FOUND $P precompiled does NOT clear the server (its default site stays reachable)"; else ua precompiled || echo "precompiled: NONE no PrecompiledApp.config"; fi; }
c_cookieless_session() { skip cookieless-session w && return
  if rec ck; then echo "cookieless-session: FOUND $RP sessionState cookieless=$RV"; else ua cookieless-session || echo "cookieless-session: NONE $W1 sessionState cookieless is UseCookies or absent"; fi; }
c_server_level() { nm server-level "System.Web.dll version and restart state live on the server, not in the repository; Get-HotFix alone is not proof"; }
c_target_framework
c_legacy_path_handling
c_legacy_switch
c_compile_surface
c_precompiled
c_cookieless_session
c_server_level
)
```

Each line is `<id>: <VERDICT> <detail>`; in a Turkish-language report the labels `FOUND` / `NONE` / `OPEN` / `REDUCED` / `NOT_APPLICABLE` / `NOT_MEASURED` become `BULUNDU` / `YOK` / `AÇIK` / `AZALTILMIŞ` / `UYGULANMAZ` / `ÖLÇÜLEMEDİ — sebep`. A `FOUND`, `OPEN` or `REDUCED` line carries `path:line` (an absence proof carries only the file path). If a file or directory cannot be read, `NOT_MEASURED` is written instead of the absence verdict (`NONE`), with the count in the reason; a UTF-16 (BOM) `web.config` is decoded and read, XML comments are ignored, and two elements squeezed onto one line are read separately; the same read limits as `dotnet-triyaj.sh` apply (T2a: a symbolic link is not followed, a name starting with `-`, UTF-16 without a BOM); the `Web.Release.config` and `Web.Debug.config` transforms are NOT read: a publish transform can change `httpRuntime` or the switch, the verdict is for the source `web.config` (the transform was not measured). The ids:
- `target-framework` — the `httpRuntime` and `compilation` `targetFramework` values and positions, both with `path:line` (with several `web.config` files the LOWEST value of each kind wins); NONE if both are absent; with an unreadable `web.config` the lowest value cannot be proven: NOT MEASURED instead of `FOUND`
- `legacy-path-handling` — **OPEN** (old path handling is OPEN): `httpRuntime` `targetFramework` (if absent, the `compilation` value ASP.NET uses in its place; the line says "compilation") below `4.6.2`, or `UseLegacyPathHandling=true`; **REDUCED** (the risk is REDUCED, not removed): `4.6.2` or later, or the switch is `false`. If both are absent the value counts as below `4.6.2` and the line carries no version line: `OPEN` but `needs_validation` (below); a non-numeric value, or a switch value split onto another line, writes NOT MEASURED; a `targetFramework` attribute that is present but is not a plain version number (`$(Tf)`, an empty value, a leading space, a tab around `=`) writes NOT MEASURED, never `NONE`/`REDUCED`; with an unreadable `web.config` `REDUCED` also becomes NOT MEASURED (the unread file may hold a lower value or a `true` switch), only `OPEN` stays. "Closed", "patched" or "safe" is never written
- `legacy-switch` — the value and position of the `Switch.System.IO.UseLegacyPathHandling` switch (`appSettings` or `AppContextSwitchOverrides`); if the `value` attribute is written BEFORE `key` the value cannot be read (`NOT_MEASURED`, read it by hand), and if the switch name appears inside another value's text the value can be misread (verify by hand)
- `compile-surface` — the surface compiled at run time: the count of `*.aspx`, `*.ascx`, `*.ashx`, `*.asmx`, `*.master`, `*.svc`, `*.cshtml`, `*.vbhtml`, `Global.asax` and `App_Code/` files, and the first one
- `precompiled` — is there a `PrecompiledApp.config`: the presence of `PrecompiledApp.config` does NOT clear the server
- `cookieless-session` — if `sessionState` `cookieless` is on (`true`, `UseUri`, `AutoDetect`, `UseDeviceProfile`) the session id travels in the URL path segment. `FOUND` is a CONFIGURATION finding (whether the server processes the path segment is NOT MEASURED); `NONE` only means "not on in the `web.config` files read", it does NOT mean "no precondition" (an inherited or server-level setting was not measured). The path segment's trace in the log is measured separately in the IIS incident trace mode (`references/aktif-denetim.md` §4c)
- `server-level` — ALWAYS NOT MEASURED: the patch level and the restart state are read on the server, not in the repository

Even if the application is C#/precompiled, the server can still be affected through its default site: server level is NOT MEASURED. So even with `precompiled` FOUND or `compile-surface` NONE the server is not cleared; the patch and configuration conditions in the vendor advisory are checked on the server itself.

A .NET update and a Windows cumulative update are separate: neither covers the other. Which update patches which component is read from the vendor advisory.

The `machineKey` may have leaked: rotate it after patching too. If a `machineKey` is found in the repository or a backup, only `path:line` is written; the `validationKey` and `decryptionKey` values are NEVER written into the report, the output or a finding body.

In this class the PoC is the precondition evidence (`file:line` + the version line); no exploit string is written. No check sends a request to a live target. In this class a long-path or Unicode-encoded-path trial is made NOWHERE: it is FORBIDDEN on a live target and on a local copy too; on a local copy only the ASP.NET local probes (GET) defined in `references/aktif-denetim.md` §4 are made, and only through `yerel.sh`.

**Report mapping.** An `OPEN` line is a finding with the claim "precondition PRESENT" (`confirmed`; evidence type STATIC: `poc_girdi` = `file:line`, `gozlenen` = the version line); it is not called "affected" or "exploitable", and the severity does not exceed MEDIUM. EXCEPTION: if the `legacy-path-handling` line carries no version line (`httpRuntime` and `compilation` `targetFramework` both absent; the line says "needs validation") the finding is `needs_validation`, NOT `confirmed` (`poc_girdi` only the `file`, `gozlenen` empty). `REDUCED` is not a finding: it goes under `Sertleştirme notları (bulgu değil)` as "risk reduced, not removed". The `NOT_APPLICABLE` lines are written in the report as a single line (`UYGULANMAZ`), not listed one by one; the `NOT_MEASURED` lines and `server-level` go into the report's NOT MEASURED section. The JSON `kapsam` has ONE row per surface (`araclar/bulgu_kapisi.py` rejects a repeated surface): if the surface holds any `NOT_MEASURED` or `server-level`, a single `olculmedi` row is written and its `sebep` also states the `NOT_APPLICABLE` count (example: `server-level NOT_MEASURED; 6 NOT_APPLICABLE`); `mimari-yok` is written only when EVERY check on the surface is `NOT_APPLICABLE`, and a `NOT_APPLICABLE` at the id level goes only to the report line, not to the `kapsam` row. For `aspnet-core` §2.2.1 writes six `NOT_APPLICABLE` and a `NOT_MEASURED` `server-level` on every run, so the surface is `olculmedi`. While `server-level` is NOT MEASURED the verdict is `MEASURE FIRST` (the same rule as in the PHP section); once the `System.Web.dll` version on the server and the version loaded after a restart are measured, the decision is updated.

---

## 3. Secret used in the WRONG LAYER

It's not enough for a secret to be in `.env`; **where it's read from** is also
audited.

| Bug | How to find it | Why it's critical |
|---|---|---|
| Server key is bundled into the client | search compiled bundle/APK for key patterns; a secret key carrying a `NEXT_PUBLIC_`, `VITE_`, `REACT_APP_` prefix | Anything that reaches the browser is public to everyone |
| Admin/service-role key is called from the browser | Supabase `service_role`, Firebase admin SDK, Stripe `sk_live` in client code | Direct full-privilege access to the database |
| Secret ends up in a log | `console.log(config)`, `set -x`, full request in an error body | Logs go to third parties |
| Secret in the URL | token in the query string → browser history, referer, server log | Too many leak paths |
| Secret in client storage | long-lived token in `localStorage` | Stolen in one line via XSS |
| Real value in a test/example file | `.env.example`, fixture, seed, README | If the repo is public, it's over |

**Measurement:** scan not just HEAD but the **entire git history**
(`git log -p -S "<pattern>" --all`). A secret deleted from HEAD is still in history
and **remains valid until revoked** — write the "rotate the key" patch into the
finding.

---

## 4. What NOT TO WRITE HERE (hand off)

| Observation | Where to |
|---|---|
| Slow query, N+1, unnecessary render | `engineering:code-review` |
| Naming, dead code, test coverage | `engineering:code-review` |
| Architectural choice (Kafka or SQS) | `engineering:architecture` |
| Release/artifact spec compliance (permissions, SDK, signature) | the relevant build QA skill |
| Product/design logic (pedagogy, penalty, tone) | the relevant design red-team |

Borderline case: a performance bug **that can be triggered by an attacker** (ReDoS,
unbounded pagination, compression bomb) stays here — at that point it's a security
issue.

---

## 5. MECHANICAL SCAN LAYER (widens the inventory, does NOT decide)

gedik's manual taint-tracing is the core; the mechanical layer **widens** it, it
does not replace it. Tools:
- **SAST:** `semgrep --config auto` · CodeQL (if the language supports it) ·
  `bandit` (Py) · `gosec` (Go) · `brakeman` (Rails) · `eslint-plugin-security` (JS)
- **Secrets:** `gitleaks` · `trufflehog` (mechanizes gedik's git-history scan)
- **Dependency/container:** `osv-scanner` · `grype` · `trivy` · `retire.js`
- **IaC:** `checkov` · `tfsec` · `trivy config`

> **K2 still applies:** every mechanical finding passes through gedik's PoC/
> provenance-tracing filter. "semgrep said so" is **not a finding by itself**;
> false positives are eliminated, real ones are proven with a PoC. The mechanical
> layer is reported **as a count** (number of critical/high), otherwise
> NOT MEASURED.
