"""Road cuts of real rock, in the way Electric Dreams dresses a ditch: along the line of the road the bank is measured, and where it is too
steep for earth to hold, pieces of scanned cliff (litice.py) are let into it, the large first, each overlapping the last. Then comes what
belongs to a wall: a second, smaller tier where the first ends, broken stone at its foot, scrub on its brow and in its steps.
Steep slopes that a driver looks at from farther off get their ledges in the same way. sastav.py calls walls() and keeps clear of them."""
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import smooth, terrain

UPRIGHT, LEANING = ('cliff3', 'cliff5', 'face1'), ('cliff4', 'cliff6', 'face2')
VERTEX = np.dtype([('p', '<f4', 3), ('t', '<f4', 2), ('n', 'i1', 4), ('d', 'u1', 4)])


class Shape:
    """What has to be known of a piece to let it into a hill: the points of its middle mesh, how deep its top reaches back and how high it is there."""
    def __init__(self, w, name):
        m = w.models[w.id[name]]; d = w.s.meta('plants'); a, n, base = m['lods'][1]; i = np.unique(w.s.view('plants', d['indices'], '<u4')[a:a + n]).astype(np.int64) + base; v = np.array(w.s.view('plants', d['vertices'], VERTEX)[i]['p'], float) * m['scale']
        self.kind, self.v, self.points = w.id[name], v, v[::3]; half = np.ptp(v[:, 0]) / 2; mid = np.abs(v[:, 0]) < half * .6; self.wide = 2 * half; self.height = np.percentile(v[mid, 1], 97)
        head = mid & (v[:, 1] > self.height * .72); self.back = -np.percentile(v[head, 2], 6); rear = head & (v[:, 2] < -self.back * .75); self.rear = np.median(v[rear, 1]); up = np.array(w.s.view('plants', d['vertices'], VERTEX)[i]['n'][:, 1], float) / 127; self.ledges = v[(up > .55) & (v[:, 1] > self.height * .2) & (np.abs(v[:, 0]) < half * .8) & (v[:, 2] > -self.back * 1.05)]; self.front = np.percentile(v[mid & (v[:, 1] < self.height * .5), 2], 80)
        # the cut edge below, where the scan ends in front: that line has to vanish in the ground
        t = w.s.view('plants', d['indices'], '<u4')[a:a + n].astype(np.int64).reshape(-1, 3) + base; e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1); e, many = np.unique(e, axis=0, return_counts=True); edge = v[np.isin(i, e[many == 1])]; edge = edge[(edge[:, 1] < self.height * .45) & (edge[:, 2] > -self.back * .5) & (np.abs(edge[:, 0]) < half * .94)]
        # The sea had washed these cliffs out from below. Such a hollow over dry land looks like a stone lid that somebody put down: it goes under too.
        cell = np.clip(((v[:, 0] / (2 * half) + .5) * 15).astype(int), 0, 14); hollow = (up < -.30) & (v[:, 1] < self.height * .30) & (v[:, 2] > -self.back * .5); lips = [v[j[np.argsort(v[j, 1])[int(len(j) * .8)]]] for c in range(1, 14) if len(j := np.nonzero(hollow & (cell == c))[0])]
        self.rim = np.array([*edge[np.argsort(edge[:, 0])][::max(1, len(edge) // 24)], *lips])


def turned(v, yaw, scale):
    """Points of pieces in the world, as turn() of plants.wgsl does it. v: (k, 3), answer (n, k, 3) round the foot of each piece."""
    c, s = np.cos(yaw)[:, None], np.sin(yaw)[:, None]; x, y, z = v.T; return np.stack([c * x + s * z, np.broadcast_to(y, (len(yaw), len(v))), c * z - s * x], -1) * scale[:, None, None]


def let_in(w, shapes, pick, foot, face, scale):
    """Height and place of pieces whose foot line is wanted at foot and whose front looks along face. Each is pushed back until nothing of it
    hangs over a road, and sinks until its far edge is in the hill. Answers place, yaw and how much of its front stands free."""
    yaw = np.arctan2(face[:, 0], face[:, 1]); yaw = np.round(yaw / (2 * np.pi) * 256) * 2 * np.pi / 256; face = np.column_stack([np.sin(yaw), np.cos(yaw)]); p = foot.copy(); y = np.zeros(len(p)); free = np.zeros(len(p))
    for k, s in enumerate(shapes):
        i = np.nonzero(pick == k)[0]
        if not len(i): continue
        g = scale[i]; q = p[i] - face[i] * (s.front * g)[:, None]                            # the front, not the middle, stands on the line
        for turn_ in range(4):
            level = terrain(w.s, q + face[i] * (s.front * g)[:, None]); v = turned(s.points, yaw[i], g); at = v[..., [0, 2]] + q[:, None]; d, n = w.road.query(at.reshape(-1, 2), distance_upper_bound=14., workers=-1); n = np.minimum(n, len(w.s.mark) - 1); gap = np.where(np.isfinite(d), d - w.s.mark[n, 5], 99.)
            over = (v[..., 1] + level[:, None]).ravel() - w.s.mark[n, 1]; gap = np.where((over > -1.5) & (over < 7.5), gap, 99.).reshape(len(i), -1).min(1); short = np.maximum(0, 1.45 - gap)
            if turn_ < 3: q -= face[i] * (short * 1.1)[:, None]
        # the lowest of: foot in the ground all along its line, far edge under the turf
        side = np.column_stack([face[i][:, 1], -face[i][:, 0]]); line = np.stack([terrain(w.s, q + face[i] * (s.front * .7 * g)[:, None] + side * (a * s.wide * g)[:, None]) for a in (-.38, -.15, .15, .38)]); rear = np.stack([terrain(w.s, q - face[i] * (s.back * g)[:, None] + side * (a * s.wide * g)[:, None]) for a in (-.3, 0., .3)])
        rim = turned(s.rim, yaw[i], g); below = (terrain(w.s, (rim[..., [0, 2]] + q[:, None]).reshape(-1, 2)).reshape(len(i), -1) - rim[..., 1]).min(1) - .14 * g
        y[i] = np.minimum(np.minimum(line.min(0) - .22 * g, below), np.median(rear, 0) - s.rear * g + .25 * g); brow = s.height * g + y[i]; free[i] = np.where(short > .05, -9., brow - line.mean(0)); p[i] = q
        # Once more with the height it really has: what sank may have come down beside a road that runs below.
        v = turned(s.points, yaw[i], g); d, n = w.road.query((v[..., [0, 2]] + q[:, None]).reshape(-1, 2), distance_upper_bound=14., workers=-1); n = np.minimum(n, len(w.s.mark) - 1); over = (v[..., 1] + y[i][:, None]).ravel() - w.s.mark[n, 1]; free[i[np.where(np.isfinite(d) & (over > -1.5) & (over < 7.5), d - w.s.mark[n, 5], 99.).reshape(len(i), -1).min(1) < 1.38]] = -9.
    return p, y, yaw, free


def banks(w, step=.5, reach=34):
    """Both sides of every road, sampled at each mark: where the bank begins, how high it is and how steep, beyond the shoulder."""
    m = w.s.mark; way = np.zeros(len(m), int); kind = np.zeros(len(m), int)
    for n, r in enumerate(w.s.net['roads']): way[r['first']:r['first'] + r['count']] = n; kind[r['first']:r['first'] + r['count']] = r['kind']
    shut = np.zeros(len(m), bool)
    for r in w.s.net['roads']:
        for _, a, b in r['spans']: shut[r['first'] + max(0, a - 6):r['first'] + b + 6] = True      # tunnels and bridges
    across = np.column_stack([-m[:, 4], m[:, 3]]); off = 1.1 + step * np.arange(reach * 2); out = []
    for side in (-1, 1):
        at = m[:, None, [0, 2]] + across[:, None] * side * (m[:, None, 5:6] + off[None, :, None]); h = terrain(w.s, np.clip(at, w.s.origin + 4, w.s.origin + [20470, 16378])) - m[:, None, 1]
        g = np.zeros_like(h); g[:, 1:-1] = (h[:, 2:] - h[:, :-2]) / (2 * step); g[:, 1:-1] = (g[:, :-2] + 2 * g[:, 1:-1] + g[:, 2:]) / 4
        for sign in (1, -1):                                                                 # the cut above the road, the slope that falls from it
            steep = g * sign > .52; begun = steep & (off < (7.5 if sign > 0 else 5.)); first = np.where(begun.any(1), begun.argmax(1), -1); ok = (first >= 0) & ~shut; i = np.nonzero(ok)[0]; f = first[i]; later = np.arange(h.shape[1])[None] > f[:, None]; calm = (g[i] * sign < .40) & (np.roll(g[i], -2, 1) * sign < .46) & later; last = np.where(calm.any(1), calm.argmax(1), h.shape[1] - 1)
            rise = (h[i, last] - h[i, f]) * sign; run = (last - f) * step; out.append(dict(mark=i, way=way[i], kind=kind[i], side=np.full(len(i), side), sign=np.full(len(i), sign), start=off[f], rise=rise, run=run, across=across[i] * side))
    return {k: np.concatenate([o[k] for o in out]) for k in out[0]}


def walls(w, rng, say):
    shapes = [Shape(w, n) for n in UPRIGHT + LEANING]; U, L = len(UPRIGHT), len(LEANING); m = w.s.mark; b = banks(w); made = []
    fit = (b['rise'] > 1.15) & (b['rise'] / np.maximum(b['run'], .5) > .55); say('banks', int(fit.sum()), 'of', len(fit), 'stations')
    grain = w.grain(m[b['mark']][:, [0, 2]], 97.)[:, 1]; order = np.lexsort((b['mark'], b['side'], b['sign'], b['way'])); order = order[fit[order]]
    # one piece after the other along every bank, as long as it goes on; its size follows the height of the bank
    foot, face, size, pick, tier, share = [], [], [], [], [], []; end = -1; last = None
    mark, side, sign, rise, run, start, across = (b[k] for k in ('mark', 'side', 'sign', 'rise', 'run', 'start', 'across'))
    dice = rng.random((len(order), 4))
    for n, o in enumerate(order):
        key = (b['way'][o], side[o], sign[o])
        if key != last: last, end = key, -1
        if mark[o] < end: continue
        tall, slope = rise[o], rise[o] / max(run[o], .5)
        if sign[o] < 0 and (tall < 3. or dice[n, 3] > .55): end = mark[o] + 4; continue
        if grain[o] < .40 and slope < .95 and sign[o] > 0 and dice[n, 3] > .35: end = mark[o] + 3; continue        # here and there earth has the better of it
        free = tall * (.95 if slope > 1. else .80); g = np.clip(free / 5.4 * (.85 + .5 * dice[n, 0]), .36, 1.6); up = slope > 1.9 + .6 * (dice[n, 1] - .5); k = int(dice[n, 2] * U) if up else U + int(dice[n, 2] * L)
        foot.append((o, start[o], g)); size.append(g); pick.append(k); end = mark[o] + max(1, int(round(shapes[k].wide * g * .72 / 2.)))
    o = np.array([f[0] for f in foot]); g = np.array(size); pick = np.array(pick); where = m[np.minimum(mark[o] + np.maximum(1, (np.array([shapes[k].wide for k in pick]) * g * .36 / 2.).astype(int)), len(m) - 1)]
    same = np.hypot(where[:, 0] - m[mark[o], 0], where[:, 2] - m[mark[o], 2]) < 12; where = np.where(same[:, None], where, m[mark[o]]); out = np.column_stack([-where[:, 4], where[:, 3]]) * side[o][:, None]; down = sign[o] < 0
    base = where[:, [0, 2]] + out * (where[:, 5] + start[o] + np.where(down, run[o] * .55, .15))[:, None]; look = -out * np.where(down, -1, 1)[:, None] + w.downhill(base) * .55; look /= np.hypot(*look.T)[:, None]; skew = rng.normal(0, .13, len(o)); look = np.column_stack([look[:, 0] * np.cos(skew) - look[:, 1] * np.sin(skew), look[:, 0] * np.sin(skew) + look[:, 1] * np.cos(skew)])
    groups = [(base, look, g, pick)]
    # ---- upper tiers: what of the bank is left above a leaning piece
    slope = rise[o] / np.maximum(run[o], .5); more = ~down & (rise[o] > 5.2) & (slope < 1.7)
    for t, h in ((1, .46), (2, .74)): i = np.nonzero(more & (rng.random(len(o)) < .9))[0]; r = rng.uniform(.55, .9, len(i)); k = U + rng.integers(0, L, len(i)); groups.append((base[i] + out[i] * (run[o[i]] * h * rng.uniform(.85, 1.15, len(i)))[:, None] + np.column_stack([-out[i][:, 1], out[i][:, 0]]) * rng.normal(0, 1.6, len(i))[:, None], look[i], np.clip(g[i] * r, .34, 1.1), k))
    # ---- hillsides within sight of a road
    p = w.sown(rng, 19.); q = w.at(w.slope, p); d = w.road.query(p, workers=-1)[0]; n1 = w.grain(p, 173.); keep = (q > .78) & (q < 2.2) & (d > 14.) & (d < 420.) & (rng.random(len(p)) < smooth(.70, 1.15, q) * smooth(.40, .62, n1[:, 0] * .6 + n1[:, 2] * .4) * smooth(430., 90., d)) & (w.at(w.snow, p) < .3); p = p[keep]; q = q[keep]
    k = np.where(q > 1.7, rng.integers(0, U, len(p)), U + rng.integers(0, L, len(p))); look = w.downhill(p); skew = rng.normal(0, .25, len(p)); look = np.column_stack([look[:, 0] * np.cos(skew) - look[:, 1] * np.sin(skew), look[:, 0] * np.sin(skew) + look[:, 1] * np.cos(skew)]); groups.append((p, look, .55 + 1.1 * rng.random(len(p)) ** 1.5 * smooth(.7, 1.2, q), k))
    place = [np.concatenate([a[j] for a in groups]) for j in range(4)]; rank = np.concatenate([np.full(len(a[0]), 9 - 2 * n) for n, a in enumerate(groups)]); base, look, g, pick = place; keep = w.houses(base, 3.4 * g); base, look, g, pick, rank = (a[keep] for a in (base, look, g, pick, rank))
    g = .3 + np.clip(np.rint((g - .3) / 1.7 * 255), 0, 254) / 255 * 1.7; p, y, yaw, free = let_in(w, shapes, pick, base, look, g); good = (free > .55 + .16 * g) & (terrain(w.s, p) > 2.2); say('walls wanted', len(p), 'fit', int(good.sum()), 'of them above the road', int((good & (rank == 9)).sum()))
    p, y, yaw, g, pick, rank, free, look = (a[good] for a in (p, y, yaw, g, pick, rank, free, look))
    # two pieces at one and the same place: the later one goes
    wide = np.array([s.wide for s in shapes])[pick] * g; pairs = cKDTree(p).query_pairs(7., output_type='ndarray'); a, c = pairs.T; worth = rank + free * .01; loser = np.where(worth[a] < worth[c], a, c); close = np.hypot(*(p[a] - p[c]).T) < .30 * (wide[a] + wide[c]) * .72; drop = np.zeros(len(p), bool); drop[loser[close & (np.abs(y[a] - y[c]) < .5 * np.minimum(free[a], free[c]) + .6)]] = True
    p, y, yaw, g, pick, rank, free, look, wide = (a[~drop] for a in (p, y, yaw, g, pick, rank, free, look, wide)); kind = np.array([s.kind for s in shapes])[pick]
    say('walls', len(p), {w.models[s.kind]['name']: int((pick == i).sum()) for i, s in enumerate(shapes)}, 'free height 10/50/90 %', np.percentile(free, [10, 50, 90]).round(1).tolist())
    return dict(shape=pick, shapes=shapes, p=p, y=y, yaw=yaw, scale=g, kind=kind, look=look, wide=wide, free=free, back=np.array([s.back for s in shapes])[pick] * g, front=np.array([s.front for s in shapes])[pick] * g, roadside=rank >= 5, brow=y + np.array([s.rear for s in shapes])[pick] * g)


def inside(v, p, y, room=.15):
    """Which of the places p, y lie in the rock of a wall."""
    face = np.column_stack([np.sin(v['yaw']), np.cos(v['yaw'])]); d, n = cKDTree(v['p']).query(p, k=4, distance_upper_bound=11., workers=-1); hit = np.zeros(len(p), bool)
    for k in range(4):
        i = np.minimum(n[:, k], len(v['p']) - 1); q = p - v['p'][i]; f = face[i]; z = (q * f).sum(1); x = q[:, 0] * f[:, 1] - q[:, 1] * f[:, 0]
        hit |= np.isfinite(d[:, k]) & (np.abs(x) < v['wide'][i] * .42) & (z < v['front'][i] + room) & (z > -v['back'][i]) & (y < v['brow'][i] + .1)
    return hit


def dress(w, rng, v, bushes):
    """What gathers round a wall. Places with their height, for the three lists of plants."""
    n = len(v['p']); face = np.column_stack([np.sin(v['yaw']), np.cos(v['yaw'])]); side = np.column_stack([face[:, 1], -face[:, 0]]); ids = lambda *a: np.array([w.id[q] for q in a]); near = v['roadside']; out = {}
    site = w.site(v['p']); g = v['scale']
    # broken stone at the foot, thick where the wall is high and never as big as a wheel
    who = np.repeat(np.arange(n), np.clip(rng.poisson(np.where(near, 1. + .5 * v["wide"] * np.clip(v['free'] / 2.5, .5, 1.5), .8)), 0, 14)); a = rng.uniform(-.5, .5, len(who)) * v['wide'][who]; b = v['front'][who] * .6 + .1 + rng.exponential(.5, len(who)); kind = ids('moss7', 'moss9', 'moss10', 'moss11', 'moss12', 'moss13', 'boulder1')[rng.integers(0, 7, len(who))]; scale = np.minimum(.3 + .38 * rng.random(len(who)) ** 2.2, .77 / w.radius[kind])
    p = v['p'][who] + side[who] * a[:, None] + face[who] * b[:, None]; r = w.radius[kind] * scale; k = w.free(p, r * .6, 1.7, .6, wild=False); p, kind, scale, r = p[k], kind[k], scale[k], r[k]; out['rocks'] = dict(p=p, y=terrain(w.s, p) - .16 * r, kind=kind, scale=scale)
    # scrub on the brow and wherever a step holds earth
    many = np.repeat(np.arange(n), rng.poisson(np.where(near, .6 + .24 * v["wide"], .5 + .12 * v['wide']))); q = np.zeros((len(many), 3)); dice = rng.random(len(many))
    for s, shape in enumerate(v['shapes']):
        i = np.nonzero(v['shape'][many] == s)[0]; top = shape.ledges[np.argsort(shape.ledges[:, 1])]; q[i] = top[(len(top) * dice[i] ** .6).astype(int)]
    c, e = np.cos(v['yaw'][many]), np.sin(v['yaw'][many]); q *= g[many][:, None]; p = v['p'][many] + np.column_stack([c * q[:, 0] + e * q[:, 2], c * q[:, 2] - e * q[:, 0]]); y = v['y'][many] + q[:, 1]; ground = terrain(w.s, p); y = np.maximum(y, ground); k = (y - ground < 7.) & w.free(p, .3, 1.5, .6, wild=False); who = many[k]; kind = bushes(w, rng, site, who)
    out['shrubs'] = dict(p=p[k], y=y[k] - .10, kind=kind, scale=.30 + .55 * rng.random(len(who)) ** 1.5)
    return out
