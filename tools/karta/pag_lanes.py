"""Align Pag's painted lanes and BridgeContact offsets with the widened deck.

Run on a finished pack with a fresh output directory, or from pag_approach
after the road stations have been resampled. Positions and indices stay fixed.
"""
from pathlib import Path
import shutil
import sys

import numpy as np

from kit import ASPHALT
from survey_detail import Masonry, Survey


def align(s, mesh):
    road = s.lines['pag']
    axis = np.arange(len(road)) * s.net['step']
    halves = road[:, 5].astype('<f4')
    owner = 128 + list(s.ways).index('pag')
    changed = []
    for j in s.sites['pagStructure']['deck']:
        v, _ = mesh.part(j)
        road_mask = v['c'][:, 3] == ASPHALT
        # These are interior deck tiles. Every row runs from left to right
        # with a centre vertex and two half-lane vertices, as in deck_detail.
        if (not road_mask.any() or road_mask.sum() % 5 or
                not np.all(v['c'][road_mask, 2] == owner)):
            raise ValueError(f'Unexpected D106 deck layout in chunk {j}')
        frame = np.asarray(mesh.f[j], dtype='<f4').astype(float)
        uv = frame[4:6] + v['uv'].astype(float) * (frame[6] / 32767.)
        rows = uv[road_mask].reshape(-1, 5, 2)
        station = rows[:, 2, 1] + frame[7] - 1.
        if (np.ptp(rows[:, :, 1], axis=1).max() > .004 or
                not np.all(np.diff(rows[:, :, 0], axis=1) > 0) or
                not np.all(np.diff(station) > 0) or
                station.min() < 0 or station.max() > axis[-1]):
            raise ValueError(f'Invalid D106 road coordinates in chunk {j}')
        half = np.interp(station, axis, halves)
        uv[road_mask, 0] = np.outer(half, np.linspace(-1., 1., 5)).ravel()
        # sites.wgsl reads the red channel in units of 5 cm.
        width_code = np.repeat(np.rint(half * 20), 5)
        encoded = np.rint((uv - frame[4:6]) * (32767. / frame[6]))
        if abs(encoded).max() > 32767:
            # The kerbs share this UV frame. The old -3.60 m bound has no
            # spare bits on the island side. Rebase both axes before casting.
            frame[4:6] = (uv.min(0) + uv.max(0)) * .5
            frame[6] = np.ptp(uv, axis=0).max() * .50005
            frame = frame.astype('<f4').astype(float)
            encoded = np.rint((uv - frame[4:6]) * (32767. / frame[6]))
        if not (np.all(abs(encoded) <= 32767) and np.all((width_code > 0) & (width_code <= 255))):
            raise ValueError(f'D106 lane data out of range in chunk {j}')
        if np.array_equal(v['uv'], encoded) and np.array_equal(v['c'][road_mask, 0], width_code):
            continue
        v['uv'] = encoded
        v['c'][road_mask, 0] = width_code
        mesh.f[j] = frame
        changed.append(j)
    return changed


def upgrade(src, dst):
    if dst.resolve().is_relative_to(src.resolve()):
        raise ValueError('Choose an output folder outside the source pack')
    s = Survey(src)
    if 'pagBend' not in s.sites:
        raise ValueError('Expected a finished D106 survey')
    mesh = Masonry(s)
    changed = align(s, mesh)
    # Patch only the two ranges for each affected chunk. Do not repack any
    # terrain, texture, object, collision or index data from the release.
    shutil.copytree(src, dst)
    with (dst / 'sites.bin').open('r+b') as out:
        for j in changed:
            v, _ = mesh.part(j)
            out.seek(s.sites['vertices'][0] + mesh.chunks[j]['base'] * v.itemsize)
            out.write(v.tobytes())
            out.seek(s.sites['frames'][0] + j * 32)
            out.write(np.asarray(mesh.f[j], dtype='<f4').tobytes())
    print('D106 updated deck chunks', changed)


if __name__ == '__main__':
    upgrade(Path(sys.argv[1]), Path(sys.argv[2]))
