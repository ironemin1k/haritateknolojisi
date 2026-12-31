// A tower of white Dalmatian stone on the end of the mole, rising out of a low eight-sided keeper's house,
// with a stone gallery on brackets and a white lantern under a green copper dome.
import { MAT } from './mesher.js';
import { LIGHTHOUSE } from './land.js';

const LIME = MAT.limestone;
const WALL = [0.63, 0.6, 0.52];
const TRIM = [0.66, 0.63, 0.55];
const WHITE = [0.76, 0.75, 0.7];
const GREEN = [0.14, 0.3, 0.24];
const SHUT = [0.03, 0.11, 0.07];
const IRON = [0.03, 0.03, 0.032];
const STONE = [0.52, 0.49, 0.41];

export function buildLighthouse(m, rand) {
  const { x, z } = LIGHTHOUSE;
  const y = 2.6;

  // plinth, set deep enough to meet the rock all round
  m.lathe(x, z, [[5.6, y - 4], [5.5, y + 1.1]], 8, STONE, LIME);
  for (let k = 0; k < 8; k++) {
    const p = (i) => [x + Math.sin((i / 8) * 6.2832) * 5.52, y + 1.1, z + Math.cos((i / 8) * 6.2832) * 5.52];
    m.face([[x, y + 1.1, z], p(k), p(k + 1)], STONE, MAT.dressed);
  }

  // the keeper's rooms round the foot of the tower: eight low walls, a cornice and a tiled skirt
  const floor = y + 1.1, eave = floor + 3.3, R = 5.05, side = 2 * R * Math.sin(Math.PI / 8), flat = R * Math.cos(Math.PI / 8);
  m.setWear(0.25, eave);
  for (let k = 0; k < 8; k++) {
    m.push([x, 0, z], ((k + 0.5) / 8) * 6.2832);
    m.push([0, 0, flat]);
    m.facade(side / 2, k % 2).face([[-side / 2, floor - 0.3, 0], [side / 2, floor - 0.3, 0], [side / 2, eave, 0], [-side / 2, eave, 0]], WALL, LIME).facade(0);
    m.slab(0, eave - 0.24, 0.08, side + 0.1, 0.24, 0.2, TRIM, MAT.dressed, true);
    m.slab(0, floor, 0.05, side, 0.5, 0.1, TRIM, MAT.dressed);
    if (k === 0 || k === 7 || k === 4) {
      // a door towards the mole
      m.slab(0, floor, 0.07, 1.5, 2.55, 0.14, TRIM, MAT.dressed);
      m.plate(0, floor, 0.15, 1.05, 2.25, SHUT, MAT.wood);
    } else {
      m.slab(0, floor + 0.95, 0.05, 1.2, 1.6, 0.1, TRIM, MAT.dressed, true);
      m.plate(0, floor + 1.08, 0.11, 0.86, 1.3, [0.03, 0.04, 0.05], MAT.glass).lastUVs([[-1, -100], [1, -100], [1, -99], [-1, -99]]);
      for (const s of [-1, 1]) m.slab(s * 0.68, floor + 1.06, 0.12, 0.44, 1.34, 0.05, SHUT, MAT.shutter);
    }
    m.pop();
    m.pop();
  }
  m.lathe(x, z, [[R + 0.35, eave - 0.05], [3.5, eave + 1.25]], 8, [0.42, 0.21, 0.12], MAT.tile);

  // the tower: coursed white stone, tapering, with a string course at each floor
  const h = 21;
  m.masonry(2);
  const rAt = (f) => 3.7 - 1.25 * f - 0.22 * Math.sin(f * Math.PI);
  m.setWear(0.22, floor + h);
  const profile = Array.from({ length: 13 }, (_, i) => [rAt(i / 12), floor + (i / 12) * h]);
  m.lathe(x, z, profile, 32, WALL, LIME);
  m.masonry();
  for (const f of [0.38, 0.68]) m.lathe(x, z, [[rAt(f), floor + f * h - 0.12], [rAt(f) + 0.14, floor + f * h], [rAt(f) + 0.14, floor + f * h + 0.18], [rAt(f), floor + f * h + 0.24]], 32, TRIM, MAT.dressed);
  const top = floor + h;
  // windows climbing with the stair
  for (let i = 0; i < 6; i++) {
    const f = 0.3 + i * 0.12, a = 0.35 + i * 1.25, r = rAt(f) - 0.02;
    m.push([x + Math.sin(a) * r, floor + f * h, z + Math.cos(a) * r], a);
    m.slab(0, -0.18, 0.05, 0.92, 1.5, 0.16, TRIM, MAT.dressed, true);
    m.plate(0, 0, 0.14, 0.52, 1.12, [0.03, 0.04, 0.05], MAT.glass).lastUVs([[-1, -100], [1, -100], [1, -99], [-1, -99]]);
    m.pop();
  }

  // gallery on stone brackets, with an iron rail
  m.lathe(x, z, [[2.45, top - 1.5], [2.62, top - 1.42], [2.62, top - 1.24], [2.45, top - 1.15]], 32, TRIM, MAT.dressed);
  for (let i = 0; i < 16; i++) {
    m.push([x, top, z], (i / 16) * 6.2832);
    m.box(0, -0.62, 2.95, 0.3, 0.62, 1.1, TRIM, MAT.dressed, { bottom: true, top: false });
    m.box(0, -1.02, 2.68, 0.3, 0.42, 0.56, TRIM, MAT.dressed, { bottom: true, top: false });
    m.pop();
  }
  m.lathe(x, z, [[2.4, top - 0.02], [3.72, top], [3.75, top + 0.06], [3.75, top + 0.28], [3.68, top + 0.35], [0.01, top + 0.36]], 32, TRIM, MAT.dressed);
  const posts = 28;
  for (let i = 0; i < posts; i++) {
    const a = (i / posts) * Math.PI * 2, b = ((i + 1) / posts) * Math.PI * 2;
    const p = (t, dy) => [x + Math.sin(t) * 3.55, top + 0.35 + dy, z + Math.cos(t) * 3.55];
    m.rod(p(a, 0), p(a, 1.15), 0.09, IRON, MAT.metal);
    m.rod(p(a, 1.15), p(b, 1.15), 0.12, IRON, MAT.metal);
    m.rod(p(a, 0.6), p(b, 0.6), 0.06, IRON, MAT.metal);
  }
  // lantern room
  m.lathe(x, z, [[2.35, top + 0.35], [2.35, top + 1.15]], 24, WHITE, MAT.paint);
  m.lathe(x, z, [[2.15, top + 1.15], [2.15, top + 3.7]], 24, [0.05, 0.08, 0.09], MAT.glass);
  m.lathe(x, z, [[0.6, top + 1.5], [0.85, top + 2.1], [0.85, top + 2.8], [0.5, top + 3.3]], 12, [0.6, 0.45, 0.2], MAT.lamp);
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    m.rod([x + Math.sin(a) * 2.19, top + 1.1, z + Math.cos(a) * 2.19], [x + Math.sin(a) * 2.19, top + 3.75, z + Math.cos(a) * 2.19], 0.13, WHITE, MAT.paint);
  }
  m.lathe(x, z, [[2.2, top + 2.4], [2.22, top + 2.5]], 24, WHITE, MAT.paint);
  m.lathe(x, z, [[2.7, top + 3.7], [2.55, top + 4.0], [2.1, top + 4.75], [1.3, top + 5.35], [0.4, top + 5.65], [0.28, top + 6.2], [0.01, top + 6.4]], 28, GREEN, MAT.paint);
  m.rod([x, top + 6.3, z], [x, top + 8.2, z], 0.1, IRON, MAT.metal);
}
