# DILIM — gedik v2.16.1: şerit D sabit sürüm kalıntıları + 400 satır tavanı + imzasız fixture (+ Saha-2, kanıt gelirse) · açıldı: 2026-12-14 (O47 Cowork) · YAPIM · yama dilimi (patch) · KİLİTLİ: 2026-12-14 22:25 (Onur "başla") · K2 son gün: 2026-12-21
Dayanak: Onur kararı 2026-12-14 22:12–22:14 (karar günlüğü). Ölçüm 2026-12-14 22:20 (O47 Cowork, `device_bash`, HEAD `0f3efba` = `origin/main`, çalışma ağacı temiz):
- `grep -rnoE 'CVE-20[0-9]{2}-[0-9]+' skills/` → **10** (TR 5 + EN 5): D8.6 üç kimlik (TR :172 / EN :183), D9.8 iki kimlik (TR :209 / EN :220). Sabit sürüm aralığı şerit D'de 6 + 6 (D9.8 `>=0.2.54 <2.1.163`, `<0.1.22`, `<0.39.1`; D9.9 `<2.1.179`, `<0.146.0`; TR :209–210 / EN :220–221); GHSA kimliği 1 + 1. `kod-inceleme-guvenlik.md` TR :219 / EN :234 `4.6.2` eşiği SINIF kuralıdır (NemesIIS ön koşulu): kapsam DIŞI.
- `wc -l araclar/*.py`: `koruma_kapisi.py` **400** · `gunluk_tara.py` 399 · `surum_kapisi.py` 399 · `dotnet_fixture.py` 399 · `kapilar.py` 398 (tavan 400).
- `araclar/olay_fixture.py` sha256 `f7e5adfd…906315f43` = Kaspersky dosya istisnasındaki değer.
İLKE (değişmez): yama: kullanıcıya görünen davranış DEĞİŞMEZ · sabit CVE/KB/sürüm tablosu YOK, "üreticinin advisory'si / tarayıcı çıktısı" yazılır · sentetik webshell satırı diske harfi harfine YAZILMAZ (kod, belge, taslak, commit mesajı) · salt-okuma.
İŞ BÖLÜMÜ: YAP + koşum = Claude Code · hakemlik + README×2 = Cowork · etiket + push = Onur. Cowork yalnız `git add <yol>`.

## YAP (skill maddeleri TR+EN)
- [ ] Y1 **Şerit D sınıf tarifi:** D8.6 + D9.8 + D9.9'daki CVE/GHSA kimlikleri ve sürüm aralıkları çıkar; yerine "ürün/SDK/action sürümü üreticinin advisory'si ya da tarayıcı çıktısıyla eşlenir; ezber eşik YASAK; eşlenemezse ÖLÇÜLEMEDİ + sebep". Kilit sayısı önce/sonra ölçülür; değişen/silinen kilitli cümle CHANGELOG'da adıyla (B2). `ceviri_kapisi.py` TESLİME UYGUN.
- [ ] Y1b **Kural mekanikleşir:** bir kapı `skills/` altında CVE/GHSA kimliği sayısı 0 ve şerit D'de `<`/`>=` + `x.y.z` sürüm eşiği 0 ister (sınıf eşiği `4.6.2` kapsam dışı, desenle ayrılır); pozitif kontrol: tek kimlik eklenmiş kopya KIRMIZI.
- [ ] Y2 **400 tavanı:** yukarıdaki beş dosya davranış değişmeden bölünür, her parça ≤ 350 satır. Önce = sonra: öz-test vaka sayısı (sayıyla), `kapilar.py` satır adları ve sonuçları, 15 kapının `--pozitif-kontrol` rc 0. Yeni modüller lint listesinde üç yerde eşit (`proje.toml`, `CLAUDE.md`, README×2); zip `araclar/` kapanışı yeniden ölçülür (14 → n, sebebi yazılı).
- [ ] Y3 **İmzasız fixture:** `olay_fixture.py`'deki sentetik PHP shell metni dosyada parçalı tutulur, yalnız çalışma anında `_calisma/` altında birleşir. Kabul: (a) çalışma ağacında ve zip'te birleşik dizgi 0 (denetim betiği dizgiyi parçalardan kurar, kendisi imzasız); (b) olay izi altın kümesi önce = sonra (kirli 9/9 FOUND, temiz 0, girdisiz NOT_MEASURED, mutantlar KIRMIZI); (c) Kaspersky AÇIK Windows'ta yeni dosya (yeni SHA, dosya istisnası kapsamı dışında) `araclar/` altında ≥ 10 dk silinmez. Kaspersky dosya istisnasını silmek Onur'un kararı (`_calisma` istisnası kalır).
- [ ] Y4 Sürüm 2.16.1 dört yerde + CHANGELOG `[2.16.1]` etiketten ÖNCE (ilk ekran "Bu sürümde HAYIR"); iç ad 0.

## DOĞRULA (eşikler `_calisma/saha_2161/esikler.md`'ye koşudan ÖNCE, SHA ile)
- [ ] D1 P0: `0f3efba`'da Y1b kapısı KIRMIZI (10 kimlik), Y2 ölçümü 5 dosyayı ≥ 398 gösterir, Y3(a) denetimi birleşik dizgiyi bulur.
- [ ] D2 Mutant: CVE kimliğini geri yazan · birleşik dizgiyi diske yazan · bölünen bir modülde tek satır bozan mutant → her biri KIRMIZI.
- [ ] D3 Temiz klon tam `kapilar.py` rc 0: Linux (WSL2) root + root olmayan; Windows **Kaspersky AÇIK** (Y3'ün asıl kanıtı).
- [ ] D4 CI 3/3 yeşil (kapilar Linux + kapilar-windows + kor-kapi), etiketsiz `main` push'u SONRASI.

## SAHA (koşullu, dilimi bekletmez)
- [ ] S1 Saha-2 sunucu kanıtı (shell yolu + oluşturulma zamanı + öncesindeki erişim günlüğü) gelirse olay izi + `gunluk_tara.py` gerçek koşusu (shell ÇALIŞTIRILMAZ/açılmaz); gelmezse `ATLANDI: kanıt yok`.

## BÖLME (K2)
7. günde bitmezse Y1 + Y1b + Y4 v2.16.1 olarak çıkar; Y2/Y3 v2.16.2 dilimi olur. Kapsam KESİLMEZ, ertelenir.

## TESLİM
- [ ] Cowork hakemlik (temiz klon Linux root + root olmayan; CI'yı görmeden TESLİME UYGUN YOK; D5 rastgele 1 beyan) · [ ] README×2 · [ ] etiket hakemlikten SONRA + Release gövdesi = CHANGELOG · [ ] claude.ai yükleme + kabul ölçümü (zip'i `_calisma/`ye Cowork koyar).

## Sonuç
(boş)
