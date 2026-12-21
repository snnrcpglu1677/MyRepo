# V21 rotation planlama simülasyonu

Çalıştırma: `python3 -m unittest discover -s tests -v` (Python 3.10+).

## Die Keeping V3

`test_die_keeping_integrated_planner.py`, çevrim planının hareketten önce
tamamlanmasını, örnek buffer/direct hareket dizisini, imkansız planı, envanter
değişiminde planın iptalini ve ±2 mm yerleştirmesinden nominal Z'ye son
kaydırmayı kontrol eder. Testler ST kodunun seçili bölümlerini simüle eder;
CODESYS derlemesi, PLC tarama süresi veya fiziksel makine güvenliği testi
değildir. Gerekli ana durum enum ekleri `Die_Keeping_Enum_Ekleri.txt`
dosyasındadır.

## Die Loading clamp kontrolleri

`test_die_loading_clamps.py` timer ve iki clamp geri bildirimini seçili ST
adımlarında kontrol eder. ±2 mm yer açma algoritmasını veya fiziksel clamp
açıklığını test etmez.

## Ardışık programlar

`test_successive_programs.py`, boş abkanttan başlayan ardışık programlarda
Changer ve State Machine ST gövdelerini ve seçili planlayıcı parçalarını
çalıştırır. İşçi bitişleri ve envanter yazımları modellenir; tam PLC/FB
entegrasyon testi değildir. Ayrıntılar: `Punch_Ardisik_Program_Test_Raporu.md`.

## Relocate V23

Planlayıcının ve seçili worker durumlarının ST alt kümesi simüle edilir;
90 operasyon sınırı, komşu zinciri, bazı sensör koşulları ve örnek karma
hareketler kontrol edilir. PLC tarama sırası, tam worker entegrasyonu,
CODESYS derlemesi ve fiziksel makine güvenliği test edilmez.

## DraggLoad V4

L13/L16 clamp ve punch kilidi koşulları ve son punch sonrası DR rampa
dönüşü seçili ST state'leriyle simüle edilir; PLC veya makine testi değildir.

## DraggUnload V8

U28 clamp ON state'i, her iki clamp sensörü ve süre koşulu için simüle edilir;
PLC veya fiziksel makine testi değildir.

## Direct unload V7

Seçili shuttle state'leri clamp OFF sensörleri, arm teslim sırası ve
rotation pickup hedefleri için simüle edilir; PLC veya makine testi değildir.

## Punch Keeping V13: temel hareketler

Seçili ST state'leri DX safety, pick-place DR mesafeleri ve kesintide aktif
eksen isteklerinin kesilip idle'a geçilmesi için simüle edilir. PLC veya
fiziksel makine testi değildir.

## Punch Keeping V13: yer açma

Seçili ST state'leri; kaynak punch'ın yer açma amacıyla kaydırılmaması,
iki tarafın uygunluğu, zincir açma/geri alma, final ve buffer yerleştirme,
kayıt güncellemesi, fiziksel offset ve kesinti davranışı için simüle edilir.
PLC veya fiziksel makine doğrulaması değildir.

## Loading V9 / Keeping V13 hareket takibi

Mevcut state simülasyonları yeni sürümlerde yeniden çalıştırılır; ek olarak
plan adımlarının sırası, fiziksel Z, direct/drag kimliği, indeks ilerlemesi,
buffer ve geçersiz plan durumları kontrol edilir. PLC veya makine testi değildir.

## SubDraggKeep V4

Seçili ST state'leri DX safety hedefi ve Stop'ta bu FB'nin kullandığı eksen
isteklerinin kesilmesi için simüle edilir; fiziksel duruş test edilmez.

## SubDraggDirectRotation V3

Seçili ST state'leri drag DR ön hareketi, direct teslimde kilit sırası, eksen
hedefleri ve Stop için simüle edilir; PLC veya fiziksel makine testi değildir.

## SubDragLoad V3

Seçili ST state'leri safety ve arm pickup hedefleriyle Stop/Error istek ve
DR rampa davranışını simüle eder; PLC veya fiziksel duruş testi değildir.

## SubDragUnload V4

Seçili ST state'leri, Stop'ta isteklerin kesilmesi ve iki dalda sürükleme
öncesi DR konumlandırması için simüle edilir; fiziksel hareketler test edilmez.

## Direct load V9: temel hareketler

`test_punch_loading_v7.py`, güncel V9 ST dosyasındaki seçili state'leri
çalıştırır: rotationsuz drawer → DX → Z akışı, rotation sonrası arm'dan
çıkarma, iki DR yerleştirmesi öncesi punch unlock ve dört göreli DR
hareketinde kesinti sonrası hedefin korunması. Yönün başlangıcı, rotation
koşulları, kayıt ve yön uyuşmazlığı hataları da simüle edilir. Son punch'ta
arm 180° ve kilit koşulları beklenirken kayıt/sayaç tekrarlanmaz; ara punch
geçişi beklemez.
Bu testler tam PLC çevrimi, CODESYS derlemesi veya makine güvenlik testi değildir.

## Direct load V9: yer açma

`test_punch_loading_v8.py`, güncel V9 ST planlayıcı ve seçili hareket state'lerini;
dört boşluk durumu, zincir sırası, sınırlar, kayıt, reset ve arm beklemesi
için simüle eder. Tam PLC çevrimi, CODESYS derlemesi veya makine güvenlik
testi değildir.

## A-B-C senaryosu

Tüm punch'lar drag ve başlangıç yönleri 0 kabul edilir. Sayılar temsili fiziksel
Z merkezleridir; sınırlar 0–1000, boşluk 0 kabul edilir. Üst slotlarda engel
oluşturan başka punch yoktur.

| Punch | Genişlik | Çekmece / slot | Eski Z | Yeni Z | Hedef yön |
|---|---:|---|---:|---:|---:|
| A | 255 | 1 / 3 | 150 | Kullanılmıyor | — |
| B | 200 | 2 / 4 | 400 | 700 | 0 |
| C | 255 | 1 / 4 | 650 | 400 | 1 |

Beklenen işlem sırası: A kalıcı unload; B geçici unload; C geçici unload;
B load (Z=700); C load (Z=400). C için yön değişimi gerektiği planlayıcı
girdisine verilir; C'nin load sırasında döndürülmesi worker'ın görevidir.

Test, V23 dosyasındaki temel planlayıcı ST kodunun sınırlı bir bölümünü Python'a
çevirerek çalıştırır. Preflight, dispatcher, worker hareketleri ve sensörleri
bu senaryoda çalıştırılmaz; sonuç CODESYS derlemesi veya makine güvenlik testi
değildir.
