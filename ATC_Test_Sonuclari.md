# ATC takım programı test sonuçları

Bu kayıt, kullanıcı tarafından bildirilen fiziksel test sonuçlarını içerir.
Yeni test sonuçları bu dosyaya eklenir.

## T01 — Tek drag punch ve tek die yükleme / boşaltma

- **Tarih:** 2026-11-23
- **Abkant programı:** `ATC_TEST1`.
- **Başlangıç:** Abkantta takım yok; gerekli takımlar warehouse'ta.
- **Program:** BIU-031 punch, boy 255, horn 0; OZU-362 die, boy 255.
- **Yükleme:** Punch drawer 1, slot 4'ten seçilerek drag load ile;
  die drawer 1, slot 1'den seçilerek die load ile yüklendi.
- **Boşaltma:** Unload talebiyle punch drag unload, die ise die unload
  ile warehouse'taki yerlerine geri konuldu.
- **Sonuç:** Başarılı; kullanıcı yükleme ve boşaltmada sorun bildirmedi.
- **Son durum:** Abkantta takım yok; kullanıcı warehouse'un tam kapasitede
  olduğunu bildirdi.

Pozisyonlar ve ara liste içerikleri bu test için bildirilmedi.

## T02 — Tek direct punch ve 200 boy die yükleme / boşaltma

- **Tarih:** 2026-11-24
- **Abkant programı:** `ATC_TEST2`.
- **Başlangıç:** Abkantta takım yok; gerekli takımlar warehouse'ta.
- **Program:** BIU-031 punch, boy 40, horn 0; OZU-362 die, boy 200.
- **Yükleme:** Kullanıcı punch ve die yüklemelerinin başarılı olduğunu bildirdi.
  Gerçekleşen slot numaraları bildirilmedi.
- **Punch boşaltma:** Son punch unload edildikten sonra
  `PUNL_U26_Z_DR_DX_TO_PUNCH_PICKPOS_REQ` adımında `tmpInt = 0` iken
  `pDrawerParam6[tmpInt]` erişiminde exception bildirildi.
- **Exception sonrası fiziksel durum:** Kullanıcı punch'ın warehouse'taki
  slotunda, die'ın ise abkantta takılı olduğunu doğruladı.
- **Düzeltme sonrası tekrar test (2026-11-25):** Kullanıcı Test 2'nin load ve
  unload olarak başarıyla tamamlandığını bildirdi. Kullanılan düzeltilmiş
  Punch_Unloading henüz depoya alınmadı; ara değerler bildirilmedi.
- **Sonuç:** Başarılı (exception düzeltmesi sonrası).

## T03 — Aynı programın tekrar yüklenmesi (keep)

- **Tarih:** 2026-11-25
- **Abkant programı:** Kullanıcı `ATC-TEST1` ile test edildiğini bildirdi
  (Test 1 için program adı `ATC_TEST1` olarak bildirilmişti).
- **Program A:** BIU-031 punch, boy 255, horn 0; OZU-362 die, boy 255.
- **İlk aşama:** Kullanıcı Program A'nın yüklendiğini bildirdi.
- **İkinci aşama:** Kullanıcı güncel changer'larla aynı programı tekrar load
  talep ettiğinde `NO_ACTION` tespit edildiğini ve aşamanın başarılı olduğunu
  bildirdi.
- **Son fiziksel durum:** Kullanıcı 255 boy BIU-031 punch'ın abkantta takılı
  olduğunu doğruladı. Die'ın son fiziksel durumu henüz bildirilmedi.

## T04 — Aynı punch'ın pozisyonunu değiştirme

- **Tarih:** 2026-11-25
- **Abkant programı:** `ATC_TEST4`.
- **Başlangıç:** Kullanıcı önce `ATC_TEST2` yüklü olduğunu bildirdi, ardından
  bunun yanlış olduğunu ve Test 3'ün `ATC-TEST1` ile yapıldığını düzeltti.
  BIU-031 boy 255 punch abkantta; die durumu henüz bildirilmedi.
- **Plan:** `ATC_TEST1` temel alınarak ayrı bir `ATC_TEST4` programı
  oluşturulacak; yalnızca 255 boy punch'ın pozisyonu değiştirilecek.
- **Changer sonucu (2026-11-26):** Kullanıcı `ATC_TEST4` load talebinde
  PunchChanger'ın `ACTION_REQUIRED`, DieChanger'ın `NO_ACTION` verdiğini
  bildirdi; bu karar beklenen sonuçla uyumlu.
- **İkinci aşama (2026-11-27):** Kullanıcı testin başarılı olduğunu bildirdi.
  Punch_Keeping, BIU-031 boy 255 punch'ı direct slide ile abkant üzerinde
  1400 pozisyonundan 1500 pozisyonuna kaydırdı.
- **Die ve PLC kayıtlarının son durumu:** Henüz ayrıca bildirilmedi.

## T05 — Aynı die'ın pozisyonunu değiştirme

- **Tarih:** 2026-11-27
- **Program:** `ATC_TEST5`, `ATC_TEST4` temel alınarak hazırlanacak.
- **Plan:** Punch, `ATC_TEST4` ile aynı takım ve pozisyonda kalacak;
  die, `ATC_TEST4` pozisyonundan 100 sağa kaydırılacak.
- **Beklenti:** PunchChanger `NO_ACTION`, DieChanger `ACTION_REQUIRED`;
  punch keeping çalıştırılırsa `NO_MOVE`, die keeping uygun koşullarda
  `DIRECT_SLIDE`.
- **Sonuç:** Kullanıcı PunchChanger'ın `NO_ACTION`, DieChanger'ın
  `ACTION_REQUIRED` verdiğini ve Die_Keeping'in `DIRECT_SLIDE` işlemini
  başarıyla yaptığını bildirdi. Gerçek die koordinatları, punch keeping
  davranışı ve PLC kayıtlarının son durumu ayrıca bildirilmedi.

## T06 — ATC_TEST5 programını tekrar yükleme

- **Tarih:** 2026-11-27
- **Program:** `ATC_TEST5` tekrar load ile talep edildi.
- **Sonuç:** Kullanıcı her iki changer'ın `NO_ACTION` verdiğini ve herhangi
  bir hareket oluşmadığını bildirdi. Test başarılı.

## T07 — Mevcut takımları koruyup die ekleme

- **Tarih:** 2026-11-27
- **Program:** `ATC_TEST6`, `ATC_TEST5` temel alınarak hazırlandı; bir adet
  200 boy die eklendi.
- **Beklenti:** Mevcut punch ve ilk die hareket etmeden kalacak; yalnızca yeni
  die load edilecek.
- **Sonuç:** Kullanıcı `ATC_TEST6` load edildiğinde mevcut punch ve die'a
  dokunulmadığını, yalnızca yeni 200 boy die'ın yüklendiğini bildirdi.
  Test başarılı; changer sonuçları ve pozisyonlar ayrıca bildirilmedi.

## T08 — Eklenen die'ı seçerek boşaltma

- **Tarih:** 2026-11-27
- **Program:** `ATC_TEST5` load edildi.
- **Changer ve listeler:** Punch `NO_ACTION`, die `ACTION_REQUIRED` verdi.
  Kullanıcı unload listesinde yalnızca 200 boy die, keep listesinde 255 boy
  die olduğunu ve unload drawer/slot bilgilerinin fiziksel kayıtla uyumunu
  doğruladı.
- **Sonuç:** Yalnızca 200 boy die boşaltıldı; diğer takımlara dokunulmadı.
  Kullanıcı testi başarılı olarak bildirdi.

## T09 — Mevcut takımları koruyup direct punch ekleme

- **Tarih:** 2026-11-27
- **Plan:** `ATC_TEST5` temel alınarak mevcut 255 boy punch ve die korunacak,
  40 boy, horn 0 direct punch eklenecek.
- **Sonuç:** Kullanıcı testin başarılı olduğunu bildirdi. Program adı,
  gerçekleşen slotlar, pozisyonlar ve ara liste sonuçları bildirilmedi.

## T10 — Eklenen direct punch'ı seçerek boşaltma

- **Tarih:** 2026-11-27
- **Plan:** `ATC_TEST5` load edilerek 40 boy punch'ın boşaltılması,
  255 boy punch ve die'ın yerinde tutulması önerildi.
- **Sonuç:** Kullanıcı testin başarılı olduğunu bildirdi. Hareket detayları,
  listeler ve son fiziksel durum ayrıca bildirilmedi.

## ATC_TEST7 — PunchHoleOffset kontrolü

- **Bildirim tarihi:** 2026-11-30
- **Abkant programı:** `ATC_TEST7` (255 boy ve 40 boy punch yan yana).
  Program tüm tool'larıyla (die dahil) yüklenir ve sökülür.
- **Sonuç:** Kullanıcı 40 boy punch için `PunchHoleOffset` = -1.5 mm girdi;
  iki punch arasındaki 1,5 mm fiziksel boşluk kapandı.
- **Not:** Bu sonuç ayrı bir offset kontrolü olarak kaydedildi; T11 sonucu
  henüz bildirilmedi. Die davranışı, drawer/slot, ara liste değerleri ve
  kontrol sonrası fiziksel durum ayrıca bildirilmedi.

## T12 — ATC_TEST7 sökme, offset kontrolü

- **Bildirim tarihi:** 2026-11-30
- **Sonuç:** Kullanıcı `ATC_TEST7` takımlarının offset dikkate alınarak
  başarıyla söküldüğünü bildirdi. Ardından `ATC_TEST7` tekrar yüklendi.

## T13 — Offsetli 40 boy punch'ı sağa kaydırma

- **Bildirim tarihi:** 2026-11-30
- **Program:** Yüklü `ATC_TEST7` üzerinden `ATC_TEST8` yüklendi.
- **Sonuç:** 40 boy punch direct slide ile sağa taşındı. 255 boy punch
  ve 255 boy die aynı konumda kaldı.

## T14 — Offsetli 40 boy punch'ı önceki konumuna alma

- **Bildirim tarihi:** 2026-11-30
- **Program:** `ATC_TEST8` sonrasında `ATC_TEST7` tekrar yüklendi.
- **Sonuç:** 40 boy punch direct slide ile eski pozisyonuna keep edildi.
  Koordinatlar ve ara liste sonuçları ayrıca bildirilmedi.

## ATC_TEST9 — Karma drag/direct punch yükleme sırasında hata

- **Bildirim tarihi:** 2026-11-30
- **Başlangıç:** Abkant boşken `ATC_TEST9` load edildi.
- **Program:** 1. istasyonda 40 boy direct punch, 2. istasyonda 255 boy
  drag punch bulunuyordu.
- **Sonuç:** Önce 255 boy drag punch, ardından 40 boy direct punch
  pozisyonuna yüklendi. Son direct punch sonrasında `Current_PunchIndex`
  sürekli arttı; Punch_Loading işlemi bitiremedi ve hata oluştu.
- **Durum:** Hata bildirimi; düzeltmenin derleme ve fiziksel tekrar test
  sonucu henüz bildirilmedi. Die yükleme sonucu ayrıca bildirilmedi.

## ATC_TEST7 ↔ ATC_TEST9 — Punch keeping ve buffer olayı

- **Bildirim tarihi:** 2026-11-30
- **İlk geçiş:** `ATC_TEST7` yüklendikten sonra `ATC_TEST9` yüklendi.
  Kullanıcı 255 boy drag punch'ın aynı pozisyonda kaldığını, sağındaki
  40 boy punch'ın keep edilerek yeni programdaki 1. konuma alındığını bildirdi.
- **Dönüş:** `ATC_TEST9` yüklüyken tekrar `ATC_TEST7` talep edildi.
  40 boy punch doğru yerinden alındı; ancak yeni konumu yerine mevcut
  konumunun 140 mm sağına, 255 boy punch'ın üzerine konulmaya çalışıldı.
  Kullanıcı hedefin `PKSH_BUF_Z_BUFFER_REQ` adımındaki `BufferTargetZ`
  üzerinden geldiğini bildirdi.
- **Durum:** İstenen dönüş tamamlanmış olarak bildirilmedi; fiziksel
  çarpışma ve olay sonrası takım konumları ayrıca doğrulanmalı.
- **Kod düzeltmesi:** Punch_Keeping V10 buffer hesabına tamamlanmış
  punch'lar da dahil edildi; derleme ve fiziksel tekrar test sonucu
  henüz bildirilmedi.

## ATC_TEST7 → ATC_TEST9 — Keeping tekrar denemesi

- **Bildirim tarihi:** 2026-12-01
- **Sonuç:** Kullanıcı offset sıfırken 40 boy punch'ın diğer tarafa
  alındığını, 255 boy punch ve 255 boy die'ın sabit kaldığını ve
  Keeping'in direct keep seçtiğini bildirdi.

## ATC_TEST9 → ATC_TEST7 — Keeping tekrar denemesi

- **Bildirim tarihi:** 2026-12-01
- **Sonuç:** Kullanıcı offset sıfırken 40 boy punch'ın karşı tarafa
  geri alındığını, 255 boy punch ve 255 boy die'ın sabit kaldığını ve
  Keeping'in direct keep seçtiğini bildirdi.

## ATC_TEST7 ↔ ATC_TEST9 — Sıfır olmayan offset ile buffer tekrarı

- **Bildirim tarihi:** 2026-12-01
- **Sonuç:** Kullanıcı sıfır olmayan offsette 40 boy punch'ın tekrar
  tekrar buffer'a taşındığını bildirdi. Yön ve deneme sayısı belirtilmedi.
- **Sonraya bırakılan konu:** `TargetBlocked` ve ilgili offsetli fiziksel
  aralıklar incelenecek. Canlı değerlerle neden henüz doğrulanmadı.
- **Not:** Tekrar denemelerinin toplam sayısı ve kullanılan güncel FB
  sürümü ayrıca bildirilmedi.

## ATC_TEST7 → ATC_TEST4 — Direct punch sökme ve die keeping

- **Bildirim tarihi:** 2026-12-01
- **Başlangıç:** `ATC_TEST7` fiziksel olarak yüklüydü.
- **Sonuç:** Kullanıcı 40 boy punch'ın direct unload ile söküldüğünü,
  255 boy punch'ın aynı pozisyonda kaldığını ve 255 boy die'ın yeni
  pozisyonuna 20 mm direct slide ile keep edildiğini bildirdi. Test başarılı.
- **Not:** Drawer/slot ve gerçek die koordinatları ayrıca bildirilmedi.

## ATC_TEST10 — İki drag punch eşleştirme kontrolü

- **Bildirim tarihi:** 2026-12-01
- **Program:** İki adet 255 boy drag punch ve iki adet 255 boy die.
- **Gözlem:** PunchChanger aynı drawer 1 içinden önce slot 4, sonra
  slot 3 seçti. Ancak kullanıcıya göre slot 4'teki punch, abkantta daha
  büyük Z hedefi yerine daha soldaki hedefle eşleştirildi.
- **Risk:** Soldaki hedef önce yüklenirse sonraki drag punch'ın yolunda
  kalabilir. Farklı drawer'lardan seçimde de büyük Z hedefinden başlanması
  ve drawer içi slot önceliğinin eşleştirmeyle uyumlu olması gerekiyor.
- **Durum:** Sıralama güncellemesi ve fiziksel tekrar testi bekleniyor;
  bu ilk denemede die yükleme sonucu ayrıca bildirilmedi. Güncelleme sonrası
  tekrar denemesi T15'te kaydedildi.

## T15 — ATC_TEST10 iki drag punch ve iki die yükleme

- **Bildirim tarihi:** 2026-12-01
- **Program:** `ATC_TEST10`; iki adet 255 boy drag punch ve iki adet
  255 boy die.
- **Punch yükleme:** Drawer 1 / slot 4'teki punch, programın daha büyük
  Z pozisyonuna eşleştirilerek önce drag load edildi. Ardından drawer 1 /
  slot 3'teki punch daha küçük Z pozisyonuna drag load edildi.
- **Sonuç:** Kullanıcı punch'ların doğru sırayla, çarpışma ve ilk
  punch'ın pozisyonunu bozma durumu olmadan yüklendiğini bildirdi.
  İki die da direct load ile sorunsuz yüklendi.
- **Not:** Gerçek Z koordinatları ve die drawer/slot bilgileri bildirilmedi.

## T16 — ATC_TEST10 iki drag punch ve iki die boşaltma

- **Bildirim tarihi:** 2026-12-01
- **Başlangıç:** T15 sonrası `ATC_TEST10` takımları yüklü.
- **Beklenen punch sırası:** Önce küçük Z'deki punch drawer 1 / slot 3'e;
  ardından büyük Z'deki punch drawer 1 / slot 4'e geri konulacak.
- **Sonuç:** Kullanıcı unload'un başarıyla tamamlandığını ve drag unload
  punch'ların öngörülen sırayla boşaltıldığını bildirdi.
- **Gözlem:** `Punch_DraggUnload` Done ile birlikte Error TRUE verdi;
  `DragUnloadErrorText` V5'te boştu. V6 ile kaynak U31 WH dragpos bulundu:
  WH henüz hazır değilken shuttle hata yerine beklemeli. V6'da düzeltildi
  ve kullanıcı sorunun çözüldüğünü bildirdi.
- **Not:** Die unload sonucu ayrıca bildirilmedi.

## T17 — ATC_TEST11 üç drag punch ve iki die yükleme/boşaltma

- **Bildirim tarihi:** 2026-12-01
- **Program:** `ATC_TEST11`; 1. punch 255, 2. punch 200, 3. punch 255 drag;
  iki adet 255 boy direct die.
- **Load:** Büyük Z'deki 3. punch (255) drawer 1 / slot 4'ten, ortadaki
  200'lük drawer 2 / slot 4'ten, en küçük Z'deki 1. punch (255) drawer 1 /
  slot 3'ten alınıp drag load edildi. Test başarılı.
- **Unload:** Program başarıyla boşaltıldı; punch'lar sırayla drawer 1 /
  slot 3, drawer 2 / slot 4 ve drawer 1 / slot 4'e döndü.
- **Sonuç:** Başarılı. Hata veya Done/Error çakışması bildirilmedi.
- **Not:** Gerçek Z koordinatları ve die drawer/slot bilgileri bildirilmedi.

## T18 — Üç drag punch ile geçici unload ve rotation planlaması

- **Simülasyon tarihi:** 2026-12-14
- **Başlangıç:** Yönleri 0 olan üç drag punch abkantta yüklü kabul edildi.
  Z değerleri temsili fiziksel merkezlerdir; sınırlar 0–1000, boşluk 0 ve
  üst slotlarda engel yok kabul edildi.

| Punch | Boy | Çekmece / slot | Eski Z / yön | Yeni Z / yön |
|---|---:|---|---|---|
| A | 255 | 1 / 3 | 150 / 0 | Kullanılmıyor |
| B | 200 | 2 / 4 | 400 / 0 | 700 / 0 |
| C | 255 | 1 / 4 | 650 / 0 | 400 / 1 |

- **Beklenen sıra:** A kalıcı unload; B geçici unload; C geçici unload;
  B yeni konumuna load; C rotation sonrası yeni konumuna load.
- **Planlayıcı sonucu:** Geçerli plan üretildi. Sıra A unload, B geçici
  unload, C geçici unload, B Z=700 load, C Z=400 load olarak beklentiyle
  eşleşti. C için yön değişimi gerektiği planlayıcı girdisine verildi.
- **Sınır:** Python testi V21 planlayıcı kodunun bir bölümünü çalıştırır;
  C'nin load sırasında döndürülmesi dahil worker hareketleri ve sensörler
  bu senaryoda simüle edilmedi. CODESYS derlemesi ve fiziksel makine testi
  yapılmadı.
- **Tekrar:** `python3 -m unittest discover -s tests -v`. Test ve varsayımlar:
  [V21 planlama simülasyonu](tests/README.md).
