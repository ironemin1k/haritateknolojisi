"""Level yards for everything that needs room: filling stations, hotels, clinics, works, workshops, car parks. Finds the places beside
the roads, levels the ground there and leaves it alone everywhere else. Race roads and their banks are never touched.
   py -3.12 tools/karta/dvorista.py WORK        after livada.py, before pack.py; may be run again. ground.npz, yards.json"""
import sys, os, json, math, shutil, numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import *
from places import TOWNS, spots
W = sys.argv[1]; keep = W + '/ground-before-yards.npz'
if not os.path.exists(keep) or os.path.getmtime(keep) < os.path.getmtime(W + '/spans.npz'): shutil.copy(W + '/ground.npz', keep)
G = np.load(keep); h = G['h'].astype(np.float32); h0 = h.copy(); lid = G['lid']; Q = np.load(W + '/samples.npy'); R = json.load(open(W + '/roads.json', encoding='utf-8')); S = spots(); LAKES = json.load(open(W + '/lakes.json', encoding='utf-8'))
old = np.array([bool(r.get('old')) for r in R])[Q[:, 8].astype(int)]; kind = np.array([r['kind'] for r in R])[Q[:, 8].astype(int)]; roads = cKDTree(Q[:, [0, 2]]); half = Q[:, 5]; race = cKDTree(Q[old][:, [0, 2]])
at = lambda x, z: ndi.map_coordinates(h0, [(np.atleast_1d(z) - Z0) / 2., (np.atleast_1d(x) - X0) / 2.], order=1, mode='nearest')
# The dam closes a gorge above the Cetina plain, beside the motorway: where its middle stands, which way the water lies, how high it stands.
DAM = dict(x=4832., z=-3168., way=1.31, level=290.35, a=172., b=132.); lake_ = dict(name='Peručko jezero', level=DAM['level'], x=round(DAM['x'] + math.cos(DAM['way']) * DAM['a'] * .97, 1), z=round(DAM['z'] + math.sin(DAM['way']) * DAM['a'] * .97, 1), a=round(DAM['a'] / 1.55, 1), b=round(DAM['b'] / 1.55, 1), yaw=DAM['way'])          # the water is a sheet half as wide again as the lake is said to be: the banks cut it
LAKES = [l for l in LAKES if l['name'] != lake_['name']] + [lake_]; json.dump(LAKES, open(W + '/lakes.json', 'w', encoding='utf-8'), ensure_ascii=False)
u_ = np.array([math.cos(DAM['way']), math.sin(DAM['way'])]); p_ = np.array([DAM['x'], DAM['z']]) - u_ * 34.; way_ = -u_; bed = [p_]
for _ in range(230):                                                                  # the river below it, always down, and a bed for it
    a0 = math.atan2(way_[1], way_[0]); c_ = min((float(at(bed[-1][0] + 7 * math.cos(a0 + b), bed[-1][1] + 7 * math.sin(a0 + b))[0]) + .6 * abs(b), a0 + b) for b in np.linspace(-1.2, 1.2, 17)); way_ = .62 * way_ + .38 * np.array([math.cos(c_[1]), math.sin(c_[1])]); way_ /= np.hypot(*way_); bed.append(bed[-1] + way_ * 2.)
bed = ndi.gaussian_filter1d(np.array(bed), 3., axis=0, mode='nearest'); near_road_ = roads.query(bed)[0] - 9.; stop_ = int(np.argmax(near_road_ < 0)) if (near_road_ < 0).any() else len(bed); bed = bed[:max(20, stop_)]; yb = np.minimum.accumulate(at(bed[:, 0], bed[:, 1])) - .9; DAM['river'] = np.column_stack([bed, yb]).round(2).tolist(); tree_ = cKDTree(bed)
i0, i1, j0, j1 = int((bed[:, 0].min() - 24 - X0) / 2), int((bed[:, 0].max() + 24 - X0) / 2), int((bed[:, 1].min() - 24 - Z0) / 2), int((bed[:, 1].max() + 24 - Z0) / 2); jj, ii = np.mgrid[j0:j1, i0:i1]; d_, k_ = tree_.query(np.column_stack([(X0 + 2. * ii).ravel(), (Z0 + 2. * jj).ravel()])); goal_ = yb[k_] - .5 + np.maximum(0., d_ - 3.4) * .42; part_ = h[j0:j1, i0:i1]; h[j0:j1, i0:i1] = np.where(d_.reshape(part_.shape) < 22, np.minimum(part_, np.maximum(goal_.reshape(part_.shape), part_ - 3.4)), part_)
json.dump(DAM, open(W + '/dam.json', 'w'))
taken = []                                                                            # x z a c yaw
def frame2(a, c, yaw, n=9): u, v = np.meshgrid(np.linspace(-a, a, n), np.linspace(-c, c, n)); ca, sa = math.cos(yaw), math.sin(yaw); return ca * u.ravel() + sa * v.ravel(), -sa * u.ravel() + ca * v.ravel()
def apart_(x, z, a, c, yaw, gap):
    for X, Z, A, C, Y in taken:
        if math.hypot(x - X, z - Z) > math.hypot(a, c) + math.hypot(A, C) + gap: continue
        ok = False
        for y in (yaw, Y):
            for e in ((math.cos(y), -math.sin(y)), (math.sin(y), math.cos(y))):
                ext = lambda aa, cc, yy: aa * abs(e[0] * math.cos(yy) - e[1] * math.sin(yy)) + cc * abs(e[0] * math.sin(yy) + e[1] * math.cos(yy)); ok |= abs((x - X) * e[0] + (z - Z) * e[1]) > ext(a, c, yaw) + ext(A, C, Y) + gap
        if not ok: return False
    return True
def find(what, near, r0, r1, a, c, kinds, most=9., tries=1, spread=300., sea=False, clear=None, town_free=True):
    """The best places beside a road between r0 and r1 metres from a point. The front, where the door is, looks at the road."""
    d = np.hypot(Q[:, 0] - near[0], Q[:, 2] - near[1]); ok = np.flatnonzero((d > r0) & (d < r1) & (Q[:, 10] == 0) & np.isin(kind, kinds) & ~old)[::3]; list_ = []
    for k in ok:
        q = Q[k]
        for sg in (-1, 1):
            off = q[5] + 1.3 + c; x, z = q[0] - q[4] * off * sg, q[2] + q[3] * off * sg; yaw = math.atan2(q[4] * sg, -q[3] * sg); ux, uz = frame2(a, c, yaw); X, Z = x + ux, z + uz; y = at(X, Z)
            if y.min() < 1.6 or np.ptp(y) > most or q[1] > 760.: continue
            dist, i = roads.query(np.column_stack([X, Z]), k=1); gap = dist - half[i]
            if gap.min() < .4: continue
            if race.query(np.column_stack([X, Z]))[0].min() < 26.: continue
            if any(math.hypot(x - l['x'], z - l['z']) < max(l['a'], l['b']) + 30 for l in LAKES): continue
            if town_free and any(math.hypot(x - S[t][0], z - S[t][1]) < v[5] * .55 + math.hypot(a, c) for t, v in TOWNS.items()): continue
            score = np.ptp(y) * 1.0 + abs(y.mean() - q[1]) * 1.6 + abs(q[7]) * 60 + (d[k] - r0) / (r1 - r0) * 3.
            if sea: score += 14. * (at(x - math.sin(yaw) * (c + 60), z - math.cos(yaw) * (c + 60))[0] > 0)      # the back looks at the water
            list_.append((score, x, z, yaw, q[1] + .06, k))
    list_.sort(key=lambda t: t[0]); out = []
    for t in list_:
        if len(out) >= tries: break
        if any(math.hypot(t[1] - o[1], t[2] - o[2]) < spread for o in out) or not apart_(t[1], t[2], a, c, t[3], 8.): continue
        out.append(t); taken.append((t[1], t[2], a, c, t[3])); yards.append(dict(what=what, x=round(t[1], 2), z=round(t[2], 2), yaw=round(t[3], 5), a=a, c=c, y=round(t[4], 3), road=R[int(Q[t[5], 8])]['name'], s=float(Q[t[5], 9] * 2.)))
    print(f'   {what:12} {len(out)} of {tries} from {len(list_)}', [(round(o[0], 1), round(o[1]), round(o[2])) for o in out], flush=True); return out
yards = []; MAIN = ['magistrala', 'cesta', 'brza']; ANY = MAIN + ['planinska']
# ---- the industrial quarters come first: they are what the story needs
find('sanayi', S['split'], 350, 2600, 78., 44., MAIN, 10.); find('sanayi', S['korenica'], 200, 2600, 78., 44., ANY, 10.); find('sanayi', S['imotski'], 250, 3000, 78., 44., ANY, 10.); find('sanayi', S['dubrovnik'], 300, 2800, 78., 44., MAIN + ['planinska'], 12.)
find('cement', S['kastela'], 250, 2600, 62., 42., MAIN, 11.); find('bolnica', S['split'], 250, 1900, 40., 30., MAIN, 9.)
for t in ('makarska', 'dubrovnik', 'sinj'): find('klinika', S[t], 180, 1300, 24., 19., ANY, 8.)
for t, n in (('makarska', 1), ('bol', 1), ('hvar', 1), ('dubrovnik', 1), ('baska', 1), ('split', 1), ('novalja', 1)): find('hotel', S[t], 100, 1700, 27., 20., ANY, 13., n, 300., True)
for t in ('split', 'makarska', 'dubrovnik', 'sinj', 'imotski', 'karlobag', 'korenica', 'supetar', 'hvar', 'pag', 'motovun', 'omis'): find('benzin', S[t], 200, 2600, 21., 14., MAIN + ['planinska'], 6.)
for t in ('split', 'sinj', 'makarska', 'dubrovnik', 'kastela'): find('trgovina', S[t], 180, 1700, 27., 23., ANY, 8.)
for t in ('split', 'split', 'dubrovnik', 'makarska', 'hvar', 'motovun', 'omis', 'pag', 'supetar', 'bol'): find('parking', S[t], 70, 900, 19., 11., ANY, 6., town_free=False)
for i, (t, r) in enumerate((('sinj', 2800), ('imotski', 3000), ('supetar', 3600), ('jelsa', 3600), ('pag', 3600), ('motovun', 3000), ('korenica', 3400), ('omis', 3600), ('starigrad', 3400), ('karlobag', 3600), ('novalja', 3200), ('sinj', 4200))): find('hala', S[t], 300, r, 17., 13., ANY, 6.)
for t in ('sinj', 'split'): find('trafo', S[t], 700, 5200, 18., 13., ANY, 6.)
for t in ('sinj', 'split', 'makarska', 'korenica', 'imotski'): find('skola', S[t], 130, 1300, 30., 22., ANY, 8.)
# ---- the ground
jj, ii = np.mgrid[0:h.shape[0], 0:h.shape[1]] if False else (None, None)
for y in yards:
    r = math.hypot(y['a'], y['c']) + 34.; i0, i1, j0, j1 = int((y['x'] - r - X0) / 2), int((y['x'] + r - X0) / 2) + 1, int((y['z'] - r - Z0) / 2), int((y['z'] + r - Z0) / 2) + 1; i0, j0 = max(0, i0), max(0, j0); jj, ii = np.mgrid[j0:j1, i0:i1]; X, Z = X0 + 2. * ii, Z0 + 2. * jj; ca, sa = math.cos(y['yaw']), math.sin(y['yaw']); dx, dz = X - y['x'], Z - y['z']
    u, v = ca * dx - sa * dz, sa * dx + ca * dz; out = np.hypot(np.maximum(np.abs(u) - y['a'] - 1.2, 0), np.maximum(np.abs(v) - y['c'] - 1.2, 0)); part = h[j0:j1, i0:i1]; lift = np.abs(part - y['y']); reach = np.clip(5. + 2.1 * lift, 6., 32.); w = 1 - smooth(0., 1., out / reach)
    d, k = roads.query(np.column_stack([X.ravel(), Z.ravel()]), distance_upper_bound=16.); k = np.minimum(k, len(Q) - 1); free = np.where(np.isfinite(d), smooth(1.2, 5., d - half[k]), 1.).reshape(X.shape); inside = (np.abs(u) < y['a'] + 1.2) & (np.abs(v) < y['c'] + 1.2)
    free = np.where(inside, np.where(np.isfinite(d), smooth(.6, 2.6, d - half[k]), 1.).reshape(X.shape), free); far_ = smooth(12., 26., race.query(np.column_stack([X.ravel(), Z.ravel()]), distance_upper_bound=40.)[0].reshape(X.shape).clip(0, 60)); h[j0:j1, i0:i1] = part + (y['y'] - part) * w * free * far_
    y['steps'] = round(float(np.abs(at(y['x'], y['z'])[0] - y['y'])), 2)
np.savez(W + '/ground.npz', h=h, lid=lid); json.dump(yards, open(W + '/yards.json', 'w')); moved = np.abs(h - h0) > .05; print('yards', len(yards), 'moved', round(moved.sum() * 4 / 1e4, 1), 'ha, most', round(float(np.abs(h - h0).max()), 1), 'm; under race roads', round(float(np.abs((h - h0)[((Q[old][:, 2] - Z0) / 2).round().astype(int), ((Q[old][:, 0] - X0) / 2).round().astype(int)]).max()), 3))
