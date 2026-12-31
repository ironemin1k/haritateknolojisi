// Builds the man-made things (houses, tower, quay, boats) from simple faces into single meshes, and the one
// material that shades them all by surface kind, weathering included.
import * as THREE from 'three/webgpu';
import { wgslFn, texture, sampler, attribute, positionWorld, normalWorld } from 'three/tsl';
import { U } from '../core/uniforms.js';
import { skyLib, shadowLib, tunnelLib, lightInputs, LIGHT_PARAMS } from '../sky/lib.js';
import { heightLib } from './heights.js';
import { signRows } from './insegne.js';
import {lattice,scans,impacts} from '../core/surfaces.js';

export const MAT = { plaster: 0, tile: 1, glass: 2, wood: 3, paint: 4, stone: 5, metal: 6, cloth: 7, lamp: 8, leaf: 9, cobble: 10, net: 11, hull: 12, sail: 13, rock: 14, shutter: 15, dressed: 16, lining: 17, citrus: 18, clock: 19, direction: 20, label: 21, rubble: 22, slate: 23, ashlar: 24, render: 25, limestone: 26, slabs: 27, soil: 28, fieldstone: 29 };

const V = (a) => (a.isVector3 ? a : new THREE.Vector3(...a));
const e1 = new THREE.Vector3(), e2 = new THREE.Vector3(), nn = new THREE.Vector3(), uu = new THREE.Vector3(), vv = new THREE.Vector3();

export const streetLamps=[];
export class Mesher {
  constructor() {
    this.count = 0;
    this.room = 0;
    this.grow(8192);
    this.index = [];
    this.matrix = new THREE.Matrix4();
    this.stack = [];
    this.solids = [];
    this.span = 0;
    this.mason = null;
    this.setWear(0.3, 8);
  }

  grow(room) {
    const bigger = (old, Type, n) => { const a = new Type(room * n); if (old) a.set(old); return a; };
    this.pos = bigger(this.pos, Float32Array, 3);
    this.nrm = bigger(this.nrm, Int8Array, 4);
    this.tint = bigger(this.tint, Uint16Array, 4);
    this.uvs = bigger(this.uvs, Float32Array, 2);
    this.meta = bigger(this.meta, Float32Array, 2);
    this.room = room;
  }

  /** How old what follows looks (0..1), and the local height its walls reach (for run-off stains). */
  setWear(age, top) {
    this.age = age;
    this.top = top;
    return this;
  }

  /** Who squared the stone: smooth 0 (sawn ashlar) to 15 (hammer-dressed), joints 0 (open) to 15 (pointed in lime). null leaves it to chance. */
  masonry(smooth = null, joints = 11) {
    this.mason = smooth === null ? null : joints * 16 + smooth;
    return this;
  }

  /** Half the width of the wall being built, so its corner stones can be found. `flank` swaps the long and short ones. */
  facade(half, flank = 0) {
    this.span = half ? 64 * (2 * Math.round(half * 16) + flank) : 0;
    return this;
  }

  push(position, rotY = 0, scale = 1) {
    this.stack.push(this.matrix.clone());
    const m = new THREE.Matrix4().compose(V(position), new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), rotY), new THREE.Vector3(scale, scale, scale));
    this.matrix.multiply(m);
    return this;
  }

  pop() {
    this.matrix.copy(this.stack.pop());
    return this;
  }

  vertex(p, n, color, mat, u, v) {
    if (this.count === this.room) this.grow(this.room * 2);
    const i = this.count++, e = this.matrix.elements;
    const { x, y, z } = p;
    this.pos[i * 3] = e[0] * x + e[4] * y + e[8] * z + e[12];
    this.pos[i * 3 + 1] = e[1] * x + e[5] * y + e[9] * z + e[13];
    this.pos[i * 3 + 2] = e[2] * x + e[6] * y + e[10] * z + e[14];
    const nx = e[0] * n.x + e[4] * n.y + e[8] * n.z, ny = e[1] * n.x + e[5] * n.y + e[9] * n.z, nz = e[2] * n.x + e[6] * n.y + e[10] * n.z;
    const k = 127 / (Math.hypot(nx, ny, nz) || 1);
    this.nrm[i * 4] = nx * k;
    this.nrm[i * 4 + 1] = ny * k;
    this.nrm[i * 4 + 2] = nz * k;
    for (let c = 0; c < 3; c++) this.tint[i * 4 + c] = Math.min(1, color[c]) * 65535;
    // Coursed limestone walls share the id of plaster, and with it cracks, rain and frost. The wear channel tells them apart.
    const lime = mat === MAT.limestone;
    const wear = (lime ? 0.52 + this.age * 0.48 : mat === MAT.plaster ? this.age * 0.48 : this.age) * 65535;
    this.tint[i * 4 + 3] = lime && this.mason !== null ? (wear & ~255) | this.mason : wear;
    this.uvs[i * 2] = u;
    this.uvs[i * 2 + 1] = v;
    this.meta[i * 2] = lime ? MAT.plaster : mat;
    this.meta[i * 2 + 1] = lime ? this.top + this.span : this.top;
    return i;
  }

  /** Polygon with corners counter-clockwise seen from outside. UVs are in metres along the face. */
  face(points, color, mat, normals = null) {
    const p = points.map(V);
    const n = nn.copy(e1.subVectors(p[1], p[0])).cross(e2.subVectors(p[2], p[0])).normalize();
    uu.set(0, 1, 0).cross(n);
    if (uu.lengthSq() < 1e-4) uu.set(1, 0, 0);
    uu.normalize();
    vv.copy(n).cross(uu);
    const first = this.count;
    for (let i = 0; i < p.length; i++) this.vertex(p[i], normals ? V(normals[i]) : n, color, mat, p[i].dot(uu), p[i].dot(vv));
    for (let i = 1; i < p.length - 1; i++) this.index.push(first, first + i, first + i + 1);
    return this;
  }

  /** Replace the texture coordinates of the last face drawn (when a shader needs them to mean something). */
  lastUVs(uvs) {
    const start = (this.count - uvs.length) * 2;
    uvs.forEach(([u, v], i) => {
      this.uvs[start + i * 2] = u;
      this.uvs[start + i * 2 + 1] = v;
    });
    return this;
  }

  /** Upright rectangle facing +z, by the centre of its base. */
  plate(x, y, z, w, h, color, mat) {
    return this.face([[x - w / 2, y, z], [x + w / 2, y, z], [x + w / 2, y + h, z], [x - w / 2, y + h, z]], color, mat);
  }

  /** A thin slab standing proud of a wall that faces +z: front, sides and top only. */
  slab(x, y, z, w, h, d, color, mat, under = false) {
    const a = x - w / 2, b = x + w / 2, c = z - d / 2, e = z + d / 2, g = y + h;
    this.plate(x, y, e, w, h, color, mat);
    this.face([[b, y, e], [b, y, c], [b, g, c], [b, g, e]], color, mat);
    this.face([[a, y, c], [a, y, e], [a, g, e], [a, g, c]], color, mat);
    this.face([[a, g, e], [b, g, e], [b, g, c], [a, g, c]], color, mat);
    if (under) this.face([[a, y, c], [b, y, c], [b, y, e], [a, y, e]], color, mat);
    return this;
  }

  /** Box by centre of its base. */
  box(x, y, z, w, h, d, color, mat, { top = true, bottom = false, back = true } = {}) {
    const a = x - w / 2, b = x + w / 2, c = z - d / 2, e = z + d / 2, f = y, g = y + h;
    this.face([[a, f, e], [b, f, e], [b, g, e], [a, g, e]], color, mat);
    if (back) this.face([[b, f, c], [a, f, c], [a, g, c], [b, g, c]], color, mat);
    this.face([[b, f, e], [b, f, c], [b, g, c], [b, g, e]], color, mat);
    this.face([[a, f, c], [a, f, e], [a, g, e], [a, g, c]], color, mat);
    if (top) this.face([[a, g, e], [b, g, e], [b, g, c], [a, g, c]], color, mat);
    if (bottom) this.face([[a, f, c], [b, f, c], [b, f, e], [a, f, e]], color, mat);
    return this;
  }

  /** Surface of revolution. profile: [[radius, y], ...] from bottom to top. */
  lathe(x, z, profile, segments, color, mat, from=0, to=segments, label=-1) {
    if (mat === MAT.lamp && profile[0][0] < .4 && profile.at(-1)[0] > .11)
      streetLamps.push(new THREE.Vector3(x,(profile[0][1]+profile.at(-1)[1])*.5,z).applyMatrix4(this.matrix).toArray());
    const colorAt = typeof color === 'function' ? color : () => color;
    // round a turret the tile lanes run straight up and narrow to the top, so they are counted, not measured
    const tiled = mat === MAT.tile, lanes = tiled ? Math.round(Math.max(...profile.map((p) => p[0])) * 26) / 4.2 / (Math.PI * 2) : 0;
    // the joints of a round tower stay upright where it is battered or tapers
    const coursed = mat === MAT.limestone, girth = coursed ? Math.max(...profile.map((p) => p[0])) : 0;
    let run = 0;
    for (let k = 0; k < profile.length - 1; k++) {
      const [r0, y0] = profile[k], [r1, y1] = profile[k + 1];
      const v0 = tiled ? run : y0, v1 = tiled ? (run += Math.hypot(r1 - r0, y1 - y0)) : y1, s0 = tiled ? lanes : coursed ? girth : r0, s1 = tiled ? lanes : coursed ? girth : r1;
      const slope = Math.atan2(r0 - r1, y1 - y0);
      const col = colorAt(k);
      for (let i = from; i < to; i++) {
        const a0 = (i / segments) * Math.PI * 2, a1 = ((i + 1) / segments) * Math.PI * 2;
        const p = (a, r, y) => new THREE.Vector3(x + Math.sin(a) * r, y, z + Math.cos(a) * r);
        const n = (a) => new THREE.Vector3(Math.sin(a) * Math.cos(slope), Math.sin(slope), Math.cos(a) * Math.cos(slope));
        const printed=k===1 && label>=0;
        const surface=printed?MAT.label:mat;
        const ids = [
          this.vertex(p(a0, r0, y0), n(a0), col, surface, a0 * s0, v0),
          this.vertex(p(a1, r0, y0), n(a1), col, surface, a1 * s0, v0),
          this.vertex(p(a1, r1, y1), n(a1), col, surface, a1 * s1, v1),
          this.vertex(p(a0, r1, y1), n(a0), col, surface, a0 * s1, v1),
        ];
        if(printed){
          const part=segments/2, start=(i+segments/4)%part;
          const u=label/8+.002+start*.121/part, end=u+.121/part;
          const lo=1-20.982/signRows,hi=1-20.018/signRows;
          this.lastUVs([[u,lo],[end,lo],[end,hi],[u,hi]]);
        }
        this.index.push(ids[0], ids[1], ids[2], ids[0], ids[2], ids[3]);
      }
    }
    return this;
  }

  /** Thin square rod between two points (masts, rails, rigging). */
  rod(from, to, thick, color, mat) {
    const a = V(from), b = V(to);
    const dir = new THREE.Vector3().subVectors(b, a).normalize();
    const s = new THREE.Vector3(0, 1, 0).cross(dir);
    if (s.lengthSq() < 1e-4) s.set(1, 0, 0);
    s.normalize().multiplyScalar(thick / 2);
    const t = dir.clone().cross(s).normalize().multiplyScalar(thick / 2);
    const ring = (p) => [p.clone().add(s).add(t), p.clone().sub(s).add(t), p.clone().sub(s).sub(t), p.clone().add(s).sub(t)];
    const A = ring(a), B = ring(b);
    for (let i = 0; i < 4; i++) {
      const j = (i + 1) % 4;
      this.face([A[i], A[j], B[j], B[i]], color, mat);
    }
    return this;
  }

  // A contact owns exactly the vertices emitted for that object in this cell.
  // Store world-space collision axes, including parent rotations and scale.
  solid(first, kind, x,y,z,w,h,d,angle=0,group=-1) {
    if(first===this.count)return;
    // Nested dressings (e.g. a flowerpot attached to a shop) belong to the bay.
    while(this.solids.length && this.solids.at(-1)[1]>=first)this.solids.pop();
    const p=V([x,y,z]).applyMatrix4(this.matrix),e=this.matrix.elements;
    const scale=Math.hypot(e[0],e[2]);
    this.solids.push([kind,first,this.count-first,p.x,p.y,p.z,Math.atan2(-e[2],e[0])+angle,w*scale*.5,h*scale*.5,d*scale*.5,group]);
  }

  // Partition a house into non-overlapping ranges. Keep the original
  // vertex order so intact buildings still batch with the whole block.
  completeHouse(first, owner) {
    const parts=[];
    while(this.solids.length && this.solids.at(-1)[1]>=first) parts.push(this.solids.pop());
    parts.reverse();
    const upper=parts[0];
    if(upper?.[0]!=='upper')throw Error('Missing upper floor');
    let start=first;
    const trim=end=>{
      if(end>start)this.solids.push(['finish',start,end-start,...upper.slice(3)]);
    };
    for(const part of parts) {
      if(part[0]!=='masonry' && part[0]!=='upper')continue;
      if(part.at(-1)!==owner || part[1]<start)throw Error('Overlapping house sections');
      trim(part[1]);
      this.solids.push(part);
      start=part[1]+part[2];
    }
    trim(this.count);
  }

  build() {
    const g = new THREE.BufferGeometry(), n = this.count;
    g.setAttribute('position', new THREE.BufferAttribute(this.pos.slice(0, n * 3), 3));
    g.setAttribute('normal', new THREE.BufferAttribute(this.nrm.slice(0, n * 4), 4, true));
    g.setAttribute('tint', new THREE.BufferAttribute(this.tint.slice(0, n * 4), 4, true));
    g.setAttribute('uv', new THREE.BufferAttribute(this.uvs.slice(0, n * 2), 2));
    g.setAttribute('info', new THREE.BufferAttribute(this.meta.slice(0, n * 2), 2));
    g.setIndex(this.index);
    g.userData.solids=this.solids;
    g.computeBoundingSphere();
    this.pos = this.nrm = this.tint = this.uvs = this.meta = this.index = null;
    return g;
  }
}

const builtShade = wgslFn(/* wgsl */`
fn builtShade(wp: vec3f, nrm: vec3f, tint4: vec4f, uvv: vec2f, info: vec2f, cam: vec3f, hmap: texture_2d<f32>, signs:texture_2d<f32>,
  nz: texture_2d<f32>, sr: sampler, cliff:texture_2d<f32>, dome: texture_2d<f32>, ssky: sampler,
  ${LIGHT_PARAMS}) -> vec4f {
  let uvDx=dpdx(uvv);
  let uvDy=dpdy(uvv);
  let tint = tint4.rgb;
  // Only a damaged range receives local impact coordinates. The integer
  // channel still addresses its original plaster, limestone or concrete.
  let damaged = info.x > 31.;
  let kind = select(info.x,info.x-32.,damaged);
  // A wall carries the half width of its face above its height.
  let span = select(floor(info.y/64.),0.,damaged);
  let wear = vec2f(tint4.a, info.y-64.*span);
  let shift = vec2f(wp.x, wp.z) * 0.0071;
  let n1 = textureSample(nz, sr, uvv * 0.105 + shift);
  let n2 = textureSample(nz, sr, uvv * 0.61 + shift * 3.0);
  // long vertical runs
  let n3 = textureSample(nz, sr, vec2f(uvv.x * 0.42, uvv.y * 0.032) + shift * 5.0);
  let n4 = textureSample(nz, sr, uvv * 0.23 + vec2f(0.37, 0.11) + shift * 2.0);
  let bx = textureSample(nz, sr, uvv * 0.61 + shift * 3.0 + vec2f(0.012, 0.0));
  let by = textureSample(nz, sr, uvv * 0.61 + shift * 3.0 + vec2f(0.0, 0.012));
  let leafN = textureSample(nz, sr, uvv * 1.7 + shift * 9.0);
  let cobN = textureSample(nz, sr, uvv * 0.34);
  // metres of surface under one pixel, each way. From the air whole roofs go by at the distance where a row of
  // tiles is thinner than that, and rows beating against pixels crawl as black stripes: there they melt into their average.
  let foot = vec2f(length(vec2f(dpdx(uvv.x), dpdy(uvv.x))), length(vec2f(dpdx(uvv.y), dpdy(uvv.y))));

  let toEye = cam - wp;
  let dist = length(toEye);
  let V = toEye / dist;
  var n = normalize(nrm);
  if (dot(n, V) < 0.0) { n = -n; }
  let m = i32(kind + 0.5);
  var col = tint;
  var rough = 0.0;
  var ao = 1.0;
  let near = 1.0 - smoothstep(90.0, 320.0, dist);
  let ashlar = m==0 && wear.x>.5;
  var age = wear.x;
  if(m==0){ age=select(wear.x,wear.x-.52,ashlar)/.48; }
  var T = cross(vec3f(0.0, 1.0, 0.0), n);
  T = T / max(length(T), 0.001);
  let B = cross(n, T);
  let grain = vec2f(bx.r - n2.r, by.r - n2.r);

  if (ashlar) {
    // Squared Dalmatian limestone. One seed per building picks the bed height,
    // the pointing and how smooth its mason left the faces.
    let mason=u32(round(wear.x*65535.));
    let q=f32(mason & 15u)/15.;
    let q2=f32((mason >> 4u) & 15u)/15.;
    let rustic=smoothstep(.3,1.,q);
    let bed=mix(.29,.205,rustic);
    let salt=f32(mason & 255u)*13.;
    let p=uvv+vec2f(.012+.035*rustic,.007+.03*rustic)*(n2.ag-.5)+vec2f(0.,.024*(n4.r-.5));
    var s=coursed(p,bed,mix(.6,.38,rustic),.46,salt);
    var arris=0.;
    let half=floor(span*.5)*.0625;
    let corner=half-abs(uvv.x);
    if(half>0. && corner<.68){
      // Long and short stones tie the corners.
      let v=(uvv.y+.4)/.355;
      let r=floor(v);
      let turn=fract(.5*r+fract(span*.5));
      let reach=select(.35,.57,turn>.25)+.07*(hash1(r+salt+step(0.,uvv.x)*37.)-.5);
      if(corner<reach){
        let t=fract(v);
        s=Stone(vec2f(hash1(r+salt+97.),hash1(r+salt+197.)),reach-corner,t*.355,(1.-t)*.355,vec2f(.6*(1.-2.*corner/reach),2.*t-1.));
        arris=1.;
      }
    }
    let pixel=max(foot.x,foot.y);
    // Seen along the wall the uprights melt together long before the beds do.
    let fine=1.-smoothstep(vec2f(.09,.17*bed),vec2f(.4,.75*bed),foot);
    let detail=fine.x*fine.y;
    let beds=min(s.low,s.high)-.004*(leafN.g-.5);
    let gap=min(s.side,beds);
    let width=mix(.003,.0075,rustic);
    let joint=max((1.-smoothstep(width,width+.005+.6*foot.x,s.side))*detail,(1.-smoothstep(width,width+.005+.6*foot.y,beds))*fine.y);
    let round_=(1.-smoothstep(width,width+mix(.016,.05,rustic),gap))*detail;
    var stone=mix(tint,tint*1.06+.012,arris)*(.84+.3*s.id.x);
    stone*=mix(vec3f(1.06,.985,.86),vec3f(.985,.99,.985),s.id.y);
    // Now and then a honey block, a freshly cut one, or one stained by iron.
    let odd=fract(s.id.x*13.7+s.id.y*5.3);
    stone=mix(stone,tint*vec3f(1.05,.86,.62),smoothstep(.93,.94,odd)*(.35+.5*s.id.x));
    stone=mix(stone,tint*vec3f(.83,.83,.82),smoothstep(.85,.86,odd)*(1.-step(.93,odd))*.8);
    stone=mix(stone,tint*1.1+.03,1.-smoothstep(.08,.09,odd));
    col=mix(tint*(.95+.1*s.id.x*detail),stone,detail);
    // clouds of weather over many stones at a time, which is what is left of it from across the harbour
    col*=.85+.18*n1.r+.13*n4.g;
    col*=mix(vec3f(1.05,.99,.9),vec3f(.985,.99,.985),smoothstep(.34,.66,n1.a));
    let close=1.-smoothstep(.006,.05,pixel);
    col*=1.+close*((leafN.r-.5)*.3+(n2.r-.5)*.24);
    col*=1.-smoothstep(.66,.76,leafN.a)*.3*close*(.4+rustic);
    // pale lime pointing on some houses, open weathered joints on the others
    let pointing=mix(tint*vec3f(.6,.56,.49),min(tint*1.13+.03,vec3f(.74,.71,.63)),smoothstep(.42,.5,q2));
    col=mix(col,pointing*(.8+.36*n2.a),joint*.88);
    // what is left of old limewash
    let cover=smoothstep(.515,.585,n4.g*.46+n1.g*.34+n2.r*.2+.05*smoothstep(3.,9.,uvv.y))*smoothstep(.62,.7,fract(q2*7.7));
    col=mix(col,mix(tint,vec3f(.75,.71,.6),.6)*(.88+.2*n2.a),cover*.7);
    // grey runs below the eaves, damp and dust near the ground
    let top=max(wear.y-uvv.y,0.);
    let streak=smoothstep(.5,.68,n3.r*.8+n2.r*.2)*(exp(-top*.36)+.16);
    col*=mix(vec3f(1.),vec3f(.6,.61,.61),clamp(streak,0.,1.)*(.2+.55*age));
    let bloom=smoothstep(.57,.76,n1.g*.6+n2.a*.25+leafN.r*.15);
    col*=mix(vec3f(1.),vec3f(.7,.71,.66),bloom*(.15+.5*age));
    let damp=smoothstep(1.7,0.,uvv.y+(n2.r-.5)*2.);
    col*=mix(vec3f(1.),vec3f(.7,.675,.58),damp*(.3+.45*age));
    let relief=detail*(1.-.75*cover);
    let boss=s.at*s.at*s.at;
    n=normalize(n-(T*grain.x+B*grain.y)*(.7+1.1*rustic)*close+
      relief*(T*(.11*(s.id.x-.5)+boss.x*(.07+.3*rustic))+B*(.09*(s.id.y-.5)+boss.y*(.07+.3*rustic))));
    ao=(1.-exp(-top*2.4)*.26)*(1.-relief*(.25*round_+.2*joint));
  } else if (m == 0) {
    // limewash laid on in uneven coats, SUN-bleached in places and grimy in others
    col *= 0.88 + 0.2 * n1.r;
    col = mix(col, col * vec3f(0.89, 0.84, 0.75), smoothstep(0.45, 0.66, n4.r * 0.7 + n2.a * 0.3) * (0.15 + age * 0.35));
    // trowel marks and old patches, so a bare wall is never one flat colour
    col *= 0.9 + 0.2 * smoothstep(0.3, 0.7, n2.a * 0.5 + n1.g * 0.5);
    col = mix(col, col * vec3f(0.8, 0.79, 0.76), smoothstep(0.6, 0.63, n1.a * 0.6 + n4.a * 0.4) * 0.5);
    col = mix(col, col * vec3f(0.7, 0.72, 0.74), smoothstep(0.55, 0.8, n1.a) * age * 0.55);
    // the grain of the float, and pits where it has weathered
    col *= 1.0 - (0.5 - leafN.r) * 0.24 * near;
    col *= 1.0 - smoothstep(0.66, 0.74, leafN.a) * 0.22 * near;
    // rain runs down from the eaves
    let top = max(wear.y - uvv.y, 0.0);
    let streak = smoothstep(0.5, 0.64, n3.r * 0.8 + n2.r * 0.2) * (exp(-top * 0.38) + 0.26);
    col *= 1.0 - clamp(streak, 0.0, 1.0) * (0.1 + 0.3 * age);
    // plaster fallen away to the stone underneath
    let low = smoothstep(2.4, 0.0, uvv.y);
    let hole = n4.g * 0.5 + n1.g * 0.32 + n2.r * 0.22 + low * 0.17;
    let edge = 0.86 - age * 0.2;
    let peel = smoothstep(edge, edge + 0.025, hole);
    let rim = smoothstep(edge - 0.07, edge, hole) * (1.0 - peel);
    let course = floor(uvv.y * 3.3);
    let block = fract(uvv.x * 1.9 + course * 0.47);
    let mortar = max(1.0 - smoothstep(0.03, 0.14, block), 1.0 - smoothstep(0.05, 0.2, fract(uvv.y * 3.3)));
    var rubble = mix(vec3f(0.4, 0.36, 0.28), vec3f(0.54, 0.5, 0.41), n2.a) * (0.75 + 0.5 * n2.r);
    rubble = mix(rubble, vec3f(0.6, 0.56, 0.47), mortar * 0.7 * near);
    col *= 1.0 - rim * 0.22;
    col = mix(col, rubble, peel);
    // damp rising from the ground
    let damp = smoothstep(2.2, 0.0, uvv.y + (n2.r - 0.5) * 2.2);
    col *= mix(vec3f(1.0), vec3f(0.55, 0.54, 0.42), damp * (0.3 + 0.55 * age));
    // cracks
    let crack = (1.0 - smoothstep(0.0, 0.026, n4.b)) * smoothstep(0.54, 0.66, n1.r);
    col *= 1.0 - crack * (0.12 + 0.3 * age) * near;
    n = normalize(n - (T * grain.x + B * grain.y) * (0.9 + peel * 2.0) * near);
    ao = 1.0 - exp(-top * 2.4) * 0.28;
  } else if (m == 1) {
    // curved clay tiles in straight lanes from ridge to eave, laid by hand: each a touch out of line
    let jx = uvv.x * 4.2 + (n4.r - 0.5) * 0.22;
    let jy0 = uvv.y * 2.7 + (n1.a - 0.5) * 0.3;
    let jy = jy0 + (fract(sin(floor(jx) * 91.7) * 4375.85) - 0.5) * 0.34;
    let id = floor(vec2f(jx, jy));
    let fx = 1.0 - smoothstep(0.2, 0.46, foot.x * 4.2);
    let fy = 1.0 - smoothstep(0.2, 0.46, foot.y * 2.7);
    let lane = fract(jx);
    let row = fract(jy);
    let r = fract(sin(dot(id, vec2f(12.9898, 78.233))) * 43758.5453);
    let r2 = fract(sin(dot(id, vec2f(39.3468, 11.135))) * 24634.6345);
    var c = tint;
    c = mix(c, tint * vec3f(0.78, 0.7, 0.68), step(0.58, r));
    // straw-coloured replacements from the next batch, and old ones grey with lichen
    c = mix(c, mix(tint, vec3f(0.59, 0.42, 0.26), 0.66), step(0.76, r));
    c = mix(c, mix(tint, vec3f(0.44, 0.4, 0.33), 0.72), step(0.92, r));
    col = mix(tint * 0.86, c * (0.82 + 0.3 * r2), near * fx * fy);
    // whole patches replaced or sooted
    col *= mix(vec3f(1.0), vec3f(1.3, 1.05, 0.8), smoothstep(0.6, 0.64, n4.g) * 0.4);
    col *= 0.7 + 0.55 * n1.r;
    col = mix(col, vec3f(dot(col, vec3f(0.35, 0.5, 0.15))) * vec3f(1.16, 0.99, 0.8), 0.1);
    // lichen bloom and moss in the hollows
    col = mix(col, vec3f(0.4, 0.38, 0.24), smoothstep(0.5, 0.78, n1.g + (n2.a - 0.5) * 0.5) * (0.27 + age * 0.5));
    col = mix(col, vec3f(0.06, 0.085, 0.018), smoothstep(0.6, 0.76, n4.a + (1.0 - abs(lane - 0.5) * 2.0 - 0.5) * -0.25) * smoothstep(0.35, 0.9, age) * 0.85);
    let lip = 1.0 - smoothstep(0.0, 0.24, row);
    // half-round barrels: the crowns catch the sky, the valleys between them hardly see it
    let barrel = cos((lane - 0.5) * 3.14159);
    col *= mix(0.76, mix(0.79, 0.3 + 0.86 * pow(barrel, 0.75), fx), near) * (1.0 - mix(0.12, lip, fy) * 0.55 * near);
    n = normalize(n + T * sin((lane - 0.5) * 3.14159) * 1.15 * near * fx + B * (row - 0.5) * 0.35 * near * fy - (T * grain.x + B * grain.y) * 0.8 * near);
  } else if (m == 3) {
    // old paint on boards, scoured back to grey wood
    let plank = fract(uvv.x * 5.5);
    let fibres=sin(uvv.x*298.+n3.r*12.+n1.r*23.+n2.a*3.);
    let ridges=1.-smoothstep(.004,.022,foot.x);
    let bevel=smoothstep(.02,.115,plank)-smoothstep(.91,.999,plank);
    col*=1.+ridges*(fibres*.048+.24*(leafN.a-.5));
    n=normalize(n+T*(.28*(1.-bevel)*sign(plank-.5)+fibres*.044)*ridges);
    col *= 0.72 + 0.5 * n2.a;
    col = mix(col, vec3f(0.3, 0.25, 0.18) * (0.6 + n2.r), smoothstep(0.66 - age * 0.1, 0.9 - age * 0.1, n3.r * 0.8 + n2.g * 0.2) * 0.6);
    col *= 1.0 - (1.0 - smoothstep(0.02, 0.12, plank)) * 0.35 * near;
  } else if (m == 21) {
    col=textureSampleGrad(signs,sr,uvv,uvDx,uvDy).rgb*(.88+.09*n2.r);
  } else if (m == 18) {
    // Small dimples in the rind catch warm highlights at grazing angles.
    col *= 0.88 + 0.16 * leafN.g + 0.06 * n2.r;
    n = normalize(n + T * (leafN.g - 0.5) * 0.17 + B * (leafN.b - 0.5) * 0.17);
  } else if (m == 15) {
    // louvred shutter (uv: 0..1 across, metres up): stiles, a rail every so often, tilted slats between them
    let stile = 1.0 - smoothstep(0.1, 0.13, min(uvv.x, 1.0 - uvv.x));
    let rail = 1.0 - smoothstep(0.05, 0.062, abs(fract(uvv.y / 0.74 + 0.07) - 0.07) * 0.74);
    let close = (1.0 - smoothstep(22.0, 62.0, dist)) * (1.0 - smoothstep(0.2, 0.46, foot.y * 15.0));
    let slat = fract(uvv.y * 15.0);
    let face = mix(0.74, mix(0.34, 1.12, smoothstep(0.08, 0.8, slat)), close);
    col *= mix(face, 1.0, max(stile, rail));
    // the sun has bleached it and the rain has run down it, evenly and gently
    col = mix(col, col * 1.35 + vec3f(0.02, 0.022, 0.02), smoothstep(0.35, 0.75, n3.r) * (0.25 + age * 0.45));
    col *= 0.88 + 0.22 * n1.r;
  } else if (m == 23 || m == 24) {
    // Bedded local slate and the longer dressed stones. Alternate thick
    // and thin beds, then vary every stone's width with shared boundaries.
    let split=m==23;
    let bed=select(.279,.131,split);
    let interval=select(.728,.428,split);
    let scale=select(.28,1.,split);
    // Survey drift is continuous along each face. Each quarry run has
    // a different bond, including walls on opposite sides of the pass.
    let run=dot(wp.xz,vec2f(.0317,-.0232));
    let v=(uvv.y+.007*(n2.g-.5)+scale*(.027*(n1.a-.5)+.016*(n4.r-.5))
      +.033*sin(run)+.028*(n1.r-.5))/bed;
    let u=(uvv.x+scale*.034*(n3.a-.5)+.009*(n2.a-.5)+.64*sin(run*2.3)+.22*sin(.321*uvv.x))/interval;
    var row=floor(v);
    var bottom=row+.44*(hash1(row+28.)-.5);
    if(v<bottom){ row-=1.; bottom=row+.44*(hash1(row+28.)-.5); }
    let up=row+1.+.44*(hash1(row+29.)-.5);
    if(v>=up){row+=1.;bottom=up;}
    let top=row+1.+.44*(hash1(row+29.)-.5);
    let across=u+.32*hash1(row+43.)+fract(.5*row);
    var colID=floor(across);
    let salt=row*91.;
    if(across<colID+.63*hash1(colID+salt)){colID-=1.;}
    let start=colID+.63*hash1(colID+salt);
    let end=colID+1.+.63*hash1(colID+salt+1.);
    let a=(across-start)*interval;
    let b=(end-across)*interval;
    let c=(v-bottom)*bed;
    let d=(top-v)*bed;
    let edge=min(a,b);
    let seam=min(c,d);
    let gap=min(edge,seam)-.006*(leafN.g-.5)-.007*scale*(n2.r-.5);
    let id=vec2f(hash1(colID+77.*row),hash1(12.3*colID+39.2*row));
    let pixel=max(foot.x,foot.y);
    let detail=1.-smoothstep(.14*bed,.65*bed,pixel);
    let rounding=select(.025,.017,split);
    let recess=1.-smoothstep(.0,rounding+pixel*.33,gap);
    let mortar=1.-smoothstep(.002,.008+pixel*.47,gap);
    let bevel=select(B*sign(c-d),T*sign(a-b),edge<seam);
    let stria=.5+.5*sin(uvv.y*216.+n1.r*3.+n2.g*4.+a*(id.x-.5)*8.);
    let vein=select(.032,.14,split)*(1.-smoothstep(.004,.021,pixel))*stria;
    col*=mix(vec3f(1.16,1.01,.89),vec3f(.74,.86,.98),id.y)*(.64+.66*id.x);
    col*=.65+.46*n2.a+.16*leafN.g+.17*(n4.g-.5)+vein;
    let grout=select(tint*vec3f(.66,.61,.51),tint*.29,split);
    col=mix(col,grout,mortar*detail);
    let damp=smoothstep(.49,.73,n1.r*.42+n3.g*.38+n4.a*.2+.16*recess*detail-.18*uvv.y);
    col*=mix(vec3f(1.),vec3f(.51,.63,.37),damp*.83);
    ao=1.-.56*recess*detail;
    n=normalize(n-(T*grain.x+B*grain.y)*1.34*near+
      (.24*(T*(id.x-.5)+B*(id.y-.5))-bevel*recess*.55)*detail);
  } else if (m == 5) {
    // Suhozid and terrace walls: roughly squared limestone in beds that wander, packed without mortar.
    let thin=select(0.,1.,wear.y>12.);
    let bed=mix(.185,.15,thin);
    let p=uvv+vec2f(.09*(n1.r-.5)+.05*(n2.a-.5),.09*(n1.g-.5)+.045*(n2.r-.5)+.04*(n4.a-.5))+.017*(leafN.ga-.5);
    let s=coursed(p,bed,mix(.27,.26,thin),.72,29.);
    let pixel=max(foot.x,foot.y);
    let detail=1.-smoothstep(.2*bed,.85*bed,pixel);
    let gap=min(s.side,min(s.low,s.high))-.011*(leafN.g-.5)-.006*(n2.g-.5);
    let joint=(1.-smoothstep(.002,.012+.5*pixel,gap))*detail;
    let round_=1.-smoothstep(.0,.045,gap);
    // The same grey-white rock everywhere, whatever the plan called it.
    let body=limestone(tint);
    var stone=body*(.7+.52*s.id.x)*mix(vec3f(1.07,.98,.84),vec3f(.97,.985,.98),s.id.y);
    col=mix(body*.96,stone,detail);
    col*=.8+.24*n1.r+.18*n4.g;
    let close=1.-smoothstep(.006,.06,pixel);
    col*=1.+close*((leafN.r-.5)*.62+(n2.r-.5)*.42);
    // red earth washed into the hollows, dark lichen on the weather side
    col*=mix(vec3f(1.),vec3f(1.,.8,.62),smoothstep(.56,.75,n4.a*.6+n2.g*.4)*.42);
    let lichen=smoothstep(.5,.72,n1.a*.46+n3.g*.3+leafN.r*.24);
    col*=mix(vec3f(1.),vec3f(.56,.57,.53),lichen*.62);
    // earth and lime in the joints of the walls by the road, open shadow up on the mountain
    col=mix(col,body*mix(vec3f(.52,.47,.38),vec3f(.3,.28,.25),thin),joint*.9);
    let boss=s.at*s.at*s.at;
    ao=1.-detail*(.3*round_+.1*joint);
    n=normalize(n-(T*grain.x+B*grain.y)*1.9*near+
      detail*(T*(.3*(s.id.x-.5)+.42*boss.x)+B*(.26*(s.id.y-.5)+.42*boss.y)));
  } else if (m == 27) {
    // Kamene ploče: split limestone lapped up the slope, thick at the lip, limed white in places.
    let p=uvv+vec2f(.05*(n2.a-.5),.05*(n1.a-.5)+.03*(n2.g-.5));
    let s=coursed(p,.29,.5,.36,floor(wear.x*97.)*7.);
    let pixel=max(foot.x,foot.y);
    let detail=1.-smoothstep(.05,.21,pixel);
    let split=(1.-smoothstep(.004,.012+.6*pixel,s.side))*detail;
    let under=(1.-smoothstep(.0,.075,s.high))*detail;
    col=tint*mix(1.,.72+.52*s.id.x,detail)*mix(vec3f(1.05,.985,.89),vec3f(.93,.98,1.05),s.id.y);
    col*=.8+.24*n1.r+.18*n4.g;
    col*=1.+near*((leafN.r-.5)*.42+(n2.r-.5)*.3);
    col=mix(col,vec3f(.7,.685,.62),smoothstep(.54,.62,n4.a*.6+n1.a*.4)*.5);
    col*=mix(vec3f(1.),vec3f(.52,.53,.48),smoothstep(.5,.7,n1.g*.5+n2.a*.3+leafN.g*.2)*.7);
    col*=(1.-.5*split)*(1.-.62*under);
    ao=1.-.4*max(split,under);
    n=normalize(n+detail*(T*.2*(s.id.x-.5)+B*(.16*(s.id.y-.5)-.5*(1.-smoothstep(.0,.03,s.low))))-(T*grain.x+B*grain.y)*1.4*near);
  } else if (m==22 || m==25) {
    // field stones fitted together as they came: no two the same height, no joint that runs on past its neighbour
    // Stretch the coordinates instead of the cell size. Course scale
    // changes continuously without magnifying offsets far from the origin.
    let slate=0.;
    let size=mix(vec2f(.41,.246),vec2f(.32,.169),slate);
    let drift=vec2f(.122*(n1.r-.5)+.16*(n4.a-.5),.087*(n1.g-.5)+.025*(n3.g-.5));
    // Thin limestone splinters along the joints. Break the course edges
    // with a second, finer grain without moving the contact silhouette.
    let flaws=(vec2f(n4.b,n4.r)-.5)*.044+(leafN.ga-.5)*.017;
    let q = (uvv + drift + (vec2f(n2.r, n2.a) - 0.5) * 0.037 + flaws) / size;
    let cell = floor(q);
    var d1 = 9.0;
    var d2 = 9.0;
    var id = vec2f(0.0);
    var arm = vec2f(0.0);
    for (var k = 0; k < 9; k++) {
      let c = cell + vec2f(f32(k % 3) - 1.0, f32(k / 3) - 1.0);
      let h = vec2f(hash1(c.x * 1.31 + c.y * 17.7), hash1(c.x * 23.1 + c.y * 3.37 + 5.0));
      let o = c + 0.5 + (h - 0.5) * vec2f(0.62, 0.66) + vec2f(0.24 * (fract(c.y * 0.5) * 4.0 - 1.0), 0.0) - q;
      // between a square and a circle: corners knocked off, sides still straight
      let square=.59+.29*slate;
      let m1 = mix(length(o),max(abs(o.x),abs(o.y)),square);
      if (m1 < d1) { d2 = d1; d1 = m1; id = c; arm = -o; } else if (m1 < d2) { d2 = m1; }
    }
    let gap = (d2 - d1) * 0.14;
    let seen = 1.0 - smoothstep(0.03, 0.11, max(foot.x, foot.y));
    let soft = max(max(foot.x, foot.y) * 0.8, 0.006);
    let joint = (1.0 - smoothstep(0.004 - soft * 0.5, 0.008 + soft, gap)) * seen;
    let r = hash1(id.x * 12.9 + id.y * 78.2);
    let r2 = hash1(id.x * 39.3 + id.y * 11.1);
    var stoneCol = col * (0.74 + 0.46 * r) * mix(vec3f(1.05, 0.985, 0.9), vec3f(0.95, 0.985, 1.03), r2);
    stoneCol = mix(col * (0.8 + 0.2 * r), stoneCol, 0.35 + 0.65 * seen);
    let fleck=smoothstep(.76,.88,leafN.g*.62+n2.a*.38);
    let bedding=sin(uvv.y*103.+uvv.x*(r2-.5)*18.+leafN.r*3.+n4.a*21.);
    let vein=smoothstep(.93,.995,bedding)*(1.-smoothstep(.006,.029,max(foot.x,foot.y)));
    stoneCol *= (.57+.79*n2.r)*(.69+.6*leafN.r)*(1.-.39*fleck+.083*vein);
    // lime has run down over the face
    stoneCol = mix(stoneCol, col * vec3f(1.15, 1.12, 1.05), smoothstep(0.6, 0.78, n3.r * 0.7 + n4.a * 0.3) * 0.45);
    // earth and lime between them, a little darker than the faces and never a drawn line
    col = mix(stoneCol, col * vec3f(0.74, 0.71, 0.65) * (0.72 + 0.5 * n2.a), joint * (0.4 + 0.5 * n4.g));
    col *= 1.0 - (1.0 - smoothstep(0.0, 0.04, gap)) * 0.14 * seen;
    col = mix(col, col * vec3f(0.62, 0.68, 0.4), smoothstep(0.55, 0.75, n1.g) * 0.6);
    let patina=smoothstep(.47,.71,n1.a*.46+n3.g*.3+leafN.r*.24+joint*.12);
    let wash=smoothstep(.39,.77,n3.a*.62+n4.r*.38);
    let ochre=vec3f(.97,.9,.79);
    col*=mix(vec3f(1.),ochre,.37+.51*wash);
    col=mix(col,col*vec3f(.6,.62,.52),patina*.76);
    let scale=smoothstep(.52,.79,leafN.a*.55+n4.g*.45)*smoothstep(.49,.71,n1.a);
    col=mix(col,vec3f(.33,.32,.223),scale*.54*near);
    ao = 1.0 - joint * 0.35;
    // each face leans a little and rounds off toward its joints
    let edge = normalize(arm + vec2f(1e-4)) * (1.-smoothstep(0.,.038,gap)) * .56;
    n = normalize(n + (T * (edge.x + (r - 0.5) * 0.34) + B * (edge.y + (r2 - 0.5) * 0.3)) * seen - (T * grain.x + B * grain.y) * 1.9 * near);
  } else if (m == 16) {
    // one dressed block: tooled flat, worn at the corners, weathered in patches
    col *= (0.74 + 0.42 * n2.r) * (0.84 + 0.3 * leafN.r) * (0.86 + 0.26 * n1.r);
    col = mix(col, col * vec3f(0.72, 0.73, 0.66), smoothstep(0.56, 0.74, n1.g) * 0.55);
    col *= 1.0 - smoothstep(0.62, 0.72, leafN.a) * 0.24 * near;
    n = normalize(n - (T * grain.x + B * grain.y) * 1.5 * near);
  } else if (m == 28) {
    // Terra rossa under the hoe: crumbs of three sizes, one in a dozen a chip of limestone.
    let ground=wp.xz+.03*(n2.rg-.5);
    col*=(.7+.36*n1.r+.3*n2.g)*(.84+.32*leafN.r);
    n=normalize(n-(T*grain.x+B*grain.y)*1.7*near);
    if(dist<46.){
      for(var i=0;i<3;i++){
        let size=select(select(.0165,.037,i==1),.083,i==0);
        let clear=1.-smoothstep(.16*size,.62*size,dist*.00074);
        if(clear<.01){continue;}
        let q=ground/size+f32(i)*vec2f(17.3,5.1);
        let c=floor(q);
        var nearest=9.;var id=0.;var away=vec2f(0.);
        for(var y=-1;y<2;y++){for(var x=-1;x<2;x++){
          let k=c+vec2f(f32(x),f32(y));
          let h=fract(sin(vec3f(dot(k,vec2f(127.1,311.7)),dot(k,vec2f(269.5,183.3)),dot(k,vec2f(419.2,371.9))))*vec3f(4375.85,2197.13,3571.41));
          let d=q-k-h.xy;
          let turn=vec2f(cos(h.z*39.),sin(h.z*39.));
          let r=length(vec2f(dot(d,turn),dot(d,vec2f(-turn.y,turn.x))*(1.15+.8*h.x)))/(.26+.42*h.z*h.y+.1*h.x);
          if(r<nearest){nearest=r;id=fract(h.x*7.3+h.z*3.1);away=d;}
        }}
        let body=(1.-smoothstep(.6,1.04,nearest))*clear;
        let foot_=(1.-smoothstep(.9,1.8,nearest))*(1.-body)*clear;
        let lump=tint*mix(vec3f(.72,.69,.67),vec3f(1.5,1.56,1.6),id*id);
        let chip=vec3f(.45,.42,.35)*(.62+.6*fract(id*31.7));
        col=mix(col*(1.-.26*foot_),select(lump,chip,id>.925)*(.8+.4*leafN.g),body*.92);
        n=normalize(n+vec3f(away.x,0.,away.y)*1.5*body*smoothstep(.1,.9,nearest));
        ao*=1.-.16*foot_;
      }
    }
  } else if (m == 29) {
    // A loose block of limestone in the hand: the cliff scan at arm's length, unfolded, with pits and lichen.
    let size=max(foot.x,foot.y);
    let power=n*n*n*n;
    let weights=power/dot(power,vec3f(1.));
    let mip=max(.0,log2(max(.00001,size)*f32(textureDimensions(cliff).x)*.71));
    var g=vec3f(0.);var pigment=vec2f(0.);var bloom=vec4f(0.);
    for(var j=0;j<3;j++){
      if(weights[j]<.01){continue;}
      let along=select(vec3f(1.,0.,0.),vec3f(0.,0.,1.),j==0);
      let down=select(vec3f(0.,-1.,0.),vec3f(0.,0.,1.),j==1);
      let uv=vec2f(dot(wp,along),dot(wp,down))*.71;
      let tex=patchLevel(cliff,sr,uv,groundPatch(uv*1.49),mip);
      pigment+=tex.ba*weights[j];
      g+=(along*(tex.r-.5)-down*(tex.g-.5))*weights[j];
      bloom+=textureSampleLevel(nz,sr,uv*1.3,max(.0,log2(size*700.)))*weights[j];
    }
    col*=(.84+.3*bloom.g)*(1.+clamp(1.5*(pigment.x-.414)+.5*(pigment.y-.91),-.34,.3));
    let grey=smoothstep(.56,.66,bloom.r)*smoothstep(-.2,.6,n.y);
    let ochre=smoothstep(.7,.76,bloom.b)*smoothstep(.0,.7,n.y);
    col=mix(col,col*vec3f(.62,.64,.6),.7*grey);
    col=mix(col,vec3f(.36,.24,.07),.5*ochre);
    ao*=1.-.4*(1.-pigment.y);
    n=normalize(n+1.5*near*(g-dot(n,g)*n));
  } else if (m == 14) {
    // The bedding crosses triangle boundaries. Per-face UVs start anew
    // on every broken edge and cannot carry a fold across a buttress.
    let size=max(foot.x,foot.y);
    let sediment=vec2f(.03*wp.x+.017*wp.z,.046*wp.y+.012*wp.z-.008*wp.x);
    let strata=textureSampleLevel(nz,sr,sediment,max(.0,log2(size*32.)));
    let veinUV=vec2f(wp.x*.12-wp.z*.083,wp.y*.17+.036*wp.x+.031*wp.z)+strata.rg*.18;
    let veins=textureSampleLevel(nz,sr,veinUV,max(.0,log2(size*119.)));
    let fault=wp.y*.29+wp.x*.072-wp.z*.101+1.09*(strata.g-.5)+.34*(veins.r-.5);
    let vein=1.-smoothstep(.012,.143+min(.17,.28*size),abs(fract(fault)-.5));
    let patina=smoothstep(.4,.69,.41*strata.a+.34*veins.g+.25*veins.r);
    let mineral=mix(vec3f(.3,.276,.23),vec3f(.25,.252,.243),smoothstep(.31,.71,strata.b));
    col=mix(col,mineral,.45)*(.53+.48*strata.g+.35*veins.r+.12*n1.r)*(1.-.3*vein*near);
    col*=mix(vec3f(1.),vec3f(.7,.73,.58),patina*smoothstep(.1,.89,n.y));
    let detailed=1.-smoothstep(161.,512.,dist);
    if(detailed>.001){
      let q=wp+.62*(strata.rgb-.5)+.2*(veins.rgb-.5);
      let axisPower=n*n*n*n;
      let weights=axisPower/dot(axisPower,vec3f(1.));
      let mip=max(.0,log2(max(.00001,size)*f32(textureDimensions(cliff).x)*.116));
      var g=vec3f(0.);
      var pigment=vec2f(0.);
      for(var j=0;j<3;j++){
        let blend=weights[j];
        if(blend<.002){continue;}
        let along=select(vec3f(1.,0.,0.),vec3f(0.,0.,1.),j==0);
        let down=select(vec3f(0.,-1.,0.),vec3f(0.,0.,1.),j==1);
        let uv=vec2f(dot(q,along),dot(q,down))*.173;
        var tex=patchLevel(cliff,sr,uv,groundPatch(uv*1.49),mip);
        let grit=1.-smoothstep(.017,.078,size);
        if(grit>.005){
          let small=patchLevel(cliff,sr,uv*3.76+.035,groundPatch(uv*5.3),mip+1.91);
          tex+=(small-vec4f(.5,.5,.414,.91))*(.44*grit);
        }
        pigment+=tex.ba*blend;
        g+=(along*(tex.r-.5)-down*(tex.g-.5))*blend;
      }
      col*=1.+detailed*clamp(1.9*(pigment.x-.414)+.7*(pigment.y-.91),-.4,.42);
      ao*=1.-.62*detailed*(1.-pigment.y);
      n=normalize(n+2.01*detailed*(g-dot(n,g)*n));
    }
  } else if (m == 17) {
    // sprayed concrete, limewashed long ago: pale, faintly stained, a bloom of damp low down
    col *= (0.9 + 0.16 * n2.r) * (0.94 + 0.1 * leafN.r);
    col = mix(col, col * vec3f(0.8, 0.78, 0.72), smoothstep(0.5, 0.75, n3.r) * 0.35);
    n = normalize(n - (T * grain.x + B * grain.y) * 0.8 * near);
  } else if (m == 4) {
    // painted metal and hull paint, chipped and rust-run
    col *= 0.86 + 0.24 * n1.r;
    col = mix(col, vec3f(0.22, 0.09, 0.03), smoothstep(0.66, 0.8, n3.r * 0.55 + n2.g * 0.45) * age * 0.8);
    col *= 1.0 - smoothstep(0.55, 0.8, n4.a) * 0.18;
    rough = 1.0;
  } else if (m == 12) {
    // a working boat's planking (uv: along the hull, height above the waterline). Paint gone chalky in the SUN,
    // knocked through to the wood, rust weeping down from the fittings, weed and a salt tide-mark at the water
    col *= 0.72 + 0.5 * n1.r;
    col = mix(col, col * 0.62 + vec3f(0.16, 0.15, 0.13), smoothstep(0.45, 0.72, n4.g) * 0.75);
    col = mix(col, vec3f(0.23, 0.15, 0.085) * (0.6 + n2.r), smoothstep(0.6, 0.69, n2.g * 0.55 + n1.a * 0.45) * 0.9 * near);
    col = mix(col, vec3f(0.2, 0.075, 0.022), smoothstep(0.55, 0.74, n3.r) * 0.7);
    let strake = 1.0 - smoothstep(0.02, 0.13, fract(uvv.y * 5.4 + (n4.r - 0.5) * 0.18));
    col *= 1.0 - strake * 0.2 * near;
    let level = uvv.y + (n2.r - 0.5) * 0.2 + (n1.r - 0.5) * 0.08;
    col = mix(col, vec3f(0.52, 0.5, 0.41), smoothstep(0.17, 0.22, level) * (1.0 - smoothstep(0.24, 0.34, level)) * 0.65);
    col *= 1.0 - (1.0 - smoothstep(0.2, 0.3, level)) * 0.42;
    col = mix(col, vec3f(0.032, 0.052, 0.014) * (0.7 + n2.a), 1.0 - smoothstep(0.03, 0.16, level));
    n = normalize(n - (T * grain.x + B * grain.y) * 0.7 * near + B * strake * 0.25 * near);
  } else if (m == 13) {
    // sailcloth (uv: across the sail, up it, both 0..1): stitched panels, a grubby foot, a patch
    let panel = fract(uvv.y * 11.0 + uvv.x * 0.9);
    col *= 0.9 + 0.16 * n2.r;
    col *= 1.0 - (1.0 - smoothstep(0.0, 0.07, panel)) * 0.22;
    col = mix(col, col * vec3f(0.78, 0.68, 0.5), (1.0 - smoothstep(0.02, 0.3, uvv.y + (n1.r - 0.5) * 0.25)) * 0.7);
    col = mix(col, col * vec3f(0.82, 0.76, 0.66), smoothstep(0.56, 0.7, n4.r) * 0.6);
    if (abs(uvv.x - 0.46) < 0.13 && abs(uvv.y - 0.33) < 0.036) { col *= vec3f(0.84, 0.8, 0.7); }
  } else if (m == 7) {
    let weave=sin(uvv.x*431.)*sin(uvv.y*527.)*(1.-smoothstep(.003,.012,max(foot.x,foot.y)));
    col *= .76+.33*n2.r+.09*weave;
    n = normalize(n - (T * grain.x + B * grain.y) * 1.2);
  } else if (m == 9) {
    // leaves and blossom: ragged cut-outs
    if (leafN.a + (leafN.r - 0.5) * 0.7 < 0.5 + 0.06 * near) { discard; }
    let r = fract(sin(dot(floor(uvv * 7.0 + wp.xz), vec2f(12.9898, 78.233))) * 43758.5453);
    let green = mix(vec3f(0.022, 0.045, 0.011), vec3f(0.085, 0.108, 0.030), leafN.r);
    col = mix(green, tint * (0.7 + 0.6 * leafN.g), step(0.52, r));
  } else if (m == 10) {
    // Pale limestone slabs, worn to a polish. Setts of half the size pave the mountain village.
    // The pattern is continuous across the street triangles and the sloping square.
    let hill=wp.x>1468. && wp.x<1664. && wp.z>65. && wp.z<173.;
    let bed=select(.47,.27,hill);
    let s=coursed(uvv+.014*(n2.rg-.5),bed,select(.8,.43,hill),.3,47.);
    let pixel=max(foot.x,foot.y);
    let detail=1.-smoothstep(.12*bed,.55*bed,pixel);
    let gap=min(s.side,min(s.low,s.high));
    let joint=(1.-smoothstep(.004,.009+.65*pixel,gap))*detail;
    let body=limestone(tint);
    col=body*mix(1.,.82+.33*s.id.x,detail)*mix(vec3f(1.05,.99,.88),vec3f(.98,.99,.985),mix(.5,s.id.y,detail));
    col*=(.84+.2*n1.r+.12*n4.g)*(1.+near*((leafN.r-.5)*.16+(n2.r-.5)*.2));
    // foot traffic keeps the crowns clean, dust and a little moss stay in the seams
    let grime=smoothstep(.5,.72,n1.g*.55+n2.a*.3+leafN.a*.15);
    col*=mix(vec3f(1.),vec3f(.76,.735,.67),grime*.95);
    // the middle of each slab is worn a shade darker and smoother than its rim
    col*=1.-.09*detail*(1.-max(abs(s.at.x),abs(s.at.y)));
    col=mix(col,mix(vec3f(.2,.18,.13),vec3f(.14,.15,.075),smoothstep(.5,.66,n4.b)),joint*.72);
    rough=(1.-joint)*(1.-.6*grime)*(.55+.45*s.id.y);
    n=normalize(n+detail*(T*(.03*(s.id.x-.5)+.05*s.at.x*s.at.x*s.at.x)+B*(.03*(s.id.y-.5)+.05*s.at.y*s.at.y*s.at.y))-(T*grain.x+B*grain.y)*(.34+.4*grime)*near);
  } else if (m == 11) {
    // knotted mesh bunched in folds
    let k = (wp.xz + vec2f(wp.y * 0.7, -wp.y * 0.5)) * 11.0 + vec2f(n2.r, bx.a) * 5.0;
    let cord = max(smoothstep(0.55, 0.95, abs(sin(k.x + k.y * 0.4))), smoothstep(0.55, 0.95, abs(sin(k.y - k.x * 0.4))));
    col *= mix(1.0, mix(0.35, 2.1, cord), near) * (0.5 + 1.0 * n2.r);
    n = normalize(n - (T * grain.x + B * grain.y) * 3.0);
  }
  if(m>=22 && m<=25){
    // Sky-facing cap casts a recessed line. Splash dirt rises further
    // in sheltered pockets and streaks over the lime slurry.
    let run=smoothstep(.34,.73,.37*n1.g+.43*n3.a+.2*n2.b);
    let under=1.-smoothstep(.0,.19,uvv.y+.096*(n2.r-.5)-.14*run);
    let top=1.-smoothstep(.49,.72,uvv.y+.04*(n2.b-.5));
    if(m==25){
      let lost=n1.a*.41+n4.g*.27+n2.g*.16+leafN.r*.16+.13*under;
      let lime=smoothstep(.41,.49,lost);
      let plaster=mix(vec3f(.337,.243,.143),vec3f(.57,.505,.37),n1.r)*(.76+.29*n2.r+.15*leafN.a);
      col=mix(plaster,col,lime);
      ao=mix(1.,ao,lime)*(1.-.34*lime*(1.-smoothstep(.47,.53,lost)));
      n=normalize(mix(normalize(nrm)*select(-1.,1.,dot(nrm,V)>0.),n,.28+.72*lime));
    }
    let lichen=smoothstep(.49,.66,.53*run+.26*n2.r+.21*leafN.g);
    col*=mix(vec3f(1.),vec3f(.57,.62,.38),lichen*(.21+.67*under));
    col*=1.-.32*under-.18*run;
    ao*=.86+.14*top;
  }
  // Blocks and cut stone share the cliff's mineral grain. Anchor it in
  // world space so adjoining caps and corners don't repeat their UVs.
  let quarried=ashlar || m==5 || m==27;
  let reach=select(236.,74.,quarried);
  if((quarried || m==16 || (m>=22 && m<=25)) && dist<reach){
    let scale=select(.716,1.07,quarried);
    let rockUV=vec2f(.81*wp.x-.59*wp.z,-wp.y+.27*wp.z+.16*wp.x)*scale;
    let mip=log2(max(.0002,max(foot.x,foot.y)*scale*.66)*f32(textureDimensions(cliff).x));
    let stoneTex=patchLevel(cliff,sr,rockUV,groundPatch(rockUV*1.72),max(.0,mip));
    // The grain runs down a face. On a tread seen from above it would streak like marble.
    let contrast=select(.69,.42,quarried)*(1.-.66*smoothstep(.6,.9,n.y)*f32(m==16))*(1.-smoothstep(.31*reach,reach,dist));
    col*=1.+contrast*clamp(2.86*(stoneTex.b-.412)+.76*(stoneTex.a-.91),-.73,.86);
    let v=vec3f(.81,0.,-.59)*(stoneTex.r-.5)+vec3f(-.16,1.,-.27)*(stoneTex.g-.5);
    n=normalize(n+(v-dot(v,n)*n)*contrast*1.53);
    ao*=1.-.41*contrast*(1.-stoneTex.a);
  }
  // wet and weedy just above the water
  if(damaged && dist<78.){
    let stage=round(info.y/32.);
    let strength=stage/48.;
    let p=vec2f((kind-round(kind))*16.,info.y-stage*32.);
    let r=length(p);
    let limit=.12+strength*1.54;
    let aa=clamp(.62*max(foot.x,foot.y),.001,.046);
    let scuff=(1.-smoothstep(.024,.066+.15*strength,r+.084*(leafN.r-.5)));
    let q=p+min(1.,r*9.)*((n2.bg-vec2f(.5))*.064+(leafN.ar-vec2f(.5))*.021);
    var line=1.;
    for(var i=0;i<6;i++){
      let f=f32(i);
      let a=f*2.4+.33*sin(f*5.67);
      let d=vec2f(cos(a),sin(a));
      let along=dot(q,d);
      let across=dot(q,vec2f(-d.y,d.x));
      let crack=across+.026*sin(along*29.+a)+.011*sin(along*67.);
      let end=limit*(.68+.32*sin(4.2*f));
      let split=abs(crack-.47*(along-end*.34))+.75*max(0.,end*.34-along);
      line=min(line,max(max(-along,along-end),min(abs(crack),split+.003)));
    }
    let groove=.003+.011*strength*(1.-smoothstep(0.,limit,r));
    let fissure=(1.-smoothstep(groove-aa,groove+aa,line))*(1.-smoothstep(0.,limit*1.25,r));
    let lip=(1.-smoothstep(groove+.002,groove+.018+aa,line))*(1.-smoothstep(0.,limit,r));
    col=mix(col,col*1.42+vec3f(.048,.035,.022),max(scuff,lip));
    col*=1.-.93*fissure;
    ao*=1.-.68*fissure;
  }
  let wet = 1.0 - smoothstep(0.25, 0.75, wp.y + (n2.r - 0.5) * 0.35);
  if (ashlar || m == 5 || m == 14 || m == 16) { col = mix(col, vec3f(0.04, 0.05, 0.02), wet * 0.8); }

  let shadow = weatherLight(wp)*sunAt(wp + normalize(nrm) * select(-0.45, 0.45, dot(nrm, V) > 0.0), 1.2, smat, smap, sh, wmat, wmap, cmat, cmap);
  let lit = max(dot(n, SUN), 0.0);
  let hemi = n.y * 0.5 + 0.5;
  // light bounced up off sunlit stone and water
  // how much sky this spot sees between the roofs round it; the rest is light off the walls opposite
  let open = skyView(hmap, sr, wp, n);
  let amb = mix(GNDAMB * 1.1, SKYAMB, hemi * 0.75 + 0.25 * open) * (0.3 + 0.7 * open) + vec3f(0.17, 0.115, 0.068) * (1.0 - open) * (0.75 + 0.25 * dot(n, -SUN));
  let day = daylight(wp);
  // Porous walls take up wind-blown rain more slowly than exposed paving.
  // The shared field keeps roof tiles and masonry damp as the front leaves.
  let weather=weatherAt(wp.xz);
  // Rain falls straight down: level stone is soaked wherever it sees some sky, even in a narrow street.
  let level=smoothstep(.72,.95,nrm.y);
  let rainCover=day*mix(open*clamp(.29+.63*n.y+.22*n.x+.16*n.z,0.,1.),smoothstep(.02,.20,open),level);
  let runnel=smoothstep(.32,.81,n3.r+.16*n1.r);
  let soak=clamp((weather.y*.86+weather.x*.14)*rainCover*mix(.67+.61*runnel,1.04+.14*runnel,level),0.,1.);
  let porous=(m==0 || m==1 || m==3 || m==5 || m==10 || m==14 || m==15 || m==16 || (m>=22 && m<=25) || m==27 || m==28 || m==29);
  if(porous){col*=mix(vec3f(1.),mix(vec3f(.61,.64,.68),vec3f(.39,.40,.42),level),soak);}
  let cover=snowCover(wp.y);
  if(cover>.01 && (porous || m==6 || m==9)){
    let powder=smoothstep(.08,.91,cover*(.61+.45*n1.r+.21*n2.a));
    let stick=smoothstep(.34,.89,n.y+.19*(leafN.r-.5))*smoothstep(.38,.9,day);
    col=mix(col,vec3f(.76,.82,.87)*(.82+.24*n2.r+.1*leafN.b),powder*stick);
  }
  let local=localLight(wp,n);
  var out = col * (SUNCOL * lit * shadow * 0.9 + amb * 0.84 * ao * day + lampLight(wp) + local);
  if(solar.headlights[0].w>0. && dist<175. && m!=8 && m!=20){
    out+=col*trafficLight(wp,n,cam,soak);
  }

  if(m==20){
    let enamel=textureSampleGrad(signs,sr,uvv,uvDx,uvDy).rgb;
    out=enamel*(SKYAMB*1.7+vec3f(.095)+SUNCOL*lit*shadow*.56+local*2.);
    // Top seven rows are highway legends, the remaining rows belong
    // to street businesses. A warm sign light skims the upper rail.
    let row=(1.-uvv.y)*${signRows}.;
    if((row>7. && row<15.) || (row>21. && row<26.)){
      let rail=1.-fract(row);
      let business=smoothstep(5.5,6.6,solar.sun.w)*(1.-smoothstep(22.6,24.,solar.sun.w));
      out+=enamel*solar.phase.x*business*vec3f(.91,.56,.29)*(.31+rail*rail);
    }
  }
  let R = reflect(-V, n);
  if(porous && soak>.005){
    let fresnel=.035+.39*pow(1.-clamp(dot(n,V),0.,1.),4.);
    let highlight=SUNCOL*shadow*pow(clamp(dot(R,SUN),0.,1.),58.+123.*soak);
    out+=soak*(highlight*.54+fresnel*(1.-.8*level)*SKYAMB*(.45+.55*R.y));
    // A thin sheet of water gathers in the worn hollows of the paving and mirrors the sky.
    let film=level*(1.-cover)*smoothstep(.30,.72,soak*(.70+.62*n1.g)-.30*n2.b);
    if(film>.01){
      let ring=dropNormal(wp.xz,solar.weather.z,dist,weather.x*rainCover)*(1.-frostAt(wp.y));
      let still=normalize(vec3f(n.x*.22+ring.x*.17,1.,n.z*.22+ring.y*.17));
      let back=reflect(-V,still);
      let mirror=.02+.98*pow(1.-clamp(dot(still,V),0.,1.),5.);
      let above=skyWithClouds(normalize(vec3f(back.x,abs(back.y)+.02,back.z)),dome,ssky,2.).rgb;
      out=mix(out,mix(amb*.34,above,open),film*mirror);
    }
  }
  if(m==10){
    // the shine of the riva: a broad glint towards the sun and the sky at a low angle
    let F=.022+.4*pow(1.-clamp(dot(n,V),0.,1.),5.);
    out+=rough*(.75*F*mix(SKYAMB*.9,SKYAMB*1.5,clamp(R.y*2.,0.,1.))*ao*open*day+SUNCOL*shadow*.05*pow(clamp(dot(R,SUN),0.,1.),22.));
  }
  if (m == 2 || m == 8) {
    let up = vec3f(R.x, abs(R.y) + 0.02, R.z);
    let sky = skyWithClouds(normalize(up), dome, ssky, 2.0).rgb;
    let F = 0.1 + 0.9 * pow(1.0 - max(dot(n, V), 0.0), 4.0);
    // some rooms have a curtain drawn, some are dark
    var inside = tint;
    var glassy = 1.0;
    var interiorGlow = vec3f(0.);
    if (uvv.y < -50.0) {
      // glazing bars: the uv of a window pane runs -1..1 across and 0..1 up
      let windowId = floor((-uvv.y - 100.0) * 0.25 + 0.75);
      let room = windowId % 10.;
      let q = vec2f(uvv.x, uvv.y + 100.0 + 4.0 * windowId);
      let gather = 0.72 + 0.28 * sin(q.x * 34.0 + sin(q.y * 5.0 + room) * 1.5);
      let linen = mix(vec3f(0.36, 0.33, 0.27), vec3f(0.3, 0.24, 0.16), fract(room * 0.37)) * gather;
      // drawn right across, held back to the sides, a half blind, or nothing but a dark room
      var veil = 0.0;
      if (room > 7.5) { veil = 1.0; } else if (room > 4.5) { veil = step(0.45 + 0.28 * (1.0 - q.y) * (1.0 - q.y), abs(q.x)); } else if (room > 3.5) { veil = step(0.5, q.y); }
      // Trace a ray through the pane in metres. Each invocation terminates
      // on a side wall, floor, ceiling or back wall of the same room.
      let seed=fract(windowId*.618034+.16);
      let depth=2.7+seed*2.2;
      let origin=vec3f(q.x*.57,.85+q.y*1.38,0.);
      let ray=vec3f(-dot(T,V),-dot(B,V),max(.001,dot(n,V)));
      let bound=vec3f(select(-1.91,1.91,ray.x>=0.),select(0.,3.18,ray.y>=0.),depth);
      let extent=abs(bound-origin)/max(abs(ray),vec3f(.0001));
      let travel=min(extent.x,min(extent.y,extent.z));
      let hit=origin+ray*travel;
      let aa=clamp(max(foot.x,foot.y)*1.8,.008,.26);
      var colour=mix(vec3f(.52,.37,.24),vec3f(.28,.4,.41),seed);
      if(travel==extent.y){
        let floorboard=.12+.04*step(.07,fract(hit.x*5.));
        colour=select(vec3f(floorboard,.084,.042),vec3f(.65,.59,.48),ray.y>0.);
      }else{
        let wallX=select(hit.z-depth*.5,hit.x,travel==extent.z);
        let picture=max(abs(wallX+seed-.5)-.48,abs(hit.y-1.67)-.37);
        let art=mix(vec3f(.09,.18,.15),vec3f(.37,.49,.54),smoothstep(1.55-aa,1.55+aa,hit.y+.13*sin(wallX*6.)));
        colour=mix(colour,vec3f(.086,.045,.023),1.-smoothstep(-aa,aa,picture));
        colour=mix(colour,art,1.-smoothstep(-aa,aa,picture+.069));
        colour*=.32+.68*smoothstep(.1-aa,.1+aa,hit.y);
      }
      let toLight=hit-vec3f(.63-seed,2.56,depth*.56);
      let bounce=colour*(.24+3.65/(1.+dot(toLight,toLight)));
      let detail=1.-smoothstep(.058,.28,max(foot.x,foot.y));
      inside = mix(mix(tint,bounce*.24,detail),linen,veil*.85);
      let hour=select(solar.sun.w,solar.sun.w+24.,solar.sun.w<12.);
      let bedtime=21.6+4.45*fract(windowId*.38197+.45);
      let awake=max(1.-smoothstep(bedtime,bedtime+.4,hour),smoothstep(29.+seed,30.+seed,hour));
      let light=solar.phase.x*awake*smoothstep(.17,.26,seed);
      let bulb=mix(vec3f(2.9,1.52,.64),vec3f(1.58,1.89,2.24),smoothstep(.77,.99,seed));
      interiorGlow=bulb*light*mix(mix(vec3f(.16,.13,.1),bounce,detail),linen*.85,veil*.89);
      glassy = mix(1.0, 0.6, veil);
      let bar = max(step(abs(q.x), 0.07), step(abs(q.y - 0.62), 0.028));
      let edge = max(step(0.9, abs(q.x)), step(0.46, abs(q.y - 0.5)));
      if (max(bar, edge) > 0.5) { return vec4f(aerial(vec3f(0.46, 0.4, 0.3) * (SUNCOL * lit * shadow * 0.9 + amb * 0.8), cam, wp), 2.0 + log(max(dist, 1.0))); }
    }
    out = inside * (amb * 0.55 + SUNCOL * lit * shadow * 0.22) + sky * F * 0.75 * glassy * day;
    out += SUNCOL * pow(max(dot(R, SUN), 0.0), 260.0) * shadow * 5.0;
    // Street lanterns share the clock of the pools of light. Fixtures
    // inside the tunnel remain lit in daylight.
    if (m == 8) { out += vec3f(3.4,2.2,.9)*5.*max(solar.phase.x,1.-day); }
    if (m == 2 && distance(wp,FARO)<2.59) {
      let beam = faroHeading();
      let lens = pow(max(dot(beam,normalize(wp-FARO)),0.0),8.0);
      let flash = pow(max(dot(beam,normalize(cam-FARO)),0.0),112.0);
      out += vec3f(1.0,.82,.53)*faroLight()*(.73 + lens*4.3 + flash*14.0);
    }
    out+=interiorGlow;
  }
  if (m == 18) {
    out += SUNCOL * pow(max(dot(R, SUN), 0.0), 17.0) * shadow * 0.088;
  }
  if (m == 4 || m == 6 || m == 12) {
    let F = 0.04 + 0.96 * pow(1.0 - max(dot(n, V), 0.0), 5.0);
    out += SUNCOL * pow(max(dot(R, SUN), 0.0), 55.0) * shadow * 0.45 + SKYAMB * F * 0.45 * day;
  }
  if (m == 7 || m == 9 || m == 13) {
    // cloth and leaves let the SUN through
    out += col * SUNCOL * max(dot(-n, SUN), 0.0) * 0.5 * shadow;
  }
  if (m == 19) {
    // Local metres from the spindle. Keep the hands legible at road distance.
    let hourAngle = 0.52359878 * solar.sun.w;
    let minuteAngle = 6.2831853 * fract(solar.sun.w);
    let hr = vec2f(sin(hourAngle), cos(hourAngle));
    let mn = vec2f(sin(minuteAngle), cos(minuteAngle));
    let aa = clamp(max(foot.x, foot.y) * 0.55, 0.009, 0.056);
    let dMin = length(uvv - mn * clamp(dot(uvv, mn), -0.12, 0.97)) - 0.034;
    let dHr = length(uvv - hr * clamp(dot(uvv, hr), -0.08, 0.66)) - 0.06;
    let ink = 1.0 - smoothstep(-aa, aa, min(length(uvv) - 0.097, min(dMin, dHr)));
    let ivory = tint * (vec3f(0.54 + 0.46 * max(0.0, dot(n, SUN)) * shadow) + solar.phase.x * vec3f(0.48, 0.26, 0.12));
    out = mix(ivory, vec3f(0.023, 0.018, 0.014), ink);
  }
  out = aerial(out, cam, wp);
  return vec4f(out, 2.0 + log(max(dist, 1.0)));
}
// The local rock is grey-white. Older plans asked for a yellow sandstone.
fn limestone(c:vec3f)->vec3f{
  let l=dot(c,vec3f(.3,.59,.11));
  return min(mix(c,l*vec3f(1.07,1.,.86),.62)*1.2,vec3f(.66,.63,.56));
}
// Squared stones in beds of uneven height. Rows share their beds, neighbours their upright joints.
// side, low and high are metres to the nearest edges, at runs -1..1 across the stone.
struct Stone { id:vec2f, side:f32, low:f32, high:f32, at:vec2f };
fn coursed(p:vec2f,bed:f32,run:f32,wild:f32,salt:f32)->Stone{
  let v=p.y/bed;
  var row=floor(v);
  var lo=row+wild*(hash1(row+salt)-.5);
  if(v<lo){ row-=1.; lo=row+wild*(hash1(row+salt)-.5); }
  var hi=row+1.+wild*(hash1(row+1.+salt)-.5);
  if(v>=hi){ row+=1.; lo=hi; hi=row+1.+wild*(hash1(row+1.+salt)-.5); }
  let key=row*91.+salt;
  let u=p.x/run+fract(row*.5)+.5*hash1(row*3.+salt+17.);
  var k=floor(u);
  if(u<k+.62*hash1(k+key)){ k-=1.; }
  let start=k+.62*hash1(k+key);
  let end=k+1.+.62*hash1(k+1.+key);
  let id=vec2f(hash1(k*3.+key*7.+411.),hash1(k*5.+key*3.+77.));
  return Stone(id,min(u-start,end-u)*run,(v-lo)*bed,(hi-v)*bed,2.*vec2f((u-start)/(end-start),(v-lo)/(hi-lo))-1.);
}
fn hash1(x: f32) -> f32 { return fract(sin(x * 12.9898 + 4.1414) * 43758.5453); }
${lattice}
${scans}
${impacts}
`, [skyLib, shadowLib, tunnelLib, heightLib]);

export function builtMaterial(deps, transform = null) {
  const mat = new THREE.NodeMaterial();
  mat.side = THREE.DoubleSide;
  const nz = texture(deps.noise2D);
  const dome = texture(deps.sky.texture);
  mat.fragmentNode = builtShade({
    wp: transform?.wp ?? positionWorld, nrm: transform?.nrm ?? normalWorld, tint4: attribute('tint', 'vec4'), uvv: attribute('uv', 'vec2'), info: attribute('info', 'vec2'),
    cam: U.camPos, hmap: texture(deps.heights), signs:texture(deps.signs),
    nz, sr: sampler(nz), cliff:texture(deps.cliff), dome, ssky: sampler(dome), ...lightInputs(deps),
  });
  return mat;
}
