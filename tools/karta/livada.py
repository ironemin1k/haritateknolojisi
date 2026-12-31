"""The last touch on the ground after earth.py: meadows roll, water gathers in mud pits, the border settles.
   py -3.12 tools/karta/livada.py WORK        spans.npz -> ground.npz, samples.npy, mire.npy, pits.json"""
import sys, os, json, time, numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import *
from fluvial import fbm
W = sys.argv[1]; t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
F = np.load(W + '/spans.npz'); shaped, near, low, wet, h, lid, Q = (F[k] for k in ('shaped', 'near', 'low', 'wet', 'h', 'lid', 'Q')); R = json.load(open(W + '/roads.json', encoding='utf-8'))
# ---- meadows roll, water gathers: blato.py
import blato
from places import TOWNS, spots
KIND_ = {'autocesta': 0, 'brza': 1, 'magistrala': 2, 'cesta': 3, 'planinska': 4, 'makadam': 5, 'ulica': 6}; hw_ = np.zeros(h.shape, np.float32); road_ = np.ones(h.shape, bool); ji = lambda q: (np.clip(((q[:, 2] - Z0) / 2).astype(int), 0, h.shape[0] - 1), np.clip(((q[:, 0] - X0) / 2).astype(int), 0, h.shape[1] - 1))
road_[ji(Q)] = False; away_ = (ndi.distance_transform_edt(road_) * 2 - 4.).astype(np.float32); road_[:] = True; road_[ji(Q[np.array([bool(r.get('old')) for r in R])[Q[:, 8].astype(int)]])] = False; race_ = (ndi.distance_transform_edt(road_) * 2).astype(np.float32); del road_, hw_
town_ = np.zeros(h.shape, np.float32); S_ = spots(); X, Zz = grid(2.)
for k_, v_ in TOWNS.items(): town_ = np.maximum(town_, smooth(v_[5] * 1.35, v_[5] * 1.05, np.hypot(X - S_[k_][0], Zz - S_[k_][1])))
del X, Zz; wet_ = wet | (lid > 0); shaped = blato.roll(shaped, away_, race_, wet_, town_, fbm, X0, Z0, smooth).astype(np.float32); say('meadows'); shaped, a_, b_ = blato.dig(shaped, away_, race_, wet_, town_, Q, R, KIND_, fbm, X0, Z0, smooth, W); say('mud', a_, 'in the country', b_, 'on dirt roads')
del away_, race_, town_, wet_
def rim(h):
    """The last strides before the border settle on the heights the coarse country outside knows, so that the two meet without a step."""
    g = ndi.gaussian_filter(h, 10.); H, W = h.shape; out = h.copy(); n = 48; w = smooth(n, 4., np.arange(n)).astype(np.float32)
    def line(v): k = np.minimum(np.arange(0, len(v) + 32, 32), len(v) - 1); return np.interp(np.arange(len(v)), k, v[k]).astype(np.float32)
    for k in range(n): out[k] = out[k] * (1 - w[k]) + line(g[0]) * w[k]; out[H - 1 - k] = out[H - 1 - k] * (1 - w[k]) + line(g[-1]) * w[k]
    g = ndi.gaussian_filter(out, (10., 0.))
    for k in range(n): out[:, k] = out[:, k] * (1 - w[k]) + line(g[:, 0]) * w[k]; out[:, W - 1 - k] = out[:, W - 1 - k] * (1 - w[k]) + line(g[:, -1]) * w[k]
    return out
paved = near < 1e2; shaped = np.where(paved, shaped, rim(shaped)); shaped = np.where(wet & ~paved & (low < h), h, shaped)                       # the sea keeps its bed except under a bank
np.savez(W + '/ground.npz', h=shaped.astype(np.float32), lid=np.where(paved, 0, lid).astype(np.uint8)); np.save(W + '/samples.npy', Q)
picture(shaped[::4, ::4], 8., W + '/ground.png'); say('ground', shaped.min(), shaped.max(), 'moved', float(np.abs(shaped - h).mean()))
for n, (cx, cz) in dict(biok=(7300, 4400), omis=(1950, 1550), motovun=(-7850, -6350), bol=(-5600, 5650), split=(-900, 500), plit=(-2300, -5600)).items():
    i, j = int((cx - X0) / 2) - 450, max(0, int((cz - Z0) / 2) - 300); picture(shaped[j:j + 600, i:i + 900], 2., W + f'/c-{n}.png')
from PIL import Image
s = Image.new('RGB', (1800, 1800)); [s.paste(Image.open(W + f'/c-{n}.png'), ((k % 2) * 900, k // 2 * 600)) for k, n in enumerate(('biok', 'omis', 'motovun', 'bol', 'split', 'plit'))]; s.save(W + '/works.png')
