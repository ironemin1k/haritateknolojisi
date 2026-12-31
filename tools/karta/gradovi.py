import zlib
# The towns, run by gradnja.py: rows along the streets, terraces up the slope, and what makes each of them itself.
SHUTTER = [(.16, .46, .30), (.13, .38, .26), (.20, .42, .62), (.36, .22, .14), (.30, .50, .42)]; COAT = [(BLOCK, (1.12, 1.08, 1.)), (BLOCK, (1.02, 1., .95)), (DRY, (1.12, 1.06, .96)), (WALL, (1.10, 1.04, .94)), (PLASTER, (1.62, 1.52, 1.30)), (PLASTER, (1.70, 1.46, 1.08)), (PLASTER, (1.66, 1.62, 1.50)), (PLASTER, (1.60, 1.24, 1.02)), (PLASTER, (1.58, 1.36, 1.16)), (PLASTER, (1.50, 1.44, 1.34))]
street = cKDTree(Q[:, [0, 2]]); HALF = Q[:, 5]; done_boxes = {}; OPEN = Q[Q[:, 10] != 2]; lanes = cKDTree(OPEN[:, [0, 2]])      # bridges count as road, only a tunnel may be built over


def free(x, z, a, c, yaw, gap=.7):
    r = math.hypot(a, c)
    for (X, Zz, A, C, Y) in placed_[-900:]:
        d = math.hypot(x - X, z - Zz)
        if d > r + math.hypot(A, C): continue
        for y in (yaw, Y):                                                            # separating axes of two boxes
            for e in ((math.cos(y), -math.sin(y)), (math.sin(y), math.cos(y))):
                ext = lambda aa, cc, yy: aa * abs(e[0] * math.cos(yy) - e[1] * math.sin(yy)) + cc * abs(e[0] * math.sin(yy) + e[1] * math.cos(yy))
                if abs((x - X) * e[0] + (z - Zz) * e[1]) > ext(a, c, yaw) + ext(A, C, Y) + gap: break
            else: continue
            break
        else: return False
    return True
def seat_(x, z, a, c, yaw):
    ca, sa = math.cos(yaw), math.sin(yaw); u = np.array([(p * a, q * c) for p in (-1, 0, 1) for q in (-1, 0, 1)]); X, Zz = x + ca * u[:, 0] + sa * u[:, 1], z - sa * u[:, 0] + ca * u[:, 1]; y = ground(X, Zz); d, i = lanes.query(np.column_stack([X, Zz])); return y, min(float(at(AWAY, X, Zz, 2.).min()), float((d - OPEN[i, 5]).min()))


def room(x, z, a, c, yaw, wide=2.2):
    """The nearest level place for a landmark, off the roads and clear of what stands already."""
    for r in np.arange(0, 120, 3.):
        for t in np.linspace(0, 2 * math.pi, max(1, int(r * 1.3)), endpoint=False):
            X, Zz = x + r * math.cos(t), z + r * math.sin(t); y, off = seat_(X, Zz, a, c, yaw)
            if off > wide and np.ptp(y) < 5.5 and y.min() > 1. and free(X, Zz, a, c, yaw): return X, Zz
    print('   no room', round(x), round(z)); return x, z
TASTE = dict(split=(.22, .34, .22, .14, .08), dubrovnik=(.62, .10, .10, .18, 0.), makarska=(.14, .34, .16, .06, .30), omis=(.30, .36, .20, .04, .10), hvar=(.52, .12, .12, .20, .04), starigrad=(.66, .16, .10, .06, .02), jelsa=(.50, .26, .12, .04, .08), bol=(.48, .20, .10, .04, .18), supetar=(.44, .26, .12, .04, .14),
             pag=(.34, .40, .16, .04, .06), novalja=(.10, .32, .10, 0., .48), karlobag=(.30, .44, .14, .02, .10), motovun=(.56, .24, .16, .04, 0.), sinj=(.10, .50, .28, .04, .08), imotski=(.26, .44, .22, .02, .06), baska=(.16, .30, .10, 0., .44), korenica=(.12, .60, .18, 0., .10), kastela=(.30, .34, .14, .02, .20))       # stone, plaster, town, palace, modern
KINDS = ('stone', 'plaster', 'town', 'palace', 'modern')
def settle_town(key, count=None, floors=(2, 3), density=1.):
    """Closed rows with shops along the streets in the middle, looser and lower farther out. Every door lies where the street is."""
    name, _, _, _, kind, R_ = TOWNS[key]; cx, cz = S[key]; g = np.random.default_rng(zlib.crc32(key.encode()) % 9999 + 7); town = []; near = street.query_ball_point((cx, cz), R_ * 1.15); taste = np.array(TASTE.get(key, (.3, .4, .2, .04, .06))); taste = taste / taste.sum(); trade = int(g.integers(len(TRADES))); shops = 0
    def put(x, z, yaw, a, c, fl, sort, shop=False, row=False):
        nonlocal shops
        y, off = seat_(x, z, a, c, yaw)
        if off < 1.5 or y.min() < 1.05 or np.ptp(y) > (9. if kind == 'hill' else 6.2) or not free(x, z, a, c, yaw, .03 if row else .8): return False
        u, d = door_level(x, z, a, c, yaw)
        if d < y.min() - 1.2 or y.max() - d > fl * 2.7 - 1.: return False                 # it would drown in the slope behind it
        if d - y.min() > 3.4: return False                                              # or stand on stilts
        placed_.append((x, z, a, c, yaw)); town.append((x, d + .14, z, yaw, a, c, fl, y.min(), sort, shop, u, row)); shops += bool(shop); return True
    for k in sorted(near)[::2]:                                                      # faces to the street
        q = Q[k]
        if q[10]: continue
        for sg in (-1, 1):
            r = math.hypot(q[0] - cx, q[2] - cz) / R_; inner = r < .55; sort = KINDS[g.choice(5, p=taste)]; row = inner and sort in ('stone', 'plaster', 'town'); a, c = (g.uniform(2.9, 4.8), g.uniform(4.2, 5.8)) if row else (g.uniform(3.6, 6.4), g.uniform(3.8, 5.4)); a = max(a, 6.) if sort == 'palace' else a; d = q[5] + (1.75 if row else g.uniform(2.1, 3.4)) + c; x, z = q[0] - q[4] * d * sg, q[2] + q[3] * d * sg
            if math.hypot(x - cx, z - cz) > R_: continue
            fl = int(g.integers(floors[0], floors[1] + 1)) + (1 if row and g.random() < .35 else 0); shop = TRADES[(trade + shops * 7) % len(TRADES)] if g.random() < (.62 if r < .35 else .38 if r < .6 else .10) and sort != 'palace' else False; put(x, z, math.atan2(q[4] * sg, -q[3] * sg), a, c, fl, sort, shop, row)
    step = 13.8 / density
    for r in np.arange(0, R_, step):                                                 # and rows that follow the slope
        for t in np.linspace(0, 2 * math.pi, max(1, int(2 * math.pi * r / step)), endpoint=False):
            if g.random() > 1.08 - .55 * (r / R_) ** 2: continue
            x, z = cx + r * math.cos(t) + g.normal(0, 1.6), cz + r * math.sin(t) + g.normal(0, 1.6); i, j = int((x - X0) / 4), int((z - Z0) / 4); s_ = math.hypot(gx_[j, i], gz_[j, i])
            if s_ > (1.05 if kind == 'hill' else .68): continue
            yaw = math.atan2(-gx_[j, i], -gz_[j, i]) if s_ > .05 else round(t / (math.pi / 2)) * math.pi / 2; w = taste.copy(); w[4] *= 1. + 2.5 * r / R_; sort = KINDS[g.choice(5, p=w / w.sum())]; sort = 'villa' if sort == 'modern' and r > R_ * .6 and g.random() < .5 else sort; put(x, z, yaw + g.normal(0, .07), max(g.uniform(3.6, 6.6), 5.6 if sort in ('palace', 'modern') else 0), g.uniform(3.8, 5.2), int(g.integers(floors[0], floors[1] + 1)) if sort != 'villa' else 2, sort)
    town.sort(key=lambda b: (int((b[0] - cx) // 70), int((b[2] - cz) // 70)))
    from itertools import groupby
    for _, block_ in groupby(town, key=lambda b: (int((b[0] - cx) // 70), int((b[2] - cz) // 70))):
        block_ = list(block_); o = np.array([block_[0][0], block_[0][1], block_[0][2]]); far_, near_ = Site(*o, reach=5200.), Site(*o, reach=340.)
        for x, y, z, yaw, a, c, fl, low, sort, shop, u, row in block_: house(far_, near_, x - o[0], y - o[1], z - o[2], yaw, a, c, fl, g, max(.8, y - low + 1.2), sort, shop, u, row); pads.append([x, z, math.hypot(a, c) + 1., 1])
        done(far_); done(near_)
    finds.append(dict(name=name, x=round(cx, 1), z=round(cz, 1), r=round(R_ * .8), note={'city': 'Şehir', 'town': 'Kasaba', 'walled': 'Surlu şehir', 'hill': 'Tepe kasabası', 'fort': 'Kale'}.get(kind, 'Köy'))); print('  ', name.encode('ascii', 'replace').decode(), len(town), 'houses', shops, 'shops'); return town


def zvonik(x, z, height, yaw=0., wide=3.6, tiers=4, roof='spire'):
    """A bell tower: open arcades of paired arches under a pyramid."""
    x, z = room(x, z, wide + 1., wide + 1., yaw)
    y = float(ground(x, z)[0]); s = Site(x, y, z, yaw, reach=9000.); s.box(0, -1, 0, wide + .7, 3.2, wide + .7, BLOCK, STONE_, solid=True); lift = 2.2; each = (height - lift) / tiers
    for t in range(tiers):
        w = wide * (1 - .035 * t); y0, y1 = lift + t * each, lift + (t + 1) * each; s.box(0, y0 + .22, 0, w + .38, .22, w + .38, BLOCK, WHITE)
        if t == 0: s.box(0, (y0 + y1) / 2, 0, w, each / 2, w, BLOCK, STONE_, solid=True); continue
        for sx in (-1, 1):
            for sz in (-1, 1): s.box(sx * (w - .55), (y0 + y1) / 2, sz * (w - .55), .55, each / 2, .55, BLOCK, STONE_)
        for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for q in (-.34, 0., .34): s.box(sx * (w - .22) + sz * q * w * 1.6, y0 + each * .40, sz * (w - .22) + sx * q * w * 1.6, .17, each * .30, .17, BLOCK, WHITE)
            s.box(sx * (w - .22), y1 - each * .16, sz * (w - .22), w if sz else .3, each * .16, w if sx else .3, BLOCK, STONE_)
        s.box(0, (y0 + y1) / 2, 0, w * .34, each / 2, w * .34, WALL, (.5, .5, .5))
    top = height; w = wide * .92; s.box(0, top + .25, 0, w + .5, .25, w + .5, BLOCK, WHITE); H = 7.5 if roof == 'spire' else 3.2
    if roof == 'spire': lathe(s, [(w * 1.35, top + .5), (.05, top + .5 + H)], SHINGLE if height < 26 else BLOCK, 4 if height < 26 else 8, (1.25, 1., .85) if height < 26 else STONE_)
    else: lathe(s, [(w * 1.0, top + .5), (w * .98, top + 1.6), (w * .8, top + 2.9), (w * .45, top + 3.9), (.05, top + 4.3)], BLOCK, 14, WHITE)
    s.box(0, top + .5 + H + .9, 0, .06, .9, .06, IRON); s.box(0, top + .5 + H + 1.2, 0, .4, .06, .06, IRON); solid(x, y + height / 2, z, wide, height / 2, wide, yaw); done(s); pads.append([x, z, wide + 2, 1]); placed_.append((x, z, wide + .8, wide + .8, yaw))
def church(x, z, yaw, a=6.5, c=12., H=9., dome=False):
    x, z = room(x, z, a + .6, c + .6, yaw)
    y = float(ground(x, z)[0]) + .2; s = Site(x, y, z, yaw, reach=7000.); storey(s, 0, 0, a, c, -2.2, H, BLOCK, STONE_); s.box(0, H + .15, 0, a + .3, .18, c + .3, BLOCK, WHITE); k = 3.4
    for sg in (-1, 1):
        s.quad((sg * (a + .4), H + .3, sg * (c + .3)), (sg * (a + .4), H + .3, -sg * (c + .3)), (0, H + .3 + k, -sg * (c + .3)), (0, H + .3 + k, sg * (c + .3)), SHINGLE, TILE[0]); t = np.array([[-a * sg, H + .3, sg * c], [a * sg, H + .3, sg * c], [0, H + .3 + k, sg * c]], float); s.add(t, (0, 0, sg), t[:, :2] / 2.6, [0, 1, 2], BLOCK, STONE_)
        for q in np.linspace(-c * .7, c * .7, 4): s.box(sg * a, H * .62, q, .06, 1.4, .42, GLASS)
    s.box(0, 1.6, c + .02, 1.1, 1.75, .08, PLANK, (1.1, .9, .8)); s.box(0, 3.5, c + .05, 1.6, .2, .16, BLOCK, WHITE); lathe(s, [(1.35, 0), (1.35, .22)], BLOCK, 20, WHITE) if False else None
    if dome: lathe(s, [(a * .82, H - .5), (a * .82, H + 5.2), (a * .88, H + 5.4)], BLOCK, 16, STONE_, z=-c * .35); lathe(s, [(a * .86, H + 5.4), (a * .80, H + 7.4), (a * .58, H + 9.2), (a * .28, H + 10.3), (.05, H + 10.7)], PAINT, 18, (.62, .78, .74), z=-c * .35)
    solid(x, y + H / 2, z, a, H / 2 + 1.2, c, yaw); done(s); pads.append([x, z, c + 3, 1]); placed_.append((x, z, a + 1., c + 1., yaw))
def walls(line, height=9., thick=1.7, towers=(), layer=BLOCK, closed=True, merlons=True):
    """A town wall that follows the ground, broken where a road goes through."""
    P = np.array(line, float); P = np.vstack([P, P[:1]]) if closed else P; d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; k = max(4, int(d[-1] / 5.)); q = np.linspace(0, d[-1], k + 1); X, Zz = np.interp(q, d, P[:, 0]), np.interp(q, d, P[:, 1]); g_ = ground(X, Zz); top = ndi.gaussian_filter1d(np.maximum(g_, 1.), 2.2, mode='wrap' if closed else 'nearest') + height; off = at(AWAY, X, Zz, 2.)
    for c in range(0, k, 12):
        s = Site(X[c], g_[c], Zz[c], reach=8000.)
        for i in range(c, min(k, c + 12)):
            if min(off[i], off[i + 1]) < 2.: continue
            L = math.hypot(X[i + 1] - X[i], Zz[i + 1] - Zz[i]); yaw = -math.atan2(Zz[i + 1] - Zz[i], X[i + 1] - X[i]); mx, mz = (X[i] + X[i + 1]) / 2, (Zz[i] + Zz[i + 1]) / 2; lo = min(g_[i], g_[i + 1]) - 2.5; hi = (top[i] + top[i + 1]) / 2; tl = math.atan2(top[i + 1] - top[i], L); s.box(mx - s.o[0], (lo + hi) / 2 - s.o[1], mz - s.o[2], L / 2 + .15, (hi - lo) / 2, thick, layer, STONE_, turn=yaw); solid(mx, (lo + hi) / 2, mz, L / 2, (hi - lo) / 2, thick, yaw); s.box(mx - s.o[0], hi + .1 - s.o[1], mz - s.o[2], L / 2 + .15, .14, thick + .18, BLOCK, WHITE, turn=yaw)
            if merlons:
                for u in (-.33, .33): s.box(mx + math.cos(yaw) * L * u - s.o[0], hi + .75 - s.o[1], mz - math.sin(yaw) * L * u - s.o[2], L * .17, .62, .32, layer, STONE_, turn=yaw)
        done(s)
    for (tx, tz, r, H) in towers:
        if at(AWAY, tx, tz, 2.)[0] < r + 1.6: tx, tz = room(tx, tz, r, r, 0., 2.)
        y = float(ground(tx, tz)[0]); s = Site(tx, y, tz, reach=8000.); lathe(s, [(r * 1.16, -4), (r, H * .5), (r, H), (r * 1.10, H + .5), (r * 1.10, H + 1.3)], layer, 22, STONE_); lathe(s, [(r * 1.10, H + 1.3), (.1, H + 1.3)], BLOCK, 22, WHITE)
        for t in np.linspace(0, 2 * math.pi, 12, endpoint=False): s.box(math.cos(t) * r * 1.02, H + 1.9, math.sin(t) * r * 1.02, .55, .6, .3, layer, STONE_, turn=-t + math.pi / 2)
        solid(tx, y + H / 2, tz, r * .8, H / 2 + 2, r * .8, 0.); done(s); pads.append([tx, tz, r + 2])
def mole(x, z, yaw, length, wide=3.4, light=True):
    s = Site(x, 0, z, yaw, reach=6000.)
    for k in range(int(length / 6)): u = k * 6 + 3; s.box(u, -3.2, 0, 3.02, 4.6, wide, BLOCK, STONE_); s.box(u, 1.46, 0, 3.02, .10, wide + .12, BLOCK, WHITE); p = s.out([u, -3.2, 0]) + s.o; solid(*p, 3.02, 4.6, wide, yaw)
    if light:
        lathe(s, [(1.5, 1.5), (1.25, 7.2), (1.6, 7.4), (1.6, 7.7)], BLOCK, 14, WHITE, x=length - 4.); lathe(s, [(.8, 7.7), (.8, 9.1)], GLASS, 10, x=length - 4.); lathe(s, [(1.05, 9.1), (.6, 9.8), (.05, 10.2)], PAINT, 12, (.2, .5, .34), x=length - 4.)
    done(s)
def boats_(x, z, r, n, seed):
    g = np.random.default_rng(seed); k = 0
    for _ in range(n * 30):
        if k >= n: break
        t, q = g.uniform(0, 6.283), r * math.sqrt(g.random()); X, Zz = x + q * math.cos(t), z + q * math.sin(t); d = ground(X, Zz)[0]
        if not -12 < d < -1.3 or any(math.hypot(X - a[0], Zz - a[1]) < 9 for a in placed_[-40:]): continue
        yaw = g.uniform(0, 6.283); L = g.uniform(2.4, 5.2); s = Site(X, 0., Zz, yaw, reach=2200.); u = np.linspace(-1, 1, 9); b = L * .34 * np.sqrt(np.clip(1 - np.abs(u) ** 2.6, 0, 1)); sheer = .42 + .30 * u ** 2; col = [(1.6, 1.6, 1.55), (.3, .62, .9), (.24, .6, .42), (1.5, .3, .2)][g.integers(4)]
        for sg in (-1, 1): strip(s, np.stack([u * L * .9, 0 * u - .35, b * .45 * sg], 1), np.stack([u * L, sheer, b * sg], 1), PAINT, col, flip=sg > 0); strip(s, np.stack([u * L, sheer - .1, b * .96 * sg], 1), np.stack([u * L, sheer + .02, b * 1.04 * sg], 1), PLANK, (1.6, 1.3, 1.), flip=sg > 0)
        strip(s, np.stack([u * L * .98, sheer - .22, -b * .95], 1), np.stack([u * L * .98, sheer - .22, b * .95], 1), PLANK, (1.4, 1.2, 1.), flip=True)
        if L > 3.6: s.tube([(L * .1, .2, 0), (L * .1, L * 2.1, 0)], [.07, .04], PLANK, 6, (1.7, 1.5, 1.2)); s.tube([(L * .1, 1.2, 0), (-L * .75, 1.25, 0)], .045, PLANK, 5, (1.6, 1.4, 1.1)); s.tube([(L * .05, 1.36, 0), (-L * .7, 1.40, 0)], .12, PAINT, 6, (1.7, 1.66, 1.5))
        else: s.box(-L * .25, .95, 0, L * .22, .5, b.max() * .7, PAINT, (1.6, 1.6, 1.56))
        done(s); placed_.append((X, Zz, .1, .1, 0.)); k += 1
def shore_out(x, z):
    """Bearing towards the open water from a place on the shore, and where the quay would begin."""
    t = np.linspace(0, 2 * math.pi, 48, endpoint=False); best = max(t, key=lambda a: sum(ground(x + math.cos(a) * d, z + math.sin(a) * d)[0] < -1 for d in range(20, 420, 20))); d = next((d for d in range(0, 500, 3) if ground(x + math.cos(best) * d, z + math.sin(best) * d)[0] < .7), 60); return best, x + math.cos(best) * (d - 4), z + math.sin(best) * (d - 4)


# ---- landmarks first, the houses find room between them
sx, sz = S['split']; b_, qx, qz = shore_out(sx, sz + 60); zvonik(sx + 34, sz + 20, 44., .1, 4.2, 5); church(sx + 52, sz + 6, .1 + math.pi / 2, 7.5, 11., 10., dome=True); mole(qx, qz, -b_, 84.); json.dump([qx + math.cos(b_) * 80., 8.4, qz + math.sin(b_) * 80.], open(W + '/faro.json', 'w'))
# Morske orgulje: white steps down into the water, the swell plays the pipes behind their holes
_t = (-math.sin(b_), math.cos(b_)); ob, ox, oz = shore_out(qx + _t[0] * 52 - math.cos(b_) * 30, qz + _t[1] * 52 - math.sin(b_) * 30); ORGAN = [round(ox + math.cos(ob) * 2.4, 2), 1.2, round(oz + math.sin(ob) * 2.4, 2), round(ob, 4)]; s = Site(ox, 0., oz, math.pi / 2 - ob, reach=2600.)
for k in range(7): s.box(0, 2.0 - .36 * k - 1.4, k * .82, 20., 1.4, .43, BLOCK, WHITE, solid=True); [s.box(float(q), 2.0 - .36 * k - .20, k * .82 + .425, .11, .045, .02, PAINT, (.05, .06, .07)) for q in np.arange(-18.5, 19, 1.55)] if k in (1, 3) else None
s.box(0, .55, -3.4, 20., 1.5, 3., BLOCK, STONE_, solid=True); done(s); pads.append([ox, oz, 21., 1]); placed_.append((ox, oz, 21., 7., math.pi / 2 - ob)); finds.append(dict(name='Morske orgulje', x=round(ox, 1), z=round(oz, 1), r=45, note='Manzara'))
pal = [(sx - 62, sz - 62), (sx + 96, sz - 62), (sx + 96, sz + 78), (sx - 62, sz + 78)]; walls(pal, 11., 1.8, [(sx - 62, sz - 62, 5.4, 17.), (sx + 96, sz - 62, 5.4, 17.), (sx + 96, sz + 78, 5.4, 17.), (sx - 62, sz + 78, 5.4, 17.)], merlons=False)
dx, dz = S['dubrovnik']; ring = [(dx + 205 * math.cos(a) * (1 + .10 * math.sin(3 * a)), dz + 132 * math.sin(a) * (1 + .12 * math.cos(2 * a + .6))) for a in np.linspace(0, 2 * math.pi, 26, endpoint=False)]; ring = [(x, z) for x, z in ring if ground(x, z)[0] > -6]
walls(ring, 14., 2.6, [(*ring[int(k * len(ring) / 7)], 7.2, 21.) for k in range(7)]); walls  # Minčeta stands at the highest corner
hi = max(ring, key=lambda p: ground(*p)[0]); walls([hi, (hi[0] + 1, hi[1]), (hi[0] + 1, hi[1] + 1)], .1, .1, [(*hi, 11., 30.)], closed=False, merlons=False); zvonik(dx - 10, dz - 6, 31., .2, 2.8, 4, 'dome'); church(dx + 26, dz + 10, .2, 8., 13., 11., dome=True); church(dx - 70, dz - 18, 1.7, 6., 11., 9., dome=True); b_, qx, qz = shore_out(dx + 120, dz - 10); mole(qx, qz, -b_, 66.)
mx, mz = S['motovun']; mring = [(mx + 58 * math.cos(a), mz + 40 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 18, endpoint=False)]; walls(mring, 5.5, 1.1, [(*mring[4], 4., 10.), (*mring[12], 4., 10.)], DRY); zvonik(mx + 8, mz - 4, 27., .4, 2.7, 3, 'dome'); church(mx - 8, mz + 6, .4 + math.pi / 2, 5.5, 9., 8.)
kx, kz = S['klis']; walls([(kx - 80, kz + 14), (kx - 30, kz - 10), (kx + 20, kz - 14), (kx + 75, kz + 6), (kx + 40, kz + 20), (kx - 20, kz + 22)], 8., 1.6, [(kx - 78, kz + 14, 5.5, 13.), (kx + 20, kz - 12, 6., 16.), (kx + 74, kz + 6, 5., 12.)], WALL)
for key, H, off in (('omis', 24., (14, 10)), ('makarska', 27., (20, -14)), ('hvar', 26., (18, -8)), ('starigrad', 20., (12, 8)), ('jelsa', 19., (10, -12)), ('bol', 18., (12, -10)), ('supetar', 21., (12, -8)), ('pag', 23., (14, 6)), ('novalja', 18., (10, 8)), ('karlobag', 17., (12, -6)), ('sinj', 26., (16, 10)), ('imotski', 23., (12, -8)), ('korenica', 19., (12, 10)), ('kastela', 20., (14, -8)), ('baska', 18., (12, -8))):
    x, z = S[key]; zvonik(x + off[0], z + off[1], H, .3, 2.4 if H < 22 else 2.8, 3 if H < 22 else 4, 'spire' if H < 25 else 'dome'); church(x + off[0] - 13, z + off[1] + 5, .3 + math.pi / 2, 5., 8.5, 7.5)
    if key not in ('sinj', 'imotski', 'korenica'): b_, qx, qz = shore_out(x, z); mole(qx, qz, -b_, 48., 2.6)
# Mirabella looks down on Omiš from its rock, the cross and the mast stand on the summits
ox, oz = S['omis']; j, i = np.unravel_index(np.argmax(h[int((oz - 150 - Z0) / 2):int((oz + 120 - Z0) / 2), int((ox - 40 - X0) / 2):int((ox + 190 - X0) / 2)]), (135, 115)); tx, tz = ox - 40 + 2 * i, oz - 150 + 2 * j; s = Site(tx, float(ground(tx, tz)[0]), tz, .4, reach=6000.); s.box(0, 5, 0, 4.2, 8.5, 4.2, WALL, STONE_, solid=True); [s.box(a * 3.6, 14.2, c * 3.6, .8, .8, .8, WALL, STONE_) for a in (-1, 0, 1) for c in (-1, 0, 1) if a or c]; done(s)
jx, jz = S['jure']; s = Site(jx, float(ground(jx, jz)[0]), jz, reach=16000.); lathe(s, [(3.2, -2), (3., 14), (2.2, 14.2), (2., 34), (1.2, 34.2), (1., 62), (.3, 62.2), (.12, 84)], PAINT, 14, (1.7, 1.66, 1.6)); [s.box(0, y_, 0, 2.5, .8, 2.5, PAINT, (1.6, .35, .28)) for y_ in (24, 44, 56)]; s.box(9, 1.2, 4, 4.5, 2.8, 3.2, BLOCK, STONE_, solid=True); done(s); solid(jx, float(ground(jx, jz)[0]) + 8, jz, 3, 10, 3, 0.); pads.append([jx, jz, 14.])
for key, r_ in (('vidova', 9.), ('srd', 14.), ('zavizan', 6.)): x, z = S[key]; s = Site(x, float(ground(x, z)[0]), z, .5, reach=9000.); s.box(0, r_ / 2 + 1, 0, .42, r_ / 2 + 1, .42, BLOCK, WHITE); s.box(0, r_ * .78, 0, r_ * .27, .40, .40, BLOCK, WHITE); s.box(0, .5, 0, 2.4, 1.1, 2.4, BLOCK, STONE_, solid=True); done(s); pads.append([x, z, 8.])
for key, args in (('split', dict(floors=(2, 4), density=.98)), ('dubrovnik', dict(floors=(2, 4), density=1.2)), ('makarska', dict(floors=(2, 4))), ('omis', dict(floors=(2, 3), density=1.1)), ('hvar', {}), ('starigrad', {}), ('jelsa', {}), ('bol', {}), ('supetar', {}), ('pag', dict(density=1.1)), ('novalja', {}), ('karlobag', {}), ('motovun', dict(floors=(2, 3), density=1.25)), ('sinj', {}), ('imotski', {}), ('baska', {}), ('korenica', dict(floors=(1, 2), density=.7)), ('kastela', {})): settle_town(key, **args)
finds.append(dict(name='Klis', x=round(kx, 1), z=round(kz, 1), r=70, note='Kale'))
for key, note in (('jure', 'Zirve'), ('vidova', 'Zirve'), ('srd', 'Manzara'), ('zavizan', 'Zirve'), ('rat', 'Plaj'), ('slap', 'Şelale')): x, z = S[key]; finds.append(dict(name=SIGHTS[key][0], x=round(x, 1), z=round(z, 1), r=60, note=note))
for key, n, r_ in (('split', 26, 330), ('dubrovnik', 14, 330), ('makarska', 18, 280), ('omis', 10, 220), ('hvar', 16, 240), ('starigrad', 10, 220), ('jelsa', 8, 200), ('bol', 8, 220), ('supetar', 9, 220), ('pag', 9, 240), ('novalja', 6, 240), ('karlobag', 5, 220), ('kastela', 8, 260), ('baska', 6, 220)): boats_(*S[key], r_, n, len(key) * 31 + n)
say('towns', len(chunks), total)
# hamlets, stone huts and farmhouses beside the country roads
g = np.random.default_rng(515); n_ = 0; country = Q[(Q[:, 10] == 0) & np.isin(Q[:, 8], [k for k, r in enumerate(R) if r['kind'] in ('cesta', 'planinska', 'magistrala', 'makadam', 'brza')])]
for k in g.permutation(len(country)):
    if n_ > 300: break
    q = country[k]; sg = 1 if g.random() < .5 else -1; a, c = g.uniform(3.4, 6.2), g.uniform(3.4, 4.8); d = q[5] + c + g.uniform(4., 26.); x, z = q[0] - q[4] * d * sg, q[2] + q[3] * d * sg; yaw = math.atan2(q[4] * sg, -q[3] * sg) + g.normal(0, .15)
    if min(math.hypot(x - v[0], z - v[1]) for v in S.values()) < 260 or q[1] > 900: continue
    y, off = seat_(x, z, a, c, yaw)
    if off < 3 or y.min() < 2 or np.ptp(y) > 2.6 or not free(x, z, a, c, yaw, 3.): continue
    u, dl = door_level(x, z, a, c, yaw)
    if dl < y.min() - 1. or y.max() - dl > 2.4: continue
    placed_.append((x, z, a, c, yaw)); s, near_ = Site(x, dl + .14, z, reach=3600.), Site(x, dl + .14, z, reach=340.); fl = int(g.integers(1, 3)); house(s, near_, 0, 0, 0, yaw, a, c, fl, g, dl - y.min() + 1.3, ['farm', 'stone', 'plaster', 'villa'][g.choice(4, p=[.46, .26, .18, .10])] if fl > 1 else 'farm', TRADES[1] if g.random() < .05 else False, u); pads.append([x, z, math.hypot(a, c) + 2.]); n_ += 1
    if g.random() < .6:                                                              # a barn beside it
        x2, z2 = x + math.cos(yaw) * (a + 7), z - math.sin(yaw) * (a + 7); y2, off = seat_(x2, z2, 3., 3., yaw)
        if off > 2.5 and np.ptp(y2) < 2.4 and free(x2, z2, 3., 3., yaw, 1.): u2, d2 = door_level(x2, z2, 3.2, 3., yaw); placed_.append((x2, z2, 3., 3., yaw)); house(s, near_, x2 - x, d2 + .1 - dl - .14, z2 - z, yaw, 3.2, 3., 1, g, d2 - y2.min() + 1.2, 'farm', False, u2, True); pads.append([x2, z2, 5.])
    done(s); done(near_)
say('country', n_, len(chunks), total)
