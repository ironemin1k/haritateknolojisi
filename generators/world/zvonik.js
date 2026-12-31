// Church stonework shared by the town and the village: round-arched openings one, two or three to a storey,
// a rose window, a gable that rises in three curves, and the stone spire of a Dalmatian bell tower.
import { MAT } from './mesher.js';
import { walling } from './house.js';
import { tone } from './clutter.js';

const TRIM = [0.62, 0.59, 0.5];
const DARK = [0.03, 0.028, 0.025];
const IRON = [0.035, 0.032, 0.03];

function column(m, x, z, y0, y1, r) {
  m.lathe(x, z, [[r * 1.7, y0], [r * 1.6, y0 + r], [r, y0 + r * 1.5], [r * 0.92, y1 - r * 2.4], [r * 1.7, y1 - r * 0.6], [r * 1.7, y1]], 8, TRIM, MAT.dressed);
}

/**
 * n arches side by side on a wall that faces +z. The wall runs from half -w/2 to w/2 and from the sill at y0 to `top`,
 * and its face stands at z. `open` leaves the bays clear to the other side; otherwise something dark closes them.
 */
export function arcade(m, { z, w, y0, spring, top, n, d = 0.16, pier = 0.2, gap = 0.16, open = false, colour = TRIM, mat = MAT.dressed }) {
  const back = z - d, inner = w - 2 * pier, bay = (inner - (n - 1) * gap) / n, r = bay / 2, K = r > 1.2 ? 14 : 6;
  if (!open) m.plate(0, y0, back + 0.012, w - 0.04, spring + r - y0, DARK, MAT.dressed);
  const wall = (x0, y00, x1, y01, up) => {
    m.face([[x0, y00, z], [x1, y01, z], [x1, up, z], [x0, up, z]], colour, mat);
    if (open) m.face([[x1, y01, back], [x0, y00, back], [x0, up, back], [x1, up, back]], colour, mat);
  };
  for (const s of [-1, 1]) {
    const x = s * (w - pier) / 2;
    if (open) m.box(x, y0, z - d / 2, pier, spring - y0, d, colour, mat, { top: false });
    else m.slab(x, y0, z - d / 2, pier, spring - y0, d, colour, mat);
    wall(x - pier / 2, spring, x + pier / 2, spring, top);
  }
  for (let i = 0; i < n; i++) {
    const c = -inner / 2 + r + i * (bay + gap), p = (k) => [c - Math.cos((k / K) * Math.PI) * r, spring + Math.sin((k / K) * Math.PI) * r];
    for (let k = 0; k < K; k++) {
      const [ax, ay] = p(k), [bx, by] = p(k + 1);
      wall(ax, ay, bx, by, top);
      m.face([[ax, ay, z], [ax, ay, back], [bx, by, back], [bx, by, z]], tone(colour, 0.9), mat);
      // the ring of voussoirs, a finger proud
      const o = (k0, q) => [c - Math.cos((k0 / K) * Math.PI) * q, spring + Math.sin((k0 / K) * Math.PI) * q, z + 0.025];
      if (r > 0.3) m.face([o(k, r), o(k + 1, r), o(k + 1, r + 0.12), o(k, r + 0.12)], tone(TRIM, k % 2 ? 0.9 : 1.04), MAT.dressed);
    }
    if (i < n - 1) {
      const x = c + r + gap / 2;
      wall(x - gap / 2, spring, x + gap / 2, spring, top);
      column(m, x, z - d / 2, y0, spring, Math.min(gap * 0.42, 0.13));
      m.box(x, spring - 0.09, z - d / 2, gap + 0.07, 0.09, Math.max(d, 0.2), TRIM, MAT.dressed, { bottom: true });
    }
  }
}

/** A wheel of stone tracery over dark glass. */
export function rose(m, y, z, r, spokes = 12) {
  const ring = (a, r0, r1, o, c) => {
    const n = 24;
    for (let i = 0; i < n; i++) {
      const p = (k, q, e) => [Math.cos((k / n) * 6.2832) * q, y + Math.sin((k / n) * 6.2832) * q, e];
      m.face([p(i, r0, o), p(i, r1, o), p(i + 1, r1, o), p(i + 1, r0, o)], tone(c, i % 2 ? 0.95 : 1.04), MAT.dressed);
      m.face([p(i, r0, z), p(i, r0, o), p(i + 1, r0, o), p(i + 1, r0, z)], tone(c, 0.85), MAT.dressed);
      if (a) m.face([p(i, r1, o), p(i, r1, z), p(i + 1, r1, z), p(i + 1, r1, o)], c, MAT.dressed);
    }
  };
  const disc = Array.from({ length: 20 }, (_, i) => [Math.cos((i / 20) * 6.2832) * r * 1.02, y + Math.sin((i / 20) * 6.2832) * r * 1.02, z + 0.02]);
  m.face(disc, [0.03, 0.035, 0.05], MAT.dressed);
  ring(true, r, r * 1.24, z + 0.2, TRIM);
  ring(false, r * 0.86, r * 0.95, z + 0.1, TRIM);
  ring(true, r * 0.16, r * 0.27, z + 0.12, TRIM);
  for (let i = 0; i < spokes; i++) {
    const a = ((i + 0.5) / spokes) * 6.2832, at = (q) => [Math.cos(a) * q, y + Math.sin(a) * q, z + 0.08];
    m.rod(at(r * 0.24), at(r * 0.88), 0.075, TRIM, MAT.dressed);
    // little arches between the spokes
    const b = ((i + 1) / spokes) * 6.2832, c = ((i + 1.5) / spokes) * 6.2832, e = [Math.cos(b) * r * 0.86, y + Math.sin(b) * r * 0.86, z + 0.08];
    m.rod(at(r * 0.7), e, 0.06, TRIM, MAT.dressed);
    m.rod(e, [Math.cos(c) * r * 0.7, y + Math.sin(c) * r * 0.7, z + 0.08], 0.06, TRIM, MAT.dressed);
  }
}

/** The height of a three-lobed gable at x: a half circle over the nave, a quarter over each side. */
export const trefoil = (half, mid, y0, y1) => (x) => {
  const a = Math.abs(x), q = half - mid;
  return a <= mid ? y1 + Math.sqrt(Math.max(0, mid * mid - a * a)) : y0 + Math.sqrt(Math.max(0, q * q - (a - mid) ** 2));
};

/** A front wall that rises to the line `top(x)`, with a moulded coping that follows it. */
export function gableFront(m, half, mid, y0, top, z, depth, colour, mat) {
  const stops = [];
  for (let i = 0; i < 7; i++) stops.push(-half + (half - mid) * (1 - Math.cos((i / 7) * Math.PI * 0.5)) * 1);
  for (let i = 0; i <= 14; i++) stops.push(-mid * Math.cos((i / 14) * Math.PI));
  for (let i = 6; i >= 0; i--) stops.push(-stops[i]);
  const back = z - depth, step = 1e-4;
  for (let i = 0; i < stops.length - 1; i++) {
    const a = stops[i], b = stops[i + 1], h = top(a + step), g = top(b - step);
    m.facade(half);
    m.face([[a, y0, z], [b, y0, z], [b, g, z], [a, h, z]], colour, mat);
    m.facade(0);
    m.face([[b, y0, back], [a, y0, back], [a, h, back], [b, g, back]], colour, mat);
    // coping: a lip on the front, the top, and a lip behind
    const n = Math.hypot(b - a, g - h) || 1, nx = -(g - h) / n * 0.26, ny = (b - a) / n * 0.26, o = 0.16;
    m.face([[a, h, z + o], [b, g, z + o], [b + nx, g + ny, z + o], [a + nx, h + ny, z + o]], TRIM, MAT.dressed);
    m.face([[a + nx, h + ny, z + o], [b + nx, g + ny, z + o], [b + nx, g + ny, back - 0.08], [a + nx, h + ny, back - 0.08]], TRIM, MAT.dressed);
    m.face([[b, g, back - 0.08], [a, h, back - 0.08], [a + nx, h + ny, back - 0.08], [b + nx, g + ny, back - 0.08]], TRIM, MAT.dressed);
    m.face([[a, h, z], [b, g, z], [b, g, z + o], [a, h, z + o]].reverse(), tone(TRIM, 0.8), MAT.dressed);
  }
}

/** A moulded string course round a square tower. */
export function course(m, y, s, k = 1) {
  m.box(0, y, 0, s + 0.24 * k, 0.16 * k, s + 0.24 * k, TRIM, MAT.dressed, { bottom: true });
  m.box(0, y + 0.16 * k, 0, s + 0.5 * k, 0.17 * k, s + 0.5 * k, TRIM, MAT.dressed, { bottom: true });
}

/**
 * The upper part of a bell tower whose shaft of side s ends at y: an open storey of arches with the bells, a parapet with
 * four pinnacles, and a stone spire. n is the number of arches a side.
 */
export function belfry(m, s, y, h, n, colour, mat, spire, eight = true) {
  const top = y + h, d = 0.62;
  for (let k = 0; k < 4; k++) {
    m.push([0, 0, 0], (k * Math.PI) / 2);
    m.facade(s / 2);
    arcade(m, { z: s / 2, w: s, y0: y, spring: top - 0.55 - (s - 1.6) / n / 2 - 0.3, top, n, d, pier: 0.72, gap: 0.26, open: true, colour, mat });
    m.facade(0);
    m.box(0, y, s / 2 - 0.3, s - 1.44, 0.16, 0.42, TRIM, MAT.dressed);
    // a stone rail between the columns
    m.box(0, y + 0.86, s / 2 - 0.3, s - 1.44, 0.13, 0.26, TRIM, MAT.dressed, { bottom: true });
    const posts = Math.round((s - 1.5) / 0.34);
    for (let i = 1; i < posts; i++) m.lathe(-(s - 1.44) / 2 + ((s - 1.44) * i) / posts, s / 2 - 0.3, [[0.06, y + 0.16], [0.085, y + 0.42], [0.05, y + 0.86]], 6, TRIM, MAT.dressed);
    m.pop();
  }
  const bronze = [0.16, 0.15, 0.09];
  for (const x of n > 2 ? [-1.05, 1.05] : [0]) {
    m.lathe(x, 0, [[0.78, y + 1.55], [0.63, y + 1.8], [0.45, y + 2.55], [0.18, y + 2.85], [0.02, y + 2.86]], 14, bronze, MAT.metal);
    m.rod([x, y + 1.35, 0], [x, y + 1.9, 0], 0.09, IRON, MAT.metal);
  }
  m.rod([-s / 2 + 0.5, y + 2.95, 0], [s / 2 - 0.5, y + 2.95, 0], 0.2, [0.15, 0.09, 0.05], MAT.wood);
  m.box(0, top - 0.2, 0, s - 1.1, 0.2, s - 1.1, tone(TRIM, 0.6), MAT.dressed, { bottom: true });
  course(m, top, s);
  const q = top + 0.33, e = s / 2 - 0.02;
  // parapet and pinnacles
  for (let k = 0; k < 4; k++) {
    m.push([0, 0, 0], (k * Math.PI) / 2);
    m.box(0, q, e - 0.12, s, 0.62, 0.24, colour, mat);
    m.box(0, q + 0.62, e - 0.12, s + 0.1, 0.11, 0.34, TRIM, MAT.dressed, { bottom: true });
    m.box(e - 0.16, q, e - 0.16, 0.44, 0.98, 0.44, TRIM, MAT.dressed);
    m.lathe(e - 0.16, e - 0.16, [[0.3, q + 0.98], [0.02, q + 2.1]], 4, TRIM, MAT.dressed);
    m.pop();
  }
  const sides = eight ? 8 : 4, r = (s / 2 - 0.5) / Math.cos(Math.PI / sides), turn = Math.PI / sides, base = eight ? 1.5 : 0.5;
  m.push([0, 0, 0], turn);
  m.lathe(0, 0, [[r, q], [r, q + base]], sides, colour, mat);
  m.lathe(0, 0, [[r + 0.16, q + base], [r + 0.16, q + base + 0.16], [r + 0.02, q + base + 0.17]], sides, TRIM, MAT.dressed);
  // the spire swells a very little, as they do
  const at = (f) => [(r + 0.02) * (1 - f) * (1 + 0.1 * Math.sin(f * Math.PI)) + 0.06 * f, q + base + 0.17 + spire * f];
  m.lathe(0, 0, [at(0), at(0.34), at(0.68), at(1)], sides, tone(colour, 0.94), mat);
  m.pop();
  const tip = q + base + 0.17 + spire;
  if (eight) for (let k = 0; k < 4; k++) {
    m.push([0, 0, 0], (k * Math.PI) / 2);
    m.slab(0, q + 0.55, r * Math.cos(turn) + 0.01, 0.42, 0.8, 0.04, DARK, MAT.dressed);
    m.pop();
  }
  const gold = [0.4, 0.31, 0.1];
  m.lathe(0, 0, [[0.05, tip - 0.1], [0.19, tip + 0.1], [0.19, tip + 0.24], [0.04, tip + 0.42]], 8, gold, MAT.metal);
  m.rod([0, tip + 0.3, 0], [0, tip + 1.9, 0], 0.08, gold, MAT.metal);
  m.rod([-0.45, tip + 1.35, 0], [0.45, tip + 1.35, 0], 0.08, gold, MAT.metal);
}

/** The square shaft below the bells, corner stones and all. */
export function shaft(m, s, y0, y1, colour, mat) {
  walling(m, 0, y0, 0, s, y1 - y0, s, colour, mat, s / 2, s / 2, 0, 0);
}
