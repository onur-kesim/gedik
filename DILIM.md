# DILIM — gedik v2.15.0: ele geçirilmiş WordPress için olay izi ve kalıcılık kontrolü · açıldı: 2026-12-09 (O40 Cowork) · aşama: YAPIM · sürüm dilimi: EVET (minor) · K2 son gün: 2026-12-16 · KİLİTLİ: 2026-12-09 20:50 (Onur "başla")
Dayanak: DURUM karar günlüğü 2026-12-09 (Onur: "wp2shell olay izleri gedik'e eklenecek"). Saha-2: ele geçirilip yedekten dönülmüş WordPress; gedik pasif koşusu "nasıl girildi"yi ölçemedi — sunucu tarafı kanıt (günlük, crontab, mu-plugins, DB) için skill'de yöntem YOK. Adli vaka (2026-09): kalıcılık 4 katmanda (dosya, mu-plugins, sistem crontab, `wp_options`); olay sonrası yedeğe dönmek yeniden enfekte eder.
İLKE (değişmez): **sabit CVE tablosu tutulmaz** (`kod-inceleme-guvenlik.md` §2.1). wp2shell ÖRNEK olarak geçer; sürüm aralığı ezberden hüküm olmaz, advisory'den doğrulanır. Kontrol listesi sürümden bağımsız: kalıcılığın NEREDE durduğunu sorar. Salt-okuma: gedik temizlemez, silmez, raporlar.
İŞ BÖLÜMÜ: YAP + koşum = Claude Code · hakemlik + README×2 = Cowork · etiket + push = Onur. Cowork yalnız kendi dosyalarını `git add <yol>` ile ekler.

## YAP
- [ ] Y1 **Olay izi kipi** (`aktif-denetim.md` §4 YEREL KOPYA'ya alt bölüm + SKILL.md tetik, TR+EN): kullanıcı "hacklendi / shell bulundu / ele geçirildi" der ya da site yedeği verirse koşar. Dört katman, her biri ayrı satır (bulundu / yok / ÖLÇÜLEMEDİ + sebep): (a) dosya: çekirdek sağlama toplamı farkı, `uploads/` altında yürütülebilir PHP, sahte/yabancı eklenti klasörü, son değişen dosyalar; (b) `mu-plugins/` envanteri; (c) zamanlanmış iş: WP cron kancaları + yedekte varsa sistem crontab'ı (yoksa ÖLÇÜLEMEDİ — sahibin panelinden); (d) DB: `wp_options` içinde base64/uzun kodlu transient ve autoload kayıtları, beklenmeyen yönetici + user meta.
- [ ] Y2 **Erişim günlüğü verilirse desen taraması** (yeni araç `araclar/gunluk_tara.py`, yalnız stdlib, `calisma_yeri` ile): REST toplu uç (`batch/v1`, `rest_route=`) + HTTP 207, alışılmadık UA, `uploads/`'a ya da yabancı `.php`'ye POST, kısa parametreli GET (`?px=` türü). Çıktı: desen başına satır sayısı + ilk/son zaman + kaynak IP sayısı; ham günlük satırı depoya/rapora KOPYALANMAZ (G4), yalnız sayı ve satır numarası.
- [ ] Y3 **Kilitli rapor cümleleri (+3, TR+EN):** (i) olay sonrası alınmış yedeğe dönmek kalıcılığı geri getirebilir; (ii) temizlik dört katmanın hepsinde yapılmadıkça shell geri dönebilir; (iii) giriş yolu yalnız sunucu kanıtıyla yazılır, yoksa "giriş yolu: ÖLÇÜLEMEDİ — TAHMİN: <sınıf>".
- [ ] Y4 Altın küme: sahte `wp-content` + günlük fixture'ları — kirli (mu-plugin arka kapı, `uploads/x.php`, base64 transient, crontab satırı, 207'li batch günlüğü) → her katman KIRMIZI; temiz (meşru mu-plugin, meşru cron, normal 200'lü REST günlüğü) → yanlış-pozitif 0. Mutant: her katmanın denetimi tek tek kapatılınca ilgili kirli vaka kaçar.
- [ ] Y5 Sürüm 2.15.0 dört yerde + CHANGELOG; çeviri kapısı + kilit sayısı (+3) + iç ad 0 + `kapilar.py --pozitif-kontrol`. CHANGELOG etiketten ÖNCE güncel olur (v2.14.3'te Release gövdesi geride kaldı).

## DOĞRULA (mekanik; eşikler `_calisma/saha_2150/esikler.md`'ye koşudan ÖNCE)
- [ ] D1 altın küme: kirli 5/5 yakalanır, temiz yanlış-pozitif 0; Y4 mutantları kırmızı.
- [ ] D2 Y2 aracı: ham günlük satırı rapora/kanıta sızmaz (pozitif kontrol: bilerek kopyalayan mutant kırmızı).
- [ ] D3 temiz klonda `kapilar` rc=0 · [ ] D4 CI yeşili (Linux + Windows + kor-kapi) etiketsiz `main` push'u SONRASI ölçülür; boşken hakemlik TESLİME UYGUN DİYEMEZ.

## TESLİM
- [ ] Cowork hakemlik (temiz klon + D5 rastgele 1 beyan) · [ ] README×2 · [ ] etiket (hakemlikten SONRA) + Release gövdesi = CHANGELOG · [ ] claude.ai yükleme + kabul ölçümü · [ ] saha: Saha-2 sahibi sunucu kanıtı verirse olay izi kipiyle gerçek koşu (vermezse `ATLANDI: kanıt yok`).

## Sonuç
—
