"""Leaves from photographs. Every leaf on the trees and bushes is one that somebody scanned: cut out of its picture, straightened, and set on the shoots
of a spray again, with its veins, its spots and the bites out of it. Poly Haven, CC0. Where the very species was never scanned its nearest likeness stands in
(SPECIES says which), and the lobes of the pubescent oak are cut into the picture of a broader leaf, for no free scan of one is to be had.
A spray seen from close by gets twice the pixels it had, one seen from afar a quarter: the corners of the meshes are moved to the new places.
Runs after litice.py and before krosnje.py, as often as you like.
   py -3.12 tools/karta/lisce.py bin/data/wild [SCANS] [PICTURES]"""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
import hashlib, json, math, os, sys, time, urllib.request
import numpy as np
import cv2
from numba import njit
from bc import colour_chain, linear, normal_chain, srgb
from store import Pack

VERTEX = np.dtype([('p', '<f4', 3), ('t', '<f4', 2), ('n', 'i1', 4), ('d', 'u1', 4)])
SIZE, START = 2048, time.time()
def say(*a): print(f'{time.time() - START:6.1f}', *a, flush=True)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

# ---------------------------------------------------------------- the scans
# scan: its three pictures at Poly Haven (colour, slope, outline)
SCANS = {'island_tree_01': ('leaves_diff', 'leaves_nor_gl', 'leaves_alpha'), 'searsia_lucida': ('Diffuse', 'nor_gl', 'Alpha'), 'shrub_01': ('Diffuse', 'nor_gl', 'Alpha'),
         'shrub_02': ('Diffuse', 'nor_gl', 'Alpha'), 'pachira_aquatica_01': ('leaves_diff', 'leaves_nor_gl', 'leaves_alpha'), 'periwinkle_plant': ('Diffuse', 'nor_gl', 'opacity'),
         'didelta_spinosa': ('Diffuse', 'nor_gl', 'Alpha'), 'pine_tree_01': ('twig_diff', 'twig_nor_gl', 'twig_alpha'), 'fir_tree_01': ('twig_diff', 'twig_nor_gl', 'twig_alpha')}
# foot x, y and tip x, y of every leaf in its picture, as shares of the picture; then half its width as a share of its length, no less than what it has
CUTS = {
    'island': ('island_tree_01', [(.272, .383, .275, .022, .26), (.095, .392, .090, .022, .22), (.753, .405, .702, .022, .20), (.596, .350, .590, .052, .24), (.315, .965, .280, .580, .21), (.491, .965, .502, .605, .22), (.090, .955, .083, .630, .28)]),
    'lentisk': ('searsia_lucida', [(.518, .200, .563, .030, .26), (.225, .165, .331, .075, .24), (.060, .078, .180, .205, .28), (.281, .225, .430, .140, .28), (.166, .374, .040, .215, .30), (.379, .373, .495, .240, .30), (.310, .385, .190, .240, .28)]),
    'saw': ('shrub_01', [(.578, .352, .573, .015, .40), (.823, .335, .787, .130, .38), (.810, .735, .860, .395, .37), (.362, .785, .333, .410, .40), (.140, .290, .105, .080, .36)]),
    'willow': ('shrub_02', [(.268, .820, .237, .305, .15), (.775, .408, .765, .040, .11), (.570, .832, .563, .320, .12), (.775, .820, .688, .412, .12), (.924, .815, .835, .410, .12)]),
    'pachira': ('pachira_aquatica_01', [(.735, .302, .610, .045, .19), (.290, .375, .200, .050, .19), (.745, .302, .867, .092, .20), (.296, .375, .450, .155, .22), (.735, .312, .490, .348, .18), (.750, .314, .888, .373, .22), (.300, .388, .455, .435, .28)]),
    'petals': ('periwinkle_plant', [(.408, .487, .408, .237, .56), (.875, .780, .875, .595, .56)]),
    'didelta': ('didelta_spinosa', [(.150, .045, .293, .165, .32), (.275, .280, .460, .392, .32), (.490, .315, .688, .408, .34), (.093, .445, .242, .608, .34), (.085, .315, .279, .195, .32), (.340, .150, .520, .248, .34), (.360, .012, .510, .125, .32)]),
    'pine': ('pine_tree_01', [(.138, .440, .115, .045, .24), (.665, .463, .925, .360, .32)]),
    'fir': ('fir_tree_01', [(.560, .232, .565, .100, .22), (.437, .380, .450, .290, .36), (.540, .400, .545, .262, .50), (.806, .370, .830, .045, .44), (.307, .312, .285, .048, .46)])}
NEEDLES = ('pine', 'fir', 'petals')
# colour: the mean the layer had before, so that light, seasons and the far pictures keep their measure. slim: narrower than the scan. back: how pale the underside is.
SPECIES = {
    'beech': dict(cut='didelta', models=('beech1', 'beech2'), colour=(.0816, .1230, .0164), size=.088, slim=.92, order='flat', gap=.029, shoots=15, back=1.25),
    'oak': dict(cut='didelta', lobes=True, models=('oak2', 'walnut'), colour=(.0872, .1129, .0206), size=.108, slim=.98, order='tuft', gap=.029, shoots=15, back=1.5),
    'holm': dict(cut='island', models=('oak1', 'fir2', 'heath1', 'heath2'), colour=(.0486, .0619, .0191), size=.066, slim=1.02, order='tuft', gap=.0165, shoots=18, back=2.3),
    'olive': dict(cut='willow', models=('olive1', 'olive2'), colour=(.1855, .2043, .1195), size=.074, slim=.86, order='pairs', gap=.018, shoots=18, back=1.7),
    'poplar': dict(cut='saw', models=('poplar',), colour=(.1397, .1785, .0344), size=.088, slim=1.05, order='loose', gap=.031, shoots=15, back=1.4),
    'ash': dict(cut='pachira', models=('ash',), colour=(.1119, .1380, .0297), size=.078, slim=1.15, order='feather', gap=.032, shoots=12, back=1.3),
    'aleppo': dict(cut='pine', models=('stonepine1', 'stonepine2', 'stonepine3'), colour=(.0981, .1250, .0239), size=.150, slim=.95, order='brush', gap=.078, shoots=9, back=1.),
    'black': dict(cut='pine', models=('spruce1', 'spruce2', 'spruce3', 'spruce4', 'larch1', 'larch2', 'fir1', 'pine1', 'pine3', 'mugo1', 'mugo2'), colour=(.0589, .0783, .0201), size=.190, slim=.95, order='brush', gap=.105, shoots=8, back=1.),
    'cypress': dict(cut='fir', only=(0, 1, 2), models=('cypress1', 'cypress2'), colour=(.0530, .0729, .0188), size=.060, slim=.42, order='cord', gap=.022, shoots=34, back=1.),
    'juniper': dict(cut='fir', models=('firling1', 'firling2'), colour=(.1076, .1423, .0726), size=.095, slim=.85, order='brush', gap=.052, shoots=11, back=1.2),
    'mastic': dict(cut='lentisk', models=('burch1', 'burch2'), colour=(.0823, .1063, .0186), size=.046, slim=.92, order='feather', gap=.026, shoots=13, back=1.25),
    'oleander': dict(cut='willow', models=('pine2',), colour=(.2262, .1449, .0881), size=.112, slim=1.0, order='tuft', gap=.030, shoots=12, back=1.3, leaf=(.064, .118, .028)),
    # The scanned shrub of the old pack keeps its mesh and its sixteen squares, half a hand and a hand's breadth across.
    'lucida': dict(cut='lentisk', models=('lucida1', 'lucida2'), colour=(.2015, .2232, .0766), size=.048, slim=1., order='flat', gap=.020, shoots=3, back=1.2, square=(.095, .235))}
# In metres, half the length and width of a spray; where its pictures lie in the layer: x, y, width, height in pixels.
FINE, WIDE = (.52, .40), (.95, .74)
TILES = [[(1024 * (i % 2), 704 * (i // 2), 1024, 704) for i in range(4)] + [(1024 * i, 1408, 1024, 320) for i in range(2)], [(256 * i, 1728, 256, 320) for i in range(8)]]


def fetch(name, folder):
    """The pictures of a scan, every one checked against the sum Poly Haven gives for it."""
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'asset-fetch/1.0'}), timeout=300)
    base = Path(folder) / name; base.mkdir(parents=True, exist_ok=True); note = base / 'files.json'; out = []
    if not note.exists(): note.write_bytes(get('https://api.polyhaven.com/files/' + name).read())
    d = json.loads(note.read_bytes())
    for key in SCANS[name]:
        e = d[key]['2k']; kind = 'jpg' if 'jpg' in e else 'png'; x = e[kind]; path = base / f'{key}.{kind}'
        if not x['url'].startswith('https://dl.polyhaven.org/'): raise SystemExit('Beklenmeyen adres: ' + x['url'])
        if not (path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == x['md5']):
            data = get(x['url']).read()
            if hashlib.md5(data).hexdigest() != x['md5']: raise SystemExit('İndirilen dosya hatalı, tekrar çalıştırın: ' + path.name)
            path.write_bytes(data); say('indirildi', name, key, round(len(data) / 1e6, 1), 'MB')
        out.append(path)
    return out


def cut(name, folder, lobes=False, only=None):
    """Leaves foot down and tip up, 512 pixels to a picture of which the leaf takes 480. Colour is linear, slope is turned with the leaf."""
    scan, rows = CUTS[name]; c, n, a = (cv2.imread(str(p), cv2.IMREAD_COLOR)[..., ::-1].astype(np.float32) / 255 for p in fetch(scan, folder)); c = linear(c).astype(np.float32); n = n * 2 - 1; a = a[..., 1]; H = len(a); out = []
    for k, (x0, y0, x1, y1, half) in enumerate(rows):
        if only and k not in only: continue
        foot, tip = np.array([x0, y0]) * H, np.array([x1, y1]) * H; way = tip - foot; L = np.hypot(*way); u = way / L; r = np.array([-u[1], u[0]]); s = L / 480                       # right of a leaf that points up
        M = np.array([[r[0] * s, -u[0] * s, 0], [r[1] * s, -u[1] * s, 0]]); M[:, 2] = foot - M[:, :2] @ np.array([256, 496]); warp = lambda q: cv2.warpAffine(q, M, (512, 512), flags=cv2.INTER_AREA if s > 1 else cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT)
        warp = lambda q: cv2.warpAffine(cv2.GaussianBlur(q, (0, 0), s * .45) if s > 1.2 else q, M, (512, 512), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        C, N, A = warp(c), warp(n), warp(a); y, x = np.mgrid[0:512, 0:512]; t = (496 - y) / 480; v = (x - 255.5) / 480
        if name in NEEDLES:
            # Only what hangs together with the twig, not the bark drawn beside it.
            A = A * (np.abs(v) < half) * (t > -.02) * (t < 1.03); lab = cv2.connectedComponents(cv2.dilate((A > .4).astype(np.uint8), np.ones((5, 5), np.uint8)))[1]; A = A * (lab == np.bincount(lab[150:400, 250:262][lab[150:400, 250:262] > 0]).argmax())
        else:
            # The pictures run on into the strips their maker drew between the leaves: keep the blade, which no such strip is as broad as.
            m = (A > .5).astype(np.uint8); m[(np.abs(v) > half * 1.06) | (t < -.02) | (t > 1.03)] = 0; w = max(5, int(480 * half * .55)) | 1; ball = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (w, w)); core = cv2.morphologyEx(np.pad(m, 80), cv2.MORPH_OPEN, ball); g = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)); near = cv2.dilate(core, g)[80:-80, 80:-80]
            tip_ = (np.abs(v - np.interp(t, (0, 1), (0, 0))) < half * np.clip(1.25 * np.minimum(t * 2.2, (1 - t) * 1.6), .045, 1.)); m = m & (near | tip_.astype(np.uint8)); l, lab, st, _ = cv2.connectedComponentsWithStats(m)
            if l > 1: m = (lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
            A = A * cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8)
            if lobes:
                # Rounded lobes, four or five to a side, deepest about the middle, never the same left and right.
                rng = np.random.default_rng(50 + k); s_ = np.clip(t, 0, 1); o = np.zeros_like(A, bool)
                for side in (-1, 1): z = s_ + rng.uniform(-.03, .03) - np.abs(v) * .46; f = rng.uniform(.27, .31) * np.sin(np.pi * np.clip(s_, 0, 1) ** 1.30) ** .66 * (.48 + .52 * np.abs(np.sin(np.pi * (rng.uniform(4.2, 5.1) * z + rng.uniform(-.1, .1)))) ** .55); o |= (v * side >= 0) & (v * side < f)
                A = A * cv2.GaussianBlur((o & (t > .06) | (np.abs(v) < .011) & (t > 0) & (t < .2)).astype(np.float32), (0, 0), 1.)
        # Colour runs on beyond the edge, or a dark rim would show round every leaf. What lies close to the edge of the scan belongs to the cloth it lay on.
        if name == 'pachira': g = C @ (.3, .59, .11); l = g[A > .5].mean(); flat = (C[A > .5].mean(0) / l).astype(np.float32); C = (.5 * C + .5 * g[..., None] * flat) * (np.maximum(g, 1e-4) / l)[..., None] ** -.35          # its leaves pale towards the rim, ash leaves do not
        if name == 'pine': g = C[..., 0] - .92 * C[..., 1]; C = np.where((g > 0)[..., None], C * .45 + (C @ (.3, .59, .11))[..., None] * np.array([.42, .58, .20]), C).astype(np.float32)          # half of its needles had dried on the way to the camera
        w = (cv2.erode(A, np.ones((3, 3))) > .9).astype(np.float32); have = w > 0; C = C * w[..., None]
        for q in (5, 15, 61, 201): bw = cv2.blur(w, (q, q)); bc = cv2.blur(C * w[..., None], (q, q)); f = ~have & (bw > .002); C[f] = (bc / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
        N = np.dstack([N[..., 0] * r[0] - N[..., 1] * r[1], N[..., 0] * u[0] - N[..., 1] * u[1], N[..., 2]]); N = unit(np.where((A > .3)[..., None], N, (0, 0, 1.)))
        cover = A > .5; across = np.nonzero(cover.any(0))[0]; out.append((np.dstack([C, A, N]).astype(np.float32), min(.5, max(256 - across[0], across[-1] - 255) / 480 + .006), C[cover].mean(0)))
    return out


# ---------------------------------------------------------------- a spray
class Sheaf:
    """Strips of leaf and thin wood, in metres: x along the spray, y across it, z up."""
    def __init__(self): self.p, self.t, self.k, self.c, self.n, self.wood = [], [], [], [], [], []


def spray(kind, pictures, half, wide, seed, coarse):
    rng = np.random.default_rng(seed); q = SPECIES[kind]; out = Sheaf(); up = np.array([0, 0, 1.]); mean = np.mean([p[2] for p in pictures], 0); count = len(pictures) if kind != 'oleander' else len(pictures) - 2; greys = np.array([.3, .59, .11])
    lie = q['order'] in ('brush', 'cord'); thick = min(1., (half / (.95 if coarse else .52)) ** .6); goal = 1.2 * np.array(q.get('leaf', q['colour'])) / mean
    def strip(at, d, top, size, k, slim, shade, curl, fold, twist=0.):
        """One leaf as a bent and folded strip."""
        pic, hw, own = pictures[k]; d = unit(d); top = unit(top - d * (top @ d)); s = np.cross(d, top); m = 4 if coarse else 7; t = np.linspace(-.02, 1.02, m); w = size * hw * slim; rows = []
        for j in range(m): a = twist * t[j]; s2, t2 = s * math.cos(a) + top * math.sin(a), top * math.cos(a) - s * math.sin(a); c = at + d * size * (t[j] - .18 * curl * t[j] ** 2) - top * size * curl * t[j] ** 2; rows.append((c - s2 * w + t2 * w * fold, c, c + s2 * w + t2 * w * fold))
        reach = np.array(rows).reshape(-1, 3)
        if np.abs(reach[:, 0]).max() > half or np.abs(reach[:, 1]).max() > wide: return                    # never half a leaf: a straight cut through one shows from twenty metres
        v = 496 - 480 * t; u = np.array([256 - 480 * hw, 256, 256 + 480 * hw])
        for j in range(m - 1):
            for i in range(2):
                a, b, c, e = rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]; n = unit(np.cross(b - a, e - a)); frame = np.stack([s, d, n])
                for tri, uv in (((a, b, c), ((u[i], v[j]), (u[i + 1], v[j]), (u[i + 1], v[j + 1]))), ((a, c, e), ((u[i], v[j]), (u[i + 1], v[j + 1]), (u[i], v[j + 1])))): out.p.append(tri); out.t.append(uv); out.k.append(k); out.c.append(shade); out.n.append(frame)
    def leaf(at, d, top, size):
        k = int(rng.integers(count)); k = int(rng.integers(count)) if pictures[k][2][0] > pictures[k][2][1] and rng.random() < .8 else k; own = pictures[k][2]; level = (mean @ greys) / (own @ greys); tone = level ** .75 * math.exp(rng.normal(0, .13)) * np.exp(np.array([1., .15, -.6]) * rng.normal(0, .10)) * (mean / own / level) ** .55 * goal            # leaves of one tree differ, leaves of two shrubs may not
        strip(at, d, top, size, k, q['slim'] * rng.uniform(.88, 1.1), tone, rng.uniform(-.06, .34), rng.uniform(.04, .36), rng.normal(0, .25))
    def brush(at, d, size):
        """A shoot of needles: its photograph on three blades through one axis."""
        k = int(rng.integers(count)); tone = (mean / pictures[k][2]) ** .6 * math.exp(rng.normal(0, .12)) * np.exp(np.array([.8, .1, -.4]) * rng.normal(0, .08)) * goal; side = unit(np.cross(d, up) + 1e-6); a0 = rng.uniform(-.3, .3)
        for j in range(3 if not coarse else 2): a = a0 + j * (1.0472 if not coarse else 1.5708); strip(at, d, up * math.cos(a) + side * math.sin(a), size * rng.uniform(.92, 1.06), k if j == 0 else int(rng.integers(count)), q['slim'], tone, rng.uniform(-.10, .06), 0.)
    def cord(at, d, size): brush(at, d, size)
    def shoot(a, d, L, r, depth):
        n = max(5, int(L / .05)); s = np.linspace(0, 1, n); side = unit(np.cross(d, up)); pts = a + d * (s * L)[:, None] + side * (rng.normal(0, .10) * L * np.sin(s * 3.1) + rng.normal(0, .035) * L * np.sin(s * 7.3 + rng.uniform(0, 6)))[:, None] + up * (rng.normal(.02, .05) * L * s ** 2)[:, None]; ok = (np.abs(pts[:, 0]) < half) & (np.abs(pts[:, 1]) < wide * .97)
        if not ok.all(): e = int(np.argmin(ok)); pts, s = pts[:max(2, e)], s[:max(2, e)]
        out.wood.append((pts, r * thick * (1 - .75 * s))); S = np.linspace(0, 1, n)[:len(pts)]; size = q['size'] * (1.12 if coarse else 1.); k = L * (.10 if depth else .26); flip = 1; end = S[-1]
        place = lambda g: np.array([np.interp(g, S, pts[:, j]) for j in range(3)])
        while k < L * .995 and k / L < end:
            c = place(k / L); g = unit(place(min(end, k / L + .05)) - place(max(0, k / L - .05)) + 1e-7); sd = unit(np.cross(up, g)); z = size * rng.uniform(.62, 1.15) * (1 - .38 * (k / L) ** 3); o = q['order']
            if o == 'flat': leaf(c, g * .62 + sd * flip * rng.uniform(.7, 1.) + up * rng.normal(0, .14), up + rng.normal(0, .30, 3), z)
            elif o == 'pairs':
                for f in (-1, 1): leaf(c, g * .8 + sd * f * rng.uniform(.45, .8) + up * rng.normal(.1, .32), up + rng.normal(0, .55, 3), z)
            elif o == 'feather':
                L2 = q['size'] * 3.4 * rng.uniform(.75, 1.1); e = unit(g * .6 + sd * flip * .8 + up * rng.normal(0, .18)); far = np.abs(c + e * (L2 + q['size'] * .9))
                if far[0] > half or far[1] > wide: flip = -flip; k += q['gap'] * 3.; continue
                out.wood.append((np.array([c, c + e * L2]), np.array([.0012, .0007]))); s2 = unit(np.cross(up, e))
                for m in range(4):
                    for f in (-1, 1): leaf(c + e * L2 * (.28 + .2 * m), e * .5 + s2 * f * .85 + up * rng.normal(-.05, .14), up + rng.normal(0, .26, 3), z * .9)
                leaf(c + e * L2, e, up + rng.normal(0, .2, 3), z)
            elif o == 'brush': brush(c, unit(g * rng.uniform(.7, 1.2) + sd * flip * rng.uniform(.15, .75) + up * rng.normal(.06, .22)), z)
            elif o == 'cord': cord(c, unit(g + sd * flip * rng.uniform(.25, .6) + up * rng.normal(0, .25)), z)
            elif o == 'loose': leaf(c, g * .4 + sd * flip * .9 + up * rng.normal(-.25, .3), up * .7 + rng.normal(0, .55, 3), z)
            else:
                for f in range(2 if k < L * .8 else 4): b = rng.uniform(0, 6.283); leaf(c, g * .75 + sd * math.cos(b) * .75 + up * math.sin(b) * .45, up + rng.normal(0, .44, 3), z)
            if kind == 'oleander' and k > L * .80 and rng.random() < .75:                                 # a truss of flowers at the end of the shoot
                for _ in range(4): at_ = c + rng.normal(0, .024, 3) + up * .025; ax = unit(g * .3 + up + rng.normal(0, .5, 3)); d2 = unit(np.cross(ax, rng.normal(0, 1, 3))); strip(at_ - d2 * .026, d2, ax, .052, count + int(rng.integers(2)), 1., np.array([1.25, .95, .62]) * rng.uniform(.9, 1.15), 0., .12)
            flip = -flip; k += q['gap'] * rng.uniform(.7, 1.35) * (3.4 if o == 'feather' else 2. if o == 'tuft' else 1.)
        if lie and end > .99: brush(place(1.) - g * size * .25, g, size * .9)
    L = 2 * half * .95; shoot(np.array([-half * .98, 0, 0]), unit(np.array([1., rng.normal(0, .05), 0])), L, .0048 * (1.6 if coarse else 1), 0); main = out.wood[0][0]; n = q['shoots'] * (2 if coarse else 1); S = np.linspace(0, 1, len(main))
    for k in range(n):
        g = (k + .6) / (n + .4) * .90; c = np.array([np.interp(g, S, main[:, j]) for j in range(3)]); f = 1 if k % 2 else -1; b = f * rng.uniform(.68, 1.05); reach = wide * (1.06 - .68 * g) * rng.uniform(.68, 1.05) / max(.5, abs(math.sin(b))); shoot(c, np.array([math.cos(b), math.sin(b), rng.normal(.03, .12)]), reach, .0026 * (1.5 if coarse else 1), 1)
        for z in range(3 if coarse else 2): h = rng.uniform(.25, .8); c2 = c + np.array([math.cos(b), math.sin(b), 0]) * reach * h; b2 = b + rng.choice([-1, 1]) * rng.uniform(.6, .9); shoot(c2, np.array([math.cos(b2), math.sin(b2), rng.normal(.05, .22)]), reach * .45, .0018, 1)
    return out


def bark(wood):
    """Tubes of five sides: corners, normals, and how far along."""
    P, N = [], []
    for pts, rad in wood:
        g = unit(np.gradient(pts, axis=0)); a = np.linspace(0, 2 * np.pi, 6); s = unit(np.cross(g, (.1, .2, 1.))); b = np.cross(s, g); d = np.cos(a)[None, :, None] * s[:, None] + np.sin(a)[None, :, None] * b[:, None]; q = pts[:, None] + d * np.asarray(rad)[:, None, None]
        for i in range(len(pts) - 1):
            for k in range(5): P += [(q[i, k], q[i, k + 1], q[i + 1, k + 1]), (q[i, k], q[i + 1, k + 1], q[i + 1, k])]; n = unit(d[i, k] + d[i, k + 1]); N += [n, n]
    return np.array(P, np.float32), np.array(N, np.float32)


@njit(cache=True, nogil=True)
def paint(S, T, K, tone, F, pics, back, wood, zb, C, N):
    """Nearest strip of every pixel, with what its photograph shows there. S: x, y in pixels, nearness in metres. F: the three axes of a leaf as the eye has them."""
    h, w = zb.shape; top = pics.shape[1]; s = np.zeros(7, np.float32); r = top / 512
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
                if wood:
                    zb[y, x] = z
                    for e in range(3): C[y, x, e] = tone[f, e]; N[y, x, e] = F[f, 2, e] * sign
                    continue
                tx = (T[f, 0, 0] + u * (T[f, 1, 0] - T[f, 0, 0]) + v * (T[f, 2, 0] - T[f, 0, 0])) * r - .5; ty = (T[f, 0, 1] + u * (T[f, 1, 1] - T[f, 0, 1]) + v * (T[f, 2, 1] - T[f, 0, 1])) * r - .5; i, j = int(np.floor(ty)), int(np.floor(tx))
                if i < 0 or j < 0 or i >= top - 1 or j >= top - 1: continue
                a, b = ty - i, tx - j; k = K[f]; w0, w1, w2, w3 = (1 - a) * (1 - b), (1 - a) * b, a * (1 - b), a * b
                if pics[k, i, j, 3] * w0 + pics[k, i, j + 1, 3] * w1 + pics[k, i + 1, j, 3] * w2 + pics[k, i + 1, j + 1, 3] * w3 < .5: continue
                for e in range(7): s[e] = pics[k, i, j, e] * w0 + pics[k, i, j + 1, e] * w1 + pics[k, i + 1, j, e] * w2 + pics[k, i + 1, j + 1, e] * w3
                zb[y, x] = z; l = 0.
                for e in range(3): g = (F[f, 0, e] * s[4] + F[f, 1, e] * s[5] + F[f, 2, e] * s[6]) * sign; N[y, x, e] = g; l += g * g
                l = 1 / max(1e-6, np.sqrt(l)); c0, c1, c2 = s[0] * tone[f, 0], s[1] * tone[f, 1], s[2] * tone[f, 2]
                if sign < 0: g = .38 * (.3 * c0 + .59 * c1 + .11 * c2); c0, c1, c2 = (c0 * .62 + g * 1.02) * back, (c1 * .62 + g) * back, (c2 * .62 + g * .92) * back          # the underside is paler and greyer
                for e in range(3): N[y, x, e] *= l
                C[y, x, 0], C[y, x, 1], C[y, x, 2] = c0, c1, c2


def plan(kind, level):
    q = SPECIES[kind].get('square'); return ([(512 * (i % 4), 1024 * level + 512 * (i // 4), 512, 512) for i in range(8)], (q[level], q[level])) if q else (TILES[level], (FINE, WIDE)[level])


def develop(kind, pictures, box, level, tile):
    """One tile: the spray from above, or from the side for the card that stands across it."""
    hl, hw = plan(kind, level)[1]; side = tile >= (4 if level == 0 else 5) and 'square' not in SPECIES[kind]; coarse = level == 1; w, h = box[2:]; ss = 3 if level == 0 else 6; W, H = w * ss, h * ss; q = spray(kind, pictures, hl, hw, 100 * level + tile + 7, coarse)
    out = (hl * 1.03, (hl * .30 if side else hw) * 1.03); eye = np.array([(1., 0, 0), (0, 0, 1.), (0, -1., 0)]) if side else np.eye(3)
    def seen(p): p = p @ eye.T; return np.stack([(p[..., 0] / out[0] * .5 + .5) * W, (.5 - p[..., 1] / out[1] * .5) * H, p[..., 2]], -1).astype(np.float32)
    zb = np.full((H, W), -1e9, np.float32); C, N = np.zeros((H, W, 3), np.float32), np.zeros((H, W, 3), np.float32); P, T, K, tone, F = (np.array(v, np.float32) for v in (q.p, q.t, q.k, q.c, q.n)); K = K.astype(np.int64)
    span = SPECIES[kind]['size'] * H / (2 * out[1]); top = 512                                                                     # a picture about as large as the leaf will be
    while top > 32 and top > span * 1.5: top //= 2
    pics = np.stack([cv2.resize(p[0], (top, top), interpolation=cv2.INTER_AREA) for p in pictures]); paint(seen(P), T, K, tone, (F @ eye.T).astype(np.float32), pics, SPECIES[kind]['back'], False, zb, C, N)
    WP, WN = bark(q.wood); rng = np.random.default_rng(tile); paint(seen(WP), np.zeros((len(WP), 3, 2), np.float32), np.zeros(len(WP), np.int64), (np.array([.115, .088, .060]) * rng.uniform(.75, 1.25, len(WP))[:, None]).astype(np.float32), np.repeat((WN @ eye.T)[:, None], 3, 1).astype(np.float32), pics, 1., True, zb, C, N)
    # What lies under other leaves stands in their shade. Without this a spray is a heap of stickers.
    m = (zb > -1e8).astype(np.float32); z = np.where(m > 0, zb, 0); shade = np.ones_like(z); px = 2 * out[0] / W
    for reach, depth in ((.010, .010), (.035, .030)): s = max(.8, reach / px); near = cv2.GaussianBlur(z * m, (0, 0), s) / np.maximum(cv2.GaussianBlur(m, (0, 0), s), 1e-3); shade *= np.exp(-.55 * np.clip((near - z) / depth, -.35, 3.))
    C *= np.clip(shade, .22, 1.25)[..., None]; down = lambda v: v.reshape(h, ss, w, ss, -1).mean((1, 3)); return down(C * m[..., None]), down(N * m[..., None]), down(m[..., None])[..., 0]


def layer(kind, folder):
    """Colour, outline and slope of a whole layer."""
    q = SPECIES[kind]; pictures = cut(q['cut'], folder, q.get('lobes', False), q.get('only'))
    if kind == 'oleander': pictures += cut('petals', folder)
    A, B, al = np.zeros((SIZE, SIZE, 3), np.float32), np.zeros((SIZE, SIZE, 3), np.float32), np.zeros((SIZE, SIZE), np.float32)
    for level in (0, 1):
        with ThreadPoolExecutor(4) as crew:
            for (x, y, w, h), (c, n, a) in zip(plan(kind, level)[0], crew.map(lambda i: develop(kind, pictures, plan(kind, level)[0][i], level, i), range(len(plan(kind, level)[0])))): A[y:y + h, x:x + w], B[y:y + h, x:x + w], al[y:y + h, x:x + w] = c, n, a
    rgb = A / np.maximum(al, 1e-3)[..., None]; mean = A[:1024].sum((0, 1)) / al[:1024].sum(); gain = np.array(q['colour']) / mean
    if 'leaf' in q: gain = np.ones(3)                                                          # with flowers in it a mean says nothing of the leaves
    rgb = rgb * gain
    w = (al > .02).astype(np.float32); have = w > 0; C = np.where(have[..., None], rgb, 0).astype(np.float32)
    for r in (5, 15, 61, 201): bw = cv2.blur(w, (r, r)); bc = cv2.blur(C * w[..., None], (r, r)); f = ~have & (bw > .003); C[f] = (bc / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
    say(kind, 'from', CUTS[q['cut']][0], 'cover', round(float(al[:1024].mean()), 3), round(float(al[1728:].mean()), 3), 'gain', gain.round(2)); return C, np.clip(al * 1.1, 0, 1), np.where((al > .02)[..., None], unit(B), (0, 0, 1.)).astype(np.float32)


def grown(kind, scans, show):
    C, a, n = layer(kind, scans)
    if show: Path(show).mkdir(parents=True, exist_ok=True); cv2.imwrite(f'{show}/{kind}.png', np.dstack([np.round(255 * srgb(np.clip(C, 0, 1)))[..., ::-1], np.round(255 * a)]).astype(np.uint8))
    return colour_chain(C, a, coverage=.45), normal_chain(n[..., :2])


def moved(t):
    """From the sixteen equal squares of drvo.py to the places above."""
    c = np.floor(np.clip(t, 0, .99999) * 4).astype(int); f = t * 4 - c; level = c[:, 1] // 2; tile = (c[:, 1] % 2) * 4 + c[:, 0]; near = np.where(tile < 5, tile % 4, 4 + (tile - 5) % 2); B = np.array(TILES[0] + TILES[1], np.float32); b = B[np.where(level == 0, near, 6 + tile)]; return (b[:, :2] + f * b[:, 2:]) / SIZE


def main(folder, scans='inputs/lisce', show=None, only=None):
    folder = Path(folder); db = json.loads((folder / 'plants.json').read_bytes()); raw = np.fromfile(folder / 'plants.bin', np.uint8); get = lambda r: raw[r[0]:r[0] + r[1]]          # not mapped: Windows will not put a file in the place of one that is
    V = np.frombuffer(bytearray(get(db['vertices']).tobytes()), VERTEX); I = np.frombuffer(get(db['indices']).tobytes(), np.uint32); which, fresh = {}, 'lisce' not in db
    for kind, q in SPECIES.items():
        for m in db['models']:
            if m['name'] not in q['models']: continue
            for a, n, b in m['lods']:
                u = np.unique(I[a:a + n].astype(np.int64)) + b; u = u[(V['n'][u, 3] > 63) & (V['d'][u, 3] < 64)]; l = np.unique(V['d'][u, 3])
                if len(l) != 1 or which.setdefault(kind, int(l[0])) != l[0]: raise SystemExit('Beklenmeyen yaprak katmanı: ' + m['name'])
                if fresh and 'square' not in q: V['t'][u] = moved(V['t'][u])
    if sorted(v for k, v in which.items() if 'square' not in SPECIES[k]) != list(range(5, 17)): raise SystemExit('Yaprak katmanları beklenen yerde değil, tree.wgsl içindeki PHOTOS ile uyuşmaz.')
    wanted = [k for k in which if not only or k in only.split(',')]; made = {}
    for name in {SPECIES[k]['cut'] for k in wanted} | {'petals'}: fetch(CUTS[name][0], scans)
    with ProcessPoolExecutor(min(4, max(1, (os.cpu_count() or 2) - 1))) as crew:
        for kind, chains in zip(wanted, crew.map(grown, wanted, [str(scans)] * len(wanted), [show] * len(wanted))): made[which[kind]] = chains
    P = Pack(folder / 'lisce.tmp', 'plants'); P.db.update({k: v for k, v in db.items() if k not in ('textures', 'vertices', 'indices')}); P.db['lisce'] = 1
    for name, t in db['textures'].items():
        swap = {'leaf': 0, 'leafNormal': 1}.get(name); P.texture(name, t['format'], t['w'], t['h'], [made[i][swap] if swap is not None and i in made else [np.asarray(get(r)) for r in t['levels'][i]] for i in range(t['layers'])], t['dim'])
    P.db['vertices'] = P.put(np.frombuffer(V.tobytes(), np.uint8)); P.db['indices'] = P.put(get(db['indices'])); P.close()
    for end in ('bin', 'json'): (folder / 'lisce.tmp' / f'plants.{end}').replace(folder / f'plants.{end}')
    (folder / 'lisce.tmp').rmdir(); say('done')


if __name__ == '__main__': main(*sys.argv[1:])
