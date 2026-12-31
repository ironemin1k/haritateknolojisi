"""Landscape evolution kernels: uplift, stream incision, rock-strength slopes and scree. Heights in metres."""
import numpy as np
from numba import njit, prange

DI = np.array([-1, 0, 1, -1, 1, -1, 0, 1])
DJ = np.array([-1, -1, -1, 0, 0, 1, 1, 1])
DD = np.array([1.41421356, 1., 1.41421356, 1., 1., 1.41421356, 1., 1.41421356])


@njit(cache=True)
def route(h, fixed, seed, jitter, step):
    """Drain every cell to the fixed ones. Returns receivers, pop order and the flooded surface."""
    H, W = h.shape
    n = H * W
    lo = h.min()
    q = 1. / step
    levels = int((h.max() - lo) * q) + 4
    head = np.full(levels, -1, np.int32)
    tail = np.full(levels, -1, np.int32)
    link = np.full(n, -1, np.int32)
    recv = np.full(n, -1, np.int32)
    done = np.zeros(n, np.uint8)
    fill = h.copy().ravel()
    hr = h.ravel()
    fr = fixed.ravel()
    order = np.empty(n, np.int32)
    count = 0
    np.random.seed(seed)
    for j in range(H):
        for i in range(W):
            k = j * W + i
            if fr[k] or i == 0 or j == 0 or i == W - 1 or j == H - 1:
                b = int((hr[k] - lo) * q)
                if head[b] < 0: head[b] = k
                else: link[tail[b]] = k
                tail[b] = k
                done[k] = 1
                recv[k] = k
    for b in range(levels):
        k = head[b]
        while k >= 0:
            order[count] = k
            count += 1
            j, i = k // W, k % W
            # Reroute dry cells along the steepest flooded neighbour, with
            # noise so that channels do not lock to the eight directions.
            if recv[k] != k and hr[k] >= fill[k]:
                best, to = 0., recv[k]
                for d in range(8):
                    a, c = i + DI[d], j + DJ[d]
                    m = c * W + a
                    if done[m] == 2:
                        s = (hr[k] - fill[m]) / DD[d] * (1. + jitter * (np.random.random() - .5))
                        if s > best:
                            best, to = s, m
                recv[k] = to
            done[k] = 2
            for d in range(8):
                a, c = i + DI[d], j + DJ[d]
                if a < 0 or c < 0 or a >= W or c >= H: continue
                m = c * W + a
                if done[m]: continue
                done[m] = 1
                recv[m] = k
                v = hr[m]
                if v < fill[k]: v = fill[k]
                fill[m] = v
                e = max(b, int((v - lo) * q))
                if head[e] < 0: head[e] = m
                else: link[tail[e]] = m
                tail[e] = m
            k = link[k]
    return recv, order[:count], fill


@njit(cache=True)
def accumulate(recv, order, cell, rain):
    a = rain.ravel() * cell
    for t in range(order.size - 1, -1, -1):
        k = order[t]
        r = recv[k]
        if r != k: a[r] += a[k]
    return a


@njit(cache=True)
def incise(h, up, kdt, talus, recv, order, area, fill, dx, m, silt):
    """Implicit stream-power step followed by the critical slope of the local rock."""
    W = h.shape[1]
    hr, ur, tr, kr = h.ravel(), up.ravel(), talus.ravel(), kdt.ravel()
    for t in range(order.size):
        k = order[t]
        r = recv[k]
        if r == k: continue
        dist = dx * (1.41421356 if (abs(k // W - r // W) + abs(k % W - r % W)) == 2 else 1.)
        base = hr[r]
        v = hr[k] + ur[k]
        if fill[k] > hr[k]:
            v += silt * (fill[k] - hr[k])
        if v > base:
            f = kr[k] * area[k] ** m / dist
            v = (v + f * base) / (1. + f)
            top = base + tr[k] * dist
            if v > top: v = top
        hr[k] = v


@njit(cache=True, parallel=True)
def creep(h, fixed, rate):
    """Soil creep on hill slopes."""
    H, W = h.shape
    out = h.copy()
    for j in prange(1, H - 1):
        for i in range(1, W - 1):
            if fixed[j, i]: continue
            s = (h[j - 1, i] + h[j + 1, i] + h[j, i - 1] + h[j, i + 1]) * .2 + \
                (h[j - 1, i - 1] + h[j - 1, i + 1] + h[j + 1, i - 1] + h[j + 1, i + 1]) * .05
            out[j, i] += rate[j, i] * (s - h[j, i])
    return out


@njit(cache=True, parallel=True)
def slump(h, soil, fixed, hard, soft, dx, sweeps):
    """Rock steeper than its strength breaks into scree. The debris slides down to its angle of repose."""
    H, W = h.shape
    for it in range(sweeps):
        flow = np.zeros((8, H, W), np.float32)
        broke = np.zeros((H, W), np.float32)
        for j in prange(1, H - 1):
            for i in range(1, W - 1):
                if fixed[j, i]: continue
                steep, low, total = 0., 0., 0.
                for d in range(8):
                    s = (h[j, i] - h[j + DJ[d], i + DI[d]]) / (DD[d] * dx)
                    if s > steep: steep = s
                # loose cover moves above its repose, the bedrock only above its own strength
                move = 0.
                if steep > soft: move = min(soil[j, i], .3 * (steep - soft) * dx)
                if steep > hard[j, i]:
                    b = .16 * (steep - hard[j, i]) * dx
                    broke[j, i] = b
                    move += b
                if move <= 0.: continue
                for d in range(8):
                    s = (h[j, i] - h[j + DJ[d], i + DI[d]]) / (DD[d] * dx) - soft
                    if s > 0.: total += s
                if total <= 0.: continue
                for d in range(8):
                    s = (h[j, i] - h[j + DJ[d], i + DI[d]]) / (DD[d] * dx) - soft
                    if s > 0.: flow[d, j, i] = move * s / total
        for j in prange(1, H - 1):
            for i in range(1, W - 1):
                if fixed[j, i]: continue
                out, inn = 0., 0.
                for d in range(8):
                    out += flow[d, j, i]
                    a, c = i - DI[d], j - DJ[d]
                    if 0 < a < W - 1 and 0 < c < H - 1: inn += flow[d, c, a]
                h[j, i] += inn - out
                soil[j, i] = max(0., soil[j, i] + inn + broke[j, i] - out)
    return h, soil


@njit(cache=True, parallel=True)
def noise(X, Z, seed):
    """Gradient noise, about -1..1."""
    out = np.empty(X.shape, np.float32)
    H, W = X.shape
    for j in prange(H):
        for i in range(W):
            x, y = X[j, i], Z[j, i]
            xi, yi = int(np.floor(x)), int(np.floor(y))
            fx, fy = x - xi, y - yi
            u = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
            v = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
            g = np.empty(4)
            for c in range(4):
                a, b = xi + (c & 1), yi + (c >> 1)
                n = (a * 374761393 + b * 668265263 + seed * 974634777) & 0xffffffff
                n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
                n = (n ^ (n >> 16)) & 0xffffffff
                t = n * (6.283185307 / 4294967296.)
                g[c] = np.cos(t) * (fx - (c & 1)) + np.sin(t) * (fy - (c >> 1))
            out[j, i] = 1.5 * ((g[0] * (1 - u) + g[1] * u) * (1 - v) + (g[2] * (1 - u) + g[3] * u) * v)
    return out


def fbm(X, Z, scale, octaves, seed, gain=.5, ridged=False):
    total, amp, norm = 0., 1., 0.
    f = 1. / scale
    for o in range(octaves):
        n = noise(X * f + 17.3 * o, Z * f - 9.1 * o, seed + o)
        if ridged: n = 1. - 2. * np.abs(n)
        total = total + amp * n
        norm += amp
        amp *= gain
        f *= 2.03
    return total / norm


@njit(cache=True, parallel=True)
def droplets(h, soil, fixed, hardness, dx, count, life, seed, erode=.32, settle=.28, capacity=5., evaporate=.018, inertia=.08):
    """Rain drops carve rills and lay fans. Threads race on shared cells, which is harmless at this scale."""
    H, W = h.shape
    chunks = 256
    each = count // chunks
    for c in prange(chunks):
        np.random.seed(seed * 977 + c)
        for n in range(each):
            x = 2. + np.random.random() * (W - 5)
            y = 2. + np.random.random() * (H - 5)
            i, j = int(x), int(y)
            if fixed[j, i]: continue
            vx, vy, speed, water, load = 0., 0., 1., 1., 0.
            for s in range(life):
                i, j = int(x), int(y)
                fx, fy = x - i, y - j
                a, b, e, d = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
                gx = ((b - a) * (1 - fy) + (d - e) * fy) / dx
                gy = ((e - a) * (1 - fx) + (d - b) * fx) / dx
                z = a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + e * (1 - fx) * fy + d * fx * fy
                vx = vx * inertia - gx * (1 - inertia)
                vy = vy * inertia - gy * (1 - inertia)
                l = np.sqrt(vx * vx + vy * vy)
                if l < 1e-7: break
                vx /= l; vy /= l
                nx, ny = x + vx, y + vy
                if nx < 2 or ny < 2 or nx > W - 4 or ny > H - 4: break
                ni, nj = int(nx), int(ny)
                gx2, gy2 = nx - ni, ny - nj
                z2 = h[nj, ni] * (1 - gx2) * (1 - gy2) + h[nj, ni + 1] * gx2 * (1 - gy2) + \
                     h[nj + 1, ni] * (1 - gx2) * gy2 + h[nj + 1, ni + 1] * gx2 * gy2
                dz = z2 - z
                cap = max(-dz / dx, .008) * speed * water * capacity
                if fixed[nj, ni]: break
                if load > cap or dz > 0:
                    q = min(dz, load) if dz > 0 else (load - cap) * settle
                    load -= q
                    h[j, i] += q * (1 - fx) * (1 - fy); h[j, i + 1] += q * fx * (1 - fy)
                    h[j + 1, i] += q * (1 - fx) * fy; h[j + 1, i + 1] += q * fx * fy
                    soil[j, i] += q
                else:
                    k = 1. - hardness[j, i]
                    q = min((cap - load) * erode * k, -dz * .6)
                    load += q
                    # spread the cut over the neighbourhood to avoid pits
                    for q1 in range(-1, 3):
                        for p1 in range(-1, 3):
                            w = max(0., 1.9 - np.sqrt((p1 - fx) ** 2 + (q1 - fy) ** 2)) * .125
                            h[j + q1, i + p1] -= q * w
                    soil[j, i] = max(0., soil[j, i] - q)
                speed = np.sqrt(max(.05, speed * speed - dz * .35))
                water *= 1 - evaporate
                x, y = nx, ny
    return h, soil
