# Harita neden 2010 oyunu gibi duruyordu?

Altı sabit kare (`tools/qa/rig/scenes.json` içindeki yol, koru, sahil, yamac, orman, tas) tek tek incelendi ve Epic'in Electric Dreams örneğinin kurulumuyla karşılaştırıldı. Nedenler, resmi ne kadar yaşlandırdıklarına göre sıralıdır.

| | Resmi eskiten | Electric Dreams ne yapıyor? | Haritada ne vardı? | Bu dalda ne oldu? |
|---|---|---|---|---|
| 1 | **Yamaçların biçimi** | Hendek ve uçurumlar, gerçek kayadan taranmış parçaların bir eğri boyunca üst üste bindirilmesiyle kuruluyor | Yol kenarı, iki metrelik yükseklik ağının yuvarlak tümseğiydi. Kaya yalnızca üstüne boyanmıştı | Yolların iki yanı ölçülüyor, dik yerlere taranmış uçurum parçaları gömülüyor: 56 bin parça, altı model ([usjek.py](../tools/karta/usjek.py), [litice.py](../tools/karta/litice.py)) |
| 2 | **Zemin malzemesi** | Taranmış yüzeyler, yüksekliğe göre birbirine karışıyor | Kireçtaşı neredeyse beyazdı. Kaya, toprak ve ot sınırları gürültü desenine benziyordu | Kaya artık iki gerçek karst yamacının kendi çizgisi boyunca çıkıyor ve gerçekten kabarıyor ([tlo.py](../tools/karta/tlo.py), `bonesAt`) |
| 3 | **Bitkiler** | Taranmış yapraklar, yoğun, çok katlı, içi karanlık taçlar | Yapraklar hesapla çizilmiş düz renk şekillerdi. Taçlarda derinlik yoktu, yakın çalılar kara lekeydi, çim seyrek çubuklardı | Her yaprak ve iğne gerçek bir fotoğraftan kesildi, damarı ve lekesiyle dallara yeniden dizildi ([lisce.py](../tools/karta/lisce.py)). Uzak ağaçların resimleri aynı yapraklarla yeniden çekildi ([daleke.py](../tools/karta/daleke.py)). Her yaprak demetinin kendi ağacından aldığı gölge hesaplandı ([krosnje.py](../tools/karta/krosnje.py)), çalı ağları uzun süre korunuyor, yol kenarına üçüncü bir çim katı geldi |
| 4 | **Işık** | Lumen ile yansıyan ışık | Gölge düz griydi, yerden ve kayadan dönen ışık yoktu, film eğrisi siyahları kaldırıyordu | Her yüzey, durduğu zeminin güneşte yansıttığı rengi alıyor (`settle`, `skyLight`), temas gölgesi 130 metreye kadar uzandı, yeni film eğrisi |
| 5 | **Asfalt** | (örnekte yol yok) | Hesaplanmış düz gri, baştan sona aynı | Taranmış eski asfaltın taneleri ve kabartısı, her seksen metrede başka yaş, ana yolda kendi başına yenilenen şeritler, lastik izi, yağ şeridi, ek yeri, zift dolgusu, yama (`laid`, `poured`, `asphalt`) |
| 6 | **Uzaklık ve gökyüzü** | Sis kartları ve katman katman uzaklık | Uzak dağlar yakın tepeler kadar koyuydu, uzaklaştıkça solmak yerine maviye boyanıyordu. Bulutlar günün her saatinde aynı akşam güneşinden aydınlanıyordu | Ovaya ve kıyıya çöken, sırtlara doğru incelen yaz pusu (`airDepth`), yukarıda koyu ufukta ak gökyüzü (`atmos`), o saatin güneşinden ışık alan bulutlar (`cloudLit`) |
| 7 | **Çayırın uzağı** | Otlar uzakta da öbek öbek | Yirmi metre ötede tek renk, kaya ile otun sınırı ağın üçgenlerini gösteriyordu | Saman, taze ot ve yüksek öbekler birbirine karışıyor, aynı hesabı hem zemin hem otlar kullanıyor (`sod`). Öbeklerin boyu ve sıklığı yere göre değişiyor. Kaya ile ot arasındaki sınır pürüzlü |

Resim aracının kendi eksikleri oyunun suçu değildir: araçta deniz yüzeyi, arabalar ve insanlar yoktur. İlk turun resimlerinde gökyüzü de aracın kendi yapıştırmasıydı ve oyundakinden yavandı. Araç artık oyunun bulut kubbesini kendi kaynağından üretip kullanıyor ([dome.mjs](../tools/qa/rig/dome.mjs)). Bu yüzden eski ve yeni kareler yalnızca aynı araçla çizildiğinde karşılaştırılabilir.

## Hâlâ zayıf olanlar

- **Yaprakların türü her ağaçta tutmuyor.** Fotoğraflar gerçek ama Poly Haven'da Akdeniz ağaçlarının çoğu yok, en yakın benzeri kullanıldı. Tüylü meşenin lobları başka bir yaprağa kesildi. Katırtırnağı ve kır çiçekleri hâlâ çizim.
- **Dallar düz kart.** Yapraklar tek tek model değil, dal resimleri. Bir kola yaklaşıldığında düzlükleri belli oluyor.
- **Nanite yok.** Bir kaya parçası 12 bin üçgen. Burnunuzu dayadığınızda Electric Dreams'teki ayrıntıyı vermez.
- **Işık gerçek zamanlı ışın izleme değil.** Yansıyan ışık, zeminin ortalama renginden geliyor. Duvardan duvara renk geçişi yalnızca ekrandaki kısa mesafede var.
- **Uzak ağaçlar resim.** 50 pikselin altındaki ağaçlar altmış dört yönden çekilmiş resimlerle çiziliyor ve biraz bulanık.
- **Ağaca çok yaklaşınca** dallar kamera önünde kesiliyor. Artık noktalanmıyorlar, yaprak yaprak kayboluyorlar (`lensLeft`, `inTurn`). Çalıların sapları bir buçuk metreden yakında çizilmiyor, çünkü kaba ağları kıymık gibi duruyordu.
- **Asfalt yamaları** köşeli. Gerçek yolda da öyledir ama üst üste geldiklerinde hesaplandıkları belli oluyor.
- **Bulutlar tek bir kubbe.** Işıkları artık doğru ama biçimleri gün boyu aynı.

## Tahmini yük

Buradan oyun derlenemedi ve kare hızı ölçülemedi. Aşağıdakiler 1440p'de RTX 5060 Ti için hesaba dayalı tahmindir.

| Eklenen | Tahmin |
|---|---|
| Kaya duvarları, gölgeleriyle | 0,3 – 0,6 ms |
| Karst zemini ve kabartısı | 0,3 – 0,5 ms |
| Yakın çim katı, sıklaşan uzak çim | 0,4 – 0,8 ms |
| Çalı ve ağaç ağlarının daha uzun kalması | 0,3 – 0,7 ms |
| Yansıyan ışık, temas gölgesi, asfalt | 0,2 – 0,4 ms |
| Asfalt geçmişi, çayır öbekleri, hava ve bulut ışığı | 0,2 – 0,5 ms |
| Fotoğraf yapraklar | 0 – 0,2 ms, aynı ağ ve aynı boyda doku |
| **Toplam** | **1,7 – 3,7 ms** |
| Ekran kartı belleği | yaklaşık 115 MB |

Ağır gelirse sırayla şunları kısın: `wild_woods.cpp` içindeki `d.layers[10]` menzili (19 m), `cull.wgsl` içindeki `small` çarpanları, `usjek.py` içindeki yamaç aralığı (19 m).

## Kaynak ve lisans

Electric Dreams'ten yalnızca yöntem alındı, hiçbir dosyası kullanılmadı. Kaya, zemin, asfalt ve yaprak taramaları Poly Haven'dan ve CC0 ([kaya ve zemin](../licenses/Poly-Haven-Litice.txt), [yapraklar](../licenses/Poly-Haven-Lisce.txt)).

- [Electric Dreams Environment](https://dev.epicgames.com/documentation/en-us/unreal-engine/electric-dreams-environment-in-unreal-engine)
- [Procedural Content Generation in Electric Dreams](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-in-electric-dreams)
