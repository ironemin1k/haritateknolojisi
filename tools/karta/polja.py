"""The fields: long strips on the floors of the karst poljes, vineyards and lavender on the islands. The same plan stands in shaders/frame.wgsl."""
import numpy as np
from scipy import ndimage as ndi
from frame import *
from fluvial import fbm
COS, SIN, STRIP = .9130889, .4077605, 34.
WHEAT, PLOUGHED, VINES, OLIVES, LAVENDER, MEADOW = range(1, 7)
#        wheat ploughed vines olives lavender meadow
CROPS = dict(sinj=(.32, .16, .17, 0, 0, .35), imotski=(.26, .16, .34, 0, 0, .24), zagora=(.24, .12, .24, .06, 0, .34), istra=(.18, .10, .42, .16, 0, .14), split=(.06, .08, .34, .40, 0, .12), hvar=(0, .04, .30, .26, .40, 0), brac=(0, .04, .26, .60, .06, .04), omis=(0, .1, .4, .5, 0, 0), biokovo=(0, .1, .35, .55, 0, 0), dubrovnik=(0, .06, .5, .44, 0, 0), plitvice=(.12, .06, 0, 0, 0, .82))
#        how flat a field must be, how much of the flat land is worked, from what height
WORKED = dict(sinj=(.10, .74, 60), imotski=(.10, .70, 60), zagora=(.11, .40, 60), istra=(.16, .46, 12), split=(.12, .52, 6), hvar=(.30, .55, 12), brac=(.22, .40, 30), omis=(.14, .4, 5), biokovo=(.17, .4, 10), dubrovnik=(.16, .4, 8), plitvice=(.09, .34, 300))


def strips(x, z):
    """Strip, length along it and the middle of the parcel; whole numbers only, so the card finds the same."""
    u, v = COS * x + SIN * z, -SIN * x + COS * z; j = np.floor(v / STRIP).astype(np.int64); L = 84. + 12. * np.mod(j * 7, 6); off = np.mod(j * 37, 91).astype(float); i = np.floor((u + off) / L).astype(np.int64)
    return u, v, i, j, L, off
def plan(h4, own, regions, road, taken):
    """A code for every parcel at 4 m. road: metres from the carriageway, taken: built over or wet."""
    H, W = h4.shape; g = np.hypot(*np.gradient(ndi.gaussian_filter(h4, 3), 4.)); out = np.zeros((H, W), np.uint8); x, z = np.meshgrid(X0 + 4. * np.arange(W), Z0 + 4. * np.arange(H)); u, v, i, j, L, off = strips(x, z); key = (j - j.min()) * 4096 + (i - i.min()); ids, lab = np.unique(key, return_inverse=True); lab = lab.reshape(H, W); n = len(ids); area = np.bincount(lab.ravel(), minlength=n)
    wide = fbm(x.astype(np.float32), z.astype(np.float32), 900., 3, 515); good = np.zeros((H, W), bool)
    for name, (steep, share, low) in WORKED.items(): m = own == regions.index(name); good |= m & (g < steep) & (h4 > low) & (wide > np.quantile(wide[m & (g < steep) & (h4 > low)], 1 - share) if (m & (g < steep) & (h4 > low)).any() else False)
    ok = good & ~taken; part = np.bincount(lab.ravel(), ok.ravel(), minlength=n) / area; road_ = ndi.minimum(road, lab, np.arange(n)); first = np.zeros(n, np.int64); first[lab.ravel()[::-1]] = np.arange(H * W)[::-1]; reg = own.ravel()[first]; rng = np.random.default_rng(88); r = rng.random(n); code = np.zeros(n, np.uint8)
    for name, share in CROPS.items(): m = reg == regions.index(name); c = np.cumsum(share) / sum(share); code[m] = 1 + np.minimum(5, np.searchsorted(c, r[m]))
    code[(part < .93) | (road_ < 2.5)] = 0; out = code[lab]; print('fields', {k: round(float((out == k).sum() * 16 / 1e4), 1) for k in range(1, 7)}, 'ha'); return out
