"""One last grading run over every track on the finished ground.
Tracks that share a corridor were cut one after another, and the seam moved the ground under the first metres.
   py -3.12 tools/alpi/regrade.py WORK     after seam.py"""
import sys, json, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from numba import njit
from relief_common import *
W = sys.argv[1]; F = dict(np.load(W + '/final.npz')); h = F['h'].astype(np.float32); R = json.load(open(W + '/routes.json')); LIMIT = .40
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
ground = lambda x, z: ndi.map_coordinates(h, [(np.asarray(z) - Z0) / 2, (np.asarray(x) - X0) / 2], order=1, mode='nearest')
valley = lambda x, z, m=0.: (x > RECT[0] - m) & (x < RECT[1] + m) & (z > RECT[2] - m)
@njit(cache=True)
def level(y, seg, limit, pin):
    for it in range(8000):
        worst = 0.
        for i in range(1, y.size):
            top = limit * max(.5, seg[i]); e = y[i] - y[i - 1]
            if abs(e) <= top or (pin[i] and pin[i - 1]): continue
            q = abs(e) - top; s = 1. if e > 0 else -1.
            a = 0. if pin[i - 1] else (1. if pin[i] else .5)
            y[i - 1] += s * q * a; y[i] -= s * q * (1. - a); worst = max(worst, q)
        if worst < .01: break
    return y
def measure(p):
    x, z = p[:, 0], p[:, 2]; n = np.stack([np.gradient(x), np.gradient(z)], -1); n /= np.maximum(np.hypot(*n.T), 1e-6)[:, None]
    a, b = ground(x - 2.6 * n[:, 1], z + 2.6 * n[:, 0]), ground(x + 2.6 * n[:, 1], z - 2.6 * n[:, 0]); return ground(x, z).astype(np.float64), np.abs(a - b) / 5.2
def dense(p, step=.8):
    d = np.r_[0, np.cumsum(np.hypot(np.diff(p[:, 0]), np.diff(p[:, 2])))]; u = np.arange(0, d[-1] + step, step); return np.stack([np.interp(u, d, p[:, k]) for k in range(3)], -1)
# ---- heights: whoever comes second takes over the level of the track already there
ways = [np.array(t['points'], np.float64) for t in R['tracks'] + R['links']]; done = []
for k, p in enumerate(ways):
    x, z = p[:, 0], p[:, 2]; g, _ = measure(p); seg = np.r_[1, np.hypot(np.diff(x), np.diff(z))]; inner = valley(x, z); brink = valley(x, z, 5.) & ~inner; y = np.where(inner, g, p[:, 1])          # the first metres belong to the valley
    y[brink] = ground(np.clip(x[brink], RECT[0] + 1, RECT[1] - 1), np.maximum(z[brink], RECT[2] + 1)); pin = inner | brink          # and the next ones meet it on its level
    if done:
        q = np.concatenate(done); r, e = cKDTree(q[:, [0, 2]]).query(np.stack([x, z], -1)); same = (r < 4.5) & ~pin; y[same] = q[e[same], 1]; pin = pin | same
    y = level(y.copy(), seg, LIMIT, pin)
    run = np.cumsum(seg)
    for a, b in sorted(cKDTree(np.stack([x, z], -1)).query_pairs(3.2), key=lambda e: e[1]):          # a road that comes back over its own bed
        if run[b] - run[a] > 45 and not pin[b]: y[b] = y[a]; pin[b] = pin[a] = True
    y = level(y.copy(), seg, LIMIT, pin)
    low = np.full(len(y), -1e4)
    for l in R['lakes']:
        c, s = np.cos(l['yaw']), np.sin(l['yaw']); dx, dz = x - l['x'], z - l['z']; low[np.hypot((dx * c + dz * s) / l['a'], (dz * c - dx * s) / l['b']) < 1.22] = l['level'] + 1.
    y = np.where(pin, y, np.maximum(y, low))
    for i in list(range(1, len(y))) + list(range(len(y) - 2, -1, -1)):          # only ever raise, so the shores stay dry
        for j in (i - 1, i + 1):
            if 0 <= j < len(y) and not pin[i] and low.max() > 0: y[i] = max(y[i], y[j] - LIMIT * 1.1 * max(.5, seg[max(i, j)]))
    p[:, 1] = y; done.append(dense(p[~valley(x, z)]) if (~valley(x, z)).any() else p[:0])
    t = (R['tracks'] + R['links'])[k]; t['points'] = [[round(float(a), 2), round(float(b), 2), round(float(c), 2)] for a, b, c in p]
done = [dense(p) for p in ways]; every = np.concatenate(done); owner = np.concatenate([np.full(len(q), k) for k, q in enumerate(done)]); along = np.concatenate([.8 * np.arange(len(q)) for q in done]); tree = cKDTree(every[:, [0, 2]])
# ---- ground: cut and fill wherever it still disagrees
for turn in range(4):
    total = 0; most = 0.
    for me, p in enumerate(ways):
        x, y, z = p.T; start = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(z)))]; g, cross = measure(p); out = ~valley(x, z); work = ndi.binary_dilation(((np.abs(y - g) > .7) | (cross > .2)) & out, iterations=3) & out; lab, m = ndi.label(work)
        for k in range(1, m + 1):
            i = np.nonzero(lab == k)[0]; i = np.arange(max(0, i[0] - 1), min(len(x), i[-1] + 2)); q = dense(p[i]); gap = np.abs(y[i] - g[i]).max(); most = max(most, float(gap)); reach = 9. + 1.3 * min(float(gap), 14.)
            i0, j0 = np.maximum(0, ((q[:, [0, 2]].min(0) - reach - [X0, Z0]) / 2).astype(int)); i1, j1 = np.minimum([h.shape[1], h.shape[0]], ((q[:, [0, 2]].max(0) + reach - [X0, Z0]) / 2).astype(int) + 2); X, Z = np.meshgrid(X0 + 2. * np.arange(i0, i1), Z0 + 2. * np.arange(j0, j1)); C = np.stack([X.ravel(), Z.ravel()], -1); H = h[j0:j1, i0:i1]
            r, e = cKDTree(q[:, [0, 2]]).query(C); v = q[e, 1]; w = smooth(1., 0., np.clip((r - 3.9) / (4.4 + 1.15 * np.minimum(np.abs(v - H.ravel()), 14.)), 0, 1)); w[r > reach] = 0; w *= smooth(0., 6., np.maximum(np.maximum(RECT[0] - X, X - RECT[1]), RECT[2] - Z)).ravel()
            # another leg of the road close by, on its own level, keeps its bed
            rr, ee = tree.query(C, k=48, distance_upper_bound=9.); ok = np.isfinite(rr); ee = np.minimum(ee, len(every) - 1); sd, se = cKDTree(q[:, [0, 2]]).query(every[np.unique(ee)][:, [0, 2]]); bed = np.zeros(len(every), bool); bed[np.unique(ee)] = (sd < 4.5) & (np.abs(q[se, 1] - every[np.unique(ee), 1]) < .8)
            here = start[i[0]] + .8 * e; other = ok & ~bed[ee] & ~((owner[ee] == me) & (np.abs(along[ee] - here[:, None]) < 25)) & (np.abs(every[ee, 1] - v[:, None]) > .8); near = np.where(other, rr, 99.).min(1); w *= np.where(near < r + 2.5, 0., smooth(3.6, 6.5, near))
            h[j0:j1, i0:i1] = H * (1 - w.reshape(X.shape)) + v.reshape(X.shape) * w.reshape(X.shape); total += len(i)
    print('turn', turn, 'points graded', total, 'largest gap', round(most, 1), 'm')
    if not total: break
# ---- what is still lumpy gets raked over
for turn in range(3):
    mark = np.zeros(h.shape, bool); count = 0
    for p in ways[:len(R['tracks'])]:
        x, z = p[:, 0], p[:, 2]; g, cross = measure(p); step = np.maximum(.5, np.hypot(np.diff(x), np.diff(z))); rough = ((cross > .33) | (np.r_[0, np.abs(np.diff(g)) / step] > .46) | (np.abs(np.gradient(np.gradient(g))) > .6)) & ~valley(x, z)
        k = ndi.binary_dilation(rough, iterations=2) & ~valley(x, z); count += int(rough.sum()); mark[np.clip(((z[k] - Z0) / 2).round().astype(int), 0, h.shape[0] - 1), np.clip(((x[k] - X0) / 2).round().astype(int), 0, h.shape[1] - 1)] = True
    print('raking', count)
    if not count: break
    for j, i in ((slice(max(0, a.start - 12), a.stop + 12), slice(max(0, b.start - 12), b.stop + 12)) for a, b in ndi.find_objects(ndi.label(ndi.binary_dilation(mark, iterations=6))[0])):
        r = ndi.distance_transform_edt(~mark[j, i]) * 2; X, Z = np.meshgrid(X0 + 2. * np.arange(i.start, i.start + r.shape[1]), Z0 + 2. * np.arange(j.start, j.start + r.shape[0])); w = smooth(9., 3.5, r) * ~valley(X, Z); h[j, i] = h[j, i] * (1 - w) + ndi.gaussian_filter(h[j, i], 1.6) * w
for p, t in zip(ways, R['tracks'] + R['links']):
    g, cross = measure(p); o = ~valley(p[:, 0], p[:, 2]); seg = np.maximum(.5, np.hypot(np.diff(p[:, 0]), np.diff(p[:, 2])))
    if o.any(): print(f"{t['name']:20s} grade {(np.abs(np.diff(p[:, 1])) / seg)[o[1:]].max():.2f}  on the ground {(np.abs(np.diff(g)) / seg)[o[1:]].max():.2f}  crossfall {cross[o].max():.2f}  gap {np.abs(g - p[:, 1])[o].max():.1f} (>.5: {int((np.abs(g - p[:, 1])[o] > .5).sum())})")
F['h'] = h; np.savez(W + '/final.npz', **F); json.dump(R, open(W + '/routes.json', 'w'))
