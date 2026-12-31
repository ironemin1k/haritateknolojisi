"""Cut and fill beside the tracks: slopes that lean away from the bed instead of one cell high walls, which the grid turns into saw teeth.
   py -3.12 tools/alpi/banks.py WORK     after berms.py"""
import sys, json, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from relief_common import *
W = sys.argv[1]; F = dict(np.load(W + '/final.npz')); h = F['h'].astype(np.float32); R = json.load(open(W + '/routes.json')); REACH, STEP = 26., 2.
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
ways = []
for t in R['tracks'] + R['links']:
    q = np.array(t['points'], np.float64)[:, [0, 2]]; d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]; s = np.arange(0, d[-1], STEP); q = np.column_stack([np.interp(s, d, q[:, 0]), np.interp(s, d, q[:, 1])])
    ways.append(np.column_stack([q, ndi.gaussian_filter1d(ndi.map_coordinates(h, [(q[:, 1] - Z0) / 2, (q[:, 0] - X0) / 2], order=1, mode='nearest').astype(float), 1.5, mode='nearest')]))
P = np.concatenate(ways); tree = cKDTree(P[:, :2])
near = np.zeros(h.shape, bool); near[np.clip(np.round((P[:, 1] - Z0) / 2).astype(int), 0, h.shape[0] - 1), np.clip(np.round((P[:, 0] - X0) / 2).astype(int), 0, h.shape[1] - 1)] = True
j, i = np.nonzero(ndi.distance_transform_edt(~near) * 2 < REACH - 2); x, z = X0 + 2. * i, Z0 + 2. * j; out = np.maximum(np.maximum(RECT[0] - x, x - RECT[1]), RECT[2] - z); ok = out > 3; j, i, x, z, out = j[ok], i[ok], x[ok], z[ok], out[ok]
rough = 1 + .34 * (ndi.zoom(np.random.default_rng(77).standard_normal((h.shape[0] // 8 + 2, h.shape[1] // 8 + 2)), 1, order=1)); rough = ndi.gaussian_filter(rough, .8); rough = 1 + (rough - rough.mean()) * 1.6          # the banks are not cut to a template
new = h[j, i].copy(); first = np.zeros(len(j), np.float32)
for a in range(0, len(j), 200000):
    c = slice(a, a + 200000); d, e = tree.query(np.column_stack([x[c], z[c]]), k=72, distance_upper_bound=REACH, workers=6); ok = np.isfinite(d); y = P[np.minimum(e, len(P) - 1), 2]; f = np.maximum(np.where(ok, d, 0) - 4.6, 0)
    n = np.clip(ndi.map_coordinates(rough, [(z[c] - Z0) / 16, (x[c] - X0) / 16], order=1, mode='nearest'), .55, 1.6)[:, None]
    top = np.where(ok, y + .45 + n * (1.15 * f + .10 * f * f), 1e9).min(1); low = np.where(ok, y - .35 - n * (.95 * f + .13 * f * f), -1e9).max(1); mid = (top + low) / 2; bad = low > top; top, low = np.where(bad, mid, top), np.where(bad, mid, low)
    H = h[j[c], i[c]]; w = smooth(4.4, 5.6, d[:, 0]) * smooth(REACH - 2, REACH - 8, d[:, 0]) * smooth(3, 9, out[c]); new[c] = H + (np.clip(H, low, top) - H) * w; first[c] = d[:, 0]
move = new - h[j, i]; h[j, i] = new
# Walls that rise or fall within one cell follow the grid in steps. Spread them over a few; the bed, its shoulder and the banks of the bends are never lowered.
level = np.zeros(h.shape, np.float32); level[j, i] = P[tree.query(np.column_stack([x, z]), workers=6)[1], 2]; past = np.zeros(h.shape, np.float32); past[j, i] = smooth(6.6, 10., first); band = np.zeros(h.shape, np.float32); band[j, i] = smooth(4.4, 7., first) * smooth(REACH - 2, REACH - 9, first) * smooth(3, 9, out)
for turn in range(4):
    soft = ndi.gaussian_filter(h, 1.15); jag = ndi.gaussian_filter(ndi.maximum_filter(np.abs(h - ndi.gaussian_filter(h, 1.)), 3), 1.); step = (soft - h) * band * smooth(.25, .7, jag); h += np.where(step < 0, step * np.maximum(past, smooth(1.1, 2.6, h - level)), step)
print(f'banks laid back: {int((move < -.3).sum())} cells cut by up to {-move.min():.1f} m, {int((move > .3).sum())} filled by up to {move.max():.1f} m'); F['h'] = h; np.savez(W + '/final.npz', **F)
