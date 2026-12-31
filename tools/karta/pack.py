"""Pack the map for the game: ground, ecology, horizon, roads.
   py -3.12 tools/karta/pack.py WORK OUT [land] [maps] [roads]"""
import sys, os, json, math, time, struct, numpy as np
from numba import njit, prange
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bc import *
from store import Pack
from fluvial import fbm
from frame import *
import compose, dem, polja as fields
W, OUT = sys.argv[1:3]; parts = sys.argv[3:] or ['land', 'maps', 'roads']; t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True); os.makedirs(OUT, exist_ok=True)
G = np.load(W + '/ground.npz'); h = G['h']; lid = G['lid']; Q = np.load(W + '/samples.npy'); R = json.load(open(W + '/roads.json', encoding='utf-8')); lakes = json.load(open(W + '/lakes.json', encoding='utf-8'))
KIND = {'autocesta': 0, 'brza': 1, 'magistrala': 2, 'cesta': 3, 'planinska': 4, 'makadam': 5, 'ulica': 6}
REGIONS = [r[0] for r in compose.REGIONS]


@njit(cache=True, parallel=True)
def horizon(h, dx, azimuths, reach):
    """Highest elevation angle over the terrain in each direction, 0..1 for 0..90 degrees."""
    H, W = h.shape; out = np.zeros((azimuths.size, H, W), np.float32)
    for j in prange(H):
        for i in range(W):
            for a in range(azimuths.size):
                ux, uz = np.sin(azimuths[a]), np.cos(azimuths[a]); best, s, z = 0., 1.2, h[j, i] + 1.2
                while s * dx < reach:
                    x, y = i + ux * s, j + uz * s
                    if x < 0 or y < 0 or x >= W - 1 or y >= H - 1: break
                    q, p = int(y), int(x); fx, fy = x - p, y - q; v = (h[q, p] * (1 - fx) + h[q, p + 1] * fx) * (1 - fy) + (h[q + 1, p] * (1 - fx) + h[q + 1, p + 1] * fx) * fy; t = (v - z) / (s * dx)
                    if t > best: best = t
                    s = s * 1.07 + .35
                out[a, j, i] = np.arctan(best) / 1.5707963
    return out


@njit(cache=True)
def stamp(D, S, x0, z0, step, reach):
    """Metres from the edge of the nearest carriageway, negative on it."""
    H, W = D.shape; n = int(reach / step) + 1
    for q in range(S.shape[0]):
        x, z, half = S[q, 0], S[q, 2], S[q, 5]; ci, cj = int((x - x0) / step), int((z - z0) / step); m = n + int(half / step)
        for j in range(max(0, cj - m), min(H, cj + m + 1)):
            for i in range(max(0, ci - m), min(W, ci + m + 1)):
                d = np.sqrt((x0 + step * i - x) ** 2 + (z0 + step * j - z) ** 2) - half
                if d < D[j, i]: D[j, i] = d


if 'land' in parts:
    P = Pack(OUT, 'land'); H, Wd = h.shape; B = h.reshape(H // 64, 64, Wd // 64, 64); lo, hi = B.min((1, 3)), B.max((1, 3)); scale = np.maximum((hi - lo) / 65535, 1e-6).astype(np.float32); lo = lo.astype(np.float32)
    q = np.clip(np.round((B - lo[:, None, :, None]) / scale[:, None, :, None]), 0, 65535).astype(np.uint16).reshape(H, Wd); gy, gx = np.gradient(h, 2.); n = np.dstack([-gx, -gy, np.ones_like(h)]); n /= np.sqrt((n * n).sum(2, keepdims=True))
    P.texture('normal', 'bc5-rg-unorm', Wd, H, [normal_chain(n[..., :2].astype(np.float32))]); del n, gx, gy
    P.db['land'] = dict(x0=X0, z0=Z0, step=2., w=Wd, h=H, rect=[1e9, -1e9, 1e9], heights=P.put(q), ranges=P.put(np.dstack([lo, scale]).astype(np.float32))); say('ground')
    # everything beyond, from the same real land: the regions simply run on
    fx0, fz0, fd, fw, fh = -32768., -32768., 64., 1024, 1024; x, z = np.meshgrid(fx0 + fd * np.arange(fw), fz0 + fd * np.arange(fh)); inside = (x > X0) & (x < X0 + 2 * W2 - 2) & (z > Z0) & (z < Z0 + 2 * H2 - 2)
    if not os.path.exists(W + '/far.npy') or '--fresh' in sys.argv:
        known = dem.sample
        def sample(lat, lon):
            v = known(lat, lon); la, lo_ = np.floor(lat).astype(int), np.floor(lon).astype(int); miss = np.ones(v.shape, bool)
            for f in os.listdir(dem.HERE + '/dem'): a, b = int(f[1:3]), int(f[8:11]); miss &= ~((la == a) & (lo_ == b))
            inland = lat > 45.35 - (lon - 14.2) * .70; hill = 620 + 420 * np.sin(lat * 41 + 2 * np.sin(lon * 23)) * np.cos(lon * 37 + 1.7 * np.sin(lat * 29)); return np.where(miss, np.where(inland, hill, 0), v).astype(np.float32)
        dem.sample = sample; WT = compose.weights(x, z, fd); far = np.zeros(x.shape, np.float32)
        near_ = np.stack([1. / (((x / 1000 - r[3]) / r[9]) ** 2 + ((z / 1000 - r[4]) / r[10]) ** 2 + .05) ** 3 for r in compose.REGIONS]); near_ /= near_.sum(0)
        for k, r in enumerate(compose.REGIONS):
            if r[0] in ('hvar', 'brac', 'kornati', 'zagora'): near_[k] *= .0 if r[0] == 'zagora' else .15
        near_ /= near_.sum(0)
        for k, r in enumerate(compose.REGIONS): far += near_[k].astype(np.float32) * compose.signed(r, x, z, fd)
        np.save(W + '/far.npy', far)
    far = np.load(W + '/far.npy'); edge = np.minimum(np.minimum(x - X0, X0 + 2 * W2 - x), np.minimum(z - Z0, Z0 + 2 * H2 - z))
    # beyond the border the last hills go on as their own reflection, broken by ridges, until the real country behind takes over: a height merely drawn outwards would stand there like a dome
    from fluvial import fbm
    own = ndi.map_coordinates(ndi.gaussian_filter(h, 6)[::4, ::4], [(z - Z0) / 8, (x - X0) / 8], order=1, mode='mirror'); wild = 700. * fbm(x, z, 1900., 4, 881); over = smooth(-150, -3600, edge + wild * smooth(0, -900, edge)); both = own + (far - own) * over
    rough = np.clip(np.abs(own - far) / 900. + ndi.generic_gradient_magnitude(both, ndi.sobel) / (8 * fd) * .55, 0, 1) * smooth(0, -500, edge) * smooth(4, 160, both); own = np.where(np.abs(edge) < 1., h[np.clip(((z - Z0) / 2).astype(int), 0, h.shape[0] - 1), np.clip(((x - X0) / 2).astype(int), 0, h.shape[1] - 1)], own); far = np.where(edge > -1, own, both + rough * (240. * fbm(x, z, 1300., 5, 882, .55, True) + 70. * fbm(x, z, 420., 3, 883)))
    far = far.astype(np.float32)
    P.db['far'] = dict(x0=fx0, z0=fz0, step=fd, w=fw, h=fh, heights=P.put(far)); P.db['lakes'] = lakes; P.db['tracks'] = []; P.db['links'] = []; P.close(); say('land'); picture(far, 64., W + '/far.png')

if 'roads' in parts:                                                                   # metres from every carriageway, which the builders need too
    # The land still carries the road for a few steps inside a tunnel: it must know that it is road there, or grass grows in the mouth.
    mouth = np.zeros(len(Q), bool)
    for n, r in enumerate(R):
        first = np.flatnonzero(Q[:, 8] == n)[0]
        for a, b, c in r['spans']:
            if a == 'tunnel': mouth[first + b:first + min(b + 9, c)] = True; mouth[first + max(c - 8, b):first + c + 1] = True
    ground_ = Q[(Q[:, 10] == 0) | mouth]; paved = np.array([KIND[r['kind']] != 5 for r in R])[ground_[:, 8].astype(int)]; away = np.full(h.shape, 60., np.float32); stamp(away, ground_.astype(np.float64), X0, Z0, 2., 42.); road2 = np.maximum(0, away) + 2.7; core = np.full(h.shape, 60., np.float32); dirt = ground_[~paved]; stamp(core, np.c_[dirt[:, :5], np.zeros(len(dirt)), dirt[:, 6:]].astype(np.float64), X0, Z0, 2., 12.); road2 = np.where(core < 12, np.minimum(np.where(core < 60, core, 60), np.where(away < 3, road2, 60)), road2)
    hard = np.full(h.shape, 60., np.float32); stamp(hard, ground_[paved].astype(np.float64), X0, Z0, 2., 42.); np.savez(W + '/away.npz', away=away, road=road2, hard=hard); say('distance to roads')

if 'maps' in parts:
    P = Pack(OUT, 'maps'); L4 = np.load(W + '/land4.npz'); h4 = h[::2, ::2]; hs = ndi.gaussian_filter(h4, 1.2); X, Z = grid(4.); gy, gx = np.gradient(hs, 4.); slope = np.hypot(gx, gy); H4, W4 = h4.shape
    road2 = np.load(W + '/away.npz')['road']; road = road2[::2, ::2]
    soil = ndi.gaussian_filter(L4['soil'], .8); soil = np.maximum(soil, 3.2 * smooth(.28, .10, slope)); flow = np.log10(np.maximum(16, L4['area'])) - 2.4; flow = ndi.gaussian_filter(np.clip(flow / 4., 0, 1), .7) * smooth(.02, .12, slope); own = L4['owner']; dry = L4['sea'] == 0
    shore = np.zeros_like(h4)
    for n, L in enumerate(json.load(open(W + '/lakes.json', encoding='utf-8'))):
        i, j = int((L['x'] - X0) / 4), int((L['z'] - Z0) / 4); q = int(max(L['a'], L['b']) * 1.25 / 4) + 12; w = (slice(max(0, j - q), j + q), slice(max(0, i - q), i + q)); under = h4[w] < L['level'] - .02; lab, _ = ndi.label(under); best = np.argmax(np.bincount(lab.ravel())[1:]) + 1 if lab.max() else 0; near = lab == best
        d = ndi.distance_transform_edt(~near) * 4; shore[w] = np.maximum(shore[w], np.where(d < 34, np.clip(.5 + np.where(near, L['level'] - h4[w], -np.maximum(np.abs(L['level'] - h4[w]), d * .16)) / 16, .01, 1), 0))
    #             trees, green
    TRAITS = dict(istra=(.62, .30), pag=(.10, -.30), plitvice=(1.35, .42), split=(.45, -.02), omis=(.55, 0.), biokovo=(.62, 0.), dubrovnik=(.95, .06), hvar=(.80, -.04), brac=(.85, -.02), kornati=(.02, -.36), zavizan=(1.25, .22), sinj=(.40, .16), imotski=(.42, .06), zagora=(.42, 0.))
    grow_, green_ = (ndi.gaussian_filter(np.array([TRAITS[r][k] for r in REGIONS], np.float32)[own], 45) for k in (0, 1)); h16 = ndi.zoom(ndi.gaussian_filter(h4, 2)[::2, ::2], .5, order=1)[:H4 // 4, :W4 // 4]
    az = np.radians(np.linspace(-72, 72, 16)); hz = horizon(h16.astype(np.float32), 16., az, 9000.); P.texture('horizon', 'rgba8unorm', h16.shape[1], h16.shape[0], [[byte(np.dstack(list(hz[4 * k:4 * k + 4]))).tobytes()] for k in range(4)], '2d-array')
    ring = np.radians(np.arange(12) * 30.); h8 = ndi.gaussian_filter(h4, .8)[::2, ::2]; sky = 1 - np.sin(horizon(h8, 8., ring, 1500.) * 1.5707963).mean(0); ao = np.repeat(np.repeat(sky, 2, 0), 2, 1); ao = ndi.gaussian_filter(ao, 1.); say('horizon')
    dol = np.clip(.45 + .8 * fbm(X, Z, 2600., 3, 71) + .25 * smooth(300, 900, h4), 0, 1); n1, n2 = fbm(X, Z, 640., 4, 201), fbm(X, Z, 150., 3, 202); north = np.clip(gy / np.maximum(.05, slope), -1, 1); treeline = 1180 + 130 * n1 + 90 * north
    alt = smooth(treeline + 70, treeline - 190, h4); steep = np.maximum(smooth(1.12, .78, slope), .80 * smooth(1.75, 1.15, slope) * smooth(900, 420, h4)); clump = smooth(-.34, .12, n1 * .8 + n2 * .55 + .42 * north * smooth(.12, .5, slope) + .75 * smooth(.16, .5, slope) - .12 + .55 * (grow_ - .75)); polje = smooth(.055, .03, ndi.gaussian_filter(slope, 14)) * smooth(60, 180, h4) * np.isin(own, [REGIONS.index('sinj'), REGIONS.index('imotski'), REGIONS.index('istra'), REGIONS.index('zagora')])
    polje = ndi.gaussian_filter(polje.astype(np.float32), 8)
    canopy = np.clip(alt * steep * clump * np.minimum(grow_ * 1.25, 1.) * (1 - .94 * polje), 0, 1) * smooth(3, 9, h4) * smooth(3.6, 8., road) * (1 - smooth(.30, .44, shore)) * smooth(.93, .7, flow); canopy *= smooth(.02, .16, grow_); mire_ = np.load(W + '/mire.npy')[:H4, :W4]; canopy *= 1 - smooth(.05, .3, mire_)
    hollow = ndi.gaussian_filter(h4, 9) - hs; snow = smooth(1420, 1680, h4 + 170 * north + 24 * np.clip(hollow, -6, 14) + 60 * n2) * smooth(1.3, .7, slope) * smooth(5., 12., hollow); lush = np.clip(.50 + .42 * n1 + .30 * north + .9 * (flow - .25) - smooth(1000, 1500, h4) * .3 + green_ + .22 * polje, 0, 1)
    P.texture('eco', 'bc7-rgba-unorm', W4, H4, [mask_chain(np.dstack([np.clip(soil / 6., 0, 1), flow, canopy, np.clip(ao, 0, 1)]).astype(np.float32))]); P.texture('eco2', 'bc7-rgba-unorm', W4, H4, [mask_chain(np.dstack([snow, dol, lush, shore]).astype(np.float32))]); say('eco')
    turf = smooth(.78, .42, slope) * (1 - .8 * smooth(.25, .55, canopy)) * (1 - smooth(.62, .8, flow)) * (1 - smooth(.36, .45, shore)) * (1 - smooth(.42, .6, snow * 1.25)) * smooth(.4, 1.6, h4); stones = np.clip(smooth(.42, .72, slope) * smooth(1.2, .9, slope) * smooth(.3, 3., soil) + smooth(.62, .8, flow) + smooth(.34, .44, shore) + smooth(1.6, .4, h4) * .6, 0, 1)
    # mud, and the loose pebbles of the beaches, for the picture and for the tyres
    mire = np.load(W + '/mire.npy')[:H4, :W4]; beach = (smooth(2.6, 1.3, h4) * smooth(-.35, .15, h4) * smooth(.30, .14, slope) * smooth(2.5, 7., road)).astype(np.float32); P.texture('mire', 'bc5-rg-unorm', W4, H4, [normal_chain(np.dstack([mire, beach]) * 2 - 1)]); P.db['pits'] = json.load(open(W + '/pits.json')); give = np.round(np.dstack([mire, beach, mire * 0, canopy]) * 255).astype(np.uint8)
    P.db['drive'] = dict(w=W4, h=H4, step=4, data=P.put(np.round(np.clip(np.stack([turf, smooth(4.4, 2.6, road), smooth(.40, .62, snow * 1.25 * smooth(1.55, .5, slope)), stones], -1), 0, 1) * 255).astype(np.uint8)))
    # what is worked and what is paved: the code of the crop, and the stone floors between the houses
    pads = json.load(open(W + '/pads.json')) if os.path.exists(W + '/pads.json') else []; paved4 = np.zeros((H4, W4), bool)
    for q in pads:
        if len(q) < 4 or not q[3]: continue
        n_ = int((q[2] + 6) / 4) + 1; i, j = int((q[0] - X0) / 4), int((q[1] - Z0) / 4); w = np.s_[max(0, j - n_):j + n_ + 1, max(0, i - n_):i + n_ + 1]; paved4[w] |= np.hypot(X[w] - q[0], Z[w] - q[1]) < q[2] + 1.2
    # the old cores are stone from wall to wall; farther out only the courtyard and the street are, and between them lie gardens
    from places import TOWNS, spots
    S_ = spots(); core4 = np.zeros((H4, W4), bool)
    for k_, v_ in TOWNS.items(): core4 |= np.hypot(X - S_[k_][0], Z - S_[k_][1]) < v_[5] * {'walled': .8, 'city': .42, 'hill': .7, 'fort': .6}.get(v_[4], .30)
    whole = ndi.binary_closing(ndi.binary_dilation(paved4, iterations=1), iterations=3); town4 = ndi.binary_closing(ndi.binary_dilation(paved4, iterations=2), iterations=4); paved4 = np.where(core4, whole, paved4 | (town4 & (road < 7.4))) & (h4 > .9) & (shore < .3) & (slope < .40); near_ = ndi.binary_dilation(paved4, iterations=6)
    crop = fields.plan(h4, own, REGIONS, road, near_ | (shore > .25) | (flow > .8) | (mire_ > .03)); canopy_ = None
    # The yards of dvorista.py: code 7, bare concrete that belongs to the ground like the asphalt does.
    if os.path.exists(W + '/yards.json'):
        for q in json.load(open(W + '/yards.json')):
            n_ = int(math.hypot(q['a'], q['c']) / 4) + 2; i, j = int((q['x'] - X0) / 4), int((q['z'] - Z0) / 4); w = np.s_[max(0, j - n_):j + n_ + 1, max(0, i - n_):i + n_ + 1]; ca_, sa_ = math.cos(q['yaw']), math.sin(q['yaw']); dx_, dz_ = X[w] - q['x'], Z[w] - q['z']; in_ = (np.abs(ca_ * dx_ - sa_ * dz_) < q['a'] + .8) & (np.abs(sa_ * dx_ + ca_ * dz_) < q['c'] + .8); crop[w] = np.where(in_, 7, crop[w]); paved4[w] &= ~in_
    give[..., 2] = np.minimum(crop, 15).astype(np.uint8) | (paved4.astype(np.uint8) << 4); P.db['give'] = dict(w=W4, h=H4, step=4, data=P.put(give))      # mud, beach, what grows there and whether it is paved, trees
    P.texture('dress', 'bc5-rg-unorm', W4, H4, [normal_chain(np.dstack([ndi.gaussian_filter(paved4.astype(np.float32), .7), crop.astype(np.float32) / 8.]).astype(np.float32) * 2 - 1)]); P.texture('road', 'bc4-r-unorm', h.shape[1], h.shape[0], [single_chain(np.clip(1 - road2 / 8., 0, 1).astype(np.float32))]); say('masks')
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/'); o = json.load(open(src + 'noise.json')); raw = open(src + 'noise.bin', 'rb'); t = o['textures']['noise']; chain = []
    for a, n in t['levels'][0]: raw.seek(a); chain.append(raw.read(n))
    P.texture('noise', 'rgba8unorm', 256, 256, [chain]); np.savez(W + '/eco.npz', shore=shore, canopy=canopy.astype(np.float32), flow=flow, snow=snow.astype(np.float32), lush=lush.astype(np.float32), slope=slope.astype(np.float32), road=road, soil=soil, mire=mire_, polje=polje, grow=grow_, crop=crop, paved=paved4); P.close(); say('maps')

if 'roads' in parts:
    P = Pack(OUT, 'roads'); D = np.load(W + '/roads.npz'); segs = []; meta = []; first = 0; line = []
    for n, r in enumerate(R):
        p, hw, k, bank = (D[f"{r['name']}/{q}"] for q in ('p', 'hw', 'k', 'bank')); v = np.gradient(p[:, [0, 2]], axis=0); v /= np.maximum(np.hypot(*v.T), 1e-6)[:, None]; line.append(np.c_[p, v, hw, k, bank].astype(np.float32)); kind = KIND[r['kind']]
        meta.append(dict(name=r['name'], label=r['label'], kind=kind, old=r['old'], first=first, count=len(p), spans=[[0 if a == 'bridge' else 1, b, c] for a, b, c in r['spans']], joins=r['joins'], meets=r['meets'])); first += len(p)
        span = np.zeros(len(p), int)
        for a, b, c in r['spans']: span[b:c + 1] = 1 if a == 'bridge' else 2
        i = 0
        while i < len(p) - 1:
            step = 1 if abs(k[i]) > .022 or span[i] != span[min(len(p) - 1, i + 2)] else 2; j = min(len(p) - 1, i + step); f = span[i] if span[i] == span[j] else max(span[i], span[j])
            if f != 1: segs.append((p[i, 0], p[i, 2], p[j, 0], p[j, 2], p[i, 1], p[j, 1], hw[i], hw[j], 2. * i, kind + (32 if f == 2 else 0) + 64 * n, k[i], bank[i]))
            i = j
    S = np.array(segs, np.float32); cell = 16.; cw, ch = int(W2 * 2 / cell), int(H2 * 2 / cell); lists = [[] for _ in range(cw * ch)]
    for q, s in enumerate(S):
        m = max(s[6], s[7]) + 3.; i0, i1 = int((min(s[0], s[2]) - m - X0) / cell), int((max(s[0], s[2]) + m - X0) / cell); j0, j1 = int((min(s[1], s[3]) - m - Z0) / cell), int((max(s[1], s[3]) + m - Z0) / cell)
        for j in range(max(0, j0), min(ch - 1, j1) + 1):
            for i in range(max(0, i0), min(cw - 1, i1) + 1): lists[j * cw + i].append(q)
    order = np.concatenate([np.array(l, int) for l in lists if l]); count = np.array([len(l) for l in lists]); start = np.r_[0, np.cumsum(count)[:-1]]; print('segments', len(S), 'in cells', len(order), 'most', count.max()); assert count.max() < 256
    P.db.update(line=P.put(np.concatenate(line)), roads=meta, step=2., cells=P.put((start.astype(np.uint32) << 8 | count.astype(np.uint32))), segments=P.put(S[order]), cw=cw, ch=ch, cell=cell); P.close(); say('roads')
