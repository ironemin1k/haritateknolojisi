// The shape of the land, as plain functions: where the shore runs, how high the ground is, what is paved.
// Metres. x east, z south (to the sea), y up. The quay is near z = 36, the beach to the east, a rocky headland west.
import { smoothstep, lerp, clamp, fbm2, noise2 } from '../core/math.js';
import { nearest, roadAt, inTunnel, AT } from '../road/path.js';
import { fieldHeight } from '../road/hills.js';
import { valleyFloor } from '../road/valle.js';
import { passGround } from '../road/pass.js';
import { woodHeight } from './bosco.js';
import { townBed } from '../road/borgo.js';

export const QUAY = 2.6;
export const LIGHTHOUSE = { x: 37, z: 139 };
/** The round head of the breakwater: the lighthouse stands on its harbour side, the road ends on the other. */
export const MOLE = { x: 27, z: 153, r: 21 };
/** Centre line of the breakwater, from the east end of the quay out to the lighthouse. */
export const BREAKWATER = [[96, 34], [106, 62], [104, 92], [88, 120], [62, 141], [31, 152]];

// ---------- the town's terraces: rows of houses step up the hill, each with a street along its sea side
/** Ground level of each row, quay first. */
export const LEVELS = [2.6, 6.2, 11.8, 17.8, 24.0, 30.4, 36.8, 43.2, 49.6, 56.0, 62.0, 67.6, 73.0, 78.0];
export const ROWS = 12;
/** Share of each row's depth that is street; the houses stand on the rest. */
export const STREET = 0.3;
const bend = (x) => 13 * Math.sin(x / 59 + 0.9) + 6 * Math.sin(x / 26 + 2.1);
/** Depth of a row at this x: they crowd together and open out along the slope. */
export const rowPitch = (x) => 14.6 - 0.13 * bend(x);
export const rowZ = (x, k) => 21 - k * rowPitch(x);
export const rowAt = (x, z) => (21 - z) / rowPitch(x);
export const rowTilt = (x, k) => -Math.atan((rowZ(x + 1, k) - rowZ(x - 1, k)) / 2);
/** Open places: the market square, and the terrace the church stands on. In x and rows. */
export const SQUARE = { x0: -10, x1: 36, k0: 2, k1: 4, level: LEVELS[2] };
export const CHURCH = { x0: -62, x1: -30, k0: 4, k1: 6, level: LEVELS[4] };
const inPlace = (p, x, k) => x > p.x0 && x < p.x1 && k >= p.k0 && k < p.k1;
export function rowLevel(x, k) {
  if (k < 0) return QUAY;
  for (const p of [SQUARE, CHURCH]) if (inPlace(p, x, k)) return p.level;
  const i = Math.min(LEVELS.length - 1, Math.floor(k));
  return LEVELS[i] + (i > 1 ? 0.7 * Math.sin(x / 31 + i * 1.7) : 0);
}
/** How much of this spot belongs to the terraced town, 0..1. */
export const townness = (x, z) => {
  const k = rowAt(x, z);
  return smoothstep(-159, -148, x) * (1 - smoothstep(106, 124, x)) * (1 - smoothstep(12.3, 13.4, k));
};

const bump = (x, a, b, c, d) => smoothstep(a, b, x) * (1 - smoothstep(c, d, x));

/** z of the waterline at this x. */
export function shoreZ(x) {
  let z = 36;
  z += 124 * bump(x, -322, -262, -212, -158);
  z += 92 * Math.pow(smoothstep(92, 345, x), 1.15);
  if (x < -320) z -= 50 * smoothstep(-320, -420, x);
  // capes one behind the other down the coast, each paler than the last
  z += 250 * bump(x, -900, -760, -700, -600) + 420 * bump(x, -2100, -1800, -1650, -1400) + 800 * bump(x, -4600, -3900, -3600, -3000);
  // the cape the road tunnels through, the big headland it starts on, and one more far behind
  z += 85 * bump(x, 420, 545, 625, 770) + 430 * bump(x, 880, 1190, 1440, 1830) + 800 * bump(x, 2150, 2700, 3000, 3600);
  if (x < -160 || x > 96) {
    const w = smoothstep(-160, -200, x) + smoothstep(330, 420, x);
    z += (fbm2(x * 0.021 + 3.1, 0.7, 4) - 0.5) * 46 * Math.min(1, w) + (noise2(x * 0.11, 5.2) - 0.5) * 7 * Math.min(1, w);
  }
  return z;
}

/** Roughly how far inland (positive) or out to sea (negative). */
export function inland(x, z) {
  const e = 4;
  const z0 = shoreZ(x), slope = (shoreZ(x + e) - shoreZ(x - e)) / (2 * e);
  return (z0 - z) / Math.sqrt(1 + Math.min(slope * slope, 9));
}

const beachness = (x) => smoothstep(100, 116, x) * (1 - smoothstep(322, 372, x));
export const isBeach = (x, z) => beachness(x) > 0.5 && inland(x, z) < 34;

/** 0 in the town, 1 on open hillside. */
export function wildness(x, z) {
  const d = inland(x, z);
  const west = smoothstep(-140, -166, x), east = smoothstep(104, 138, x);
  const k = rowAt(x, z);
  const top = 10.6 - 2.8 * (1 - smoothstep(-64, -46, x)), up = smoothstep(top, top + 2.4, k + (fbm2(x * 0.03, z * 0.03, 3) - 0.5) * 5);
  // the rock the road has been built out on is as wild as the rest of the coast
  return d < 0 ? (x > 380 ? 1 : 0) : clamp(Math.max(west, east, up));
}

/** Metres the sea has bitten into the cliffs here: narrow gullies between buttresses. */
export function cove(x, z) {
  const rib = Math.abs(fbm2(x * 0.024 + 21, z * 0.024 + 8, 3) * 2 - 1);
  return 13 * (1 - smoothstep(0.02, 0.24, rib)) + 5 * (1 - smoothstep(0.05, 0.3, Math.abs(noise2(x * 0.085 + 4, z * 0.085) * 2 - 1)));
}
export const rockCoast = (x) => clamp(smoothstep(-150, -176, x) + smoothstep(345, 400, x));

/** Height of the cliff tops along the road's coast, east of the beach. */
const shelf = (x) => 17 + 13 * smoothstep(380, 450, x) + 14 * smoothstep(440, 560, x) + 12 * smoothstep(760, 1200, x);

/** The ground as it would be without the road. */
function wildHeight(x, z, watershed) {
  // Inland ridges follow long watersheds. Projecting every indentation in
  // the shoreline all the way inland produced tall, blade-thin escarpments.
  let d = inland(x, z);
  if(watershed && z< -190){
    const range=103+47*Math.sin(x*.0032)+168*(fbm2(x*.0025+5,z*.0022,3)-.5);
    // Leave the established villa terrace and its planting exclusions in
    // place. Its north edge is farther inland than the rest of the harbour.
    const terrace=smoothstep(15,100,x)*smoothstep(485,375,x);
    d=lerp(d,range-z,smoothstep(-190-87*terrace,-326,z));
  }
  const beach = beachness(x);
  const head = bump(x, -330, -268, -196, -150);
  const town = 1 - smoothstep(-146, -168, x) - 0;
  const rocky = clamp(smoothstep(-150, -176, x) + smoothstep(345, 400, x));

  // under water: a shelf that falls away
  if (d < 0) {
    const sandy = -0.055 * -d - 0.3;
    const quay = -3.4 - Math.max(0, -d - 10) * 0.05;
    const rock = -Math.min(34, 0.9 + -d * 0.5) + (fbm2(x * 0.09, z * 0.09, 3) - 0.5) * 2.4;
    let y = lerp(quay, sandy, beach);
    y = lerp(y, rock, rocky);
    return Math.max(y, -40 - 0 * town);
  }

  // the hill behind the harbour: a strip of quay, then up
  const warp = (fbm2(x * 0.011 + 7, z * 0.011 + 2, 4) - 0.5);
  const ramp = Math.max(0, d - 17);
  let y = QUAY + 0.43 * ramp * smoothstep(0, 26, ramp) - 0.0004 * Math.min(ramp, 240) ** 2 * 0.9;
  y += warp * 26 * smoothstep(60, 260, d);
  y += 62 * smoothstep(210, 700, d) * (0.75 + 0.9 * warp);
  // ridges and gullies on the mountain behind
  const far = smoothstep(420, 2300, d);
  if (far > 0) {
    const n = fbm2(x * 0.00095 + 1.3, z * 0.00095 + 8.1, 3) * 2 - 1, r = 1 - Math.sqrt(n * n + 0.006);
    const m = fbm2(x * 0.0031 + 4.4, z * 0.0031 + 2.7, 4) * 2 - 1, spur = 1 - Math.sqrt(m * m + 0.004);
    y += far * (46 + 235 * r * r + 62 * (spur - 0.6) + 26 * (fbm2(x * 0.011 + 8, z * 0.011 + 3, 3) - 0.5));
  }
  // beach: sand rising to a low promenade wall
  if (beach > 0) {
    const sand = d < 32 ? -0.15 + d * 0.085 : QUAY + 1.5 + Math.max(0, d - 34) * 0.3 * smoothstep(34, 70, d);
    const b = d < 32 ? sand : lerp(sand, y, smoothstep(40, 110, d));
    y = lerp(y, b, beach);
  }
  // headland and the open coast: cliffs
  const coastOpen = Math.max(head, rocky);
  if (coastOpen > 0) {
    const crag = (fbm2(x * 0.05 + 11, z * 0.05 + 4, 4) - 0.5);
    const high = shelf(x);
    let top = lerp(x > 340 ? high : 17 + 13 * head, y + 9 + Math.max(0, high - 17) * (1 - smoothstep(200, 420, d)), smoothstep(26, 120, d)) + crag * 9;
    // the spur of rock the tunnel goes through
    if (x > 520 && x < 710) top += 40 * Math.exp(-(((x - 615) / 49) ** 4)) * smoothstep(4, 30, d);
    const bite = cove(x, z), in1 = d - bite;
    const edge = clamp(in1 / (9 + 7 * (crag + 0.5)));
    let cliff = top * (1 - (1 - edge) ** 2.2) + smoothstep(8, 60, in1) * 5 - bite * 0.35 * smoothstep(60, 12, d);
    // harder beds stand out as ledges, dipping along the coast
    const q = (cliff + x * 0.11 + z * 0.05 + (crag + 0.5) * 5) / 5.2, f = q - Math.floor(q);
    cliff += (smoothstep(0.3, 1, f) - f) * 5.2 * 0.7 * (1 - smoothstep(24, 46, d)) * edge;
    y = lerp(y, in1 < 0 ? Math.max(in1 * 0.3, -1.8) : Math.max(cliff, 0.2), coastOpen);
  }
  const tw = townness(x, z);
  if (tw > 0) {
    const k = rowAt(x, z), i = Math.floor(k), f = k - i;
    const here = rowLevel(x, k);
    const t = f > 0.95 ? lerp(here, rowLevel(x, i + 1.001), smoothstep(0.95, 1, f)) : here;
    y = lerp(y, t, tw);
  }
  // vineyard terraces on the slopes round the town
  const terr = wildness(x, z) * smoothstep(30, 60, d) * (1 - smoothstep(320, 520, d)) * (1 - head) * (1 - smoothstep(330, 420, Math.abs(x)));
  if (terr > 0.02) {
    const patch = smoothstep(0.47, 0.56, fbm2(x * 0.013 + 5, z * 0.013 + 1, 3));
    const step = 3.1, off = 2.2 * noise2(x * 0.02, z * 0.02), q = (y + off) / step, f = q - Math.floor(q);
    y = lerp(y, (Math.floor(q) + smoothstep(0.72, 1, f)) * step - off, terr * 0.85 * patch);
  }
  // A saddle behind the tunnel keeps the harbour in view from Terrazza.
  // Preserve the cliff and the rock cover over both tunnel mouths.
  if (x>410 && x<770 && z>-145 && z<148) {
    const ridge = smoothstep(410,535,x)*smoothstep(770,662,x)*
                  smoothstep(-145,-28,z)*smoothstep(148,99,z);
    const cap = 53 + .08*(x-585) + 4*(noise2(.032*x,.026*z)-.5);
    y = lerp(y, Math.min(y, cap+.09*(y-cap)), ridge);
  }
  return y;
}

const road = {};
/**
 * The ground, cut and filled for the road: on its sea side it falls away steeply from the wall, on its hill side the rock
 * has been cut back, and inside the tunnel the hill stays whole (the shader opens the hole).
 */
// The port's seeded planting plan still evaluates candidates against the
// original slope. Changes to the mountains must not relocate waterfront palms.
export function originalLand(x,z,watershed=false){
  return townBed(x,z,woodHeight(x,z,passGround(x,z,coastHeight(x,z,watershed))));
}
// Low Dalmatian islets and skerries: the pale backs of tilted limestone beds, a few metres of bare splash belt and
// macchia above it. Centre, half length, half width, crown and turn. The signed distance to the waterline shapes the
// rock and the breaking waves alike, including the shallow reef between them.
const stacks=[
  [954,556,48,26,21,-.44],[971,545,22,22,15,-.17],[923,576,33,18,12,.23],
  [900,588,24,13,5,.25],[863,614,38,23,15,.34],[846,630,21,15,8,-.42],
  [1006,523,18,10,3.4,-.68],[1024,510,11,7,1.5,.12],
  [961,580,15,10,7,.13],[943,533,12,8,6,-.28],[918,550,9,6,1.9,.18],
  [1008,593,21,16,12,-.34],[1004,647,20,17,13,.34],
  [998,592,13,9,10,.27],[1022,600,11,8,5,.36],[986,606,9,8,3.6,-.39],
  [1017,654,11,8,7,-.56],[990,643,11,8,6,.6],[1024,640,9,7,3,-.42],
  [993,656,13,15,8,-.44],[1017,582,13,9,5,.27],
  [1022,661,9,8,2.1,.42],[987,581,10,5,1.7,.16],[884,635,14,8,2.8,.23],
  [743,287,28,13,8,.69],[766,306,15,9,4.4,.18],[728,275,17,12,2.6,.62]
];
// Two groups in the mouth of the bay: a wooded islet with its outliers in the east, a longer one in the west.
const islands=[
  [517,562,79,53,24,.24],[568,593,46,38,18,-.34],[612,569,24,16,7,-.61],
  [476,552,42,21,9,.13],[459,505,12,9,3.6,.23],[434,529,10,7,1.9,-.51],
  [-499,585,127,65,26,-.27],[-565,560,59,42,21,.45],[-397,621,51,44,14,.25],
  [-529,506,25,17,6,.71],[-610,531,39,20,8,.25],
  [455,598,11,6,1.8,.4],[-648,628,14,8,2.6,.5],[-362,650,12,7,2.2,-.3],[-425,528,12,6,1.6,.2]
];
/** Rounded cushions of macchia: 0 between them, 1 on top. The ground shader reads the same cells. */
function cushion(x,z){
  const u=x/3.4,v=z/3.4,a=Math.floor(u),b=Math.floor(v);
  let top=0;
  for(let j=-1;j<2;j++)for(let i=-1;i<2;i++){
    let h=(Math.imul(a+i,374761393)+Math.imul(b+j,668265263))>>>0;
    h=Math.imul(h^h>>>13,1274126177)>>>0;h=(h^h>>>16)>>>0;
    const p=u-a-i-.15-.7*(h&255)/255,q=v-b-j-.15-.7*(h>>>8&255)/255,r=.42+.36*(h>>>16&255)/255;
    top=Math.max(top,1-(p*p+q*q)/(r*r));
  }
  return Math.sqrt(top);
}
/** Rock `edge` metres from the waterline (negative inland). `dip` is the height of the bedding plane through here. */
function skerry(x,z,edge,half,crown,dip){
  const q=-edge,s=q/half;
  // the splash belt climbs gently, or in a low cliff where the open sea has cut the beds
  const cut=smoothstep(.53,.74,noise2(x*.021+3,z*.024+11));
  const belt=Math.min(crown*.72,1.7+2.4*noise2(x*.047+7,z*.051)+4.6*cut);
  let y=-.5+belt*smoothstep(-1.6,6.2-2.6*cut,q)+Math.max(0,crown-belt)*smoothstep(.05,1.02,s);
  const green=smoothstep(3.9,6.6,y+7*(fbm2(x*.031+5,z*.029,3)-.5))*smoothstep(5,11,q)*smoothstep(.27,.4,noise2(x*.071+2,z*.077));
  // the beds thicken and thin, and a joint shifts them now and then
  dip+=5.2*(noise2(x*.027,z*.031)-.5)+1.5*(noise2(x*.093,z*.089)-.5);
  const amount=smoothstep(.3,4.2,q)*(.66+.66*noise2(x*.039+21,z*.043))*(1-.6*green);
  for(const [thick,share] of [[3.9,.68],[1.6,.46]]){
    const t=(y+dip)/thick,f=t-Math.floor(t);
    y+=(smoothstep(.62,.92,f)-f)*thick*share*amount;
  }
  y+=1.5*cushion(x,z)*green;
  return y-.36*Math.max(0,edge);
}
/** Joints across the beds open into narrow inlets at the waterline. */
const joint=(x,z,edge)=>4.2*smoothstep(.085,.01,Math.abs(noise2(x*.05+.034*z+9,z*.031-.02*x)-.5))*smoothstep(10,3,Math.abs(edge));
const joined=(a,b)=>{const k=Math.max(0,3-Math.abs(a-b));return Math.max(a,b)+k*k/12;};
function islandBed(x,z){
  if(z<456||z>710||x< -695||x>650||(x> -282 && x<401))return null;
  const fold=fbm2(x*.022+36,z*.019,4)-.5;
  const grit=noise2(x*.104,z*.125)-.5;
  let distance=Infinity,height=-Infinity;
  for(const [cx,cz,a,b,h,tilt] of islands){
    if(Math.abs(x-cx)>a+50||Math.abs(z-cz)>a+50)continue;
    const u=(x-cx+tilt*(z-cz))/a,v=(z-cz-tilt*(x-cx))/b;
    const coast=Math.hypot(u,v)+fold*.31+grit*.059;
    let off=(coast-1)*Math.min(a,b)+5*(noise2(x*.052+13,z*.057)-.5);
    off+=joint(x,z,off);
    distance=Math.min(distance,off);
    const y=skerry(x,z,off,Math.min(a,b),h*(.92+.16*u+.3*fold),.18*x+.29*z);
    height=height>-99?joined(height,y):y;
  }
  return distance<29?{distance,height:lerp(-45,height,smoothstep(29,10,distance))}:null;
}
/** The sea cave in the face towards the coast road: a flooded cleft, its roof is a mesh of its own. */
export const spilja={x:985,z:552,half:3.3,back:976};
export function stackBed(x,z,whole=false){
  if(x<652)return islandBed(x,z);
  if(x>1090 || z<205 || z>706)return null;
  let distance=Infinity,height=-Infinity;
  const shift=(noise2(x*.071,z*.067)-.5)*6.7;
  const seam=(noise2(x*.18,z*.21)-.5)*2.8;
  const fracture=shift+seam;
  for(const [a,b,w,d,rise,shear] of stacks){
    const u=x-a+(z-b)*shear, v=z-b-(x-a)*shear;
    if(Math.abs(u)>w+42 || Math.abs(v)>d+42)continue;
    let edge=(Math.hypot(u/w,v/d)-1)*Math.min(w,d)+fracture;
    edge+=joint(x,z,edge);
    distance=Math.min(distance,edge);
    const y=skerry(x,z,edge,Math.min(w,d),rise*(.86+.28*noise2(x*.031,z*.036)),.21*(x-.57*z));
    height=height>-99?joined(height,y):y;
  }
  if(distance>31)return null;
  const flooded=whole||x<spilja.back||x>1002?0:smoothstep(spilja.half,spilja.half-1.1,Math.abs(z-spilja.z))*smoothstep(spilja.back,spilja.back+3,x);
  if(flooded>0){
    height=lerp(height,Math.min(height,-1.9),flooded);
    if(flooded>.5)distance=Math.max(distance,1.1);
  }
  return {distance,height:lerp(-50,height,smoothstep(31,13,distance))};
}
export function groundHeight(x, z) {
  const base=valleyFloor(x,z,originalLand(x,z,true));
  const stack=stackBed(x,z);
  return stack ? Math.max(base,stack.height) : base;
}
function coastHeight(x,z,watershed) {
  const y = wildHeight(x, z,watershed), n = nearest(x, z);
  if (!n || (n.d > 70 && !(n.u>0 && n.s>194 && n.s<446 && n.d<117))) return y;
  const r = roadAt(n.s, road), off = Math.abs(n.u) - r.hw, over = n.d - Math.abs(n.u);
  if (over > 1) return y;
  const tunnel = inTunnel(n.s);
  if (tunnel > 0.5) return y;
  const town = smoothstep(AT.gate - 34, AT.gate - 6, n.s);
  let cut = y;
  if (town < 1) {
    const crag = fbm2(x * 0.09 + 5, z * 0.09 + 31, 3) - 0.5, hillside = smoothstep(AT.tunnelOut + 30, AT.tunnelOut + 130, n.s);
    if (n.u < 0) {
      // the sea side
      const v = off - 1.15;
      const low = r.y - 0.7 - Math.max(0, v) * lerp(3.4, 0.85, hillside) * (1 + crag * 1.1), high = r.y - 0.45 - Math.max(0, v) * lerp(0.5, 0.28, hillside) + crag * 1.2 * smoothstep(1, 6, v);
      cut = v < 0 ? r.y - 0.45 : clamp(y, low, Math.max(low, high));
    } else {
      // the hill side: open heath on the headland at first, cut rock from the corner on
      const v = off - 0.95, rock = smoothstep(AT.corner - 90, AT.corner + 10, n.s);
      const step = Math.max(0, v - 0.5 - crag * 0.8);
      const high = r.y - 0.1 + lerp(step * 0.02 + smoothstep(45, 70, v) * 18, step * lerp(3.1, 1.5, hillside) * (1 + crag * 0.8), rock);
      const low = r.y - 0.5 - Math.max(0, v) * 0.5 + rock * Math.min(step * lerp(1.25, 0.2, hillside) * (1 + crag * 1.5), 15) * (1 - smoothstep(30, 64, v) * 0.6);
      cut = v < 0 ? r.y - 0.35 : clamp(y, Math.min(low, high), high);
    }
    cut = lerp(cut, y, smoothstep(40, 70, off));
  }
  if (town > 0) {
    // in the streets the paving reaches the house fronts
    const t = lerp(r.y - 0.22, y, smoothstep(1.6, 3.4, off));
    cut = lerp(cut, t, town);
  }
  return fieldHeight(n.s,n.u,r,cut);
}

export function segmentDistance(px, pz, ax, az, bx, bz) {
  const ex = bx - ax, ez = bz - az;
  const t = clamp(((px - ax) * ex + (pz - az) * ez) / (ex * ex + ez * ez));
  return Math.hypot(px - ax - ex * t, pz - az - ez * t);
}

export function breakwaterDistance(x, z) {
  let d = Math.max(0, Math.hypot(x - MOLE.x, z - MOLE.z) - MOLE.r + 5.5);
  for (let i = 0; i < BREAKWATER.length - 1; i++) d = Math.min(d, segmentDistance(x, z, ...BREAKWATER[i], ...BREAKWATER[i + 1]));
  return d;
}

/** How open the water is to the waves: low inside the harbour. */
export function openness(x, z) {
  // inside = north-west of the breakwater's curve, east of the headland
  const inX = smoothstep(-178, -120, x) * (1 - smoothstep(84, 104, x));
  const mouth = 138 - 62 * smoothstep(30, -150, x);
  const inZ = 1 - smoothstep(mouth - 22, mouth + 14, z);
  return 1 - 0.8 * inX * inZ;
}
