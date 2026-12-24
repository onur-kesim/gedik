# LANE E — SHIPPED ARTIFACT HYGIENE

**When it runs:** If T9 is YES (there is a shipped artifact); the one exception is E8's own opening condition (see E8).

**Its axis:** Not what's written in the source, but **what's in the shipped file.** What
reaches the user's hands is the artifact; not the source. So *"I fixed it in the source"* does
not close a finding — the measurement is taken on the shipped artifact, and repeated there.

> **Handoff boundary.** Android/Play-specific package teardown, signature chain, dex-diff, and
> store policy compliance are the job of the relevant **build QA** tool. This lane's
> items are **platform-independent**. Do not report the same finding in two places; state which
> one ran in a single line in section 0 of the report.

---

## E0 — IDENTIFY AND OPEN THE ARTIFACT

Artifact types: web bundle (`dist/`, `build/`, `.next/`, `out/`) · APK / AAB ·
exe / dmg / AppImage / MSI · container image · npm tarball · `.whl` / `.jar` / `.nupkg` ·
browser extension `.zip` / `.crx` · serverless function package.

If it's zip-based, open it and **produce a file inventory**: name, size, count. There is no
scan without an inventory — a scan that doesn't know what it didn't scan cannot say "clean."

Looking at a file in the source tree is **not** this lane's job; that belongs to LANE A/B and
code review. Every finding here comes out of the artifact itself; the one exception is E8: when a source tree has a .NET signature, the E8 script runs with the `kaynak-kod` label and those lines do NOT count as the artifact.

---

## E1 — SECRET LEAKAGE (in the artifact)

**Search for:** API key patterns (`AKIA`, `sk-`, `ghp_`, `AIza`, `xox[baprs]-`,
`-----BEGIN * PRIVATE KEY-----`) · JWT (`eyJ`) · connection strings (`://user:password@`) ·
`.env` contents · keystore / p12 / pem · a `.git` folder or source archive leaked into the
package. Also **high-entropy scanning**: base64/hex, length ≥ 20, out of dictionary.

> **Per K3:** Pattern searching alone is not enough to say "no secrets." Either produce the
> full embedded-string inventory and give its count, or write `NOT MEASURED`.

**Blind gate (K4):** Plant a fake key (`AKIA` + a random string) into a **copy** of the
artifact and run the scan. If it doesn't bite, the scan is blind — the area is not clean, it
means **no measurement**.

**False-alarm discrimination — important.** Not every key that reaches the client is a
finding: the Firebase web `apiKey`, the Supabase `anon` key, and similar are public by design
and carry no authority on their own. The finding is a key that **carries authority**:
`service_role`, secret key, private key, admin/CI token, signing key. Measure the key's scope
and state it in the report; if you cannot measure it, say "scope NOT MEASURED," not "critical."

When a secret is found, **deleting it from the file does not close the finding.** The rotation
procedure is in `cicd-depo-ve-kurtarma.md`, and the finding closes only once rotation is done.

---

## E2 — DEBUG / DEVELOPMENT FLAG

`debuggable=true` · `NODE_ENV` not production · `__DEV__` · `DEBUG=1` · developer menu ·
hot-reload server address · test account or backdoor · stack trace exposed to the user · an
open React/Vue DevTools hook · an `assert` left in production · a log line that writes a token
or personal data.

Evidence: where the flag occurs in the artifact **plus** an observation of the behavior.
Finding the string alone is not enough; if possible, run the artifact and see the behavior. If
you can't run it, say so.

---

## E3 — SOURCE MAP AND SOURCE RECONSTRUCTION

Check: are `*.map` files in the package · does the production bundle have
`//# sourceMappingURL=` and is its target reachable · has `.ts`/`.jsx` source made it into the
package · is `sourcesContent` embedded.

**Impact:** The source is reconstructed; internal logic, comments, remaining secrets, and the
attack surface are exposed.

**Measurement:** If a map exists, **actually decode one file back** and state how many source
files were recovered. The finding is not "a map exists"; the finding is *"214 source files were
recovered via the map."*

---

## E4 — TEST / STAGING LEFTOVERS

Hardcoded `localhost`, `127.0.0.1`, `10.0.2.2`, `*.ngrok*`, `staging.`, `test.`, `dev.` hosts ·
internal network IPs · plaintext `http://` endpoints · certificate pinning disabled · Android
`network_security_config` with `cleartextTrafficPermitted="true"` or `debug-overrides` · iOS
`NSAllowsArbitraryLoads`.

**The impact runs two ways:** (a) the production client can talk to the test environment,
(b) the test environment's address is handed to the attacker — test environments are usually
less protected.

---

## E5 — OVER-BROAD PERMISSIONS / LOOSE CONFIGURATION

Platform-independent question: **what more can the artifact ask for than it needs to do its
job?**

- **Mobile:** declared permissions ↔ APIs actually used · an `exported=true` component that
  carries no permission · a broad intent-filter · `android:allowBackup=true` (data extraction
  via backup)
- **Desktop / Electron:** `nodeIntegration:true` · `contextIsolation:false` ·
  `webSecurity:false` · a window loading remote content
- **Browser extension:** `<all_urls>` · `tabs` · `cookies` · `webRequest` — is it necessary
- **Container:** `USER root` · `--privileged` · unnecessary capabilities · secrets embedded via
  `ENV` (stays in the image layer, readable with `docker history`)
- **Package (npm/pip):** `files` / `MANIFEST.in` scope — have tests, `.env`, internal scripts
  made it into the package · is there a `postinstall` script and what does it do

Rule (SKILL.md §4): *"we don't show it in the UI"* is not a defense. Authority is measured in
the artifact.

---

## E6 — ARTIFACT ↔ SOURCE MATCHING

Three questions: **Which commit** was the shipped artifact built from? Was its **hash**
recorded? When rebuilt from the same source, does it come out identical (or at least the same
version string and manifest)?

**Measurement:** the artifact's SHA-256 + the commit it was built from + the build command.
If any one of the three is missing, the result is **NOT MEASURED**, and this is itself a
finding: what was delivered cannot be proven.

If you have the previous version, produce a **file inventory diff** between the two artifacts.
A new file, library, or permission that doesn't appear in the release notes is an unexplained
change.

---

## E7 — EMBEDDED DEPENDENCY FOOTPRINT

Declared dependencies ↔ libraries that **actually make it into** the artifact. A leaked
analytics / ad / telemetry SDK, an unexpected network client, a permission that arrives via a
transitive dependency.

In a Python artifact (wheel, sdist, image layer, embedded virtual environment) a line starting with `import` in a `*.pth` file, or `sitecustomize.py`/`usercustomize.py`, = an undeclared start-up
hook: it goes into the footprint, its rule and detection command are in `kod-inceleme-guvenlik.md` §2 (running nothing).

This also affects the accuracy of the privacy declaration — **but compliance of the
declaration form is the job of build QA.** Here only "what's in the artifact" is measured; the
conclusion is handed off there.

---

## E8 — ASP.NET / IIS configuration and artifact hygiene (v2.16.0)

**When:** E8: opens when T9 is YES OR the T2a family is `classic-aspnet|aspnet-core|static-iis|mixed` (with a .NET signature in a source tree it also runs, labeled `kaynak-kod`). **The measurement site is the shipped artifact:** the publish output (the folder copied to IIS; a `.zip`/`.nupkg` is first unpacked into a local directory, the script accepts only a directory) is given as `ROOT`; script lines from a source tree are written with the `kaynak-kod` label and do NOT count as the artifact. In a classic project a `Web.Release.config` transform can make the published `web.config` differ from the one in the source: source and artifact are measured SEPARATELY, and "I fixed it in the source" does not close a finding (this lane's axis).

The script scans the CONTENT of `*.config` (XML comments are removed) and `*.json` files under `ROOT` (file names are case-insensitive; `bin/`, `obj/`, `node_modules/`, `.git/` are skipped) and, in three checks, only the file NAME (also inside `bin/`; `obj/` is skipped; the content is not read); it prints ONE line for each of the eleven checks: `FOUND n=<hits> at <path:line>` (only `<path>` in the three name-based checks), `NONE`, `NOT_APPLICABLE` or `NOT_MEASURED` + reason. In a Turkish-language report the labels are `BULUNDU` / `YOK` / `UYGULANMAZ` / `ÖLÇÜLEMEDİ — sebep`.

| Id | What it looks for | Why it matters |
|---|---|---|
| `custom-errors-off` | `customErrors mode="Off"` in `web.config` | Error detail (stack trace, file path, version) goes to every client (B5.1). Safe pattern: `RemoteOnly` or `On` |
| `compilation-debug` | `<compilation debug="true">` | A debug build in production: it increases error detail and changes timeout and compilation behavior. Safe pattern: `false` |
| `trace-enabled` | `<trace enabled="true">` | ASP.NET trace output (requests, session, cookies, server variables) is readable when enabled; the `localOnly` value is read separately by hand |
| `http-errors-detailed` | `<httpErrors errorMode="Detailed">` | IIS's detailed error page goes to remote clients too. Safe pattern: `DetailedLocalOnly` or `Custom` |
| `machinekey-in-repo` | A fixed `machineKey` in the repository or the publish output (`validationKey` / `decryptionKey`, 16+ characters; `AutoGenerate` and placeholders such as `#{…}#`, `${…}`, `%…%`, `<…>`, `@Microsoft.KeyVault(…)` do not count) | **VALUE NOT PRINTED.** A key in a file counts as leaked: the ViewState and authentication cookies signed and encrypted with it can be forged. Rotate it (`kod-inceleme-guvenlik.md` §2.2.1) |
| `version-header` | `enableVersionHeader="true"` (when the attribute is not written at all the default is `true`) | The response header announces the ASP.NET version (on a live host it is seen as a response header in `pasif-denetim.md`). Safe pattern: `false` |
| `extended-protection-off` | `<extendedProtection tokenChecking="None">`, or an enabled `<windowsAuthentication … />` that closes on the same line (no `extendedProtection` child: the default is `None`) | Without channel-binding checks a captured NTLM/Kerberos authentication can be relayed to the site. Safe pattern: `Require` (`Allow` protects only clients that support it) together with mandatory TLS |
| `appsettings-secret` | A connection-string password (`Password=`/`Pwd=`/`AccountKey=`/`SharedAccessKey=`, `mongodb://user:password@`), or a real-looking value in a field whose name contains a word such as `password`/`pwd`/`passphrase`/`secret`/`apikey`/`token`/`accountkey`/`signingkey`/`jwtkey`, in `appsettings*.json` (empty values and values that are ENTIRELY a placeholder — `<…>`, `${…}`, `$(…)`, `#{…}#`, `@Microsoft.KeyVault(…)`, `changeme`, a `https://…` without credentials — do not count; the exclusion looks at whether the WHOLE VALUE is a placeholder, not at the name: a `TodoApiKey` field or a `Changelog_Admin#99` value is a real secret; names that are not secrets, such as `PasswordPolicy`, `TokenType`, `TokenLifetime`, `SecretName`, `…Endpoint`, do not count) | **VALUE NOT PRINTED.** A secret does not go into the repository or the publish output: environment variable or secret vault; rotate it if found (E1) |
| `ship-development-settings` | A file named `appsettings.Development.json` in the tree (its content is not read) | A development setting is not shipped (E2): verbose logging, development endpoints, a local connection string |
| `ship-pdb` | A `*.pdb` file in the tree (by name; including inside `bin/`) | A symbol file exposes source paths and method names (an internal-logic leak, like E3); it is not shipped |
| `dataprotection-key` | A `key-*.xml` file or a `DataProtection-Keys/` path in the tree (its content is not read) | An ASP.NET Core DataProtection key is the key to cookie, antiforgery and token protection; a key that is shipped or committed counts as leaked, rotate it |

**How to read it (every line is a SIGNAL, not a verdict).**
1. **VALUE NOT PRINTED.** On `machineKey` and `appsettings` secret lines the script writes `(value not printed)` and prints only `path:line`; no value goes into the report either, the location and "a value exists" are enough. In the report line the `kanıt` field is `path:line`. The E1 "first 4 and last 2 characters" masking paragraph does NOT apply to E8: for these secrets the value is never written, not even partly masked.
2. **`NONE` means "not in this file", NOT "clean".** A setting missing from `web.config` falls back to the default or to an inherited value (a parent folder's `web.config`, `machine.config`, `applicationHost.config`); if those are not in the artifact, the server level is NOT MEASURED. For `version-header` the default is `enableVersionHeader="true"` (the header is sent): `NONE` does NOT mean "the header is off", it means "`true` is not written explicitly"; for it to be off, `enableVersionHeader="false"` must be written. For `extended-protection-off`: an enabled `<windowsAuthentication>` that has children such as `<providers>` but no `<extendedProtection>` is NOT SEEN, and the section usually sits in `applicationHost.config`: `NONE` does NOT mean "protected". A `FOUND` counts only if Windows authentication is really enabled at that location and no parent level sets `extendedProtection`: read both by hand.
3. **No file of the type means `NOT_APPLICABLE`** (e.g. no `*.config` and no `appsettings*.json`; `UYGULANMAZ`): it is structural, no item-by-item list is written, it is collapsed into one line; the JSON `kapsam` is `mimari-yok` only when EVERY check of the surface is `NOT_APPLICABLE`, and if any is `NOT_MEASURED` the surface is ONE `olculmedi` row; it does not go under NOT MEASURED. `NOT_MEASURED` is NOT MEASURED and goes there. A missing file is not a missing architecture: if the tree has other .NET files (`.dll`, `.cs`, `.aspx` …) and the expected configuration file is missing (a Core/Linux publish may have no `web.config`; it may also not have been shipped), read the reason from the T2a family; if the family does not settle it, write NOT MEASURED.
4. **Only files are read.** Probing a running server for error, trace or API-schema pages is NOT done on a live host (only on a local copy, `aktif-denetim.md` §4): these lines say "the setting exists", not "the setting is effective".
5. **Line-based limit.** Attributes are searched on one line, with single or double quotes; an attribute split across several lines (`<compilation` on one line, `debug="true"` on the next) is NOT SEEN and `NONE` is NOT clean; that `.config` file is read by hand. XML comments (`<!-- … -->`) are removed: a setting inside a comment does not count. A `<!--` inside a string or a `<![CDATA[` section counts as a comment start and can swallow the following lines: that `.config` is read by hand. All-uppercase values (`debug="TRUE"`) are not searched (only `true`/`True`). Backups such as `web.config.bak`/`.old` and `local.settings.json`/`secrets.json` are not scanned; symlinks inside the tree are not followed.
6. **`web.config` secrets are NOT measured by this script.** `<connectionStrings>` passwords and `<appSettings>` keys (the main home of secrets in classic ASP.NET) are not read: read them by hand or with a secret scanner, write that they exist with a count, do not write the value. When there is no `appsettings*.json` but there is a `*.config`, `appsettings-secret` prints `NOT_MEASURED`, not `NOT_APPLICABLE` (it does NOT mean "no secret"); any field whose name contains a word such as `password`/`secret`/`token` is a secret candidate, and a non-secret value such as a policy name can be a false positive: look by hand. A field whose name is only `Key` (e.g. `Jwt:Key`) is not counted as a secret candidate (a false negative): look by hand.
7. **An unreadable file is never skipped silently.** A UTF-16 (BOM) or binary file is not read: the id for that file type prints `NOT_MEASURED`, not `NONE`, and the reason carries the count of unreadable paths (`N path(s) unreadable or not text`); a permission denial (a file or directory without read permission) follows the same rule; do not say "clean" before the file is converted to UTF-8 or access is granted and the script is re-run. Because the connection strings under `ROOT` are not scanned at all, this line is not "clean" either.

**Script** (English; each check's call line appears once; bash is required and `ROOT` is given in the same Bash call):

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

## BLIND GATE (K4) — mandatory in this lane

At least two mutants, into a **copy** of the artifact:

1. Plant a fake key (E1) → the scan must bite
2. Turn on the `debuggable` / `__DEV__` flag (E2) → the scan must bite
3. If there is ASP.NET / IIS configuration (E8): set up a deliberately dirty configuration (e.g. `customErrors mode="Off"` and a `*.pdb` file) → `dotnet-yapilandirma.sh` must print `FOUND` on the matching ids; it must stay `NONE` on the clean copy. If it does not print `FOUND`, the script is blind: the area is not clean, it is **no measurement**.

If it doesn't bite, the area is not clean, it's **no measurement**. Also run it on the clean
copy — it must not produce a false positive.

---

## REPORT LINE

```
G-n · <E maddesi> — <artefakt>/<yol>
  kanıt          : <birebir bulunan dizge ya da komut çıktısı — sır MASKELİ>
  tekrar üretim  : <komut>
  etki           : <mimarinin izin verdiği tavana göre>
  şiddet         : ...
  yama           : ...
```

**Secret masking:** Everything except the first 4 and last 2 characters of the found key is
masked; the full value is not written into the report.

---

## LIMITS

- If the artifact cannot be opened (encrypted, a signed closed format, a commercial packer),
  write **NOT MEASURED**; do not say "clean."
- A commercial packer or obfuscator is not broken.
- A found secret is **not used**: whether it's valid is not tested by sending a request to the
  live service (SKILL.md §0 scope lock).
