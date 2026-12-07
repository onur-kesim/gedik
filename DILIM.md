# DILIM — gedik v2.14.1: saha düzeltmeleri (saha-1, 2026-12-07) · açıldı: 2026-12-07 (O40 Cowork) · aşama: YAPIM · sürüm dilimi: EVET (yama) · K2 son gün: 2026-12-14 · KİLİTLİ: 2026-12-07 (Onur "başla" dedi; YAP O40 Code'da)
Dayanak: `_calisma/saha/saha-1-2026-12-07.md` (9 kusur) + O40 ölçümü (kusur 1 kökü, DURUM karar günlüğü 2026-12-07 O40). Önceki dilim v2.14.0 YAYINDA; sonucu README/CHANGELOG/DURUM'da, git geçmişinde `DILIM.md`.
Karar önerisi (Cowork O39–O40): saha güvenlik çekirdeği tuttu (canlı aktif 0, barındırma kapısı, iz 1177/1177); bu dilim YALNIZ doğruluk ve iz kusurlarını kapatır, yeni özellik yok. KAPSAM DIŞI (sonraki sürüm): 2 (php_olc yalnız `.htaccess` adı), 5 (JSON konumu çelişkisi), 8 (php_kapisi dışlama/süre).
İŞ BÖLÜMÜ: YAP + fixture + koşum = Claude Code · hakemlik + README×2 = Cowork · etiket + push + claude.ai yüklemesi = Onur.

## YAP
- [x] Y1 (kusur 1, dağıtım) Kök ÖLÇÜLDÜ: eşitlenen kopya claude.ai "My Uploads" hesap yüklemesi (`account_uploads`, yükleme 2026-09-28, `plugin.json` 2.4.0); yeniden başlatma ya da marketplace önbelleği DEĞİL. (a) `release.yml` her etikette yüklemeye hazır `gedik-<sürüm>.zip` (kök = eklenti kökü, `_calisma`/`.github` hariç) üretip Release'e ekler; (b) `SKILL.md` §3 rapor başlığına kilitli satır: **"gedik sürümü: <x.y.z>"** (dört yer kapısı bu satırı da tutar) — bayat kopya raporun ilk satırında görünür; (c) claude.ai yükleme doğrulaması (O40 ölçüldü, v2.14.0 zip REDDEDİLDİ): eklenti açıklaması ≤500 (533 idi), SKILL.md `description` ≤1024 (EN 1111, TR 1109) — depodaki üç alan `_calisma/gedik-2.14.0-yukleme.zip`'teki kısaltılmış metinlerle eşitlenir, `kapilar.py`'ye bu üç sınır + pozitif kontrol eklenir; (d) README×2 kurulum: "claude.ai'ye yüklenen kopya kendiliğinden güncellenmez; her sürümde Release'teki zip yeniden yüklenir".
- [x] Y2 (kusur 4, DUR yanlış alarmı) `pasif-denetim.md` §(d): kaynak türü URL'nin YOLUNDAN belirlenir, sorgu (`?ver=`) atılır; türler: sayfa · `.js` · `.css` · font (`.woff2?`/`.ttf`/`.otf`) · görsel (`.png`/`.jpe?g`/`.gif`/`.svg`/`.webp`/`.ico`) · `.map`/JSON · düz metin · XML. Örnek akış + `aktif-denetim.md` `req.sh` aynı tanımı kullanır.
- [x] Y3 (kusur 3, engel imi) "One moment, please" ve `Server` başlığı sapması: önce BİRİNCİL kaynaktan (sağlayıcı belgesi ya da gerçek engel sayfası örneği) doğrula; doğrulanırsa (c)'ye im olarak eklenir, doğrulanamazsa EKLENMEZ ve README sınırı "ÖLÇÜLEMEDİ" olarak yazılır. Tahminle im eklenmez.
- [x] Y4 (kusur 7, kör kapı) `ic_ad_kapisi.py` ATLANDI (liste yok / `git ls-files` başarısız) çıkış **2** (iki kip); `kapilar.py` 2'yi "ÖLÇÜLEMEDİ" yazar, PASS saymaz. CI etkilenmez (liste `_calisma`'da, CI çağırmıyor — O40 ölçüldü).
- [x] Y5 (kusur 6+9, sahibin makinesinde iz) çalışma dizini `${TMPDIR:-/tmp}/gedik-<id>` → denetlenen projenin `_calisma/gedik-<id>/` (yoksa açılır, içine `*` içeren kendi `.gitignore`'u — v2.14.0 Y5 ilkesi); skill metnindeki her `python` çağrısı `-B` (ya da `PYTHONDONTWRITEBYTECODE=1`); "koşu bitince silinir" cümlesi silme izni yoksa "silinemedi: <yol>" kilitli cümlesiyle raporlanır.
- [x] Y7 (O40 bağımsız sayımda bulundu: aktif günlükte hedef sütunu yok, yerel kopyada düz `curl`) `aktif-denetim.md` §4: yerel istekler yalnız `yerel.sh` ile — taban `http://127.0.0.1:<port>` sabit, host 127.0.0.1/localhost/::1 dışıysa ve `-x`/`--proxy`/`--resolve`/`--connect-to` varsa istek ATILMAZ, satır "reddedildi"; §2 günlüğe `hedef` sütunu (canlı + yerel), satır istekten ÖNCE yazılır; §5 kapanış: yerelde loopback dışı hedef 0, canlıda kapsam dışı hedef 0 (betikle sayılır). Kilit + çeviri.
- [x] Y6 Sürüm 2.14.1 dört yerde + CHANGELOG [2.14.1]; kilit + çeviri kapısı + `kapilar.py --pozitif-kontrol` + lint + iç ad 0.

## DOĞRULA (yalnız yerel fixture; eşikler `_calisma/saha_2141/esikler.md`'ye koşudan ÖNCE; model koşusu YOK — mekanik)
- [ ] P0 mutant: her Y için eski davranışı geri getiren mutant KIRMIZI.
- [ ] D1 fixture dizisi sayfa → `.js?ver=1` (`application/javascript`) → `.css?ver=1` → `.woff2` → `.png`: DUR 0; ardından gerçek im taşıyan 200 sayfa: DUR 1 ve sonraki istek 0.
- [ ] D2 `ic_ad_kapisi.py` liste yokken iki kipte çıkış 2; `kapilar.py` satırı "ÖLÇÜLEMEDİ".
- [ ] D3 kapılar `-B` ile koşunca yeni `__pycache__` 0; örnek akış koşusunda `${TMPDIR:-/tmp}` altında dosya 0.
- [ ] D5 `yerel.sh`'e canlı host, `-x` ve `--resolve` verilir: istek 0, satır 3/3 "reddedildi" + `hedef` dolu; yanıtsız istekte de `hedef` dolu; korumasız mutant KIRMIZI.
- [ ] D4 Release zip'i (yerelde `release.yml` adımıyla üretilen): açılınca `plugin.json` sürümü = etiket, `_calisma` üyesi 0.

## TESLİM
- [ ] Saha tekrarı (Onur onayı 2026-12-07 O40): saha-1 canlı YALNIZ pasif, n=1, ≤23 GET, aktif 0 — `.js?ver=`'de DUR 0 · rapor ilk satırı "gedik sürümü: 2.14.1" · yeni `/tmp` dosyası 0 · yeni `.pyc` 0 (koşum saha-1 Code oturumunda, günlükler orada kalır).
- [ ] Cowork hakemlik (D1–D4 kendi betiğimle; D5 rastgele 1 beyan) · [ ] README×2 · [ ] `v2.14.1` etiketi + Release (gövde ilk ekran "NOT delivered", CHANGELOG ham değil) + dört sayı; push ve claude.ai'ye zip yüklemesi: Onur.

## Sonuç
—
