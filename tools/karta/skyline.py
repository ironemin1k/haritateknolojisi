"""Bake the outer Dinaric ranges from the packed survey and local GLO-30 tiles.
Run after the final terrain pass. Never writes the drivable survey.
py -3.12 tools/karta/skyline.py bin/data/wild
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from numba import njit, prange
from compose import REGIONS, at
from frame import smooth
from fluvial import fbm
import stijene
import dem

STEP, HALF = 16, 32768
N = 2 * HALF // STEP + 1


def sample_mountains(x, z):
    # Sample fine real GLO-30 relief across all 14 Croatian regions so
    # northern Zagora, islands and outer massifs retain real geomorphology.
    residual = np.zeros((N, N), np.float32)
    total = np.full_like(residual, .00001)
    tiles = [(int(f.stem[1:3]), int(f.stem[8:11]), f.stem) for f in sorted(Path(dem.HERE, 'dem').glob('*.tif'))]
    for region in REGIONS:
        name, _, _, cx, cz, _, up, _, _, a, b, _ = region
        lat, lon = at(region, x, z)
        weight = (1. + ((x * .001 - cx) / (a * 1.25)) ** 2 + ((z * .001 - cz) / (b * 1.25)) ** 2) ** -1.85
        for la, lo, stem in tiles:
            ii = np.flatnonzero((lon > lo) & (lon < lo + 1))
            jj = np.flatnonzero((lat > la) & (lat < la + 1))
            if not ii.size or not jj.size:
                continue
            box = np.s_[jj[0]:jj[-1] + 1, ii[0]:ii[-1] + 1]
            w = weight[box]
            if w.max() < .00012:
                continue
            tile = dem.tile(stem)
            u = (lon[0, ii] - lo) * tile.shape[1]
            v = (la + 1 - lat[jj, 0]) * tile.shape[0]
            h = ndi.map_coordinates(tile, np.meshgrid(v, u, indexing='ij'), order=1, mode='nearest')
            valid = smooth(2, 12, np.minimum(u, tile.shape[1] - u)) * smooth(2, 12, np.minimum(v, tile.shape[0] - v))[:, None]
            w = w * valid * smooth(2., 22., h)
            # Multi-band residual: preserve both broad mountain spurs and fine couloirs.
            detail = (h - ndi.gaussian_filter(h, 2.6)) + .45 * (ndi.gaussian_filter(h, 2.6) - ndi.gaussian_filter(h, 7.5))
            residual[box] += w * up * np.clip(detail, -72., 78.)
            total[box] += w
        print(name, flush=True)
    return residual / total


@njit(parallel=True)
def shelter(h):
    # Elevation of the horizon in eight azimuths, retained as the
    # cosine-weighted diffuse occlusion of each point on the ridge.
    m, n = h.shape
    out = np.zeros_like(h)
    for j in prange(m):
        for i in range(n):
            if h[j, i] < 0:
                continue
            occ = 0.
            for a, b in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, -1), (-1, 1)):
                peak = 0.
                for k in (1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233):
                    x, z = i + a * k, j + b * k
                    if x < 0 or x >= n or z < 0 or z >= m:
                        break
                    peak = max(peak, (h[z, x] - h[j, i]) / (k * STEP))
                occ += peak * peak / (peak * peak + a * a + b * b)
            out[j, i] = occ / 8.
    return out


@njit
def runoff(h, order):
    # Steepest descent on eight neighbours. Keep locally closed sinkholes,
    # characteristic of karst. No flow crosses a saddle into another basin.
    m, n = h.shape
    flow = np.ones_like(h)
    for k in order:
        j, i = k // n, k % n
        if h[j, i] <= 0 or i == 0 or j == 0 or i == n - 1 or j == m - 1:
            continue
        best = 0.
        x, z = i, j
        for a, b in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, -1), (-1, 1)):
            fall = (h[j, i] - h[j + b, i + a]) * (.707107 if a * b else 1.)
            if fall > best:
                best = fall
                x, z = i + a, j + b
        if best > 0:
            flow[z, x] += flow[j, i]
    return flow


def bake(folder):
    info = json.loads((folder / 'land.json').read_bytes())['far']
    assert (info['step'], info['w'], info['h'], info['x0'], info['z0']) == (64., 1024, 1024, -HALF, -HALF)
    base = np.memmap(folder / 'land.bin', offset=info['heights'][0], dtype='<f4', mode='r', shape=(1024, 1024))
    coord = np.arange(N, dtype=np.float32)
    # Preserve every boundary post, including the final patch on the east
    # and south. Existing 64 m posts coincide with every fourth sample.
    grid = np.meshgrid(coord * .25, coord * .25, indexing='ij')
    h = ndi.map_coordinates(base, grid, order=3, mode='nearest')
    x = coord[None, :] * STEP - HALF
    z = x.T
    inset = np.maximum(np.abs(x) - 10240., np.abs(z) - 8192.)
    rim_ramp = smooth(24., 340., inset)
    weight = rim_ramp * smooth(3., 95., h)
    slope = np.hypot(*np.gradient(ndi.gaussian_filter(h, 2.4), STEP))
    weight *= .32 + .68 * smooth(.04, .48, slope)
    h += sample_mountains(x, z) * weight

    # Carve authentic Dinaric karst ribs, gullies, tilted limestone beds and
    # ragged ridge crests on outer slopes so they match the inner survey's language.
    slope2 = np.hypot(*np.gradient(ndi.gaussian_filter(h, 2.0), STEP))
    karst_w = (smooth(48., 380., inset) * smooth(.22, .62, slope2) * smooth(8., 55., h)).astype(np.float32)
    carved = stijene.carve(h.astype(np.float32), karst_w * .68, fbm, -float(HALF), -float(HALF), step=float(STEP))
    h = np.where(inset > 32., np.maximum(carved, np.minimum(h, 1.5)), h).astype(np.float32)

    drained = runoff(h, np.argsort(h.ravel())[::-1])
    channels = ndi.gaussian_filter(np.minimum(1., np.log(drained) / 5.5), .72)
    h -= rim_ramp * smooth(4., 80., h) * channels * 14.5

    # The surveyed grid has 64-m triangles at the last level of detail.
    # Keep the contact line exactly linear to avoid light leaks at its rim.
    rim = inset <= 0.
    h[rim] = ndi.map_coordinates(base, grid, order=1, mode='nearest')[rim]
    assert np.allclose(h[:4096:4, :4096:4][rim[:4096:4, :4096:4]], base[rim[:4096:4, :4096:4]], atol=.001)
    shadow = shelter(h)
    assert np.isfinite(h).all() and h.max() < 3800 and h.min() > -256
    # 1/16 m height, 8 bits of occlusion, 8 bits of drainage.
    data = np.rint((h + 256.) * 16.).astype('<u4')
    data |= np.rint(255 * np.clip(shadow * 1.8, 0, 1)).astype('<u4') << 16
    data |= np.rint(255 * channels).astype('<u4') << 24
    print('Skyline', data.shape, 'elevation', h.min(), h.max(), 'mean shelter', shadow.mean(), flush=True)
    meta = dict(w=N, h=N, step=STEP, x0=-HALF, z0=-HALF, packed=[0, data.nbytes], version=1)
    tmp = folder / 'skyline.tmp'
    data.tofile(tmp)
    tmp.replace(folder / 'skyline.bin')
    (folder / 'skyline.json').write_text(json.dumps(meta), encoding='utf8')


if __name__ == '__main__':
    bake(Path(sys.argv[1]))
