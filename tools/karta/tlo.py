"""Four more scans for the ground, appended to the sixteen of scans.bin. All of Poly Haven, CC0.
  16 KARST, 17 SHELF   two hillsides of bare rock flown over with a drone, ninety metres each. Not their colours are kept but what they know:
                       where rock ends and earth begins, how high every block and ledge stands out, its cracks and its grain
  18 FACE              the cliff of litice.py unrolled into a sheet that repeats, for walls that are too large for pieces
  19 TAR               old asphalt with its chippings
   py -3.12 tools/karta/tlo.py bin/data/wild [SCANS]      writes scans.bin and scans.json anew and keeps the old ones in izvor/"""
from pathlib import Path
import hashlib, json, os, shutil, sys, urllib.request
import numpy as np
import cv2
from scipy import ndimage as ndi
from bc import colour_chain, linear, normal_chain
from store import Pack
from litice import fetch as fetch_model, gather, load, say, shadow, smooth_normals, unit, weld

SIZE = 2048
ease = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))
blur = lambda a, s: ndi.gaussian_filter(a, s, mode='wrap')


def fetch(name, folder):
    """Colour, normal and height of a texture at 2048, every file checked against the sum Poly Haven gives for it."""
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'asset-fetch/1.0'}), timeout=300)
    base = Path(folder) / name; base.mkdir(parents=True, exist_ok=True); note = base / 'files.json'
    if not note.exists(): note.write_bytes(get('https://api.polyhaven.com/files/' + name).read())
    d, out = json.loads(note.read_bytes()), []
    for key in ('Diffuse', 'nor_gl', 'Displacement'):
        q = d[key]['2k']; e = q.get('png') if key == 'Displacement' and 'png' in q else q.get('jpg') or q['png']; path = base / (key + '.' + e['url'].rsplit('.', 1)[1])
        if not e['url'].startswith('https://dl.polyhaven.org/'): raise SystemExit('Beklenmeyen adres: ' + e['url'])
        if not path.exists() or hashlib.md5(path.read_bytes()).hexdigest() != e['md5']:
            data = get(e['url']).read()
            if hashlib.md5(data).hexdigest() != e['md5']: raise SystemExit('İndirilen dosya hatalı, tekrar çalıştırın: ' + name)
            path.write_bytes(data); say('indirildi', name, path.name)
        a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED); a = a[..., 0] if key == 'Displacement' and a.ndim == 3 else a; top = 65535. if a.dtype == np.uint16 else 255.; a = cv2.resize(a.astype(np.float32) / top, (SIZE, SIZE), interpolation=cv2.INTER_AREA); out.append(a if a.ndim == 2 else a[..., 2::-1])
    return linear(out[0]).astype(np.float32), unit(out[1] * 2 - 1).astype(np.float32), out[2]


def hillside(scan):
    """Rock or earth as a distance to the seam between them, the grain of both, how dry the earth is, and the height of the rock above the earth."""
    c, n, h = scan; l = c @ np.array([.2126, .7152, .0722], np.float32) + 1e-4; green = blur((c[..., 1] - .5 * (c[..., 0] + c[..., 2])) / l, 1.5); red = blur(c[..., 0] / np.maximum(c[..., 2], 1e-3), 1.5)
    bright = blur(l, 1.2) / np.percentile(l, 90); rock = ease(.22, .55, bright) * ease(.30, .05, green) * ease(6.5, 3.6, red); rock = blur(rock, 1.) > .42
    rock = ndi.binary_opening(ndi.binary_closing(np.pad(rock, 32, mode='wrap'), iterations=2), iterations=1); labels, k = ndi.label(rock); size = np.bincount(labels.ravel()); rock = rock & (size[labels] > 60)
    seam = (ndi.distance_transform_edt(rock) - ndi.distance_transform_edt(~rock))[32:-32, 32:-32]; rock = rock[32:-32, 32:-32]; field = np.clip(.5 + seam / 36., 0, 1)
    def level(mask, s): w = blur(mask.astype(np.float32), s) + 1e-4; return lambda a: blur(a * mask, s) / w
    earth = level(~rock, 34.)(h); top = np.maximum(h - earth, 0); height = np.clip(top / np.percentile(top[rock], 97), 0, 1) ** .8; height = np.where(rock, height, height * .35)
    grain = np.where(rock, l / level(rock, 60.)(l), l / level(~rock, 30.)(l)); dry = np.where(rock, .5, ease(.18, -.22, green)); dry = blur(dry, 2.)
    say('hillside, rock', round(float(rock.mean()), 2), 'height of it', np.percentile(height[rock], [10, 50, 90]).round(2).tolist())
    return np.dstack([field, np.clip(grain * .42, 0, 1), dry]).astype(np.float32), n, height.astype(np.float32)


def sheet(base, side=14.4, over=1.4):
    """Two rows of the cliff, one above the other, seen straight on. Where they meet themselves and each other the stone that stands out wins."""
    p, t, i, diff, norm, _ = load(base); px = SIZE / side; o = int(over * px); w, h = SIZE + o, SIZE // 2 + o; rows = []
    for x0 in (-18.3, 2.9 - over):
        y0 = .55; keep = (p[:, 0] > x0 - .2) & (p[:, 0] < x0 + side + over + .2); f = i[keep[i].all(1)]; used, f = np.unique(f, return_inverse=True); f = f.reshape(-1, 3); q, uv = p[used].astype(np.float64), t[used]; v, j, back = weld(q, f); fine = smooth_normals(v, j)[back]
        S = np.column_stack([(q[:, 0] - x0) * px, h - (q[:, 1] - y0) * px, q[:, 2]]); zb = np.full((h, w), -1e9); hit = np.full((h, w), -1, np.int64); bu = np.zeros((h, w), np.float32); bv = np.zeros((h, w), np.float32); shadow(S, f, zb, hit, bu, bv)
        L = np.zeros((h, w, 5), np.float32); gather(hit, bu, bv, f, np.column_stack([uv, fine]).astype(np.float32), L); ok = hit >= 0; look = lambda a: cv2.remap(a, (L[..., 0] * a.shape[1] - .5).astype(np.float32), (L[..., 1] * a.shape[0] - .5).astype(np.float32), cv2.INTER_AREA)
        e1, e2 = q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]; d1, d2 = uv[f[:, 1]] - uv[f[:, 0]], uv[f[:, 2]] - uv[f[:, 0]]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]; T = unit((e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det); B = unit((e1 * d2[:, :1] - e2 * d1[:, :1]) / det)
        m = look(norm).astype(np.float32) / 127.5 - 1; at = np.maximum(hit, 0); n = unit(T[at] * m[..., :1] + B[at] * m[..., 1:2] + L[..., 2:] * m[..., 2:]); n[..., 2] = np.maximum(n[..., 2], .25); c = linear(look(diff).astype(np.float32) / 255); z = np.where(ok, zb, 0)
        if not ok.all(): _, (a, b) = ndi.distance_transform_edt(~ok, return_indices=True); c, n, z = c[a, b], n[a, b], z[a, b]
        z = z - ndi.gaussian_filter(z, 2.2 * px); rows.append((np.dstack([c, unit(n)]).astype(np.float32), z.astype(np.float32))); say('row from', x0, 'missing', round(float((~ok).mean()), 4))
    def join(a, b, axis):
        """The end of a laid over the beginning of b."""
        (A, za), (B, zb_) = a, b; A, B, za, zb_ = (np.moveaxis(v, axis, 0) for v in (A, B, za, zb_)); k = np.linspace(0, 1, o)[:, None]; s = ease(.28, .72, k + .55 * (zb_[:o] - za[-o:]) * np.clip(4 * k * (1 - k), 0, 1)); mix = np.concatenate([A[-o:] * (1 - s[..., None]) + B[:o] * s[..., None], B[o:]]); z = np.concatenate([za[-o:] * (1 - s) + zb_[:o] * s, zb_[o:]]); return np.moveaxis(mix, 0, axis), np.moveaxis(z, 0, axis)
    cut = lambda r, a, n: tuple(np.take(v, range(n), axis=a) for v in r); rows = [cut(join(r, r, 1), 1, SIZE) for r in rows]; half = SIZE // 2; A, B = rows
    top, low = cut(join(B, A, 0), 0, half), cut(join(A, B, 0), 0, half); M, z = np.concatenate([top[0], low[0]]), np.concatenate([top[1], low[1]]); c, n = M[..., :3], unit(M[..., 3:])
    l = c @ np.array([.2126, .7152, .0722], np.float32) + 1e-4; c = c * ((l.mean() / blur(l, 190)) ** .6)[..., None]; c *= .205 / (c @ np.array([.2126, .7152, .0722], np.float32)).mean(); lo, hi = np.percentile(z, (1, 99)); say('face, relief', round(float(hi - lo), 2), 'm')
    return np.clip(c, 0, 1), n, np.clip((z - lo) / (hi - lo), 0, 1)


def tar(scan):
    c, n, h = scan; l = c @ np.array([.2126, .7152, .0722], np.float32); g = l / blur(l, 120); h = h - blur(h, 40); lo, hi = np.percentile(h, (1, 99)); return np.repeat((np.clip(g, .2, 3.) * .085)[..., None], 3, 2).astype(np.float32), n, np.clip((h - lo) / max(hi - lo, 1e-5), 0, 1)


def main(folder, scans):
    folder = Path(folder); keep = folder / 'izvor'; keep.mkdir(exist_ok=True)
    for end in ('bin', 'json'):
        if not (keep / f'scans.{end}').exists(): shutil.copy2(folder / f'scans.{end}', keep / f'scans.{end}')
    db = json.loads((keep / 'scans.json').read_bytes()); raw = np.memmap(keep / 'scans.bin', np.uint8, 'r'); get = lambda r: np.asarray(raw[r[0]:r[0] + r[1]])
    if db['textures']['ground']['layers'] != 16: raise SystemExit('izvor/ içinde on altı katmanlı scans dosyaları beklenir.')
    new = [hillside(fetch('rocky_terrain_03', scans)), hillside(fetch('rocky_terrain', scans)), sheet(fetch_model('coastal_cliff_02', scans)), tar(fetch('asphalt_04', scans))]
    if PREVIEW:
        for k, (c, n, h) in zip((16, 17, 18, 19), new): cv2.imwrite(f'{PREVIEW}/tlo{k}.png', np.hstack([np.clip(255 * (c if k < 18 else c ** (1 / 2.2))[..., ::-1], 0, 255), np.repeat(h[..., None] * 255, 3, 2), (n[..., ::-1] * .5 + .5) * 255]).astype(np.uint8))
    P = Pack(str(folder / 'yeni'), 'scans'); more = {'ground': [colour_chain(c.astype(np.float32), h.astype(np.float32)) for c, _, h in new], 'groundNormal': [normal_chain(n[..., :2]) for _, n, _ in new]}
    for name, t in db['textures'].items(): P.texture(name, t['format'], t['w'], t['h'], [[get(l) for l in mips] for mips in t['levels']] + more.get(name, []), t['dim'])
    P.db['spans'] = db['spans'] + [46., 52., 14.4, 4.]; P.close()
    for end in ('bin', 'json'): os.replace(folder / 'yeni' / f'scans.{end}', folder / f'scans.{end}')
    (folder / 'yeni').rmdir(); say('done')


PREVIEW = os.environ.get('LITICE_PREVIEW', '')
if __name__ == '__main__': main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parents[2] / 'inputs/litice')
