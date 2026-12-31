"""Everything people built: bridges, tunnels, parapets, the towns and their landmarks, the falls of Plitvice.
   py -3.12 tools/karta/gradnja.py WORK OUT        writes sites.* and pads.json"""
import sys, os, json, time, math, zlib, numpy as np
hash = lambda k: zlib.crc32(str(k).encode())                                         # the same country every time
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import *
from store import Pack
import kit
from kit import *
from places import TOWNS, SIGHTS, spots
W, OUT = sys.argv[1:3]; t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
h = np.load(W + '/ground.npz')['h']; AWAY = np.load(W + '/away.npz')['away']; Q = np.load(W + '/samples.npy'); R = json.load(open(W + '/roads.json', encoding='utf-8')); D = np.load(W + '/roads.npz'); LAKES = json.load(open(W + '/lakes.json', encoding='utf-8')); S = spots(); rng = np.random.default_rng(1667)
hs = ndi.gaussian_filter(h[::2, ::2], 1.5); gz_, gx_ = np.gradient(hs, 4.); SLOPE = np.hypot(gx_, gz_)
def at(a, x, z, s): return ndi.map_coordinates(a, [(np.atleast_1d(z) - Z0) / s, (np.atleast_1d(x) - X0) / s], order=1, mode='nearest')
def ground(x, z): return at(h, x, z, 2.)
kit.boxes = boxes = []; pads = []; finds = []; V, I, chunks = [], [], []; total = [0, 0]
WHITE, STONE_, WARM, GREY = (1.16, 1.14, 1.08), (1.02, 1., .95), (1.12, 1.02, .86), (.80, .82, .84); TILE = [(1.24, 1.08, .94), (1.10, .98, .88), (1.34, 1.16, 1.00), (1.02, .86, .76), (1.18, 1.10, 1.02)]
def done(s):
    """Close a site into one chunk."""
    if not s.n: return
    v = np.concatenate(s.v); i = np.concatenate(s.i); lo, hi = v['p'].min(0), v['p'].max(0); c = (lo + hi) / 2; V.append(v); I.append(i + total[0])
    chunks.append(dict(first=total[1], count=len(i), centre=c.tolist(), radius=float(np.linalg.norm(hi - lo) / 2), reach=s.reach)); total[0] += len(v); total[1] += len(i)
def solid(x, y, z, a, b, c, yaw): boxes.append([float(x), float(y), float(z), a, b, c, float(yaw)])
def strip(s, A, B, layer, tint, uv=None, flip=False):
    """A ribbon between two lines of points (world, relative to the site)."""
    A, B = np.asarray(A, float), np.asarray(B, float); k = len(A); P = np.empty((2 * k, 3)); P[::2], P[1::2] = A, B; t = np.gradient(.5 * (A + B), axis=0); w = B - A; n = unit(np.cross(w, t)) if not flip else unit(np.cross(t, w)); N = np.repeat(n, 2, 0)
    if uv is None: run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(.5 * (A + B), axis=0), axis=1))]; wide = np.linalg.norm(w, axis=1); uv = np.empty((2 * k, 2)); uv[::2, 0] = uv[1::2, 0] = run / METRES[layer]; uv[::2, 1] = 0; uv[1::2, 1] = wide / METRES[layer]
    a = np.arange(k - 1) * 2; idx = np.stack([a, a + 2, a + 1, a + 1, a + 2, a + 3], 1); s.add(P, N, uv, idx if not flip else idx[:, ::-1], layer, tint)
def frame_(r):
    p = D[r['name'] + '/p']; v = np.gradient(p[:, [0, 2]], axis=0); v /= np.maximum(np.hypot(*v.T), 1e-6)[:, None]; return p, np.column_stack([-v[:, 1], np.zeros(len(p)), v[:, 0]]), v, D[r['name'] + '/hw'], D[r['name'] + '/bank']
for key, v in TOWNS.items():                                                             # a town whose middle fell into the water moves to its road
    x, z = S[key]
    if not 2.5 < ground(x, z)[0] < 1200: q = Q[(np.hypot(Q[:, 0] - x, Q[:, 2] - z) < 600) & (Q[:, 1] > 4) & (Q[:, 10] == 0)]; q = q[np.argmin(np.hypot(q[:, 0] - x, q[:, 2] - z))]; S[key] = (float(q[0]), float(q[2])); print('  moved', key.encode('ascii', 'replace').decode(), S[key])
KIND = {'autocesta': 0, 'brza': 1, 'magistrala': 2, 'cesta': 3, 'planinska': 4, 'makadam': 5}
def carriageway(s, p, side, hw, bank, k0, kind, lift=.02):
    """Asphalt as a mesh, for decks and tunnels: the shader reads metres across and along."""
    n = len(p); u = np.array([-1., -.5, 0., .5, 1.]); P = (p[:, None] + side[:, None] * (u[None, :, None] * hw[:, None, None])); P[..., 1] += lift - (u[None] * hw[:, None]) * bank[:, None]; uv = np.stack([np.broadcast_to(u[None] * hw[:, None], (n, 5)), np.broadcast_to((2. * (k0 + np.arange(n)))[:, None], (n, 5))], -1)
    q = np.arange(n - 1)[:, None] * 5 + np.arange(4)[None]; q = q.ravel(); s.add(P.reshape(-1, 3), (0, 1, 0), uv.reshape(-1, 2), np.stack([q, q + 1, q + 5, q + 1, q + 6, q + 5], 1), ASPHALT, (hw[0] * 20 / 127.5, (kind + .1) / 127.5, 0.))
    for row in (0, n - 1):                                                          # the end of a deck reaches down into the ground it begins on
        for turned in (False, True): strip(s, P[row], P[row] - (0, .55, 0), BLOCK, (.42, .41, .39), flip=turned)

# ---- bridges
GROUNDED = Q[Q[:, 10] == 0]; ROADS = cKDTree(GROUNDED[:, [0, 2]])
def beside(x, y, z):
    """Metres from the edge of the nearest carriageway that lies about as high as the point."""
    x, y, z = (np.atleast_1d(np.asarray(v, float)) for v in (x, y, z)); d, i = ROADS.query(np.column_stack([x, z]), k=24, distance_upper_bound=16.); i = np.minimum(i, len(GROUNDED) - 1); off = np.where(np.isfinite(d) & (np.abs(GROUNDED[i, 1] - y[:, None]) < 2.5), d - GROUNDED[i, 5], 60.); return off.min(1)
def bridge(r, a, b):
    p, side, v, hw, bank = frame_(r); kind = KIND[r['kind']]; long_ = 2. * (b - a); a, b = max(0, a - 1), min(len(p) - 1, b + 1); special = {'hvar': 'cable', 'd8e': 'cable1', 'pag': 'arch', 'brac': 'arch', 'most': 'arch', 'd8a': None}.get(r['name']) if long_ > 200 else None; gap = p[a:b + 1, 1] - np.maximum(ground(p[a:b + 1, 0], p[a:b + 1, 2]), 0)
    if long_ < 230 and special is None and gap.max() > 14 and long_ > 46 and kind in (2, 3, 4): special = 'stone'
    edge = hw + (1.1 if kind < 3 else .75); depth = 1.7 if kind < 2 else 1.15
    for c in range(a, b, 48):
        e = min(b, c + 48); q = np.arange(c, e + 1); o = p[c]; s = Site(*o, reach=9000. if special in ('cable', 'cable1', 'arch') else 5200.); rel = p[q] - o; carriageway(s, rel, side[q], hw[q], bank[q], c, kind)
        L = rel - side[q] * edge[q, None]; Rr = rel + side[q] * edge[q, None]; L[:, 1] += bank[q] * edge[q]; Rr[:, 1] -= bank[q] * edge[q]; Li, Ri = rel - side[q] * hw[q, None], rel + side[q] * hw[q, None]; Li[:, 1] += bank[q] * hw[q]; Ri[:, 1] -= bank[q] * hw[q]; dn = np.array([0, -depth, 0.]); up = np.array([0, .16, 0.]); tint = GREY if special != 'stone' else STONE_; body = CONCRETE if special != 'stone' else BLOCK; conc = (1.0, .99, .95) if special in ('arch', 'cable', 'cable1') else (.86, .86, .84)
        if special == 'stone': conc = STONE_
        for A, B, f in ((Li, Li + up, False), (Ri + up, Ri, False), (Li + up, L + up, True), (Ri + up, Rr + up, False), (L + up, L + dn, False), (Rr + dn, Rr + up, False), (L + dn, Rr + dn, True)): strip(s, A, B, body, conc, flip=not f if False else f)
        rail = np.array([0, .95, 0.])
        for E_, sg in ((L, -1), (Rr, 1)):
            inn = E_ - side[q] * sg * .22
            clear_ = beside(p[q, 0] + side[q, 0] * sg * edge[q], p[q, 1], p[q, 2] + side[q, 2] * sg * edge[q]) > .4; lab_, runs_ = ndi.label(clear_)      # open where another road runs on beside the abutment
            for w_ in range(1, runs_ + 1):
                j = np.flatnonzero(lab_ == w_)
                if len(j) < 2: continue
                In, Ex = inn[j], E_[j]
                if special == 'stone' or kind >= 3: strip(s, In + up, In + rail, BLOCK, STONE_, flip=sg > 0); strip(s, Ex + rail, Ex + up, BLOCK, STONE_, flip=sg > 0); strip(s, In + rail, Ex + rail, BLOCK, WHITE, flip=sg < 0)
                else:
                    for y0, y1 in ((.42, .56), (.78, .86)): strip(s, In + (0, y0, 0), In + (0, y1, 0), PAINT, (.92, .94, .96), flip=sg > 0); strip(s, In + (0, y1, 0), In + (0, y0, 0), PAINT, (.80, .82, .84), flip=sg > 0)
                    for k in range(0, len(j), 2): s.box(*(In[k] + (0, .5, 0)), .04, .42, .04, PAINT, (.74, .76, .78), turn=-math.atan2(v[q[j[k]], 1], v[q[j[k]], 0]))
        for k in range(0, len(q) - 1, 3):
            m = q[min(k + 1, len(q) - 1)]; yaw = -math.atan2(v[m, 1], v[m, 0])
            for sg in (-1, 1):
                if beside(p[m, 0] + side[m, 0] * sg * edge[m], p[m, 1], p[m, 2] + side[m, 2] * sg * edge[m])[0] < .4: continue
                solid(p[m, 0] + side[m, 0] * sg * (edge[m] - .1), p[m, 1] + .5 - sg * bank[m] * edge[m], p[m, 2] + side[m, 2] * sg * (edge[m] - .1), 3.1, .55, .16, yaw)
        done(s)
    # what carries it
    n = b - a; g = lambda k: float(max(ground(p[k, 0], p[k, 2])[0], -14.)); s = Site(*p[(a + b) // 2], reach=9000. if special else 5200.); o = p[(a + b) // 2]; turn = lambda k: -math.atan2(v[k, 1], v[k, 0]); pier_tint = (1., .99, .95)
    def pier(k, w=.9, layer=PAINT, tint=pier_tint):
        y0 = g(k) - 2.; y1 = p[k, 1] - depth
        if y1 - y0 < 3.2 or at(AWAY, p[k, 0], p[k, 2], 2.)[0] < 1.8: return                  # not on the road below
        s.box(p[k, 0] - o[0], (y0 + y1) / 2 - o[1], p[k, 2] - o[2], w, (y1 - y0) / 2, hw[k] * .55, layer, tint, turn=turn(k)); s.box(p[k, 0] - o[0], y1 - .5 - o[1], p[k, 2] - o[2], w * 1.35, .5, hw[k] * .95, layer, tint, turn=turn(k)); solid(p[k, 0], (y0 + y1) / 2, p[k, 2], w, (y1 - y0) / 2, hw[k] * .55, turn(k))
    if special in ('cable', 'cable1'):
        towers = [a + n // 2] if special == 'cable1' else [a + int(n * f) for f in (.17, .39, .61, .83)]; half = n * (.34 if special == 'cable1' else .105)
        for k in towers:
            H = 58. if special == 'cable1' else 44.; y0 = g(k) - 3; top = p[k, 1] + H; T = turn(k); w = 1.5
            for sg in (-1, 1): foot = p[k] + side[k] * sg * (edge[k] + 1.6); s.tube([foot - o + (0, y0 - p[k, 1], 0), foot - o + (0, 2., 0), p[k] - o + side[k] * sg * 1.1 + (0, H * .72, 0), p[k] - o + side[k] * sg * .5 + (0, H, 0)], [w * 1.25, w, w * .8, w * .55], PAINT, 8, (1.12, 1.12, 1.1)); solid(*(foot + (0, (y0 - p[k, 1]) / 2 + 1, 0)), 1.5, (p[k, 1] - y0) / 2 + 6, 1.5, T)
            s.box(*(p[k] - o + (0, -depth - .9, 0)), 1.4, .9, edge[k] + 1.6, PAINT, (1.1, 1.1, 1.08), turn=T)
            for j in range(1, 12):
                for d_ in (-1, 1):
                    m = int(k + d_ * half * j / 11.5)
                    if not a < m < b: continue
                    for sg in (-1, 1): s.tube([p[k] - o + (0, H * (.62 + .034 * j), 0), p[m] - o + side[m] * sg * (edge[m] - .1) + (0, .3, 0)], .075, PAINT, 4, (1.25, 1.25, 1.25), cap=False)
        for k in range(a + 14, b - 10, 30):
            if min(abs(k - t) for t in towers) > half * .55: pier(k)
    elif special == 'arch':
        deep = np.array([p[k, 1] - g(k) for k in range(a, b + 1)]); mid = a + int(np.argmax(ndi.uniform_filter1d(deep, 21))); half = min(int(min(mid - a, b - mid) * .82), 62); rise = min(p[mid, 1] - max(g(mid - half), g(mid + half), 1.) - 4., half * 2 * .42); rise = max(rise, 8.); ks = np.linspace(mid - half, mid + half, 33).round().astype(int); y = np.array([p[k, 1] - depth - .8 - rise * ((k - mid) / half) ** 2 for k in ks])
        for sg in (-1, 1): P = p[ks] + side[ks] * sg * hw[ks, None] * .6; P[:, 1] = y; s.tube(P - o, 1.15, PAINT, 4, (1.2, 1.2, 1.17))
        for k in range(mid - half, mid + half + 1, 9): i = int(np.clip(round((k - mid + half) / (2 * half) * 32), 0, 32)); y1 = p[k, 1] - depth; s.box(*(p[k] - o + (0, (y[i] + y1) / 2 - p[k, 1], 0)), .35, max(.1, (y1 - y[i]) / 2), hw[k] * .72, PAINT, (1.12, 1.12, 1.1), turn=turn(k))
        for k in list(range(mid - half, a + 6, -17)) + list(range(mid + half, b - 6, 17)): pier(k, .7)
    elif special == 'stone':
        # round arches of cut limestone between slender piers
        step = 8; ks = list(range(a + 3, b - 2, step)); ks = [k for k in ks if k in (ks[0], ks[-1]) or at(AWAY, p[k, 0], p[k, 2], 2.)[0] > 2.2]      # none stands on the road below
        for k in ks:
            if at(AWAY, p[k, 0], p[k, 2], 2.)[0] < 1.6 and abs(g(k) - p[k, 1]) > 4.: continue
            y0 = g(k) - 2.; y1 = p[k, 1] - depth; s.box(p[k, 0] - o[0], (y0 + y1) / 2 - o[1], p[k, 2] - o[2], 1.35, max(.5, (y1 - y0) / 2), hw[k] + .55, BLOCK, STONE_, turn=turn(k)); solid(p[k, 0], (y0 + y1) / 2, p[k, 2], 1.35, max(.5, (y1 - y0) / 2), hw[k] + .55, turn(k))
        for k0, k1 in zip(ks, ks[1:]):
            c0, c1 = p[k0], p[k1]; t = np.linspace(0, 1, 13); M = c0 + (c1 - c0) * t[:, None]; r_ = (np.linalg.norm(c1 - c0) / 2 - 1.3); q = np.clip((t - .5) * 2 * (np.linalg.norm(c1 - c0) / 2) / r_, -1, 1); ay = -depth - 1. - r_ * (1 - np.sqrt(1 - q * q)); sd = side[(k0 + k1) // 2]
            for sg in (-1, 1): E_ = M + sd * sg * (hw[k0] + .5); strip(s, E_ - o + np.stack([0 * t, 0 * t - depth, 0 * t], 1), E_ - o + np.stack([0 * t, ay, 0 * t], 1), BLOCK, WARM, flip=sg < 0)
            strip(s, M - o - sd * (hw[k0] + .5) + np.stack([0 * t, ay, 0 * t], 1), M - o + sd * (hw[k0] + .5) + np.stack([0 * t, ay, 0 * t], 1), BLOCK, STONE_, flip=True)
    else:
        for k in range(a + 9, b - 6, 19 if kind < 2 else 15): pier(k, .9 if kind < 2 else .6)
    done(s)

# ---- tunnels
def tunnel(r, a, b):
    p, side, v, hw, bank = frame_(r); kind = KIND[r['kind']]; H = 6.2; ang = np.linspace(0, math.pi, 15)
    for c in range(a, b, 40):
        e = min(b, c + 40); q = np.arange(c, e + 1); o = p[c]; s = Site(*o, reach=900.); rel = p[q] - o; carriageway(s, rel, side[q], hw[q], bank[q], c, kind); w = hw[q] + 1.05
        for row, sg in ((0, -1.), (len(q) - 1, 1.)):                                  # before the mouths the deck runs on a little way under the ground
            if (c + row) in (a, b): f_ = np.array([v[q[row], 0], 0., v[q[row], 1]]) * sg * 2.4; carriageway(s, np.stack([rel[row], rel[row] + f_][::int(sg)]), side[q[[row, row]]], hw[q[[row, row]]], bank[q[[row, row]]], int(q[row]), kind, -.05)
        # The vault is sprayed concrete, grey with soot; it stands on walls of dressed stone that reach well below the kerb, also where the road leans.
        sec = np.stack([np.cos(ang), .34 + .66 * np.sin(ang)], 1)
        P = rel[:, None] + side[q][:, None] * (sec[None, :, :1] * w[:, None, None]); P[..., 1] += sec[None, :, 1] * H; n, m = len(q), len(sec); cen = rel[:, None] + (0, H * .45, 0); N = unit(cen - P); run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[0], axis=0), axis=1))]
        uv = np.stack([np.broadcast_to((q * 2.)[:, None], (n, m)), np.broadcast_to(run[None], (n, m))], -1) / METRES[PAINT if kind < 3 else BLOCK]
        k = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)[None]).ravel(); s.add(P.reshape(-1, 3), N.reshape(-1, 3), uv.reshape(-1, 2), np.stack([k, k + 1, k + m, k + 1, k + m + 1, k + m], 1), PAINT if kind < 3 else BLOCK, (.60, .59, .56) if kind < 3 else (.78, .77, .74))
        for sg in (-1, 1): foot = rel + side[q] * sg * w[:, None]; strip(s, foot + (0, -1.7, 0), foot + (0, .34 * H, 0), BLOCK, (.80, .79, .76), flip=sg > 0)
        for sg in (-1, 1): E_ = rel + side[q] * sg * hw[q, None]; F_ = rel + side[q] * sg * w[:, None]; E_[:, 1] -= sg * bank[q] * hw[q]; F_[:, 1] -= sg * bank[q] * hw[q]; strip(s, E_ + (0, .02, 0), E_ + (0, .18, 0), BLOCK, WHITE, flip=sg > 0); strip(s, E_ + (0, .18, 0), F_ + (0, .18, 0), BLOCK, STONE_, flip=sg < 0)
        for k in range(3, len(q) - 1, 7):
            for sg in (-1, 1): s.box(*(rel[k] + side[q[k]] * sg * w[k] * .52 + (0, H * .90, 0)), .75, .05, .14, LAMP, (1.9, 1.7, 1.35), turn=-math.atan2(v[q[k], 1], v[q[k], 0]))
        for k in range(0, len(q) - 1, 3):
            m = q[min(k + 1, len(q) - 1)]; yaw = -math.atan2(v[m, 1], v[m, 0])
            for sg in (-1, 1): solid(*(p[m] + side[m] * sg * (hw[m] + 1.35) + (0, 1.6, 0)), 3.2, 2., .32, yaw)
        done(s)
    for k, sg in ((a, -1), (b, 1)):                                                    # a face of cut stone round the mouth
        m = k + (3 if sg < 0 else -3); s = Site(*p[m], yaw=-math.atan2(v[m, 1] * sg, v[m, 0] * sg) + math.pi / 2, reach=3600.); w = hw[m] + 1.05; wide, high = w + 3.8, H + 2.3; an = np.linspace(0, math.pi, 13); arc = np.stack([np.cos(an) * w, (.34 + .66 * np.sin(an)) * H], 1); out = np.stack([np.clip(np.cos(an) * wide * 1.6, -wide, wide), np.where(np.abs(np.cos(an)) > .62, np.interp(np.abs(np.cos(an)), [.62, 1], [high, 1.]), high)], 1)
        z1 = 7.5; face = lambda q: s.add(np.array(q, float), (0, 0, 1), np.array([(c_[0], -c_[1]) for c_ in q]) / METRES[BLOCK], [0, 1, 2, 0, 2, 3], BLOCK, STONE_)      # courses run level across the whole front
        for i in range(12): face(((arc[i + 1][0], arc[i + 1][1], z1), (arc[i][0], arc[i][1], z1), (out[i][0], out[i][1], z1), (out[i + 1][0], out[i + 1][1], z1)))
        for x0, x1 in ((-wide, -w), (w, wide)): s.quad((x0, -3, z1), (x1, -3, z1), (x1, arc[0][1], z1), (x0, 1. if x0 < 0 else arc[0][1], z1), BLOCK, STONE_) if x0 < 0 else s.quad((x0, -3, z1), (x1, -3, z1), (x1, 1., z1), (x0, arc[0][1], z1), BLOCK, STONE_)
        s.box(0, high + .25, z1 - .4, wide + .3, .28, .75, BLOCK, WHITE)
        for sx in (-1, 1): s.box(sx * (wide + .15), high / 2 - 1.5, z1 - 3.5, .45, high / 2 + 1.5, 4.2, BLOCK, STONE_, solid=True); s.box(sx * (w + 2.9), 1., z1 - .45, 2.4, 3.4, .4, BLOCK, STONE_, solid=True)
        out_ = np.array([v[m, 0], 0., v[m, 1]]) * sg
        for sx in (-1, 1):                                                           # wings that hold the slope back beside the road, where no other road comes in
            cx_, sn_ = math.cos(s.yaw), math.sin(s.yaw); X_, Z_ = np.array([sx * (w + .30)] * 4), np.linspace(z1, z1 + 2.7, 4); wx, wz = p[m, 0] + cx_ * X_ + sn_ * Z_, p[m, 2] - sn_ * X_ + cx_ * Z_
            if beside(wx, np.full(4, p[m, 1]), wz).min() < .62: continue
            s.box(sx * (w + .30), .25, z1 + 1.25, .28, 1.75, 1.35, BLOCK, STONE_, solid=True); s.box(sx * (w + .30), 2.05, z1 + 1.25, .34, .07, 1.42, BLOCK, WHITE)
        for i in range(12): c_ = (arc[i] + arc[i + 1]) / 2; d_ = arc[i + 1] - arc[i]; s.box(c_[0] * 1.02, c_[1] * 1.02 + .1, z1 + .02, float(np.hypot(*d_)) / 2 + .02, .26, .10, BLOCK, WHITE, tilt=math.atan2(d_[1], d_[0]))
        for x0 in (-w, w):                                                           # the walls between the tunnel and its face, down to below the kerb
            for turned in (False, True): strip(s, np.array([[x0, -1.9, -1.5], [x0, -1.9, z1]]), np.array([[x0, arc[0][1] + .02, -1.5], [x0, arc[0][1] + .02, z1]]), BLOCK, (.80, .79, .76), flip=turned)
            q_ = [(x0, -1.9, z1 - .02), (x0 + math.copysign(.75, x0), -1.9, z1 - .02), (x0 + math.copysign(.75, x0), arc[0][1] + .4, z1 - .02), (x0, arc[0][1] + .4, z1 - .02)]; s.quad(*(q_ if x0 > 0 else [q_[1], q_[0], q_[3], q_[2]]), BLOCK, STONE_)
        for turned in (False, True): strip(s, np.array([[arc[i][0], arc[i][1], z1] for i in range(13)]), np.array([[arc[i][0], arc[i][1], -1.] for i in range(13)]), BLOCK, (.86, .85, .82), flip=turned)
        done(s); pads.append([float(p[m, 0]), float(p[m, 2]), wide + 5])

# ---- walls on the drop, steel on the motorway
parapets = []
def guard(r):
    p, side, v, hw, bank = frame_(r); kind = KIND[r['kind']]; n = len(p); free = np.ones(n, bool)
    for q, a, b in r['spans']: free[max(0, a - 2):b + 3] = False
    if kind == 5: return
    for e in (0, 1):                                                                 # leave the mouths of the junctions open
        if r['joins'][e]: free[:14] &= e != 0; free[n - 14:] &= e != 1
    for m in r['meets']: free[max(0, m[0] - 12):m[0] + 12] = False
    for o in R:
        for t in o['joins']:
            if t and t[0] == r['name']: free[max(0, t[1] - 11):t[1] + 12] = False
        for m in o['meets']:
            if m[1] == r['name']: free[max(0, m[2] - 11):m[2] + 12] = False
    for sg in (-1, 1):
        E_ = p + side * sg * (hw + 1.05)[:, None]; E_[:, 1] = ground(E_[:, 0], E_[:, 2]); far = p + side * sg * (hw + 9.)[:, None]; drop = p[:, 1] - np.minimum(ground(far[:, 0], far[:, 2]), ground(*(p + side * sg * (hw + 5.)[:, None])[:, [0, 2]].T)); crowd = np.zeros(n, bool)
        near = at(AWAY, far[:, 0], far[:, 2], 2.) < -.5; on = free & ((drop > 2.6) | (kind < 2)) & ~near; open_ = at(AWAY, E_[:, 0], E_[:, 2], 2.) > .62; on = ndi.binary_opening(ndi.binary_closing(on, iterations=4), iterations=3) & free & open_; lab, k = ndi.label(on)
        for c in range(1, k + 1):
            q = np.flatnonzero(lab == c)
            for a in range(q[0], q[-1], 40):
                b = min(q[-1], a + 40); i = np.arange(a, b + 1)
                if len(i) < 3: continue
                o = p[a]; s = Site(*o, reach=1500. if kind >= 2 else 2600.); rel = E_[i] - o; th = side[i] * sg
                if kind < 2:
                    for y0, y1 in ((.45, .76),): strip(s, rel + (0, y0, 0), rel + (0, y1, 0), PAINT, (.92, .94, .96), flip=sg > 0); strip(s, rel + th * .06 + (0, y1, 0), rel + th * .06 + (0, y0, 0), PAINT, (.74, .76, .78), flip=sg > 0)
                    for m in range(0, len(i), 2): s.box(*(rel[m] + th[m] * .12 + (0, .32, 0)), .05, .42, .05, PAINT, (.70, .72, .74))
                else:
                    hi = .62 + .05 * np.sin(i * .9); top = np.stack([0 * hi, hi, 0 * hi], 1); lay = [BLOCK, DRY][int(abs(hash(r['name'])) + a // 160) % 2]; strip(s, rel + (0, -.7, 0), rel + top, lay, STONE_, flip=sg > 0); strip(s, rel + th * .42 + top, rel + th * .42 + (0, -1.4, 0), lay, STONE_, flip=sg > 0); strip(s, rel - th * .04 + top + (0, .02, 0), rel + th * .46 + top + (0, .02, 0), BLOCK, WHITE, flip=sg < 0)
                    strip(s, rel - th * .04 + top - (0, .10, 0), rel - th * .04 + top + (0, .02, 0), BLOCK, WHITE, flip=sg > 0)
                    for m in (0, len(i) - 1): s.box(*(rel[m] + th[m] * .21 + (0, .15, 0)), .24, .58, .24, BLOCK, WHITE, turn=-math.atan2(v[i[m], 1], v[i[m], 0]))
                for m in range(0, len(i) - 1, 3): k_ = i[min(m + 1, len(i) - 1)]; solid(*(E_[k_] + side[k_] * sg * .2 + (0, .1, 0)), 3.1, .62, .22, -math.atan2(v[k_, 1], v[k_, 0])); parapets.append(len(boxes) - 1) if kind >= 2 else None
                done(s)
    if kind == 0:                                                                    # the concrete barrier between the carriageways
        for a in range(0, n - 1, 60):
            b = min(n - 1, a + 60); i = np.arange(a, b + 1); o = p[a]; s = Site(*o, reach=2600.); rel = p[i] - o; f = side[i]
            for A, B in (((.31, .0), (.24, .10)), ((.24, .10), (.11, .82))):
                for sg in (-1, 1): strip(s, rel + f * sg * A[0] + (0, A[1], 0), rel + f * sg * B[0] + (0, B[1], 0), PAINT, (1.05, 1.05, 1.02), flip=sg < 0)
            strip(s, rel - f * .11 + (0, .82, 0), rel + f * .11 + (0, .82, 0), PAINT, (1.1, 1.1, 1.07), flip=True)
            for m in range(0, len(i) - 1, 3): k_ = i[min(m + 1, len(i) - 1)]; solid(*(p[k_] + (0, .4, 0)), 3.1, .45, .3, -math.atan2(v[k_, 1], v[k_, 0]))
            done(s)

for r in R:
    for q, a, b in r['spans']: (bridge if q == 'bridge' else tunnel)(r, a, b)
say('spans', len(chunks), total)
for r in R: guard(r)
say('guards', len(chunks), total)
from PIL import Image, ImageDraw, ImageFont
placed_ = []; lights = []; weak = []
def free(*a, **k): return True                                                     # the yards were laid out apart from each other; gradovi.py brings the real one
for part_ in ('dom', 'radovi', 'gradovi'): exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), part_ + '.py'), encoding='utf-8').read())
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ures.py'), encoding='utf-8').read())
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'slapovi.py'), encoding='utf-8').read())

def tight(v, i, chunks):
    """Sixteen bytes a corner: place and texture measured from the middle of the chunk, the normal folded into two bytes, and indices that count from the chunk's first corner."""
    out = np.zeros(len(v), np.dtype([('p', '<i2', 3), ('u', '<i2'), ('v', '<i2'), ('n', 'i1', 2), ('c', 'u1', 4)])); parts, box, first = [], [], 0; I16 = []
    for c in chunks:
        k = i[c['first']:c['first'] + c['count']].reshape(-1, 3); a, b = k.min(1), k.max(1); lo = 0
        while lo < len(k):                                                            # whatever reaches farther than two bytes can count is drawn in several goes
            m0, m1 = np.minimum.accumulate(a[lo:]), np.maximum.accumulate(b[lo:]); hi = lo + (int(np.argmax(m1 - m0 > 65500)) if (m1 - m0 > 65500).any() else len(k) - lo); parts.append((c, k[lo:hi], int(m0[hi - lo - 1]), int(m1[hi - lo - 1]))); lo = hi
    new = []
    for c, k, v0, v1 in parts:
        q = v[v0:v1 + 1]; lo, hi = q['p'].min(0).astype(float), q['p'].max(0).astype(float); half = float((hi - lo).max()) / 2; step = 2. ** (-9 if c['reach'] in (900., 5200., 9000.) else -10)
        # All corners lie on one lattice, so the pieces of a tunnel or a bridge meet without a hair between them.
        while (half + step) > step * 32767: step *= 2
        mid = np.round((lo + hi) / 2 / step) * step; size = step * 32767; t0, t1 = q['t'].min(0).astype(float), q['t'].max(0).astype(float); tm = (t0 + t1) / 2; ts = max(float((t1 - t0).max()) / 2, .001) * 1.0001
        box.append([*mid, size, *tm, ts, 0.]); new.append(dict(first=first, count=int(k.size), base=v0, centre=c['centre'], radius=c['radius'], reach=c['reach'])); I16.append((k - v0).astype(np.uint16).ravel()); first += int(k.size)
        o = out[v0:v1 + 1]; o['p'] = np.floor((q['p'].astype(float) - mid) / step + .5); o['u'], o['v'] = np.round((q['t'] - tm) / ts * 32767).T; n = q['n'][:, :3].astype(float); n /= np.maximum(np.abs(n).sum(1), 1e-9)[:, None]; f = np.where(n[:, 1:2] < 0, (1 - np.abs(n[:, [2, 0]])) * np.where(n[:, [0, 2]] >= 0, 1, -1), n[:, [0, 2]]); o['n'] = np.round(np.clip(f, -1, 1) * 127); o['c'] = q['c']
    return out, np.concatenate(I16), new, np.array(box, np.float32)
P = Pack(OUT, 'sites'); v = np.concatenate(V); i = np.concatenate(I).astype(np.uint32); v, i, chunks, frames_ = tight(v, i, chunks); i = np.r_[i, np.zeros(len(i) % 2, np.uint16)]; P.db.update(vertices=P.put(v), indices=P.put(i), frames=P.put(frames_), chunks=chunks, boxes=P.put(np.array(boxes, np.float32)), boxCount=len(boxes), weak=P.put(np.array(weak + [[k, 6] for k in parapets], np.uint32)), weakCount=len(weak) + len(parapets), finds=finds, lamps=lights, organ=ORGAN, stands=stands, services=services, spots=P.put(np.array(spots_, np.float32)), spotCount=len(spots_))
P.db.update(falls=falls, streams=P.put(reaches), streamCount=len(reaches), fallVertices=P.put(fallV), fallIndices=P.put(fallI), mist=P.put(mist), mistCount=len(mist))
src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/'); o = json.load(open(src + 'walls.json', encoding='utf-8')); raw = open(src + 'walls.bin', 'rb')      # the wall and roof scans, packed
for name in ('build', 'buildNormal'):
    t = o['textures'][name]; chains = []
    for lv in t['levels']:
        c = []
        for a, n in lv: raw.seek(a); c.append(raw.read(n))
        chains.append(c)
    if name == 'build': from bc import colour_chain, linear as lin; chains[7] = colour_chain(lin(sheet()).astype(np.float32), np.full((1024, 1024), .55, np.float32))
    if name == 'build': chains += [colour_chain(lin(natpisi(k_)).astype(np.float32), np.full((1024, 1024), .5, np.float32)) for k_ in (0, 1)]
    else: chains += [chains[7], chains[7]]
    P.texture(name, t['format'], t['w'], t['h'], chains, t['dim'])
P.close(); pads = [[*q, 0][:4] for q in pads]; json.dump(pads, open(W + '/pads.json', 'w')); say('sites', len(chunks), 'chunks', len(v), 'vertices', len(i) // 3, 'triangles', len(boxes), 'boxes', len(finds), 'places')
