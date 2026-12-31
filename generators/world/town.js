// The town: rows of tall houses stepping up the hill, streets along each step and stairs between them, the church
// with its bell tower, the market square, the quay, the breakwater with the lighthouse, and the beach.
import { Vector3 } from 'three/webgpu';
import { Mesher, MAT } from './mesher.js';
import { house, walling, archway } from './house.js';
import { arcade, belfry, course, gableFront, rose, shaft, trefoil } from './zvonik.js';
import { BANK, bedem, podzide, WALLED } from './bedem.js';
import { flag } from './insegne.js';
import { buildOrgan, buildShed, cleared, nowhere } from './orgulje.js';
import { config } from '../config.js';
import { lerp, smoothstep, fbm2, rng } from '../core/math.js';
import {
  QUAY, ROWS, STREET, SQUARE, CHURCH, BREAKWATER, LIGHTHOUSE, MOLE, rowPitch, rowZ, rowTilt, rowLevel, shoreZ, inland, groundHeight, cove,
} from './land.js';
import {
  BLOOMS, GREEN, pick, tone, leaves, pot, laundry, netHeap, creels, barrel, crates, ropeCoil, cafe, lampPost, stall, bunting, gardenTree, boulder, basinRing,
} from './clutter.js';
import { buildLighthouse } from './lighthouse.js';
import { dressBeach } from './lido.js';
import { offRoad, nearest, roadAt, AT } from '../road/path.js';
import { dressRoad } from '../road/road.js';

// limestone, from fresh honey-white to weathered grey
const WALLS = [
  [0.56, 0.52, 0.43], [0.6, 0.56, 0.47], [0.52, 0.49, 0.41], [0.58, 0.52, 0.41], [0.5, 0.48, 0.42], [0.62, 0.59, 0.51], [0.55, 0.5, 0.4],
  [0.54, 0.52, 0.46], [0.59, 0.54, 0.44], [0.57, 0.53, 0.45],
];
const ROOFS = [[0.41, 0.19, 0.1], [0.45, 0.22, 0.12], [0.37, 0.17, 0.095], [0.46, 0.27, 0.16], [0.35, 0.18, 0.11], [0.42, 0.24, 0.145], [0.39, 0.25, 0.165]];
const STONE = [0.49, 0.46, 0.385];
const PAVE = [0.385, 0.36, 0.3];

/** How far a place is from anywhere the car goes, in three dimensions. */
const roadDistance = (x, y, z) => { const n = nearest(x, z); return n ? Math.hypot(n.d, y - roadAt(n.s).y) : 99; };

/** The least room between the road and a building of this size standing here. */
function roomFor(x, z, rot, w, d) {
  let least = 99;
  for (const a of [-0.5, -0.25, 0, 0.25, 0.5]) for (const b of [-0.5, -0.25, 0, 0.25, 0.5]) least = Math.min(least, offRoad(x + a * w * Math.cos(rot) + b * d * Math.sin(rot), z - a * w * Math.sin(rot) + b * d * Math.cos(rot)));
  return least;
}

/** From this row up, and west of this x, the hill belongs to the cloud bank and the trees. */
const MISTY = { k: 8, x: -52 };

/** One mesh per patch of ground, so what is out of sight is not drawn. */
export class Blocks {
  constructor(size = 72) {
    this.size = size;
    this.cells = new Map();
  }

  at(x, z) {
    const key = `${Math.floor(x / this.size)},${Math.floor(z / this.size)}`;
    if (!this.cells.has(key)) this.cells.set(key, new Mesher());
    return this.cells.get(key);
  }

  build() { return [...this.cells.values()].map((m) => m.build()); }
}

export function buildTown(blocks, rand) {
  const detail = config.tier === 'low' ? 0.3 : 1;
  const taken = [];
  const streets = [];
  const roofs = [];
  const spots = [];
  const take = (x, z, r) => taken.push([x, z, r]);
  const put = (x, z, r) => { if (r) take(x, z, r); return blocks.at(x, z); };

  // ---------- rows of houses
  // the skyline has its own stream: which roofs are hipped, which turn a gable to the sea, which carry a terrace
  const skyline = rng(90417);
  const ALLEYS = [-121, -84, -47, -15, 40, 74];
  for (let k = 0; k <= ROWS; k++) {
    const alleys = ALLEYS.map((a) => a + (rand() - 0.5) * 14);
    const edge = Math.max(0, k - 8) * 5;
    // up where the cloud bank rests on the hill there are only olive terraces
    const west = k >= MISTY.k ? MISTY.x + (k - MISTY.k) * 9 : -147 + edge * 0.6;
    let x = west + rand() * 4;
    if (k >= MISTY.k) for (let gx = -146; gx < west - 3; gx += 4.5 + rand() * 4) {
      const gz = rowZ(gx, k + 0.25 + rand() * 0.5), gy = rowLevel(gx, k), m = blocks.at(gx, gz);
      if (rand() < 0.75) gardenTree(m, rand, gx, gy, gz, 1.1 + rand() * 0.9);
      if (rand() < 0.5 * detail) leaves(m, rand, gx + 2, gy + 0.4, gz + 1.5, 1.6, 0.7, 1.2, 40, 0.5, GREEN);
    }
    const end = (k === 0 ? 92 : 104) - edge * 1.5 + rand() * 6;
    let lastGap = true;
    while (x < end) {
      const alley = alleys.find((a) => a > x - 2 && a < x + 5.5);
      if (alley !== undefined && k > 0) {
        alleys.splice(alleys.indexOf(alley), 1);
        stairs(blocks, rand, x + 1.7, k);
        x += 3.4;
        lastGap = true;
        continue;
      }
      const narrow = rand() < 0.35;
      const w = narrow ? 5 + rand() * 1.8 : 6.8 + rand() * 4.2;
      const cx = x + w / 2;
      const pitch = rowPitch(cx);
      const inSquare = cx + w / 2 > SQUARE.x0 - 1 && cx - w / 2 < SQUARE.x1 + 1 && k === SQUARE.k0;
      const inChurch = cx + w / 2 > CHURCH.x0 - 1 && cx - w / 2 < CHURCH.x1 + 1 && k >= CHURCH.k0 && k < CHURCH.k1;
      if (inSquare || inChurch) { x += 2; lastGap = true; continue; }
      // the town frays out toward its edges
      const out = smoothstep(70, 108, cx) * 0.4 + smoothstep(-118, -148, cx) * 0.3 + smoothstep(7, 12.5, k) * 0.62;
      if (k > 0 && rand() < 0.035 + out) {
        const gx = cx, gz = rowZ(cx, k + 0.55);
        const m = blocks.at(gx, gz), gy = rowLevel(cx, k);
        if (rand() < 0.75) gardenTree(m, rand, gx, gy, gz, 1 + rand() * 0.8);
        if (rand() < 0.5 * detail) leaves(m, rand, gx + 1.5, gy + 0.4, gz + 1, 1.4, 0.6, 1.2, 40, 0.5, rand() < 0.4 ? pick(rand, BLOOMS) : GREEN);
        x += w * (0.7 + rand() * 0.5);
        lastGap = true;
        continue;
      }
      let d = pitch * (1 - STREET) - 0.5 - rand() * 0.5;
      let z = rowZ(cx, k) - pitch * STREET - d / 2 - rand() * 0.45;
      const rot = rowTilt(cx, k + 0.5) + (rand() - 0.5) * 0.05;
      // where the road runs along the street the fronts stand back from it; where it cuts across there is no house
      const clear = () => { let o = 99, at = 0; for (const a of [-0.5, -0.25, 0, 0.25, 0.5]) for (const b of [-0.5, 0, 0.5]) { const p = a * w, q = b * d, v = offRoad(cx + p * Math.cos(rot) + q * Math.sin(rot), z - p * Math.sin(rot) + q * Math.cos(rot)); if (v < o) { o = v; at = b; } } return [o, at]; };
      for (let i = 0; i < 14 && d > 5; i++) { const [o, at] = clear(); if (o > 0.42 || at === 0) break; d -= 0.2; z -= at * 0.2; }
      if (clear()[0] < 0.36) { x += 1.2; lastGap = true; continue; }
      const square = k === SQUARE.k1 - 1 && cx > SQUARE.x0 - 6 && cx < SQUARE.x1 + 6;
      const low = false;
      const chance = rand();
      // low by the water, as at Korčula and Trogir, so that each row looks over the roofs of the one below
      const tall = square ? (chance < 0.8 ? 3 : 4) : k === 0 ? (chance < 0.36 ? 2 : chance < 0.88 ? 3 : 4) : k < 8 ? (chance < 0.42 ? 2 : chance < 0.95 ? 3 : 4) : chance < 0.6 ? 2 : 3;
      const tight = clear()[0] < 1.3;
      const shape = skyline(), seaward = skyline() < 0.34 && w < 9.4;
      // steps in level where the street climbs sideways
      let y = square ? SQUARE.level : rowLevel(cx, k);
      const front = nearest(cx, z + d / 2 + 1);
      if (front && front.d < 4.5) y = roadAt(front.s).y + 0.06;
      // at the top of the square the street climbs a storey along one front: that house stands level with the upper end
      const bank = Math.hypot(cx - 37.7, z + 27.1) < 1.2;
      if (bank) y = BANK;
      const next = x + w + (rand() < 0.86 - out ? 0.04 : 0.9 + rand() * 2);
      const gapRight = next - x - w > 0.5 || next >= end;
      const top = house(blocks.at(cx, z), rand, {
        door: !bank, x: cx, y, z, rot, w, d, floors: tall,
        wall: tone(pick(rand, WALLS), (0.82 + rand() * 0.26) * (low ? 0.74 : 1)), roof: pick(rand, ROOFS),
        bury: square ? 4 : 2, sides: [low || lastGap, low || gapRight], shop: (k === 0 || square || rand() < 0.25) && !bank, detail, spots,
        style: shape < 0.3 ? 'hip' : shape > (k ? 0.92 : 0.97) ? 'flat' : 'gable', turned: seaward, eaves: tight ? 0.17 : undefined, rich: roadDistance(cx, y, z) < 14,
      });
      take(cx, z, Math.max(w, d) * 0.6);
      roofs.push({ x: cx, y: y + top, z, w, d });
      lastGap = gapRight;
      x = next;
    }
    street(blocks, rand, k, west + 1, end, detail);
    streets.push({ k, x0: west + 3, x1: end });
  }

  church(put(-46, rowZ(-46, 5), 22), rand);
  square(blocks, rand, detail);
  quay(blocks, rand, detail);
  bedem(blocks, detail);
  podzide(blocks, detail);
  breakwater(blocks, rand);
  buildLighthouse(blocks.at(LIGHTHOUSE.x, LIGHTHOUSE.z), rand);
  headland(blocks, rand, take, detail);
  fallenRocks(blocks, rng(771), detail);
  const beach = seafront(blocks, rand, take, detail);
  dressBeach(blocks);
  dressRoad(blocks, rng(4242), detail);

  /** Keeps wild plants out of buildings, streets and the quay. */
  const blocked = (x, z) => {
    const k = (21 - z) / rowPitch(x);
    if (x > -150 && x < 108 && k < 11.5 && k > -3 && !(k > MISTY.k + 0.2 && x < MISTY.x - 3 + (k - MISTY.k) * 9)) return true;
    return taken.some(([a, b, r]) => (x - a) ** 2 + (z - b) ** 2 < r * r);
  };
  return { blocked, streets, roofs, spots, beach, taken };
}

/** Paving along the front of a row, the wall that holds it up on the sea side, and what stands on it. */
function street(blocks, rand, k, x0, x1, detail) {
  if (k === 0) return;
  const STEP = 3.6;
  for (let x = x0; x < x1; x += STEP) {
    const a = x, b = Math.min(x + STEP, x1), c = (a + b) / 2;
    const skipSquare = c > SQUARE.x0 && c < SQUARE.x1 && (k === SQUARE.k0 || k === SQUARE.k0 + 1);
    const ya = rowLevel(a, k + 0.1), yb = rowLevel(b, k + 0.1), y = rowLevel(c, k + 0.1);
    const za = rowZ(a, k), zb = rowZ(b, k);
    const m = blocks.at(c, (za + zb) / 2), pz = (za + zb) / 2, onRoad = Math.min(offRoad(c, pz - 2), offRoad(a, za - 2), offRoad(b, zb - 2)) < 0.9;
    m.setWear(0.6, 3);
    if (!onRoad && !skipSquare && !(c > CHURCH.x0 && c < CHURCH.x1 && k === CHURCH.k0 + 1)) {
      const wa = rowPitch(a) * (STREET + 0.06), wb = rowPitch(b) * (STREET + 0.06);
      m.face([[a, ya + 0.1, za], [b, yb + 0.1, zb], [b, yb + 0.1, zb - wb], [a, ya + 0.1, za - wa]], tone(PAVE, 0.75 + rand() * 0.3), MAT.cobble);
      // gutter down the middle
      m.face([[a, ya + 0.115, za - wa * 0.45], [b, yb + 0.115, zb - wb * 0.45], [b, yb + 0.115, zb - wb * 0.45 - 0.35], [a, ya + 0.115, za - wa * 0.45 - 0.35]], tone(STONE, 0.55), MAT.dressed);
    }
    // the wall down to the row below, with a parapet
    if (Math.min(offRoad(a, za + 0.1), offRoad(c, pz + 0.1), offRoad(b, zb + 0.1)) > 0.2 && !(c > SQUARE.x0 && c < SQUARE.x1 && k === SQUARE.k0 + 1) && !(c > CHURCH.x0 && c < CHURCH.x1 && k === CHURCH.k0 + 1)) {
      const low = rowLevel(c, k - 0.5) - 1;
      m.push([c, 0, (za + zb) / 2 + 0.1], -Math.atan2(zb - za, b - a));
      const start=m.count, span=Math.hypot(b - a, zb - za) + 0.1;
      m.box(0, low, 0, span, y + 0.95 - low, 0.5, tone(STONE, 0.7 + rand() * 0.4), MAT.stone);
      m.solid(start,'wall',0,(low+y+.95)/2,0,span,y+.95-low,.5);
      if (rand() < 0.12 * detail) leaves(m, rand, 0, y + 0.6, 0.3, 1.5, 0.7, 0.4, 34, 0.45, rand() < 0.6 ? BLOOMS[0] : GREEN);
      m.pop();
    }
    if (detail > 0.5 && !onRoad) {
      if (rand() < 0.1) lampPost(m, c, y + 0.1, za - 0.5);
      if (rand() < 0.22) pot(offRoad(c, za - 0.55) > 0.5 ? m : new Mesher(), rand, c, y + 0.1, za - 0.55, 1 + rand() * 0.7);
      // washing hung right across the street, house to house
      if (rand() < 0.2 && k < 10) {
        const h = y + 3.3 + rand() * 0.5, p = rowPitch(c), seen = (Math.round(c) & 3) === 0;
        if (seen) m.rod([c, y + 0.9, za + 0.1], [c, h + 0.1, za + 0.1], 0.07, [0.2, 0.13, 0.07], MAT.wood);
        laundry(seen ? m : new Mesher(), rand, [c, h, za + 0.2], [c + (rand() - 0.5) * 2, h, za - p * STREET - 0.3]);
      }
    }
  }
}

/** A flight of stone steps from one street up to the next, between two houses. */
function stairs(blocks, rand, x, k) {
  for (let f = -0.1; f <= 1.1; f += 0.06) if (offRoad(x, lerp(rowZ(x, k), rowZ(x, k + 1), f)) < 2.2) return; // the road goes through here
  const pitch = rowPitch(x), y0 = rowLevel(x, k) + 0.1, y1 = rowLevel(x, k + 1.1) + 0.1;
  const z0 = rowZ(x, k) - pitch * STREET, z1 = rowZ(x, k + 1);
  const n = Math.max(6, Math.round((y1 - y0) / 0.27));
  const m = blocks.at(x, (z0 + z1) / 2);
  m.setWear(0.7, 3);
  for (let i = 0; i < n; i++) {
    const a = lerp(z0, z1 - 0.2, i / n), b = lerp(z0, z1 - 0.2, (i + 1) / n), y = lerp(y0, y1, (i + 1) / n);
    const c = tone(PAVE, 0.8 + rand() * 0.4);
    m.plate(x, y - 0.35, a, 3.1, 0.35, tone(c, 0.8), MAT.dressed);
    m.face([[x - 1.55, y, a], [x + 1.55, y, a], [x + 1.55, y, b], [x - 1.55, y, b]], c, MAT.dressed);
  }
  m.rod([x, y0 + 0.9, z0], [x, y1 + 0.9, z1], 0.06, [0.04, 0.04, 0.04], MAT.metal);
  for (let i = 0; i <= n; i += 4) m.rod([x, lerp(y0, y1, i / n), lerp(z0, z1, i / n)], [x, lerp(y0, y1, i / n) + 0.9, lerp(z0, z1, i / n)], 0.05, [0.04, 0.04, 0.04], MAT.metal);
  for (let i = 2; i < n; i += 5) if (rand() < 0.5) pot(m, rand, x + (rand() < 0.5 ? -1.25 : 1.25), lerp(y0, y1, i / n), lerp(z0, z1, i / n), 0.9);
}

export const TOWER = { x: -37, z: 0, y: 0, top: 0 };

/** The parish church in the manner of Hvar and Korčula, and the bell tower that stands over the town. */
function church(m, rand) {
  const x = -49, k = 4.95, z = rowZ(x, k), rot = rowTilt(x, 5), y = CHURCH.level;
  const wall = [0.62, 0.58, 0.49], trim = [0.64, 0.61, 0.52], roof = [0.42, 0.21, 0.12], LIME = MAT.limestone;
  m.push([x, y, z], rot);
  m.setWear(0.2, 15).masonry(1);
  const W = 13, D = 19, H = 13, fz = D / 2;
  walling(m, 0, -4, 0, W, H + 4, D, wall, LIME, W / 2, fz, 0, 0);
  for (const s of [-1, 1]) {
    m.push([s * (W / 2 + 2), 0, -1.5]);
    walling(m, 0, -4, 0, 4, 11.5, D - 4, wall, LIME, 2, D / 2 - 2, 0, 0);
    m.pop();
    m.box(s * (W / 2 + 2.05), 7.3, -1.5, 4.3, 0.22, D - 3.6, trim, MAT.dressed, { bottom: true });
    // tall windows between the lesenes of the side
    m.push([s * (W / 2 + 4), 0, -1.5], (s * Math.PI) / 2);
    for (const wx of [-4.6, 0, 4.6]) {
      m.push([wx, 0, 0]);
      arcade(m, { z: 0.14, w: 1.35, y0: 2.9, spring: 5, top: 5.62, n: 1, d: 0.14, pier: 0.24 });
      m.slab(0, 2.76, 0.12, 1.6, 0.14, 0.24, trim, MAT.dressed, true);
      m.pop();
    }
    for (const wx of [-7, -2.3, 2.3, 7]) m.slab(wx, -0.2, 0.06, 0.6, 7.5, 0.12, trim, MAT.dressed);
    m.pop();
    m.push([(s * W) / 2, 0, 0], (s * Math.PI) / 2);
    for (const wx of [-5, 0, 5]) { m.push([wx, 0, 0]); arcade(m, { z: 0.12, w: 1.7, y0: 10.15, spring: 10.8, top: 11.7, n: 1, d: 0.12, pier: 0.2 }); m.pop(); }
    m.pop();
  }
  for (const s of [-1, 1]) m.face(s > 0 ? [[W / 2, 9.6, 7], [W / 2 + 4.4, 7.4, 7], [W / 2 + 4.4, 7.4, -10.4], [W / 2, 9.6, -10.4]].reverse() : [[-W / 2, 9.6, 7], [-W / 2 - 4.4, 7.4, 7], [-W / 2 - 4.4, 7.4, -10.4], [-W / 2, 9.6, -10.4]], roof, MAT.tile);
  const ridge = H + 3.1, e = W / 2 + 0.4, f = fz + 0.05;
  m.face([[e, H - 0.1, f], [e, H - 0.1, -f], [0, ridge, -f], [0, ridge, f]], roof, MAT.tile);
  m.face([[-e, H - 0.1, -f], [-e, H - 0.1, f], [0, ridge, f], [0, ridge, -f]], roof, MAT.tile);
  m.face([[W / 2, H, -fz], [-W / 2, H, -fz], [0, ridge, -fz]], wall, LIME);
  m.box(0, ridge - 0.12, 0, 0.3, 0.2, D - 0.4, tone(roof, 1.15), MAT.dressed);
  for (const s of [-1, 1]) m.box(s * (W / 2 + 0.12), H - 0.42, -0.2, 0.3, 0.3, D - 0.6, trim, MAT.dressed, { bottom: true });
  // the front: four lesenes, a cornice, and over it a gable in three curves, as at Hvar
  const mid = 3.5, line = trefoil(W / 2, mid, H - 0.2, H + 2.35);
  gableFront(m, W / 2, mid, H - 0.4, line, fz + 0.02, 0.62, wall, LIME);
  for (const px of [-6.1, -mid, mid, 6.1]) {
    m.slab(px, 0, fz + 0.1, 0.72, H - 1.05, 0.24, trim, MAT.dressed);
    m.slab(px, 0, fz + 0.14, 0.9, 0.62, 0.34, trim, MAT.dressed);
    m.slab(px, H - 1.32, fz + 0.14, 0.94, 0.3, 0.36, trim, MAT.dressed, true);
  }
  m.slab(0, H - 1.02, fz + 0.12, W + 0.3, 0.34, 0.3, trim, MAT.dressed, true);
  m.slab(0, H - 0.68, fz + 0.2, W + 0.7, 0.2, 0.52, trim, MAT.dressed, true);
  for (const px of [-mid, mid]) m.slab(px, H - 0.48, fz + 0.1, 0.6, 2.7, 0.2, trim, MAT.dressed);
  rose(m, 8.75, fz + 0.02, 1.62);
  rose(m, H + 2.75, fz + 0.04, 0.72, 6);
  for (const px of [-4.85, 4.85]) { m.push([px, 0, 0]); arcade(m, { z: fz + 0.14, w: 1.15, y0: 4.4, spring: 6.9, top: 7.5, n: 1, d: 0.14, pier: 0.2 }); m.pop(); }
  // the west door: a round arch on columns under a small pediment
  m.push([0, 0, fz]);
  archway(m, rng(311), 0, 2.5, 3.2, trim, [0.11, 0.06, 0.03], 0.42, 0.34);
  for (const px of [-2.05, 2.05]) m.lathe(px, 0.42, [[0.3, 0], [0.28, 0.3], [0.2, 0.42], [0.18, 3.9], [0.3, 4.15], [0.3, 4.3]], 12, trim, MAT.dressed);
  m.slab(0, 4.92, 0.35, 5, 0.3, 0.7, trim, MAT.dressed, true);
  m.face([[-2.6, 5.22, 0.62], [2.6, 5.22, 0.62], [0, 6.35, 0.62]], trim, MAT.dressed);
  for (const s of [-1, 1]) m.rod([s * 2.65, 5.24, 0.4], [0, 6.42, 0.4], 0.3, trim, MAT.dressed);
  m.pop();
  for (let i = 0; i < 5; i++) m.box(0, -0.2 - i * 0.02, fz + 0.9 + i * 0.35, 8 - i * 0.2 + i * 0.5, 0.75 - i * 0.14, 0.4, tone(PAVE, 1.1), MAT.dressed);
  m.rod([0, H + 5.9, fz - 0.25], [0, H + 7.6, fz - 0.25], 0.13, trim, MAT.dressed);
  m.rod([-0.45, H + 7, fz - 0.25], [0.45, H + 7, fz - 0.25], 0.13, trim, MAT.dressed);
  m.pop();

  // ---------- the zvonik: a slender white shaft with one, two and three lights to a storey, twice the height of any house
  const tx = -36.5, tz = rowZ(tx, 4.62), S = 5.6, T = 30.75, white = [0.66, 0.63, 0.54];
  Object.assign(TOWER, { x: tx, z: tz, y, top: y + 46 });
  m.push([tx, y, tz], rot);
  m.setWear(0.3, T);
  shaft(m, S, -5, T, white, LIME);
  m.box(0, -5, 0, S + 0.5, 6.2, S + 0.5, trim, MAT.dressed);
  // each storey opens a little wider than the one below it
  const storeys = [[8.1, 1], [16.17, 2], [24.67, 3]];
  for (const [h] of [...storeys, [T - 0.33]]) course(m, h, S);
  for (let s = 0; s < 4; s++) {
    m.push([0, 0, 0], (s * Math.PI) / 2);
    m.slab(0, 3.4, S / 2 + 0.03, 0.62, 1.7, 0.08, trim, MAT.dressed);
    m.plate(0, 3.55, S / 2 + 0.08, 0.34, 1.4, [0.025, 0.024, 0.022], MAT.dressed);
    for (const [h, n] of storeys) {
      const w = [1.5, 2.7, 3.9][n - 1];
      arcade(m, { z: S / 2 + 0.16, w, y0: h + 1.25, spring: h + 3.3, top: h + 4.35, n, d: 0.16, pier: 0.26 });
      m.slab(0, h + 1.08, S / 2 + 0.14, w + 0.3, 0.17, 0.32, trim, MAT.dressed, true);
      m.slab(0, h + 4.35, S / 2 + 0.12, w + 0.24, 0.13, 0.3, trim, MAT.dressed, true);
    }
    m.pop();
  }
  belfry(m, S, T, 5.3, 3, white, LIME, 6.6);
  m.masonry().pop();
  m.setWear(0.3, 8);
}

/** A flag on a short staff held out from a lamp post. */
function banner(m, x, y, z, w = 1.15) {
  m.rod([x, y + 2.3, z], [x + 0.12, y + 4.75, z], 0.032, [0.6, 0.58, 0.52], MAT.metal);
  flag(m, x + 0.12, y + 4.12, z, w, MAT.direction);
}

function square(blocks, rand, detail) {
  const { x0, x1, k0, level } = SQUARE;
  const N = 12;
  for (let i = 0; i < N; i++) {
    const a = lerp(x0 - 1, x1 + 1, i / N), b = lerp(x0 - 1, x1 + 1, (i + 1) / N);
    const m = blocks.at((a + b) / 2, rowZ(13, 2.6));
    m.setWear(0.4, 2);
    for (let j = 0; j < 5; j++) {
      const p = lerp(k0 + 0.02, k0 + 1.34, j / 5), q = lerp(k0 + 0.02, k0 + 1.34, (j + 1) / 5);
      // long slabs in two shades laid across the square
      m.face([[a, level + 0.12, rowZ(a, p)], [b, level + 0.12, rowZ(b, p)], [b, level + 0.12, rowZ(b, q)], [a, level + 0.12, rowZ(a, q)]], tone(PAVE, (j + i) % 3 === 0 ? 0.92 : 1.08), MAT.cobble);
    }
  }
  // the road crosses the square, so the fountain stands on its hill side
  const cx = -4.5, cz = rowZ(-4.5, 2.79), m = blocks.at(cx, cz), y = level + 0.12;
  m.push([cx,y,cz]);
  basinRing(m,-101,16,[[3.3,-.13],[3.3,.35],[2.9,.36],[2.9,.8],[2.55,.82],[2.5,-.09]],3.3,2.5,.6,STONE);
  const column=m.count;
  m.lathe(0,0,[[.45,-.12],[.45,.4],[.3,1.9],[1.2,2.2],[1.25,2.35],[.2,2.3],[.16,3.2],[.35,3.5],[.02,3.8]],12,tone(STONE,1.2),MAT.dressed);
  m.solid(column,'stone',0,1.9,0,.91,3.8,.91);
  m.pop();
  for (let i = 0; i < 9; i++) if (offRoad(x0 + 4 + i * 4.6, rowZ(x0 + 4 + i * 4.6, 2.24)) > 2.4) stall(blocks.at(x0 + 4 + i * 4.6, rowZ(x0 + 4 + i * 4.6, 2.28)), rand, x0 + 4 + i * 4.6, y, rowZ(x0 + 4 + i * 4.6, 2.24) + (rand() - 0.5));
  for (let i = 0; i < 8; i++) {
    const x = x0 + 3 + i * 5.4 + rand();
    if (Math.hypot(x - cx, rowZ(x, 3.06) - cz) < 5.4) continue;
    // a table the road would run through is made but not placed, so everything after it stays as it was
    const z = rowZ(x, 3.06) + (rand() - 0.5);
    cafe(offRoad(x, z) > 2.2 && Math.max(groundHeight(x, z), offRoad(x, z) < 5 ? roadAt(nearest(x, z).s).y : 0) < y + 0.3 ? blocks.at(x, rowZ(x, 3.1)) : new Mesher(), rand, x, y, z);
  }
  for (const [x, k] of [[x0 + 2, 2.5], [x1 - 2, 2.5], [4, 2.95], [23, 3.1]]) if (offRoad(x, rowZ(x, k)) > 1) gardenTree(blocks.at(x, rowZ(x, k)), rand, x, y, rowZ(x, k), 1.9);
  if (detail > 0.5) {
    for (let i = 0; i < 6; i++) {
      const x = x0 + 3 + i * 7.6;
      if (offRoad(x, rowZ(x, 2.02)) < 0.5) continue;
      bunting(new Mesher(), rand, [x, y + 7.5, rowZ(x, 2.02)], [x + 5, y + 8.5, rowZ(x + 5, 3.3)]);
      // strung from a staff on the nearest lamp to the houses across the square
      const lx = x0 + 1 + 9 * Math.round((x - x0 - 1) / 9), lz = rowZ(lx, 2.06), b = blocks.at(lx, cz);
      if (lx > x1 || offRoad(lx, lz) < 0.5) continue;
      b.rod([lx, y + 2.2, lz], [lx, y + 6.3, lz], 0.045, [0.05, 0.05, 0.052], MAT.metal);
      bunting(b, () => 0, [lx, y + 6.2, lz], [x + 5, y + 7.3, rowZ(x + 5, 3.3) + 0.1]);
    }
    for (let x = x0 + 1, n = 0; x < x1; x += 9, n++) if (offRoad(x, rowZ(x, 2.06)) > 0.5) {
      lampPost(blocks.at(x, cz), x, y, rowZ(x, 2.06));
      if (n % 3 === 1) banner(blocks.at(x, cz), x, y, rowZ(x, 2.06));
    }
  }
}

// Clip one convex solid against a plane. Closing each cut keeps both
// fracture faces visible, including the underside of a tumbling stone.
function cutStone(faces, n, offset, shade, material) {
  const sliced = [], seam = [];
  for (const [polygon, colour, mat] of faces) {
    const side = [];
    let a = polygon.at(-1), da = n.dot(a) - offset;
    for (const b of polygon) {
      const db = n.dot(b) - offset;
      if ((da < 0) !== (db < 0)) {
        const hit = a.clone().lerp(b, da / (da - db));
        if (!seam.some(p => p.distanceToSquared(hit) < 1e-14)) seam.push(hit);
        side.push(hit);
      }
      if (db < 0) side.push(b);
      a = b;
      da = db;
    }
    const ring = side.filter((p, i) => p.distanceToSquared(side[(i+1) % side.length]) > 1e-14);
    if (ring.length >= 3) sliced.push([ring, colour, mat]);
  }
  if (seam.length > 2) {
    const mid = seam.reduce((p, v) => p.add(v), new Vector3()).multiplyScalar(1 / seam.length);
    const u = seam[0].clone().sub(mid).normalize(), v = new Vector3().crossVectors(n, u).normalize();
    const angle = p => Math.atan2(p.dot(v) - mid.dot(v), p.dot(u) - mid.dot(u));
    seam.sort((a, b) => angle(a) - angle(b));
    sliced.push([seam, shade, material]);
  }
  return sliced;
}

// Offline Voronoi fracture. Shared cuts reconstruct the same weathered
// limestone cap until the wheels knock it out of its bed.
function coping(m, centre, width, height, colour, seed) {
  const first = m.count, parts = [];
  const half = width * .5, h = height * .5;
  const ring = y => [[-half,-.31],[-half,.31],[half,.31],[half,-.31]].map(([x,z]) => new Vector3(x,y,z));
  const bottom = ring(-h), top = ring(h);
  let skin = [[top, colour, MAT.dressed], [[...bottom].reverse(), tone(colour, .72), MAT.rock]];
  for (let k = 0; k < 4; k++) {
    const j = (k+1) % 4;
    skin.push([[bottom[k], bottom[j], top[j], top[k]], colour, MAT.dressed]);
  }
  for (const sign of [-1,1]) {
    const wear = .022 + .009 * Math.sin(sign * seed * 3.8);
    skin = cutStone(skin, new Vector3(sign,1,0), half+h-wear, tone(colour,1.03), MAT.dressed);
    skin = cutStone(skin, new Vector3(0,1,sign), .31+h-wear, tone(colour,1.06), MAT.dressed);
    for (const z of [-1,1])
      skin = cutStone(skin, new Vector3(sign,0,z), half+.31-wear, tone(colour,.89), MAT.dressed);
  }
  const rand = rng(Math.round((seed+190)*1777));
  const centres = Array.from({length:6}, (_, i) => new Vector3(
    half * ((i % 3 - 1) * .62 + (rand()-.5)*.48),
    h * (rand()-.5) * 1.86,
    (i < 3 ? -.139 : .139) + (rand()-.5)*.206
  ));
  for (const a of centres) {
    let piece = skin;
    for (const b of centres) if (a !== b) {
      const normal = b.clone().sub(a).normalize();
      piece = cutStone(piece, normal, .5*(a.dot(normal)+b.dot(normal)), tone(colour,.66+.20*rand()), MAT.rock);
    }
    const at = m.count;
    for (const [poly, tint, mat] of piece)
      m.face(poly.map(p => [centre+p.x, QUAY-.06+h+p.y, p.z-.3]), tint, mat);
    parts.push(['limestone', at - first, m.count - at]);
  }
  m.solid(first, 'coping', centre, QUAY-.06+h, -.3, width, height, .62);
  m.solids.at(-1).push(parts);
}
function quay(blocks, rand, detail) {
  for (let x = -164; x < 96; x += 6) {
    const z = 36, m = blocks.at(x + 3, z);
    m.push([x + 3, 0, z]);
    m.setWear(0.8, 2);
    m.box(0, -5, -2.2, 6.06, QUAY + 5 + (rand() - 0.5) * 0.06, 4.6, tone(STONE, 0.9 + rand() * 0.2), MAT.limestone);
    for (let k = -2.45; k < 3; k += 1.2) {
      const at = x + 3 + k;
      if (offRoad(at, z - .3) <= .7) continue;
      const h = .28 + rand() * .06, colour = tone(STONE, .95 + rand() * .4);
      // A plank joins the paving flush. Trim the actual edge of the
      // stone so even the outer tyres can cross the full landing.
      let left = at - .575, right = at + .575;
      for (const pier of JETTIES) {
        if (right < pier.x - 1.22 || left > pier.x + 1.22) continue;
        if (at < pier.x) right = pier.x - 1.22;
        else left = pier.x + 1.22;
      }
      if (right - left > .27)
        coping(cleared((left + right) * .5) ? nowhere() : m, (left + right) * .5 - x - 3, right - left, h, colour, at);
    }
    m.face([[-3, QUAY + 0.06, -4], [3, QUAY + 0.06, -4], [3, QUAY + 0.06, -24], [-3, QUAY + 0.06, -24]], tone(PAVE, 0.85 + rand() * 0.2), MAT.cobble);
    const g = QUAY + 0.06;
    const bollard = rand() < 0.8 ? rand() * 3 - 1.5 : null;
    if (bollard !== null && !cleared(x + 3 + bollard) && offRoad(x + 3 + bollard, z - 0.8) > 0.5) {
      const start=m.count;
      m.lathe(bollard, -0.8, [[0.2, g], [0.155, g + 0.09], [0.145, g + 0.38], [0.215, g + 0.45], [0.2, g + 0.53], [0.02, g + 0.58]], 10, tone(STONE, 1.22), MAT.dressed);
      m.solid(start,'bollard',bollard,g+.29,-.8,.4,.58,.4);
    }
    const ground = m;
    for (let slot = 0; slot < (detail > 0.5 ? 3 : 1); slot++) {
      const ix = -2.2 + slot * 2.2 + (rand() - 0.5) * 0.9, edge = -1.5 - rand() * 0.7;
      const what = rand();
      // the road runs between the gear on the edge and the tables by the houses
      const room = offRoad(x + 3 + ix, z + edge - 0.6) > 0.5, back = offRoad(x + 3 + ix, 19.4) > 2.2;
      if (what < 0.42 && !room) continue;
      const m = cleared(x + 3 + ix) && what < 0.42 ? nowhere() : ground;
      if (what < 0.14) netHeap(m, rand, ix, g, edge);
      else if (what < 0.22) creels(m, rand, ix, g, edge);
      else if (what < 0.3) crates(m, rand, ix, g, edge - 0.5);
      else if (what < 0.36) { for (let i = 0; i < 3; i++) barrel(m, rand, ix + i * 0.7 - 0.7, g, edge); }
      else if (what < 0.42) ropeCoil(m, rand, ix, g, edge + 0.4);
      else if (what < 0.7 && back) cafe(x + 3 + ix < WALLED ? new Mesher() : m, rand, ix, g, -15.6 - rand() * 1.6);
    }
    if ((x / 6) % 3 < 1 && x > -160 && offRoad(x + 3, z - 2.6) > 0.4) {
      lampPost(m, 0, g, -2.6);
      if ([-90, -18, 54].some((a) => Math.abs(a - x) < 9)) banner(m, 0, g, -2.6, 1.3);
    }
    m.pop();
  }
  buildOrgan(blocks);
  buildShed(blocks);
  // Each two-metre panel and its supporting timber bent can fail separately.
  // Use the original random draw count so the rest of town stays in place.
  let bent=-1;
  for (const j of JETTIES) {
    const m = blocks.at(j.x, 60);
    m.setWear(0.7, 2);
    const surface=z=>1.11+(QUAY+.06-1.11)*Math.max(0,(42-z)/6);
    for (let z=36;z<36+j.len;z+=2) {
      if(z%6===0){
        --bent;
        const at=z+Math.min(3,(36+j.len-z)*.5), h=surface(at);
        for(const s of [-1,1]){
          const first=m.count, x=j.x+s*1.19;
          m.box(x,-4,at,.225,h+4.89,.225,[.15,.087,.042],MAT.wood);
          for(const y of [h+.18,h+.74])m.box(x,y,at,.24,.06,.24,[.065,.059,.051],MAT.metal);
          m.box(x,h+.89,at,.247,.033,.247,[.32,.20,.09],MAT.wood);
          m.solid(first,'pile',x,h+.29,at,.24,1.28,.24,0,bent);
        }
      }
      const first=m.count, colour=tone([.30,.208,.132],.8+rand()*.4);
      const slope=(surface(z+2)-surface(z))*.5;
      const timber=(x,d,width,depth,top,height,paint)=>{
        const at=m.count;
        m.box(j.x+x,top-height,z+d,width,height,depth,paint,MAT.wood,{bottom:true});
        for(let k=at;k<m.count;k++){
          m.pos[k*3+1]+=surface(z)+slope*(m.pos[k*3+2]-z);
          if(m.nrm[k*4+1] && slope!==0){
            const ny=m.nrm[k*4+1]/Math.hypot(1,slope);
            m.nrm[k*4+1]=Math.round(ny);
            m.nrm[k*4+2]=Math.round(-slope*ny);
          }
        }
      };
      for(const side of [-1,1])timber(side*.86,1,.15,2,-.086,.19,[.126,.069,.033]);
      for(let i=0;i<8;i++){
        const d=(i+.5)*.25;
        timber(0,d,2.4,.242,0,.086,tone(colour,.94+.105*Math.sin(i*73+z*15)));
        for(const side of [-1,1])m.box(j.x+side*.86,surface(z+d)-.001,z+d,.034,.006,.034,[.085,.076,.065],MAT.metal);
      }
      m.solid(first,'deck',j.x,surface(z+1)-.043,z+1,2.4,.086,2,0,bent);
      m.solids.at(-1).push(slope);
    }
  }
  blocks.at(0, 0).setWear(0.4, 8);
}
export const JETTIES = [{ x: -128, len: 44 }, { x: -84, len: 52 }, { x: -34, len: 46 }, { x: 22, len: 40 }];

/** Squared stone along the top, a skirt of tipped rubble, and the round foot of the lighthouse. */
function breakwater(blocks, rand) {
  const pts = BREAKWATER;
  for (let i = 0; i < pts.length - 1; i++) {
    const [ax, az] = pts[i], [bx, bz] = pts[i + 1], len = Math.hypot(bx - ax, bz - az), rot = -Math.atan2(bz - az, bx - ax);
    const parts = Math.ceil(len / 6);
    for (let p = 0; p < parts; p++) {
      const f = (p + 0.5) / parts, cx = lerp(ax, bx, f), cz = lerp(az, bz, f), m = blocks.at(cx, cz);
      m.push([cx, 0, cz], rot);
      m.setWear(0.8, 3);
      // never higher than the road that runs up onto it
      let top = 9.2;
      for (const o of [-4, 0, 4]) for (const w of [-4.6, 0, 4.6]) { const q = nearest(cx + ((bx - ax) * o - (bz - az) * w) / len, cz + ((bz - az) * o + (bx - ax) * w) / len); if (q) top = Math.min(top, 6 + roadAt(q.s).y - 0.06); }
      m.box(0, -6, 0, len / parts + 1.6, top - rand() * 0.04, 9.6, tone(STONE, 0.95 + rand() * 0.15), MAT.limestone);
      // sea wall on the outer side
      const sx = cx + ((bz - az) / len) * 4.2, sz = cz - ((bx - ax) / len) * 4.2;
      if (roomFor(sx, sz, rot, len / parts + 1.5, 0.9) > 0.1) {
        const start=m.count;
        m.box(0, 3.1, -4.2, len / parts + 1.5, 1.25, 0.9, tone(STONE, 1 + rand() * 0.2), MAT.stone);
        m.solid(start,'wall',0,3.725,-4.2,len/parts+1.5,1.25,.9);
      }
      if (p % 3 === 1) lampPost(m, 0, 3.2, offRoad(cx + Math.sin(rot) * 4.2, cz + Math.cos(rot) * 4.2) > 0.25 ? 4.2 : 4.6);
      for (let k = 0; k < 15; k++) {
        const s = 1.3 + rand() * 1.9, side = k % 4 === 0 ? 1 : -1;
        boulder(m, rand, (rand() - 0.5) * 7, side < 0 ? -1.2 + rand() * 1.9 : -0.35 + rand() * 0.7, side * (5.6 + rand() * (side < 0 ? 4.4 : 1.1)), s);
      }
      m.pop();
    }
  }
  // where the road swings wide of the sea wall, a face of stone and its parapet carry on round to the head
  const bend = [[57.7, 147.2], [53.3, 150.4], [48.2, 153.5]];
  for (let i = 0; i < 2; i++) {
    const [ax, az] = bend[i], [bx, bz] = bend[i + 1], len = Math.hypot(bx - ax, bz - az), m = blocks.at((ax + bx) / 2, (az + bz) / 2);
    m.push([(ax + bx) / 2, 0, (az + bz) / 2], -Math.atan2(bz - az, bx - ax));
    m.setWear(0.8, 3);
    m.box(0, -6, 0.35, len + 0.7, 9.08, 1.7, STONE, MAT.limestone);
    const start = m.count, h = i ? 0.52 : 1.25;
    m.box(0, 3.04, -0.2, len + 0.4, h, 0.7, tone(STONE, 1.08), i ? MAT.dressed : MAT.stone);
    m.solid(start, 'wall', 0, 3.04 + h / 2, -0.2, len + 0.4, h, 0.7);
    m.pop();
  }
  // the round head: an open terrace of worn blocks, a kerb to sit on, the sea on three sides
  const { x, z, r: R } = MOLE, m = blocks.at(x, z);
  m.setWear(0.7, 4);
  m.lathe(x, z, [[R + 1.4, -6], [R + 0.2, 3.1], [R, 3.1]], 40, tone(STONE, 1.05), MAT.stone);
  for (let k = 0; k < 40; k++) {
    const a = (k / 40) * 6.2832, b = ((k + 1) / 40) * 6.2832;
    m.face([[x, 3.1, z], [x + Math.cos(b) * R, 3.1, z + Math.sin(b) * R], [x + Math.cos(a) * R, 3.1, z + Math.sin(a) * R]], tone(STONE, 0.45), MAT.rock);
  }
  for (let gz = -R + 0.8, row = 0; gz <= R - 0.8; gz += 1.24, row++) {
    for (let gx = -R + 0.6 + (row % 2) * 0.9 + rand() * 0.3; gx <= R - 0.6;) {
      const w = 1.3 + rand() * 0.9, cx = gx + w / 2;
      if (Math.hypot(Math.abs(cx) + w * 0.3, Math.abs(gz) + 0.4) < R - 0.8 && offRoad(x + cx, z + gz) > 0.1) m.box(x + cx, 3.02, z + gz, w - 0.045, 0.21 + rand() * 0.03, 1.2, tone(STONE, 0.7 + rand() * 0.35), MAT.dressed);
      gx += w;
    }
  }
  const n = Math.round(R * 3.7);
  for (let k = 0; k < n; k++) {
    const a = (k / n) * 6.2832, cx = x + Math.cos(a) * (R - 0.35), cz = z + Math.sin(a) * (R - 0.35);
    if (offRoad(cx, cz) < 0.8 && cx > x) continue;
    m.push([cx, 0, cz], -a);
    const start=m.count;
    m.box(0, 3.0, 0, 0.8, 0.5 + rand() * 0.05, (6.2832 * R) / n - 0.05, tone(STONE, 0.95 + rand() * 0.3), MAT.dressed);
    m.solid(start,'wall',0,3.26,0,.8,.52,(6.2832*R)/n-.05);
    m.pop();
  }
  for (let k = 0; k < 110; k++) {
    const a = rand() * 6.283, r = R + 1.8 + rand() * 4.6;
    boulder(m, rand, x + Math.cos(a) * r, -1.6 + rand() * 2.2, z + Math.sin(a) * r, 1.4 + rand() * 2);
  }
}

/** Houses along the top of the rocky point, strung out among the pines. */
function headland(blocks, rand, take, detail) {
  for (let i = 0; i < 30; i++) {
    const x = -292 + (i % 10) * 12.5 + rand() * 5, z = [92, 58, 74][(i / 10) | 0] + (rand() - 0.5) * 16 - smoothstep(-200, -170, x) * 30;
    if (inland(x, z) < 15 || here.some(([a, b]) => Math.hypot(a - x, b - z) < 10)) continue;
    // only where the ground is level enough to carry a house
    const y = groundHeight(x, z);
    if ([[6, 0], [-6, 0], [0, 6], [0, -6], [5, 5], [-5, 5]].some(([a, b]) => Math.abs(groundHeight(x + a, z + b) - y) > 2.6)) continue;
    here.push([x, z]);
    house(blocks.at(x, z), rand, {
      x, y: y - 0.4, z, rot: (rand() - 0.5) * 0.7, w: 8 + rand() * 4, d: 7.5 + rand() * 2, floors: 2 + ((rand() * 2) | 0),
      wall: tone(pick(rand, WALLS), 0.95), roof: pick(rand, ROOFS), detail: detail * 0.5, deep: 8, arbour: i % 2 === 0,
    });
    take(x, z, 9);
  }
}

/** What has come down from the cliffs: blocks of every size lying in the surf along the open coast. */
function fallenRocks(blocks, rand, detail) {
  for (const [x0, x1] of [[-345, -146], [352, 470]]) {
    for (let x = x0; x < x1;) {
      const s = (shoreZ(x + 1) - shoreZ(x - 1)) / 2, n = Math.sqrt(1 + s * s), z = shoreZ(x);
      x += (1.6 + rand() * 2.2) / n / Math.max(detail, 0.5);
      // nothing where the quay begins
      if (x > -153 && x < 0) continue;
      const bite = cove(x, z);
      for (let k = 0; k < 3; k++) {
        const size = 1 + Math.pow(rand(), 2.6) * 5.2, off = -bite + (rand() - 0.4) * 6.5;
        const px = x - (s / n) * off + (rand() - 0.5) * 2, py = -0.5 - size * 0.12 + rand() * 0.9, pz = z + off / n;
        // none half buried in the level ground beside the beach; the draws are spent all the same
        if (x > 340 && x < 420 && groundHeight(px, pz) > 0.7) for (let i = 0; i < 49; i++) rand();
        else boulder(blocks.at(x, z), rand, px, py, pz, size);
      }
    }
  }
}

/** A slab of limestone on two blocks, for looking at the sea from. */
function bench(m, x, y, z) {
  const first = m.count;
  for (const s of [-0.6, 0.6]) m.box(x + s, y - 0.05, z, 0.24, 0.43, 0.4, tone(STONE, 1.1), MAT.dressed);
  m.box(x, y + 0.38, z, 1.8, 0.11, 0.46, tone(STONE, 1.28), MAT.dressed, { bottom: true });
  m.solid(first, 'wall', x, y + 0.245, z, 1.8, 0.49, 0.46);
}

/** The beach: straw and white umbrellas on the shingle, a promenade with palms and hotels behind it, villas on the slope above. */
function seafront(blocks, rand, take, detail) {
  const WHITE = [0.7, 0.68, 0.62], STRAW = [0.25, 0.19, 0.12];
  const COLORS = [[STRAW, STRAW], [WHITE, WHITE], [STRAW, STRAW], [[0.62, 0.55, 0.42], WHITE], [STRAW, STRAW], [[0.1, 0.24, 0.36], WHITE]];
  const umbrellas = [];
  let club = 0;
  for (let x = 126; x < 312; x += 34, club++) {
    const colors = COLORS[club % COLORS.length];
    for (let row = 0; row < 5; row++) {
      for (let i = 0; i < 8; i++) {
        // set down where there was room, not in ranks; only the line along the water holds
        const ux = x + i * 3.4 + (row % 2) * 1.2 + (rand() - 0.5) * 0.95;
        const slope = (shoreZ(ux + 3) - shoreZ(ux - 3)) / 6, d = 9.5 + row * 3.9 + (rand() - 0.5) * (row ? 1.5 : 0.3);
        const uz = shoreZ(ux) - d * Math.sqrt(1 + slope * slope);
        if (rand() < 0.06 || (d>24 && (Math.abs(ux-143)<3.6 || Math.abs(ux-275)<3.6))) continue;
        umbrellas.push([ux, groundHeight(ux, uz), uz, rand() * 6.28, colors]);
      }
    }
  }
  for (const [x, y, z, a, [c1, c2]] of umbrellas) {
    const m = blocks.at(x, z);
    m.setWear(0.2, 2);
    const parasol=m.count;
    const straw = c1 === STRAW, r = straw ? 1.38 : 1.3, n = 8;
    m.rod([x, y - 0.2, z], [x, y + 2.25, z], straw ? 0.09 : 0.06, straw ? [0.3, 0.2, 0.11] : [0.6, 0.58, 0.5], straw ? MAT.wood : MAT.paint);
    if (straw) for (let i = 0; i < 10; i++) {
      // reed tied to a pole in two tiers, its ends hanging ragged
      const p = a + i * 0.62832, q = p + 0.62832, at = (t, k, h) => [x + Math.cos(t) * k, y + h, z + Math.sin(t) * k];
      const lip = (t) => 1.72 + 0.09 * Math.sin(t * 7 + x), shade = tone(STRAW, 0.82 + 0.3 * Math.abs(Math.sin(i * 2.7 + z)));
      m.face([at(q, r, lip(q)), at(p, r, lip(p)), at(p, 0.3, 2.42), at(q, 0.3, 2.42)], shade, MAT.cloth);
      m.face([at(q, 0.5, 2.27), at(p, 0.5, 2.27), [x, y + 2.72, z]], tone(shade, 1.12), MAT.cloth);
    }
    else for (let i = 0; i < n; i++) {
      const p = a + (i / n) * 6.2832, q = a + ((i + 1) / n) * 6.2832;
      m.face([[x + Math.cos(q) * r, y + 1.95, z + Math.sin(q) * r], [x + Math.cos(p) * r, y + 1.95, z + Math.sin(p) * r], [x, y + 2.45, z]], i % 2 ? c1 : c2, MAT.cloth);
    }
    m.solid(parasol,'parasol',x,y+1.06,z,.124,2.4,.124);
    for (const s of [-0.85, 0.85]) {
      const chair=m.count;
      m.push([x + s, y + 0.02, z + 0.3], 0.04 * s);
      const bed = c1 === STRAW ? [0.63, 0.6, 0.53] : c1 === WHITE ? [0.5, 0.56, 0.58] : [0.66, 0.64, 0.58];
      m.box(0, 0.22, 0.2, 0.62, 0.1, 1.35, bed, MAT.cloth);
      m.face([[-0.31, 0.32, -0.46], [0.31, 0.32, -0.46], [0.31, 0.78, -0.95], [-0.31, 0.78, -0.95]], bed, MAT.cloth);
      for(const u of [-.26,.26])for(const v of [-.38,.72])
        m.box(u,-.045,v,.042,.28,.055,[.54,.49,.39],MAT.wood);
      m.solid(chair,'lounger',0,.31,-.035,.62,.73,1.82);
      m.pop();
    }
  }
  // promenade wall, paving and palms
  for (let x = 104; x < 338; x += 5) {
    const at = (q, d) => { const s = (shoreZ(q + 3) - shoreZ(q - 3)) / 6; return shoreZ(q) - d * Math.sqrt(1 + s * s); };
    const za = at(x, 34), zb = at(x + 5, 34), m = blocks.at(x + 2.5, (za + zb) / 2), y = QUAY + 1.45;
    if (roomFor(x + 2.5, (za + zb) / 2 - 2.5, 0, 6, 6) < 0.3) continue;
    m.setWear(0.5, 4);
    m.push([x + 2.5, 0, (za + zb) / 2], -Math.atan2(zb - za, 5));
    const len = Math.hypot(5, zb - za) + 0.15;
    const start=m.count;
    m.box(0, -1, 0, len, y + 1.85, 0.6, tone(STONE, 1 + rand() * 0.2), MAT.stone);
    m.solid(start,'wall',0,y-.5,0,len,2.7,.6);
    m.face([[-len / 2, y + 0.25, -0.3], [len / 2, y + 0.25, -0.3], [len / 2, y + 0.25, -10], [-len / 2, y + 0.25, -10]], tone(PAVE, 1 + rand() * 0.1), MAT.cobble);
    if ((x / 5) % 3 < 1 && detail > 0.5) lampPost(m, 0, y + 0.25, -1.2);
    else if ((x / 5) % 3 < 2 && groundHeight(x + 2.5, (za + zb) / 2 - 1.05) < y + 0.3) bench(m, 0, y + 0.25, -1.05);
    m.pop();
  }
  for (let x = 112; x < 330; x += 13.5 + rand() * 6) {
    const s = (shoreZ(x + 3) - shoreZ(x - 3)) / 6, n = Math.sqrt(1 + s * s), z = shoreZ(x) - 54 * n;
    if (rand() < 0.14 || roomFor(x, z, -Math.atan(s), 15, 11) < 1.6) continue;
    const y = groundHeight(x, z + 5);
    house(blocks.at(x, z), rand, {
      x, y: y - 0.3, z, rot: -Math.atan(s), w: 10 + rand() * 5, d: 9 + rand() * 2, floors: 2 + ((rand() * 2.3) | 0),
      wall: tone(pick(rand, WALLS), 1), roof: pick(rand, ROOFS), detail, shop: rand() < 0.5, rich: true,
    });
    take(x, z, 11);
  }
  // villas scattered up the hillside, thinner the higher they go
  let placed = 0;
  for (let tries = 0; tries < 2600 && placed < 50; tries++) {
    const x = 112 + rand() * 250, d = 76 + Math.pow(rand(), 1.5) * 220;
    const s = (shoreZ(x + 3) - shoreZ(x - 3)) / 6, z = shoreZ(x) - d * Math.sqrt(1 + Math.min(1, s * s));
    if (fbm2(x * 0.02, z * 0.02, 2) < 0.44 || taken(x, z) || offRoad(x, z) < 10.5) continue;
    const y = groundHeight(x, z + 4);
    if ([[7, 0], [-7, 0], [0, 6], [0, -6], [6, 6], [-6, 6]].some(([a, b]) => Math.abs(groundHeight(x + a, z + b) - y) > 3.4)) continue;
    house(blocks.at(x, z), rand, {
      x, y: y - 0.3, z, rot: -Math.atan(s) + (rand() - 0.5) * 0.6, w: 8 + rand() * 6, d: 7.5 + rand() * 2.5, floors: 2 + ((rand() * 2) | 0),
      wall: tone(pick(rand, WALLS), 1), roof: pick(rand, ROOFS), detail: detail * 0.4, bury: 1, deep: 10, arbour: placed % 5 < 3,
    });
    take(x, z, 10);
    here.push([x, z]);
    placed++;
  }
  return { umbrellas: umbrellas.map(([x, y, z]) => [x, y, z]) };
}
const here = [];
const taken = (x, z) => here.some(([a, b]) => (a - x) ** 2 + (b - z) ** 2 < 420);
