"""Audit the composed stands of sastav.py against the packed survey they stand on.
   py -3.12 tools/karta/check_sastav.py bin/data/wild"""
import sys
import numpy as np
from scipy.spatial import cKDTree
from sastav import KINDS, MOST, PLANT, H, W, World
from survey_detail import terrain
from usjek import LEANING, UPRIGHT, Shape, turned


def cliffs(w, a):
    """Pieces of scanned cliff are larger than any rule for a stone: ask their surface, not their middle, for the distance to the road, and their lower edge whether it is in the ground."""
    kind = a['w'] & 63; yaw = (a['w'] >> 6 & 255) * 2 * np.pi / 256; size = .3 + 1.7 * (a['w'] >> 14 & 255) / 255; seen = np.zeros(len(a), bool); near = []; hangs = []
    for name in UPRIGHT + LEANING:
        s = Shape(w, name); i = np.nonzero(kind == s.kind)[0]; seen[i] = True
        for part in np.array_split(i, max(1, len(i) // 4000)):
            v = turned(s.points, yaw[part], size[part]) + a['p'][part].astype(float)[:, None]; d, n = w.road.query(v[..., [0, 2]].reshape(-1, 2), distance_upper_bound=14., workers=-1); n = np.minimum(n, len(w.s.mark) - 1); over = v[..., 1].ravel() - w.s.mark[n, 1]
            near.append(np.where(np.isfinite(d) & (over > -1.5) & (over < 7.5), d - w.s.mark[n, 5], 99.).reshape(len(part), -1).min(1)); rim = turned(s.rim, yaw[part], size[part]) + a['p'][part].astype(float)[:, None]; hangs.append((rim[..., 1] - terrain(w.s, rim[..., [0, 2]].reshape(-1, 2)).reshape(len(part), -1)).max(1))
    near, hangs = np.concatenate(near), np.concatenate(hangs); assert seen.all() and near.min() > 1.3 and np.percentile(hangs, 99) < .05, (seen.all(), near.min(), np.percentile(hangs, [50, 99, 100])); print('walls', len(a), 'nearest surface to a road', round(float(near.min()), 2), 'm, lower edge in the ground at', round(float((hangs < 0).mean() * 100), 2), '%')


def audit(folder):
    w = World(folder); d = w.s.meta('sastav'); t = d['textures']['sastav']; total = sum(len(a) for a in w.old.values())
    assert d['version'] == 1 and (t['format'], t['w'], t['h'], t['layers'], t['mips']) == ('bc5-rg-unorm', W, H, 1, 13)
    wall = w.s.view('sastav', d['rocks'], PLANT)[-d['walls']:] if d.get('walls') else None
    for stand in KINDS:
        assert d[stand][1] % PLANT.itemsize == 0
        a = w.s.view('sastav', d[stand], PLANT); p = a['p'][:, [0, 2]].astype(float); kind = a['w'] & 63; size = a['w'] >> 14 & 255; total += len(a)
        assert len(a) and np.isfinite(a['p']).all() and size.max() < 255 and kind.max() < len(w.radius)
        if stand == 'rocks' and d.get('walls'): cliffs(w, wall); a, p, kind, size = (v[:len(a) - d['walls']] for v in (a, p, kind, size))
        rock = np.array([m['image'] < 0 for m in w.models])[kind]; assert rock.all() if stand == 'rocks' else not rock.any()
        r = w.radius[kind] * (.3 + 1.7 * size / 255.); big = (w.radius[kind] >= 3.2); assert stand == 'rocks' or (big.all() if stand == 'trees' else not big.any())
        # Nothing on the carriageway, and nothing a car cannot drive over close to it.
        gap, i = w.road.query(p, workers=-1); gap = gap - w.s.mark[i, 5]; heavy = r > .8
        assert gap.min() > 1. and (stand == 'shrubs' or gap[heavy].min() > 4.), (stand, gap.min(), gap[heavy].min())
        # Feet stay on the drawn ground, or as far above it as relief.wgsl raises a craggy slope.
        up = a['p'][:, 1] - terrain(w.s, p)
        if stand != 'rocks' and d.get('walls'): loft = up > 1.1; away, n = cKDTree(wall['p'][:, [0, 2]]).query(p[loft], workers=-1); assert (away < 9.5 * 1.6).all() and up.max() < 7.5, (stand, 'in the air', away.max(), up.max()); up = up[~loft]     # those stand on a ledge
        assert up.min() > -4.5 and np.percentile(up, 99.5) < 1.1, (stand, up.min(), up.max())
        dry = terrain(w.s, p); assert dry.min() > .3, (stand, 'in the sea', int((dry <= .3).sum()), dry.min())
        print(stand, len(a), 'nearest to a road', round(float(gap.min()), 2), 'm, big ones', round(float(gap[heavy].min()), 2), 'm, seat 1/50/99 %', np.percentile(up, [1, 50, 99]).round(2))
    assert total <= MOST, total; print('plants in all', total, 'of', MOST)


if __name__ == '__main__': audit(sys.argv[1])
