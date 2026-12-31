"""Mud and rolling ground. Water gathers where the land is level and a little lower than what lies round it, and on the
dirt roads where wheels have dug: there the earth sinks into a basin with a level rim, soft at its edge and under water in
the middle. The picture (shaders/relief.wgsl) and the tyres (src/contact.cpp) read the same map of it."""
import json, os, numpy as np
from numba import njit, prange
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
DEEP, POOL = .46, .56                                                                  # metres in the middle, and how muddy it has to be for water to stand


def depth(m): t = np.clip((m - .30) / .70, 0, 1); return DEEP * t * t * (3 - 2 * t)


def roll(h, away, race, wet, town, fbm, X0, Z0, smooth):
    """Meadows and karst are never a plane: waves of ten to thirty metres that a car rides over, none beside a road."""
    H, W = h.shape; s = np.hypot(*np.gradient(ndi.gaussian_filter(h, 3.), 2.)); m = (smooth(.95, .45, s) * smooth(5., 18., away) * smooth(20., 60., race) * smooth(1.6, 5., h) * smooth(4., 24., ndi.distance_transform_edt(~wet) * 2) * (1 - .85 * town)).astype(np.float32); del s
    out = h.copy()
    for a in range(0, H, 1024):
        q = np.s_[a:a + 1024]; z, x = np.mgrid[a:min(H, a + 1024), 0:W].astype(np.float32); x, z = X0 + 2. * x, Z0 + 2. * z; calm = .55 + .75 * fbm(x, z, 420., 2, 951); out[q] += (m[q] * calm * (.52 * fbm(x, z, 31., 2, 952) + .17 * fbm(x, z, 11., 2, 953))).astype(np.float32)
    return out


@njit(cache=True, parallel=True, fastmath=True)
def _press(h, mire, P, X0, Z0, pool, deep):
    H, W = h.shape
    for n in range(len(P)):
        x, z, a, b, yaw, level, seed, tilt, most = P[n]; R = max(a, b) * 1.9; c, s = np.cos(yaw), np.sin(yaw); i0, i1, j0, j1 = max(0, int((x - R - X0) / 2)), min(W, int((x + R - X0) / 2) + 2), max(0, int((z - R - Z0) / 2)), min(H, int((z + R - Z0) / 2) + 2)
        for j in prange(j0, j1):
            for i in range(i0, i1):
                dx, dz = X0 + 2. * i - x, Z0 + 2. * j - z; u, v = (c * dx + s * dz) / a, (c * dz - s * dx) / b; t = np.arctan2(v, u); r = np.sqrt(u * u + v * v) / (1. + .16 * np.sin(2 * t + seed) + .11 * np.sin(3 * t + seed * 2.3) + .07 * np.sin(5 * t + seed * 4.1))
                if r > 1.75: continue
                e = min(1., max(0., (1.65 - r) / .55)); e = e * e * (3 - 2 * e); m = min(1., max(0., (1.42 - r) / 1.12)); m = most * m * m * (3 - 2 * m); q = min(1., max(0., (m - .3) / .7)); d = deep * q * q * (3 - 2 * q); h[j, i] = h[j, i] * (1 - e) + (level + tilt * (c * dx + s * dz) + .05 * np.exp(-((r - 1.25) / .16) ** 2) - d) * e
                if m > mire[j, i]: mire[j, i] = m


def dig(h, away, race, wet, town, Q, R, KIND, fbm, X0, Z0, smooth, out):
    rng = np.random.default_rng(77); H, W = h.shape; g = h[::2, ::2]; low = ndi.gaussian_filter(g, 12.) - ndi.gaussian_filter(g, 2.); s = np.hypot(*np.gradient(ndi.gaussian_filter(g, 2.), 4.)); worst = ndi.maximum_filter(s, 9); pits = []
    # beside the roads and out in the country, where a hollow is
    n = 60; j, i = np.mgrid[0:g.shape[0] // n, 0:g.shape[1] // n]; jj = (j * n + rng.integers(0, n, j.shape)).ravel(); ii = (i * n + rng.integers(0, n, i.shape)).ravel()
    for k in range(5):
        jj = np.r_[jj, np.clip(jj[:j.size] + rng.integers(-n, n, j.size), 0, g.shape[0] - 1)]; ii = np.r_[ii, np.clip(ii[:j.size] + rng.integers(-n, n, j.size), 0, g.shape[1] - 1)]
    x, z = X0 + 4. * ii, Z0 + 4. * jj; dry = fbm(x[None].astype(np.float32), z[None].astype(np.float32), 1500., 3, 955)[0]; far = away[jj * 2, ii * 2]; score = low[jj, ii] * .5 + dry * 1.1 + rng.random(len(x)) * .7 + .55 * np.exp(-((far - 26.) / 22.) ** 2)
    ok = (jj > 40) & (jj < g.shape[0] - 40) & (ii > 40) & (ii < g.shape[1] - 40) & (worst[jj, ii] < .105) & (g[jj, ii] > 3.) & (g[jj, ii] < 1500) & (far > 17.) & (race[jj * 2, ii * 2] > 40.) & ~ndi.binary_dilation(wet[::2, ::2], iterations=8)[jj, ii] & (town[jj * 2, ii * 2] < .05) & (score > .55); at = np.flatnonzero(ok); at = at[np.argsort(-score[at])]; held = []
    for q in at:
        r = min(rng.uniform(5., 15.) * (1.25 if score[q] > 1.2 else 1.), (far[q] - 5.) / 1.7)
        if r < 4.5 or any((x[q] - a) ** 2 + (z[q] - b) ** 2 < (r + c + 55.) ** 2 for a, b, c in held): continue
        held.append((x[q], z[q], r)); f = rng.uniform(.55, 1.); jc, ic = jj[q] * 2, ii[q] * 2; k = max(2, int(r / 2)); pits.append((x[q], z[q], r, r * f, rng.uniform(0, 3.14), float(np.percentile(h[jc - k:jc + k + 1, ic - k:ic + k + 1], 35)), rng.uniform(0, 6.28), 0., 1.))
        if len(held) >= 1300: break
    wild_ = len(pits)
    # across the dirt roads themselves
    for n, r in enumerate(R):
        if KIND[r['kind']] != 5 or r.get('old'): continue
        q = Q[(Q[:, 8] == n) & (Q[:, 10] == 0)]
        if len(q) < 60: continue
        s_ = rng.uniform(60, 160)
        while s_ < len(q) * 2 - 60:
            k = int(s_ / 2); p = q[min(k, len(q) - 1)]
            flat = max(abs(q[max(0, k - 5):k + 6, 7]).max(), abs(q[max(0, k - 5):k + 6, 1] - p[1]).max() / 10.)
            if flat < .040 and p[1] > 2.5: pits.append((p[0], p[2], rng.uniform(5., 9.), p[5] * rng.uniform(.75, 1.05), float(np.arctan2(p[4], p[3])), float(p[1]) + .02, rng.uniform(0, 6.28), float(p[7]), .72)); s_ += rng.uniform(80, 260)  # a road is mended now and then: no deeper than a wheel takes at speed
            else: s_ += 14
    P = np.array(pits); mire = np.zeros_like(h); _press(h, mire, P, X0, Z0, POOL, DEEP)
    np.save(out + '/mire.npy', mire[::2, ::2].astype(np.float32)); json.dump(np.round(P[:, :7], 2).tolist(), open(out + '/pits.json', 'w')); return h, wild_, len(pits) - wild_
