"""The ground of the map at 2 m: composition, lakes at their real steps, weathering, rock benches.
   py -3.12 tools/karta/land.py WORK"""
import sys, os, time, json, numpy as np, torch
import torch.nn.functional as T
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compose, dem
from frame import *
from fluvial import fbm, slump, droplets
W = sys.argv[1]; os.makedirs(W, exist_ok=True); t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
D = 'cuda' if torch.cuda.is_available() else 'cpu'

# region, name, latitude and longitude inside the water, depth
LAKES = [('plitvice', 'Prošćansko jezero', 44.8614, 15.5993, 22), ('plitvice', 'Ciginovac', 44.8723, 15.5955, 8), ('plitvice', 'Okrugljak', 44.8727, 15.6004, 7), ('plitvice', 'Galovac', 44.8746, 15.6065, 12),
         ('plitvice', 'Gradinsko jezero', 44.8780, 15.6120, 9), ('plitvice', 'Kozjak', 44.8864, 15.6094, 24), ('plitvice', 'Milanovac', 44.8993, 15.6110, 12), ('plitvice', 'Kaluđerovac', 44.9072, 15.6094, 9),
         ('imotski', 'Crveno jezero', 43.4548, 17.1996, 38), ('imotski', 'Modro jezero', 43.4509, 17.2109, 26)]


def lakes(H, x, z, step):
    ids = np.zeros(H.shape, np.uint8); out = []
    for n, (region, name, la, lo, depth) in enumerate(LAKES, 1):
        r = next(q for q in compose.REGIONS if q[0] == region); up, real0, game0 = r[6], r[7], r[8]
        t = dem.tile(f'N{int(la)}_00_E{int(lo):03d}'); r0, c0 = int((int(la) + 1 - la) * t.shape[0]), int((lo - int(lo)) * t.shape[1]); q = t[r0 - 14:r0 + 15, c0 - 14:c0 + 15]
        still = ndi.maximum_filter(q, 3) - ndi.minimum_filter(q, 3) < .02; j, i = np.nonzero(still); k = np.argmin((j - 14) ** 2 + (i - 14) ** 2); level = float(q[j[k], i[k]])
        cx, cz = compose.place(region, la, lo); half = 1500
        s = np.s_[max(0, int((cz - half - Z0) / step)):int((cz + half - Z0) / step), max(0, int((cx - half - X0) / step)):int((cx + half - X0) / step)]
        real = dem.sample(*compose.at(r, x[s], z[s])); flat = np.abs(real - level) < .35
        lab, _ = ndi.label(flat)
        j, i = np.nonzero(lab); k = np.argmin((x[s][j, i] - cx) ** 2 + (z[s][j, i] - cz) ** 2); m = lab == lab[j[k], i[k]]
        m = ndi.binary_fill_holes(ndi.gaussian_filter(m.astype(np.float32), 9 / step) > .5)
        if m.sum() * step * step < 900: print('  too small', name); continue
        y = game0 + (level - real0) * up; ids[s][m] = n; j, i = np.nonzero(m); X, Z = x[s][j, i], z[s][j, i]
        inn = ndi.distance_transform_edt(m) * step; off = ndi.distance_transform_edt(~m) * step; top = max(20., float(inn.max()))
        q = H[s]; bed = y - .5 - depth * (1 - (1 - np.clip(inn / top, 0, 1)) ** 2.2)
        shore = y + .35 + .10 * off; ground = np.where(off < 90, np.maximum(q, np.minimum(shore, y + 3.)), q)      # nothing beside the water lies lower than it
        H[s] = np.where(m, bed, np.where(ids[s] > 0, q, ground))
        out.append(dict(name=name, level=round(y, 2), x=round(float((X.min() + X.max()) / 2), 1), z=round(float((Z.min() + Z.max()) / 2), 1), a=round(float(np.ptp(X)) / 2 + 24, 1), b=round(float(np.ptp(Z)) / 2 + 24, 1), yaw=0., depth=depth, area=int(m.sum() * step * step)))
        print('  ', out[-1], flush=True)
    return H, ids, out


def twice(a):
    """Cubic subdivision that keeps the coarse vertices."""
    k = np.array([-1, 9, 9, -1], np.float32) / 16; p = np.pad(a, 2, mode='edge'); row = np.empty((a.shape[0] + 4, a.shape[1] * 2), np.float32)
    row[:, ::2] = p[:, 2:-2]; row[:, 1::2] = sum(k[n] * p[:, 1 + n:1 + n + a.shape[1]] for n in range(4)); out = np.empty((a.shape[0] * 2, a.shape[1] * 2), np.float32)
    out[::2] = row[2:-2]; out[1::2] = sum(k[n] * row[1 + n:1 + n + a.shape[0]] for n in range(4)); return out


# ---- 4 m: the real shape, its canopy and roofs combed out, then weather
X, Z = grid(4.)
if not os.path.exists(W + '/base4.npz') or '--fresh' in sys.argv: H, w = compose.compose(4.); np.savez(W + '/base4.npz', h=H, owner=w.argmax(0).astype(np.uint8), hold=w.max(0)); del w
B = np.load(W + '/base4.npz'); H, owner, hold = B['h'], B['owner'], B['hold']; say('composed')
sea = H <= 0; slope = np.hypot(*np.gradient(ndi.gaussian_filter(H, 3), 4.)); calm = ndi.gaussian_filter(H, 3.2); fine = ndi.gaussian_filter(H, 1.1)
H = np.where(sea, H, fine + (calm - fine) * smooth(.30, .10, slope)).astype(np.float32)
H, ids, L = lakes(H, X, Z, 4.); json.dump(L, open(W + '/lakes.json', 'w', encoding='utf-8'), ensure_ascii=False); say('lakes')
fixed = sea | (ids > 0); shore = np.minimum(ndi.distance_transform_edt(~fixed) * 4, 400.).astype(np.float32); ease = smooth(0, 60, shore)
slope = np.hypot(*np.gradient(ndi.gaussian_filter(H, 2), 4.)); rugged = smooth(.28, .85, slope)
loose = 1 - np.clip(hold, 0, 1); H += ease * (5.5 * rugged * fbm(X, Z, 120., 5, 4, .5, True) + (.5 + 14 * smooth(.25, .6, loose) + 1.1 * smooth(.06, .2, slope)) * fbm(X, Z, 210., 5, 14)); say('noise')
rock = np.clip(.5 + .8 * fbm(X, Z, 2600., 3, 71), 0, 1); level = H + .055 * X + .035 * Z + 46 * fbm(X, Z, 2600., 4, 41); f = np.mod(level / 27., 1.); hard = (1.0 + .9 * rock + .9 * smooth(.3, .45, f) * smooth(1., .85, f)).astype(np.float32)
soil = np.zeros_like(H); H, soil = slump(H, soil, fixed, hard, .64, 4., 16); say('slump')
resist = np.clip(.25 + .6 * smooth(1.4, 2.6, hard), 0, .9).astype(np.float32); H, soil = droplets(H, soil, fixed, resist, 4., int(H.size * .35), 46, 5); H, soil = slump(H, soil, fixed, np.maximum(hard, .9), .66, 4., 5); say('rain')
from fluvial import route, accumulate
recv, order, fill = route(H.astype(np.float64), fixed, 1, .6, .06); area = accumulate(recv, order, 16., np.ones(H.shape)).reshape(H.shape).astype(np.float32); say('drained')
np.savez(W + '/land4.npz', h=H.astype(np.float32), soil=soil.astype(np.float32), area=area, ids=ids, owner=owner, sea=sea)
picture(H[::2, ::2], 8., W + '/land4.png')

# ---- 2 m: benches, gullies and ribs on everything steep
raw = twice(H).clip(-70, 2200); keep = twice(np.where(fixed, 0, np.minimum(shore, 90)).astype(np.float32)); h = torch.from_numpy(raw).to(D)[None, None]; hh, ww = raw.shape
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(((x - a) / (b - a)).clamp(0, 1)); gen = torch.Generator(device=D).manual_seed(4401)
def noise(wave, octaves=1, gain=.5, ridged=False):
    out = 0; amp = 1; tot = 0
    for _ in range(octaves):
        n = (max(4, int(hh * 2 / wave) + 3), max(4, int(ww * 2 / wave) + 3)); a = T.interpolate(torch.randn((1, 1) + n, generator=gen, device=D), size=(hh, ww), mode='bicubic', align_corners=False).clamp(-2.4, 2.4) / 1.5
        out = out + amp * ((1 - 2.2 * a.abs()).clamp(-1, 1) if ridged else a); tot += amp; amp *= gain; wave /= 2.07
    return out / tot
def slope_(x, r=1):
    p = T.pad(x, (r,) * 4, mode='replicate'); return torch.hypot((p[..., r:-r, 2 * r:] - p[..., r:-r, :-2 * r]) / (4 * r), (p[..., 2 * r:, r:-r] - p[..., :-2 * r, r:-r]) / (4 * r))
def soft(x, r): return T.avg_pool2d(T.pad(x, (r,) * 4, mode='replicate'), 2 * r + 1, 1)
g = soft(slope_(soft(h, 2), 2), 5); free = sm(5, 40, torch.from_numpy(keep).to(D)[None, None]); x = torch.arange(ww, device=D)[None] * 2 + X0; z = torch.arange(hh, device=D)[:, None] * 2 + Z0
steep = sm(.50, .86, g) * free; h = h + steep * (9 * noise(330, 2) + 6 * noise(120, 2, ridged=True) - 2); h = h + steep * 3.8 * noise(46, 3, .55, ridged=True)
for period, amount, seed in ((47., .46, 0), (17., .46, 1)):
    lv = (h + .085 * x + .05 * z + 60 * noise(1100, 2) + 13 * noise(170, 2) + 4 * noise(48, 2)) / period; bed = lv.floor(); f = lv - bed; tread = sm(.30, .88, f)
    fate = torch.rand(4096, generator=gen, device=D)[(bed.long() + 2048).clamp(0, 4095)]; run = noise(300 if seed == 0 else 150, 2) + 1.5 * (fate - .62)
    h = h + steep * sm(-.15, .75, run) * sm(3.2, 1.7, g) * sm(-.95, -.2, noise(75, 2, ridged=True)) * amount * period * (tread - f); del lv, bed, f, tread, fate, run
some = sm(.34, .6, g) * (1 - steep) * free; h = h + some * 1.9 * (noise(38, 3, .55, ridged=True) - .35).clamp(min=0) * sm(-.1, .5, noise(300, 2)); h = h + free * (1 - steep) * (.30 * noise(74, 3) + .10 * noise(17, 2))
for _ in range(3): s = slope_(h); h = torch.where(s > 3.2, .5 * h + .5 * soft(h, 1), h)
lid = np.repeat(np.repeat(ids, 2, 0), 2, 1); out = h[0, 0].cpu().numpy(); say('benches')
# The waterline: one smooth curve, a strand or a low ledge above it, the bed falling away below.
wet = twice(sea.astype(np.float32)); wet = ndi.gaussian_filter(wet, 2.6); line = wet > .5
d = (ndi.distance_transform_edt(~line) - ndi.distance_transform_edt(line)).astype(np.float32) * 2 - np.where(line, -1, 1); d = ndi.gaussian_filter(np.clip(d, -90, 90), 1.4)
bold = smooth(.35, .8, ndi.gaussian_filter(np.hypot(*np.gradient(ndi.gaussian_filter(np.maximum(out, 0), 3), 2.)), 6))
top = .10 + (.10 + 1.9 * bold) * np.maximum(d, 0) + .012 * np.maximum(d, 0) ** 2; low = .10 + .045 * np.maximum(d, 0)
land = np.where(d < 80, np.clip(out, np.minimum(low, 2.4), top), np.maximum(out, 2.)); deep = np.minimum(np.maximum(out, -.10 + (.16 + .5 * bold) * d), -.10 + .07 * np.maximum(d, -20))
deep = deep + (np.minimum(out, -4) - deep) * smooth(-30, -85, d)
out = np.where(lid > 0, out, np.where(d > 0, land, deep)).astype(np.float32); say('waterline')
np.save(W + '/land2.npy', out.astype(np.float32)); np.save(W + '/lid2.npy', lid)
picture(out[::4, ::4], 8., W + '/land2.png'); say('land', out.min(), out.max())
for n, (cx, cz) in dict(omis=(2000, 1500), plit=(-2400, -5900), biok=(5900, 3500), imot=(8700, -1650), dubr=(8200, 6500)).items():
    i, j = int((cx - X0) / 2) - 600, max(0, int((cz - Z0) / 2) - 450); picture(out[j:j + 900, i:i + 1200], 2., W + f'/crop-{n}.png')
