"""Turn the scanned trees and shrubs into game models: leaf clusters on cards, two meshes and an all-round far image each.
   py -3.12 -I tools/alpi/plants.py HERE SCANS SIMPLE OUT [preview folder]"""
import sys; sys.path.insert(0, sys.argv[1])
import os, time, json, numpy as np, torch
from gltf import load, Renderer, Mesh, srgb8
from PIL import Image
from bc import colour_chain, normal_chain, mask_chain, linear, bc7, pad4, byte, halve
from store import Pack
SCANS, SIMPLE, OUT = sys.argv[2:5]; PREVIEW = sys.argv[5] if len(sys.argv) > 5 else None
t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
R = Renderer(); GPU = torch.device('cuda')
SIZE, CELLS = 2048, 4
unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def alpha_map(folder, path):
    """Colour with its separate opacity scan."""
    A = os.path.join(folder, 'alpha')
    base = os.path.basename(path)
    if not os.path.isdir(A): return path
    names = [n for n in os.listdir(A) if n.lower().split('.')[0] not in ('mask',)]
    pick = [n for n in names if n.lower().split('_alpha')[0] in base] or [n for n in names if n.lower().split('.')[0] in ('alpha', 'opacity')]
    if not pick or Image.open(path).mode == 'RGBA' and np.asarray(Image.open(path))[..., 3].min() < 40: return path
    out = os.path.join(A, base.rsplit('.', 1)[0] + '.cut.png')
    if not os.path.exists(out):
        c = Image.open(path).convert('RGB'); a = Image.open(os.path.join(A, pick[0])).convert('L')
        c = c.resize(a.size, Image.LANCZOS); C = np.asarray(c).astype(np.float32); m = np.asarray(a) > 100
        # bleed leaf colour into the empty part
        w = m.astype(np.float32); s = C * w[..., None]
        import cv2
        for r in (3, 9, 31, 101): 
            bw = cv2.blur(w, (r, r)); bs = cv2.blur(s, (r, r)); fill = (w < .5) & (bw > .004)
            C[fill & ~m] = (bs / np.maximum(bw, 1e-4)[..., None])[fill & ~m]; m = m | fill; w = m.astype(np.float32); s = C * w[..., None]
        Image.fromarray(np.dstack([np.clip(C, 0, 255).astype(np.uint8), np.asarray(a)])).save(out)
    return out


class Source:
    """One layer of the leaf atlas: eight fine and eight coarse clusters."""
    def __init__(self, model, nodes, leaves, twigs=(), k0=520, k1=120, cut=.35):
        self.folder = os.path.join(SCANS, model)
        ms, self.mat = load(self.folder)
        for m in self.mat.values():
            if m['colour']: m['colour'] = alpha_map(self.folder, m['colour'])
        self.trees = {}
        for node in nodes:
            pick = lambda names: [m for m in ms if node in m.name and any(x in m.material for x in names)]
            self.trees[node] = (pick(leaves), pick(twigs) if twigs else [])
        self.leaves, self.k, self.cut = leaves, (k0, k1), cut
        self.tiles = {}
        self.clusters = {}

    def split(self, node, k):
        L, T = self.trees[node]
        P = np.concatenate([m.p for m in L]); c = P.mean(1)
        area = .5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
        X = torch.tensor(c, device=GPU)
        g = torch.Generator(device='cpu').manual_seed(5)
        S = X[torch.randperm(len(X), generator=g)[:160000].to(GPU)]
        M = S[torch.randperm(len(S), generator=g)[:k].to(GPU)]
        for _ in range(16):
            a = torch.cdist(S, M).argmin(1)
            n = torch.zeros(k, device=GPU).index_add_(0, a, torch.ones(len(S), device=GPU))
            s = torch.zeros(k, 3, device=GPU).index_add_(0, a, S)
            M = torch.where(n[:, None] > 0, s / n.clamp(min=1)[:, None], M)
        lab = torch.cat([torch.cdist(q, M).argmin(1) for q in X.split(200000)]).cpu().numpy()
        return P, c, area, lab, M.cpu().numpy()

    def frames(self, node, level):
        """Position, axes and half sizes of every cluster."""
        if (node, level) in self.clusters: return self.clusters[(node, level)]
        k = self.k[level]
        P, c, area, lab, M = self.split(node, k)
        order = np.argsort(lab, kind='stable'); edge = np.searchsorted(lab[order], np.arange(k + 1))
        lo, hi = c.min(0), c.max(0); mid = (np.percentile(c[:, 0], 50), np.percentile(c[:, 2], 50))
        out = []
        for i in range(k):
            s = order[edge[i]:edge[i + 1]]
            if len(s) < 12: continue
            q = c[s]; w = area[s]; m = (q * w[:, None]).sum(0) / w.sum()
            _, V = np.linalg.eigh(np.cov((q - m).T, aweights=w)); n, u = V[:, 0], V[:, 2]
            out_dir = unit(np.array([m[0] - mid[0], .15 * (hi[1] - lo[1]) * .2, m[2] - mid[1]]))
            if u @ out_dir < 0: u = -u
            if n[1] < 0: n = -n
            v = np.cross(n, u)
            r = (q - m) @ np.stack([u, v, n]).T
            a, b = np.percentile(r, 2, 0), np.percentile(r, 98, 0)
            m2 = m + ((a + b) / 2) @ np.stack([u, v, n]); half = np.maximum((b - a) / 2 * 1.12, .02)
            out.append((m2, u, v, n, half, w.sum(), s))
        self.clusters[(node, level)] = (out, P)
        return self.clusters[(node, level)]

    def capture(self, level):
        node = next(iter(self.trees))
        F, P = self.frames(node, level)
        L, T = self.trees[node]
        N, UV, own = np.concatenate([m.n for m in L]), np.concatenate([m.t for m in L]), np.concatenate([np.full(len(m.p), i) for i, m in enumerate(L)])
        size = np.array([f[4][0] * f[4][1] for f in F]); fill = np.array([f[5] for f in F]) / size
        good = np.argsort(-fill * (np.abs(np.log(size / np.median(size))) < .7) - 1e-3)
        rng = np.random.default_rng(3 + level); picks = good[rng.permutation(min(26, len(good)))[:8]]
        tiles = []
        for q, i in enumerate(picks):
            m, u, v, n, half, _, s = F[i]
            side = q >= 5
            up, look, h2 = (n, v, half[[0, 2]]) if side else (v, -n, half[[0, 1]])
            if side: h2 = np.maximum(h2, half[0] * .3)
            # hold the texel density alike in both directions
            items, keep = [], []
            for j, src in enumerate(L):
                w = s[own[s] == j]
                if len(w) == 0: continue
                q0 = self.mat[src.material]; va, b = R.upload(Mesh('', '', P[w], N[w], UV[w])); keep += [va, b]
                items.append((va, q0['colour'], q0['normal'], self.cut, (1, 1, 1)))
            for src in T:
                tc = src.p.mean(1); d = (((tc - m) @ np.stack([u, v, n]).T / half) ** 2).sum(1) < .92; w = np.nonzero(d)[0]
                if len(w) == 0: continue
                q0 = self.mat[src.material]; va, b = R.upload(Mesh('', '', src.p[w], src.n[w], src.t[w])); keep += [va, b]
                items.append((va, q0['colour'], q0['normal'], self.cut if q0['mode'] != 'OPAQUE' else 0., (1, 1, 1)))
            A, B = R.draw(items, u, up, look, m, h2 * 1.03, 512, 512, 4, depth=max(half) * 3)
            for x in keep: x.release()
            tiles.append((A, B, side))
        return tiles

    def layer(self):
        A = np.zeros((SIZE, SIZE, 4), np.float32); B = np.zeros((SIZE, SIZE, 4), np.float32)
        for level in (0, 1):
            for i, (a, b, side) in enumerate(self.capture(level)):
                y, x = (level * 2 + i // 4) * 512, (i % 4) * 512
                A[y:y + 512, x:x + 512] = a; B[y:y + 512, x:x + 512] = b
        al = A[..., 3]; rgb = A[..., :3] / np.maximum(al, 1e-3)[..., None]; n = B[..., :3] / np.maximum(al, 1e-3)[..., None] * 2 - 1
        import cv2
        w = (al > .02).astype(np.float32); have = w > 0; C = np.where(have[..., None], rgb, 0)
        for r in (5, 15, 61, 201):
            bw = cv2.blur(w, (r, r)); bc = cv2.blur(C * w[..., None], (r, r)); f = ~have & (bw > .003)
            C[f] = (bc / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
        n = np.where((al > .02)[..., None], unit(n), np.array([0, 0, 1.]))
        self.mean = (rgb * al[..., None]).sum((0, 1)) / al.sum()
        self.rgb, self.alpha, self.normal = C.astype(np.float32), np.clip(al * 1.15, 0, 1).astype(np.float32), n.astype(np.float32)
        Image.fromarray(np.dstack([srgb8(self.rgb), (self.alpha * 255).astype(np.uint8)])).save(os.path.join(SIMPLE, f'leaf{self.index}.png'), compress_level=1)


class Model:
    def __init__(self, name): self.name, self.lod = name, [Batch(), Batch()]


class Batch:
    def __init__(self): self.v, self.i, self.count = [], [], 0
    def add(self, p, n, t, ao, sway, phase, layer, idx, leaf):
        k = len(p)
        z = np.zeros(k, VERTEX)
        z['p'], z['t'] = p, t
        z['n'] = np.clip(np.round(np.column_stack([unit(n), np.full(k, float(leaf))]) * 127), -127, 127)
        z['d'] = np.clip(np.round(np.column_stack([np.broadcast_to(ao, k), np.broadcast_to(sway, k), np.broadcast_to(phase, k), np.full(k, layer / 255.)]) * 255), 0, 255)
        self.v.append(z); self.i.append(np.asarray(idx, np.uint32).ravel() + self.count); self.count += k
    def done(self): return np.concatenate(self.v), np.concatenate(self.i)


VERTEX = np.dtype([('p', '<f4', 3), ('t', '<f4', 2), ('n', 'i1', 4), ('d', 'u1', 4)])
BARK, bark_names = [], {}


def bark(path, normal):
    if path not in bark_names: bark_names[path] = 64 + len(BARK); BARK.append((path, normal))
    return bark_names[path]


def triangles(batch, p, n, t, layer, height, ao=1., phase=.5):
    q = p.reshape(-1, 3); sway = np.clip((q[:, 1] / height) ** 2 * .35, 0, 1)
    key = np.round(np.column_stack([q * 4096, n.reshape(-1, 3) * 40, t.reshape(-1, 2) * 8192])).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    low = .55 + .45 * np.clip(q[first, 1] / (height * .05), 0, 1) if np.isscalar(ao) else 1.
    batch.add(q[first], n.reshape(-1, 3)[first], t.reshape(-1, 2)[first], (ao if np.isscalar(ao) else ao[first]) * low, sway[first], phase, layer, inv.ravel(), 0)


def prune(p, budget):
    """Keep the stoutest connected branches within a triangle budget."""
    if len(p) <= budget: return np.arange(len(p))
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, inv = np.unique(np.round(p.reshape(-1, 3) * 2e4).astype(np.int64), axis=0, return_inverse=True); f = inv.reshape(-1, 3); n = f.max() + 1
    c = connected_components(coo_matrix((np.ones(2 * len(f)), (np.r_[f[:, 0], f[:, 1]], np.r_[f[:, 1], f[:, 2]])), (n, n)), False)[1][f[:, 0]]
    area = np.bincount(c, .5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)); count = np.bincount(c)
    order = np.argsort(-area); keep = order[np.cumsum(count[order]) <= budget]
    return np.nonzero(np.isin(c, keep if len(keep) else order[:1]))[0]


def tube(batch, pts, rad, layer, height, sides=8, scale=1.5, ao=1.):
    pts, rad = np.asarray(pts, float), np.asarray(rad, float); n = len(pts)
    tan = unit(np.gradient(pts, axis=0)); ref = np.array([.12, .05, 1.]); rows = []
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    a = np.linspace(0, 2 * np.pi, sides + 1)
    P, N, T = [], [], []
    for i in range(n):
        s = unit(np.cross(tan[i], ref)); b = np.cross(s, tan[i])
        d = np.cos(a)[:, None] * s + np.sin(a)[:, None] * b
        P.append(pts[i] + d * rad[i]); N.append(d); T.append(np.column_stack([a / (2 * np.pi) * max(1, round(rad[0] * 6.28 / scale)), np.full(sides + 1, along[i] / scale)]))
    P, N, T = map(np.concatenate, (P, N, T)); idx = []
    for i in range(n - 1):
        for k in range(sides):
            q = i * (sides + 1) + k; idx += [q, q + 1, q + sides + 1, q + 1, q + sides + 2, q + sides + 1]
    batch.add(P, N, T, ao * (.6 + .4 * np.clip(P[:, 1] / (height * .05), 0, 1)), np.clip((P[:, 1] / height) ** 2 * .35, 0, 1), .5, layer, idx, 0)


def leaf_cards(batch, cards, layer, height, level, centre, seed, cross=.6, bend=.16, flatten=None):
    """cards: rows of position, u, n, half length, half width, half depth, ambient."""
    rng = np.random.default_rng(seed)
    if flatten is None: flatten = (.22, .08)[level]
    for c in cards:
        m, u, n, a, b, d, ao, *own = c
        u = unit(np.asarray(u, float)); n = unit(n - u * (n @ u)); v = np.cross(n, u)
        phase = rng.random()
        todo = [(n, v, b, int(rng.integers(5)))]
        if own: todo = [(n, v, b, own[0])]                                                 # a sheet of several plants: the card names its tile
        elif rng.random() < cross: todo.append((v, n, max(d, a * .3), 5 + int(rng.integers(3))))
        for face, across, w, tile in todo:
            if rng.random() < .5: across = -across
            rows = 3 if level == 0 else 2
            s = np.linspace(-1, 1, rows); P, N, T = [], [], []
            for x in s:
                for y in (-1, 1):
                    p = m + u * a * x + across * w * y - np.array([0, 1., 0]) * bend * a * (max(0, x) ** 2) * (1 if level == 0 else .5)
                    P.append(p); N.append(unit(unit(p - centre) * np.array([1, 1.15, 1]) * (1 - flatten) + (n if n @ (m - centre) > 0 else -n) * flatten + np.array([0, .18, 0])))
                    T.append([((tile % 4) + .5 + .485 * x) / 4, (level * 2 + tile // 4 + .5 - .485 * y) / 4])
            idx = []
            for k in range(rows - 1): q = 2 * k; idx += [q, q + 2, q + 1, q + 1, q + 2, q + 3]
            P = np.array(P); dist = np.linalg.norm(P - centre, axis=1)
            batch.add(P, np.array(N), np.array(T), ao, np.clip(.25 + .5 * (s.repeat(2) * .5 + .5) + .25 * P[:, 1] / height, 0, 1), phase, layer, idx, 1)


def ambient(P, weight, points, half):
    """Sky seen through the crown from each point."""
    lo, hi = P.min(0) - .3, P.max(0) + .3; n = 40; cell = (hi - lo) / n
    G = np.zeros((n, n, n)); i = np.clip(((P - lo) / cell).astype(int), 0, n - 1); np.add.at(G, tuple(i.T), weight)
    G /= cell.prod(); G /= max(1e-6, np.percentile(G[G > 0], 70))
    k = np.arange(26) + .5; y = 1 - k / 26 * 1.3; r = np.sqrt(np.maximum(0, 1 - y * y)); a = k * 2.399963
    D = np.column_stack([r * np.cos(a), y, r * np.sin(a)]); W = np.maximum(.12, y + .3)
    span = (hi - lo).max(); s = span * .035; out = np.zeros(len(points))
    for d, w in zip(D, W):
        t = np.zeros(len(points))
        for q in range(1, 22):
            p = ((points + d * s * q - lo) / cell).astype(int); ok = ((p >= 0) & (p < n)).all(1); p = np.clip(p, 0, n - 1)
            t += G[tuple(p.T)] * ok
        out += w * np.exp(-t * s / span * 9.)
    return np.clip(out / W.sum(), 0, 1)


def scanned(name, src, node, simple, scale, height=None, branches=None, tint=(1, 1, 1), lodk=None, foot=0.):
    M = Model(name); M.src = src
    F0, P0 = src.frames(node, 0); allc = np.array([f[0] for f in F0]); w = np.array([f[5] for f in F0])
    H = max(P0[..., 1].max(), .2); ctr = np.array([np.average(allc[:, 0], weights=w), np.average(allc[:, 1], weights=w) - .12 * (allc[:, 1].max() - allc[:, 1].min()), np.average(allc[:, 2], weights=w)])
    for level in (0, 1):
        F, _ = src.frames(node, level)
        pts = np.array([f[0] for f in F]); ao = .24 + .76 * ambient(allc, w, pts, None) ** .8
        ref = 1.0 if level == 0 else 1.06
        cards = [(f[0], f[1], f[3], f[4][0] * ref, f[4][1] * ref, f[4][2] * ref, a) for f, a in zip(F, ao)]
        leaf_cards(M.lod[level], cards, src.index, H, level, ctr, 11 + level)
        for s in simple:
            z = np.load(os.path.join(SIMPLE, s + '.npz')); p, n, t, m = (z[k + str(level)] for k in 'pntm')
            k = prune(p, (4200, 760)[level]); p, n, t, m = p[k], n[k], t[k], m[k]
            big = .5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) > .0009 * H * H * (1 + 2 * level)
            k = ~(big & (np.char.find(m.astype(str), 'trunk') < 0)); p, n, t, m = p[k], n[k], t[k], m[k]
            for mat in np.unique(m):
                q = src.mat[str(mat)]; triangles(M.lod[level], p[m == mat], n[m == mat], t[m == mat], bark(q['colour'], q['normal']), H)
    M.scale, M.tint = scale, tint
    return M


def limb(rng, a, b, sag=0., steps=6, wobble=.05):
    s = np.linspace(0, 1, steps)[:, None]; a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a); w = np.cumsum(rng.normal(0, 1, (steps, 3)), 0); w -= s * w[-1]
    return a + (b - a) * s + w * wobble * L * .35 + np.array([0, 1., 0]) * sag * L * (s * (1 - s)) * 4


def grown(name, src, H, bark_of, build, scale=1., tint=(1, 1, 1), seed=1):
    """A tree arranged by rule from the captured clusters. build(rng, level) -> cards, limbs, centre."""
    M = Model(name); M.src = src; mat = bark_of[0].mat[bark_of[1]]; L = bark(mat['colour'], mat['normal'])
    for level in (0, 1):
        cards, limbs, ctr = build(np.random.default_rng(seed), level)
        pts = np.array([c[0] for c in cards]); w = np.array([c[3] * c[4] for c in cards])
        full = pts if level == 0 else pts
        ao = .22 + .78 * ambient(full, w, pts, None) ** .8
        leaf_cards(M.lod[level], [(*c[:6], a, *c[7:]) for c, a in zip(cards, ao)], src.index, H, level, np.asarray(ctr, float), seed + level)
        for p, r, *k in limbs: tube(M.lod[level], p, r, L, H, k[0] if k else 8 if level == 0 else 5, bark_of[2])
    M.scale, M.tint = scale, tint
    return M


def spruce(H, radius, whorls, droop, dense=1., start=.05, up=.35):
    def f(rng, level):
        cards = []; lean = rng.normal(0, .006 * H, 2)
        axis = lambda y: np.array([lean[0] * (y / H) ** 2, y, lean[1] * (y / H) ** 2])
        rows = int(whorls * 1.2) if level == 0 else int(whorls * .62)
        for k in range(rows):
            f0 = (k + rng.uniform(-.3, .3)) / rows; f0 = min(max(f0, 0), 1) ** .92; y = H * (start + (1 - start) * f0)
            reach = H * radius * ((1 - f0) ** .8 * (.55 + .45 * min(1, f0 * 6 + .3)) + .02) * rng.uniform(.82, 1.14)
            number = int(rng.integers(7, 10) * dense) if level == 0 else int(5 * dense + .5); a0 = rng.uniform(0, 6.28)
            for j in range(max(3, number)):
                a = a0 + j / max(3, number) * 6.283 + rng.normal(0, .16); L = reach * rng.uniform(.7, 1.12)
                tilt = -droop * (1 - f0) ** 1.2 + up * f0 ** 2 + rng.normal(0, .07)
                d = unit(np.array([np.cos(a), tilt, np.sin(a)])); n = unit(np.array([-d[0] * d[1], 1., -d[2] * d[1]]) + rng.normal(0, .12, 3))
                step = 1.45 if level == 0 else 2.6; parts = max(1, int(round(L / step)))
                for q in range(parts):
                    half = L / parts * .5; at = axis(y) + d * (half * (2 * q + 1)) - np.array([0, 1., 0]) * droop * .12 * L * ((q + .5) / parts) ** 2
                    wide = min(half * 1.25, .95) * (1.12 if q < parts - 1 else .95) * (1 if level == 0 else 1.5)
                    cards.append((at, d, n, half * 1.28 + .06, wide + .06, half * .5, 1))
        cards.append((axis(H * .985), np.array([.02, 1., 0]), np.array([1., 0, 0]), H * .028 + .25, .2, .2, 1)); 
        s = np.linspace(0, 1, 9)
        return cards, [(np.array([axis(H * t) for t in s]), .0135 * H * (1 - s) ** .9 + .012 + .012 * H * np.exp(-s * 40))], (0, H * .34, 0)
    return f


def column(H, radius, count):
    """A cypress: a flame, widest in the lower third, that ends in a thin tip."""
    def f(rng, level):
        cards = []; n = count if level == 0 else int(count * .34)
        for k in range(n):
            g = ((k + .5) / n) ** .94; w = g / .28 if g < .28 else 0.
            prof = .50 + .50 * np.sin(np.pi / 2 * w) if g < .28 else (1 - ((g - .28) / .72) ** 1.5) ** .92
            fine = (.30 + .70 * min(1., prof * 1.35)) * (1. if level == 0 else 1.6)
            a = k * 2.399963 + rng.normal(0, .2); r = H * radius * (prof * rng.uniform(.70, 1.0) + .012) * (1 + .10 * np.sin(3 * a + g * 9) * prof)
            y = H * (.02 + .955 * g); d = np.array([np.cos(a), 0, np.sin(a)]); lean = .22 * prof
            u = unit(np.array([d[0] * lean, 1., d[2] * lean]) + rng.normal(0, .06, 3))
            cards.append((np.array([0, y, 0]) + d * r * .82, u, unit(d + rng.normal(0, .25, 3)), H * .056 * fine, H * .036 * fine, H * .028 * fine, 1))
        for k in range(7 if level == 0 else 3):                                         # the tip itself
            a = k * 2.399963; d = np.array([np.cos(a), 0, np.sin(a)]); cards.append((np.array([0, H * (.955 + .006 * k), 0]) + d * .015 * H * .2, unit(np.array([d[0] * .05, 1., d[2] * .05])), d, H * .022, H * .010, H * .008, 1))
        s = np.linspace(0, 1, 5)
        return cards, [(np.column_stack([0 * s, s * H * .88, 0 * s]), .013 * H * (1 - s) + .02)], (0, H * .4, 0)
    return f


def umbrella(H, crown, thick, count, lean=.06):
    def f(rng, level):
        top = np.array([rng.normal(0, lean) * H, H * .66, rng.normal(0, lean) * H]); limbs = []; ends = []
        limbs.append((limb(rng, (0, 0, 0), top, 0, 8, .05), np.linspace(.021 * H, .013 * H, 8) + .014 * H * np.exp(-np.linspace(0, 1, 8) * 30)))
        for k in range(8):
            a = k * 2.399963 + rng.normal(0, .2); r = H * crown * rng.uniform(.45, .85); e = top + np.array([np.cos(a) * r, H * rng.uniform(.13, .22), np.sin(a) * r])
            s = top - np.array([0, H * rng.uniform(0, .1), 0]); limbs.append((limb(rng, s, e, -.1, 6, .1), np.linspace(.0085 * H, .003 * H, 6))); ends.append(e)
        cards = []; n = count if level == 0 else int(count * .40); base = top[1] + H * .1
        for k in range(n):
            q = np.sqrt((k + .5) / n); a = k * 2.399963; w = 1 + .16 * np.sin(3 * a + 1) + .1 * np.sin(5 * a)
            r = H * crown * q * w; lump = .55 + .45 * np.sin(a * 2 + q * 9) * np.cos(q * 7 + a)
            y = base + H * thick * (np.sqrt(max(0, 1 - q * q)) * (.75 + .25 * lump)) + rng.normal(0, .008 * H)
            if k % 4 == 3: y = base - H * .012 + H * thick * .25 * (1 - q)
            d = unit(np.array([np.cos(a), .35 + .9 * (1 - q), np.sin(a)]) + rng.normal(0, .25, 3)); big = H * .036 * (1 if level == 0 else 1.6)
            cards.append((np.array([top[0] + np.cos(a) * r, y, top[2] + np.sin(a) * r]), d, unit(np.array([-d[0] * .4, 1, -d[2] * .4]) + rng.normal(0, .3, 3)), big * 1.25, big, big * .8, 1))
        return cards, limbs, (top[0], base - H * .1, top[2])
    return f


def crown(H, radius, low, count, limbs_n=9, power=1., leaf=.05, narrow=0.):
    def f(rng, level):
        limbs = []; trunk = limb(rng, (0, 0, 0), (rng.normal(0, .03) * H, H * .82, rng.normal(0, .03) * H), 0, 9, .035)
        limbs.append((trunk, np.linspace(.019 * H, .003 * H, 9) + .014 * H * np.exp(-np.linspace(0, 1, 9) * 30)))
        lobes = []
        for k in range(limbs_n):
            g = (k + .3) / limbs_n; y = H * (low + .02 + (.7 - low) * g); a = k * 2.399963 + rng.normal(0, .3)
            prof = np.sin(np.pi * min(.97, max(.08, (y / H + .16 - low) / (1.05 - low)))) ** power; r = H * radius * prof * rng.uniform(.72, .95)
            s = np.array([np.interp(y, trunk[:, 1], trunk[:, j]) for j in range(3)]); e = s + np.array([np.cos(a) * r, H * (.13 + .12 * narrow) * rng.uniform(.7, 1.3), np.sin(a) * r])
            limbs.append((limb(rng, s, e, .06, 6, .1), np.linspace(.0085 * H, .002 * H, 6))); lobes.append((e, r))
        cards = []; n = count if level == 0 else int(count * .42); mid = H * (low + 1) / 2
        balls = [(e - np.array([0, H * .02, 0]), H * radius * rng.uniform(.40, .56)) for e, r in lobes]
        balls += [(np.array([trunk[-1][0], H * y, trunk[-1][2]]) + rng.normal(0, .02 * H, 3), H * radius * q) for y, q in ((.86, .42), (.74, .6), (.56, .72), (.42, .6))]
        share = np.array([b[1] ** 2 for b in balls]); pickb = np.searchsorted(np.cumsum(share) / share.sum(), (np.arange(n) + .5) / n)
        for k in range(n):
            c, r = balls[pickb[k]]; cy = 1 - 1.62 * ((k * .7548777) % 1); a = k * 2.399963; s = np.sqrt(max(0, 1 - cy * cy)); d = np.array([np.cos(a) * s, cy * .82, np.sin(a) * s])
            p = c + d * r * rng.uniform(.72, 1.04); p[1] = min(p[1], H * .985)
            side = unit(np.cross(d, rng.normal(0, 1, 3))); u = unit(side + d * .45 + np.array([0, -.28, 0])); big = H * leaf * (1 if level == 0 else 1.55)
            cards.append((p, u, unit(d + np.array([0, .7, 0]) + rng.normal(0, .3, 3)), big * 1.1, big, big * .7, 1))
        return cards, limbs, (trunk[-1][0], mid - H * .12, trunk[-1][2])
    return f


def aleppo(H, wide, pads, count, lean=.12, low=.42):
    """Aleppo pine: a sinuous leaning stem, a few long limbs, light needles in separate airy clouds."""
    def f(rng, level):
        w = rng.uniform(0, 6.28); s = np.linspace(0, 1, 9); bow = rng.uniform(-.05, .05); q = lean * H * s ** 1.5; o = H * (bow * np.sin(s * 3.1) + .012 * np.sin(s * 9 + w))
        stem = np.column_stack([np.cos(w) * q - np.sin(w) * o, s * H * .84, np.sin(w) * q + np.cos(w) * o]); at = lambda y: np.array([np.interp(y, stem[:, 1], stem[:, j]) for j in range(3)])
        limbs = [(stem, .0205 * H * (1 - s) ** .8 + .0045 * H + .013 * H * np.exp(-s * 26))]; balls = []
        for k in range(pads):
            g = (k + rng.uniform(.1, .9)) / pads; y = H * (low + (.80 - low) * g); a = w + k * 2.399963 + rng.normal(0, .35); r = H * wide * rng.uniform(.52, 1.08) * (1 - .55 * g ** 2) * (1 + .25 * np.cos(a - w))
            b = at(y - H * .07); e = at(y) + np.array([np.cos(a) * r, H * rng.uniform(.04, .15), np.sin(a) * r]); limbs.append((limb(rng, b, e, -.10, 6, .13), np.linspace(.0082 * H, .0022 * H, 6), 6 if level == 0 else 3)); size = H * rng.uniform(.085, .145)
            balls.append((e + np.array([0, .02 * H, 0]), size))
            if rng.random() < .62:                                                     # a second cloud halfway out, set off to one side
                m = (b + e) / 2 + np.array([-np.sin(a), .55, np.cos(a)]) * H * rng.uniform(.05, .10) * (1 if rng.random() < .5 else -1) * np.array([1, 0, 1]) + np.array([0, H * .055, 0]); balls.append((m, size * rng.uniform(.6, .8)))
        for q_, dy, z in ((0., .015, .125), (2.2, -.05, .105), (4.3, -.03, .11)): balls.append((stem[-1] + np.array([np.cos(q_) * .075 * H * (dy < 0), dy * H, np.sin(q_) * .075 * H * (dy < 0)]), z * H))
        n = count if level == 0 else int(count * .40); share = np.array([b[1] ** 2 for b in balls]); of = np.searchsorted(np.cumsum(share) / share.sum(), (np.arange(n) + .5) / n); cards = []
        for k in range(n):
            c, r = balls[min(of[k], len(balls) - 1)]; h = 1 - 1.45 * ((k * .7548777) % 1); a = k * 2.399963; v = np.sqrt(max(0, 1 - h * h)); d = np.array([np.cos(a) * v, h, np.sin(a) * v]); big = H * .037 * (1 if level == 0 else 1.62)
            u = unit(np.array([d[0], .55 + .5 * h, d[2]]) + rng.normal(0, .28, 3)); cards.append((c + d * np.array([1.12, .56, 1.12]) * r * rng.uniform(.55, 1.05), u, unit(np.array([-u[0] * .45, 1., -u[2] * .45]) + rng.normal(0, .34, 3)), big * 1.2, big * .96, big * .8, 1))
        m = np.array([c for c, _ in balls]).mean(0); return cards, limbs, (m[0], m[1] - .12 * H, m[2])
    return f


def blackpine(H, radius, count, start=.3, old=.6, per=4.4, wind=0.):
    """Black pine: a straight stem, limbs in rough whorls that carry flat dark plates; the crown flattens with age, on the ridges the wind combs it to one side."""
    def f(rng, level):
        w = rng.uniform(0, 6.28); s = np.linspace(0, 1, 9); push = wind * H * .16 * s ** 1.7; wob = .012 * H * np.sin(s * 5 + w); stem = np.column_stack([np.cos(w) * push + wob, s * H * .985, np.sin(w) * push - wob * .6]); at = lambda y: np.array([np.interp(y, stem[:, 1], stem[:, j]) for j in range(3)])
        limbs = [(stem, .0155 * H * (1 - s) ** .85 + .0016 * H + .011 * H * np.exp(-s * 32))]; cards = []; rows = max(5, int((1 - start) * H / 1.5)); total = int(rows * per); each = max(2, int(round(count / total)))
        if level: each = max(1, int(round(each * .42)))
        for k in range(total):
            fr = min(1., (k + rng.uniform(0, 1)) / total); y = H * (start + (.985 - start) * fr ** .94); a = k * 2.399963 + rng.normal(0, .3)
            cone = .95 * (1 - fr) ** .72 + .05; dome = np.sqrt(max(.02, 1 - ((fr - .42) / .62) ** 2)); r = H * radius * (cone * (1 - old) + dome * old) * rng.uniform(.62, 1.14) * (1 + .62 * wind * np.cos(a - w))
            d = np.array([np.cos(a), 0, np.sin(a)]); rise = (-.10 + .42 * fr ** 1.5) + rng.normal(0, .05); b = at(y); e = b + d * r + np.array([0, r * (rise + .10), 0]); mid = b + d * r * .55 + np.array([0, r * rise * .5, 0])
            if level == 0 and r > .9: limbs.append((np.array([b, mid, e]), np.array([.0046, .0032, .0012]) * H * (1.1 - .5 * fr), 3))
            for q in range(each):
                g = 1 - .60 * (q / max(1, each - 1)) ** 1.1 if each > 1 else .78; side = (0 if q == 0 else (1 if q % 2 else -1)) * r * .24 * g; p = b + (mid - b) * min(1, g / .55) + (e - mid) * max(0, (g - .55) / .45) + np.array([-d[2], 0, d[0]]) * side + np.array([0, rng.uniform(.0, .02) * H, 0])
                u = unit(d + np.array([-d[2], 0, d[0]]) * np.sign(side) * .55 + np.array([0, .16 + rise, 0]) + rng.normal(0, .12, 3)); big = np.clip(r * .40, .032 * H, .056 * H) * (1 if level == 0 else 1.55)
                cards.append((p, u, unit(np.array([-u[0] * .3, 1., -u[2] * .3]) + rng.normal(0, .16, 3)), big * 1.15, big * .92, big * .55, 1))
        cards.append((at(H) + np.array([0, .012 * H, 0]), np.array([.03, 1., 0]), np.array([1., 0, 0]), H * .034, H * .026, H * .02, 1)); return cards, limbs, (stem[5][0], H * (start + .18), stem[5][2])
    return f


def gnarled(H, radius, count, split=.24, stems=3, leaf=.055, lump=1.):
    """Old olive or carob: a stout twisted butt that parts into a few arms under a loose round head."""
    def f(rng, level):
        fork = np.array([rng.normal(0, .05) * H, H * split, rng.normal(0, .05) * H]); s = np.linspace(0, 1, 5); limbs = [(limb(rng, (0, 0, 0), fork, 0, 5, .22), .062 * H * (1 - .30 * s) + .035 * H * np.exp(-s * 7))]; balls = []
        for k in range(stems):
            a = k * 6.283 / stems + rng.normal(0, .3); r = H * radius * rng.uniform(.42, .62); e = fork + np.array([np.cos(a) * r, H * rng.uniform(.34, .48), np.sin(a) * r]); m = limb(rng, fork - np.array([0, H * .03, 0]), e, -.08, 6, .24); limbs.append((m, np.linspace(.036 * H, .010 * H, 6), 6 if level == 0 else 4)); balls.append((e + np.array([0, .05 * H, 0]), H * radius * .60))
            for j in range(2):
                b = a + rng.uniform(-.9, .9); q = m[3] + np.array([np.cos(b) * H * radius * .5, H * rng.uniform(.10, .26), np.sin(b) * H * radius * .5]); limbs.append((limb(rng, m[3], q, 0, 4, .15), np.linspace(.012 * H, .004 * H, 4), 4 if level == 0 else 3)); balls.append((q, H * radius * rng.uniform(.34, .46)))
        n = count if level == 0 else int(count * .42); share = np.array([b[1] ** 2 for b in balls]); of = np.searchsorted(np.cumsum(share) / share.sum(), (np.arange(n) + .5) / n); cards = []
        for k in range(n):
            c, r = balls[min(of[k], len(balls) - 1)]; h = 1 - 1.5 * ((k * .7548777) % 1); a = k * 2.399963; v = np.sqrt(max(0, 1 - h * h)); d = np.array([np.cos(a) * v, h * .8, np.sin(a) * v]); p = c + d * r * rng.uniform(.6, 1.08); p[1] = max(H * .2, min(p[1], H * .99)); u = unit(unit(np.cross(d, rng.normal(0, 1, 3))) + d * .6 + np.array([0, -.1, 0])); big = H * leaf * (1 if level == 0 else 1.55)
            cards.append((p, u, unit(d + np.array([0, .6, 0]) + rng.normal(0, .3, 3)), big * 1.1, big, big * .7, 1))
        return cards, limbs, (fork[0], H * .42, fork[2])
    return f


def fan(radius, H, count):
    """Rush-like shoots that spring from one foot: broom."""
    def f(rng, level):
        cards = []; n = count if level == 0 else int(count * .45)
        for k in range(n):
            a = k * 2.399963; t = ((k + .5) / n) ** .75 * .82; d = unit(np.array([np.cos(a) * t, 1.05 - .62 * t, np.sin(a) * t])); L = H * rng.uniform(.80, 1.06) * (1 if level == 0 else 1.05); side = np.array([-np.sin(a), 0, np.cos(a)])
            cards.append((d * L * .5 * np.array([radius / H * 1.1, 1, radius / H * 1.1]) + np.array([0, -.04, 0]), d, unit(np.cross(side, d) + rng.normal(0, .35, 3)), L * .54, L * (.30 if level == 0 else .44), L * .2, 1, k % 4))
        return cards, [(np.array([[0, -.1, 0], [0, H * .15, 0]]), np.array([.03, .02]) * radius)], (0, 0, 0)
    return f


def agave(R, count):
    """A rosette of stiff grey blades: upright in the heart, flat on the ground at the rim."""
    def f(rng, level):
        cards = []; n = count if level == 0 else int(count * .55)
        for k in range(n):
            t = (k + .5) / n; a = k * 2.399963; e = 1.42 - 1.28 * t ** .8 + rng.normal(0, .05); d = np.array([np.cos(a) * np.cos(e), np.sin(e), np.sin(a) * np.cos(e)]); L = R * rng.uniform(.86, 1.08) * (.80 + .2 * t); up_ = np.array([-np.cos(a) * np.sin(e), np.cos(e), -np.sin(a) * np.sin(e)])
            cards.append((d * L * .5 + np.array([0, .06, 0]), d, up_ + rng.normal(0, .08, 3), L * .53, L * (.36 if level == 0 else .44), L * .1, 1, 4 + k % 2))
        return cards, [(np.array([[0, -.15, 0], [0, .2, 0]]), np.array([.13, .10]) * R)], (0, -.2, 0)
    return f


def flowering(radius, H, count):
    """Oleander: shoots from one stool, leaves all the way up, flowers where the sun reaches."""
    def f(rng, level):
        cards = []; n = count if level == 0 else int(count * .42)
        for k in range(n):
            a = k * 2.399963; t = np.sqrt((k + .5) / n); y = H * (.30 + .58 * np.sqrt(max(0, 1 - (.92 * t) ** 2)) * rng.uniform(.55, 1.)); p = np.array([np.cos(a) * t * radius * .8, y, np.sin(a) * t * radius * .8]); u = unit(np.array([np.cos(a) * t * .8, 1., np.sin(a) * t * .8]) + rng.normal(0, .16, 3)); big = H * (.19 if level == 0 else .29)
            cards.append((p, u, unit(np.array([np.cos(a), .35, np.sin(a)]) + rng.normal(0, .5, 3)), big * 1.15, big * .95, big * .5, 1, 6 + (rng.random() < .5)))
        return cards, [(np.array([[np.cos(q) * .1, -.1, np.sin(q) * .1], [np.cos(q) * radius * .5, H * .6, np.sin(q) * radius * .5]]), np.array([.03, .012]) * H * .5) for q in (0, 1.3, 2.6, 3.9, 5.1)], (0, H * .35, 0)
    return f


def cushion(radius, H, count):
    def f(rng, level):
        cards = []; n = count if level == 0 else int(count * .34); limbs = []
        for k in range(n):
            q = np.sqrt((k + .5) / n); a = k * 2.399963; w = 1 + .2 * np.sin(3 * a + 1); d = np.array([np.cos(a), 0, np.sin(a)])
            y = H * np.sqrt(max(.03, 1 - q * q)) * rng.uniform(.6, .92); u = unit(d * (.25 + .9 * q) + np.array([0, 1.1 - .6 * q, 0]) + rng.normal(0, .15, 3)); big = .30 * radius * (1 if level == 0 else 1.6)
            cards.append((d * radius * q * w + np.array([0, y * .8, 0]), u, unit(d + np.array([0, .5, 0]) + rng.normal(0, .3, 3)), big, big * .8, big * .6, 1))
        for k in range(7):
            a = k * 2.399963; limbs.append((limb(rng, (0, 0, 0), (np.cos(a) * radius * .7, H * .55, np.sin(a) * radius * .7), -.2, 5, .1), np.linspace(.035 * radius, .012 * radius, 5)))
        return cards, limbs, (0, -H * .3, 0)
    return f


# ---------------------------------------------------------------- sources
def make():
    S = {}
    add = lambda key, *a, **k: (S.__setitem__(key, Source(*a, **k)), setattr(S[key], 'index', len(S) - 1), say('source', key))
    add('fir', 'fir_tree_01', ['fir_tree_01_a', 'fir_tree_01_b', 'fir_tree_01_c'], ['twig'], ['bark'], 860, 170)
    add('spray', 'fir_sapling', ['fir_sapling_b', 'fir_sapling_a'], ['twigs'], ['branches'], 46, 16)
    add('pine', 'pine_tree_01', ['pine_tree_01_a', 'pine_tree_01_b', 'pine_tree_01_c'], ['twig'], ['bark'], 760, 160)
    add('island', 'island_tree_01', ['island_tree_01'], ['leaves'], ['branches'], 1500, 380)
    add('island2', 'island_tree_02', ['island_tree_02'], ['leaves'], ['branches'], 1400, 360)
    add('small', 'tree_small_02', ['tree_small_02'], ['leaves'], ['branches'], 1400, 360)
    add('jacaranda', 'jacaranda_tree', ['jacaranda_tree'], ['leaves'], ['branches'], 2600, 700)
    add('lucida', 'searsia_lucida', [f'searsia_lucida_{c}' for c in 'abc'], ['leaves'], ['twigs', 'searsia_lucida'], 130, 34)
    add('burch', 'searsia_burchellii', [f'burchellii_{c}' for c in ('large', 'medium', 'small')], ['leaves'], ['twigs'], 170, 44)
    add('othonna', 'othonna_cerarioides', [f'cerarioides_{c}' for c in 'abd'], ['leaves'], [], 90, 26)
    add('rooibos', 'wild_rooibos_bush', [f'bush_{c}' for c in 'ab'], ['leaves'], ['twigs'], 60, 18)
    return S


S = make()
import pickle
CACHE = os.path.join(SIMPLE, 'sources.pkl')
if os.path.exists(CACHE):
    for s, q in zip(S.values(), pickle.load(open(CACHE, 'rb'))): s.__dict__.update(q)
else:
    for s in S.values(): s.layer(); [s.frames(n, l) for n in s.trees for l in (0, 1)]
    for s in S.values(): s.clusters = {k: ([f[:6] for f in F], np.array([[[0, P[..., 1].max(), 0]]])) for k, (F, P) in s.clusters.items()}
    pickle.dump([dict(rgb=s.rgb, alpha=s.alpha, normal=s.normal, mean=s.mean, clusters=s.clusters) for s in S.values()], open(CACHE, 'wb'))
def bloom(s):
    """Three drawn plants on one sheet, twice, near and far: Spanish broom, agave blades, oleander."""
    import cv2
    A = np.zeros((SIZE, SIZE), np.float32); C = np.zeros((SIZE, SIZE, 3), np.float32); g = np.random.default_rng(21); K = 1024
    for tile in range(16):
        c = np.zeros((K, K, 3), np.float32); a = np.zeros((K, K), np.float32); far = tile >= 8; part = tile % 8
        if part in (4, 5):                                                                 # one agave blade, its rim paler and toothed
            v = np.linspace(0, 1, 60); w = K * .235 * (np.minimum(1, .58 + v * 1.7) * np.clip(1 - v, 0, 1) ** .62 * 1.18); x = 16 + v * (K - 40); mid = K / 2 + (part - 4.5) * 34 * np.sin(v * 3.1); rim = np.concatenate([np.stack([x, mid - w], -1), np.stack([x, mid + w], -1)[::-1]]); base = np.array([.150, .225, .165]) * (1.05 if part == 4 else .92)
            cv2.fillPoly(c, [rim.astype(np.int32)], (base * 1.55).tolist(), cv2.LINE_AA); cv2.fillPoly(a, [rim.astype(np.int32)], 1., cv2.LINE_AA)
            for q in np.linspace(.90, 0, 26): inner = np.concatenate([np.stack([x[:-3], (mid - w * q)[:-3]], -1), np.stack([x[:-3], (mid + w * q)[:-3]], -1)[::-1]]); cv2.fillPoly(c, [inner.astype(np.int32)], (base * (.62 + .62 * q ** 1.5 + g.normal(0, .02))).tolist(), cv2.LINE_AA)
            for q in range(3, 54, 3):
                for sg in (-1, 1): y0 = mid[q] + sg * w[q]; tri_ = np.array([(x[q] - 8, y0 - sg * 4), (x[q] + 8, y0 - sg * 4), (x[q] + 5, y0 + sg * 13)], np.int32); cv2.fillPoly(c, [tri_], (.10, .06, .035), cv2.LINE_AA); cv2.fillPoly(a, [tri_], 1., cv2.LINE_AA)
            cv2.line(c, (int(x[-5]), int(mid[-5])), (K - 14, int(mid[-1])), (.07, .04, .03), 11, cv2.LINE_AA); cv2.line(a, (int(x[-5]), int(mid[-5])), (K - 14, int(mid[-1])), 1., 11, cv2.LINE_AA)
        elif part in (6, 7):                                                               # oleander: long dark leaves in threes, a head of flowers
            pink = np.array([.72, .115, .22]) if part == 6 else np.array([.78, .36, .42])
            for j in range(9):
                turn_ = g.normal(0, .42); L = g.uniform(.62, .95); tip = (30 + L * (K - 130) * np.cos(turn_), K / 2 + L * K * .62 * np.sin(turn_)); cv2.line(c, (24, K // 2), tuple(int(q) for q in tip), (.12, .11, .05), 9, cv2.LINE_AA); cv2.line(a, (24, K // 2), tuple(int(q) for q in tip), 1., 9, cv2.LINE_AA)
                for f in np.linspace(.18, .97, 10):
                    for sg in (-1, 0, 1):
                        o = np.array([24 + (tip[0] - 24) * f, K / 2 + (tip[1] - K / 2) * f]); w = turn_ + sg * .62 + g.normal(0, .12); q = o + np.array([np.cos(w), np.sin(w)]) * 62; cv2.ellipse(c, tuple(int(t) for t in q), (66, 11), np.degrees(w), 0, 360, (np.array([.060, .105, .040]) * g.uniform(.6, 1.7)).tolist(), -1, cv2.LINE_AA); cv2.ellipse(a, tuple(int(t) for t in q), (66, 11), np.degrees(w), 0, 360, 1., -1, cv2.LINE_AA)
                if j % 3 != 2:
                    for _ in range(15): q = (int(tip[0] + g.normal(18, 30)), int(tip[1] + g.normal(0, 34))); r = int(g.uniform(15, 24)); cv2.circle(c, q, r, (pink * g.uniform(.7, 1.15)).tolist(), -1, cv2.LINE_AA); cv2.circle(a, q, r, 1., -1, cv2.LINE_AA); cv2.circle(c, q, 5, (.85, .70, .55), -1, cv2.LINE_AA)
        for j in range((46 if far else 30) if part < 4 else 0):
            turn_, bow, L = g.normal(0, .34), g.normal(0, .30), g.uniform(.62, .98); v = np.linspace(0, 1, 26); x = 30 + v * L * (K - 60) * np.cos(turn_ * .6); y = K / 2 + g.normal(0, 26) + (v * turn_ + v * v * bow) * K * .42; pts = np.round(np.column_stack([x, y]) * 16).astype(np.int32)[:, None]
            green = np.array([.095, .135, .045]) * g.uniform(.55, 1.5); cv2.polylines(c, [pts], False, green.tolist(), 5 if far else 7, cv2.LINE_AA, 4); cv2.polylines(a, [pts], False, 1., 5 if far else 7, cv2.LINE_AA, 4)
            for f in g.uniform(.42, 1., 5 if g.random() < .45 else 0):
                q = np.array([np.interp(f, v, x), np.interp(f, v, y)]) + g.normal(0, 9, 2); r = g.uniform(9, 17) * (.8 if far else 1.); yellow = np.array([.80, .56, .018]) * g.uniform(.7, 1.12)
                for e in (0, 1): o = (int(q[0] + e * r * .7), int(q[1] - e * r * .5)); cv2.ellipse(c, o, (int(r), int(r * .62)), g.uniform(0, 180), 0, 360, (yellow * (1 - .22 * e)).tolist(), -1, cv2.LINE_AA); cv2.ellipse(a, o, (int(r), int(r * .62)), 0, 0, 360, 1., -1, cv2.LINE_AA)
        c, a = cv2.resize(c, (512, 512), interpolation=cv2.INTER_AREA), cv2.resize(a, (512, 512), interpolation=cv2.INTER_AREA); m = tile // 4 * 512, tile % 4 * 512
        w = (a > .1).astype(np.float32); near = np.where(w[..., None] > 0, c / np.maximum(a, .1)[..., None], 0)
        for r in (5, 21, 101): bw = cv2.blur(w, (r, r)); bc = cv2.blur(near * w[..., None], (r, r)); k = (w < .5) & (bw > .003); near[k] = (bc / np.maximum(bw, 1e-5)[..., None])[k]; w = np.maximum(w, k)
        C[m[0]:m[0] + 512, m[1]:m[1] + 512] = near; A[m[0]:m[0] + 512, m[1]:m[1] + 512] = a
    s.rgb, s.alpha = C, np.clip(A, 0, 1); s.normal = np.dstack([np.zeros((SIZE, SIZE, 2), np.float32), np.ones((SIZE, SIZE), np.float32)]); s.mean = (C * A[..., None]).sum((0, 1)) / A.sum()
    Image.fromarray(np.dstack([srgb8(s.rgb), (s.alpha * 255).astype(np.uint8)])).save(os.path.join(SIMPLE, f'leaf{s.index}.png'), compress_level=1)
bloom(S['fir'])
say('captured', {k: srgb8(s.mean).tolist() for k, s in S.items()})
fb, pb = (S['fir'], 'fir_tree_01_bark', 1.1), (S['pine'], 'pine_tree_01_bark', 1.3)
sb = (S['small'], 'tree_small_02_trunk', 2.2)
MODELS = [
    # high woods: black pine from the pole to the flat-topped veteran, and the wind-combed ones at the treeline. The keys are read by the native side.
    grown('spruce1', S['pine'], 23, pb, blackpine(23, .165, 400, .36, .62), tint=(.70, .98, .66), seed=1), grown('spruce2', S['pine'], 18, pb, blackpine(18, .19, 360, .28, .45), tint=(.78, 1.08, .70), seed=2),
    grown('spruce3', S['pine'], 26, pb, blackpine(26, .15, 420, .46, .82), tint=(.66, .92, .62), seed=3), grown('spruce4', S['pine'], 7.5, pb, blackpine(7.5, .26, 150, .05, .12, 5.), tint=(.86, 1.18, .74), seed=4),
    grown('larch1', S['pine'], 14, pb, blackpine(14, .25, 260, .22, .72, 4., .8), tint=(.80, 1.08, .74), seed=5), grown('larch2', S['pine'], 9.5, pb, blackpine(9.5, .30, 200, .14, .55, 4.2, 1.1), tint=(.86, 1.14, .76), seed=6),
    grown('fir1', S['pine'], 20, pb, blackpine(20, .22, 380, .40, .95, 3.8), tint=(.68, .95, .64), seed=41), grown('fir2', S['island2'], 6.4, (S['island2'], 'island_tree_02', 2.), gnarled(6.4, .56, 560, .20, 4, .058), tint=(.62, .78, .62), seed=42),
    grown('fir3', S['fir'], 1.35, sb, agave(1.45, 30), seed=10),                         # the keys stay in order; this one is agave, pine2 below oleander
    scanned('pine1', S['pine'], 'pine_tree_01_a', ['pine_a'], 1.0, tint=(.80, 1.10, .74)), grown('pine2', S['fir'], 2.7, sb, flowering(1.35, 2.7, 92), seed=43), scanned('pine3', S['pine'], 'pine_tree_01_c', ['pine_c'], 1.0, tint=(.80, 1.10, .74)),
    # lower woods: holm oak, manna ash
    scanned('oak1', S['island'], 'island_tree_01', ['island1', 'island1_b'], 2.35, tint=(.54, .68, .60)), scanned('oak2', S['island2'], 'island_tree_02', ['island2', 'island2_b'], 2.7, tint=(.50, .62, .55)),
    scanned('ash', S['small'], 'tree_small_02', ['small2', 'small2_b'], 2.7, tint=(1.0, .86, .56)), scanned('walnut', S['jacaranda'], 'jacaranda_tree', ['jacaranda'], .72, tint=(.8, .86, .6)),
    grown('beech1', S['island'], 21, sb, crown(21, .30, .16, 1080, 11, .8, .043), tint=(.72, .82, .60), seed=7), grown('beech2', S['small'], 17, sb, crown(17, .34, .14, 980, 11, .7, .047), tint=(1.02, .86, .54), seed=8),
    grown('poplar', S['small'], 22, sb, crown(22, .17, .10, 900, 13, .55, .037, 1.), tint=(1.04, .90, .62), seed=9),
    # coast: Aleppo pines
    grown('stonepine1', S['pine'], 14, pb, aleppo(14, .27, 9, 440, .13), tint=(.96, 1.30, .78), seed=10), grown('stonepine2', S['pine'], 11, pb, aleppo(11, .33, 8, 410, .24, .36), tint=(1.02, 1.34, .76), seed=11),
    grown('stonepine3', S['pine'], 17, pb, aleppo(17, .23, 11, 450, .07, .48), tint=(.92, 1.26, .78), seed=12),
    grown('cypress1', S['othonna'], 14, fb, column(14, .076, 430), tint=(.38, .49, .33), seed=13), grown('cypress2', S['othonna'], 11, fb, column(11, .092, 380), tint=(.42, .53, .35), seed=14),
    grown('olive1', S['othonna'], 5.4, (S['island2'], 'island_tree_02', 2.), gnarled(5.4, .50, 500), tint=(.92, .95, .90), seed=15), grown('olive2', S['othonna'], 4.6, (S['island2'], 'island_tree_02', 2.), gnarled(4.6, .56, 460, .22, 4), tint=(.86, .90, .84), seed=16),
    # thicket
    grown('mugo1', S['pine'], 1.7, pb, cushion(1.9, 1.7, 120), tint=(.86, 1.22, .76), seed=17), grown('mugo2', S['pine'], 1.15, pb, cushion(1.4, 1.15, 90), tint=(.94, 1.28, .78), seed=18),
    scanned('lucida1', S['lucida'], 'searsia_lucida_a', ['lucida_a'], 1.05, tint=(.62, .72, .5)), scanned('lucida2', S['lucida'], 'searsia_lucida_c', ['lucida_c'], 1.05, tint=(.7, .76, .52)),
    scanned('burch1', S['burch'], 'burchellii_medium', ['burch_medium'], .9), scanned('burch2', S['burch'], 'burchellii_small', ['burch_small'], 1.),
    scanned('heath1', S['othonna'], 'cerarioides_a', ['othonna_a'], .8, tint=(.68, .76, .52)), scanned('heath2', S['othonna'], 'cerarioides_d', ['othonna_d'], 1., tint=(.74, .8, .54)),
    grown('broom1', S['fir'], 1.7, sb, fan(1.05, 1.7, 84), tint=(1.25, 1.25, 1.1), seed=19), grown('broom2', S['fir'], 1.2, sb, fan(.85, 1.2, 66), tint=(1.15, 1.25, 1.1), seed=20),
    grown('firling1', S['spray'], 2.4, fb, column(2.4, .24, 92), tint=(.66, .84, .86), seed=21), grown('firling2', S['spray'], .85, fb, cushion(1.35, .85, 84), tint=(.70, .86, .82), seed=22),
]
say('models', len(MODELS))

# ---------------------------------------------------------------- flowers and ferns: photographed from three sides and above
HERBS = [('daisy', None, 'smilje', 1.25, (1.15, 1.15, 1.1)), ('bluebell', None, 'lavanda', .95, (.92, .92, .88)), ('dandelion', 'dandelion_01', 'dandelion_01_a', 1.3, (.75, .85, .7)),
         ('celandine', 'celandine_01', 'celandine_01_b', 1.2, (.8, .9, .7)), ('violet', 'periwinkle_plant', 'plant_01', .9, (.8, .88, .8)), ('nettle', None, 'kadulja', 1.5, (1., 1., 1.)),
         ('weed', 'weed_plant_02', 'weed_plant_02_a', 1.6, (.7, .8, .6)), ('tuft1', 'grass_medium_02', 'grass_medium_02_e', 1.15, (1.55, 1.02, .62)), ('tuft2', 'grass_medium_01', 'large_a', 1.6, (.86, .78, .55)),
         ('reed', 'shrub_03', 'shrub_03_a', 1.2, (.8, .9, .7)), ('fern1', 'fern_02', 'fern_02_b', .95, (.60, .62, .44)), ('fern2', 'fern_02', 'fern_02_c', 1.05, (.68, .66, .42))]
class Herbs: pass
def drawn(name, view):
    """Immortelle or lavender from the side or from above: colour, normal and alpha of one tile."""
    import cv2
    K = 1024; c, a = np.zeros((K, K, 3), np.float32), np.zeros((K, K), np.float32); g = np.random.default_rng(len(name) * 10 + view); lav = name == 'lavanda'; sage = name == 'kadulja'; n = 84 if lav else 34 if sage else 70
    for j in range(n):
        if view < 3: q = (j + g.uniform(0, 1)) / n * 2 - 1; L = (.92 - .42 * q * q) * g.uniform(.72, 1.02); x0, y0 = K / 2 + q * K * .10, K - 8; x1, y1 = K / 2 + q * K * .43 + g.normal(0, 12), K - 8 - L * (K - 40)
        else: b = j * 2.399963; q = np.sqrt((j + .5) / n); x0, y0 = K / 2 + np.cos(b) * q * 60, K / 2 + np.sin(b) * q * 60; x1, y1 = K / 2 + np.cos(b) * q * K * .43, K / 2 + np.sin(b) * q * K * .43
        v = np.linspace(0, 1, 14); x = x0 + (x1 - x0) * v ** 1.35; y = y0 + (y1 - y0) * v; pts = np.round(np.column_stack([x, y]) * 16).astype(np.int32)[:, None]; green = (np.array([.16, .20, .10]) if lav else np.array([.20, .245, .165]) if sage else np.array([.24, .27, .19])) * g.uniform(.6, 1.25)
        cv2.polylines(c, [pts], False, green.tolist(), 6, cv2.LINE_AA, 4); cv2.polylines(a, [pts], False, 1., 6, cv2.LINE_AA, 4)
        for f in g.uniform(.08, .62, 9):                                                # narrow silver leaves
            if sage:                                                                    # broad grey leaves, up to two thirds
                p = (int(np.interp(f * 1.15, v, x) + g.normal(0, 26)), int(np.interp(f * 1.15, v, y) + g.normal(0, 14))); r = (int(g.uniform(26, 40)), int(g.uniform(9, 14))); w = g.uniform(-75, 75) + (0 if view < 3 else 90); cv2.ellipse(c, p, r, w, 0, 360, (green * g.uniform(.8, 1.35)).tolist(), -1, cv2.LINE_AA); cv2.ellipse(a, p, r, w, 0, 360, 1., -1, cv2.LINE_AA); continue
            p = np.array([np.interp(f, v, x), np.interp(f, v, y)]); e = p + np.array([g.choice([-1, 1]) * g.uniform(20, 44), -g.uniform(16, 46)]) * (1 if view < 3 else .6); cv2.line(c, tuple(p.astype(int).tolist()), tuple(e.astype(int).tolist()), (green * 1.15).tolist(), 6, cv2.LINE_AA); cv2.line(a, tuple(p.astype(int).tolist()), tuple(e.astype(int).tolist()), 1., 6, cv2.LINE_AA)
        if sage:
            for f in np.linspace(.76, 1., 6) if j % 4 == 0 else ():
                p = (int(np.interp(f, v, x) + g.normal(0, 7)), int(np.interp(f, v, y))); col = (np.array([.20, .16, .40]) * g.uniform(.7, 1.3)).tolist(); cv2.circle(c, p, 9, col, -1, cv2.LINE_AA); cv2.circle(a, p, 9, 1., -1, cv2.LINE_AA)
        elif lav:
            for f in np.linspace(.70, 1., 8):
                p = (int(np.interp(f, v, x) + g.normal(0, 3)), int(np.interp(f, v, y))); r = int(15 * (1.15 - .5 * (f - .7) / .3)); col = (np.array([.20, .115, .46]) * g.uniform(.65, 1.35)).tolist(); cv2.ellipse(c, p, (r, max(4, r - 4)), 0, 0, 360, col, -1, cv2.LINE_AA); cv2.ellipse(a, p, (r, max(4, r - 4)), 0, 0, 360, 1., -1, cv2.LINE_AA)
        else:
            for _ in range(11):
                p = (int(x1 + g.normal(0, 24)), int(y1 + g.normal(0, 9 if view < 3 else 22))); r = int(g.uniform(8, 13)); col = (np.array([.74, .47, .035]) * g.uniform(.7, 1.15)).tolist(); cv2.circle(c, p, r, col, -1, cv2.LINE_AA); cv2.circle(a, p, r, 1., -1, cv2.LINE_AA)
    c, a = cv2.resize(c, (512, 512), interpolation=cv2.INTER_AREA), np.clip(cv2.resize(a, (512, 512), interpolation=cv2.INTER_AREA), 0, 1)
    return np.dstack([c, a]), np.dstack([np.full((512, 512, 2), .5, np.float32) * a[..., None], a, a])


def herbs():
    import cv2
    out = []; sheets = []
    for q, (name, model, node, scale, tint) in enumerate(HERBS):
        if model:
            folder = os.path.join(SCANS, model); ms, mat = load(folder)
            for m in mat.values(): m['colour'] = alpha_map(folder, m['colour'])
            L = [m for m in ms if node in m.name]; P = np.concatenate([m.p.reshape(-1, 3) for m in L]); lo, hi = P.min(0), P.max(0)
        else: L = []; lo, hi = np.array([-.24, 0, -.24]), np.array([.24, .36, .24]); P = np.array([lo, hi]) * (.71, 1, .71)
        base = np.array([(lo[0] + hi[0]) / 2, 0, (lo[2] + hi[2]) / 2]); wide = np.percentile(np.linalg.norm((P - base)[:, [0, 2]], axis=1), 99) * 1.02; tall = hi[1] * 1.01; low = min(0, lo[1])
        if q % 4 == 0: sheets.append((np.zeros((SIZE, SIZE, 4), np.float32), np.zeros((SIZE, SIZE, 4), np.float32)))
        A, B = sheets[-1]; items, keep = [], []
        for m in L:
            va, b = R.upload(m); keep += [va, b]; z = mat[m.material]; items.append((va, z['colour'], z['normal'], .35, (1, 1, 1)))
        M = Model(name); M.scale, M.tint, M.herb = scale, tint, True; M.lod = [Batch(), Batch(), Batch()]; layer = len(S) + q // 4
        for k in range(4):
            if k < 3:
                a = k * np.pi / 3 + .3; r_, u_, f_ = np.array([np.cos(a), 0, np.sin(a)]), np.array([0, 1., 0]), np.array([np.sin(a), 0, -np.cos(a)]); f_ = np.cross(u_, r_); c = base + np.array([0, (tall + low) / 2, 0]); half = (wide, (tall - low) / 2)
            else: r_, u_, f_, c, half = np.array([1., 0, 0]), np.array([0, 0, -1.]), np.array([0, -1., 0]), base + np.array([0, tall / 2, 0]), (wide, wide)
            a_, b_ = R.draw(items, r_, u_, f_, c, half, 512, 512, 4, depth=max(half) * 3) if model else drawn(node, k)
            y, x = (q % 4) * 512, k * 512; A[y:y + 512, x:x + 512] = a_; B[y:y + 512, x:x + 512] = b_
            T = np.array([[(k + .5 + .49 * i) / 4, (q % 4 + .5 - .49 * j) / 4] for j in (-1, 1) for i in (-1, 1)])
            V = np.array([c - base + r_ * half[0] * i * .98 + u_ * half[1] * j * .98 for j in (-1, 1) for i in (-1, 1)])
            if k == 3: V[:, 1] = tall * .62
            N = unit(np.array([0, 1., 0]) + (V * np.array([1, 0, 1])) / wide * .35)
            for lv in ((0, 1) if k in (0, 2) else (0,)): M.lod[lv].add(V, N, T, .45 + .55 * np.clip(V[:, 1] / tall, 0, 1), np.clip(V[:, 1] / tall, 0, 1), .5, layer, [0, 1, 2, 2, 1, 3], 1)
        for lv in (2,): M.lod[lv] = M.lod[1]
        for b in keep: b.release()
        out.append(M)
    for i, (A, B) in enumerate(sheets):
        h = Herbs(); al = A[..., 3]; rgb = A[..., :3] / np.maximum(al, 1e-3)[..., None]; n = B[..., :3] / np.maximum(al, 1e-3)[..., None] * 2 - 1
        w = (al > .02).astype(np.float32); have = w > 0; C = np.where(have[..., None], rgb, 0)
        for r in (5, 15, 61):
            bw = cv2.blur(w, (r, r)); bc = cv2.blur(C * w[..., None], (r, r)); f = ~have & (bw > .003); C[f] = (bc / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
        h.rgb, h.alpha, h.index = C.astype(np.float32), np.clip(al * 1.25, 0, 1).astype(np.float32), len(S)
        h.normal = np.where((al > .02)[..., None], unit(n), np.array([0, 0, 1.])).astype(np.float32); S[f'herbs{i}'] = h
        Image.fromarray(np.dstack([srgb8(h.rgb), (h.alpha * 255).astype(np.uint8)])).save(os.path.join(SIMPLE, f'leaf{h.index}.png'), compress_level=1)
    return out
ROCK, rock_names = [], {}
def stone(name, out, model, scale):
    M = Model(name); M.lod = [Batch() for _ in range(3)]; M.scale, M.tint, M.rock = scale, (1, 1, 1), True
    z = np.load(os.path.join(SIMPLE, out + '.npz')); _, mat = load(os.path.join(SCANS, model)) if model not in rock_names else (0, rock_names[model][1])
    if model not in rock_names: rock_names[model] = (128 + len(ROCK), mat); q = mat[str(z['m0'][0])]; ROCK.append((q['colour'], q['normal']))
    top = z['p0'][..., 1].max(); mid = z['p0'].reshape(-1, 3); c = (mid.min(0) + mid.max(0)) / 2 * np.array([1, 0, 1])
    import torch
    for k in range(3):
        j = min(3, k if k == 0 else k + (0 if out in ('log', 'stump') else 0)); p = z[f'p{j}'] - c if f'p{j}' in z else z['p2'] - c
        y = p.reshape(-1, 3)[:, 1]; low = y.min(); span = y.max() - low
        n = z[f'n{j}'] if f'n{j}' in z else z['n2']; t = z[f't{j}'] if f't{j}' in z else z['t2']
        q = p.reshape(-1, 3); key = np.round(np.column_stack([q * 4096, n.reshape(-1, 3) * 40, t.reshape(-1, 2) * 8192])).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        M.lod[k].add(q[first], n.reshape(-1, 3)[first], t.reshape(-1, 2)[first], .72 + .28 * np.clip((q[first, 1] - low) / (span * .5), 0, 1), 0, .5, rock_names[model][0], inv.ravel(), 0)
    return M
MODELS += [stone('boulder1', 'boulder1', 'boulder_01', 1.4), stone('boulder2', 'boulder2', 'namaqualand_boulder_02', 1.3), stone('boulder3', 'boulder3', 'namaqualand_boulder_03', 1.5)]
MODELS += [stone(f'moss{k}', f'moss{k}', 'rock_moss_set_01', 1.) for k in range(1, 7)] + [stone(f'moss{k}', f'moss{k}', 'rock_moss_set_02', 1.) for k in (7, 9, 10, 11, 12, 13)]
MODELS += [stone('cliff1', 'cliff1', 'namaqualand_cliff_01', 1.6), stone('cliff2', 'cliff2', 'namaqualand_cliff_02', 1.5), stone('crag', 'mountainside', 'mountainside', 1.6), stone('face1', 'face1', 'rock_face_01', 1.6), stone('face2', 'face2', 'rock_face_02', 1.8),
           stone('log', 'log', 'dead_tree_trunk_02', 1.6), stone('stump', 'stump', 'tree_stump_01', 1.)]
say('rocks', len(MODELS), len(ROCK))
MODELS += herbs(); say('herbs', len(MODELS))
# ---------------------------------------------------------------- far images
IMP = '''#version 330
uniform sampler2D colour; uniform float cut;
in vec3 N; in vec2 T; in float D; in float O; in vec3 P;
layout(location=0) out vec4 c; layout(location=1) out vec4 m;
void main(){ vec4 a=texture(colour,T); if(cut>0.&&a.a<cut) discard;
  c=vec4(pow(a.rgb,vec3(2.2))*O,1.); m=vec4(normalize(N)*.5+.5,D*.5+.5); }'''
from gltf import VERT
imp = R.ctx.program(vertex_shader=VERT, fragment_shader=IMP); base_prog = R.prog
FR, PX = 8, 192
P = Pack(OUT, 'plants')
V, I, table = [], [], []; vo = io = 0
crownC, crownN = [], []
os.makedirs(PREVIEW or SIMPLE, exist_ok=True)
for q, M in enumerate(MODELS):
    entry = dict(name=M.name, scale=M.scale, tint=list(M.tint), lods=[])
    for L in M.lod:
        v, i = L.done(); entry['lods'].append([io, len(i), vo]); V.append(v); I.append(i); vo += len(v); io += len(i)
    v, i = M.lod[0].done(); p = v['p']
    c = (p.min(0) + p.max(0)) / 2; r = np.linalg.norm(p - c, axis=1).max() * 1.01
    entry.update(centre=c.tolist(), radius=float(r), height=float(p[:, 1].max()), triangles=[len(L.done()[1]) // 3 for L in M.lod], image=len(crownC))
    if hasattr(M, 'herb'): entry['image'] = -2; entry['radius'] = float(np.linalg.norm(p - c, axis=1).max()); table.append(entry); continue
    if hasattr(M, 'rock'): entry['image'] = -1; table.append(entry); say(M.name, entry['triangles'], (p.max(0) - p.min(0)).round(1).tolist()); continue
    tri = i.reshape(-1, 3); lay = v['d'][tri[:, 0], 3]; nrm = v['n'][..., :3].astype(np.float32) / 127; ao = v['d'][:, 0].astype(np.float32) / 255
    R.prog, R.plain = imp, True; items, keep = [], []
    for l in np.unique(lay):
        t = tri[lay == l]; m = Mesh('', '', p[t], nrm[t], v['t'][t])
        va, b = R.upload(m); b.write(np.concatenate([m.p, m.n, m.t, ao[t][..., None]], 2).astype('f4').tobytes()); keep += [va, b]
        items.append((va, os.path.join(SIMPLE, f'leaf{l}.png') if l < 64 else BARK[l - 64][0], None, .42 if l < 64 else 0., (1, 1, 1)))
    A, B = np.zeros((FR * PX, FR * PX, 4), np.float32), np.zeros((FR * PX, FR * PX, 4), np.float32)
    for y in range(FR):
        for x in range(FR):
            e = np.array([x, y]) / (FR - 1) * 2 - 1; px, pz = (e[0] - e[1]) / 2, (e[0] + e[1]) / 2; d = unit(np.array([px, max(0., 1 - abs(px) - abs(pz)), pz]))
            right = unit(np.cross([0, 1., 0], d)) if abs(d[1]) < .999 else np.array([1., 0, 0]); up = np.cross(d, right)
            # colours keep the crown's own frame; the normal is stored in object space
            a, b = R.draw(items, right, up, -d, c, (r, r), PX, PX, 3, depth=r)
            A[y * PX:(y + 1) * PX, x * PX:(x + 1) * PX] = a; B[y * PX:(y + 1) * PX, x * PX:(x + 1) * PX] = b
    for k in keep: k.release()
    R.prog, R.plain = base_prog, False
    al = A[..., 3]; rgb = A[..., :3] / np.maximum(al, 1e-3)[..., None]; nb = B / np.maximum(al, 1e-3)[..., None]
    import cv2
    w = (al > .03).astype(np.float32); have = w > 0; C = np.dstack([rgb, nb]) * w[..., None]
    for rr in (3, 7, 15, 31):
        bw = cv2.blur(w, (rr, rr)); bc_ = np.dstack([cv2.blur(C[..., k] * w, (rr, rr)) for k in range(7)]); f = ~have & (bw > .003)
        C[f] = (bc_ / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
    C[~have] = np.r_[(rgb * al[..., None]).sum((0, 1)) / max(1, al.sum()), .5, .8, .5, .5]
    crownC.append(colour_chain(C[..., :3].astype(np.float32), al.astype(np.float32), coverage=.45, levels=7)); crownN.append(mask_chain(halve(C[..., 3:].astype(np.float32)), levels=6))
    if PREVIEW: Image.fromarray(srgb8(C[..., :3] * al[..., None] * 1.6 + (1 - al[..., None]) * .7)[PX * 0:PX * 1, :PX]).save(f'{PREVIEW}/{q:02}_{M.name}.png'); Image.fromarray(srgb8(C[..., :3] * al[..., None] * 1.6 + (1 - al[..., None]) * .7)).resize((1024, 1024)).save(f'{PREVIEW}/all_{M.name}.jpg')
    table.append(entry); say(M.name, entry['triangles'], round(float(p[:, 1].max() * M.scale), 1), 'm')
P.texture('leaf', 'bc7-rgba-unorm-srgb', SIZE, SIZE, [colour_chain(s.rgb, s.alpha, coverage=.45) for s in S.values()], '2d-array')
P.texture('leafNormal', 'bc5-rg-unorm', SIZE, SIZE, [normal_chain(s.normal[..., :2]) for s in S.values()], '2d-array')
bk, bn = [], []
for c, n in BARK:
    f = lambda q: np.asarray(Image.open(q).convert('RGB').resize((1024, 1024), Image.LANCZOS)).astype(np.float32) / 255
    bk.append(colour_chain(linear(f(c)).astype(np.float32), np.ones((1024, 1024), np.float32))); x = f(n) * 2 - 1; bn.append(normal_chain((x / np.linalg.norm(x, axis=2, keepdims=True))[..., :2]))
P.texture('bark', 'bc7-rgba-unorm-srgb', 1024, 1024, bk, '2d-array'); P.texture('barkNormal', 'bc5-rg-unorm', 1024, 1024, bn, '2d-array')
rk, rn = [], []
for c, n in ROCK:
    f = lambda q: np.asarray(Image.open(q).convert('RGB').resize((2048, 2048), Image.LANCZOS)).astype(np.float32) / 255
    rk.append(colour_chain(linear(f(c)).astype(np.float32), np.ones((2048, 2048), np.float32))); x = f(n) * 2 - 1; rn.append(normal_chain((x / np.linalg.norm(x, axis=2, keepdims=True))[..., :2]))
P.texture('rock', 'bc7-rgba-unorm-srgb', 2048, 2048, rk, '2d-array'); P.texture('rockNormal', 'bc5-rg-unorm', 2048, 2048, rn, '2d-array'); say('rock scans')
P.texture('crown', 'bc7-rgba-unorm-srgb', FR * PX, FR * PX, crownC, '2d-array'); P.texture('crownNormal', 'bc7-rgba-unorm', FR * PX // 2, FR * PX // 2, crownN, '2d-array')
P.db['vertices'] = P.put(np.concatenate(V)); P.db['indices'] = P.put(np.concatenate(I).astype(np.uint32)); P.db['models'] = table
P.close(); say('done', vo, io)
