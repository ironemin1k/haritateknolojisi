"""Things worth climbing for: mountain huts, shepherds' huts, chapels, watch towers, summit crosses, rock arches, cairns, dry stone walls and waterfalls.
   py -3.12 tools/alpi/sites.py WORK TEXTURES OUT      then woods.py, which keeps the trees off them"""
import sys, json, math, time, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from store import Pack
from relief_common import *
W, TEX, OUT = sys.argv[1:4]
t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
F = np.load(W + '/final.npz'); h = F['h']; road = F['road']; R = json.load(open(W + '/routes.json')); E = {k: v for k, v in np.load(W + '/eco.npz').items() if k in ('shore', 'flow', 'canopy')}
hs = ndi.gaussian_filter(h[::2, ::2], 1.); gz, gx = np.gradient(hs, 4.); slope = np.hypot(gx, gz); rough = ndi.maximum_filter(slope, 5)
rng = np.random.default_rng(1503)
WALL, DRY, PLANK, SHINGLE, BLOCK, IRON, LOG, GLASS, PAINT, ROCK, SIGN = range(11)
METRES = [3.2, 2.1, 2.4, 3.6, 2.6, 1.5, 1.1, 1., 1., 6., 1.]


def at(a, x, z, s):
    u = np.clip((np.asarray(x, float) - X0) / s, 0, a.shape[1] - 1.001); v = np.clip((np.asarray(z, float) - Z0) / s, 0, a.shape[0] - 1.001); i, j = u.astype(int), v.astype(int); f, g = u - i, v - j
    return (a[j, i] * (1 - f) + a[j, i + 1] * f) * (1 - g) + (a[j + 1, i] * (1 - f) + a[j + 1, i + 1] * f) * g
def ground(x, z):
    x, z = np.asarray(x, float), np.asarray(z, float); u, v = (x - X0) / 2, (z - Z0) / 2; i, j = np.clip(u.astype(int), 0, 8190), np.clip(v.astype(int), 0, 4094); a, b = u - i, v - j
    lo = h[j, i] * (1 - a - b) + h[j, i + 1] * a + h[j + 1, i] * b; hi = h[j + 1, i + 1] * (a + b - 1) + h[j, i + 1] * (1 - b) + h[j + 1, i] * (1 - a)
    return np.where(a + b < 1, lo, hi)
def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


VERTEX = np.dtype([('p', '<f4', 3), ('n', 'i1', 4), ('t', '<f4', 2), ('c', 'u1', 4)])
V, I, chunks, boxes, pads, finds = [], [], [], [], [], []
total = [0, 0]


class Site:
    """Local frame: x along the front, y up, z out of the door. Turned by yaw like everything in the game."""
    def __init__(self, x, y, z, yaw=0., reach=1500.): self.o = np.array([x, y, z], float); self.c, self.s = math.cos(yaw), math.sin(yaw); self.yaw = yaw; self.v, self.i, self.n, self.reach = [], [], 0, reach
    def out(self, p): p = np.asarray(p, float); return np.stack([self.c * p[..., 0] + self.s * p[..., 2], p[..., 1], -self.s * p[..., 0] + self.c * p[..., 2]], -1)
    def add(self, p, n, t, idx, layer, tint=(1, 1, 1)):
        p, n, t = np.asarray(p, float), np.asarray(n, float), np.asarray(t, float); k = len(p); z = np.zeros(k, VERTEX); z['p'] = self.out(p) + self.o
        z['n'][:, :3] = np.round(unit(self.out(np.broadcast_to(n, p.shape))) * 127); z['t'] = t; z['c'][:, :3] = np.clip(np.round(np.broadcast_to(tint, (k, 3)) * np.array(127.5)), 0, 255); z['c'][:, 3] = layer
        self.v.append(z); self.i.append(np.asarray(idx, np.int64).ravel() + self.n); self.n += k
    def quad(self, a, b, c, d, layer, tint=(1, 1, 1), uv=None):
        """Corners in order. Texture in metres unless given."""
        q = np.array([a, b, c, d], float); n = unit(np.cross(q[1] - q[0], q[3] - q[0])); u = unit(q[1] - q[0]); v = np.cross(n, u); m = METRES[layer]
        t = np.stack([(q - q[0]) @ u, -((q - q[0]) @ v)], -1) / m + (np.array([a[0] + a[2], -a[1]]) / m if uv is None else np.array(uv)); self.add(q, n, t, [0, 1, 2, 0, 2, 3], layer, tint)
    def box(self, x, y, z, a, b, c, layer, tint=(1, 1, 1), turn=0., tilt=0., grain=False, solid=False):
        """Centre and half sizes; turn about y, tilt about z."""
        ct, st, ci, si = math.cos(turn), math.sin(turn), math.cos(tilt), math.sin(tilt); m = METRES[layer]; shift = (x * .37 + y * .61 + z * .23) % 1
        for ax in range(3):
            for sg in (-1, 1):
                e = np.eye(3); n = e[ax] * sg; u = e[(ax + 1) % 3] if ax else e[2]; u = np.array([0, 0, 1.]) if ax == 0 else np.array([1., 0, 0]); v = np.cross(n, u); hs_ = np.array([a, b, c])
                q = np.array([n * hs_ - u * hs_ - v * hs_, n * hs_ + u * hs_ - v * hs_, n * hs_ + u * hs_ + v * hs_, n * hs_ - u * hs_ + v * hs_])
                tu, tv = q @ u, q @ v
                if v[1] > .5: tv = -tv
                if grain and abs(v @ np.eye(3)[int(np.argmax(hs_))]) > .5: tu, tv = tv, tu
                rot = lambda w: np.stack([ct * (ci * w[..., 0] - si * w[..., 1]) + st * w[..., 2], si * w[..., 0] + ci * w[..., 1], -st * (ci * w[..., 0] - si * w[..., 1]) + ct * w[..., 2]], -1)
                self.add(rot(q) + (x, y, z), rot(n), np.stack([tu, tv], -1) / m + shift, [0, 1, 2, 0, 2, 3], layer, tint)
        if solid: self.solid(x, y, z, a, b, c, turn)
    def solid(self, x, y, z, a, b, c, turn=0.):
        p = self.out([x, y, z]) + self.o; boxes.append([*p.tolist(), a, b, c, self.yaw + turn])
    def tube(self, pts, rad, layer, sides=10, tint=(1, 1, 1), cap=True):
        pts = np.asarray(pts, float); rad = np.broadcast_to(rad, len(pts)); tan = unit(np.gradient(pts, axis=0)); ref = np.array([.31, .11, .94]); a = np.linspace(0, 2 * np.pi, sides + 1); P, N, T = [], [], []; m = METRES[layer]
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        for k in range(len(pts)):
            s = unit(np.cross(tan[k], ref)); b = np.cross(s, tan[k]); d = np.cos(a)[:, None] * s + np.sin(a)[:, None] * b; P.append(pts[k] + d * rad[k]); N.append(d); T.append(np.stack([a / (2 * np.pi) * max(1, round(2 * np.pi * rad[0] / m)), np.full(sides + 1, along[k] / m)], -1))
        idx = [[q, q + sides + 1, q + 1, q + 1, q + sides + 1, q + sides + 2] for k in range(len(pts) - 1) for q in range(k * (sides + 1), k * (sides + 1) + sides)]
        self.add(np.concatenate(P), np.concatenate(N), np.concatenate(T), idx, layer, tint)
        if cap:
            for k, sg in ((0, -1), (-1, 1)):
                c = pts[k]; ring = P[k]; self.add(np.vstack([c[None], ring]), tan[k] * sg, np.vstack([[.5, .5], np.stack([np.cos(a), np.sin(a)], -1) * .5 * rad[k] / m + .5]), [[0, q + 1, q + 2][::sg] for q in range(sides)], layer, tint)
    def stone(self, c, size, layer=DRY, tint=(1, 1, 1), seed=0):
        """A rough block from a pinched, bevelled sphere."""
        g = np.random.default_rng(seed); A, B = (9, 6) if max(size) > .42 else (7, 4); u, v = np.meshgrid(np.linspace(0, 2 * np.pi, A), np.linspace(-np.pi / 2, np.pi / 2, B)); d = np.stack([np.cos(v) * np.cos(u), np.sin(v), np.cos(v) * np.sin(u)], -1)
        cube = d / np.maximum(np.abs(d).max(-1, keepdims=True), 1e-6); r = .55 * cube + .5 * d; k = g.normal(0, .07, (B, A, 1)); k[:, -1] = k[:, 0]; k[0] = k[0, 0]; k[-1] = k[-1, 0]; r = r * (1 + k) * size
        a = g.uniform(0, 6.28); r = np.stack([r[..., 0] * math.cos(a) + r[..., 2] * math.sin(a), r[..., 1] + r[..., 0] * g.normal(0, .08), -r[..., 0] * math.sin(a) + r[..., 2] * math.cos(a)], -1); idx = [[q, q + A, q + 1, q + 1, q + A, q + A + 1] for j in range(B - 1) for q in range(j * A, j * A + A - 1)]
        self.add((r + c).reshape(-1, 3), unit(r).reshape(-1, 3), np.stack([u * size[0], -v * size[1]], -1).reshape(-1, 2) / METRES[layer] + g.random(2), idx, layer, np.array(tint) * g.uniform(.75, 1.15))
    def close(self):
        if not self.n: return
        v = np.concatenate(self.v); i = np.concatenate(self.i); lo, hi = v['p'].min(0), v['p'].max(0); V.append(v); I.append((i + total[0]).astype(np.uint32)); c = (lo + hi) / 2
        chunks.append(dict(first=total[1], count=len(i), centre=c.tolist(), radius=float(np.linalg.norm(hi - lo) / 2), reach=self.reach)); total[0] += len(v); total[1] += len(i)


RED, GREEN, WHITE = (.62, .05, .04), (.05, .20, .10), (1.5, 1.5, 1.46)
LABELS, TIMES = [], []                                 # what the red boards say: goals four to a row, below them the walking times ten to a row
def cell(text, time=False):
    """Texture corner and size of a goal or a time on the sheet. Bottom strip: the flag."""
    if text == 'flag': return 0., 784 / 1024, 360 / 1024, 240 / 1024
    bag, w, row, most = (TIMES, 102, 13, 40) if time else (LABELS, 256, 0, 52)
    if text not in bag: bag.append(text)
    k = bag.index(text); assert k < most, 'too many boards'; q = 1024 // w; return (k % q) * w / 1024, (row + k // q) * 46 / 1024, w / 1024, 46 / 1024
def board(s, text, x, y, z, a, w=.80, t=.072):
    """A red board of tin with white letters, read from both sides; one with a time ends in an arrow. From x, z it points along a."""
    goal, _, far = text.partition('|'); c, q = math.cos(a), math.sin(a); parts = [(goal, False, np.array([0, w, w, 0]), np.array([-t, -t, t, t]))]
    if far: parts.append((far, True, w + np.array([0, .20, .32, .20, 0]), np.array([-t, -t, 0, t, t])))
    for sg in (1, -1):
        for words, time, f, h_ in parts:
            u0, v0, du, dv = cell(words, time); g = (f - f.min()) / np.ptp(f); p = np.stack([x + f * c + sg * .006 * q, y + h_, z - f * q + sg * .006 * c], -1); uv = np.stack([u0 + du * (g if sg > 0 else np.clip(.70 - g, .02, .98) if time else 1 - g), v0 + dv * (.5 - h_ / t * .47)], -1); i = [[0, k, k + 1] for k in range(1, len(f) - 1)]; s.add(p, (sg * q, 0, sg * c), uv, i if sg > 0 else [t_[::-1] for t_ in i], SIGN)
def markacija(s, x, y, z, r, side=1):
    """Markacija: the hikers' mark, a red ring round a white dot, facing z."""
    a = np.linspace(0, 2 * np.pi, 13); C = np.stack([np.cos(a), np.sin(a), np.zeros(13)], -1)
    for r0, r1, col in ((0., .52, (1.45, 1.42, 1.36)), (.52, 1., (.95, .05, .04))):
        P = np.concatenate([C * r * r0, C * r * r1]) + (x, y, z); s.add(P, (0, 0, side), np.zeros((26, 2)), [[k, k + 13, k + 14, k, k + 14, k + 1][::side] for k in range(12)], PAINT, col)
def window(s, x, y, z, w=.46, t=.62, shutter=RED, lit=True, side=0):
    """In a wall facing +z, or +-x for a side."""
    def B(dx, dy, dz, a, b, c, *k, **q):
        if side == 0: s.box(x + dx, y + dy, z + dz, a, b, c, *k, **q)
        else: s.box(x + dz * side, y + dy, z - dx * side, c, b, a, *k, **q)
    B(0, 0, .0, w, t, .03, GLASS, (1, 1, 1) if lit else (.4, .4, .4))
    for dx in (-w - .09, w + .09): B(dx, 0, .02, .10, t + .14, .07, BLOCK, (1.12, 1.1, 1.06))
    for dy in (-t - .09, t + .09): B(0, dy, .02, w + .19, .10, .08, BLOCK, (1.12, 1.1, 1.06))
    B(0, 0, .04, .025, t, .03, PLANK, (1.7, 1.6, 1.5)); B(0, .1, .04, w, .025, .03, PLANK, (1.7, 1.6, 1.5)); B(0, -t - .2, .1, w + .24, .04, .16, BLOCK)
    if shutter:
        for dx in (-1.62 * w - .2, 1.62 * w + .2):
            B(dx, 0, .07, w * .56, t + .05, .03, PAINT, shutter)
            for q in np.linspace(-t * .8, t * .8, 7): B(dx, q, .105, w * .46, .022, .012, PAINT, np.array(shutter) * .72)


def gable(s, a, c, y, rise, over, thick=.16, layer=SHINGLE, wall=WALL, tint=(1, 1, 1), x=0., z=0.):
    """Ridge along x; walls end at height y, half sizes a and c. Tiles run down the slope."""
    k = rise / c; oc = c + over; top = y + rise; e = a + min(over, .22)
    for sg in (-1, 1):
        q = lambda px, pz, dy: (x + px * sg, top - pz * k + dy, z + pz * sg)
        s.quad(q(-e, oc, thick), q(e, oc, thick), q(e, 0, thick), q(-e, 0, thick), layer, tint)
        s.quad(q(-e, 0, 0), q(e, 0, 0), q(e, oc, 0), q(-e, oc, 0), PLANK, (.8, .75, .7))
        s.quad(q(-e, oc, 0), q(e, oc, 0), q(e, oc, thick), q(-e, oc, thick), layer, np.array(tint) * .8)
        for ex in (-1, 1):
            P = [q(ex * e, 0, thick), q(ex * e, 0, -.06), q(ex * e, oc, -.06), q(ex * e, oc, thick)]; s.quad(*(P if ex < 0 else P[::-1]), layer if layer != SHINGLE else BLOCK, (1., .98, .94))
    for ex in (-1, 1):
        t = np.array([[x + ex * a, y, z - c], [x + ex * a, y, z + c], [x + ex * a, top, z]]); m = METRES[wall]; uv = np.stack([t[:, 2], -t[:, 1]], -1) / m; s.add(t, (ex, 0, 0), uv, [[0, 2, 1], [0, 1, 2]][ex < 0], wall)
    if layer == SHINGLE: s.tube([(x - e, top + thick, z), (x + e, top + thick, z)], .11, SHINGLE, 8, np.array(tint) * .92)
    else:
        for r in np.arange(-e + .3, e, .62): s.stone((x + r, top + thick + .02, z), (.36, .07, .26), layer, tint, seed=int(abs(x + r) * 90 + z * 7 + 3000))


def storey(s, x, z, a, c, y0, y1, layer, tint=(1, 1, 1)):
    for (p, q) in (((-a, c), (a, c)), ((a, c), (a, -c)), ((a, -c), (-a, -c)), ((-a, -c), (-a, c))):
        s.quad((x + p[0], y0, z + p[1]), (x + q[0], y0, z + q[1]), (x + q[0], y1, z + q[1]), (x + p[0], y1, z + p[1]), layer, tint)


def bench(s, x, z, y, turn=0.):
    s.box(x, y + .46, z, .95, .05, .2, PLANK, turn=turn, grain=True)
    for d in (-.7, .7): s.box(x + d * math.cos(turn), y + .2, z - d * math.sin(turn), .07, .22, .17, LOG, turn=turn)
def table(s, x, z, y):
    s.box(x, y + .78, z, 1., .045, .42, PLANK, (1.2, 1.1, 1.), grain=True)
    for d in (-.7, .7): s.box(x + d, y + .38, z, .06, .38, .3, PLANK)
    bench(s, x, z + .75, y); bench(s, x, z - .75, y)
def flag(s, x, z, y, top=7.):
    s.tube([(x, y - .5, z), (x, y + top, z)], [.05, .03], PAINT, 8, (1.4, 1.4, 1.4)); s.box(x, y + top + .05, z, .06, .06, .06, IRON)
    u0, v0, du, dv = cell('flag'); n = 14; f = np.linspace(0, 1, n); Y = y + top - .15; w = .16 * f * np.sin(7 * f + x); lo, hi = Y - 1.15 - .14 * f * f, Y - .14 * f * f
    for sg in (1, -1):
        p = np.concatenate([np.stack([x + .05 + 1.8 * f, lo, z + w + .05 + sg * .004], -1), np.stack([x + .05 + 1.8 * f, hi, z + w + sg * .004], -1)]); nx = np.gradient(w) / np.gradient(1.8 * f); m = np.tile(np.stack([-nx, 0 * nx, 1 + 0 * nx], -1) * sg, (2, 1)); uv = np.concatenate([np.stack([u0 + du * f, 0 * f + v0 + dv], -1), np.stack([u0 + du * f, 0 * f + v0], -1)])
        s.add(p, m, uv, [[k, k + 1, k + n + 1, k, k + n + 1, k + n][::sg] for k in range(n - 1)], SIGN)
def woodpile(s, x, z, y, n=9, rows=5):
    for r in range(rows):
        for k in range(n - (r % 2)): s.tube([(x + (k + .5 * (r % 2)) * .235, y + .12 + r * .2, z - .32 + .05 * math.sin(k * 7 + r)), (x + (k + .5 * (r % 2)) * .235, y + .12 + r * .2, z + .32 + .05 * math.sin(k * 5 + r))], .115, LOG, 7, (1.25, 1.1, .95))
def drywall(s, pts, y, height=.85, thick=.34):
    """A dry stone parapet along local points, following the ground beneath."""
    pts = np.asarray(pts, float)
    for p, q in zip(pts, pts[1:]):
        L = np.hypot(*(q - p)); m = (p + q) / 2; s.box(m[0], y + height / 2 - 1.2, m[1], L / 2 + thick * .5, height / 2 + 1.2, thick / 2, DRY, turn=-math.atan2(q[1] - p[1], q[0] - p[0]), solid=True)
        for k in range(int(L / .55) + 1): f = (k + .5) / (int(L / .55) + 1); c = p + (q - p) * f; s.stone((c[0], y + height + .05, c[1]), (.3, .1, .24), DRY, seed=int(c[0] * 97 + c[1] * 31 + 5000))


def lathe(s, prof, layer, sides=16, tint=(1, 1, 1), wob=0., seed=0, x=0., z=0.):
    """Rings of masonry about the axis, each course with its own edge."""
    g = np.random.default_rng(seed); a = np.linspace(0, 2 * np.pi, sides + 1); k_ = 1 + g.normal(0, wob, sides + 1); k_[-1] = k_[0]; m = METRES[layer]; C, S_ = np.cos(a), np.sin(a)
    for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
        L = math.hypot(r1 - r0, y1 - y0); nr, ny = (y1 - y0) / L, -(r1 - r0) / L; w = 1 + g.normal(0, wob * .6, sides + 1); w[-1] = w[0]; rr = max(r0, r1)
        P = np.concatenate([np.stack([x + C * r * k_, np.full(sides + 1, y) + (w - 1) * .8, z + S_ * r * k_], -1) for r, y in ((r0, y0), (r1, y1))]); N_ = np.tile(np.stack([C * nr, np.full(sides + 1, ny), S_ * nr], -1), (2, 1))
        run = y0 if abs(y1 - y0) > abs(r1 - r0) else y0 + r0; uv = np.concatenate([np.stack([a * rr / m, np.full(sides + 1, -v / m)], -1) for v in (run, run + L)])
        s.add(P, N_, uv, [[q, q + sides + 1, q + 1, q + 1, q + sides + 1, q + sides + 2] for q in range(sides)], layer, tint)


STONE = (1., .99, .965)
def refuge(s, deep, name=''):
    """Planinarski dom: two storeys of white stone under red tiles, green shutters, a terrace with tables, a cistern and the flag."""
    a, c = 7.2, 4.5
    storey(s, 0, 0, a, c, -deep, 5.5, WALL, STONE); gable(s, a, c, 5.5, 2.35, .42); s.solid(0, 1.5, 0, a, 4.2, c)
    for x in (-a, a):
        for z in (-c, c):                                                                # dressed corners
            for q in range(14): s.box(x, .2 + q * .4, z, .30 if q % 2 else .19, .2, .19 if q % 2 else .30, BLOCK, (1.1, 1.08, 1.03))
    for x in (-5.2, -2.7, 2.7, 5.2): window(s, x, 1.65, c, .44, .6, GREEN)
    for x in (-5.2, -2.7, 0., 2.7, 5.2): window(s, x, 4.35, c, .42, .56, GREEN)
    for x in (-5, -1.6, 1.6, 5): window_back(s, x, 1.65, -c); window_back(s, x, 4.35, -c)
    for z in (-2.2, 0., 2.2): window(s, -a, 4.35, z, .4, .54, GREEN, side=-1)
    for z in (-2., 2.): window(s, -a, 1.65, z, .4, .54, GREEN, side=-1); window(s, a, 4.35, z, .4, .54, GREEN, side=1)
    for sd in (-1, 1): window(s, sd * a, 6.55, 0, .28, .34, None, side=sd)
    s.box(0, 1.1, c + .03, .58, 1.1, .06, PLANK, (.42, .62, .42)); s.box(0, 1.15, c + .06, .02, 1.05, .05, PLANK, (.3, .5, .3))
    for x in (-.72, .72): s.box(x, 1.15, c + .04, .13, 1.15, .1, BLOCK, (1.15, 1.13, 1.08))
    s.box(0, 2.42, c + .05, .95, .16, .14, BLOCK, (1.15, 1.13, 1.08)); s.box(0, -.12, c + .9, 1.1, .12, .8, BLOCK)
    board(s, name.replace(' dom ', ' dom\n'), -1.1, 2.94, c + .09, 0., 2.2, .20)
    # kitchen wing under one slope
    b, d = 2.1, 3.1; x = a + b; storey(s, x, -.9, b, d, -deep, 2.35, WALL, STONE); s.solid(x, .9, -.9, b, 1.9, d)
    P = [(a, 3.35, d - .7), (a, 3.35, -d - 1.1), (a + 2 * b + .4, 2.28, -d - 1.1), (a + 2 * b + .4, 2.28, d - .7)]; q = np.array(P, float); s.add(q, (.25, .97, 0), np.stack([q[:, 2], q[:, 0]], -1) / METRES[SHINGLE], [0, 2, 1, 0, 3, 2], SHINGLE); s.quad(P[3], P[2], tuple(np.array(P[2]) - (0, .16, 0)), tuple(np.array(P[3]) - (0, .16, 0)), SHINGLE, (.8, .8, .8))
    for z, sg in ((d - .9, 1), (-d - .9, -1)): t = np.array([[a, 2.35, z], [a + 2 * b, 2.35, z], [a, 3.32, z]]); s.add(t, (0, 0, sg), np.stack([t[:, 0], -t[:, 1]], -1) / 3.2, [0, 1, 2] if sg > 0 else [0, 2, 1], WALL, STONE)
    window(s, x, 1.45, d - .9, .4, .5, GREEN); window(s, a + 2 * b, 1.45, -1., .4, .5, GREEN, side=1)
    for x, z, y in ((3.6, -1.2, 7.9), (-5.2, .9, 7.9)):                                  # chimneys with a little tiled roof
        s.box(x, y - .3, z, .38, 1.15, .38, WALL, STONE); s.box(x, y + .9, z, .5, .05, .5, BLOCK); s.box(x, y + 1.32, z, .46, .05, .46, SHINGLE, (.95, .9, .9))
        for dx in (-.3, .3): s.box(x + dx, y + 1.1, z, .07, .18, .36, BLOCK)
    # terrace
    z0, z1 = c, c + 6.; s.box(0, -deep / 2 - .02, (z0 + z1) / 2, a + 1.6, deep / 2, (z1 - z0) / 2, DRY, STONE); s.solid(0, -1., (z0 + z1) / 2, a + 1.6, 1., 3.)
    s.quad((-a - 1.6, 0, z1), (a + 1.6, 0, z1), (a + 1.6, 0, z0), (-a - 1.6, 0, z0), BLOCK, (.98, .97, .94))
    drywall(s, [(-a - 1.5, z0 + .4), (-a - 1.5, z1 - .1), (-1.6, z1 - .1)], 0.); drywall(s, [(1.6, z1 - .1), (a + 1.5, z1 - .1), (a + 1.5, z0 + .4)], 0.)
    for x in (-5.6, -3., 3., 5.6): table(s, x, c + 3.6, 0.)
    flag(s, -a - .9, z1 - .8, 0.)
    for r in range(5):
        for k in range(12): s.tube([(-a - .1 - .04 * math.sin(k + r), .12 + r * .21, -3.4 + k * .24), (-a - .8 - .05 * math.sin(k * 3 + r), .12 + r * .21, -3.4 + k * .24)], .115, LOG, 6, (1.3, 1.15, 1.))
    # cistern: a stone ring with an iron lid
    X = a - .4; lathe(s, [(.78, -.5), (.78, .1), (.62, .12), (.62, .82), (.74, .84), (.74, .98), (.50, 1.)], BLOCK, 14, (1.1, 1.08, 1.03), x=X, z=c + 1.4); s.box(X, 1., c + 1.4, .46, .03, .46, IRON, (.6, .6, .62)); s.solid(X, .4, c + 1.4, .6, .6, .6)


def window_back(s, x, y, z):
    s.box(x, y, z, .42, .56, .03, GLASS)
    for dx in (-.51, .51): s.box(x + dx, y, z - .02, .10, .7, .07, BLOCK, (1.12, 1.1, 1.06))
    for dy in (-.65, .65): s.box(x, y + dy, z - .02, .61, .10, .08, BLOCK, (1.12, 1.1, 1.06))
    for dx in (-.88, .88): s.box(x + dx, y, z - .07, .26, .6, .03, PAINT, GREEN)


def barn(s, deep, a=3.6, c=2.8, stone=True):
    """Pastirski stan: a shepherd's hut of rough stone, one door, a hole for a window, slabs or old tiles on the roof."""
    a, c = a * .92, c * .86; storey(s, 0, 0, a, c, -deep, 2.15, DRY, STONE)
    if stone: gable(s, a, c, 2.15, 1.5, .24, .13, WALL, DRY, (.70, .71, .72))
    else: gable(s, a, c, 2.15, 1.25, .26, .13, SHINGLE, DRY, (.92, .9, .9))
    s.box(-.7, .92, c + .02, .44, .92, .05, PLANK, (.75, .7, .66)); s.box(-.7, 1.98, c + .05, .78, .13, .12, BLOCK, STONE)
    for x in (-1.24, -.16): s.box(x, .9, c + .04, .11, .95, .09, BLOCK, STONE)
    s.box(1.5, 1.35, c + .02, .22, .24, .04, GLASS, (.35, .35, .35)); s.box(1.5, 1.68, c + .05, .42, .09, .09, BLOCK, STONE); s.box(1.5, 1.04, c + .05, .36, .07, .11, BLOCK, STONE)
    s.solid(0, 1.2, 0, a, 2.2, c); s.box(a * .45, .42, c + .5, .85, .07, .22, BLOCK, STONE); s.box(a * .45 - .6, .15, c + .5, .14, .28, .18, DRY); s.box(a * .45 + .6, .15, c + .5, .14, .28, .18, DRY)


def bunja(s, deep, seed):
    """A round field hut of dry stone, its false vault closed ring by ring."""
    g = np.random.default_rng(seed); R = g.uniform(2.1, 2.5); H = g.uniform(1.6, 1.95); prof = [(R * 1.06, -deep), (R, H), (R + .16, H + .02), (R + .14, H + .15)]; n = 6
    for k in range(n): r0, r1 = (R + .1) * math.cos(k / n * 1.35), (R + .1) * math.cos((k + .55) / n * 1.35); y = H + .15 + (R * .78) * math.sin(k / n * 1.45); y1 = H + .15 + (R * .78) * math.sin((k + 1) / n * 1.45); prof += [(r1, y + .02), ((R + .1) * math.cos((k + 1) / n * 1.35) + .05, y1)]
    lathe(s, prof + [(.0, prof[-1][1] + .06)], DRY, 18, STONE, .018, seed); s.stone((0, prof[-1][1] + .1, 0), (.42, .12, .36), DRY, STONE, seed)
    z = R * 1.05; s.box(0, .60, z, .40, .68, .06, PAINT, (.03, .03, .03)); s.box(0, 1.42, z, .78, .14, .20, BLOCK, STONE)
    for x in (-.52, .52): s.box(x, .40, z - .02, .15, .90, .2, BLOCK, STONE)
    s.solid(0, 1.1, 0, R * .86, 1.8, R * .86); s.solid(0, 1.1, 0, R * .86, 1.8, R * .86, .785)


def chapel(s, deep):
    a, c = 4.2, 2.6                                    # nave along x, door at +x: turned so the door looks out of +z by the caller
    storey(s, 0, 0, a, c, -deep, .4, WALL, STONE); storey(s, 0, 0, a - .04, c - .04, .4, 3.5, BLOCK, STONE); gable(s, a, c, 3.5, 1.75, .2, .14, WALL, BLOCK, (.74, .75, .75)); s.solid(0, 1.9, 0, a, 3.2, c)
    s.box(a + .03, 1.4, 0, .06, 1.05, .56, PLANK, (.62, .55, .5)); s.box(a + .05, 2.58, 0, .12, .16, .86, BLOCK, (1.15, 1.13, 1.08)); s.box(a + .05, 1.35, .70, .12, 1.25, .14, BLOCK, (1.15, 1.13, 1.08)); s.box(a + .05, 1.35, -.70, .12, 1.25, .14, BLOCK, (1.15, 1.13, 1.08)); s.box(a + .55, .1, 0, .7, .22, 1.3, BLOCK)
    # a small rose window
    for r, dx, col in ((.40, .045, (1.15, 1.13, 1.08)), (.27, .06, (1, 1, 1))): q = np.linspace(0, 2 * np.pi, 15); s.add(np.vstack([[(a + dx, 3.62, 0)], np.stack([np.full(15, a + dx), 3.62 + r * np.cos(q), r * np.sin(q)], -1)]), (1, 0, 0), np.vstack([[(.5, .5)], np.stack([np.sin(q), np.cos(q)], -1) * .2 + .5]), [[0, k + 1, k + 2] for k in range(14)], BLOCK if r > .3 else GLASS, col)
    for z in (-1, 1):
        for x in (-2.2, .4): s.box(x, 2.3, z * (c - .02), .17, .5, .04, GLASS); s.box(x, 2.9, z * (c + .0), .34, .1, .08, BLOCK, STONE); s.box(x, 1.7, z * (c + .02), .34, .06, .1, BLOCK, STONE)
    # preslica: the open bell gable over the door
    for z in (-.62, .62): s.box(a - .26, 5.75, z, .24, .85, .2, BLOCK, (1.12, 1.1, 1.05))
    s.box(a - .26, 4.85, 0, .26, .24, .86, BLOCK, (1.12, 1.1, 1.05)); q = np.linspace(0, np.pi, 7)
    for t0_, t1_ in zip(q, q[1:]): m = (t0_ + t1_) / 2; s.box(a - .26, 6.5 + .60 * math.sin(m), .60 * math.cos(m), .24, .19, .17, BLOCK, (1.12, 1.1, 1.05))
    s.box(a - .26, 7.28, 0, .27, .12, .34, BLOCK, (1.12, 1.1, 1.05)); s.tube([(a - .26, 6.62, 0), (a - .26, 6.5, 0), (a - .26, 6.3, 0), (a - .26, 6.05, 0), (a - .26, 5.96, 0)], [.05, .15, .19, .25, .31], IRON, 12, (.9, .75, .4)); s.box(a - .26, 6.7, 0, .04, .04, .48, LOG)
    s.box(a - .26, 7.8, 0, .06, .42, .06, BLOCK, (1.15, 1.13, 1.08)); s.box(a - .26, 7.9, 0, .06, .06, .24, BLOCK, (1.15, 1.13, 1.08)); s.box(0, .42, c + .5, .95, .08, .24, BLOCK, STONE); s.box(-.7, .15, c + .5, .14, .28, .2, DRY); s.box(.7, .15, c + .5, .14, .28, .2, DRY)


def tower(s, deep, seed):
    """A lookout from the Venetian border, half fallen."""
    g = np.random.default_rng(seed); a, t = 3.4, .95; n = 7; w = 2 * a / n
    for sd in range(4):
        for k in range(n):
            u = -a + w * (k + .5); base = 13.5 if sd in (0, 1) else 9.; top = base - 5.5 * (abs(k - n * (.2 if sd % 2 else .8)) / n) * (sd > 0) + g.uniform(-.7, .7)
            door = sd == 0 and k == n // 2; lo = 2.3 if door else -deep
            slit = (not door) and k == n // 2
            for y0, y1 in (((lo, 5.), (6.1, top)) if slit else ((lo, top),)):
                if y1 <= y0: continue
                p = {0: (u, a - t / 2), 1: (a - t / 2, u), 2: (u, -a + t / 2), 3: (-a + t / 2, u)}[sd]; hw = (w / 2 + .001, t / 2) if sd % 2 == 0 else (t / 2, w / 2 + .001)
                s.box(p[0], (y0 + y1) / 2, p[1], hw[0], (y1 - y0) / 2, hw[1], WALL, STONE); 
            p = {0: (u, a - t / 2), 1: (a - t / 2, u), 2: (u, -a + t / 2), 3: (-a + t / 2, u)}[sd]
            for q in range(2): s.stone((p[0] + g.uniform(-.2, .2), top + .08, p[1] + g.uniform(-.2, .2)), (g.uniform(.3, .5), .2, .35), WALL, seed=seed * 100 + sd * 20 + k * 2 + q)
    s.solid(0, 5., 0, a, 8., a); s.box(0, 2.4, a - t / 2, w * .8, .16, t / 2 + .1, WALL, (.8, .8, .8)); s.box(0, 6.4, 0, a - t, .1, .1, LOG); s.box(0, 6.4, -1.4, a - t, .1, .1, LOG)
    for k in range(38): r = a + .6 + abs(g.normal(0, 1.8)); q = g.uniform(0, 6.28); x, z = r * math.cos(q), r * math.sin(q); p = s.out([x, 0, z]) + s.o; s.stone((x, float(ground(p[0], p[2])) - s.o[1] + .05, z), g.uniform(.18, .55, 3) * (1, .6, .8), WALL, seed=seed * 1000 + k)


def bivouac(s, deep, name=''):
    """Sklonište: four walls of ridge stone under a red tin roof that shows for miles."""
    a, c = 2.5, 1.9; storey(s, 0, 0, a, c, -deep, 2.1, DRY, STONE); gable(s, a, c, 2.1, 1.05, .28, .07, PAINT, DRY, (.95, .06, .04)); s.solid(0, 1.1, 0, a, 1.9, c)
    for x in np.linspace(-a, a, 9):
        for sg in (-1, 1): s.quad(*[(x + d, 3.15 - pz * .5526 + .09, pz * sg) for d, pz in ((-.02, 2.16), (.02, 2.16), (.02, 0), (-.02, 0))][::sg], PAINT, (.7, .05, .03))
    s.box(a + .03, 1.0, 0, .05, .95, .42, PLANK, (1.1, .9, .7)); s.box(a + .05, 2.05, 0, .1, .1, .62, BLOCK, STONE); s.box(-.2, 1.3, c, .34, .28, .04, GLASS); s.box(-.2, 1.68, c + .03, .48, .08, .08, BLOCK, STONE); s.box(-.2, .96, c + .03, .44, .06, .1, BLOCK, STONE)
    markacija(s, 1.5, 1.45, c + .02, .24); board(s, name.replace('ište ', 'ište\n'), a + .07, 2.34, .55, math.pi / 2, 1.1, .1); s.tube([(-a - .7, -.6, c), (-a - .7, 4.2, c)], .035, IRON, 6)


def cairn(s, r=1.2, height=1.5, seed=0, y=0., mark=False):
    g = np.random.default_rng(seed); k = 0; top = 0.
    while top < height:
        f = top / height; ring = r * (1 - .72 * f); m = max(1, int(2 * math.pi * ring / .46))
        for q in range(m): a = 2 * math.pi * (q + .5 * (k % 2)) / m + g.normal(0, .08); s.stone((math.cos(a) * ring * .85, y + top, math.sin(a) * ring * .85), g.uniform(.2, .34) * np.array([1.25, .62, .95]), DRY, STONE, seed=seed * 311 + k * 17 + q)
        if ring > .6: s.box(0, y + top, 0, ring * .6, .2, ring * .6, DRY)
        top += .21; k += 1
    s.solid(0, y + height * .4, 0, r * .8, height * .55, r * .8)
    if mark:
        for sg in (1, -1): s.stone((0, y + .40, sg * (r * .85 + .34)), (.40, .42, .13), BLOCK, (1.05, 1.03, 1.), seed=5); markacija(s, 0, y + .44, sg * (r * .85 + .49), .15, sg)
def cross(s, kind, seed):
    cairn(s, 1.7, 1.5, seed); lathe(s, [(2.3, -2.6), (1.75, .15), (1.2, .5)], DRY, 14, STONE, .05, seed)
    if kind == 0:                                      # iron lattice
        H = 7.2
        for dx, dz in ((-.16, -.16), (.16, -.16), (.16, .16), (-.16, .16)): s.box(dx, 1. + H / 2, dz, .035, H / 2, .035, IRON, (.5, .48, .46)); s.box(0, 6.1, dz, 1.9, .035, .035, IRON, (.5, .48, .46)); s.box(0, 6.1 + dx * 2 * .5, dz, 1.9, .03, .03, IRON, (.5, .48, .46))
        for y in np.arange(1.6, 8., .5):
            for dz in (-.16, .16): s.box(0, y, dz, .21, .018, .018, IRON, (.55, .52, .5), tilt=.75); s.box(dz, y, 0, .018, .018, .19, IRON, (.55, .52, .5))
        for x in np.arange(-1.7, 1.8, .42):
            for dz in (-.16, .16): s.box(x, 6.1, dz, .2, .018, .018, IRON, (.55, .52, .5), tilt=.75)
        for a in (.5, 2.6, 4.7): e = s.out([math.cos(a) * 5, 0, math.sin(a) * 5]) + s.o; s.tube([(0, 5.6, 0), (math.cos(a) * 5, float(ground(e[0], e[2])) - s.o[1] - .1, math.sin(a) * 5)], .012, IRON, 4, (.4, .4, .4))
    else:                                              # white stone on three steps
        for q, (w, y) in enumerate(((.62, 1.55), (.46, 1.85), (.32, 2.15))): s.box(0, y, 0, w, .16, w, BLOCK, (1.15, 1.13, 1.08))
        s.box(0, 3.7, 0, .17, 1.45, .15, BLOCK, (1.18, 1.16, 1.12)); s.box(0, 4.35, 0, .86, .16, .15, BLOCK, (1.18, 1.16, 1.12))
        for x, y in ((-.86, 4.35), (.86, 4.35), (0, 5.15)): s.box(x, y, 0, .22 if y < 5 else .24, .24 if y < 5 else .1, .19, BLOCK, (1.18, 1.16, 1.12))
    s.box(.9, 1.25, 1.2, .2, .16, .14, IRON, (.45, .45, .48))
def signpost(s, seed, arms):
    """Grey pole in a heap of stones, red boards one above the other."""
    cairn(s, .5, .55, seed); s.tube([(0, 0, 0), (0, 2.75, 0)], .032, PAINT, 8, (.72, .74, .78))
    for k, (a, text) in enumerate(arms): board(s, text, .045 * math.cos(a), 2.6 - k * .185, -.045 * math.sin(a), a + .06 * math.sin(seed * 3.1 + k * 2.3))
    for y, col in ((1.42, (.95, .05, .04)), (1.32, (1.4, 1.4, 1.36)), (1.22, (.95, .05, .04))): s.box(0, y, 0, .037, .05, .037, PAINT, col)


def arch(s, span, height, thick, seed, base):
    """A bridge of living rock, carved out of a field. base: ground under either foot, relative to the site."""
    from skimage.measure import marching_cubes
    height = max(height, float(max(base)) * .8 + float(min(base)) * .2 + 4.5)              # always crowns above its feet
    g = np.random.default_rng(seed); n = 160; t = np.linspace(0, 1, n); a = np.pi * (t * 1.2 - .1); lean = g.uniform(-.16, .16)
    x = -np.cos(a) * span * (1 + .1 * np.sin(a)); lift = np.where(t < .5, base[0], base[1]) * (1 - np.sin(np.clip(a, 0, np.pi))); y = np.sin(a) * height * (1 + lean * np.cos(a)) + lift
    c = np.stack([x, y, .55 * thick * np.sin(2.6 * t + seed)], -1); R0 = thick * (1.02 + 1.25 * np.abs(2 * t - 1) ** 1.8)
    q = .55; lo = np.array([-span * 1.35 - 2 * thick, y.min() - 3 * thick, -3.6 * thick]); hi = np.array([span * 1.35 + 2 * thick, y.max() + 2.6 * thick, 3.6 * thick]); dims = np.ceil((hi - lo) / q).astype(int)
    grid = np.stack(np.meshgrid(*[lo[i] + q * np.arange(dims[i]) for i in range(3)], indexing='ij'), -1).astype(np.float32); w = np.array([1, 1, .84]); d, k = cKDTree(c * w).query((grid * w).reshape(-1, 3), workers=8)
    def wave(size, squash=1.):
        m = np.maximum(4, np.ceil(dims * q / size * [1, squash, 1]).astype(int) + 3); return ndi.zoom(g.normal(size=m), dims / m, order=3)[:dims[0], :dims[1], :dims[2]]
    yy = grid[..., 1] + .05 * grid[..., 0] + .6 * wave(14.); f = yy / 2.1; f = f - np.floor(f); bed = np.where(f < .22, f / .22, 1.) - .5
    field = R0[k].reshape(dims) - d.reshape(dims) + .13 * thick * wave(8.) + .42 * wave(3.4, 1.6) + .16 * wave(1.5, 1.8) + .34 * bed
    lab, m = ndi.label(field > 0); field = np.where((lab == np.argmax(np.bincount(lab.ravel())[1:]) + 1) | (field <= 0), field, -.2)      # no loose crumbs in the air
    V, tri, N, _ = marching_cubes(np.pad(field, 1, constant_values=-9.).astype(np.float32), 0.); V = (V - 1) * q + lo; N = -unit(N)
    fn = np.cross(V[tri[:, 1]] - V[tri[:, 0]], V[tri[:, 2]] - V[tri[:, 0]])
    if (fn * N[tri[:, 0]]).sum() < 0: N = -N
    centre = c[cKDTree(c).query(V)[1]]
    if (N * (V - centre)).sum() < 0: N = -N; tri = tri[:, ::-1]
    s.add(V, N, np.zeros((len(V), 2)), tri, ROCK)
    for k in range(2, n - 2, 6):
        if c[k, 1] - np.interp(c[k, 0], [-span, span], base) < 5.5 + R0[k] and abs(c[k, 0]) > span * .5: s.solid(c[k, 0], c[k, 1], c[k, 2], R0[k] * .85, R0[k] * .85, R0[k] * .95)


# ---------------------------------------------------------------- where
T = {t['name']: np.array(t['points']) for t in R['tracks']}; allp = np.concatenate([t[:, [0, 2]] for t in T.values()]); tree = cKDTree(allp); owner = np.concatenate([[k] * len(t) for k, t in enumerate(T.values())])
L = {l['name']: l for l in R['lakes']}
taken = []
def flat(x, z, r, size, near=(12, 60), low=0.):
    """The flattest free place around a wish."""
    best = None; q = np.linspace(-size, size, 5); ox, oz = np.meshgrid(q, q)
    for a in np.linspace(0, 2 * np.pi, 48, endpoint=False):
        for d in np.arange(0, r, 7.):
            X, Z = x + d * math.cos(a), z + d * math.sin(a)
            if RECT[0] - 20 < X < RECT[1] + 20 and Z > RECT[2] - 20: continue
            e = tree.query((X, Z))[0]
            if not near[0] < e < near[1] or at(road, X, Z, 2.) < near[0] * .5: continue
            if any(math.hypot(X - t[0], Z - t[1]) < t[2] + size for t in taken) or at(E['shore'], X, Z, 4.) > .33: continue
            y = ground(X + ox, Z + oz); k = np.ptp(y) + .008 * d + .004 * e
            if y.min() < low + 3: continue
            if best is None or k < best[0]: best = (k, X, Z, float(np.median(y)), float(y.min()), float(y.max()))
    return best
def face(x, z, to=None):
    """Yaw that turns the front (+z) to the track or a point."""
    if to is None: to = allp[tree.query((x, z))[1]]
    return math.atan2(to[0] - x, to[1] - z)
def find(name, x, z, r, note): finds.append(dict(name=name, x=round(float(x), 1), z=round(float(z), 1), r=r, note=note))
def turning(P, i):
    """Turn over the next thirty metres, positive towards side +1. Cars run wide on the other one."""
    a, b = P[i] - P[max(0, i - 4)], P[min(len(P) - 1, i + 4)] - P[i]; return (math.atan2(b[2], b[0]) - math.atan2(a[2], a[0]) + math.pi) % (2 * math.pi) - math.pi
def pad(x, z, r): taken.append((x, z, r)); pads.append([float(x), float(z), float(r * 1.6 if r > 10 else r)])

for name, x, z, look in (('Planinarski dom Gornje jezero', -520, -4985, 'Gornje jezero'), ('Planinarski dom Kule', 880, -4660, 'Jezero pod kulama'), ('Planinarski dom Duga draga', -4420, -1680, 'Dugo jezero'), ('Planinarski dom Tamno jezero', 5700, -1980, 'Tamno jezero'), ('Planinarski dom Lijepi pogled', 3440, -3790, None), ('Planinarski dom Mirno jezero', 2800, -4560, 'Mirno jezero')):
    q = flat(x, z, 320, 9.5, (16, 90)); k, x, z, y, lo, hi = q; to = (L[look]['x'], L[look]['z']) if look else None; s = Site(x, hi + .12, z, face(x, z, to), 5200.); refuge(s, max(2.2, hi - lo + 1.6), name); s.close(); pad(x, z, 19); find(name, x, z, 34, L_ := 'Dağ evi'); say(name, 'uneven', round(hi - lo, 1), 'at', round(x), round(z), round(y))
chap = lambda x, z, to: face(x, z, to) - math.pi / 2
for name, x, z in (('Sveti Rok na prijevoju', -190, -4700), ('Gospa od Ponenta', -3300, -420), ('Sveti Jure', 5500, -900)):
    q = flat(x, z, 320, 5., (12, 60)); k, x, z, y, lo, hi = q; s = Site(x, hi + .1, z, chap(x, z, None), 3600.); chapel(s, max(1.6, hi - lo + 1.2)); s.close(); pad(x, z, 11); find(name, x, z, 24, 'Şapel'); say(name, round(hi - lo, 1), round(x), round(z))
for k_, (name, x, z) in enumerate((('Levantska kula', 4500, -470), ('Granična kula', -4150, -3000), ('Kula na rtu', -3860, 330), ('Kula na sedlu', 4650, -1240))):
    q = flat(x, z, 300, 4.5, (10, 80)); k, x, z, y, lo, hi = q; s = Site(x, y, z, face(x, z), 5200.); tower(s, max(2.5, hi - lo + 2), k_ + 3); s.close(); pad(x, z, 11); find(name, x, z, 26, 'Gözcü kulesi'); say(name, round(hi - lo, 1), round(x), round(z))
tops = ('Bijeli vrh', 'Vjetreni vrh', 'Velika kula', 'Zlatni rog', 'Zalazni vrh', 'Sokolov greben', 'Zorin vrh', 'Levantska glava', 'Lijepi pogled', 'Ponentska glava', 'Visoka polica', 'Crveni zub')
for k, name in enumerate(tops):
    if name not in T: continue
    e = T[name][-1]; X, Z = np.meshgrid(np.arange(-60, 61, 4.), np.arange(-60, 61, 4.)); y = ground(e[0] + X, e[2] + Z) - .05 * np.hypot(X, Z); y[np.hypot(X, Z) < 9] = -1e9; j = np.unravel_index(np.argmax(y), y.shape); x, z = e[0] + X[j], e[2] + Z[j]
    s = Site(x, float(ground(x, z)) - .1, z, face(x, z), 3000.); cross(s, k % 2, 40 + k); s.close(); pad(x, z, 6); find(name, x, z, 42, 'Zirve'); say(name, round(x), round(z), round(float(ground(x, z))))
for name, ref in (('Sklonište Bijeli vrh', 'Bijeli vrh'), ('Sklonište Sokol', 'Sokolov greben'), ('Sklonište Crveni zub', 'Crveni zub')):
    e = T[ref][int(len(T[ref]) * .78)]; q = flat(e[0], e[2], 160, 2.6, (9, 60)); k, x, z, y, lo, hi = q; s = Site(x, hi + .25, z, face(x, z) - math.pi / 2, 3200.); bivouac(s, hi - lo + 1.2, name); s.close(); pad(x, z, 6); find(name, x, z, 22, 'Dağ sığınağı'); say(name, round(hi - lo, 1), round(x), round(z))
for k_, (x, z, n) in enumerate(((-1700, -4950, 4), (1500, -4800, 3), (-4250, -760, 4), (5820, -800, 4), (2300, -4560, 2), (-4100, -2700, 2), (5250, -3300, 3), (-300, -4300, 2), (-2500, -4600, 3), (3900, -4650, 3))):
    g = np.random.default_rng(700 + k_); c = None
    for j in range(n):
        q = flat(x, z, 260 if j == 0 else 60, 4.4, (11, 95))
        if q is None: continue
        k, X, Z, y, lo, hi = q
        if hi - lo > 5: continue
        if j == 0: x, z = X, Z
        s = Site(X, hi + .05, Z, face(X, Z) + g.normal(0, .25), 3000.); (bunja(s, max(1.4, hi - lo + 1.), 40 + k_ * 5 + j) if j % 3 == 1 else barn(s, max(1.4, hi - lo + 1.), g.uniform(3.1, 4.2), g.uniform(2.5, 3.1), g.random() < .7)); s.close(); pad(X, Z, 8)
say('huts', len(chunks))
# rock arches where the tracks run between walls
best = []
for name, P in T.items():
    for i in range(30, len(P) - 30, 4):
        x, y, z = P[i]; d = unit(P[i + 4] - P[i - 4]); side = np.array([-d[2], d[0]]); r = 17.; e = ground([x + side[0] * r, x - side[0] * r], [z + side[1] * r, z - side[1] * r]) - y; m = float(np.min(e)); best.append((-m + abs(e[0] - e[1]) * .35 + (9 if name in ('Ponentska obala', 'Levantska obala') else 0), name, i, e))
best.sort(key=lambda b: b[0]); arches = 0
for sc, name, i, e in best:
    x, y, z = T[name][i]
    if any(math.hypot(x - t[0], z - t[1]) < 900 for t in taken if t[2] == 24) or any(math.hypot(x - t[0], z - t[1]) < 45 for t in taken): continue
    d = unit(T[name][i + 4] - T[name][i - 4]); yaw = math.atan2(d[0], d[2]); s = Site(x, y, z, yaw, 6000.); p = s.out([[-17., 0, 0], [17., 0, 0]]) + s.o; b = ground(p[:, 0], p[:, 2]) - y
    arch(s, 17., 15. + arches % 3 * 2.5, 3.7 + .5 * (arches % 2), 60 + arches, b - 1.5); s.close(); pad(x, z, 24); find(('Kameni most', 'Vjetreni luk', 'Divokozji luk', 'Zorina vrata', 'Stari luk', 'Divovo oko')[arches], x, z, 20, 'Kaya kemeri'); say('arch', name, round(x), round(z), np.round(b, 1)); arches += 1
    if arches == 6: break
# signposts at the forks, cairns along the high tracks
ends = [(t[0], t[-1]) for t in T.values()]; posts = 0
GOAL = {'Srednji prijevoj': ('Zelena dolina', 'PD Gornje jezero'), 'Visoki put': ('Bijeli vrh', 'Crveni zub'), 'Duga draga': ('More', 'Visoki put'), 'Tamna draga': ('More', 'Visoki put'), 'Ponentsko sedlo': ('Zelena dolina', 'Dugo jezero'), 'Levantsko sedlo': ('Zelena dolina', 'Tamna draga'), 'Ponentska obala': ('Zelena dolina', 'Ponentski rt'), 'Levantska obala': ('Gornje Selo', 'Tamna draga'), 'Krug oko Dugog jezera': ('Dugo jezero', 'Dugo jezero'), 'Ponentski rt': ('Duga draga', 'Ponentski rt')}
def bound(name, j, way):
    """What a board says: the goal that way, and the walking time by distance and climb."""
    t = T[name]; q = t[j:] if way > 0 else t[:j + 1][::-1]; run = np.hypot(np.diff(q[:, 0]), np.diff(q[:, 2])).sum(); up = np.maximum(0, np.diff(q[:, 1])).sum(); m = (run / 4200 + up / 420) * 60; m = int(max(5, round(m / 5) * 5) if m < 45 else round(m / 15) * 15 if m < 100 else round(m / 30) * 30); goal = GOAL.get(name, ('Visoki put' if t[0, 1] > 850 else 'Duga draga' if t[0, 0] < 0 else 'Tamna draga', name))[way > 0]
    return goal + '|' + (f'{m // 60} h' + (f' {m % 60:02d}' if m % 60 else '') if m >= 60 else f'{m} min')
for a, b in ends:
    for e, w in ((a, b), (b, a)):
        q = flat(e[0], e[2], 40, .6, (4.6, 12))
        if q is None: continue
        k, x, z, y, lo, hi = q; near = [n for n, t in T.items() if np.hypot(t[:, 0] - e[0], t[:, 2] - e[2]).min() < 14]; arms = []
        for n_ in near[:4]:
            t = T[n_]; j = int(np.hypot(t[:, 0] - e[0], t[:, 2] - e[2]).argmin())
            for o in (12, -12):
                if 0 <= j + o < len(t): arms.append((math.atan2(-(t[j + o, 2] - z), t[j + o, 0] - x), bound(n_, j, o)))
        s = Site(x, lo - .1, z, 0., 420.); signpost(s, 200 + posts, arms[:5]); s.close(); pad(x, z, 3); posts += 1
for l in R.get('links', []):                                                  # where a dirt track leaves the valley road
    P = np.array(l['points']); a, b = P[2], P[6]; t = np.array([b[0] - a[0], b[2] - a[2]]); t /= np.hypot(*t); x, z = a[0] - t[1] * 4.2, a[2] + t[0] * 4.2
    s = Site(x, a[1] - .1, z, 0., 420.); j = 0 if np.hypot(*(T[l['name']][0, [0, 2]] - P[-1, [0, 2]])) < np.hypot(*(T[l['name']][-1, [0, 2]] - P[-1, [0, 2]])) else len(T[l['name']]) - 1; signpost(s, 200 + posts, [(math.atan2(-t[1], t[0]), bound(l['name'], j, 1 if j == 0 else -1))]); s.close(); pad(x, z, 3); posts += 1
for name, P in T.items():
    for i in range(40, len(P) - 20, 55):
        if P[i, 1] < 620: continue
        d = unit(P[i + 3] - P[i - 3]); g = np.random.default_rng(int(abs(P[i, 0] * 7 + P[i, 2]))); sd = 1 if g.random() < .5 else -1; bend = turning(P, i); sd = (1 if bend > 0 else -1) if abs(bend) > .3 else sd; x, z = P[i, 0] - d[2] * 6. * sd, P[i, 2] + d[0] * 6. * sd
        if tree.query([x, z])[0] < 5.2 or at(slope, x, z, 4.) > .8 or any(math.hypot(x - t[0], z - t[1]) < t[2] + 3 for t in taken): continue
        s = Site(x, float(ground(x, z)) - .1, z, math.atan2(d[0], d[2]) + g.normal(0, .2), 380.); cairn(s, g.uniform(.5, .85), g.uniform(.8, 1.5), int(g.integers(1e6)), mark=g.random() < .7); s.close(); pad(x, z, 2)
# stone benches where the view opens
for name, P in T.items():
    for i in range(60, len(P) - 20, 90):
        x, y, z = P[i]; d = unit(P[i + 3] - P[i - 3]); drop = [y - float(ground(x + sg * -d[2] * 60, z + sg * d[0] * 60)) for sg in (1, -1)]; sg = 1 if drop[0] > drop[1] else -1
        if max(drop) < 22: continue
        X, Z = x - d[2] * 6.2 * sg, z + d[0] * 6.2 * sg
        if tree.query([X, Z])[0] < 5.4 or turning(P, i) * sg < -.3 or at(slope, X, Z, 4.) > .7 or any(math.hypot(X - t[0], Z - t[1]) < t[2] + 2 for t in taken): continue
        s = Site(X, float(ground(X, Z)), Z, math.atan2(X - x, Z - z), 260.); s.box(0, .44, 0, 1.05, .08, .24, BLOCK, STONE); s.box(-.7, .15, 0, .16, .3, .2, DRY); s.box(.7, .15, 0, .16, .3, .2, DRY); s.solid(0, .25, 0, 1., .3, .2); s.close(); pad(X, Z, 2.5)
say('small things', len(chunks))

# ---------------------------------------------------------------- suhozidi: dry stone walls round old pastures, along terraces, round the hollows and beside the tracks
Q = [np.array(t['points'])[:, [0, 2]] for t in R['tracks'] + R.get('links', [])]; QP = np.concatenate(Q); QT = np.concatenate([np.array([abs(turning(np.array(t['points']), i)) for i in range(len(t['points']))]) for t in R['tracks'] + R.get('links', [])]); QT = ndi.maximum_filter1d(QT, 7); near_road = cKDTree(QP)
broad = ndi.gaussian_filter(h[::4, ::4], 2.2); bz, bx = np.gradient(broad, 8.); fall = np.hypot(bx, bz); PT = np.array(taken); SPOTS = np.array([(-4800, -1500), (3248, -4594), (-2920, -1677), (-6060, -3737)], float); wg = np.random.default_rng(4711)
def room(p):
    """Where a wall may stand: off the tracks and their run-off, off lakes, streams and buildings, and not on a cliff."""
    x, z = p[:, 0], p[:, 1]; d, i = near_road.query(p); ok = d > 7.4 + 6. * np.clip(QT[i] / .5, 0, 1); ok &= ~((x > RECT[0] - 24) & (x < RECT[1] + 24) & (z > RECT[2] - 24)) & (x > X0 + 40) & (x < X0 + 16340) & (z > Z0 + 40)
    ok &= (at(slope, x, z, 4.) < 1.0) & (at(E['shore'], x, z, 4.) < .28) & (at(E['flow'], x, z, 4.) < .60) & (ground(x, z) > 4)
    ok &= (np.hypot(x[:, None] - PT[:, 0], z[:, None] - PT[:, 1]) > PT[:, 2] + 1.2).all(1) & (np.hypot(x[:, None] - SPOTS[:, 0], z[:, None] - SPOTS[:, 1]) > 70).all(1); return ok
def even(p, step=2.):
    p = np.asarray(p, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s = np.arange(0, d[-1] + .01, step); return np.stack([np.interp(s, d, p[:, k]) for k in (0, 1)], -1)
def contour(x, z, L, sg):
    """Walk along the slope at one height, a little wilfully, as whoever laid the stones did."""
    p = [(x, z)]; drift = wg.normal(0, .10)
    for _ in range(int(L / 3)):
        g = np.array([at(bx, x, z, 8.), at(bz, x, z, 8.)]); n = np.hypot(*g)
        if n < .02 or n > .95: break
        a = math.atan2(g[0], -g[1]) + drift + .10 * math.sin(len(p) * .21); x, z = x + 3 * sg * math.cos(a), z + 3 * sg * math.sin(a); p.append((x, z))
    return p
body, crown, built = {}, {}, [0., 0]
CORNER = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float); FACE = np.array([0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1, 2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3])
def store(bag, size, p, v, idx):
    bag.setdefault((int(p[0] // size), int(p[1] // size)), []).append((v, idx))
def blocks(x, y, z, size, yaw, climb):
    """Many small stones at once: pinched boxes, lying along the wall."""
    n = len(x)
    if not n: return
    c = CORNER[None] * (size[:, None] * (1 + wg.normal(0, .16, (n, 8, 3)))); c[..., 1] += climb[:, None] * c[..., 0]; ca, sa = np.cos(yaw)[:, None], np.sin(yaw)[:, None]; w = np.stack([c[..., 0] * ca + c[..., 2] * sa, c[..., 1], -c[..., 0] * sa + c[..., 2] * ca], -1); m = unit(w / size[:, None].mean(-1, keepdims=True) + 0.)
    v = np.zeros((n, 8), VERTEX); v['p'] = w + np.stack([x, y, z], -1)[:, None]; v['n'][..., :3] = np.round(m * 127); v['t'] = np.stack([c[..., 0] + c[..., 2] * .7, -c[..., 1] - c[..., 2] * .7], -1) / 1.5 + wg.random((n, 1, 2)); v['c'][..., :3] = np.clip(np.array(STONE) * 127.5 * wg.uniform(.82, 1.12, (n, 1, 1)), 0, 255); v['c'][..., 3] = DRY
    for k in range(n): store(crown, 96., (x[k], z[k]), v[k], FACE)
def suhozid(line, high=None):
    """One wall: a body that follows the ground, loose crowning stones, gaps where it has fallen or was left open."""
    p = even(line); ok = room(p) if len(p) > 3 else np.zeros(len(p), bool); i = 0; H = high or wg.uniform(.78, 1.12)
    while i < len(p):
        if not ok[i]: i += 1; continue
        j = i; want = int(wg.uniform(20, 48))
        while j + 1 < len(p) and ok[j + 1] and j - i < want: j += 1
        if j - i >= 4: run_of(p[i:j + 1], H)
        i = j + (int(wg.integers(3, 5)) if j - i >= want else 1)                          # five to nine metres open: a car fits through
def run_of(p, H):
    n = len(p); t = unit(np.gradient(p, axis=0)); o = np.stack([-t[:, 1], t[:, 0]], -1); p = p + o * ndi.gaussian_filter1d(wg.normal(0, .35, n), 1.5)[:, None]; end = np.minimum(np.arange(n), np.arange(n)[::-1]) * 2.
    y = ground(p[:, 0], p[:, 1]); hh = H * (1 + ndi.gaussian_filter1d(wg.normal(0, .5, n), 2.) * .55 + wg.normal(0, .035, n)) * (.30 + .70 * np.clip(end / wg.uniform(1.6, 3.4), 0, 1)); b, c = .44, .27; top = y + hh; s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; m = METRES[DRY]; off = wg.random(); parts, idx = [], []; tone = np.array(STONE) * wg.uniform(.92, 1.06)
    foot = [np.minimum(ground(*(p + o * sg * b).T), y) - .3 for sg in (1, -1)]
    for q, (P0, Y0, P1, Y1, N_) in enumerate(((p + o * b, foot[0], p + o * c, top, np.c_[o[:, 0], np.full(n, .2), o[:, 1]]), (p + o * c, top, p - o * c, top, np.tile([0, 1., 0], (n, 1))), (p - o * c, top, p - o * b, foot[1], np.c_[-o[:, 0], np.full(n, .2), -o[:, 1]]))):
        v = np.zeros((2, n), VERTEX)
        for r, (P, Y) in enumerate(((P0, Y0), (P1, Y1))): v[r]['p'] = np.c_[P[:, 0], Y, P[:, 1]]; v[r]['n'][:, :3] = np.round(unit(N_) * 127); v[r]['t'] = np.c_[s_ / m + off, (-(Y - y) / m + off * 3) if q != 1 else np.full(n, r * .26 + off * 3)]
        v['c'][..., :3] = np.clip(tone * 127.5, 0, 255); v['c'][..., 3] = DRY; k = np.arange(n - 1); parts.append(v.ravel()); idx.append((np.stack([k, k + n, k + 1, k + 1, k + n, k + n + 1], -1)[:, ::-1]).ravel() + q * 2 * n)
    v = np.concatenate(parts); I_ = np.concatenate(idx); a_, b_, c_ = (v['p'][I_[3 * 0 + q]] for q in range(3))
    if np.dot(np.cross(b_ - a_, c_ - a_), v['n'][I_[0]][:3]) < 0: I_ = I_[::-1]
    store(body, 256., p[n // 2], v, I_)
    # crowning stones, and the ones that rolled off
    s1 = np.arange(.3, s_[-1], .70); s1 = s1 + wg.normal(0, .08, len(s1)); k = len(s1); f = lambda A: np.interp(s1, s_, A); climb = np.interp(s1, s_, np.gradient(top, s_)); yaw = np.arctan2(-f(t[:, 1]), f(t[:, 0])) + wg.normal(0, .22, k); side = wg.normal(0, .07, k)
    blocks(f(p[:, 0]) + f(o[:, 0]) * side, f(top) + wg.uniform(.0, .08, k), f(p[:, 1]) + f(o[:, 1]) * side, np.stack([wg.uniform(.23, .45, k), wg.uniform(.07, .18, k), wg.uniform(.18, .31, k)], -1), yaw, climb)
    s1 = np.r_[wg.uniform(0, s_[-1], int(s_[-1] * .22)), wg.uniform(-2.2, 1.5, 6), s_[-1] + wg.uniform(-1.5, 2.2, 6)]; k = len(s1); r = b + np.abs(wg.normal(.1, .38, k)); r[-12:] *= wg.uniform(0, 1, 12); r *= wg.choice([-1, 1], k); e0 = np.clip(s1, 0, s_[-1]); ex = s1 - e0; x = np.interp(e0, s_, p[:, 0]) + np.interp(e0, s_, o[:, 0]) * r + np.interp(e0, s_, t[:, 0]) * ex; z = np.interp(e0, s_, p[:, 1]) + np.interp(e0, s_, o[:, 1]) * r + np.interp(e0, s_, t[:, 1]) * ex
    blocks(x, ground(x, z) + .04, z, wg.uniform(.10, .30, (k, 1)) * np.array([[1.2, .7, .9]]), wg.uniform(0, 6.28, k), np.zeros(k))
    for i in range(0, n - 1, 2):                                                          # what a car meets
        j = min(n - 1, i + 2)
        if end[i:j + 1].max() < 1.5: continue
        hm = float(hh[i:j + 1].mean()); mid = (p[i] + p[j]) / 2; d = p[j] - p[i]; L = float(np.hypot(*d)); boxes.append([float(mid[0]), float(y[i:j + 1].mean() + hm / 2 - .5), float(mid[1]), L / 2 + .05, hm / 2 + .5, .36, math.atan2(-d[1], d[0])])
    pads.extend([float(q[0]), float(q[1]), .5] for q in p); built[0] += s_[-1]; built[1] += 1
fields = []; order = [(t, i) for t in T for i in range(24, len(T[t]) - 24, 46)]; wg.shuffle(order); kinds = [0, 0, 0, 0]
for name, i in order:
    i = int(i); P = T[name]; x, y, z = P[i]; d = unit(P[i + 3] - P[i - 3]); u = wg.random(); bend = turning(P, i)
    if built[0] > 30000: break
    if u < .30 and y < 1080:                                                             # beside the track, on its quiet side
        sg = wg.choice([-1, 1]); n = int(wg.integers(16, 46)); q = P[max(0, i - n):i + n]; t = unit(np.gradient(q[:, [0, 2]], axis=0)); suhozid(ndi.gaussian_filter1d(q[:, [0, 2]] + np.stack([-t[:, 1], t[:, 0]], -1) * sg * wg.uniform(8.2, 11.), 2., axis=0)); kinds[0] += 1; continue
    r = wg.uniform(48, 150); sg = wg.choice([-1, 1]); cx, cz = x - d[2] * r * sg, z + d[0] * r * sg
    if any(math.hypot(cx - f[0], cz - f[1]) < f[2] + 95 for f in fields) or not (X0 + 200 < cx < X0 + 16180 and Z0 + 200 < cz < Z0 + 8000): continue
    if RECT[0] - 60 < cx < RECT[1] + 60 and cz > RECT[2] - 60: continue
    q = np.linspace(-55, 55, 7); qx, qz = np.meshgrid(q, q); f = at(fall, cx + qx, cz + qz, 8.); y = float(ground(cx, cz))
    if not (12 < y < 1240) or f.mean() > .62 or (f > .95).mean() > .12 or (at(E['shore'], cx + qx, cz + qz, 4.) > .3).mean() > .05: continue
    if f.mean() < .20 and u < .72:                                                       # a ring round a hollow of red earth, with a wall leading off
        R_ = wg.uniform(15, 32); a = np.linspace(0, 2 * np.pi, 40); wob = 1 + .10 * np.sin(2 * a + wg.uniform(0, 6)) + .06 * np.sin(3 * a + wg.uniform(0, 6)); suhozid(np.stack([cx + R_ * wob * np.cos(a), cz + R_ * wob * np.sin(a)], -1), wg.uniform(.9, 1.2)); a = wg.uniform(0, 6.28); e_ = np.array([math.cos(a), math.sin(a)]); suhozid(np.array([cx, cz]) + e_ * np.array([[R_], [R_ + wg.uniform(60, 190)]])); fields.append([cx, cz, R_ + 12, y]); kinds[1] += 1; continue
    if u > .82 and y > 420:                                                              # one long line straight over the open slope
        a = math.atan2(at(bz, cx, cz, 8.), at(bx, cx, cz, 8.)) + wg.normal(0, .5); e_ = np.array([math.cos(a), math.sin(a)]); L_ = wg.uniform(110, 280); suhozid(np.array([cx, cz]) + e_ * np.array([[-L_], [L_]]) + 0.); fields.append([cx, cz, 40., y]); kinds[2] += 1; continue
    # terraces and pastures: lines along the slope, tied by short ones across
    gap_ = float(np.clip(5.5 / max(f.mean(), .05), 13, 34)); g = np.array([at(bx, cx, cz, 8.), at(bz, cx, cz, 8.)]); g = g / max(np.hypot(*g), 1e-3); rows_ = []; half = wg.uniform(38, 85); m = int(wg.integers(3, 5))
    for k in range(m):
        q = np.array([cx, cz]) + g * gap_ * (k - (m - 1) / 2) + np.array([-g[1], g[0]]) * wg.normal(0, 14); L_ = half * wg.uniform(.7, 1.25); line = contour(*q, L_, -1)[::-1][:-1] + contour(*q, L_, 1)
        if len(line) > 6: suhozid(line); rows_.append(np.array(line))
    for A, B in zip(rows_, rows_[1:]):
        for f_ in wg.uniform(.05, .95, int(wg.integers(1, 4))): a = A[int(f_ * (len(A) - 1))]; b = B[np.argmin(np.hypot(*(B - a).T))]; suhozid(np.array([a + (b - a) * .02, b]))
    fields.append([cx, cz, half + 10., y]); kinds[3] += 1
def pile(bag, reach):
    for key in sorted(bag):
        v = np.concatenate([q[0] for q in bag[key]]); n = np.cumsum([0] + [len(q[0]) for q in bag[key]]); i = np.concatenate([q[1] + k for q, k in zip(bag[key], n)]); lo, hi = v['p'].min(0), v['p'].max(0); V.append(v); I.append((i + total[0]).astype(np.uint32)); chunks.append(dict(first=total[1], count=len(i), centre=((lo + hi) / 2).tolist(), radius=float(np.linalg.norm(hi - lo) / 2), reach=reach)); total[0] += len(v); total[1] += len(i)
was = total[1]; pile(body, 2600.); mid_ = total[1]; pile(crown, 230.); json.dump(fields, open(W + '/fields.json', 'w')); say('dry walls', round(built[0]), 'm in', built[1], 'pieces; track, ring, long, field', kinds, 'chunks', len(body), len(crown), 'triangles', (mid_ - was) // 3, (total[1] - mid_) // 3)

# ---------------------------------------------------------------- waterfalls
# streams.py gave each its bed, level and width. Steep water hangs on the wall, quiet water lies level between its banks.
FV = np.dtype([('p', '<f4', 3), ('t', '<f4', 3), ('n', '<f4', 2)]); fv, fi, falls, mist = [], [], [], []; nv = ni = 0; reaches = []
for q in json.load(open(W + '/streams.json', encoding='utf-8')):
    name = q['name']; P, y, level, width, st = (np.array(q[k], float) for k in ('p', 'bed', 'level', 'width', 'steep')); q = np.arange(0, len(P) - .99, .5); P = np.stack([np.interp(q, np.arange(len(P)), P[:, k]) for k in (0, 1)], -1); y, level, width, st = (np.interp(q, np.arange(len(v)), v) for v in (y, level, width, st)); m = len(P); run = np.r_[0, np.cumsum(np.hypot(1., np.diff(y)))]
    d = unit(np.gradient(P, axis=0)); nrm = np.stack([-d[:, 1], d[:, 0]], -1); C = 7; f = np.linspace(-1, 1, C); quiet = np.clip((1.5 - st) / .8, 0, 1)[:, None]; reach = width * (1 + .12 * quiet[:, 0]); Q = P[:, None] + nrm[:, None] * (f[None, :, None] * reach[:, None, None]); g = at(h, Q[..., 0], Q[..., 1], 2.)
    top = np.maximum.reduce([at(h, Q[..., 0] + a, Q[..., 1] + b, 2.) for a, b in ((.8, 0), (-.8, 0), (0, .8), (0, -.8))]); g = np.maximum(g, np.minimum(top, g + .9))
    hung = np.maximum(g + .10, np.minimum(y[:, None] + .25, g + 1.6)) + .22 * (1 - f[None] ** 2); yy = hung * (1 - quiet) + np.broadcast_to(level[:, None], g.shape) * quiet
    v = np.zeros((m, C), FV); v['p'][..., 0], v['p'][..., 1], v['p'][..., 2] = Q[..., 0], yy, Q[..., 1]; v['t'][..., 0] = f; v['t'][..., 1] = run[:, None]; v['t'][..., 2] = st[:, None]; v['n'][..., 0] = d[:, 0:1]; v['n'][..., 1] = width[:, None]
    idx = np.array([[q, q + C, q + 1, q + 1, q + C, q + C + 1] for k in range(m - 1) for q in range(k * C, k * C + C - 1)], np.uint32) + nv; c = v['p'].reshape(-1, 3); lo, hi = c.min(0), c.max(0); falls.append(dict(first=ni, count=int(idx.size), centre=((lo + hi) / 2).tolist(), radius=float(np.linalg.norm(hi - lo) / 2))); fv.append(v.ravel()); fi.append(idx.ravel()); nv += v.size; ni += idx.size
    on = (width > .3) & (np.arange(m) % 2 == 0); reaches.append(np.column_stack([P[on], np.where(st[on] < 1.1, level[on], y[on] + .1), width[on]]))          # what the tyres and the bodywork meet
    # spray hangs where the water lands
    foot = [k for k in range(6, m - 6) if st[k] < .75 and st[max(0, k - 10):k].max() > 1.25]; foot = [k for q, k in enumerate(foot) if q == 0 or k - foot[q - 1] > 12][:7]
    for k in foot:
        for r in range(5): mist.append([P[k, 0] + rng.normal(0, 2.4), y[k] + 1.2 + r * 1.1, P[k, 1] + rng.normal(0, 2.4), rng.uniform(3.5, 7.) * (1 + .12 * r)])
    e = foot[-1] if foot else m - 1; near = tree.query(P)[0]; k = int(np.argmin(near + 1e3 * (width < .5))); find(name, P[k, 0], P[k, 1], float(np.clip(near[k] + 26, 45, 420)), 'Şelale'); say(name, 'drop', round(float(y[0] - y[-1])), 'length', round(float(run[-1])), 'track', round(float(near[k])), 'feet', len(foot))
    for k in range(0, m, 6): pads.append([float(P[k, 0]), float(P[k, 1]), float(width[k] + 2.2)])
for l in R['lakes']: find(l['name'], l['x'], l['z'], max(l['a'], l['b']) + 45, 'Dağ gölü')

# ---------------------------------------------------------------- pack
import cv2
from PIL import Image
from bc import colour_chain, normal_chain, linear as lin
S = 1024; folder = dict(zip(range(7), ('castle_wall_slates', 'rock_wall_10', 'weathered_brown_planks', 'clay_roof_tiles_02', 'white_sandstone_blocks_02', 'rusty_metal_02', 'bark_brown_02')))
# mean colour, share of the scan's own hue kept, contrast: Dalmatian stone is grey white, whatever wall the scan came from
PALE = {0: ((180, 175, 162), .34, .72), 1: ((168, 165, 156), .24, .78), 3: ((160, 92, 62), .72, .85), 4: ((172, 168, 157), .50, 1.1)}
read = lambda k, n, m: np.asarray(Image.open(f'{TEX}/{folder[k]}/{n}.jpg').convert(m).resize((S, S), Image.LANCZOS), np.float32) / 255
def sheet():
    """Red boards with white letters, and the flag."""
    from PIL import ImageDraw, ImageFont
    im = Image.new('RGB', (S * 2, S * 2), (176, 20, 18)); d = ImageDraw.Draw(im); font = lambda z: ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', z)
    for bag, w, row, most in ((LABELS, 512, 0, 60), (TIMES, 204, 13, 46)):
        for k, text in enumerate(bag):
            x, y = k % (2048 // w) * w, (row + k // (2048 // w)) * 92; z = 40 if '\n' in text else most
            while max(d.textlength(q, font(z)) for q in text.split('\n')) > w - 44: z -= 2
            for q in (y + 4, y + 87): d.line((x, q, x + w, q), (235, 232, 226), 5)
            d.multiline_text((x + w // 2 - (22 if bag is TIMES else 0), y + 46), text, (240, 238, 232), font(z), 'mm', align='center', spacing=2)
    x, y, w, h_ = 0, 1568, 720, 480                                                        # three bands and the chequered shield under its crown
    for k, col in enumerate(((205, 20, 24), (242, 241, 238), (18, 42, 120))): d.rectangle((x, y + k * 160, x + w - 1, y + k * 160 + 159), col)
    q = 34; sx, sy = x + w // 2 - q * 5 // 2, y + 150
    for r in range(5):
        for c in range(5):
            if r == 4 and c in (0, 4): continue
            d.rectangle((sx + c * q, sy + r * q, sx + c * q + q - 1, sy + r * q + q - 1), (205, 20, 24) if (r + c) % 2 == 0 else (242, 241, 238))
    for c, col in enumerate(((90, 170, 215), (18, 42, 120), (60, 120, 190), (90, 170, 215), (18, 42, 120))): d.polygon([(sx + c * q, sy - 4), (sx + c * q + q - 2, sy - 4), (sx + c * q + q + 2, sy - 40), (sx + c * q + q // 2, sy - 52), (sx + c * q - 3, sy - 40)], col)
    return np.asarray(im.resize((S, S), Image.LANCZOS), np.float32) / 255
colour, normal = [], []
for k in range(7):
    c = lin(read(k, 'Diffuse', 'RGB'))
    if k in PALE:
        mean, hue, power = PALE[k]; l = c.mean(-1, keepdims=True); c = np.clip(l / l.mean(), .02, 4) ** power * (1 + hue * (c / np.maximum(l, 1e-4) - 1)); c = c * lin(np.array(mean, np.float32) / 255) / c.mean((0, 1)); c = np.where(c > .7, .7 + (c - .7) * .3, c)
    c = c * read(k, 'AO', 'L')[..., None] ** (.8 if k < 2 else 1.2); colour.append(colour_chain(np.clip(c, 0, 1).astype(np.float32), read(k, 'Rough', 'L'))); normal.append(normal_chain(unit(read(k, 'nor_gl', 'RGB') * 2 - 1)[..., :2].astype(np.float32)))
colour.append(colour_chain(lin(sheet()).astype(np.float32), np.full((S, S), .55, np.float32))); normal.append(normal_chain(np.zeros((S, S, 2), np.float32))); say(len(LABELS), 'goals', len(TIMES), 'times')
P = Pack(OUT, 'sites'); v = np.concatenate(V); i = np.concatenate(I)
P.db.update(vertices=P.put(v), indices=P.put(i), chunks=chunks, boxes=P.put(np.array(boxes, np.float32)), boxCount=len(boxes), finds=finds, falls=falls, streams=P.put(np.concatenate(reaches).astype(np.float32)), streamCount=int(sum(map(len, reaches))), fallVertices=P.put(np.concatenate(fv)), fallIndices=P.put(np.concatenate(fi)), mist=P.put(np.array(mist, np.float32)), mistCount=len(mist))
P.texture('build', 'bc7-rgba-unorm-srgb', S, S, colour); P.texture('buildNormal', 'bc5-rg-unorm', S, S, normal); P.close()
json.dump(pads, open(W + '/pads.json', 'w')); say('done', len(v), 'vertices', len(i) // 3, 'triangles', len(boxes), 'boxes', len(finds), 'finds')
