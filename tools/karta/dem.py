"""Real elevations of Croatia: Copernicus DEM GLO-30, read without GDAL."""
import os, zlib, functools
import numpy as np, tifffile
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__))


@functools.lru_cache(None)
def tile(name):
    """One degree square as float32, first row in the north. Columns are resampled to 3600."""
    path = f'{HERE}/dem/{name}.tif'
    with tifffile.TiffFile(path) as t:
        p = t.pages[0]; w, h = p.imagewidth, p.imagelength; tw, th = p.tilewidth, p.tilelength
        out = np.zeros((h, w), np.float32); across = (w + tw - 1) // tw; pred = int(p.predictor)
        with open(path, 'rb') as f:
            for k, (o, n) in enumerate(zip(p.dataoffsets, p.databytecounts)):
                if not n: continue
                f.seek(o); raw = np.frombuffer(zlib.decompress(f.read(n)), np.uint8).reshape(th, tw * 4)
                if pred == 3:
                    raw = np.cumsum(raw, 1, dtype=np.uint8).reshape(th, 4, tw).transpose(0, 2, 1)[:, :, ::-1]
                    a = np.ascontiguousarray(raw).view('<f4').reshape(th, tw)
                elif pred == 1: a = raw.view('<f4').reshape(th, tw)
                else: raise ValueError(f'predictor {pred}')
                y, x = k // across * th, k % across * tw
                out[y:y + th, x:x + tw] = a[:h - y, :w - x]
    return out


def sample(lat, lon):
    """Bicubic heights at arrays of degrees. Unknown squares are sea."""
    lat, lon = np.broadcast_arrays(np.asarray(lat, float), np.asarray(lon, float))
    out = np.zeros(lat.shape, np.float32); la, lo = np.floor(lat).astype(int), np.floor(lon).astype(int)
    for a, b in {(int(a), int(b)) for a, b in zip(la.ravel(), lo.ravel())}:
        name = f'N{a:02d}_00_E{b:03d}'
        if not os.path.exists(f'{HERE}/dem/{name}.tif'): continue
        m = (la == a) & (lo == b); t = tile(name); h, w = t.shape
        out[m] = ndimage.map_coordinates(t, [(a + 1 - lat[m]) * h, (lon[m] - b) * w], order=3, mode='nearest')
    return out
