# Rotation Güncelleme Notları (toplu güncelleme bekliyor)

Durum: PunchChanger V16 ve State Machine V4 kullanıcının CODESYS projesine
aktarıldı; Relocate
V21 ve hareket FB'lerinin rotation entegrasyonu henüz yapılmadı. Taslakları
mevcut FB'lerle makinede kullanmayın.

## PunchChanger V16 taslağı
- `PFields[,8]` istenen, `PFields_Old[,8]` kayıtlı fiziksel yön olarak kullanılır.
  Dolu punch kayıtlarında yalnız `'0'` ve `'1'` kabul edilir; boş veya geçersiz
  fiziksel yön otomatik olarak orijinal yön sayılmaz.
- Aynı punch önce aynı yönle, gerekirse farklı yönle eşleştirilir. Drag slot
  sırası fiziksel kaynakların yeniden eşleşmesini gerektirebilir. Eski ve yeni
  yönler sırasıyla keep ve keep-new listelerinde korunur; farklı yönlü keep
  Relocate listesine de eklenir.
- Her iki unload yolunda da ATC unload listesinin 8. sütununa ilgili fiziksel
  punch'ın eski yönü yazılır. PunchChanger `PFields_Old` fiziksel yönünü yazmaz.
- V16'nın yeni eşleştirmesi henüz mevcut State Machine V3, Relocate V20 veya
  hareket FB'lerine uyumlu değildir. Özellikle yalnız yön değişimi Relocate'e
  yönlendirilmeli, hareket ve kesinti/toparlanma kayıtları tamamlanmalıdır.

## State Machine V4 taslağı
- Direct veya drag keep punch'ın fiziksel ve hedef rotation değerleri farklıysa
  ya da değerlerden biri geçersizse Relocate'e yönlendirilir. Diğer öncelikler
  korunur; örneğin varsa önce direct unload çalışır.
- Relocate Done verdiğinde keep listelerinde rotation farkı veya geçersiz yön
  kalmışsa hata kilitlenir ve sonraki iş başlatılmaz. V21, fiziksel işlemleri
  doğrulayıp keep listesini güncelledikten sonra Done vermelidir. Bu kontrol
  tek başına fiziksel doğrulama değildir.

## Donanım kuralı
- Punch'ın arm'a kilitlenmesi: `Rotation_Arm_Punch_Lock_Valve` / `Rotation_Arm_Punch_Unlock_Valve`, sensör `Punch_Locked_on_Rotation_Arm`.
- Arm 0°/180° kılavuz pimleri ve arm kilidi: `Rotation_Arm_Locking_Valve` / `Rotation_Arm_Unlocking_Valve`.

## Madde 1 — PunchChanger V15 → V16: DraggUnload rotation kaynağı (KRİTİK)
- V15 rotation bilgisini `Retain_UnloadPunchList[,8]` içine koyuyor (`PFields_Old[,8]` kopyası).
- `Punch_DraggUnload` V6 bunu `Retain_DragPunchList[,8]` alanına kopyalıyor, ancak rotation kararını `Retain_ATCDragPunchList[Current_PunchIndex,8]` alanından veriyor (`v6_Punch_DraggUnload.txt:1276–1279`).
- `Retain_ATCDragPunchList`, `Retain_ATCUnloadPunchList` üzerinden hazırlanıyor; eski V15 bu listenin 8. sütununu doldurmuyordu.
- Sonuç: dışarıdan başka yazma yoksa rotation '1' olsa bile V6 değeri boş görür ve rotasyonsuz unload yoluna geçer. Takılma değil, fiziksel yönün yanlış işlenmesi riski.
- V16'nın iki unload oluşturma yolunda `Retain_ATCUnloadPunchList[c,8]`,
  ilgili fiziksel kaydın `PFields_Old[,8]` değeriyle doldurulur.
- Doğrulama: Python testi (ATC liste sütun 8) + fiziksel test (rotasyonlu punch drag unload).

## Madde 2 — Loading V2 ve DraggLoad V2: teslimde punch lock komutu eksik
- Rotasyonlu teslimde yalnız `Rotation_Arm_Locking_Valve := TRUE` komutlanıyor ve `Punch_Locked_on_Rotation_Arm` bekleniyor (`v2_Punch_Loading.txt:1482–1488`, `v2_Punch_DraggLoad.txt:1471–1477`).
- Yapılacak: teslimde `Rotation_Arm_Punch_Lock_Valve := TRUE`, `Rotation_Arm_Punch_Unlock_Valve := FALSE` komutlanmalı; arm kilit valfi karıştırılmamalı.
- Engine geri alma kısmı (`Unlock_Valve := TRUE`, `Lock_Valve := FALSE`) doğru görünüyor.
- Referans (doğru olan): `v5_PuncUnloadig.txt:1509–1515`, `v6_Punch_DraggUnload.txt:1306–1311`.

## Madde 3 — Sensör / simülasyon doğrulaması
- `Punch_Lock_Sim` alternatifinin gerçek sistemde davranışı kontrol edilecek.

## Madde 4 — Relocate (entegrasyon bekliyor)
- V20, rotasyonlu drag için `UNSUPPORTED: drag rotation not verified` hatası veriyor (`v20_Punch_Relocate.txt:1347–1353`); SubDragg FB'ler `Invalid snapshot or rotation` veriyor. Rotasyonlu drag tasarımı sonra.

## Madde 5 — Dokümantasyon
- `v1_Project_Context.md` rotation yaşam döngüsü bilgisi ile güncellenecek.
