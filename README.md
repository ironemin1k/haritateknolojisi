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

## Bitki örtüsü ve doku denetimi

[Ağaç gölgelendiricisi](shaders/tree.wgsl) üst üste gelen dallar için ayrı örnek maskeleri kullanır. Yakın ve uzak ağaçlar aynı temel yaprak tonunu paylaşır. Uzakta yaprak desenleri, kamera açısına göre seçilen atlas karesinden bağımsızdır. Derinlikten hesaplanan kayma yarım pikselin altına düşünce ek derinlik okuması atlanır, bir piksele kadar kademeli olarak geri gelir.

Güncellemeyi ana projeye taşımak için `shaders/tree.wgsl` dosyasını güncelleyip çevre gölgelendiricilerini yeniden hazırlayın. Hazır dünya paketi ve model biçimleri değişmez. [foliage.fst](tools/qa/foliage.fst) ile aynı mevsim ve grafik ayarlarında tarla kenarını, yağmur sonrası çalıları, ters ışığı, yüksek ağaçları ve uzaktaki ormanı karşılaştırabilirsiniz.

Hazır paketin doku boyutlarını, her mip seviyesinin bayt aralığını ve aynı içeriğe sahip katmanları incelemek için aşağıdaki komutu çalıştırın. CSV için yeni bir dosya adı seçin. Rapor paketlenmiş piksel verisini ölçer. GPU belleği ve kare süresi ayrıca ölçülmelidir. Aynı normal haritası birden fazla renk katmanına karşılık gelebilir.

```powershell
.\.venv\Scripts\python.exe tools/karta/check_textures.py bin/data/wild --csv dokular.csv
```

İsteğe bağlı [WebGPU testi](tools/qa/foliage.mjs) Node.js 24 ve Dawn ile doğrudan WGSL kodunu çalıştırır. Tek örnekleme ve 4× MSAA için yaprak örtüsünü, aydınlatma değerlerini, atlas sınırlarını ve derinlik okuma koşulunu denetler. Depo kökünde çalıştırın.

```powershell
npm install --prefix work/foliage --no-save --ignore-scripts webgpu@0.6.2
Copy-Item tools/qa/foliage.mjs work/foliage/
node work/foliage/foliage.mjs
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

## Kaynaklar

Yükseklik verileri [Copernicus DEM GLO-30](tools/karta/DEM-attribution.md). [Türetilmiş arazi atfı](licenses/Copernicus-DEM.txt) ve [diğer kaynakların bildirimleri](licenses) depoda bulunur. `tools/karta/dem` klasöründe yalnızca yükseklik karolarını tutun.
