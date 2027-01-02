# MAESTRAL · Hırvatistan haritası

MAESTRAL'in Hırvatistan dünyasını düzenlemek ve test etmek için ayrı çalışma alanı. Araziyi, yolları, yerleşimleri, bitki örtüsünü, denizi ve atmosferi burada geliştirebilirsiniz. Oyunu çalıştırmak veya C++ kodunu derlemek için ana proje gerekir.

## Başlangıç

Windows x64, Git ve Python 3.12 x64 kurulu bir bilgisayarda PowerShell'i açın. İlk kurulum için internet bağlantısı ve yaklaşık 6 GB boş disk alanı ayırın.

```powershell
git clone https://github.com/ironemin1k/haritateknolojisi.git
cd haritateknolojisi
.\kur.cmd
```

`kur.cmd` ayrı bir Python ortamı kurar, arazi önizlemesini üretir, [hazır dünya paketini](https://github.com/ironemin1k/haritateknolojisi/releases/tag/harita-v1) indirir, taranmış kaya ve zemin katmanlarını ekler, ağaçlara fotoğraftan kesilmiş yapraklar takar, yol yarmalarını, kaya öbeklerini ve orman altını kurar, çevre gölgelendiricilerini hazırlar ve dokuz denetimi çalıştırır. İndirme kesilirse aynı komutu tekrar çalıştırın. Tamamlanmış parçalar yeniden kullanılacaktır.

**Yola çıkmadan önce** paketi bir kez kurun. Ağaçların dal ve yaprak modellerini de değiştirecekseniz ek olarak `py -3.12 harita.py indir drvo` çalıştırın. Bu işlemlerden sonra önizleme ve testler çevrim dışı çalışır.

| İçerik | Konum | Ne zaman gerekir? |
|---|---|---|
| Kaynaklar, sekiz yükseklik karosu, yol girdileri ve festival haritası | Git deposu | Her çalışmada |
| Hazır dünya, yaklaşık 1,15 GB indirme | `bin/data/wild` | Mevcut geometriyi denetlerken ve yeni dünya üretirken |
| Ağaç üretiminin ilk girdileri, yaklaşık 381 MB indirme | `inputs/drvo` | Yalnızca `drvo.py` ile modelleri yeniden üretirken |

İndirici her parçayı ve birleşik ZIP'i SHA-256 ile doğrular. Dosyaları değiştirdiyseniz üzerine yazmaz. Temiz bir karşılaştırma paketi için `py -3.12 harita.py indir --hedef work/orijinal` kullanın. ZIP'ler `cache/` içinde kalır.

## Nereden başlamalı?

| Çalışma | Kaynak dosyalar |
|---|---|
| Bölge yerleşimi, yükselti, akarsu ve göller | [compose.py](tools/karta/compose.py), [land.py](tools/karta/land.py), [fluvial.py](tools/karta/fluvial.py) |
| Yollar, kavşaklar ve tüneller | [network.py](tools/karta/network.py), [roads.py](tools/karta/roads.py), [mend.py](tools/karta/mend.py), [road.wgsl](shaders/road.wgsl) |
| Şehir, ev, avlu ve sanayi | [places.py](tools/karta/places.py), [gradovi.py](tools/karta/gradovi.py), [dom.py](tools/karta/dom.py), [dvorista.py](tools/karta/dvorista.py), [radovi.py](tools/karta/radovi.py) |
| Ağaçlar, çalılar ve tarlalar | [drvo.py](tools/karta/drvo.py), [woods.py](tools/karta/woods.py), [brnistra.py](tools/karta/brnistra.py), [pastures.py](tools/karta/pastures.py) |
| Kaya öbekleri, orman altı ve orman kenarları | [sastav.py](tools/karta/sastav.py) |
| Taranmış kaya duvarları, karst zemini, asfalt | [litice.py](tools/karta/litice.py), [usjek.py](tools/karta/usjek.py), [tlo.py](tools/karta/tlo.py) |
| Taranmış ağaçlar ve otlar, fotoğraf yapraklar, uzak ağaçlar | [stabla.py](tools/karta/stabla.py), [trave.py](tools/karta/trave.py), [lisce.py](tools/karta/lisce.py), [krosnje.py](tools/karta/krosnje.py), [daleke.py](tools/karta/daleke.py) |
| Kayalıklar, zemin ve uzak dağlar | [bedding.py](tools/karta/bedding.py), [skyline.py](tools/karta/skyline.py), [relief.cpp](src/relief.cpp), [relief.wgsl](shaders/relief.wgsl) |
| Deniz, tekneler ve hava | [wild_ocean.cpp](src/wild_ocean.cpp), [marina.py](tools/karta/marina.py), [adriatic.wgsl](shaders/adriatic.wgsl), [weather.cpp](src/weather.cpp), [sky.wgsl](bin/data/wild/sky.wgsl) |
| Festival haritası ve harita ekranı | [atlas.py](tools/karta/atlas.py), [hud_map.cpp](src/hud_map.cpp) |

[![Oyundaki festival haritası](bin/data/festival-map.jpg)](bin/data/festival-map.jpg)

## Hızlı çalışma

Yalnızca araziyi önizlemek için büyük paketleri indirmeden aşağıdaki dört komutu çalıştırabilirsiniz. Daha önce `kur.cmd` çalıştıysa ilk iki satırı atlayın.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe harita.py onizle
Start-Process .\work\preview\base.png
```

Bu resim başlangıç arazisini 16 m aralıkla örnekler. Yollar ve yapılar daha sonra eklenir. Oyundaki koordinatlar metre cinsindendir. X doğuya, Z güneye, Y yukarıya artar.

Hazır paketi test etmek veya WGSL dosyalarını güncellemek için aşağıdaki komutları ayrı ayrı kullanın.

```powershell
.\.venv\Scripts\python.exe harita.py test
py -3.12 harita.py shader
```

Testler yapıları, Pag Köprüsü'nü, bitkileri, tünel girişlerini, sokakları, tünel tabanlarını, yol sonlarını ve D8 kaya ağlarını denetler. Bunlar sürüş veya ekran kartı performans testi değildir. `shader` komutu WGSL dosyalarını kopyalar ve `generators/core/surfaces.js` içinden `drainage.wgsl` üretir.

## Yol taraması ve Pag Köprüsü

Hazır `harita-v1` paketinde D106 tabliyesi 7,60 metreye genişletilmiş olsa da köprünün orta kısmında enine temas koordinatları ve çizim için kodlanan genişlik 7,20 metreye göre kalmıştı. Aşağıdaki komutlar düzeltilmiş bir kopya üretir, 320 köprü ucunu ve Pag üzerindeki beş parçayı denetler, ardından mevcut testleri çalıştırır. Kopya için yeni bir klasör ve yaklaşık 2 GB boş alan gerekir.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py tools/karta/pag_lanes.py bin/data/wild work/pag-v2
& $py tools/karta/check_decks.py work/pag-v2 --lanes
& $py harita.py test work/pag-v2
```

Düzeltme yalnızca kopyadaki `sites.bin` dosyasına yazılır. Tam üretimde `pag_approach.py` aynı işlemi yapar. Ana oyunda denemek için aynı sürüme ait ayrı bir oyun kopyası kullanın. Farklı yapıların veya düzenlenmiş bir dünyanın üzerine hazır `sites.bin` kopyalamayın.

Yol raporunu orijinal paketle de üretebilirsiniz. İkinci parametrede henüz var olmayan bir CSV dosyası belirtin.

```powershell
& $py tools/karta/road_report.py bin/data/wild work/yollar.csv
```

Standart tarama, yol boyunca iki metrede bir beş enine konumda araziyi tasarım kotuyla karşılaştırır. 22 cm üstündeki ve 35 cm altındaki örnekleri sayar. Alçak örneklerden köprü yüzeyinin tasarım kotuna 20 cm'den yakın olduğu noktaları ayrıca gösterir. Sık tarama, tabliyeleri ve tünelleri dışarıda bırakarak 50 cm'de bir dokuz enine konum ölçer. Pozitif sapma, arazinin yol profilinden yüksek olduğunu gösterir. Kavşaklarda aynı zemini paylaşan farklı eğimler büyük sapmalara yol açabilir. Sürüş davranışını ana oyunda kontrol edin.

## Taranmış kaya ve zemin

Haritanın neden eski göründüğü, Electric Dreams ile karşılaştırması ve tahmini yükü [docs/teshis.md](docs/teshis.md) içindedir.

```powershell
& $py harita.py kaya
& $py harita.py sastav
```

`kaya` komutu Poly Haven'dan yaklaşık 2,5 GB CC0 tarama indirir (kaya ve zemin 270 MB, yapraklar 39 MB, ağaçlar ve otlar 2,2 GB) ve yedi adımda çalışır. Dört çekirdekte yirmi dakika kadar sürer, 8 GB boş bellek ister. Dosyalar bir kez iner, sonraki çalıştırmalar onları kullanır.

| Adım | İş |
|---|---|
| `litice.py` | İki kıyı uçurumundan altı duvar parçası |
| `tlo.py` | Zemine iki karst yamacı, çatlaklı bir kireçtaşı yüzü ve eski asfalt |
| `lisce.py` | Dokuz taramadan yaprakları tek tek keser, damarları ve lekeleriyle dallara dizer |
| `krosnje.py` | Her yaprak demetinin kendi ağacından aldığı gölge |
| `stabla.py` | Sekiz ağaç taramasından otuz kadar ağaç ve çalı: gerçek gövde ve dallar, üç ayrıntı düzeyi, taranmış kabuk. Yol kenarındaki yaşlı ağaçlar aynı ağacın birkaç boyundan dolu bir taç alır |
| `trave.py` | On taramadan başaklı otlar, eğrelti, ısırgan, labada ve altı kır çiçeği (papatya, gelincik, smilje, ada çayı, karahindiba, düğün çiçeği) |
| `daleke.py` | Uzak ağaçların resimlerini altmış dört yönden yeniden çeker |

Akdeniz türlerinin hepsinin ücretsiz taraması yoktur. Hangi ağacın hangi taramadan gövde aldığı `stabla.py` içindeki `LAYERS`, hangisinden yaprak aldığı `lisce.py` içindeki `SPECIES` tablosundadır. Bir ağacın boyunu, enini, yaprak sıklığını veya tonunu değiştirmek için `LAYERS` satırını değiştirip `stabla.py` ve `daleke.py` adımlarını yeniden çalıştırmak yeter. Tüylü meşenin lobları daha geniş bir yaprağın fotoğrafına kesilmiştir. `plants` ve `scans` dosyalarının aslı `bin/data/wild/izvor` içinde kalır. Geri dönmek için oradan kopyalayın.

`sastav` artık bütün yolların iki yanını ölçer, toprağın tutamayacağı kadar dik yerlere bu parçaları gömer ve üstlerine çalı, diplerine taş koyar. Denetim her parçanın yüzeyinin yola en az 1,3 m uzak olduğunu ve alt kenarının toprakta kaldığını kontrol eder. Hiçbir parça C++ tarafında yeniden oturtulmaz, çünkü adları `cliff` ve `face` ile başlar ve araba onların gerçek yüzeyine çarpar.

Zeminin kabartısı üç yerde aynı hesapla durur: [relief.wgsl](shaders/relief.wgsl) çizer, [relief.cpp](src/relief.cpp) tekerleğe söyler, `sastav.py` bitkileri üstüne oturtur. Birini değiştirdiğinizde ötekileri de değiştirin. Ekran ile tekerlek arasındaki farkı ölçen denetim g++, glm ve nlohmann-json ister.

```bash
python tools/qa/rig/check_relief.py
```

## Katmanlı doğa

[sastav.py](tools/karta/sastav.py) açık araziyi büyükten küçüğe kurar. Bir kaya öbeği tek parça düşünülür. Tabaka yönünde bir omurga, yamaç aşağı düşmüş bloklar, dibinde moloz, rüzgâr almayan yanında çalılar ve çoğu zaman arkasında bir ağaç bulunur. Orman altında devrik gövdeler, taşlar ve genç ağaçlar, orman kenarında çayıra inen çalı kuşağı, açık karstta toprak tutmuş alçak çalı kümeleri vardır. Yol boylarında ağaçlar sıra sıra dizilir, aralarında boşluk kalır. Yolun kenarına en az yedi buçuk metre uzaktırlar ve öğleden sonra gölgeleri asfalta düşer.

```powershell
& $py harita.py sastav
```

Komut hazır dünyaya yalnızca `sastav.bin` ve `sastav.json` ekler ve sonucu denetler. Diğer dosyalar değişmez, bu iki dosyayı silmek eski dünyayı geri getirir. Yeni bitkiler listenin sonuna eklendiği için eski ağaç ve taşların numaraları aynı kalır. Toplam bitki sayısı WebGPU'nun 128 MiB'lık bağlama sınırının altında tutulur. Bütçe yol çevresine ayrılır.

| Katman | Nerede |
|---|---|
| Moloz ile gölge haritası, toprak cepleri | `lyingAt` ve `pocketAt`, [frame.wgsl](shaders/frame.wgsl) |
| Kayanın dibine sürülen toprak, yosun ve liken | `bedding`, [tree.wgsl](shaders/tree.wgsl) |
| Moloz etekleri ve yakın zemin ayrıntısı | [land.wgsl](shaders/land.wgsl) |
| Moloz kırıntısı, dal parçaları, eğrelti ve otlar | 8. ve 9. katman, [scatter.wgsl](shaders/scatter.wgsl) ve [wild_woods.cpp](src/wild_woods.cpp) |
| İki katlı çim | [grass.wgsl](shaders/grass.wgsl) |

**Ana projeye aktarım** için `shaders` klasörünü, `generators/post` klasörünü, `sky.wgsl` ile `generators/sky/lib.js` dosyalarını ve `src` içindeki `wild_parts.h`, `wild_woods.cpp`, `wild_land.cpp`, `wild_survey.cpp`, `relief.cpp` dosyalarını **birlikte** taşıyın. Gökyüzü ve bulut ışığı oyunun kayıtlı sahnesinde de durduğu için `generators/sky` klasörünü ve `tools/atmosphere.py` dosyasını da alın, sonra ana projede bir kez `python tools/atmosphere.py --sky-only` çalıştırın. Komut `bin/data/scene.json` içindeki gölgelendiricileri yeniler. Önce bu dosyanın bir kopyasını saklayın. Bu adım atlanırsa deniz ve yol yeni, gökyüzü eski ışıkla çizilir. `bin/data/wild` içinden `plants`, `scans` ve `sastav` çiftlerini de alın. Gölgelendiriciler 19 numaralı doku bağlantısını, yirmi katmanlı zemini ve on birinci serpinti katmanını bekler, eski C++ koduyla veya eski paketlerle çalışmaz.

### Oyunsuz görüntü

[render.mjs](tools/qa/rig/render.mjs) dünyayı oyunun gölgelendiricileriyle çizer. Ağaç, çim, serpinti, gölgeler, temas gölgesi, film eğrisi ve oyunun kendi bulutları dahildir. Deniz yüzeyi, araçlar ve insanlar yoktur. Bulut kubbesi ilk çalıştırmada bir kez üretilir ve `work` içinde kalır. Node.js 22 ve en az 8 GB boş bellek gerekir. Sahneler [scenes.json](tools/qa/rig/scenes.json) içindedir.

```powershell
npm install --prefix tools/qa/rig
node tools/qa/rig/render.mjs work/rig yamac yol
# Aynı kare günün başka bir saatinde
node tools/qa/rig/render.mjs work/rig sahil@19.3
# Başka bir sürümün gölgelendiricileriyle aynı kare
node tools/qa/rig/render.mjs work/rig-eski --kok ..\eski-surum yamac yol
# Ham ışığı sakla, film eğrisini değiştirdikten sonra saniyeler içinde yeniden banyo et
node tools/qa/rig/render.mjs work/rig --ham work/ham yol
node tools/qa/rig/film.mjs work/rig work/ham yol
# C++ kaynaklarındaki bütün WGSL birleşimlerini derle
node tools/qa/rig/compile.mjs
```

## Doku denetimi

Hazır paketin doku boyutlarını, her mip seviyesinin bayt aralığını ve aynı içeriğe sahip katmanları incelemek için aşağıdaki komutu çalıştırın. CSV için yeni bir dosya adı seçin.

```powershell
.\.venv\Scripts\python.exe tools/karta/check_textures.py bin/data/wild --csv dokular.csv
```

## Değişiklikleri taşıma

İnternetsizken de Git ile kaydedebilirsiniz. Bağlantı geldiğinde geliştirme dalınızı GitHub'a gönderin.

```powershell
git switch -c harita-gelistirme
# Dosyaları düzenledikten sonra
git status --short
git add -p
git commit -m "Kıyı ve yerleşim düzenlemeleri"
git push -u origin harita-gelistirme
```

`git add -p` izlenen dosyalardaki değişiklikleri seçmenizi sağlar. Yeni bir kaynak eklediyseniz onu da `git add dosya-yolu` ile seçin. `work`, `inputs`, `cache` ve büyük üretilmiş dosyalar Git'e girmez. Yeni üretilen veriyi başka bilgisayara taşıyacağınız zaman ilgili `.bin` ve `.json` çiftlerini birlikte kopyalayın.

Ana projeye dönüşte yalnızca değiştirdiğiniz kaynakları aynı göreli yollara aktarın. Oyundaki çizim ve sürüş için ana projenin derlemesini ve dünya testlerini kullanın. [tools/qa](tools/qa) içindeki sahne tarifleri de tam oyunla çalışır.

## Dağlar ve zemin

[ranges.wgsl](shaders/ranges.wgsl) ortak zemin örneklemesini ve uzak dağları belirler. [WebGPU testi](tools/qa/karst/README.md) doku tekrarını ve mesafeye bağlı geçişleri denetler.

## Kaynaklar

Yükseklik verileri [Copernicus DEM GLO-30](tools/karta/DEM-attribution.md). [Türetilmiş arazi atfı](licenses/Copernicus-DEM.txt) ve [diğer kaynakların bildirimleri](licenses) depoda bulunur. `tools/karta/dem` klasöründe yalnızca yükseklik karolarını tutun.
