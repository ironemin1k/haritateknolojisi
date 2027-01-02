"""Compose the wild ground in layers, from the big to the small, instead of sowing each kind for itself.
An outcrop is one thing: a spine of rock along the bedding, blocks fallen downhill from it, rubble at their feet, bushes in
its lee and often a tree that found earth behind it. The floor of a wood is another: a fallen trunk, the stones it lies
among, young trees in the gap it left. Where a wood ends, shrubs step down to the meadow.

Nothing of the packed world is changed. The new stands and a map of what lies round them form a part of their own, which the
game loads when it is there (src/wild_survey.cpp, src/wild_land.cpp).
   py -3.12 tools/karta/sastav.py bin/data/wild [OUT]        OUT is the same folder when left out"""
from pathlib import Path
import sys, time
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import texture2ddecoder
from bc import normal_chain
from store import Pack
from survey_detail import Survey, terrain, smooth
import usjek

H, W, STEP = 4096, 5120, 4.
PLANT = np.dtype([('p', '<f4', 3), ('w', '<u4')])
KINDS = ('trees', 'shrubs', 'rocks')
# One storage binding holds every plant of the world. WebGPU promises 128 MiB for it, sixteen bytes a plant.
MOST = (128 << 20) // 16 - 60_000
START = time.time()
def say(*a): print(f'{time.time() - START:6.1f}', *a, flush=True)


class World:
    """The packed survey on its four metre grid, and the same noise and limestone rule that the ground is painted with."""
    def __init__(self, src):
        s = self.s = Survey(src); self.src = Path(src)
        self.models = s.meta('plants')['models']; self.id = {m['name']: i for i, m in enumerate(self.models)}
        self.radius = np.array([m['radius'] * m['scale'] for m in self.models]); self.tall = np.array([m['height'] * m['scale'] for m in self.models])
        maps = self.maps = s.meta('maps'); h = np.empty((H, W), np.float32)
        for j in range(0, H, 32): lo, gain = s.bounds[j // 32].repeat(32, axis=0).T; h[j:j + 32] = s.hm[j * 2:j * 2 + 64:2, ::2] * gain + lo
        self.h = h; soft = ndi.gaussian_filter(h, .8); self.gz, self.gx = np.gradient(soft, STEP); self.slope = np.hypot(self.gx, self.gz)
        def bc7(name):
            t = maps['textures'][name]; a = texture2ddecoder.decode_bc7(s.view('maps', t['levels'][0][0], 'u1').tobytes(), t['w'], t['h'])
            return np.frombuffer(a, np.uint8).reshape(t['h'], t['w'], 4)[..., [2, 1, 0, 3]].astype(np.float32) / 255
        e, e2 = bc7('eco'), bc7('eco2'); self.soil, self.flow, self.wood = e[..., 0], e[..., 1], e[..., 2]; self.snow, self.lush, self.shore = e2[..., 0], e2[..., 2], e2[..., 3]
        give = s.view('maps', maps['give']['data'], 'u1').reshape(H, W, 4); drive = s.view('maps', maps['drive']['data'], 'u1').reshape(H, W, 4)
        self.tame = ndi.maximum_filter((give[..., 2] > 0) | (give[..., 0] > 20) | (give[..., 1] > 8) | (drive[..., 1] > 0), 3)
        t = maps['textures']['noise']; self.noise = s.view('maps', t['levels'][0][0], 'u1').reshape(t['h'], t['w'], 4).astype(np.float32) / 255
        self.road = cKDTree(s.mark[:, [0, 2]]); self.box = cKDTree(s.boxes[:, [0, 2]]); self.reach = np.hypot(s.boxes[:, 3], s.boxes[:, 5])
        self.old = {k: np.concatenate([s.view('woods', s.meta('woods')[k]['data'], PLANT)] + ([s.view('pastures', s.meta('pastures')[k], PLANT)] if k in s.meta('pastures') else [])) for k in KINDS}
        self.water = [(l['x'], l['z'], max(l['a'], l['b']) * 1.5, l['level']) for l in s.meta('land')['lakes']]

    def at(self, a, p): return ndi.map_coordinates(a, [(p[:, 1] - self.s.origin[1]) / STEP, (p[:, 0] - self.s.origin[0]) / STEP], order=1, mode='nearest')

    def grain(self, p, size):
        """textureSampleLevel(noiseMap, smp, p / size, 0.)"""
        q = np.asarray(p, np.float64) / size * 256 - .5; n = np.zeros((len(p), 4), np.float32); i = np.floor(q).astype(int); f = (q - i).astype(np.float32)
        for a in (0, 1):
            for b in (0, 1): n += self.noise[(i[:, 1] + b) % 256, (i[:, 0] + a) % 256] * ((f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]))[:, None]
        return n

    def site(self, p):
        """What the shaders know about a place. bare is karst() of frame.wgsl."""
        n1, n2, n3 = (self.grain(p, q) for q in (1730., 247., 31.)); v = dict(y=terrain(self.s, p), slope=self.at(self.slope, p), soil=self.at(self.soil, p), wood=self.at(self.wood, p), flow=self.at(self.flow, p), shore=self.at(self.shore, p), snow=self.at(self.snow, p), n1=n1, n2=n2, n3=n3)
        lush = v['lush'] = np.clip(self.at(self.lush, p) + (n2[:, 0] - .5) * .5, 0, 1); forest = v['forest'] = smooth(.34, .70, v['wood'] + (n3[:, 0] - .5) * .42) * (1 - .72 * smooth(.50, .62, n3[:, 2] * .6 + n2[:, 3] * .4)); slope, soil = v['slope'], v['soil']
        bare = smooth(.42, .62, n2[:, 0] * .38 + n3[:, 1] * .40 + n1[:, 0] * .22 + .13 * smooth(150, 1000, v['y']) + .16 * smooth(.12, .5, slope) - .12 * smooth(.45, .9, soil) - .14 * lush)
        v['bare'] = (1 - .88 * np.clip(forest * 1.35, 0, 1) * smooth(1.02, .66, slope + (n3[:, 1] - .5) * .3)) * np.clip(smooth(.36, .70, slope + (n3[:, 0] - .5) * .34) * (.45 + .55 * smooth(.02, .5, soil)) + bare * .90 - forest * .62 - smooth(.55, .95, lush) * .40 * (1 - smooth(.5, .75, slope)), 0, 1)
        return v

    def pocket(self, p, slope, lush):
        """pocketAt() of frame.wgsl before the plants it asks for stand there."""
        a, b = self.grain(p, 13.7), self.grain(np.asarray(p) + .37 * 4.3, 4.3); return smooth(.462, .552, a[:, 0] * .42 + a[:, 2] * .18 + b[:, 1] * .28 + b[:, 3] * .12 + .12 * (lush - .4) - .05 * smooth(.3, 1.1, slope)) * (1 - smooth(1.15, 1.65, slope))

    def skin(self, p):
        """How far raised() of relief.wgsl moves the ground out of the survey on a craggy slope, in the mean. Seats follow it or they are buried."""
        slope = self.at(self.slope, p) * 1.12; near = self.road.query(p, k=1, workers=-1); way = near[0] - self.s.mark[near[1], 5]
        return .44 * (.7 + 1.2 * smooth(1.2, 3., slope)) * smooth(.62, 1.25, slope) * smooth(.5, 4.6, way)

    def bones(self, p):
        """How far the scanned karst of tlo.py stands out of the earth at a place: bonesAt() and boned() of relief.wgsl. What grows or lies there stands on it."""
        t = self.s.meta('scans')['textures']['ground']
        if t['layers'] < 18: return np.zeros(len(p))
        if not hasattr(self, 'hills'):
            size = t['w'] >> 3; self.hills = [np.frombuffer(texture2ddecoder.decode_bc7(self.s.view('scans', t['levels'][layer][3], 'u1').tobytes(), size, size), np.uint8).reshape(size, size, 4)[..., [2, 3]].astype(np.float32) / 255 for layer in (16, 17)]
            n = self.maps['textures']['noise']; self.calm = self.s.view('maps', n['levels'][0][3], 'u1').reshape(n['h'] >> 3, n['w'] >> 3, 4).astype(np.float32) / 255
        def read(a, uv): q = uv * [a.shape[1], a.shape[0]] - .5; return np.column_stack([ndi.map_coordinates(a[..., c], [q[:, 1], q[:, 0]], order=1, mode='grid-wrap') for c in range(a.shape[2])])
        p = np.asarray(p, np.float64); n = read(self.calm, p / 690.); pick = (n[:, 0] + n[:, 2]) * 10; first = np.floor(pick); f = smooth(.40, .60, pick - first); found = np.zeros((len(p), 2))
        for k in (0, 1):
            i = first + k; a = .55 + ((i * .618034 + .13) % 1 - .5) * 1.1; c, s = np.cos(a), np.sin(a); off = np.column_stack([.75487767 * (i + 3) * (i + 6), .5698403 * (i + 3) * (i + 6)]) % 1
            for layer, width in ((0, 46.), (1, 52.)): m = i % 2 == layer; found[m] += read(self.hills[layer], np.column_stack([c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1]])[m] / width + off[m]) * (f if k else 1 - f)[m, None]
        v = self.site(p); near, i = self.road.query(p, workers=-1); way = near - self.s.mark[i, 5]; field = np.where(found[:, 0] <= .04045, found[:, 0] / 12.92, ((found[:, 0] + .055) / 1.055) ** 2.4)
        share = smooth(.34, .66, field + (v['bare'] - .60) * .85) * smooth(.02, .14, v['bare']); crag = smooth(.62, 1.25, v['slope'] * 1.12) * smooth(.5, 4.6, way)
        return .85 * found[:, 1] * share * smooth(1.5, 5.5, way) * (1 - crag) * smooth(1.2, 3.2, v['y']) * ~(self.at(self.tame.astype(np.float32), p) > .5)

    def seen(self, p):
        """One beside a road, nothing a hundred metres from it: a verge is looked at from five metres, a hill from five hundred."""
        d, i = self.road.query(p, workers=-1); return smooth(100., 12., d - self.s.mark[i, 5])

    def sown(self, rng, step): return scattered(rng, step)

    def houses(self, p, r):
        d, i = self.box.query(p, k=4, distance_upper_bound=60., workers=-1); return np.where(np.isfinite(d), d - self.reach[np.minimum(i, len(self.reach) - 1)], 99.).min(1) > r

    def free(self, p, r, road, house=1.5, wild=True):
        """Nothing within r of a wheel, a wall, a field, the tide or a lake. wild=False: a tended verge will do as well."""
        q = np.column_stack([(p[:, 1] - self.s.origin[1]) / STEP, (p[:, 0] - self.s.origin[0]) / STEP]); inside = (q.min(1) > 3) & (q[:, 0] < H - 4) & (q[:, 1] < W - 4); q = np.clip(np.rint(q).astype(int), 0, [H - 1, W - 1]); keep = inside & ~(wild & self.tame[q[:, 0], q[:, 1]]) & (self.h[q[:, 0], q[:, 1]] > 2.4) & (self.shore[q[:, 0], q[:, 1]] < .34)
        d, i = self.road.query(p, k=3, distance_upper_bound=60., workers=-1); mark = self.s.mark[np.minimum(i, len(self.s.mark) - 1)]; bend = 2.6 * smooth(1 / 70, 1 / 20, np.abs(mark[..., 6]))      # off the outside of a bend cars land
        keep &= (d - mark[..., 5] - bend).min(1) > road + r
        keep &= self.houses(p, house + r)
        for x, z, a, level in self.water: keep &= (np.hypot(p[:, 0] - x, p[:, 1] - z) > a) | (self.at(self.h, p) > level + .7)
        return keep

    def downhill(self, p): g = -np.column_stack([self.at(self.gx, p), self.at(self.gz, p)]); return g / np.maximum(np.hypot(*g.T), 1e-6)[:, None]


class Stand:
    """Plants of one layer, kept apart from each other by their own size."""
    def __init__(self): self.parts = []
    def add(self, **v): self.parts.append(v)
    def all(self): return {k: np.concatenate([p[k] for p in self.parts]) for k in self.parts[0]}


def scattered(rng, step, shape=(W * STEP, H * STEP), origin=(-10240., -8192.)):
    x, z = np.meshgrid(np.arange(step / 2, shape[0], step), np.arange(step / 2, shape[1], step)); p = np.column_stack([x.ravel(), z.ravel()]) + rng.uniform(-.46, .46, (x.size, 2)) * step
    return p + origin


def repeat(rng, n, lo, hi, chance=None):
    """Which parent each child belongs to."""
    k = rng.integers(lo, hi + 1, n)
    if chance is not None: k = np.where(rng.random(n) < chance, k, 0)
    return np.repeat(np.arange(n), k)


def pick(rng, n, ids): return np.asarray(ids, np.int64)[rng.integers(0, len(ids), n)]


def bushes(w, rng, v, who):
    """The shrubs of woods.py, by height, so that no newcomer looks out of place."""
    g = lambda *n: [w.id[a] for a in n]; y = v['y'][who] + 100 * (v['n2'][who, 1] - .5) * 2; n = len(who)
    low = pick(rng, n, g('lucida1', 'lucida2', 'lucida2', 'burch1', 'burch2', 'heath1', 'heath2', 'broom1', 'firling1')); mid = pick(rng, n, g('burch1', 'burch2', 'burch2', 'lucida1', 'heath2', 'broom2', 'firling1', 'firling2')); high = pick(rng, n, g('firling2', 'firling2', 'firling1', 'mugo2', 'burch2', 'heath2')); top = pick(rng, n, g('mugo1', 'mugo2', 'mugo2', 'firling2'))
    return np.where(y < 260, low, np.where(y < 600, mid, np.where(y < 1120, high, top)))


def compose(w):
    rng = np.random.default_rng(20260101); R, out = w.radius, {k: Stand() for k in KINDS}; ids = lambda *n: [w.id[a] for a in n]
    slabs, blocks, rubble = ids('moss1', 'moss2', 'moss3', 'moss4', 'moss5', 'moss6', 'boulder3', 'boulder2'), ids('moss7', 'moss9', 'moss10', 'moss11', 'moss12', 'moss13', 'boulder1', 'boulder2'), ids('moss7', 'moss9', 'moss10', 'moss12', 'moss13'); giants = ids('crag')      # cliff and face are open behind, they only stand against a wall
    angle = lambda d: np.arctan2(d[:, 1], d[:, 0]); ray = lambda a, r: np.column_stack([np.cos(a), np.sin(a)]) * r[:, None]
    def put(stand, p, kind, scale, sink, yaw=None, rank=1., lean=.9): out[stand].add(p=p, kind=kind, scale=np.clip(scale, .3, 1.99), sink=np.broadcast_to(np.asarray(sink, float), len(p)).copy(), yaw=rng.random(len(p)) * 2 * np.pi if yaw is None else yaw, rank=np.full(len(p), rank), lean=np.full(len(p), lean))
    stems = cKDTree(w.old['trees']['p'][:, [0, 2]]); species = (w.old['trees']['w'] & 63).astype(np.int64)
    def neighbour(p):
        """A young tree is the child of the one next to it."""
        d, i = stems.query(p, distance_upper_bound=140., workers=-1); return np.where(np.isfinite(d), species[np.minimum(i, len(species) - 1)], -1)

    # ---- outcrops. They come in groups, where the painted limestone breaks through, each group along one strike.
    p = scattered(rng, 15.); p = p[w.free(p, 1.5, 5.)]; v = w.site(p); group = w.grain(p, 131.)
    chance = (.16 + .84 * smooth(.2, .7, v['bare'])) * smooth(.43, .58, group[:, 0] * .6 + group[:, 1] * .4) * smooth(.05, .2, v['slope'] + .25 * v['bare']) * smooth(1.0, .74, v['slope']) * (1 - .55 * v['forest']) * smooth(.5, .2, v['snow'])
    k = rng.random(len(p)) < chance * .80 * (1 + .9 * w.seen(p)); p = p[k]; v = {a: b[k] for a, b in v.items()}; n = len(p); down = w.downhill(p); big = .55 + .85 * rng.random(n) ** 2.2 + .35 * smooth(.35, .75, v['slope'])
    strike = angle(down) + np.pi / 2 + (w.grain(p, 611.)[:, 2] - .5) * 2.4 + rng.normal(0, .16, n); tier = smooth(.6, 1.35, big)
    say('outcrops', n)
    who = repeat(rng, n, 1, 3); order = np.arange(len(who)) - np.searchsorted(who, who); size = big[who] * np.where(order == 0, 1., rng.uniform(.5, .85, len(who))); along = np.where(order == 0, 0., np.where(order == 1, 1., -1.)) * big[who] * rng.uniform(1.7, 2.9, len(who))
    spine = p[who] + ray(strike[who], along) + ray(angle(down)[who], rng.normal(0, .35, len(who))); huge = (order == 0) & (rng.random(len(who)) < .22 * tier[who])
    kind = np.where(huge, pick(rng, len(who), giants), pick(rng, len(who), slabs)); scale = np.where(huge, rng.uniform(.34, .56, len(who)), size * 1.5 / np.maximum(R[kind], 1.2) * 1.35)
    put('rocks', spine, kind, scale, np.where(huge, .34, .13), -strike[who] + rng.normal(0, .2, len(who)), 3.)
    who = repeat(rng, n, 4, 9); out_ = big[who] * 1.5 + rng.exponential(1.7, len(who)) * (1 + 1.2 * v['slope'][who]); a = angle(down)[who] + rng.vonmises(0, .5 + 1.9 * smooth(.1, .5, v['slope'][who]))
    put('rocks', p[who] + ray(a, out_), pick(rng, len(who), blocks), rng.uniform(.5, 1.25, len(who)) * (.55 + .5 * big[who]) / (1 + .09 * out_), .10, rank=2.)
    who = repeat(rng, n, 3, 7); out_ = big[who] * 1.2 + rng.exponential(2.5, len(who)) * (1 + 1.5 * v['slope'][who]); a = angle(down)[who] + rng.vonmises(0, .3 + 1.5 * smooth(.1, .5, v['slope'][who]))
    put('rocks', p[who] + ray(a, out_), pick(rng, len(who), rubble), rng.uniform(.3, .58, len(who)), .06, rank=1.)
    # Earth gathers uphill of the rock and out of the wind: there the bushes stand close, the tallest against the stone.
    who = repeat(rng, n, 2, 6, .25 + .7 * smooth(1750, 1350, v['y'])); out_ = big[who] * rng.uniform(1.1, 1.7, len(who)) + rng.exponential(.9, len(who)); a = angle(down)[who] + np.pi + rng.vonmises(0, .9, len(who))
    put('shrubs', p[who] + ray(a, out_), bushes(w, rng, v, who), rng.uniform(.65, 1.35, len(who)) * (1.12 - .07 * out_), .05, lean=.55)
    who = repeat(rng, n, 1, 2, .34 * smooth(1420, 1180, v['y']) * (1 - .5 * v['forest'])); q = p[who] + ray(angle(down)[who] + np.pi + rng.normal(0, .8, len(who)), big[who] * 1.6 + rng.uniform(.6, 2.6, len(who))); kind = neighbour(q); k = kind >= 0
    put('trees', q[k], kind[k], rng.uniform(.42, .86, int(k.sum())) * (1 - .3 * smooth(1000, 1350, v['y'][who][k])), .06, lean=.28)

    # ---- the floor of the woods
    p = scattered(rng, 11.5); p = p[w.free(p, .8, 3.6)]; v = w.site(p); gap = w.grain(p, 57.); inner = smooth(.22, .5, v['wood']) * smooth(.95, .7, v['slope'])
    k = rng.random(len(p)) < inner * (.25 + .6 * smooth(.42, .6, gap[:, 1])); p = p[k]; v = {a: b[k] for a, b in v.items()}; n = len(p); down = w.downhill(p); say('forest floor', n)
    who = np.nonzero(rng.random(n) < .30)[0]; lie = angle(down)[who] + np.pi / 2 + rng.normal(0, .55, len(who)); put('rocks', p[who], np.full(len(who), w.id['log']), rng.uniform(.55, 1.45, len(who)), .04, -lie, 3., .05)
    who = np.nonzero(rng.random(n) < .12)[0]; put('rocks', p[who] + rng.normal(0, 2.4, (len(who), 2)), np.full(len(who), w.id['stump']), rng.uniform(.6, 1.2, len(who)), .03, rank=2., lean=.3)
    who = repeat(rng, n, 1, 4, .30 + .6 * smooth(.2, .6, v['slope'])); put('rocks', p[who] + rng.normal(0, 1.7, (len(who), 2)), pick(rng, len(who), blocks + slabs[:6]), .3 + .75 * rng.random(len(who)) ** 2, .10)
    who = repeat(rng, n, 1, 4, .72); put('shrubs', p[who] + rng.normal(0, 2.1, (len(who), 2)), bushes(w, rng, v, who), rng.uniform(.4, 1., len(who)), .05, lean=.55)
    who = repeat(rng, n, 1, 3, .36); q = p[who] + rng.normal(0, 2.6, (len(who), 2)); kind = neighbour(q); k = kind >= 0; put('trees', q[k], kind[k], rng.uniform(.3, .46, int(k.sum())), .06, lean=.28)

    # ---- open karst between the outcrops: cushions of low scrub that caught a little earth among a few stones, never one alone
    p = scattered(rng, 8.5); p = p[w.free(p, .7, 1.9)]; v = w.site(p); drift = w.grain(p, 71.); k = rng.random(len(p)) < (.10 + .62 * smooth(.42, .60, drift[:, 1] * .65 + drift[:, 3] * .35)) * (1 - v['forest']) * smooth(.04, .3, v['bare'] + .3 * v['slope']) * smooth(1.15, .8, v['slope']) * smooth(1800, 1450, v['y']) * smooth(.6, .25, v['snow']) * (.22 + 1.3 * w.pocket(p, v['slope'], v['lush'])) * (1 + .9 * w.seen(p))
    p = p[k]; v = {a: b[k] for a, b in v.items()}; n = len(p); down = w.downhill(p); say('garrigue', n)
    who = repeat(rng, n, 2, 5); r = rng.exponential(.95, len(who)); put('shrubs', p[who] + ray(rng.random(len(who)) * 2 * np.pi, r), bushes(w, rng, v, who), (.46 + .78 * rng.random(len(who)) ** 1.5) * (1.15 - .1 * r), .05, lean=.55)
    who = repeat(rng, n, 1, 3, .62); put('rocks', p[who] + ray(angle(down)[who] + rng.vonmises(0, .9, len(who)), .7 + rng.exponential(.8, len(who))), pick(rng, len(who), blocks), .3 + .62 * rng.random(len(who)) ** 2, .09)

    # ---- the edge: a belt that steps down from the crowns to the grass, in tongues
    p = scattered(rng, 8.); p = p[w.free(p, .8, 3.4)]; v = w.site(p); near = w.at(ndi.gaussian_filter(w.wood, 3.), p); tongue = w.grain(p, 83.)
    edge = smooth(.05, .2, near) * smooth(.55, .32, v['wood']) * smooth(1., .7, v['slope']); k = rng.random(len(p)) < edge * smooth(.44, .60, tongue[:, 0]) * .85; p = p[k]; near = near[k]; v = {a: b[k] for a, b in v.items()}; say('edges', len(p))
    who = repeat(rng, len(p), 2, 5); r = rng.exponential(1.25, len(who)); put('shrubs', p[who] + ray(rng.random(len(who)) * 2 * np.pi, r), bushes(w, rng, v, who), (.72 + 1.1 * np.clip(near[who], 0, .6)) * rng.uniform(.75, 1.25, len(who)) / (1 + .16 * r), .05, lean=.55)

    # ---- along the roads: a few trees in a row, then a gap. They stand as near as a car that leaves the road allows, and in the afternoon their shade lies across it
    p = scattered(rng, 6.5); d, i = w.road.query(p, distance_upper_bound=24., workers=-1); i = np.minimum(i, len(w.s.mark) - 1); off = d - w.s.mark[i, 5]; k = (off > 7.9) & (off < 13.5) & (w.s.mark[i, 5] > 2.6); p, off = p[k], off[k]; p = p[w.free(p, .3, 7.5)]; v = w.site(p); row = w.grain(p, 173.)
    k = rng.random(len(p)) < .62 * smooth(.40, .49, row[:, 0] * .7 + row[:, 3] * .3) * smooth(.40, .12, v['wood']) * smooth(.62, .34, v['slope']) * smooth(1350, 1000, v['y']) * (1 - .8 * v['bare']); p = p[k]; v = {a: b[k] for a, b in v.items()}; n = len(p); say('along the roads', n)
    low, mid, high = (pick(rng, n, ids(*q)) for q in (('oak1', 'oak1', 'stonepine1', 'stonepine3', 'olive1', 'walnut'), ('oak2', 'oak2', 'oak1', 'walnut', 'ash', 'poplar'), ('oak2', 'ash', 'walnut', 'beech2', 'pine3'))); own = np.where(w.grain(p, 61.)[:, 2] > .5, low, np.roll(low, 1)); kind = np.where(v['y'] < 230, own, np.where(v['y'] < 620, mid, high))
    put('trees', p, kind, rng.uniform(.62, 1.08, n), .05, rank=2., lean=.28)
    return {k: s.all() for k, s in out.items()}


def seat(w, rng, made, cut=None, spare=0):
    """Put every piece on the drawn triangles, clear of roads, houses and trunks, and drop what would stand inside a bigger one."""
    done = {}; trunks = cKDTree(w.old['trees']['p'][:, [0, 2]]); rocks = None
    for stand in ('rocks', 'trees', 'shrubs'):
        v = made[stand]; p, kind, scale = v['p'], v['kind'], v['scale']; r = w.radius[kind] * scale; foot = {'rocks': .62, 'trees': .12, 'shrubs': .45}[stand] * r
        keep = np.isfinite(p).all(1); low = np.clip(p, w.s.origin + 8, w.s.origin + [W * STEP - 12, H * STEP - 12]); keep &= (low == p).all(1); p = low
        for name, road in (('small', 1.8), ('big', 5.6)): m = (r > .8) == (name == 'big'); m = np.nonzero(m)[0]; keep[m] &= w.free(p[m], foot[m] if stand == 'rocks' else foot[m] * 1.2, road if stand != 'trees' else 7.2)
        fields = lambda k: [a[k] for a in (p, kind, scale, r, foot, v['sink'], v['yaw'], v['rank'], v['lean'])]
        p, kind, scale, r, foot, sink, yaw, rank, lean = fields(keep)
        k = trunks.query(p, workers=-1)[0] > {'rocks': .5, 'trees': 2.1, 'shrubs': .7}[stand] + .75 * foot
        if rocks is not None: k &= rocks.query(p, workers=-1)[0] > .45 + .2 * r
        v.update(sink=sink, yaw=yaw, rank=rank, lean=lean); p, kind, scale, r, foot, sink, yaw, rank, lean = (a[k] for a in (p, kind, scale, r, foot, sink, yaw, rank, lean))
        # the bigger one of two stays
        gone = np.zeros(len(p), bool); pairs = cKDTree(p).query_pairs({'rocks': 1.15, 'trees': 2.4, 'shrubs': .8}[stand], output_type='ndarray'); a, b = pairs.T; worth = rank * 10 + r + rng.random(len(r)) * .01; loser = np.where(worth[a] < worth[b], a, b); close = np.hypot(*(p[a] - p[b]).T) < .55 * np.minimum(foot[a], foot[b]) + .4 * np.maximum(foot[a], foot[b]) + {'rocks': 0, 'trees': 1.5, 'shrubs': .15}[stand]; gone[loser[close]] = True
        p, kind, scale, r, foot, sink, yaw, lean = (a[~gone] for a in (p, kind, scale, r, foot, sink, yaw, lean))
        around = np.stack([terrain(w.s, p + np.array(q) * np.maximum(foot, .35)[:, None] * .8) for q in ((1, 0), (-1, 0), (0, 1), (0, -1))]); here = terrain(w.s, p); fall = around.max(0) - around.min(0); steep = fall / np.maximum(1.6 * np.maximum(foot, .35), .3)
        ok = (steep < {'rocks': 1.15, 'trees': 1.0, 'shrubs': 1.25}[stand]) & (here > 2.3)
        y = np.minimum(here, here * lean.clip(0, 1) + around.min(0) * (1 - lean.clip(0, 1))) if stand != 'rocks' else here * .62 + around.min(0) * .38
        y = y - sink * np.where(stand == 'rocks', np.maximum(r, .3), 1.) - (.07 * np.clip(steep, 0, 1.2) if stand != 'rocks' else 0)
        out = w.skin(p); y = y + .30 * out + {'rocks': .92, 'trees': .75, 'shrubs': .92}[stand] * w.bones(p); p = p + w.downhill(p) * (.95 * out)[:, None]
        tree = np.zeros(int(ok.sum()), PLANT); tree['p'] = np.column_stack([p[:, 0], y, p[:, 1]])[ok]
        tree['w'] = kind[ok].astype('u4') | (np.floor(yaw[ok] / (2 * np.pi) * 256).astype(np.int64) & 255).astype('u4') << 6 | np.clip(np.rint((scale[ok] - .3) / 1.7 * 255), 0, 254).astype('u4') << 14 | rng.integers(0, 1024, int(ok.sum())).astype('u4') << 22
        done[stand] = tree; say(stand, len(tree), {w.models[i]['name']: int(c) for i, c in enumerate(np.bincount(kind[ok], minlength=60)) if c})
        if stand == 'rocks': rocks = cKDTree(p[ok])
        if cut: done[stand] = tree[~usjek.inside(cut, tree['p'][:, [0, 2]].astype(float), tree['p'][:, 1])]
    # Far from every road only the big shapes are ever seen. What is left of the budget goes where somebody drives.
    room = MOST - sum(len(a) for a in w.old.values()) - len(done['trees']) - spare; small = {}
    for stand in ('rocks', 'shrubs'):
        a = done[stand]; r = w.radius[a['w'] & 63] * (.3 + 1.7 * (a['w'] >> 14 & 255) / 255.); d = w.road.query(a['p'][:, [0, 2]], distance_upper_bound=1500., workers=-1)[0]
        small[stand] = np.where(r > 1.5, 0., np.minimum(d, 1500.) * (1.25 - .5 * r)) * rng.uniform(.25, 1., len(a))
    both = np.concatenate(list(small.values())); line = np.partition(both, room)[room] if len(both) > room else np.inf
    for stand, far in small.items(): done[stand] = done[stand][far < line]
    say('kept', {k: len(a) for k, a in done.items()}, 'thinned beyond', round(float(line)), 'm'); assert sum(len(a) for a in done.values()) + sum(len(a) for a in w.old.values()) + spare <= MOST
    return done


def surroundings(w, made):
    """Two channels: rubble and broken stone, and the shade, litter and herbs under leaves. Old stands count as much as new ones."""
    lay = np.zeros((2, H, W), np.float32)
    for stand in KINDS:
        for a in (w.old[stand], made[stand]):
            kind = a['w'] & 63; r = w.radius[kind] * (.3 + 1.7 * (a['w'] >> 14 & 255) / 255.); log = np.isin(kind, [w.id['log'], w.id['stump']]); q = (a['p'][:, [0, 2]].astype(float) - w.s.origin) / STEP; i = np.floor(q).astype(int); f = q - i
            for channel, amount in ((0, np.where(log, .0, np.minimum(r, 3.2) ** 1.5 * .20) if stand == 'rocks' else None), (1, np.where(log, .5, .0) if stand == 'rocks' else np.minimum(r, 2.4) ** 2 * (.13 if stand == 'shrubs' else .05))):
                if amount is None: continue
                for u in (0, 1):
                    for t in (0, 1): np.add.at(lay[channel], (np.clip(i[:, 1] + t, 0, H - 1), np.clip(i[:, 0] + u, 0, W - 1)), (amount * (f[:, 0] if u else 1 - f[:, 0]) * (f[:, 1] if t else 1 - f[:, 1])).astype(np.float32))
    lay = np.stack([1 - np.exp(-1.5 * ndi.gaussian_filter(c, .62)) for c in lay], -1); lay[w.tame] = 0
    return np.clip(lay, 0, 1)


def packed(rng, v, yaw=None):
    a = np.zeros(len(v['p']), PLANT); a['p'] = np.column_stack([v['p'][:, 0], v['y'], v['p'][:, 1]]); yaw = rng.random(len(a)) * 2 * np.pi if yaw is None else yaw
    a['w'] = v['kind'].astype('u4') | (np.rint(yaw / (2 * np.pi) * 256).astype(np.int64) & 255).astype('u4') << 6 | np.clip(np.rint((v['scale'] - .3) / 1.7 * 255), 0, 254).astype('u4') << 14 | rng.integers(0, 1024, len(a)).astype('u4') << 22; return a


def bake(src, dst):
    w = World(src); say('survey'); cut, extra = None, {}
    if 'cliff6' in w.id:                                                                   # the pieces of litice.py are there
        g = np.random.default_rng(77); cut = usjek.walls(w, g, say); more = usjek.dress(w, g, cut, bushes); extra = {k: packed(g, v) for k, v in more.items()}; extra['walls'] = packed(g, cut, cut['yaw']); say('beside them', {k: len(v) for k, v in extra.items()})
    rng = np.random.default_rng(417); made = seat(w, rng, compose(w), cut, sum(len(a) for a in extra.values()))
    for k in ('rocks', 'shrubs'): made[k] = np.concatenate([made[k], extra.get(k, made[k][:0])])
    made['rocks'] = np.concatenate([made['rocks'], extra.get('walls', made['rocks'][:0])]); lay = surroundings(w, made); say('surroundings, mean', lay.mean((0, 1)).round(4))
    P = Pack(dst, 'sastav'); P.db['version'] = 1; P.db['walls'] = len(extra.get('walls', ())); P.texture('sastav', 'bc5-rg-unorm', W, H, [normal_chain(lay * 2 - 1)])
    for k in KINDS: P.db[k] = P.put(made[k])
    P.close(); say('done')


if __name__ == '__main__': bake(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else sys.argv[1])
