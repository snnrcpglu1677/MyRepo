# Punch ATC Project Context

## Güncel rotation geliştirmesi

`v16_PunchChanger.txt` ve `v4_State_Machine.txt` kullanıcının CODESYS
projesine aktarılmış geliştirme sürümleridir. Rotation destekli Relocate V21
ve ilgili hareket FB'leri henüz tamamlanmamıştır; bu dosyalar bütünleşik
makine kullanımına hazır değildir. Ayrıntılar: `Rotation_Guncelleme_Notlari.md`.

## Genel işlem sırası

> Aşağıdaki sıra ve V3/V19 açıklamaları eski mimarinin tarihsel bağlamıdır;
> güncel rotation geliştirmesinin işletme sözleşmesi değildir.

1. PunchChanger
2. Punch_Unloading
3. Punch_Relocate
4. Punch_DraggUnload
5. Punch_DraggLoad
6. Punch_Keeping
7. Punch_Loading

## State_Machine V3 ve Relocate V19 (tarihsel)

- V19, planlayıcı ve yürütücüyü içeren tarihsel geliştirme
  sürümüdür. PLC entegrasyonu, CODESYS derlemesi, task çevrim süresi ve makine
  güvenliği   doğrulanmamıştır. Rotasyonlu drag işlemleri hata ile reddedilir.
  Engeli temiz olan drag keep punch'lar artık `Punch_SubDraggKeep` ile pres
  üzerinde kaydırılır; güvenli süpürme yolu bulunmayanlar geçici unload/load
  yolunda kalır.

- Ortak punch ve drag load/unload varsa veya ortak drag punch'ın hedef Z'si
  değişiyorsa, direct unload sonrası Relocate çalışır. `Retain_RelocatePunchList`
  dolu olması artık tetikleme koşulu değildir.
- V19, `Done` vermeden önce bütün drag load/unload ve güvenli drag keep
  kaydırma işlemlerini ve ortak
  punch'ların final yerleşimlerini tamamlamalı, işlenen drag satırlarını ana
  load/unload ve ilgili ATC listelerinden silmelidir. V3, `Done` sonrası
  drag satırı kalırsa hata verip bekler; `Cycle_Force_Stop` hatayı temizler.
  Final konum doğrulaması ve iki listenin eşleşmesi V19 sorumluluğundadır.
- Başarılı Relocate sonrası `Punch_Keeping`, `Punch_DraggLoad` ve
  `Punch_DraggUnload` tekrar çalıştırılmaz; varsa direct load ve ardından
  bekleyen die işleri yürütülür. Ortak punch yoksa eski drag FB akışı;
  drag işi ve drag keep hareketi yoksa mevcut Keeping akışı korunur.
- Drag keep hareketi için mevcut/hedef Z metinleri karşılaştırılır. Eşit
  sayının farklı yazımları gereksiz Relocate tetikleyebilir; boş değer de
  V19 doğrulamasına yönlendirilir. Çekmece metni `4`, `8`, `12`, `16`
  dışında ise ihtiyatlı olarak drag kabul edilir.
- V19'da Done pulse/pause ve Sub FB protokolü için taslak kod vardır; gerçek
  PLC bağlantısı, çağrı sırası ve bütünleşik davranış doğrulanmamıştır.
- V19 kayıt tasarımı: Her tamamlanan fiziksel harekette `PFields_Old`,
  `PunchUsed`, `OldAssignedDrawer/Slot` ve sayaç gerçek durumu yansıtır.
  Yeni program indeksi doluysa uygun boş satır geçici kullanılır; son
  eşleştirme önce kaynakları ve hedefleri doğrulayıp snapshot alarak
  tüm fiziksel kayıtları yeni program indekslerine taşır. Stop veya restart
  sırasında tamamlanmamış fiziksel hareketler otomatik telafi edilmez.
- PunchChanger'daki `OldAssignedDrawer/Slot` yerel dizileri, aynı adlı global
  fiziksel durum dizilerinden ayrıdır. Kullanıcının kararına göre V19
  başlangıcında `PFields_Old` ve `PunchUsed` envanteri doğrulandıktan sonra
  global atama dizileri `PFields_Old` kayıtlarından eşitlenecektir; kullanıcı
  stop/restart sonrası fiziksel durumun kontrolü sorumluluğunu korur.
- Kullanıcıya göre `Current_Punch_Count`, Relocate başlangıcında dolu
  `PFields_Old` satırlarının sayısına eşit olmalıdır. Hatalı envanterde
  global atamalar eşitlenmeden ve hareket başlamadan hata verilmelidir.
- Kullanıcı, Relocate, Sub FB'ler ve request/Done P-trigger'larının aynı
  çevrimsel PLC task içinde çalıştığını doğruladı. Bu, darbenin diğer
  task'lara taşınması sorununu çözmez; PLC çağrı sırası ayrıca doğrulanmalıdır.
- Kullanıcının doğruladığı çekmece kuralı: Aynı drag çekmecesinde yüksek
  slotta fiziksel punch varsa düşük slot için hem alma hem bırakma yolu
  kapalıdır. `PunchLength > 0` ve `PunchUsed = FALSE`, o slotta fiziksel
  punch bulunduğunu gösterir. V19, tüm plan boyunca anlık çekmece doluluğunu
  simüle etmelidir; yalnızca başlangıçtaki sıralamayı kontrol etmek yetmez.
- Kullanıcıya göre bir drag çekmecesi bire bir aynı punch'lardan oluşan
  şarjör gibi çalışır: yükleme yüksek slotlardan başlar, geri bırakmada
  düşük slotlar önce dolar. Örneğin slot 3 abkanttayken mevcut slot 4 de
  abkantta olmalıdır. Bu başlangıç envanter kuralı V19'da doğrulanmalı;
  geçerli hareket sırası bulunmazsa hiçbir hareket başlamadan hata verilmelidir.
- Kullanıcı, tüm drag çekmecelerinde `PunchPosition[drawer,slot]` değerinin
  kanalın düşük Z sınırı `Retain_ZParameters[9]` değerinden küçük veya eşit
  olduğunu doğruladı. V19 bu varsayımı hareketten önce kontrol etmelidir.
- V15 döneminde aynı drag çekmecesinin keep ve yeni load hedefleri birlikte
  sıralanır, rotation farkı eşleşmeye engel sayılırdı. V16'da rotation farkı
  eşleşmeye engel değildir; fiziksel ve hedef yön ayrı izlenerek Relocate'e
  aktarılır. V21 bu birleşik sonucu ve fiziksel sıralamayı doğrulamalıdır.

## FB görevleri

### PunchChanger

Eski ve yeni programı karşılaştırır ve listeleri oluşturur:

- `Retain_UnloadPunchList`
- `Retain_ATCUnloadPunchList`
- `Retain_LoadPunchList`
- `Retain_ATCLoadPunchList`
- `Retain_KeepPunchList`
- `Retain_KeepPunchListNew`
- `Retain_RelocatePunchList`

### Punch_Unloading

Direct unload edilecek punch'ları sök-tak yöntemiyle abkanttan çıkarır.

### Punch_Relocate

Drag yolu üzerinde bulunan keep punch'ları geçici olarak taşır.

Relocate için kararlaştırılanlar:

- State_Machine Relocate aşamasında kalır; Relocate, drag işlemleri için
  ayrı SubDraggUnLoad ve SubDraggLoad FB'lerine istek verir ve ayrı
  Done/Error yanıtlarını bekler.
- Gerektiğinde kalıcı drag unload da Relocate aşamasında yapılır; tamamlanan
  işlem ana unload akışında tekrarlanmamalıdır.
- Drag punch'lara Relocate'in direct pick-place hareketi uygulanmaz.
  Bunun istisnası, V19'un güvenli süpürme yolu bulduğu drag keep punch'ların
  `Punch_SubDraggKeep` ile abkant üzerinde kaydırılmasıdır.
- V19 ara parkında punch gövdeleri arasında en az 5 mm boşluk bırakılır;
  V20'de kullanıcı isteğiyle bu sınır 0 mm'dir.
  Başlangıçta bitişik punch'ların birbirinden uzaklaşması mümkündür.
- Abkant punch kanalının Z başlangıcı `Retain_ZParameters[9]`, bitişi
  `Retain_ZParameters[18]` olarak alınır. Bunlar punch datası değil,
  kanal sınırlarıdır.
- Hedef ve yol, tüm fiziksel punch'lar, drawer/slot sırası ve engellerle
  birlikte değerlendirilir; güvenli plan yoksa hareket başlatılmaz.
- Hata veya stop durumunda Relocate planı iptal edilir. Kullanıcıya göre
  `General_Stop`, State_Machine `Cycle_Force_Stop` girişini tetikler ve
  eksen istekleri merkezi yapı tarafından durdurulup sıfırlanır.

Relocate tamamlanınca:

- `PFields_Old` güncellenir.
- `Retain_KeepPunchList` güncellenir.
- `Retain_KeepPunchListNew` değiştirilmez.

Liste anlamları:

- `Retain_KeepPunchList`: mevcut fiziksel punch durumu
- `Retain_KeepPunchListNew`: yeni programdaki hedef durum
- `Retain_RelocatePunchList`: relocate edilecek keep punch alt listesi

### Punch_DraggUnload

Drag unload punch'larını sürükleyerek warehouse'a taşır.

İşlem sonunda `PFields_Old` güncellenir.

### Punch_DraggLoad

Drag load punch'larını warehouse'dan abkant üzerine sürükleyerek yerleştirir.

İşlem sonunda `PFields_Old` güncellenir.

### Punch_Keeping

Relocate edilmiş veya edilmemiş keep punch'ları yeni programdaki final pozisyonlarına taşır.

Hedef veriler:

```text
Retain_KeepPunchList[i,*]    mevcut fiziksel durum
Retain_KeepPunchListNew[i,*] yeni program hedef durumu
```

## Punch_Keeping için önemli kural

Punch_Keeping yalnızca keep listelerini değil, `PFields_Old` içindeki diğer dolu punch'ları da engel olarak dikkate almalıdır.

Bunun nedeni:

- `Punch_DraggLoad` ile yüklenen punch'lar artık `PFields_Old` içinde bulunur.
- Bu punch'lar `Retain_KeepPunchList` içinde olmayabilir.
- Bu nedenle Punch_Keeping çakışma analizinde bunlar sabit obstacle olarak değerlendirilmelidir.

## Punch_Keeping analiz mantığı

### Keep punch'lar

Aktif keep punch'lar:

```text
Retain_KeepPunchList
Retain_KeepPunchListNew
```

üzerinden alınır.

### Sabit obstacle punch'lar

`PFields_Old[i,3] <> ''` olan ve aktif keep punch'a ait olmayan satırlar obstacle olarak değerlendirilir.

Obstacle range:

```text
ObstacleStart := CurrentZ - Width / 2
ObstacleEnd   := CurrentZ + Width / 2
```

### Çakışma kontrolü

Hem hedef pozisyon kontrolünde hem de sweep kontrolünde aşağıdakiler dikkate alınır:

1. Diğer aktif keep punch'lar
2. Daha önce final pozisyonuna yerleşmiş keep punch'lar
3. `PFields_Old` içinde bulunan drag-load punch'lar
4. Diğer sabit dolu punch satırları

## RelocateThreshold

`PunchChanger` içinde hesaplanır:

```text
RelocateThreshold :=
  MAX(
    RightmostDragUnloadPos,
    RightmostDragLoadPos
  );
```

Relocate listesi:

```text
IF CurrentPosition < RelocateThreshold THEN
  relocate edilir
END_IF;
```

Ayrıca `Retain_KeepPunchList` içindeki `RelocateThreshold` değerinden büyük pozisyonlar taranır.

Bunlar arasındaki en büyük pozisyon:

```text
MaxKeepAboveThreshold
```

olarak seçilir.

Sonuç:

```text
IF FoundKeepAboveThreshold THEN
  RelocateTrashold_Value := MaxKeepAboveThreshold;
ELSE
  RelocateTrashold_Value := RelocateThreshold;
END_IF;
```

## Önemli veri alanları

- Sütun `3`: punch/tool adı
- Sütun `6`: Z pozisyonu
- Sütun `7`: punch genişliği
- Sütun `8`: rotation bilgisi
- Sütun `9`: horn bilgisi
- Sütun `10`: drawer numarası
- Sütun `11`: slot numarası
- Sütun `12`: kaynak/orijinal index

## Mevcut kararlar

- `Retain_KeepPunchList` relocate sonrasında senkronize edilecek.
- `Retain_KeepPunchListNew` yeni program hedefi olduğu için değiştirilmemeli.
- `PFields_Old` işlem sırasındaki güncel fiziksel durum olarak kullanılmalı.
- Punch_Keeping çakışma analizi `PFields_Old` obstacle'larını da görmeli.
- Drag-load ile gelen punch'lar Punch_Keeping sırasında sabit engel kabul edilmeli.

## Sonra incelenecek: drag unload rotasyonu

Rotasyon algoritmaları henüz denenmedi. `Punch_DraggUnload` V6 rotasyon
kararını `Retain_ATCDragPunchList[,8]` üzerinden veriyor; PunchChanger V14
kaynak `Retain_ATCUnloadPunchList[,8]` alanını doldurmuyor. Buna karşılık
`Retain_UnloadPunchList[,8]`, `PFields_Old[,8]` alanından kopyalanıyor.
Rotasyon bilgisinin yaşam döngüsü ve doğru kaynak, fiziksel durumla birlikte
daha sonra incelenmeli; rotasyonlu unload güvenli kabul edilmemeli.

## Punch_Relocate V17 entegrasyonu

- V17, V16'nın planlama algoritmasını korur: fiziksel konumları ve engel
  zincirini önceden değerlendirir; direct
  punch'lar mevcut pick-place ile, drag punch'lar sıralı unload ve load
  worker'larıyla işlenir. Geçici park hedeflerinde gövdeler arasında 5 mm
  boşluk aranır. Planlayıcı korumacıdır; bazı uygun planları reddedebilir.
- Mevcut DraggUnload ve DraggLoad değiştirilmez. Yeni
  `Punch_Relocate_SubDraggUnload` ve `Punch_Relocate_SubDraggLoad`
  geliştirme kodları hazırdır; bağlantılar ve Keeping henüz tamamlanmamıştır.
  Entegrasyon doğrulanmadan sistem makinede denenmemelidir.
- V17 hâlâ Done/Error temizlenene kadar yeni istek bekleyen eski protokolü
  kullanır. Sub FB'ler CMD pulse ile başlar; Done/Error yeni CMD veya Stop'a
  kadar kalır. PLC request'ten CMD pulse, Done'dan Relocate girişine pulse
  üretir; Error doğrudan seviye olarak bağlanır. V17 pause iken Done pulse'ı
  kaybedebilir; her iki Done olayı pause sırasında da saklanıp işlenmelidir.
  Bu V17 güncellemesi henüz yapılmamıştır. Pulse ve hata/stop tarama sırası
  PLC'de doğrulanmalıdır.
  Busy bağlantısı yoktur; diğer hareket FB'lerinin eşzamanlı çalışmaması
  State_Machine/PLC entegrasyonunun sorumluluğudur.
- Stop/abort ve aktif plan sırasında runtime restart planı iptal eder.
  Recovery veya onay sinyali yoktur. Operatör duruşu ve fiziksel durumu
  kontrol eder, gerekirse yarıda kalan punch'ı ilk konumuna alıp kayıtları
  düzeltir; tool programı yeniden yüklenir ve süreç baştan yürütülür.
  Tamamlanan geçici unload'un fiziksel kaydı drawer durumunu yansıtır;
  sonraki çevrimde PunchChanger normal load seçimini yapar.
  `VAR RETAIN` ve restart algılama davranışı hedef runtime'da doğrulanmalıdır.
- Yüksek slotta `PunchLength > 0` ve `PunchUsed = FALSE` durumu, depodaki
  bir punch'ın geçici reload'a engel olabileceği varsayımıyla reddedilir. Boş
  slotların projedeki gerçek gösterimi sonraki entegrasyonda doğrulanmalıdır.
- Rotation değeri `'0'` dışındaki drag işlemleri V17'de reddedilir; yukarıdaki
  ertelenmiş rotasyon incelemesi tamamlanmadan bu kısıt kaldırılmamalıdır.
- V17 geliştirme sürümüdür; CODESYS derlemesi ve bütünleşik makine denemesi
  yapılmamıştır.

V17 ile Sub FB'ler arasındaki veri, kullanıcı tarafından tanımlanacak global
değişkenlerden aktarılır. `Punch_Relocate` yazar; Sub FB'ler okur:

```iecst
VAR_GLOBAL
  RlcDrag_OperationSeq    : INT;
  RlcDrag_OldIndex        : INT;
  RlcDrag_Drawer          : INT;
  RlcDrag_Slot            : INT;
  RlcDrag_UnloadPermanent : BOOL;
  RlcDrag_UnloadListRow   : INT;
  RlcDrag_TargetProgramZ  : LREAL;
  RlcDrag_PunchSnapshot   : ARRAY[1..12] OF STRING(255);
END_VAR
```

`RlcDrag_TargetProgramZ` nominal merkezdir; ZOffset ve hole offset içermez.
`RlcDrag_OperationSeq` yalnızca o plana ait sıra numarasıdır. V17'nin yeni
girişleri `KeepPunchMode` ve iki Sub FB'nin Done/Error sinyalleridir; yeni
çıkışları `DragUnloadRequest` ve `DragLoadRequest`'tir.

### SubDraggUnload V1

- `CMD` bir PLC çevrimlik pulse, `Stop` ise iptal girişidir; `Done` ve
  `Error` çıkışları sonraki CMD veya Stop'a kadar tutulur. Stop sırasında
  valflere dokunulmaz; eksenleri merkezi stop yapısı durdurur.
- Punch alma Z'si snapshot program Z + ZOffset + hole offset; drawer'a
  teslim Z'si `PunchPosition[drawer,slot]` değeridir. Veri V17'nin ön
  doğrulamasından gelir ve CMD anında yerel olarak kopyalanır.
- WH hazırlığı ve shuttle alma paraleldir; WH hazır ve carriage kilitli
  olmadan Z ile teslim hareketi başlamaz. Pin1 dışarı, iki clamp OFF ve
  açma süresi, ardından Pin2 dışarı uygulanır. Teslimde Pin2 ve Pin1 içeri,
  iki clamp ON ve kapama süresi sonrası fiziksel kayıtlar güncellenir.
- Rotasyonlu punch reddedilir; RotArm yalnızca V6 başlangıç/hazır akışını
  yürütür. Kalıcı unload liste satırını V17 temizler; keep kaydı korunur.
- Stop veya hata yarıda kesilen fiziksel hareketi geri almaz. Teslim
  ile kayıt güncellemesi arasındaki kesintide operatör fiziksel düzeni ve
  kayıtları kontrol etmelidir. Error PLC tarafından görülüp merkezi stop
  uygulanmalıdır; Error ve Stop tarama sırası entegrasyonda doğrulanmalıdır.
- CODESYS derlemesi, eksen/valf entegrasyonu ve gerçek makine testi yapılmadı.

### SubDraggLoad V1

- CMD/Stop/Done/Error davranışı SubDraggUnload ile aynıdır. Rotasyonlu
  punch reddedilir; WH hazırlanırken pinler içeri alınır ve Z/DR alma
  hareketinden önce RotArm hazır olması beklenir.
- Drawer alma konumu `PunchPosition[drawer,slot]`; pres hedefi
  `RlcDrag_TargetProgramZ + ZOffset + PunchHoleOffset[drawer,slot]` değeridir.
  Hedef program Z ve punch snapshot'ı CMD anında yerel olarak alınır.
- WH hazır ve kilitliyken DX hizalanır; Pin1 ve Pin2 dışarı çıkar. Pin2
  sensörü geldiğinde `PunchUsed` TRUE yapılır. İki clamp OFF ve açma
  süresi sonrası punch Z/DR ile hedefe taşınır. Pin2 içeri, iki clamp ON,
  kapanma süresi ve iki clamp OK, ardından Pin1 içeri ve DX güvenli konum
  sonrasında `PFields_Old`, atamalar ve sayaç güncellenip Done verilir.
- Drawer'dan alma ve pres kayıtları arasında Stop gelirse `PunchUsed` TRUE
  iken `PFields_Old` boş kalabilir; operatör fiziksel durumu ve kayıtları
  kontrol etmeden yeni çevrim başlatılmamalıdır.
- CODESYS derlemesi, eksen/valf entegrasyonu ve gerçek makine testi yapılmadı.

### SubDraggKeep V1

- V19 planlayıcısı, tüm unload'lar sonrasında eski-hedef Z süpürmesini
  mevcut punch'lara karşı simüle eder; `VGap` açıklığı korunursa işlem türü
  6 ile pres üzerinde kaydırma planlar. Güvenli sıralama bulunmayan punch'lar
  geçici unload/load akışında kalır.
- Dispatcher `DragKeepRequest` seviyesini `TempDragKeepDone/Error` sonucuna
  kadar tutar; PLC `Punch_SubDraggKeep.CMD` için yükselen kenar üretir.
  Done olayı pause sırasında da saklanır.
- Keep işlemi punch sayacını, `PunchUsed` ve atama kayıtlarını değiştirmez.
  Sub FB `PFields_Old[OldIndex,6]` alanını günceller; Relocate doğrulayıp
  `Retain_KeepPunchList` ve eşleşen `Retain_RelocatePunchList` Z alanlarını
  senkronize eder.
- Kullanılan hareket: pick Z = eski fiziksel konum, pick DR =
  `pDrawerParam6`, sürükleme DR = `pDrawerParam3`, hedef Z =
  program Z + ZOffset + hole offset; DX pick=`pDrawerParam7`, safe=
  `Retain_DXParameters[4]`. Rotasyonlu punch reddedilir.
- CODESYS derlemesi, enum adı/üyelik uyumu, PLC request/Done bağlantısı,
  eksen/valf davranışı ve makine testi doğrulanmadı.

### Punch_Relocate V20

- Planlama başında `VGap := 0.0` yazılır; böylece retain edilmiş eski değer
  kullanılmaz. Punch kenarları bitişebilir, üst üste binme yine reddedilir.
  Bu değer direct punch ara parkı için de kullanılır.
- Drag keep kaydırmasında hareket yönündeki ön kenarın süpürdüğü alan
  denetlenir. Hareketle yer değiştirmeyen ve kalan unload/load yollarını
  veya planlanan kaydırmaları engellemeyen keep punch yerinde bırakılır.
  Load yolunu koruyan mevcut kontrol ve envanter kontrolleri devam eder.
- Bu geliştirme taslağı CODESYS'te derlenmedi ve V20 makine testi yapılmadı.
  Sıfır aralığın fiziksel toleranslar, ekipman ve güvenlik açısından uygunluğu
  ayrıca doğrulanmalıdır; simülasyon makine güvenliği kanıtı değildir.