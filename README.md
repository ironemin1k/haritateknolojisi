# MAESTRAL · Hırvatistan haritası

MAESTRAL'in Hırvatistan dünyasını düzenlemek ve test etmek için ayrı çalışma alanı. Araziyi, yolları, yerleşimleri, bitki örtüsünü, denizi ve atmosferi burada geliştirebilirsiniz. Oyunu çalıştırmak veya C++ kodunu derlemek için ana proje gerekir.

## Başlangıç

Windows x64, Git ve Python 3.12 x64 kurulu bir bilgisayarda PowerShell'i açın. İlk kurulum için internet bağlantısı ve yaklaşık 6 GB boş disk alanı ayırın.

```powershell
git clone https://github.com/ironemin1k/haritateknolojisi.git
cd haritateknolojisi
.\kur.cmd
```

`kur.cmd` ayrı bir Python ortamı kurar, arazi önizlemesini üretir, [hazır dünya paketini](https://github.com/ironemin1k/haritateknolojisi/releases/tag/harita-v1) indirir, çevre gölgelendiricilerini hazırlar ve sekiz denetimi çalıştırır. İndirme kesilirse aynı komutu tekrar çalıştırın. Tamamlanmış parçalar yeniden kullanılacaktır.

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

## Adriyatik ışığı ve yüzeyleri

[Deniz](shaders/sea.wgsl), [asfalt](shaders/land.wgsl) ve [yapılar](shaders/sites.wgsl) güneş yansıması için [aynı GGX hesabını](shaders/light.wgsl) kullanır. Yolun cilalanan tekerlek izleri, şerit boyası ve gevşek kenarları ışığı farklı genişliklerde yansıtır. Sığ sularda görüş açısı ve kırılma, deniz tabanından ne kadar ışık geldiğini belirler. Dikey kireç taşı yüzeylerinde normal haritasının yükseklik doğrultusundaki eğimi de aydınlatmaya katılır.

**Ana projeye aktarım** için `shaders/light.wgsl`, `land.wgsl`, `road.wgsl`, `sea.wgsl` ve `sites.wgsl` dosyalarını birlikte taşıyın. Atmosfer kodunun iki kopyasını da güncelleyin. Bunlar [sky.wgsl](bin/data/wild/sky.wgsl) ve [lib.js](generators/sky/lib.js) içindedir. Ana projede üretilmiş bir `bin/data/scene.json` varsa önce yedekleyin ve o projede `py -3.12 tools/atmosphere.py --sky-only` ile gökyüzünü eşleyin. Ardından `py -3.12 harita.py shader` komutunu bu depoda çalıştırıp üretilen çevre dosyalarını veya ana projenin `WildShaders` hedefini kullanın. Malzeme değişiklikleri büyük dünya dosyalarını yeniden üretmeyi gerektirmez. D106 genişlik düzeltmesi için yukarıdaki paket adımı ayrıdır.

**Görsel kontrol** için ana oyunun festival çalıştırıcısında [adriatic.fst](tools/qa/adriatic.fst) sahnesini iki sürümde aynı mevsim ve grafik ayarlarıyla çalıştırın. Pag'da uzak sırtların ayrımını, su çizgisinde parlama ve köpüğü, kuru ve yağmur sonrası D106'da şerit okunurluğunu, marinada metal ve cam yüzeyleri gündüz ve gece karşılaştırın. Hareketli görüntüde titreşim ve kare süresi için ayrıca [Pag rotasını](tools/qa/pag-route.fst) kullanın.

**Önce ve sonra** görselleri için [Pag Köprüsü](tools/qa/adriatic/side.jpg), [ıslak D106](tools/qa/adriatic/road.jpg), [marina](tools/qa/adriatic/boat.jpg) ve [akşam ışığı](tools/qa/adriatic/low.jpg) çekimlerini açabilirsiniz. Her çiftte solda `889aa0f`, sağda `935e3fa` ve düzeltilmiş Pag paketi bulunur. Kamera, ışık, rüzgâr ve pozlama sabittir. Görüntüler harita verisi ve WGSL dosyalarıyla ayrı bir WebGPU testinde üretildi. Bu testte bitki örtüsü, trafik ve oyunun son görüntü işleme aşamaları yoktur.

## Tam üretim

Güncel üretim zinciri [build.py](tools/karta/build.py) içindedir. Tam üretim daha fazla RAM ve disk alanı kullanır. Windows yazı tipleri, OpenGL ve CUDA destekli NVIDIA GPU gerekir. Projede kullanılan PyTorch sürümünü temel kurulumdan sonra ayrıca kurun.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cu128
& $py -c "import torch; print(torch.cuda.is_available())"
```

Sonuç `True` ise aşağıdaki komutla devam edebilirsiniz. Önce hazır dünya paketini kurun. Tam üretim `install` aşamasında yerel `bin/data/wild` dosyalarını, `atlas` aşamasında festival haritasını değiştirir. Düzenlediğiniz çıktıları önceden ayrı bir klasöre alın. Bir deneme için ilk ve son adımı belirterek işlemi sınırlayabilirsiniz.

```powershell
# Arazi ve yol planı. Çıktılar work/ulke/land2.png ve work/ulke/plan.png
& $py tools/karta/build.py work/ulke compose roads
# Aynı çalışmaya devam ederek dünyayı kur ve haritayı çiz
& $py tools/karta/build.py work/ulke mend atlas
& $py harita.py test
```

Adım sırası `compose → land → roads → mend → earth → pack → first → gradnja → maps → woods → install → atlas`. Önceki adımların verisi gerekir. Arazi veya bölge girdilerini değiştirirseniz eski önbelleğin kullanılmaması için yeni bir çalışma klasörü seçin.

* `old` işaretli yarış yollarının çizgisini ve yüksekliğini koruyun. Asfalt ve çizgiler [road.wgsl](shaders/road.wgsl) ile zemine boyanır.
* Kabartmayı değiştirirken [relief.cpp](src/relief.cpp) ve [relief.wgsl](shaders/relief.wgsl) hesaplarını eşleyin. Evler değiştiğinde `gradnja` sonrasında `maps` adımını yeniden çalıştırın.
* Ağaç üretimini ayrı klasörde deneyin. `& $py tools/karta/drvo.py inputs/drvo work/agac work/yaprak work/agac-onizleme` komutu güncel dünyaya dokunmaz.
* [tools/alpi](tools/alpi) ve [generators](generators) önceki üretim araçlarını da içerir. Bazıları ana projenin sahnesini ve çalışma dosyalarını ister. İsteğe bağlı JavaScript araçları için Node.js 22.16 ve `npm ci --prefix tools --ignore-scripts` kullanılabilir. Eski `alpi` kurulumunu güncel paketin üzerine çalıştırmayın.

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

## Kaynaklar

Yükseklik verileri [Copernicus DEM GLO-30](tools/karta/DEM-attribution.md). [Türetilmiş arazi atfı](licenses/Copernicus-DEM.txt) ve [diğer kaynakların bildirimleri](licenses) depoda bulunur. `tools/karta/dem` klasöründe yalnızca yükseklik karolarını tutun.
