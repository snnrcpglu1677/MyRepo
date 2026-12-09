# Rotation Güncelleme Notları (toplu güncelleme bekliyor)

Durum: Sadece madde çıkarma aşaması. Kod henüz değiştirilmedi.

## Donanım kuralı
- Punch'ın arm'a kilitlenmesi: `Rotation_Arm_Punch_Lock_Valve` / `Rotation_Arm_Punch_Unlock_Valve`, sensör `Punch_Locked_on_Rotation_Arm`.
- Arm 0°/180° kılavuz pimleri ve arm kilidi: `Rotation_Arm_Locking_Valve` / `Rotation_Arm_Unlocking_Valve`.

## Madde 1 — PunchChanger V15 → V16: DraggUnload rotation kaynağı (KRİTİK)
- V15 rotation bilgisini `Retain_UnloadPunchList[,8]` içine koyuyor (`PFields_Old[,8]` kopyası).
- `Punch_DraggUnload` V6 bunu `Retain_DragPunchList[,8]` alanına kopyalıyor, ancak rotation kararını `Retain_ATCDragPunchList[Current_PunchIndex,8]` alanından veriyor (`v6_Punch_DraggUnload.txt:1276–1279`).
- `Retain_ATCDragPunchList`, `Retain_ATCUnloadPunchList` üzerinden hazırlanıyor; V15 bu listenin 8. sütununu doldurmuyor (yalnız 1–6 ve 12; `v15_PunchChanger.txt:483–489`, `1274–1280`).
- Sonuç: dışarıdan başka yazma yoksa rotation '1' olsa bile V6 değeri boş görür ve rotasyonsuz unload yoluna geçer. Takılma değil, fiziksel yönün yanlış işlenmesi riski.
- Yapılacak: V15'te `Retain_ATCUnloadPunchList[c,8]` değerini `PFields_Old[,8]` (rotation) ile doldurmak (iki yerde: 483–489 ve 1274–1280; `PunchRotation` karşılığı veya doğrudan eski rotation). Alternatif: V6'da kararı `Retain_DragPunchList[,8]`'den vermek. Karar: PunchChanger tarafında çözülecek.
- Doğrulama: Python testi (ATC liste sütun 8) + fiziksel test (rotasyonlu punch drag unload).

## Madde 2 — Loading V2 ve DraggLoad V2: teslimde punch lock komutu eksik
- Rotasyonlu teslimde yalnız `Rotation_Arm_Locking_Valve := TRUE` komutlanıyor ve `Punch_Locked_on_Rotation_Arm` bekleniyor (`v2_Punch_Loading.txt:1482–1488`, `v2_Punch_DraggLoad.txt:1471–1477`).
- Yapılacak: teslimde `Rotation_Arm_Punch_Lock_Valve := TRUE`, `Rotation_Arm_Punch_Unlock_Valve := FALSE` komutlanmalı; arm kilit valfi karıştırılmamalı.
- Engine geri alma kısmı (`Unlock_Valve := TRUE`, `Lock_Valve := FALSE`) doğru görünüyor.
- Referans (doğru olan): `v5_PuncUnloadig.txt:1509–1515`, `v6_Punch_DraggUnload.txt:1306–1311`.

## Madde 3 — Sensör / simülasyon doğrulaması
- `Punch_Lock_Sim` alternatifinin gerçek sistemde davranışı kontrol edilecek.

## Madde 4 — Relocate (sonraya bırakıldı)
- V20, rotasyonlu drag için `UNSUPPORTED: drag rotation not verified` hatası veriyor (`v20_Punch_Relocate.txt:1347–1353`); SubDragg FB'ler `Invalid snapshot or rotation` veriyor. Rotasyonlu drag tasarımı sonra.

## Madde 5 — Dokümantasyon
- `v1_Project_Context.md` rotation yaşam döngüsü bilgisi ile güncellenecek.
