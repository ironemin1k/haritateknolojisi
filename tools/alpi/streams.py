"""The water below every fall: a bed of its own beside the track, short fords where it crosses, gravel that drinks it where a gorge leaves room for one only.
   py -3.12 tools/alpi/streams.py WORK      after clearings.py; sites.py lays the water in"""
import sys, json, math, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from skimage.graph import route_through_array
from relief_common import *
W = sys.argv[1]; F = dict(np.load(W + '/final.npz')); h = F['h'].astype(np.float32); R = json.load(open(W + '/routes.json')); area = np.load(W + '/detail.npz')['area']
WISH = [('Sokolov slap', 6168, -3686), ('Visoki slap', -1060, -3954), ('Zorin slap', 6636, -2726), ('Vučji slap', -2452, -2882), ('Dugi slap', -3200, -1370), ('Zalazni slap', -6396, -1646), ('Vilin veo', 4880, -1546), ('Slap Gorskog oka', 996, -3230), ('Bijeli slap', -2944, -5490), ('Zrcalni slap', -5168, -3306), ('Crni slap', 5680, -4046), ('Slap pod kulama', 2552, -3498), ('Mali slap', -5684, -2030)]
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
hs = ndi.gaussian_filter(h[::2, ::2], 1.); gz, gx = np.gradient(hs, 4.); slope = np.hypot(gx, gz); flow = ndi.gaussian_filter(np.clip((np.log10(np.maximum(16, area)) - 2.4) / 4, 0, 1), .7)
ground = lambda x, z, a=h, s=2.: ndi.map_coordinates(a, [(np.asarray(z) - Z0) / s, (np.asarray(x) - X0) / s], order=1, mode='nearest')
def line(p, step):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s = np.linspace(0, d[-1], max(2, int(round(d[-1] / step)) + 1)); return np.column_stack([np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])])
beds = np.concatenate([line(np.array(t['points'], float)[:, [0, 2]], 2.) for t in R['tracks'] + R['links']]); tree = cKDTree(beds)
def lake(x, z):
    for L in R['lakes']:
        c, s = math.cos(L['yaw']), math.sin(L['yaw']); a, b = x - L['x'], z - L['z']
        if ((c * a + s * b) / L['a']) ** 2 + ((-s * a + c * b) / L['b']) ** 2 < 1.7 and ground([x], [z])[0] < L['level'] + .4: return True
    return False
def descend(j, i, n=1100):
    p = [(j, i)]
    for _ in range(n):
        if not (3 < j < hs.shape[0] - 4 and 3 < i < hs.shape[1] - 4): break
        a = hs[j - 1:j + 2, i - 1:i + 2].copy(); a -= np.array([[1.3, 1, 1.3], [1, 0, 1], [1.3, 1, 1.3]]) * .02; dj, di = divmod(int(np.argmin(a)), 3)
        if (dj, di) == (1, 1): break
        j += dj - 1; i += di - 1; p.append((j, i))
        x, z = X0 + 4. * i, Z0 + 4. * j
        if hs[j, i] < 1.2 or lake(x, z) or (RECT[0] - 14 < x < RECT[1] + 14 and z > RECT[2] - 14): break          # the sea, a lake or the valley
    return np.array(p)
def runs(on):
    e = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0])); return list(zip(e[::2], e[1::2]))
out, wet, total = [], np.zeros(h.shape, np.float32), [0, 0, 0, 0]
for name, x, z in WISH:
    j, i = int((z - Z0) / 4), int((x - X0) / 4); s_ = slice(j - 8, j + 9), slice(i - 8, i + 9); q = np.where(slope[s_] > .7, flow[s_], -1); a = np.unravel_index(q.argmax(), q.shape); p = descend(j - 8 + a[0], i - 8 + a[1])
    if len(p) < 12: print('  no fall', name); continue
    # The way down again, now at a price for climbing out of the hollow and a high one for a track.
    lo = np.maximum(p.min(0) - 14, 2); hi = np.minimum(p.max(0) + 15, np.array(hs.shape) - 2); w = slice(lo[0], hi[0]), slice(lo[1], hi[1]); c = hs[w]; off = ndi.distance_transform_edt(~np.isin(np.arange(c.size), np.ravel_multi_index((p - lo).T, c.shape)).reshape(c.shape)) * 4.
    gj, gi = np.mgrid[w]; d = tree.query(np.column_stack([X0 + 4. * gi.ravel(), Z0 + 4. * gj.ravel()]), workers=6)[0].reshape(c.shape); before = tree.query(np.column_stack([X0 + 4. * p[:, 1], Z0 + 4. * p[:, 0]]))[0]
    rise = np.clip(c - ndi.minimum_filter(c, 7), 0, 14); cost = 1 + .35 * rise + 26 * smooth(11., 7., d) + 3 * np.clip(off - 26, 0, 40); e = len(p) - 1
    while e > 12 and before[e] < 10: e -= 1
    route = np.array(route_through_array(cost, tuple(p[0] - lo), tuple(p[e] - lo), fully_connected=True, geometric=True)[0]) + lo
    P = np.column_stack([X0 + 4. * route[:, 1], Z0 + 4. * route[:, 0]]); P = line(ndi.gaussian_filter1d(np.pad(P, ((9, 9), (0, 0)), mode='edge'), 1.7, axis=0)[7:-7], 2.); n = len(P); d, near = tree.query(P)
    # quiet water winds a little where there is room
    v = np.gradient(P, axis=0); v /= np.maximum(np.hypot(*v.T), 1e-6)[:, None]; fall = ndi.gaussian_filter1d(np.abs(np.gradient(ground(*P.T), 2.)), 3); wob = ndi.gaussian_filter1d(np.random.default_rng(len(name) * 7 + n).standard_normal(n), 7); wob *= 3.4 / max(1e-6, np.abs(wob).max()) * smooth(.75, .3, fall) * smooth(10, 19, d) * np.clip(np.arange(n) / 12, 0, 1)
    P = line(ndi.gaussian_filter1d(P + np.column_stack([-v[:, 1], v[:, 0]]) * wob[:, None], 1., axis=0, mode='nearest'), 2.); n = len(P); d, near = tree.query(P)
    g = np.minimum.reduce([ground(*(P + o).T) for o in ((0, 0), (1.5, 0), (-1.5, 0), (0, 1.5), (0, -1.5))]); g = ndi.gaussian_filter1d(g, 1.); y = np.minimum.accumulate(g)
    st = ndi.gaussian_filter1d(np.clip(-np.gradient(y, 2.), 0, 4), 1.5); run = np.r_[0, np.cumsum(np.hypot(2., np.diff(y)))]; full = (1.2 + 2.4 * np.clip(run / 420, 0, 1) + 1.1 * np.clip((run - 1300) / 1600, 0, 1)) * (1 + .9 * np.clip(st - .4, 0, 1.6)) * np.clip(run / 9, .15, 1)
    # where it meets a track: across it in a ford, or away into the gravel
    keep = np.ones(n); ford = np.zeros(n); v = np.gradient(P, axis=0); fords = sinks = 0
    for a, b in runs(d < 4.9 + full):
        t = np.gradient(beds, axis=0)[near[(a + b) // 2]]; m = v[(a + b) // 2]; angle = abs(t @ m) / max(1e-6, np.hypot(*t) * np.hypot(*m)); core = (d[a:b] < 3.4)
        if core.any() and angle < .80 and b - a < 20 and a > 6 and b < n - 6 and st[max(0, a - 3):b + 3].max() < .62: ford[a:b] = 1; fords += 1
        elif d[a:b].min() < 5.2 + full[a:b].min() * .6: keep[max(0, a - 1):b + 1] = 0; sinks += 1
        else: full[a:b] = np.minimum(full[a:b], np.maximum(1., d[a:b] - 5.2))
    for a, b in runs(g - y > 2.6): keep[max(0, a - 1):b + 1] = 0; sinks += 1          # never uphill
    for a, b in runs(keep > 0):
        if b - a < 14: keep[a:b] = 0
    ends = ndi.gaussian_filter1d(ndi.minimum_filter1d(keep, 7), 2.) * keep; full = ndi.gaussian_filter1d(full, 1.5) * np.clip(ends * 1.15, 0, 1); full[-8:] *= np.linspace(1, .2, 8)
    # The bed: under the ground beside it, level with the track in a ford, never rising.
    cut = np.where(ford > 0, .0, .62) * smooth(1.6, .7, st); cut = ndi.gaussian_filter1d(cut, 1.2) * smooth(.2, 1.2, full); bed = np.minimum.accumulate(g - cut); bed = np.where(ford > 0, np.minimum(ground(*P.T), bed + .5), bed); level = bed + np.where(ford > 0, .09, .10 + .20 * smooth(.2, 1., full) * smooth(1.6, .7, st))
    fine = np.flatnonzero(keep > 0)
    if not len(fine): print('  all gone', name); continue
    k = cKDTree(P[fine]); a0, a1 = P.min(0) - 14, P.max(0) + 14; i0, i1 = int((a0[0] - X0) / 2), int((a1[0] - X0) / 2) + 1; j0, j1 = int((a0[1] - Z0) / 2), int((a1[1] - Z0) / 2) + 1; J, I = np.mgrid[j0:j1, i0:i1]; q = np.column_stack([X0 + 2. * I.ravel(), Z0 + 2. * J.ravel()]); dd, ii = k.query(q, distance_upper_bound=12., workers=6); ok = np.isfinite(dd); q, dd, ii = q[ok], dd[ok], fine[ii[ok]]; J, I = J.ravel()[ok], I.ravel()[ok]
    tr = tree.query(q, workers=6)[0]; H = h[J, I]; inside = (q[:, 0] > RECT[0] - 6) & (q[:, 0] < RECT[1] + 6) & (q[:, 1] > RECT[2] - 6); half = np.maximum(full[ii] * .8, .8); bank = bed[ii] + np.maximum(0, dd - half) * (.42 + .3 * smooth(.5, 1.5, st[ii]))
    amount = smooth(5.0, 6.8, tr) * smooth(.15, .8, full[ii]) * smooth(1.9, 1., st[ii]) * (~inside) * (ford[ii] < .5); h[J, I] = H + (np.minimum(H, bank) - H) * amount
    # and a hollow under the bed line is filled up to it, so no water stands in the air
    here = h[J, I]; fill = (dd < half + .6) & (ford[ii] < .5) & ~inside & (tr > 5.4); h[J, I] = np.where(fill, np.maximum(here, np.minimum(bed[ii] - .05, here + 2.)), here); wet[J, I] = np.maximum(wet[J, I], smooth(half + 2.4, half * .6, dd) * smooth(.1, .8, full[ii]))
    total[0] += 2 * n; total[1] += int(2 * (keep > 0).sum()); total[2] += fords; total[3] += sinks
    out.append(dict(name=name, p=np.round(P, 2).tolist(), bed=np.round(bed, 2).tolist(), level=np.round(level, 2).tolist(), width=np.round(full, 2).tolist(), steep=np.round(st, 3).tolist(), ford=ford.astype(int).tolist()))
    print(f'{name:24s} {2 * n:5d} m, was {4 * int((before < 6).sum()):4d} m on a track; {fords} fords, {sinks} sinks, flowing {2 * int((keep > 0).sum())} m, drop {g[0] - g[-1]:.0f}')
F['h'] = h; F['wet'] = wet; np.savez(W + '/final.npz', **F); json.dump(out, open(W + '/streams.json', 'w')); print(f'{len(out)} streams, {total[0]} m, flowing {total[1]} m, {total[2]} fords, {total[3]} sinks')
