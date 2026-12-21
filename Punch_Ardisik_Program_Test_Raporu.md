# Punch ardışık program test raporu

## Sonuç ve kapsam

Python testleri geçti; ancak **istenen bütün FB'lerin birlikte, eksiksiz PLC
çevrimi simülasyonu henüz yapılmadı**. `PunchChanger V16` ve `State_Machine V4`
ST gövdeleri, `Punch_Loading V9` ve `Punch_Relocate V23` planlayıcılarının
seçili ST parçaları çalıştırıldı. İşçi FB'lerin tamamı bu ardışık senaryoda
çalıştırılmadı: hareketin başarıyla bitmesi, ara fiziksel kayıt yazımları ve
son satır eşlemesi Python modeliyle temsil edildi. İlk faz seçimi test edildi;
State Machine'in tüm fazları worker'larla birlikte çevrim çevrim yürütülmedi.

Diğer Python testleri Loading, Keeping, Relocate, Unloading, Drag Load/Unload
ve Relocate alt FB'lerinin seçili state veya plan parçalarını ayrıca sınar.
ST-Python alt küme çevirisi CODESYS yürütücüsü değildir; özellikle PLC scan
sırası, tüm I/O, timerlar, eksen fiziği ve eşzamanlı FB'leri temsil etmez.

Kullanıcı CODESYS'e aktarımda derleme hatası almadığını bildirdi; bu raporda
ayrı bir CODESYS derlemesi veya fiziksel makine testi yapılmadı. Sonuç,
makine güvenliği veya tüm senaryoların başarıyla tamamlandığı kanıtı değildir.

## Ardışık senaryo

Tüm punch genişlikleri 100 mm, Z sınırları 0–1000 mm, global Z ve punch hole
offsetleri 0 kabul edildi. A ve C drag; B ve D direct punch'tır. Parantezdeki
konumlar program merkezi Z'dir; yön `0`/`1` olarak gösterilir.

1. **Boş abkant → P1:** A(100,0), B(300,0), C(500,0). Gerçek Changer
   A/C için drag load ve B için direct load listesi oluşturdu; gerçek
   State Machine ilk faz olarak drag load seçti. Yüklemelerin tamamlanması
   ve kayıtlar modelle temsil edildi.
2. **P1 → P2:** D(400,0) eklendi. Changer direct yükleme listesine D'yi
   koydu, State Machine önce keep fazını seçti. Gerçek Loading yer açma
   planı B'yi 300→295 kaydırmayı, D'yi 398'den takıp 400'e getirmeyi ve
   B'yi 300'e geri almayı planladı. Bu operasyonların uygulanması modellendi.
3. **P2 → P3:** A 100→500, C 500→100; D yönü 0→1. Gerçek State Machine
   Relocate fazını seçti. Gerçek Relocate planlayıcı sırasıyla B'yi
   600'e (602'den takma), D'yi 700'e (702'den takma) buffer'a taşıdı;
   A ve C için geçici unload, A(500) ve C(100) için yeniden load planladı;
   B'yi 300'e getirdi; B'yi 295'e açtı, D'yi rotation sonrasında 398'den
   400'e yerleştirdi ve B'yi 300'e geri almayı planladı. Bu işlem dizisinin
   fiziksel uygulanması ve final envanteri modelle temsil edildi.
4. **P3 tekrarı:** Modelin final envanteriyle Changer `NO_ACTION` üretti.
5. **P3 → P4:** A programdan çıkarıldı. Changer/Relocate A için kalıcı
   unload planladı; C için geçici unload/load da planlandı. Model sonunda
   A'nın `PunchUsed` değeri FALSE, kalan sıralama B/C/D oldu.

P2 ve P3'te kullanılan örneklerin her birinde **−2 mm** takma; P3'teki
buffer yerleştirmelerde **+2 mm** takma planlandı. Mevcut ayrı plan testleri
boş, tek taraf dolu, iki taraf dolu, tam 5 mm boşluk, kaynak zinciri,
sınır ve 90 operasyon sınırını da sınar.

## Tekrarlama

Depo kökünden:

```sh
python3 -m unittest discover -s tests -q
```

Ardışık senaryayı tek başına çalıştırmak için:

```sh
PYTHONPATH=tests python3 -m unittest -v test_successive_programs
```

## Açık kalan doğrulama

Tam istenen kapsam için Changer → State Machine → bütün punch ana ve alt
FB'lerinin gerçek scan sırası, gerçek global veri paylaşımı ve TON/eksen/I/O
modelleriyle birleştirilmesi; pause/reset/abort, hata, zamanlama ve fiziksel
interlock senaryolarının yürütülmesi gerekir. Bu çalışma bu rapordaki Python
testleriyle tamamlanmış sayılmamalıdır.
