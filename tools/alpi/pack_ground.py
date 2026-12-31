"""Pack the mountain survey, its ecology maps and the scanned ground materials.
   py -3.12 tools/alpi/pack_ground.py WORK SCANS OUT [land|maps|scans ...]"""
import sys, json, time, os, numpy as np
from numba import njit, prange
from scipy import ndimage as ndi
from PIL import Image
from bc import *
from store import Pack
from fluvial import fbm
from relief_common import *

W, SCANS, OUT = sys.argv[1:4]
parts = sys.argv[4:] or ['land', 'maps', 'scans']
t0 = time.time()
say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


@njit(cache=True, parallel=True)
def horizon(h, dx, azimuths, reach):
    """Highest elevation angle over the terrain in each direction, 0..1 for 0..90 degrees."""
    H, W = h.shape
    out = np.zeros((azimuths.size, H, W), np.float32)
    for j in prange(H):
        for i in range(W):
            for a in range(azimuths.size):
                ux, uz = np.sin(azimuths[a]), np.cos(azimuths[a])
                best, s, z = 0., 1.2, h[j, i] + 1.2
                while s * dx < reach:
                    x, y = i + ux * s, j + uz * s
                    if x < 0 or y < 0 or x >= W - 1 or y >= H - 1: break
                    q, p = int(y), int(x)
                    fx, fy = x - p, y - q
                    v = (h[q, p] * (1 - fx) + h[q, p + 1] * fx) * (1 - fy) + (h[q + 1, p] * (1 - fx) + h[q + 1, p + 1] * fx) * fy
                    t = (v - z) / (s * dx)
                    if t > best: best = t
                    s = s * 1.07 + .35
                out[a, j, i] = np.arctan(best) / 1.5707963
    return out


if 'land' in parts:
    F = np.load(W + '/final.npz'); h = F['h']
    P = Pack(OUT, 'land')
    H, Wd = h.shape
    q = np.empty((H, Wd), np.uint16)
    B = h.reshape(H // 64, 64, Wd // 64, 64)
    lo, hi = B.min((1, 3)), B.max((1, 3))
    scale = np.maximum((hi - lo) / 65535, 1e-6).astype(np.float32); lo = lo.astype(np.float32)
    q = np.clip(np.round((B - lo[:, None, :, None]) / scale[:, None, :, None]), 0, 65535).astype(np.uint16).reshape(H, Wd)
    gy, gx = np.gradient(h, 2.)
    n = np.dstack([-gx, -gy, np.ones_like(h)]); n /= np.sqrt((n * n).sum(2, keepdims=True))
    P.texture('normal', 'bc5-rg-unorm', Wd, H, [normal_chain(n[..., :2].astype(np.float32))])
    far = np.load(W + '/far.npz')
    P.db['land'] = dict(x0=X0, z0=Z0, step=2., w=Wd, h=H, rect=RECT, heights=P.put(q), ranges=P.put(np.dstack([lo, scale]).astype(np.float32)))
    fh = far['h'].copy()
    P.db['far'] = dict(x0=float(far['x0']), z0=float(far['z0']), step=float(far['d']), w=fh.shape[1], h=fh.shape[0], heights=P.put(fh.astype(np.float32)))
    R = json.load(open(W + '/routes.json'))
    P.db['lakes'] = R['lakes']
    P.db['tracks'] = [dict(name=t['name'], points=t['points'][::2] + t['points'][-1:]) for t in R['tracks']]
    P.db['links'] = [l['points'][::2] + l['points'][-1:] for l in R.get('links', [])]
    P.close(); say('land')

if 'maps' in parts:
    F = np.load(W + '/final.npz')
    D = np.load(W + '/detail.npz')
    P = Pack(OUT, 'maps')
    dress = np.load(W + '/dress.npz')
    h = np.where(dress['inside'] & (dress['ground'] != 0), dress['ground'], F['h'][::2, ::2]); hs = ndi.gaussian_filter(h, 1.2)
    X, Z = np.meshgrid(X0 + 4 * np.arange(4096, dtype=np.float32), Z0 + 4 * np.arange(2048, dtype=np.float32))
    gy, gx = np.gradient(hs, 4.); slope = np.hypot(gx, gy)
    road2 = linked(F['road'], W); road = road2[::2, ::2]; lake = F['lake'][::2, ::2]
    soil = ndi.gaussian_filter(F['soil'][::2, ::2], .8)
    soil = np.where(dress['inside'], 3.4 * smooth(1.0, .35, slope), soil)
    flow = np.log10(np.maximum(16, D['area'])) - 2.4
    flow = ndi.gaussian_filter(np.clip(flow / 4., 0, 1), .7)
    flow = np.maximum(flow, .95 * ndi.maximum_filter(F['wet'], 2)[::2, ::2])          # pebbles along the beds of streams.py
    h16 = ndi.zoom(ndi.gaussian_filter(h, 2)[::2, ::2], .5, order=1)
    # every lake: one connected basin, stored as height below its level, .5 at the water's edge
    shore = np.zeros_like(h)
    for L in json.load(open(W + '/routes.json'))['lakes']:
        i, j = int((L['x'] - X0) / 4), int((L['z'] - Z0) / 4); q = int(max(L['a'], L['b']) * 1.8 / 4)
        w = (slice(max(0, j - q), j + q), slice(max(0, i - q), i + q)); under = h[w] < L['level']
        lab, _ = ndi.label(under); near = lab == lab[j - w[0].start, i - w[1].start]
        d = ndi.distance_transform_edt(~near) * 4; shore[w] = np.maximum(shore[w], np.where(d < 34, np.clip(.5 + np.where(near, L['level'] - h[w], -np.maximum(np.abs(L['level'] - h[w]), d * .16)) / 16, .01, 1), 0)); print(L['name'], 'water', int(near.sum() * 16), 'm2')
    # The sun and moon stay within 70 degrees of south. Bake those bearings finely.
    az = np.radians(np.linspace(-72, 72, 16))
    hz = horizon(h16, 16., az, 9000.)
    P.texture('horizon', 'rgba8unorm', h16.shape[1], h16.shape[0], [[byte(np.dstack(list(hz[4 * k:4 * k + 4]))).tobytes()] for k in range(4)], '2d-array')
    ring = np.radians(np.arange(12) * 30.)
    h8 = ndi.gaussian_filter(h, .8)[::2, ::2]
    sky = 1 - (np.sin(horizon(h8, 8., ring, 1500.) * 1.5707963) ** 1.0).mean(0)
    ao = ndi.zoom(sky, 2, order=1)
    say('horizon')
    inside = (X >= RECT[0]) & (X <= RECT[1]) & (Z >= RECT[2])
    dol = D['dol']
    n1, n2 = fbm(X, Z, 640., 4, 201), fbm(X, Z, 150., 3, 202)
    north = np.clip(gy / np.maximum(.05, slope), -1, 1)      # slope falling away from the sun
    treeline = 1130 + 130 * n1 + 90 * north
    alt = smooth(treeline + 70, treeline - 190, h)
    grow = smooth(1.12, .78, slope)
    clump = smooth(-.34, .12, n1 * .8 + n2 * .55 + .42 * north * smooth(.12, .5, slope) + .75 * smooth(.16, .5, slope) - .12 - .34 * smooth(420, 1050, h) * smooth(.55, -.15, north) * smooth(-.05, .35, -n2))
    canopy = alt * grow * clump * smooth(3, 9, h) * smooth(3.6, 8., road) * (1 - smooth(.30, .44, shore)) * smooth(.93, .7, flow)
    # Inside the valley the woods keep to the slopes, the hilltops and small groves between the fields.
    grove = smooth(.10, .55, n2 + .35 * n1) * .8
    canopy = np.where(inside, canopy * np.maximum(smooth(.13, .30, slope), grove) * dress['plant'], canopy)
    # snow lies in the high shaded hollows
    hollow = ndi.gaussian_filter(h, 9) - hs
    snow = smooth(1560, 1800, h + 170 * north + 24 * np.clip(hollow, -6, 14) + 60 * n2) * smooth(1.3, .7, slope) * smooth(5., 12., hollow)      # summer: only the snow pits keep any
    lush = np.clip(.52 + .5 * n1 + .35 * north + 1.1 * (flow - .25) - smooth(1000, 1500, h) * .35, 0, 1)
    P.texture('eco', 'bc7-rgba-unorm', 4096, 2048, [mask_chain(np.dstack([np.clip(soil / 6., 0, 1), flow, canopy, np.clip(ao, 0, 1)]).astype(np.float32))])
    P.texture('eco2', 'bc7-rgba-unorm', 4096, 2048, [mask_chain(np.dstack([snow, dol, lush, shore]).astype(np.float32))])
    # what the tyres find: turf, worn track, snow, loose stones
    turf = smooth(.78, .42, slope) * (1 - .8 * smooth(.25, .55, canopy)) * (1 - smooth(.62, .8, flow)) * (1 - smooth(.36, .45, shore)) * (1 - smooth(.42, .6, snow * 1.25))
    stones = np.clip(smooth(.42, .72, slope) * smooth(1.2, .9, slope) * smooth(.3, 3., soil) + smooth(.62, .8, flow) + smooth(.34, .44, shore), 0, 1)
    drive = np.stack([turf, smooth(4.4, 2.6, road), smooth(.40, .62, snow * 1.25 * smooth(1.55, .5, slope)), stones], -1)
    P.db['drive'] = dict(w=4096, h=2048, step=4, data=P.put(np.round(np.clip(drive, 0, 1) * 255).astype(np.uint8)))
    P.texture('dress', 'bc4-r-unorm', 4096, 2048, [single_chain(np.where(inside, np.maximum(dress['look'], smooth(4.5, 2.5, road)), 0).astype(np.float32))])
    # track wear on the 2 m grid: one at the centre, zero eight metres out
    P.texture('road', 'bc4-r-unorm', 8192, 4096, [single_chain(np.clip(1 - road2 / 8., 0, 1).astype(np.float32))])
    rng = np.random.default_rng(4)
    def tile_noise(seed, cells):
        y, x = np.mgrid[0:256, 0:256] / 256.
        out = np.zeros((256, 256)); amp = 1.
        for o in range(5):
            n = cells << o
            g = np.random.default_rng(seed + o).uniform(0, 2 * np.pi, (n, n))
            u, v = x * n, y * n
            i, j = u.astype(int), v.astype(int); fx, fy = u - i, v - j
            s, t = fx ** 3 * (fx * (fx * 6 - 15) + 10), fy ** 3 * (fy * (fy * 6 - 15) + 10)
            def c(a, b):
                q = g[(j + b) % n, (i + a) % n]
                return np.cos(q) * (fx - a) + np.sin(q) * (fy - b)
            out += amp * ((c(0, 0) * (1 - s) + c(1, 0) * s) * (1 - t) + (c(0, 1) * (1 - s) + c(1, 1) * s) * t)
            amp *= .55
        return np.clip(out * .62 + .5, 0, 1)
    N = np.dstack([tile_noise(10, 4), tile_noise(20, 4), tile_noise(30, 9), rng.random((256, 256))]).astype(np.float32)
    chain = []
    while True:
        chain.append(byte(N).tobytes())
        if N.shape[0] == 1: break
        N = halve(N)
    P.texture('noise', 'rgba8unorm', 256, 256, [chain])
    np.savez(W + '/eco.npz', shore=shore, canopy=canopy.astype(np.float32), flow=flow, snow=snow.astype(np.float32), lush=lush.astype(np.float32), slope=slope, road=road, lake=lake, ao=ao.astype(np.float32), dol=dol, soil=soil)
    P.close(); say('maps')

# source, span in metres, target mean colour, saturation kept, contrast; for scans of two things: how the second is told apart and its own colour
LAYERS = [
    ('leafy_grass', 2.6, (104, 104, 56), .55, 1.0), ('aerial_grass_rock', 15., (150, 146, 128), .35, .95, 'green', (112, 108, 60)),
    ('withered_grass', 2.4, (162, 145, 98), .75, 1.05), ('forrest_ground_01', 2.4, (98, 82, 60), .55, 1.),
    ('leaves_forest_ground', 1.7, (98, 82, 60), .45, .9), ('rocky_trail', 2.3, (188, 181, 168), .30, 1.2),
    ('rocks_ground_05', 3.6, (124, 88, 66), .5, 1.25, 'pale', (190, 187, 179)), ('gray_rocks', 2.7, (184, 181, 173), .25, 1.2),
    ('ganges_river_pebbles', 2.5, (172, 168, 158), .45, .95), ('cliff_side', 13., (180, 178, 171), .12, 1.0),
    ('marble_cliff_03', 5.75, (180, 176, 166), .28, 1.05), ('marble_cliff_05', 3.2, (178, 177, 172), .55, 1.4),
    ('aerial_rocks_02', 34., (186, 183, 175), .20, 1.1, 'green', (104, 98, 54)), ('snow_02', 3., (232, 235, 240), .3, .55),
    ('mud_forest', 2.4, (112, 76, 57), .14, .75), ('rock_boulder_dry', 2.2, (186, 184, 177), .30, 1.3)]


def told(key, c, lum):
    """Where the second material of a scan lies: turf by its green, bare limestone by its paleness."""
    if key == 'green': q = ndi.gaussian_filter((c[..., 1] - .5 * (c[..., 0] + c[..., 2])) / lum, 1.5, mode='wrap'); a, b = np.percentile(q, (22, 62)); return smooth(a, b, q)
    q = ndi.gaussian_filter(lum * (1 - .9 * (c.max(-1) - c.min(-1)) / lum), 1.5, mode='wrap'); a, b = np.percentile(q, (45, 74)); return smooth(a, b, q)

if 'scans' in parts:
    P = Pack(OUT, 'scans')
    colour, normal = [], []
    for name, span, target, sat, contrast, *two in LAYERS:
        base = SCANS + '/' + name + '/'
        load = lambda k: np.asarray(Image.open(base + [f for f in os.listdir(base) if f.startswith(k)][0]).convert('RGB').resize((2048, 2048), Image.LANCZOS)).astype(np.float32) / 255
        c = linear(load('Diffuse')); ao = load('AO')[..., :1]
        hgt = np.asarray(Image.open(base + [f for f in os.listdir(base) if f.startswith('Displacement')][0]).resize((2048, 2048), Image.BILINEAR)).astype(np.float32)
        if hgt.ndim == 3: hgt = hgt[..., 0]
        a, b = np.percentile(hgt, (1, 99)); hgt = np.clip((hgt - a) / max(1e-6, b - a), 0, 1)
        lum = (c @ np.array([.2126, .7152, .0722], np.float32)) + 1e-4
        # even out shading that would betray the repeat
        big = ndi.gaussian_filter(lum, 170, mode='wrap')
        L = lum / lum.mean() * (lum.mean() / big) ** .65
        chroma = c / lum[..., None]; chroma /= chroma.mean((0, 1), keepdims=True)
        T = linear(np.array(target, np.float32) / 255)
        out = T * (L ** contrast)[..., None] * (1 + sat * (chroma - 1)) * (.35 + .65 * ao ** 1.2)
        if two:
            m = told(two[0], c, lum)[..., None]; w = lambda q, k: (q * k).sum((0, 1)) / k.sum(); T2 = linear(np.array(two[1], np.float32) / 255); grain = (L ** contrast)[..., None] * (1 + sat * (chroma - 1)) * (.35 + .65 * ao ** 1.2)
            out = grain * (T / w(grain, 1 - m) * (1 - m) + T2 / w(grain, m) * m)
        else: out *= T / out.mean((0, 1))
        colour.append(colour_chain(np.clip(out, 0, 1).astype(np.float32), hgt.astype(np.float32)))
        n = load('nor_gl') * 2 - 1
        n /= np.sqrt((n * n).sum(2, keepdims=True)) + 1e-6
        normal.append(normal_chain(n[..., :2]))
        say(name)
    P.texture('ground', 'bc7-rgba-unorm-srgb', 2048, 2048, colour, '2d-array')
    P.texture('groundNormal', 'bc5-rg-unorm', 2048, 2048, normal, '2d-array')
    P.db['spans'] = [l[1] for l in LAYERS]
    P.close(); say('scans')
