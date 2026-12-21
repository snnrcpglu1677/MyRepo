# Rotation Güncelleme Notları (toplu güncelleme bekliyor)

**Tarihsel not:** Aşağıdaki sürüm ve taslak durumları hazırlandıkları döneme
aittir. Güncel Relocate V23/alt FB entegrasyonu için
`Punch_Relocate_V23_Entegrasyon.txt`, Python test kapsamı için
`Punch_Ardisik_Program_Test_Raporu.md` esas alınmalıdır.

Durum: PunchChanger V16, State Machine V4, Punch_Unloading V6,
Punch_DraggUnload V7 ve Punch_DraggLoad V3 kullanıcının CODESYS projesine
aktarıldı. Relocate V21 planlayıcısı taslaktır; hareket FB'leriyle rotation
entegrasyonu henüz yapılmadı. Taslakları makinede kullanmayın.

## Punch_Loading V8 (taslak)
- Direct yükleme öncesinde fiziksel `PFields_Old` kayıtlarıyla iki yandaki
  5 mm alan incelenir. Gerekirse ±2 mm'den takılıp final Z'ye kaydırılır;
  iki taraf doluysa uygun, en az punch içeren zincir ±5 mm açılır ve yeni
  punch sonrasında ters sırada geri alınır. Eşitlikte sol taraf seçilir.
- `Z[9]` ve `Z[18]` kanal sınırları olarak kullanılır. Hedef ve süpürülen
  punch genişlikleri ile zincir açma/geri alma yolu kontrol edilir. Geçersiz
  plan, dolu hedef kayıt satırı veya değişen envanter `LoadError` üretir.
  Warehouse hazırlığı ancak geçerli plan sonrasında başlayabilir.
- Direct komşuda DX `P8`, drag komşuda DX `P7`; DR başlangıç `P6`,
  drag kaydırmada `P3` ve ardından `P6` kullanılır. Kanal içi Z hızı
  `Z[1] * Z[2] / 100` olur. Komşu Z hedefine varınca fiziksel kayıt
  güncellenir; zincir geri alınmadan ve arm 180° kilitlenmeden Done verilmez.
- Ayrı clamp açık sensörleri yoktur: kullanıcıdaki mevcut yöntemle süre ve
  iki `Clamp_Ok` sinyalinin FALSE olması kullanılır. Bu durum, clamp'lerin
  fiziksel olarak tamamen açıldığını bağımsız şekilde kanıtlamaz.
- `Punch_Loading_SubStates_V8.txt` eşleşen enumdur; numaralar değişmiştir.
  Eski retain/persist state değerleriyle aktif veya yarım çevrime geçilmez;
  güncelleme öncesinde güvenli idle/reset ve fiziksel durum kontrolü gerekir.
- Kesinti/abort sonrası otomatik fiziksel toparlanma eklenmedi; ara konumda
  fiziksel punch ile kayıt ayrışabilir. Yeniden başlamadan fiziksel durum ve
  kayıtlar doğrulanmalıdır. CODESYS derlemesi, tam PLC çevrimi, makine ve
  güvenlik doğrulaması yapılmadı; bu taslağı makinede kullanmayın.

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

## Punch_Unloading V7 (taslak)
- Arm'a DR yerleştirmesinden önce punch unlock komutlanır ve kilit sensörü
  FALSE beklenir. Yerleştirme sonrası pin2 içeri, punch lock, pin1 içeri sırası
  uygulanır; mevcut `Punch_Lock_Sim` bypass'ı korunur.
- Arm'dan alımda DR `pDrawerParam5`, dönüş sonrası DX safety `DX[3]` kullanılır.
  Rotation safety için DR[8] korunur.
- Clamp OFF için süreye ek olarak üst ve alt clamp sensörleri FALSE beklenir.
  Pres'ten çıkarma sonrası clamp ON sırasında taşınan punch'ı tutmak için
  pin2 dışarıda kalır.
- Son çekmece kayıt/sayaç güncellemesi ve kesinti/toparlanma davranışı
  değiştirilmedi. CODESYS ve fiziksel makine doğrulaması yapılmadı.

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

## Punch_DraggUnload V8 (taslak)
- U28'de press clamp ON sonrasında süreyle birlikte hem üst hem alt clamp
  sensörü beklenir. Pause, Reset ve hata davranışı değiştirilmedi.
- CODESYS ve fiziksel makine doğrulaması yapılmadı.

## Punch_DraggLoad V3 (CODESYS'e aktarıldı, makine doğrulaması bekliyor)
- Güncel V2 temel alındı. Arm'a teslim: pin2 içeri, punch kilidi, pin1
  içeri; geri alım: pin1 dışarı, punch kilidi açma, pin2 dışarı.
- Arm kılavuz kilidi ve W 180° dönüşü, shuttle press yönüne geçerken
  Z actual kesinlikle `Retain_ZParameters[9]` üzerindeyse başlar. Hedef
  bu sınırı geçmezse tamamlanma bekler; sınır makinede doğrulanmalıdır.
- Drawer'dan alınan punch'ın yönü `0` kabul edilir; W 0° ve kilit
  sensörleri doğrulandığında FB içindeki fiziksel yön `1` olur.
  `PFields_Old` ancak punch abkanta takılınca, yön hedefle eşleşirse ve
  hedef satır boşsa güncellenir; dolu satır hata ile korunur.
- Kesinti/Abort sonrası arm veya Shuttle üzerindeki punch için otomatik
  toparlanma yoktur. Tam PLC çevrimi ve makine güvenlik doğrulaması
  yapılmadan makinede kullanılmamalıdır.

## Punch_DraggLoad V4 (taslak)
- L13 öncesi üst ve alt clamp OFF, arm punch unlock komutlanır; iki clamp
  sensörü ve punch lock sensörü FALSE olmadan Z/DR hareketi istenmez.
- L16 clamp OFF, süre ve mevcut koşullara ek olarak üst clamp sensörünün
  FALSE olmasını bekler. Son punch tamamlandığında DR rampaları DR[13]/DR[14]
  değerlerine geri alınır.
- CODESYS ve fiziksel makine doğrulaması yapılmadı.

## Punch_Loading V7 (taslak)
- Son direct punch yerleştirilip kaydedildikten sonra `LoadDone` için arm'ın
  hazır state'inde olması, W actual 180° toleransında ve W hareket isteği
  FALSE olması ve iki arm kilit sensörü beklenir. Arm dönüş state'i bu
  koşullar sağlanmadan sıfırlanmaz.
- Bekleme boyunca punch kaydı ve sayaç yalnız bir kez güncellenir.
  Ara punch'a geçiş arm'ın dönüşünü beklemez. Başlangıç ve dönüşte mevcut
  hareket ve Z güvenlik akışı değiştirilmedi.
- CODESYS ve fiziksel makine doğrulaması yapılmadı; taslağı makinede kullanmayın.

## Punch_Loading V6 (taslak)
- Direct load için drawer'daki başlangıç yönü `0` kabul edilir. W 0°,
  arm iki kilit sensörü ve punch kilidi doğrulandığında dahili
  `PhysicalRotation` `1` olur; bu değer bağımsız yön sensörü değildir.
- Başlangıçta direct satırın yönü, hedef satır kimliği ve hedef yönü kontrol
  edilir. L17 sonunda takip edilen yön ile load listesi ve `PFields` hedefi
  uyuşursa `PFields_Old[,8]` takip edilen yönle kaydedilir.
- Son kontrolde uyuşmazlık veya geçersiz satır hata kilitler, eksen istekleri
  kesilir; kilit hard abort ile temizlenir. Kesinti/abort sonrası punch'ın
  fiziksel yeri ve yönü otomatik toparlanmaz; yeniden başlatmadan önce
  operatörce doğrulanmalıdır. Arm 180° hazır bekleme davranışı değiştirilmedi.
- CODESYS ve fiziksel makine doğrulaması yapılmadı; taslağı makinede kullanmayın.

## Punch_Loading V5 (taslak)
- L13 arm'a DR yerleştirmesi ve L17 pres clamp OFF sonrası DR yerleştirmesi
  öncesinde arm punch unlock komutlanır ve punch lock sensörü FALSE beklenir.
- Arm dönüşü, fiziksel yön kaydı ve clamp OFF sensör davranışı değiştirilmedi.
  CODESYS ve fiziksel makine doğrulaması yapılmadı.

## Donanım kuralı
- Punch'ın arm'a kilitlenmesi: `Rotation_Arm_Punch_Lock_Valve` / `Rotation_Arm_Punch_Unlock_Valve`, sensör `Punch_Locked_on_Rotation_Arm`.
- Arm 0°/180° kılavuz pimleri ve arm kilidi: `Rotation_Arm_Locking_Valve` / `Rotation_Arm_Unlocking_Valve`.

## Punch_Keeping V11 (taslak)
- Altı DX safety hedefi DX[3]; pick-place DR geri çekme ve yerleştirme
  mesafeleri DR[5]. Buffer hareketlerinin DR[4] mesafeleri değiştirilmedi.
- Reset, Abort_Cycle ve aktif işlemde otomatik çalışmanın kesilmesi DX/DR/Z
  isteklerini keser, işlemi iptal eder ve FB'yi idle'a alır. Aktif olmayan FB,
  başka worker'ların ortak eksen isteklerini kesmez.
- Otomatik devam yoktur: yeniden başlatma için otomatik çalışma izni ve yeni
  KeepStartCmd yükselen kenarı gerekir. State Machine'de Keep start komutu
  yüksek kalabildiğinden, yeniden tetiklemeden önce komutun düşürülmesi ve
  işin güncel verilerle yeniden planlanması gerekir. Fiziksel punch konumu ve
  PFields_Old/listelerinin uyumu operatörce doğrulanmalıdır; FB bunu algılamaz.
- İsteklerin kesilmesi fiziksel veya güvenli duruş garantisi değildir.
  Kesinti anında değiştirilmiş Z/DR hızları otomatik geri alınmaz.
  CODESYS ve makine doğrulaması yapılmadı; taslağı makinede kullanmayın.

## Punch_Keeping V12 (taslak)
- Pick-place ve buffer yerleştirmeleri için 5 mm yan alan planlanır. Gerekli
  olursa komşular 5 mm açılır, asıl punch ±2 mm ofsetten takılır ve kanalda
  hedefe kaydırılır; komşular ters sırayla geri alınır. Zincir açılırken
  kaynağın mevcut fiziksel konumu engel kabul edilir; kaynak punch yer açmak
  için kaydırılmaz, diğer uygun taraf seçilir veya plan hata verir.
- Kanal içi direct slide akışı değiştirilmedi. Pick-place DR[5], buffer DR[4]
  kullanır. Kaydırılan komşunun fiziksel Z kaydı ve ilgili Keeping çalışma
  konumu hedefe varıldığında güncellenir; source-row remap toplu commit ile
  yapılır.
- Kullanıcı kararına göre arm'a komut veya arm pozisyon/kilit kontrolü yoktur.
  Bunun makinede güvenli olduğu ayrıca doğrulanmalıdır. `Clamp_Ok` FALSE
  bilgisi bağımsız tam açık konum sensörü değildir.
- Stop/Reset/Abort V11'deki gibi işi iptal eder; otomatik toparlanma yoktur.
  Yeniden başlamadan önce punch ve kayıtların fiziksel uyumu doğrulanmalıdır.
  Eski enum değerleri korundu; V12 için eşleşen enum kullanılmalıdır.
- Seçili ST state simülasyonları CODESYS derlemesi, tam PLC çevrimi veya
  makine/güvenlik doğrulaması değildir. Çevrim süresi ve tüm hareketler
  doğrulanmadan fiziksel makinede kullanmayın.

## Loading V9 ve Keeping V13: hareket izleme (taslak)

V9 ve V13, sırasıyla Loading V8 ve Keeping V12 hareket akışını koruyarak,
yer açma planını izleme dizilerine kopyalar. Bu diziler yürütme veya güvenlik
kararında kullanılmaz; mevcut substate'ler hareketleri yürütmeye devam eder.
V9, `Punch_Loading_SubStates_V8.txt`; V13 ise
`Punch_Keeping_SubStates_V12.txt` enumuyla kullanılır.

Her FB'de aynı isimler kullanılır:

| Değişken | Anlam |
|---|---|
| `TraceOpKind[i]` | 1: komşuyu açma, 2: asıl punch'ı takma, 3: asıl punch'ı final Z'ye kaydırma, 4: komşuyu geri alma |
| `TraceOpTool[i]` | Plan anındaki fiziksel `PFields_Old` satırı; Loading'de asıl punch için henüz boş olan hedef satır |
| `TraceOpZ[i]` | Hedef fiziksel eksen Z'si; Z[19] ve ilgili hole offset dahildir |
| `TraceOpDrawer[i]`, `TraceOpSlot[i]` | Plan anında ilgili punch'ın çekmece/slot bilgisi |
| `TraceOpMethod[i]` | 1: direct hareket yöntemi, 2: drag komşu kaydırma yöntemi |
| `TraceOpCount` | Geçerli listedeki adım sayısı; sadece `1..TraceOpCount` okunur |
| `TraceOpIndex` | Aktif veya sıradaki büyük işlem, 1 tabanlı; aktif plan yoksa 0 |
| `TraceOpStatus` | 0: plan yok, 1: plan hazır/aktif, 2: bu punch'ın yer açma planı tamamlandı, 3: aktif plan hata/kesintiyle geçersizleşti |
| `TraceMainMode` | 0: yok, 1: Loading, 2: Keeping pick-place, 3: Keeping buffer |

Liste adımları uzaktan yakına açma, takma, gerekiyorsa final kaydırma, yakından
uzağa geri alma sırasındadır. Takma adımı, punch'ın alınması ve takılmasını
kapsayan üst düzey bir işlemdir; her DX/DR/Z hareketi ayrı listelenmez.
Gerçek substate ve eksen geri bildirimleri ayrıca izlenmelidir.

Liste bir punch için geçerlidir ve yeni plan/çevrim başladığında sayısı
sıfırlanır; dizi sonundaki eski değerler geçerli değildir. Keeping'in mevcut
doğrudan kanal içi slide hareketi bu yeni yer açma planından geçmez; o sırada
liste önceki planı gösterebilir. Keeping toplu satır eşlemesinden sonra
`TraceOpTool` güncel satır olmayabilir; kimlik için plan anında kaydedilen
drawer/slot kullanın. Loading soft Reset/duraklamasında plan durumu korunur;
Keeping'de Reset/Stop/Abort aktif planı iptal eder. Kontrol FB'nin mevcut
kesinti ve hata mantığındadır; izleme değeri fiziksel tamamlanma kanıtı değildir.
İzleme alanları FB'nin `RETAIN` bölümüne eklendiğinden PLC indirme/online change
ve yeniden başlatmada retain yerleşimi ve eski değerler ayrıca doğrulanmalıdır;
restart sonrası eski bir `TraceOpStatus` canlı hareket kanıtı değildir.
Her iki sürüm CODESYS, tam PLC çevrimi ve makinede doğrulanmadı; kullanmayın.

## Punch_Relocate V21 planlayıcı taslağı
- Keep için `PFields_Old[,8]` fiziksel, yeni keep listesinin 8. sütunu hedef
  yöndür; yalnız `0`/`1` geçerlidir. Aynı yönde sırf rotation yapılmaz.
  Yön değişirse doğrudan arm işlemi planlanır; drag için mevcut düşük-Z
  erişim modeli geçerli değilse geçici unload/load uygulanır.
- Geçici unload, drawer'a `0` yönünde dönüşü; load ise hedef yönü şart koşar.
  Dispatcher global `DragLoadTargetRotation` ve drawer'daki `0` snapshot'ını
  hazırlar. Unload Done sonrası orijinal yön, ayrı bir sonuç veya sensörle
  doğrulanmaz; worker sekansının gereğidir. Kayıt kontrolleri sonrası snapshot
  ve listeler güncellenir.
- Rotation worker'a satır, drawer/slot, sıra, drag/direct, kaynak ve hedef
  program Z, hedef yön ve kaynak snapshot global değişkenlerden aktarılır.
  Worker, Done öncesi fiziksel sonuca göre `PFields_Old` Z ve yönünü günceller.
  Sonuç arayüzü Done/Error ile sınırlıdır; sonuç sıra numarası kontrol edilmez.
  Done tek başına fiziksel doğrulama değildir.
- Alt FB'ler: `Punch_Relocate_SubDragUnload` V4 / `SubDragLoad` V3 rotation
  destekler (aşağıya bakın). Direct rotation FB (`Punch_SubDraggDirectRotation`
  V2) taslaktır. Keep V3 rotation'lı drag punch'ı aynı yönüyle kaydırır (rotation arm ve geçici unload yok). Düşük-Z erişim
  varsayımı gerçek arm geometrisiyle doğrulanmalıdır. CODESYS derlemesi, PLC
  çevrimi ve makine güvenlik testleri yapılmadı; taslağı makinede kullanmayın.

## Punch_Relocate_SubDraggKeep V3 (taslak)
- Son DX safety hedefi `DX[3]`'tür. Stop, FB'nin kullandığı DX, DR, Z ve W
  mutlak hareket isteklerini keser; mevcut state sıfırlama ve aktifken Z
  hızının geri alınması korunur.
- Stop veya Error sırasında fiziksel konum ile kayıt uyuşmayabilir; otomatik
  toparlanma eklenmedi. CODESYS ve makine doğrulaması yapılmadı.

## Punch_Relocate_SubDragUnload V4 / SubDragLoad V3 (taslak, makine doğrulaması bekliyor)
- Unload V4: Pin2 dışarı sensöründen sonra rotation kararından önce
  `SH_DR_DRAG_PRE_REQ` / `SH_DR_DRAG_PRE_WAIT` DR'yi `pDrawerParam3[Drawer]`
  konumuna gönderir. Rotation yoksa doğrudan warehouse beklemeye, varsa arm
  Z sürüklemesine geçilir; eski `SH_DR_DRAGPOS_REQ/WAIT` kodu kaldırıldı.
  Yeni enum üyeleri CODESYS projesinde bulunmalıdır.
- Unload V3: Stop geldiğinde R, X, DX, DR, Z ve W mutlak hareket istekleri
  FALSE yapılır; mevcut state sıfırlama ve aktifken Z hızını geri alma korunur.
  Komutların kesilmesi fiziksel duruş veya emniyet fonksiyonu doğrulaması değildir.
- Ortak: `Execute` çıkışı kaldırıldı (yalnız CMD, Stop girişleri; Done, Error
  çıkışları). Rotation verisi globallerden okunur.
- Unload V2: `Snapshot[8]` '0' veya '1'. '1' ise abkanttan alınan punch Z ile
  `Retain_ZParameters[11]`'e sürüklenir (DR/DX yerinde), pin2 içeri → arm punch
  kilidi → pin1 içeri → press clamp ON → DX[3]/DR[8]/Z[8] güvenli konum.
  Arm 180→0 döner ve kilitlenir (`PFields_Old[,8]`='0'), punch Z[11],
  `pDrawerParam3`, `pDrawerParam9` konumundan geri alınır (pin1 dışarı → punch
  unlock → pin2 dışarı). Arm 180'e dönüşü punch drawer konumunda ve Z<Z[8]
  iken başlar. Drawer'a 0 yönünde bırakılır; commit `PFields_Old[,8]`'in
  fiziksel yönle uyuşmasını doğrular. '0' ise mevcut akış korunur.
- Load V3: `Snapshot[8]` '0' kalır; global `DragLoadTargetRotation` '0'/'1'
  olmalı. '1' ise drawer'dan alınan punch Z[11]/`pDrawerParam5` konumunda arm'a
  teslim edilir, DX[3]/DR[8]/Z[8] güvenli konumdan arm döner, geri alım
  `pDrawerParam5`/`pDrawerParam9` ile yapılır. Son DX geri çekmesi DX[3]'tür.
  Stop tüm eksen isteklerini keser; FB aktifken Stop veya Error durumunda DR
  rampaları DR[13]/DR[14]'e döner. Stop bir emniyet fonksiyonu doğrulaması
  değildir. Arm 180'e dönüşü Z>Z[9] iken
  başlar. Commit `PFields_Old[,8]`'e fiziksel yönü (`PhysRot`) yazar;
  `RotNeeded` ile döndürme sonucu uyuşmazsa Error.
- Her iki FB'de yeni SH/ROT state'leri enum dosyalarına eklenmelidir; akış
  sırasına göre düzenlenmiş ve yorumlanmış liste `SubEnumlar_V2.txt`
  (repo dışı, oturum dosyaları); bu eski enum yorumlarında V3 Load eksen
  parametreleri güncel olmayabilir.
- Punch arm veya shuttle üzerindeyken Stop/Error sonrası otomatik recovery
  yoktur. CODESYS derlemesi, PLC çevrimi ve makine testi yapılmadı.

## Punch_SubDraggDirectRotation V2 (taslak, makine doğrulaması bekliyor)
- Relocate `RotationRequest` ile CMD verir; FB yalnız Done/Error döner, `Rotation*` globallerini okur. WH engine yoktur (drawer'a gidilmez).
- Drag ve direct dalı: abkanttan al → arm'a kilitle → güvenli konum → arm 180→0 → geri al → abkanta yeni yönde tak → arm 180'e dön (Z > `Z[9]` ve `SH_ArmClear`).
- Commit: `PFields_Old[,6]`=`RotationTargetProgramZ`, `[,8]`=hedef yön; PunchUsed/OldAssigned/sayaç değişmez.
- Drag arm tesliminden önce DR `pDrawerParam3`'e gider; geri alım
  DR=`pDrawerParam3`, DX=`pDrawerParam9` ve Z=`Z[11]` ile yapılır.
  Abkanta sürükleme yalnız Z ile, DR `pDrawerParam3` konumundayken yapılır;
  ardından DR `pDrawerParam6`'ya gider.
- Direct arm hizası DX=`pDrawerParam9`; geri alım DR=`pDrawerParam5`,
  DX=`pDrawerParam9`'dur. Yerleştirme öncesi punch kilit sensörü FALSE
  beklenir ve unlock valfi pin2 teslimine kadar komutlanır. FALSE kilit
  sensörü bağımsız unlock konum sensörü değildir; fiziksel doğrulama gerekir.
  Teslim sırası pin2 içeri,
  punch lock ve sensör, pin1 içeri olarak düzenlendi.
- Drag/direct DX safety ve direct arm sonrası
  `SH_X_DX_TO_POSTROT_REQ` konumu `DX[3]`'tür. Stop R/X/DX/DR/Z/W
  hareket isteklerini keser. Stop sonrası fiziksel duruş doğrulanmamıştır.
- `PunchRelocate_SH_SubDr_Rotation` enumuna iki üye eklenmelidir:
  `Punch_SubDraggDirectRotation_V2_Enum_Ekleri.txt`. Projedeki enum değerleri
  ile çakışma olmadığı doğrulanmalıdır. Geri alım ve safety'deki eşzamanlı
  hareketler kullanıcının fiziksel incelemesinden geçmiştir.
- CODESYS derlemesi, PLC çevrimi ve makine testi yapılmadı.

## Madde 1 — PunchChanger V15 → V16: DraggUnload rotation kaynağı (KRİTİK)
- V15 rotation bilgisini `Retain_UnloadPunchList[,8]` içine koyuyor (`PFields_Old[,8]` kopyası).
- `Punch_DraggUnload` V6 bunu `Retain_DragPunchList[,8]` alanına kopyalıyor, ancak rotation kararını `Retain_ATCDragPunchList[Current_PunchIndex,8]` alanından veriyor (`v6_Punch_DraggUnload.txt:1276–1279`).
- `Retain_ATCDragPunchList`, `Retain_ATCUnloadPunchList` üzerinden hazırlanıyor; eski V15 bu listenin 8. sütununu doldurmuyordu.
- Sonuç: dışarıdan başka yazma yoksa rotation '1' olsa bile V6 değeri boş görür ve rotasyonsuz unload yoluna geçer. Takılma değil, fiziksel yönün yanlış işlenmesi riski.
- V16'nın iki unload oluşturma yolunda `Retain_ATCUnloadPunchList[c,8]`,
  ilgili fiziksel kaydın `PFields_Old[,8]` değeriyle doldurulur.
- Doğrulama: Python testi (ATC liste sütun 8) + fiziksel test (rotasyonlu punch drag unload).

## Madde 2 — Loading ve DraggLoad: teslimde punch lock
- Önceki V2 sürümlerinde arm kilidi komutlanıp punch kilit sensörü bekleniyordu.
- Kullanıcının gönderdiği `Punch_Loading` V3'te ve `Punch_DraggLoad` V3'te
  pin 2 içeri girdikten sonra punch lock komutlanır ve sensör beklenir.
- `Punch_Loading` V4: rotationsuz punch L11'de drawer kanalından DR ile
  çıkarılır, L12'de DX[3]'e çekilir ve L16'da doğrudan Z ile abkanta gider.
  Rotation'lı yol L15 sonrası L16'da arm kanalından DR ile çıkarma ve DX[3]
  adımlarını korur. Rotation arm başlangıç/home motoru mevcut haliyle ayrı
  çalışır; rotationsuz punch'ın arm'a gitmemesi, armın hiç hareket
  etmeyeceği anlamına gelmez.
- L11, L13, L16 ve L17 göreli DR hareketlerinde duraklama veya soft reset
  sonrası WAIT state'i ilk hedefi yeniden kullanır. Hedefin başka bir kontrolör
  tarafından değiştirilmemesi gerekir. Hard abort sonrası otomatik fiziksel
  toparlanma eklenmedi; yeniden başlatmadan önce konumu operatör doğrulamalıdır.
- V4 CODESYS derlemesi, tam PLC çevrimi ve makine güvenlik doğrulaması
  yapılmadı; bu doğrulamalar tamamlanmadan fiziksel test yapılmamalıdır.
- Yeni L16 enum üyelerinin CODESYS projesindeki tanımları ve CODESYS
  derlemesi bu dosyadan doğrulanamaz.

## Madde 3 — Sensör / simülasyon doğrulaması
- `Punch_Lock_Sim` alternatifinin gerçek sistemde davranışı kontrol edilecek.

## Madde 4 — Relocate (entegrasyon bekliyor)
- V20, rotasyonlu drag için `UNSUPPORTED: drag rotation not verified` hatası veriyor (`v20_Punch_Relocate.txt:1347–1353`); SubDragg FB'ler `Invalid snapshot or rotation` veriyor. Rotasyonlu drag tasarımı sonra.

## Madde 5 — Dokümantasyon
- `v1_Project_Context.md` rotation yaşam döngüsü bilgisi ile güncellenecek.

## Punch_Relocate V22 (taslak)
- Direct shuttle: DX safety `DX[3]`; direct çıkarma/yerleştirme `DR[5]`; DR hızı `DR[2]` sonrası `DR[1]`'e döner.
- Yalnız üst clamp kullanılır; yerleştirmede sıra: DR ekleme, pin2 içeri, clamp ON, pin1 içeri.
- Stop/Abort/Reset: aktifken DX/DR/Z `AxisTravelRequestAbs` FALSE yapılır (pasifken ortak istekler korunur; fiziksel durdurma PLC'ye aittir). Son punch sonrası DX safety sonraki FB başında yapılır.
- CODESYS ve makine doğrulaması yapılmadı.
