"""Walls of real limestone for the road cuts: pieces of two cliffs that were scanned stone by stone, made light enough to line a road with.
Poly Haven, CC0: coastal_cliff_01 and coastal_cliff_02. Each piece is some eleven metres of cliff. What the millions of triangles
knew goes into its colour and normal picture, what the eye needs of the shape stays as twelve, three and one thousand triangles.
The edges bend back into the hill, so that a piece can be let into any bank. Half of them lean back like the bank itself.
   py -3.12 tools/karta/litice.py bin/data/wild [SCANS]      writes plants.bin and plants.json anew and keeps the old ones in izvor/"""
from pathlib import Path
import hashlib, json, os, shutil, sys, time, urllib.request
import numpy as np
import cv2
from numba import njit, prange
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import fast_simplification
from bc import colour_chain, linear, normal_chain
from store import Pack

SIZE, WIDE, SS = 2048, 11.6, 2
VIEW = np.radians(20.)                                                                     # the picture looks down on a piece a little, so that its top gets a share
UP, TOWARDS = np.array([0, np.cos(VIEW), -np.sin(VIEW)]), np.array([0, np.sin(VIEW), np.cos(VIEW)])
# name, scan, from, to, lean in degrees, scale. The old face1 and face2 make way: their scans are blurred and painted.
PIECES = [('cliff3', 'coastal_cliff_02', -18.6, -7.4, 0., 1.), ('cliff4', 'coastal_cliff_02', -8.2, 2.6, 30., 1.), ('cliff5', 'coastal_cliff_02', 1.6, 12.2, 8., 1.), ('cliff6', 'coastal_cliff_02', 10., 20.2, 32., 1.),
          ('face1', 'coastal_cliff_01', -44.4, -33.4, 12., 1.), ('face2', 'coastal_cliff_02', -14., -3.4, 24., 1.)]
VERTEX = np.dtype([('p', '<f4', 3), ('t', '<f4', 2), ('n', 'i1', 4), ('d', 'u1', 4)])
START = time.time()
def say(*a): print(f'{time.time() - START:6.1f}', *a, flush=True)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
ease = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))


def fetch(name, folder):
    """The scan with its largest pictures, every file checked against the sum Poly Haven gives for it."""
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'asset-fetch/1.0'}), timeout=300)
    base = Path(folder) / name; base.mkdir(parents=True, exist_ok=True); note = base / 'files.json'
    if not note.exists(): note.write_bytes(get('https://api.polyhaven.com/files/' + name).read())
    e = json.loads(note.read_bytes())['gltf']['8k']['gltf']
    for rel, x in [(name + '.gltf', e), *e['include'].items()]:
        path = (base / rel).resolve()
        if base.resolve() not in path.parents or not x['url'].startswith('https://dl.polyhaven.org/'): raise SystemExit('Beklenmeyen dosya yolu: ' + rel)
        if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == x['md5']: continue
        path.parent.mkdir(parents=True, exist_ok=True); data = get(x['url']).read()
        if hashlib.md5(data).hexdigest() != x['md5']: raise SystemExit('İndirilen dosya hatalı, tekrar çalıştırın: ' + rel)
        path.write_bytes(data); say('indirildi', rel, len(data) >> 20, 'MB')
    return base


def load(base):
    d = json.loads(next(base.glob('*.gltf')).read_bytes()); raw = np.fromfile(base / d['buffers'][0]['uri'], np.uint8)
    def read(i):
        a = d['accessors'][i]; v = d['bufferViews'][a['bufferView']]; T = {5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a['componentType']]; k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]; at = v.get('byteOffset', 0) + a.get('byteOffset', 0); item = np.dtype(T).itemsize * k; step = v.get('byteStride', item)
        return np.lib.stride_tricks.as_strided(raw[at:], (a['count'], item), (step, 1)).copy().view(T).reshape(-1, k)
    q = d['meshes'][0]['primitives'][0]; A = q['attributes']; picture = lambda end: cv2.imread(str(next((base / 'textures').glob('*' + end))))[..., ::-1]
    return read(A['POSITION']), read(A['TEXCOORD_0']), read(q['indices']).ravel().astype(np.int64).reshape(-1, 3), picture('diff_8k.jpg'), picture('nor_gl_8k.jpg'), picture('arm_8k.jpg')[..., 0]


@njit(cache=True)
def shadow(S, I, zb, hit, bu, bv):
    """Nearest triangle of every pixel and the place in it. S: x, y in pixels, nearness."""
    h, w = zb.shape
    for f in range(len(I)):
        x0, y0, z0 = S[I[f, 0]]; x1, y1, z1 = S[I[f, 1]]; x2, y2, z2 = S[I[f, 2]]; A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(A) < 1e-9: continue
        for y in range(max(0, int(np.floor(min(y0, y1, y2)))), min(h - 1, int(np.ceil(max(y0, y1, y2)))) + 1):
            for x in range(max(0, int(np.floor(min(x0, x1, x2)))), min(w - 1, int(np.ceil(max(x0, x1, x2)))) + 1):
                px, py = x + .5, y + .5; u = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / A; v = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / A
                if u < -1e-3 or v < -1e-3 or u + v > 1.001: continue
                z = z0 + u * (z1 - z0) + v * (z2 - z0)
                if z > zb[y, x]: zb[y, x], hit[y, x], bu[y, x], bv[y, x] = z, f, u, v


@njit(cache=True, parallel=True)
def gather(hit, bu, bv, I, values, out):
    h, w = hit.shape
    for y in prange(h):
        for x in range(w):
            f = hit[y, x]
            if f < 0: continue
            a, b = bu[y, x], bv[y, x]
            for k in range(values.shape[1]): out[y, x, k] = values[I[f, 0], k] * (1 - a - b) + values[I[f, 1], k] * a + values[I[f, 2], k] * b


def smooth_normals(p, i):
    q = p[i]; n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); o = np.zeros_like(p)
    for k in range(3): np.add.at(o, i[:, k], n)
    return unit(o)


def weld(p, i):
    _, first, back = np.unique(np.round(p * 2000).astype(np.int64), axis=0, return_index=True, return_inverse=True); j = back.ravel()[i]
    return p[first], j[(j[:, 0] != j[:, 1]) & (j[:, 1] != j[:, 2]) & (j[:, 0] != j[:, 2])], back.ravel()


def piece(scan, x0, x1, lean):
    p, t, i, diff, norm, occ = scan; mid = (x0 + x1) / 2; half = (x1 - x0) / 2
    inside = (p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > .1); f = i[inside[i].all(1)]; used, f = np.unique(f, return_inverse=True); f = f.reshape(-1, 3); q = p[used].astype(np.float64); uv = t[used]
    front = np.median(q[(q[:, 1] > 2) & (q[:, 1] < 6), 2]); q -= [mid, .1, front]
    keep = q[:, 2] > -3.4; f = f[keep[f].all(1)]
    # the sides and the far edge of the top bend back and down into the hill, each at its own depth, so that no two pieces end alike
    wave = .35 * np.sin(q[:, 1] * 1.1 + mid) + .22 * np.sin(q[:, 1] * 2.7 + 2 * mid); side = np.clip((np.abs(q[:, 0]) - (half - 1.35 - wave)) / 1.35, 0, 1.3); back = np.clip((-1.9 - q[:, 2]) / 1.5, 0, 1)
    q[:, 2] -= 1.7 * side ** 2; q[:, 1] -= 1.3 * back ** 2 + .9 * side ** 2 * ease(5., 9., q[:, 1])
    place = lambda v: np.column_stack([(v[:, 0] / WIDE + .5) * SIZE, SIZE - 8 - (v @ UP + .35) * SIZE / WIDE, v @ TOWARDS])
    # ---- the fine surface, seen by the picture
    w, j, back_ = weld(q, f); fine = smooth_normals(w, j)[back_]; big = SIZE * SS; zb = np.full((big, big), -1e9); hit = np.full((big, big), -1, np.int64); bu = np.zeros((big, big), np.float32); bv = np.zeros((big, big), np.float32)
    shadow(place(q) * [SS, SS, 1], f, zb, hit, bu, bv); e1, e2 = q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]; d1, d2 = uv[f[:, 1]] - uv[f[:, 0]], uv[f[:, 2]] - uv[f[:, 0]]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    along = unit((e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det[:, None]).astype(np.float32); upward = unit((e1 * d2[:, :1] - e2 * d1[:, :1]) / det[:, None]).astype(np.float32)      # v runs down in the picture of a glTF, so this is up
    have = hit >= 0; layer = np.zeros((big, big, 5), np.float32); gather(hit, bu, bv, f, np.column_stack([uv, fine]).astype(np.float32), layer); at = hit[have]
    look = lambda im: cv2.remap(im, (layer[..., 0] * im.shape[1] - .5).astype(np.float32), (layer[..., 1] * im.shape[0] - .5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    c = linear(look(diff).astype(np.float32) / 255); o = look(occ).astype(np.float32)[..., None] / 255; m = look(norm)[have].astype(np.float32) / 127.5 - 1; n = np.zeros((big, big, 3), np.float32); n[have] = unit(along[at] * m[:, :1] + upward[at] * m[:, 1:2] + layer[have][:, 2:] * m[:, 2:]); share = have.astype(np.float32)[..., None]
    down = lambda a: a.reshape(SIZE, SS, SIZE, SS, -1).mean((1, 3)); part = np.maximum(down(share), 1e-4); c = down(c * (.45 + .55 * o) * share) / part; n = down(n * share) / part; cover = down(share)[..., 0] > .5
    depth = np.where(cover, down(np.where(have, zb, 0)[..., None] * share)[..., 0] / part[..., 0], np.nan)
    # ---- the light meshes
    meshes = []; v, k = w.astype(np.float32), j.astype(np.int32)
    for most in (12000, 3200, 820): v, k = fast_simplification.simplify(v, k, target_count=most, agg=5); v, k, _ = weld(v.astype(np.float64), k.astype(np.int64)); u, k = np.unique(k, return_inverse=True); v = v[u]; k = k.reshape(-1, 3); meshes.append((v, k)); v, k = v.astype(np.float32), k.astype(np.int32)
    v, k = meshes[0]; N = smooth_normals(v, k); zb = np.full((SIZE, SIZE), -1e9); hit = np.full((SIZE, SIZE), -1, np.int64); bu = np.zeros((SIZE, SIZE), np.float32); bv = np.zeros((SIZE, SIZE), np.float32); shadow(place(v), k, zb, hit, bu, bv); coarse = np.zeros((SIZE, SIZE, 3), np.float32); gather(hit, bu, bv, k, N.astype(np.float32), coarse); ok = cover & (hit >= 0)
    # Written in the frame that the shader builds from the slant of the picture on the surface: along it, up it and out of it.
    a = unit(coarse[ok]); face = np.maximum(a @ TOWARDS, .22)[:, None]; T = unit(np.array([1., 0, 0]) - TOWARDS * (a[:, :1] / face)); B = unit(UP - TOWARDS * ((a @ UP)[:, None] / face)); g = unit(n[ok]); det = (T * np.cross(B, a)).sum(1); part_ = lambda x: (g * x).sum(1) / np.where(np.abs(det) < .15, .15, det)
    flat = np.zeros((SIZE, SIZE, 3), np.float32); flat[..., 2] = 1; r = np.column_stack([part_(np.cross(B, a)), part_(np.cross(a, T)), part_(np.cross(T, B))]); r[:, 2] = np.maximum(r[:, 2], .15); flat[ok] = unit(r)
    # bleed over the rim, or the far mips go black there
    _, (iy, ix) = ndi.distance_transform_edt(~cover, return_indices=True); c = c[iy, ix]; flat = flat[iy, ix]
    # ---- how much sky a place sees: what lies deeper than its surroundings sees less
    deep = np.where(np.isnan(depth), np.nanmin(depth), depth); small = cv2.resize(deep.astype(np.float32), (512, 512), interpolation=cv2.INTER_AREA); dark = np.zeros((512, 512), np.float32)
    for radius, weight in ((.35, .42), (1., .34), (2.6, .24)): s = radius * 512 / WIDE; dark += weight * np.clip((ndi.gaussian_filter(small, s) - small) / (radius * .55), 0, 1)
    models = []
    for v, k in meshes:
        N = smooth_normals(v, k); s = place(v); y = np.clip((s[:, 1] / 4).astype(int), 0, 511); x = np.clip((s[:, 0] / 4).astype(int), 0, 511); ao = np.clip(1 - 1.15 * dark[y, x], .12, 1) * (.72 + .28 * ease(-.55, .35, N[:, 1]))
        a = np.radians(lean); R = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]).T       # the head of the piece goes back into the hill
        z = np.zeros(len(v), VERTEX); z['p'] = v @ R.T; z['t'] = np.column_stack([s[:, 0], s[:, 1]]) / SIZE; z['n'][:, :3] = np.round((N @ R.T) * 127); z['d'][:, 0] = np.round(ao * 255); z['d'][:, 2] = 128
        # Where the picture looks along the stone, or another ledge stood before it, it holds only streaks. The shader lays the unrolled cliff there instead.
        reach = ndi.minimum_filter(deep, 5); hid = np.clip((reach[np.clip(s[:, 1].astype(int), 0, SIZE - 1), np.clip(s[:, 0].astype(int), 0, SIZE - 1)] - s[:, 2] - .10) / .25, 0, 1); z['d'][:, 1] = np.round(255 * np.maximum(1 - ease(.20, .52, N @ TOWARDS), hid)); models.append((z, k))
    return models, c.astype(np.float32), flat


def main(folder, scans):
    folder = Path(folder); keep = folder / 'izvor'; keep.mkdir(exist_ok=True)
    for end in ('bin', 'json'):
        if not (keep / f'plants.{end}').exists(): shutil.copy2(folder / f'plants.{end}', keep / f'plants.{end}')
    db = json.loads((keep / 'plants.json').read_bytes()); raw = np.memmap(keep / 'plants.bin', np.uint8, 'r'); get = lambda r: raw[r[0]:r[0] + r[1]]
    if 'litice' in db: raise SystemExit('izvor/ içinde duvarsız plants dosyaları beklenir.')
    models = db['models']; vs, ids = [get(db['vertices'])], [get(db['indices'])]; vo, io = db['vertices'][1] // VERTEX.itemsize, db['indices'][1] // 4; layers = db['textures']['rock']['layers']; cache, extra, done = {}, [], []
    for name, scan, x0, x1, lean, scale in PIECES:
        if scan not in cache: cache = {scan: load(fetch(scan, scans))}
        made, colour, normal = piece(cache[scan], x0, x1, lean); e = next((m for m in models if m['name'] == name), None)
        if e is None: e = dict(name=name); done.append(e)
        v = made[0][0]['p']; c = (v.min(0) + v.max(0)) / 2; e.update(scale=scale, tint=[1, 1, 1], lods=[], centre=c.tolist(), radius=float(np.linalg.norm(v - c, axis=1).max() * 1.01), height=float(v[:, 1].max()), triangles=[len(k) for _, k in made], image=-1)
        for z, k in made: z['d'][:, 3] = 128 + layers + len(extra); e['lods'].append([io, k.size, vo]); vs.append(np.frombuffer(z.tobytes(), np.uint8)); ids.append(np.frombuffer(k.astype(np.uint32).tobytes(), np.uint8)); vo += len(z); io += k.size
        extra.append((colour_chain(colour, np.ones(colour.shape[:2], np.float32)), normal_chain(normal[..., :2]))); say(name, 'from', scan, e['triangles'], 'triangles, mean colour', (255 * colour.mean((0, 1)) ** (1 / 2.2)).round().tolist(), 'size', np.ptp(v, axis=0).round(1).tolist())
        if PREVIEW: cv2.imwrite(f'{PREVIEW}/{name}.png', np.clip(255 * colour[..., ::-1] ** (1 / 2.2), 0, 255).astype(np.uint8)); cv2.imwrite(f'{PREVIEW}/{name}_n.png', ((normal[..., ::-1] * .5 + .5) * 255).astype(np.uint8))
    # New kinds stand before the herbs: the kind of a plant is its place among the models that are none.
    first = next(i for i, m in enumerate(models) if m['image'] == -2); models[first:first] = done; assert sum(m['image'] != -2 for m in models) <= 64
    P = Pack(str(folder / 'yeni'), 'plants')
    for name, t in db['textures'].items(): more = {'rock': [c for c, _ in extra], 'rockNormal': [n for _, n in extra]}.get(name, []); P.texture(name, t['format'], t['w'], t['h'], [[np.asarray(get(l)) for l in mips] for mips in t['levels']] + more, t['dim'])
    P.db['vertices'], P.db['indices'] = P.put(np.concatenate(vs)), P.put(np.concatenate(ids)); P.db.update({k: v for k, v in db.items() if k not in P.db}, models=models, litice=1); P.close()
    for end in ('bin', 'json'): os.replace(folder / 'yeni' / f'plants.{end}', folder / f'plants.{end}')
    (folder / 'yeni').rmdir(); say('done')


PREVIEW = os.environ.get('LITICE_PREVIEW', '')
if __name__ == '__main__': main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parents[2] / 'inputs/litice')
