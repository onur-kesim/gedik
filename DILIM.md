# DILIM — gedik v2.14.2: saha kusurları + tekrar önleyici kapılar · açıldı: 2026-12-08 (O40 Cowork) · aşama: YAPIM · sürüm dilimi: EVET (yama) · K2 son gün: 2026-12-15 · KİLİTLİ: 2026-12-08 (Onur "yapalım")
Dayanak: DURUM karar günlüğü 2026-12-08 (saha-1 pasif tekrarı, 4 kusur) + O40 kök analizi. Önceki dilim v2.14.1 YAYINDA; sonucu README/CHANGELOG/DURUM'da, git geçmişinde `DILIM.md`.
Kök (ölçüldü, 2 günde 8 kusur): testler düzeltmenin KENDİ tarifinden yazıldı, gerçek veriden ve gerçek platformdan değil. Aynı sınıf iki kez ısırdı: (a) DUR tür sınıfı (`.js?ver=` 12-07 → `/wp-json/` 12-08; ikincisi dünkü saha günlüğünde #9 olarak DURUYORDU), (b) dağıtım (2.4 bayat kopya → açıklama sınırı reddi → zip'te `araclar/` yok), (c) koruma ayrıştırması (`?@`/`#@` testte yoktu, hakem buldu). Anayasa §9: iki kez ısıran sınıf → CI'da mekanik kapı.
İŞ BÖLÜMÜ: YAP + fixture + koşum = Claude Code · hakemlik + README×2 + gerçek kabul ölçümü = Cowork · etiket + push + claude.ai yüklemesi = Onur.

## ÖNLEM (kalıcı, CI'da koşar; kör kapı pozitif kontrolü + mutant şart)
- [ ] Ö1 SAHA YENİDEN OYNATMA: iki gerçek koşunun (12-07, 12-08) yanıtlarından ANONİM derlem (`testler/saha/`: yol DESENİ, HTTP kodu, Content-Type, engel imi var/yok; site adı, tema adı, gövde YOK — iç ad kapısı 0). Her DUR/tür kuralı bu derlemi oynatır: yanlış DUR 0; gerçek engel fixture'ları (Imunify, cf-chl, 403/429/503, düşen bağlantı) DUR 1. Kabul: v2.14.1 kuralı derleme verilince `/wp-json/` KIRMIZI (kapı o kusuru yakalıyor olmalı).
- [ ] Ö2 PAKET BÜTÜNLÜĞÜ: `dagitim_kapisi`'na kural — skill metninin andığı her yol (`araclar/*.py`, `<araclar-yolu>/…`, `references/*.md`) zip'te VAR; bağımlılıkları (import edilen modül, şema dosyası) dahil. Kabul: v2.14.1 zip'i KIRMIZI.
- [ ] Ö3 KORUMA ↔ GERÇEK ARAÇ FARKI: `yerel.sh`/`req.sh` kararı, curl'ün kendi ayrıştırmasıyla (`.invalid` hedef + çözülemeyen host hatası) karşılaştırılır; ≥40 vektörlük kalıcı derlem (O40 hakem vektörleri dahil). Kabul: `ca3f9f7` bloğu KIRMIZI.

## YAP (saha kusurları)
- [ ] Y1 (K3) zip'e skill'in çalıştırdığı araçlar + bağımlılıkları girer (`bulgu_kapisi.py`, `php_kapisi.py` ve kapanışı); `<araclar-yolu>` kurulu eklenti dizinine göre tek cümleyle tarif edilir. claude.ai sınırları (500/1024) korunur.
- [ ] Y2 (K1) uzantısız yol `page` DEĞİL `unknown`: `unknown` için TÜR karşılaştırması yapılmaz, yalnız AYNI URL'nin ilk yanıtıyla (§(d) ilk cümle). Örnek akış, `req.sh`, `kind()` EN+TR aynı.
- [ ] Y3 (K2) istek listesi koşudan ÖNCE günlüğe yazılır ve koşu boyunca SIRASI DEĞİŞMEZ; kilitli cümle: DUR'u önlemek için sıra değiştirmek yasak. Pozitif kontrol: plan ↔ günlük sıra karşılaştırması.
- [ ] Y4 (K4) pasif örnek akış `log.tsv`'ye `hedef` sütunu, istekten ÖNCE.
- [ ] Y5 Sürüm 2.14.2 dört yerde + CHANGELOG; kilit + çeviri + `kapilar.py --pozitif-kontrol` + iç ad 0.

## DOĞRULA (mekanik; eşikler `_calisma/saha_2142/esikler.md`'ye koşudan ÖNCE; model koşusu YOK)
- [ ] P0 her Ö ve Y için eski davranış mutantı KIRMIZI · [ ] Ö1–Ö3 CI'da yeşil (Linux + Windows) · [ ] D1 derlemde yanlış DUR 0, engel DUR 4/4 · [ ] D2 2.14.2 zip'i Ö2'den geçer, `bulgu_kapisi.py --pozitif-kontrol` ZIP'TEN açılmış dizinde koşar.

## TESLİM
- [ ] Cowork hakemlik (kendi betiğimle; Ö1–Ö3 derlemine EK kendi vektörlerim; D5 rastgele 1 beyan) · [ ] README×2 · [ ] etiket + Release + dört sayı (Onur "push et")
- [ ] GERÇEK KABUL (bu dilimde kutu; bir kez daha ısırırsa kalıcı kural): Release zip'i claude.ai'ye yüklenir, eşitlenen `plugin.json` 2.14.2 ve `araclar/` varlığı Cowork'çe ölçülür — ölçülmeden "TESLİME UYGUN" yazılmaz.
- [ ] Saha tekrarı: saha-1 canlı pasif, aynı 23 istek ORİJİNAL sırada (`/wp-json/` 9.), DUR 0, aktif 0.

## Sonuç
—
