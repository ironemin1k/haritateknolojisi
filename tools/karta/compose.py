"""One Croatia out of its finest places. Real elevations (Copernicus GLO-30), each region at its own scale,
in their real order along one coast: Istria in the north-west, Dubrovnik in the south-east, sea to the south-west.
   py -3.12 tools/karta/compose.py WORK [preview step]"""
import sys, os, time, numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dem
from frame import *

# name, latitude, longitude of the middle; where it lies in the game (km); real metres per metre; share of the real height;
# height of its floor in reality and in the game; half axes of its realm (km); how firmly it holds its ground
REGIONS = [
    ('istra',     45.3370, 13.8290, -7.75, -6.45, 2.10, .86,   0,  16, 2.8, 1.75, 1.0),
    ('pag',       44.4600, 15.0300, -6.30, -1.65, 3.30, .84,   0,   0, 4.0, 3.70, 1.0),
    ('plitvice',  44.8790, 15.6130, -2.05, -5.55, 1.55, .66, 480, 372, 2.6, 2.10, 1.0),
    ('split',     43.5150, 16.4650, -1.35,  0.35, 3.00, .80,   0,   0, 3.0, 2.60, 1.0),
    ('omis',      43.4470, 16.7150,  2.65,  1.55, 2.45, .85,   0,   0, 2.6, 2.40, 1.1),
    ('biokovo',   43.3200, 17.0500,  6.55,  3.00, 2.70, .90,   0,   0, 3.3, 3.20, 1.1),
    ('dubrovnik', 42.6530, 18.1120,  8.35,  6.60, 2.10, .85,   0,   0, 2.4, 1.60, 1.2),
    ('hvar',      43.1650, 16.6100,  2.70,  6.10, 4.00, .74,   0,   0, 4.6, 1.75, 1.2),
    ('brac',      43.3250, 16.6450, -5.95,  4.25, 4.50, .80,   0,   0, 4.1, 2.00, 1.2),
    ('kornati',   43.8050, 15.3000, -7.40,  7.35, 3.40, .95,   0,   0, 3.0, 1.10, 1.1),
    ('zavizan',   44.7700, 14.9900, -4.75, -6.25, 3.00, .84,   0,  60, 1.0, 1.75, 1.0),
    ('sinj',      43.6950, 16.7200,  3.70, -4.30, 2.70, .86, 295, 250, 4.2, 3.30, 1.0),
    ('imotski',   43.4480, 17.2050,  8.70, -1.35, 1.75, .80, 300, 290, 1.9, 1.80, 1.0),
    ('zagora',    43.6900, 16.2500,  0.00, -2.60, 3.00, .80,   0,   0, 2.4, 1.70,  .8),
]


# What an island patch may show: south, north, west, east in degrees. Land beyond runs down to the water.
SHOWN = {'brac': (43.236, 43.416, 16.41, 17.0), 'hvar': (43.05, 43.229, 16.30, 16.905), 'kornati': (43.70, 43.905, 15.19, 15.42)}


def at(region, x, z):
    """Real place of a point of the game."""
    _, la, lo, cx, cz, k, *_ = region
    dx, dz = (x - cx * 1000) * k, (z - cz * 1000) * k
    return la - dz / 111132., lo + dx / (111320 * np.cos(np.radians(la)))


# Straits the sea keeps open: half width in metres, then the line in kilometres.
STRAITS = [(300, [(-1.75, 4.55), (-1.95, 5.15), (-2.05, 5.75), (-2.35, 6.5)]), (360, [(6.05, 5.2), (6.20, 5.9), (6.05, 6.7), (6.25, 8.4)]), (210, [(-4.55, .30), (-4.05, .75), (-3.7, 1.1)])]


def straits(H, x, z):
    for half, line in STRAITS:
        P = np.array(line) * 1000.; d = np.full(H.shape, 1e9, np.float32)
        for (ax, az), (bx, bz) in zip(P, P[1:]):
            t = np.clip(((x - ax) * (bx - ax) + (z - az) * (bz - az)) / ((bx - ax) ** 2 + (bz - az) ** 2), 0, 1); d = np.minimum(d, np.hypot(x - ax - t * (bx - ax), z - az - t * (bz - az)))
        e = d - half - 90 * np.sin(x / 190 + 1.3 * np.sin(z / 150)) - 45 * np.sin(z / 83 + x / 131)
        H = np.minimum(H, np.where(e < 0, np.maximum(-52, e * .30 - .5), .30 * e + .0011 * e * e))
    return H


def place(name, lat, lon):
    """Point of the game for a real place inside a region."""
    r = next(q for q in REGIONS if q[0] == name); _, la, lo, cx, cz, k, *_ = r
    return cx * 1000 + (lon - lo) * 111320 * np.cos(np.radians(la)) / k, cz * 1000 - (lat - la) * 111132. / k


def signed(region, x, z, step):
    """Heights in the game, the sea falling away from the shore."""
    name, la, lo, cx, cz, k, up, real0, game0, *_ = region
    lat, lon = at(region, x, z)
    h = dem.sample(lat, lon)
    sea = h < .45
    # Lagoons behind dykes and flat fields are land; only water that reaches the frame or is large counts.
    lab, n = ndi.label(sea)
    if n:
        size = np.bincount(lab.ravel()); keep = size * step * step > 60000; keep[0] = False
        sea = keep[lab]
    if real0 or name == 'zavizan': sea[:] = False
    h = np.where(sea, 0, np.maximum(h, 1.0))
    y = np.where(h > real0, game0 + (h - real0) * up, game0 + (h - real0) * up * .8) if real0 else h * up
    if name in SHOWN:
        lo, hi, west, east = SHOWN[name]; m = 111132. / k
        inn = np.minimum(np.minimum(lat - lo, hi - lat) * m, np.minimum(lon - west, east - lon) * m * .72) + 60 * np.sin(x / 210 + 1.7 * np.sin(z / 170)) + 45 * np.sin(z / 120 + x / 260)
        y = np.minimum(y, .42 * inn + .0009 * np.maximum(inn, 0) ** 2); sea = sea | (y < .3)
    out = ndi.distance_transform_edt(sea) * step
    depth = -(1.2 + 34 * (1 - np.exp(-out / 260)) + 30 * (1 - np.exp(-out / 1500)))
    return np.where(sea, depth, np.maximum(y, 1.1)).astype(np.float32)


def weights(x, z, step):
    rng = np.random.default_rng(5)
    def wave(size):
        n = (int(np.ceil(x.shape[0] * step / size)) + 3, int(np.ceil(x.shape[1] * step / size)) + 3)
        a = rng.normal(size=n); return ndi.zoom(a, (x.shape[0] / (n[0] - 2), x.shape[1] / (n[1] - 2)), order=3)[:x.shape[0], :x.shape[1]]
    out = []
    for r in REGIONS:
        cx, cz, a, b, firm = r[3], r[4], r[9], r[10], r[11]
        q = np.sqrt(((x / 1000 - cx) / a) ** 2 + ((z / 1000 - cz) / b) ** 2) + .10 * wave(1500.) + .05 * wave(500.)
        out.append((firm * np.exp(-np.clip(q, 0, 3.2) ** 2 * 2.6)).astype(np.float32))
    w = np.stack(out) + 1e-9; w = w ** 2.3
    return w / w.sum(0, keepdims=True)


def compose(step):
    x, z = grid(step); x = x.astype(np.float64); z = z.astype(np.float64)
    W = weights(x, z, step); H = np.zeros(x.shape, np.float32)
    for k, r in enumerate(REGIONS):
        m = ndi.binary_dilation(W[k] > .002, iterations=2); j, i = np.nonzero(m)
        s = np.s_[max(0, j.min() - 8):j.max() + 8, max(0, i.min() - 8):i.max() + 8]
        H[s] += W[k][s] * signed(r, x[s], z[s], step)
    return straits(H, x, z), W


if __name__ == '__main__':
    t0 = time.time(); work = sys.argv[1]; step = float(sys.argv[2]) if len(sys.argv) > 2 else 4.
    H, W = compose(step); os.makedirs(work, exist_ok=True)
    np.savez(f'{work}/base.npz', h=H, owner=W.argmax(0).astype(np.uint8), hold=W.max(0).astype(np.float32), step=step)
    picture(H, step, f'{work}/base.png', names=[(r[0], r[3] * 1000, r[4] * 1000) for r in REGIONS])
    print('land', round(float((H > 0).mean() * AREA), 1), 'km2, top', round(float(H.max())), 'm,', round(time.time() - t0, 1), 's')
