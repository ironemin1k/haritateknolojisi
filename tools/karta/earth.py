"""Earthworks: the land bends to the roads, cuts and banks at slopes that hold, room under bridges, cover over tunnels.
   py -3.12 tools/karta/earth.py WORK        land2.npy + roads -> ground.npz"""
import sys, os, json, time, numpy as np
from numba import njit
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import *
W = sys.argv[1]; t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
h = np.load(W + '/land2.npy').astype(np.float32); lid = np.load(W + '/lid2.npy'); Z = np.load(W + '/roads.npz'); R = json.load(open(W + '/roads.json', encoding='utf-8')); lakes = json.load(open(W + '/lakes.json', encoding='utf-8'))
# Zlatni rat: a tongue of white pebble that runs out into the channel and bends at its tip, falling away evenly into deep water
hx_, hz_ = -6148., 5930.; X, Zz = grid(2.); q = np.s_[int((hz_ - 400 - Z0) / 2):int((hz_ + 620 - Z0) / 2), int((hx_ - 460 - X0) / 2):int((hx_ + 460 - X0) / 2)]; u = (Zz[q] - hz_ + 60) / 330.; on_ = (np.abs(X[q] - hx_ - 40 * np.clip(u, 0, 1) ** 2.4) < 122 * np.clip(1 - u, 0, 1) ** 1.25) & (u < 1) & (u > -.35)
e = ndi.gaussian_filter(np.where(on_, ndi.distance_transform_edt(on_), -ndi.distance_transform_edt(~on_)) * 2., 1.2); bar = np.where(e > 0, .1 + np.minimum(2.3, .085 * e), .1 + .13 * e - .0006 * np.minimum(e, 0) ** 2); land_ = smooth(-.10, -.32, u); h[q] = np.where(e > 0, bar * (1 - land_) + np.maximum(h[q], bar) * land_, np.maximum(h[q], bar)); del X, Zz
rows = []                                                                            # x y z hx hz half bank grade | road, sample, span: 0 ground 1 bridge 2 tunnel
for n, r in enumerate(R):
    p, hw, bank = Z[r['name'] + '/p'], Z[r['name'] + '/hw'], Z[r['name'] + '/bank']; v = np.gradient(p, axis=0); L = np.maximum(np.hypot(v[:, 0], v[:, 2]), 1e-6); f = np.zeros(len(p))
    for a, b, c in r['spans']: f[b:c + 1] = 1 if a == 'bridge' else 2
    rows.append(np.c_[p, v[:, 0] / L, v[:, 2] / L, hw, bank, v[:, 1] / L, np.full(len(p), n), np.arange(len(p)), f])
Q = np.concatenate(rows); floor_ = Q[:, 10] == 0                                       # the land carries the road for two steps into a tunnel
for n, r in enumerate(R):
    first = np.flatnonzero(Q[:, 8] == n)[0]
    for a, b, c in r['spans']:
        if a == 'tunnel' and c - b > 12: floor_[first + b:first + b + 3] = True; floor_[first + c - 2:first + c + 1] = True
on = Q[floor_]; say('samples', len(Q))

# ---- the wide bend: hills lean towards the road over a distance that grows with the difference
g8 = ndi.gaussian_filter(h, 3.)[::4, ::4]; at = lambda a, x, z, s: ndi.map_coordinates(a, [(z - Z0) / s, (x - X0) / s], order=1, mode='nearest')
pts = on[::4]; delta = pts[:, 1] - at(g8, pts[:, 0], pts[:, 2], 8.); tree = cKDTree(pts[:, [0, 2]]); x8, z8 = grid(8.); far = ndi.zoom(np.zeros((2, 2)), 1)
flat = np.column_stack([x8.ravel(), z8.ravel()]); dist, idx = tree.query(flat, k=10, distance_upper_bound=420., workers=6); ok = np.isfinite(dist[:, 0]); d, i = dist[ok], np.minimum(idx[ok], len(pts) - 1); w = np.where(np.isfinite(d), 1. / (np.minimum(d, 1e4) ** 2 + 30.), 0.)
D = (w * delta[i]).sum(1) / w.sum(1); reach = 36. + 2.6 * np.abs(D); full = np.zeros(flat.shape[0], np.float32); full[ok] = D * (1 - smooth(.12, 1., d[:, 0] / reach)); full = ndi.gaussian_filter(full.reshape(x8.shape), 1.2)
wet = (h <= 0) | (lid > 0); lift = ndi.zoom(full, 4, order=1)[:h.shape[0], :h.shape[1]]; away = np.minimum(ndi.distance_transform_edt(~wet) * 2, 60.) / 60.; new = np.where(wet, h, np.maximum(h + lift * smooth(0, 1, away), np.minimum(h, .6))); say('bent', 'most', float(np.abs(lift).max()))
# limestone as the photographs show it: stijene.py. Not beside the race roads, nor in the lakes.
from fluvial import fbm
import stijene
def crags(new, near=None, was=None):
    s = np.hypot(*np.gradient(ndi.gaussian_filter(new, 5.), 2.)); race = np.ones(new.shape, bool); o = np.array([bool(r.get('old')) for r in R])[Q[:, 8].astype(int)]; race[np.clip(((Q[o, 2] - Z0) / 2).astype(int), 0, new.shape[0] - 1), np.clip(((Q[o, 0] - X0) / 2).astype(int), 0, new.shape[1] - 1)] = False
    m = (smooth(.40, .80, s) * smooth(30., 110., ndi.distance_transform_edt(race) * 2) * smooth(3., 14., new) * smooth(6., 36., ndi.distance_transform_edt(lid == 0) * 2)).astype(np.float32); del s, race
    if near is not None: m *= (smooth(3.5, 17., ndi.distance_transform_edt(near > 1e2) * 2) * smooth(1., 8., np.abs(new - was))).astype(np.float32)
    r = stijene.carve(new.astype(np.float32), m, fbm, X0, Z0); return np.maximum(r, np.minimum(new, 2.)).astype(np.float32)
new = crags(new); say('crags')


@njit(cache=True)
def works(h, S, steep, low, high, dlow, dhigh, near, plane, x0, z0, reach, rim):
    H, W = h.shape; n = int(reach / 2)
    for q in range(S.shape[0]):
        x, y, z, hx, hz, half, bank, grade = S[q, 0], S[q, 1], S[q, 2], S[q, 3], S[q, 4], S[q, 5], S[q, 6], S[q, 7]; edge = half + (rim[int(S[q, 8])] if half > 3. else rim[int(S[q, 8])] - .5)
        ci, cj = int((x - x0) / 2), int((z - z0) / 2)
        for j in range(max(0, cj - n), min(H, cj + n + 2)):
            for i in range(max(0, ci - n), min(W, ci + n + 2)):
                dx, dz = x0 + 2. * i - x, z0 + 2. * j - z; d2 = dx * dx + dz * dz
                if d2 > reach * reach: continue
                along = dx * hx + dz * hz; u = -dx * hz + dz * hx; d = np.sqrt(d2)
                if abs(along) < 1.6 and abs(u) <= edge:
                    v = abs(u) - half                                                   # prefer the widest road where two meet
                    if v < near[j, i]: near[j, i] = v; plane[j, i] = y + grade * along - min(half, max(-half, u)) * bank - .015 * max(0., abs(u) - half)
                    continue
                e = max(0., d - edge); t = steep[q]; r_ = e * e / (e + 1.7); w_ = max(0., e - 1.25); w_ = w_ * w_ / (w_ + 1.); a = y - .10 - (max(.62, 1.22 * t + .12) * r_ + .006 * e * e); b = y + .05 + (min(.95, 1.45 * t + .25) * r_ + min(3.1, max(0., 1.45 * t - .70)) * w_ * 1.2 + .02 * e * e)      # a ledge a stride wide first, then the wall: no triangle under the wheels may reach up it
                if a > low[j, i]: low[j, i] = a; dlow[j, i] = e
                if b < high[j, i]: high[j, i] = b; dhigh[j, i] = e


low = np.full(h.shape, -1e4, np.float32); high = np.full(h.shape, 1e4, np.float32); near = np.full(h.shape, 1e3, np.float32); plane = np.zeros(h.shape, np.float32)
hill = np.hypot(*np.gradient(ndi.gaussian_filter(h, 9.)[::4, ::4], 8.)); steep = at(hill, on[:, 0], on[:, 2], 8.).astype(np.float64)
dlow = np.zeros(h.shape, np.float32); dhigh = np.zeros(h.shape, np.float32); works(new, on.astype(np.float64), steep, low, high, dlow, dhigh, near, plane, X0, Z0, 64., np.array([1.7 if r.get('old') else 2.7 for r in R])); say('works')      # a cell and its diagonal beyond the paint, except beside the race roads, which keep the shoulders they were driven on
t_ = smooth(0., 1., (dhigh + .02) / (dlow + dhigh + .04)); mid = high * (1 - t_) + low * t_                 # between two roads at different heights the ground belongs to the nearer one
low, high = np.where(low > high, mid, low), np.where(low > high, mid, high); shaped = np.clip(new, low, high); shaped = np.where(near < 1e2, plane, shaped)
# soften the edge of the earthworks, never the road itself
soft = ndi.gaussian_filter(shaped, 1.1); band = (near > 1e2) & (np.abs(shaped - new) > .3); calm = np.where(band, .5 * smooth(2., 7., ndi.distance_transform_edt(near > 1e2) * 2), 0.); shaped = (shaped * (1 - calm) + soft * calm).astype(np.float32)
# in a town the ground between the houses was levelled by a thousand years of building
from places import TOWNS, spots
S_ = spots(); X, Zz = grid(2.); town = np.zeros(h.shape, np.float32)
for k, v in TOWNS.items():
    x, z = S_[k]; r = v[5] * 1.15; q = np.s_[max(0, int((z - r - Z0) / 2)):int((z + r - Z0) / 2), max(0, int((x - r - X0) / 2)):int((x + r - X0) / 2)]; town[q] = np.maximum(town[q], smooth(1., .75, np.hypot(X[q] - x, Zz[q] - z) / r))
free_ = near > 1e2; level = ndi.gaussian_filter(shaped, 3.); far_ = np.minimum(ndi.distance_transform_edt(free_) * 2, 12.); shaped = np.where(shaped > .8, shaped * (1 - town * smooth(1., 9., far_) * .9) + np.maximum(level, .8) * town * smooth(1., 9., far_) * .9, shaped).astype(np.float32); del X, Zz; say('towns')
# raw rock again where the hill was cut or filled
X, Zz = grid(2.); touched = (1 - town) * smooth(.8, 4., np.abs(shaped - h)) * smooth(1.5, 9., np.where(near < 1e2, 0, ndi.distance_transform_edt(near > 1e2) * 2)) * smooth(.35, .8, np.hypot(*np.gradient(ndi.gaussian_filter(shaped, 2), 2.)))
shaped = np.where(touched > .01, shaped + touched * (2.6 * fbm(X, Zz, 34., 4, 91, .55, True) + 1.6 * fbm(X, Zz, 90., 3, 95) - .5), shaped).astype(np.float32); del X, Zz, touched; say('rock')
shaped = crags(shaped, near, new); say('cuts')      # where the road's slope took the hill away, the new face weathers like the old one
span = Q[Q[:, 10] > 0]


@njit(cache=True)
def clear(h, S, near, x0, z0):
    H, W = h.shape
    for q in range(S.shape[0]):
        x, y, z, hx, hz, half, kind = S[q, 0], S[q, 1], S[q, 2], S[q, 3], S[q, 4], S[q, 5], S[q, 10]; n = int(half / 2) + 5; ci, cj = int((x - x0) / 2), int((z - z0) / 2)
        for j in range(max(0, cj - n), min(H, cj + n + 2)):
            for i in range(max(0, ci - n), min(W, ci + n + 2)):
                if near[j, i] < 1e2: continue
                dx, dz = x0 + 2. * i - x, z0 + 2. * j - z; along = dx * hx + dz * hz; u = abs(-dx * hz + dz * hx)
                if abs(along) > 1.6 or u > half + (3. if kind == 1 else 4.): continue
                if kind == 1: h[j, i] = min(h[j, i], y - 1.9 + .7 * max(0., u - half - .6))
                else: h[j, i] = max(h[j, i], y + 9. - .8 * max(0., u - half - 1.))


# the cover over a tunnel starts a few metres behind its mouth
inner = np.ones(len(span), bool); 
for n, r in enumerate(R):
    for a, b, c in r['spans']:
        if a == 'tunnel': m = (span[:, 8] == n) & ((span[:, 9] < b + 4) | (span[:, 9] > c - 4)) & (span[:, 9] >= b) & (span[:, 9] <= c); inner[m] = False
clear(shaped, span[inner].astype(np.float64), near, X0, Z0); say('spans')
np.savez(W + '/spans.npz', shaped=shaped, near=near, low=low, wet=wet, h=h, lid=lid, Q=Q); say('earthworks')      # livada.py goes on from here
