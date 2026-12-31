"""Plant the mountains in the belts of Biokovo: Aleppo pine and holm oak by the sea, manna ash and oak, beech in the hollows, black pine, dwarf pine under bare stone.
   py -3.12 tools/alpi/woods.py WORK OUT"""
import sys, json, time, numpy as np
from scipy import ndimage as ndi
from store import Pack
from fluvial import fbm as fbm2
def fbm(x, z, *a): return fbm2(x.reshape(1, -1), z.reshape(1, -1), *a).ravel()
from relief_common import *
W, OUT = sys.argv[1:3]
t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
names = [m['name'] for m in json.load(open(OUT + '/plants.json'))['models']]; N = {n: i for i, n in enumerate(names)}
F = np.load(W + '/final.npz'); h = F['h']; road = linked(F['road'], W); lakef = F['lake']; water = F['water']
E = np.load(W + '/eco.npz'); DR = np.load(W + '/dress.npz'); PLANT, OLD = DR['plant'], np.where(DR['ground'] == 0, -99, DR['ground']).astype(np.float32); rng = np.random.default_rng(77)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def grid(a, x, z, step=4.): return ndi.map_coordinates(a, [(z - Z0) / step, (x - X0) / step], order=1, mode='nearest')
def ground(x, z):
    """The rendered triangle under each point."""
    u, v = (x - X0) / 2, (z - Z0) / 2; i, j = np.clip(u.astype(int), 0, 8190), np.clip(v.astype(int), 0, 4094); a, b = u - i, v - j
    lo = h[j, i] * (1 - a - b) + h[j, i + 1] * a + h[j + 1, i] * b
    hi = h[j + 1, i + 1] * (a + b - 1) + h[j, i + 1] * (1 - b) + h[j + 1, i] * (1 - a)
    return np.where(a + b < 1, lo, hi)
PADS = np.array(json.load(open(W + '/pads.json')), np.float64)
from scipy.spatial import cKDTree
def clear(x, z):
    """Free of buildings, crosses, benches and falling water."""
    hit = cKDTree(np.column_stack([x, z])).query_ball_point(PADS[:, :2], PADS[:, 2] + 1.2); keep = np.ones(len(x), bool)
    for q in hit: keep[q] = False
    return keep
FIELDS = np.array(json.load(open(W + '/fields.json')), np.float64)
def open_field(x, z):
    """1 inside the old pastures between the dry walls, where hardly a tree came back."""
    d, i = cKDTree(FIELDS[:, :2]).query(np.column_stack([x, z]), distance_upper_bound=110., workers=4); v = np.zeros(len(x)); near = np.isfinite(d); v[near] = smooth(1.05, .78, d[near] / FIELDS[i[near], 2]); return v
def jitter(step):
    x, z = np.meshgrid(np.arange(X0 + step / 2, X0 + 16384 - step, step), np.arange(Z0 + step / 2, Z0 + 8190, step))
    x = x.ravel() + rng.uniform(-.46, .46, x.size) * step; z = z.ravel() + rng.uniform(-.46, .46, z.size) * step
    inside = (x > RECT[0] - 1) & (x < RECT[1] + 1) & (z > RECT[2] - 1)
    keep = (~inside | (grid(PLANT, x, z) > .55)) & (x > X0 + 4) & (x < X0 + 16376) & (z < Z0 + 8184) & (z > Z0 + 4)
    x, z, inside = x[keep], z[keep], inside[keep]; y = np.where(inside, grid(OLD, x, z), ground(x, z)); keep = (y > 2.5) & clear(x, z)
    return x[keep].astype(np.float32), z[keep].astype(np.float32), y[keep].astype(np.float32)


def sample(x, z, y):
    s = dict(canopy=grid(E['canopy'], x, z), flow=grid(E['flow'], x, z), slope=grid(E['slope'], x, z), lush=grid(E['lush'], x, z), soil=grid(E['soil'], x, z))
    s['road'] = ndi.map_coordinates(road, [(z - Z0) / 2, (x - X0) / 2], order=1, mode='nearest')
    s['lake'] = smooth(.40, .47, grid(E['shore'], x, z))
    s['wet'] = s['lake'] > .6
    s['a'], s['b'], s['c'] = fbm(x, z, 420., 3, 301), fbm(x, z, 95., 3, 302), fbm(x, z, 900., 3, 303)
    return s


rows = {'trees': [], 'shrubs': [], 'rocks': []}
def plant(kind, x, y, z, model, scale, tint=None, yaw=None):
    k = len(x)
    if tint is None: tint = rng.integers(0, 1024, k)
    q = np.clip(np.round((np.asarray(scale) - .3) / 1.7 * 255), 0, 255).astype(np.uint32)
    w = np.asarray(model, np.uint32) | (rng.integers(0, 256, k) if yaw is None else np.floor(np.asarray(yaw) / (2 * np.pi) * 256).astype(np.int64) & 255).astype(np.uint32) << 6 | q << 14 | np.asarray(tint, np.uint32) << 22
    r = np.zeros(k, np.dtype([('p', '<f4', 3), ('w', '<u4')])); r['p'] = np.column_stack([x, y, z]); r['w'] = w; rows[kind].append(r)
pick = lambda k, table: np.array([N[t[0]] for t in table])[np.searchsorted(np.cumsum([t[1] for t in table]) / sum(t[1] for t in table), rng.random(k))]

# ---- closed woods
x, z, y = jitter(5.6); s = sample(x, z, y); u = rng.random(len(x))
gone = (s['road'] < 6.6 + 1.6 * s['b']) | s['wet'] | (s['lake'] > .3) | (s['slope'] > 1.35)
dens = np.clip(s['canopy'] * 1.35 * (.82 + .5 * s['b']), 0, 1)
wall = grid(ndi.gaussian_filter(ndi.uniform_filter(E['slope'], 25), 4), x, z)      # on the walls trees hold only here and there
dens *= 1 - .93 * open_field(x, z)
sunny = np.clip(.5 + .8 * grid(ndi.gaussian_filter(np.gradient(h[::2, ::2], 4., axis=0), 6), x, z), 0, 1)                 # 0 faces the sea, 1 the north
low_ = smooth(560, 260, y); dens *= 1 - .42 * low_ * smooth(.12, -.22, s['b']) - .30 * smooth(520, 900, y) * smooth(.10, -.25, s['b'])      # karst woods stand open, in groves
dens *= 1 - smooth(.85, 1.25, wall) * (1 - .8 * smooth(-.05, .45, s['a'] * .5 + fbm(x, z, 60., 2, 311)))
band = y + 120 * s['a'] + 60 * s['b']
isle = (z > 456) & (x > -700) & (x < 1090); dens = np.where(isle, .95 * smooth(5., 10., y) * smooth(-.4, .15, s['b']), dens)      # the islets in the bay: low pines over macchia
keep = (u < dens) & ~gone
def zone(m, table, lo, hi):
    k = np.nonzero(m)[0]
    if len(k): plant('trees', x[k], y[k] - .06 - .28 * np.clip(s['slope'][k], 0, 1.3), z[k], pick(len(k), table), rng.uniform(lo, hi, len(k)) * (1 - .45 * smooth(1080, 1330, y[k])))
stand = s['c'] + .5 * s['a']; cool = s['lush'] - .42 + .5 * (sunny - .5) + .35 * s['a']
PINE = [('stonepine1', 3), ('stonepine2', 3), ('stonepine3', 2.4)]; OAK = [('oak1', 3), ('oak2', 3.4), ('fir2', 1.8), ('ash', 1.6)]
zone(keep & isle, PINE + [('cypress1', .15)], .46, .86); keep &= ~isle
low = keep & (band < 300)
zone(low & (stand > .0), OAK + [('stonepine2', .7), ('cypress1', .25), ('olive1', .5), ('olive2', .5)], .55, .98)
zone(low & (stand <= .0), PINE + [('oak2', 1.2), ('fir2', .6), ('cypress1', .35), ('cypress2', .25)], .62, 1.08)
mid = keep & (band >= 300) & (band < 640)
zone(mid & (cool > .06), [('beech1', 2.6), ('beech2', 3), ('ash', 2), ('oak1', 1), ('walnut', .5)], .58, .98)
zone(mid & (cool <= .06), OAK + [('ash', 1.6), ('stonepine1', .7), ('spruce2', .8), ('spruce4', .6)], .52, .95)
up = keep & (band >= 640) & (band < 960)
zone(up & (cool > .06), [('beech1', 4), ('beech2', 3.4), ('spruce1', 1.2), ('spruce3', .8)], .58, 1.02)
zone(up & (cool <= .06), [('spruce1', 3), ('spruce2', 3), ('spruce3', 2), ('fir1', 2), ('pine1', .9), ('beech2', .8), ('spruce4', .8)], .56, 1.02)
top = keep & (band >= 960)
zone(top & (cool > .16), [('beech2', 3), ('beech1', 1), ('spruce2', 1.4), ('larch1', 1)], .42, .72)
zone(top & (cool <= .16), [('larch1', 3), ('larch2', 3.4), ('spruce2', 1), ('fir1', 1), ('spruce4', 1.6)], .5, .98)
say('woods', sum(map(len, rows['trees'])))

# ---- lone trees and groves over the open slopes
x, z, y = jitter(17.); s = sample(x, z, y); u = rng.random(len(x)); band = y + 120 * s['a'] + 60 * s['b']
gone = (s['road'] < 7.) | s['wet'] | (s['lake'] > .3) | (s['slope'] > 1.05) | (s['canopy'] > .3)
p = .30 * smooth(-.1, .5, s['b']) * smooth(1330, 1120, y) + .035 * smooth(1400, 1200, y); p *= 1 - .55 * open_field(x, z); keep = (u < p) & ~gone
zone(keep & (band < 280), [('oak2', 2), ('fir2', 1.6), ('stonepine1', 1.2), ('stonepine2', 2), ('cypress1', .8), ('cypress2', .5), ('olive1', 1.6), ('olive2', 1.6)], .6, 1.05)
zone(keep & (band >= 280) & (band < 620), [('oak1', 1.2), ('oak2', 2.4), ('fir2', 1.8), ('ash', 1.6), ('spruce4', 1), ('larch2', .8), ('stonepine2', .5)], .5, 1.)
zone(keep & (band >= 620), [('larch1', 2.4), ('larch2', 3.6), ('spruce4', 3), ('spruce2', .8), ('beech2', .8), ('fir1', .6)], .5, 1.)
# agave and oleander, only where the sea is close
sea = ndi.distance_transform_edt(h[::4, ::4] > .5) * 8.
x, z, y = jitter(11.); s = sample(x, z, y); near = smooth(300, 60, grid(sea, x, z, 8.)) * smooth(95, 45, y) * smooth(.02, .30, s['b']); u = rng.random(len(x)); gone = (s['road'] < 5.4) | s['wet'] | (s['slope'] > 1.1) | (s['canopy'] > .75)
k = np.nonzero((u < .34 * near) & ~gone)[0]; plant('shrubs', x[k], y[k] - .05 - .15 * np.clip(s['slope'][k], 0, 1.2), z[k], pick(len(k), [('fir3', 3), ('pine2', 1.2)]), rng.uniform(.6, 1.35, len(k))); say('coast', len(k))
# olives in rows inside the lowest walled fields
for fx, fz, fr, fy in FIELDS[FIELDS[:, 3] < 330]:
    q = np.arange(-fr, fr, 7.5); X, Z = (v.ravel() for v in np.meshgrid(q, q)); turn = rng.uniform(0, 3.14); x, z = fx + X * np.cos(turn) - Z * np.sin(turn) + rng.normal(0, .5, X.size), fz + X * np.sin(turn) + Z * np.cos(turn) + rng.normal(0, .5, X.size); m = (np.hypot(X, Z) < fr) & (rng.random(X.size) < .62); x, z = x[m], z[m]; y = ground(x, z); m = (y > 4) & clear(x, z); x, z, y = x[m], z[m], y[m]
    if not len(x): continue
    s = sample(x, z, y); zone((s['slope'] < .75) & (s['road'] > 7.2) & (s['lake'] < .3), [('olive1', 3), ('olive2', 3), ('fir2', .3)], .55, .95)
say('lone', sum(map(len, rows['trees'])))

# ---- thickets: wood edges, dwarf pine above the trees, scrub on the dry lower slopes
x, z, y = jitter(4.4); s = sample(x, z, y); u = rng.random(len(x)); band = y + 100 * s['a']
gone = (s['road'] < 4.1) | s['wet'] | (s['lake'] > .3) | (s['slope'] > 1.45)
def bush(m, table, lo, hi, kind='shrubs'):
    k = np.nonzero(m)[0]
    if len(k): plant(kind, x[k], y[k] - .05 - .2 * np.clip(s['slope'][k], 0, 1.4), z[k], pick(len(k), table), rng.uniform(lo, hi, len(k)))
field = open_field(x, z); mugo = smooth(-.04, .26, s['b'] + .5 * s['a']) * smooth(930, 1130, y) * smooth(1660, 1480, y) * smooth(1.45, .9, s['slope']) * (1 - .8 * field)
bush((u < mugo * .85) & ~gone & (s['canopy'] < .5), [('mugo1', 3), ('mugo2', 2.4)], .7, 1.6)
edge = smooth(.02, .3, s['canopy']) * smooth(.95, .4, s['canopy'])
hi = (u >= mugo * .85) & (u < mugo * .85 + .16 * edge + (.045 + .13 * smooth(.0, .35, s['b'])) * smooth(1500, 1250, y) * (1 - .6 * field)) & ~gone
bush(hi & (band >= 560) & (band < 1300), [('firling1', 1.3), ('firling2', 4), ('mugo2', 1.6), ('heath2', .5), ('burch2', .8)], .5, 1.35)
lowb = (u < (.20 * edge + .30 * smooth(-.08, .30, s['b']) * smooth(.95, .4, s['lush']) + .045) * (1 - .72 * field)) & ~gone & (band < 560) | (z > 456) & (x > -700) & (x < 1090) & (u < .55) & ~gone      # macchia on the islets
bush(lowb & (band < 260), [('lucida1', 2.4), ('lucida2', 2.4), ('burch1', 1.8), ('burch2', 1.6), ('heath1', .8), ('heath2', 1.2), ('broom1', .9), ('broom2', .8), ('firling1', 1.6), ('firling2', .8)], .55, 1.35)
bush(lowb & (band >= 260), [('burch1', 1.4), ('burch2', 1.8), ('lucida1', 1.2), ('lucida2', 1.2), ('broom1', .7), ('heath2', .9), ('firling1', 1.8), ('firling2', 1.6)], .55, 1.35)
say('thickets', sum(map(len, rows['shrubs'])))

# ---- stones: fans and blocks under the walls, mossy ones in the woods, slabs breaking out of the steep ground
hs = ndi.gaussian_filter(h[::2, ::2], 1.6); gz, gx = np.gradient(hs, 4.)
steep = ndi.maximum_filter(E['slope'], 31); steep = ndi.gaussian_filter(steep, 5)
def stones(step, chance, table, lo, hi, sink, power=1., reach=0., face=False, tint=None):
    x, z, y = jitter(step); s = sample(x, z, y); s['steep'] = grid(steep, x, z); u = rng.random(len(x))
    gone = (s['road'] < 4.0 + reach) | (s['lake'] > .6)
    k = np.nonzero((u < chance(s, y)) & ~gone)[0]
    if not len(k): return
    size = lo * (hi / lo) ** (rng.random(len(k)) ** power); model = pick(len(k), table)
    yaw = None
    if face: yaw = np.arctan2(-grid(gx, x[k], z[k]), -grid(gz, x[k], z[k])) + rng.normal(0, .22, len(k))
    plant('rocks', x[k], y[k] - sink * size * (1 + .9 * np.clip(s['slope'][k], 0, 1.4)), z[k], model, size, yaw=yaw)
moss = [(f'moss{k}', 1) for k in (1, 2, 3, 4, 5, 6)]; small = [(f'moss{k}', 1) for k in (7, 9, 10, 11, 12, 13)]
fan = lambda s, y: smooth(.85, 1.5, s['steep']) * smooth(1.05, .5, s['slope']) * (1 - .75 * s['canopy'])
stones(9., lambda s, y: .42 * fan(s, y) * smooth(-.25, .3, s['b']) + .018 * smooth(700, 1100, y) + .012, small + [('boulder1', 1.6), ('boulder2', 1.2)], .45, 1.6, .16, 2.)
stones(23., lambda s, y: .34 * fan(s, y) * smooth(-.2, .35, s['b']) + .016, moss + [('boulder3', 3), ('boulder2', 2), ('boulder1', 1)], .8, 2., .28, 1.8, 1.)
stones(10., lambda s, y: .10 * s['canopy'] * smooth(-.1, .35, s['a']) + .5 * smooth(.62, .82, s['flow']) * smooth(.9, .3, s['slope']), moss + small, .4, 1.3, .22, 1.4)
stones(30., lambda s, y: .30 * smooth(.86, 1.1, s['slope']) * smooth(1.75, 1.35, s['slope']) * smooth(-.3, .2, s['b']) + .012 * smooth(.3, .6, s['slope']) * smooth(.95, .6, s['slope']), [('crag', 2), ('cliff1', 2), ('cliff2', 1.4), ('face1', 1.6), ('face2', 1.2)], .55, 1.7, 1.3, 1.5, 6., True)
stones(19., lambda s, y: .10 * smooth(.3, .7, s['canopy']) * smooth(.75, .5, s['slope']), [('log', 1.3), ('stump', 1)], .7, 1.15, .02)
say('stones', sum(map(len, rows['rocks'])))

# ---- run-off: a wheel wide of the track must not end against a trunk or a block. Bends open on their outside, which also frees the view.
def runoff():
    R = json.load(open(W + '/routes.json')); discs = []
    for t in R['tracks'] + R.get('links', []):
        q = np.array(t['points'])[:, [0, 2]]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; at = np.arange(0, d[-1], 2.)
        q = np.column_stack([np.interp(at, d, q[:, 0]), np.interp(at, d, q[:, 1])]); q = ndi.gaussian_filter1d(q, 1.5, axis=0, mode='nearest')
        v = np.gradient(q, 2., axis=0); v /= np.maximum(np.hypot(*v.T), .01)[:, None]; bend = np.gradient(np.unwrap(np.arctan2(v[:, 1], v[:, 0])), 2.)
        discs.append(np.column_stack([q, np.full(len(q), 5.9)]))
        wide = 7. * smooth(1 / 60, 1 / 18, np.abs(bend)); out = np.column_stack([v[:, 1], -v[:, 0]]) * np.sign(bend)[:, None]
        for ahead in (0, 4, 8):                                      # the car leaves the bend a little after it turns
            for part in (.5, 1.):
                m = wide > 1.; discs.append(np.column_stack([q + v * ahead + out * (wide * part)[:, None], np.full(len(q), 5.2)])[m])
    return np.concatenate(discs)
def footing(r):
    """Fall of the ground under the foot of a trunk, on the full grid: none stands with its roots in the air."""
    x, z = r['p'][:, 0], r['p'][:, 2]; y = [ground(x + a, z + b) for a, b in ((1.1, 0), (-1.1, 0), (0, 1.1), (0, -1.1))]; here = np.minimum.reduce(y); up = np.maximum.reduce(y); inside = (x > RECT[0]) & (x < RECT[1]) & (z > RECT[2])
    return np.where(inside, 0, up - here), np.where(inside, r['p'][:, 1], np.minimum(r['p'][:, 1], here + .04))
WIDE = runoff(); tree = cKDTree(WIDE[:, :2])
def open_road(r):
    """Trunks and blocks inside the run-off go, bushes stay: they give way."""
    d, i = tree.query(r['p'][:, [0, 2]], distance_upper_bound=6., workers=4); near = np.isfinite(d); keep = np.ones(len(r), bool)
    keep[near] = d[near] > WIDE[i[near], 2]; return keep
def off_wheels(r):
    """Low cushions may be driven over, but no bush as big as a car covers the wheel lines."""
    M = json.load(open(OUT + '/plants.json'))['models']; R = np.array([m['radius'] * m['scale'] for m in M] + [0.] * (64 - len(M)))[r['w'] & 63] * ((r['w'] >> 14 & 255) / 255 * 1.7 + .3); d, _ = tree.query(r['p'][:, [0, 2]], distance_upper_bound=6., workers=4)
    return (R < 1.1) | (d > 2.4 + .75 * R)
def off_track(r):
    """A cliff is longer than its middle tells: none reaches over a track with any part of its own surface."""
    J = json.load(open(OUT + '/plants.json')); raw = np.memmap(OUT + '/plants.bin', np.uint8, 'r'); (vo, vl), (io, il) = J['vertices'], J['indices']; keep = np.ones(len(r), bool); kind = r['w'] & 63
    for k in np.unique(kind):
        m = J['models'][k]; R = m['radius'] * m['scale'] * 2.
        if R < 5: continue
        a, n, base = m['lods'][1]; t = np.unique(np.frombuffer(raw[io + 4 * a:io + 4 * (a + n)].tobytes(), np.uint32)) + base; v = np.frombuffer(raw[vo + 28 * int(t.min()):vo + 28 * (int(t.max()) + 1)].tobytes(), np.uint8).reshape(-1, 28)[:, :12].copy().view('<f4')[t - t.min()]
        mine = np.nonzero(kind == k)[0]; d, _ = tree.query(r['p'][mine][:, [0, 2]], workers=6); mine = mine[d < R + 8]
        for o in mine:
            w = int(r['w'][o]); yaw = (w >> 6 & 255) * .02454369; q = v * (((w >> 14 & 255) / 255 * 1.7 + .3) * m['scale']); c, e = np.cos(yaw), np.sin(yaw); x, z = r['p'][o, 0] + c * q[:, 0] + e * q[:, 2], r['p'][o, 2] - e * q[:, 0] + c * q[:, 2]; y = r['p'][o, 1] + q[:, 1]
            d, i = tree.query(np.column_stack([x, z]), distance_upper_bound=9.); near = np.isfinite(d); near[near] = d[near] < WIDE[i[near], 2] - .9
            if near.any(): over = y[near] - ground(x[near], z[near]); keep[o] = not ((over > .1) & (over < 7.)).any()
    return keep

P = Pack(OUT, 'woods'); P.db['cell'] = 128.
for kind in rows:
    r = np.concatenate(rows[kind]); r = r[rng.permutation(len(r))]
    if kind == 'trees': fall, foot = footing(r); print('trees on walls', int((fall > 3.4).sum())); r['p'][:, 1] = foot; r = r[fall < 3.4]
    if kind != 'shrubs': k = open_road(r); print(kind, 'cleared', int((~k).sum())); r = r[k]
    if kind == 'shrubs': k = off_wheels(r); print('bushes off the tracks', int((~k).sum())); r = r[k]
    if kind == 'rocks': k = off_track(r); print('cliffs off the tracks', int((~k).sum())); r = r[k]
    c = ((r['p'][:, 2] - Z0) // 128).astype(int) * 128 + ((r['p'][:, 0] - X0) // 128).astype(int); o = np.argsort(c, kind='stable'); r, c = r[o], c[o]
    start = np.searchsorted(c, np.arange(128 * 64 + 1)); cells = np.zeros((128 * 64, 4), np.float32); full = np.nonzero(np.diff(start))[0]
    lo = np.minimum.reduceat(r['p'][:, 1], start[full]); hi_ = np.maximum.reduceat(r['p'][:, 1], start[full]); cells[full, 0], cells[full, 1] = lo, hi_
    P.db[kind] = dict(count=len(r), data=P.put(r), start=P.put(start.astype(np.uint32)), span=P.put(cells[:, :2].astype(np.float32)))
    n = np.bincount(r['w'] & 63, minlength=len(names)); print(kind, len(r), {names[i]: int(n[i]) for i in np.argsort(-n) if n[i]})
P.close(); say('done')
