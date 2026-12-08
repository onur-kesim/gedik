# DILIM — gedik v2.14.2: saha kusurları + tekrar önleyici kapılar · açıldı: 2026-12-08 (O40 Cowork) · aşama: YAPIM · sürüm dilimi: EVET (yama) · K2 son gün: 2026-12-15 · KİLİTLİ: 2026-12-08 (Onur "yapalım")
Dayanak: DURUM karar günlüğü 2026-12-08 (saha-1 pasif tekrarı, 4 kusur) + O40 kök analizi. Önceki dilim v2.14.1 YAYINDA; sonucu README/CHANGELOG/DURUM'da, git geçmişinde `DILIM.md`.
Kök (ölçüldü, 2 günde 8 kusur): testler düzeltmenin KENDİ tarifinden yazıldı, gerçek veriden ve gerçek platformdan değil. Aynı sınıf iki kez ısırdı: (a) DUR tür sınıfı (`.js?ver=` 12-07 → `/wp-json/` 12-08; ikincisi dünkü saha günlüğünde #9 olarak DURUYORDU), (b) dağıtım (2.4 bayat kopya → açıklama sınırı reddi → zip'te `araclar/` yok), (c) koruma ayrıştırması (`?@`/`#@` testte yoktu, hakem buldu). Anayasa §9: iki kez ısıran sınıf → CI'da mekanik kapı.
İŞ BÖLÜMÜ: YAP + fixture + koşum = Claude Code · hakemlik + README×2 + gerçek kabul ölçümü = Cowork · etiket + push + claude.ai yüklemesi = Onur.

## ÖNLEM (kalıcı, CI'da koşar; kör kapı pozitif kontrolü + mutant şart)
- [x] Ö1 SAHA YENİDEN OYNATMA: iki gerçek koşunun (12-07, 12-08) yanıtlarından ANONİM derlem (`testler/saha/`: yol DESENİ, HTTP kodu, Content-Type, engel imi var/yok; site adı, tema adı, gövde YOK — iç ad kapısı 0). Her DUR/tür kuralı bu derlemi oynatır: yanlış DUR 0; gerçek engel fixture'ları (Imunify, cf-chl, 403/429/503, düşen bağlantı) DUR 1. Kabul: v2.14.1 kuralı derleme verilince `/wp-json/` KIRMIZI (kapı o kusuru yakalıyor olmalı).
- [x] Ö2 PAKET BÜTÜNLÜĞÜ: `dagitim_kapisi`'na kural — skill metninin andığı her yol (`araclar/*.py`, `<araclar-yolu>/…`, `references/*.md`) zip'te VAR; bağımlılıkları (import edilen modül, şema dosyası) dahil. Kabul: v2.14.1 zip'i KIRMIZI.
- [x] Ö3 KORUMA ↔ GERÇEK ARAÇ FARKI: `yerel.sh`/`req.sh` kararı, curl'ün kendi ayrıştırmasıyla (`.invalid` hedef + çözülemeyen host hatası) karşılaştırılır; ≥40 vektörlük kalıcı derlem (O40 hakem vektörleri dahil). Kabul: `ca3f9f7` bloğu KIRMIZI.

## YAP (saha kusurları)
- [x] Y1 (K3) zip'e skill'in çalıştırdığı araçlar + bağımlılıkları girer (`bulgu_kapisi.py`, `php_kapisi.py` ve kapanışı); `<araclar-yolu>` kurulu eklenti dizinine göre tek cümleyle tarif edilir. claude.ai sınırları (500/1024) korunur.
- [x] Y2 (K1) uzantısız yol `page` DEĞİL `unknown`: `unknown` için TÜR karşılaştırması yapılmaz, yalnız AYNI URL'nin ilk yanıtıyla (§(d) ilk cümle). Örnek akış, `req.sh`, `kind()` EN+TR aynı.
- [x] Y3 (K2) istek listesi koşudan ÖNCE günlüğe yazılır ve koşu boyunca SIRASI DEĞİŞMEZ; kilitli cümle: DUR'u önlemek için sıra değiştirmek yasak. Pozitif kontrol: plan ↔ günlük sıra karşılaştırması.
- [x] Y4 (K4) pasif örnek akış `log.tsv`'ye `hedef` sütunu, istekten ÖNCE.
- [x] Y5 Sürüm 2.14.2 dört yerde + CHANGELOG; kilit + çeviri + `kapilar.py --pozitif-kontrol` + iç ad 0.

## DOĞRULA (mekanik; eşikler `_calisma/saha_2142/esikler.md`'ye koşudan ÖNCE; model koşusu YOK)
- [x] P0 her Ö ve Y için eski davranış mutantı KIRMIZI · [ ] Ö1–Ö3 CI'da yeşil (Linux + Windows) — ÖLÇÜLEMEDİ: push yok, yerel Windows yeşil · [x] D1 derlemde yanlış DUR 0, engel DUR 4/4 · [x] D2 2.14.2 zip'i Ö2'den geçer, `bulgu_kapisi.py --pozitif-kontrol` ZIP'TEN açılmış dizinde koşar.

## TESLİM
- [ ] Cowork hakemlik (kendi betiğimle; Ö1–Ö3 derlemine EK kendi vektörlerim; D5 rastgele 1 beyan) · [ ] README×2 · [ ] etiket + Release + dört sayı (Onur "push et")
- [ ] GERÇEK KABUL (bu dilimde kutu; bir kez daha ısırırsa kalıcı kural): Release zip'i claude.ai'ye yüklenir, eşitlenen `plugin.json` 2.14.2 ve `araclar/` varlığı Cowork'çe ölçülür — ölçülmeden "TESLİME UYGUN" yazılmaz.
- [ ] Saha tekrarı: saha-1 canlı pasif, aynı 23 istek ORİJİNAL sırada (`/wp-json/` 9.), DUR 0, aktif 0.

## Sonuç
YAP: Ö1–Ö3 + Y1–Y5 [x] (commit `5b3b28d`; sürüm 2.14.2, kilit 139→144). Kök (ölçüldü): testler düzeltmenin KENDİ tarifinden yazılmıştı; her kapı artık GÖNDERİLEN artefakta ve GERÇEK veriye/araca karşı koşar. DOĞRULA (mekanik, yerel Windows + Git Bash; eşikler `esikler.md` SHA `036c9c34…` koşudan ÖNCE): **P0 + D1 + D2 SAĞLANDI.** v2.14.1/`ca3f9f7` KIRMIZI: Ö1 `/wp-json/` yanlış DUR (A 9., B 23. istek), Ö2 zip'te `araclar/` yok, Ö3 24 sorun / 6 kilit aşıldı / `127.0.0.2`'ye gerçek istek. 2.14.2: saha derlemi 23+23 istek DUR 0; engel fixture'ları 12/12 DUR 1 (DUR sonrası 0 istek); Ö3 72/72 temiz; zip 46 dosya (34 + 12 araç), 321805 bayt, yalıtılmış dizinde `bulgu_kapisi.py`/`php_kapisi.py` `--pozitif-kontrol` KAPI GÖRÜYOR; tüm mutantlar KIRMIZI. Gerileme yeşil: `kapilar.py` 11 PASS · 0 FAIL · 4 ATLANDI · 0 ÖLÇÜLEMEDİ, çeviri TESLİME UYGUN 144 kilit + `--pozitif-kontrol` KAPI GÖRÜYOR, iç ad 0, v2.14.1 D5 10/10, D1 req 6/6. Bulunan ürün kusuru: zip'ten açılınca `bulgu_kapisi.py --pozitif-kontrol` KAPI KÖR (kapilar.py yok) — düzeltildi. **NE ÖLÇÜLEMEDİ:** CI'da Linux + Windows yeşili (push yok), claude.ai'de zip kabulü, skill'in modelce uygulanması, saha tekrarı, derlemin tek siteden ibaret olması, gerçek DNS/dış ağ, `release.yml` `--tam` adımının gerçek koşusu, (d) kuralının `application/javascript` ↔ `text/javascript` yanlış alarmı (kural metnine göre DUR verir; ölçüldü). Ayrıntı KRITER "v2.14.2 DOĞRULA". Üreten = ölçen: **hakemlik Cowork'ta; "TESLİME UYGUN" DENMEZ.** TESLİM kutuları (hakemlik, README×2, etiket + Release + dört sayı, GERÇEK KABUL, saha tekrarı) AÇIK.
