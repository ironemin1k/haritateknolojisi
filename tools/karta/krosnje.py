"""Depth in the crowns: how much of the sky every spray of leaves sees through the other leaves of its own tree, a bough in the middle as good as
none and the tips nearly all. The crowns were made with hardly any of it (a seventh between the darkest and the lightest), and stood there like cut paper.
Changes one byte of each corner of the near and the middle mesh of trees and bushes, nothing else. Runs after litice.py, as often as you like.
   py -3.12 tools/karta/krosnje.py bin/data/wild"""
from pathlib import Path
import json, sys, time
import numpy as np
from numba import njit, prange

VERTEX = np.dtype([('p', '<f4', 3), ('t', '<f4', 2), ('n', 'i1', 4), ('d', 'u1', 4)])
START, GRID = time.time(), 44
def say(*a): print(f'{time.time() - START:6.1f}', *a, flush=True)


def sphere(n):
    """Directions spread evenly, from a little below the level up to the zenith; what comes from above counts more."""
    y = 1 - (np.arange(n) + .5) / n * 1.3; r = np.sqrt(np.maximum(0, 1 - y * y)); a = np.arange(n) * 2.3999632; return np.column_stack([r * np.cos(a), y, r * np.sin(a)]), .30 + .70 * np.maximum(y, 0)


@njit(cache=True, parallel=True)
def light(P, lo, cell, D, dirs, weight, step):
    out = np.zeros(len(P)); g = np.array(D.shape)
    for k in prange(len(P)):
        total = 0.
        for j in range(len(dirs)):
            s = 0.; x, y, z = (P[k, 0] - lo[0]) / cell, (P[k, 1] - lo[1]) / cell, (P[k, 2] - lo[2]) / cell
            # The first step is left out, or every leaf would stand in its own shade.
            for n in range(1, 400):
                a, b, c = x + dirs[j, 0] * n * step, y + dirs[j, 1] * n * step, z + dirs[j, 2] * n * step; ia, ib, ic = int(a), int(b), int(c)
                if a < 0 or b < 0 or c < 0 or ia >= g[0] or ib >= g[1] or ic >= g[2]: break
                s += D[ia, ib, ic]
            total += weight[j] * np.exp(-.5 * s * step * cell)
        out[k] = total / weight.sum()
    return out


def crown(V, I, lods):
    """Leaf area in a cubic metre, from the near mesh, and the light that is left at every corner of both meshes."""
    a, n, b = lods[0]; tri = I[a:a + n].astype(np.int64).reshape(-1, 3) + b; tri = tri[V['n'][tri[:, 0], 3] > 63]
    if len(tri) < 60: return None
    q = V['p'][tri].astype(np.float64); area = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) / 2; lo, hi = q.min((0, 1)), q.max((0, 1)); cell = (hi - lo).max() / GRID; lo = lo - cell; shape = np.ceil((hi - lo) / cell).astype(int) + 2; D = np.zeros(shape)
    for u, v in ((.17, .17), (.66, .17), (.17, .66), (.33, .33)): w = ((q[:, 0] * (1 - u - v) + q[:, 1] * u + q[:, 2] * v - lo) / cell).astype(int); np.add.at(D, tuple(w.T), area * .55 / 4 / cell ** 3)
    dirs, weight = sphere(40); done = []
    for a, n, b in lods[:2]:
        u = np.unique(I[a:a + n].astype(np.int64)) + b; done.append((u, light(V['p'][u].astype(np.float64), lo, cell, D, dirs, weight, .8)))
    return done


def main(folder):
    folder = Path(folder); db = json.loads((folder / 'plants.json').read_bytes()); raw = np.memmap(folder / 'plants.bin', np.uint8, 'r+'); get = lambda r: raw[r[0]:r[0] + r[1]]
    V = np.frombuffer(bytearray(get(db['vertices']).tobytes()), VERTEX); I = np.frombuffer(get(db['indices']).tobytes(), np.uint32)
    for m in db['models']:
        if m['image'] < 0: continue
        made = crown(V, I, m['lods'])
        if made is None: continue
        leaf = V['n'][made[0][0], 3] > 63; top = np.percentile(made[0][1][leaf], 97); text = []
        for u, l in made:
            # The eye opens in the shade: between the heart and the rim lie two stops, not five.
            ao = np.clip(l / top, 0, 1) ** .62; V['d'][u, 0] = np.round(255 * np.clip(.10 + .90 * ao, 0, 1)); text.append(np.percentile(V['d'][u[V['n'][u, 3] > 63], 0], (5, 50, 95)).round().astype(int).tolist())
        say(f'{m["name"]:12}', 'near', text[0], 'middle', text[1])
    get(db['vertices'])[:] = np.frombuffer(V.tobytes(), np.uint8); raw.flush(); say('done')


if __name__ == '__main__': main(sys.argv[1])
