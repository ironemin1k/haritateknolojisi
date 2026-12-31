"""The map of the Festival of Winds: a hand coloured sea chart of the whole country.
   py -3.12 tools/karta/atlas.py WORK bin/data [preview.jpg]"""
import sys, os, json, numpy as np, cv2
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import X0, Z0
W, D = sys.argv[1:3]; G = np.load(W + '/ground.npz'); h = ndi.uniform_filter(G['h'], 2)[::2, ::2].astype(np.float32); lid = G['lid'][::2, ::2]; E = np.load(W + '/eco.npz'); H_, W_ = h.shape
S = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
mix = lambda a, b, k: a * (1 - k[..., None]) + b * k[..., None]
C = lambda r, g, b: np.array([r, g, b], np.float32)
wood = ndi.gaussian_filter(np.clip(E['canopy'] * 1.5, 0, 1).astype(np.float32), 2.2); crop = E['crop']; fk = ndi.gaussian_filter((crop > 0).astype(np.float32), .7); field = np.zeros(h.shape + (3,), np.float32)
for k, col in {1: (232, 206, 138), 2: (196, 142, 112), 3: (178, 186, 120), 4: (190, 196, 146), 5: (186, 168, 206), 6: (200, 208, 142)}.items(): field[crop == k] = col
lakes = np.zeros(h.shape, np.float32)
for l in json.load(open(W + '/lakes.json', encoding='utf-8')):
    i, j, q = int((l['x'] - X0) / 4), int((l['z'] - Z0) / 4), int(max(l['a'], l['b']) * 1.25 / 4) + 8; w = np.s_[max(0, j - q):j + q, max(0, i - q):i + q]; lab, n = ndi.label(h[w] < l['level']); lakes[w] = np.maximum(lakes[w], lab == (np.argmax(np.bincount(lab.ravel())[1:]) + 1 if n else -1))
sea = ndi.gaussian_filter(((h < .25) & (lakes < .5)).astype(np.float32), .8); lake = ndi.gaussian_filter(lakes, .7)
# Light from the northwest, once fine and once broad, and hollows a little darker.
def light(s, k):
    q = ndi.gaussian_filter(h, s); gz, gx = np.gradient(q, 4.); m = np.sqrt(1 + (gx * k) ** 2 + (gz * k) ** 2); return (.52 * gx * k + .60 + .58 * gz * k) / m, np.hypot(gx, gz)
l1, slope = light(1.0, 1.0); l2, _ = light(9., 1.6); hollow = np.clip((ndi.gaussian_filter(h, 22) - h) / 90, -1, 1)
shade = np.clip(.55 * l1 + .45 * l2, 0, 1.05)
# Paper, washed olive for the woods, bare karst on the heights, all in the ink of an engraver.
paper = np.broadcast_to(C(240, 230, 208), h.shape + (3,)); ink = C(58, 62, 66)
c = mix(paper, C(229, 220, 194), S(120, 600, h)); c = mix(c, C(243, 239, 228), S(700, 1500, h))
c = mix(c, C(176, 184, 140), .74 * wood * S(1750, 1200, h)); c = c * (1 - .72 * fk[..., None]) + field * .72 * fk[..., None]
c = mix(c, C(250, 251, 250), S(1420, 1750, h + 180 * (l2 - .5)) * S(1.5, .8, slope))
rng = np.random.default_rng(4); grain = ndi.gaussian_filter(rng.normal(size=h.shape), 1.) * .9 + ndi.gaussian_filter(rng.normal(size=h.shape), 24) * 11.
c = c + (grain * 1.7)[..., None]
dark = S(.62, .10, shade) * .42 + .20 * S(.1, .9, hollow); c = mix(c, C(118, 106, 96), np.clip(dark, 0, .56)); c = mix(c, C(255, 251, 238), .55 * S(.74, 1.0, shade))
# Hachures: short strokes down the steep slopes, closer together where it is darker.
q = ndi.gaussian_filter(h, 2.2); gz, gx = np.gradient(q, 4.); a = np.arctan2(gz, gx); zz, xx = np.mgrid[0:H_, 0:W_].astype(np.float32)
across = -np.sin(a) * xx + np.cos(a) * zz; band = np.floor(q / 26.)
stroke = S(.35, .95, np.sin(across * 1.25 + band * 2.1)) * S(.30, .75, slope) * S(.75, .30, shade) * S(.1, .3, (q / 26.) % 1.); c = mix(c, ink, .46 * ndi.gaussian_filter(stroke, .5))
for step, k in ((50, .10), (250, .30)):
    q = ndi.gaussian_filter(h, 1.6) / step; gz, gx = np.gradient(q); d = np.abs(q - np.round(q)) / np.maximum(np.hypot(gx, gz), 1e-3); c = mix(c, C(134, 100, 74), k * S(.95, .25, d) * (np.hypot(gx, gz) < .42) * (h > 4))
# The sea: a wash that darkens towards the land, and the water lines that engravers drew along it.
depth = ndi.distance_transform_edt(sea > .5) + ndi.gaussian_filter(rng.normal(size=h.shape), 18) * 14.; depth = np.maximum(depth, 0)
s = mix(np.broadcast_to(C(118, 178, 184), h.shape + (3,)), C(178, 210, 206), S(3, 46, depth)); s = mix(s, C(206, 222, 212), S(40, 260, depth)); s = s + (grain * 1.4)[..., None]
smoothd = ndi.gaussian_filter(ndi.distance_transform_edt(sea > .5), 1.2); gap = 5.5 + smoothd * .10
line = np.abs(np.sin(np.pi * 26. * np.log1p(smoothd / 60.))); s = mix(s, C(52, 112, 130), .50 * S(.34, .06, line) * S(150, 26, smoothd) * S(2, 5, smoothd))
c = mix(c, s, sea); c = mix(c, C(132, 184, 192), lake)
shore = ndi.binary_dilation(sea > .5, iterations=2) & ~(sea > .5); c[shore] = c[shore] * .25 + C(40, 58, 72) * .75
im = np.ascontiguousarray(np.clip(c, 0, 255).astype(np.uint8))
# The roads by their rank, cased in the ink of the old road maps.
Z = np.load(W + '/roads.npz'); R = json.load(open(W + '/roads.json', encoding='utf-8')); P = lambda t: np.round(np.column_stack([(t[:, 0] - X0) / 4, (t[:, 2] - Z0) / 4]) * 16).astype(np.int32)[:, None]
STYLE = dict(makadam=((128, 88, 60), 4, (246, 232, 200), 2), planinska=((112, 74, 48), 6, (253, 243, 214), 3), cesta=((112, 74, 48), 7, (253, 246, 226), 4), magistrala=((120, 62, 36), 9, (246, 196, 92), 5), brza=((112, 44, 30), 11, (236, 142, 70), 7), autocesta=((104, 34, 28), 12, (214, 84, 58), 8))
for part in (0, 1):
    for kind in STYLE:
        for r in R:
            if r['kind'] == kind: col, t, col2, t2 = STYLE[kind]; cv2.polylines(im, [P(Z[r['name'] + '/p'][::2])], False, col if part == 0 else col2, t if part == 0 else t2, cv2.LINE_AA, 4)
for r in R:                                                                            # tunnels are broken lines
    for a, b, c_ in r['spans']:
        if a == 'tunnel':
            q = P(Z[r['name'] + '/p'][b:c_ + 1])
            for k in range(0, len(q) - 6, 12): cv2.polylines(im, [q[k:k + 6]], False, (120, 100, 84), 3, cv2.LINE_AA, 4)
# Soundings, as on every sea chart.
from PIL import Image, ImageDraw, ImageFont
page = Image.fromarray(im); pen = ImageDraw.Draw(page); face = ImageFont.truetype(D + '/fonts/Barlow-Medium.ttf', 19)
put = []
for k in range(5200):
    x, z = int(rng.integers(60, W_ - 60)), int(rng.integers(60, H_ - 60)); d = float(depth[z, x])
    if sea[z, x] > .9 and d > 30 and all(abs(x - a) > 110 or abs(z - b) > 70 for a, b in put): put.append((x, z)); pen.text((x, z), str(int(round(min(98, 5 + d * .24 + rng.normal() * 3)))), font=face, fill=(74, 116, 128), anchor='mm')
im = np.ascontiguousarray(np.array(page))
# The sheet runs out into bare paper on all sides, so the table under it never shows an edge.
xx, zz = np.meshgrid(np.arange(W_), np.arange(H_)); rim = np.minimum(np.minimum(xx, W_ - 1 - xx) / 150., np.minimum(zz, H_ - 1 - zz) / 110.) + ndi.gaussian_filter(rng.normal(size=xx.shape), 9) * 3.
im = np.ascontiguousarray(np.clip(mix(np.broadcast_to(C(207, 223, 214), im.shape), im.astype(np.float32), S(.02, 1., rim)), 0, 255).astype(np.uint8))
cv2.imwrite(D + '/festival-map.jpg', im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 86, cv2.IMWRITE_JPEG_OPTIMIZE, 1])
if len(sys.argv) > 3: cv2.imwrite(sys.argv[3], cv2.resize(im[..., ::-1], (2000, 1600), interpolation=cv2.INTER_AREA))
print('map', im.shape)
