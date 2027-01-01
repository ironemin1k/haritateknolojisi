"""Audit the composed stands of sastav.py against the packed survey they stand on.
   py -3.12 tools/karta/check_sastav.py bin/data/wild"""
import sys
import numpy as np
from sastav import KINDS, MOST, PLANT, H, W, World
from survey_detail import terrain


def audit(folder):
    w = World(folder); d = w.s.meta('sastav'); t = d['textures']['sastav']; total = sum(len(a) for a in w.old.values())
    assert d['version'] == 1 and (t['format'], t['w'], t['h'], t['layers'], t['mips']) == ('bc5-rg-unorm', W, H, 1, 13)
    for stand in KINDS:
        assert d[stand][1] % PLANT.itemsize == 0
        a = w.s.view('sastav', d[stand], PLANT); p = a['p'][:, [0, 2]].astype(float); kind = a['w'] & 63; size = a['w'] >> 14 & 255; total += len(a)
        assert len(a) and np.isfinite(a['p']).all() and size.max() < 255 and kind.max() < 60
        rock = np.array([m['image'] < 0 for m in w.models])[kind]; assert rock.all() if stand == 'rocks' else not rock.any()
        r = w.radius[kind] * (.3 + 1.7 * size / 255.); big = (w.radius[kind] >= 3.2); assert stand == 'rocks' or (big.all() if stand == 'trees' else not big.any())
        # Nothing on the carriageway, and nothing a car cannot drive over close to it.
        gap, i = w.road.query(p, workers=-1); gap = gap - w.s.mark[i, 5]; heavy = r > .8
        assert gap.min() > 1. and (stand == 'shrubs' or gap[heavy].min() > 4.), (stand, gap.min(), gap[heavy].min())
        # Feet stay on the drawn ground, or as far above it as relief.wgsl raises a craggy slope.
        up = a['p'][:, 1] - terrain(w.s, p); assert up.min() > -4.5 and np.percentile(up, 99.5) < 1.1, (stand, up.min(), up.max())
        dry = terrain(w.s, p); assert dry.min() > .3, (stand, 'in the sea', int((dry <= .3).sum()), dry.min())
        print(stand, len(a), 'nearest to a road', round(float(gap.min()), 2), 'm, big ones', round(float(gap[heavy].min()), 2), 'm, seat 1/50/99 %', np.percentile(up, [1, 50, 99]).round(2))
    assert total <= MOST, total; print('plants in all', total, 'of', MOST)


if __name__ == '__main__': audit(sys.argv[1])
