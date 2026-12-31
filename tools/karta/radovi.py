# What the yards of dvorista.py are for, run by gradnja.py after dom.py and before the towns: filling stations, hotels, clinics, works,
# schools, the industrial quarters where cars are sold and mended, windmills, a power line, and the dam. Every yard lies level; its road
# passes in front (z = +c). stands: where cars are parked. services: where the player stops for a trade.
YARDS = json.load(open(W + '/yards.json', encoding='utf-8')); stands, services = [], []; LINE = (1.75, 1.75, 1.7); YELLOW = (1.7, 1.15, .1); CONC = (1.7, 1.66, 1.58)
class Yard(Dom):
    def __init__(self, q, reach=5200., far=420.):
        self.S_ = Site(q['x'], q['y'], q['z'], reach=reach); self.D_ = Site(q['x'], q['y'], q['z'], reach=far); self.P_ = Site(q['x'], q['y'], q['z'], reach=150.); super().__init__(self.S_, self.D_, 0., 0., 0., q['yaw']); self.a, self.c_ = q['a'], q['c']; self.p = Dom(self.P_, self.P_, 0., 0., 0., q['yaw']); placed_.append((q['x'], q['z'], q['a'] + .5, q['c'] + .5, q['yaw'])); self.g = np.random.default_rng(int(abs(q['x'] * 7 + q['z'])) % 99991)
    def world(self, x, z, y=0.): p = self.turn(np.array([x, y, z])); return [round(float(self.w[0] + p[0]), 2), round(float(self.w[1] + y), 2), round(float(self.w[2] + p[2]), 2)]
    def stand(self, x, z, face, sale=0): stands.append([*self.world(x, z), round(self.yaw + face, 4), sale])              # face: where the nose points, 0 along +x of the yard
    def line(self, x0, x1, z0, z1, c=LINE): self.p.quad((x0, .022, z1), (x1, .022, z1), (x1, .022, z0), (x0, .022, z0), PAINT, c)
    def bays(self, x0, x1, z0, z1, along=True, w=2.6, full=.6, sale=0):
        """A row of parking bays with their lines; some of them are taken."""
        n = int(abs(x1 - x0) / w)
        for i in range(n + 1): self.line(x0 + i * w - .06, x0 + i * w + .06, z0, z1)
        for i in range(n):
            if self.g.random() < full: self.stand(x0 + (i + .5) * w + self.g.normal(0, .08), (z0 + z1) / 2 + self.g.normal(0, .15), math.pi / 2 * (1 if self.g.random() < .5 else -1) * -1. + self.g.normal(0, .02), sale)
    def lamp(self, x, z, h_=6.2, two=False):
        self.beam((x, -.2, z), (x, h_, z), .07, PAINT, (.55, .56, .57), False)
        for sg in ((-1, 1) if two else (1,)): self.beam((x, h_, z), (x + sg * 1.3, h_ + .15, z), .045, PAINT, (.55, .56, .57)); self.box(x + sg * .8, x + sg * 1.5, h_ + .08, h_ + .16, z - .13, z + .13, LAMP, (.6, .55, .45), False); lights.append(self.world(x + sg * 1.15, z, h_))
        self.solid(x - .12, x + .12, -.2, h_, z - .12, z + .12)
    def hedge(self, x0, x1, z0, z1, h_=.9, dye=(.3, .3, .3)):
        for sd in (Side(self, (x0, z1), (x1, z1), (0, 1)), Side(self, (x1, z1), (x1, z0), (1, 0)), Side(self, (x1, z0), (x0, z0), (0, -1)), Side(self, (x0, z0), (x0, z1), (-1, 0))):
            n = max(1, int(sd.L / 2.2)); [self.quad(sd.at(sd.L * i / n, -.1), sd.at(sd.L * (i + 1) / n, -.1), sd.at(sd.L * (i + 1) / n, h_), sd.at(sd.L * i / n, h_), LEAF, dye, [(.3, .3), (.7, .3), (.7, .7), (.3, .7)], False) for i in range(n)]
        self.quad((x0, h_, z1), (x1, h_, z1), (x1, h_, z0), (x0, h_, z0), LEAF, dye, [(.3, .3), (.7, .3), (.7, .7), (.3, .7)], False)
    def fence(self, pts, h_=1.9, c=(.30, .31, .32)):
        for a, b in zip(pts, pts[1:]):
            l = math.hypot(b[0] - a[0], b[1] - a[1]); n = max(1, int(l / 2.6)); A, B = np.array([a[0], 0, a[1]]), np.array([b[0], 0, b[1]])
            for i in range(n): p, q = A + (B - A) * i / n, A + (B - A) * (i + 1) / n; e = l / n; uv = [(0, 0), (e, 0), (e, -1), (0, -1)]; up = np.array([0, h_, 0]); self.quad(p, q, q + up, p + up, RAIL, c, uv, True); self.quad(q, p, p + up, q + up, RAIL, c, uv, True); self.beam(p, p + up * 1.03, .035, IRON)
            m = (A + B) / 2; w = self.turn(m); solid(self.w[0] + w[0], self.w[1] + h_ / 2, self.w[2] + w[2], l / 2, h_ / 2, .08, self.yaw - math.atan2(b[1] - a[1], b[0] - a[0]))
    def finish(self): self.done(); self.p.done(); done(self.S_); done(self.D_); done(self.P_); pads.append([self.w[0], self.w[2], math.hypot(self.a, self.c_) + 2., 0])
def hall(d, x0, x1, z0, z1, H, tint, sign=None, doors=(), open_=(), gable_=True, layer=None, signw=6., g=None):
    """A works hall with its front at z1. doors: (middle, half width, height) with roller shutters; open_: the same, but one can drive in."""
    layer = SHEET if layer is None else layer; fr = Side(d, (x0, z1), (x1, z1), (0, 1)); holes = [(m - w - x0, m + w - x0, 0., t, .25) for m, w, t in (*doors, *open_)]; wall_(fr, H, .4, holes, (layer, tint))
    for m, w, t in doors: fr.rect(m - w - x0, m + w - x0, 0., t, ROLLER, (1.1, 1.12, 1.14), -.2, [(0, 0), (2 * w, 0), (2 * w, -t), (0, -t)])
    for a, b, n in (((x1, z1), (x1, z0), (1, 0)), ((x1, z0), (x0, z0), (0, -1)), ((x0, z0), (x0, z1), (-1, 0))): sd = Side(d, a, b, n); sd.rect(0, sd.L, -.4, H, layer, tint); [sd.rect(u, u + 1.6, H - 1.3, H - .5, GLASS, (.6, .2, 1.), .03, HALF_) for u in np.arange(1.2, sd.L - 2., 3.2)]
    fr.rect(0, fr.L, -.4, .5, CONCRETE, CONC, .03) if not holes else [fr.rect(a, b, -.4, .5, CONCRETE, CONC, .03) for a, b in zip([0.] + [h_[1] for h_ in sorted(holes)], [h_[0] for h_ in sorted(holes)] + [fr.L])]
    k = .16; cx = (x0 + x1) / 2
    if gable_:
        rise = (x1 - x0) / 2 * k + .2; top = H + rise
        for sg in (-1, 1): q = [(cx + sg * (cx - x0 + .3) * 1., H, z1 + .3), (cx + sg * (cx - x0 + .3), H, z0 - .3), (cx, top, z0 - .3), (cx, top, z1 + .3)]; q = q if sg > 0 else [q[1], q[0], q[3], q[2]]; l = math.hypot(cx - x0 + .3, rise); L_ = z1 - z0 + .6; d.quad(*q, SHEET, np.array(tint) * .8, [(0, 0), (L_, 0), (L_, -l), (0, -l)])
        for z, sg in ((z1, 1), (z0, -1)): d.tri((cx - sg * (cx - x0), H, z), (cx + sg * (cx - x0), H, z), (cx, top - .04, z), layer, tint, [(0, 0), (x1 - x0, 0), ((x1 - x0) / 2, -rise)])
    else: d.quad((x0 - .1, H + .5, z1 + .1), (x1 + .1, H + .5, z1 + .1), (x1 + .1, H + .5, z0), (x0 - .1, H + .5, z0), PAVE, (1.5, 1.45, 1.4)); [Side(d, a, b, n).slab(-.1, math.hypot(b[0] - a[0], b[1] - a[1]) + .1, H - .1, H + .9, -.1, .12, PAINT, (.5, .52, .55), False) for a, b, n in (((x0, z1), (x1, z1), (0, 1)), ((x1, z1), (x1, z0), (1, 0)), ((x1, z0), (x0, z0), (0, -1)), ((x0, z0), (x0, z1), (-1, 0)))]
    if sign: plate(fr, sign, fr.L / 2, H - .1 if not gable_ else H - .95, min(signw, fr.L - .6), .16 if gable_ else .18)
    if open_:                                                                        # the inside: floor, back wall, a lift, shelves, light
        for m, w, t in open_:
            i0, i1, zb = m - w - .8, m + w + .8, max(z0 + .3, z1 - 9.5); c = (1.5, 1.48, 1.42)
            for q, l in ((((i0, 0, zb), (i1, 0, zb), (i1, H - .2, zb), (i0, H - .2, zb)), CONCRETE), (((i0, 0, z1 - .25), (i0, 0, zb), (i0, H - .2, zb), (i0, H - .2, z1 - .25)), CONCRETE), (((i1, 0, zb), (i1, 0, z1 - .25), (i1, H - .2, z1 - .25), (i1, H - .2, zb)), CONCRETE), (((i0, H - .2, zb), (i1, H - .2, zb), (i1, H - .2, z1 - .25), (i0, H - .2, z1 - .25)), SHEET)): d.quad(*q, l, c)
            band = [(.16, .33, .36), (.30, .36, .20), (.42, .22, .12), (.20, .26, .38)][d.g.integers(4)]                # oil paint to the height of the chest, as in every workshop
            for q in (((i0, 0, zb + .012), (i1, 0, zb + .012), (i1, 1.42, zb + .012), (i0, 1.42, zb + .012)), ((i0 + .012, 0, z1 - .25), (i0 + .012, 0, zb), (i0 + .012, 1.42, zb), (i0 + .012, 1.42, z1 - .25)), ((i1 - .012, 0, zb), (i1 - .012, 0, z1 - .25), (i1 - .012, 1.42, z1 - .25), (i1 - .012, 1.42, zb))): d.quad(*q, PAINT, band)
            for x in np.linspace(i0 + 1., i1 - 1., 3): d.box(x - .08, x + .08, H - .42, H - .34, zb + 1., z1 - 1., LAMP, (.62, .62, .6), False)
            d.box(i0 + .2, i1 - .2, .86, .92, zb + .05, zb + .65, PLANK, (1., .8, .6)); [d.box(x, x + .5, .92, .92 + d.g.uniform(.15, .5), zb + .1, zb + .5, PAINT, [(1.3, .15, .12), (.15, .3, .7), (.3, .32, .34), (1.4, 1., .15)][d.g.integers(4)]) for x in np.arange(i0 + .4, i1 - .8, .75)]; d.box(i0 + .3, i1 - .3, 1.5, 2.6, zb + .01, zb + .05, PAINT, (.35, .37, .40)); [d.beam((x, 1.6 + .1 * (int(x * 7) % 5), zb + .08), (x, 2.3, zb + .08), .02, IRON) for x in np.arange(i0 + .5, i1 - .4, .22)]
    d.solid(x0, x1, -.4, H, z0, z0 + .3); d.solid(x0, x0 + .3, -.4, H, z0, z1); d.solid(x1 - .3, x1, -.4, H, z0, z1); e = x0
    for m, w, t in sorted(open_): d.solid(e, m - w, -.4, H, z1 - .3, z1); e = m + w
    d.solid(e, x1, -.4, H, z1 - .3, z1)
def tyres(d, x, z, n): [lathe(d.D, [(.20, .22 * i), (.32, .02 + .22 * i), (.33, .11 + .22 * i), (.32, .20 + .22 * i), (.20, .22 + .22 * i)], PAINT, 12, (.05, .05, .055), x=d.turn(np.array([x, 0, z]))[0] + d.o[0], z=d.turn(np.array([x, 0, z]))[2] + d.o[2]) for i in range(n)]
def tank(d, x, z, r, y0, y1, layer=CONCRETE, tint=CONC, cone=0., near=False): p = d.turn(np.array([x, 0., z])); s = d.D if near else d.S; lathe(s, [(r, y0), (r, y1)] + ([(.1, y1 + cone)] if cone else [(r * 1.04, y1), (r * 1.04, y1 + .4), (.05, y1 + .5)]), layer, 20, tint, x=p[0], z=p[2]); d.solid(x - r * .8, x + r * .8, y0, y1, z - r * .8, z + r * .8)
def container(d, x, z, turn, c, y=0.):
    h_ = 2.6; L, w = (6.05, 1.22) if turn == 0 else (1.22, 6.05); L, w = (3.03, 1.22) if turn == 0 else (1.22, 3.03)
    for a, b, n in (((x - L, z + w), (x + L, z + w), (0, 1)), ((x + L, z + w), (x + L, z - w), (1, 0)), ((x + L, z - w), (x - L, z - w), (0, -1)), ((x - L, z - w), (x - L, z + w), (-1, 0))): sd = Side(d, a, b, n); sd.rect(0, sd.L, y + .12, y + h_, SHEET, c); [sd.slab(u, u + .12, y, y + h_, 0., .04, PAINT, np.array(c) * .7, True) for u in (0., sd.L - .12)]
    d.quad((x - L, y + h_, z + w), (x + L, y + h_, z + w), (x + L, y + h_, z - w), (x - L, y + h_, z - w), SHEET, np.array(c) * .9); d.solid(x - L, x + L, y, y + h_, z - w, z + w)


def benzin(q):
    d = Yard(q); g = d.g; H = 5.1; d.box(-9., 9., H, H + .75, -2.5, 8.5, PAINT, (.10, .46, .50), False); d.box(-9.05, 9.05, H + .28, H + .46, -2.55, 8.55, LAMP, (.55, .46, .22), False); [d.box(x - .8, x + .8, H - .05, H, z - .25, z + .25, LAMP, (.62, .6, .56), False) for x in (-6., -2., 2., 6.) for z in (0., 3., 6.)]
    for x in (-5.5, 5.5):
        d.box(x - 2.3, x + 2.3, 0., .16, 2.4, 3.6, CONCRETE, CONC); d.box(x - .22, x + .22, 0., H, 2.8, 3.2, PAINT, (1.5, 1.5, 1.46), False); d.solid(x - 2.3, x + 2.3, 0., 1.7, 2.4, 3.6)
        for e in (-1.4, 1.4): d.box(x + e - .42, x + e + .42, .16, 1.75, 2.72, 3.28, PAINT, (1.5, 1.5, 1.46)); d.box(x + e - .40, x + e + .40, 1.2, 1.62, 2.70, 3.30, PAINT, (.05, .06, .07)); d.box(x + e - .43, x + e + .43, 1.75, 2.0, 2.70, 3.30, PAINT, (.10, .46, .50)); [d.beam((x + e + .3 * s_, 1.1, z), (x + e + .3 * s_, .5, z + .06 * t), .022, PAINT, (.05, .05, .05)) for s_ in (-1, 1) for z, t in ((2.68, -1), (3.32, 1))]
        for z in (.6, 5.4): lights.append(d.world(x, z, H - .1))
    x0, x1, z0, z1 = -8., 5., -12.5, -6.; fr = Side(d, (x0, z1), (x1, z1), (0, 1)); holes = shopfront(d, fr, 3.8, g, ('TRGOVINA', 0, (.10, .9, 1.))); st = styles(g, 'modern'); wall_(fr, 4., .4, holes, (PAINT, (1.5, 1.5, 1.46))); [Side(d, a, b, n).rect(0, math.hypot(b[0] - a[0], b[1] - a[1]), -.4, 4., PLASTER, (1.72, 1.7, 1.62)) for a, b, n in (((x1, z1), (x1, z0), (1, 0)), ((x1, z0), (x0, z0), (0, -1)), ((x0, z0), (x0, z1), (-1, 0)))]; roof(d, x0, x1, z0, z1, 4., g, st, 'flat', (PAINT, (.10, .46, .50))); d.solid(x0, x1, -.4, 4.6, z0, z1)
    hall(d, 9., 15., -12.5, -5., 4., (1.3, 1.4, 1.45), 'AUTOPRAONICA', (), ((12., 1.9, 3.3),), False, None, 5.)
    tx, tz = -18.5, 11.; d.box(tx - .9, tx + .9, 0., 6.6, tz - .16, tz + .16, PAINT, (.10, .46, .50), False); d.solid(tx - .9, tx + .9, 0., 6.6, tz - .16, tz + .16)
    for sg in (-1, 1): sd = Side(d, (tx - .9 * sg, tz + .16 * sg), (tx + .9 * sg, tz + .16 * sg), (0, sg)); plate(sd, 'BENZINSKA POSTAJA', .9, 5.9, 1.72, .02); [sd.rect(.2, 1.6, 1.4 + i * 1.1, 2.2 + i * 1.1, PAINT, (.04, .05, .06), .02) or [sd.rect(.75 + j * .26, .93 + j * .26, 1.55 + i * 1.1, 2.05 + i * 1.1, LAMP, (.65, .30, .06), .03) for j in range(3)] for i in range(4)]
    d.bays(-19., -11., -12.5, -7.5, full=.5); d.stand(-5.5, .7, 0.) if g.random() < .7 else None; d.stand(5.2, 5.3, math.pi) if g.random() < .6 else None; [d.lamp(x, 12.6) for x in (-13., 15.)]; d.hedge(-20.5, 20., -13.9, -13.2, 1.2); spot_(d, 5, -5.5 + 1.6, 0., 1.9, 0., 1.); services.append(dict(kind='benzin', at=d.world(0., 5.), yaw=d.yaw)); d.finish(); finds.append(dict(name='Benzinska', x=round(q['x'], 1), z=round(q['z'], 1), r=24, note='Benzinlik'))
def big(d, x0, x1, z0, z1, floors, tint, g, balc=False, dark=(.5, .55, .6), first=None):
    """A block of the twentieth century: slabs, glass, and on hotels a balcony for every room."""
    H = floors * 3.
    for f, (a, b, n) in enumerate((((x0, z1), (x1, z1), (0, 1)), ((x1, z1), (x1, z0), (1, 0)), ((x1, z0), (x0, z0), (0, -1)), ((x0, z0), (x0, z1), (-1, 0)))):
        sd = Side(d, a, b, n); k = max(1, round(sd.L / 3.)); e = sd.L / k / 3.; lo = 0.
        if first and f == 0: lo = 3.; sd.rect(0., sd.L, 0., 3., SHOP, (1., first * .1, g.random()), -.4, [(0, 0), (sd.L, 0), (sd.L, -3.), (0, -3.)]); [sd.slab(u - .2, u + .2, 0., 3., -.4, 0., CONCRETE, CONC, False) for u in np.linspace(.2, sd.L - .2, max(2, int(sd.L / 6)))]; sd.slab(0, sd.L, 2.9, 3.1, -.4, 0., CONCRETE, CONC, False)
        sd.rect(0., sd.L, lo, H, FRONT, tint, 0., [(0, -lo), (3. * k, -lo), (3. * k, -H), (0, -H)]); sd.rect(0., sd.L, -1.4, 0., CONCRETE, CONC, .02)
        if balc and f in (0, 2):
            for j in range(1, floors):
                y = j * 3.
                if y < lo: continue
                sd.slab(.1, sd.L - .1, y - .14, y + .04, 0., 1.5, CONCRETE, CONC, False); c = (0., .2, 1.) if balc == 2 else (1.6, 1.6, 1.55); sd.rect(.1, sd.L - .1, y + .04, y + 1.05, GLASS if balc == 2 else RAIL, c, 1.46, [(0, 0), (sd.L - .2, 0), (sd.L - .2, -1), (0, -1)]); A = sd.at; [sd.d.quad(A(sd.L * i / k - .05, y, 0.), A(sd.L * i / k - .05, y, 1.5), A(sd.L * i / k - .05, y + 2.86, 1.5), A(sd.L * i / k - .05, y + 2.86, 0.), PLASTER, tint, None, True) or sd.d.quad(A(sd.L * i / k + .05, y, 1.5), A(sd.L * i / k + .05, y, 0.), A(sd.L * i / k + .05, y + 2.86, 0.), A(sd.L * i / k + .05, y + 2.86, 1.5), PLASTER, tint, None, True) for i in range(0, k + 1)]
                for i in range(k):
                    if g.random() < .16: washing(sd, sd.L * i / k + .4, sd.L * (i + 1) / k - .4, y + 1.35, 1.35, g)
                    if g.random() < .25: table(d, *(A(sd.L * (i + .5) / k, 0, .8))[[0, 2]], y + .04, g, .3)
    d.quad((x0, H, z1), (x1, H, z1), (x1, H, z0), (x0, H, z0), PAVE, (1.6, 1.55, 1.45)); [Side(d, a, b, n).slab(-.1, math.hypot(b[0] - a[0], b[1] - a[1]) + .1, H - .1, H + .7, -.1, .16, CONCRETE, CONC, False) for a, b, n in (((x0, z1), (x1, z1), (0, 1)), ((x1, z1), (x1, z0), (1, 0)), ((x1, z0), (x0, z0), (0, -1)), ((x0, z0), (x0, z1), (-1, 0)))]
    for _ in range(4): x, z = g.uniform(x0 + 2, x1 - 2), g.uniform(z0 + 2, z1 - 2); d.box(x - 1., x + 1., H, H + g.uniform(1., 2.2), z - .8, z + .8, SHEET, (1.3, 1.32, 1.34), False)
    d.solid(x0, x1, -1.4, H + .7, z0, z1); return H
def bolnica(q, small=False):
    d = Yard(q); g = d.g; a, c = d.a, d.c_; w = (1.72, 1.74, 1.72); H = big(d, -a + 5., a - 5., -c + 3., -c + 16., 3 if small else 7, w, g); fr = Side(d, (-a + 5., -c + 16.), (a - 5., -c + 16.), (0, 1))
    if not small: big(d, a - 20., a - 6., -c + 16., -c + 34., 4, w, g); d.box(-6., 6., H + .75, H + .85, -c + 5., -c + 15., PAVE, (.9, 1., 1.1), False); [d.box(*b, H + .86, H + .9, *e, PAINT, LINE, False) for b, e in (((-2., -1.3), (-c + 7.5, -c + 12.5)), ((1.3, 2.), (-c + 7.5, -c + 12.5)), ((-1.3, 1.3), (-c + 9.6, -c + 10.4)))]
    plate(fr, 'OPĆA BOLNICA', fr.L * .42, H - .3 if small else H + .9, 8. if small else 13., .22); zc = -c + 16.; d.box(-13., 0., 3.4, 3.8, zc, zc + 6.5, CONCRETE, CONC, False); [d.box(x - .2, x + .2, 0, 3.4, zc + 5.6, zc + 6., PAINT, w, False) for x in (-12.4, -.6)]; sd = Side(d, (-13., zc + 6.5), (0., zc + 6.5), (0, 1)); plate(sd, 'HITNA POMOĆ', 6.5, 3.85, 6., .02); fr.rect(a - 5. - 13. + .5, a - 5. - .5, 0., 3., SHOP, (1., .1, .4), .06, [(0, 0), (12, 0), (12, -3), (0, -3)])
    [spot_(d, 0, x, 0., zc + 1.6, 0., 1.) for x in (a - 15., a - 9.)]; [spot_(d, 8, x, 0., zc + .5, 0., 1.) for x in (3., 6.)]; d.stand(-9., zc + 3., 0., 2); d.stand(-3.6, zc + 3.2, math.pi, 2); d.bays(-a + 2., a - (24. if not small else 3.), c - 8., c - 3., full=.62); d.hedge(-a + 1., a - 1., c - 1.6, c - .9, .7) if False else None; [d.lamp(x, c - 9.5, 6.5, True) for x in np.linspace(-a + 8, a - 8, 3)]; d.hedge(-a + .6, -a + 1.4, -c + 2., c - 4., 1.3); [pot(d, x, zc + .7, g) for x in (2., 3.4, 5.)]; d.finish(); finds.append(dict(name='Bolnica', x=round(q['x'], 1), z=round(q['z'], 1), r=40, note='Hastane'))
def hotel(q, name, k):
    d = Yard(q); g = d.g; a, c = d.a, d.c_; tint = [(1.78, 1.76, 1.70), (1.70, 1.56, 1.34), (1.62, 1.70, 1.72), (1.74, 1.50, 1.36)][k % 4]; f = int(g.integers(5, 8)); H = big(d, -a + 3., a - 9., -6., 6., f, tint, g, 1 + k % 2, first=2); fr = Side(d, (-a + 3., 6.), (a - 9., 6.), (0, 1)); plate(fr, name, fr.L / 2, H + .85, 12., .22); d.box(-6., 4., 3.2, 3.5, 6., 10.5, CONCRETE, CONC, False); [d.box(x - .18, x + .18, 0., 3.2, 9.8, 10.2, PAINT, tint, False) for x in (-5.5, 3.5)]; big(d, a - 9., a - 1., -8., 2., 2, tint, g, first=2)
    [spot_(d, 0, x, 0., 7.4, 0., 1.) for x in (-3., 1.)]
    # the pool lies behind, towards the water
    x0, x1, z0, z1 = -a + 6., a - 14., -c + 2.5, -10.; d.box(x0 - .5, x1 + .5, .0, .12, z0 - .5, z1 + .5, BLOCK, WHITE, False, 'xXzZY'); d.quad((x0, .13, z1), (x1, .13, z1), (x1, .13, z0), (x0, .13, z0), PAINT, (.22, 1.25, 1.45)); d.solid(x0, x1, -.3, .5, z0, z1)
    for i, x in enumerate(np.arange(x0 + 1., x1 - 1., 3.1)): parasol(d, x, z1 + 1.9, 0., [(.25, .9, 1.3), (1.5, .5, .2)][k % 2]); [d.box(x + e - .32, x + e + .32, .28, .34, z1 + 1., z1 + 2.8, PAINT, (1.6, 1.58, 1.5)) or d.quad((x + e - .32, .34, z1 + 2.8), (x + e + .32, .34, z1 + 2.8), (x + e + .32, .85, z1 + 3.3), (x + e - .32, .85, z1 + 3.3), PAINT, (1.6, 1.58, 1.5), None, True) for e in (-.85, .85)]
    d.bays(-a + 2., a - 2., c - 7., c - 2., full=.6); [d.lamp(x, c - 8.4) for x in (-a + 9, a - 9)]; [pot(d, x, 6.8, g) for x in np.linspace(-a + 5, a - 11, 7)]; d.hedge(-a + .5, a - .5, -c + .6, -c + 1.4, 1.1, BLOOM[1]); d.finish(); finds.append(dict(name=name.title(), x=round(q['x'], 1), z=round(q['z'], 1), r=34, note='Otel'))
def trgovina(q):
    d = Yard(q); g = d.g; a, c = d.a, d.c_; hall(d, -a + 2., a - 2., -c + 1., -2., 5.2, (1.45, 1.46, 1.44), None, (), (), False); fr = Side(d, (-a + 2., -2.), (a - 2., -2.), (0, 1)); L = fr.L; fr.rect(L * .18, L * .82, .1, 3.4, SHOP, (1., 0., .37), .05, [(0, 0), (L * .64, 0), (L * .64, -3.3), (0, -3.3)]); fr.slab(L * .14, L * .86, 3.5, 3.8, 0., 2.6, PAINT, (1.3, .16, .12), False); plate(fr, 'SUPERMARKET', L / 2, 4.0, 11., .2); [d.box(x - .12, x + .12, 0, 3.5, .3, .54, PAINT, (1.5, 1.5, 1.5), False) for x in (-L * .34, L * .34)]
    for z in (6., 11.): d.bays(-a + 3., a - 3., z, z + 5., full=.55)
    [spot_(d, 0, x, 0., -.8, 0., 1.) for x in (-3., 0., 3.)]
    d.box(a - 8., a - 4., 2., 2.1, 2., 4.2, SHEET, (.4, .6, .7), False); [d.box(a - 7.6 + i * .3, a - 7.2 + i * .3, .3, 1., 2.3, 3.9, RAIL, (.5, .5, .52)) for i in range(9)]; [d.lamp(x, 16.4, 7., True) for x in (-14., 14.)]; [d.box(x, x + 1.3, 0., 1.4, -.9, -.1, PAINT, [(.12, .4, .2), (.2, .3, .6), (1.2, .9, .1)][i]) for i, x in enumerate((-a + 3., -a + 4.5, -a + 6.))]; d.finish(); finds.append(dict(name='Supermarket', x=round(q['x'], 1), z=round(q['z'], 1), r=30, note='Market'))
def parking(q):
    d = Yard(q); a, c = d.a, d.c_
    for z in (-c + .8, -.5): d.bays(-a + 2., a - 2., z, z + 4.9, full=.7)
    [d.lamp(x, -c + .3, 5.5) for x in (-a + 6, a - 6)]; x = a - 1.; d.beam((x, 0, c - 1.), (x, 3., c - 1.), .04, IRON); [plate(Side(d, (x - 1.4 * s_, c - 1. + .05 * s_), (x + 1.4 * s_, c - 1. + .05 * s_), (0, s_)), 'P', 1.4, 2.7, 2.7, .02) for s_ in (-1, 1)]; d.hedge(-a + .5, a - 3., -c + .1, -c + .6, .8); d.finish()
def hala(q, name, k):
    d = Yard(q); g = d.g; a, c = d.a, d.c_; t = [(1.2, 1.1, .85), (.55, .75, .60), (.60, .70, .95), (1.35, 1.34, 1.3), (1.2, .55, .42)][k % 5]; hall(d, -a + 1.5, 6., -c + 1., 2., 5.6, t, name, ((-10., 2., 3.8), (0., 2., 3.8))); st = styles(g, 'modern'); block(d, 7.5, a - 1., -c + 2., -1., 1, 3., g, st, COATS['plaster'][k % 10], .5, 'flat', 0., True, a - 5.); d.bays(7., a - 1., 2.5, 7.5, full=.6)
    for _ in range(7): x, z = g.uniform(-a + 2, 3.), g.uniform(3.6, 8.); y = 0.; [d.box(x - .6, x + .6, y + .75 * i, y + .75 * i + .7, z - .45, z + .45, PLANK, (1.3, 1., .7)) for i in range(int(g.integers(1, 4)))]; d.solid(x - .6, x + .6, 0, 1.4, z - .45, z + .45)
    if k % 3 == 0: container(d, -a + 5., c - 3., 0, (.3, .5, .9)); 
    if name in ('VINARIJA', 'ULJARA'): [tank(d, 8.6 + 2.4 * i, -c + .2, 1., 0., 4.4, PAINT, (1.4, 1.42, 1.45), .8) for i in range(3)]
    d.lamp(5., c - 1.4); d.finish(); finds.append(dict(name=name.title(), x=round(q['x'], 1), z=round(q['z'], 1), r=22, note='İşletme'))
def skola(q):
    d = Yard(q); g = d.g; a, c = d.a, d.c_; big(d, -a + 2., 4., -c + 2., -c + 14., 3, (1.66, 1.44, 1.08), g); fr = Side(d, (-a + 2., -c + 14.), (4., -c + 14.), (0, 1)); plate(fr, 'ŠKOLA', fr.L / 2, 6.1, 5., .16); d.box(-14., -9., 3., 3.3, -c + 14., -c + 17., CONCRETE, CONC, False); x0, x1, z0, z1 = 7., a - 2., -c + 3., c - 9.                                     # and the yard where they play
    d.p.quad((x0, .015, z1), (x1, .015, z1), (x1, .015, z0), (x0, .015, z0), PAINT, (.30, .48, .36)); [d.line(*b) for b in ((x0, x1, z0, z0 + .1), (x0, x1, z1 - .1, z1), (x0, x0 + .1, z0, z1), (x1 - .1, x1, z0, z1), (x0, x1, (z0 + z1) / 2 - .05, (z0 + z1) / 2 + .05))]
    for z, s_ in ((z0 + .5, 1), (z1 - .5, -1)): m = (x0 + x1) / 2; d.beam((m, 0, z), (m, 3.4, z), .07, PAINT, (.3, .32, .35)); d.box(m - .9, m + .9, 2.9, 3.95, z + s_ * .9, z + s_ * .95, PAINT, (1.6, 1.6, 1.6)); t = np.linspace(0, 6.283, 9); [d.beam((m + math.cos(u) * .23, 3.05, z + s_ * 1.3 + math.sin(u) * .23), (m + math.cos(v) * .23, 3.05, z + s_ * 1.3 + math.sin(v) * .23), .015, PAINT, (1.6, .4, .1)) for u, v in zip(t, t[1:])]
    d.fence([(x0 - .6, z1 + .8), (x1 + 1., z1 + .8), (x1 + 1., z0 - .6)], 2.6); d.bays(-a + 2., 4., c - 7., c - 2., full=.5); d.lamp(5., c - 8.); d.finish(); finds.append(dict(name='Škola', x=round(q['x'], 1), z=round(q['z'], 1), r=30, note='Okul'))
def lattice(d, x, z, H, w=2.4, arms=(.70, .84, .97), reach_=5.2, turn=0.):
    """A pylon: four legs that lean together, braces, three pairs of arms. Returns the points where the wires hang."""
    ct, st = math.cos(turn), math.sin(turn); P = lambda a, y, b: (x + ct * a + st * b, y, z - st * a + ct * b); k = [0., .28, .5, .68, .84, 1.]; at_ = lambda t: w * (1 - .86 * t) + .12
    for t0, t1 in zip(k, k[1:]):
        r0, r1 = at_(t0), at_(t1)
        for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1)): d.beam(P(a * r0, H * t0 - (.6 if t0 == 0 else 0), b * r0), P(a * r1, H * t1, b * r1), .075, IRON, (1.3, 1.32, 1.35), False)
        for (a, b), (e, f) in (((1, 1), (1, -1)), ((1, -1), (-1, -1)), ((-1, -1), (-1, 1)), ((-1, 1), (1, 1))): d.beam(P(a * r0, H * t0, b * r0), P(e * r1, H * t1, f * r1), .035, IRON, (1.3, 1.32, 1.35), False); d.beam(P(e * r0, H * t0, f * r0), P(a * r1, H * t1, b * r1), .035, IRON, (1.3, 1.32, 1.35), False)
    out = []
    for t in arms:
        for s_ in (-1, 1): y = H * t; r = at_(t); tip = P(s_ * reach_, y + .15, 0); [d.beam(P(s_ * r, y + dy, b * r), tip, .045, IRON, (1.3, 1.32, 1.35), False) for b in (-1, 1) for dy in (0., 1.1)]; d.beam(tip, P(s_ * reach_, y - 1.3, 0), .06, PAINT, (.35, .22, .16)); out.append(P(s_ * reach_, y - 1.35, 0))
    d.solid(x - w, x + w, -1., 3., z - w, z + w); return out
def trafo(q):
    d = Yard(q); g = d.g; a, c = d.a, d.c_; d.fence([(-3., c - 1.), (-a + .8, c - 1.), (-a + .8, -c + .8), (a - .8, -c + .8), (a - .8, c - 1.), (3., c - 1.)], 2.4)
    for x in (-10., 0., 10.):
        d.box(x - 1.9, x + 1.9, .3, 2.9, -4., -1.8, PAINT, (.50, .54, .54), False); d.box(x - 2.3, x + 2.3, 0., .3, -4.4, -1.4, CONCRETE, CONC, False); [d.box(x - 1.8 + i * .3, x - 1.7 + i * .3, .5, 2.6, -4.7, -4., PAINT, (.45, .48, .48)) for i in range(13)]; d.solid(x - 2.3, x + 2.3, 0., 3., -4.7, -1.4)
        for e in (-1.2, 0., 1.2): [d.box(x + e - .13 + .03 * (i % 2), x + e + .13 - .03 * (i % 2), 2.9 + i * .12, 3.0 + i * .12, -3.03 + .03 * (i % 2), -2.77 - .03 * (i % 2), PAINT, (.36, .20, .14)) for i in range(10)]; d.beam((x + e, 4.1, -2.9), (x + e, 6.9, -8.), .02, IRON)
    for x in (-15., -5., 5., 15.): d.beam((x, 0, -8.), (x, 7.6, -8.), .13, IRON, (1.3, 1.32, 1.35), False)
    d.beam((-15., 7.2, -8.), (15., 7.2, -8.), .12, IRON, (1.3, 1.32, 1.35), False); [d.box(x - .1, x + .1, 6.2, 7.1, -8.1, -7.9, PAINT, (.36, .20, .14)) for x in np.arange(-13.2, 14., 1.2)]; hall(d, 8., a - 2., 2., c - 3., 3.4, (1.5, 1.5, 1.44), 'TRAFOSTANICA', ((12., 1., 2.3),), (), False, PLASTER, 5.); d.lamp(-a + 3, c - 3.); d.finish(); GRID.append((q['x'], q['z'])); finds.append(dict(name='Trafostanica', x=round(q['x'], 1), z=round(q['z'], 1), r=22, note='Elektrik'))
def cement(q):
    d = Yard(q, 9000., 520.); g = d.g; a, c = d.a, d.c_
    for i in range(6): tank(d, -a + 9. + i % 3 * 10.6, -c + 8. + i // 3 * 10.8, 5., -.5, 26., CONCRETE, CONC); 
    d.box(-a + 4., -a + 36., 26.4, 30., -c + 6., -c + 20., SHEET, (1.1, 1.12, 1.1), False); sd = Side(d, (-a + 4., -c + 20.), (-a + 36., -c + 20.), (0, 1)); plate(sd, 'TVORNICA CEMENTA', 16., 26.7, 20., .12)
    # the tower of the preheater: floor over floor in a steel frame, cyclones between them
    X, Z = 6., -c + 14.
    for j in range(7): y = 5. + j * 6.; d.box(X - 7., X + 7., y - .2, y, Z - 7., Z + 7., CONCRETE, CONC, False); [tank(d, X + e, Z + f, 2.1, y + .5, y + 4.2, PAINT, (1.1, 1.08, 1.), -1.4) if False else lathe(d.S, [(.5, y + .2), (2.0, y + 2.2), (2.0, y + 4.8), (.4, y + 5.2)], PAINT, 12, (1.1, 1.06, .98), x=d.turn(np.array([X + e, 0, Z + f]))[0], z=d.turn(np.array([X + e, 0, Z + f]))[2]) for e, f in ((-3.2, 0.), (3.2, 1.5))]; Side(d, (X - 7., Z + 7.), (X + 7., Z + 7.), (0, 1)).rect(0, 14., y, y + 1.05, RAIL, (1.4, 1.1, .1), 0.)
    for e in (-6.8, 0., 6.8):
        for f in (-6.8, 6.8): d.beam((X + e, -.5, Z + f), (X + e, 47., Z + f), .28, CONCRETE, CONC, False)
    d.solid(X - 7., X + 7., -.5, 47., Z - 7., Z + 7.); p, r = d.turn(np.array([X + 7., 7.5, Z])), d.turn(np.array([a - 12., 4., Z + 3.])); d.S.tube([p, r], 2.1, IRON, 18, (1.2, .85, .7)); [d.box(x - 1.6, x + 1.6, 0., 4.4, Z - 2., Z + 5., CONCRETE, CONC, False) for x in (18., 32., 46.)]; hall(d, a - 14., a - 2., Z - 8., Z + 10., 12., (1.0, 1.04, 1.08), None, ((a - 8., 3., 6.),)); d.solid(X + 7., a - 12., 0., 8., Z, Z + 3.)
    tank(d, 22., -c + 6., 2.6, -.5, 62., CONCRETE, CONC); [lathe(d.S, [(2.66, 40. + i * 5.), (2.66, 42.5 + i * 5.)], PAINT, 20, (1.5, .22, .16), x=d.turn(np.array([22., 0, -c + 6.]))[0], z=d.turn(np.array([22., 0, -c + 6.]))[2]) for i in range(4)]; smoke.append([*d.world(22., -c + 6., 63.), 5.])
    # belts climb from the raw store to the silos
    for p, r in (((-a + 20., 27., -c + 21.), (-20., 4., c - 14.)), ((X, 30., Z + 7.), (-8., 4., c - 16.))):
        n = 6; A, B = np.array(p), np.array(r); s_ = unit(np.cross(B - A, (0, 1, 0))) * 1.3; up = np.array([0, 2.4, 0]); [d.quad(*q_, SHEET, (1.2, 1.2, 1.15)) for q_ in ((A + s_, B + s_, B + s_ + up, A + s_ + up), (B - s_, A - s_, A - s_ + up, B - s_ + up), (A + s_ + up, B + s_ + up, B - s_ + up, A - s_ + up), (B + s_, A + s_, A - s_, B - s_))]
        for t in (.3, .6, .85): m = A + (B - A) * t; [d.beam((m[0] + e, -.5, m[2]), (m[0] + e * .5, m[1], m[2]), .14, IRON, (1.2, 1.2, 1.2), False) for e in (-1.6, 1.6)]
    hall(d, -30., -2., c - 24., c - 10., 9., (1.25, 1.2, 1.05), None, ((-16., 3.4, 6.),)); st = styles(g, 'modern'); block(d, 8., 30., c - 22., c - 12., 3, 3., g, st, COATS['modern'][3], .6, 'flat', 0., True, 14.); d.bays(6., 34., c - 9., c - 4., full=.7); [container(d, a - 10., c - 18. + i * 3., 0, t_) for i, t_ in enumerate(((.9, .3, .2), (.25, .5, .8), (.3, .6, .4)))]; d.fence([(-a + 1., c - 1.5), (-a + 1., -c + 1.), (a - 1., -c + 1.), (a - 1., c - 1.5)], 2.2); [d.lamp(x, c - 2.6, 8., True) for x in (-20., 20.)]; d.finish(); finds.append(dict(name='Tvornica cementa', x=round(q['x'], 1), z=round(q['z'], 1), r=62, note='Fabrika'))
def sanayi(q, zone):
    """The quarter where cars live: sold on the left, mended in a row at the back, painted, shod and tuned on the right."""
    d = Yard(q); g = d.g; a, c = d.a, d.c_; zb = -c + 1.5; zf = -c + 14.; bay = lambda m: ((m, 2.35, 3.7),)
    def trade(kind, x, z=None, out=0.): services.append(dict(kind=kind, zone=zone, at=d.world(x, zf - 4.6 if z is None else z), yaw=round(d.yaw - math.pi / 2 + out, 4)))
    # new cars behind glass, the best of them on the apron
    x0, x1 = -a + 2., -a + 32.; H = 6.4; fr = Side(d, (x0, -6.), (x1, -6.), (0, 1)); rt = Side(d, (x1, -6.), (x1, -26.), (1, 0)); [sd.rect(0, sd.L, .12, 4.9, SHOP, (1., .3, .3 + i * .2), 0., [(0, 0), (sd.L, 0), (sd.L, -4.8), (0, -4.8)]) or [sd.slab(u - .05, u + .05, .0, 4.9, -.05, .08, PAINT, (.12, .13, .15), False) for u in np.linspace(.05, sd.L - .05, int(sd.L / 3.))] for i, sd in enumerate((fr, rt))]; [sd.slab(-.2, sd.L + .2, 4.9, H, -.3, .5, PAINT, (.10, .11, .13), False) for sd in (fr, rt)]
    for A, B, n in (((x1, -26.), (x0, -26.), (0, -1)), ((x0, -26.), (x0, -6.), (-1, 0))): Side(d, A, B, n).rect(0, math.hypot(B[0] - A[0], B[1] - A[1]), -.4, H, SHEET, (1.4, 1.42, 1.45))
    d.quad((x0 - .3, H, -5.6), (x1 + .3, H, -5.6), (x1 + .3, H, -26.), (x0 - .3, H, -26.), PAVE, (1.4, 1.4, 1.4)); d.solid(x0, x1, -.4, H, -26., -6.); plate(fr, 'AUTO SALON', 12., 5.15, 9., .53); plate(rt, 'NOVI AUTI', 8., 5.15, 6., .53)
    for i, (x, z) in enumerate(((-a + 7., 1.5), (-a + 13.5, 1.5), (-a + 20., 1.5), (-a + 26.5, 1.5), (-a + 7., 9.), (-a + 13.5, 9.), (-a + 20., 9.), (-a + 26.5, 9.))): d.box(x - 1.4, x + 1.4, 0., .10, z - 2.7, z + 2.7, BLOCK, WHITE) if False else d.line(x - 1.5, x + 1.5, z - 2.8, z + 2.8, (.30, .32, .36)); d.stand(x, z, -math.pi / 2 + .5, 1)
    [spot_(d, 1, -a + x, 0., 5.3 + (x % 5) * .1, fx, -1.) for x, fx in ((10., -.4), (17., .5), (23.5, .2))]; spot_(d, 0, x1 + 1.2, 0., -14., 1., 0.); services.append(dict(kind='salon', zone=zone, at=d.world(-a + 17., 17.), yaw=round(d.yaw + math.pi / 2, 4)))
    # used ones under strings of little flags
    x0 = -a + 38.
    for i in range(8): x, z = x0 + i % 4 * 5.4, -3. + i // 4 * 8.5; d.line(x - 1.45, x + 1.45, z - 2.7, z + 2.7, (.42, .40, .34)); d.stand(x, z, -math.pi / 2 - .45, 1)
    for z in (-7., 1., 9.4):
        d.beam((x0 - 3.4, 0, z), (x0 - 3.4, 4.6, z), .045, PAINT, LINE, False); d.beam((x0 + 19.6, 0, z), (x0 + 19.6, 4.6, z), .045, PAINT, LINE, False); n = 26
        for i in range(n): t = (i + .5) / n; x = x0 - 3.4 + 23. * t; y = 4.5 - 2.2 * t * (1 - t) * 1.6; k = [(1.5, .2, .15), (.2, .45, 1.2), (1.5, 1.2, .2), (1.6, 1.6, 1.6), (.2, .9, .4)][i % 5]; [d.tri(*(p_ if s_ > 0 else p_[::-1]), CLOTH, k, [(.13, 19.5)] * 3, True) for s_ in (-1, 1) for p_ in ([(x - .2, y, z), (x, y - .5, z), (x + .2, y, z)],)]
    hall(d, x0 - 2., x0 + 10., zb, zf - 3., 3.9, (1.0, .86, .5), 'RABLJENI AUTI', (), (), False, PLASTER, 7.); services.append(dict(kind='rabljeni', zone=zone, at=d.world(x0 + 8., 14.5), yaw=round(d.yaw + math.pi / 2, 4)))
    # the workshops: engines, bodies, paint
    X = -a + 62.
    for m, name, kind, t in ((X, 'MOTORI I MJENJAČI', 'motor', (.62, .72, .95)), (X + 17., 'LIMARIJA', 'lim', (1.2, 1.12, .90)), (X + 34., 'LAKIRNICA', 'lak', (1.35, 1.36, 1.34))): hall(d, m - 7.6, m + 7.6, zb, zf, 6., t, name, ((m + 3.7, 1.9, 3.7),), ((m - 3.2, 2.5, 3.9),), True, None, 8.4); trade(kind, m - 3.2); spot_(d, 5, m - 3.2 + 1.5, 0., zf - 5., -1., 0.); spot_(d, 5, m - .4, 0., zf - 2.2, -1., .2)
    m = X; d.box(m + 1.4, m + 2.6, 0., 1.1, zf + .6, zf + 1.7, IRON, (1., .9, .8)); d.box(m + 1.3, m + 2.7, 1.1, 1.2, zf + .5, zf + 1.8, PLANK, (1.1, .9, .7)); [d.beam((m - 7. + .9 * i, 0., zf + .5), (m - 7. + .9 * i, .9, zf + .3), .10, IRON, (.8, .7, .6)) for i in range(2)]; m = X + 17.; [d.beam((m + 1.5 + i * .35, 0, zf + 1.2), (m + 1.3 + i * .35, 1.25, zf + .15), .03, PAINT, [(1.3, .2, .15), (.2, .4, .9), (1.4, 1.4, 1.4), (.1, .1, .1)][i]) for i in range(4)]; m = X + 34.; tank(d, m + 5., zb + 2., .45, 6., 10.5, PAINT, (1.2, 1.2, 1.2), 0., True); smoke.append([*d.world(m + 5., zb + 2., 10.8), .8])
    for i in range(9): d.box(X + 38.5 + .4 * (i % 3), X + 38.8 + .4 * (i % 3), .38 * (i // 3), .36 + .38 * (i // 3), zf + .5, zf + .85, PAINT, [(1.5, .2, .1), (.1, .4, 1.2), (1.5, 1.2, .1), (.2, .8, .3)][i % 4])
    # tyres and tuning along the right side, the tow service in the corner by the road
    e0, e1 = a - 13., a - 1.
    for z, name, kind in ((-18., 'GUME I NAPLATCI', 'gume'), (-1., 'TUNING STUDIO', 'tuning')):
        s_ = Dom(d.S, d.D, *d.turn(np.array([e0 + 6., 0., z])), d.yaw - math.pi / 2); s_.g = g; hall(s_, -7.4, 7.4, -6., 6., 5.4, (.55, .85, .70) if kind == 'gume' else (.18, .19, .22), name, (), ((0., 2.6, 3.9),), False, None, 9.); s_.done(); services.append(dict(kind=kind, zone=zone, at=d.world(e0 + 4., z), yaw=round(d.yaw, 4)))
        if kind == 'gume': [tyres(s_, x, 7.2 + .75 * (i % 2), int(g.integers(3, 8))) for i, x in enumerate(np.arange(-6.6, -3., .7))]; [tyres(s_, x, 7.2, int(g.integers(3, 8))) for x in np.arange(3.6, 6.8, .75)]
    st = styles(g, 'modern'); s_ = Dom(d.S, d.D, *d.turn(np.array([a - 9., 0., 18.])), d.yaw - math.pi / 2); block(s_, -5., 5., -6., 3., 1, 3.2, g, st, COATS['plaster'][1], .4, 'flat', 0., True, 2.); plate(Side(s_, (-5., 3.), (5., 3.), (0, 1)), 'VUČNA SLUŽBA', 5., 3.35, 6.4, .12); s_.done(); services.append(dict(kind='vuca', zone=zone, at=d.world(a - 21., 21.), yaw=round(d.yaw, 4)))
    d.p.quad((a - 26., .02, 24.), (a - 14.5, .02, 24.), (a - 14.5, .02, 18.), (a - 26., .02, 18.), PAINT, (.9, .62, .08)); d.bays(X - 8., a - 30., 21., 26., full=.75); d.bays(X - 8., a - 30., 6., 11., full=.4); [container(d, a - 26. - 7. * i, c - 5., 0, t_) for i, t_ in enumerate(((.9, .35, .2), (.25, .45, .8)))]; container(d, a - 29., c - 5., 0, (.35, .6, .42), 2.62)
    d.fence([(-a + .8, 26.), (-a + .8, -c + .8), (a - .5, -c + .8), (a - .5, c - 2.), (a - 34., c - 2.)], 2.2); [d.lamp(x, 30., 8., True) for x in (-52., -14., 24.)]; [d.lamp(x, -9.5, 7.5) for x in (-a + 60., -a + 78., -a + 95.)]; tyres(d, X - 9.5, zf + 1., 5); tyres(d, X - 8.8, zf + 1.2, 3); d.finish(); finds.append(dict(name='Auto zona', x=round(q['x'], 1), z=round(q['z'], 1), r=70, note='Sanayi'))

GRID, smoke = [], []; hotels = [n for n in SIGNS if n.startswith('HOTEL')]; HALLS = ['VINARIJA', 'ZADRUGA', 'KAMENOLOM', 'ULJARA', 'SKLADIŠTE', 'PILANA', 'TVORNICA RIBE', 'VINARIJA', 'ULJARA', 'SKLADIŠTE', 'ZADRUGA', 'PILANA']; ih = ig = iz = 0
for q_ in YARDS:
    w_ = q_['what']
    if w_ == 'benzin': benzin(q_)
    elif w_ == 'bolnica': bolnica(q_)
    elif w_ == 'klinika': bolnica(q_, True)
    elif w_ == 'hotel': hotel(q_, hotels[ih % len(hotels)], ih); ih += 1
    elif w_ == 'trgovina': trgovina(q_)
    elif w_ == 'parking': parking(q_)
    elif w_ == 'hala': hala(q_, HALLS[ig % len(HALLS)], ig); ig += 1
    elif w_ == 'skola': skola(q_)
    elif w_ == 'trafo': trafo(q_)
    elif w_ == 'cement': cement(q_)
    elif w_ == 'sanayi': sanayi(q_, iz); iz += 1
say('yards', len(YARDS), 'stands', len(stands), 'services', len(services), total)

# ---- windmills on the bare ridges
def windmill(x, z, H=74., R_=41.):
    y = float(ground(x, z)[0]); s = Site(x, y, z, reach=16000.); lathe(s, [(3.6, -3.), (3.6, .4)], CONCRETE, 18, CONC); lathe(s, [(2.1, .4), (1.95, H * .5), (1.25, H)], PAINT, 18, (1.62, 1.64, 1.66)); yaw = .7 + .1 * math.sin(x); n = np.array([math.cos(yaw), 0., math.sin(yaw)]); t = np.array([-n[2], 0., n[0]]); hub = np.array([0., H + 1.6, 0.]) + n * 4.4
    s.box(0, H + 1.6, 0, 4.6, 1.7, 1.6, PAINT, (1.62, 1.64, 1.66), turn=-yaw); s.tube([hub - n * 1.2, hub, hub + n * 1.3], [1.5, 1.45, .3], PAINT, 14, (1.62, 1.64, 1.66)); r = np.array([.9, 4., 9., 16., 25., 33., R_]); w0, w1 = np.array([-.55, -.75, -1.2, -.95, -.65, -.45, -.10]), np.array([.55, 1.0, 1.7, 1.25, .85, .50, .06])
    for arm in range(3):
        for sg in (1, -1):
            k = len(r); uv = np.concatenate([np.stack([r, w0 + 10 * arm], 1), np.stack([r, w1 + 10 * arm], 1)]); i = np.arange(k - 1); ix = np.stack([i, i + 1, i + k, i + k, i + 1, i + k + 1], 1); s.add(np.repeat(hub[None], 2 * k, 0), n * 1., uv, ix if sg > 0 else ix[:, ::-1], ROTOR, (.6, 1., 1.))
    lo = len(chunks); done(s); chunks[lo]['radius'] += R_; solid(x, y + H / 2, z, 1.8, H / 2, 1.8, 0.); pads.append([x, z, 7.])
rel = ndi.gaussian_filter(h[::8, ::8], 3.); ridge = rel - ndi.gaussian_filter(h[::8, ::8], 22.); ry, rx = np.gradient(rel, 16.); steep_ = np.hypot(rx, ry); nm = 0
for key, r0, n, lo_, hi_ in (('pag', 4200, 8, 60, 420), ('sinj', 5200, 7, 420, 950), ('karlobag', 5200, 7, 300, 1150), ('imotski', 5200, 6, 420, 1000), ('omis', 4600, 5, 250, 900)):
    cx, cz = S[key]; jj, ii = np.nonzero((ridge > 9.) & (steep_ < .34) & (rel > lo_) & (rel < hi_)); X, Zz = X0 + 16. * ii, Z0 + 16. * jj; d_ = np.hypot(X - cx, Zz - cz); k = np.flatnonzero((d_ < r0) & (d_ > 700)); k = k[np.argsort(-(ridge[jj[k], ii[k]] - .004 * d_[k]))]; put = []; first = None
    for i in k:
        if len(put) >= n: break
        x, z = float(X[i]), float(Zz[i])
        if first and math.hypot(x - first[0], z - first[1]) > 1900: continue
        if any(math.hypot(x - a, z - b) < 230 for a, b in put) or at(AWAY, x, z, 2.)[0] < 45. or not free(x, z, 6., 6., 0., 4.): continue
        first = first or (x, z); put.append((x, z)); windmill(x, z); placed_.append((x, z, 5., 5., 0.)); nm += 1
    if put: m = np.mean(put, 0); finds.append(dict(name='Vjetroelektrana ' + TOWNS[key][0], x=round(float(m[0]), 1), z=round(float(m[1]), 1), r=260, note='Enerji'))
say('windmills', nm, total)
# ---- the high voltage line from one substation to the next
def wires(P, Q_):
    A = np.array(P); B = np.array(Q_); s = Site(*((A[0] + B[0]) / 2), reach=900.)
    for a, b in zip(A, B):
        t = np.linspace(0, 1, 13); p = a + (b - a) * t[:, None]; p[:, 1] -= 4 * .032 * np.linalg.norm(b - a) * t * (1 - t); p -= s.o; w = np.array([0, .022, 0]); e = unit(np.cross(b - a, (0, 1, 0))) * .022; strip(s, p - w, p + w, PAINT, (.30, .31, .33)); strip(s, p - w, p + w, PAINT, (.30, .31, .33), flip=True); strip(s, p - e, p + e, PAINT, (.30, .31, .33))
    done(s)
if len(GRID) > 1:
    a, b = np.array(GRID[0]), np.array(GRID[1]); L = float(np.linalg.norm(b - a)); u = (b - a) / L; side_ = np.array([-u[1], u[0]]); n = int(L / 190); last = None; turn_ = math.atan2(side_[1], side_[0]) * -1.
    for i in range(n + 1):
        best = None
        for off in (0., 14., -14., 28., -28., 44., -44.):                             # aside of roads, houses and yards
            for sh in (0., 20., -20., 40., -40.):
                p = a + u * (L * i / n + sh) + side_ * off
                if at(AWAY, p[0], p[1], 2.)[0] > 6. and free(p[0], p[1], 3., 3., 0., 2.) and ground(p[0], p[1])[0] > 1.: best = p; break
            if best is not None: break
        if best is None: last = None; continue
        x, z = best; y = float(ground(x, z)[0]); s = Site(x, y, z, reach=5200.); d = Dom(s, s, 0, 0, 0, 0.); d.g = np.random.default_rng(i); tips = lattice(d, 0., 0., 31., turn=turn_); d.done(); done(s); pads.append([x, z, 4.]); placed_.append((x, z, 3., 3., 0.)); tips = [(x + q[0], y + q[1], z + q[2]) for q in tips]
        if last is not None and math.hypot(last[0][0] - tips[0][0], last[0][2] - tips[0][2]) < 330: wires(last, tips)
        last = tips
    say('power line', n, total)

# ---- the dam: a wall of concrete between two flanks, heavy at the foot, with a spillway in the middle and the power house below it
DAM_WATER = []; q_ = json.load(open(W + '/dam.json')); up_ = np.array([math.cos(q_['way']), math.sin(q_['way'])]); ax_ = np.array([-up_[1], up_[0]]); C0 = np.array([q_['x'], q_['z']]); crest = q_['level'] + 3.2
t_ = np.arange(-260., 261., 2.); g_ = ground(C0[0] + ax_[0] * t_, C0[1] + ax_[1] * t_); mid_ = 130; lo_ = next(k for k in range(mid_, 0, -1) if g_[k] > crest + 1.); hi_ = next(k for k in range(mid_, 260) if g_[k] > crest + 1.); foot0 = int(np.argmin(g_[lo_:hi_])) + lo_; T_ = np.arange(t_[lo_] - 6., t_[hi_] + 6.1, 3.); axis = C0[None] + ax_[None] * T_[:, None]
def across(d): return axis + up_[None] * d                                            # d metres towards the lake
face = lambda y: np.maximum(0., crest - 4. - y) * .74 + 3.4                            # how far the downstream face lies behind the crest line at a height
levels_ = np.linspace(crest, g_[foot0] - 5., 9); s = Site(C0[0], crest, C0[1], reach=12000.); near_ = Site(C0[0], crest, C0[1], reach=600.); W3_ = lambda P2, y: np.column_stack([P2[:, 0] - C0[0], np.broadcast_to(y, len(P2)) - crest, P2[:, 1] - C0[1]]); gate = np.abs(T_ - t_[foot0]) < 13.
for y0, y1 in zip(levels_, levels_[1:]):                                             # both faces, lift by lift; the hill swallows what lies in it
    top_ = np.where(gate, np.minimum(y0, crest - 4.4), y0); low_ = np.minimum(np.where(gate, np.minimum(y1, crest - 4.5), y1), top_ - .01); strip(s, W3_(across(3.4), low_), W3_(across(3.4), top_), CONCRETE, CONC); strip(s, np.column_stack([(axis - up_[None] * face(low_)[:, None])[:, 0] - C0[0], low_ - crest, (axis - up_[None] * face(low_)[:, None])[:, 1] - C0[1]]), np.column_stack([(axis - up_[None] * face(top_)[:, None])[:, 0] - C0[0], top_ - crest, (axis - up_[None] * face(top_)[:, None])[:, 1] - C0[1]]), CONCRETE, CONC, flip=True)
strip(s, W3_(across(3.4), crest), W3_(across(-3.4), crest), PAVE, (1.5, 1.48, 1.42)); strip(s, W3_(across(3.4), crest), W3_(across(-3.4), crest), PAVE, (1.5, 1.48, 1.42), flip=True)
for d_, sg in ((3.5, 1), (-3.5, -1)):                                                 # a parapet with lamps along the walk
    for f_ in (False, True): strip(s, W3_(across(d_), crest - .6), W3_(across(d_), crest + 1.05), CONCRETE, CONC, flip=f_); strip(s, W3_(across(d_ - .35 * sg), crest), W3_(across(d_ - .35 * sg), crest + 1.05), CONCRETE, CONC, flip=f_)
    strip(s, W3_(across(d_ + .08 * sg), crest + 1.05), W3_(across(d_ - .43 * sg), crest + 1.05), CONCRETE, CONC, flip=sg < 0)
yaw_ = -math.atan2(ax_[1], ax_[0]); D_ = Dom(s, near_, 0., 0., 0., yaw_); tf = float(t_[foot0])                # x along the crest, z away from the lake or towards it
side_ = 1. if (D_.turn(np.array([0., 0., 1.]))[[0, 2]] @ up_) < 0 else -1.
for x in np.arange(T_[0] + 8., T_[-1] - 4., 18.): D_.beam((x, 0., side_ * 2.6), (x, 4.6, side_ * 2.6), .07, PAINT, (.5, .52, .54), False); D_.box(x - .5, x + .5, 4.5, 4.62, side_ * 1.6 - .15, side_ * 2.7 + .15, LAMP, (.6, .55, .45), False); p = D_.turn(np.array([x, 4.4, side_ * 2.])); lights.append([round(float(C0[0] + p[0]), 2), round(float(crest + 4.4), 2), round(float(C0[1] + p[2]), 2)])
for x in (tf - 12.4, tf - 4.2, tf + 4.2, tf + 12.4): D_.box(x - .8, x + .8, -8., 3.6, side_ * -4.6, side_ * 7.6, CONCRETE, CONC, False)          # piers, gates and the machines that lift them
for x in (tf - 8.3, tf, tf + 8.3): D_.box(x - 3.3, x + 3.3, -4.6, -.7, side_ * -2.4, side_ * -2.1, PAINT, (.95, .36, .16), False); D_.box(x - 3.4, x + 3.4, 3.6, 5.4, side_ * -3.4, side_ * -.6, SHEET, (.62, .74, .80), False)
D_.box(tf - 13.2, tf + 13.2, 3.2, 3.6, side_ * -4.6, side_ * 3.6, CONCRETE, CONC, False); base_y = float(g_[foot0]) - crest; zf_ = lambda y: side_ * (max(0., -4. - y) * .74 + 3.4)
D_.g = np.random.default_rng(77); hz = zf_(base_y + 4.) + side_ * 9.                                                                   # the power house at the foot, beside the falling water
xh = tf + 30. if ground(*(C0 + ax_ * (tf + 30.) - up_ * abs(hz)))[0] < ground(*(C0 + ax_ * (tf - 30.) - up_ * abs(hz)))[0] else tf - 30.; pw = C0 + ax_ * xh - up_ * abs(hz); yh = float(ground(*pw)[0]) - crest
for a_, b_ in ((-15., 15.),):
    x0, x1 = xh + a_, xh + b_; z0, z1 = sorted((hz - side_ * 8., hz + side_ * 7.)); C_ = [(x0, z1), (x1, z1), (x1, z0), (x0, z0)]
    for f in range(4): sd = Side(D_, C_[f], C_[(f + 1) % 4], [(0, 1), (1, 0), (0, -1), (-1, 0)][f]); sd.rect(0, sd.L, yh - 9., yh + 3., CONCRETE, CONC); sd.rect(0, sd.L, yh + 3., yh + 12., FRONT, (1.5, 1.48, 1.40), 0., [(0, -3.), (sd.L // 3 * 3, -3.), (sd.L // 3 * 3, -12.), (0, -12.)]); sd.slab(-.2, sd.L + .2, yh + 12., yh + 13., -.3, .3, CONCRETE, CONC, False)
    D_.quad((x0, yh + 12.4, z1), (x1, yh + 12.4, z1), (x1, yh + 12.4, z0), (x0, yh + 12.4, z0), PAVE, (1.5, 1.45, 1.4)); fr = Side(D_, *(((x0, z1), (x1, z1), (0, 1)) if side_ > 0 else ((x1, z0), (x0, z0), (0, -1)))); plate(fr, 'HIDROELEKTRANA', 15., yh + 9.6, 14., .2); D_.solid(x0, x1, yh - 9., yh + 13., z0, z1)
for x in (xh - 8., xh, xh + 8.): pts = [D_.turn(np.array([x, -9. - .1, zf_(-9.) - side_ * 1.])), D_.turn(np.array([x, (yh - 6.) / 2, zf_((yh - 6.) / 2) + side_ * 1.2])), D_.turn(np.array([x, yh + 2.4, zf_(yh + 2.4) + side_ * 1.4])), D_.turn(np.array([x, yh + 1.6, hz - side_ * 7.]))]; s.tube(np.array(pts), 1.35, IRON, 16, (.62, .74, .70))
for a in range(0, len(T_) - 1, 4): m = (T_[a] + T_[min(len(T_) - 1, a + 4)]) / 2; D_.solid(m - 6.2, m + 6.2, -60., 1.05, -4., 4.)
D_.done(); done(s); done(near_)
# water over the middle gate, down the chute and on along the valley
c0 = C0 + ax_ * tf; d_ = np.arange(-3., 520., 2.); fallen_ = [np.array([c0[0], c0[1]])]; y_ = []
for k, d in enumerate(d_): p = c0 - up_ * d; y_.append(max(min(crest - 4.2, crest - 4.2 - (max(0., d - 3.4)) / .74), float(ground(*p)[0]) + .5))
P_ = np.array([c0 - up_ * d for d in d_]); foot_ = next((k for k in range(5, len(d_)) if y_[k] <= float(ground(*P_[k])[0]) + .55), 40); river = np.array(q_['river']); R2 = np.vstack([P_[:foot_], river[:, :2]]); yr = np.r_[np.array(y_[:foot_]), np.minimum(river[:, 2] + .30, y_[foot_ - 1])]                                                # over the gate, down the chute, along the bed of dvorista.py
DAM_WATER.append((ndi.gaussian_filter1d(R2, 1.6, axis=0, mode='nearest'), yr, np.r_[np.full(foot_, 3.1), np.full(len(river), 4.4)], 'Peruča')); [pads.append([float((C0 - up_ * d + ax_ * e)[0]), float((C0 - up_ * d + ax_ * e)[1]), 30., 0]) for d in (30., 70., 110.) for e in (-52., 0., 52.)]; [pads.append([float((C0 + ax_ * e)[0]), float((C0 + ax_ * e)[1]), 14., 0]) for e in np.arange(T_[0], T_[-1] + 1., 16.)]; pads.append([float(pw[0]), float(pw[1]), 26., 0]); finds.append(dict(name='Brana Peruća', x=round(q_['x'], 1), z=round(q_['z'], 1), r=120, note='Baraj')); placed_.append((float(pw[0]), float(pw[1]), 24., 24., 0.)); say('dam', round(crest - float(g_[foot0]), 1), 'm high', round(T_[-1] - T_[0]), 'm long', total)
