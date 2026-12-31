"""Trees from nothing: leaves drawn by rule, branches that share the space of a crown between them, bark without a seam,
and an all-round far image of each. Takes the place of the broadleaved trees in the plant pack; pines, shrubs, rocks and
herbs stay as they are.
   py -3.12 tools/karta/drvo.py IN OUT WORK [preview folder]
IN holds plants.* as they were before this step and sites.* for the bark: build-release/checks/before-new-croatia/bin-data/wild. Leaves are kept in WORK between runs."""
import sys, os, json, time, math, zlib, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numba as nb, cv2, texture2ddecoder as T2
from PIL import Image
from oven import Renderer, Mesh, srgb8, VERT
from bc import colour_chain, normal_chain, mask_chain, linear, halve
from store import Pack
IN, OUT, W = sys.argv[1:4]; PREVIEW = sys.argv[4] if len(sys.argv) > 4 else None; os.makedirs(W, exist_ok=True)
if PREVIEW: os.makedirs(PREVIEW, exist_ok=True)
t0 = time.time(); say = lambda *a: print(*a, round(time.time() - t0, 1), 's', flush=True)
R = Renderer(); SIZE = 2048
unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)
db = json.load(open(IN + '/plants.json', encoding='utf-8')); raw = np.memmap(IN + '/plants.bin', np.uint8, 'r'); get = lambda r: raw[r[0]:r[0] + r[1]]
VERTEX = np.dtype([('p', '<f4', 3), ('t', '<f4', 2), ('n', 'i1', 4), ('d', 'u1', 4)])
if 'grown' in db: raise SystemExit('Start from the pack before this step: ' + IN)

# ---------------------------------------------------------------- leaves
def leaf_image(kind, seed):
    """One leaf, foot to tip upwards: colour with coverage, and its normals."""
    h, w = 512, 256; rng = np.random.default_rng(seed); y, x = np.mgrid[0:h, 0:w]; t = 1 - (y + .5) / h; u = (x + .5) / w * 2 - 1
    stalk = K[kind]['stalk']; s = np.clip((t - stalk) / (1 - stalk), 0, 1); f = K[kind]['shape'](s); inside = np.abs(u) < f; inside &= t > stalk
    a = np.where(inside, 1., 0.); a[(t <= stalk + .02) & (np.abs(u) < .035)] = 1
    v = np.abs(u); n = K[kind]['veins']; q = (s - v * K[kind]['rake']) * n; vein = np.exp(-((q - np.round(q)) / .085) ** 2) * np.clip(1 - v / np.maximum(f, 1e-3), 0, 1) ** .4; mid = np.exp(-(v / .035) ** 2)
    noise = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 14); noise /= noise.std() + 1e-6; fine = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 2.2); fine /= fine.std()
    petal = 'bloom' in K[kind] and seed == 2; c = np.array(K[kind]['bloom' if petal else 'colour'], float) / 255; c = c ** 2.2; dry = np.array([.36, .25, .09]) ** 2.2 * 2.2
    col = c[None, None] * (1 + .10 * noise + .05 * fine)[..., None]; pale = c * np.array([1.55, 1.42, 1.25]); col = col * (1 - .42 * vein[..., None]) + pale * .42 * vein[..., None]; col = col * (1 - .7 * mid[..., None]) + pale * 1.1 * .7 * mid[..., None]
    rim = np.clip(1 - (f - v) / .07, 0, 1) * inside * (noise > .6) * rng.uniform(0, .8); col = col * (1 - rim[..., None]) + dry * rim[..., None]
    bump = -.9 * vein - 1.6 * mid + .5 * np.cos((q - np.round(q)) * 6.283) * .5; bump = cv2.GaussianBlur(bump.astype(np.float32), (0, 0), 1.5); gx, gy = np.gradient(bump, axis=1) * 5, np.gradient(bump, axis=0) * 5
    N = np.dstack([-gx, gy, np.ones_like(gx)]); N /= np.linalg.norm(N, axis=2, keepdims=True); p = f'{W}/{kind}{seed}'
    m = (a > 0).astype(np.float32); have = m > 0; C = np.where(have[..., None], col, 0).astype(np.float32)
    for r in (5, 21, 81): bw = cv2.blur(m, (r, r)); bc = cv2.blur(C * m[..., None], (r, r)); g = ~have & (bw > .003); C[g] = (bc / np.maximum(bw, 1e-5)[..., None])[g]; have |= g; m = have.astype(np.float32)
    a = cv2.GaussianBlur(a.astype(np.float32), (0, 0), 1.)
    Image.fromarray(np.dstack([srgb8(np.clip(C, 0, 1)), (a * 255).astype(np.uint8)])).save(p + '.png'); Image.fromarray(((N * .5 + .5) * 255).astype(np.uint8)).save(p + '_n.png'); return p + '.png', p + '_n.png'


K = {
    'beech': dict(shape=lambda s: .60 * np.sin(np.pi * s ** .82) ** .92 * (1 + .02 * np.sin(s * 60)), veins=8, rake=.42, stalk=.10, colour=(80, 98, 46), size=0.098, wide=0.7, order='flat', gap=0.029, shoots=15),
    'oak': dict(shape=lambda s: .56 * np.sin(np.pi * s ** 1.12) ** .8 * (.64 + .36 * np.abs(np.sin(5.2 * np.pi * s)) ** .8), veins=5.5, rake=.40, stalk=.08, colour=(82, 94, 50), size=0.108, wide=0.66, order='tuft', gap=0.027, shoots=15),
    'holm': dict(shape=lambda s: .52 * np.sin(np.pi * s ** .9), veins=9, rake=.35, stalk=.10, colour=(62, 73, 48), size=0.066, wide=0.56, order='tuft', gap=0.0165, shoots=18),
    'olive': dict(shape=lambda s: .42 * np.sin(np.pi * s ** .95) ** .8, veins=12, rake=.2, stalk=.06, colour=(116, 124, 100), size=0.078, wide=0.3, order='pairs', gap=0.018, shoots=18),
    'poplar': dict(shape=lambda s: np.clip(np.where(s < .22, (s / .22) ** .5, 1 - ((s - .22) / .78) ** 1.25), 0, 1) * .80, veins=5, rake=.55, stalk=.26, colour=(102, 116, 60), size=0.094, wide=0.8, order='loose', gap=0.031, shoots=15),
    'ash': dict(shape=lambda s: .46 * np.sin(np.pi * s ** .85) ** .9, veins=9, rake=.35, stalk=.05, colour=(92, 107, 56), size=0.076, wide=0.5, order='feather', gap=0.032, shoots=12),
    # needles: two or a few from one sheath, all round the shoot
    'aleppo': dict(shape=lambda s: .9 * np.ones_like(s), veins=1, rake=0, stalk=0, colour=(88, 101, 53), size=.085, wide=.030, order='needles', gap=.0042, shoots=9),
    'black': dict(shape=lambda s: .9 * np.ones_like(s), veins=1, rake=0, stalk=0, colour=(70, 82, 50), size=.120, wide=.024, order='needles', gap=.0050, shoots=8),
    # cypress: scales pressed to the shoot, so a shoot is all there is to see; juniper: short stiff needles; mastic: small leathery leaflets in pairs
    'cypress': dict(shape=lambda s: .9 * np.ones_like(s), veins=1, rake=0, stalk=0, colour=(62, 80, 46), size=.023, wide=.30, order='scales', gap=.0060, shoots=36),
    'juniper': dict(shape=lambda s: .9 * np.ones_like(s), veins=1, rake=0, stalk=0, colour=(92, 110, 84), size=.034, wide=.085, order='needles', gap=.0040, shoots=13),
    'mastic': dict(shape=lambda s: .56 * np.sin(np.pi * s ** .9) ** .8, veins=7, rake=.35, stalk=.03, colour=(78, 96, 44), size=.050, wide=.46, order='feather', gap=.026, shoots=13),
    'oleander': dict(shape=lambda s: .44 * np.sin(np.pi * s ** .95) ** .8, veins=14, rake=.15, stalk=.05, colour=(74, 104, 52), size=.105, wide=.24, order='tuft', gap=.030, shoots=12, bloom=(236, 118, 156))}


def sprig(kind, half, wide, seed, coarse):
    """A spray that grows along +x between -half and half: leaves as bent strips, wood as thin tubes."""
    rng = np.random.default_rng(seed); q = K[kind]; P, N, UV, own = [], [], [], []; wood = []
    def leaf(at, d, up, size, flower=False):
        d = unit(d); up = unit(up - d * (up @ d)); s = np.cross(d, up); m = 5; t = np.linspace(0, 1, m); curl = rng.uniform(.05, .35); fold = rng.uniform(.05, .32); w = size * (.86 if flower else q['wide']) * .5 * rng.uniform(.88, 1.1); rows = []
        for k in range(m): c = at + d * size * t[k] - up * size * curl * t[k] ** 2 * (1 if rng.random() < .85 else -1); rows.append([c - s * w + up * w * fold, c, c + s * w + up * w * fold])
        o = 2 if flower else int(rng.integers(2 if 'bloom' in q else 3))
        for k in range(m - 1):
            for j in range(2):
                a, b, c, e = rows[k][j], rows[k][j + 1], rows[k + 1][j + 1], rows[k + 1][j]; ua, ub = j * .5, j * .5 + .5
                for tri, uv in (((a, b, c), ((ua, 1 - t[k]), (ub, 1 - t[k]), (ub, 1 - t[k + 1]))), ((a, c, e), ((ua, 1 - t[k]), (ub, 1 - t[k + 1]), (ua, 1 - t[k + 1])))): P.append(tri); n = np.cross(tri[1] - tri[0], tri[2] - tri[0]); n = unit(n if n @ up > 0 else -n); N.append((n, n, n)); UV.append(uv); own.append(o)
    def needle(at, d, size):
        s = unit(np.cross(d, rng.normal(0, 1, 3))) * size * q['wide'] * .5; e = at + d * size - np.array([0, 0, .10]) * size; n = unit(np.cross(s, d)); n = n if n[2] > 0 else -n; o = int(rng.integers(3)); P.extend(((at - s, at + s, e + s * .4), (at - s, e + s * .4, e - s * .4))); N.extend(((n, n, n), (n, n, n))); UV.extend((((0, 1), (1, 1), (1, 0)), ((0, 1), (1, 0), (0, 0)))); own.extend((o, o))
    def shoot(a, d, L, r, depth):
        n = max(4, int(L / .06)); s = np.linspace(0, 1, n); side = unit(np.cross(d, (0, 0, 1.))); bow = rng.normal(0, .10) * L; pts = a + d * (s * L)[:, None] + side * (bow * np.sin(s * 3.1))[:, None] + np.array([0, 0, 1.]) * (rng.normal(.02, .05) * L * s ** 2)[:, None]; wood.append((pts, r * (1 - .75 * s)))
        size = q['size'] * (1.12 if coarse else 1.); k = L * (.12 if depth else .28); flip = 1
        while k < L * .995:
            c = np.array([np.interp(k / L, s, pts[:, j]) for j in range(3)]); g = unit(np.array([np.interp(min(1, k / L + .04), s, pts[:, j]) for j in range(3)]) - c + 1e-6); sd = unit(np.cross((0, 0, 1.), g)); up = np.array([0, 0, 1.]); z = size * rng.uniform(.72, 1.12) * (1 - .25 * (k / L) ** 3)
            if q['order'] == 'flat': leaf(c, g * .62 + sd * flip * rng.uniform(.7, 1.) + up * rng.normal(0, .12), up + rng.normal(0, .26, 3), z)
            elif q['order'] == 'pairs':
                for f in (-1, 1): leaf(c, g * .8 + sd * f * .62 + up * rng.normal(.1, .3), up + rng.normal(0, .5, 3), z)
            elif q['order'] == 'feather':
                L2 = size * 3.4; e = unit(g * .6 + sd * flip * .8 + up * rng.normal(0, .15)); wood.append((np.array([c, c + e * L2]), np.array([.0012, .0008]))); s2 = unit(np.cross((0, 0, 1.), e))
                for m in range(4):
                    for f in (-1, 1): leaf(c + e * L2 * (.28 + .2 * m), e * .5 + s2 * f * .85 + up * rng.normal(-.05, .1), up + rng.normal(0, .2, 3), z * .9)
                leaf(c + e * L2, e, up + rng.normal(0, .2, 3), z)
            elif q['order'] == 'needles':
                if k > L * (.30 if depth else .45):
                    for f in range(3): b = rng.uniform(0, 6.283); e = unit(g * rng.uniform(.55, 1.15) + sd * math.cos(b) * .85 + up * (math.sin(b) * .8 + .12)); needle(c, e, z)
            elif q['order'] == 'scales':
                for f in (-1, 1): e = unit(g * 1. + sd * f * .34 + up * rng.normal(0, .2)); needle(c, e, z)
            elif q['order'] == 'loose': leaf(c, g * .4 + sd * flip * .9 + up * rng.normal(-.25, .3), up * .7 + rng.normal(0, .55, 3), z)
            else:
                for f in range(2 if k < L * .8 else 4): b = rng.uniform(0, 6.283); leaf(c, g * .75 + sd * math.cos(b) * .75 + up * math.sin(b) * .45, up + rng.normal(0, .42, 3), z)
            if 'bloom' in q and k > L * .80 and rng.random() < .75:      # a truss of flowers at the end of the shoot
                for _ in range(3):
                    at_ = c + rng.normal(0, .022, 3) + np.array([0, 0, .025]); ax = unit(g * .3 + up + rng.normal(0, .35, 3)); s1 = unit(np.cross(ax, (.3, .8, .1))); s2 = np.cross(s1, ax)
                    for p_ in range(5): t_ = p_ * 1.2566; leaf(at_, s1 * math.cos(t_) + s2 * math.sin(t_) + ax * .25, ax, .026, True)
            flip = -flip; k += q['gap'] * rng.uniform(.75, 1.3) * (3.4 if q['order'] == 'feather' else 2. if q['order'] == 'tuft' else 1.)
    L = 2 * half * .97; a = np.array([-half * .98, 0, 0]); shoot(a, unit(np.array([1., rng.normal(0, .05), 0])), L, .0048 * (1.6 if coarse else 1), 0); main = wood[0][0]
    n = q['shoots'] * (2 if coarse else 1)
    for k in range(n):
        g = (k + .6) / (n + .4) * .90; c = np.array([np.interp(g, np.linspace(0, 1, len(main)), main[:, j]) for j in range(3)]); f = 1 if k % 2 else -1; b = f * rng.uniform(.75, 1.05); reach = wide * (1.12 - .72 * g) * rng.uniform(.75, 1.05) / max(.5, abs(math.sin(b))); shoot(c, np.array([math.cos(b), math.sin(b), rng.normal(.03, .10)]), reach, .0026 * (1.5 if coarse else 1), 1)
        if True:
            pts = wood[-1][0] if len(wood[-1][0]) > 3 else None
            for z in range(3 if coarse else 2):
                h = rng.uniform(.25, .8); c2 = c + np.array([math.cos(b), math.sin(b), 0]) * reach * h; b2 = b + rng.choice([-1, 1]) * rng.uniform(.6, .9); shoot(c2, np.array([math.cos(b2), math.sin(b2), rng.normal(.05, .2)]), reach * .45, .0018, 1)
    return np.array(P, np.float32), np.array(N, np.float32), np.array(UV, np.float32), np.array(own), wood


def tubes_flat(wood, sides=5):
    P, N, UV = [], [], []
    for pts, rad in wood:
        tan = unit(np.gradient(pts, axis=0)); a = np.linspace(0, 6.2832, sides + 1); s = unit(np.cross(tan, (.1, .2, 1.))); b = np.cross(s, tan); d = np.cos(a)[None, :, None] * s[:, None] + np.sin(a)[None, :, None] * b[:, None]; q = pts[:, None] + d * np.asarray(rad)[:, None, None]
        for i in range(len(pts) - 1):
            for k in range(sides): f = [(i, k), (i, k + 1), (i + 1, k + 1), (i, k), (i + 1, k + 1), (i + 1, k)]; P += [[q[f[0]], q[f[1]], q[f[2]]], [q[f[3]], q[f[4]], q[f[5]]]]; N += [[d[f[0]], d[f[1]], d[f[2]]], [d[f[3]], d[f[4]], d[f[5]]]]; UV += [[(.5, .5)] * 3] * 2
    return np.array(P, np.float32), np.array(N, np.float32), np.array(UV, np.float32)


Image.fromarray(np.full((8, 8, 4), (92, 76, 60, 255), np.uint8)).save(W + '/twig.png')
FINE, WIDE = (.52, .40), (.95, .74)          # half length and width of a spray in metres, close and from afar
class Foliage: pass
def layer(kind, index):
    text = open(os.path.abspath(__file__), encoding='utf-8').read(); recipe = next(l for l in text.splitlines() if l.startswith(f"    '{kind}': dict(")); code = text[text.index('def leaf_image'):text.index('K = {')] + text[text.index('def sprig'):text.index('def tiled')]; kept = f'{W}/{kind}_{zlib.crc32((recipe + code).encode()):08x}.npz'
    if os.path.exists(kept):
        z = np.load(kept); o = Foliage(); o.index, o.rgb, o.alpha, o.normal, o.mean = index, z['rgb'], z['alpha'], z['normal'], z['mean']; Image.fromarray(np.dstack([srgb8(o.rgb), (o.alpha * 255).astype(np.uint8)])).save(f'{W}/leaf{index}.png', compress_level=1); return o
    pics = [leaf_image(kind, s) for s in range(3)]; A, B = np.zeros((SIZE, SIZE, 4), np.float32), np.zeros((SIZE, SIZE, 4), np.float32)
    for level, (hl, hw) in enumerate((FINE, WIDE)):
        for i in range(8):
            side = i >= 5; P, N, UV, own, wood = sprig(kind, hl, hw, 100 * level + i + 7, level == 1); items, keep = [], []
            for o in range(3):
                w = own == o
                if w.any(): va, b = R.upload(Mesh('', '', P[w], N[w], UV[w])); keep += [va, b]; items.append((va, *pics[o], .5, (1, 1, 1)))
            va, b = R.upload(Mesh('', '', *tubes_flat(wood))); keep += [va, b]; items.append((va, W + '/twig.png', None, 0., (1, 1, 1)))
            up, look, h2 = ((0, 0, 1.), (0, 1., 0), (hl, hl * .30)) if side else ((0, 1., 0), (0, 0, -1.), (hl, hw)); a, b = R.draw(items, (1., 0, 0), up, look, (0, 0, 0), np.array(h2) * 1.03, 512, 512, 4, depth=2.)
            y, x = (level * 2 + i // 4) * 512, (i % 4) * 512; A[y:y + 512, x:x + 512] = a; B[y:y + 512, x:x + 512] = b
            for k in keep: k.release()
    al = A[..., 3]; rgb = A[..., :3] / np.maximum(al, 1e-3)[..., None]; n = B[..., :3] / np.maximum(al, 1e-3)[..., None] * 2 - 1; w = (al > .02).astype(np.float32); have = w > 0; C = np.where(have[..., None], rgb, 0)
    for r in (5, 15, 61, 201): bw = cv2.blur(w, (r, r)); bc = cv2.blur(C * w[..., None], (r, r)); f = ~have & (bw > .003); C[f] = (bc / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
    o = Foliage(); o.index, o.rgb, o.alpha = index, C.astype(np.float32), np.clip(al * 1.1, 0, 1).astype(np.float32); o.normal = np.where((al > .02)[..., None], unit(n), np.array([0, 0, 1.])).astype(np.float32); o.mean = (rgb * al[..., None]).sum((0, 1)) / al.sum()
    Image.fromarray(np.dstack([srgb8(o.rgb), (o.alpha * 255).astype(np.uint8)])).save(f'{W}/leaf{index}.png', compress_level=1); np.savez(kept, rgb=o.rgb, alpha=o.alpha, normal=o.normal, mean=o.mean); say('leaves', kind, 'cover', round(float(al.mean()), 2), srgb8(o.mean).tolist()); return o


# ---------------------------------------------------------------- bark
def tiled(shape, sx, sy, rng): n = np.fft.rfft2(rng.normal(0, 1, shape)); fy = np.fft.fftfreq(shape[0])[:, None]; fx = np.fft.rfftfreq(shape[1])[None]; o = np.fft.irfft2(n * np.exp(-2 * np.pi ** 2 * ((fx * sx) ** 2 + (fy * sy) ** 2)), shape); return o / o.std()
def beech_bark():
    """Smooth and grey like an elephant's leg: faint rings, pale lichen, a few dark scars."""
    rng = np.random.default_rng(4); s = (1024, 1024); big, ring, fine, spot, patch = tiled(s, 90, 60, rng), tiled(s, 60, 2.4, rng), tiled(s, 1.6, 1.2, rng), tiled(s, 9, 7, rng), tiled(s, 38, 30, rng)
    g = .118 + .018 * big + .010 * ring + .007 * fine; lichen = np.clip((patch - .55) / .5, 0, 1) * np.clip((spot + .5) / 1.2, 0, 1); dark = np.clip((spot - 1.9) / .5, 0, 1)
    c = g[..., None] * np.array([1.12, 1.0, .82]); c = c * (1 - .5 * lichen[..., None]) + np.array([.22, .245, .19]) * .5 * lichen[..., None]; moss = np.clip((-patch - 1.0) / .7, 0, 1); c = c * (1 - .55 * moss[..., None]) + np.array([.12, .16, .06]) * .55 * moss[..., None]; c *= (1 - .6 * dark)[..., None]
    h = (.5 * ring + .35 * spot + .25 * fine - 1.2 * dark).astype(np.float32); return np.clip(c, .01, 1).astype(np.float32), h
def normals(h, k): gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k; n = np.dstack([-gx, gy, np.ones_like(gx)]); return n / np.linalg.norm(n, axis=2, keepdims=True)
sdb = json.load(open(IN + '/sites.json', encoding='utf-8')); sraw = np.memmap(IN + '/sites.bin', np.uint8, 'r')
def scan(tex, i): t = sdb['textures'][tex]; a, n = t['levels'][i][0]; f = T2.decode_bc7 if 'bc7' in t['format'] else T2.decode_bc5; return np.frombuffer(f(sraw[a:a + n].tobytes(), t['w'], t['h']), np.uint8).reshape(t['h'], t['w'], 4)[..., [2, 1, 0]].astype(np.float32) / 255
rough = linear(scan('build', 6)); rn = scan('buildNormal', 6)[..., :2] * 2 - 1
grey = rough.mean(2, keepdims=True); BARKS = []
def add_bark(c, n): BARKS.append((np.clip(c, 0, 1).astype(np.float32), n.astype(np.float32))); p = f'{W}/bark{len(BARKS)}.png'; Image.fromarray(srgb8(c)).save(p); return db['textures']['bark']['layers'] + len(BARKS) - 1, p
c, h = beech_bark(); BEECH = add_bark(c, normals(h, .55)[..., :2]); OAK = add_bark((grey * .75 + rough * .25) * np.array([1.42, 1.34, 1.20]), rn); RED = add_bark((grey * .55 + rough * .45) * np.array([1.75, 1.28, .98]), rn); PALE = add_bark((grey * .9 + rough * .1) * np.array([1.9, 1.86, 1.72]), rn * .8)
say('bark')

# ---------------------------------------------------------------- wood
@nb.njit(cache=True)
def colonise(points, start, parent0, step, reach, kill, rise, seed, most):
    """Every point of the crown calls the nearest twig; where it is called a twig grows on, until its point is reached."""
    np.random.seed(seed); n = len(points); nodes = np.zeros((most, 3)); par = np.full(most, -1, np.int64); m = len(start); nodes[:m] = start; par[:m] = parent0; near = np.full(n, 1e9); who = np.zeros(n, np.int64); alive = np.ones(n, np.bool_); done = 0
    for turn in range(400):
        for i in range(n):
            if not alive[i]: continue
            for j in range(done, m):
                d = (points[i, 0] - nodes[j, 0]) ** 2 + (points[i, 1] - nodes[j, 1]) ** 2 + (points[i, 2] - nodes[j, 2]) ** 2
                if d < near[i]: near[i] = d; who[i] = j
            if near[i] < kill * kill: alive[i] = False
        done = m; pull = np.zeros((m, 3)); called = np.zeros(m, np.int64)
        for i in range(n):
            if alive[i] and near[i] < reach * reach:
                d = points[i] - nodes[who[i]]; pull[who[i]] += d / (np.sqrt((d * d).sum()) + 1e-9); called[who[i]] += 1
        new = 0
        for j in range(m):
            if called[j] == 0 or m + new >= most: continue
            d = pull[j] / called[j]; g = nodes[j] - nodes[par[j]] if par[j] >= 0 else np.array([0., 1., 0.]); g = g / (np.sqrt((g * g).sum()) + 1e-9); d = d + g * .55 + np.array([0., rise, 0.]) + np.random.normal(0, .16, 3); d = d / (np.sqrt((d * d).sum()) + 1e-9); q = nodes[j] + d * step; twin = False
            for k in range(m, m + new):
                if ((nodes[k] - q) ** 2).sum() < (step * .3) ** 2: twin = True; break
            if not twin: nodes[m + new] = q; par[m + new] = j; new += 1
        if new == 0: break
        m += new
    return nodes[:m], par[:m]


def skeleton(H, crown, stem, count, step, seed, rise=.12, thick=.018, reach=7., kill=1.7, power=2.25):
    """crown(rng, n) gives points in the head of the tree, stem the trunk below it."""
    rng = np.random.default_rng(seed); pts = crown(rng, count); st = np.asarray(stem(rng), float); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(st, axis=0), axis=1))]; k = max(4, int(L[-1] / step)); s = np.linspace(0, L[-1], k); st = np.column_stack([np.interp(s, L, st[:, j]) for j in range(3)])
    node, par = colonise(pts, st, np.arange(-1, k - 1), step, step * reach, step * kill, rise, seed, 40000); n = len(node); kids = [[] for _ in range(n)]
    for i in range(1, n): kids[par[i]].append(i)
    tip = np.array([len(c) == 0 for c in kids]); r = np.zeros(n)
    for i in range(n - 1, -1, -1): r[i] = .0045 if not kids[i] else sum(r[c] ** power for c in kids[i]) ** (1 / power)
    r = .0045 + (r - .0045) * (thick * H - .0045) / max(1e-6, r[0] - .0045); chains = []; todo = [(0, -1)]
    while todo:
        i, a = todo.pop(); c = ([a] if a >= 0 else []) + [i]
        while kids[i]:
            b = max(kids[i], key=lambda q: r[q]); todo += [(q, i) for q in kids[i] if q != b]; c.append(b); i = b
        chains.append(np.array(c))
    return node, par, r, kids, chains, tip


class Batch:
    def __init__(self): self.v, self.i, self.count = [], [], 0
    def add(self, p, n, t, ao, sway, phase, lay, idx, leaf):
        k = len(p); z = np.zeros(k, VERTEX); z['p'], z['t'] = p, t; z['n'] = np.clip(np.round(np.column_stack([unit(n), np.full(k, float(leaf))]) * 127), -127, 127)
        z['d'] = np.clip(np.round(np.column_stack([np.broadcast_to(ao, k), np.broadcast_to(sway, k), np.broadcast_to(phase, k), np.full(k, lay / 255.)]) * 255), 0, 255); self.v.append(z); self.i.append(np.asarray(idx, np.uint32).ravel() + self.count); self.count += k
    def done(self): return np.concatenate(self.v), np.concatenate(self.i)


def tube(batch, pts, rad, lay, H, sides, scale, foot=None):
    pts, rad = np.asarray(pts, float), np.asarray(rad, float); n = len(pts); tan = unit(np.gradient(pts, axis=0)); a = np.linspace(0, 2 * np.pi, sides + 1); along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; round_ = max(1, round(rad[0] * 6.283 / scale)); s = unit(np.cross(tan[0], (.12, .05, 1.))); P, N, T = [], [], []
    for i in range(n):
        s = unit(s - tan[i] * (s @ tan[i])); b = np.cross(s, tan[i]); d = np.cos(a)[:, None] * s + np.sin(a)[:, None] * b; w = rad[i]
        if foot is not None: k = np.exp(-pts[i][1] / (foot[0])); w = w * (1 + foot[1] * k * (.62 + .38 * np.cos(foot[2] * a + 1.)) + foot[3] * np.cos(3 * a + pts[i][1] * 1.7) * .5 + foot[3] * .4 * np.cos(5 * a - pts[i][1]))[:, None]
        P.append(pts[i] + d * w); N.append(d); T.append(np.column_stack([a / 6.28319 * round_, np.full(sides + 1, along[i] / scale)]))
    P, N, T = map(np.concatenate, (P, N, T)); i = np.arange(n - 1)[:, None] * (sides + 1) + np.arange(sides)[None]; i = i.ravel(); idx = np.stack([i, i + 1, i + sides + 1, i + 1, i + sides + 2, i + sides + 1], 1); batch.add(P, N, T, .62 + .38 * np.clip(P[:, 1] / (H * .05), 0, 1), np.clip((P[:, 1] / H) ** 2 * .35, 0, 1), .5, lay, idx, 0)


def ambient(P, weight, points):
    lo, hi = P.min(0) - .3, P.max(0) + .3; n = 40; cell = (hi - lo) / n; G = np.zeros((n, n, n)); i = np.clip(((P - lo) / cell).astype(int), 0, n - 1); np.add.at(G, tuple(i.T), weight); G /= cell.prod(); G /= max(1e-6, np.percentile(G[G > 0], 70)); k = np.arange(26) + .5; y = 1 - k / 26 * 1.3; r = np.sqrt(np.maximum(0, 1 - y * y)); a = k * 2.399963; D = np.column_stack([r * np.cos(a), y, r * np.sin(a)]); W_ = np.maximum(.12, y + .3); span = (hi - lo).max(); s = span * .035; out = np.zeros(len(points))
    for d, w in zip(D, W_):
        t = np.zeros(len(points))
        for q in range(1, 22): p = ((points + d * s * q - lo) / cell).astype(int); ok = ((p >= 0) & (p < n)).all(1); p = np.clip(p, 0, n - 1); t += G[tuple(p.T)] * ok
        out += w * np.exp(-t * s / span * 9.)
    return np.clip(out / W_.sum(), 0, 1)


def sprays(batch, cards, lay, H, level, centre, seed, cross, bend, flat):
    for m, u, n, a, b, ao, own_ in cards:
        rng = np.random.default_rng(int(own_ * 1e9)); u = unit(u); n = unit(n - u * (n @ u)); v = np.cross(n, u); phase = own_; todo = [(n, v, b, int(rng.integers(5)))]
        if rng.random() < cross: todo.append((v, n, a * .30, 5 + int(rng.integers(3))))
        for face, across, w, tile in todo:
            if rng.random() < .5 and tile < 5: across = -across
            rows = 3 if level == 0 else 2; s = np.linspace(-1, 1, rows); P, N, T = [], [], []
            for x in s:
                for y in (-1, 1): p = m + u * a * x + across * w * y - np.array([0, 1., 0]) * bend * a * max(0, x) ** 2; P.append(p); N.append(unit(unit(p - centre) * np.array([1, 1.1, 1]) * (1 - flat) + (n if n[1] > 0 else -n) * flat + np.array([0, .15, 0]))); T.append([((tile % 4) + .5 + .485 * x) / 4, (level * 2 + tile // 4 + .5 - .485 * y) / 4])
            idx = []
            for k in range(rows - 1): q = 2 * k; idx += [q, q + 2, q + 1, q + 1, q + 2, q + 3]
            P = np.array(P); batch.add(P, np.array(N), np.array(T), ao, np.clip(.25 + .5 * (s.repeat(2) * .5 + .5) + .25 * P[:, 1] / H, 0, 1), phase, lay, idx, 1)


def tree(name, foliage, bark, H, crown, stem, count, step, seed, scale=1., tint=(.86, .84, .84), size=1., droop=.12, foot=(.45, .55, 5, .05), bark_scale=1.1, cross=.55, spread=.55, sink=.12, **kw):
    node, par, r, kids, chains, tip = skeleton(H, crown, stem, count, step, seed, **kw); rng = np.random.default_rng(seed + 5); lods = [Batch(), Batch()]; k = np.nonzero(r < .017)[0]; k = k[par[k] >= 0]; g = unit(node[k] - node[par[k]]); rng.shuffle(order := np.arange(len(k)))
    # a spray at every tip and along the last twigs, none standing on another's toes
    take, cell = [], {}; gap = .30 * size
    for i in sorted(order, key=lambda i: not tip[k[i]]):
        p = node[k[i]]; c = tuple(np.floor(p / gap).astype(int))
        if tip[k[i]] or c not in cell: cell[c] = 1; take.append(i)
    take = np.array(take); mid = np.average(node[k[take]], axis=0); centre = np.array([mid[0], mid[1] - .10 * H, mid[2]]); base, way = node[k[take]], g[take]; ao = .20 + .80 * ambient(base, np.ones(len(base)), base) ** .85
    jit = rng.normal(0, 1, (len(take), 6)); big = rng.uniform(.82, 1.18, len(take)); seeds = rng.random(len(take)); cell_ = np.floor(base / (1.02 * size)).astype(int); near_ = []; count_ = {}
    for i in np.argsort(-ao): c = tuple(cell_[i]); count_[c] = count_.get(c, 0) + 1; near_.append((count_[c], i))
    near_ = np.array([i for _, i in sorted(near_, key=lambda q: q[0])])                    # the farther model keeps sprays of every part of the crown before it keeps two of one
    for level in (0, 1):
        pick = np.arange(len(take)) if level == 0 else np.sort(near_[:max(40, int(len(take) * .36))]); hl, hw = (FINE, WIDE)[level]; hl, hw = hl * size, hw * size; cards = []
        for i in pick:
            out = unit(base[i] - centre) * np.array([1, .6, 1]); u = unit(way[i] * (1 - spread) + out * spread + np.array([0, -droop, 0]) + jit[i, :3] * .22); n = unit(np.array([0, 1., 0]) + out * .35 + jit[i, 3:] * .28); q = big[i]; cards.append((base[i] + u * FINE[0] * size * q * (.62 if level == 0 else .55), u, n, hl * q, hw * q, ao[i], seeds[i]))
        sprays(lods[level], cards, foliage.index, H, level, centre, seed + level, cross, .16, (.30, .16)[level]); least = (.0105, .032)[level]
        for j, c in enumerate(chains):
            w = r[c].copy(); w[0] = min(w[0], w[1] * 1.15) if j and len(c) > 1 else w[0]; keep = w > least; run = np.linalg.norm(np.diff(node[c], axis=0), axis=1)
            for q in range(1, len(w)): w[q] = max(w[q], w[q - 1] * (1 - min(.30, run[q - 1] / (w[q - 1] * 11 + .02))))
            if keep.sum() < 2: continue
            e = int(np.nonzero(keep)[0].max()) + 1; c, w = c[:min(len(c), e + 1)], w[:min(len(c), e + 1)]; P = node[c].copy()
            for _ in range(2): P[1:-1] = .25 * P[:-2] + .5 * P[1:-1] + .25 * P[2:]; w[1:-1] = .25 * w[:-2] + .5 * w[1:-1] + .25 * w[2:]
            w[-1] = min(w[-1], .006 if level == 0 else .012)
            jump = 1 if j == 0 and level == 0 else (2 if level == 0 else 4); s = np.unique(np.r_[np.arange(0, len(P), jump), len(P) - 1]); sides = (14 if j == 0 else 8 if w[0] > .05 else 5 if w[0] > .018 else 4) if level == 0 else (8 if j == 0 else 5 if w[0] > .07 else 4)
            tube(lods[level], P[s], w[s], 64 + bark[0], H, sides, bark_scale if w[0] > .06 else bark_scale * .5, foot if j == 0 else None)
    M = dict(name=name, lods=lods, scale=scale, tint=tint, bark=bark, foliage=foliage)
    for L in lods:                                                         # the foot goes a little way into the ground; kept sizes are those the forest was planted with
        for v in L.v: v['p'][:, 1] -= sink; v['p'] /= scale
    say(name, 'twigs', len(node), 'sprays', len(take), 'triangles', [len(L.done()[1]) // 3 for L in lods]); return M


# ---- shapes of crowns
def lobed(H, radius, low, high=1., lumps=9, power=.8, hollow=.55, seed=0):
    """A head made of rounded masses with sky between them."""
    def f(rng, n):
        c = []
        for k in range(lumps): g = (k + .5) / lumps; y = low + (high - low) * (.16 + .72 * g); a = k * 2.399963 + rng.uniform(-.4, .4); prof = math.sin(math.pi * min(.97, (y - low) / (high - low) * .86 + .14)) ** power; c.append(((math.cos(a) * prof * radius * .56 * H, y * H, math.sin(a) * prof * radius * .56 * H), H * radius * rng.uniform(.42, .60) * (.72 + .28 * prof)))
        c.append(((0, H * (high - radius * .5), 0), H * radius * .55)); vol = np.array([q[1] ** 3 for q in c]); of = rng.choice(len(c), n * 3, p=vol / vol.sum()); d = unit(rng.normal(0, 1, (n * 3, 3))); s = rng.uniform(0, 1, n * 3) ** (1 / 3.); s = np.maximum(s, hollow * rng.uniform(0, 1, n * 3)); p = np.array([c[i][0] for i in of]) + d * (np.array([c[i][1] for i in of]) * s)[:, None] * np.array([1, .82, 1]); p = p[(p[:, 1] > low * H) & (p[:, 1] < high * H)]; return p[:n]
    return f
def spindle(H, radius, low):
    def f(rng, n): g = rng.uniform(0, 1, n * 3); y = low + (1 - low) * g; prof = np.sin(np.pi * np.clip(g * .80 + .14, 0, .985)) ** .7; a = rng.uniform(0, 6.283, n * 3); q = np.sqrt(rng.uniform(.12, 1, n * 3)); lump = 1 + .18 * np.sin(3 * a + 7 * g) + .12 * np.sin(5 * a - 11 * g); p = np.column_stack([np.cos(a) * q * prof * radius * H * lump, y * H, np.sin(a) * q * prof * radius * H * lump]); return p[:n]
    return f
def plates(H, radius, low, layers, old=.6, flat=.30, wind=0.):
    """Pines carry their needles in level clouds, one above the other; with age the top spreads."""
    def f(rng, n):
        c = []
        for k in range(layers):
            g = (k + .5) / layers; y = low + (1 - low) * g; prof = (1 - old) * (1 - g) ** .75 + old * math.sqrt(max(.04, 1 - ((g - .45) / .60) ** 2)); m = 3 if g < .8 else 2; a0 = k * 2.399963
            for j in range(m): a = a0 + j * 6.283 / m + rng.uniform(-.5, .5); q = H * radius * prof * rng.uniform(.42, .68); c.append(((math.cos(a) * q + wind * H * .12 * g, (y + rng.uniform(-.02, .02)) * H, math.sin(a) * q), H * radius * prof * rng.uniform(.36, .54)))
        c.append(((wind * H * .12, H * .975, 0), H * radius * (.18 + .30 * old))); vol = np.array([q[1] ** 2 for q in c]); of = rng.choice(len(c), n * 2, p=vol / vol.sum()); d = unit(rng.normal(0, 1, (n * 2, 3))); s = rng.uniform(0, 1, n * 2) ** .5; p = np.array([c[i][0] for i in of]) + d * (np.array([c[i][1] for i in of]) * s)[:, None] * np.array([1, flat, 1]); p = p[p[:, 1] < H * 1.02]; return p[:n]
    return f
def bush(H, radius, lumps=8, flat=.9, low=.03):
    """Dense to the ground, a cushion of several mounds."""
    def f(rng, n):
        c = [((math.cos(k * 2.4) * radius * H * .55 * math.sqrt((k + .5) / lumps), H * rng.uniform(.38, .62), math.sin(k * 2.4) * radius * H * .55 * math.sqrt((k + .5) / lumps)), H * rng.uniform(.30, .46)) for k in range(lumps)]; of = rng.integers(0, lumps, n * 3); d = unit(rng.normal(0, 1, (n * 3, 3))); p = np.array([c[i][0] for i in of]) + d * (np.array([c[i][1] for i in of]) * rng.uniform(.25, 1, n * 3) ** .5)[:, None] * np.array([radius, flat, radius]); p = p[(p[:, 1] > low * H) & (p[:, 1] < H)]; return p[:n]
    return f
def straight(H, to, lean=.02, wave=.012):
    def f(rng): s = np.linspace(0, 1, 12); a = rng.uniform(0, 6.283); q = lean * H * s ** 1.6; o = wave * H * np.sin(s * 6 + rng.uniform(0, 6)); return np.column_stack([np.cos(a) * q - np.sin(a) * o, s * H * to, np.sin(a) * q + np.cos(a) * o])
    return f


F = {k: layer(k, db['textures']['leaf']['layers'] + i) for i, k in enumerate(('beech', 'oak', 'holm', 'olive', 'poplar', 'ash', 'aleppo', 'black', 'cypress', 'juniper', 'mastic', 'oleander'))}
NEW = [
    tree('beech1', F['beech'], BEECH, 22, lobed(22, .27, .20, 1., 11), straight(22, .42), 2700, .34, 7, thick=.0155, tint=(.86, .84, .84), size=1.12, foot=(.5, .65, 6, .03), bark_scale=1.6, cross=.45),
    tree('beech2', F['beech'], BEECH, 18, lobed(18, .32, .14, 1., 10), straight(18, .34, .04), 2500, .32, 8, thick=.0165, tint=(.94, .86, .80), size=1.08, foot=(.5, .6, 5, .04), bark_scale=1.6, cross=.45),
    tree('poplar', F['poplar'], PALE, 22, spindle(22, .135, .10), straight(22, .72, .01), 2300, .32, 9, thick=.0135, tint=(.86, .84, .84), rise=.35, droop=.02, spread=.4),
    tree('walnut', F['oak'], OAK, 19, lobed(19, .40, .16, 1., 13, .7), straight(19, .24, .03, .02), 3300, .37, 11, scale=.72 / .72, thick=.026, tint=(.86, .84, .84), size=1.22, foot=(.6, .7, 5, .07), rise=.05),
    tree('oak1', F['holm'], OAK, 11.7, lobed(11.7, .42, .20, 1., 11, .7), straight(11.7, .22, .06, .03), 2700, .25, 12, scale=2.35, thick=.030, tint=(.86, .84, .84), size=.92, foot=(.4, .6, 5, .09), rise=.03),
    tree('oak2', F['oak'], OAK, 9.2, lobed(9.2, .46, .18, 1., 9, .7), straight(9.2, .22, .08, .04), 2100, .23, 13, scale=2.7, thick=.029, tint=(.90, .84, .78), size=.90, foot=(.4, .6, 5, .10), rise=.03),
    tree('ash', F['ash'], PALE, 12.1, lobed(12.1, .28, .24, 1., 8), straight(12.1, .36, .03), 1900, .26, 14, scale=2.7, thick=.0165, tint=(.86, .84, .84), size=1.0, rise=.2),
    tree('olive1', F['olive'], OAK, 5.4, lobed(5.4, .54, .26, 1., 8, .6), straight(5.4, .24, .05, .035), 1700, .145, 15, thick=.052, tint=(.86, .84, .84), size=.66, foot=(.35, .7, 4, .10), droop=.22, bark_scale=.9),
    tree('olive2', F['olive'], OAK, 4.6, lobed(4.6, .60, .26, 1., 7, .6), straight(4.6, .20, .07, .045), 1500, .135, 16, thick=.058, tint=(.84, .85, .84), size=.62, foot=(.35, .7, 4, .12), droop=.22, bark_scale=.9),
    tree('fir2', F['holm'], OAK, 6.4, lobed(6.4, .50, .10, 1., 9, .6), straight(6.4, .10, .05, .03), 1900, .175, 42, thick=.024, tint=(.88, .88, .82), size=.74, foot=(.3, .5, 4, .08)),
    # black pine from the pole to the flat-topped veteran, Aleppo pine on the coast
    tree('spruce1', F['black'], RED, 23, plates(23, .185, .34, 9, .55), straight(23, .90, .015, .006), 3600, .27, 1, thick=.0150, rise=.02, droop=-.10, spread=.30, size=1.05, bark_scale=1.2, cross=.75), tree('spruce2', F['black'], RED, 18, plates(18, .21, .26, 8, .40), straight(18, .92, .015, .006), 3300, .24, 2, thick=.0160, rise=.02, droop=-.10, spread=.30, size=1.0, bark_scale=1.2, cross=.75),
    tree('spruce3', F['black'], RED, 26, plates(26, .175, .46, 8, .85), straight(26, .88, .015, .006), 3800, .28, 3, thick=.0150, rise=.02, droop=-.10, spread=.30, size=1.12, bark_scale=1.2, cross=.75), tree('spruce4', F['black'], RED, 7.5, plates(7.5, .26, .05, 7, .10, .34), straight(7.5, .93, .01, .004), 2000, .135, 4, thick=.0170, rise=.05, droop=-.12, spread=.30, size=.72, cross=.75),
    tree('larch1', F['black'], RED, 14, plates(14, .25, .22, 6, .75, .26, .9), straight(14, .82, .09, .02), 3000, .20, 5, thick=.0190, rise=.0, droop=-.08, spread=.30, size=.92, cross=.75), tree('larch2', F['black'], RED, 9.5, plates(9.5, .30, .14, 5, .60, .28, 1.1), straight(9.5, .80, .12, .03), 2400, .155, 6, thick=.0210, rise=.0, droop=-.08, spread=.30, size=.80, cross=.75),
    tree('fir1', F['black'], RED, 20, plates(20, .25, .42, 7, .95), straight(20, .84, .03, .012), 3800, .25, 41, thick=.0170, rise=.0, droop=-.10, spread=.30, size=1.06, bark_scale=1.2, cross=.75),
    tree('pine1', F['black'], RED, 20.2, plates(20.2, .195, .30, 8, .7), straight(20.2, .90, .02, .01), 3500, .255, 51, thick=.0155, rise=.02, droop=-.10, spread=.30, size=1.05, bark_scale=1.2, cross=.75), tree('pine3', F['black'], RED, 17.4, plates(17.4, .20, .36, 7, .6), straight(17.4, .90, .02, .01), 3300, .23, 52, thick=.0160, rise=.02, droop=-.10, spread=.30, size=1.0, bark_scale=1.2, cross=.75),
    tree('stonepine1', F['aleppo'], RED, 14, lobed(14, .30, .40, 1., 9, .6, .5), straight(14, .55, .12, .02), 1500, .27, 10, thick=.0190, rise=.03, droop=-.10, spread=.35, size=.90, cross=.75, foot=(.4, .5, 5, .05)), tree('stonepine2', F['aleppo'], RED, 11, lobed(11, .36, .34, 1., 8, .6, .5), straight(11, .46, .16, .025), 1350, .23, 11, thick=.0215, rise=.03, droop=-.10, spread=.35, size=.84, cross=.75, foot=(.4, .5, 5, .06)),
    tree('stonepine3', F['aleppo'], RED, 17, lobed(17, .25, .46, 1., 10, .6, .5), straight(17, .62, .08, .02), 1600, .30, 12, thick=.0180, rise=.03, droop=-.10, spread=.35, size=.98, cross=.75, foot=(.4, .5, 5, .05)),
    # what stands between the trees: cypress, juniper, mastic, laurel and oleander
    tree('cypress1', F['cypress'], RED, 14.1, spindle(14.1, .082, .015), straight(14.1, .95, .006, .003), 5200, .21, 61, thick=.0125, rise=.55, droop=-1.15, spread=.22, size=.76, cross=.9, foot=(.3, .4, 5, .04)), tree('cypress2', F['cypress'], RED, 11.1, spindle(11.1, .095, .015), straight(11.1, .95, .006, .003), 4400, .185, 62, thick=.0130, rise=.55, droop=-1.10, spread=.24, size=.68, cross=.9, foot=(.3, .4, 5, .04)),
    tree('firling1', F['juniper'], RED, 2.4, spindle(2.4, .20, .02), straight(2.4, .90, .03, .02), 900, .085, 63, thick=.016, rise=.25, droop=-.75, spread=.35, size=.36, cross=.8, foot=None, bark_scale=.6), tree('firling2', F['juniper'], RED, 1.0, bush(1.0, 1.35, 9, .75), straight(1.0, .10, .02, .02), 760, .070, 64, thick=.030, rise=.02, droop=-.15, spread=.5, size=.32, cross=.8, sink=0.17, foot=None, bark_scale=.6),
    tree('burch1', F['mastic'], OAK, 2.5, bush(2.5, .95, 9), straight(2.5, .08, .03, .03), 950, .125, 65, scale=.9, thick=.017, droop=.02, spread=.5, size=.50, cross=.7, sink=0.34, foot=None, bark_scale=.6), tree('burch2', F['mastic'], OAK, 1.8, bush(1.8, 1.1, 8, .85), straight(1.8, .08, .03, .03), 820, .100, 66, thick=.018, droop=.02, spread=.5, size=.44, cross=.7, sink=0.24, foot=None, bark_scale=.6),
    tree('heath1', F['holm'], OAK, 1.9, bush(1.9, .72, 8, 1.), straight(1.9, .10, .03, .03), 800, .100, 67, scale=.8, thick=.018, rise=.2, droop=-.25, spread=.4, size=.44, cross=.7, sink=0.30, foot=None, bark_scale=.6, tint=(.80, .92, .70)), tree('heath2', F['holm'], OAK, 1.1, bush(1.1, .95, 7), straight(1.1, .10, .03, .03), 620, .072, 68, thick=.022, rise=.1, droop=-.1, spread=.45, size=.34, cross=.7, sink=0.22, foot=None, bark_scale=.6, tint=(.80, .92, .70)),
    tree('pine2', F['oleander'], OAK, 2.9, bush(2.9, .72, 9, 1.), straight(2.9, .07, .02, .02), 950, .14, 71, thick=.015, rise=.35, droop=-.45, spread=.40, size=.56, cross=.8, foot=None, sink=.34, bark_scale=.6),
    tree('mugo1', F['black'], RED, 1.8, bush(1.8, 1.45, 11, .8), straight(1.8, .08, .05, .04), 900, .125, 69, thick=.024, rise=.12, droop=-.45, spread=.4, size=.44, cross=.8, sink=0.32, foot=None, bark_scale=.6), tree('mugo2', F['black'], RED, 1.2, bush(1.2, 1.6, 9, .8), straight(1.2, .08, .05, .04), 720, .095, 70, thick=.026, rise=.12, droop=-.45, spread=.4, size=.36, cross=.8, sink=0.24, foot=None, bark_scale=.6)]

# ---------------------------------------------------------------- flowers of the stony meadows: poppy, immortelle, sage
def paint(name, rgb): p = f'{W}/{name}.png'; Image.fromarray(np.dstack([srgb8(np.clip(rgb, 0, 1).astype(np.float32)), np.full(rgb.shape[:2], 255, np.uint8)])).save(p); return p
def herbs(index):
    y, x = np.mgrid[0:256, 0:256] / 255.; rng = np.random.default_rng(3); ribs = .5 + .5 * np.sin((x - .5) * 90 * (1.2 - .5 * y)); red = np.array([.70, .035, .012])[None, None] * (.72 + .22 * ribs + .25 * y)[..., None]; dark = np.clip(1 - (1 - y) / .26 * 1., 0, 1)[..., None]; red = red * (1 - dark) + np.array([.02, .008, .012]) * dark      # the foot of a petal is black
    skin = dict(petal=paint('petal', red), stem=paint('stem', np.ones((8, 8, 3)) * (.085, .135, .040)), silver=paint('silver', np.ones((8, 8, 3)) * (.24, .27, .18)), gold=paint('gold', np.ones((8, 8, 3)) * (.80, .52, .045)), sage=paint('sage', np.ones((8, 8, 3)) * (.23, .13, .52)), ink=paint('ink', np.ones((8, 8, 3)) * (.03, .028, .022)), blade=paint('blade', np.ones((8, 8, 3)) * (.12, .19, .055)))
    parts = {k: ([], [], []) for k in skin}
    def put(k, p, n, t): parts[k][0].extend(p); parts[k][1].extend(n); parts[k][2].extend(t)
    def wood(k, pts, r): p, n, t = tubes_flat([(np.asarray(pts, float), np.asarray(r, float))], 4); put(k, p, n, t)
    def ball(k, c, r, squash=1.):
        a = np.linspace(0, 6.2832, 9); b = np.linspace(-1.5708, 1.5708, 6); q = np.array([[[math.cos(v) * math.cos(u), math.sin(v), math.cos(v) * math.sin(u)] for u in a] for v in b])
        for i in range(5):
            for j in range(8): f = [q[i, j], q[i, j + 1], q[i + 1, j + 1], q[i + 1, j]]; w = [c + g * r * (1, squash, 1) for g in f]; put(k, [(w[0], w[1], w[2]), (w[0], w[2], w[3])], [(f[0], f[1], f[2]), (f[0], f[2], f[3])], [((.5, .5),) * 3] * 2)
    def cup(c, axis, r, open_):
        axis = unit(axis); s = unit(np.cross(axis, (.3, .1, 1.))); b = np.cross(s, axis)
        for k in range(4):
            a0 = k * 1.5708 + rng.uniform(-.1, .1); lift = open_ * (1 if k % 2 else .86); m, n = 7, 6; g = np.zeros((n, m, 3))
            for i in range(n):
                for j in range(m): v, u = i / (n - 1), j / (m - 1) * 2 - 1; a = a0 + u * (.98 - .15 * v) * 1.02; h = v * r * math.cos(lift * v ** .5) * (1 - .16 * u * u); o = v * r * math.sin(lift * v ** .5) * (1 - .10 * u * u); g[i, j] = c + axis * (h + .003 * v * math.sin(u * 7 + k)) + (s * math.cos(a) + b * math.sin(a)) * (o + .002 * v * math.cos(u * 9 + k * 2))
            for i in range(n - 1):
                for j in range(m - 1):
                    f = [g[i, j], g[i, j + 1], g[i + 1, j + 1], g[i + 1, j]]; t = [(j / (m - 1), 1 - i / (n - 1)), ((j + 1) / (m - 1), 1 - i / (n - 1)), ((j + 1) / (m - 1), 1 - (i + 1) / (n - 1)), (j / (m - 1), 1 - (i + 1) / (n - 1))]; N_ = unit(np.cross(f[1] - f[0], f[3] - f[0]) + 1e-9); N_ = N_ if N_[2] > 0 else -N_; put('petal', [(f[0], f[1], f[2]), (f[0], f[2], f[3])], [(N_,) * 3] * 2, [(t[0], t[1], t[2]), (t[0], t[2], t[3])])
        ball('ink', c + axis * r * .16, r * .17); return
    def leaf(k, c, d, L, w):
        d = unit(d); s = unit(np.cross(d, (0, 0, 1.))) * w; e = c + d * L - np.array([0, L * .25, 0]); m = c + d * L * .5; n = (0., .3, .95); put(k, [(c, m + s, m - s), (m - s, m + s, e)], [(n,) * 3] * 2, [((.5, .5),) * 3] * 2)
    A, B = np.zeros((SIZE, SIZE, 4), np.float32), np.zeros((SIZE, SIZE, 4), np.float32); half = SIZE // 2
    for tile in range(4):
        for q in parts.values(): [z.clear() for z in q]
        if tile < 2:                                                               # poppies, some still in bud with bowed heads
            for k in range(7 + tile * 2):
                x0 = rng.uniform(-.10, .10); top = np.array([rng.uniform(-.19, .19), rng.uniform(.24, .44), rng.uniform(-.05, .05)]); s_ = np.linspace(0, 1, 8)[:, None]; pts = np.array([x0, 0, 0]) * (1 - s_) + top * s_ + np.array([1, 0, 0]) * np.sin(s_ * 3.1) * rng.uniform(-.03, .03); wood('stem', pts, np.full(8, .0016))
                if rng.random() < .24: wood('stem', [top, top + (.008, .012, 0), top + (.017, .004, 0), top + (.018, -.012, 0)], [.0014] * 4); ball('stem', top + (.018, -.026, 0), .009, 1.7)
                else: cup(top, np.array([rng.uniform(-.55, .55), 1., rng.uniform(.05, .75)]), rng.uniform(.046, .060), rng.uniform(.62, 1.1))
            for k in range(46): a = rng.uniform(-1.2, 1.2); leaf('blade', np.array([rng.uniform(-.15, .15), rng.uniform(0, .10), rng.uniform(-.03, .03)]), np.array([math.sin(a), math.cos(a) * .9, .1]), rng.uniform(.05, .15), rng.uniform(.002, .006))
        elif tile == 2:                                                            # immortelle: silver stems, each with a flat head of gold
            for k in range(34):
                a = rng.uniform(-1.05, 1.05); L_ = rng.uniform(.24, .40); top = np.array([math.sin(a) * L_ * .85, math.cos(a) * L_, rng.uniform(-.05, .05)]); s_ = np.linspace(0, 1, 6)[:, None]; pts = top * s_ + np.array([0, 1, 0]) * np.sin(s_ * 3.1) * .02; wood('silver', pts, np.full(6, .0013))
                for j in range(13): b_, r_ = rng.uniform(0, 6.28), .019 * math.sqrt(rng.random()); ball('gold', top + (math.cos(b_) * r_, rng.uniform(-.003, .004), math.sin(b_) * r_), .0052)
                for j in range(9): q_ = pts[int(rng.integers(0, 5))]; b_ = rng.uniform(-1.3, 1.3); leaf('silver', q_, np.array([math.sin(b_), .7, .2]), rng.uniform(.015, .035), .0014)
        else:                                                                      # sage: whorls of violet up a spike
            for k in range(17):
                a = rng.uniform(-.55, .55); L_ = rng.uniform(.26, .46); base_ = np.array([rng.uniform(-.09, .09), 0, 0]); top = base_ + np.array([math.sin(a) * L_, math.cos(a) * L_, rng.uniform(-.04, .04)]); wood('silver', [base_, (base_ + top) / 2, top], [.0017, .0014, .0010])
                for j in range(11): c_ = base_ + (top - base_) * (.42 + .055 * j); [ball('sage', c_ + (math.cos(w_) * (.013 - .0007 * j), rng.uniform(-.004, .004), math.sin(w_) * .012), .0062 - .0003 * j, .8) for w_ in rng.uniform(0, 6.28, 5)]
            for k in range(40): a = rng.uniform(-1.2, 1.2); leaf('silver', np.array([rng.uniform(-.10, .10), rng.uniform(0, .14), rng.uniform(-.02, .04)]), np.array([math.sin(a), .8, .2]), rng.uniform(.04, .085), rng.uniform(.006, .012))
        items, keep = [], []
        for k, (p, n, t) in parts.items():
            if p: va, b = R.upload(Mesh('', '', np.array(p, np.float32), np.array(n, np.float32), np.array(t, np.float32))); keep += [va, b]; items.append((va, skin[k], None, 0., (1, 1, 1)))
        a, b = R.draw(items, (1., 0, 0), (0, 1., 0), (0, 0, -1.), (0, .25, 0), (.26, .26), half, half, 3, depth=1.); y_, x_ = tile // 2 * half, tile % 2 * half; A[y_:y_ + half, x_:x_ + half] = a; B[y_:y_ + half, x_:x_ + half] = b; [k.release() for k in keep]
    al = A[..., 3]; rgb = A[..., :3] / np.maximum(al, 1e-3)[..., None]; w = (al > .02).astype(np.float32); have = w > 0; C = np.where(have[..., None], rgb, 0)
    for r in (3, 7, 21, 61): bw = cv2.blur(w, (r, r)); bc = cv2.blur(C * w[..., None], (r, r)); f = ~have & (bw > .003); C[f] = (bc / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
    o = Foliage(); o.index, o.rgb, o.alpha = index, C.astype(np.float32), np.clip(al * 1.25, 0, 1).astype(np.float32); o.normal = np.zeros((SIZE, SIZE, 3), np.float32); o.normal[..., 2] = 1; Image.fromarray(np.dstack([srgb8(o.rgb), (o.alpha * 255).astype(np.uint8)])).save(f'{W}/leaf{index}.png', compress_level=1); say('flowers'); return o
FLOWERS = herbs(db['textures']['leaf']['layers'] + len(F)); F['flowers'] = FLOWERS
def clump(tiles, planes):
    b = Batch()
    for k in range(planes):
        a = math.pi * k / planes + .3; d = np.array([math.cos(a), 0, math.sin(a)]); u, v = tiles[k % len(tiles)] % 2, tiles[k % len(tiles)] // 2; P_ = [d * x * .26 + np.array([0, y, 0]) for x, y in ((-1, 0), (1, 0), (1, .51), (-1, .51))]; T_ = [((u + .5 + .49 * x) / 2, (v + 1 - .005 - .98 * y) / 2) for x, y in ((-1, 0), (1, 0), (1, 1), (-1, 1))]; b.add(np.array(P_), np.tile((0, 1., 0), (4, 1)) + d[[2, 1, 0]] * .25, np.array(T_), np.array([.55, .55, 1., 1.]), np.array([0., 0, .6, .6]), .5, FLOWERS.index, [0, 1, 2, 0, 2, 3], 1)
    return b
HERBS = {'poppy': (61, (0, 1), .84), 'immortelle': (63, (2,), .78), 'sage': (64, (3,), .84)}          # in the places of three flowers of northern lawns

# ---------------------------------------------------------------- far images and the pack
IMP = '''#version 330
uniform sampler2D colour; uniform float cut;
in vec3 N; in vec2 T; in float D; in float O; in vec3 P;
layout(location=0) out vec4 c; layout(location=1) out vec4 m;
void main(){ vec4 a=texture(colour,T); if(cut>0.&&a.a<cut) discard; c=vec4(pow(a.rgb,vec3(2.2))*O,1.); m=vec4(normalize(N)*.5+.5,D*.5+.5); }'''
imp = R.ctx.program(vertex_shader=VERT, fragment_shader=IMP); base_prog = R.prog; FR = 8; PX = db['textures']['crown']['w'] // FR
P = Pack(OUT, 'plants'); models = db['models']; vs = [get(db['vertices'])]; ids = [get(db['indices'])]; vo = db['vertices'][1] // VERTEX.itemsize; io = db['indices'][1] // 4; crowns = {}
for M in NEW:
    e = next(m for m in models if m['name'] == M['name']); e['scale'], e['tint'], e['lods'] = M['scale'], list(M['tint']), []
    for L in M['lods']: v, i = L.done(); e['lods'].append([io, len(i), vo]); vs.append(np.frombuffer(v.tobytes(), np.uint8)); ids.append(np.frombuffer(i.astype(np.uint32).tobytes(), np.uint8)); vo += len(v); io += len(i)
    v, i = M['lods'][0].done(); p = v['p']; c = (p.min(0) + p.max(0)) / 2; r = np.linalg.norm(p - c, axis=1).max() * 1.01; e.update(centre=c.tolist(), radius=float(r), height=float(p[:, 1].max()), triangles=[len(L.done()[1]) // 3 for L in M['lods']])
    tri = i.reshape(-1, 3); lay = v['d'][tri[:, 0], 3]; nrm = v['n'][..., :3].astype(np.float32) / 127; ao = v['d'][:, 0].astype(np.float32) / 255; R.prog, R.plain = imp, True; items, keep = [], []
    for l in np.unique(lay):
        t = tri[lay == l]; m = Mesh('', '', p[t], nrm[t], v['t'][t]); va, b = R.upload(m); b.write(np.concatenate([m.p, m.n, m.t, ao[t][..., None]], 2).astype('f4').tobytes()); keep += [va, b]; items.append((va, f'{W}/leaf{l}.png' if l < 64 else M['bark'][1], None, .42 if l < 64 else 0., (1, 1, 1)))
    A, B = np.zeros((FR * PX, FR * PX, 4), np.float32), np.zeros((FR * PX, FR * PX, 4), np.float32)
    for y in range(FR):
        for x in range(FR):
            q = np.array([x, y]) / (FR - 1) * 2 - 1; px, pz = (q[0] - q[1]) / 2, (q[0] + q[1]) / 2; d = unit(np.array([px, max(0., 1 - abs(px) - abs(pz)), pz])); right = unit(np.cross([0, 1., 0], d)) if abs(d[1]) < .999 else np.array([1., 0, 0]); up = np.cross(d, right); a, b = R.draw(items, right, up, -d, c, (r, r), PX, PX, 3, depth=r); A[y * PX:(y + 1) * PX, x * PX:(x + 1) * PX] = a; B[y * PX:(y + 1) * PX, x * PX:(x + 1) * PX] = b
    for k in keep: k.release()
    R.prog, R.plain = base_prog, False; al = A[..., 3]; rgb = A[..., :3] / np.maximum(al, 1e-3)[..., None]; nb_ = B / np.maximum(al, 1e-3)[..., None]; w = (al > .03).astype(np.float32); have = w > 0; C = np.dstack([rgb, nb_]) * w[..., None]
    for rr in (3, 7, 15, 31): bw = cv2.blur(w, (rr, rr)); bc_ = np.dstack([cv2.blur(C[..., k] * w, (rr, rr)) for k in range(7)]); f = ~have & (bw > .003); C[f] = (bc_ / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
    C[~have] = np.r_[(rgb * al[..., None]).sum((0, 1)) / max(1, al.sum()), .5, .8, .5, .5]; crowns[e['image']] = (colour_chain(C[..., :3].astype(np.float32), al.astype(np.float32), coverage=.45, levels=7), mask_chain(halve(C[..., 3:].astype(np.float32)), levels=6))
    if PREVIEW: a, b = R.draw([(R.upload(Mesh('', '', p[tri[lay == l]], nrm[tri[lay == l]], v['t'][tri[lay == l]]))[0], f'{W}/leaf{l}.png' if l < 64 else M['bark'][1], None, .42 if l < 64 else 0., (1, 1, 1)) for l in np.unique(lay)], (1, 0, 0), (0, 1, 0), (0, 0, -1), c, (r, r), 700, 700, 2, depth=r); Image.fromarray(srgb8(a[..., :3] * 1.5 + (1 - a[..., 3:]) * .7)).save(f'{PREVIEW}/{M["name"]}.png')
    say('far image', M['name'])
for name, (slot, tiles, scale) in HERBS.items():
    e = models[slot]; e.update(name=name, scale=scale, tint=[1., 1., 1.], centre=[0., .255, 0.], radius=.37, height=.51, lods=[], triangles=[]); assert e['image'] == -2
    for planes in (4, 2, 2): v, i = clump(tiles, planes).done(); e['lods'].append([io, len(i), vo]); e['triangles'].append(len(i) // 3); vs.append(np.frombuffer(v.tobytes(), np.uint8)); ids.append(np.frombuffer(i.astype(np.uint32).tobytes(), np.uint8)); vo += len(v); io += len(i)
# what no model wears any more is left behind: corners, triangles, leaves and barks of the trees that made way
ALL = np.frombuffer(np.concatenate(vs).tobytes(), VERTEX); IDX = np.frombuffer(np.concatenate(ids).tobytes(), np.uint32); nv, ni, ov, oi = [], [], 0, 0
for e in models:
    for L in e['lods']: i = IDX[L[0]:L[0] + L[1]].astype(np.int64) + L[2]; u, inv = np.unique(i, return_inverse=True); nv.append(ALL[u].copy()); ni.append(inv.astype(np.uint32)); L[0], L[2] = oi, ov; ov += len(u); oi += len(i)
NV, NI = np.concatenate(nv), np.concatenate(ni); code = NV['d'][:, 3].copy(); keep = {}
for lo, name in ((0, 'leaf'), (64, 'bark')): m = (code >= lo) & (code < lo + 64); u = np.unique(code[m]) - lo; keep[name] = u.tolist(); NV['d'][m, 3] = np.searchsorted(u, code[m] - lo) + lo
print('layers kept', {k: len(v) for k, v in keep.items()}, 'corners', len(ALL), '->', len(NV))
def chains(name, more=(), swap={}): t = db['textures'][name]; return [swap[i] if i in swap else [np.asarray(get(l)) for l in t['levels'][i]] for i in range(t['layers'])] + list(more)
def put(name, more=(), swap={}):
    t = db['textures'][name]; c = chains(name, more, swap); which = keep.get(name.replace('Normal', '')); P.texture(name, t['format'], t['w'], t['h'], [c[i] for i in which] if which else c, t['dim'])
put('leaf', [colour_chain(f.rgb, f.alpha, coverage=.45) for f in F.values()]); put('leafNormal', [normal_chain(f.normal[..., :2]) for f in F.values()]); put('bark', [colour_chain(c, np.ones(c.shape[:2], np.float32)) for c, _ in BARKS]); put('barkNormal', [normal_chain(n) for _, n in BARKS]); put('rock'); put('rockNormal'); put('crown', swap={k: v[0] for k, v in crowns.items()}); put('crownNormal', swap={k: v[1] for k, v in crowns.items()})
P.db['vertices'] = P.put(np.frombuffer(NV.tobytes(), np.uint8)); P.db['indices'] = P.put(np.frombuffer(NI.tobytes(), np.uint8)); P.db['models'] = models; P.db['grown'] = 1; P.close(); say('done')
