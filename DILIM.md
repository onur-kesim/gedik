# DILIM — gedik v2.14.3: kırmızı CI'ı düzelt + Release'i yeşile bağla · açıldı: 2026-12-08 (O40 Cowork) · aşama: YAPIM · sürüm dilimi: EVET (yama) · K2 son gün: 2026-12-15 · KİLİTLİ: 2026-12-08 (Onur "b")
Dayanak: DURUM karar günlüğü 2026-12-08 (v2.14.2 CI KIRMIZI, kök Code'ca ölçüldü; Onur kararı (b): etiket TAŞINMAZ, force-push YOK, yeni yama). Önceki dilim v2.14.2: ürün (zip/skill) sağlam, claude.ai gerçek kabul PASS, saha tekrarı PASS; kapılar kırmızı → T1 sağlanmadı, README'de yazılı.
Kök (ölçüldü): (1) `saha_oynat.py:206` `_calisma/`'yı oluşturmadan `mkdtemp(dir=REPO/"_calisma")`; `_calisma/` gitignore'lu → temiz checkout'ta yok → öz-test çöker. Yerelde klasör hep vardı. (2) `release.yml` etikette `kapilar`'dan BAĞIMSIZ koşar → kırmızı CI ile Release açıldı. (3) Hakemlik "CI ÖLÇÜLEMEDİ" ile TESLİME UYGUN dedi (Cowork python 3.10, `kapilar.py` tam koşamıyor).
İŞ BÖLÜMÜ: YAP + koşum = Claude Code · hakemlik + README×2 = Cowork · etiket + push = Onur. Eşzamanlı oturum: Cowork yalnız kendi dosyalarını `git add <yol>` ile ekler (`-am` YOK).

## YAP
- [x] Y1 `_calisma/` varsayımı: kapıların çağırdığı her `mkdtemp`/yazma öncesi `mkdir(exist_ok=True)`; tek ortak yardımcıya bağlanır (dört kopya değil). Kabul: TEMİZ KLONDA (`git clone` → `_calisma/` yok) `python -B araclar/kapilar.py` rc=0.
- [x] Y2 ÖNLEM (yeni sınıf: "yerelde geçen, temiz makinede kırılan" + "kırmızıyla yayın"): `release.yml` Release'i ancak aynı commit'te `kapilar` (Linux) YEŞİLken açar (`needs:` ya da `workflow_run` + sonuç denetimi); kırmızıda Release açılmaz, iş kırmızı biter. Pozitif kontrol: kasıtlı kırmızı kapıyla deneme etiketinde (ör. `v0.0.0-deneme`, sonra silinir — silme Onur) Release AÇILMAZ; ya da `act`/yerel eşdeğeriyle gösterilir, gösterilemezse ÖLÇÜLEMEDİ yazılır.
- [x] Y3 (saha bulgusu 12-08) `bulgu_kapisi.py` öz-testi sistem geçici dizinine yazıyor (`tempfile.TemporaryDirectory()`, :324) — v2.14.1 Y5 ilkesine aykırı; çalışma dizini verilmişse onu, verilmemişse çağıranın `_calisma/`'sını kullanır. Zip'ten açılmış dizinde `--pozitif-kontrol` yine KAPI GÖRÜYOR.
- [x] Y4 Sürüm 2.14.3 dört yerde + CHANGELOG; kilit + çeviri + `kapilar.py --pozitif-kontrol` + iç ad 0.

## DOĞRULA (mekanik; eşikler `_calisma/saha_2143/esikler.md`'ye koşudan ÖNCE)
- [x] D1 temiz klonda kapilar rc=0 (Windows) + mutant: Y1 geri alınınca temiz klonda rc≠0.
- [x] D2 Y2 pozitif kontrol (etiket YOK: fixture + mutant + canlı GitHub verisi; gerçek etiket koşusu ÖLÇÜLEMEDİ) · [x] D3 Y3: `%TEMP%`/`/tmp`'de koşu öncesi/sonrası gedik girdisi farkı 0, zip'ten açılmış dizinde de.
- [ ] D4 **CI yeşili ÖLÇÜLDÜ** (Linux + Windows + kor-kapi) — ETİKETSİZ `main` push'u SONRASI (Onur "push et", etiket YOK) `gh run list`; bu kutu boşken hakemlik "TESLİME UYGUN" DİYEMEZ (bu dilimde kural; bir kez daha ısırırsa kalıcı).

## TESLİM
- [ ] Cowork hakemlik (temiz klonu kendim de kurup ölçerim; D4 yeşili görülmeden hüküm yok; D5 rastgele 1 beyan) · [ ] README×2 (v2.14.2 kırmızısı + v2.14.3) · [ ] etiket (hakemlikten SONRA) + Release + dört sayı (Onur "push et") · [ ] claude.ai'ye 2.14.3 zip + eşitlenen sürüm ölçümü (Cowork).

## Sonuç
YAP: Y1–Y4 [x] (commit `d2bdf11`; sürüm 2.14.3, kilit 146 DEĞİŞMEDİ; zip +1 dosya `calisma_yeri.py` = 47/`araclar/` 13). DOĞRULA (mekanik, yerel Windows + Git Bash; eşikler `esikler.md` SHA `525a6598…` koşudan ÖNCE; KRITER "v2.14.3"): **D1 + D2 + D3 SAĞLANDI.** Eski davranış KIRMIZI: temiz klonda `kapilar.py` rc=1; `bulgu_kapisi` izleyici altında 1 kayıt; eski `release.yml` 2 ihlal. Yeni: temiz klonda `kapilar.py` rc=0 (+ `--pozitif-kontrol`, `--yigin` rc=0), mutant (yardımcıda mkdir yok) rc=1, ham `mkdtemp` mutantı FAIL; `surum_kapisi` 15 fixture + 5 mutant + 6 bozuk `release.yml`; canlı veri: `c43c828` KIRMIZI, `a55ffc3`/`6d602cd` YEŞİL, olmayan SHA OLCULEMEDI; `bulgu_kapisi` depodan ve zip'ten 0 sistem-temp kaydı, `%TEMP%` farkı 0. Kapsam dışı ölçüldü: `php_oz_*` 2533 kayıt (`--pozitif-kontrol`), `php_kapisi --hedef` 0. **D4 (CI yeşili) AÇIK:** etiketsiz push Onur'da; hakemlik "TESLİME UYGUN" D4 görülmeden DİYEMEZ. Üreten = ölçen → ben demem.
