"""Lakes and off-road tracks of the outer mountains. Reads detail.npz, writes routes.json.
   py -3.12 tools/alpi/routes.py WORK"""
import sys, json, time, heapq, numpy as np
from numba import njit
from scipy import ndimage as ndi
from relief_common import *

W = sys.argv[1]
t0 = time.time()
h = np.load(W + '/detail.npz')['h']
D = 8.
g = ndi.gaussian_filter(h, 1.2)[::2, ::2].astype(np.float32)
rows, cols = g.shape
ix = lambda x: int(round((x - X0) / D))
iz = lambda z: int(round((z - Z0) / D))

# name, x, z, half lengths, bearing, depth
wish = [('Gornje jezero', -950, -5075, 330, 165, .1, 17), ('Jezero pod kulama', 1330, -5010, 250, 140, -.35, 14),
        ('Mirno jezero', 2850, -4890, 230, 125, .2, 12), ('Dugo jezero', -4430, -2230, 250, 130, 1.2, 22),
        ('Tamno jezero', 5750, -2100, 220, 125, 1.1, 19), ('Sjeverno jezerce', -2500, -4790, 150, 95, .6, 8),
        ('Zrcalno jezero', -6130, -3330, 125, 85, .9, 9), ('Modro oko', 4950, -4420, 120, 90, .2, 9),
        ('Ledeno jezero', -3250, -4560, 120, 80, .7, 10), ('Gorsko oko', 720, -3560, 105, 70, .4, 7)]
JJ, II = np.meshgrid(np.arange(rows), np.arange(cols), indexing='ij')
XX, ZZ = X0 + D * II, Z0 + D * JJ
slope = np.hypot(*np.gradient(g, D))
lakes = []
water = np.zeros(g.shape, bool)
for name, x, z, a, b, yaw, depth in wish:
    # settle on the flattest hollow near the wish
    best = None
    c, s = np.cos(yaw), np.sin(yaw)
    for dz in range(-560, 561, 40):
        for dx in range(-560, 561, 40):
            i, j = ix(x + dx), iz(z + dz)
            if not (30 < i < cols - 30 and 30 < j < rows - 30): continue
            r = int(a / D) + 4
            q = g[j - r:j + r + 1, i - r:i + r + 1]
            if q.shape != (2 * r + 1, 2 * r + 1): continue
            yy, xx = np.mgrid[-r:r + 1, -r:r + 1] * D
            u, v = (xx * c + yy * s) / a, (yy * c - xx * s) / b
            rho = np.hypot(u, v)
            inn = q[rho < 1.]
            rough = inn.std() + .006 * np.hypot(dx, dz) + .25 * max(0, inn.mean() - np.percentile(q[(rho > 1.) & (rho < 1.5)], 30))
            if best is None or rough < best[0]: best = (rough, x + dx, z + dz, np.percentile(q[rho < 1.05], 22))
    rough, x, z, level = best
    if rough > 26: print('  dropped', name, rough); continue
    lakes.append(dict(name=name, x=x, z=z, a=a, b=b, yaw=yaw, depth=depth, level=round(float(level), 2)))
    u, v = ((XX - x) * c + (ZZ - z) * s) / a, ((ZZ - z) * c - (XX - x) * s) / b
    water |= np.hypot(u, v) < 1.12
    print(name, x, z, 'level', round(float(level), 1), 'rough', round(float(rough), 1))

moves = [(1, 0), (0, 1), (1, 1), (1, -1)] + [(s * a, t * b) for a, b in ((2, 1), (1, 2), (3, 1), (1, 3), (3, 2), (2, 3), (4, 1), (1, 4), (5, 1), (1, 5), (5, 2), (2, 5), (4, 3), (3, 4), (6, 1), (1, 6)) for s, t in ((1, 1), (1, -1))]
moves = np.array(moves + [(-a, -b) for a, b in moves], np.int64)


@njit(cache=True)
def travel(g, slope, avoid, prefer, mv, D, start, goals, limit):
    rows, cols = g.shape
    cost = np.full(rows * cols, np.inf)
    via = np.full(rows * cols, -1, np.int32)
    heap = [(0., start)]
    cost[start] = 0.
    while heap:
        c, k = heapq.heappop(heap)
        if c > cost[k]: continue
        if goals[k]: return k, via
        j, i = k // cols, k % cols
        for m in range(mv.shape[0]):
            a, b = i + mv[m, 0], j + mv[m, 1]
            if a < 3 or b < 3 or a >= cols - 3 or b >= rows - 3: continue
            if avoid[b, a]: continue
            L = D * np.sqrt(float(mv[m, 0] ** 2 + mv[m, 1] ** 2))
            grade = abs(g[b, a] - g[j, i]) / L
            if grade > limit * 1.5: continue
            # intermediate humps and hollows need earthworks
            mid = .5 * (g[(j + b) // 2, (i + a) // 2] + g[(j + b + 1) // 2, (i + a + 1) // 2]) - .5 * (g[b, a] + g[j, i])
            w = 1. + 2.2 * (grade / limit) ** 2 + (12. * (grade / limit - 1.) if grade > limit else 0.)
            w += 1.6 * slope[b, a] ** 2 + .22 * abs(mid)
            if prefer[b, a]: w *= .38
            n = c + L * w
            q = b * cols + a
            if n < cost[q]:
                cost[q] = n
                via[q] = k
                heapq.heappush(heap, (n, q))
    return -1, via


@njit(cache=True)
def steer(g, slope, avoid, prefer, D, start, goals, limit):
    """The same search with a heading: a step turns by an eighth at most, so a hairpin leaves some twenty-four metres between its legs."""
    rows, cols = g.shape; n = rows * cols * 8
    cost = np.full(n, np.float32(1e18), np.float32); via = np.full(n, -1, np.int32); mx = (1, 1, 0, -1, -1, -1, 0, 1); mz = (0, 1, 1, 1, 0, -1, -1, -1)
    heap = [(0., start * 8)]; cost[start * 8] = 0.
    for a in range(1, 8): cost[start * 8 + a] = 0.; heapq.heappush(heap, (0., start * 8 + a))
    while heap:
        c, k = heapq.heappop(heap)
        if c > cost[k] + 1e-3 * (1. + c * 1e-3): continue
        p, a = k // 8, k % 8
        if goals[p]: return k, via
        j, i = p // cols, p % cols
        for t in (0, 1, -1):
            b = (a + t) % 8; x, z = i + mx[b], j + mz[b]
            if x < 3 or z < 3 or x >= cols - 3 or z >= rows - 3 or avoid[z, x]: continue
            L = D * (1.41421 if b & 1 else 1.); grade = abs(g[z, x] - g[j, i]) / L
            if grade > limit * 3.2: continue
            w = 1. + 2.2 * (grade / limit) ** 2 + (12. * (grade / limit - 1.) if grade > limit else 0.) + 1.6 * slope[z, x] ** 2
            if prefer[z, x]: w *= .38
            e = c + L * w + (0. if t == 0 else 1.6); q = (z * cols + x) * 8 + b
            if e < cost[q] - 1e-3: cost[q] = e; via[q] = k; heapq.heappush(heap, (e, q))
    return -1, via


@njit(cache=True)
def level_out(y, seg, limit):
    """Share the excess between cut and fill until no stretch is steeper than the limit."""
    for it in range(6000):
        worst = 0.
        for i in range(1, y.size):
            top = limit * max(.5, seg[i])
            e = y[i] - y[i - 1]
            if abs(e) > top:
                q = (abs(e) - top) * (.5 if e > 0 else -.5)
                y[i - 1] += q; y[i] -= q
                worst = max(worst, abs(q))
        if worst < .01: break
    return y


@njit(cache=True)
def unbend(P, O, R, rounds):
    """Open every bend to a radius a car can hold: arcs that fold too far are spread, the rest leans back to where it was."""
    n = P.shape[0]
    for it in range(rounds):
        for k in (2, 3, 5, 7):
            want = 2 * R * np.sin(min(1.45, k * 4. / R))
            for i in range(k, n - k):
                ax, az = P[i - k]; bx, bz = P[i + k]; dx, dz = bx - ax, bz - az; L = np.sqrt(dx * dx + dz * dz) + 1e-6
                if L >= want: continue
                q = (want - L) * .16; ux, uz = dx / L, dz / L
                if i - k > 2: P[i - k, 0] -= ux * q; P[i - k, 1] -= uz * q
                if i + k < n - 3: P[i + k, 0] += ux * q; P[i + k, 1] += uz * q
        for i in range(2, n - 2):
            mx, mz = .5 * (P[i - 1, 0] + P[i + 1, 0]), .5 * (P[i - 1, 1] + P[i + 1, 1]); P[i, 0] += (mx - P[i, 0]) * .12; P[i, 1] += (mz - P[i, 1]) * .12
        if it % 4 == 0:
            for i in range(3, n - 3):
                best = 1e18; b = 0
                for j in range(max(0, i - 40), min(O.shape[0], i + 41)):
                    e = (O[j, 0] - P[i, 0]) ** 2 + (O[j, 1] - P[i, 1]) ** 2
                    if e < best: best = e; b = j
                P[i, 0] += (O[b, 0] - P[i, 0]) * .02; P[i, 1] += (O[b, 1] - P[i, 1]) * .02


def even(P, step=4.):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; s = np.linspace(0, d[-1], max(8, int(d[-1] / step)) + 1); return np.c_[np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])]


def bends(P, k=3):
    a, b, c = P[:-2 * k], P[k:-k], P[2 * k:]; A, B, C = np.hypot(*(b - a).T), np.hypot(*(c - b).T), np.hypot(*(c - a).T); area = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) / 2
    return np.r_[np.full(k, 1e3), np.minimum(1e3, A * B * C / np.maximum(4 * area, 1e-3)), np.full(k, 1e3)]


avoid = water | (g < 3.)
rect = (XX > RECT[0] + 30) & (XX < RECT[1] - 30) & (ZZ > RECT[2] + 30)
avoid |= rect
used = np.zeros(g.shape, bool); calm = ndi.gaussian_filter(g, 1.5)
tracks = []


def spot(p, snap):
    """Nearest dry, gentle place. A summit snaps to the highest ground in reach."""
    i, j = ix(p[0]), iz(p[1])
    r = max(1, int(snap / D))
    jj, ii = np.mgrid[max(3, j - r):min(rows - 3, j + r + 1), max(3, i - r):min(cols - 3, i + r + 1)]
    score = g[jj, ii].copy() if len(p) > 2 else -slope[jj, ii] * 60 - np.hypot(jj - j, ii - i) * D * .1
    score[avoid[jj, ii]] = -1e9
    k = np.argmax(score)
    return int(jj.ravel()[k]) * cols + int(ii.ravel()[k])


def road(name, points, limit=.2, snap=140, width=2.6):
    keys = [spot(p, 260 if len(p) > 2 else snap) for p in points]
    line = []
    for a, b in zip(keys, keys[1:]):
        goals = np.zeros(rows * cols, np.bool_); goals[b] = True
        end, via = steer(calm, slope, avoid, used, D, a, goals, limit)
        if end < 0: print('  no way', name, a % cols * D + X0, a // cols * D + Z0); return
        part = [end]
        while via[part[-1]] >= 0: part.append(int(via[part[-1]]))
        part = [k // 8 for k in part[::-1]]
        line += part if not line else part[1:]
    P = np.array([(X0 + k % cols * D, Z0 + k // cols * D) for k in line])
    for p, q in zip(P, P[1:]):
        for t in np.linspace(0, 1, int(np.hypot(*(q - p)) / 4) + 2):
            c = p + (q - p) * t
            used[iz(c[1]), ix(c[0])] = True
    # round the corners and even out the gradient
    n = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    m = max(8, int(n[-1] / 4))
    s = np.linspace(0, n[-1], m)
    Q = np.c_[np.interp(s, n, P[:, 0]), np.interp(s, n, P[:, 1])]
    ends = Q[0].copy(), Q[-1].copy()
    pad = 24
    E = np.pad(Q, ((pad, pad), (0, 0)), mode='edge')
    E = ndi.gaussian_filter1d(E, 2.1, axis=0)[pad:-pad]
    f = np.minimum(1, np.minimum(np.arange(m), np.arange(m)[::-1]) / 10.)[:, None]
    Q = Q * (1 - f) + E * f
    Q[0], Q[-1] = ends
    before = bends(Q).min(); Q = even(Q); base = Q.copy()
    for _ in range(4): Q = even(Q); unbend(Q, base, 10., 6)
    Q = even(Q); m = len(Q); f = np.minimum(1, np.minimum(np.arange(m), np.arange(m)[::-1]) / 10.)[:, None]; radius = bends(Q)
    y = ndi.map_coordinates(h, [(Q[:, 1] - Z0) / 4, (Q[:, 0] - X0) / 4], order=1)
    e = ndi.gaussian_filter1d(np.pad(y, 24, mode='edge'), 5.)[24:-24]
    y = y * (1 - f[:, 0]) + e * f[:, 0]
    seg = np.r_[1, np.hypot(*np.diff(Q, axis=0).T)]
    dry = np.full(len(y), -1e4)                                                # stay above the lakes it passes
    for l in lakes:
        c, s_ = np.cos(l['yaw']), np.sin(l['yaw']); dx, dz = Q[:, 0] - l['x'], Q[:, 1] - l['z']; rho = np.hypot((dx * c + dz * s_) / l['a'], (dz * c - dx * s_) / l['b'])
        dry = np.maximum(dry, np.where(rho < 2.4, l['level'] + 1.1 - np.maximum(0, rho - 1.6) * min(l['a'], l['b']) * .28, -1e4))
    for _ in range(6): y = np.maximum(level_out(y, seg, limit * 1.3), dry)
    print('   tightest bend', round(float(before), 1), '->', round(float(radius.min()), 1), 'm, under 9 m:', int((radius < 9).sum()))
    tracks.append(dict(name=name, width=width, bends=[int(i) for i in np.nonzero(radius < 17)[0]], points=[[round(float(a), 2), round(float(b), 2), round(float(c), 2)] for (a, c), b in zip(Q, y)]))
    d = np.abs(np.diff(y) / np.maximum(.5, seg[1:]))
    cut = y - ndi.map_coordinates(h, [(Q[:, 1] - Z0) / 4, (Q[:, 0] - X0) / 4], order=1)
    print(name, 'cut', round(float(cut.min()), 1), 'fill', round(float(cut.max()), 1), 'length', round(s[-1]), 'height', round(y.min()), '-', round(y.max()), 'grade mean', round(float(d.mean()), 3), 'max', round(float(d.max()), 3), round(time.time() - t0, 1), 's', flush=True)


road('Srednji prijevoj', [(-190, -2765), (-190, -4240), (-150, -5060)])
road('Visoki put', [(-2750, -4700), (-1500, -4920), (-150, -4960), (1700, -4720), (3250, -4650), (4180, -4760)])
road('Duga draga', [(-4300, -330), (-4350, -1000), (-4250, -2300), (-4050, -3450), (-2750, -4700)])
road('Tamna draga', [(5800, -330), (5860, -1300), (5600, -2700), (5230, -3550), (4180, -4760)])
road('Ponentsko sedlo', [(-1575, -1690), (-2950, -1500), (-4350, -1000)])
road('Levantsko sedlo', [(3375, -1540), (4600, -1300), (5860, -1300)])
road('Ponentska obala', [(-1575, -420), (-2700, -420), (-4300, -330)])
road('Levantska obala', [(3375, -420), (4700, -420), (5800, -330)])
for name, frm, top in [('Bijeli vrh', (-2750, -4700), (-3250, -5700, 1)), ('Vjetreni vrh', (1700, -4720), (1500, -5820, 1)),
                       ('Velika kula', (450, -4900), (1020, -4170, 1)), ('Zlatni rog', (-1500, -4920), (-1230, -4100, 1)),
                       ('Zalazni vrh', (-4350, -1500), (-6300, -1650, 1)), ('Sokolov greben', (-4100, -3200), (-6250, -3050, 1)),
                       ('Zorin vrh', (5750, -1800), (6750, -2350, 1)), ('Levantska glava', (5230, -3550), (6280, -3850, 1)),
                       ('Lijepi pogled', (3250, -4650), (3760, -3560, 1)), ('Ponentska glava', (-2950, -1500), (-2950, -2500, 1)),
                       ('Visoka polica', (-150, -5060), (-700, -5940, 1)), ('Crveni zub', (4180, -4760), (4950, -5330, 1))]:
    road(name, [frm, top], {'Vjetreni vrh': .29, 'Sokolov greben': .3}.get(name, .23))
road('Krug oko Dugog jezera', [(-4250, -1750), (-4680, -2230), (-4250, -2800)], .16)
road('Ponentski rt', [(-4300, -330), (-3850, 420)], .2)
json.dump(dict(lakes=lakes, tracks=tracks), open(W + '/routes.json', 'w'))
print('total km', sum(len(t['points']) for t in tracks) * 4 / 1000)
