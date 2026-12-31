"""Block compression for the mountain textures: BC4, BC5 and BC7 (mode 6)."""
import numpy as np
from numba import njit, prange

W4 = np.array([0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64], np.float32) / 64


@njit(cache=True)
def _put(out, pos, value, bits):
    for b in range(bits):
        if (value >> b) & 1: out[(pos + b) >> 3] |= np.uint8(1 << ((pos + b) & 7))
    return pos + bits


@njit(cache=True)
def _fit(P, a, b, idx):
    """Nearest palette entries. Returns squared error."""
    d = np.empty(4, np.float32)
    l = 0.
    for c in range(4):
        d[c] = b[c] - a[c]
        l += d[c] * d[c]
    err = 0.
    for i in range(16):
        t = 0.
        if l > 1e-9:
            for c in range(4): t += (P[i, c] - a[c]) * d[c]
            t /= l
        best, k = 1e30, 0
        g = int(min(15., max(0., t * 15.)))
        for q in range(max(0, g - 1), min(16, g + 3)):
            e = 0.
            for c in range(4):
                v = a[c] + d[c] * W4[q] - P[i, c]
                e += v * v
            if e < best: best, k = e, q
        idx[i] = k
        err += best
    return err


@njit(cache=True)
def _snap(v, out, q):
    """Seven bits per channel with one shared low bit."""
    best, pb = 1e30, 0
    for p in range(2):
        e = 0.
        for c in range(4):
            n = min(127, max(0, int(np.floor((v[c] - p) * .5 + .5))))
            r = n * 2 + p - v[c]
            e += r * r
        if e < best: best, pb = e, p
    for c in range(4):
        n = min(127, max(0, int(np.floor((v[c] - pb) * .5 + .5))))
        q[c] = n
        out[c] = n * 2 + pb
    return pb


@njit(cache=True, parallel=True)
def bc7(img):
    """RGBA uint8, multiple-of-four size -> bytes."""
    H, W = img.shape[0] // 4, img.shape[1] // 4
    out = np.zeros((H * W, 16), np.uint8)
    for n in prange(H * W):
        y, x = (n // W) * 4, (n % W) * 4
        P = np.empty((16, 4), np.float32)
        mean = np.zeros(4, np.float32)
        for i in range(16):
            for c in range(4):
                P[i, c] = img[y + (i >> 2), x + (i & 3), c]
                mean[c] += P[i, c] / 16
        C = np.zeros((4, 4), np.float32)
        for i in range(16):
            for a in range(4):
                for b in range(4): C[a, b] += (P[i, a] - mean[a]) * (P[i, b] - mean[b])
        v = np.array([.6, .7, .5, .4], np.float32)
        for a in range(4): v[a] += C[a, a] * .001
        for it in range(6):
            u = np.zeros(4, np.float32)
            for a in range(4):
                for b in range(4): u[a] += C[a, b] * v[b]
            m = max(1e-6, np.abs(u).max())
            for a in range(4): v[a] = u[a] / m
        l = np.sqrt((v * v).sum())
        if l > 1e-6:
            for c in range(4): v[c] /= l
        lo, hi = 1e9, -1e9
        for i in range(16):
            t = 0.
            for c in range(4): t += (P[i, c] - mean[c]) * v[c]
            lo = min(lo, t); hi = max(hi, t)
        a, b = np.empty(4, np.float32), np.empty(4, np.float32)
        for c in range(4): a[c] = mean[c] + v[c] * lo; b[c] = mean[c] + v[c] * hi
        e0, e1 = np.empty(4, np.float32), np.empty(4, np.float32)
        q0, q1 = np.empty(4, np.int64), np.empty(4, np.int64)
        idx, keep = np.empty(16, np.int64), np.empty(16, np.int64)
        best = 1e30
        K0, K1, p0b, p1b = np.empty(4, np.int64), np.empty(4, np.int64), 0, 0
        for it in range(3):
            p0, p1 = _snap(a, e0, q0), _snap(b, e1, q1)
            err = _fit(P, e0, e1, idx)
            if err < best:
                best = err
                K0[:] = q0; K1[:] = q1; keep[:] = idx; p0b, p1b = p0, p1
            else: break
            # least squares for the end points
            aa, ab, bb = 0., 0., 0.
            ra, rb = np.zeros(4, np.float32), np.zeros(4, np.float32)
            for i in range(16):
                t = W4[idx[i]]; s = 1 - t
                aa += s * s; ab += s * t; bb += t * t
                for c in range(4):
                    ra[c] += s * P[i, c]; rb[c] += t * P[i, c]
            det = aa * bb - ab * ab
            if abs(det) < 1e-6: break
            for c in range(4):
                a[c] = min(255., max(0., (ra[c] * bb - rb[c] * ab) / det))
                b[c] = min(255., max(0., (rb[c] * aa - ra[c] * ab) / det))
        if keep[0] > 7:
            for c in range(4): K0[c], K1[c] = K1[c], K0[c]
            p0b, p1b = p1b, p0b
            for i in range(16): keep[i] = 15 - keep[i]
        o = out[n]
        pos = _put(o, 0, 64, 7)
        for c in range(4):
            pos = _put(o, pos, K0[c], 7); pos = _put(o, pos, K1[c], 7)
        pos = _put(o, pos, p0b, 1); pos = _put(o, pos, p1b, 1)
        pos = _put(o, pos, keep[0], 3)
        for i in range(1, 16): pos = _put(o, pos, keep[i], 4)
    return out


@njit(cache=True, parallel=True)
def bc4(img):
    H, W = img.shape[0] // 4, img.shape[1] // 4
    out = np.zeros((H * W, 8), np.uint8)
    for n in prange(H * W):
        y, x = (n // W) * 4, (n % W) * 4
        lo, hi = 255, 0
        for i in range(16):
            v = img[y + (i >> 2), x + (i & 3)]
            lo = min(lo, v); hi = max(hi, v)
        o = out[n]
        if hi == lo:
            o[0] = o[1] = hi
            continue
        o[0], o[1] = hi, lo
        pos = 16
        for i in range(16):
            t = int((hi - int(img[y + (i >> 2), x + (i & 3)])) * 7. / (hi - lo) + .5)
            k = 0 if t == 0 else 1 if t == 7 else t + 1
            pos = _put(o, pos, k, 3)
    return out


def bc5(a, b):
    x, y = bc4(a), bc4(b)
    return np.concatenate([x, y], axis=1)


def pad4(a):
    h, w = a.shape[:2]
    H, W = max(4, (h + 3) // 4 * 4), max(4, (w + 3) // 4 * 4)
    if (H, W) == (h, w): return a
    return np.pad(a, ((0, H - h), (0, W - w)) + ((0, 0),) * (a.ndim - 2), mode='edge')


def halve(a):
    h, w = a.shape[:2]
    if h > 1: a = .5 * (a[:h // 2 * 2:2] + a[1:h // 2 * 2:2])
    if w > 1: a = .5 * (a[:, :w // 2 * 2:2] + a[:, 1:w // 2 * 2:2])
    return a


def byte(a): return np.clip(np.floor(a * 255 + .5), 0, 255).astype(np.uint8)
def linear(s): return np.where(s <= .04045, s / 12.92, ((s + .055) / 1.055) ** 2.4)
def srgb(l): return np.where(l <= .0031308, l * 12.92, 1.055 * np.maximum(l, 1e-8) ** (1 / 2.4) - .055)


def colour_chain(rgb, alpha, coverage=None, levels=99):
    """BC7 sRGB mips from linear colour. Keeps the alpha-tested area when coverage is given."""
    out = []
    a0 = None
    k = 0
    while True:
        al = alpha
        if coverage is not None:
            if a0 is None: a0 = (alpha > coverage).mean()
            lo, hi = .3, 6.
            for _ in range(14):
                m = .5 * (lo + hi)
                if (np.clip(alpha * m, 0, 1) > coverage).mean() < a0: lo = m
                else: hi = m
            al = np.clip(alpha * hi, 0, 1)
        img = np.dstack([byte(srgb(np.clip(rgb, 0, 1))), byte(al)])
        out.append(bc7(pad4(img)).tobytes())
        k += 1
        if max(alpha.shape) == 1 or k >= levels: return out
        if coverage is not None:
            w = alpha[..., None] + 1e-4
            s = halve(np.concatenate([rgb * w, w], axis=2)); rgb = s[..., :3] / s[..., 3:]
        else: rgb = halve(rgb)
        alpha = halve(alpha)


def normal_chain(n, levels=99):
    """BC5 mips from unit vectors in -1..1, z reconstructed in the shader."""
    out = []
    k = 0
    while True:
        out.append(bc5(byte(pad4(n[..., 0]) * .5 + .5), byte(pad4(n[..., 1]) * .5 + .5)).tobytes())
        k += 1
        if max(n.shape[:2]) == 1 or k >= levels: return out
        n = halve(n)


def mask_chain(m, levels=99):
    """BC7 mips from four linear channels in 0..1."""
    out = []
    k = 0
    while True:
        out.append(bc7(pad4(byte(m))).tobytes())
        k += 1
        if max(m.shape[:2]) == 1 or k >= levels: return out
        m = halve(m)


def single_chain(m, levels=99):
    out = []
    k = 0
    while True:
        out.append(bc4(pad4(byte(m))).tobytes())
        k += 1
        if max(m.shape[:2]) == 1 or k >= levels: return out
        m = halve(m)
