// The Sea Organ: white steps from the quay down into the harbour. The swell presses the air through pipes under them,
// which end in slots in the risers and in a row of holes along the top. Next to it a boathouse of dry stone.
import { MAT, Mesher } from './mesher.js';
import { netHeap, creels, crates, barrel, ropeCoil, tone } from './clutter.js';
import { rng } from '../core/math.js';

const TOP = 2.66, EDGE = 36.1;
export const ORGAN = { x0: 34, x1: 64, z0: EDGE, run: 0.96, rise: 0.34, steps: 10, bay: 5 };
export const SHED = { x0: 69.6, x1: 74.8, z0: 34.5, z1: 39.4 };
const WHITE = [0.74, 0.72, 0.665], DARK = [0.012, 0.012, 0.013];
const inside = (x, r = 0) => x > ORGAN.x0 - r && x < ORGAN.x1 + r;
/** Where the quay keeps its edge clear for the steps and the shed. */
export const cleared = (x) => inside(x, 0.4) || (x > SHED.x0 - 0.7 && x < SHED.x1 + 0.7);
/** No boat lies in front of them either. */
export const berth = (x) => x < ORGAN.x0 - 3 || x > SHED.x1 + 3;
/** The second and the fifth bay take two steps at once, to sit on. src/forest.cpp repeats these heights for the wheels. */
const level = (bay, k) => TOP - ORGAN.rise * (bay % 3 === 1 ? 2 * (k >> 1) + 1 : k + 1);

export function buildOrgan(blocks) {
  const r = rng(5150), { x0, x1, z0, run, steps, bay } = ORGAN;
  const m = blocks.at((x0 + x1) / 2, z0);
  m.push([0, 0, 0]);
  m.setWear(0.35, 3);
  for (let b = 0; b * bay < x1 - x0; b++) {
    const left = x0 + b * bay, wide = bay;
    // the walk along the top, flush with the paving
    for (let i = 0; i < 3; i++) m.box(left + (i + 0.5) * wide / 3, TOP - 0.45, z0 - 0.85, wide / 3 - 0.014, 0.45, 1.7, tone(WHITE, 0.94 + r() * 0.1), MAT.dressed);
    for (let i = 0; i < 5; i++) {
      // the mouths of the pipes
      const x = left + wide * (0.5 + (i - 2) * 0.092), z = z0 - 0.52, ring = [], hole = [];
      for (let q = 0; q < 10; q++) {
        const a = -q * 0.62832;
        ring.push([x + Math.cos(a) * 0.092, TOP + 0.003, z + Math.sin(a) * 0.092]);
        hole.push([x + Math.cos(a) * 0.062, TOP + 0.006, z + Math.sin(a) * 0.062]);
      }
      m.face(ring, tone(WHITE, 1.16), MAT.dressed);
      m.face(hole, DARK, MAT.metal);
    }
    for (let k = 0; k < steps; k++) {
      const y = level(b, k), z = z0 + (k + 0.5) * run, pair = b % 3 === 1, front = !pair || k % 2 === 1;
      // below the tide line the stone is dark and green
      const wet = y < 0.16 ? [0.30, 0.33, 0.25] : y < 0.62 ? [0.56, 0.56, 0.48] : WHITE;
      let u = 0;
      const cuts = [0.30 + r() * 0.08, 0.62 + r() * 0.08, 1];
      for (const cut of cuts) {
        m.box(left + (u + cut) * wide / 2, y - 1.15, z, (cut - u) * wide - 0.012, 1.15 + (r() - 0.5) * 0.008, run + 0.004, tone(wet, 0.93 + r() * 0.12), MAT.dressed);
        u = cut;
      }
      if (!front) continue;
      const face = z + run / 2 + 0.004;
      if (k === 3 || k === 5 || k === 6) for (let i = 0; i < 3; i++) {
        // the slots the notes come out of
        const x = left + wide * (0.2 + i * 0.3);
        m.plate(x, y - 0.215, face, 0.60, 0.115, tone(WHITE, 0.62), MAT.dressed);
        m.plate(x, y - 0.200, face + 0.003, 0.54, 0.085, DARK, MAT.metal);
      }
      // a line of light under two of the edges, lit after dark like the street lamps
      if (k === 1 || k === 7) m.plate(left + wide / 2, y - 0.045, face + 0.002, wide - 0.5, 0.02, [0.2, 0.15, 0.085], MAT.lamp);
    }
  }
  // the ends of the flight, and the foot of it far below the water
  for (const x of [x0 - 0.3, x1 + 0.3]) {
    for (let k = 0; k < steps; k += 2) {
      const y = TOP - ORGAN.rise * k * 0.98, first = m.count;
      m.box(x, y - 2.2, z0 + (k + 1) * run, 0.58, 2.2 + 0.16, run * 2 - 0.01, tone(y < 0.7 ? [0.5, 0.5, 0.42] : WHITE, 0.92 + r() * 0.1), MAT.dressed);
      if (y > -0.4) m.solid(first, 'wall', x, y - 0.32, z0 + (k + 1) * run, 0.58, 0.96, run * 2);
    }
  }
  m.box((x0 + x1) / 2, -5, z0 + run * steps / 2, x1 - x0, 4.2, run * steps, [0.3, 0.3, 0.24], MAT.stone);
  m.pop();
}

/** Four low walls of field stone under a roof of slabs, the doors open to the road, the water behind. */
export function buildShed(blocks) {
  const r = rng(7331), { x0, x1, z0, z1 } = SHED, cx = (x0 + x1) / 2, w = x1 - x0, d = z1 - z0;
  const m = blocks.at(cx, z0);
  const STONE = [0.45, 0.425, 0.36], SLAB = [0.40, 0.385, 0.34], TIMBER = [0.155, 0.098, 0.055], DOOR = [0.075, 0.185, 0.215];
  const T = 0.46, G = TOP - 0.02, H = 2.25, ridge = 1.35, half = w / 2;
  m.push([cx, 0, z0]);
  m.setWear(0.75, 3);
  // the plinth stands in the harbour
  m.box(0, -5, d / 2 + 0.05, w + 0.3, 5 + G, d + 0.2, tone(STONE, 0.9), MAT.stone);
  const wall = (x, z, a, b, h) => { const first = m.count; m.box(x, G - 0.2, z, a, h + 0.2, b, tone(STONE, 1.05 + r() * 0.1), MAT.stone); m.solid(first, 'wall', x, G + h / 2, z, a, h, b); };
  wall(-half + T / 2, d / 2, T, d, H);
  wall(half - T / 2, d / 2, T, d, H);
  wall(0, d - T / 2, w - 2 * T, T, H);
  const door = 2.75, jamb = (w - door) / 2 - T;
  wall(-half + T + jamb / 2, T / 2, jamb, T, H);
  wall(half - T - jamb / 2, T / 2, jamb, T, H);
  // gables, with a round eye in the one over the door
  for (const [z, s] of [[0, -1], [T, 1], [d - T, -1], [d, 1]]) {
    const tri = [[-half, G + H, z], [half, G + H, z], [0, G + H + ridge, z]];
    m.face(s > 0 ? tri : tri.reverse(), tone(STONE, 1.08), MAT.stone);
  }
  m.box(0, G + H - 0.24, T / 2, door + 0.7, 0.26, T + 0.05, TIMBER, MAT.wood, { bottom: true });
  const eye = []; for (let q = 0; q < 10; q++) eye.push([Math.cos(q * 0.62832) * -0.17, G + H + 0.56 + Math.sin(q * 0.62832) * 0.17, -0.004]);
  m.face(eye, DARK, MAT.metal);
  // the roof: courses of slabs that overlap, thicker at the eaves
  const slope = Math.hypot(half + 0.28, ridge * (half + 0.28) / half), rows = 9, over = 0.22;
  for (const s of [-1, 1]) for (let k = 0; k < rows; k++) {
    const a = k / rows, b = (k + 1.28) / rows, at = (f) => [s * (half + 0.28) * (1 - f), G + H + ridge * (1 - (1 - f) * (half + 0.28) / half)];
    const [ax, ay] = at(a), [bx, by] = at(Math.min(1, b));
    for (let z = -over; z < d + over - 0.02;) {
      const len = Math.min(d + over - z, 0.42 + r() * 0.42), t = 0.055 + r() * 0.03, lift = 0.03 + r() * 0.022, c = tone(SLAB, 0.82 + r() * 0.36), e = z + len - 0.012;
      const q = [[ax, ay + t + lift, z], [ax, ay + t + lift, e], [bx, by + t * 0.4 + lift, e], [bx, by + t * 0.4 + lift, z]];
      m.face(s > 0 ? q.slice().reverse() : q, c, MAT.slate);
      const lip = [[ax, ay - 0.01, z], [ax, ay - 0.01, e], [ax, ay + t + lift, e], [ax, ay + t + lift, z]];
      m.face(s > 0 ? lip.slice().reverse() : lip, tone(c, 0.8), MAT.slate);
      if (z < 0 || e > d) { const g = z < 0 ? z : e, side = [[ax, ay - 0.01, g], [bx, by - 0.01, g], [bx, by + t * 0.4 + lift, g], [ax, ay + t + lift, g]]; m.face((s > 0) === (z < 0) ? side : side.slice().reverse(), tone(c, 0.72), MAT.slate); }
      z += len;
    }
  }
  for (let z = -over; z < d + over - 0.1; z += 0.62) m.box(0, G + H + ridge + 0.02, z + 0.31, 0.44, 0.10, 0.60, tone(SLAB, 0.9 + r() * 0.25), MAT.slate);
  // rafters and a tie beam under it
  for (const z of [0.9, 2.3, 3.7]) {
    m.box(0, G + H - 0.16, z, w - 2 * T, 0.15, 0.14, TIMBER, MAT.wood, { bottom: true });
    for (const s of [-1, 1]) m.rod([s * (half - 0.2), G + H - 0.02, z], [0, G + H + ridge - 0.10, z], 0.11, TIMBER, MAT.wood);
  }
  // the doors stand open against the wall: planks, rails and a brace, the blue long faded
  for (const s of [-1, 1]) {
    const first = m.count;
    m.push([s * (door / 2 + 0.02), G, -0.06], s * 0.14);
    for (let i = 0; i < 6; i++) m.box(s * (0.115 + i * 0.222), 0.05, 0, 0.214, 2.02, 0.045, tone(DOOR, 0.78 + r() * 0.5), MAT.wood);
    for (const y of [0.35, 1.62]) m.box(s * 0.67, y, -0.045, 1.28, 0.13, 0.04, tone(DOOR, 0.72), MAT.wood);
    m.rod([s * 0.1, 0.48, -0.05], [s * 1.24, 1.62, -0.05], 0.09, tone(DOOR, 0.72), MAT.wood);
    for (const y of [0.41, 1.68]) m.box(s * 0.14, y, -0.07, 0.34, 0.04, 0.012, [0.05, 0.04, 0.035], MAT.metal);
    m.pop();
    m.solid(first, 'shutter', s * (door / 2 + 0.68), G + 1.05, -0.09, 1.34, 2.05, 0.16);
  }
  // inside: a floor, a rowing boat on its trestles in the half dark, a lantern on the beam
  m.face([[-half + T, G + 0.015, d - T], [half - T, G + 0.015, d - T], [half - T, G + 0.015, 0], [-half + T, G + 0.015, 0]], [0.27, 0.25, 0.21], MAT.cobble);
  m.lathe(0.0, 0.62, [[0.075, G + 1.72], [0.115, G + 1.90]], 6, [0.2, 0.15, 0.085], MAT.lamp);
  m.lathe(0.0, 0.62, [[0.12, G + 1.90], [0.03, G + 1.98], [0.012, G + 2.07]], 6, [0.05, 0.05, 0.05], MAT.metal);
  netHeap(m, r, -1.45, G + 0.02, 1.5);
  barrel(m, r, 1.55, G + 0.02, 1.25);
  crates(m, r, 1.35, G + 0.02, 2.5);
  for (const [x, l] of [[-0.62, 2.55], [-0.38, 2.4]]) {
    // oars against the back wall
    m.rod([x, G + 0.02, d - T - 0.55], [x + 0.14, G + l, d - T - 0.06], 0.045, [0.42, 0.29, 0.16], MAT.wood);
    m.box(x + 0.01, G + 0.03, d - T - 0.53, 0.13, 0.62, 0.02, [0.42, 0.29, 0.16], MAT.wood);
  }
  // outside, on the side the harbour front looks at
  creels(m, r, half + 0.55, G + 0.02, 1.0);
  ropeCoil(m, r, half + 0.5, G + 0.02, 0.15);
  m.rod([half + 0.52, G, 1.9], [half + 0.06, G + 2.3, 2.35], 0.045, [0.42, 0.29, 0.16], MAT.wood);
  m.rod([half + 0.60, G, 2.1], [half + 0.06, G + 2.2, 2.6], 0.045, [0.40, 0.27, 0.15], MAT.wood);
  // the slip at the back, planks worn silver
  for (let i = 0; i < 25; i++) m.box(0, G - 0.06 - i * 0.127, d + 0.22 + i * 0.2, 2.2, 0.10, 0.185, tone([0.30, 0.26, 0.21], 0.75 + r() * 0.4), MAT.wood);
  for (const x of [-0.95, 0.95]) m.rod([x, G - 0.14, d + 0.1], [x, G - 3.2, d + 5.0], 0.16, TIMBER, MAT.wood);
  m.pop();
}
/** A mesher whose work is thrown away: the town's dice go on as if the thing were still there. */
export const nowhere = () => new Mesher();
