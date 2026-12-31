"""The road network. The race roads of the first map keep their line and their profile to the centimetre; the roads
between them follow the real ones. Bridges and tunnels come out of the profile.
   py -3.12 tools/karta/roads.py WORK        reads land2.npy, old.npz, parts.npz; writes roads.npz and roads.json"""
import sys, os, json, heapq, time, numpy as np
from numba import njit
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import *
from places import spots, TOWNS
W = sys.argv[1]; t0 = time.time()
h2 = np.load(W + '/land2.npy'); lid = np.load(W + '/lid2.npy'); DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'); old = np.load(DATA + '/old.npz'); S = spots()
G = 16.; g = ndi.gaussian_filter(h2[::4, ::4], 1.6)[::2, ::2].astype(np.float32); rows, cols = g.shape
wet = ndi.uniform_filter(((h2[::4, ::4] < .8) | (lid[::4, ::4] > 0)).astype(np.float32), 3)[::2, ::2] > .2
slope = np.hypot(*np.gradient(g, G)).astype(np.float32); taken = np.zeros(g.shape, np.float32)
town = np.zeros(g.shape, np.float32)
wide = ndi.gaussian_filter(np.maximum(g, 0), 14.).astype(np.float32); wide_slope = np.hypot(*np.gradient(wide, G)).astype(np.float32)
even_ = ndi.gaussian_filter(np.maximum(g, 0), 1.7).astype(np.float32); even_slope = np.hypot(*np.gradient(even_, G)).astype(np.float32)
_l, _ = ndi.label(~wet); _n = np.bincount(_l.ravel()); _n[0] = 0; main = _n[_l] > 1500          # not on an islet
ix = lambda x: int(round((x - X0) / G)); iz = lambda z: int(round((z - Z0) / G))
#           half width, steepest, radius, smoothing of the profile, weight of slope
KINDS = {'autocesta': (10.75, .055, 170., 110., .6), 'magistrala': (4.3, .075, 42., 26., 1.), 'cesta': (3.6, .105, 20., 15., .8), 'planinska': (3.2, .135, 12.5, 9., .5), 'makadam': (2.7, .17, 11., 8., .4)}


@njit(cache=True)
def search(g, wet, slope, cost0, D, start, goals, limit, side, turn, cap, hair, lo_i, hi_i, lo_j, hi_j):
    """Cheapest way with a heading: a step turns by an eighth at most."""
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
            if x < lo_i or z < lo_j or x >= hi_i or z >= hi_j: continue
            L = D * (1.41421356 if b & 1 else 1.)
            if wet[z, x] > 0.:
                if wet[z, x] > 50.: continue
                w = wet[z, x]
            else:
                e = abs(max(g[z, x], .5) - max(g[j, i], .5)) / L
                w = 1. + 1.6 * (e / limit) ** 2 + (45. * (e / limit - 1.) if e > limit else 0.) + side * slope[z, x] ** 2
                if w > cap: w = cap                       # past this price a tunnel or a viaduct is cheaper
            e = c + L * (w + cost0[z, x]) + (0. if t == 0 else turn); q = (z * cols + x) * 8 + b
            if e < cost[q] - 1e-3: cost[q] = e; via[q] = k; heapq.heappush(heap, (e, q))
        if hair > 0.:                                         # a hairpin: back the other way, one leg above the other
            for t in (2, -2):
                p2 = (a + t) % 8; m = 1 if p2 & 1 else 2; x, z = i + m * mx[p2], j + m * mz[p2]
                if x < lo_i or z < lo_j or x >= hi_i or z >= hi_j or wet[z, x] > 0.: continue
                rise = abs(g[z, x] - g[j, i])
                if rise > 30.: continue
                e = c + hair + 3.4 / limit * max(0., rise - 5.) + 40. * cost0[z, x]; q = (z * cols + x) * 8 + (a + 4) % 8
                if e < cost[q] - 1e-3: cost[q] = e; via[q] = k; heapq.heappush(heap, (e, q))
    return -1, via


@njit(cache=True)
def climb(g, price, taken, D, sj, si, ej, ei, limit, turn, hair, depth, soil, first):
    """The way together with its height: it may stand up to `depth` metres in or over the ground, so it climbs a wall
    of any steepness in even legs. Costs are metres of easy road."""
    rows, cols = g.shape; Y = 2 * depth + 1; n = rows * cols * 8 * Y; big = np.float32(1e18)
    cost = np.full(n, big, np.float32); via = np.full(n, -1, np.int32); mx = (1, 1, 0, -1, -1, -1, 0, 1); mz = (0, 1, 1, 1, 0, -1, -1, -1); base = np.floor(g).astype(np.int32) - depth
    heap = [(0., 0., 0)]; heap.pop()
    for a in range(8):
        if first >= 0 and min((a - first) % 8, (first - a) % 8) > 1: continue
        for l in range(depth - 2, depth + 3): q = ((sj * cols + si) * 8 + a) * Y + l; cost[q] = 0.; heapq.heappush(heap, (0., 0., q))
    while heap:
        f, c, k = heapq.heappop(heap)
        if c > cost[k] + 1e-3 * (1. + c * 1e-3): continue
        l = k % Y; r = k // Y; a = r % 8; p = r // 8; j, i = p // cols, p % cols
        if j == ej and i == ei and abs(l - depth) <= 2: return k, via, base
        y = base[j, i] + l
        for m in range(5):
            if m < 3: b = (a + (0, 1, -1)[m]) % 8; x, z = i + mx[b], j + mz[b]; L = D * (1.41421356 if b & 1 else 1.); extra = 0. if m == 0 else turn
            else:
                if hair <= 0.: break
                t = (a + (2 if m == 3 else 6)) % 8; h = 1 if t & 1 else 2; x, z = i + h * mx[t], j + h * mz[t]; b = (a + 4) % 8; L = 52.; extra = hair
            if x < 0 or z < 0 or x >= cols or z >= rows or price[z, x] > 50.: continue
            rise = int(limit * L + .35)
            for d in range(-rise, rise + 1):
                y2 = y + d; q2 = y2 - base[z, x]
                if q2 < 0 or q2 >= Y: continue
                over = y2 - g[z, x]; w = (price[z, x] if price[z, x] > 0. else 1. + soil * over * over) + .55 * (d / (limit * L)) ** 2 + taken[z, x]
                e = c + L * w + extra; q = ((z * cols + x) * 8 + b) * Y + q2
                if e < cost[q] - 1e-3: cost[q] = e; via[q] = k; heapq.heappush(heap, (e + D * np.sqrt(float((x - ei) ** 2 + (z - ej) ** 2)), e, q))
    return -1, via, base


@njit(cache=True)
def settle(ground, wet, lo, hi, limit, ds, dy, base, levels, deck, bore):
    """The cheapest profile: earth, viaducts and tunnels priced by the metre, never steeper than the limit."""
    n = ground.size; reach = max(1, int(limit * ds / dy + 1e-6)); best = np.full((n, levels), np.float32(1e18), np.float32); back = np.zeros((n, levels), np.int16)
    for i in range(n):
        for k in range(levels):
            y = base + k * dy
            if y < lo[i] or y > hi[i]: continue
            gap = y - ground[i]
            if wet[i]: c = 34. + .5 * max(0., y - 7.) if y >= 6. else 60. + 40. * (6. - y)
            elif gap >= 0.: c = min(.16 * gap * gap, deck + .45 * gap)
            else: c = min(.11 * gap * gap, bore)
            if i == 0: best[i, k] = c; continue
            m = 1e18; w = 0
            for d in range(-reach, reach + 1):
                q = k + d
                if q < 0 or q >= levels: continue
                v = best[i - 1, q] + .35 * abs(d) / reach
                if v < m: m = v; w = d
            best[i, k] = m + c; back[i, k] = w
    out = np.empty(n); k = int(np.argmin(best[n - 1]))
    for i in range(n - 1, -1, -1): out[i] = base + k * dy; k += back[i, k]
    return out, float(best[n - 1].min())


def even(P, step):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P[:, :2], axis=0).T))]; s = np.linspace(0, d[-1], max(8, int(round(d[-1] / step))) + 1); return np.stack([np.interp(s, d, P[:, c]) for c in range(P.shape[1])], 1)
def ground(P, a=h2, s=2.): return ndi.map_coordinates(a, [(P[:, 1] - Z0) / s, (P[:, 0] - X0) / s], order=1, mode='nearest')
def bend(P):
    v = np.gradient(P[:, :2], axis=0); L = np.maximum(np.hypot(*v.T), 1e-6); a = np.unwrap(np.arctan2(v[:, 1], v[:, 0])); return np.gradient(a) / L


roads = {}; order = []
def add(name, kind, P, y, hw=None, bank=None, old_=False, label=None, spans=None, joins=(None, None)):
    """P every two metres."""
    k = ndi.gaussian_filter1d(bend(P), 3., mode='nearest'); half = KINDS[kind][0] if kind in KINDS else 3.5
    hw = np.full(len(P), half) if hw is None else hw; bank = np.clip(-k * {'autocesta': 9., 'magistrala': 2.6}.get(kind, 1.3), -.062, .062) if bank is None else bank
    roads[name] = dict(name=name, kind=kind, p=np.c_[P[:, 0], y, P[:, 1]], hw=hw, k=k, bank=bank, old=old_, label=label or name, spans=spans or [], joins=joins, meets=[]); order.append(name)
    for x, z in P[::4]:
        i, j = ix(x), iz(z); r = 3 if kind == 'autocesta' else 2; taken[max(0, j - r):j + r + 1, max(0, i - r):i + r + 1] = 5.
    e = min(30, len(P) // 4); r = roads[name]; L = 2. * (len(P) - 1); gr = np.abs(np.gradient(y, 2.)); print(f"{name:14s} {kind:10s} {L / 1000:5.1f} km  y {y.min():6.1f}..{y.max():6.1f}  grade {gr.max():.3f}  R {1 / max(1e-6, np.abs(k[e:-e]).max()):4.0f}@{P[e + np.abs(k[e:-e]).argmax(), 0]:.0f},{P[e + np.abs(k[e:-e]).argmax(), 1]:.0f}  " + ' '.join(f"{a} {2 * (e - b)}m@{P[(b + e) // 2, 0]:.0f},{P[(b + e) // 2, 1]:.0f}" for a, b, e in [(q[0], q[1], q[2]) for q in r['spans']]), round(time.time() - t0), 's', flush=True)


def node(q, limit_wet=True):
    if isinstance(q, str): q = S[q]
    i, j = np.clip(ix(q[0]), 4, cols - 5), np.clip(iz(q[1]), 4, rows - 5)
    if not main[j, i] and limit_wet:
        r = 40; jj, ii = np.mgrid[max(4, j - r):min(rows - 4, j + r), max(4, i - r):min(cols - 4, i + r)]; d = np.hypot(jj - j, ii - i) + 1e4 * ~main[jj, ii]; k = d.argmin(); j, i = jj.ravel()[k], ii.ravel()[k]
    return int(j) * cols + int(i)
def on(name, q):
    """The point of a finished road nearest to a wish."""
    r = roads[name]; q = S[q] if isinstance(q, str) else q; d = np.hypot(r['p'][:, 0] - q[0], r['p'][:, 2] - q[1])
    for _, a, b in r['spans']: d[max(0, a - 18):b + 18] += 4000.
    return ('on', name, int(np.argmin(d)))


def way(name, kind, stops, label=None, over=(), limit=None, radius=None, height=None, tunnel=None, bridge=None, direct=False, ends_at=None):
    """A road through its stops. A stop is a town, a point in metres or a place on another road."""
    half, top, R, soft, side = KINDS[kind]; limit = limit or top; R = radius or R; tunnel = tunnel or {'autocesta': 15., 'magistrala': 15.}.get(kind, 26.); bridge = bridge or {'autocesta': 8., 'magistrala': 8.}.get(kind, 13.); pts = []; ends = [None, None]
    for n, q in enumerate(stops):
        if isinstance(q, tuple) and q[0] == 'on':
            p = roads[q[1]]['p'][q[2]]; pts.append((p[0], p[2]))
            if n == 0: ends[0] = q
            if n == len(stops) - 1: ends[1] = q
        else: pts.append(S[q] if isinstance(q, str) else q)
    water = np.where(wet, np.float32(99.), np.float32(0.))                               # the sea is crossed only where the plan says so
    for x, z, r in over: jj, ii = np.ogrid[:rows, :cols]; water[wet & (np.hypot(X0 + ii * G - x, Z0 + jj * G - z) < r)] = 4.
    land, steep = wide, wide_slope; line = []; heading = -1
    for a, b in zip(pts, pts[1:]) if not direct else ():
        s, e = node(a, not line), node(b); si, sj, ei, ej = s % cols, s // cols, e % cols, e // cols; far = abs(si - ei) + abs(sj - ej)
        if kind == 'autocesta':
            goals = np.zeros(rows * cols, np.bool_); goals[e] = True; m = 45 + int(.35 * far)
            end, via = search(land, water, steep, taken, G, s, goals, limit * .86, side, 70., 3., 0., max(3, min(si, ei) - m), min(cols - 3, max(si, ei) + m), max(3, min(sj, ej) - m), min(rows - 3, max(sj, ej) + m))
            if end < 0: print('no way', name, a, b); return
            cells = [end]
            while via[cells[-1]] >= 0: cells.append(int(via[cells[-1]]))
            cells = [k // 8 for k in cells[::-1]]
        else:
            m = 22 + int(.22 * far); i0, i1, j0, j1 = max(2, min(si, ei) - m), min(cols - 2, max(si, ei) + m), max(2, min(sj, ej) - m), min(rows - 2, max(sj, ej) + m); w = np.s_[j0:j1, i0:i1]; wide_ = i1 - i0
            for deep, h0 in (({'magistrala': 10, 'cesta': 12}.get(kind, 14), heading), (20, heading), (32, heading), (14, -1), (32, -1)):
              end, via, base = climb(even_[w], water[w], taken[w], G, sj - j0, si - i0, ej - j0, ei - i0, limit * .9, {'magistrala': 9.}.get(kind, 5.), {'magistrala': 0., 'cesta': 240.}.get(kind, 170.), deep, {'magistrala': .035, 'cesta': .018}.get(kind, .012), h0)
              if end >= 0: break
            if end < 0: print('no way', name, a, b); return
            part = [end]
            while via[part[-1]] >= 0: part.append(int(via[part[-1]]))
            Y = 2 * deep + 1; q = [((k // Y) // 8, (k // Y) % 8) for k in part[::-1]]; full = lambda c, f=(0, 0): (c // wide_ + f[1] + j0) * cols + c % wide_ + f[0] + i0; cells = [full(q[0][0])]
            for (c0, h0), (c1, h1) in zip(q, q[1:]):
                if (h1 - h0) % 8 == 4: f = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)][h0]; cells += [full(c0, f), full(c1, f)]      # round the hairpin off
                cells.append(full(c1))
            heading = q[-1][1]; del via
        line += cells if not line else cells[1:]
    P = np.array([(X0 + k % cols * G, Z0 + k // cols * G) for k in line] if not direct else pts, float)
    if direct: from scipy.interpolate import CubicSpline; t = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; P = CubicSpline(t, P)(np.linspace(0, t[-1], int(t[-1] / 4)))
    if ends[0] or ends_at: P[0] = pts[0]
    if ends[1]: P[-1] = pts[-1]
    if np.hypot(*np.diff(P, axis=0).T).sum() < 70.: print('   too short', name); return
    P = even(P, 4.); E = ndi.gaussian_filter1d(np.pad(P, ((30, 30), (0, 0)), mode='reflect', reflect_type='odd'), {'autocesta': 27., 'magistrala': 6.}.get(kind, 2.7), axis=0)[30:-30]; E[0], E[-1] = P[0], P[-1]; P = even(E, 4.)
    P = even(P, 2.); P[0], P[-1] = pts[0] if ends[0] else P[0], pts[-1] if ends[1] else P[-1]
    # arrive at a right angle to the road that is joined
    for e, t in ((0, ends[0]), (1, ends[1])):
        if not t: continue
        r = roads[t[1]]; c = r['p'][t[2]][[0, 2]]; v = np.gradient(r['p'][:, [0, 2]], axis=0)[t[2]]; v /= np.hypot(*v); nrm = np.array([-v[1], v[0]]); Q = P if e == 0 else P[::-1]; m = min(len(Q) // 3, 22); far = Q[m]; nrm *= np.sign((far - c) @ nrm) or 1.
        reach = np.hypot(*(far - c)); u = np.linspace(0, 1, m + 1)[:, None]; t1 = Q[min(len(Q) - 1, m + 3)] - Q[m]; t1 = t1 / max(1e-6, np.hypot(*t1)) * reach; H1, H2, H3, H4 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2; Q[:m + 1] = H1 * c + H2 * nrm * reach + H3 * far + H4 * t1
    P = even(P, 2.); n = len(P); gy = ground(P); dry = gy > .3
    sea = ndi.binary_dilation(~dry, iterations=3); base_y = np.maximum(np.where(sea, 0, gy), 1.6)
    y = ndi.gaussian_filter1d(base_y, soft / 2., mode='nearest'); floor = np.where(sea, 6.5, 1.9); roof = np.full(n, 1e4); held = np.zeros(n, np.bool_); lakes = ground(P, lid.astype(np.float32)) > .5
    if height:                                                                      # a fixed height somewhere on the way
        for (x, z), v, half_len in height: k = int(np.argmin(np.hypot(P[:, 0] - x, P[:, 1] - z))); q = slice(max(0, k - half_len), k + half_len); y[q] = v; held[q] = True
    for e, t in ((0, ends[0]), (1, ends[1])):
        if not t: continue
        r = roads[t[1]]; m = int(r['hw'][t[2]] / 2) + 2; q = slice(0, m) if e == 0 else slice(n - m, n); y[q] = r['p'][t[2], 1]; held[q] = True
    if ends_at: y[:4] = ends_at[0]; held[:4] = True
    # over or under a motorway, on the level with every other road it meets
    meets = []
    for other in order:
        r = roads[other]; d, k = cKDTree(r['p'][:, [0, 2]]).query(P, distance_upper_bound=9.); hit = np.flatnonzero(np.isfinite(d))
        for q in np.split(hit, np.flatnonzero(np.diff(hit) > 25) + 1):
            if not len(q): continue
            c = q[np.argmin(d[q])]
            if any(t and t[1] == other and abs(k[c] - t[2]) < 60 for t in ends) or min(c, n - 1 - c) < 25: continue
            o = r['p'][k[c], 1]; m = int(r['hw'][k[c]] / 2) + 5; q = slice(max(0, c - m), c + m)
            if kind == 'autocesta' or r['kind'] == 'autocesta':
                if y[c] > o + (1 if kind == 'autocesta' else 3): floor[q] = np.maximum(floor[q], o + 6.6)
                else: roof[q] = np.minimum(roof[q], o - 6.6)
            else: y[q] = o; held[q] = True; meets.append((int(c), other, int(k[c])))
    seg = np.r_[2., np.hypot(*np.diff(P, axis=0).T)]
    ds, dy = 16., .2; pick = np.arange(0, n, 8); pick = np.r_[pick, n - 1] if pick[-1] != n - 1 else pick; fixed = np.where(held, y, np.nan); near = ndi.gaussian_filter1d(base_y, soft / 7., mode='nearest')
    lo = floor.copy(); hi = roof.copy(); lo[held] = fixed[held] - dy; hi[held] = fixed[held] + dy; lo = ndi.maximum_filter1d(lo, 9); hi = ndi.minimum_filter1d(hi, 9); bad = lo > hi - 2 * dy; hi[bad] = lo[bad] + 2 * dy
    base = max(0., min(near.min(), np.nanmin(np.r_[fixed, 1e9])) - 40.); levels = int((max(near.max(), np.nanmax(np.r_[fixed, 0.])) + 60. - base) / dy); deck, bore = (12., 14.) if direct else {'autocesta': (9., 26.), 'magistrala': (13., 40.), 'makadam': (120., 400.)}.get(kind, (40., 240.))
    for ease in (1., 1.25, 1.6, 2.2, 3.2, 5.):                                       # short links between fixed heights may be steeper
        q, price_ = settle(near[pick], (sea | lakes)[pick], lo[pick], hi[pick], limit * ease, ds, dy, base, levels, deck, bore)
        if price_ < 1e15: break
    y = np.interp(np.arange(n), pick, q)
    y = ndi.gaussian_filter1d(y, soft / 2.8, mode='nearest')
    if held.any():                                                                   # meet what is fixed exactly, easing in
        off = np.where(held, fixed - y, 0.); d, k = ndi.distance_transform_edt(~held, return_indices=True); y = y + off[k[0]] * (1 - smooth(0, max(12., soft * .8), d))
    gap = y - np.where(sea, -3, gy); spans = []
    def runs(m, close, least):
        m = ndi.binary_closing(np.pad(m, close), iterations=close)[close:-close] if close else m; e = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0])); return [(a, b) for a, b in zip(e[::2], e[1::2]) if b - a >= least]
    for a, b in runs((gap > bridge) | sea | lakes, 8, 9): spans.append(('bridge', max(2, a - 5), min(n - 3, b + 5)))
    for a, b in runs(-gap > tunnel, 10, 22): spans.append(('tunnel', max(2, a), min(n - 3, b)))
    spans.sort(key=lambda s: s[1]); add(name, kind, P, y, label=label, spans=spans, joins=tuple(ends)); roads[name]['meets'] = meets


def span(name, kind, a, b, label=None, stretch=1.1):
    """One sweep from the end of a road into the end of another."""
    A, B = roads[a[0]], roads[b[0]]; q = [r['p'][k] for r, k in ((A, a[1]), (B, b[1]))]; v = []
    for r, k in ((A, a[1]), (B, b[1])): w = (r['p'][-1] - r['p'][-6] if k == -1 else r['p'][0] - r['p'][5])[[0, 2]]; v.append(w / np.hypot(*w))
    p0, p1 = q[0][[0, 2]], q[1][[0, 2]]; L = np.hypot(*(p1 - p0)) * stretch; u = np.linspace(0, 1, 400)[:, None]
    P = (2 * u ** 3 - 3 * u ** 2 + 1) * p0 + (u ** 3 - 2 * u ** 2 + u) * v[0] * L * 1.6 + (-2 * u ** 3 + 3 * u ** 2) * p1 + (u ** 3 - u ** 2) * -v[1] * L * 1.6; P = even(P, 2.); t = np.linspace(0, 1, len(P)); s_ = t * t * (3 - 2 * t)
    ha, hb = A['hw'][a[1]], B['hw'][b[1]]; add(name, kind, P, q[0][1] * (1 - s_) + q[1][1] * s_, hw=ha * (1 - t) + hb * t, label=label, joins=(('on', a[0], a[1] % len(A['p'])), ('on', b[0], b[1] % len(B['p']))))


def seat(P, x, z, turn, lift, mid):
    t = np.radians(turn); R = np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]]); q = (P[:, [0, 2]] - mid) @ R; return np.c_[q[:, 0] + x, P[:, 1] + lift, q[:, 1] + z]
def middle(P): return P[::max(1, len(P) // 220)][:, [0, 2]].mean(0)


# ---- the race roads as they were
polje = np.concatenate([old['valley'][::4, :3]] + [old['v_' + k][:, :3] for k in ('trail', 'lago', 'arches', 'rocca', 'vigne')]); PM = middle(polje); PS = (3240, -3400, 252, 69.3); CM = middle(old['coast'][:, :3]); CS = (-480, 620, 180, 2.7)
def recall(name, kind, a, how, mid, label, spans=()):
    q = seat(a[:, :3], *how, mid); e = even(np.c_[q[:, 0], q[:, 2], q[:, 1], a[:, 5] if a.shape[1] > 5 else np.full(len(a), 2.6), a[:, 7] if a.shape[1] > 5 else np.zeros(len(a))], 2.)
    add(name, kind, e[:, :2], e[:, 2], hw=e[:, 3], bank=e[:, 4], old_=True, label=label, spans=[(k, int(b / 2), int(c / 2)) for k, b, c in spans])
recall('polje', 'brza', old['valley'], PS, PM, 'Zlatno polje', [('bridge', 4432 - 236, 4432 + 236)])
recall('obala', 'magistrala', old['coast'], CS, CM, 'Sunčana obala', [('tunnel', 1261, 1360)])
for k, label in (('trail', 'Put rijeke'), ('lago', 'Put mlina'), ('arches', 'Put lukova'), ('rocca', 'Put na tvrđavu'), ('vigne', 'Put vinograda')): recall('v_' + k, 'makadam', old['v_' + k], PS, PM, label)
sys.modules['__main__'].__dict__  # the plan itself stands in network.py
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'network.py'), encoding='utf-8').read())

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'trails.py'), encoding='utf-8').read())

np.savez(W + '/roads.npz', **{f'{n}/{k}': roads[n][k] for n in order for k in ('p', 'hw', 'k', 'bank')})
json.dump([dict(name=n, kind=roads[n]['kind'], label=roads[n]['label'], old=roads[n]['old'], spans=[(a, int(b), int(c)) for a, b, c in roads[n]['spans']], joins=[None if not t else [t[1], int(t[2])] for t in roads[n]['joins']], meets=roads[n]['meets']) for n in order], open(W + '/roads.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('total', round(sum(2 * len(roads[n]['p']) for n in order) / 1000, 1), 'km,', sum(a == 'bridge' for n in order for a, _, _ in roads[n]['spans']), 'bridges,', sum(a == 'tunnel' for n in order for a, _, _ in roads[n]['spans']), 'tunnels')
C = {'autocesta': ((235, 60, 40), 5), 'brza': ((255, 150, 20), 5), 'magistrala': ((255, 205, 40), 4), 'cesta': ((255, 255, 240), 3), 'planinska': ((255, 240, 180), 3), 'makadam': ((225, 170, 110), 2)}
lines = [(*C[roads[n]['kind']], roads[n]['p'][::4][:, [0, 2]]) for n in order] + [((20, 20, 30) if a == 'tunnel' else (40, 90, 255), 4, roads[n]['p'][b:c + 1:3][:, [0, 2]]) for n in order for a, b, c in roads[n]['spans'] if c - b > 6]
picture(h2[::4, ::4], 8., W + '/plan.png', names=[(k, *v) for k, v in S.items()], lines=lines)
