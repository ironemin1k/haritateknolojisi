# Harita neden 2010 oyunu gibi duruyordu?

Altı sabit kare (`tools/qa/rig/scenes.json` içindeki yol, koru, sahil, yamac, orman, tas) tek tek incelendi ve Epic'in Electric Dreams örneğinin kurulumuyla karşılaştırıldı. Nedenler, resmi ne kadar yaşlandırdıklarına göre sıralıdır.

| | Resmi eskiten | Electric Dreams ne yapıyor? | Haritada ne vardı? | Bu dalda ne oldu? |
|---|---|---|---|---|
| 1 | **Yamaçların biçimi** | Hendek ve uçurumlar, gerçek kayadan taranmış parçaların bir eğri boyunca üst üste bindirilmesiyle kuruluyor | Yol kenarı, iki metrelik yükseklik ağının yuvarlak tümseğiydi. Kaya yalnızca üstüne boyanmıştı | Yolların iki yanı ölçülüyor, dik yerlere taranmış uçurum parçaları gömülüyor: 56 bin parça, altı model ([usjek.py](../tools/karta/usjek.py), [litice.py](../tools/karta/litice.py)). Yuvarlak deniz kayasının üstüne çatlaklı, tabakalı bir kireçtaşı yüzü bindirildi (`broken`), iki yüz metreden uzaktaki uçurum aynı kırıkları kendi boyunda okuyor. |
| 2 | **Zemin malzemesi** | Taranmış yüzeyler, yüksekliğe göre birbirine karışıyor | Kireçtaşı neredeyse beyazdı. Kaya, toprak ve ot sınırları gürültü desenine benziyordu | Kaya artık iki gerçek karst yamacının kendi çizgisi boyunca çıkıyor ve gerçekten kabarıyor ([tlo.py](../tools/karta/tlo.py), `bonesAt`). Toprak, yaprak ve ot resmi artık dik yere yandan seriliyor (`drape`, `lie`), eskiden yukarıdan yapıştırıldığı için yamaçta uzuyordu. Kayanın sarısı alındı (`greyed`). Otların arasında taş kırığı ve kuru yaprak, yol kenarında kaya levhası yerine yolun kendi çakılı var. |
| 3 | **Bitkiler** | Taranmış ağaçlar, yoğun, çok katlı, içi karanlık taçlar | Ağaçlar kuralla üretilmiş gövdelere takılı düz kartlardı, yapraklar hesapla çizilmiş şekillerdi, çim seyrek çubuklardı | Ağaç ve çalıların gövdesi, dalları ve yapraklarının yeri artık gerçek ağaç taramalarından geliyor ([stabla.py](../tools/karta/stabla.py)). Yapraklar gerçek fotoğraf ([lisce.py](../tools/karta/lisce.py)). Yakında tek tek dal, biraz ötede öbek, uzakta altmış dört yönden çekilmiş resim ([daleke.py](../tools/karta/daleke.py)). Başaklı otlar, ısırgan, eğrelti ve kır çiçekleri de taranmış model ([trave.py](../tools/karta/trave.py)). Çamların iğneleri uzakta tüy gibi kalıyor, geniş yaprağa dönmüyor. Gövdeleri taranmış çam kabuğu giyiyor. Meşe, pırnal ve ceviz dolu, yuvarlak taçlı (`doubled`). |
| 4 | **Işık** | Lumen ile yansıyan ışık | Gölge düz griydi, yerden ve kayadan dönen ışık yoktu, yaprağın arkasından güneş geçmiyordu | Her yüzey, durduğu zeminin güneşte yansıttığı rengi alıyor (`settle`, `skyLight`). Gölgedeki yer, ekranda çevresinde gördüğü güneşli yüzeylerden ışık topluyor (`contactVisibility`). Yaprak iki yüzlü aydınlanıyor: önden mat, arkadan saydam (`blade`). Dağ yolunda ve ormanda da havada güneş huzmesi var (`airMarch`) |
| 5 | **Asfalt** | (örnekte yol yok) | Hesaplanmış düz gri, baştan sona aynı | Taranmış eski asfaltın taneleri ve kabartısı, her seksen metrede başka yaş, ana yolda kendi başına yenilenen şeritler, lastik izi, yağ şeridi, ek yeri, zift dolgusu, yama (`laid`, `poured`, `asphalt`) |
| 6 | **Uzaklık ve gökyüzü** | Sis kartları ve katman katman uzaklık | Uzak dağlar yakın tepeler kadar koyuydu, uzaklaştıkça solmak yerine maviye boyanıyordu. Bulutlar günün her saatinde aynı akşam güneşinden aydınlanıyordu | Ovaya ve kıyıya çöken, sırtlara doğru incelen yaz pusu (`airDepth`), yukarıda koyu ufukta ak gökyüzü (`atmos`), o saatin güneşinden ışık alan bulutlar (`cloudLit`). Gökteki büyük, bulanık leke lif lif ince buluta ve kenarı yırtık alçak buluta dönüştü. |
| 7 | **Çayırın uzağı** | Otlar uzakta da öbek öbek | Yirmi metre ötede tek renk, kaya ile otun sınırı ağın üçgenlerini gösteriyordu | Saman, taze ot ve yüksek öbekler birbirine karışıyor, aynı hesabı hem zemin hem otlar kullanıyor (`sod`). Öbeklerin boyu ve sıklığı yere göre değişiyor. Kaya ile ot arasındaki sınır pürüzlü. Yaz yamaçları yer yer saman rengi, su tutan yerler yeşil (`parched`). |
| 8 | **Resmin bütünü** | Yumuşak, film gibi bir kare | Her yaprak ve çakıl keskinleştirilmişti, siyahlar dipsizdi, yeşiller parlıyordu. Resim "HDR" bir telefon fotoğrafına benziyordu | Keskinleştirme üçte birine indi, gölgelerin dibi açıldı, yeşiller zeytine kaydı. Parlaklık, koyuluk ve yeşilin tonu, hedef karelerle yan yana ölçülerek ayarlandı |
| 9 | **Korkuluklar** | (örnekte yol yok) | Ana yolun korkulukları, renk eşiği tuttuğu için sera naylonu gibi bembeyaz parlıyordu | Dalgalı, mat, akıntı izli galvaniz |

Resim aracının kendi eksikleri oyunun suçu değildir: araçta deniz yüzeyi, arabalar ve insanlar yoktur. İlk turun resimlerinde gökyüzü de aracın kendi yapıştırmasıydı ve oyundakinden yavandı. Araç artık oyunun bulut kubbesini kendi kaynağından üretip kullanıyor ([dome.mjs](../tools/qa/rig/dome.mjs)). Bu yüzden eski ve yeni kareler yalnızca aynı araçla çizildiğinde karşılaştırılabilir.

## Hâlâ zayıf olanlar

Hedef, [#6](https://github.com/ironemin1k/haritateknolojisi/pull/6)'daki altı kare. Ana yol, sahil yolu ve karst yamaç onlara çok yaklaştı, dağ yolu biraz, koru ve orman kenarı daha geride.

- **Türler birebir değil.** Poly Haven'da Akdeniz ağaçlarının çoğu yok. Kayın, ceviz ve pırnal jakaranda gövdesiyle, zeytin Güney Afrika ağaçlarının gövdesiyle kuruldu. Yaprakları doğru türe en yakın fotoğraflar. Hedefteki gibi şemsiye taçlı yaşlı karaçam yok, eldeki tek çam taraması genç bir ağaç. Bunu ancak ücretli bir tarama paketi (örneğin Megascans ağaçları) ya da elle modellenmiş ağaçlar kapatır.
- **Aynı ağaç tekrar ediyor.** Tür başına bir ile üç model var, yön, boy ve ton değişiyor.
- **Karst yamaç hedefteki kadar kırıklı değil.** Blok ve çatlak artık okunuyor ama blokların arasındaki derin gölge gerçek bir oyuktan gelmiyor. Çok dik yol bankelerinde çıplak kaya yakından yumuşak duruyor.
- **Sabah pusu ve ışık huzmesi zayıf.** Hedefteki orman karesi alçak güneşte sisli, oyunun o saatinde güneş yüksek ve hava açık.
- **Katırtırnağı, servi, ardıç ve zakkum** hâlâ eski kart modeller. Papatya, gelincik ve ada çayının serbest taraması yok: aynı yapıdaki iki kır çiçeğinin taraması, taç yaprakları boyanarak onların yerine geçiyor.
- **Hayat yok.** Resimlerde araba, insan, hayvan ve rüzgâr görünmüyor. GTA 6 karesini yaşayan bir yer yapan şeylerin yarısı bunlar ve bu dalın konusu değil.
- **Nanite yok.** Bir kaya parçası 12 bin üçgen. Burnunuzu dayadığınızda Electric Dreams'teki ayrıntıyı vermez.
- **Işık gerçek zamanlı ışın izleme değil.** Yansıyan ışık, zeminin ortalama renginden geliyor. Duvardan duvara renk geçişi yalnızca ekrandaki kısa mesafede var.
- **Uzak ağaçlar resim.** 50 pikselin altındaki ağaçlar altmış dört yönden çekilmiş resimlerle çiziliyor. Resimler büyüdü ama yakından bulanık.
- **Ağaca çok yaklaşınca** dallar kamera önünde kesiliyor. Artık noktalanmıyorlar, yaprak yaprak kayboluyorlar (`lensLeft`, `inTurn`).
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
| Gerçek ağaçlar ve otlar: gölgelerle birlikte karede 2 – 9 milyon üçgen | 1,5 – 4 ms |
| Gölgelerin çevreden topladığı ışık | 0,1 – 0,3 ms |
| Yandan serilen zemin, uzak uçurumun ve kayaların çatlakları, lifli bulut | 0,4 – 0,9 ms |
| **Toplam** | **3,7 – 9 ms** |
| Ekran kartı belleği | yaklaşık 570 MB, çoğu ağaç dokuları |

Üçgen sayıları gerçek: `node tools/qa/rig/render.mjs work/deneme --sure 1 koru` her kare için yazar. En ağır kare karst yamaç, en hafifi ana yol.

Ağır gelirse sırayla şunları kısın:

1. `cull.wgsl` içindeki `small` çarpanları (.42 ve .70). Büyütünce ağaçlar resme daha erken döner, karedeki üçgenlerin yarısı buradadır.
2. `cull.wgsl` içindeki `(metre-40.)/12.`. Büyütünce en ayrıntılı ağaç yalnızca çok yakında çizilir.
3. `wild_woods.cpp` içindeki `d.layers[3]` ve `d.layers[10]` menzilleri (64 m ve 19 m).
4. `stabla.py` içindeki `CROWN`. 2048 yerine 1024 yaklaşık 200 MB geri verir, uzak ağaçlar bulanıklaşır.

## Kaynak ve lisans

Electric Dreams'ten yalnızca yöntem alındı, hiçbir dosyası kullanılmadı. Kaya, zemin, asfalt, yaprak, ağaç ve kabuk taramaları Poly Haven'dan ve CC0 ([kaya ve zemin](../licenses/Poly-Haven-Litice.txt), [yapraklar](../licenses/Poly-Haven-Lisce.txt), [ağaçlar ve otlar](../licenses/Poly-Haven-Stabla.txt)).

- [Electric Dreams Environment](https://dev.epicgames.com/documentation/en-us/unreal-engine/electric-dreams-environment-in-unreal-engine)
- [Procedural Content Generation in Electric Dreams](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-in-electric-dreams)
