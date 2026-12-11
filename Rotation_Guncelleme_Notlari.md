# Rotation Güncelleme Notları (toplu güncelleme bekliyor)

Durum: PunchChanger V16, State Machine V4, Punch_Unloading V6 ve
Punch_DraggUnload V7 kullanıcının CODESYS projesine aktarıldı; Relocate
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

## Punch_Unloading V6 (CODESYS'e aktarıldı, makine doğrulaması bekliyor)
- Güncel kullanıcı kodu temel alındı. U27 sonrası DR çıkarılmış konumda kalır;
  U28'de Z orta konuma gider, ilave DR backoff yapılmadan DX hizalanır.
  Rotation Arm'a DR yerleştirmesinde hız `[2]`, mesafe `[5]` kullanılır.
- Punch serbest bırakılırken arm kılavuz kilidi korunur. Shuttle pickup sonrası
  warehouse yönüne geçip Z `< Retain_ZParameters[8]` koşulunu sağladığında
  arm kilidi açılır ve W 180° dönüşü başlar. Arm kilitlenmeden Done verilmez.
- W 0° ve arm kilit sensörleri doğrulandığında, unload satırının fiziksel
  kimliği doğrulanarak `PFields_Old[,8]` `'0'` yapılır. Hatalı kimlikte
  rotation tamamlandı sinyali verilmez ve FB hata ile durur.
- Kullanıcı isteğiyle `Punch_Lock_Sim` bypass'ı korunur; TRUE olduğunda punch
  kilit sensörü gelmeden işlem ilerleyebilir. Gerçek makine kullanımında
  simülasyon durumunun uygunluğu ayrıca doğrulanmalıdır.
- Punch arm/Shuttle üzerindeyken eski satır konumu abkantı göstermeye devam
  eder. Kullanıcı kararıyla mevcut Abort/yeniden başlatma davranışı korunur;
  ek operatör onayı kilidi veya otomatik toparlanma uygulanmaz. Kesintiden
  sonra fiziksel konum, yön ve kayıtlar yeniden başlatılmadan önce operatörce
  doğrulanmalıdır. Diğer güvenlik kontrolleri de henüz tamamlanmadı. CODESYS
  ve makine doğrulaması yapılmadı; makinede kullanmayın.

## Punch_DraggUnload V7 (CODESYS'e aktarıldı, makine doğrulaması bekliyor)
- Kullanıcının paylaştığı güncel V6 temel alındı. Rotation gereken punch,
  U28'de Z ile `[11]` orta konumuna sürüklenir; sırasıyla pin2 içeri,
  punch kilidi, pin1 içeri ve shuttle safety uygulanır. Geri alımda pin1
  dışarı, punch kilidi açma, pin2 dışarı ve Z ile drawer'a drag sırası korunur.
- İki yeni shuttle state'i: `PUNLDRG_U28_Z_TO_ROT_MIDDLE_REQ` ve
  `PUNLDRG_U28_Z_TO_ROT_MIDDLE_WAIT`.
- Unload ve ATC rotation değeri ile fiziksel kayıt başlangıçta doğrulanır.
  W 0°, arm iki kilit sensörü ve punch kilidi doğrulandığında fiziksel yön
  `PFields_Old[,8] := '0'` yapılır; kayıt uyuşmazlığı hatayla durdurur.
- W dönüşü, punch drawer Z konumuna ulaştıktan sonra ve Z kesinlikle
  `Retain_ZParameters[8]` altında olduğunda başlatılır. Drawer hedefi bu
  koşulu sağlamazsa FB bekler; sınır makinede doğrulanmalıdır. Arm 180°'de
  kilitlenmeden sonraki puncha veya Done'a geçilmez.
- Abort/yeniden başlatma davranışı korunur; punch arm/Shuttle üzerindeyken
  otomatik toparlanma yoktur. Tam PLC çevrimi ve makine güvenlik doğrulaması
  yapılmadan makinede kullanılmamalıdır.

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
