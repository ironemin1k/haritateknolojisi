"""Final 2 m survey of the outer mountains: lakes, graded tracks, ledges, rills and the ecology maps.
   py -3.12 tools/alpi/finish.py WORK OUT"""
import sys, json, time, numpy as np
from scipy import ndimage as ndi
from fluvial import *
from relief_common import *

W, OUT = sys.argv[1], sys.argv[2]
t0 = time.time()
say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
Dt = np.load(W + '/detail.npz')
R = json.load(open(W + '/routes.json'))
shore = np.fromfile(W + '/shore.f32', np.float32)
old = np.fromfile(W + '/old4.f32', np.float32).reshape(2048, 4096)
d, w, h = 2., 8192, 4096


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def twice(a):
    """Cubic subdivision that keeps the coarse vertices."""
    k = np.array([-1, 9, 9, -1], np.float32) / 16
    p = np.pad(a, 2, mode='edge')
    row = np.empty((a.shape[0] + 4, a.shape[1] * 2), np.float32)
    row[:, ::2] = p[:, 2:-2]
    row[:, 1::2] = sum(k[n] * p[:, 1 + n:1 + n + a.shape[1]] for n in range(4))
    out = np.empty((a.shape[0] * 2, a.shape[1] * 2), np.float32)
    out[::2] = row[2:-2]
    out[1::2] = sum(k[n] * row[1 + n:1 + n + a.shape[0]] for n in range(4))
    return out


def near(points, reach):
    """Distance to a polyline and its interpolated value, on the 2 m grid."""
    D = np.full((h, w), 1e4, np.float32); V = np.zeros((h, w), np.float32)
    trace(D, V, np.asarray(points, np.float64), reach, X0, Z0, d)
    return D, V


@njit(cache=True)
def trace(D, V, P, reach, x0, z0, d):
    H, W = D.shape
    for s in range(P.shape[0] - 1):
        ax, ay, az = P[s]; bx, by, bz = P[s + 1]
        dx, dz = bx - ax, bz - az
        q = max(1e-6, dx * dx + dz * dz)
        i0, i1 = int((min(ax, bx) - reach - x0) / d), int((max(ax, bx) + reach - x0) / d) + 1
        j0, j1 = int((min(az, bz) - reach - z0) / d), int((max(az, bz) + reach - z0) / d) + 1
        for j in range(max(0, j0), min(H - 1, j1) + 1):
            for i in range(max(0, i0), min(W - 1, i1) + 1):
                x, z = x0 + i * d, z0 + j * d
                t = min(1., max(0., ((x - ax) * dx + (z - az) * dz) / q))
                e = np.sqrt((ax + dx * t - x) ** 2 + (az + dz * t - z) ** 2)
                if e < D[j, i]:
                    D[j, i] = e; V[j, i] = ay + (by - ay) * t


H = twice(Dt['h']); soil = twice(Dt['soil']).clip(0); dol = twice(Dt['dol']); O = twice(old)
X, Z = np.meshgrid(X0 + d * np.arange(w, dtype=np.float32), Z0 + d * np.arange(h, dtype=np.float32))
inside = (X >= RECT[0]) & (X <= RECT[1]) & (Z >= RECT[2])
line = np.interp(X[0], X0 + 4 * np.arange(4096), shore)[None, :]
sea = (Z > line) & ~inside
fixed = inside | sea
fixed[0] = fixed[-1] = fixed[:, 0] = fixed[:, -1] = True
edge = np.maximum(np.maximum(RECT[0] - X, X - RECT[1]), RECT[2] - Z)
calm = np.minimum(smooth(0, 130, edge), smooth(0, 60, line - Z)).astype(np.float32)
calm[inside | sea] = 0
say('upsampled')

# ---- ledges and broken rock at the scale of a car
gy, gx = np.gradient(H, d); slope = np.hypot(gx, gy)
rock = smooth(.62, 1.15, ndi.gaussian_filter(slope, 1.5))
warp = fbm(X, Z, 2600., 4, 41)
wob = fbm(X, Z, 190., 4, 81)
level = H + .055 * X + .035 * Z + 46 * warp + 7 * wob
for step, gain in ((13.5, .62), (4.7, .5)):
    q = level / step; f = q - np.floor(q)
    H += (calm * rock * gain * step * (.45 + .55 * dol) * (smooth(.32, .86, f) - f)).astype(np.float32)
crack = fbm(X + 9 * wob, Z, 46., 4, 83, .5, True)
H += calm * (rock * 1.9 * crack + (1 - rock) * (.42 * fbm(X, Z, 74., 4, 84) + .16 * fbm(X, Z, 17., 3, 85)))
say('ledges')

# ---- lakes: a basin behind a moraine
water = np.full((h, w), -1e3, np.float32)
lake = np.zeros((h, w), np.float32)
for L in R['lakes']:
    c, s = np.cos(L['yaw']), np.sin(L['yaw'])
    r = L['a'] * 2.2 + 60
    i0, i1 = int((L['x'] - r - X0) / d), int((L['x'] + r - X0) / d); j0, j1 = int((L['z'] - r - Z0) / d), int((L['z'] + r - Z0) / d)
    S = np.s_[max(0, j0):j1, max(0, i0):i1]
    x, z = X[S] - L['x'], Z[S] - L['z']
    u, v = (x * c + z * s) / L['a'], (z * c - x * s) / L['b']
    ang = np.arctan2(v, u)
    rim = 1 + .17 * np.sin(2 * ang + L['x']) + .1 * np.sin(3 * ang + L['z']) + .06 * np.sin(5 * ang + 1.3) + .1 * wob[S]
    rho = np.hypot(u, v) / rim
    away = (rho - 1) * min(L['a'], L['b'])
    hh = H[S]
    bowl = L['level'] - L['depth'] * np.clip(1 - rho ** 2, 0, 1) ** .62 - .25
    dam = L['level'] + 1.3 * smooth(0, 16, away) - .34 * np.maximum(0, away - 22) + .5 * wob[S]
    bank = L['level'] + .3 + .52 * np.maximum(0, away) + .004 * np.maximum(0, away) ** 2
    m = calm[S] > .5
    hh = np.where(m & (rho < 1), np.minimum(hh, bowl), hh)
    hh = np.where(m & (rho >= 1), np.minimum(np.maximum(hh, dam), np.maximum(bank, L['level'])), hh)
    H[S] = hh
    water[S] = np.where(rho < 1.16, L['level'], water[S])
    lake[S] = np.maximum(lake[S], smooth(1.5, 1., rho))
say('lakes')

near_track = np.full((h, w), 1e4, np.float32); track_y = np.zeros((h, w), np.float32)
for T in R['tracks']: trace(near_track, track_y, np.asarray(T['points'], np.float64), 46., X0, Z0, d)
hair = np.full((h, w), 1e4, np.float32); spare = np.zeros((h, w), np.float32)
for T in R['tracks']:
    P = np.asarray(T['points'], np.float64)
    for i in T.get('bends', []): trace(hair, spare, P[i:i + 2], 14., X0, Z0, d)
del spare
say('tracks')


def grade(H):
    e = np.maximum(0, np.minimum(near_track - 3.5, hair - 6.4))                # wider where the track turns back on itself
    lo, hi = track_y - .78 * e - .02 * e * e, track_y + 1.05 * e + .03 * e * e
    out = np.clip(H, lo, hi)
    m = smooth(46, 34, near_track)
    return np.where(fixed, H, H + (out - H) * m).astype(np.float32)


H = grade(H)
hard = (.95 + 1.9 * rock * (.45 + .55 * dol) + .5 * crack * rock).astype(np.float32)
guard = fixed | (near_track < 4.2) | (lake > .9)
H, soil = slump(H, soil.astype(np.float32), guard, hard, .66, d, 7)
resist = np.clip(.42 + .5 * rock + smooth(9, 3, near_track), 0, .97).astype(np.float32)
H, soil = droplets(H, soil, guard, resist, d, 5200000, 44, 9, erode=.22, capacity=3.4)
say('rills')
H = grade(H)
H, soil = slump(H, soil, guard, np.maximum(hard, .9), .72, d, 3)
road = smooth(9, 4.5, near_track)
H = H + road * (ndi.gaussian_filter(H, 1.1) - H) * ~fixed
H = np.where(inside | sea, O, H).astype(np.float32)
say('height', H.min(), H.max())
np.savez(W + '/final.npz', h=H, soil=soil, road=near_track, lake=lake, water=water, rock=rock.astype(np.float32), dol=dol)
from PIL import Image
def shade(a, name, k=1):
    gy, gx = np.gradient(a, d); n = 1 / np.sqrt(gx * gx + gy * gy + 1)
    s = np.clip((.55 * gx + .5 * gy + .67) * n, 0, 1)
    im = Image.fromarray((s * 255).astype(np.uint8)); im.resize((im.width // k, im.height // k), Image.LANCZOS).save(W + '/' + name + '.png')
for name, (cx, cz) in dict(north=(300, -4300), west=(-4400, -1900), top=(-3250, -5600)).items():
    i, j = int((cx - X0) / d) - 700, max(0, int((cz - Z0) / d) - 400); shade(H[j:j + 800, i:i + 1400], 'fine-' + name)
say('done')
