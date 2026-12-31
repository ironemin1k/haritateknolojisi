"""The building kit: walls, roofs, windows and round towers in the textures of the game."""
import math, numpy as np
WALL, DRY, PLANK, SHINGLE, BLOCK, IRON, LOG, GLASS, PAINT, ROCK, SIGN, ASPHALT, LAMP, SLATS, PLASTER, RAIL = range(16)       # the last three are drawn by rule in sites.wgsl: louvred shutters, lime plaster over rubble, an iron railing one sees through
SHOP, PLATE, FRONT, SHEET, CONCRETE, ROLLER, CLOTH, LEAF, ROTOR, PLATE2, PAVE = range(16, 27)                                  # drawn by rule in shaders/fronts.wgsl
METRES = [3.2, 2.1, 2.4, 3.6, 2.6, 1.5, 1.1, 1., 1., 6., 1., 1., 1., 1., 3.2, 1.] + [1.] * 19   # through layer 34, including fitted street and tunnel details
RED, GREEN, BLUE = (1.0, .20, .13), (.16, .46, .30), (.20, .42, .62)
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


def lathe(s, prof, layer, sides=16, tint=(1, 1, 1), wob=0., seed=0, x=0., z=0.):
    """Rings of masonry about the axis, each course with its own edge."""
    g = np.random.default_rng(seed); a = np.linspace(0, 2 * np.pi, sides + 1); k_ = 1 + g.normal(0, wob, sides + 1); k_[-1] = k_[0]; m = METRES[layer]; C, S_ = np.cos(a), np.sin(a)
    for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
        L = math.hypot(r1 - r0, y1 - y0); nr, ny = (y1 - y0) / L, -(r1 - r0) / L; w = 1 + g.normal(0, wob * .6, sides + 1); w[-1] = w[0]; rr = max(r0, r1)
        P = np.concatenate([np.stack([x + C * r * k_, np.full(sides + 1, y) + (w - 1) * .8, z + S_ * r * k_], -1) for r, y in ((r0, y0), (r1, y1))]); N_ = np.tile(np.stack([C * nr, np.full(sides + 1, ny), S_ * nr], -1), (2, 1))
        run = y0 if abs(y1 - y0) > abs(r1 - r0) else y0 + r0; uv = np.concatenate([np.stack([a * rr / m, np.full(sides + 1, -v / m)], -1) for v in (run, run + L)])
        s.add(P, N_, uv, [[q, q + sides + 1, q + 1, q + 1, q + sides + 1, q + sides + 2] for q in range(sides)], layer, tint)


STONE = (1., .99, .965)