"""Real towns and sights by latitude and longitude, set into the map."""
import numpy as np
from compose import place
# key: name, region, lat, lon, kind, radius of the settlement in metres
TOWNS = {
    'split': ('Split', 'split', 43.5080, 16.4400, 'city', 330), 'omis': ('Omiš', 'omis', 43.4440, 16.6935, 'town', 170), 'makarska': ('Makarska', 'biokovo', 43.2965, 17.0205, 'town', 230),
    'dubrovnik': ('Dubrovnik', 'dubrovnik', 42.6412, 18.1085, 'walled', 210), 'hvar': ('Hvar', 'hvar', 43.1735, 16.4430, 'town', 150), 'starigrad': ('Stari Grad', 'hvar', 43.1835, 16.5990, 'village', 130),
    'jelsa': ('Jelsa', 'hvar', 43.1615, 16.6950, 'village', 100), 'bol': ('Bol', 'brac', 43.2635, 16.6540, 'village', 110), 'supetar': ('Supetar', 'brac', 43.3820, 16.5550, 'village', 120),
    'pag': ('Pag', 'pag', 44.4430, 15.0580, 'town', 130), 'novalja': ('Novalja', 'pag', 44.5560, 14.8900, 'village', 110), 'karlobag': ('Karlobag', 'pag', 44.5290, 15.0760, 'village', 90),
    'motovun': ('Motovun', 'istra', 45.3365, 13.8283, 'hill', 95), 'sinj': ('Sinj', 'sinj', 43.7030, 16.6400, 'town', 170), 'imotski': ('Imotski', 'imotski', 43.4445, 17.2150, 'town', 130),
    'klis': ('Klis', 'split', 43.5600, 16.5238, 'fort', 60), 'baska': ('Baška Voda', 'biokovo', 43.3570, 16.9510, 'village', 90), 'korenica': ('Korenica', 'plitvice', 44.8560, 15.6400, 'village', 100),
    'kastela': ('Kaštela', 'split', 43.5520, 16.3800, 'village', 120)}
SIGHTS = {'jure': ('Sveti Jure', 'biokovo', 43.3415, 17.0540), 'vidova': ('Vidova gora', 'brac', 43.2800, 16.6200), 'rat': ('Zlatni rat', 'brac', 43.2560, 16.6340), 'slap': ('Veliki slap', 'plitvice', 44.9020, 15.6090),
          'cetina': ('Most Cetina', 'omis', 43.4480, 16.7010), 'mosor': ('Mosor', 'omis', 43.5000, 16.6600), 'srd': ('Srđ', 'dubrovnik', 42.6500, 18.1120), 'lungomare': ('Lumbarda', 'hvar', 43.14, 16.8), 'zavizan': ('Zavižan', 'zavizan', 44.8145, 14.9755)}
# Where two regions meet the real coordinates fall into the seam: these stand where the shore wants them.
SET = {'novalja': (-9150, -2790), 'karlobag': (-5110, -3700), 'baska': (4760, 3010), 'korenica': (-1480, -4650), 'kastela': (-2350, -800), 'jelsa': (4370, 6230)}
def spots(): return {**_real(), **{k: (float(a), float(b)) for k, (a, b) in SET.items()}}
def _real(): return {k: tuple(np.round(place(v[1], v[2], v[3]), 1)) for k, v in {**TOWNS, **SIGHTS}.items()}
if __name__ == '__main__':
    import sys; from frame import *; W = sys.argv[1]; h = np.load(W + '/land2.npy')
    for k, (x, z) in spots().items():
        j, i = int((z - Z0) / 2), int((x - X0) / 2); q = h[max(0, j - 60):j + 60, max(0, i - 60):i + 60] if 0 < i < W2 and 0 < j < H2 else None
        print(f'{k:10s} {x:8.0f} {z:8.0f}', 'outside' if q is None else f'y {h[j, i]:6.1f}  within 120 m: {q.min():6.1f} .. {q.max():6.1f}  land {100 * (q > 0).mean():3.0f}%')
