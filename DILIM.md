# DILIM — gedik v2.16.2: koruma_kapisi O3 mutantları m2/m6 yerelde kör (orakül yerel DNS'e bağlıydı) · açıldı: 2026-12-21 (Code) · YAPIM · yama dilimi (patch) · KİLİT: Onur kararı 2026-12-21 ("AYRI DİLİM, başla") · K2 son gün: 2026-12-28
Dayanak: bulgu DURUM ACIK KARARLAR (2026-12-20) + Cowork notu 2026-12-21. Taban: `main` `74cdaa7` (araclar/ kod tabanı `72891b2`; v2.16.1 DILIM metni `74cdaa7:DILIM.md`'de). Dal: `koruma-orakul-dns`.
Sorun: `main` temiz klonunda tam öz-test 2 ✗: `koruma_m2-yetki-yalniz-egik` (h-qmark-at, h-hash-at) ve `koruma_m6-userinfo-hedefte` (h-port-at, h-at) KÖR. GitHub CI yeşil; 2026-12-15'te 0 ✗ idi. HİPOTEZ: yerel DNS `.invalid` adında zaman aşımı → orakül host'u curl'un hata iletisinden okuyamıyor → `hedef` sütunu kontrolü atlanıyor.
İLKE (değişmez): `skills/` DEĞİŞMEZ, kullanıcıya görünen davranış DEĞİŞMEZ · yeni kapı/süreç YOK, var olan kapının körlüğü giderilir · orakül host'unu yerel DNS cevabına/süresine bağlı OKUMAZ · host okunamazsa vektör ÖLÇÜLEMEDİ (sessiz geçmek YOK) · "gerçek DNS çözümü/dış bağlantı DENENMEZ, yalnız 127.0.0.0/8" sınırı korunur.
İŞ BÖLÜMÜ: YAP + koşum = Claude Code · hakemlik = Cowork · push + PR + birleştirme = Onur (kural 3: kod → dal → PR → CI `kapilar` + `kor-kapi` yeşil → Onur birleştirir).

## ÖLÇÜM (düzeltmeden önce; eşik dosyası `_calisma/saha_2162/esikler.md` SHA256 `d325016b…ed135e`, DOĞRULA koşusundan ÖNCE yazıldı)
- [ ] P0 `72891b2` temiz klonda (autocrlf=false) tam öz-test Windows + WSL2: ✗ sayısı ve adları. — (koşuyor)
- [x] P1 Hipotez ÖLÇÜLDÜ, TUTTU: Windows (Git curl 8.23) `.invalid` → `getaddrinfo` 9–11 sn sonra hata, `Resolve-DnsName` "DNS adı yok" 12,9 sn, ilk DNS sunucusu 3 sn zaman aşımı, `curl -m 8` rc 28 "Resolving timed out after 8015 ms" (iletide host YOK; sahte IP YOK); WSL2 (curl 8.18) rc 28 (8,0 sn) ya da rc 6 (3,1 sn), `getent` 20 sn. Dört vektörde `curl_orakul` = (HATA, None, 28); orijinal blokta `hedef` doğru (`http://kotu.invalid`), m2'de `http://127.0.0.1:P`, m6'da `http://127.0.0.1:P@kotu.invalid`; ikisi de `_hedef_sorunlari`'nın `host` None iken [] dönmesiyle sessiz geçti (betik kararı iki blokta da `reddedildi`).

## YAP
- [x] Y1 **Orakül DNS'siz:** `araclar/koruma_sunucu.py` (orakül koruma_kapisi.py'den buraya taşındı; yeni dosya YOK): AYNI URL'ye AYNI curl bayraklarıyla `--connect-to ::127.0.0.1:P` ile gidilir (ad ÇÖZÜLMEZ, bağlantı hep yerel yakalama sunucusuna); curl'un kendi ayrıştırdığı host = sunucunun gördüğü `Host` başlığı (`koruma_sunucu.py` `Say.hostlar`). Host okunamazsa ve vektör için gerekliyse (betik `izin` verdi ya da `hedef` sütunu denetlenecekti) `Olculemedi` → vektör `atlanan` → kapı ÖLÇÜLEMEDİ (rc 2), bulgu varsa bulgu durur. curl'un kendisinin reddettiği URL/protokol (rc 1/3, bağlantı yok) = RED.
- [x] Y2 **Pozitif kontrol:** `dns_olu()` DNS zaman aşımı taklidi (yalnız `.invalid` adına `--connect-to`suz giden curl 28 döner, iletide host YOK): 5 yeni öz-test vakası (`koruma_dns_olu_temiz`, `koruma_dns_olu_m2-…`, `koruma_dns_olu_m6-…`, `koruma_olc_sessiz_gecmez`, `koruma_olc_gereksiz_degil`). 72891b2'nin ESKİ orakülünde taklit m2/m6'yı KÖR bırakır (✗), yeni kodda ✓.
- [x] Y3 Yeni dosya açılmadı → lint listesi, README×2, CLAUDE.md, proje.toml DEĞİŞMEDİ (README.md zip'e girer: ilk deneme `koruma_orakul.py` + lint satırı README.md'yi ve zip'i değiştirdi, bu yüzden geri alındı); CHANGELOG [Unreleased] "Araçlar" tek madde.

## DOĞRULA (eşikler yukarıdaki dosyada; D1–D9)
- [ ] D1 Temiz klon tam `kapilar.py` rc 0 · 0 ✗: Windows · WSL2 root · WSL2 root olmayan. — [ ] D2 vektör derlemi `vektorler.tsv` blob eşit (72) + başlık 8 + `koruma_kapisi` PASS. — [ ] D3 koruma mutantları 12/12 KIRMIZI + orakül kendi-kod mutantları ≥ 3. — [ ] D4 öz-test vaka sayısı N0 → N0+5, düşen yok. — [ ] D5 "önce" kopyada dns_olu_m2/m6 ✗, yeni kodda ✓. — [ ] D6 CI 3/3: ÖLÇÜLEMEDİ (PR sonrası Onur). — [ ] D7 kod sağlığı + lint dört yerde eşit. — [ ] D8 zip önce = sonra (etiket kararı). — [ ] D9 kapı satırları önce ≤ sonra.

## TESLİM
- [ ] Cowork hakemlik · [ ] PR + CI 3/3 + Onur birleştirir · etiket: D8 ölçümüne göre (zip değişmiyorsa YOK).

## Sonuç
(YAP + DOĞRULA bitince yazılır.)
