"""Shape of the mountains around the valley. Run stages: far, massif, detail.
   py -3.12 tools/alpi/relief.py WORK far|massif|detail
WORK holds old4.f32 and shore.f32 from tools/alpi/survey.mjs. Metres, x east, z south, y up."""
import sys, time, numpy as np
from scipy import ndimage as ndi
from fluvial import *

work, stage = sys.argv[1], sys.argv[2]
X0, Z0, W4, H4 = -8192., -6794., 4096, 2048
RECT = (-1600., 3400., -2790.)          # the driving survey keeps its own surface

crests = [
    # main watershed around the valley
    [(-2450,-330,240),(-2800,-800,560),(-3080,-1400,930),(-3000,-2050,1130),(-2860,-2650,1210),(-2350,-3280,1080),
     (-1800,-3820,1390),(-1230,-4080,1500),(-700,-4180,1190),(-190,-4240,860),(420,-4080,1160),(1020,-4170,1530),
     (1660,-4290,1440),(2230,-4140,1130),(2560,-4060,900),(3040,-3960,1260),(3760,-3560,1500),(4400,-2900,1330),
     (4640,-2250,1010),(4720,-1650,1170),(4640,-1050,860),(4820,-420,360)],
    # spurs into the cirques
    [(-1800,-3820,1390),(-1650,-3350,900),(-1480,-3020,560)],
    [(1020,-4170,1530),(900,-3650,980),(760,-3200,560)],
    [(3760,-3560,1500),(3300,-3260,900),(3010,-3010,560)],
    [(-3000,-2050,1130),(-2450,-1980,760),(-1960,-1900,440)],
    [(4720,-1650,1170),(4200,-1600,720),(3760,-1560,440)],
    # outer watershed, the edge of the map
    [(-6350,-260,300),(-6420,-900,760),(-6300,-1650,1120),(-6420,-2350,1010),(-6250,-3050,1420),(-5850,-3700,1330),
     (-5500,-4300,1560),(-4900,-4950,1290),(-4150,-5450,1530),(-3250,-5760,1660),(-2350,-5820,1410),(-1500,-5900,1560),
     (-700,-5960,1190),(-60,-5900,1040),(700,-5930,1400),(1500,-5880,1680),(2350,-5900,1480),(3200,-5830,1640),
     (4100,-5700,1360),(4950,-5350,1580),(5700,-4700,1470),(6280,-3900,1600),(6700,-3150,1300),(6820,-2400,1420),
     (6700,-1650,1080),(6780,-900,760),(6900,-260,300)],
    [(-4150,-5450,1530),(-3950,-4950,1130),(-3700,-4550,900)],
    [(1500,-5880,1680),(1350,-5450,1180),(1200,-5130,960)],
    [(5700,-4700,1470),(5250,-4350,1030),(4980,-4080,800)],
]
valleys = [
    [(-4350,-160,2),(-4420,-800,70),(-4560,-1500,170),(-4500,-2200,300),(-4250,-2900,440),(-4020,-3500,590),
     (-3400,-4150,760),(-2750,-4760,850)],
    [(5820,-140,2),(5760,-800,60),(5850,-1500,150),(5780,-2250,280),(5560,-2950,430),(5230,-3550,600),
     (4700,-4180,770),(4180,-4760,860)],
    [(-2750,-4760,850),(-1900,-4960,880),(-1000,-5050,850),(-150,-5060,800),(620,-4960,850),(1500,-5010,890),
     (2500,-4920,850),(3400,-4850,880),(4180,-4760,860)],
    [(-7950,-150,2),(-7900,-1500,240),(-7950,-3000,520),(-7700,-4600,760),(-7000,-5800,900)],
    [(8000,-150,2),(7950,-1500,220),(8000,-3000,480),(7700,-4600,740),(7000,-5700,900)],
    [(-7000,-6700,820),(-4000,-6720,900),(-1000,-6740,820),(2000,-6720,880),(5000,-6700,900),(7600,-6700,820)],
]


def load():
    old = np.fromfile(work + '/old4.f32', np.float32).reshape(H4, W4)
    shore = np.fromfile(work + '/shore.f32', np.float32)
    return old, shore


def coords(x0, z0, w, h, d):
    return np.meshgrid(x0 + d * np.arange(w, dtype=np.float32), z0 + d * np.arange(h, dtype=np.float32))


def stroke(lines, x0, z0, w, h, d):
    """Rasterise polylines with interpolated heights."""
    val = np.full((h, w), np.nan, np.float32)
    for line in lines:
        for a, b in zip(line, line[1:]):
            n = int(max(abs(a[0] - b[0]), abs(a[1] - b[1])) / d * 2) + 2
            for t in np.linspace(0, 1, n):
                i = int(round((a[0] + (b[0] - a[0]) * t - x0) / d)); j = int(round((a[1] + (b[1] - a[1]) * t - z0) / d))
                if 0 <= i < w and 0 <= j < h: val[j, i] = a[2] + (b[2] - a[2]) * t
    return val


def membrane(known, value, start):
    """Interpolate between constraints, coarse to fine."""
    import torch
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    K = torch.tensor(known, device=dev); V = torch.tensor(value, device=dev, dtype=torch.float32)
    V = torch.where(K, V, torch.zeros_like(V))
    pyr = [(K, V)]
    while min(pyr[-1][0].shape) > 16:
        k, v = pyr[-1]
        c = torch.nn.functional.avg_pool2d(k.float()[None, None], 2)[0, 0]
        s = torch.nn.functional.avg_pool2d((v * k)[None, None], 2)[0, 0]
        pyr.append((c > 0, torch.where(c > 0, s / c.clamp(min=.01), torch.zeros_like(s))))
    x = torch.full_like(pyr[-1][1], float(np.mean(value[known])))
    for k, v in reversed(pyr):
        if x.shape != v.shape:
            x = torch.nn.functional.interpolate(x[None, None], v.shape, mode='bilinear', align_corners=False)[0, 0]
        for _ in range(400):
            p = torch.nn.functional.pad(x[None, None], (1, 1, 1, 1), mode='replicate')[0, 0]
            a = .25 * (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:])
            x = torch.where(k, v, a)
    return x.cpu().numpy()


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def resize(a, shape, d0, d1):
    """Bicubic resample between vertex grids sharing an origin."""
    j, i = np.meshgrid(np.arange(shape[0]) * d1 / d0, np.arange(shape[1]) * d1 / d0, indexing='ij')
    return ndi.map_coordinates(a, [j, i], order=3, mode='nearest').astype(np.float32)


def relief_png(h, d, path, scale=1, sea=0):
    from PIL import Image
    gy, gx = np.gradient(h, d)
    n = np.dstack([-gx, -gy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    s = np.clip(n @ np.array([-.55, -.5, .67]), 0, 1)
    slope = np.hypot(gx, gy)
    c = np.dstack([np.interp(h, [0, 300, 900, 1700, 3000], v) for v in ([80, 105, 150, 215, 255], [115, 135, 150, 212, 255], [70, 85, 120, 210, 255])])
    r = smooth(.75, 1.2, slope)[..., None]
    c = c * (1 - r) + np.array([165, 158, 150]) * r
    c[h < sea] = [45, 95, 150]
    im = Image.fromarray((c * (.2 + .9 * s[..., None])).clip(0, 255).astype(np.uint8))
    if scale != 1: im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    im.save(path)


def evolve(h, fixed, target, dx, steps, k, seed, talus, control=.0, rate=.02, silt=.35, rain=None, m=.45, jitter=1.1, tick=None):
    """Uplift follows the target envelope. Rivers and slopes shape the rest."""
    h = h.astype(np.float64)
    up = np.maximum(target, 0) * rate
    kd = np.broadcast_to(np.asarray(k, np.float64), h.shape).copy()
    rain = np.ones(h.shape) if rain is None else rain.astype(np.float64)
    sig = 420. / dx
    want = ndi.gaussian_filter(np.maximum(np.where(fixed, h, target), 0).astype(np.float64), sig)
    for s in range(steps):
        recv, order, fill = route(h, fixed, seed + s, jitter, .06)
        area = accumulate(recv, order, dx * dx, rain)
        t = talus(h) if callable(talus) else talus
        u = up.copy(); u[fixed] = 0
        incise(h, u, kd, np.broadcast_to(t, h.shape).astype(np.float64).copy(), recv, order, area, fill, dx, m, silt)
        if control and s % 3 == 2:
            have = ndi.gaussian_filter(np.maximum(h, 0), sig)
            up *= np.clip((want + 60) / (have + 60), 1 - control, 1 + control) ** 1.5
        if tick and s % tick == tick - 1: print('  step', s + 1, 'max', round(float(h.max())), flush=True)
    return h.astype(np.float32), area.reshape(h.shape).astype(np.float32), fill.reshape(h.shape).astype(np.float32)


if stage == 'far':
    # 65 x 57 km at 64 m: everything visible from the highest summit.
    t0 = time.time()
    old, shore = load()
    d, w, h = 64., 1024, 896
    x0, z0 = -32768., Z0 - 64 * 640          # window origin lies on this grid
    X, Z = coords(x0, z0, w, h, d)
    xs = np.clip(((X[0] - X0) / 4).round().astype(int), 0, W4 - 1)
    edge = np.abs(X[0]) > 8000
    line = shore[xs]
    line = np.where(edge, 40 + 900 * fbm(X[:1], Z[:1] * 0 + 7, 9000., 4, 3)[0] * smooth(8000, 15000, np.abs(X[0])), line)
    inland = line[None, :] - Z
    env = np.interp(inland, [0, 700, 2500, 6500, 12000, 22000, 40000], [0, 90, 480, 900, 1500, 2350, 2700]).astype(np.float32)
    ridge = fbm(X, Z, 7800., 6, 11, .55, True) * .5 + .5
    big = fbm(X, Z, 21000., 3, 29) * .5 + .5
    target = env * (.28 + .95 * ridge) * (.72 + .56 * big)
    wild = np.hypot(np.maximum(0, np.abs(X) - 7000), np.maximum(0, -5900 - Z))
    know = stroke(crests, x0, z0, w, h, d); low = stroke(valleys, x0, z0, w, h, d)
    know = np.where(np.isnan(low), know, low)
    known = ~np.isnan(know)
    inside = (X >= RECT[0]) & (X <= RECT[1]) & (Z >= RECT[2]) & (Z < 1300)
    sub = old[::16, ::16]
    ow, oh = sub.shape[1], sub.shape[0]
    oi, oj = int((X0 - x0) / d), int((Z0 - z0) / d)
    O = np.zeros_like(target); O[oj:oj + oh, oi:oi + ow] = sub
    known2 = known | inside | (inland < 0) | (wild > 1500)
    val = np.where(known, np.nan_to_num(know), np.where(inside, O, np.where(inland < 0, np.maximum(-40, inland * .3), target)))
    macro = membrane(known2, val.astype(np.float32), None)
    fixed = inside | (inland < 0)
    base = np.where(fixed, val, macro).astype(np.float32)
    start = np.where(fixed, base, np.maximum(1, .3 * macro + 40 * fbm(X, Z, 1500., 5, 5)))
    out, area, fill = evolve(start, fixed, np.where(fixed, 0, macro), d, 90, .11, 100, .62, .3, .02, silt=.06, tick=30)
    np.savez(work + '/far.npz', h=out, macro=macro.astype(np.float32), x0=x0, z0=z0, d=d)
    relief_png(out, d, work + '/far.png', 1.6)
    relief_png(macro, d, work + '/far-macro.png', 1)
    print('far', out.min(), out.max(), round(time.time() - t0, 1), 's')


def window_masks(old, shore, X, Z, d):
    k = int(round(d / 4))
    o = old[::k, ::k][:X.shape[0], :X.shape[1]]
    inside = (X >= RECT[0]) & (X <= RECT[1]) & (Z >= RECT[2])
    sea = (Z > shore[::k][None, :X.shape[1]]) | (o < .2)
    return o, inside, sea & ~inside


# Pale dolomite: resistant beds stand as walls, marl between them weathers to ledges and scree.
def towers(X, Z):
    """Where the massive dolomite crops out, 0..1."""
    a = smooth(-.12, .3, fbm(X, Z, 5200., 3, 71))
    spots = [(-1500, -4000, 1500), (1300, -4200, 1500), (3700, -3500, 1300), (-3300, -5750, 1500), (1500, -5900, 1700),
             (5700, -4700, 1500), (-6300, -3000, 1200), (-2950, -2400, 900), (4680, -1700, 900)]
    b = np.zeros_like(X)
    for x, z, r in spots: b = np.maximum(b, np.exp(-((X - x) ** 2 + (Z - z) ** 2) / (r * r) * 1.6))
    return np.clip(.55 * a * smooth(-1200, -2600, Z) + 1.1 * b, 0, 1)


def strata(h, X, Z, dolomite, warp):
    """Tangent of the steepest slope the local bed can hold."""
    level = h + .055 * X + .035 * Z + 46 * warp
    f = np.mod(level / 118., 1.)
    wall = smooth(.36, .44, f) * smooth(.97, .9, f)
    f2 = np.mod(level / 27. + .3 * warp, 1.)
    thin = smooth(.3, .45, f2) * smooth(1., .85, f2)
    high = smooth(330, 620, h)
    d = dolomite * high
    soft = .72 + .16 * warp
    crag = 1.05 + .6 * thin
    return (1 - d) * (soft * (1 - .5 * high) + .5 * high * crag) + d * (.66 + (3.6 - .66) * wall * (.72 + .28 * thin))


if stage == 'massif':
    t0 = time.time()
    old, shore = load()
    far = np.load(work + '/far.npz')
    fh, fm, fd = far['h'], far['macro'], 64.
    oi, oj = int((X0 - far['x0']) / fd), int((Z0 - far['z0']) / fd)
    d, w, h = 16., 1024, 512
    X, Z = coords(X0, Z0, w, h, d)
    o, inside, sea = window_masks(old, shore, X, Z, d)
    H0 = resize(fh[oj:oj + 130, oi:oi + 258], (h, w), fd, d)
    # Bend the surveyed lines: no ridge runs along a ruler.
    calm = np.minimum(np.minimum(smooth(-150, 900, np.maximum(RECT[0] - X, 0) + np.maximum(X - RECT[1], 0) + np.maximum(RECT[2] - Z, 0)),
                                 smooth(0, 900, shore[::4][None, :w] - Z)), smooth(0, 800, Z - Z0))
    bx = calm * (330 * fbm(X, Z, 1700., 3, 51) + 110 * fbm(X, Z, 520., 2, 52))
    bz = calm * (330 * fbm(X, Z, 1700., 3, 53) + 110 * fbm(X, Z, 520., 2, 54))
    know = stroke(crests, X0, Z0, w, h, d); low = stroke(valleys, X0, Z0, w, h, d)
    know = np.where(np.isnan(low), know, low); known = ~np.isnan(know)
    rim = np.zeros_like(inside); rim[0] = rim[:, 0] = rim[:, -1] = True
    val = np.where(known, np.nan_to_num(know), np.where(inside | sea, o, H0))
    macro = membrane(known | inside | sea | rim, val.astype(np.float32), None)
    J, I = np.meshgrid(np.arange(h), np.arange(w), indexing='ij')
    at = lambda a, order=1: ndi.map_coordinates(a, [J + bz / d, I + bx / d], order=order, mode='nearest').astype(np.float32)
    flat = ndi.distance_transform_edt(np.isnan(low)) * d
    flat = at(flat.astype(np.float32))
    macro = at(macro)
    macro = np.where(macro > 900, 900 + .84 * (macro - 900), macro)
    warp = fbm(X, Z, 2600., 4, 41)
    macro *= 1 + .2 * fbm(X, Z, 1300., 4, 43) * smooth(100, 700, flat)
    fixed = inside | sea | rim
    dol = towers(X, Z)
    # Local relief: 0 on the valley floor, 1 on the watershed. Meadows
    # rise gently from the floor, the rock steepens towards the summits.
    lowland = ndi.gaussian_filter(ndi.minimum_filter(macro, int(1500 / d)), 500 / d)
    top = ndi.gaussian_filter(ndi.maximum_filter(macro, int(1500 / d)), 500 / d)
    span = np.maximum(120, top - lowland)
    r = np.clip((macro - lowland) / span, 0, 1.25)
    bend = np.clip(.32 + .16 * warp, .18, .55)
    form = lowland + span * (bend * r + (1 - bend) * r ** (2.5 + .8 * dol))
    form = np.where(macro < lowland, macro, form)
    form = macro + (form - macro) * smooth(0, 1, calm)
    rough = fbm(X, Z, 1100., 7, 5, .52, True)
    knolls = fbm(X, Z, 420., 5, 6)
    # Side ridges run down from the watershed and leave hanging bowls between.
    wx, wz = X + 260 * fbm(X, Z, 800., 3, 7), Z + 260 * fbm(X, Z, 800., 3, 8)
    spur = fbm(wx, wz, 1500., 2, 9, .5, True)
    form = form + span * .40 * spur * np.clip(4 * (r - .1) * (1.1 - r), 0, 1) * np.minimum(calm * 1.4, 1)
    amp = (30 + .24 * np.clip(form - lowland, 0, 900)) * np.minimum(calm * 2, 1)
    start = np.where(fixed, val, np.maximum(1.5, form + amp * (.75 * rough + .5 * knolls)))
    rain = np.clip(1 + .8 * fbm(X, Z, 900., 3, 61), .2, 2)
    k = .02 * (1 - .35 * dol) * np.clip(1 + .7 * fbm(X, Z, 640., 3, 62), .3, 2)
    out, area, fill = evolve(start, fixed, np.where(fixed, 0, form), d, 44, k, 100, 1.15 + .9 * dol, .12, .003, silt=.1, rain=rain, tick=22)
    # Rivers leave broad gravel and meadow floors in the main valleys.
    river = ndi.minimum_filter(np.where(fixed & ~sea, 1e5, out), int(260 / d))
    river = ndi.gaussian_filter(river.clip(max=2000), 200 / d)
    width = 280 + 140 * warp
    bed = river + 3 + .03 * flat + 60 * np.maximum(0, flat / width - .8) ** 2
    mix = (1 - smooth(1.1, 1.9, flat / width)) * smooth(0, 1, calm)
    out = np.where(fixed, out, out + mix * np.maximum(0, bed - out)).astype(np.float32)
    np.savez(work + '/massif.npz', h=out, macro=macro, area=area, dol=dol, warp=warp, flat=flat, lowland=lowland, top=top)
    relief_png(out, d, work + '/massif.png', 2)
    print('massif', out.min(), out.max(), round(time.time() - t0, 1), 's')


if stage == 'detail':
    t0 = time.time()
    old, shore = load()
    M = np.load(work + '/massif.npz')
    H, soil = M['h'], None
    crop = lambda a, w, h, d0, d1: resize(a, (h, w), d0, d1)
    dprev = 16.
    for d, w, h, steps in ((8., 2048, 1024, 16), (4., 4096, 2048, 5)):
        X, Z = coords(X0, Z0, w, h, d)
        o, inside, sea = window_masks(old, shore, X, Z, d)
        fixed = inside | sea
        fixed[0] = fixed[:, 0] = fixed[:, -1] = True
        dol, warp = crop(M['dol'], w, h, 16., d), crop(M['warp'], w, h, 16., d)
        calm = np.minimum(smooth(-20, 380, np.maximum(RECT[0] - X, 0) + np.maximum(X - RECT[1], 0) + np.maximum(RECT[2] - Z, 0)),
                          smooth(0, 160, shore[::int(d // 4)][None, :w] - Z))
        H = crop(H, w, h, dprev, d)
        if soil is None: soil = np.zeros_like(H)
        else: soil = np.maximum(0, crop(soil, w, h, dprev, d))
        slope = np.hypot(*np.gradient(H, d))
        rugged = smooth(.3, .9, slope)
        H = H + calm * (1.5 + 15 * rugged) * (d / 8) * fbm(X, Z, 34 * d, 5, int(d), .5, True)
        H = np.where(inside | sea, o, H).astype(np.float32)
        k = .012 * (1 - .4 * dol) * np.clip(1 + .8 * fbm(X, Z, 300., 3, 63), .3, 2) * d / 16
        H, area, fill = evolve(H, fixed, np.zeros_like(H), d, steps, k, 300, lambda q: strata(q, X, Z, dol, warp) * 1.15 + .12, 0, 0, silt=.25)
        hard = strata(H, X, Z, dol, warp).astype(np.float32)
        H, soil = slump(H, soil.astype(np.float32), fixed, hard, .62, d, 30 if d > 4 else 26)
        resist = np.clip(.25 + .6 * smooth(.9, 2.4, hard), 0, .9).astype(np.float32)
        H, soil = droplets(H, soil, fixed, resist, d, int(w * h * (.9 if d > 4 else .55)), 46, 5)
        print('  d', d, 'max', H.max(), round(time.time() - t0, 1), 's', flush=True)
        dprev = d
    H, soil = slump(H, soil, fixed, np.maximum(hard, .8), .66, 4., 8)
    # Close the survey: exact heights on the shared border, easing away from it.
    H = np.where(inside | sea, o, H).astype(np.float32)
    recv, order, fill = route(H.astype(np.float64), fixed, 1, .6, .06)
    area = accumulate(recv, order, 16., np.ones(H.shape)).reshape(H.shape)
    np.savez(work + '/detail.npz', h=H, soil=soil.astype(np.float32), area=area.astype(np.float32), dol=dol.astype(np.float32))
    relief_png(H, 4., work + '/detail.png', .5)
    for name, (cx, cz) in dict(north=(300, -4300), west=(-3300, -2300), east=(4700, -2600), out=(1500, -5700)).items():
        i, j = int((cx - X0) / 4) - 512, max(0, int((cz - Z0) / 4) - 256)
        relief_png(H[j:j + 512, i:i + 1024], 4., work + f'/crop-{name}.png', 1)
    print('detail', H.min(), H.max(), round(time.time() - t0, 1), 's')
