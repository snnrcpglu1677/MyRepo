# V21 rotation planlama simülasyonu

Çalıştırma: `python3 -m unittest discover -s tests -v` (Python 3.10+).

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

Test, V21 dosyasındaki planlayıcı ST kodunun sınırlı bir bölümünü Python'a
çevirerek çalıştırır. Preflight, dispatcher, worker hareketleri ve sensörleri
bu senaryoda çalıştırılmaz; sonuç CODESYS derlemesi veya makine güvenlik testi
değildir.
