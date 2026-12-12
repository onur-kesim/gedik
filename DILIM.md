# DILIM — gedik v2.16.0: .NET/ASP.NET kör noktası (+ Saha-2 olay izi koşusu, kanıt gelirse) · açıldı: 2026-12-12 (O43 Cowork) · aşama: YAPIM · sürüm dilimi: EVET (minor) · K2 son gün: kilit + 7 gün · KİLİT: Onur "başla" BEKLENİYOR
Dayanak: karar günlüğü 2026-12-10 (Onur: .NET + Saha-2 TEK dilim; K7 zaman kutusu 2026-12-13). Ölçüm (2026-12-12 22:45 TRT, `grep -rIiE`, `skills/` TR+EN): `ASP.NET` 0 · `IIS` 0 · `web.config` 0 · `targetFramework` 0 · `NuGet` 0 · `System.Web` 0 · `.csproj` 0 · `X-AspNet` 0 · `dotnet` 2 (yalnız SKILL.md:163 "indirme yapan komut" listesi). Pasif denetim `Server`/`X-Powered-By`'ı ZATEN okuyor; `X-AspNet-Version`/`X-AspNetMvc-Version` yok. Vesile (ÖRNEK, tablo değil): NemesIIS CVE-2026-142748 — klasik ASP.NET/.NET Framework derleme hattında kimliksiz RCE, yama 8 Ara 2026, CISA KEV 9 Ara (SANS ISC 9 Ara; CSA SG AL-2026-180, 10 Ara); kardeşi IIS2Bleed CVE-2026-145705 = `web.config`/`machineKey` sızıntısı.
İLKE (değişmez): **sabit CVE tablosu tutulmaz** (`kod-inceleme-guvenlik.md` §2.1); sürüm aralığı ezberden hüküm olmaz. Salt-okuma. Canlıda YALNIZ pasif (karar 2026-12-04). İndirme yapan komut koşulmaz (SKILL.md:163).
İŞ BÖLÜMÜ: YAP + koşum = Claude Code · hakemlik + README×2 = Cowork · etiket + push = Onur. Cowork yalnız kendi dosyalarını `git add <yol>` ile ekler.

## YAP
- [ ] Y1 **Triyaj .NET imzası** (`triyaj-ve-kapsam.md` + SKILL.md, TR+EN): `*.csproj`/`*.sln`/`packages.config`/`packages.lock.json`/`web.config`/`Global.asax`/`*.aspx|ashx|asmx`/`appsettings*.json`, `FROM mcr.microsoft.com/dotnet/`. Ayrı satır: klasik ASP.NET (System.Web, `targetFramework="4.x"`, `.aspx`) ↔ ASP.NET Core (`Microsoft.NET.Sdk.Web`, `net6.0+`); belirsizse ÖLÇÜLEMEDİ + sebep.
- [ ] Y2 **`kod-inceleme-guvenlik.md` §2.2 ".NET projesi"** (PHP §2.1 deseni): çalışma zamanı satırı (TargetFramework okunur) + kilitli cümle "yama düzeyi ÖLÇÜLEMEDİ — Windows/.NET Framework güncellemesi depodan okunamaz, sunucudan kontrol"; paket listesi `packages.config`/`packages.lock.json`/`*.csproj` `PackageReference`'tan okunur; NuGet açık taraması yalnız indirmesiz koşabiliyorsa, restore gerekiyorsa ÖLÇÜLMEDİ + sebep.
- [ ] Y3 **`web.config` satırları** (Şerit B/E, yalnız okuma; Cowork önerisi — kilitte çıkarılabilir): `customErrors mode="Off"`, `compilation debug="true"`, `trace enabled="true"`, depoda `machineKey` (sır sınıfı, DEĞER BASILMAZ), `enableVersionHeader`; sevk edilen artefaktta `web.config`/`*.pdb` sızıntısı.
- [ ] Y4 **Pasif başlık:** `X-AspNet-Version`, `X-AspNetMvc-Version` mevcut sürüm-ifşası şablonuna (ek istek YOK).
- [ ] Y5 **Altın küme + mutant:** kirli (klasik `web.config` debug/customErrors Off/machineKey; Core `appsettings` içinde sır; kilit dosyasında bilinen açıklı paket satırı) → KIRMIZI; temiz (Core + güvenli `web.config`) → yanlış-pozitif 0; her denetim kapatılınca ilgili kirli vaka kaçar; ".NET imzası var, yama satırı yok" mutantı KIRMIZI.
- [ ] Y6 Sürüm 2.16.0 dört yerde + CHANGELOG etiketten ÖNCE; çeviri kapısı + kilit sayısı + iç ad 0 + `kapilar.py --pozitif-kontrol`.

## DOĞRULA (mekanik; eşikler `_calisma/saha_2160/esikler.md`'ye koşudan ÖNCE)
- [ ] D1 P0: HEAD'de .NET satırları yok → KIRMIZI · [ ] D2 altın küme: kirli N/N, temiz 0, mutantlar KIRMIZI · [ ] D3 temiz klonda `kapilar` rc 0 · [ ] D4 CI yeşili (Linux + Windows + kor-kapi) etiketsiz `main` push'u SONRASI; boşken hakemlik TESLİME UYGUN DİYEMEZ.

## SAHA (koşullu; v2.15.0 saha kutusu buraya taşındı)
- [ ] S1 Saha-2 sunucu kanıtı (shell yolu + oluşturulma zamanı + o andan önceki erişim günlüğü) gelirse: olay izi kipi + `gunluk_tara.py` gerçek koşusu; giriş yolu yalnız sunucu kanıtıyla; shell ÇALIŞTIRILMAZ/açılmaz, dosya yalnız şifreli zip. Çıkan kusur K2'ye sığmazsa ayrı dilim. Gelmezse `ATLANDI: kanıt yok`.

## TESLİM
- [ ] Cowork hakemlik (temiz klon + D5 rastgele 1 beyan) · [ ] README×2 (bu sürümde HAYIR: Windows/IIS yama düzeyi, canlı aktif test, indirmeli NuGet taraması) · [ ] etiket hakemlikten SONRA + Release gövdesi = CHANGELOG · [ ] claude.ai yükleme + kabul ölçümü.

## Sonuç
(boş)
