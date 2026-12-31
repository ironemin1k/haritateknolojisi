# Houses and everything built along a street, run by gradnja.py before gradovi.py. A house is thought from its door: the door lies where
# somebody can walk to it, everything else follows. What is seen from far (walls, roofs, windows) goes into one site, what only counts
# close by (sills, pots, washing, pipes) into another that is drawn for a few hundred metres.
SHUTTERS = [(.16, .46, .30), (.11, .34, .24), (.20, .42, .62), (.36, .22, .14), (.30, .50, .42), (.52, .20, .14), (.42, .44, .40), (.15, .28, .40)]
COATS = dict(stone=[(BLOCK, (1.12, 1.08, 1.)), (BLOCK, (1.02, 1., .95)), (WALL, (1.10, 1.04, .94)), (DRY, (1.12, 1.06, .96)), (BLOCK, (1.18, 1.12, 1.02))],
             plaster=[(PLASTER, t) for t in ((1.62, 1.52, 1.30), (1.70, 1.46, 1.08), (1.66, 1.62, 1.50), (1.60, 1.24, 1.02), (1.58, 1.36, 1.16), (1.50, 1.44, 1.34), (1.64, 1.30, .92), (1.44, 1.50, 1.42), (1.58, 1.16, 1.08), (1.40, 1.46, 1.54))],
             modern=[(PLASTER, t) for t in ((1.80, 1.79, 1.74), (1.76, 1.70, 1.60), (1.62, 1.60, 1.56), (1.74, 1.58, 1.36))])
STUCCO = (1.18, 1.15, 1.08)


# Where people have something to do: kind, place in the world, the way they face. 0 a door they go through, 1 a shop window, 2 a chair at a
# table, 3 a bench, 4 a stall, 5 a bay where somebody mends a car, 6 the edge of the water, 7 a balcony, 8 beside a wall.
spots_ = []
def spot_(d, kind, x, y, z, fx, fz):
    p, f = d.turn(np.array([x, y, z], float)), d.turn(np.array([fx, 0., fz], float)); spots_.append([kind, round(float(d.w[0] + p[0]), 2), round(float(d.w[1] + p[1]), 2), round(float(d.w[2] + p[2]), 2), round(math.atan2(-float(f[2]), float(f[0])), 3)])


class Dom:
    """One building in its own frame: x to the right along the front, y up from the threshold, z out of the front door."""
    def __init__(self, S_, D_, x, y, z, yaw):                       # S_ and D_: far and near site; place relative to S_
        self.S, self.D, self.o, self.yaw = S_, D_, np.array([x, y, z], float), yaw; self.c, self.s = math.cos(yaw), math.sin(yaw); self.q = {}
        self.w = np.array([S_.o[0] + x, S_.o[1] + y, S_.o[2] + z])          # in the world
    def turn(self, p): p = np.asarray(p, float); return np.stack([self.c * p[..., 0] + self.s * p[..., 2], p[..., 1], -self.s * p[..., 0] + self.c * p[..., 2]], -1)
    def height(self, x, z): p = self.turn(np.array([x, 0., z])); return float(ground(self.w[0] + p[0], self.w[2] + p[2])[0]) - self.w[1]   # of the ground, from the threshold
    def quad(self, a, b, c, d, layer, tint=(1, 1, 1), uv=None, near=False):
        q = np.array([a, b, c, d], float)
        if uv is None:
            u = unit(q[1] - q[0]); n = unit(np.cross(q[1] - q[0], q[3] - q[0])); v = np.cross(n, u); m = METRES[layer]; uv = np.stack([(q - q[0]) @ u, -((q - q[0]) @ v)], -1) / m
        self.q.setdefault((near, layer), []).append((q, np.asarray(uv, float), np.asarray(tint, float)))
    def tri(self, a, b, c, layer, tint=(1, 1, 1), uv=None, near=False): self.quad(a, b, c, c, layer, tint, None if uv is None else [*uv, uv[2]], near)
    def box(self, x0, x1, y0, y1, z0, z1, layer, tint=(1, 1, 1), near=True, faces='xXyYzZ', grain=False):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1)); m = METRES[layer]
        F = dict(z=((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)), Z=((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), x=((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)),
                 X=((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)), Y=((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)), y=((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)))
        for f in faces:
            q = np.array(F[f], float); a, b = np.linalg.norm(q[1] - q[0]) / m, np.linalg.norm(q[3] - q[0]) / m; k = (x0 * .37 + y0 * .61 + z0 * .23) % 1; self.quad(*F[f], layer, tint, [(k, b), (k + a, b), (k + a, 0), (k, 0)] if not grain else [(0, k), (0, k + a), (b, k + a), (b, k)], near)
    def beam(self, p, q, r, layer, tint=(1, 1, 1), near=True):
        """A square bar between two points."""
        p, q = np.asarray(p, float), np.asarray(q, float); d = unit(q - p); a = unit(np.cross(d, (.01, 1., .02) if abs(d[1]) < .9 else (1., 0., .03))) * r; b = np.cross(d, a); c = [a + b, b - a, -a - b, a - b]
        for i in range(4): e, f = c[i], c[(i + 1) % 4]; self.quad(p + f, p + e, q + e, q + f, layer, tint, None, near)
    def solid(self, x0, x1, y0, y1, z0, z1):
        p = self.turn(np.array([(x0 + x1) / 2, 0., (z0 + z1) / 2])); solid(self.w[0] + p[0], self.w[1] + (y0 + y1) / 2, self.w[2] + p[2], abs(x1 - x0) / 2, abs(y1 - y0) / 2, abs(z1 - z0) / 2, self.yaw)
    def done(self):
        for (near, layer), l in self.q.items():
            q = np.array([a[0] for a in l]); uv = np.array([a[1] for a in l]); t = np.repeat(np.array([a[2] for a in l])[:, None], 4, 1); n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); k = np.arange(len(q))[:, None] * 4
            flat_ = np.linalg.norm(q[:, 3] - q[:, 2], axis=1) < 1e-6; i = np.concatenate([k + 0, k + 1, k + 2], 1); j = np.concatenate([k + 0, k + 2, k + 3], 1)[~flat_]; s = self.D if near else self.S
            P_ = self.turn(q) + self.o + (self.S.o - s.o); s.add(P_.reshape(-1, 3), np.repeat(self.turn(unit(n))[:, None], 4, 1).reshape(-1, 3), uv.reshape(-1, 2), np.concatenate([i, j]), layer, t.reshape(-1, 3))


# ---- the parts a wall is made of
class Side:
    """One face of a block. at(u, v, o): metres to the right, up, and out of the wall."""
    def __init__(self, d, a, b, n): self.d, self.a, self.n = d, np.array([a[0], 0., a[1]], float), np.array([n[0], 0., n[1]], float); e = np.array([b[0] - a[0], 0., b[1] - a[1]], float); self.L = float(np.linalg.norm(e)); self.t = e / self.L
    def at(self, u, v, o=0.): return self.a + self.t * u + self.n * o + np.array([0., v, 0.])
    def rect(self, u0, u1, v0, v1, layer, tint, o=0., uv=None, near=False):
        if u1 - u0 < 1e-3 or v1 - v0 < 1e-3: return
        m = METRES[layer]; self.d.quad(self.at(u0, v0, o), self.at(u1, v0, o), self.at(u1, v1, o), self.at(u0, v1, o), layer, tint, [(u0 / m, -v0 / m), (u1 / m, -v0 / m), (u1 / m, -v1 / m), (u0 / m, -v1 / m)] if uv is None else uv, near)
    def slab(self, u0, u1, v0, v1, o0, o1, layer, tint, near=True, skip=''):
        """A block that sits on the wall."""
        A = lambda u, v, o: self.at(u, v, o); m = METRES[layer]; w, h_, t_ = (u1 - u0) / m, (v1 - v0) / m, (o1 - o0) / m; q = self.d.quad; b = lambda x, y: [(0, 0), (x, 0), (x, -y), (0, -y)]
        q(A(u0, v0, o1), A(u1, v0, o1), A(u1, v1, o1), A(u0, v1, o1), layer, tint, b(w, h_), near)
        if 't' not in skip: q(A(u0, v1, o1), A(u1, v1, o1), A(u1, v1, o0), A(u0, v1, o0), layer, tint, b(w, t_), near)
        if 'b' not in skip: q(A(u0, v0, o0), A(u1, v0, o0), A(u1, v0, o1), A(u0, v0, o1), layer, tint, b(w, t_), near)
        if 's' not in skip: q(A(u0, v0, o0), A(u0, v0, o1), A(u0, v1, o1), A(u0, v1, o0), layer, tint, b(t_, h_), near); q(A(u1, v0, o1), A(u1, v0, o0), A(u1, v1, o0), A(u1, v1, o1), layer, tint, b(t_, h_), near)
HALF_ = np.array([(0, 0), (1, 0), (1, -1), (0, -1)], float) * .5
def wall_(sd, H, base, holes, coat):
    """The masonry round its openings, each opening with its reveals. holes: (u0, u1, v0, v1, depth)."""
    layer, tint = coat; rows = sorted({0., H} | {round(v, 3) for q in holes for v in q[2:4]} | {-base})
    for v0, v1 in zip(rows, rows[1:]):                                               # bands between all the heights that occur, cut where a hole goes through
        cut = sorted((q[0], q[1]) for q in holes if q[2] < v1 - 1e-3 and q[3] > v0 + 1e-3); u = 0.
        for a, b in cut:
            if a > u: sd.rect(u, a, v0, v1, layer, tint)
            u = max(u, b)
        sd.rect(u, sd.L, v0, v1, layer, tint)
    for u0, u1, v0, v1, d in holes:
        t = np.array(tint) * (.93 if layer != PLASTER else .96); A = sd.at; q = sd.d.quad; near = True
        q(A(u0, v0, -d), A(u0, v0, 0), A(u0, v1, 0), A(u0, v1, -d), layer, t, None, near)if False else None
        q(A(u1, v0, 0), A(u1, v0, -d), A(u1, v1, -d), A(u1, v1, 0), layer, t, None, near) if False else None
        q(A(u0, v0, 0), A(u0, v0, -d), A(u0, v1, -d), A(u0, v1, 0), layer, t, None, near); q(A(u1, v0, -d), A(u1, v0, 0), A(u1, v1, 0), A(u1, v1, -d), layer, t, None, near)
        q(A(u0, v1, 0), A(u0, v1, -d), A(u1, v1, -d), A(u1, v1, 0), layer, t, None, near); q(A(u0, v0, -d), A(u0, v0, 0), A(u1, v0, 0), A(u1, v0, -d), BLOCK, STUCCO, None, near)
def lit_(g): h_ = g.random(); return (1., .5, .9) if h_ < .34 else (.72, .5, 1.5) if h_ < .5 else (0., .5, 1.)
def window_(sd, u, w, v0, v1, g, st, depth=.17):
    """Glass, its stone frame, a sill, shutters, and now and then a box of flowers or an iron grille."""
    sd.rect(u - w, u + w, v0, v1, GLASS, lit_(g), -depth, HALF_)
    if st['frame']:
        k = .13; o = .035
        for a in ((u - w - k, u - w, v0 - .02, v1 + k), (u + w, u + w + k, v0 - .02, v1 + k), (u - w, u + w, v1, v1 + k)): sd.rect(*a, BLOCK, STUCCO, o, None, True)
    sd.slab(u - w - .18, u + w + .18, v0 - .10, v0 - .01, -.03, .12, BLOCK, STUCCO, True, 'sb')
    kind = st['shutter']; r = g.random()
    if kind and w < .8:
        c = st['dye']; W_ = w * .98
        if r < .62:                                                                  # folded back against the wall
            for sg in (-1, 1): a, b = sorted((u + sg * (w + .05), u + sg * (w + .05 + W_))); sd.rect(a, b, v0, v1, SLATS, c, .075, HALF_); e_ = b if sg > 0 else a; sd.slab(e_ - .02, e_ + .02, v0, v1, .0, .076, SLATS, np.array(c) * .8, True, 'tb')
        elif r < .80: sd.rect(u - w, u + w, v0, v1, SLATS, c, -.03, HALF_)            # closed against the sun
        elif r < .93:                                                                # one leaf open, half way
            sg = 1 if g.random() < .5 else -1; e = u + sg * w; A = sd.at; q = (A(e, v0, 0), A(e + sg * W_ * .5, v0, W_ * .8), A(e + sg * W_ * .5, v1, W_ * .8), A(e, v1, 0)); sd.d.quad(*q, SLATS, c, HALF_, True); sd.d.quad(*q[::-1], SLATS, c, HALF_[::-1], True); f, h_ = sorted((u - sg * (w + .05), u - sg * (w + .05 + W_))); sd.rect(f, h_, v0, v1, SLATS, c, .06, HALF_)
    if v0 > 1.6 and g.random() < st['flowers']: flowerbox(sd, u, w, v0, g)
    if v0 < 1.7 and g.random() < st['grille']: sd.rect(u - w, u + w, v0 + .02, v1 - .02, RAIL, (.09, .10, .10), .02, [(0, 0), (2 * w, 0), (2 * w, -(v1 - v0)), (0, -(v1 - v0))], True)
BLOOM = [(1.6, .20, .16), (1.5, .30, .75), (1.6, 1.45, 1.4), (1.5, .75, .18), (.8, .45, 1.5)]
def leaves_(sd, u0, u1, v0, v1, o0, o1, dye):
    """Round bushes side by side, each of three cards through its middle and one lying across it."""
    A = sd.at; d = sd.d; k = [(0, 0), (1, 0), (1, 1), (0, 1)]; deep = max(.12, (o1 - o0) / 2); n = max(1, int(round((u1 - u0) / (deep * 3.)))); o = (o0 + o1) / 2; w = max((u1 - u0) / n / 2 * 1.12, .10)
    for i in range(n):
        u = u0 + (u1 - u0) * (i + .5) / n; up = v1 + (v1 - v0) * .14 * math.sin(i * 2.4 + u0 * 7.)
        for a in (.35, 1.40, 2.45): c, s_ = math.cos(a) * w, math.sin(a) * deep * 1.12; d.quad(A(u - c, v0, o - s_), A(u + c, v0, o + s_), A(u + c, up, o + s_), A(u - c, up, o - s_), LEAF, dye, k, True)
        m = v0 + (up - v0) * .55; d.quad(A(u - w, m, o + deep), A(u + w, m, o + deep), A(u + w, m + .03, o - deep), A(u - w, m + .03, o - deep), LEAF, dye, k, True)
def flowerbox(sd, u, w, v0, g): sd.slab(u - w, u + w, v0 - .02, v0 + .16, .06, .26, PAINT, (.62, .30, .18), True); leaves_(sd, u - w * 1.1, u + w * 1.1, v0 + .10, v0 + .10 + g.uniform(.25, .45), .02, .34, BLOOM[g.integers(5)])
def pot(d, x, z, g, y=0.):
    r = g.uniform(.17, .30); h_ = r * g.uniform(1.3, 1.9); y += d.height(x, z) if y == 0. else 0.; d.box(x - r, x + r, y - .1, y + h_, z - r, z + r, PAINT, (.66, .30, .17), True, 'xXzZY'); sd = Side(d, (x - r * 1.8, z + r * 1.8), (x + r * 1.8, z + r * 1.8), (0, 1)); leaves_(sd, 0., r * 3.6, y + h_ - .05, y + h_ + g.uniform(.45, 1.1), -r * 3.6, 0., BLOOM[g.integers(5)] if g.random() < .7 else (.3, .3, .3))
def door_(sd, u, w, top, g, st, v=0.):
    """A leaf of planks in a frame of dressed stone, a light over it, a number beside it."""
    c = np.array(st['dye']) * g.uniform(.8, 1.2) if g.random() < .7 else np.array((.36, .20, .11)); d = .20; k = .17
    for a in ((u - w - k, u - w, v, top + k), (u + w, u + w + k, v, top + k), (u - w, u + w, top, top + k)): sd.slab(*a, -.02, .05, BLOCK, STUCCO, True, 'b')
    leaf = top - (.38 if top - v > 2.3 else 0.); n = 2 if w > .55 else 1; e = 2 * w / n
    for i in range(n): a = u - w + i * e; sd.rect(a, a + e, v, leaf, PAINT, c, -d); [sd.slab(a + .09, a + e - .09, v + p, v + q, -d, -d + .025, PAINT, c * .86, True) for p, q in ((.14, .86), (.98, leaf - v - .16))]
    if leaf < top: sd.rect(u - w, u + w, leaf, top, GLASS, lit_(g), -d, [(0, -.35), (.5, -.35), (.5, -.5), (0, -.5)])
    sd.slab(u + w - .16, u + w - .12, v + .98, v + 1.12, -d, -d + .06, PAINT, (1.3, 1.0, .5), True); sd.slab(u + w + .28, u + w + .46, v + 1.72, v + 1.86, 0., .02, PAINT, (.16, .30, .62), True)
    if g.random() < .6: sd.slab(u - .07, u + .07, top + .32, top + .52, .04, .18, LAMP, (.5, .44, .32), True)
def balcony(sd, u, w, v, out, g, st, glassy=False):
    sd.slab(u - w, u + w, v - .16, v, 0., out, CONCRETE if st['modern'] else BLOCK, (1.7, 1.68, 1.62) if st['modern'] else STUCCO, False)
    if not st['modern']:
        for e in np.linspace(-w + .25, w - .25, max(2, int(w * 1.6))): sd.slab(u + e - .09, u + e + .09, v - .46, v - .16, 0., out * .55, BLOCK, STUCCO, True, 't')
    A = sd.at; o = out - .06; e = w - .06; c = (.10, .11, .11) if g.random() < .7 else (.60, .60, .58)
    for a, b in ((A(u - e, v, o), A(u + e, v, o)), (A(u + e, v, o), A(u + e, v, 0.)), (A(u - e, v, 0.), A(u - e, v, o))):
        l = float(np.linalg.norm(b - a)); up = np.array([0, .98, 0]); uv = [(0, 0), (l, 0), (l, -1), (0, -1)]; sd.d.quad(a, b, b + up, a + up, GLASS if glassy else RAIL, (.0, .2, 1.) if glassy else c, uv, False); sd.d.quad(b, a, a + up, b + up, GLASS if glassy else RAIL, (.0, .2, 1.) if glassy else c, uv[::-1] if False else [(l, 0), (0, 0), (0, -1), (l, -1)], False)
    if g.random() < .22: p = A(u - e * .3, v + .02, out * .55); spot_(sd.d, 7, *p, sd.n[0], sd.n[2])
    r = g.random()
    if r < .30: washing(sd, u - e + .1, u + e - .1, v + 1.55, o - .1, g)
    elif r < .62: leaves_(sd, u - e, u - e + min(1.2, e), v + .1, v + .1 + g.uniform(.6, 1.1), out * .35, o - .05, BLOOM[g.integers(5)])
    if r > .45: table(sd.d, *(A(u + e * .35, 0., out * .5))[[0, 2]], v, g, .32)
def washing(sd, u0, u1, v, o, g):
    """Shirts and sheets on a line."""
    A = sd.at; sd.d.beam(A(u0, v, o), A(u1, v, o), .008, PAINT, (.8, .8, .8)); u = u0 + .1
    while u < u1 - .3:
        w = g.uniform(.28, .95); h_ = g.uniform(.4, .95); c = [(1.7, 1.7, 1.65), (.5, .75, 1.4), (1.5, .45, .40), (1.5, 1.35, .7), (.55, 1.1, .8), (.35, .4, .6)][g.integers(6)]
        if u + w > u1: break
        a, b = u, u + w; q = (A(a, v - h_, o), A(b, v - h_, o), A(b, v, o), A(a, v, o)); uv = [(0, 19.6), (1, 19.6), (1, 10.), (0, 10.)]; sd.d.quad(*q, CLOTH, c, uv, True); u = b + g.uniform(.05, .22)
def table(d, x, z, y, g, r=.38, chairs=2, dye=(1.1, 1.08, 1.0), sun=None, guests=False):
    d.box(x - r, x + r, y + .70, y + .74, z - r, z + r, PAINT, dye); d.box(x - .03, x + .03, y, y + .70, z - .03, z + .03, IRON); k = g.uniform(0, 6.28)
    for i in range(chairs):
        t = k + i * 6.283 / chairs; cx, cz = x + math.cos(t) * (r + .32), z + math.sin(t) * (r + .32); e = .20; spot_(d, 2, cx, y, cz, x - cx, z - cz) if guests else None; d.box(cx - e, cx + e, y + .42, y + .46, cz - e, cz + e, PAINT, (.42, .26, .15)); bx, bz = cx + math.cos(t) * e, cz + math.sin(t) * e; d.beam((bx, y, bz), (bx, y + .88, bz), .19 if False else .025, PAINT, (.42, .26, .15)); d.box(bx - .16, bx + .16, y + .58, y + .86, bz - .16 * abs(math.cos(t)) - .015, bz + .16 * abs(math.cos(t)) + .015, PAINT, (.42, .26, .15))
        [d.beam((cx + p * .17, y, cz + q * .17), (cx + p * .17, y + .42, cz + q * .17), .014, PAINT, (.30, .19, .11)) for p in (-1, 1) for q in (-1, 1)]
    if sun is not None: parasol(d, x, z, y, sun)
def parasol(d, x, z, y, dye, R=1.35):
    d.beam((x, y, z), (x, y + 2.45, z), .022, PAINT, (.9, .88, .82)); t = np.linspace(0, 2 * math.pi, 9); top = np.array([x, y + 2.62, z]); rim = [np.array([x + math.cos(a) * R, y + 2.16, z + math.sin(a) * R]) for a in t]
    for i in range(8): c = dye if i % 2 else (1.5, 1.46, 1.36); uv = [(.13, 20.), (.13, 20.), (.13, 20.)]; d.tri(rim[i + 1], rim[i], top, CLOTH, c, uv, True); d.tri(rim[i], rim[i + 1], top, CLOTH, np.array(c) * .8, uv, True)
def awning(sd, u0, u1, v, out, dye):
    A = sd.at; q = (A(u0, v - .42, out), A(u1, v - .42, out), A(u1, v, .03), A(u0, v, .03)); l = u1 - u0; uv = [(0, .9), (l, .9), (l, 0), (0, 0)]; d = sd.d; d.quad(*q, CLOTH, dye, uv, False); d.quad(*q[::-1], CLOTH, np.array(dye) * .8, uv[::-1], False); h_ = (A(u0, v - .66, out), A(u1, v - .66, out), A(u1, v - .42, out), A(u0, v - .42, out)); d.quad(*h_, CLOTH, dye, [(0, 3.), (l, 3.), (l, 2.), (0, 2.)], True)
    [d.beam(A(e, v - .44, out), A(e, v - .62, .02), .012, IRON) for e in (u0 + .05, u1 - .05)]
def plate(sd, name, u, v, wide, o=.10, near=False):
    """What is written over a door, from the two sheets of natpisi()."""
    k = SIGNS.index(name); layer = PLATE if k < 32 else PLATE2; k %= 32; h_ = wide / 8.; u0, v0 = k % 2 * .5, k // 2 * .0625; e = .003; sd.slab(u - wide / 2 - .03, u + wide / 2 + .03, v - .03, v + h_ + .03, 0., o - .01, PAINT, (.30, .30, .31), near, ''); sd.rect(u - wide / 2, u + wide / 2, v, v + h_, layer, (1.05, 1.05, 1.05), o, [(u0 + e, v0 + .0625 - e), (u0 + .5 - e, v0 + .0625 - e), (u0 + .5 - e, v0 + e), (u0 + e, v0 + e)], near)
def aircon(sd, u, v): sd.slab(u - .40, u + .40, v, v + .55, .05, .34, PAINT, (1.55, 1.55, 1.52), True); sd.slab(u - .30, u + .12, v + .06, v + .49, .34, .35, PAINT, (.35, .36, .37), True); sd.slab(u + .36, u + .39, v - 2.2, v, 0., .03, PAINT, (1.5, 1.5, 1.46), True)


# ---- roofs
def roof(d, x0, x1, z0, z1, H, g, st, kind, coat, over=.42, pitch=None):
    """Over a rectangle whose walls end at H. kinds: gable (ridge along x), front (ridge along z), hip, shed (high at the back), flat."""
    tr = st['tiles']; ms = METRES[SHINGLE]; layer, tint = coat; e = .14; Q = d.quad; cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    if kind == 'flat':
        p = g.uniform(.35, .95); c = CONCRETE if st['modern'] else layer; [Side(d, a, b, n).slab(0., math.hypot(b[0] - a[0], b[1] - a[1]), H, H + p, -.18, .0, layer, tint, False, 'bs') for a, b, n in (((x0, z1), (x1, z1), (0, 1)), ((x1, z1), (x1, z0), (1, 0)), ((x1, z0), (x0, z0), (0, -1)), ((x0, z0), (x0, z1), (-1, 0)))]
        Q((x0, H + .04, z1), (x1, H + .04, z1), (x1, H + .04, z0), (x0, H + .04, z0), PAVE, (1.7, 1.62, 1.5)); [Side(d, b, a, (-n[0], -n[1])).rect(.18, math.hypot(b[0] - a[0], b[1] - a[1]) - .18, H, H + p, layer, tint, .18, None, True) for a, b, n in (((x0, z1), (x1, z1), (0, 1)), ((x1, z1), (x1, z0), (1, 0)), ((x1, z0), (x0, z0), (0, -1)), ((x0, z0), (x0, z1), (-1, 0)))]
        r = g.random(); y = H + .04
        if r < .5: X, Z = g.uniform(x0 + 1.2, x1 - 1.2), g.uniform(z0 + 1., z1 - 1.); d.box(X - .9, X + .9, y + .5, y + .56, Z - .55, Z + .55, GLASS, (0, .2, 1), False); d.beam((X - .8, y + 1.1, Z - .5), (X + .8, y + 1.1, Z - .5), .22, PAINT, (1.6, 1.6, 1.56)); [d.beam((X + a, y, Z + b), (X + a, y + .5, Z + b), .02, IRON) for a in (-.8, .8) for b in (-.5, .5)]
        if r > .35 and x1 - x0 > 5: pergola(d, x0 + .4, x0 + min(4.6, x1 - x0 - .8), z0 + .4, z1 - .4, y, g)
        if r > .6: washing(Side(d, (x0 + .5, z1 - 1.2), (x1 - .5, z1 - 1.2), (0, 1)), 0., x1 - x0 - 1., y + 1.7, 0., g)
        return H + p
    sx, sz = (x1 - x0) / 2, (z1 - z0) / 2; k = pitch or g.uniform(.40, .52)
    if kind == 'shed':
        rise = 2 * sz * .30; a = [(x0 - .2, H + e - .06, z1 + over), (x1 + .2, H + e - .06, z1 + over), (x1 + .2, H + e + rise, z0), (x0 - .2, H + e + rise, z0)]; l = math.hypot(2 * sz + over, rise); w = 2 * sx + .4; Q(*a, SHINGLE, tr, [(0, 0), (w / ms, 0), (w / ms, -l / ms), (0, -l / ms)])
        [Q(*(q if sg > 0 else q[::-1]), layer, tint) for sg, X in ((1, x1), (-1, x0)) for q in ([(X, H, z1), (X, H, z0), (X, H + rise, z0), (X, H + .01, z1)],)]; Q((x1, H, z0), (x0, H, z0), (x0, H + rise, z0), (x1, H + rise, z0), layer, tint); Q((x0 - .2, H - .02, z1 + over), (x1 + .2, H - .02, z1 + over), a[1], a[0], PLANK, (1.1, 1., .9)); return H + rise
    along_x = kind != 'front'; A, C = (sx, sz) if along_x else (sz, sx); W3 = (lambda u, y, w: (cx + u, y, cz + w)) if along_x else (lambda u, y, w: (cx + w, y, cz - u)); rise = (C + over) * k; top = H + rise; Ao, Co = A + (over if kind == 'hip' else st['verge']), C + over; r = max(.05, Ao - Co) if kind == 'hip' else Ao; sl = math.hypot(Co, rise)
    for sg in (-1, 1): Q(W3(-Ao * sg, H + e, Co * sg), W3(Ao * sg, H + e, Co * sg), W3(r * sg, top + e, 0), W3(-r * sg, top + e, 0), SHINGLE, tr, [(-Ao / ms, 0), (Ao / ms, 0), (r / ms, -sl / ms), (-r / ms, -sl / ms)]); Q(W3(-Ao * sg, H - .02, Co * sg), W3(Ao * sg, H - .02, Co * sg), W3(Ao * sg, H + e, Co * sg), W3(-Ao * sg, H + e, Co * sg), PLANK, (1.1, 1., .9))
    if kind == 'hip':
        k_ = Ao - r; sh = math.hypot(k_, rise)
        for sg in (-1, 1): d.tri(W3(sg * Ao, H + e, Co * sg), W3(sg * Ao, H + e, -Co * sg), W3(sg * r, top + e, 0), SHINGLE, tr, [(-Co / ms, 0), (Co / ms, 0), (0, -sh / ms)]); Q(W3(sg * Ao, H - .02, Co * sg), W3(sg * Ao, H - .02, -Co * sg), W3(sg * Ao, H + e, -Co * sg), W3(sg * Ao, H + e, Co * sg), PLANK, (1.1, 1., .9))
    else:
        m = METRES[layer]
        for sg in (-1, 1):
            d.tri(W3(sg * A, H, C * sg), W3(sg * A, H, -C * sg), W3(sg * A, top - .02, 0), layer, tint, [(-C / m, 0), (C / m, 0), (0, -rise / m)])
            for tg in (-1, 1): a, b = W3(sg * Ao, H - .04, Co * tg), W3(sg * Ao, top - .04, 0); a2, b2 = W3(sg * Ao, H + e, Co * tg), W3(sg * Ao, top + e, 0); Q(*((a, b, b2, a2) if sg * tg < 0 else (b, a, a2, b2)), BLOCK if st['verge'] < .1 else PLANK, STUCCO if st['verge'] < .1 else (1.1, 1., .9))
            if C > 2.6 and g.random() < .6: s_ = Side(d, W3(sg * A, 0, C * sg)[::2], W3(sg * A, 0, -C * sg)[::2], unit(np.array(W3(sg, 0, 0)) - np.array(W3(0, 0, 0)))[[0, 2]]); s_.rect(C - .34, C + .34, H + rise * .22, H + rise * .22 + .9, GLASS, lit_(g), .03, HALF_); s_.slab(C - .46, C + .46, H + rise * .22 - .12, H + rise * .22, 0., .10, BLOCK, STUCCO)
    Q(W3(-Ao, H - .02, -Co), W3(Ao, H - .02, -Co), W3(Ao, H - .02, Co), W3(-Ao, H - .02, Co), PLANK, (.9, .84, .76))
    # ridge tiles, a gutter with its pipe, chimneys with a little roof, an aerial
    for i in np.arange(-r, r - .2, 2.1): d.beam(W3(i, top + e + .02, 0), W3(min(r, i + 2.12), top + e + .035, 0), .10, SHINGLE, np.array(tr) * g.uniform(.85, 1.1))
    zinc = st['zinc']; [d.beam(W3(-Ao + .05, H + .06, sg * (Co + .06)), W3(Ao - .05, H + .03, sg * (Co + .06)), .062, PAINT, zinc) for sg in (-1, 1)]
    for _ in range(int(g.integers(1, 3))):
        u, w = g.uniform(-.7, .7) * max(.2, r), g.uniform(-.55, .55) * C; y = top - abs(w) * k; p = np.array(W3(u, 0, w)); d.box(p[0] - .27, p[0] + .27, y - .2, y + 1.05, p[2] - .27, p[2] + .27, layer, tint, False, 'xXzZ'); d.box(p[0] - .34, p[0] + .34, y + 1.05, y + 1.12, p[2] - .34, p[2] + .34, BLOCK, STUCCO, True, 'xXzZY'); d.box(p[0] - .20, p[0] + .20, y + 1.12, y + 1.34, p[2] - .20, p[2] + .20, BLOCK, (.35, .33, .31), True, 'xXzZ'); d.box(p[0] - .36, p[0] + .36, y + 1.34, y + 1.42, p[2] - .36, p[2] + .36, SHINGLE, tr)
    if g.random() < .45: u = g.uniform(-.8, .8) * r; p = np.array(W3(u, top, 0)); d.beam(p, p + (0, 1.9, 0), .018, IRON); [d.beam(p + (-.45, 1.5 + i * .16, 0), p + (.45, 1.5 + i * .16, 0), .008, IRON) for i in range(3)]
    if g.random() < .30 and along_x: u = g.uniform(-.7, .7) * r; p = np.array(W3(u, H + e + rise * .35, Co * .65)); d.box(p[0] - .62, p[0] + .62, p[1] - .05, p[1] + .95, p[2] - .9, p[2] + .12, layer, tint, False, 'xXZ'); s_ = Side(d, (p[0] - .62, p[2] + .12), (p[0] + .62, p[2] + .12), (0, 1)); s_.rect(.22, 1.02, p[1] + .12, p[1] + .84, GLASS, lit_(g), .02, HALF_); [d.quad(*(q if sg > 0 else q[::-1]), SHINGLE, tr) for sg in (-1, 1) for q in ([(p[0] + sg * .76, p[1] + .86, p[2] + .3), (p[0] + sg * .76, p[1] + .86, p[2] - 1.3), (p[0], p[1] + 1.32, p[2] - 1.3), (p[0], p[1] + 1.32, p[2] + .3)],)]; d.tri((p[0] - .62, p[1] + .93, p[2] + .12), (p[0] + .62, p[1] + .93, p[2] + .12), (p[0], p[1] + 1.30, p[2] + .12), layer, tint)
    return top
def pergola(d, x0, x1, z0, z1, y, g, h_=2.4):
    """Posts, beams, and a vine that has taken it over."""
    for X in np.linspace(x0, x1, max(2, int((x1 - x0) / 2.6) + 1)): [d.beam((X, y - .3, Z), (X, y + h_, Z), .06, PLANK, (1.1, .95, .8), False) for Z in (z0, z1)]
    for Z in (z0, z1): d.beam((x0 - .2, y + h_, Z), (x1 + .2, y + h_, Z), .06, PLANK, (1.1, .95, .8), False)
    [d.beam((X, y + h_ + .1, z0 - .3), (X, y + h_ + .1, z1 + .3), .035, PLANK, (1.1, .95, .8)) for X in np.arange(x0, x1 + .1, .55)]; dye = BLOOM[g.integers(5)] if g.random() < .6 else (.3, .3, .3); n = max(1, int((x1 - x0) / 1.5))
    for i in range(n): a, b = x0 + (x1 - x0) * i / n - .15, x0 + (x1 - x0) * (i + 1) / n + .15; q = [(a, y + h_ + .22 + g.uniform(-.05, .1), z1 + .2), (b, y + h_ + .22 + g.uniform(-.05, .1), z1 + .2), (b, y + h_ + .24, z0 - .2), (a, y + h_ + .24, z0 - .2)]; k = [(0, 0), (1, 0), (1, 1), (0, 1)]; d.quad(*q, LEAF, dye, k, False); d.quad(*q[::-1], LEAF, np.array(dye) * .6, k, False); hang = g.uniform(.3, 1.1); s = [(a, y + h_ - hang, z1 + .22), (b, y + h_ - hang * g.uniform(.5, 1.), z1 + .22), (b, y + h_ + .2, z1 + .22), (a, y + h_ + .2, z1 + .22)]; d.quad(*s, LEAF, dye, k, True)
def creeper(sd, u0, u1, H, g):
    """Bougainvillea or ivy up a wall."""
    dye = BLOOM[g.integers(3)] if g.random() < .7 else (.3, .3, .3); n = int(g.integers(4, 9)); mid = g.uniform(u0, u1)
    for i in range(n): t = i / n; w = g.uniform(.7, 1.7) * (1.2 - .5 * t); u = np.clip(mid + g.normal(0, .5 + .9 * t), u0 + .4, u1 - .4); v = t * H * .92; k = [(0, 0), (1, 0), (1, 1), (0, 1)]; o = g.uniform(.10, .30); A = sd.at; sd.d.quad(A(u - w / 2, v, .06), A(u + w / 2, v, o), A(u + w / 2, v + H / n * 1.6, o), A(u - w / 2, v + H / n * 1.6, .08), LEAF, dye, k, False); sd.d.quad(A(u - w / 2, v + .1, o + .08), A(u + w / 2, v + .1, .05), A(u + w / 2, v + H / n * 1.5, .06), A(u - w / 2, v + H / n * 1.5, o), LEAF, dye, k, True)


# ---- a house
TRADES = [('PEKARA', 0, (1.5, .95, .35)), ('KONOBA', 2, (1.1, .25, .2)), ('LJEKARNA', 4, (.35, 1.2, .6)), ('KAVANA', 2, (.5, .3, .2)), ('TRGOVINA', 0, (.3, .8, 1.2)), ('MODA', 1, (.25, .25, .28)), ('RIBARNICA', 2, (.3, .8, 1.3)), ('SLADOLED', 0, (1.4, .8, 1.)), ('VINOTEKA', 2, (.7, .16, .24)), ('CVJEĆARNA', 1, (.5, 1.1, .4)), ('KNJIŽARA', 1, (.3, .42, .30)),
          ('PIZZERIA', 2, (1.2, .3, .2)), ('SUVENIRI', 1, (.4, .9, 1.)), ('FRIZER', 1, (.9, .9, .95)), ('MESNICA', 0, (1.3, .25, .25)), ('OPTIKA', 1, (.3, .5, .9)), ('POŠTA', 1, (1.5, 1.2, .2)), ('BANKA', 1, (.2, .35, .6)), ('RESTORAN', 2, (.8, .6, .3)), ('CAFFE BAR', 2, (.35, .25, .2)), ('TURIST BIRO', 1, (.3, .8, 1.1)), ('VOĆE I POVRĆE', 0, (.5, 1.1, .3))]
SIGNS = [t[0] for t in TRADES] + ['SUPERMARKET', 'GALERIJA', 'ZLATARNA', 'SAMOPOSLUGA', 'ŠKOLA', 'VATROGASCI', 'POLICIJA', 'GRADSKA VIJEĆNICA', 'KINO', 'TRŽNICA',
         'BENZINSKA POSTAJA', 'AUTOPRAONICA', 'OPĆA BOLNICA', 'HITNA POMOĆ', 'HOTEL MAESTRAL', 'HOTEL JADRAN', 'HOTEL PINIJA', 'HOTEL GALEB', 'HOTEL BURA', 'AUTO SALON', 'MOTORI I MJENJAČI', 'LIMARIJA', 'LAKIRNICA', 'GUME I NAPLATCI', 'TUNING STUDIO', 'VUČNA SLUŽBA',
         'TVORNICA CEMENTA', 'BRODOGRADILIŠTE', 'HIDROELEKTRANA', 'VJETROELEKTRANA', 'SOLARNA ELEKTRANA', 'TVORNICA RIBE', 'SKLADIŠTE', 'PILANA', 'ZADRUGA', 'VINARIJA', 'KAMENOLOM', 'TRAFOSTANICA', 'P', 'RABLJENI AUTI', 'NOVI AUTI', 'ULJARA']
assert len(SIGNS) == 64
def styles(g, kind):
    modern = kind in ('modern', 'villa'); stone = kind in ('stone', 'farm', 'barn'); return dict(dye=SHUTTERS[g.integers(len(SHUTTERS))], shutter=not modern or g.random() < .3, frame=not modern and g.random() < .8, flowers=.10 if modern else .22, grille=.0 if modern else .3, tiles=TILE[g.integers(len(TILE))], zinc=[(.42, .24, .15), (.55, .56, .56), (.30, .17, .12)][g.integers(3)], verge=.05 if stone and g.random() < .7 else .34, modern=modern,
        axis=g.uniform(3., 3.6) if modern else g.uniform(2.3, 3.3), sill=g.uniform(.82, 1.02), h=1.35 if modern else g.uniform(1.15, 1.45), w=g.uniform(.6, .95) if modern else g.uniform(.40, .52), attic=1. if modern else g.choice([.62, .8, 1.]), door=g.uniform(1.0, 1.35), blind=.28)
def shopfront(d, sd, floor_, g, trade=None, wide=None):
    """The ground floor as a shop: returns the holes in its wall and draws what fills them."""
    name, sort, dye = trade or TRADES[g.integers(len(TRADES))]; L = sd.L; m = .55; top = min(2.75, floor_ - .55); door = g.choice([0, 1]); w = .55; holes = []; du = m + w if door else L - m - w; holes.append((du - w, du + w, 0., top, .28)); a, b = (du + w + .32, L - m) if door else (m, du - w - .32)
    n = max(1, int((b - a) / 3.4)); e = (b - a) / n
    for i in range(n): p, q = a + i * e + .1, a + (i + 1) * e - .1; holes.append((p, q, .48, top, .22)); sd.rect(p, q, .48, top, SHOP, (.95, sort * .1, g.random()), -.22, [(p - a, 0.), (q - a, 0.), (q - a, -(top - .48)), (p - a, -(top - .48))]); sd.slab(p - .06, q + .06, .40, .48, -.05, .10, BLOCK, STUCCO)
    sd.rect(du - w, du + w, 0., top, SHOP, (.95, sort * .1, g.random()), -.28, [(0., 0.), (2 * w, 0.), (2 * w, -top), (0., -top)]); c = np.array(dye) * .5; [sd.slab(*q, -.28, -.20, PAINT, c, True) for q in ((du - w, du - w + .08, 0., top), (du + w - .08, du + w, 0., top), (du - w, du + w, 0., .22), (du - w, du + w, 2.12, 2.2))]
    v = top + .20; W_ = min(L - 1.0, g.uniform(3., 4.6)); plate(sd, name, (a + b) / 2 if b - a > W_ else L / 2, v, W_)
    if g.random() < .72: awning(sd, a - .1, b + .1, top + .12, g.uniform(1., 1.6), np.clip(np.array(dye) * 1.1, .15, 1.6))
    if name == 'LJEKARNA': u = L - .5; sd.slab(u - .05, u + .05, 3.3, 4.1, .15, .95, PAINT, (.25, 1.5, .6), False); sd.slab(u - .05, u + .05, 3.55, 3.85, .0, 1.1, PAINT, (.25, 1.5, .6), False)
    fz_ = sd.at(0, 0, 1.)[2]; X_ = lambda u: sd.at(u, 0, 0)[0]; spot_(d, 0, X_(du), 0., fz_ - .1, 0., 1.); [spot_(d, 1, X_(u), 0., fz_ + .25, 0., -1.) for u in np.arange(a + .8, b - .5, 2.1)]
    # what stands on the pavement before it
    z = sd.at(0, 0, 1.6)[2]; cx = lambda u: sd.at(u, 0, 0)[0]
    if sort == 2:
        for i, u in enumerate(np.arange(a + .7, b - .4, 1.9)): zz = z + g.uniform(-.1, .35); y = d.height(cx(u), zz); table(d, cx(u), zz, y, g, .36, int(g.integers(2, 4)), (1.2, 1.18, 1.1), np.clip(np.array(dye) * 1.2, .2, 1.6) if i % 2 == 0 and not False else None, True); d.solid(cx(u) - .3, cx(u) + .3, y, y + .75, zz - .3, zz + .3) if False else None
    elif name in ('VOĆE I POVRĆE', 'TRGOVINA', 'CVJEĆARNA', 'SUVENIRI', 'RIBARNICA'):
        for u in np.arange(a + .3, b - .6, .95):
            y = d.height(cx(u), z - .9); spot_(d, 4, cx(u) + .4, y, z + .15, 0., -1.) if g.random() < .4 else None; d.box(cx(u), cx(u) + .85, y + .45, y + .62, z - 1.3, z - .75, PLANK, (1.4, 1.1, .8)); [d.box(cx(u) + .05 + .2 * i, cx(u) + .22 + .2 * i, y + .62, y + .62 + g.uniform(.05, .14), z - 1.25, z - .8, PAINT, [(1.5, .3, .15), (1.5, 1.1, .2), (.4, 1., .25), (1.4, .65, .15)][g.integers(4)]) for i in range(4)]; d.box(cx(u) + .05, cx(u) + .8, y, y + .45, z - 1.2, z - .85, PLANK, (.9, .7, .5))
    elif g.random() < .5: pot(d, cx(du + (w + .45 if door == 0 else -w - .45) * (-1)), z - 1.2, g)
    return holes
def facade(d, sd, floors, fl, H, base, g, st, coat, front=False, door=None, shop=False, open_=lambda u, v: True, balc=0.):
    """Windows in the rhythm of the wall, one axis under the other. door: metres along the wall."""
    L = sd.L; holes = []; k = max(1, int(round(L / st['axis']))); axes = [L * (i + .5) / k for i in range(k)]; skip = {i for i in range(k) if g.random() < st['blind'] and not front}
    if door is not None:
        i = int(np.argmin([abs(a - door) for a in axes])); axes[i] = door                     # nothing stands in the way of the door
    for j in range(floors):
        y = j * fl; low = j == 0
        if low and shop: holes += shopfront(d, sd, fl, g, shop if isinstance(shop, tuple) else None); continue
        French = (balc > 0 and j > 0 and g.random() < balc); w0 = st['w'] * (1. if j < floors - 1 or floors < 3 else st['attic']); v0 = y + st['sill']; v1 = v0 + st['h'] * (1. if j < floors - 1 or floors < 3 else st['attic'])
        for i, u in enumerate(axes):
            if low and door is not None and abs(u - door) < .01:
                w, top = st['door'] / 2, 2.25 + (.4 if fl > 2.9 and g.random() < .5 else 0.); holes.append((u - w, u + w, 0., top, .20)); door_(sd, u, w, top, g, st); continue
            if i in skip or u - w0 < .35 or u + w0 > L - .35 or not open_(u, v0): continue
            if low and door is not None and abs(u - door) < st['door'] / 2 + w0 + .3: continue
            if French and (st['modern'] or abs(i - (k - 1) / 2) < 1.01): holes.append((u - w0 * 1.15, u + w0 * 1.15, y + .06, v1, .17)); sd.rect(u - w0 * 1.15, u + w0 * 1.15, y + .06, v1, GLASS, lit_(g), -.17, HALF_); continue
            holes.append((u - w0, u + w0, v0, v1, .17)); window_(sd, u, w0, v0, v1, g, st)
        if French:
            if st['modern']: balcony(sd, L / 2, L / 2 - .15, y + .05, g.uniform(1.3, 1.8), g, st, g.random() < .35)
            else: w = min(L / 2 - .2, st['axis'] * .5 + g.uniform(.2, 1.)); balcony(sd, axes[k // 2] if k % 2 else L / 2, w, y + .05, g.uniform(.8, 1.15), g, st)
        elif j > 0 and g.random() < .30: aircon(sd, np.clip(axes[g.integers(k)] + st['axis'] * .5, .6, L - .6), v0 - .75)
    wall_(sd, H, base, holes, coat)
def block(d, x0, x1, z0, z1, floors, fl, g, st, coat, base, roof_, y0=0., front=True, door=None, shop=False, balc=(0., 0., 0., 0.), attic=.45, open_=None):
    """Four walls and a roof. y0 is where this block's floor lies."""
    H = floors * fl + attic; sub = Dom.__new__(Dom); sub.__dict__.update(d.__dict__); sub.o = d.o + np.array([0., y0, 0.]); sub.w = d.w + np.array([0., y0, 0.]); sub.q = {}
    C_ = [(x0, z1), (x1, z1), (x1, z0), (x0, z0)]; N_ = [(0, 1), (1, 0), (0, -1), (-1, 0)]
    for f in range(4):
        sd = Side(sub, C_[f], C_[(f + 1) % 4], N_[f])
        def clear_(u, v, sd=sd, f=f):                                                 # is the window above the ground outside, and nothing built against it?
            p = sd.at(u, 0., .8); return sub.height(p[0], p[2]) < v - .15 and (open_ is None or open_(f, p[0], p[2], v + y0))
        facade(sub, sd, floors, fl, H, base + y0, g, st, coat, f == 0 and front, None if door is None or f else door - x0, shop if f == 0 else False, clear_, balc[f])
    top = roof(sub, x0, x1, z0, z1, H, g, st, roof_, coat); sub.done(); d.solid(x0, x1, y0 - base, y0 + H + .4, z0, z1); return H, top
def door_level(x, z, a, c, yaw):
    """Where along the front the door can be: the most level spot, and the height of the ground before it."""
    u = np.linspace(-a + 1.1, a - 1.1, 7); ca, sa = math.cos(yaw), math.sin(yaw); y = ground(x + ca * u + sa * (c + .9), z - sa * u + ca * (c + .9)); y2 = ground(x + ca * u + sa * (c + 2.2), z - sa * u + ca * (c + 2.2)); slope = np.abs(y2 - y) + .35 * np.abs(np.gradient(y)) + .05 * np.abs(u); k = int(np.argmin(slope)); return float(u[k]), float(max(y[k], y2[k] - .25))
def house(S_, D_, x, y, z, yaw, a, c, floors, g, base, kind=None, shop=False, door=0., row=False):
    """Half sizes a along the front and c deep, y the threshold. kinds: stone, plaster, town, palace, modern, villa, farm."""
    kind = kind or g.choice(['stone', 'plaster', 'town', 'modern'], p=[.32, .34, .22, .12]); st = styles(g, kind); d = Dom(S_, D_, x, y, z, yaw); coat = COATS['stone' if kind in ('stone', 'farm') else 'modern' if st['modern'] else 'plaster'][g.integers(0, 4 if st['modern'] else 5 if kind in ('stone', 'farm') else 10)]
    if kind == 'palace': coat = COATS['stone'][[0, 1, 4][g.integers(3)]]
    coat = (coat[0], tuple(np.array(coat[1]) * g.uniform(.92, 1.06))); fl = dict(stone=2.75, farm=2.65, plaster=2.9, town=3.05, palace=3.7, modern=2.9, villa=3.0)[kind]; st.update(axis=g.uniform(2.3, 3.3), sill=g.uniform(.82, 1.02), h=g.uniform(1.15, 1.45), w=g.uniform(.40, .52), attic=g.choice([.62, .8, 1.]), door=g.uniform(1.0, 1.35), blind=.30)
    if kind == 'palace': st.update(axis=g.uniform(2.9, 3.6), h=1.95, w=.56, door=1.7, frame=True, blind=.12)
    if st['modern']: st.update(axis=g.uniform(3., 3.8), h=1.35, w=g.uniform(.6, .95), blind=.25, attic=1.)
    r = g.random(); shape = roof_ = None; floor_ = lambda px, pz: d.height(px, pz)
    roof_ = 'flat' if st['modern'] and r < .55 else g.choice(['gable', 'hip', 'front'], p=[.50, .32, .18]) if not row else 'gable'; b = [(.45 if kind != 'stone' else .25), .12, .12, .12] if floors > 1 and not row else [.4, 0, 0, 0]
    if st['modern']: b = [.95, .15, .3, .15]
    if kind == 'palace': b = [.8, 0, 0, 0]
    H = 0.; wing = not row and not shop and kind != 'palace' and a > 4.2 and g.random() < .55
    if wing:                                                                          # a lower part to one side, set back or forward
        sg = 1 if g.random() < .5 else -1; w = g.uniform(2.6, a * .85); xa, xb = (-a, a - w) if sg > 0 else (-a + w, a); lx0, lx1 = (a - w, a) if sg > 0 else (-a, -a + w); f2 = max(1, floors - int(g.integers(1, 3))); z1 = c - g.uniform(.4, 1.4) if g.random() < .6 else c; z0 = -c + g.uniform(0., 1.4); door = float(np.clip(door, xa + 1., xb - 1.))
        H, top = block(d, xa, xb, -c, c, floors, fl, g, st, coat, base, roof_, 0., True, door, shop, b); st2 = dict(st, blind=.3); H2, _ = block(d, lx0, lx1, z0, z1, f2, fl, g, st2, coat if g.random() < .6 else COATS['stone'][g.integers(5)], base, 'flat' if st['modern'] or (f2 < floors and g.random() < .35) else g.choice(['shed', 'front', 'gable'], p=[.3, .35, .35]), 0., False, None, False, [.2, 0, 0, 0], .4, lambda f, px, pz, v: f != (3 if sg > 0 else 1))
    else: H, top = block(d, -a, a, -c, c, floors, fl, g, st, coat, base, roof_, 0., True, None if shop else door, shop, b)
    fr = Side(d, (-a, c), (a, c), (0, 1)); near = True
    # steps where the threshold lies above the ground, and a bench, pots, a creeper, a satellite dish
    if not shop:
        spot_(d, 0, door, floor_(door, c + 1.4), c + 1.4, 0., 1.); spot_(d, 8, door + (1.5 if door < 0 else -1.5), floor_(door + (1.5 if door < 0 else -1.5), c + .3), c + .26, 0., 1.) if g.random() < .18 else None
        gy = min(floor_(door, c + .5), floor_(door, c + 1.3)); n = max(1, int(math.ceil(max(.16, -gy) / .18))); wd = st['door'] / 2 + .35
        for i in range(n): zz = c + .30 * (n - i); d.box(door - wd, door + wd, gy - .4, -.02 - .18 * i if i else -.02, c - .02, c + .34 + .30 * i, BLOCK, STUCCO, True, 'xXYZ')
        if n > 3: d.solid(door - wd, door + wd, gy - .4, -.02, c, c + .3 * n)
        for _ in range(int(g.integers(0, 5))): u = g.uniform(-a + .4, a - .4); pot(d, u, c + g.uniform(.35, .6), g) if abs(u - door) > wd + .3 else None
        if g.random() < .3: u = float(np.clip(door + (1.6 if door < 0 else -1.6), -a + .8, a - .8)); gy = floor_(u, c + .4); [spot_(d, 3, u + e, gy, c + .34, 0., 1.) for e in (-.36, .36)]; d.box(u - .75, u + .75, gy + .40, gy + .46, c + .12, c + .52, PLANK, (1.1, .9, .7)); [d.box(u + e - .05, u + e + .05, gy - .1, gy + .40, c + .16, c + .48, BLOCK, STUCCO) for e in (-.6, .6)]
    if g.random() < .30: creeper(fr, a * .1, 2 * a - .3, min(H, 5.5), g)
    for sd in (Side(d, (a, c), (a, -c), (1, 0)), Side(d, (-a, -c), (-a, c), (-1, 0))):
        if row or wing: break
        if g.random() < .2: creeper(sd, .4, 2 * c - .4, min(H, 6.), g)
        if floors > 1 and g.random() < .18: washing(sd, .6, 2 * c - .6, fl + .75, .38, g); [sd.slab(u, u + .03, fl + .72, fl + .78, 0., .42, IRON, (1, 1, 1)) for u in (.6, 2 * c - .6)]
    zp = g.uniform(.25, .5); [fr.slab(u - .045, u + .045, -base, H, .0, .10, PAINT, st['zinc'], True) for u in ([.22] if g.random() < .5 else [2 * a - .22])]
    if g.random() < .35: u = g.uniform(.6, 2 * a - .6); v = H - .55; q = [fr.at(u + math.cos(t) * .34, v + math.sin(t) * .34 + .1 * math.cos(t) * 0, .34 + .10 * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 9)]; [d.tri(q[i], q[i + 1], fr.at(u, v, .22), PAINT, (1.4, 1.4, 1.36), None, True) for i in range(8)]; d.beam(fr.at(u, v - .1, 0.), fr.at(u, v, .24), .02, IRON)
    if kind == 'palace':
        for j in range(1, floors + 1): fr.slab(-.08, 2 * a + .08, j * fl - .12, j * fl + .06, 0., .14, BLOCK, (1.22, 1.18, 1.1), False)
        fr.slab(-.12, 2 * a + .12, H - .22, H, 0., .34, BLOCK, (1.22, 1.18, 1.1), False)
    if kind in ('villa', 'farm') or (kind == 'stone' and not row and not shop and g.random() < .25):
        px = float(np.clip(door, -a + 2.2, a - 2.2)); gy = floor_(px, c + 2.); 
        if abs(gy) < .7: pergola(d, px - 2.1, px + 2.1, c + .5, c + 3.6, gy, g); table(d, px + .8, c + 2.1, gy, g, .5, 4)
    d.done(); return H


def natpisi(part, size=1024):
    """The two sheets of lettering: thirty-two plates each, two to a row."""
    im = Image.new('RGB', (size * 2, size * 2), (24, 26, 30)); d = ImageDraw.Draw(im); W_, H_ = size, size // 8; F = ['C:/Windows/Fonts/' + f for f in ('georgiab.ttf', 'bahnschrift.ttf', 'constanb.ttf', 'arialbd.ttf', 'trebucbd.ttf')]
    LOOK = [((28, 60, 48), (238, 220, 170)), ((122, 26, 28), (250, 236, 214)), ((244, 240, 230), (40, 44, 52)), ((22, 54, 96), (240, 244, 250)), ((58, 38, 24), (240, 206, 140)), ((236, 186, 60), (40, 30, 18)), ((34, 36, 40), (246, 246, 244)), ((226, 232, 230), (150, 30, 34)), ((38, 92, 110), (244, 246, 240))]
    for k in range(32):
        n = part * 32 + k
        if n >= len(SIGNS): break
        text = SIGNS[n]; x, y = k % 2 * W_, k // 2 * H_; h_ = zlib.crc32(text.encode()); bg, ink = LOOK[h_ % len(LOOK)]; face = F[(h_ >> 8) % len(F)]
        if text == 'LJEKARNA': bg, ink = (236, 244, 238), (16, 128, 62)
        if text in ('OPĆA BOLNICA', 'HITNA POMOĆ'): bg, ink = (244, 246, 248), (24, 70, 150)
        if text in ('P',): bg, ink = (20, 72, 160), (250, 250, 250)
        if text in ('BENZINSKA POSTAJA', 'AUTOPRAONICA'): bg, ink = (20, 86, 92), (250, 214, 90)
        if text.startswith('HOTEL'): bg, ink = (246, 243, 236), (34, 52, 70)
        if text in ('AUTO SALON', 'NOVI AUTI', 'RABLJENI AUTI', 'TUNING STUDIO'): bg, ink = (22, 24, 30), (240, 244, 248)
        d.rectangle((x, y, x + W_, y + H_), bg); d.rectangle((x + 8, y + 8, x + W_ - 9, y + H_ - 9), outline=tuple(int(a * .55 + b * .45) for a, b in zip(bg, ink)), width=5); z = 118; font = lambda z: ImageFont.truetype(face, z)
        while d.textlength(text, font(z)) > W_ - 90: z -= 3
        gap = 0 if len(text) > 9 else 10
        if gap: w = sum(d.textlength(c, font(z)) for c in text) + gap * (len(text) - 1); px = x + (W_ - w) / 2; [None for _ in ()]; 
        if gap and w < W_ - 80:
            for c in text: d.text((px, y + H_ / 2 - 4), c, ink, font(z), 'lm'); px += d.textlength(c, font(z)) + gap
        else: d.text((x + W_ / 2, y + H_ / 2 - 4), text, ink, font(z), 'mm')
    return np.asarray(im.resize((size, size), Image.LANCZOS), np.float32) / 255
