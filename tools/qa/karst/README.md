# Kayalıklar ve zemin için görüntü kontrolleri

Ana oyunda aynı görüntü ayarlarıyla [karst.fst](../karst.fst) rotasını iki sürümde de çalıştırın. Taşlık alanda 24 ve 60 metreyi geçerken aynı taşın yerini, yamaçta ince çizgilerin titreşimini ve yol kenarındaki oyukların gölgelerini karşılaştırın. Uzaklıklar ölçülmüş arazi yüzeyine göredir. Kabartma her noktada gerçek mesafeyi biraz değiştirebilir. GPU kare süresini aynı donanımda ve aynı karelerde ölçün.

## İsteğe bağlı WebGPU testi

[probe.mjs](probe.mjs) doğrudan depodaki `ground()` fonksiyonunu hazır `harita-v1` paketinin BC7 renk ve yükseklik, BC5 normal ve RGBA gürültü dokularıyla çalıştırır. Node.js 24 ve BC sıkıştırması destekleyen bir WebGPU bağdaştırıcısı gerekir. Linux'ta Vulkan kullanılır. Depo kökünde çalıştırın.

```sh
npm ci --prefix tools/qa/karst --ignore-scripts
node tools/qa/karst/probe.mjs
```

Önceki sürümü ölçmek için aynı komutun sonuna o sürümün `shaders` klasörünü içeren dizini ekleyin. Örneğin `node tools/qa/karst/probe.mjs ../eski-surum` güncel harita paketiyle eski kodu çalıştırır. Dizin verildiğinde regresyon eşikleri uygulanmaz.

- Geçiş testi 16 taramanın her birinde 4.096 dünya konumu kullanır. Her konumda örnekleme türevleri ve maske sabittir. Uzaklık 23,99 → 24,01 m ve 59,99 → 60,01 m arasında değişir. `rgbMAE` doğrusal RGB'deki ortalama mutlak kanal farkıdır. `maxDelta` renk, yükseklik ve normal bileşenleri arasındaki en büyük mutlak farktır.
- Tekrar testi, arazide `ground()` ile okunan 11 taramada 100 m mesafeyi ve 10 cm/piksel ölçeğini kullanır. Her taramada parlaklığı X ve Z yönlerinde bir tarama genişliği ötedeki parlaklıkla karşılaştırır. `meanAbsoluteCorrelation` bu 22 Pearson katsayısının mutlak değerlerinin ortalamasıdır. `contrast` tarama başına parlaklık standart sapmalarının ortalamasıdır. Bu ölçüler yalnızca seçilen periyot ve ölçeği kapsar.
- `samples` aynı 11 tarama için her `ground()` çağrısında çalışan örnekleme fonksiyonlarını sayar. Piksel boyu mesafenin binde biridir. Bu sayıya doku filtreleme, önbellek, paralel yürütme, diğer yüzeyler ve ışıklandırma dahil değildir. Gerçek GPU maliyeti için kare profili gerekir.
