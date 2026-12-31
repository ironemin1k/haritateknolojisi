"""Dirt tracks that lead from the roads of the driving valley up to the mountain tracks.
   py -3.12 tools/alpi/links.py WORK     after dress.py and routes.py; adds "links" to routes.json"""
import sys, json, heapq, numpy as np
from numba import njit
from scipy import ndimage as ndi
from relief_common import *
W = sys.argv[1]; S = W + '/survey/'; Q = json.load(open(S + 'solids.json')); w, h = Q['w'], Q['h']; x0, z0 = Q['x0'], Q['z0']
g = np.fromfile(S + 'ground.f32', np.float32).reshape(h, w).astype(np.float64); clear = np.fromfile(S + 'clear.f32', np.float32).reshape(h, w)
use = np.fromfile(S + 'use.u8', np.uint8).reshape(h, w, 2); lot, flag = use[..., 0], use[..., 1]
X, Z = np.meshgrid(x0 + 4. * np.arange(w), z0 + 4. * np.arange(h)); block = np.zeros((h, w), bool); tree = np.zeros((h, w), bool)
for x, z, hx, hz, c, s, kind in Q['solids']:
    if kind in ('gravel', 'marker'): continue
    wood = kind in ('tree', 'garden', 'rock'); r = max(hx, hz) + 8; i0, i1 = int((x - r - x0) / 4), int((x + r - x0) / 4) + 2; j0, j1 = int((z - r - z0) / 4), int((z + r - z0) / 4) + 2
    if i0 < 0 or j0 < 0 or i1 > w or j1 > h: continue
    q = (slice(j0, j1), slice(i0, i1)); dx, dz = X[q] - x, Z[q] - z
    if wood: tree[q] |= np.hypot(dx, dz) < max(hx, hz) + 5.6
    else: block[q] |= (abs(c * dx - s * dz) < hx + 4) & (abs(s * dx + c * dz) < hz + 4)
farm = (lot > 0) & (lot < 9) & (lot != 5); town = ((flag & 2) > 0) | ((flag & 32) > 0)
avoid = block | tree | town | (g < 4) | (lot == 7) | (lot == 8) | (clear < -.5)
gz, gx = np.gradient(ndi.gaussian_filter(g, .8), 4.); slope = np.hypot(gx, gz); gz, gx = np.gradient(g, 4.); rough = ndi.maximum_filter(np.hypot(gx, gz), 3); avoid |= rough > .95; price = 14 * np.maximum(0, rough - .32) + 1.6 * slope ** 2 + 3. * farm + 1.5 * ndi.gaussian_filter(tree.astype(float), 1.5)

@njit(cache=True)
def travel(g, avoid, price, start, goals, limit, dx, dz):
    """Eight metre steps that turn by an eighth at most, so no bend is tighter than a car can hold."""
    rows, cols = g.shape; n = rows * cols * 8; cost = np.full(n, np.float32(1e18), np.float32); via = np.full(n, -1, np.int32); mx = (2, 2, 0, -2, -2, -2, 0, 2); mz = (0, 2, 2, 2, 0, -2, -2, -2); heap = [(0., start * 8)]; heap.pop()
    for a in range(8):          # leave the way the track arrives
        if mx[a] * dx + mz[a] * dz > .7 * np.sqrt(float(mx[a] ** 2 + mz[a] ** 2)): cost[start * 8 + a] = 0.; heapq.heappush(heap, (0., start * 8 + a))
    while heap:
        c, k = heapq.heappop(heap)
        if c > cost[k] + 1e-3 * (1. + c * 1e-3): continue
        p, h = k // 8, k % 8
        if goals[p]: return k, via
        j, i = p // cols, p % cols
        for t in (0, 1, -1):
            b = (h + t) % 8; x, z = i + mx[b], j + mz[b]
            if x < 2 or z < 2 or x >= cols - 2 or z >= rows - 2 or avoid[z, x] or avoid[(j + z) // 2, (i + x) // 2]: continue
            L = 8. * (1.41421 if b & 1 else 1.); grade = abs(g[z, x] - g[j, i]) / L
            if grade > limit * 1.6: continue
            e = c + L * (1. + 2.2 * (grade / limit) ** 2 + (12. * (grade / limit - 1.) if grade > limit else 0.) + price[z, x]) + (0. if t == 0 else 2.); q = (z * cols + x) * 8 + b
            if e < cost[q] - 1e-3: cost[q] = e; via[q] = k; heapq.heappush(heap, (e, q))
    return -1, via

R = json.load(open(W + '/routes.json')); links = []
goals = ((clear > .2) & (clear < 3.2) & ~farm & ~avoid & (slope < .35)).ravel()
for t in R['tracks']:
    for end in (0, -1):
        q = np.array(t['points'][::1 if end == 0 else -1]); inside = (q[:, 0] > RECT[0]) & (q[:, 0] < RECT[1]) & (q[:, 2] > RECT[2]); first = max(0, int(np.argmax(~inside)) - 2)          # the valley part is drawn here
        if first: t['points'] = t['points'][first:] if end == 0 else t['points'][:-first]; q = q[first:]
        p = q[0]; x, z = p[0], p[2]; m = q[min(5, len(q) - 1)]; ux, uz = x - m[0], z - m[2]; L = np.hypot(ux, uz) + 1e-6; ux /= L; uz /= L
        if not (RECT[0] - 6 < x < RECT[1] + 6 and z > RECT[2] - 6): continue
        i, j = int(round((x - x0) / 4)), int(round((z - z0) / 4)); near = [(abs(a) + abs(b), j + b, i + a) for a in range(-8, 9) for b in range(-8, 9) if 1 < j + b < h - 2 and 1 < i + a < w - 2 and not avoid[j + b, i + a] and RECT[0] < x0 + 4 * (i + a) < RECT[1] and z0 + 4 * (j + b) > RECT[2]]
        if not near: print(t['name'], 'blocked at', x, z); continue
        _, j, i = min(near); k, via = travel(g, avoid, price, j * w + i, goals, .2, ux, uz)
        if k < 0: k, via = travel(g, avoid, price, j * w + i, goals, .34, ux, uz)
        if k < 0: print(t['name'], 'no way from', x, z); continue
        path = []
        while k >= 0: path.append((x0 + 4. * (k // 8 % w), z0 + 4. * (k // 8 // w))); k = via[k]
        path = np.array(path + [(x, z)]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]; s = np.arange(0, d[-1], 4.); path = np.c_[np.interp(s, d, path[:, 0]), np.interp(s, d, path[:, 1])]
        soft = np.c_[ndi.gaussian_filter1d(path[:, 0], 1.8, mode='nearest'), ndi.gaussian_filter1d(path[:, 1], 1.8, mode='nearest')]; y = ndi.map_coordinates(g, [(soft[:, 1] - z0) / 4, (soft[:, 0] - x0) / 4], order=1)
        links.append(dict(name=t['name'], points=np.c_[soft[:, 0], y, soft[:, 1]].round(2).tolist())); print(t['name'], 'from', soft[0].round(), 'to', soft[-1].round(), f'{d[-1]:.0f} m, steepest {abs(np.diff(y) / 4).max():.2f}')
R['links'] = links; json.dump(R, open(W + '/routes.json', 'w'))
from PIL import Image, ImageDraw
im = np.dstack([avoid * 160 + 40, np.clip(g / 2, 0, 200) + 30, (clear < 0) * 215 + 40]).astype(np.uint8); im = Image.fromarray(im); D = ImageDraw.Draw(im)
for l in links: D.line([((p[0] - x0) / 4, (p[2] - z0) / 4) for p in l['points']], fill=(255, 230, 60), width=2)
im.save(W + '/links.png')
