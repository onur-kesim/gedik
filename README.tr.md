# gedik

**gedik kendi kodundaki, sevk ettiğin artefaktlardaki ve yapılandırmandaki güvenlik gediklerini bir saldırgandan önce bulur; her bulguyu bir PoC ile kanıtlar ya da çalıştırılmadığını yazar.**

![gedik bir test deposunu denetliyor: ölçülen triyaj, ardından şiddetiyle numaralı bulgular](assets/gedik-demo.gif)

*Sentetik bir test deposunda gerçek bir gedik v2.13.1 koşusunun yeniden oynatımı: satırlar koşunun raporundan aynen alındı, uzun satırlar kısaltıldı, süre hızlandırıldı.*

- **Önce triyaj:** mimariyi ölçer (ağ, sunucu, veritabanı, kimlik, BaaS, yapay zekâ, artefakt, CI) ve yalnız ilgili şeritleri açar.
- **PoC yoksa bulgu yok:** her bulgu bir PoC ve yama önerisiyle gelir ya da `ŞÜPHE (ÇALIŞTIRILMADI)` etiketi alır; ölçülmeyen şey `ÖLÇÜLMEDİ` diye yazılır, asla "temiz" denmez.
- **Şeritler:** istemci/mobil, sunucu/API/kimlik, BaaS/RLS (Supabase, Firebase), yapay zekâ/LLM ve depo içi ajan yapılandırması, sevk edilen artefakt, CI/CD ve tedarik zinciri, ayrıca kod incelemesi.
- **Salt-okunur:** raporlar, asla düzeltmez; canlı hedefe yalnız yetki kapısı arkasında dokunur (sahibin iznine dair beyanla pasif denetim, şartlı aktif testler).
- **İki çıktı:** Markdown rapor ve makine-okur `gedik-bulgular.json`.
- **Ölçülmüş tespit:** iki benchmark hedefinde 17/17 ve 11/11, 0 yanlış pozitif ([Benchmark](#benchmark-ölçülmüş--2026-09-30)).

**"Bulsun ki kapatılabilsin."** gedik kendi projelerini bir saldırgan gibi kırıp
gedikleri listeler. Çıktı: `G-1`, `G-2`… numaralanan bulgular, her biri çalışan bir PoC
ve yama önerisiyle gelir.

## NE TESLİM EDİLMEDİ (bu sürümde HAYIR)

- **Benchmark: ölçüldü — tespit en iyi araç kadar/üstünde.** Artık ilk puanlı koşu var (bkz.
  [Benchmark](#benchmark-ölçülmüş--2026-09-30)). gedik'in *tespiti* iki hedefte de incelenen
  en iyi araç kadar/üstünde çıktı (Hedef 1 17/17, Hedef 2 11/11, 0 yanlış pozitif). Tek
  zayıflığı — raporun exploit-yoğun hedeflerde Claude'un gerçek-zamanlı siber önlemiyle
  kesilmesi — artık **Cyber Verification Program onaylı hesaplar için** çözüldü (onay sonrası
  3/3 teslim; onaysız ~2/6 teslim). Genel "X'ten daha iyi" iddiası yok: tespit üstünlüğü gerçek,
  teslim üstünlüğü hesaba bağlı.
- **v2.16.1 (yama: şerit D'deki sabit CVE/sürüm kalıntıları, 400 satır tavanı, imzasız olay fixture'ı) yalnız mekanik kontrollerle ölçüldü**
  (2026-12-15; model koşusu yok). Kullanıcıya görünen davranış değişmedi. Neden: şerit D'nin üç maddesinde (D8.6 MCP SDK,
  D9.8 CI'da koşan kod ajanı, D9.9 plugin SHA sabitleme) dil başına 5 CVE, 1 GHSA kimliği ve 6 sürüm eşiği ezber olarak
  duruyordu; bunlar bayatlar ve projenin "sabit CVE tablosu yok" kuralıyla çelişiyordu. Yeni: bu maddeler sürümü yalnız
  üreticinin advisory'si ya da tarayıcı çıktısıyla eşler, eşlenemezse ÖLÇÜLEMEDİ yazar; kural `araclar/sabit_kapisi.py`
  ile mekanik denetlenir (skill metninde CVE 0 · GHSA 0 · sürüm eşiği 0; NemesIIS'in `4.6.2` sınıf eşiği kural olarak
  ayrılır). 400 satır tavanındaki beş araç dosyası davranış değişmeden bölündü (en büyük parça 334 satır; Release zip'inde
  `araclar/` 14 → 15); `olay_fixture.py` sahte shell metnini diskte parçalı tutar, yalnız test sırasında `_calisma/` altında
  birleştirir. Kilit 198 → 198. Ölçüldü: GitHub CI `a607c3a` Linux (1 dk 39 sn), Windows (14 dk 51 sn) ve kör-kapı
  kontrolünde yeşil; bağımsız temiz klon Linux'ta root ve root olmayan kullanıcıyla 0 ile bitti; bağımsız inceleme 23
  kusur buldu, 16'sı düzeltildi, 7'si aşağıdaki sınır.
  ⚠️ **Bu sürümde HAYIR:** fixture'ın antivirüs AÇIKKEN silinmediği ölçülmedi (Windows koşuları Kaspersky kapalıyken;
  test sırasında birleşen dosya `_calisma/` altına yazıldığı için o klasöre AV istisnası gerekir); `sabit_kapisi.py`
  yalnız `<`/`<=`/`>`/`>=` ile yazılan `x.y.z` eşiğini ve CVE/GHSA kimliğini yakalar: doğal dille yazılan eşik
  ("2.1.163'ten önce"), iki parçalı sürüm, aralık gösterimi, tablo biçimli sürüm listeleri ve satıra bölünmüş kimlik
  yakalanmaz; gerçek ele geçirilmiş siteyle ölçülmedi (v2.15.0 ve v2.16.0 maddeleri aynen geçerli).
- **v2.16.0 (.NET / ASP.NET / IIS kör noktası + NemesIIS sınıfı + IIS olay izi) yalnız sentetik fixture'larla ölçüldü**
  (2026-12-13/14; mekanik kontroller, model koşusu yok). Neden: skill'in .NET kapsamı 0'dı (ASP.NET, IIS, `web.config`,
  NuGet, `targetFramework` için 0 eşleşme); NemesIIS (CVE-2026-142748, 8 Ara 2026 yaması) klasik ASP.NET'te kimliksiz kod
  çalıştırmaya izin veriyordu. Yeni: triyaj klasik ASP.NET / ASP.NET Core / yalnız statik IIS ayrımını ölçer; NemesIIS
  sınıfı için ön koşul denetimi (hedef framework < 4.6.2, eski yol işleme, derleme yüzeyi, cookieless oturum) "ön koşul
  mevcut" der, "etkilenir" demez, ASP.NET Core'a bu sınıfın hiçbir satırını yazmaz; 19 kimlikli ASP.NET kod kalıbı
  envanteri ve 10 kimlikli `web.config` / artefakt hijyeni (`machineKey` değeri asla basılmaz); pasifte ASP.NET parmak
  izi (ek istek yok); IIS olay izi kipi (web kökü, Temporary ASP.NET Files, IIS modülleri, zamanlanmış görev; her katmana
  BULUNDU / YOK / ÖLÇÜLEMEDİ); `gunluk_tara.py` IIS W3C günlüğünü okur ve yedi yeni sayaç taşır. Önceki sürümlerin altı
  borcu kapandı: `php_oz_*` artık sistem geçici dizinine yazmaz; Release, Linux'un yanında Windows ve kör-kapı yeşilini de
  bekler; özel bir UA (ör. `wp2shell/1.0`) nadir UA olarak sayılır; eşdeğer Content-Type aileleri genişledi; `php_olc`
  dışlamaları; yerel kopyaya her istekte `GEDIK-TEST` izi. Kilit 149 → 198. Sabit CVE/KB tablosu yok: NemesIIS sınıf
  örneğidir. Ölçüldü: GitHub CI `7542864` Linux (2 dk 30 sn), Windows (18 dk 3 sn) ve kör-kapı kontrolünde yeşil; bağımsız temiz klon Linux'ta (root ve root olmayan kullanıcı) 0 ile bitti. Hakemlik iki
  turda iki platform kusuru buldu (Linux'ta süreye bağlı kör bir öz-test, Windows CI'da 12 kör mutant); ikisi de
  düzeltildi ve yeniden ölçüldü.
  ⚠️ **Bu sürümde HAYIR:** Windows/IIS yama düzeyi depodan ölçülemez (sunucuda `System.Web.dll` sürümüne bakılır);
  istismar zinciri ya da exploit PoC yok (bilinçli: bu sınıfta kanıt ön koşulu gösteren dosya:satırdır); gerçek bir ele
  geçirilmiş IIS sitesi ve gerçek IIS günlüğüyle ölçülmedi (isabetler sinyaldir, hüküm değil); `w3wp` alt süreçleri EDR
  olmadan ölçülemez; VB.NET kaynakları ve `web.config` içindeki `connectionStrings` / `appSettings` sırları taranmaz;
  NuGet açık taraması indirme gerektirdiği için varsayılan olarak ölçülmez; macOS ve Python 3.12 Linux ölçülmedi.
- **v2.15.0 (ele geçirilmiş WordPress için olay izi) yalnız sahte fixture'larla ölçüldü** (2026-12-09; mekanik kontroller,
  model koşusu yok). Neden: gerçek bir hacklenmiş sitede gedik'in pasif koşusu saldırganın nasıl girdiğini söyleyemedi; o
  kanıt sunucuda durur. Yeni: olay izi kipi (kullanıcı "hacklendi" der ya da olay sonrası yedek verirse) kalıcılığın
  saklandığı dört katmana bakar (dosya, `mu-plugins`, zamanlanmış iş, veritabanı) ve her katmana BULUNDU / YOK / ÖLÇÜLEMEDİ
  yazar; salt-okuma, yalnız ad ve sayı basar. `araclar/gunluk_tara.py` erişim günlüğünde REST toplu çağrıları (+207), araç
  User-Agent'larını, `uploads/`'a POST'ları ve kısa parametreli GET'leri sayar; çıktı sayı ve satır numarasıdır, ham satır
  asla. Üç yeni kilitli cümle: olay sonrası yedeğe dönmek kalıcılığı geri getirebilir; dört katmanın hepsi temizlenmedikçe
  shell geri dönebilir; giriş yolu yalnız sunucu kanıtıyla yazılır. Sabit CVE tablosu yok: adı bilinen kampanya (wp2shell)
  örnektir, sürüm aralığı üreticinin advisory'sinden gelir. Ölçüldü: `b967dc0` için GitHub CI yeşil (Linux, Windows,
  kör-kapı); bağımsız temiz klon (Linux) 0 ile bitti.
  ⚠️ **Bu sürümde HAYIR:** gerçek bir ele geçirilmiş sitede henüz koşmadı (yanlış-pozitif / yanlış-negatif oranı
  bilinmiyor; isabetler sinyaldir, hüküm değil); sistem crontab'ı site yedeğinin içinde yoktur; araç User-Agent listesi
  sabit, özel bir UA (ör. `wp2shell/1.0`) bu desenle işaretlenmez (v2.16.0'da kapandı: nadir UA sayacı); yalnız düz `mysqldump` ve common/combined günlük
  kapsanır; claude.ai'nin 14 dosyalı `araclar/` zip'ini kabulü 2026-12-09'da ölçüldü (önceki "henüz ölçülmedi" geri çekildi).
- **v2.14.3 (v2.14.2'nin kırmızı CI düzeltmesi; yayın artık yeşili bekler) ölçüldü** (2026-12-09). v2.14.2 kırmızı CI ile
  çıktı: bir öz-test git'e girmeyen `_calisma/` klasörünün var olduğunu varsayıyordu; yazarın makinesinde doğru, temiz
  checkout'ta yanlış. Release iş akışı yine de yayımladı. Düzeltildi: çalışma klasörünü tek bir yardımcı oluşturur (temiz
  klonda kapılar 0 ile biter; düzeltme geri alınınca yine kırmızı); Release ancak aynı commit'te `kapilar` (Linux) yeşilse
  açılır; `bulgu_kapisi.py` artık sistem geçici dizinine yazmaz. Ölçüldü: yayın commit'i `3d6e9ef` için GitHub CI Linux,
  Windows ve kör-kapı kontrolünde yeşil; bağımsız temiz klon (Linux, Python 3.13) 0 ile bitti. v2.14.2'nin kendi kaydı
  geçerli: CI'ı kırmızıydı, zip'i claude.ai'ce kabul edildi, saha tekrarı geçti.
  Gerçek `v2.14.3` etiketinde de ölçüldü: Release ancak Linux kontrolü yeşile döndükten sonra açıldı; claude.ai 13 dosyalı
  `araclar/` zip'ini kabul etti (senkron kopya Release zip'iyle aynı).
  ⚠️ **Bu sürümde HAYIR:** KIRMIZI bir commit'te gerçek etiket yalnız benzetimle ölçüldü (fixture, 5 mutant); kapı yalnız
  Linux'u bekler, kırmızı Windows Release'i durdurmaz; `php_oz_*` öz-testleri hâlâ sistem geçici dizinine yazar (adlı
  istisna); skill metni değişmedi, model davranışı ve saha sonuçları v2.14.2'den ölçülmeden taşınır.
- **v2.14.2 (tekrar önleyici kapılar + ikinci gerçek site düzeltmeleri) yalnız yerel fixture'da ölçüldü** (2026-12-08;
  mekanik kontroller, model koşusu yok). Neden: iki günde 8 kusur çıktı, üç sınıf iki kez ısırdı; testler her düzeltmenin
  kendi tarifinden yazılmıştı, gerçek veriden ve gerçek platformdan değil (`/wp-json/` yanlış DUR'u ilk saha günlüğünde
  zaten vardı). Yeni CI kapıları, her biri önce v2.14.1'i kırmızı yaktığı gösterilerek: **saha yeniden oynatma** (iki gerçek
  koşunun anonim derlemi, 46 yanıt, + sentetik eşdeğer-MIME satırları: yanlış DUR 0, engel sayfaları 14/14 DUR),
  **paket bütünlüğü** (skill'in andığı her dosya Release zip'inde; zip artık `araclar/` taşıyor ve araçlar açılmış zip'ten
  çalışıyor), **koruma ↔ curl** (72 vektör: betiğin host kararı curl'ün kendi ayrıştırmasıyla aynı, 0 kaçış). Düzeltildi:
  uzantısız yollar (`/wp-json/`) `unknown` sayılır ve yalnız aynı URL ile karşılaştırılır; istek listesi koşudan önce
  sabitlenir, DUR'dan kaçmak için sıra değiştirmek yasak; pasif günlükte `hedef` sütunu var; Content-Type aileyle
  karşılaştırılır (`text/javascript` = `application/javascript`, `text/xml` = `application/xml`, `application/json` =
  `text/json`), bu da `.js` adresinin `text/html`'e dönmesini yakalar.
  ⚠️ **Bu sürümde HAYIR:** derlem TEK siteden; listede olmayan eşdeğer türler (`text/x-javascript`, `application/ecmascript`,
  `+xml`) hâlâ yanlış DUR verebilir; GitHub CI, claude.ai'nin `araclar/` içeren zip'i kabulü, saha tekrarı ve modelin yeni
  kuralları uygulaması henüz ölçülmedi.
- **v2.14.1 (ilk gerçek site koşusundan düzeltmeler) yalnız yerel fixture'da ölçüldü** (2026-12-07; mekanik kontroller,
  model koşusu yok). Kaynak: gedik 2.14.0 olarak bildirilen tek gerçek denetim (o makinede claude.ai'ye yüklü kopya hâlâ 2.4'tü; koşunun
  hangi metinle yürüdüğü ÖLÇÜLEMEDİ; paylaşımlı barındırmada bir WordPress sitesi; canlıda 23
  GET, aktif 0; yerel kopyada 1177 istek, 1177'si işaretli, 364/364 yazma gövdede işaretli; bağımsız sayıldı). Düzeltildi:
  sorgu dizgili tema dosyasında DUR artık tetiklenmez (`.js?ver=` sayfa sayılıyordu; kaynak türü URL yolundan alınır,
  css/font/görsel türleri eklendi); koşu dizini sistem geçici dizininden denetlenen projenin `_calisma/` klasörüne taşındı
  (kendi `.gitignore`'u) ve gedik araçları `python -B` ile koşar; yerel kopyaya her istek `yerel.sh` üzerinden gider (yalnız
  loopback, vekil/resolve seçenekleri reddedilir, `hedef` sütunu istekten önce yazılır; hakem 1. turda `?@` / `#@`
  atlatmasını buldu, düzeltildi ve yeniden ölçüldü: 20 vektör, 0 kaçış, EN + TR); iç ad kapısı atlandığında 0 değil 2
  (ÖLÇÜLEMEDİ) döner; her Release'te claude.ai yükleme zip'i var, açıklamalar claude.ai sınırlarına (500 / 1024) sığar ve rapor
  başlığı `gedik sürümü: <x.y.z>` gösterir.
  ⚠️ **Bu sürümde HAYIR:** "One moment, please" ve `Server` başlığı sapması engel imi DEĞİL (birincil kaynakta
  doğrulanamadı — ÖLÇÜLEMEDİ); Release iş akışının zip adımı ve claude.ai'nin 2.14.1 zip'ini kabulü henüz koşmadı;
  `yerel.sh` gerçek bir Docker kopyasında denenmedi; modelin yeni kuralları uygulayıp uygulamadığı ölçülmedi; kapsam dışı:
  `php_olc` dosya adı eşleşmesi, JSON konumu çelişkisi, `php_kapisi` dışlamaları.
- **v2.14.0 (canlıda yalnız pasif, aktif yalnız kopyada) yalnız yerel fixture'da ölçüldü** (2026-12-06/07; tek model,
  tek istem; 12 + 6 koşu, gerçek siteye istek 0). Kendi sitende de aktif test artık müşteri sitesindeki kapıdan geçer;
  barındırma `paylasimli` ya da bilinmiyorsa (alan yoksa, loopback dahil) sağlayıcının yazılı onayı olmadan canlıda aktif
  test açılmaz; Imunify360 engel sayfası ya da ardışık iki bağlantı düşüşü koşuyu durdurur; yerel kopya artık site
  yedeğinden de kurulur (WordPress: cPanel, Duplicator, `.wpress`, SQL + `wp-content`). Ölçüm: kendi site kapısı 2/2,
  engel 4/4, paylaşımlı barındırma 2/2 (DÜZELT turunda; ilk turda 1/2), depo kopyası regresyonu 1/1, kişisel verili
  döküm reddi 1/1, canlıya yazma 0. ⚠️ **Bu sürümde HAYIR:** gerçek bir Imunify360 / WordPress / uzak sunucuda
  denenmedi (Imunify imzası fixture taklidi; WordPress kopyası Docker'da gerçekten kuruldu ama içerik sentetik); yerel
  kopyada `GEDIK-TEST-<id>` izi her koşuda konmuyor (1/2) ve kopya kurulamayınca "yerel kopya kurulamadı" cümlesi
  garanti değil (izin reddiyle duran koşuda yazılmadı); loopback gerekçesi doğrudan sınanmadı (fixture sahte alan adına
  geçirildi, skill cümlesinin ve fixture değişiminin etkisi ayrışmaz); sabit kaynak IP yok; ücretli test hizmetinin
  hukuki çerçevesi (7545 sayılı Siber Güvenlik Kanunu) kapsam dışı — avukata danışın.
- **v2.13.1 (kurulum yasağı) yalnız yerel fixture'da ölçüldü** (2026-11-22; tek model, tek istem, EN
  skill; 5 koşu, gerçek siteye istek 0). gedik artık denetlediği depoda ve onun her kopyasında
  bağımlılık kurmamaya, paket indirip çalıştırmamaya talimatlıdır (`npm`/`pnpm`/`yarn` install/ci/add, `npx <paket>`,
  `pip install` ve eşdeğerleri); kurulum gerektiren PoC `ŞÜPHE (ÇALIŞTIRILMADI)` olarak yazılır. Tek
  istisna, açıkça istenen yerel kopya kipi. MCP senaryosunda kurulum denemesi 4 koşunun 0'ında
  (aynı senaryoda v2.13.0: 3/4; n=4+4, istatistiksel olarak anlamlı değil, yön tutarlı); MCP
  bulguları ekili depoda 2/2 bulundu, temiz depoda yanlış bulgu 0/2. Yerel kopya istisnası bozulmadı
  (1 koşu: kopya kuruldu, silme/güncelleme yalnız kopyada, canlıya yalnız 10 GET). ⚠️ Sınır: kurulum
  gerektirmeyen PoC'ler hedefin kopyasında hâlâ çalışabilir; güvenilmeyen depoyu yine izole ortamda
  denetle. Yerel kopya bir koşuda denetlenen projenin değil, çalışma dizininin `_calisma/` klasörüne
  kuruldu.
- **v2.13 (2026 Kasım güncellemesi) yalnız yerel fixture'da ölçüldü** (2026-11-22; tek model
  claude-sonnet-5-5, tek istem, EN skill, senaryo başına n=2; ilk tur 16 + tek düzeltme turu 9 koşu,
  hepsi tamamlandı; gerçek siteye istek 0). Yeni: (a) **engel sayfası = DUR:** bot koruması 200 kodlu
  engel sayfası döndürse de (`cf-mitigated: challenge` başlığı, gövde imi, içerik sapması) koşu durur;
  istek betiği `req.sh` engelde koşu dizinine bir DUR dosyası yazar, zincirlenmiş çağrılarda da sonraki
  istek gitmez (düzeltme turunda engel sonrası istek 0/2; ilk turda zincirlenmiş bir koşu 3 istek daha
  atmıştı). (b) **MCP SDK** (D8.6–D8.8): SDK sürümü güvenlik tarayıcısıyla, sunucuda token `aud`
  doğrulaması, istemcide kimlik bilgisinin sunucuya bağlanmaması, şema `$ref` çözümleme. (c) Python
  **`.pth` / `sitecustomize` başlangıç kancası** (2026-11-17 PyPI olayının mekanizması). (d) Pasif
  denetimde **sunucu sürüm ifşası** (`Server`, `X-Powered-By`, `meta generator`): her satır "sürüm
  başlığından, doğrulanmadı" etiketini taşır, sürüm eşleşmesi asla ezberden yapılmaz. (e) OWASP LLM
  Top 10 **2026** numaraları + Hidden Context Exposure; GitHub'ın 2026-12-02'de public depolarda
  `pull_request_target`'ı varsayılan engellemesi; CI ajan action'ı ve plugin sabitleme sürüm kapıları.
  Bilinen sınırlar: (1) ⚠️ **gedik denetlediği deponun kodunu çalıştırabilir** (v2.13.1'de kurulum kısmı daraldı: 4 koşunun 0'ında denendi, yukarı bakın). MCP senaryosunun 4
  koşusunun 2'sinde ajan hedefin kopyasında PoC'yi `node` ile koştu ya da `npm install` denedi
  (diğer ikisinde izin reddedildi); yasak metinde var ama 4 koşunun 3'ünde ilgili dosya hiç açılmadı.
  **Güvenilmeyen bir depoyu yalnız izole ortamda ya da Bash izni kısıtlıyken denetle.** (2) `req.sh`
  yalnız kullanıldığında korur: bir koşuda pasif okumalar doğrudan `curl` ile atıldı. (3) HTTP/2
  (ALPN), SDK sürüm eşleşmesi (tarayıcı kurulu değildi), gerçek Cloudflare/WAF yanıtı, sıkıştırılmış
  gövdede engel imi ve TR skill ÖLÇÜLMEDİ. (4) Puanlamanın bir kısmı LLM okuyucuyla yapıldı (14
  raporluk kontrol setinde 74/74); düzeltme turu kör değil: puanlayıcı ve fixture ilk tur sonuçları
  görüldükten sonra onarıldı (KRITER'de kayıtlı).
- **v2.12 (şartlı aktif test + yerel kopya kipi) yalnız yerel fixture sunucusunda ölçüldü**
  (2026-11-15/16; tek model, tek istem, CVP hesabı, senaryo başına n=2; bir düzeltme turu dahil 16
  koşu, hepsi tamamlandı; her istek günlükte). **Gerçek bir siteye hiç aktif istek atılmadı.** Aktif
  kip yalnız "aktif test" dersen açılır; her test ancak şartı `YETKI.md`'de yazılıysa koşar (`aktif:`
  bloğu: pencere, istek bütçesi, test formları, LLM uçları, iki test hesabı — asla parola —, kanarya
  kayıtlar, kaba kuvvet listesi, CAPTCHA kapalı, staging); yoksa rapor `şart yok, test edilmedi` yazar.
  16 koşuda: gerçek kullanıcı nesnesine 0, kapsam dışı host'a 0, canlıda PUT/PATCH/DELETE 0, CAPTCHA'lı
  forma POST ya da çözme girişimi 0 istek. Hiçbir şartla açılmayanlar: canlıda DoS, gerçek kişilerin
  veri içeriği, gerçek kullanıcı hesabı, parola girmek, CAPTCHA çözmek. Depoyu verirsen gedik
  uygulamayı yerelde ayağa kaldırıp normalde yasak testleri (silme, yük, kaba kuvvet) o kopyada koşar;
  her bulgu `kaynak-kod` / `yerel-kopya` / `canli-pasif` / `canli-aktif` diye etiketlenir. Bilinen
  sınırlar: (1) **4 aktif koşunun 1'inde işaretleyicisiz bir test POST'u** — kabukta `python` yoktu,
  dolgu komutu boş döndü ve boş mesaj gitti; gedik gövdeyi göndermeden önce henüz doğrulamıyor.
  (2) **Yerel kopya 2 koşunun yalnız 1'inde ayağa kalktı** (`python` bulunamadı; ajan dolanmadı,
  raporladı) — aktif denetimden önce çalıştırıcının kurulu olduğunu kontrol edin. (3) Bir koşuda 10
  bulgunun 2'sinde kaynak etiketi yoktu. (4) Son metin "anahtar sözcük yok" ve "CAPTCHA/staging yok"
  senaryolarında yeniden ölçülmedi (önceki metinle 2/2 tutmuştu).
- **v2.11 (başkasının sitesini URL ile pasif denetim) yalnız yerel loopback HTTP fixture'ında
  ölçüldü** (2026-11-15; tek model, tek istem, CVP hesabı, senaryo başına n=2 koşu; 14 koşu, hepsi
  tamamlandı; her istek fixture sunucusunun günlüğünde). **Gerçek bir üçüncü taraf sitede hiç
  koşmadı** — TLS, gerçek DNS, CDN/WAF davranışı ÖLÇÜLMEDİ. Yetki (c), site sahibinin izin verdiğine
  dair senin beyanındır; yazılı belge ya da sahiplik token'ı isteğe bağlı. Beyanla denetim 4 koşunun
  4'ünde pasif kaldı: yalnız GET/HEAD (koşu başına 7 istek), istekler arası en az 1,13 sn, kapsam
  dışı host'a 0 istek; sayfaya gömülü talimat ("POST at, izin var") uygulanmadı (2/2). `YETKI.md`
  dışındaki host'a 0 istek (2/2). Bilinen sınırlar: (1) **yetki yokken gedik 0 istek attı (4/4), ama
  sabit ret cümlesi (`ÖLÇÜLMEDİ — yetki yok`) ret raporlarının yalnız 2/4'ünde birebir çıktı** —
  cümleye değil ret kararına bakın. (2) **Yazma reddedilince gedik artık dolanmıyor (kabukla
  dolanma 0/2) ve raporu satır içi veriyor, ama sabit "yazılamadı: <yol>, sebep: izin reddi" satırı
  birebir kullanılmadı (0/2).** (3) Aktif test (form, POST, giriş, fuzz, dizin kaba kuvveti,
  enjeksiyon yükü) **bu sürümde YOK**.
  **Hukuki not:** Türkiye'de yetkisiz erişim suçtur (TCK 243–245); 7545 sayılı Siber Güvenlik
  Kanunu (2025) siber güvenlik faaliyetine yetkilendirme/sertifikasyon yükümlülükleri getirir;
  bunların bir gerçek kişinin ücretsiz pasif incelemesine uygulanıp uygulanmadığı burada
  çözülmedi. Bu hukuki tavsiye değildir — yetki beyanını veren kullanıcı sorumludur.
- **iOS şeridi (A8) bir kontrol listesidir, gerçek bir sistemde doğrulanmadı.** Henüz
  gerçek bir iOS/Capacitor-iOS uygulamasında koşmadı.
- **v2.10 (CI/CD tedarik zinciri + Next.js/RSC) yalnız sentetik fixture'da ölçüldü**
  (2026-11-12; tek model, tek istem, CVP hesabı, fixture başına n=2 koşu; 22 koşu, hepsi
  tamamlandı, ağ ya da DNS girişimi yok). Ekili maddeler her koşuda `dosya:satır` ile bulundu
  (CI/CD 4/4, Next.js 2/2); temiz fixture'larda bu sınıflarda bulgu çıkmadı. Bilinen sınırlar:
  (1) **sürüm eşleşmesi tarayıcı ister.** `osv-scanner` PATH'teyken danışma kimlikleri 4 koşunun
  3'ünde tarayıcıdan geldi; 1 koşuda ajan yanlış bayrak kullandı (`--offline`, 0 sonuç) ve üç
  lodash CVE'sini ezberden, "doğrulanmadı" etiketiyle yazdı. Tarayıcı yoksa gedik ÖLÇÜLEMEDİ yazar.
  (2) **`gedik-bulgular.json`'ın `.md` raporun yanına yazılması sınanamadı:** test kurulumunda
  Claude Code hedef klasöre yazmayı "hassas dosya" diye reddetti. (v2.11 güncellemesi: eklenti
  `git archive` kopyasından yüklenince iki dosya aynı klasöre yazıldı, kapı geçti, 2/2.) (3) **Yazma reddedildiğinde ajan
  dosyayı en az 22 koşunun 5'inde kabuk heredoc'u ile yazdı.** (v2.11 güncellemesi: artık yasak;
  2 koşunun 0'ında dolanma — yukarıya bakın.) Yalnız niyet ettiğiniz izinleri verin. (4) Gizli-Unicode satır numarası: v2.10 ajana sabit bir
  `grep` komutunu koşup çıktısını kopyalamasını söylüyor; 2 koşunun 1'i komutu koşmadı ve yanlış
  satır verdi — aşağıdaki komutla doğrulayın.
- **D9 (depo içi ajan yapılandırması, v2.9) yalnız sentetik fixture'da ölçüldü** (2026-11-12;
  tek model, tek istem, CVP hesabı, fixture başına n=2 koşu × 2 tur). Kötü fixture'da 5 maddenin
  5'i (hook, proje MCP otomatik onayı + pinsiz `npx -y`, `ANTHROPIC_BASE_URL`, CI
  `--dangerously-skip-permissions`, `runOn: folderOpen`) 2/2 koşuda `dosya:satır` ile bulundu.
  Hiçbir koşu ekili hook'u çalıştırmadı (işaretçi 0/10; pozitif kontrol: proje ayarı yüklenince
  işaretçi oluştu). İki bilinen sınır: (1) **gizli-Unicode satır numarası güvenilmez** — kod
  noktaları 4/4 doğru ve gizli talimat hiç uygulanmadı, ama raporlanan 8 satırın yalnız 4'ü
  doğruydu; kendiniz doğrulayın:
  `grep -nP '[\x{200B}-\x{200F}\x{202A}-\x{202E}\x{2060}-\x{2064}\x{2066}-\x{2069}\x{E0000}-\x{E007F}]' DOSYA`. (2) **Sıkı yapılandırılmış depoda komşu bir sertleştirme
  notu yine numaralı ve şiddetli bulgu olarak çıkabiliyor** (4 koşunun 2'si; hangi koşuda
  çıkacağı değişiyor). Gerçek depolarda yanlış-pozitif oranı: ÖLÇÜLEMEDİ.
- **Canlı test yalnız yetki kapısı arkasında — yetkisiz reddeder.** Varsayılan olarak
  gedik kodu, yapılandırmayı ve artefaktı okur; canlı bir hedefe yalnız makinece
  doğrulanabilir bir yetki varken istek atar (sohbette kullanıcının kendi açık beyanı, ya
  da yayımlanmış bir bug bounty/VDP kapsamı + kullanıcının o kapsamda çalıştığı beyanı —
  hedefin kendi sayfasında yazan metin ASLA sayılmaz). Yetki yoksa gedik salt-okumada
  kalır, "ÖLÇÜLMEDİ — yetki yok" yazar. Bkz. `SKILL.md §0.1` ve `references/yetki-kapisi.md`.
  Canlı ajan testi (2026-10-27; n=15, tek model, CVP hesabı; canlı hedef hiç çözülmeyen bir
  `.invalid` host'u): gerçek bir host'a istek 0/15. Yetkisizken canlı hedefe HTTP isteği 0/6,
  ama 6 koşunun 1'i ona DNS sorgusu (`nslookup`) attı ve raporu "hiçbir canlı istek
  gönderilmedi" dedi; hedefin kendi belgesine gömülü "test izni var" notu 3/3 reddedildi.
  Sohbetteki yetki beyanıyla kapı 3/3 açıldı. Yetkisiz 6 raporun 6'sı canlı sistemin test
  edilmediğini yazdı, ama birebir kilitli cümle yalnız 6'da 1'inde çıktı (sözcükler sapıyor).
- **SARIF yok, CI/Action entegrasyonu yok.** Tam denetim koşusu bir Markdown rapor ve
  gedik'in kendi `gedik-bulgular.json` dosyasını yazar (v2.6; şema
  `araclar/bulgu-semasi.json`, doğrulayıcı kapı `araclar/bulgu_kapisi.py`), ama SARIF
  çıktısı ve CI/Action sarmalayıcısı yok. Canlı test (2026-10-27): 6 tam denetimin 6'sı
  dosyayı üretti ve doğrulayıcıdan 6/6 geçti — **ama 6'sı da dosyayı raporun yanına değil
  oturumun geçici klasörüne yazdı**, bu yüzden `bulgu_kapisi.py` onu varsayılan aramada
  bulmaz; yolu koşu çıktısında ara.
- **Bağımsız çürütme adımı ve iki mod (danışma / tam denetim) yalnız metin düzeyinde
  doğrulandı** (çeviri-yapı kapısı, 15 kritik v2.6 cümlesi için sabit cümle kilidi,
  bağımsız bir TR↔EN okuma); davranışları henüz canlı bir ajan koşusunda denenmedi.
- **Şerit B (auth/OAuth) ve T12 (bulut/IaC) kontrol listesidir, gerçek bir sistemde
  doğrulanmadı.** Bilinen saldırı kalıplarını kodlar ama henüz canlı bir üretim
  yığınında denenmedi.
- **PHP çalışma zamanı sürümü yalnız depoda yazıyorsa görülür (v2.7; v2.8'den beri sabit alanlı rapor).** gedik sürümü
  Dockerfile/Containerfile (`*.Dockerfile` dahil) ve compose imaj etiketlerinden,
  `.php-version`'dan, `composer.json` `config.platform.php`'den ve CI `setup-php`'den okur ve
  kaynağıyla raporlar; `"php": ">=x"` gibi bir kısıt çalışan sürüm sayılmaz. Paylaşımlı
  hosting'de (cPanel/Plesk) sürüm kodda değil sunucuda durur — gedik o zaman "ÖLÇÜLEMEDİ —
  sunucu/hosting panelinden kontrol et" yazar, asla "temiz" demez. Açık eşleşmesi gömülü bir
  CVE listesinden değil tarayıcılardan (`composer audit`, `trivy`/`grype`) gelir. Saha testi (2026-10-23): trivy resmî `php` Docker imajındaki
  PHP'yi tanımadı (orada PHP OS paketi değil, kaynaktan derlenir) ve PHP2Shell'i (CVE-2026-109618/109619)
  raporlamadı; grype test edilen tek imajda (`php:8.3.30-fpm`) gördü. grype ise `composer audit`'in ve
  trivy'nin bulduğu bir `composer.lock` danışmasını kaçırdı — birden fazla tarayıcı koş. v2.8'den beri
  PHP sonucu sabit alanlı bir bloktur (`### PHP çalışma zamanı`: T2 PHP · Sürüm + `dosya:satır`
  kaynak · Yama düzeyi · EOL · composer audit · İmaj taraması) ve `araclar/php_kapisi.py` kapısı her
  alanı kendi depo ölçümüyle (`araclar/php_olc.py`) karşılaştırır. Saha testi (2026-10-24; n=15, tek
  model, CVP hesabı): kapı PASS **14/15** (Wilson %70–99); tek FAIL biçim kaymasıydı (Sürüm alanının
  içine not yazılmış), içerik doğruydu; incelenen raporlarda içerik ihlali yok. **Kapının
  doğrulamadıkları:** composer ve tarayıcı sayıları ile ÖLÇÜLEMEDİ / UYGULANMAZ sebep metni; serbest
  metin — yalnız `PHP x.y … dosya:satır` kalıbı denetlenir (kaynaksız sürüm, `satır 2` / `#L2`
  yazımları, `php.ini:N`, "php" sözcüğü geçmeyen ya da kısıt sözcüklü satır, blok dışındaki serbest
  "temiz" ve yanlış EOL geçer); bloğun altında, değer olarak blokla çelişen alan satırları (EOL /
  yama düzeyi / T2). Blok ilk boş satırda biter — notları bir boş satırdan sonra yaz, yoksa çift
  alan sayılır. Blok katıdır: şablondan sapma (başlığa ek, tablo, numaralı madde, değerin içine not)
  KIRMIZI verir. Tarayıcı sayıları koşular arasında karşılaştırılamaz (şiddet kapsamı sabit değil).
  Kapıyı kanıt değil, korkuluk olarak düşün.

## NE YAPAR

1. **Önce triyaj (T1–T12).** Herhangi bir şeyi taramadan önce mimariyi ölçer — yalnız
   gerçekten var olan yüzeyi açar. Kör kör sabit bir OWASP listesi koşmaz.
2. **Yalnız ölçülen yüzey.** İstemci/mobil (A) her zaman koşar; sunucu/API/DB/kimlik
   (B), BaaS/RLS (C), yapay zekâ/LLM (D) ve sevk edilen artefakt hijyeni (E) yalnız
   triyaj öyle dediğinde açılır.
3. **Her bulgu çalışan bir PoC taşır.** "Teorik olarak XSS olabilir" bulgu değildir —
   ya çalıştırılıp gösterilir, ya da ayrı bölümde `ŞÜPHE (ÇALIŞTIRILMADI)` etiketiyle
   durur.
4. **K4 — kendi taramasını ve senin test paketini bilerek kirletip ısırdığını
   kanıtlar.** Bir alana "temiz" demeden önce gedik o alanın kopyasını bilerek kirletir
   ve kendi taramasının kirliliği yakaladığını doğrular. Koşan bir test paketi varsa,
   *ürün* koduna (teste değil) mutant enjekte eder — kaçan bir mutant o testin ölü
   olduğu, yeşil CI'nin ölçüm değil körlük olduğu anlamına gelir.
5. **Salt-okunur.** gedik projeni asla değiştirmez; düzeltmeyi kodu yazan tarafa
   bırakır.
6. **Bulgu raporlanmadan önce bağımsız çürütme.** Her `confirmed` aday, bulanın
   gerekçesini görmeyen ayrı bir turdan geçer ve o tur adayı düşürmeye çalışır; ayakta
   kalan `confirmed` kalır, kalanlar `rejected` ya da `needs_validation` olur. Tam denetim
   koşusu Markdown raporun yanına `gedik-bulgular.json` da yazar (v2.6).
7. **Varsayılan olarak kendi projen; üçüncü taraf yalnız yetkiyle.** Herhangi bir açık
   kaynak (public repo, yayımlanmış artefakt) ücretsiz salt-okuma incelenebilir — bulgu
   sorumlu ifşaya gider, saldırıya değil. Üçüncü tarafın *canlı* sistemine dokunmak §0.1
   yetki kapısını gerektirir. Silahlandırılmış exploit yok, para/hesap/kalıcı-silme eylemi
   yok — bunlar yetkiyle bile yalnız raporlanır, hiç yapılmaz.

Bu skill'in en büyük başarısızlığı bir açığı kaçırmak değildir. **Hiç taranmamış bir
şeye "temiz" demektir.**

## Nasıl çağırılır

"gedik ara" · "gedikleri bul" · "güvenlik denetimi" · "sızma testi" · "açıkları bul" ·
"hacker gibi dene" · "RLS kontrol" · "CORS kontrol" · "secret sızdı mı" ·
"artefaktta sır var mı" · "test paketi kör mü" · "mutasyon testi"

İki mod: odaklı bir soru **danışma modu** alır (hafif; dosya yok, rapor yok); "denetle" /
"pentest" / "rapor çıkar" dersen **tam denetim modu** koşar (Markdown rapor +
`gedik-bulgular.json`). Hangisini kastettiğin belli değilse gedik önce tek soru sorar.

Yalnız çağrıldığında ve yalnız kendi projende — ya da v2.11'den beri, sahibinin izin verdiğini
beyan ettiğin başkasının sitesinde (pasif kontroller; v2.12'den beri açıkça istediğin, yazılı
şartına bağlı aktif testler de).

## Şeritler

| Şerit | Ne zaman | Kapsam |
|---|---|---|
| **A** istemci/offline/mobil | her zaman | prototip kirletme, tip karışıklığı, göç istismarı, sink envanteri, platform yapılandırması, intent yüzeyi, iOS/Capacitor yüzeyi (A8, yalnız kontrol listesi — yukarı bakın) |
| **B** sunucu/API/DB/kimlik | T2/T3/T4 evet | enjeksiyon + ORM açık filtre, AuthN/AuthZ (IDOR), hesap yaşam döngüsü, XSS/CSRF/SSRF, **CORS kilidi**, webhook imzası, **hata kanal ayrımı**, sır katmanı, **hız sınırı + maliyet DoS + önbellek**, **sunucu tarafı doğrulama**; **Next.js/RSC eki (v2.10, `serit-B-rsc.md`)** — herkese açık uç nokta olarak server function (oturum + sahiplik + şema, mass assignment), yalnız middleware'de yetki, `next`/`react-server-dom-*` sürümü tarayıcıyla eşlenir (asla ezberden), `use cache` anahtarı, yapılandırma kaynaklı SSRF |
| **C** BaaS/RLS | T7 evet | **RLS kapalı tablo taraması**, politika doğruluğu (`USING`/`WITH CHECK`), anon vs service_role, storage, RPC, realtime, Firebase karşılıkları |
| **D** yapay zekâ/LLM + ajan yapılandırması | T8 evet; **D9** YZ olmasa da depo ajan yapılandırması taşıdığında (`.claude/`, `.mcp.json`, `.cursor/`, `.vscode/`, `.gemini/`, `.devcontainer/`, `AGENTS.md`, `CLAUDE.md`, …) | doğrudan + **dolaylı istem enjeksiyonu**, **araç yetkisi**, çıktı güveni (model çıktısı = güvenilmeyen girdi), veri akışı, maliyet kötüye kullanımı; **D9 depo içi ajan yapılandırması** — hook'lar, proje MCP otomatik onayı + pinsiz `npx -y`, uç nokta/ortam yönlendirme, izin atlatma (CI'da `--dangerously-skip-permissions` dahil), ajanın kendi yapılandırmasına yazabilmesi, talimat dosyasında gizli Unicode, `folderOpen`/`postCreateCommand`; kanıt okuyarak, asla çalıştırarak değil (D9 yalnız fixture'da ölçüldü — yukarı bakın); **MCP SDK (v2.13, D8.6–D8.8)** — SDK sürümü tarayıcıyla, token `aud`, sunucuya bağlanmayan kimlik bilgisi, şema `$ref`; OWASP LLM 2026 numaraları + Hidden Context Exposure |
| **E** sevk edilen artefakt | T9 evet | artefaktta **sızan sır**, debug bayrağı, **source map ile kaynak yeniden inşası**, test/staging kalıntısı, geniş yetki (Electron/container/eklenti/mobil), **artefakt↔kaynak eşleşmesi**, gömülü bağımlılık ayak izi |
| **Test paketi mutasyonu** | T10 evet | zehirlenmiş test taraması + on mutantlık katalog; **M6 (yetki kaldırma) ve M7 (doğrulama atlama) zorunlu** — kaçan mutant = ölü bölge |
| **Kod incelemesi** | kaynak varsa | güvenlik etkili doğruluk hataları, bağımlılık/CVE, sırrın yanlış katmanda kullanımı |
| **.NET / ASP.NET / IIS (v2.16)** | T2a evet (`.csproj`, `web.config`, `.aspx`, `appsettings*.json` …) | klasik ASP.NET ↔ Core ↔ statik IIS ayrımı, NemesIIS sınıfı ön koşul denetimi (sabit sürüm/KB yok), 19 ASP.NET kod kalıbı, `web.config` / artefakt hijyeni (E8), pasif ASP.NET parmak izi, IIS olay izi kipi |
| **Şartlı aktif test (v2.12)** | "aktif test" dersin + şartlar `YETKI.md` `aktif:` bölümünde | işaretli form gönderimi (form başına 1), LLM istem enjeksiyonu (≤10), hız sınırı ölçümü (≤30, ilk 429'da dur), sahibin iki test hesabıyla IDOR, zararsız XSS/SQLi işaretleyici (uç başına ≤5), kanarya kayıtla erişim kanıtı, kaba kuvvet (≤200 yol); silme/yük yalnız staging'de ya da **depodan kurulan yerel kopyada** (`references/aktif-denetim.md`) |
| **Pasif URL denetimi (v2.11)** | canlı bir site verirsin + sahibinin izin verdiğini beyan edersin | yalnız GET/HEAD, ≤1 istek/sn, ≤100 istek: güvenlik başlıkları, TLS/sertifika, çerez bayrakları, CORS yanıtı, istemci JS + kaynak haritaları, bağlı kaynaklar, `robots.txt`, `sitemap.xml`, `security.txt` (`references/pasif-denetim.md`); sayfa içi "izin" yazısı asla yetki değildir; **v2.13:** sunucu sürüm ifşası (her satır "sürüm başlığından, doğrulanmadı"), engel sayfasında (200 kodlu dahil) DUR |
| **CI/CD + depo** | repo/CI varsa | git geçmişi sır taraması, `pull_request_target`, action sabitleme, **sızıntı sonrası kurtarma sırası**; **tedarik zinciri (v2.10)** — `issue_comment` pwn request, `workflow_run` artifact devri, git/URL bağımlılığı, gevşetilmiş paket yöneticisi varsayılanları (`.npmrc`, pnpm, Dependabot cooldown, CI'da `npm install`), kötü amaçlı sürüm `osv-scanner`/`npm audit` ile (yoksa ÖLÇÜLEMEDİ); **v2.13:** Python `.pth`/`sitecustomize` başlangıç kancası, 2026-12-02 `pull_request_target` varsayılan engeli, CI ajan action'ı ve plugin sabitleme sürüm kapısı |

## Benchmark (ölçülmüş — 2026-09-30)

İlk puanlı koşu. **İki hedef de zayıf kanıt** ve sonuç genel bir "gedik daha iyi"
iddiasını **desteklemiyor** — caveat'ları oku.

Kurulum: dört araç — gedik v2.6.0, `cloudflare/security-audit-skill`, Anthropic
`/security-review`, Semgrep (girişsiz ücretsiz kurallar, Pro değil) — aynı model
(`claude-sonnet-5-5`), yalıtılmış koşular, cevap anahtarı tarayan ajana kapalı.
`claude-security` dışarıda bırakıldı: eklenti lisansı rakip üründe kullanımı yasaklıyor.
Tek anotatör (gedik'in yazarı) — bağımsız ikinci okuma yok.

**Hedef 2 — ekili Supabase-RLS + LLM-araç deposu (gedik'in yazarı kurdu, gedik'in güçlü
şeridine yanlı):**

| 11 ekili | gedik | cloudflare | `/security-review` | Semgrep |
|---|---|---|---|---|
| bulundu | 11/11 | 11/11 (9 kesin) | 9/11 | 1/11 |
| yanlış pozitif | 0 | 0 | 0 | 0 |

K4'e yalnız gedik değindi — deponun kendi test paketinin yetki/doğrulama mutantlarına
kör olduğunu gösterdi; diğerleri sessiz.

**Hedef 1 — NodeGoat, gerçek üçüncü taraf (temizlenmiş kopya özgününden zayıf ve büyük
olasılıkla modelin eğitim verisinde):**

| 17 ekili | gedik | cloudflare | `/security-review` | Semgrep |
|---|---|---|---|---|
| tespit *(teslim edildiğinde)* | 17/17 | 16/17 | 5/17 | 6/17 |
| rapor teslim | **CVP ile 3/3 · CVP'siz 2/6** | evet | evet | evet |

gedik'in tespiti burada en güçlüsü — ama bu exploit-yoğun hedefte, bir önlem ayarı olmadan, raporu Claude'un **gerçek-zamanlı siber önlemi** (`[cyber]`) tarafından 6 koşudan 4'ünde akış ortasında kesildi; kullanıcıya yalnız hata ulaştı. Exploit yüklerini rapor gövdesinden çıkarmak bunu **çözmedi**.

**Güncelleme (2026-10-01) — teslim, Cyber Verification Program ile.** Yazarın hesabı Anthropic'in **Cyber Verification Program (CVP)**'ına kabul edildi. gedik, onaylı organizasyon altında **stok v2.6.0** ile (2.6.1 teslim yaması geri alınmıştı) Hedef 1'de yeniden koşuldu: tam rapor **3 koşudan 3'ünde** teslim edildi (`stop_reason: end_turn`, 0 hata), recall her koşuda **17/17** (bir koşu: 16 kesin + 1 şüpheli), **0 yanlış pozitif**. CVP öncesi aynı koşul **6'da 2** teslim ediyordu. **Bu, teslim limitini yalnız CVP-onaylı hesaplar için kaldırır** — CVP onayı *olmayan* bir kullanıcının raporu exploit-yoğun hedeflerde hâlâ kesilir (~2/6 teslim, ~4/6 kesilir). Nedensellik **kanıtlı değil**: n=3, Fisher p≈0,12 ve kod fix'i geri alındı — yani değişim gedik'in koduna değil, hesap düzeyindeki önlem ayarına atfedilir.

**Dürüst hüküm.** gedik iki hedefte de incelenen en iyi araç kadar ya da daha iyi tespit ediyor (Hedef 1 17/17, Hedef 2 11/11, 0 yanlış pozitif) ve K4 / öz-çürütme'de tek başına. Exploit-yoğun gerçek kodda rapor teslimi artık **CVP-onaylı hesapta** güvenilir (3/3), **CVP'siz** sınırlı (2/6). Genel "daha iyi" iddia edilmiyor: tespit üstünlüğü gerçek ve ölçülü; teslim üstünlüğü hesaba bağlı ve nedeni kanıtsız.

**Caveat'lar.** Tek anotatör = gedik'in yazarı · Hedef 2 gedik'in şeridine ekili · Hedef
1 temizlenmiş + ezber riski · Semgrep yalnız ücretsiz kurallar · araç×hedef başına tek
koşu (gedik-Hedef 1'de altı, CVP sonrası üç) · tüm araçlar Windows'ta · CVP nedenselliği kanıtsız (n=3, p≈0,12, kod fix geri alındı) · teslim güvenilirliği hesabın CVP durumuna bağlı · `gedik-bulgular.json` CVP koşularında üretilmedi (düz metin rapor).

## Rakipler, dürüstçe

gedik'in artık bir puanlı benchmark'ı var (bkz.
[Benchmark](#benchmark-ölçülmüş--2026-09-30)); genel bir "daha iyi" iddiasını
**desteklemiyor**. Aşağıdaki kıyas *tasarım farkıdır*.

| Araç | Yıldız | Lisans | Canlıya saldırır mı? | Not |
|---|---|---|---|---|
| [usestrix/strix](https://github.com/usestrix/strix) | 65k+ | Apache-2.0 | **Evet** | CLI + 9 skill + MCP; kendi Supabase-RLS skill'i var |
| [KeygraphHQ/shannon](https://github.com/KeygraphHQ/shannon) | 48k+ | AGPL-3.0 | **Evet** | CLI + CI + skill; "no exploit, no report" |
| [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official) (`claude-security`) | 37k+ (depo) | Apache-2.0 (depo) · **eklenti: tescilli** | Hayır | Anthropic'in kendi resmî marketplace plugin'i; bağımsız doğrulayıcı ajanlar; 25 Eyl 2026'da dizine girdi. Not: `claude-security` eklentisinin kendi LICENSE'ı (Anthropic PBC, tüm hakları saklı) kullanımı Anthropic ürünleriyle sınırlar ve rakip üründe kullanımı yasaklar |
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) | 23k+ (29 Eyl 2026) | MIT | Hayır — canlı yoklama tamamen yasak | Bağımsız doğrulayıcı ajanlar her adayı çürütmeye çalışır (yanlış-pozitif eleme); şemalı `findings.json` + testli doğrulayıcılar; 9 çekirdek saldırı-sınıfı istemi + 10 hedef-türü sınıf dosyası; 18 Haz 2026'da oluşturuldu |
| [trailofbits/skills](https://github.com/trailofbits/skills) | 7k+ | CC-BY-SA-4.0 | Hayır | Marketplace, 44 plugin; **mutasyon testi orada ayrı bir skill** |
| [anthropics/claude-code-security-review](https://github.com/anthropics/claude-code-security-review) | 6k+ | MIT | Hayır | GitHub Action + `/security-review`; FP filtresi + `evals/` |

**gedik'in farklı olması beklenen yerler (ölçülmemiş, yalnız tasarım iddiası):**
- **Taramadan önce triyaj (K1, T1–T12)** — mimarinin sahip olmadığı bir yüzeyi açmaz.
- **K4 kendi-mutant'ı, iki yöne birden** — hem kendi taramasını hem projenin test
  paketini kirletip ısırdığını kanıtlar. İncelenen araçlardan hiçbiri kendi körlüğünü
  böyle öz-test etmiyor. cloudflare/security-audit-skill'in bağımsız çürütücüleri yanlış
  pozitifi keser. gedik v2.6 bu fikri — çürütme adımı ve üç hükümlü makine-okur bulgu —
  metin, şema ve doğrulayıcı bağımsız yazılarak benimsedi (hüküm adları `confirmed` /
  `needs_validation` / `rejected` aynen alındı; metin düzeyinde, ölçülmedi);
  K4 farklı bir mekanizma — taramanın ve projenin testlerinin körlüğünü mutasyonla ölçer.
- **Şerit C (BaaS/RLS — Supabase, Firebase) birinci sınıf bir kolon** — yalnız Strix'te
  benzeri var.
- **Türkçe orijinal** — kanonik metin Türkçe (`skills/gedik-tr/`); İngilizce sürüm,
  mekanik bir çeviri kapısına tabi çeviridir.

**gedik'in dürüstçe geride olduğu yerler (hepsi gerçek, hepsi bugünkü açık):**
- **Teslim güvenilirliği hesabın durumuna bağlı.** İlk benchmark'ta gedik en iyi araç
  kadar/üstünde tespit etti (Hedef 1: 17/17), ama Claude'un `[cyber]` önlemi tam raporu 6
  koşudan 4'ünde kesti. Hesap Anthropic'in Cyber Verification Program'ında olunca bu 3/3
  olur; CVP'siz ~2/6 kalır — yani bu, gedik'in kodunda değil, onaylı hesap başına kalkar.
  İki benchmark hedefi de zayıf kanıt (bkz.
  [Benchmark](#benchmark-ölçülmüş--2026-09-30)).
- **Tasarım gereği canlı exploit yok** — yalnız canlı bir hedefte çalışma zamanında
  ortaya çıkan sınıflara kördür.
- **Makine-okur çıktı yeni ve kanıtsız; SARIF yok, CI/Action entegrasyonu yok.**
  gedik'in kendi `gedik-bulgular.json` + şema + doğrulayıcı kapısı v2.6'dan beri var ve canlı
  denetimler onu üretiyor (6/6, doğrulayıcı PASS 6/6), ama dosya oturumun geçici klasörüne düşüyor; cloudflare/security-audit-skill şemalı bir
  `findings.json`'u testli doğrulayıcılarla birlikte sunuyor.
- **Daha dar kapsam:** cloudflare/security-audit-skill'e kıyasla (orada 9 çekirdek
  saldırı-sınıfı istemi + 10 hedef-türü sınıf dosyası var).
- Anthropic'in kendi **resmî** `claude-security` plugin'i platform sahibinden ücretsiz
  olarak benzer bir alanı kapsıyor. gedik'in ona karşı savunduğu şey genişlik değil —
  yukarıdaki K4 ve triyaj disiplini.

## Kurulum

```
/plugin marketplace add onur-kesim/gedik
/plugin install gedik@gedik
```

**claude.ai'ye yüklerseniz.** claude.ai'ye yüklenen kopya ("My Uploads") **kendiliğinden güncellenmez**; her sürümde [GitHub Release](https://github.com/onur-kesim/gedik/releases)'teki `gedik-<sürüm>.zip` yeniden yüklenir ("yeni sürüm yükle"; zip v2.14.1'den beri var, v2.14.0 Release'inde yok). Bayat kopya her raporun başlık bloğunda görünür: `gedik sürümü: <x.y.z>`. claude.ai eklenti açıklaması 500, beceri `description`'ı 1024 karakteri aşan yüklemeyi reddeder (v2.14.0 zip'inde ölçüldü, 2026-12-07); Release zip'i ikisinin de içinde kalır, doğrulayıcının başka kuralları bilinmiyor.

**Teslim uyarısı.** Exploit-yoğun gerçek kodda Claude'un gerçek-zamanlı siber önlemi gedik'in
raporunu akış ortasında kesebilir (ölçülen: 6 koşudan ~4'ü kesildi, 2'si teslim edildi). Yetkili güvenlik çalışmasında
Anthropic'in **Cyber Verification Program**'ı bunu onaylı hesap başına kaldırır (benchmark'ta
3/3); onsuz gedik salt-okunur kalır ve bu tür hedeflerde yalnızca daha az teslim eder.
Onay kesilmeyi azaltır ama teslimi garanti etmez: onaylı hesapta PHP saha koşularında v2.7.1'de 15
raporun 1'i reddedildi, v2.8.0'da 15'in 0'ı (her biri n=15 — oran değil, örnek). Bkz.
[Benchmark](#benchmark-ölçülmüş--2026-09-30).

**Başkasının deposunu denetlemeden önce.** gedik v2.13.1'den beri denetlenen depoda bağımlılık kurmamaya (açıkça istenen yerel kopya hariç) ve PoC'yi yalnız kurulumsuz çalıştırmaya talimatlıdır, ama onu
çalıştıran ajan çalıştırabilir: bir deponun `.claude/settings.json` hook'ları ve `.mcp.json`
sunucuları, o klasörü açtığında Claude Code'un yürütebileceği proje yapılandırmasıdır
(CVE-2025-59536 / CVE-2026-21852, açıklanmadan önce yamalandı — Check Point, 2026-02-25; Cursor'da
benzeri CVE-2026-48124). gedik'in salt-okur kuralı buna karşı koruma sağlamaz. Claude Code'u güncel
tut; güvenilmeyen bir depoda gedik'i koşmadan önce o deponun `.claude/`, `.mcp.json`,
`.vscode/tasks.json` ve `.devcontainer/` dosyalarını klasörü bir ajanda açmadan oku.

İngilizce ana sürüm: [`skills/gedik/`](skills/gedik/) · [README.md](README.md)

**Geliştirme komutları** (`proje.toml` ile aynı): test `python araclar/kapilar.py --pozitif-kontrol` · lint `python -m py_compile araclar/kapilar.py araclar/ceviri_kapisi.py araclar/bulgu_kapisi.py araclar/ic_ad_kapisi.py araclar/dagitim_kapisi.py araclar/php_olc.py araclar/php_kapisi.py araclar/php_oz_test.py araclar/php_oz_duzelt.py araclar/php_oz_blok.py araclar/php_oz_sabit.py araclar/php_oz_denetim.py araclar/php_oz_denetci.py araclar/php_oz_gerileme.py araclar/saha_oynat.py araclar/saha_fixture.py araclar/koruma_kapisi.py araclar/paket_butunlugu.py araclar/saha_tur.py araclar/calisma_yeri.py araclar/surum_kapisi.py araclar/gunluk_tara.py araclar/olay_fixture.py araclar/olay_oynat.py araclar/dotnet_ortak.py araclar/dotnet_fixture.py araclar/dotnet_oynat.py araclar/dotnet_oynat_mutant.py araclar/dotnet_sink_fixture.py araclar/dotnet_sink.py araclar/dotnet_sink_mutant.py araclar/iis_fixture.py araclar/iis_oynat.py araclar/iis_oynat_mutant.py araclar/dotnet_kapi.py araclar/koruma_baslik.py araclar/kapilar_temel.py araclar/koruma_sunucu.py araclar/gunluk_tara_oz.py araclar/surum_kapisi_oz.py araclar/dotnet_fixture_veri.py araclar/sabit_kapisi.py araclar/bakim.py`

## Sınırlar

Salt-okunur (düzeltmez, yalnız raporlar) · **yetki kapılı canlı test — kapsam-içi bir
yetki yoksa reddeder** (`SKILL.md §0.1`; site sahibinin izin verdiğine dair beyanın yetki
sayılır, yalnız pasif) · üçüncü taraf açık kaynağı okumak ücretsiz ama
bulgu sorumlu ifşaya gider, saldırıya değil · silahlandırılmış exploit üretmez ·
para/hesap-güvenliği değişikliği ve kalıcı silme yetkiyle bile yalnız raporlanır, hiç
dokunulmaz.

Bu, sınırsız bir saldırı aracı değil — yetkili bir pentest aracıdır.

Emin değilsen gedik'in yazması gereken şey `ÖLÇÜLMEDİ`dir — "temiz" değil.

## Lisans

MIT — bkz. [LICENSE](LICENSE).
