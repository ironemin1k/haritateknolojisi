"""Bends over a drop: the bed leans into the turn and an earth bank runs along its outer edge, as on any mountain road.
   py -3.12 tools/alpi/berms.py WORK     after regrade.py; the first slope out of the valley gets one even gradient"""
import sys, json, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from relief_common import *
W = sys.argv[1]; F = dict(np.load(W + '/final.npz')); h = F['h'].astype(np.float32); R = json.load(open(W + '/routes.json')); STEP = 2.
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
ground = lambda x, z: ndi.map_coordinates(h, [(np.asarray(z) - Z0) / 2, (np.asarray(x) - X0) / 2], order=1, mode='nearest')
border = lambda x, z: np.maximum(np.maximum(RECT[0] - x, x - RECT[1]), RECT[2] - z)          # metres outside the driving valley
ways = []
for t in R['tracks'] + R['links']:
    q = np.array(t['points'], np.float64)[:, [0, 2]]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; s = np.arange(0, d[-1], STEP); q = np.column_stack([np.interp(s, d, q[:, 0]), np.interp(s, d, q[:, 1])])
    v = np.gradient(ndi.gaussian_filter1d(q, 1.6, axis=0, mode='nearest'), STEP, axis=0); v /= np.maximum(np.hypot(*v.T), .01)[:, None]; ways.append((q, v, np.gradient(np.unwrap(np.arctan2(v[:, 1], v[:, 0])), STEP)))
every = np.concatenate([w[0] for w in ways]); owner = np.concatenate([np.full(len(w[0]), k) for k, w in enumerate(ways)]); along = np.concatenate([STEP * np.arange(len(w[0])) for w in ways]); tree = cKDTree(every)
# ---- the first slope outside the valley, where every visitor starts: one even gradient instead of steps, pinned where it meets the valley
level = ground(*every.T)
for me, (q, v, bend) in enumerate(ways[:len(R['tracks'])]):
    b = border(*q.T); y = ground(*q.T).astype(np.float64); free = smooth(2., 60., b) * smooth(330., 250., b)
    even = y.copy(); far, own = cKDTree(q).query(every); shared = (far < 3.5) & (np.abs(level - y[own]) < 1.2)          # a road on this same bed moves with it
    for turn in range(60): even += free * (ndi.gaussian_filter1d(even, 6., mode='nearest') - even) * .5
    move = 7. * np.tanh((even - y) / 7.); lab, m = ndi.label(np.abs(move) > .12)
    for i in ((np.nonzero(lab == k)[0]) for k in range(1, m + 1)):
        i = np.arange(max(0, i[0] - 3), min(len(q), i[-1] + 4)); i0, j0 = np.maximum(0, ((q[i].min(0) - 16. - [X0, Z0]) / 2).astype(int)); i1, j1 = np.minimum([h.shape[1], h.shape[0]], ((q[i].max(0) + 16. - [X0, Z0]) / 2).astype(int) + 2)
        X, Z = np.meshgrid(X0 + 2. * np.arange(i0, i1), Z0 + 2. * np.arange(j0, j1)); C = np.column_stack([X.ravel(), Z.ravel()]); r, e = cKDTree(q[i]).query(C); e = i[e]
        rr, ee = tree.query(C, k=40, distance_upper_bound=9.); ok = np.isfinite(rr); ee = np.minimum(ee, len(every) - 1); other = ok & ~((owner[ee] == me) & (np.abs(along[ee] - STEP * e[:, None]) < 26)) & (rr < r[:, None] + 4.) & ~shared[ee]
        w = smooth(1., 0., (r - 4.6) / (6.4 + .5 * np.abs(move[e]))) * (e > i[0]) * (e < i[-1]) * smooth(3., 7., np.where(other, rr, 99.).min(1)); h[j0:j1, i0:i1] += (move[e] * w).reshape(X.shape).astype(np.float32)
    if (np.abs(move) > .12).any(): print(f"{R['tracks'][me]['name']:20s} steepest {np.abs(np.gradient(y, STEP))[free > .5].max():.2f} -> {np.abs(np.gradient(ground(*q.T), STEP))[free > .5].max():.2f}")
length = 0.; raised = np.zeros_like(h)
for me, (q, v, bend) in enumerate(ways):
    y = ndi.gaussian_filter1d(ground(*q.T).astype(np.float64), 1., mode='nearest'); right = np.column_stack([-v[:, 1], v[:, 0]])
    for side in (-1., 1.):
        out = right * side; curve = smooth(1 / 75, 1 / 32, -side * bend)                       # positive bends turn right: their outside lies left
        fall = y - np.minimum.reduce([ground(*(q + out * d).T) for d in (8., 10., 12.)])
        need = ndi.gaussian_filter1d(ndi.maximum_filter1d(curve * smooth(1., 3., fall), 9), 2.5, mode='nearest') * smooth(4., 12., border(*q.T))
        if need.max() < .05: continue
        length += STEP * float((need > .5).sum()); near = np.nonzero(need > .02)[0]; lab, m = ndi.label(np.isin(np.arange(len(q)), near))
        for i in ((np.nonzero(lab == k)[0]) for k in range(1, m + 1)):
            i = np.arange(max(0, i[0] - 2), min(len(q), i[-1] + 3)); lo, hi = q[i].min(0) - 11., q[i].max(0) + 11.
            i0, j0 = np.maximum(0, ((lo - [X0, Z0]) / 2).astype(int)); i1, j1 = np.minimum([h.shape[1], h.shape[0]], ((hi - [X0, Z0]) / 2).astype(int) + 2)
            X, Z = np.meshgrid(X0 + 2. * np.arange(i0, i1), Z0 + 2. * np.arange(j0, j1)); C = np.column_stack([X.ravel(), Z.ravel()]); r, e = cKDTree(q[i]).query(C); e = i[e]; off = ((C - q[e]) * out[e]).sum(1)
            k = need[e] * (r < 10.5) * (off > .4) * (e > i[0]) * (e < i[-1]); lean = .075 * np.clip(r, 0, 4.4); bank = 1.05 * smooth(3.7, 5.7, r); top = y[e] + lean + bank - 1.05 * np.maximum(r - 6.7, 0)
            # another road, or another leg of this one, keeps its bed and its way in
            rr, ee = tree.query(C, k=40, distance_upper_bound=9.); ok = np.isfinite(rr); ee = np.minimum(ee, len(every) - 1); other = ok & ~((owner[ee] == me) & (np.abs(along[ee] - STEP * e[:, None]) < 26)); gap = np.where(other, rr, 99.).min(1); k *= smooth(4.5, 8., gap)
            H = h[j0:j1, i0:i1].ravel(); up = np.clip(top - H, 0, 5.) * k; raised[j0:j1, i0:i1] = np.maximum(raised[j0:j1, i0:i1], up.reshape(X.shape))
h += raised; print(f'banked {length / 1000:.1f} km of bends, {int((raised > .1).sum())} cells raised, at most {raised.max():.1f} m')
# ---- nothing left standing inside the bed: where two roads meet, the ground between them runs from one level to the other
bed = np.concatenate([ndi.gaussian_filter1d(ground(*q.T).astype(np.float64), 1., mode='nearest') for q, _, _ in ways]); near = np.zeros(h.shape, bool)
for a in range(-2, 3):
    for c in range(-2, 3): near[np.clip(((every[:, 1] - Z0) / 2).round().astype(int) + a, 0, h.shape[0] - 1), np.clip(((every[:, 0] - X0) / 2).round().astype(int) + c, 0, h.shape[1] - 1)] = True
j, i = np.nonzero(near); C = np.column_stack([X0 + 2. * i, Z0 + 2. * j]); rr, ee = tree.query(C, k=16, distance_upper_bound=4.6, workers=4); ok = np.isfinite(rr); ee = np.minimum(ee, len(every) - 1)
part = np.where(ok, np.maximum(4.7 - np.where(ok, rr, 9.), 0) ** 2, 0.); want = (part * bed[ee]).sum(1) / np.maximum(part.sum(1), 1e-6); gap = want - h[j, i]
w = np.where(ok.any(1), smooth(4.3, 3.3, rr[:, 0]), 0.) * smooth(.35, .7, np.abs(gap)) * smooth(3., 8., border(*C.T)); h[j, i] += (gap * w).astype(np.float32); print(f'bed cleared in {int((np.abs(gap * w) > .3).sum())} cells of {len(j)}, by up to {np.abs(gap * w).max():.1f} m')
F['h'] = h; np.savez(W + '/final.npz', **F)
