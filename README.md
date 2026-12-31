# MAESTRAL · Hırvatistan haritası

Oyunun arazi, yol ağı, yerleşim, bitki örtüsü, deniz ve atmosfer kaynakları. Ana üretici [tools/karta](tools/karta) klasöründe. Bu depo tek başına oyunu derlemez.

[![Festival haritası](bin/data/festival-map.jpg)](bin/data/festival-map.jpg)

## Arazi önizlemesi

Windows ve 64 bit Python 3.12 ile depo kökünde çalıştırın.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe tools/karta/compose.py work/preview 16
Start-Process .\work\preview\base.png
```

Önizlemede her piksel 16 metreyi temsil eder. Üretim için ayrı bir çalışma klasörü kullanın.

## Kaynaklar

Yükseklik verileri Copernicus DEM GLO-30. [Veri kaynağı ve atıf](licenses/Copernicus-DEM.txt) ile [diğer kaynakların bildirimleri](licenses) depoda bulunur.
