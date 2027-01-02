"""The low plants from the free scans of Poly Haven: grasses, ferns, nettles, herbs and meadow flowers as they grow, in place of two crossed pictures each. Close by stands the
scanned plant itself with fewer triangles; some metres on, three crossed photographs of it; farther off, two.
Runs after stabla.py.
   py -3.12 tools/karta/trave.py bin/data/wild [inputs/stabla]"""
from pathlib import Path
import json, math, sys
import numpy as np
import cv2
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from bc import colour_chain, linear, normal_chain
from lisce import VERTEX, unit
import stabla
from stabla import SIZE, TILE, fetch, frames, load, pieces, rough, say, strand, take, thin, write

GRASS, HERBS, FLOWERS = 20, 21, 22          # the new layers of leaves. Upper half: the pictures of the scans. Lower half: the photographs.
PLACE = {'grass_medium_01': (GRASS, 0, 0, 1024), 'grass_medium_02': (GRASS, 1024, 0, 1024), 'fern_02': (HERBS, 0, 0, 1024), 'nettle_plant': (HERBS, 1024, 0, 512), 'weed_plant_02': (HERBS, 1536, 0, 512), 'dandelion_01': (HERBS, 1024, 512, 512), 'celandine_01': (HERBS, 1536, 512, 512),
         'flower_stinkkruid': (FLOWERS, 0, 0, 1024), 'white': (FLOWERS, 1024, 0, 1024), 'red': (FLOWERS, 0, 1536, 512), 'violet': (FLOWERS, 512, 1536, 512)}
# Nobody has scanned the chamomile, the poppy and the sage of these meadows for free. Flowers of the same build stand in for them with the petals dyed.
DYED = {'white': 'flower_ursinia', 'red': 'flower_heliophila', 'violet': 'flower_heliophila'}; BIGGER = {'red': (1.55, .75, .56), 'violet': (1.4, .75, .56)}; FIRST = {'flower_stinkkruid': (.16, .58, .45, .60)}       # the yellow heads
DRY, GREEN, STRAW, BLOOM = (1.16, 1.02, .76), (.92, .94, .72), (1.42, 1.20, .86), (1., .98, .88)
# name: what stands in it as (scan, which, x, z, turn, size), the most triangles close by, its colour, and after which plant it is put in if it is new.
PLANTS = {
    'daisy': ([('white', 0, 0, 0, 0, 1.6), ('white', 1, .15, .08, 2.2, 1.7), ('white', 2, -.10, .15, 4.1, 1.8)], 2600, BLOOM, None),
    'poppy': ([('red', 2, 0, 0, 0, 1.45), ('red', 2, .17, -.09, 2., 1.25), ('red', 2, -.12, .15, 4.4, 1.35)], 2000, BLOOM, None),
    'immortelle': ([('flower_stinkkruid', 0, 0, 0, 0, 2.0), ('flower_stinkkruid', 1, .07, .05, 1.7, 2.2), ('flower_stinkkruid', 0, -.05, .08, 3.3, 1.8), ('flower_stinkkruid', 1, .02, -.09, 5., 1.9)], 2800, BLOOM, None),
    'sage': ([('violet', 1, 0, 0, 0, 1.25), ('violet', 2, .10, .05, 1.8, 1.5), ('violet', 1, -.08, .07, 3.9, 1.1)], 2400, BLOOM, None),
    'dandelion': ([('dandelion_01', 2, 0, 0, 0, 1.), ('dandelion_01', 3, .11, .05, 2., .9)], 1100, GREEN, None),
    'celandine': ([('celandine_01', 0, 0, 0, 0, 1.1), ('celandine_01', 1, .16, -.07, 1.3, 1.), ('celandine_01', 4, -.08, .14, 4., 1.)], 1300, GREEN, 'sage'),
    'nettle': ([('nettle_plant', 4, 0, 0, 0, 2.4), ('nettle_plant', 5, .13, .06, 2.1, 2.2), ('nettle_plant', 0, -.07, .13, 4.3, 2.3)], 1500, GREEN, None),
    'weed': ([('weed_plant_02', 0, 0, 0, 0, 1.3)], 900, GREEN, None),
    'tuft1': ([('grass_medium_02', 4, 0, 0, 0, 1.05)], 950, DRY, None),
    'tuft2': ([('grass_medium_01', 2, 0, 0, 0, 1.3), ('grass_medium_01', 6, .12, .07, 1.9, 1.2), ('grass_medium_01', 7, -.09, .11, 3.7, 1.25)], 1100, GREEN, None),
    'reed': ([('grass_medium_01', 4, 0, 0, 0, 1.7), ('grass_medium_01', 3, .09, .03, 1.6, 1.6), ('grass_medium_01', 5, -.04, .09, 3.1, 1.7), ('grass_medium_01', 4, -.07, -.07, 4.4, 1.5)], 1240, STRAW, None),
    'tuft3': ([('grass_medium_02', 3, 0, 0, 0, 1.25)], 1100, GREEN, 'reed'),
    'tuft4': ([('grass_medium_02', 2, 0, 0, 0, 1.4), ('grass_medium_02', 1, .15, -.08, 2.2, 1.5), ('grass_medium_01', 3, -.1, .05, .7, 1.5)], 1200, STRAW, 'tuft3'),
    'fern1': ([('fern_02', 0, 0, 0, 0, 1.)], 1000, (.86, .90, .62), None),
    'fern2': ([('fern_02', 2, 0, 0, 0, 1.)], 560, (.92, .90, .60), None)}


def picture(scan, scans, size):
    """Colour, cover and slope of a scan."""
    base = Path(scans) / scan / 'textures'; find = lambda *w: next((str(f) for f in sorted(base.iterdir()) if any(x in f.name.lower() for x in w)), None); fit = lambda im: cv2.resize(im, (size, size), interpolation=cv2.INTER_AREA)
    c = linear(cv2.imread(find('_diff'), cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 255); cover = find('alpha', 'opacity', 'mask'); a = cv2.imread(cover, cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255 if cover else np.ones(c.shape[:2], np.float32); a = cv2.resize(a, c.shape[1::-1], interpolation=cv2.INTER_AREA); n = cv2.imread(find('nor_gl'), cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 127.5 - 1
    low = fit(a); c = fit(c * a[..., None]) / np.maximum(low, 1e-3)[..., None]; return np.dstack([c, low, unit(fit(cv2.resize(n, a.shape[::-1], interpolation=cv2.INTER_AREA)))]).astype(np.float32)


def dye(P, tone):
    """Other petals on the same plant. Stalks and leaves stay as they were scanned."""
    c = P[..., :3]; r, g, b = c[..., 0], c[..., 1], c[..., 2]; h, w = r.shape; y, x = np.mgrid[0:h, 0:w] / h; soft = lambda v, a, e: np.clip((v - a) / (e - a), 0, 1)
    if tone == 'white':
        petal = soft(r, .22, .34) * soft(r - 2.2 * b, .05, .15) * soft(.62 * r - g, -.02, .05); eye = soft(-np.hypot(x - .625, y - .335), -.058, -.052)
        k = (petal * (1 - eye))[..., None]; c[:] = c * (1 - k) + k * np.clip(r / .78, .55, 1.1)[..., None] * (.74, .74, .68); k = eye[..., None]; c[:] = c * (1 - k) + k * np.clip(.45 + 1.1 * r, 0, 1)[..., None] * (.70, .42, .03)
    else:
        k = (soft(c.min(-1), .26, .40) * soft(y, .74, .76))[..., None]; c[:] = c * (1 - k) + k * np.clip(g / .62, .35, 1.15)[..., None] ** 1.5 * ((.43, .014, .008) if tone == 'red' else (.20, .11, .42))
    return P


def slim(p, goal, bloom=None, first=None):
    """A flower in few triangles. Thinned as one mesh its stalks fall to bits, so every stalk, petal and leaf gets a share of its own and the smallest go.
    bloom: how much larger the petals, and where in the picture they are. first: the corner of the picture that must not get lost."""
    st, _ = pieces(p); part = np.searchsorted(st, p['I'][:, 0], side='right') - 1; q = p['P'][p['I']]; area = np.bincount(part, .5 * np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1), len(st) - 1); P = p['P'].copy()
    if bloom:
        grow, low, right = bloom; n = np.diff(st); mid = np.add.reduceat(P, st[:-1]) / n[:, None]; uv = np.add.reduceat(p['uv'] % 1.0001, st[:-1]) / n[:, None]; petal = np.flatnonzero((uv[:, 1] > low) & (uv[:, 0] < right)); T = cKDTree(mid[petal]); pair = np.array(list(T.query_pairs(.016))).reshape(-1, 2)
        flower = connected_components(coo_matrix((np.ones(len(pair)), pair.T), (len(petal),) * 2))[1]; heart = np.stack([np.bincount(flower, mid[petal][:, i]) for i in range(3)], 1) / np.bincount(flower)[:, None]; area[petal] *= grow ** 2
        for k, f in zip(petal, flower): P[st[k]:st[k + 1]] = heart[f] + (P[st[k]:st[k + 1]] - heart[f]) * grow
    if first: uv = np.add.reduceat(p['uv'] % 1.0001, st[:-1]) / np.diff(st)[:, None]; area[(uv[:, 0] > first[0]) & (uv[:, 0] < first[1]) & (uv[:, 1] > first[2]) & (uv[:, 1] < first[3]) & (area > 2e-5)] *= 12
    order = np.argsort(-area)[:max(4, goal // 17)]; long = np.array([np.linalg.norm(np.ptp(P[st[k]:st[k + 1]], axis=0)) for k in order]); stalk = (area[order] < .10 * long ** 2) & (long > .04); share = area[order] ** .5 * ~stalk; share = max(goal - 24 * stalk.sum(), goal * .5) * share / max(share.sum(), 1e-9); out = []; at = 0
    for k, g, tube in zip(order, share, stalk):
        a, b = st[k], st[k + 1]; m = dict(P=P[a:b], N=p['N'][a:b], uv=p['uv'][a:b], I=p['I'][part == k] - a)
        if tube:
            # Three sides and four bends, from the foot right up into the flower.
            line = strand(m['P'], 4)[0]; line[-1] += .09 * (line[-1] - line[0]); ax = unit(line[-1] - line[0]); one = unit(np.cross(ax, (.31, .2, .93))); two = np.cross(ax, one); ring = np.array([one * math.cos(t) + two * math.sin(t) for t in (0, 2.0944, 4.1888)]); girth = max(.0006, area[k] / (6.3 * np.linalg.norm(np.diff(line, axis=0), axis=1).sum())); uv = m['uv'][cKDTree(m['P']).query(line)[1]]
            q = (np.concatenate([c + ring * girth * (1.15 - .09 * i) for i, c in enumerate(line)]), np.tile(ring, (5, 1)).astype(np.float32), np.repeat(uv, 3, 0), np.array([t for i in range(4) for j in range(3) for t in ((3 * i + j, 3 * i + (j + 1) % 3, 3 * i + 3 + (j + 1) % 3), (3 * i + j, 3 * i + 3 + (j + 1) % 3, 3 * i + 3 + j))]))
        else: q = rough(m, max(4, int(g))) if len(m['I']) > max(4, g) else (m['P'], m['N'], m['uv'], m['I'])
        out.append((q[0], q[1], q[2], q[3] + at)); at += len(q[0])
    return tuple(np.concatenate(x) for x in zip(*out))


def main(folder, scans='inputs/stabla', show=None):
    folder = Path(folder); db = json.loads((folder / 'plants.json').read_bytes()); raw = np.fromfile(folder / 'plants.bin', np.uint8); get = lambda r: raw[r[0]:r[0] + r[1]]
    for s in {DYED.get(s, s): 0 for s in PLACE}: fetch(s, scans)
    say('scans'); models = {s: load(DYED.get(s, s), scans) for s in PLACE}; layers = {k: np.zeros((SIZE, SIZE, 7), np.float32) for k in (GRASS, HERBS, FLOWERS)}; used = dict.fromkeys(layers, 0); made = {}; names = [m['name'] for m in db['models']]
    for l in layers: layers[l][..., 6] = 1
    for s, (l, x, y, size) in PLACE.items(): q = picture(DYED.get(s, s), scans, size); layers[l][y:y + size, x:x + size] = dye(q, s) if s in DYED else q
    for name, (parts, most, tint, after) in PLANTS.items():
        P, N, T, I, at = [], [], [], [], 0; layer = PLACE[parts[0][0]][0]; weight = [sum(len(p['I']) for p in models[s][k]) for s, k, *_ in parts]
        for (scan, which, x, z, turn, grow), own in zip(parts, weight):
            l, px, py, size = PLACE[scan]; c, s = math.cos(turn), math.sin(turn); R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
            every = np.concatenate([p['P'] for p in models[scan][which]]); foot = every[every[:, 1] < every[:, 1].min() + .15 * np.ptp(every[:, 1])].mean(0) * (1, 0, 1)          # in the file the plants stand side by side
            for p in models[scan][which]:
                goal = max(60, int(most * len(p['I']) / sum(weight))); q = slim(p, goal, BIGGER.get(scan), FIRST.get(scan)) if l == FLOWERS else thin(p, goal); q = rough(p, goal) if l != FLOWERS and len(q[3]) > 1.35 * goal else q; uv = np.clip(q[2] % 1.0001, .002, .998); P.append((q[0] - foot) * grow @ R.T + (x, 0, z)); N.append(q[1] @ R.T); T.append((uv * size + (px, py)) / SIZE); I.append(q[3] + at); at += len(q[0])
        P, N, T, I = np.concatenate(P), np.concatenate(N), np.concatenate(T), np.concatenate(I); tall = P[:, 1].max(); lods = []
        def level(P, N, T, I):
            # Grass is lit as the turf it stands in, with a little of each blade's own facing. Its foot stands in the shade of the rest.
            v = np.zeros(len(P), VERTEX); up = np.clip(P[:, 1] / tall, 0, 1); out = unit(P * (1, 0, 1) + 1e-6); v['p'], v['t'] = P, T; v['n'][:, :3] = np.round(127 * unit(N * .30 + out * .38 * up[:, None] + (0, .95, 0))); v['n'][:, 3] = 127; v['d'] = np.c_[90 + 165 * up ** .7, 250 * up ** 1.4, np.full(len(P), 128), np.full(len(P), layer)].round().astype(np.uint8); return v, I.astype(np.uint32).reshape(-1, 3)
        lods.append(level(P, N, T, I)); full = layers[layer].copy(); F = frames(P, T, I); group = [(P[I], T[I] * SIZE, F, full)]; centre = np.array([0, tall * .5 - .01, 0]); half = np.array([np.percentile(np.hypot(P[:, 0], P[:, 2]), 99.6) * 1.02, tall * .5 + .012]); shots = []
        for t in (0, 60, 120):
            a = math.radians(t); right = np.array([math.cos(a), 0, math.sin(a)]); eye = np.stack([right, (0, 1., 0), np.cross(right, (0, 1., 0))]); k = used[layer]; used[layer] += 1; x, y = TILE * (k % 8), 1024 + TILE * (k // 8); assert k < 32
            c, n, a_ = take(group, eye, centre, half, (TILE, TILE), 4); d = np.maximum(a_, 1e-3)[..., None]; layers[layer][y:y + TILE, x:x + TILE] = np.dstack([c / d, a_, np.where(d > .02, unit(n), (0, 0, 1.))]); shots.append((right, x, y))
        for views in ((0, 1, 2), (0, 2)):
            P2, T2, N2, I2 = [], [], [], []
            for j, k in enumerate(views):
                right, x, y = shots[k]; w = right * half[0]; h = np.array([0, half[1], 0]); P2 += [centre - w - h, centre + w - h, centre + w + h, centre - w + h]; T2 += [((x + 1.5) / SIZE, (y + TILE - 1.5) / SIZE), ((x + TILE - 1.5) / SIZE, (y + TILE - 1.5) / SIZE), ((x + TILE - 1.5) / SIZE, (y + 1.5) / SIZE), ((x + 1.5) / SIZE, (y + 1.5) / SIZE)]; N2 += [(0, 1., 0)] * 4; I2 += [(4 * j, 4 * j + 1, 4 * j + 2), (4 * j, 4 * j + 2, 4 * j + 3)]
            lods.append(level(np.array(P2), np.array(N2), np.array(T2), np.array(I2)))
        made[name] = lods; say(f'{name:10} {tall:.2f} m', 'triangles', [len(i) for _, i in lods])
        if name not in names: names.insert(names.index(after) + 1, name); old = next(m for m in db['models'] if m['name'] == after); db['models'].insert([m['name'] for m in db['models']].index(after) + 1, dict(old, name=name))
        next(m for m in db['models'] if m['name'] == name).update(scale=1., wear=list(tint))
    sheets = {}
    for l, S in layers.items():
        C, al = S[..., :3].copy(), S[..., 3]; w = (al > .25).astype(np.float32); have = w > 0; C[~have] = 0
        for r in (5, 15, 61, 201): bw = cv2.blur(w, (r, r)); bc = cv2.blur(C * w[..., None], (r, r)); hole = ~have & (bw > .003); C[hole] = (bc / np.maximum(bw, 1e-5)[..., None])[hole]; have |= hole; w = have.astype(np.float32)
        if show: Path(show).mkdir(parents=True, exist_ok=True); cv2.imwrite(f'{show}/trave{l}.png', np.round(255 * np.dstack([np.clip(C[..., ::-1], 0, 1) ** (1 / 2.2), al])).astype(np.uint8))
        sheets[l] = (colour_chain(C.astype(np.float32), np.clip(al * 1.12, 0, 1).astype(np.float32), coverage=.45), normal_chain(S[..., 4:6].astype(np.float32)))
    write(folder, db, get, made, sheets, 'trave')


if __name__ == '__main__': main(*sys.argv[1:])
