"""The far trees: every crown photographed anew from sixty-four sides, with the leaves and the shade it wears close by. Without this a tree would change
its foliage where its mesh gives way to its picture. The mean colour of each picture stays what it was, for the light was set by it.
Runs after krosnje.py, as often as you like.
   py -3.12 tools/karta/daleke.py bin/data/wild"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json, os, sys, time
import numpy as np
import cv2
import texture2ddecoder as T2
from numba import njit
from bc import colour_chain, halve, linear, mask_chain
from lisce import SPECIES, VERTEX, unit
from stabla import LAYERS

VIEWS, SS, START = 8, 3, time.time()
def say(*a): print(f'{time.time() - START:6.1f}', *a, flush=True)


@njit(cache=True, nogil=True)
def paint(S, T, E, pic, cut, zb, C, N):
    """Nearest triangle of every pixel. S: x, y in pixels, depth. T: place in the picture. E: three of normal, one of shade."""
    h, w = zb.shape; ph, pw = pic.shape[:2]
    for f in range(len(S)):
        x0, y0, z0 = S[f, 0, 0], S[f, 0, 1], S[f, 0, 2]; x1, y1, z1 = S[f, 1, 0], S[f, 1, 1], S[f, 1, 2]; x2, y2, z2 = S[f, 2, 0], S[f, 2, 1], S[f, 2, 2]; A = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(A) < 1e-9: continue
        for y in range(max(0, int(np.floor(min(y0, y1, y2)))), min(h - 1, int(np.ceil(max(y0, y1, y2)))) + 1):
            for x in range(max(0, int(np.floor(min(x0, x1, x2)))), min(w - 1, int(np.ceil(max(x0, x1, x2)))) + 1):
                px, py = x + .5, y + .5; u = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / A; v = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / A
                if u < 0 or v < 0 or u + v > 1: continue
                z = z0 + u * (z1 - z0) + v * (z2 - z0)
                if z >= zb[y, x]: continue
                i = int((T[f, 0, 1] + u * (T[f, 1, 1] - T[f, 0, 1]) + v * (T[f, 2, 1] - T[f, 0, 1])) * ph) % ph; j = int((T[f, 0, 0] + u * (T[f, 1, 0] - T[f, 0, 0]) + v * (T[f, 2, 0] - T[f, 0, 0])) * pw) % pw
                if pic[i, j, 3] < cut: continue
                zb[y, x] = z; o = E[f, 0, 3] + u * (E[f, 1, 3] - E[f, 0, 3]) + v * (E[f, 2, 3] - E[f, 0, 3]); l = 0.
                for e in range(3): C[y, x, e] = pic[i, j, e] * o; g = E[f, 0, e] + u * (E[f, 1, e] - E[f, 0, e]) + v * (E[f, 2, e] - E[f, 0, e]); N[y, x, e] = g; l += g * g
                l = 1 / max(1e-6, np.sqrt(l))
                for e in range(3): N[y, x, e] *= l


def bake(folder, name):
    db = json.loads((Path(folder) / 'plants.json').read_bytes()); raw = np.memmap(Path(folder) / 'plants.bin', np.uint8, 'r'); get = lambda r: raw[r[0]:r[0] + r[1]]; M = next(m for m in db['models'] if m['name'] == name)
    V = np.frombuffer(get(db['vertices']), VERTEX); a, n, b = M['lods'][0]; tri = np.frombuffer(get(db['indices']), np.uint32)[a:a + n].astype(np.int64).reshape(-1, 3) + b; PX = db['textures']['crown']['w'] // VIEWS; c, r = np.array(M['centre']), 0.
    p = V['p'][tri].astype(np.float64); c = (p.min((0, 1)) + p.max((0, 1))) / 2; r = np.linalg.norm(p - c, axis=2).max() * 1.01; nor = unit(V['n'][tri][..., :3] / 127.); shade = (V['d'][tri, 0] / 255.) ** .6; lay = V['d'][tri[:, 0], 3]; step = 2 * r * M['scale'] / (PX * SS)
    def picture(name_, layer, mip): t = db['textures'][name_]; w, h = max(1, t['w'] >> mip), max(1, t['h'] >> mip); q = np.frombuffer(T2.decode_bc7(get(t['levels'][layer][mip]).tobytes(), w, h), np.uint8).reshape(h, w, 4)[..., [2, 1, 0, 3]].astype(np.float32) / 255; q[..., :3] = linear(q[..., :3]); return q
    A, B, al = (np.zeros((VIEWS * PX, VIEWS * PX, k), np.float32) for k in (3, 4, 1)); parts = []
    for l in np.unique(lay):
        m = lay == l; leaf = l < 64; fine = .0011 * M['scale'] if leaf else .0015; parts.append((m, picture('leaf' if leaf else 'bark', l if leaf else l - 64, int(np.clip(np.floor(np.log2(step / fine)), 0, 6))), .42 if leaf else 0.))
    E = np.concatenate([nor, shade[..., None]], 2).astype(np.float32); uv = V['t'][tri].astype(np.float32); W = PX * SS
    for y in range(VIEWS):
        for x in range(VIEWS):
            q = np.array([x, y]) / (VIEWS - 1) * 2 - 1; px, pz = (q[0] - q[1]) / 2, (q[0] + q[1]) / 2; d = unit(np.array([px, max(0., 1 - abs(px) - abs(pz)), pz])); right = unit(np.cross([0, 1., 0], d)) if abs(d[1]) < .999 else np.array([1., 0, 0]); up = np.cross(d, right); g = (p - c) / r
            S = np.stack([(g @ right * .5 + .5) * W, (.5 - g @ up * .5) * W, -(g @ d)], -1).astype(np.float32); zb = np.full((W, W), 1e9, np.float32); C, N = np.zeros((W, W, 3), np.float32), np.zeros((W, W, 3), np.float32)
            for m, pic, cut in parts: paint(S[m], uv[m], E[m], pic, cut, zb, C, N)
            k = (zb < 1e8).astype(np.float32); down = lambda v: v.reshape(PX, SS, PX, SS, -1).mean((1, 3)); s = np.s_[y * PX:(y + 1) * PX, x * PX:(x + 1) * PX]; A[s] = down(C * k[..., None]); B[s] = down(np.dstack([N * .5 + .5, np.where(k > 0, zb, 0) * .5 + .5]) * k[..., None]); al[s] = down(k)
    al = al[..., 0]; rgb = A / np.maximum(al, 1e-3)[..., None]; nb_ = B / np.maximum(al, 1e-3)[..., None]; old = picture('crown', M['image'], 0); was = old[..., 3] > .5; mean = old[was][:, :3].mean(0); gain = mean / (A.sum((0, 1)) / al.sum()) if name not in GROWN else np.full(3, .70); rgb = rgb * gain
    w = (al > .03).astype(np.float32); have = w > 0; C = np.dstack([rgb, nb_]) * w[..., None]
    for rr in (3, 7, 15, 31): bw = cv2.blur(w, (rr, rr)); bc_ = np.dstack([cv2.blur(C[..., k] * w, (rr, rr)) for k in range(7)]); f = ~have & (bw > .003); C[f] = (bc_ / np.maximum(bw, 1e-5)[..., None])[f]; have |= f; w = have.astype(np.float32)
    C[~have] = np.r_[mean if name not in GROWN else A.sum((0, 1)) / al.sum(), .5, .8, .5, .5]; on = was & (al > .5); far = np.frombuffer(T2.decode_bc7(get(db['textures']['crownNormal']['levels'][M['image']][0]).tobytes(), PX * 4, PX * 4), np.uint8).reshape(PX * 4, PX * 4, 4)[..., [2, 1, 0, 3]] / 255.; small = halve(C[..., 3:].astype(np.float32)); k = on[::2, ::2]
    note = f'{name:12} gain {gain.round(2)} covers {al.mean():.3f} was {(old[..., 3]).mean():.3f} same place {on.sum() / max(1, (was | (al > .5)).sum()):.2f} depth {np.corrcoef(small[..., 3][k], far[..., 3][k])[0, 1]:.2f} normal {np.mean([(np.corrcoef(small[..., e][k], far[..., e][k])[0, 1]) for e in range(3)]):.2f}'
    return M['image'], colour_chain(C[..., :3].astype(np.float32), al.astype(np.float32), coverage=.45, levels=db['textures']['crown']['mips']), mask_chain(small, levels=db['textures']['crownNormal']['mips']), note


GROWN = {n for q in LAYERS.values() for n in q['trees']}          # trees of the scans: their pictures keep their own colour. .70: as the shader of the far trees brightens what it reads


def main(folder, only=None):
    folder = Path(folder); db = json.loads((folder / 'plants.json').read_bytes()); worn = {m for q in SPECIES.values() for m in q['models']} | GROWN; names = [m['name'] for m in db['models'] if m['name'] in worn and (not only or m['name'] in only.split(','))]; made = {}
    with ProcessPoolExecutor(min(6, max(1, (os.cpu_count() or 2) - 1))) as crew:
        for i, a, b, note in crew.map(bake, [str(folder)] * len(names), names): made[i] = (a, b); say(note)
    raw = np.memmap(folder / 'plants.bin', np.uint8, 'r+')                                        # the same sizes in the same places
    for i, chains in made.items():
        for name, levels in zip(('crown', 'crownNormal'), chains):
            for (at, n), data in zip(db['textures'][name]['levels'][i], levels):
                if len(data) != n: raise SystemExit('Beklenmeyen doku boyutu: ' + name)
                raw[at:at + n] = np.frombuffer(data, np.uint8)
    raw.flush(); say('done')


if __name__ == '__main__': main(*sys.argv[1:])
