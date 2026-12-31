"""Room to turn round where a track ends or doubles back, and one level where two tracks meet.
   py -3.12 tools/alpi/clearings.py WORK     after berms.py"""
import sys, json, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from relief_common import *
W = sys.argv[1]; F = dict(np.load(W + '/final.npz')); h = F['h'].astype(np.float32); road = F['road'].astype(np.float32); R = json.load(open(W + '/routes.json'))
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def ground(x, z):
    v = ndi.map_coordinates(h, [(np.atleast_1d(z) - Z0) / 2, (np.atleast_1d(x) - X0) / 2], order=1, mode='nearest'); return v if np.ndim(x) else float(v[0])
ways = []
for t in R['tracks']:
    q = np.array(t['points'], np.float64)[:, [0, 2]]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; s = np.arange(0, d[-1], 1.); ways.append(np.column_stack([np.interp(s, d, q[:, 0]), np.interp(s, d, q[:, 1])]))
trees = [cKDTree(q) for q in ways]; inside = lambda p: RECT[0] - 40 < p[0] < RECT[1] + 40 and p[1] > RECT[2] - 40
def window(c, r):
    i0, j0 = int((c[0] - r - X0) / 2), int((c[1] - r - Z0) / 2); i1, j1 = int((c[0] + r - X0) / 2) + 2, int((c[1] + r - Z0) / 2) + 2; X, Z = np.meshgrid(X0 + 2. * np.arange(i0, i1), Z0 + 2. * np.arange(j0, j1)); return (slice(j0, j1), slice(i0, i1)), X, Z
def outline(c, r, X, Z):
    """Metres outside an uneven edge, negative within."""
    a = np.arctan2(Z - c[1], X - c[0]); g = np.random.default_rng(int(abs(c[0] * 13 + c[1] * 7))); f = g.uniform(0, 6.28, 3); return np.hypot(X - c[0], Z - c[1]) - r * (1 + .10 * np.sin(2 * a + f[0]) + .06 * np.sin(3 * a + f[1]) + .04 * np.sin(5 * a + f[2]))
def shape(H, level, e): f = np.maximum(e, 0); return np.clip(H, level - .85 * f - .35 * np.maximum(f - 5, 0) ** 2, level + 1.05 * f + .10 * f * f)
def clear(name, c, r, level, tilt=(0., 0.), rim=.65):
    q, X, Z = window(c, r + 22); e = outline(c, r, X, Z); plane = level + tilt[0] * (X - c[0]) + tilt[1] * (Z - c[1]); H = h[q].copy(); new = shape(H, plane, e); new = np.where(e < 18, new, H)
    bed = np.minimum.reduce([t.query(np.column_stack([X.ravel(), Z.ravel()]), distance_upper_bound=30.)[0] for t in trees]).reshape(X.shape); keep = smooth(4., 6.5, bed) + smooth(3., -1., e)          # the way in keeps its bed
    new = H + (new - H) * np.clip(keep, 0, 1); a = np.linspace(0, 2 * np.pi, 72, endpoint=False); fall = level - np.array([ground(c[0] + (r + 9) * np.cos(v), c[1] + (r + 9) * np.sin(v)) for v in a]); fall = ndi.gaussian_filter1d(fall, 2., mode='wrap')
    drop = np.interp(np.arctan2(Z - c[1], X - c[0]) % (2 * np.pi), a, fall, period=2 * np.pi); wob = .7 + .3 * np.sin(X * .9 + Z * .55) * np.sin(Z * .8 - X * .35); new += rim * wob * smooth(1.5, 4., drop) * smooth(5., 8., bed) * np.exp(-((e - .8) / 1.5) ** 2)
    h[q] = new; road[q] = np.minimum(road[q], np.where(e < 0, 3.1 + e * .35, 3.1 + e)); print(f'{name:20s} clearing at {c[0]:.0f} {c[1]:.0f}, radius {r:.0f}, cut {max(0, (H - new).max()):.1f}, fill {max(0, (new - H).max()):.1f}')
for me, (t, q) in enumerate(zip(R['tracks'], ways)):          # the end of a track: the cheapest level place near it
    for end in (0, -1):
        p = q[end]; back = q[:30] if end == 0 else q[::-1][:30]
        if inside(p) or min(np.hypot(*(o - p).T).min() for k, o in enumerate(ways) if k != me) < 40: continue
        y = float(ground(*p)); a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        if (np.abs(ground(p[0] + 8 * np.cos(a), p[1] + 8 * np.sin(a)) - y) < 1.5).mean() > .72: continue
        best = (1e18,); reach = np.arange(len(back))
        for r in (0., 2., 4., 6.):
            for v in a[::2]:
                c = p + r * np.array([np.cos(v), np.sin(v)]); w, X, Z = window(c, 20); e = outline(c, 8.2, X, Z); within = outline(c, 8.2, *back.T) < -.5
                if not within[0] or within[-6:].any(): continue
                k = int(reach[within].max()); L = float(ground(*back[k]))          # level with the bed where it comes in
                cost = np.abs(shape(h[w], L, e) - h[w]).sum() + 4 * r
                if cost < best[0]: best = (cost, c, L)
        clear(t['name'], best[1], 8.2, best[2])
for t, q, tree in zip(R['tracks'], ways, trees):          # a track that comes back along itself turns on open ground
    pairs = np.array([(i, j) for i, j in tree.query_pairs(3.) if j - i > 45])
    if not len(pairs): continue
    i, j = pairs[(pairs[:, 1] - pairs[:, 0]).argmin()]; loop = q[i:j + 1]; far = np.hypot(*(loop - q[i]).T); c = loop[far > .45 * far.max()].mean(0); y = ground(*loop[far > .45 * far.max()].T); A = np.column_stack([loop[far > .45 * far.max()] - c, np.ones(len(y))]); gx, gz, L = np.linalg.lstsq(A, y, rcond=None)[0]; g = np.hypot(gx, gz); k = min(1., .07 / max(g, 1e-6)); r = float(np.clip(np.hypot(*(loop[far > .45 * far.max()] - c).T).max() + 3.5, 12, 17))
    v = np.linspace(0, 6.28, 48); fall = L - ground(c[0] + (r + 9) * np.cos(v), c[1] + (r + 9) * np.sin(v)).min()
    if g > .2 or fall < 8: continue          # only where missing the turn costs the car
    clear(t['name'], c, r, float(L), (gx * k, gz * k), .8)
for me, (t, q) in enumerate(zip(R['tracks'], ways)):          # a side track starts at the level of the one it leaves
    for end in (0, -1):
        p = q[end]; own = q if end == 0 else q[::-1]; k, o = min(((k, o) for k, o in enumerate(ways) if k != me), key=lambda m: np.hypot(*(m[1] - p).T).min()); gap = np.hypot(*(o - p).T); n = int(gap.argmin())
        if inside(p) or gap[n] > 12 or abs(float(ground(*p) - ground(*o[n]))) < .3 * max(gap[n], 2.): continue
        m = o[max(0, n - 14):n + 15]; join = np.r_[np.linspace(o[n], p, max(2, int(gap[n]) + 1))[:-1], own[:34]]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(join, axis=0).T))]; y = ndi.gaussian_filter1d(ground(*join.T).astype(float), 2., mode='nearest'); L = float(ground(*o[n])); y = L + (y - L) * smooth(4., 34., s)
        line = np.r_[join, m]; Y = np.r_[y, ndi.gaussian_filter1d(ground(*m.T).astype(float), 1.5, mode='nearest')]; w, X, Z = window(p, 44); C = np.column_stack([X.ravel(), Z.ravel()]); d, e = cKDTree(line).query(C, k=24); near = d[:, 0]; g = 1 / (d + .6) ** 3; want = (g * Y[e]).sum(1) / g.sum(1); mine = cKDTree(join).query(C)[0]; main = cKDTree(o).query(C)[0]
        a = smooth(10., 6.5, mine) * smooth(1.8, 4.2, main) * smooth(43, 34, np.hypot(X - p[0], Z - p[1]).ravel()); mouth = smooth(11., 5., np.hypot(*(C - (o[n] + p) / 2).T)) * smooth(1.8, 4.2, main); a = np.maximum(a, mouth).reshape(X.shape); H = h[w].copy(); h[w] = H + (want.reshape(X.shape) - H) * a; road[w] = np.minimum(road[w], mine.reshape(X.shape))
        print(f"{t['name']:20s} joins {R['tracks'][k]['name']} at {p[0]:.0f} {p[1]:.0f}: moved by up to {np.abs(h[w] - H).max():.1f} m, steepest now {np.abs(np.diff(ground(*join.T))).max():.2f}")
F['h'] = h; F['road'] = road; np.savez(W + '/final.npz', **F)
