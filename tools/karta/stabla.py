"""Trees with the bones of real ones. The trees of drvo.py grew by rule, and from a car they looked it: every bough a plate, every crown a cone. Here trunk, boughs and
the place of every shoot come from trees that somebody modelled after life (Poly Haven, CC0: pine, fir, three wind-bent island trees, a jacaranda, a young ash, a karree),
made light enough for a game. Pines and firs also keep their own needles; the broad-leaved ones wear the photographed leaves of lisce.py, for their own species is not to be had.

Three meshes to a tree instead of two. From close by every sprig is a card of its own, folded along its stem, some forty thousand triangles; then bunches, photographed from
the near mesh, some six thousand; then larger bunches, some fifteen hundred; then the picture of daleke.py. Runs after lisce.py and before daleke.py, as often as you like.
   py -3.12 tools/karta/stabla.py bin/data/wild [SCANS] [LEAVES] [PICTURES]"""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import hashlib, json, math, os, sys, time, urllib.request
import numpy as np
import cv2
from numba import njit
from scipy.spatial import cKDTree
from bc import colour_chain, linear, normal_chain, srgb
from krosnje import light, sphere
from store import Pack
import lisce
from lisce import VERTEX, unit

START = time.time()
def say(*a): print(f'{time.time() - START:6.1f}', *a, flush=True)
SIZE, TILE, SMALL = 2048, 256, 128

# scan: wood, and what carries the leaves. sprig: every part is one leaf; copies: the whole run of parts that comes again and again is one shoot of needles.
SCANS = {
    'pine_tree_01': dict(leaf='twig', how='copies'), 'fir_tree_01': dict(leaf='twig', how='copies'), 'island_tree_01': dict(leaf='leaves', how='sprig'), 'island_tree_02': dict(leaf='leaves', how='sprig'),
    'island_tree_03': dict(leaf='leaves', how='sprig'), 'jacaranda_tree': dict(leaf='leaves', how='sprig'), 'tree_small_02': dict(leaf='leaves', how='sprig'), 'searsia_burchellii': dict(leaf='leaves', how='sprig')}
SINK = {'pine_tree_01': .16, 'fir_tree_01': .16, 'island_tree_01': .06, 'island_tree_02': .06, 'island_tree_03': .10, 'jacaranda_tree': .08, 'tree_small_02': .04, 'searsia_burchellii': .03}
# barks of their own: which material of which scan. They follow the six of the old pack.
BARKS = [('pine_tree_01', 'trunk_a'), ('pine_tree_01', 'trunk_b'), ('pine_tree_01', 'bark'), ('fir_tree_01', 'trunk_a'), ('fir_tree_01', 'trunk_b'), ('fir_tree_01', 'bark'), ('island_tree_01', 'island_tree_01'), ('island_tree_02', 'island_tree_02'),
         ('island_tree_03', 'island_tree_03'), ('jacaranda_tree', 'trunk'), ('tree_small_02', 'trunk'), ('searsia_burchellii', 'searsia_burchellii'), ('jacaranda_tree', 'branches'), ('tree_small_02', 'branches'), ('island_tree_01', 'branches'), ('jacaranda_tree', 'trunk', 'grey'), ('jacaranda_tree', 'branches', 'grey')]          # grey: the same bark as a beech has it, pale and nearly without colour
PLAIN = {'searsia_burchellii': (.82, .45)}          # where in such a picture there is bark and nothing else
OLDBARKS = 6
# Trunks were scanned with the moss and the litter round their foot. These wear a bark that closes on itself instead: metres of one turn of the picture, and whose it is.
SLEEVE = {'pine_tree_01': 2., 'fir_tree_01': 1.1}
CROWN = 2048          # the far pictures of a tree, eight by eight on a sheet of this size. 1024 gives back 200 MB and blurs the woods
# layer of leaves: the trees that wear it. tree: scan, which of its trees, height and width in metres as it stands in the wood, mirrored or not.
# sprigs: how many, how long in metres, how wide for their length. None: needles of the scan itself.
LAYERS = {
    'beech': dict(skin=('grey',), layer=5, sprig=(.38, .78), trees={'beech1': ('jacaranda_tree', 0, 22.4, 13.6, 0, 17000), 'beech2': ('jacaranda_tree', 0, 17.9, 12.6, 1, 15000)}),
    'oak': dict(full=1.12, layer=6, sprig=(.34, .84), trees={'oak2': ('tree_small_02', 0, 10.4, 10.6, 1, 24000, (115, .84), (235, .66)), 'walnut': ('jacaranda_tree', 0, 15.6, 15.6, 1, 26000, (140, .78))}),
    'holm': dict(full=1.12, wear=(1.26, 1.34, 1.02), layer=7, sprig=(.24, .72), trees={'lucida2': ('searsia_burchellii', 2, 1.75, 2.2, 1, 5000), 'oak1': ('jacaranda_tree', 0, 11.4, 11.8, 1, 26000, (105, .80), (230, .60)), 'fir2': ('island_tree_03', 0, 6.4, 7.2, 0, 11000), 'heath1': ('searsia_burchellii', 1, 2.0, 2.7, 0, 5200), 'heath2': ('searsia_burchellii', 2, 1.15, 1.9, 1, 3000)}),
    'olive': dict(wear=(.80, .80, .84), layer=8, sprig=(.26, .62), trees={'olive1': ('island_tree_01', 0, 5.9, 6.4, 0, 12000), 'olive2': ('island_tree_02', 0, 4.9, 6.2, 1, 11000)}),
    'poplar': dict(wear=(.72, .74, .80), layer=9, sprig=(.30, .84), trees={'poplar': ('jacaranda_tree', 0, 22.5, 8.4, 0, 14000)}),
    'ash': dict(wear=(.80, .80, .86), layer=10, sprig=(.42, .80, 1.55), trees={'ash': ('tree_small_02', 0, 12.4, 9.4, 0, 9000)}),
    'aleppo': dict(full=1.28, stout=.075, wear=(1.38, 1.54, .92), layer=11, trees={'stonepine1': ('pine_tree_01', 0, 14.4, 9.2, 0, 0), 'stonepine2': ('pine_tree_01', 1, 11.6, 8.8, 0, 0), 'stonepine3': ('pine_tree_01', 2, 17.1, 9.6, 1, 0)}, tint=(1.22, 1.20, .92)),
    'black': dict(full=1.28, stout=.075, wear=(1.20, 1.36, .86), layer=12, trees={'pine1': ('pine_tree_01', 0, 20.6, 8.2, 1, 0), 'pine3': ('pine_tree_01', 2, 17.8, 7.8, 0, 0), 'fir1': ('pine_tree_01', 1, 19.4, 9.8, 1, 0), 'larch1': ('pine_tree_01', 1, 12.1, 7.4, 0, 0), 'larch2': ('pine_tree_01', 2, 9.9, 6.0, 1, 0), 'mugo1': ('pine_tree_01', 1, 2.6, 4.4, 0, 0), 'mugo2': ('pine_tree_01', 0, 1.9, 3.2, 1, 0)}),
    'fir': dict(full=1.16, stout=.09, wear=(.92, 1.00, .68), layer=19, trees={'spruce1': ('fir_tree_01', 0, 23.4, 8.4, 0, 0), 'spruce2': ('fir_tree_01', 1, 18.4, 8.0, 0, 0), 'spruce3': ('fir_tree_01', 0, 26.5, 9.6, 1, 0), 'spruce4': ('fir_tree_01', 2, 8.0, 4.0, 0, 0)}),
    'mastic': dict(layer=15, sprig=(.26, .80, 1.7), trees={'burch1': ('searsia_burchellii', 0, 2.5, 4.5, 0, 9000), 'burch2': ('searsia_burchellii', 1, 1.9, 3.7, 1, 7000), 'lucida1': ('searsia_burchellii', 2, 2.4, 2.5, 0, 6000)})}


# ---------------------------------------------------------------- the scans
def fetch(name, folder):
    """A model with its pictures, every file checked against the sum Poly Haven gives for it."""
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'asset-fetch/1.0'}), timeout=600)
    base = Path(folder) / name; base.mkdir(parents=True, exist_ok=True); note = base / 'files.json'
    if not note.exists(): note.write_bytes(get('https://api.polyhaven.com/files/' + name).read())
    d = json.loads(note.read_bytes()); x = d['gltf']['2k']['gltf']; todo = [(name + '.gltf', x)] + list(x['include'].items())
    for k in d:
        if 'alpha' in k.lower() and '2k' in d[k] and 'png' in d[k]['2k']: todo.append((f'textures/{k}.png', d[k]['2k']['png']))
    def one(job):
        rel, e = job; path = base / rel
        if '..' in rel or not e['url'].startswith('https://dl.polyhaven.org/'): raise SystemExit('Beklenmeyen adres: ' + e['url'])
        if path.exists() and path.stat().st_size == e['size']: return
        path.parent.mkdir(parents=True, exist_ok=True); part = path.with_suffix(path.suffix + '.part'); h = hashlib.md5()
        with get(e['url']) as r, open(part, 'wb') as f:
            while (b := r.read(1 << 20)): f.write(b); h.update(b)
        if h.hexdigest() != e['md5']: raise SystemExit('İndirilen dosya hatalı, tekrar çalıştırın: ' + rel)
        part.replace(path)
        if e['size'] > 3e7: say('indirildi', name, rel, round(e['size'] / 1e6), 'MB')
    with ThreadPoolExecutor(6) as crew: list(crew.map(one, todo))
    return base / (name + '.gltf')


def load(name, folder, which=None):
    """Every tree of a scan as a list of its materials: corners, normals, places in the picture, triangles."""
    path = Path(folder) / name / (name + '.gltf'); g = json.loads(path.read_bytes()); buf = [np.memmap(path.parent / b['uri'], np.uint8, 'r') for b in g['buffers']]; kinds = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: 'u1'}; many = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
    def read(i): a = g['accessors'][i]; v = g['bufferViews'][a['bufferView']]; o = v.get('byteOffset', 0) + a.get('byteOffset', 0); n = many[a['type']]; t = np.dtype(kinds[a['componentType']]); return np.frombuffer(buf[v['buffer']][o:o + a['count'] * n * t.itemsize], t).reshape(-1, n)
    trees = []
    for nd in (n for n in g['nodes'] if 'mesh' in n):
        x, y, z, w = nd.get('rotation', [0, 0, 0, 1]); R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]); S, T = np.array(nd.get('scale', [1, 1, 1])), np.array(nd.get('translation', [0, 0, 0])); out = []
        if which is not None and len(trees) != which: trees.append(None); continue
        for p in g['meshes'][nd['mesh']]['primitives']:
            a = p['attributes']; m = g['materials'][p['material']]; im = m['pbrMetallicRoughness'].get('baseColorTexture'); nm = m.get('normalTexture'); tr = (im or {}).get('extensions', {}).get('KHR_texture_transform', {}); uv = read(a[next(k for k in a if k.startswith('TEXCOORD'))]) if any(k.startswith('TEXCOORD') for k in a) else np.zeros((g['accessors'][a['POSITION']]['count'], 2), np.float32)
            pic = lambda q: str(path.parent / g['images'][g['textures'][q['index']]['source']]['uri']) if q else None
            out.append(dict(mat=m['name'], P=((read(a['POSITION']) * S) @ R.T + T).astype(np.float64), N=(read(a['NORMAL']) @ R.T).astype(np.float32), uv=(uv * np.array(tr.get('scale', [1, 1])) + np.array(tr.get('offset', [0, 0]))).astype(np.float32), I=read(p['indices']).reshape(-1, 3).astype(np.int64), colour=pic(im), slope=pic(nm)))
        trees.append(out)
    return trees


def pieces(m):
    """Where in a joined mesh each loose part begins, and which parts are the same as another."""
    lo, hi = m['I'].min(1), m['I'].max(1); o = np.argsort(lo, kind='stable'); l, h = lo[o], np.maximum.accumulate(hi[o]); st = np.r_[0, l[np.flatnonzero(l[1:] > h[:-1]) + 1], len(m['P'])]
    uv = np.round(m['uv'] * 4096).astype(np.int64); n = np.diff(st); at = np.arange(len(uv)) - np.repeat(st[:-1], n); q = ((uv[:, 0] * 73856093) ^ (uv[:, 1] * 19349663)) * (2 * at + 1) % 1000000007; return st, np.unique(np.c_[n, np.add.reduceat(q, st[:-1])], axis=0, return_inverse=True)[1].ravel()


def copies(kind, w=10):
    """Cut the run of parts into the few shoots it repeats: (first part, how many, which shoot)."""
    n, p, known, out = len(kind), 0, [], []
    while p < n:
        hit = next((t for t, s in enumerate(known) if p + len(s) <= n and np.array_equal(kind[p:p + len(s)], s)), None)
        if hit is None:
            k = min(w, n - p); q = np.flatnonzero(np.all(np.lib.stride_tricks.sliding_window_view(kind, k) == kind[p:p + k], 1)); q = q[q > p]; ext = []
            if not len(q): break
            for j in q[:400]: m = min(n - j, j - p); d = np.flatnonzero(kind[p:p + m] != kind[j:j + m]); ext.append(int(d[0]) if len(d) else m)
            u, c = np.unique(ext, return_counts=True); ok = c >= max(2, .08 * len(ext)); known.append(kind[p:p + int(u[ok][0] if ok.any() else u[0])]); hit = len(known) - 1
        out.append((p, len(known[hit]), hit)); p += len(known[hit])
    return out


# ---------------------------------------------------------------- lighter wood
@njit(cache=True)
def _collapse(P, I, free, goal):
    """Half-edge collapses by quadric error. Corners on a seam or a rim stay where they are, so the picture stays where it is."""
    n, m = len(P), len(I); alive = np.ones(m, np.bool_); Q = np.zeros((n, 10)); left = m
    for f in range(m):
        a, b, c = P[I[f, 0]], P[I[f, 1]], P[I[f, 2]]; u, v = b - a, c - a; x, y, z = u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]; l = math.sqrt(x * x + y * y + z * z)
        if l < 1e-14: alive[f] = False; left -= 1; continue
        w = l; x, y, z = x / l, y / l, z / l; d = -(x * a[0] + y * a[1] + z * a[2]); q = np.array([x * x, x * y, x * z, x * d, y * y, y * z, y * d, z * z, z * d, d * d]) * w
        for k in range(3): Q[I[f, k]] += q
    for turn in range(60):
        if left <= goal: break
        start = np.zeros(n + 1, np.int64)
        for f in range(m):
            if alive[f]:
                for k in range(3): start[I[f, k] + 1] += 1
        for k in range(n): start[k + 1] += start[k]
        at, item = start.copy(), np.zeros(start[n], np.int64)
        for f in range(m):
            if alive[f]:
                for k in range(3): item[at[I[f, k]]] = f; at[I[f, k]] += 1
        best, to = np.full(n, 1e30), np.full(n, -1)
        for u in range(n):
            if not free[u] or start[u] == start[u + 1]: continue
            for s in range(start[u], start[u + 1]):
                f = item[s]
                for k in range(3):
                    v = I[f, k]
                    if v == u: continue
                    q = Q[u] + Q[v]; x, y, z = P[v]; e = q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z + 2 * q[6] * y + q[7] * z * z + 2 * q[8] * z + q[9]; d = P[u] - P[v]; e = abs(e) + 1e-7 * (d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
                    if e < best[u]: best[u] = e; to[u] = v
        order = np.argsort(best); busy = np.zeros(n, np.bool_); done = 0; most = max(64, int((left - goal) * .55))
        for u in order:
            if best[u] > 1e29 or left <= goal or done > most: break
            v = to[u]
            if busy[u] or busy[v]: continue
            good = True
            for s in range(start[u], start[u + 1]):
                f = item[s]
                if not alive[f]: continue
                a, b, c = I[f, 0], I[f, 1], I[f, 2]
                if busy[a] or busy[b] or busy[c]: good = False; break
                if a == v or b == v or c == v: continue
                p0, p1, p2 = P[a], P[b], P[c]; o = np.cross(p1 - p0, p2 - p0); p0, p1, p2 = P[v if a == u else a], P[v if b == u else b], P[v if c == u else c]; w = np.cross(p1 - p0, p2 - p0); lo, lw = math.sqrt((o * o).sum()), math.sqrt((w * w).sum())
                if lw < 1e-12 or (o * w).sum() < .25 * lo * lw: good = False; break
            if not good: continue
            for s in range(start[u], start[u + 1]):
                f = item[s]
                if not alive[f]: continue
                for k in range(3): busy[I[f, k]] = True
                if I[f, 0] == v or I[f, 1] == v or I[f, 2] == v: alive[f] = False; left -= 1
                else:
                    for k in range(3):
                        if I[f, k] == u: I[f, k] = v
            Q[v] += Q[u]; done += 1
        if done < min(8, 1 + m // 200): break
    return I[alive]


def thin(m, goal):
    """Fewer triangles for a trunk, its picture kept in place."""
    k = np.unique(np.c_[np.round(m['P'] * 2e4), np.round(m['uv'] * 8192)].astype(np.int64), axis=0, return_index=True, return_inverse=True); P, uv, N = m['P'][k[1]], m['uv'][k[1]], m['N'][k[1]]; I = k[2].ravel()[m['I']]; I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
    _, place, twin = np.unique(np.round(P * 2e4).astype(np.int64), axis=0, return_inverse=True, return_counts=True); free = twin[place.ravel()] == 1          # twigs are tubes with open ends, and may shrink
    I = _collapse(P, I.copy(), free, goal); u, I = np.unique(I, return_inverse=True); return P[u], N[u], uv[u], I.reshape(-1, 3)


def rough(m, goal):
    """The same for thin boughs and for afar: seams may go, and the picture is laid on again from the nearest old corner."""
    if len(m['I']) <= goal: return m['P'], m['N'], m['uv'], m['I']
    _, a, b = np.unique(np.round(m['P'] * 2e4).astype(np.int64), axis=0, return_index=True, return_inverse=True); P, I = m['P'][a], b.ravel()[m['I']]; I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]; I = _collapse(P, I.copy(), np.ones(len(P), np.bool_), goal); u, I = np.unique(I, return_inverse=True); return P[u], m['N'][a][u], m['uv'][a][u], I.reshape(-1, 3)


# ---------------------------------------------------------------- cards
@njit(cache=True, nogil=True)
def paint(S, T, F, pic, zb, C, N):
    """Nearest triangle of every pixel. S: x, y in pixels, nearness. T: place in the picture in pixels. F: the three axes of each triangle as the eye has them. pic: colour, cover, slope."""
    h, w = zb.shape; ph, pw = pic.shape[:2]
    for f in range(len(S)):
        x0, y0, z0 = S[f, 0, 0], S[f, 0, 1], S[f, 0, 2]; x1, y1, z1 = S[f, 1, 0], S[f, 1, 1], S[f, 1, 2]; x2, y2, z2 = S[f, 2, 0], S[f, 2, 1], S[f, 2, 2]; A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(A) < 1e-9: continue
        sign = -1. if F[f, 2, 2] < 0 else 1.
        for y in range(max(0, int(np.floor(min(y0, y1, y2)))), min(h - 1, int(np.ceil(max(y0, y1, y2)))) + 1):
            for x in range(max(0, int(np.floor(min(x0, x1, x2)))), min(w - 1, int(np.ceil(max(x0, x1, x2)))) + 1):
                px, py = x + .5, y + .5; u = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / A; v = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / A
                if u < 0 or v < 0 or u + v > 1: continue
                z = z0 + u * (z1 - z0) + v * (z2 - z0)
                if z <= zb[y, x]: continue
                j = int(T[f, 0, 0] + u * (T[f, 1, 0] - T[f, 0, 0]) + v * (T[f, 2, 0] - T[f, 0, 0])) % pw; i = int(T[f, 0, 1] + u * (T[f, 1, 1] - T[f, 0, 1]) + v * (T[f, 2, 1] - T[f, 0, 1])) % ph
                if pic[i, j, 3] < .42: continue
                zb[y, x] = z; l = 0.
                for e in range(3): C[y, x, e] = pic[i, j, e]; g = (F[f, 0, e] * pic[i, j, 4] + F[f, 1, e] * pic[i, j, 5] + F[f, 2, e] * pic[i, j, 6]) * sign; N[y, x, e] = g; l += g * g
                l = 1 / max(1e-6, np.sqrt(l))
                for e in range(3): N[y, x, e] *= l


def frames(P, uv, I):
    """The axes of every triangle: along the picture, up the picture, out of it."""
    a, b = P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]; s, t = uv[I[:, 1]] - uv[I[:, 0]], uv[I[:, 2]] - uv[I[:, 0]]; d = s[:, 0] * t[:, 1] - t[:, 0] * s[:, 1]; d = np.where(np.abs(d) < 1e-12, 1e-12, d)[:, None]
    x = unit((a * t[:, 1:] - b * s[:, 1:]) / d); y = -unit((b * s[:, :1] - a * t[:, :1]) / d); n = unit(np.cross(a, b)); return np.stack([x, y, n * np.where((np.cross(x, y) * n).sum(1) < 0, -1, 1)[:, None]], 1)


def take(groups, eye, centre, half, px, ss):
    """A picture of some triangles, the eye far off along the third of its axes. groups: corners of triangles, places in the picture, axes, picture."""
    W, H = px[0] * ss, px[1] * ss; zb = np.full((H, W), -1e9, np.float32); C, N = np.zeros((H, W, 3), np.float32), np.zeros((H, W, 3), np.float32)
    for p, t, f, pic in groups: q = (p - centre) @ eye.T; paint(np.stack([(q[..., 0] / half[0] * .5 + .5) * W, (.5 - q[..., 1] / half[1] * .5) * H, q[..., 2]], -1).astype(np.float32), t.astype(np.float32), (f @ eye.T).astype(np.float32), pic, zb, C, N)
    m = (zb > -1e8).astype(np.float32); z = np.where(m > 0, zb, 0); shade = np.ones_like(z); step = 2 * half[0] / W
    # What lies under other leaves stands in their shade. Without this a bunch is a heap of stickers.
    for reach, depth in ((.012, .012), (.05, .05)): s = float(np.clip(reach / step, .8, 24)); near = cv2.GaussianBlur(z * m, (0, 0), s) / np.maximum(cv2.GaussianBlur(m, (0, 0), s), 1e-3); shade *= np.exp(-.42 * np.clip((near - z) / depth, -.35, 2.6))
    C *= np.clip(shade, .30, 1.2)[..., None]; down = lambda v: v.reshape(px[1], ss, px[0], ss, -1).mean((1, 3)); return down(C * m[..., None]), down(N * m[..., None]), down(m[..., None])[..., 0]


class Sheet:
    """A layer of leaves as it fills: the upper half in squares of 256 pixels for the sprigs, the lower in squares of 128 for the bunches."""
    def __init__(self): self.c, self.n, self.a, self.big, self.small = np.zeros((SIZE, SIZE, 3), np.float32), np.zeros((SIZE, SIZE, 3), np.float32), np.zeros((SIZE, SIZE), np.float32), 0, 0
    def add(self, shot, size):
        c, n, a = shot
        if size == TILE: k = self.big; self.big += 1; x, y = TILE * (k % 8), TILE * (k // 8); assert k < 32
        else: k = self.small; self.small += 1; x, y = SMALL * (k % 16), 1024 + SMALL * (k // 16); assert k < 128
        self.c[y:y + size, x:x + size], self.n[y:y + size, x:x + size], self.a[y:y + size, x:x + size] = c, n, a; return x, y, size
    def picture(self): a = np.maximum(self.a, 1e-3)[..., None]; return np.dstack([self.c / a, self.a, np.where(self.a[..., None] > .02, unit(self.n), (0, 0, 1.))]).astype(np.float32)


class Cards:
    """The cards of one mesh. All of them have the same number of corners."""
    FLAT, FOLDED = np.array([[0, 2, 1], [0, 3, 2]]), np.array([[0, 2, 1], [0, 5, 2], [5, 3, 2], [5, 4, 3]])
    def __init__(self): self.P, self.T, self.N, self.own, self.group, self.fill = [], [], [], [], [], []
    def add(self, c, x, y, box, normal, own, group, fold=None, fill=.5):
        """Middle c, half axes x and y (y up the picture), places (x, y, size) in the sheet. fold lifts the two long sides."""
        b = np.asarray(box, np.float64); u0, u1, v0, v1 = b[:, 0] + 1.5, b[:, 0] + b[:, 2] - 1.5, b[:, 1] + 1.5, b[:, 1] + b[:, 2] - 1.5
        if fold is None: self.P.append(np.stack([c - x + y, c + x + y, c + x - y, c - x - y], 1)); self.T.append(np.stack([np.c_[u0, v0], np.c_[u1, v0], np.c_[u1, v1], np.c_[u0, v1]], 1))
        else: n = unit(np.cross(x, y)) * (np.linalg.norm(y, axis=1) * fold)[:, None]; m = (v0 + v1) / 2; self.P.append(np.stack([c - x + y + n, c + x + y + n, c + x, c + x - y + n, c - x - y + n, c - x], 1)); self.T.append(np.stack([np.c_[u0, v0], np.c_[u1, v0], np.c_[u1, m], np.c_[u1, v1], np.c_[u0, v1], np.c_[u0, m]], 1))
        self.N.append(normal); self.own.append(own); self.group.append(group); self.fill.append(np.full(len(c), fill))
    def done(self):
        for k in ('P', 'T', 'N', 'own', 'group', 'fill'): setattr(self, k, np.concatenate(getattr(self, k)))
        self.cell = self.FLAT if self.P.shape[1] == 4 else self.FOLDED; return self
    def triangles(self): n, m = self.P.shape[:2]; return (self.cell[None] + m * np.arange(n)[:, None, None]).reshape(-1, 3)


# ---------------------------------------------------------------- one tree
def sprigs(kind, leaves, long, wide, sheet, grow=1., count=24):
    """Small shoots with the leaves of one species, seen from above: foot on the left, tip on the right. grow: how much larger they are made than worn, for leaves of many leaflets."""
    long *= grow
    q = dict(lisce.SPECIES[kind]); pictures = lisce.cut(q['cut'], leaves, q.get('lobes', False), q.get('only')); keep = lisce.SPECIES[kind]; q['shoots'] = 2 if long < .3 else 3; lisce.SPECIES[kind] = q; boxes = []
    try:
        for k in range(count):
            hl, hw, ss = long / 2, long * wide / 2, 4; z = lisce.spray(kind, pictures, hl, hw, 900 + k, False); W = TILE * ss; eye = np.eye(3)
            seen = lambda p: np.stack([(p[..., 0] / hl / 1.04 * .5 + .5) * W, (.5 - p[..., 1] / hw / 1.04 * .5) * W, p[..., 2]], -1).astype(np.float32); zb = np.full((W, W), -1e9, np.float32); C, N = np.zeros((W, W, 3), np.float32), np.zeros((W, W, 3), np.float32); P, T, K, tone, F = (np.array(v, np.float32) for v in (z.p, z.t, z.k, z.c, z.n)); top = 512
            while top > 32 and top > q['size'] * W / (2 * hw) * 1.5: top //= 2
            pics = np.stack([cv2.resize(p[0], (top, top), interpolation=cv2.INTER_AREA) for p in pictures]); lisce.paint(seen(P), T, K.astype(np.int64), tone, F, pics, q['back'], False, zb, C, N)
            WP, WN = lisce.bark([(p, np.asarray(r) * .55) for p, r in z.wood]); lisce.paint(seen(WP), np.zeros((len(WP), 3, 2), np.float32), np.zeros(len(WP), np.int64), np.full((len(WP), 3), (.115, .088, .060), np.float32), np.repeat(WN[:, None], 3, 1).astype(np.float32), pics, 1., True, zb, C, N)
            m = (zb > -1e8).astype(np.float32); h = np.where(m > 0, zb, 0); shade = np.ones_like(h); px = 2 * hl / W
            for reach, depth in ((.010, .010), (.03, .03)): s = max(.8, reach / px); near = cv2.GaussianBlur(h * m, (0, 0), s) / np.maximum(cv2.GaussianBlur(m, (0, 0), s), 1e-3); shade *= np.exp(-.5 * np.clip((near - h) / depth, -.35, 3.))
            C *= np.clip(shade, .28, 1.25)[..., None]; down = lambda v: v.reshape(TILE, ss, TILE, ss, -1).mean((1, 3)); boxes.append(sheet.add((down(C * m[..., None]), down(N * m[..., None]), down(m[..., None])[..., 0]), TILE))
    finally: lisce.SPECIES[kind] = keep
    return np.array(boxes)


def read(path, scale=1): im = cv2.imread(path, cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 255; return im if scale == 1 else cv2.resize(im, None, fx=1 / scale, fy=1 / scale, interpolation=cv2.INTER_AREA)


def shoots(tree, mat, sheet, tint, store):
    """The needles of a scan: each of its few shoots photographed from three sides and from the tip, and where all its copies stand."""
    m = next(p for p in tree if mat in p['mat']); st, kind = pieces(m); cut = copies(kind); tri = np.searchsorted(st, m['I'][:, 0], side='right') - 1; first = np.searchsorted(tri, np.arange(len(st))) if np.all(np.diff(tri) >= 0) else None
    if first is None: o = np.argsort(tri, kind='stable'); m['I'] = m['I'][o]; first = np.searchsorted(tri[o], np.arange(len(st)))
    out = []
    for w in sorted({k for _, _, k in cut}):
        sig = tuple(kind[cut[[c[2] for c in cut].index(w)][0]:][:cut[[c[2] for c in cut].index(w)][1]]); rows = [c for c in cut if c[2] == w]; a, n, _ = rows[0]; v0, v1 = st[a], st[a + n]; R = m['P'][v0:v1]; key = (m['colour'], len(R), int(np.round(m['uv'][v0:v1].sum() * 1000)))
        if key not in store:
            c = R.mean(0); _, _, ax = np.linalg.svd(R[::7] - c, full_matrices=False); ax[2] = np.cross(ax[0], ax[1]); q = (R - c) @ ax.T; mid = (q.min(0) + q.max(0)) / 2; c = c + mid @ ax; q = q - mid; I = m['I'][first[a]:first[a + n]] - v0
            if 'pic' not in store: h = read(m['colour']); g = read(m['slope']) * 2 - 1; store['pic'] = np.dstack([linear(h) * np.array(tint), np.ones(h.shape[:2]), g]).astype(np.float32)
            pic = store['pic']; uv = m['uv'][v0:v1]; F = frames(R, uv, I); ph, pw = pic.shape[:2]; group = [(R[I], (uv[I] * np.array([pw, ph])), F, pic)]; views = []
            for k in range(4):
                t = k * math.pi / 3; eye = np.stack([ax[0], ax[1] * math.cos(t) + ax[2] * math.sin(t), ax[2] * math.cos(t) - ax[1] * math.sin(t)]) if k < 3 else np.stack([ax[1], ax[2], ax[0]]); e = np.percentile(np.abs((R - c) @ eye.T), 99.7, axis=0)[:2] * 1.03
                views.append((sheet.add(take(group, eye, c, e, (TILE, TILE), 4), TILE), eye, e))
            store[key] = (R[::max(1, len(R) // 80)], c, views)
            fill = [float((sheet.a[y:y + s, x:x + s] > .3).mean()) for (x, y, s), *_ in views]; store.setdefault('odd', {})[key] = (float(np.linalg.norm(views[0][2])), float(np.mean(fill)), len(rows))
        ref, c, views = store[key]; step = max(1, len(R) // 80); odd = store['odd']; usual = np.median(np.array(list(odd.values())), axis=0)
        # Now and then the scan ends with an odd lot of needles far apart. On one card they would be a fan of streaks.
        if odd[key][0] > 1.2 * usual[0] and odd[key][1] < .75 * usual[1] and odd[key][2] < .5 * usual[2]: say('left out', mat, len(rows), 'shoots'); continue
        for a, n, _ in rows:
            q = m['P'][st[a]:st[a + n]][::step]; M = np.linalg.lstsq(np.c_[ref, np.ones(len(ref))], q, rcond=None)[0]; out.append((M[:3], c @ M[:3] + M[3], views))
    return out


def doubled(p, more):
    """An old tree by itself in the open is round and closed down to the grass, the young ones of the scans are open. It grows as one of them with smaller ones turned into its gaps: (turn in degrees, size) for each."""
    if not more or not len(p['P']): return p
    P, N, I, n = [p['P']], [p['N']], [p['I']], len(p['P'])
    for k, (turn, size) in enumerate(more, 1):
        a = math.radians(turn); R = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]); P.append(p['P'] @ R.T * (size * 1.06, size, size * 1.06)); N.append((p['N'] @ R.T).astype(np.float32)); I.append(p['I'] + k * n)
    return dict(p, P=np.concatenate(P), N=np.concatenate(N), uv=np.tile(p['uv'], (len(more) + 1, 1)), I=np.concatenate(I))


def build(name, spec, scans, sheet, boxes, kind, store):
    """Near mesh of cards and the wood of a tree, in metres as it will stand there, foot at the origin."""
    scan, which, tall, broad, mirror, count, *more = spec; tree = [doubled(p, more) for p in load(scan, scans, which)[which]]; mat = SCANS[scan]['leaf']; wood = [p for p in tree if mat not in p['mat'] and len(p['I'])]; leaf = next(p for p in tree if mat in p['mat'])
    some = np.concatenate([p['P'][::max(1, len(p['P']) // 20000)] for p in tree]); foot = np.concatenate([p['P'] for p in wood]); low = foot[:, 1].min(); high = np.percentile(some[:, 1], 99.9); foot = foot[foot[:, 1] < low + .04 * (high - low)].mean(0); lo, hi = np.percentile(some, .2, axis=0), np.percentile(some, 99.8, axis=0)
    zero = np.array([foot[0], SINK[scan], foot[2]]); sx = broad / np.mean([hi[0] - lo[0], hi[2] - lo[2]]); S = np.array([sx * (-1 if mirror else 1), tall / high, sx]); size = abs(np.prod(S)) ** (1 / 3); rng = np.random.default_rng(sum(map(ord, name))); cards = Cards(); q = LAYERS[kind]; full = q.get('full', 1.)
    middle = np.array([0, .45 * tall, 0]); axis = lambda p: p * (1, 0, 1)
    if SCANS[scan]['how'] == 'copies':
        made = shoots(tree, mat, sheet, q.get('tint', (1, 1, 1)), store); C = (np.array([c for _, c, _ in made]) - zero) * S; out = unit(axis(C) + (C - middle) * .35 + (0, .12 * broad, 0)); own = rng.random(len(C)); M = np.array([m for m, _, _ in made])
        for k in range(4):
            # The shapes keep the measure they were scanned in, only the places are stretched with the tree.
            X = np.einsum('nij,njk->nik', np.array([v[k][1][:2] * v[k][2][:, None] for _, _, v in made]), M) * np.sign(S) * size * full; face = unit(np.cross(X[:, 0], X[:, 1])); face = face * np.where((face * out).sum(1) < 0, -1, 1)[:, None]; cards.add(C, X[:, 0], X[:, 1], np.array([v[k][0] for _, _, v in made]), unit(out * .8 + face * .35 + (0, .25, 0)), own, np.arange(len(C)), fill=.16)
        where, outward = C, out
    else:
        st, _ = pieces(leaf); n = np.diff(st); c = (np.add.reduceat(leaf['P'], st[:-1]) / n[:, None] - zero) * S; long, wide = q['sprig'][:2]; thin_ = [p for p in wood if 'branch' in p['mat'] or 'twig' in p['mat']]; stem = (np.concatenate([p['P'] for p in (thin_ or wood)])[::3] - zero) * S; count = int(min(count, (11. if more else 7.) * math.pi * broad ** 2 / 4 / (.5 * long * long * wide))); k = rng.permutation(len(c))[:count]; c = c[k]
        # The end of a leaf that is nearest to the wood is its foot.
        foot = stem[cKDTree(stem).query(c)[1]]; out = unit(axis(c) + (c - middle) * .35); nor = unit(np.add.reduceat(leaf['N'], st[:-1])[k] / S + 1e-6); nor = nor * np.where(nor[:, 1] + .6 * (nor * out).sum(1) < 0, -1, 1)[:, None]
        way = unit(unit(c - foot + 1e-6 * rng.normal(size=c.shape)) * .8 + out * .55 + (0, .10, 0) + rng.normal(0, .22, c.shape)); nor = unit(nor + (0, .55, 0) + rng.normal(0, .25, c.shape)); nor = unit(nor - way * (nor * way).sum(1)[:, None]); L = long * rng.uniform(.80, 1.18, len(c)) * full; side = np.cross(nor, way)
        where = foot + way * (L * .46)[:, None]; cards.add(where, way * (L * .52)[:, None], side * (L * wide * .52)[:, None], boxes[rng.integers(len(boxes), size=len(c))], unit(nor * .62 + out * .55 + (0, .18, 0)), rng.random(len(c)), np.arange(len(c)), rng.uniform(.10, .42, len(c)), .5); outward = out
    for p in wood: p['P'] = (p['P'] - zero) * S; p['N'] = unit(p['N'] / S).astype(np.float32); p['I'] = p['I'][:, ::-1] if mirror else p['I']
    # The pine and the fir of the scans are slim young trees. Made as tall as an old one they also need its girth.
    for p in wood:
        if 'trunk' in p['mat'] and LAYERS[kind].get('stout'): p['P'] = p['P'] + p['N'] * (LAYERS[kind]['stout'] * tall / 20 * (1 - .9 * np.clip(p['P'][:, 1] / tall, 0, 1)))[:, None]
    # The scans stand on a plate of soil. It goes, and the trunk reaches a little way into the ground.
    for p in wood: p['I'] = p['I'][p['P'][p['I'], 1].max(1) > -.03]
    if scan in SLEEVE: wood = [sleeve(p, tall, SLEEVE[scan]) if 'trunk' in p['mat'] and len(p['I']) else p for p in wood]
    return dict(name=name, cards=cards.done(), where=where, out=outward, wood=timber(wood, scan, LAYERS[kind].get('skin', ())), tall=tall, broad=broad)


def sleeve(p, tall, turn):
    """A trunk in a bark that runs round it without an end: the picture follows the girth and the height, the heap of litter round the foot is drawn in to a flare of roots."""
    P = p['P']; y = P[:, 1]; cuts = np.linspace(min(0., y.min()), y.max(), 40); mid = (cuts[1:] + cuts[:-1]) / 2; axis, girth = [], []
    for a, b in zip(cuts, cuts[1:]):
        q = P[(y >= a - .02 * tall) & (y <= b + .02 * tall)][:, [0, 2]]; c = np.median(q, axis=0) if len(q) else (axis[-1] if axis else np.zeros(2)); axis.append(c); girth.append(np.median(np.linalg.norm(q - c, axis=1)) if len(q) else girth[-1])
    axis, girth = np.array(axis), np.array(girth); knee = .055 * tall; R = float(np.interp(knee, mid, girth)); at = lambda h: np.stack([np.interp(np.maximum(h, knee * .8), mid, axis[:, k]) for k in (0, 1)], 1)
    c = at(y); d = P[:, [0, 2]] - c; r = np.linalg.norm(d, axis=1) + 1e-9; flare = R * (1.08 + .75 * np.clip(1 - y / knee, 0, 1) ** 2.4); new = np.where(y < knee, np.minimum(r, flare), np.where(y < .40 * tall, np.minimum(r, 1.22 * np.interp(y, mid, girth)), r))          # no pegs of dead boughs where the eye looks first; P = P.copy(); P[:, [0, 2]] = c + d * (new / r)[:, None]
    u = np.arctan2(d[:, 1], d[:, 0]) / (2 * math.pi) % 1; I = p['I']; t = u[I]; t = np.where((t.max(1) - t.min(1) > .5)[:, None] & (t < .5), t + 1, t); many = max(1, round(2 * math.pi * R / turn)); k, J = np.unique(np.c_[I.ravel(), np.round(t.ravel() * 4096)].astype(np.int64), axis=0, return_inverse=True)
    return dict(p, P=P[k[:, 0]], N=p['N'][k[:, 0]], uv=np.c_[k[:, 1] / 4096. * many, -P[k[:, 0], 1] * many / (2 * math.pi * R)].astype(np.float32), I=J.reshape(-1, 3))


def strand(q, bends):
    """One twig as a line from its stout end to the tip, and how thick it is at the foot."""
    c = q.mean(0); ax = np.linalg.svd(q - c, full_matrices=False)[2][0]; t = (q - c) @ ax; lo, hi = t.min(), t.max(); L = hi - lo; girth = [np.median(np.linalg.norm((e := q[m]) - e.mean(0), axis=1)) for m in (t < lo + .15 * L, t > hi - .15 * L)]
    if girth[1] > girth[0]: ax = -ax; t = -t; lo, hi = -hi, -lo; girth = girth[::-1]
    # Side shoots belong to the same piece of the scan. Follow one strand: in every slice what lies nearest to where the last one was heading.
    line = [q[t < lo + .06 * L].mean(0)]; way = ax
    for b in range(1, bends + 1):
        m = np.abs(t - lo - L * b / bends) < L * (.10 if b < bends else .06); guess = line[-1] + way * L / bends; e = q[m] if m.any() else guess[None]; d = np.linalg.norm(e - guess, axis=1); e = e[d <= d.min() + .03 * L + .004].mean(0); way = unit(e - line[-1] + 1e-9); line.append(e)
    return np.array(line), float(np.clip(girth[0] * .9, .0016, .010 * L + .002)), L


def along(line, step=.02): return np.concatenate([a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / step)))[:, None] for a, b in zip(line, line[1:])])


def sticks(p, st, which, scan, root, bends=3, reach=.45):
    """Thin twigs as sticks of three sides, each growing out of wood that is there too. The scan joins them by little pieces that
    are not among the ones kept: without this every third twig hung in the air. What is too far from any wood stays away."""
    todo = {int(k): strand(p['P'][st[k]:st[k + 1]], bends) for k in which}; done, wood = [], [root]
    for near in (.03, .03, .03, .08, .08, .16, .16, .30, .30, reach, reach, reach):
        if not todo: break
        T = cKDTree(np.concatenate(wood)); ks = list(todo); ends = np.array([(todo[k][0][0], todo[k][0][-1]) for k in ks]); d, at = T.query(ends)
        for k, (a, b), (i, j) in zip(ks, d, at):
            if min(a, b) > near: continue
            line, foot, L = todo.pop(k)
            if b < .03 and a > .10: line, a, i = line[::-1], b, j
            line = np.r_[T.data[i][None], line] if a > .04 else line; done.append((line, foot, L, k)); wood.append(along(line))
    P, N, T, I = [], [], [], []
    for line, foot, L, k in done:
        ax = unit(line[-1] - line[0] + 1e-9); s = unit(np.cross(ax, (.31, .2, .93))); b3 = np.cross(ax, s); uv = np.array(PLAIN.get(scan, p['uv'][st[k]:st[k + 1]].mean(0))); at = len(P); last = len(line) - 1
        for r, c in enumerate(line):
            for j in range(3): d = s * math.cos(j * 2.0944) + b3 * math.sin(j * 2.0944); P.append(c - (ax * .03 * L if not r else 0) + d * foot * (1 - .75 * r / last)); N.append(d); T.append(uv + (.02 * j, .12 * r / last))
        for r in range(last):
            for j in range(3): i = (j + 1) % 3; a = at + 3 * r; I += [(a + j, a + i, a + 3 + i), (a + j, a + 3 + i, a + 3 + j)]
    return np.array(P).reshape(-1, 3), np.array(N, np.float32).reshape(-1, 3), np.array(T, np.float32).reshape(-1, 2), np.array(I, np.int64).reshape(-1, 3)


def timber(wood, scan, skin=()):
    """Trunk and boughs in three weights: (corners, normals, place in the bark, triangles, bark) for every material."""
    part_of = lambda p: 'branches' if 'branches' in p['mat'] else p['mat']; layer = lambda p: next((OLDBARKS + i for i, (s, m, *coat) in enumerate(BARKS) if coat == list(skin) and (s == scan or m == 'branches' and s[:6] == scan[:6]) and m in part_of(p)), None); main = max(range(len(wood)), key=lambda i: layer(wood[i]) is not None and 'branches' not in wood[i]['mat'] and np.ptp(wood[i]['P'][:, 1]) * len(wood[i]['I']) ** .2); levels = ([], [], [])
    for i, p in enumerate(wood):
        b = layer(p); b = b if b is not None else layer(wood[main]); first = i == main; st, _ = pieces(p); n = np.diff(st); goal = (9000, 1500, 320) if first else (5000, 900, 160)
        if len(n) > 60 and not first:
            # Boughs of many loose tubes: the stout ones lose corners, the longest of the thin ones turn into sticks, stalks of single leaves go, for the sprigs bring their own.
            part = np.searchsorted(st, p['I'][:, 0], side='right') - 1; stout = n > 400; thick = dict(p, I=p['I'][stout[part]]); long = np.array([np.linalg.norm(np.ptp(p['P'][st[k]:st[k + 1]], axis=0)) if not stout[k] else 0 for k in range(len(n))]); order = np.argsort(-long); order = order[long[order] > 0]
            root = np.concatenate([q['P'][q['I'][:, a]] * (1 - f) + q['P'][q['I'][:, b]] * f for q in (*(w for w in wood if w is not p), thick) if len(q['I']) for a, b in ((0, 1), (1, 2), (2, 0)) for f in (0., .33, .66)])
            for l, (g, many) in enumerate(((7000, 800), (1300, 220), (200, 0))):
                if len(thick['I']): q = (rough if l else thin)(thick, g); q = rough(thick, g) if len(q[3]) > 1.5 * g else q; levels[l].append((*q, b)); thick = dict(P=q[0], N=q[1], uv=q[2], I=q[3])
                if many and len(order): levels[l].append((*sticks(p, st, order[:many], scan, root, 3 - l), b))
            continue
        q = thin(p, goal[0]); q = rough(p, goal[0]) if len(q[3]) > 1.5 * goal[0] else q; levels[0].append((*q, b)); m = dict(P=q[0], N=q[1], uv=q[2], I=q[3]); q = thin(m, goal[1]); q = rough(m, goal[1]) if len(q[3]) > 1.7 * goal[1] else q; levels[1].append((*q, b)); levels[2].append((*rough(dict(P=q[0], N=q[1], uv=q[2], I=q[3]), goal[2]), b))
    return levels


def split(P, most):
    """Bunches of neighbours: halve along the longest side until no bunch has more than `most`."""
    todo, out = [np.arange(len(P))], []
    while todo:
        k = todo.pop()
        if len(k) <= most: out.append(k); continue
        d = np.argmax(np.ptp(P[k], axis=0)); o = np.argsort(P[k][:, d], kind='stable'); h = len(k) // 2; todo += [k[o[:h]], k[o[h:]]]
    return out


def bunches(trees, goal, reps, sheet):
    """Neighbouring cards gathered in bunches of two crossed cards. Some bunches are photographed, the others wear the picture of the one most like them."""
    pic = sheet.picture(); found = []
    for t, tree in enumerate(trees):
        C = tree['cards']; m = C.P.shape[1]; order = np.argsort(C.group, kind='stable'); start = np.searchsorted(C.group[order], np.arange(len(tree['where']) + 1))
        for k in split(tree['where'], max(1, int(np.ceil(len(tree['where']) / goal)))):
            own = np.concatenate([order[start[g]:start[g + 1]] for g in k]); q = C.P[own].reshape(-1, 3); o = unit(tree['out'][k].mean(0) + 1e-6); c = q.mean(0); ax = np.linalg.svd(q - c, full_matrices=False)[2]; a = ax[0] * (1 if ax[0] @ o > 0 else -1); n = ax[2] * (1 if ax[2] @ (o + (0, .6, 0)) > 0 else -1); eye = np.stack([a, np.cross(n, a), n]); r = (q - c) @ eye.T; lo, hi = np.percentile(r, 1, axis=0), np.percentile(r, 99, axis=0)
            found.append(dict(tree=t, cards=own, eye=eye, c=c + (lo + hi) / 2 @ eye, e=(hi - lo) / 2 * 1.04 + 1e-4, out=o, own=C.own[own[0]]))
    f = np.array([[math.log(b['e'][0] / (trees[b['tree']]['broad'])) * .6, b['e'][1] / b['e'][0], b['e'][2] / b['e'][0], abs(b['eye'][2, 1]) * .5, math.log(len(b['cards'])) * .4] for b in found]); rng = np.random.default_rng(3); mid = f[rng.choice(len(f), min(reps, len(f)), replace=False)]
    for _ in range(12): d = ((f[:, None] - mid[None]) ** 2).sum(2); own = d.argmin(1); mid = np.array([f[own == k].mean(0) if (own == k).any() else mid[k] for k in range(len(mid))])
    d = ((f[:, None] - mid[None]) ** 2).sum(2); own = d.argmin(1); shown = []
    for k in range(len(mid)):
        b = found[int(d[:, k].argmin())]; C = trees[b['tree']]['cards']; P, T = C.P[b['cards']], C.T[b['cards']]; tri = (C.cell[None] + P.shape[1] * np.arange(len(P))[:, None, None]).reshape(-1, 3); P, T = P.reshape(-1, 3), T.reshape(-1, 2); group = [(P[tri], T[tri], frames(P, T, tri), pic)]; e = b['eye']
        shown.append([sheet.add(take(group, eye, b['c'], half, (SMALL, SMALL), 4), SMALL) for eye, half in ((e, b['e'][:2]), (np.stack([e[0], e[2], -e[1]]), b['e'][[0, 2]]))])
    shown = np.array(shown); made = []
    for t in range(len(trees)):
        rows = [i for i, b in enumerate(found) if b['tree'] == t]; B = [found[i] for i in rows]; c, e, eye, out, one = (np.array([b[k] for b in B]) for k in ('c', 'e', 'eye', 'out', 'own')); w = own[rows]; cards = Cards(); g = np.arange(len(B))
        cards.add(c, eye[:, 0] * e[:, :1], eye[:, 1] * e[:, 1:2], shown[w, 0], unit(out * .8 + eye[:, 2] * .3 + (0, .25, 0)), one, g); cards.add(c, eye[:, 0] * e[:, :1], eye[:, 2] * e[:, 2:3], shown[w, 1], unit(out * .8 + (0, .35, 0)), one, g); made.append(cards.done())
    return made


def mesh(cards, wood, tree, leaf, sky):
    """Corners and triangles as the game keeps them."""
    n, m = cards.P.shape[:2]; rows, tris, at = [], [], 0; R, h = tree['broad'] / 2, tree['tall']
    def put(P, T, N, d, w, I):
        nonlocal at
        v = np.zeros(len(P), VERTEX); v['p'], v['t'] = P, T; v['n'][:, :3] = np.round(127 * unit(N)); v['n'][:, 3] = w; v['d'] = d; rows.append(v); tris.append(I + at); at += len(P)
    P = cards.P.reshape(-1, 3); far = np.hypot(P[:, 0], P[:, 2]) / R; up = P[:, 1] / h; put(P, cards.T.reshape(-1, 2) / SIZE, np.repeat(cards.N, m, 0), np.c_[sky(P), np.clip(70 + 95 * far + 90 * up, 0, 255), np.repeat(cards.own * 255, m), np.full(len(P), leaf)].round().astype(np.uint8), 127, cards.triangles())
    for P, N, uv, I, b in wood: far = np.hypot(P[:, 0], P[:, 2]) / R; up = np.clip(P[:, 1] / h, 0, 1); put(P, uv, N, np.c_[sky(P), np.clip(70 * far ** 1.2 + 30 * up ** 2, 0, 255), np.full(len(P), 90), np.full(len(P), 64 + b)].round().astype(np.uint8), 0, I)
    return np.concatenate(rows), np.concatenate(tris).astype(np.uint32)


def crown(tree):
    """How much of the sky a place in the crown sees through the leaves of its own tree, as krosnje.py reckons it."""
    C = tree['cards']; c = C.P.mean(1); tri = C.P[:, C.cell]; area = (np.linalg.norm(np.cross(tri[:, :, 1] - tri[:, :, 0], tri[:, :, 2] - tri[:, :, 0]), axis=2) / 2).sum(1) * C.fill; lo, hi = C.P.min((0, 1)), C.P.max((0, 1)); cell = (hi - lo).max() / 44; lo = lo - cell; D = np.zeros(np.ceil((hi - lo) / cell).astype(int) + 2)
    for q in (c, (c + C.P[:, 0]) / 2, (c + C.P[:, 2]) / 2): np.add.at(D, tuple(((q - lo) / cell).astype(int).T), area / 3 / cell ** 3)
    dirs, weight = sphere(40); raw = lambda P: light(P.astype(np.float64), lo, cell, D, dirs, weight, .8); top = np.percentile(raw(c), 97); return (lambda P: 255 * np.clip(.10 + .90 * np.clip(raw(P) / top, 0, 1) ** .62, 0, 1)), area.sum()


def grown(job):
    """One layer of leaves with every tree that wears it."""
    kind, scans, leaves, show = job; cv2.setNumThreads(1); q = LAYERS[kind]; sheet, store = Sheet(), {}; boxes = sprigs(kind, leaves, *q['sprig'][:2], sheet, *q['sprig'][2:]) if 'sprig' in q else None; trees = [build(n, s, scans, sheet, boxes, kind, store) for n, s in q['trees'].items()]; middle = bunches(trees, 1300, 40, sheet); far = bunches([dict(t, cards=c, where=c.P[:len(c.P) // 2].mean(1), out=c.N[:len(c.P) // 2]) for t, c in zip(trees, middle)], 330, 24, sheet); made = {}
    for t, m, f in zip(trees, middle, far):
        sky, area = crown(t); made[t['name']] = [mesh(c, w, t, q['layer'], sky) for c, w in zip((t['cards'], m, f), t['wood'])]; crownland = math.pi * t['broad'] ** 2 / 4; say(f"{t['name']:11} {kind:8} cards {len(t['cards'].P):6}", 'triangles', [len(x[1]) for x in made[t['name']]], 'leaf over ground', round(area / crownland, 1))
    pic = sheet.picture(); rgb, al = pic[..., :3], pic[..., 3]; w = (al > .02).astype(np.float32); have = w > 0; C = np.where(have[..., None], rgb, 0).astype(np.float32)
    for r in (5, 15, 61, 201): bw = cv2.blur(w, (r, r)); bc = cv2.blur(C * w[..., None], (r, r)); hole = ~have & (bw > .003); C[hole] = (bc / np.maximum(bw, 1e-5)[..., None])[hole]; have |= hole; w = have.astype(np.float32)
    if 'sprig' in q: C = C * (np.array(lisce.SPECIES[kind].get('leaf', lisce.SPECIES[kind]['colour'])) / rgb[:768][al[:768] > .5].mean(0)).astype(np.float32)
    if show: Path(show).mkdir(parents=True, exist_ok=True); cv2.imwrite(f'{show}/{kind}.png', np.dstack([np.round(255 * srgb(np.clip(C, 0, 1)))[..., ::-1], np.round(255 * al)]).astype(np.uint8))
    return kind, made, colour_chain(C, np.clip(al * 1.1, 0, 1), coverage=.45), normal_chain(pic[..., 4:6])


def bark(i, scans):
    """A bark of a scan as a layer."""
    scan, mat, *coat = BARKS[i]
    if scan in SLEEVE and 'trunk' in mat:
        from tlo import fetch as scanned
        # Plates of grey cork, red where they came off: redder on the trees of the coast, darker on those of the hills.
        c, n, _ = scanned('pine_bark', scans); g = (c @ np.float32([.3, .59, .11]))[..., None]; c = c / np.maximum(g, 1e-4); c = (1 + (c - 1) * (.52 if mat == 'trunk_a' else .34) * (1 if scan[0] == 'p' else .6)) * (g / g.mean()) ** 1.3 * (.088 if scan[0] == 'p' else .070); return colour_chain(np.clip(c, 0, 1).astype(np.float32), np.ones((SIZE, SIZE), np.float32)), normal_chain(n[..., :2].astype(np.float32))
    d = json.loads((Path(scans) / scan / (scan + '.gltf')).read_bytes()); m = next(m for m in d['materials'] if mat in m['name'] and SCANS[scan]['leaf'] not in m['name'] and ('branches' in m['name']) == (mat == 'branches')); pic = lambda q: str(Path(scans) / scan / d['images'][d['textures'][q['index']]['source']]['uri'])
    c, n = (cv2.resize(read(pic(q)), (SIZE, SIZE), interpolation=cv2.INTER_AREA) for q in (m['pbrMetallicRoughness']['baseColorTexture'], m['normalTexture'])); c = linear(c).astype(np.float32); g = (c @ np.float32([.3, .59, .11]))[..., None]; c = (g / g.mean()) ** .55 * .17 * np.float32([1.04, 1., .93]) * (.8 + .2 * c / np.maximum(g, 1e-4)) if coat else c; return colour_chain(c.astype(np.float32), np.ones((SIZE, SIZE), np.float32)), normal_chain((unit(n * 2 - 1))[..., :2].astype(np.float32))


def larger(data, t, size):
    """A layer of the old pack, as large as the new ones."""
    import texture2ddecoder as T2
    w, h = t['w'], t['h']; flat = t['format'].startswith('bc5'); q = np.frombuffer((T2.decode_bc5 if flat else T2.decode_bc7)(data.tobytes(), w, h), np.uint8).reshape(h, w, 4)[..., [2, 1, 0, 3]].astype(np.float32) / 255; q = cv2.resize(q, (size, size), interpolation=cv2.INTER_CUBIC).clip(0, 1); return q


def write(folder, db, get, made, sheets, mark, barks=None):
    """The pack again with the new meshes and pictures in the place of the old ones. Everything else goes over as it is."""
    V = np.frombuffer(get(db['vertices']).tobytes(), VERTEX); I = np.frombuffer(get(db['indices']).tobytes(), np.uint32); rows, tris, nv, ni = [], [], 0, 0
    for m in db['models']:
        new = made.get(m['name']); lods = []
        if new is None:
            for a, n, b in m['lods'] if m['image'] < 0 or len(m['lods']) > 2 else m['lods'] + m['lods'][1:2]: u, k = np.unique(I[a:a + n].astype(np.int64) + b, return_inverse=True); lods.append((V[u], k.astype(np.uint32)))
        else:
            for v, k in new: v = v.copy(); v['p'] /= m['scale']; lods.append((v, k))
            p = lods[0][0]['p']; c = (p.min(0) + p.max(0)) / 2; tint = m.get('wear', [1., 1., 1.]); m.pop('wear', None); m.update(centre=c.astype(float).tolist(), radius=float(np.linalg.norm(p - c, axis=1).max()), height=float(p[:, 1].max()), tint=tint)
        m['lods'], m['triangles'] = [], []
        for v, k in lods: m['lods'].append([ni, len(k.ravel()), nv]); m['triangles'].append(len(k.ravel()) // 3); rows.append(v); tris.append(k.ravel()); nv += len(v); ni += k.size
    P = Pack(folder / (mark + '.tmp'), 'plants'); P.db.update({k: v for k, v in db.items() if k not in ('textures', 'vertices', 'indices')}); P.db[mark] = 1; old = db['textures']; lay = lambda t, i: [np.asarray(get(r)) for r in t['levels'][i]]
    for name, t in old.items():
        if name in ('leaf', 'leafNormal'):
            k = int(name == 'leafNormal'); count = max([t['layers']] + [i + 1 for i in sheets]); P.texture(name, t['format'], t['w'], t['h'], [sheets[i][k] if i in sheets else lay(t, min(i, t['layers'] - 1)) for i in range(count)], t['dim'])
        elif name in ('bark', 'barkNormal') and barks:
            k = int(name == 'barkNormal'); was = [lay(t, i) for i in range(OLDBARKS)]
            if t['w'] != SIZE: q = [larger(w[0], t, SIZE) for w in was]; was = [normal_chain(x[..., :2] * 2 - 1) if k else colour_chain(linear(x[..., :3]).astype(np.float32), np.ones((SIZE, SIZE), np.float32)) for x in q]
            P.texture(name, t['format'], SIZE, SIZE, was + [b[k] for b in barks], t['dim'])
        elif name in ('crown', 'crownNormal') and old['crown']['w'] != CROWN:
            from bc import mask_chain
            k = int(name == 'crownNormal'); s = CROWN // 2 if k else CROWN; P.texture(name, t['format'], s, s, [(lambda x: mask_chain(x, levels=t['mips']) if k else colour_chain(linear(x[..., :3]).astype(np.float32), x[..., 3], coverage=.45, levels=t['mips']))(larger(lay(t, i)[0], t, s)) for i in range(t['layers'])], t['dim'])
        else: P.texture(name, t['format'], t['w'], t['h'], [lay(t, i) for i in range(t['layers'])], t['dim'])
    P.db['vertices'] = P.put(np.concatenate(rows).tobytes()); P.db['indices'] = P.put(np.concatenate(tris).tobytes()); P.close()
    for end in ('bin', 'json'): (folder / (mark + '.tmp') / f'plants.{end}').replace(folder / f'plants.{end}')
    (folder / (mark + '.tmp')).rmdir(); say('done', nv, 'corners', ni // 3, 'triangles')



def main(folder, scans='inputs/stabla', leaves='inputs/lisce', show=None, only=None):
    folder = Path(folder); db = json.loads((folder / 'plants.json').read_bytes()); raw = np.fromfile(folder / 'plants.bin', np.uint8); get = lambda r: raw[r[0]:r[0] + r[1]]
    wanted = [k for k in LAYERS if not only or k in only.split(',')]; need = sorted({s[0] for k in wanted for s in LAYERS[k]['trees'].values()} | {b[0] for b in BARKS})
    for s in need: fetch(s, scans)
    for k in wanted:
        if 'sprig' in LAYERS[k]: lisce.fetch(lisce.CUTS[lisce.SPECIES[k]['cut']][0], leaves)
    say('scans'); made, sheets = {}, {}
    with ProcessPoolExecutor(min(3, max(1, (os.cpu_count() or 2) - 1))) as crew:
        barks = list(crew.map(bark, range(len(BARKS)), [str(scans)] * len(BARKS))); say('barks')
        for kind, trees, colour, slope in crew.map(grown, [(k, str(scans), str(leaves), show) for k in wanted]): made.update(trees); sheets[LAYERS[kind]['layer']] = (colour, slope)
    for m in db['models']:
        for q in LAYERS.values():
            if m['name'] in made and m['name'] in q['trees'] and 'wear' in q: m['wear'] = list(q['wear'])
    write(folder, db, get, made, sheets, 'stabla', barks)


if __name__ == '__main__': main(*sys.argv[1:])
