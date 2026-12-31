// What is left of the town wall at the quiet west end of the harbour: a stretch of curtain with a gate in it, one squat
// round tower on the corner by the water, and the little loggia built against the wall.
import { MAT } from './mesher.js';
import { QUAY, groundHeight } from './land.js';
import { offRoad } from '../road/path.js';
import { walling } from './house.js';
import { arcade } from './zvonik.js';
import { BLOOMS, GREEN, leaves, standing, tone } from './clutter.js';
import { flag } from './insegne.js';
import { rng } from '../core/math.js';

const LIME = MAT.limestone, CUT = MAT.dressed;
const WALL = [0.55, 0.52, 0.44], TRIM = [0.61, 0.58, 0.49], DARK = [0.03, 0.028, 0.025];
const G = QUAY + 0.06, X = -150.3, THICK = 1.4;
export const KULA = { x: -153.2, z: 27.2, r: 4.7 };
/** West of this the quay belongs to the wall. */
export const WALLED = -146.4;

/**
 * Podzide: stone facings where the terraces of the town break off beside the road and the square, so that no bare bank
 * shows between the houses. Nothing here comes nearer to the road than the back of its pavement.
 */
export function podzide(blocks, detail) {
  const rand = rng(8804), PAVED = 1.45, tint = () => tone([0.49, 0.46, 0.385], 0.86 + rand() * 0.24);
  const facing = ([ax, az], [bx, bz], low, top, thick = 0.5, foot = 0) => {
    const len = Math.hypot(bx - ax, bz - az), x = (ax + bx) / 2, z = (az + bz) / 2, m = blocks.at(x, z), start = m.count;
    m.push([x, 0, z], -Math.atan2(bz - az, bx - ax));
    m.setWear(0.6, top);
    m.box(0, low, 0, len + 0.16, top - low, thick, tint(), MAT.stone);
    m.box(0, top, 0, len + 0.2, 0.1, thick + 0.12, TRIM, CUT, { bottom: true });
    // a battered foot, up to this height, where the bank leans on the wall
    const l = len / 2 + 0.1, f = thick / 2, e = 0.6;
    if (foot) m.face([[-l, low, f + e], [l, low, f + e], [l, foot, f + 0.01], [-l, foot, f + 0.01]], tint(), MAT.stone);
    m.solid(start, 'wall', 0, (low + top) / 2, foot ? 0.08 : 0, len + 0.16, top - low, thick + (foot ? 0.16 : 0));
    m.pop();
    return m;
  };
  // the west side of the square, where the third street ends above it
  const edge = -8.3, upper = groundHeight(-11, -19) + 0.1;
  facing([edge, -21.7], [edge, -15.9], 10.8, upper + 0.95);
  facing([-13.5, -15.9], [edge, -15.9], 10.8, upper + 0.95)
    .face([[-13.5, upper, -15.9], [edge, upper, -15.9], [edge, upper, -21.7], [-13.5, upper, -21.7]], tone([0.385, 0.36, 0.3], 0.95), MAT.cobble);
  // and the high wall that closes the gap behind the fountain
  let z = -24;
  while (z > -33 && groundHeight(-5, z) < 14) z -= 0.05;
  const crown = groundHeight(-5, z - 1.5) + 1, wide = [-9, -1.6], mid = (wide[0] + wide[1]) / 2;
  const m = facing([wide[0], z + 0.42], [wide[1], z + 0.42], 10.8, crown, 0.7);
  m.push([mid, 0, z + 0.77]);
  for (const h of [16.4, 21]) m.slab(0, h, 0.04, wide[1] - wide[0], 0.2, 0.14, TRIM, CUT, true);
  arcade(m, { z: 0.2, w: 3.4, y0: 11.8, spring: 14, top: 15.75, n: 1, d: 0.2, pier: 0.42 });
  m.pop();
  if (detail > 0.5) {
    leaves(m, rand, mid + 2, crown - 1.6, z + 1, 1.2, 1.7, 0.3, 60, 0.45, BLOOMS[0]);
    leaves(m, rand, mid - 2.2, crown - 3.4, z + 1, 1, 2.6, 0.3, 60, 0.45, GREEN);
  }

  // the bank by the last bend above the riva, from the corner of the house round to the street wall
  const line = [[-72.3, -15.2], [-73.4, -14.8], [-74.5, -14.2], [-75.6, -13.6], [-76.7, -13], [-77.7, -12.4], [-78.7, -11.8], [-79.8, -11.2], [-81, -10.8], [-82.6, -10.5], [-85.4, -10.5]].map(([x, z], i) => {
    if (!i) return [x, z];
    while (offRoad(x, z) < PAVED + 0.25) { z -= 0.05; x -= 0.02; }
    while (offRoad(x, z) > PAVED + 0.3 && x > -83) { z += 0.05; x += 0.02; }
    return [x, z];
  });
  const level = 12.38;
  for (let i = 0; i < line.length - 1; i++) {
    const a = line[i], b = line[i + 1], q = facing(b, a, 6, level + 0.92, 0.5, 10.3);
    const inner = ([x, z]) => [x, level, Math.min(z - 0.1, x > -77.9 ? -15.45 : -14.6)];
    q.face([[b[0], level, b[1]], [a[0], level, a[1]], inner(a), inner(b)], tone([0.385, 0.36, 0.3], 0.95), MAT.cobble);
    if (detail > 0.5 && i % 3 === 1) leaves(q, rand, (a[0] + b[0]) / 2, level + 0.5, (a[1] + b[1]) / 2 + 0.3, 1.1, 0.9, 0.4, 44, 0.42, i === 4 ? BLOOMS[0] : GREEN);
  }

  // what has seeded itself at the foot of the walls, where the earth shows
  if (detail > 0.5) for (const [x, z, h, wide, tall, tint] of [[-74.4, -13.25, 0.55, 1, 0.75, GREEN], [-75.6, -12.75, 0.5, 1, 0.8, BLOOMS[0]], [-76.6, -12.2, 0.4, 0.8, 0.6, GREEN], [-79.2, -10.45, 0.45, 0.9, 0.75, GREEN], [-12.6, -15.2, 0.6, 0.9, 0.95, GREEN], [-11.2, -15.25, 0.5, 0.9, 0.8, BLOOMS[0]]]) {
    leaves(blocks.at(x, z), rand, x, groundHeight(x, z + 0.4) + h, z, wide, tall, 0.38, 74, 0.34, tint);
  }

  // a raised bed along the house front at the top of the square
  const [hx, hz, r, w, d] = onTheBank();
  if (hx === undefined) return;
  const at = (a, o) => [hx + a * w * Math.cos(r) + (d + o) * Math.sin(r), hz - a * w * Math.sin(r) + (d + o) * Math.cos(r)];
  const out = (a) => { let o = 1.5; while (o > 0.16 && offRoad(...at(a, o)) < PAVED + 0.15) o -= 0.03; return o; };
  const rim = 15.12, stops = [-0.34, 0.12, 0.56, 1.02];
  for (let i = 0; i < 3; i++) {
    const a = stops[i], b = stops[i + 1], p = at(a, out(a)), q = at(b, out(b)), n = facing(p, q, 11.6, rim, 0.3);
    n.face([[p[0], rim - 0.1, p[1]], [q[0], rim - 0.1, q[1]], [at(b, 0)[0], rim - 0.1, at(b, 0)[1]], [at(a, 0)[0], rim - 0.1, at(a, 0)[1]]], [0.13, 0.085, 0.05], MAT.dressed);
    const c = at((a + b) / 2, 0.24);
    if (detail > 0.5) leaves(n, rand, c[0], rim + 0.42, c[1], 1.3, 0.62, 0.24, 60, 0.32, i === 1 ? BLOOMS[0] : GREEN);
  }
  facing(at(stops[0], 0), at(stops[0], out(stops[0])), 11.6, rim, 0.3);
  // the foot of it is a stone slope laid on the bank down to the paving
  const m2 = blocks.at(hx, hz), cut = [-0.02, 0.16, 0.34, 0.52, 0.7, 0.88, 1.06], shade = tint();
  const foot = (a, t) => {
    const swell = Math.sin(Math.PI * Math.min(1, Math.max(0, (a + 0.02) / 0.5)) / 2), [x, z] = at(a, out(a) + 0.12 + t * 0.95 * swell), g = groundHeight(x, z) + 0.05;
    return [x, g + (Math.max(g, rim - 0.12) - g) * (1 - t ** 1.9), z];
  };
  for (let i = 0; i < cut.length - 1; i++) for (const [s, t] of [[0, 0.4], [0.4, 0.75], [0.75, 1]]) m2.face([foot(cut[i], t), foot(cut[i + 1], t), foot(cut[i + 1], s), foot(cut[i], s)], shade, MAT.stone);
}
/** The house whose front the bank runs up against, by where it stands, and the level of its floor. */
export const BANK = 14.56;
const onTheBank = () => standing.find(([x, z]) => Math.hypot(x - 37.7, z + 27.1) < 1.2) ?? [];

export function bedem(blocks, detail) {
  const rand = rng(5521), m = blocks.at(X, 15);

  /** A length of curtain from a to b (x, z), its walk paved and its merlons on the side away from the town. */
  const curtain = ([ax, az], [bx, bz], top) => {
    const len = Math.hypot(bx - ax, bz - az), low = G - 2.6, start = m.count;
    m.push([(ax + bx) / 2, 0, (az + bz) / 2], -Math.atan2(bz - az, bx - ax));
    m.setWear(0.55, top).masonry(8, 9);
    walling(m, 0, low, 0, len, top - low, THICK, tone(WALL, 0.92 + rand() * 0.14), LIME, len / 2, THICK / 2, 0, 0);
    m.masonry();
    m.box(0, top, 0, len, 0.12, THICK + 0.24, tone(TRIM, 0.95), CUT, { bottom: true });
    const n = Math.max(1, Math.round(len / 1.75)), pace = len / n;
    for (let i = 0; i < n; i++) {
      const x = -len / 2 + (i + 0.5) * pace, h = 0.86 + rand() * 0.1;
      m.box(x, top + 0.12, -THICK / 2 + 0.21, 1.02, h, 0.46, tone(WALL, 0.9 + rand() * 0.25), LIME);
      m.box(x, top + 0.12 + h, -THICK / 2 + 0.21, 1.1, 0.1, 0.54, TRIM, CUT, { bottom: true });
    }
    m.solid(start, 'tower', 0, (low + top) / 2, 0, len, top - low, THICK);
    m.pop();
  };
  // drawn from north to south, so that the face they turn to the harbour is the long side at +z
  const gz = 19, gw = 5.6;
  curtain([X, 6.6], [X, -1.2], G + 7.8);
  curtain([X, gz - gw / 2], [X, 6.6], G + 6);
  curtain([X, 24.4], [X, gz + gw / 2], G + 6);
  curtain([-166.5, 24.2], [-157, 26.4], G + 5.6);

  // ---------- the gate
  const d = 2.4, spring = G + 2.75, top = G + 7.5, half = gw / 2;
  m.push([X, 0, gz], Math.PI / 2);
  let start = m.count;
  m.setWear(0.4, top).masonry(3, 11);
  m.facade(half);
  arcade(m, { z: d / 2, w: gw, y0: G - 0.3, spring, top, n: 1, d, pier: 1.15, open: true, colour: WALL, mat: LIME });
  m.facade(0);
  for (const s of [-1, 1]) {
    const c = [[s * half, spring, d / 2], [s * half, spring, -d / 2], [s * half, top, -d / 2], [s * half, top, d / 2]];
    m.face(s > 0 ? c : c.reverse(), WALL, LIME);
  }
  m.masonry();
  m.box(0, top, 0, gw + 0.36, 0.24, d + 0.36, TRIM, CUT, { bottom: true });
  for (const z of [-d / 2 + 0.16, d / 2 - 0.16]) for (let i = 0; i < 4; i++) {
    const x = (i - 1.5) * 1.52;
    m.box(x, top + 0.24, z, 0.92, 0.9, 0.44, tone(WALL, 0.95 + rand() * 0.2), LIME);
    m.box(x, top + 1.14, z, 1, 0.1, 0.52, TRIM, CUT, { bottom: true });
  }
  // a hood over the arch, and the arms of the town in a frame
  m.slab(0, G + 4.82, d / 2 + 0.1, 4.3, 0.2, 0.3, TRIM, CUT, true);
  m.slab(0, G + 5.22, d / 2 + 0.04, 1.5, 1.86, 0.14, TRIM, CUT, true);
  m.plate(0, G + 5.36, d / 2 + 0.115, 1.2, 1.58, tone(WALL, 0.72), CUT);
  const y = G + 5.5, shield = [[0, 0], [0.34, 0.3], [0.44, 0.72], [0.44, 1.3], [-0.44, 1.3], [-0.44, 0.72], [-0.34, 0.3]];
  m.face(shield.map(([a, b]) => [a, y + b, d / 2 + 0.16]), tone(TRIM, 1.12), CUT);
  for (const s of [-1, 1]) m.slab(s * 1.98, spring - 0.16, d / 2 + 0.03, 0.72, 0.18, 0.14, TRIM, CUT, true);
  // the leaves of the gate stand folded back in the passage
  for (const s of [-1, 1]) {
    m.box(s * 1.58, G, -0.35, 0.1, 2.9, 1.4, [0.12, 0.07, 0.035], MAT.wood);
    for (const h of [0.5, 2.3]) m.box(s * 1.52, G + h, -0.35, 0.05, 0.09, 1.36, [0.05, 0.048, 0.045], MAT.metal);
  }
  for (const s of [-1, 1]) {
    m.box(s * 2.23, G - 0.4, 0, 1.27, 0.95, d + 0.14, TRIM, CUT);
    m.solid(start, 'tower', s * 2.23, G + 1.7, 0, 1.27, 4.2, d + 0.14);
    start = m.count;
  }
  m.pop();

  // ---------- the round tower: a battered foot, a string course, and a parapet carried out on corbels
  const { x: cx, z: cz, r } = KULA;
  start = m.count;
  m.setWear(0.5, G + 11).masonry(6, 9);
  m.lathe(cx, cz, [[r + 0.72, G - 5], [r + 0.62, G - 0.2], [r + 0.08, G + 3.7]], 36, WALL, LIME);
  m.lathe(cx, cz, [[r + 0.06, G + 3.62], [r + 0.24, G + 3.72], [r + 0.24, G + 3.9], [r, G + 4.02]], 36, TRIM, CUT);
  const box = (turn, h0, h1) => {
    // two squares laid across one another keep close to the round
    m.push([cx, 0, cz], turn);
    m.solid(start, 'tower', 0, (h0 + h1) / 2, 0, r * 1.86, h1 - h0, r * 1.86);
    m.pop();
    start = m.count;
  };
  box(0, G - 1, G + 10.6);
  m.masonry(6, 9);
  m.lathe(cx, cz, [[r, G + 4], [r - 0.06, G + 9.4]], 36, tone(WALL, 1.03), LIME);
  m.masonry();
  const P = r + 0.46;
  m.lathe(cx, cz, [[r - 0.1, G + 9.3], [P, G + 9.36], [P, G + 10.7], [P - 0.52, G + 10.7], [P - 0.52, G + 9.5]], 36, tone(WALL, 1.05), LIME);
  m.face(Array.from({ length: 24 }, (_, i) => [cx + Math.cos((i / 24) * -6.2832) * (P - 0.5), G + 9.55, cz + Math.sin((i / 24) * -6.2832) * (P - 0.5)]), tone(TRIM, 0.8), MAT.cobble);
  for (let i = 0; i < 28; i++) {
    m.push([cx, 0, cz], (i / 28) * 6.2832);
    m.box(0, G + 8.72, r + 0.17, 0.3, 0.64, 0.56, TRIM, CUT, { bottom: true, top: false });
    m.box(0, G + 8.36, r + 0.05, 0.3, 0.37, 0.32, TRIM, CUT, { bottom: true, top: false });
    m.pop();
  }
  for (let i = 0; i < 14; i++) {
    m.push([cx, 0, cz], ((i + 0.5) / 14) * 6.2832);
    m.box(0, G + 10.7, P - 0.27, 1.24, 0.9, 0.5, tone(WALL, 0.95 + rand() * 0.2), LIME);
    m.box(0, G + 11.6, P - 0.27, 1.32, 0.1, 0.58, TRIM, CUT, { bottom: true });
    m.pop();
  }
  for (const [a, h] of [[0.2, 5.6], [1.35, 6.3], [2.5, 5.6], [-0.95, 6.3], [0.75, 1.7], [2, 1.7]]) {
    m.push([cx, 0, cz], a);
    const o = h > 4 ? r - 0.02 : r + 0.34;
    m.slab(0, G + h - 0.2, o, 0.74, 1.5, 0.2, TRIM, CUT, true);
    m.plate(0, G + h, o + 0.115, 0.22, 1.1, DARK, CUT);
    m.pop();
  }
  m.rod([cx, G + 9.5, cz], [cx, G + 16.4, cz], 0.09, [0.62, 0.6, 0.55], MAT.paint);
  flag(m, cx + 0.05, G + 15, cz, 2.5, MAT.direction);
  box(Math.PI / 4, G - 1, G + 10.6);

  // ---------- the loggia between the wall and the first house
  const w = 5.6, deep = 5.2, eave = G + 3.95;
  start = m.count;
  m.push([-146.75, 0, 15.2]);
  m.setWear(0.35, eave);
  m.box(0, G - 0.6, -deep / 2 + 0.2, w, 0.74, deep + 0.4, tone(TRIM, 0.9), CUT);
  m.box(0, G, -deep, w, 5.3, 0.4, tone(WALL, 0.95), LIME);
  for (const s of [-1, 1]) m.box(s * (w / 2 - 0.14), G, -deep / 2, 0.28, 3.95, deep, tone(WALL, 0.97), LIME);
  const lo = [eave - 0.05, 0.42], hi = [G + 5.45, -deep - 0.1], tiles = [0.42, 0.22, 0.13], e = w / 2 + 0.12;
  m.face([[-e, ...lo], [e, ...lo], [e, ...hi], [-e, ...hi]], tiles, MAT.tile);
  m.face([[e, lo[0] - 0.07, lo[1]], [-e, lo[0] - 0.07, lo[1]], [-e, hi[0] - 0.07, hi[1]], [e, hi[0] - 0.07, hi[1]]], [0.14, 0.09, 0.05], MAT.wood);
  for (const s of [-1, 1]) {
    const c = [[s * (w / 2), eave - 0.1, 0], [s * (w / 2), eave - 0.1, -deep], [s * (w / 2), hi[0] - 0.05, -deep]];
    m.face(s > 0 ? c : c.reverse(), WALL, LIME);
  }
  for (let x = -e + 0.12; x < e; x += 1 / 4.2) {
    const q = 0.11, k = lo[0] - 0.02, z = lo[1] + 0.015;
    m.face([[x - q, k - 0.03, z], [x + q, k - 0.03, z], [x + q * 0.62, k + 0.058, z], [x, k + 0.085, z], [x - q * 0.62, k + 0.058, z]], tone(tiles, 0.95 + rand() * 0.6), CUT);
  }
  m.solid(start, 'tower', 0, G + 2, -deep, w, 4, 0.4);
  start = m.count;
  arcade(m, { z: 0, w, y0: G + 0.14, spring: G + 2.45, top: eave, n: 3, d: 0.38, pier: 0.5, gap: 0.34, open: true, colour: WALL, mat: LIME });
  m.solid(start, 'tower', -w / 2 + 0.25, G + 1.9, -0.19, 0.5, 3.8, 0.38);
  // the footing of each support carries its solid
  const bay = (w - 1 - 0.68) / 3;
  for (const [x, z, a, b] of [[w / 2 - 0.25, -0.19, 0.5, 0.38], [-bay / 2 - 0.17, -0.19, 0.36, 0.38], [bay / 2 + 0.17, -0.19, 0.36, 0.38]]) {
    start = m.count;
    m.box(x, G + 0.14, z, a + 0.1, 0.16, b + 0.1, TRIM, CUT);
    m.solid(start, 'tower', x, G + 1.9, z, a, 3.8, b);
  }
  start = m.count;
  m.box(0, G + 0.14, -deep + 0.45, w - 0.7, 0.44, 0.5, tone(TRIM, 1.05), CUT);
  m.solid(start, 'wall', 0, G + 0.36, -deep + 0.45, w - 0.7, 0.44, 0.5);
  m.pop();

  if (detail > 0.5) {
    // capers and ivy in the joints, a bougainvillea by the loggia
    for (const [x, h, z, a, b] of [[X + 0.85, 5.6, 10.6, 0.3, 1.6], [X + 0.85, 5.9, 3.6, 0.3, 1.9], [cx + 3.6, 4.1, cz - 3.5, 0.9, 0.8]]) leaves(m, rand, x, G + h, z, a, 0.9, b, 36, 0.4, GREEN);
    leaves(m, rand, -144.3, G + 4.3, 15.6, 0.9, 0.7, 0.3, 40, 0.36, BLOOMS[0]);
  }
  m.masonry();
  m.setWear(0.3, 8);
}
