"""Join the driving valley to the mountains: where its hills are free ground, woods and rock continue over them.
   Maestral.exe --survey WORK/survey     then     py -3.12 tools/alpi/dress.py WORK"""
import sys, json, numpy as np
from scipy import ndimage as ndi
from relief_common import *
W = sys.argv[1]; S = W + '/survey/'; Q = json.load(open(S + 'solids.json')); w, h = Q['w'], Q['h']
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
ground = np.fromfile(S + 'ground.f32', np.float32).reshape(h, w); clear = np.fromfile(S + 'clear.f32', np.float32).reshape(h, w)
use = np.fromfile(S + 'use.u8', np.uint8).reshape(h, w, 2); lot, flag = use[..., 0], use[..., 1]
X, Z = np.meshgrid(Q['x0'] + 4. * np.arange(w), Q['z0'] + 4. * np.arange(h))
built = np.zeros((h, w), bool); wood = np.zeros((h, w), bool)
for x, z, hx, hz, c, s, kind in Q['solids']:
    r = max(hx, hz) + 5; i0, i1 = int((x - r - Q['x0']) / 4), int((x + r - Q['x0']) / 4) + 2; j0, j1 = int((z - r - Q['z0']) / 4), int((z + r - Q['z0']) / 4) + 2
    if i0 < 0 or j0 < 0 or i1 > w or j1 > h: continue
    q = (slice(j0, j1), slice(i0, i1)); dx, dz = X[q] - x, Z[q] - z
    if kind in ('tree', 'garden'): wood[q] |= np.hypot(dx, dz) < 3.2; continue
    if kind in ('rock', 'gravel', 'marker'): continue
    built[q] |= (abs(c * dx - s * dz) < hx + 5) & (abs(s * dx + c * dz) < hz + 5)
away = lambda m: ndi.distance_transform_edt(~m) * 4
farm = (lot > 0) & (lot < 9) & (lot != 5)
special = farm | ((flag & 1) > 0) | ((flag & 2) > 0) | ((flag & 32) > 0)      # fields, the pine wood, the old town, the beach
free = smooth(2., 9., clear) * smooth(2., 14., away(special)) * smooth(1., 9., away(built)) * smooth(7., 16., ground)
free = ndi.gaussian_filter(free, .7)
look = free
plant = smooth(5., 12., clear) * smooth(4., 18., away(special)) * smooth(4., 12., away(built)) * np.where((Z > 456) & (X < 1090), smooth(4.5, 8., ground), smooth(12., 26., ground)) * smooth(3.5, 8., away(lot == 5)) * ~wood
H, Wd = 2048, 4096; full = lambda a, v=0.: np.full((H, Wd), v, np.float32)
i0, j0 = int((Q['x0'] - X0) / 4), int((Q['z0'] - Z0) / 4)
def lay(a, v=0.):
    f = full(a, v); f[j0:j0 + h, i0:i0 + w] = a[:H - j0]; return f
gx, gz = X0 + 4. * np.arange(Wd), Z0 + 4. * np.arange(H); GX, GZ = np.meshgrid(gx, gz); inside = (GX >= RECT[0]) & (GX <= RECT[1]) & (GZ >= RECT[2])
out = dict(look=np.where(inside, lay(look), 1).astype(np.float32), plant=np.where(inside, lay(plant), 1).astype(np.float32), ground=lay(ground), inside=inside)
np.savez(W + '/dress.npz', **out)
from PIL import Image
im = np.dstack([look, plant, smooth(0, 400, ground)]); Image.fromarray((im * 255).astype(np.uint8)).save(W + '/dress.png'); print('free share', float(look.mean()), 'plant', float(plant.mean()))
