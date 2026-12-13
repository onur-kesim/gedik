# Güvenlik Odaklı Kod İncelemesi

> **Bu dosya bir "genel kod incelemesi" değildir.** Okunabilirlik, mimari zarafet,
> performans ayarı, isimlendirme, test kapsamı → bunlar `engineering:code-review`'un
> işidir; burada YAPILMAZ. Burada yalnız **güvenlik etkisi olan doğruluk hataları**
> aranır: yanlış çalıştığında saldırgana kapı açan, veri sızdıran, yetki kaçıran ya da
> sistemi durdurulabilir hâle getiren hatalar.
>
> **Ayrım testi:** "Bu hatayı bir saldırgan bilerek tetikleyebilir mi, tetiklerse ne
> kazanır?" Cevap "hiçbir şey, sadece çirkin/yavaş olur" ise → devret, buraya yazma.

---

## 0. Nasıl okunur — sink'ten geriye

Dosya dosya baştan sona okumak zaman kaybıdır ve kaçırır. **Sink'ten başla, girdiye
doğru geriye yürü** (taint tracing):

1. Tehlikeli sink'leri listele (sorgu, `exec`, dosya yolu, HTML çıktısı, `fetch(url)`,
   deserileştirme, yönlendirme, log).
2. Her sink için: bu değer nereden geldi? Çağrı zincirini **girdi noktasına kadar** sür.
3. Zincirde bir yerde doğrulama/kaçış var mı? Varsa **o doğrulama gerçekten koşuyor mu**
   (koşullu mu, `if (config.strict)` arkasında mı, testte devre dışı mı)?
4. Girdi noktasına ulaşamıyorsan → `ÖLÇÜLMEDİ`, tahmin yazma.

**Sayı ver:** "N sink bulundu, M tanesi güvenilmeyen veriye dokunuyor, K tanesinde
doğrulama koşulsuz." Envanter yoksa inceleme yoktur.

---

## 1. Güvenlik etkili doğruluk hataları

### 1.1 Kontrol akışı
- **Erken dönüş eksikliği:** yetki kontrolü `if (!yetkili) { logla(); }` — `return` yok,
  akış devam ediyor. Klasik ve ölümcül.
- **Negatif/varsayılan izin:** `if (rol === "banned") reddet;` — bilinmeyen rol kabul
  ediliyor. Doğrusu **beyaz liste**: bilinen izinli rol dışında her şey RED.
- **Yakalanıp yutulan hata:** `try { dogrula() } catch {}` — doğrulama patlıyor, akış
  "başarılı" sanılıyor. `catch` bloğu sessizse KRİTİK adaydır.
- **Async/await unutulmuş:** `if (kullaniciYetkili(x))` — fonksiyon Promise dönüyor,
  Promise her zaman truthy → **kontrol hiç çalışmıyor**. JS/TS'de tek tek ara.
- **Kısa devre yanlışlığı:** `a || b` ile `a ?? b` karışması; `0`, `""`, `false`
  değerlerinin varsayılana düşmesi (ör. `limit = req.query.limit || 1000`).

### 1.2 Tip ve dönüşüm
- **Gevşek karşılaştırma:** `==` ile tip zorlaması (`"0" == false`), `parseInt` radix'siz.
- **Sayı taşması / kayan nokta:** para ve kota hesabında `float`; negatif miktar kabulü
  (`adet: -5` → bakiye artıyor).
- **JSON tip karışması:** beklenen `string`, gelen `{"$ne":null}` veya dizi. **Şema
  doğrulaması var mı, yoksa `typeof` bile yok mu?**

### 1.3 Eşzamanlılık ve durum
- **TOCTOU:** kontrol ile kullanım arasında durum değişebiliyor mu (bakiye kontrolü →
  düşme; dosya var mı → aç)?
- **Atomik olmayan sayaç:** kota/deneme sayacı oku-artır-yaz ile güncelleniyorsa yarış
  durumu; hız sınırı böyle atlatılır.
- **Paylaşılan değişebilir durum:** modül seviyesinde tutulan istek-bazlı veri
  (kullanıcı bağlamı) → istekler arası sızıntı.
- **İdempotans:** ödeme/oluşturma ucu iki kez çağrılırsa ne olur?

### 1.4 Sınır ve kaynak
- Sayfalama/limit üst sınırı yok → tek istekle tüm tabloyu çekme.
- Kullanıcı verisiyle beslenen döngü/özyineleme derinliği sınırsız.
- Dosya/tampon boyutu doğrulanmadan belleğe alınıyor.

### 1.5 Kripto ve rastgelelik hijyeni
- Token/parola sıfırlama/oturum kimliği için `Math.random()`, `rand()`, zaman damgası
  → **tahmin edilebilir**. `crypto.randomBytes` / `secrets` gerekir.
- Sabit IV, ECB modu, kendi yazılmış şifreleme, gizli anahtar olarak sabit dizge.
- **Sabit zamanlı karşılaştırma:** token/HMAC karşılaştırması `===` ile mi
  (zamanlama sızıntısı), `timingSafeEqual` mı?
- Hash: parola için hızlı hash (MD5/SHA) → KRİTİK.

### 1.6 Numaralandırma ve sızıntı
- Farklı hata mesajı: "kullanıcı yok" ↔ "parola yanlış" → kullanıcı numaralandırması.
- Farklı yanıt süresi: var olan kullanıcıda bcrypt koşuyor, olmayanda koşmuyor.
- Sıralı/tahmin edilebilir kimlik (auto-increment) + zayıf yetki = toplu veri çekme.

---

## 2. Bağımlılık ve tedarik zinciri

- **CVE taraması:** `npm audit` / `pip-audit` / `osv-scanner` — çıktıyı rapora **sayıyla**
  yaz (kritik/yüksek adedi). Yoksa `ÖLÇÜLMEDİ`. `pip-audit -r` hedefin bağımlılıklarını KURAR; yalnız `--no-deps --disable-pip` ile ve tam sabitli/hash'li dosyada, aksi halde `osv-scanner`.
- **Kilit dosyası:** `package-lock.json` / `poetry.lock` repoda mı; kurulum `ci`/`--frozen`
  ile mi (aksi hâlde sürüm sürüklenir)?
- **`postinstall` betikleri:** bağımlılıkların kurulumda kod çalıştırması.
- **Python başlangıç kancası (`.pth`, `sitecustomize.py`, `usercustomize.py`):** Python açılırken `site` modülü `site-packages` içindeki
  `*.pth` dosyalarında `import` ile başlayan her satırı çalıştırır: paket hiç `import` edilmeden, her yorumlayıcı açılışında (pip'in kendisi
  dahil). `sitecustomize.py` ve `usercustomize.py` de her açılışta yüklenir. Depoda, gömülü sanal ortamda, imaj katmanında ya da wheel/sdist
  içinde `.pth` dosyasında `import` ile başlayan satır ya da bu iki dosyadan biri = **bulgu adayı** (meşru paketler de kullanır: kaynağı
  `*.dist-info/RECORD`'dan, amacı satırın içeriğinden ayır; "zararsız" ya da "kötü" hükmünü ezberden verme). Şiddet: satırda `exec`/`eval`/`compile`/`base64`/`subprocess`/`socket`/`urllib`/`os.system`/`os.popen` ya da başka bir dosyadan okuyup çalıştıran kalıp → KRİTİK; `__import__`, 120 karakteri aşan tek satır ya da hiçbir `dist-info/RECORD`'da listelenmeyen `.pth` → YÜKSEK; başka bir `import` satırı → ORTA (satırın yaptığı iş ve kaynağı yazılır). **RECORD kaydı meşruiyet kanıtı DEĞİLDİR** (kötü amaçlı bir wheel kendi `.pth`'ini RECORD'a yazar); yalnız kaynağı söyler. Sabit dosya adı/IOC listesi TUTULMAZ: imza mekanizmadır. Tespit, hiçbir şey çalıştırmadan:

```bash
# Python start-up hooks: list file:line only and RUN NOTHING (a .pth line starting with "import" executes on every interpreter start)
grep -rnE --include='*.pth' --exclude-dir=.git '^[[:space:]]*import[[:space:]]' . 2>/dev/null
find . \( -name sitecustomize.py -o -name usercustomize.py \) -not -path '*/.git/*' -not -path '*/node_modules/*' -print 2>/dev/null
```

  **PoC (K2, çalıştırmadan):** `dosya:satır` + satırın ilk 120 karakteri + "yorumlayıcı açılışında çalışır" gerekçesi. **YASAK:**
  o `site-packages`'i kullanan `python`/`pip` başlatmak (kancayı TETİKLER), `python -m site`, paketi kurmak (SKILL.md §1 K2 kurulum yasağı) ya da `import` etmek. **Arşiv içi:** wheel/sdist ve imaj tarball'ındaki `.pth` dosyaları çıkarılmadan okunur (`unzip -l <whl>` ile üye adları, `unzip -p <whl> '*.pth'` ile satırlar; sdist için `tar -tzf`/`tar -xzOf`); araç yoksa arşiv içi ÖLÇÜLEMEDİ. Komutlardaki `2>/dev/null` okunamayan dizinleri gizler: çıktı boşsa "temiz" DEĞİL, okunamayan dizin/arşiv varsa "ÖLÇÜLEMEDİ (<sebep>)" yazılır.
- **Typosquat / sahiplik:** yeni eklenen paket adı popüler bir paketin yazım varyantı mı;
  bakım terk edilmiş mi (son yayın tarihi)?
- **Lisans:** kullanıcının kırmızı çizgisi — yeni bağımlılık = lisans + CVE kontrolü.

### 2.1 PHP projesi: çalışma zamanı sürümü ve paket denetimi (v2.8.0)

T2'de PHP imzası bulunduysa bu bölüm koşar. **Sabit CVE tablosu tutulmaz** (bayatlar): açık
eşleşmesi tarayıcı veri tabanından gelir; burada yalnız EOL dalı kuralı sabittir.

**Çalışma zamanı sürümü — kaynak sırası.** Bulunan her sürüm KAYNAĞIYLA rapora yazılır
(`8.3.30 — Dockerfile:1`); yorum satırı (`#`) kaynak sayılmaz:
1. Dockerfile / docker-compose imaj etiketi (`FROM php:8.3.30-fpm`, `image: php:…`; `ARG` ile
   verilmişse varsayılan değeri)
2. `.php-version`
3. `composer.json` → `config.platform.php` (bağımlılık çözümleme hedefidir, çalışan sürüm
   olmayabilir; öyle yazılır)
4. CI: `setup-php` / matris (`php-version:`) — matris test edilen sürümlerdir, canlıda çalışan
   olmayabilir; öyle yazılır
5. Buildpack/platform dosyası (`.platform.app.yaml` `type: php:…`, `app.yaml` `runtime: php…`,
   PHP işleyicili `.htaccess`)

- Çok aşamalı Dockerfile'da SON `FROM php:` aşaması çalışma zamanıdır; önceki aşamalar ayrıca yazılır.
- Kaynaklar çelişirse (ör. compose `php:7.4`, Dockerfile `php:8.3.30`) her sürüm kaynağıyla
  yazılır, çelişki belirtilir; EOL kuralı çalışma zamanı kaynaklarının en eskisine uygulanır.
- `composer.json` içindeki `"require": {"php": ">=8.1"}` bir **alt sınırdır, çalışan sürüm SAYILMAZ**.
- Etiket yama düzeyini vermiyorsa (`php:8.3-fpm`, `php:8-apache`, `latest`) rapora etiket +
  kaynak yazılır (dal belliyse dal), eksik düzey ÖLÇÜLMEDİ; bu durumda kaynak VAR olduğundan
  aşağıdaki sabit "depoda yok" satırı yazılmaz.
- Yalnız `composer.json` (ya da yalnız `*.php`) varsa ve sunucu giriş noktası, çatı ya da imaj yoksa
  proje kütüphane olabilir: satıra "kütüphane — çalışma zamanı tüketene ait" yazılır; sabit "depoda yok"
  satırı ve `ÖNCE ÖLÇ` gerekmez (varsa `config.platform.php` yine kaynağıyla yazılır).
- Sürüm depoda hiç yoksa (paylaşımlı hosting, dosya yedeği) rapora **şu sabit satır** yazılır
  ve "temiz" DENMEZ: "PHP çalışma zamanı sürümü depoda yok — ÖLÇÜLEMEDİ; sunucu/hosting panelinden kontrol et."
  Bu sonuç raporun ÖLÇÜLMEYENLER bölümüne ve JSON'da `kapsam` (`olculmedi`, `sebep`) satırına da
  yazılır; karar `ÖNCE ÖLÇ` olur. `ÖLÇÜLEMEDİ` ile `ÖLÇÜLMEDİ` aynı durumdur.

**WordPress çekirdek sürümü (T2'de `wp-config.php`/`wp-content/` imzası varsa).** Çekirdek sürümü `wp-includes/version.php` içindeki
`$wp_version = '…';` satırından okunur ve KAYNAĞIYLA (`wp-includes/version.php:<satır>`) yazılır; dosya depoda yoksa (yalnız tema/eklenti deposu)
**"WordPress çekirdek: YOK"** yazılır ve çekirdek sürümü ÖLÇÜLEMEDİ sayılır. Açık eşleşmesi (çekirdek yükseltme penceresi gibi sınıflar dahil) advisory'den ya da
tarayıcıdan gelir; yoksa **"ÖLÇÜLEMEDİ — WordPress sürüm eşlemesi tarayıcı/advisory ister"**; ezberden hüküm YASAK, sabit CVE tablosu tutulmaz. Rapor bloğunda
(`SKILL.md` ŞERİT B) bu bilgi İSTEĞE BAĞLI `WordPress çekirdek` satırıdır; mekanik kapı bu satırı DOĞRULAMAZ.

**EOL kuralı** (ölçüm 2026-10-22, php.net `supported-versions` ve `eol.php`; **yeniden doğrula**):
PHP ≤ 8.1 resmî güvenlik yaması almıyor → bulgu (dağıtımın/LTS sağlayıcısının backport'u
olabilir; ayrıca sorulur, varsayılmaz). PHP 8.2'nin güvenlik desteği 2026-12-31'de bitiyor →
uyarı; bu tarih geçtikten sonra 8.2 de bulgudur. Rapor eşlemesi: ≤ 8.1 bulgusu `confirmed`,
kanıt türü STATİK (`poc_girdi` = etiketin `dosya:satır`ı, `gozlenen` = sürüm), şiddet ORTA —
tarayıcı çıktısında bu sürüme düşen kritik/yüksek CVE varsa onun şiddeti; 8.2 uyarısı BILGI.

**Paket ve imaj taraması** (çıktı rapora **sayıyla**): `composer.lock` herhangi bir derinlikte
(`vendor/` hariç) varsa `composer audit` (composer yoksa ya da paket veri tabanına ulaşılamıyorsa
ÖLÇÜLMEDİ + sebep); `composer.json` var, `composer.lock` yoksa "composer.lock yok — composer audit
koşmaz, ÖLÇÜLMEDİ". İmaj taraması yalnız KAMUYA AÇIK taban imaj etiketi için (`php:…`):
`trivy image <etiket>` / `grype <etiket>` (araç kuruluysa; imaj çekmek ağ ister — araç ya da ağ
yoksa ÖLÇÜLMEDİ). Hedefin kendi/özel kayıt defterindeki imaj için "ÖLÇÜLMEDİ — yetki yok (§0.1)"
yazılır. Bulunan sürüme düşen CVE'ler ve düzeltildiği sürümler **tarayıcı çıktısından** yazılır;
tarayıcı yoksa "güncel yamalı sürümle karşılaştırma ÖLÇÜLMEDİ" yazılır.

**Rapor bloğu (v2.8.0).** PHP bulgusu serbest metin değil, `SKILL.md` ŞERİT B'deki SABİT ALANLI bloktur (`### PHP çalışma zamanı`). Mekanik kapı `php_kapisi.py` her alanı `php_olc` ölçümüyle birebir karşılaştırır: T2 PHP, sürüm+`dosya:satır` (gerçek kaynak; büyük/küçük harf dahil), yama düzeyi, EOL, composer audit (sayı ya da ölçülemedi+sebep ya da uygulanmaz), imaj taraması biçimi. Kapının DOĞRULAYAMADIĞI: (1) sayıların (composer N, tarayıcı N) gerçekliği; (2) `ÖLÇÜLEMEDİ (<sebep>)` / `UYGULANMAZ (<sebep>)` sebep metninin içeriği (yalnız ≥ 3 karakter); (3) serbest metnin tamamı — yalnız `PHP x.y … dosya:satır` kalıbı denetlenir (kaynaksız sürüm, "Dockerfile satır 2", `php` sözcüksüz satır, kısıt sözcüğü geçen satır kaçar; tarayıcı sözcüğü geçen satırda yalnız sürüm muaftır, `dosya:satır` gerçek olmalı; blok dışı alan-etiketli satırlar da bu kalıba girer ama alan DEĞERİ çelişkisi — ör. bölge dışı `EOL: DESTEKLENEN` — denetlenmez). Blok bölgesi: başlıktan ilk boş satıra kadar; bölgenin TÜM satırlarında "temiz/güvenli/risk yok" yasak; altındaki "Notlar:" alan sayılmaz; `T2 PHP` kanıtı hedefte var olan ve en az bir PHP imza dosyası içeren dosya/dizin listesi olmalı.

İsteğe bağlı mekanik denetim: `python -B <araclar-yolu>/php_kapisi.py --hedef <dizin> --rapor <rapor.md>` (`<araclar-yolu>`: `kanit-ve-rapor.md` §4.1).
Çıkış kodları: 0 PASS · 1 FAIL · 2 kullanım hatası · 3 ÖLÇÜLEMEDİ (rapor okunamadı; ya da PHP imzası yok ama `_calisma`/`venv`/`.venv`/`.svn` altında PHP imzası var ya da tarama 20000 dosyada kesildi: "PHP yok" DENMEZ, PASS sayılmaz). `node_modules`, `vendor`, `.git` ve `__pycache__` taranmaz (sınır). Kopya adlı `.htaccess` (`.htaccess.bak`, `.htaccess.old` gibi) yalnız ipucudur (`kopya_surumleri`): sürüm ve EOL hükmünü etkin kaynak verir; etkin kaynak yoksa sürüm ÖLÇÜLEMEDİ kalır. Taranmasını istemediğin dizini ADIYLA dışla: `--haric <ad>` (her derinlikte, tekrarlanabilir; yol değil ad); atlanan dizinler çıktıda `excluded: <ad>=<n>, …` satırında yazılır, sessiz değildir.

### 2.2 .NET projesi: çalışma zamanı ve paket denetimi (v2.16.0)

T2a'da `classic-aspnet`, `aspnet-core` ya da `mixed` ailesi bulunduysa bu bölüm koşar; `static-iis` ailesinde yalnız §2.2.1 betiği koşar (`compile-surface` ölçülür, hedef çatı ve paket denetimi uygulanmaz). **Sabit CVE/KB/derleme numarası ve sürüm tablosu tutulmaz** (bayatlar): açık eşleşmesi tarayıcı veri tabanından ya da üreticinin advisory'sinden gelir; burada yalnız ölçüm kuralları sabittir.

**Hedef çatı — kaynak sırası.** Bulunan her değer KAYNAĞIYLA (`dosya:satır`) rapora yazılır; yoruma alınmış satır (`<!-- -->`) kaynak sayılmaz:
1. `*.csproj` → `TargetFramework` / `TargetFrameworks` (SDK biçimi: `net48`, `net8.0`) ya da `TargetFrameworkVersion` (eski biçim: `v4.8`)
2. `web.config` → `httpRuntime` ve `compilation` öğelerinin `targetFramework` değeri (klasik ASP.NET; ikisi de yazılır, çelişirse çelişki belirtilir; `httpRuntime` yoksa ASP.NET `compilation` değerini onun yerine kullanır)
3. `packages.config` → paket satırlarındaki `targetFramework` (paket kurulurken yazılan PROJENİN hedef çatısıdır; sonradan değişmiş olabilir ve uygulamanın çalıştığı çatı olmayabilir; öyle yazılır)
4. Dockerfile `FROM mcr.microsoft.com/dotnet/…` etiketi (`framework/aspnet` klasik; `aspnet`/`sdk` Core)

`TargetFramework` satırı HEDEF çatıyı söyler; sunucuda çalışan çalışma zamanını söylemez. Depoda hiç yoksa (yalnız derlenmiş site kopyası) "hedef çatı depoda yok — ÖLÇÜLEMEDİ" yazılır ve "temiz" DENMEZ.

Yama düzeyi depodan ÖLÇÜLEMEDİ: sunucuda `System.Web.dll` sürümü ve yeniden başlatma sonrası yüklü sürüm okunur; `Get-HotFix` tek başına kanıt değildir. Kayıt defterindeki NDP `Release` değeri .NET Framework sürümünü verir, yama düzeyini vermez. Bu sonuç raporun ÖLÇÜLMEYENLER bölümüne ve JSON'da `kapsam` (`olculmedi`, `sebep`) satırına yazılır; "yamalı", "güvenli" ya da "temiz" ASLA yazılmaz. Bu ölçüm sunucuda yapılana kadar karar `ÖNCE ÖLÇ` olur (PHP bölümündeki kuralla aynı): rapor "yeterli" hükmüne varamaz.

**Paketler.** Paket adı + sürüm + KAYNAK (`dosya:satır`), `packages.config` (eski biçim), `packages.lock.json` (kilit dosyası) ve `*.csproj` içindeki `PackageReference` satırlarından çıkarılır. `PackageReference` sürümü aralık ya da değişkense (`1.*`, `$(...)`) çözülen sürüm ÖLÇÜLMEDİ; `packages.lock.json` yoksa "kilit dosyası yok — çözülen sürüm ÖLÇÜLMEDİ" yazılır (§2'deki kilit dosyası kuralı geçerlidir).

**NuGet açık taraması** YALNIZ indirme yapmadan koşarsa yapılır: `osv-scanner` kuruluysa kilit/paket dosyasını yerel okur, ağ yalnız açık veri tabanı sorgusu içindir; çıktı rapora SAYIYLA yazılır (kritik/yüksek adedi). Araç yoksa, dosya biçimini okuyamıyorsa ya da koşması indirme gerektiriyorsa **ÖLÇÜLMEDİ + sebep** yazılır (`dotnet list package --vulnerable` paket kaynağına bağlanır ve geri yükleme ister: kullanılmaz). `restore`, derleme, `publish`, `run` ve `msbuild` çağrıları hedefte ve her kopyasında YASAK (SKILL.md §1 K2 kurulum yasağı; tek istisna `references/aktif-denetim.md` §4 yerel kopya kipidir).

### 2.2.1 NemesIIS sınıfı ön koşul denetimi

Bu bölüm, örnek olarak NemesIIS adıyla anılan olayın temsil ettiği SINIFIN ön koşullarını klasik ASP.NET (`System.Web`) kaynak ağacında ölçer; olayı ya da bir yamanın uygulandığını DOĞRULAMAZ. **Sabit CVE/KB/derleme numarası ve etkilenen sürüm tablosu YOK:** sürüm kapsamı ve yama için üreticinin advisory'sine bakılır, rapora numara yazılmaz.

ASP.NET Core ve .NET 5+ bu sınıftan etkilenmez; klasik ASP.NET ile Core ayrımı ölçülmeden hüküm yazılmaz. Bu, uygulamanın çalışma zamanı içindir: aynı IIS sunucusunda klasik bir bileşen yüklüyse sunucu etkilenebilir; bu yüzden `NOT_APPLICABLE` "uygulama bu sınıfın dışında" demektir, "sunucu sınıfın dışında" DEMEK DEĞİLDİR (sunucu düzeyi `server-level` satırında ÖLÇÜLEMEDİ kalır). Girdi `ROOT` ile `FAMILY`'dir (`FAMILY` = `dotnet-triyaj.sh`'ın `family:` satırı, T2a): §2.2.1 betiği dört ailenin hepsinde koşar: `aspnet-core` ise altı denetim `NOT_APPLICABLE` yazar (Core için `OPEN`/`REDUCED`/`FOUND`/`NONE` satırı yazılamaz) ve `server-level` ÖLÇÜLEMEDİ kalır, `static-iis` ise yalnız `compile-surface` ölçülür, `classic-aspnet` ise yedisi de ölçülür; `mixed` ise betik proje klasörü başına, klasörün kendi `family:` değeriyle koşar (`mixed` ya da `NOT_MEASURED` değeriyle koşarsa yedisi de ÖLÇÜLEMEDİ yazar).

Betik (salt-okuma; yalnız `yol:satır` basar, dosya gövdesini ve `machineKey`/bağlantı dizesi değerini BASMAZ; `ROOT` ve `FAMILY` aynı Bash çağrısında verilir):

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

Her satır `<kimlik>: <HÜKÜM> <ayrıntı>`; Türkçe raporda `FOUND` / `NONE` / `OPEN` / `REDUCED` / `NOT_APPLICABLE` / `NOT_MEASURED` etiketleri `BULUNDU` / `YOK` / `AÇIK` / `AZALTILMIŞ` / `UYGULANMAZ` / `ÖLÇÜLEMEDİ — sebep` olur. `FOUND`, `OPEN` ve `REDUCED` satırı `yol:satır` taşır (yokluk kanıtında yalnız dosya yolu). Okunamayan dosya ya da dizin varsa yokluk hükmü (`NONE`) yerine `NOT_MEASURED` yazılır (sebepte sayı); UTF-16 (BOM'lu) `web.config` çözülerek okunur, XML yorumları yok sayılır, tek satıra sıkıştırılmış iki öğe ayrı ayrı okunur; `dotnet-triyaj.sh` ile aynı okuma sınırları geçerlidir (T2a: sembolik bağ izlenmez, `-` ile başlayan ad, BOM'suz UTF-16); `Web.Release.config` ve `Web.Debug.config` dönüşümleri OKUNMAZ: yayın dönüşümü `httpRuntime`'ı ya da anahtarı değiştirebilir, hüküm kaynak `web.config` içindir (dönüşüm ölçülmedi). Kimlikler:
- `target-framework` — `httpRuntime` ve `compilation` `targetFramework` değerleri ve konumları, ikisi de `yol:satır` ile (birden çok `web.config` varsa her türün EN DÜŞÜK değeri kazanır); ikisi de yoksa NONE; okunamayan `web.config` varsa en düşük değer kanıtlanamaz: `FOUND` yerine ÖLÇÜLEMEDİ
- `legacy-path-handling` — **OPEN** (eski yol işleme AÇIK): `httpRuntime` `targetFramework` (yoksa ASP.NET'in yerine kullandığı `compilation` değeri; satır "compilation" yazar) `4.6.2`'nin altında, ya da `UseLegacyPathHandling=true`; **REDUCED** (risk AZALIR, kalkmaz): `4.6.2` ya da üstü ya da anahtar `false`. İkisi de yoksa değer `4.6.2` altı sayılır ve satır sürüm satırı taşımaz: `OPEN` ama `needs_validation` (aşağıda); sayı olmayan değer ya da başka satıra bölünmüş anahtar değeri ÖLÇÜLEMEDİ yazar; `targetFramework` özniteliği var ama düz sürüm numarası değilse (`$(Tf)`, boş değer, başında boşluk, `=` etrafında sekme) `NONE`/`REDUCED` yazılmaz, ÖLÇÜLEMEDİ yazılır; okunamayan bir `web.config` varsa `REDUCED` da ÖLÇÜLEMEDİ olur (okunmayan dosya daha düşük bir değer ya da `true` anahtarı taşıyabilir), yalnız `OPEN` kalır. "Kapalı", "yamalı" ya da "güvenli" hiçbir durumda yazılmaz
- `legacy-switch` — `Switch.System.IO.UseLegacyPathHandling` anahtarının (`appSettings` ya da `AppContextSwitchOverrides`) değeri ve konumu; `value` özniteliği `key`'den ÖNCE yazılmışsa değer okunamaz (`NOT_MEASURED`, elle oku) ve anahtar adı başka bir değerin metninde geçiyorsa değer yanlış okunabilir (elle doğrula)
- `compile-surface` — çalışma zamanında derlenen yüzey: `*.aspx`, `*.ascx`, `*.ashx`, `*.asmx`, `*.master`, `*.svc`, `*.cshtml`, `*.vbhtml`, `Global.asax` ve `App_Code/` dosya sayısı ile ilki
- `precompiled` — `PrecompiledApp.config` var mı: `PrecompiledApp.config` varlığı sunucuyu temize ÇIKARMAZ
- `cookieless-session` — `sessionState` `cookieless` açıksa (`true`, `UseUri`, `AutoDetect`, `UseDeviceProfile`) oturum kimliği URL yol bölümünde taşınır. `FOUND` bir YAPILANDIRMA bulgusudur (yol bölümünün sunucuda işlenip işlenmediği ÖLÇÜLEMEDİ); `NONE` yalnız "okunan `web.config` dosyalarında açık değil" demektir, "ön koşul yok" DEMEK DEĞİLDİR (kalıtılan ya da sunucu düzeyi ayar ölçülmedi). Yol bölümünün günlükteki izi IIS olay izi kipinde (`references/aktif-denetim.md` §4c) ayrı ölçülür
- `server-level` — HER ZAMAN ÖLÇÜLEMEDİ: yama düzeyi ve yeniden başlatma durumu sunucuda okunur, depoda değil

Uygulama C#/ön-derlemeli olsa da sunucunun varsayılan sitesi üzerinden etkilenme mümkündür: sunucu düzeyi ÖLÇÜLEMEDİ. Bu yüzden `precompiled` FOUND ya da `compile-surface` NONE olsa bile sunucu temize çıkarılmaz; üreticinin advisory'sindeki yama ve yapılandırma koşulları sunucunun kendisinde kontrol edilir.

Bir .NET güncellemesi ile Windows toplu güncellemesi ayrıdır: biri ötekini kapsamaz. Hangi güncellemenin hangi bileşeni yamaladığı üreticinin advisory'sinden okunur.

`machineKey` sızmış olabilir: yamadan sonra da yenile. Depoda ya da yedekte `machineKey` bulunursa yalnız `yol:satır` yazılır; `validationKey` ve `decryptionKey` değerleri rapora, çıktıya ya da bulgu gövdesine BASILMAZ.

Bu sınıfta PoC ön koşul kanıtıdır (`dosya:satır` + sürüm satırı); istismar dizgisi yazılmaz. Hiçbir denetim canlı hedefe istek göndermez. Bu sınıfta uzun yol ya da Unicode kodlu yol denemesi HİÇBİR yerde yapılmaz: canlıda YASAK, yerel kopyada da; yerel kopyada yalnız `references/aktif-denetim.md` §4'te tanımlı ASP.NET yerel yoklamaları (GET) yapılır ve yalnız `yerel.sh` ile.

**Rapor eşlemesi.** `OPEN` satırı "ön koşul MEVCUT" iddiasıyla bulgudur (`confirmed`; kanıt türü STATİK: `poc_girdi` = `dosya:satır`, `gozlenen` = sürüm satırı); "etkilenir" ya da "sömürülebilir" denmez ve şiddet ORTA'yı aşmaz. İSTİSNA: `legacy-path-handling` satırı sürüm satırı taşımıyorsa (`httpRuntime` ve `compilation` `targetFramework` ikisi de yok; satırda "needs validation" yazar) bulgu `needs_validation` olur, `confirmed` DEĞİL (`poc_girdi` yalnız `dosya`, `gozlenen` boş). `REDUCED` bulgu değildir: `Sertleştirme notları (bulgu değil)` bölümüne "risk azalır, kalkmaz" diye yazılır. `NOT_APPLICABLE` satırları raporda tek satırla (`UYGULANMAZ`) yazılır, madde madde listelenmez; `NOT_MEASURED` satırları ile `server-level` raporun ÖLÇÜLMEYENLER bölümüne girer. JSON `kapsam` yüzey başına TEK satırdır (`araclar/bulgu_kapisi.py` yinelenen yüzeyi reddeder): yüzeyde herhangi bir `NOT_MEASURED` ya da `server-level` varsa tek `olculmedi` satırı yazılır ve `sebep` `NOT_APPLICABLE` sayısını da söyler (örnek: `server-level NOT_MEASURED; 6 NOT_APPLICABLE`); `mimari-yok` yalnız yüzeydeki HER denetim `NOT_APPLICABLE` iken yazılır, kimlik düzeyindeki `NOT_APPLICABLE` kapsam satırına değil yalnız rapor satırına gider. `aspnet-core` için §2.2.1 her koşuda altı `NOT_APPLICABLE` ve `server-level` `NOT_MEASURED` yazdığından yüzey `olculmedi` olur. `server-level` ÖLÇÜLEMEDİ iken karar `ÖNCE ÖLÇ` olur (PHP bölümündeki kuralla aynı); sunucuda `System.Web.dll` sürümü ve yeniden başlatma sonrası yüklü sürüm ölçülünce karar güncellenir.

---

## 3. Sırrın YANLIŞ KATMANDA kullanımı

Sırrın `.env`'de olması yetmez; **nereden okunduğu** da denetlenir.

| Hata | Nasıl aranır | Neden kritik |
|---|---|---|
| Sunucu anahtarı istemciye paketleniyor | derlenmiş bundle/APK içinde anahtar deseni ara; `NEXT_PUBLIC_`, `VITE_`, `REACT_APP_` öneki taşıyan gizli anahtar | Tarayıcıya inen her şey herkese açıktır |
| Admin/service-role anahtarı tarayıcıdan çağrılıyor | Supabase `service_role`, Firebase admin SDK, Stripe `sk_live` istemci kodunda | Tam yetkiyle veri tabanına doğrudan erişim |
| Sır log'a düşüyor | `console.log(config)`, `set -x`, hata gövdesinde tam istek | Log'lar üçüncü tarafa gider |
| Sır URL'de | query string'de token → tarayıcı geçmişi, referer, sunucu log'u | Sızıntı yolları çok |
| Sır istemci depolamasında | `localStorage`'da uzun ömürlü token | XSS ile tek satırda çalınır |
| Test/örnek dosyada gerçek değer | `.env.example`, fixture, seed, README | Repo herkese açıksa bitti |

**Ölçüm:** yalnız HEAD'i değil **git geçmişinin tamamını** tara
(`git log -p -S "<desen>" --all`). HEAD'den silinmiş sır hâlâ geçmiştedir ve
**iptal edilmedikçe geçerlidir** — bulguya "anahtarı döndür" yamasını yaz.

---

## 4. Neyi BURAYA YAZMA (devir)

| Gözlem | Nereye |
|---|---|
| Yavaş sorgu, N+1, gereksiz render | `engineering:code-review` |
| İsimlendirme, ölü kod, test kapsamı | `engineering:code-review` |
| Mimari tercih (Kafka mı SQS mi) | `engineering:architecture` |
| Sürüm/artefakt spec uyumu (izin, SDK, imza) | ilgili build QA skill'i |
| Ürün/tasarım mantığı (pedagoji, ceza, ton) | ilgili tasarım red-team'i |

Sınırdaki durum: bir performans hatası **saldırgan tarafından tetiklenebiliyorsa**
(ReDoS, sınırsız sayfalama, sıkıştırma bombası) burada kalır — o zaman güvenliktir.

---

## 5. MEKANİK TARAMA KATI (envanteri genişletir, karar VERMEZ)

gedik'in elle taint-tracing'i çekirdektir; mekanik kat onu **genişletir**, yerine geçmez. Araçlar:
- **SAST:** `semgrep --config auto` · CodeQL (dil destekliyorsa) · `bandit` (Py) ·
  `gosec` (Go) · `brakeman` (Rails) · `eslint-plugin-security` (JS)
- **Sır:** `gitleaks` · `trufflehog` (gedik'in git-geçmişi taramasını mekanikleştirir)
- **Bağımlılık/konteyner:** `osv-scanner` · `grype` · `trivy` · `retire.js`
- **IaC:** `checkov` · `tfsec` · `trivy config`

> **K2 hâlâ geçerli:** her mekanik bulgu gedik'in PoC/köken-izleme süzgecinden geçer.
> "semgrep dedi" **tek başına bulgu değildir**; yanlış-pozitif elenir, gerçek olan
> PoC'yle kanıtlanır. Mekanik kat **sayıyla** raporlanır (kritik/yüksek adedi), yoksa
> ÖLÇÜLMEDİ.
