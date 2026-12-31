"""Limestone as it stands on Biokovo, in Paklenica and above Omiš, read off photographs: no level stripes, but ribs and gullies that run down the fall
of the slope and join like the fingers of a hand, fat rounded ribs with narrow dark clefts between them, slabs that lie aslant, knobs along the crests.
The gullies are drawn after the slope itself, one size after another, each bending to what the larger ones have left."""
import numpy as np
from numba import njit, prange
from scipy import ndimage as ndi


@njit(cache=True)
def dice(i, j, seed):
    n = (i * 374761393 + j * 668265263 + seed * 1274126177) & 0xffffffff; n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff; a = ((n ^ (n >> 16)) & 0xffff) / 65536.
    n = (n * 1103515245 + 12345) & 0xffffffff; return a, ((n ^ (n >> 15)) & 0xffff) / 65536.


@njit(cache=True, parallel=True, fastmath=True)
def stripes(at, W, gx, gz, lam, seed, step, out):
    """Waves across the slope: in every cell of a loose net one wave front, all of them blended and brought back to full height."""
    c = lam * 1.55; k = 2 * np.pi / lam
    for n in prange(len(at)):
        j, i = at[n] // W, at[n] % W; x, z = i * step, j * step; l = np.sqrt(gx[n] * gx[n] + gz[n] * gz[n]) + 1e-6; sx, sz = -gz[n] / l, gx[n] / l; ci, cj = int(np.floor(x / c)), int(np.floor(z / c)); C = S = 0.
        for b in range(-1, 3):
            for a in range(-1, 3):
                u, v = dice(ci + a - 1 + 1, cj + b - 1 + 1, seed); dx, dz = x - (ci + a + u - .5) * c, z - (cj + b + v - .5) * c; d = (dx * dx + dz * dz) / (c * c)
                if d > 2.2: continue
                w = np.exp(-d * 2.6) * (1 - d / 2.2); p = (dx * sx + dz * sz) * k + 6.28318 * (u + v); C += w * np.cos(p); S += w * np.sin(p)
        m = np.sqrt(C * C + S * S); out[n] = C / (m + .12)


@njit(cache=True, parallel=True, fastmath=True)
def knobs(at, W, size, seed, step, out):
    """Cells of stone: high in the middle, a cleft where two meet."""
    for n in prange(len(at)):
        j, i = at[n] // W, at[n] % W; x, z = i * step / size, j * step / size; ci, cj = int(np.floor(x)), int(np.floor(z)); f1 = f2 = 9.
        for b in range(-1, 2):
            for a in range(-1, 2):
                u, v = dice(ci + a, cj + b, seed); dx, dz = ci + a + .1 + .8 * u - x, cj + b + .1 + .8 * v - z; d = dx * dx + dz * dz
                if d < f1: f1, f2 = d, f1
                elif d < f2: f2 = d
        out[n] = min(1., (np.sqrt(f2) - np.sqrt(f1)) * 1.6)


def carve(h, weight, fbm, X0, Z0, step=2.):
    """h with the weather of a hundred thousand years on it, where weight says so."""
    H, W = h.shape; ease = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1)); at = np.flatnonzero(weight.ravel() > .01); w = weight.ravel()[at]; r = h.copy()
    x, z = (X0 + (at % W) * step)[None], (Z0 + (at // W) * step)[None]; f = lambda *a: fbm(x, z, *a).ravel()
    gz, gx = np.gradient(ndi.gaussian_filter(h, 9.), step); base = np.hypot(gx, gz).ravel()[at]; deep = np.clip(base / 1.15, .75, 3.2); del gx, gz; out = np.zeros(len(at)); total = np.zeros(len(at), np.float32)
    region = .72 + .5 * f(700., 2, 401)                                                    # some faces are deeply cut, others hold together
    for lam, blur, amp, seed in ((150., 14., 15., 1), (74., 7.5, 8.2, 2), (36., 4., 4.0, 3), (18., 2.2, 1.9, 4)):
        gz, gx = np.gradient(ndi.gaussian_filter(r, blur), step); a, b = gx.ravel()[at], gz.ravel()[at]; s = np.hypot(a, b); w_ = .26 + .52 * s; a, b = a + w_ * f(lam * 2.2, 2, 410 + seed), b + w_ * f(lam * 2.2, 2, 420 + seed); del gx, gz      # the steeper the face, the more its gullies wander
        share = .30 + .95 * ease(-.28, .22, f(lam * 3.4, 2, 440 + seed))                      # and here and there a face stays whole
        stripes(at, W, a, b, lam, seed, step, out)
        v = np.clip(out * .5 + .5 + .16 * f(lam * .8, 2, 430 + seed), 0, 1); rib = 1 - (1 - v) ** 2.3; total = (amp * share * (rib - .62) * ease(.38, .95, s) * region * (deep if lam > 100 else deep ** (.75 if lam > 50 else .12)) * w).astype(np.float32); r.ravel()[at] += total
    knobs(at, W, 27., 7, step, out); k1 = out.copy(); knobs(at, W, 11., 8, step, out); steep = ease(.75, 1.35, base); r.ravel()[at] += ((k1 - .45) * 3.6 + (out - .45) * 1.5).astype(np.float32) * steep * deep * w * (.5 + .5 * ease(-.3, .2, f(260., 2, 402)))
    # slabs: the beds lie aslant, another way in every massif; on their upper sides grass and pines find a hold
    p, q = 1.5 * f(1500., 2, 403), 1.5 * f(1500., 2, 404); y = r.ravel()[at]; bed = 30. + 12. * f(800., 2, 405); t = (y + p * (x[0] - X0) * .0 + p * 260. * f(520., 2, 406) + q * 60. * f(150., 2, 407)) / bed + .5 * f(90., 3, 408); t -= np.floor(t); ledge = (ease(0., .7, t) - t) * bed * .34 * ease(.7, 1.2, base) * ease(-.15, .25, f(330., 2, 409)); r.ravel()[at] += (ledge * w).astype(np.float32)
    # the crests break up into teeth
    top = ndi.gaussian_filter(h, 12.); crest = ease(2., 14., (h - top).ravel()[at]) * ease(.45, .9, base); r.ravel()[at] += (crest * w * (9. * np.abs(f(46., 3, 415)) + 4. * np.abs(f(17., 2, 416)) - 3.)).astype(np.float32)
    return r
