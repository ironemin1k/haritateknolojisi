// The ground: one warped grid, fine under the town and coarse out to the mountains, and the coast map the sea reads.
import {arcoMarino} from './shelves.js';
import {lake,reflection,shore,skyline} from './lago.js';
import {basin,width as basinWidth,height as basinHeight,drainage} from './catchment.js';
import {lattice, scans, impacts} from '../core/surfaces.js';
import * as THREE from 'three/webgpu';
import { wgslFn, texture, texture3D, sampler, positionWorld, positionLocal, normalWorld, uv, vec3 } from 'three/tsl';
import { config } from '../config.js';
import {landTiles} from './land-tiles.js';
import { U } from '../core/uniforms.js';
import { smoothstep, lerp, fbm2, hash } from '../core/math.js';
import { skyLib, shadowLib, tunnelLib, lightInputs, LIGHT_PARAMS } from '../sky/lib.js';
import {grid as valleyGrid,heights as valleyHeights,crops as cropMap,layout,survey,maskPixels,headings} from './fields.js';
import {floodplain,waterLevel} from '../road/alba.js';
import {nearValley} from '../road/valle.js';
import { nearest, roadAt, AT, TUNNEL } from '../road/path.js';
import { trailMask, textureMask, width as fieldWidth } from '../road/hills.js';
import { heightLib } from './heights.js';
import { shingleLib } from '../ocean/shingle.js';
import { groundHeight, stackBed, inland, wildness, breakwaterDistance, openness, cove, rockCoast, spilja } from './land.js';
import { bounds, forestMask, trail, gravel, rio } from './bosco.js';
import { beach, beachVertex } from './lido.js';
export const woodGrid=new Float32Array(bounds.w*bounds.h);

// [coordinate, spacing there]: fine along the coast road and under the town, kilometres apart at the rim
const ALONG = [[-7400, 620], [-2400, 190], [-700, 16], [-345, 3], [-170, 1.8], [420, 1.8], [1640, 2.1], [1760, 5], [2300, 60], [4200, 260], [7400, 700]];
const ACROSS = [[-6100, 560], [-2200, 150], [-700, 18], [-200, 3], [-60, 1.7], [215, 1.7], [540, 2.1], [620, 12], [900, 60], [1600, 260]];
function lines(stops, k) {
  const out = [stops[0][0]];
  let i = 0;
  while (out[out.length - 1] < stops[stops.length - 1][0]) {
    const at = out[out.length - 1];
    while (i < stops.length - 2 && at >= stops[i + 1][0]) i++;
    const f = (at - stops[i][0]) / (stops[i + 1][0] - stops[i][0]);
    out.push(at + Math.exp(lerp(Math.log(stops[i][1]), Math.log(stops[i + 1][1]), f)) / k);
  }
  // Refine distant silhouettes in pairs, retaining every old grid vertex
  // and the original diagonal pattern underneath the inhabited districts.
  for(let k=out.length-2;k>=0;--k){
    const gap=out[k+1]-out[k], alpine=stops===ACROSS ? out[k]<-2790 :
      (out[k]>3350 || out[k]<-1600);
    const n=2*Math.floor(gap/(alpine ? 27 : 52));
    if(n)out.splice(k+1,0,...Array.from({length:n},(_,j)=>out[k]+gap*(j+1)/(n+1)));
  }
  return out;
}

/** Where a strip of finer ground lies along the road, the wide grid ducks under it. */
const STRIP = 13;
const fine = (s) => s < AT.gate - 14 && (s < TUNNEL.s0 - 1 || s > TUNNEL.s1 + 1);

// A stitched five-metre grid extends the continuous land mesh northward.
export {valleyGrid,valleyHeights,cropMap};
function gridGeometry() {
  const k = config.terrain * 0.68, xs = lines(ALONG, k), zs = lines(ACROSS, k);
  // Keep the existing sample positions around the old districts intact.
  const last=xs.findLastIndex(x=>x<1760);
  xs.splice(last+1,xs.findIndex(x=>x>2500)-last-1,...Array.from({length:148},(_,i)=>xs[last]+5*(i+1)));
  // The needles above the eastern bay and the wall at the western cape are
  // narrower than the wide columns. Split those, keeping every old one. The
  // columns at x -1600 and 3400 stay as they are: the mountain survey meets them.
  for(let i=xs.length-2;i>=0;i--)for(const [a,b,step] of [[-910,-690,8],[2490,3330,6.5]]){
    const gap=xs[i+1]-xs[i],n=Math.ceil(gap/step)-1;
    if(xs[i]>a && xs[i]<b && n>0)xs.splice(i+1,0,...Array.from({length:n},(_,j)=>xs[i]+gap*(j+1)/(n+1)));
  }
  const nx = xs.length - 1, nz = zs.length - 1;
  // Subdivide the terrace only. Its dirt roads and the toe of the rock face
  // are narrower than a cell of the distant mountain grid.
  const ix=xs.findIndex(x=>x>1292),ex=xs.findIndex(x=>x>1555);
  const iz=zs.findIndex(z=>z>384),ez=zs.findIndex(z=>z>526);
  const sub=Math.max(3,Math.ceil(2.15/k/.68)),w=(ex-ix)*sub,h=(ez-iz)*sub;
  const coarse=(nx+1)*(nz+1),wood=coarse+(w+1)*(h+1);
  const lido=wood+bounds.w*bounds.h, valley=lido+beach.w*beach.h;
  // Retain the coarser offshore mesh between reefs. Near each tidal
  // shelf the visual and collision meshes meet at whole metre corners.
  const reefs=[{x:791,z:479,w:268,h:213},{x:691,z:238,w:99,h:111},
    {x:407,z:482,w:242,h:171},{x:-667,z:467,w:337,h:211}];
  let count=valley+valleyHeights.length;
  for(const reef of reefs){
    const {x,z,w,h}=reef;
    reef.start=count;
    reef.l=xs.findLastIndex(v=>v<x);
    reef.r=xs.findIndex(v=>v>x+w-1);
    reef.t=zs.findLastIndex(v=>v<z);
    reef.b=zs.findIndex(v=>v>z+h-1);
    count+=w*h;
  }
  const {x:vx,z:vz,w:vw,h:vh,step:vs}=valleyGrid;
  const x1=xs.findLastIndex(x=>x<vx),x2=xs.findIndex(x=>x>vx+(vw-1)*vs);
  const z1=zs.findLastIndex(z=>z<vz),z2=zs.findIndex(z=>z>vz+(vh-1)*vs);
  const ax=xs.findLastIndex(x=>x<=bounds.x),bx=xs.findIndex(x=>x>=bounds.x+bounds.w-1);
  const az=zs.findLastIndex(z=>z<=bounds.z),bz=zs.findIndex(z=>z>=bounds.z+bounds.h-1);
  const pos = new Float32Array(count * 3), info = new Float32Array(count * 2), index = [];
  let o = 0, q = 0;
  for (const z of zs) for (const x of xs) {
    let y = groundHeight(x, z);
    const n = y > 4 ? nearest(x, z) : null;
    const duck = n && n.d < 24 && fine(n.s) ? 1 - smoothstep(STRIP - 3.5, STRIP - 0.5, Math.abs(n.u) - roadAt(n.s).hw) : 0;
    if (duck > 0) {
      // on a steep cutting going down is not enough, it has to end up behind the face: take the lowest ground round about
      let low = y;
      for (let k = 0; k < 8; k++) low = Math.min(low, groundHeight(x + Math.cos(k * 0.785) * 2.6, z + Math.sin(k * 0.785) * 2.6));
      const meadow = n.u>0 ? smoothstep(0,10,fieldWidth(n.s)) : 0;
      y = lerp(y,lerp(low-1.4,y-.12,meadow),duck);
    }
    pos[o++] = x;
    pos[o++] = y;
    pos[o++] = z;
    info[q++] = wildness(x, z) + textureMask(x,z)*3;
    info[q++] = inland(x, z);
  }
  const row = nx + 1;
  for(let j=0;j<=h;j++) for(let i=0;i<=w;i++){
    const u=ix+i/sub,v=iz+j/sub,cell=Math.floor(v)*row+Math.floor(u);
    const a=u%1,b=v%1;
    const sample=(buf,stride,component)=>{
      const at=k=>buf[(cell+k)*stride+component];
      return lerp(lerp(at(0),at(1),a),lerp(at(row),at(row+1),a),b);
    };
    const x=sample(pos,3,0),z=sample(pos,3,2),n=nearest(x,z);
    const blend=n ? smoothstep(9,16,n.u)*smoothstep(0,sub,Math.min(i,j,w-i,h-j)) : 0;
    const y=sample(pos,3,1),mask=sample(info,2,0);
    pos[o++]=x;pos[o++]=blend?lerp(y,groundHeight(x,z),blend):y;pos[o++]=z;
    info[q++]=blend?lerp(mask,wildness(x,z)+textureMask(x,z)*3,blend):mask;
    info[q++]=sample(info,2,1);
    if(i<w && j<h) {
      const p=coarse+j*(w+1)+i;
      index.push(p,p+w+1,p+1,p+1,p+w+1,p+w+2);
    }
  }
  // Join the original mountain mesh to a metre grid. The border stitches use
  // the actual outer vertices, so no T junctions can open up on the skyline.
  const {w:ww,h:wh}=bounds;
  for(let j=0;j<wh;j++)for(let i=0;i<ww;i++){
    const x=bounds.x+i,z=bounds.z+j,n=j*ww+i,t=wood+n;
    const mask=forestMask(x,z);
    woodGrid[n]=groundHeight(x,z);
    pos[o++]=x;pos[o++]=woodGrid[n];pos[o++]=z;
    // Values above the trail range [1,4] describe exposed river gravel.
    info[q++]=lerp(lerp(wildness(x,z),Math.max(1,4-trail(x,z)/1.2),mask),9,gravel(x,z));
    info[q++]=inland(x,z);
    if(i+1<ww&&j+1<wh)index.push(t,t+ww,t+1,t+1,t+ww,t+ww+1);
  }
  function join(outer,inner,axis,flip){
    let i=0,j=0;
    while(i+1<outer.length || j+1<inner.length){
      const a=outer[i],b=inner[j];
      const c=j+1===inner.length || (i+1<outer.length &&
        pos[3*outer[i+1]+axis]<pos[3*inner[j+1]+axis]) ? outer[++i] : inner[++j];
      if(flip)index.push(b,a,c);else index.push(a,b,c);
    }
  }
  const list=(start,step,n)=>Array.from({length:n},(_,i)=>start+i*step);
  join(list(az*row+ax,1,bx-ax+1),list(wood,1,ww),0,false);
  join(list(bz*row+ax,1,bx-ax+1),list(wood+(wh-1)*ww,1,ww),0,true);
  join(list(az*row+ax,row,bz-az+1),list(wood,ww,wh),2,true);
  join(list(az*row+bx,row,bz-az+1),list(wood+ww-1,ww,wh),2,false);
  const lx=xs.findLastIndex(x=>x<beach.x),rx=xs.findIndex(x=>x>beach.x+beach.w-1);
  const lz=zs.findLastIndex(z=>z<beach.z),rz=zs.findIndex(z=>z>beach.z+beach.h-1);
  for(let j=0;j<beach.h;j++)for(let i=0;i<beach.w;i++){
    const x=beach.x+i,z=beach.z+j,n=j*beach.w+i,t=lido+n;
    pos[o++]=x;pos[o++]=beachVertex(x,z,n);pos[o++]=z;
    info[q++]=wildness(x,z);info[q++]=inland(x,z);
    if(i+1<beach.w&&j+1<beach.h)index.push(t,t+beach.w,t+1,t+1,t+beach.w,t+beach.w+1);
  }
  join(list(lz*row+lx,1,rx-lx+1),list(lido,1,beach.w),0,false);
  join(list(rz*row+lx,1,rx-lx+1),list(lido+(beach.h-1)*beach.w,1,beach.w),0,true);
  join(list(lz*row+lx,row,rz-lz+1),list(lido,beach.w,beach.h),2,true);
  join(list(lz*row+rx,row,rz-lz+1),list(lido+beach.w-1,beach.w,beach.h),2,false);
  for(let j=0;j<vh;j++)for(let i=0;i<vw;i++)
    valleyHeights[j*vw+i]=groundHeight(vx+i*vs,vz+j*vs);
  survey();
  const rows=headings();
  for(let j=0;j<vh;j++)for(let i=0;i<vw;i++){
    const x=vx+i*vs,z=vz+j*vs,k=j*vw+i,t=valley+k;
    pos[o++]=x;pos[o++]=valleyHeights[k];pos[o++]=z;
    const p=nearValley(x,z);
    const verge=p&&p.y-valleyHeights[k]<5?p.d-p.hw:100;
    info[q++]=smoothstep(-1.2,3.9,verge);
    info[q++]=8192+rows[k]*64;
    if(i+1<vw&&j+1<vh)index.push(t,t+vw,t+1,t+1,t+vw,t+vw+1);
  }
  const edgeStart=index.length;
  join(list(z1*row+x1,1,x2-x1+1),list(valley,1,vw),0,false);
  join(list(z2*row+x1,1,x2-x1+1),list(valley+(vh-1)*vw,1,vw),0,true);
  join(list(z1*row+x1,row,z2-z1+1),list(valley,vw,vh),2,true);
  join(list(z1*row+x2,row,z2-z1+1),list(valley+vw-1,vw,vh),2,false);
  const stitches=Uint32Array.from(index.slice(edgeStart));
  for(const {x,z,w,h,start,l,r,t,b} of reefs){
    for(let j=0;j<h;j++)for(let i=0;i<w;i++){
      const k=start+j*w+i,X=x+i,Z=z+j;
      pos[o++]=X;pos[o++]=groundHeight(X,Z);pos[o++]=Z;
      info[q++]=1;info[q++]=inland(X,Z);
      if(i+1<w&&j+1<h)index.push(k,k+w,k+1,k+1,k+w,k+w+1);
    }
    join(list(t*row+l,1,r-l+1),list(start,1,w),0,false);
    join(list(b*row+l,1,r-l+1),list(start+(h-1)*w,1,w),0,true);
    join(list(t*row+l,row,b-t+1),list(start,w,h),2,true);
    join(list(t*row+r,row,b-t+1),list(start+w-1,w,h),2,false);
  }
  // from the sea inland: the hills stand behind one another, and the one in front should be drawn first
  for (let j = nz - 1; j >= 0; j--) {
    for (let i = 0; i < nx; i++) {
      if(i>=x1 && i<x2 && j>=z1 && j<z2)continue;
      if(i>=ix && i<ex && j>=iz && j<ez)continue;
      if(i>=ax && i<bx && j>=az && j<bz)continue;
      if(i>=lx && i<rx && j>=lz && j<rz)continue;
      if(reefs.some(p=>i>=p.l && i<p.r && j>=p.t && j<p.b))continue;
      const a = j * row + i, b = a + 1, c = a + row, d = c + 1;
      // nothing to draw under deep water
      if (pos[a * 3 + 1] < -9 && pos[b * 3 + 1] < -9 && pos[c * 3 + 1] < -9 && pos[d * 3 + 1] < -9) continue;
      if ((i + j) & 1) index.push(a, c, b, b, c, d); else index.push(a, c, d, a, d, b);
    }
  }
  console.log(`[land] ${(pos.length / 3e3).toFixed(0)}k points`);
  const mesh=ground(pos,info,index);
  mesh.userData.outer={row,rows:nz+1,x1,x2,z1,z2,stitches};
  return mesh;
}

function ground(pos, info, index) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(info), 2));
  g.setIndex(index);
  g.computeVertexNormals();
  return g;
}

/** Rock in slanting beds, each split into blocks of its own length, and each block standing out or set back (-0.5..0.5). */
function ledges(s, y, side, thick, long) {
  const bed = (y + s * 0.16 * side + (fbm2(s * 0.05, y * 0.05 + 4, 2) - 0.5) * 3) / thick, b = Math.floor(bed), own = hash(b * 7.7 + side);
  const along = s / (long * (0.7 + own * 0.9)) + own * 13, c = Math.floor(along), f = along - c;
  const here = hash(c * 3.1 + b * 17.3 + side * 5), next = hash((c + 1) * 3.1 + b * 17.3 + side * 5);
  // a joint between two neighbours is a step, and a bed hangs a little over the one below it
  return lerp(here, next, smoothstep(0.86, 1, f)) * 0.75 + own * 0.25 - 0.5 + (bed - b - 0.5) * 0.22;
}

/** The verge, the cut rock and the lip of the cliff within a dozen metres of the road: seen from close by, at speed. */
function stripGeometry(side, s0, s1) {
  const edge = side > 0 ? [0.45, 0.8, 1.0] : [0.55, 0.95, 1.2], first = edge[edge.length - 1], more = Math.round(22 * Math.sqrt(config.terrain)), w = edge.length + more, FINE = 46;
  const pos = [], info = [], index = [], n = Math.ceil((s1 - s0) / (0.52 / config.terrain));
  for (let i = 0; i <= n; i++) {
    const s = lerp(s0, s1, i / n), r = roadAt(s, {});
    const at = (off) => { const u = side * (r.hw + off), x = r.x - r.hz * u, z = r.z + r.hx * u; return [off, groundHeight(x, z), x, z]; };
    // the points are spread evenly along the slope, so a sheer face gets as many as a gentle one
    const path = Array.from({ length: FINE + 1 }, (_, k) => at(first + (STRIP - first) * (k / FINE) ** 1.5)), run = [0];
    for (let k = 1; k <= FINE; k++) run.push(run[k - 1] + Math.hypot(path[k][0] - path[k - 1][0], path[k][1] - path[k - 1][1]));
    const row = edge.map(at);
    for (let j = 1, k = 0; j <= more; j++) {
      const want = (run[FINE] * j) / more;
      while (k < FINE - 1 && run[k + 1] < want) k++;
      row.push(at(lerp(path[k][0], path[k + 1][0], (want - run[k]) / Math.max(run[k + 1] - run[k], 1e-6))));
    }
    row.forEach(([off, y, x, z], j) => {
      const a = row[Math.max(0, j - 1)], b = row[Math.min(w - 1, j + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, out = -(b[1] - a[1]) / l, up = (b[0] - a[0]) / l;
      // broken rock: knocked about most on the steep part, not at all where it meets the road or the wide grid
      const loose = smoothstep(1.0, 2.0, off) * (1 - smoothstep(8.5, STRIP - 0.3, off)), sheer = smoothstep(0.9, 0.6, up);
      let k = (fbm2(x * 0.42 + 3, z * 0.42 + y * 0.13, 3) - 0.5) * 1.7;
      if (sheer > 0.01) k += sheer * (ledges(s, y, side, 1.5, 2.6) * 1.15 + ledges(s + 91, y + 7, side, 0.62, 1.15) * 0.42);
      const field = side>0 ? smoothstep(0,10,fieldWidth(s)) : 0;
      k *= loose * (1-field);
      // it never leans out over the kerb
      const move = Math.max(off + out * k, Math.min(off, 1.05)) - off;
      pos.push(x - r.hz * side * move, y + up * k - (j === w - 1 ? 0.25*(1-field) : 0), z + r.hx * side * move);
      info.push(Math.max(wildness(x, z), smoothstep(0.9, 1.6, off)) + trailMask(s,side*(r.hw+off))*3, inland(x, z));
    });
  }
  for (let i = 0; i < n; i++) for (let j = 0; j < w - 1; j++) {
    const a = i * w + j, b = a + 1, c = a + w, d = c + 1;
    if (side > 0) index.push(a, b, c, b, d, c); else index.push(a, c, b, b, c, d);
  }
  return ground(pos, info, index);
}

const groundShade = wgslFn(/* wgsl */`
fn groundShade(wp: vec3f, nrm: vec3f, info: vec2f, cam: vec3f, time:f32,
  log0:vec4f, log1:vec4f, thirdLog:vec4f, contacts:vec3f,
  catchment:texture_2d<f32>, parcels:texture_2d<f32>, cliff:texture_2d<f32>, chips:texture_2d<f32>, chipNR:texture_2d<f32>, fines:texture_2d<f32>, dustNR:texture_2d<f32>, relief:texture_2d<f32>,
  bank:texture_2d<f32>, bs:sampler, soil: texture_2d<f32>, hmap: texture_2d<f32>, nz: texture_2d<f32>, sr: sampler, rk: texture_3d<f32>, rs: sampler, ${LIGHT_PARAMS}) -> vec4f {
  if (inHole(wp)) { discard; }
  let toEye = cam - wp;
  let dist = length(toEye);
  let V = toEye / dist;
  var n = normalize(nrm);
  let wild = min(1.0,info.x);
  let d = info.y;
  let near = 1.0 - smoothstep(120.0, 420.0, dist);
  // rock is read across its face, not from above
  let w = abs(n);
  // Project in all three planes. Switching the side projection abruptly
  // creates stretched, flickering streaks along diagonal cuttings.
  let steepness=1.-smoothstep(.53,.91,n.y);
  let sideWeights=w.xz*w.xz*w.xz*w.xz;
  let xWeight=steepness*sideWeights.x/max(.0001,sideWeights.x+sideWeights.y);
  let bankWeights=vec3f(xWeight,1.-steepness,steepness-xWeight);
  let geology=vec2f(groundField(wp.xz*.00283),groundField(wp.xz*.0076+vec2f(42.,17.)));
  let bend=vec3f(geology.x,geology.y,geology.x-geology.y+.5)-.5;
  // Rotate and warp successive octaves in metres. An independent,
  // non-periodic displacement field breaks up each repeating projection.
  let warpXY=vec2f(groundField(wp.xz*.026+wp.zx*vec2f(.019,-.019)),
                   groundField(wp.zx*.041+vec2f(54.2,-13.7)))-.5;
  let warped=wp+vec3f(warpXY.x,warpXY.x-warpXY.y,warpXY.y)*6.1;
  let a = rockAt(warped+bend*31.,.0113,bankWeights,nz,sr);
  let middle=warped+bend*9.4;
  let b = rockAt(middle,.071,bankWeights,nz,sr);
  let c = rockAt(wp+bend*3.1+(b.bgr-.5)*.19,.39,bankWeights,nz,sr);
  let cx = textureSample(nz, sr, middle.xz * 0.071 + vec2f(0.008, 0.0));
  let cz = textureSample(nz, sr, middle.xz * 0.071 + vec2f(0.0, 0.008));
  let pix = length(fwidth(wp)) * 0.7;
  let earthX=length(dpdx(wp.xz));
  let earthY=length(dpdy(wp.xz));
  let groundPixel=max(max(earthX,earthY)*.24,sqrt(earthX*earthY));
  let far1 = textureSample(nz, sr, wp.xz * 0.0019+bend.xy*.23);

  // maquis: dark olive scrub nearly everywhere, straw grass only where it opens up
  let cover = smoothstep(0.2, 0.42, a.r * 0.5 + b.r * 0.34 + c.a * 0.24 + far1.r * 0.22 - 0.12);
  let straw = mix(vec3f(0.17, 0.128, 0.06), vec3f(0.115, 0.1, 0.043), b.g);
  let bush = mix(vec3f(0.02, 0.026, 0.01), vec3f(0.056, 0.058, 0.021), c.r * 0.7 + b.a * 0.4);
  // close to, what looked like a green cloth from afar is bleached grass, bare stony earth and only here and there a low green mat
  let closeBy = 1.0 - smoothstep(26.0, 90.0, dist);
  let crumb = textureSample(nz, sr, wp.xz * 1.43 + bend.xz * 2.1);
  let stony = smoothstep(0.52, 0.70, c.g * 0.48 + b.a * 0.32 + crumb.r * 0.2);
  var sward = mix(vec3f(0.188, 0.153, 0.098), vec3f(0.112, 0.093, 0.06), smoothstep(0.35, 0.65, c.r * 0.6 + b.r * 0.4));
  sward = mix(sward, vec3f(0.062, 0.06, 0.036), smoothstep(0.5, 0.64, b.g * 0.55 + c.a * 0.45) * 0.8);
  sward = mix(sward, vec3f(0.225, 0.208, 0.176) * (0.35 + 0.6 * crumb.a + 0.5 * c.b), stony * 0.5);
  sward *= 0.62 + 0.76 * crumb.g;
  var ground = mix(mix(straw, bush, cover * 0.95) * (0.7 + 0.5 * c.a), sward * (0.72 + 0.5 * c.a), closeBy * wild);
  // ---- open hillside: never one green. Oak wood, broom, dry grass and bare earth lie in patches with ragged borders,
  // cut by old terrace walls and goat tracks, with the rock showing through where the soil has gone.
  let p1 = rockAt((wp+bend*48.)*.0047+vec3f(.37,.11,.11),1.,bankWeights,nz,sr);
  let p2 = rockAt((warped+bend*24.+(a.rgb-.5)*3.6)*.0187+vec3f(.71,.53,.53),1.,bankWeights,nz,sr);
  let patchA = p1.r * 0.42 + .13*geology.x + a.r * 0.27 + p2.r * 0.2;
  let patchB = p1.a * 0.5 + a.a * 0.28 + p2.g * 0.24;
  let back = smoothstep(380.0, 900.0, d);
  let oak = smoothstep(0.45, 0.51, patchA + back * 0.06);
  let broom = smoothstep(0.52, 0.58, patchB) * (1.0 - oak);
  let dry = smoothstep(0.43, 0.36, patchB) * (1.0 - oak) * (1.0 - back * 0.6);
  let fr = rockAt((warped+bend*4.7+(a.gbr-.5)*2.6)*.093+vec3f(.2,.6,.6),1.,bankWeights,nz,sr);
  // every bush and tree stands for itself: a round crown, lit on the sun's side, with its shadow on the ground behind
  let onSand = smoothstep(107.0, 111.0, wp.x) * (1.0 - smoothstep(334.0, 342.0, wp.x)) * (1.0 - smoothstep(32.0, 34.0, d));
  let fieldsNorth=smoothstep(310.,545.,-wp.z)*smoothstep(-1710.,-1320.,wp.x)
    *(1.-smoothstep(2980.,3370.,wp.x))*(1.-smoothstep(2240.,2660.,-wp.z));
  let treeline=1.-smoothstep(202.,314.,wp.y+92.*(geology.x-.5));
  let seen = treeline*(1.-fieldsNorth)*wild * smoothstep(59.0, 142.0, dist) * (1.0 - onSand);
  let steepish = smoothstep(0.62, 0.4, n.y);
  let wish = clamp(oak * 1.1 + broom * 0.42 + (1.0 - dry) * 0.42 - steepish * 0.5 + (p2.r * 0.6 + a.r * 0.4 - 0.5) * 2.2, 0.0, 1.0);
  // no two crowns are the same round shape
  let rough3 = vec3f(c.r - 0.5, c.a - 0.5, c.g - 0.4) + vec3f(fr.r - 0.5, fr.a - 0.5, fr.g - 0.4) * 1.6;
  let sunFlat = normalize(SUN - n * dot(SUN, n));
  var big = vec4f(0.0);
  var bigShade = vec4f(0.0);
  var small1 = vec4f(0.0);
  let bigSeen = seen * (1.0 - smoothstep(.37, 1.11, pix));
  let smallSeen = seen * (1.0 - smoothstep(.23, .72, pix));
  if (bigSeen > 0.0) {
    big = plants(wp + bend*24. + (p2.bgr-.5)*5.2 + rough3 * 2.6, n, 7.4, wish);
    if (big.w < 0.5) { bigShade = plants(wp + bend*24. + (p2.bgr-.5)*5.2 + rough3 * 2.6 + sunFlat * 2.0 + n * 0.5, n, 7.4, wish); }
  }
  if (smallSeen > 0.0) { small1 = plants(wp + bend*17. + rough3 * 1.1 + vec3f(91.0, 17.0, 45.0), n, 2.9, clamp(wish + 0.2, 0.0, 0.85)); }
  let isBig = step(0.5, big.w) * bigSeen * .72;
  let isSmall = step(0.5, small1.w) * smallSeen * (1.0 - isBig);
  let crown = fr.r;
  let tuft = smoothstep(0.3, 0.66, crown);
  var cloth = mix(vec3f(0.026, 0.035, 0.013), vec3f(0.062, 0.068, 0.023), p2.a);
  cloth = mix(cloth, vec3f(0.013, 0.02, 0.008), oak * 0.85);
  cloth = mix(cloth, vec3f(0.098, 0.094, 0.022), broom * (0.35 + 0.6 * fr.g));
  let earth = mix(vec3f(0.150, 0.092, 0.058), vec3f(0.118, 0.082, 0.054), fr.a);
  // in the open the plants stand apart and the ground shows between them
  let gaps = mix(smoothstep(0.42, 0.3, crown + oak * 0.25 - dry * 0.2 - broom * 0.03 + back * 0.06), 0.62, bigSeen);
  let under = mix(earth, mix(vec3f(0.125, 0.112, 0.046), vec3f(0.075, 0.078, 0.028), p2.r), smoothstep(0.3, 0.6, fr.a * 0.6 + (1.0 - dry) * 0.3));
  var hillside = mix(cloth * mix(0.6, 1.4, tuft), under * (0.75 + 0.5 * c.r), gaps * (1.0 - oak * 0.6));
  // goat tracks and a cart road, winding
  let way = min(abs(p1.g * 0.6 + a.g * 0.14 + p2.r * 0.03 - 0.36), abs(p1.b * 0.5 + p1.r * 0.3 + p2.a * 0.04 - 0.47) * 1.3);
  let track = (1.0 - smoothstep(0.0025, 0.0065, way)) * (1.0 - oak * 0.6);
  hillside = mix(hillside, vec3f(0.33, 0.31, 0.27) * (0.8 + 0.4 * c.a), track * 0.8);
  // bones of rock through the soil
  let bone = smoothstep(0.64, 0.72, p2.g * 0.5 + fr.r * 0.2 + a.a * 0.32 + (1.0 - n.y) * 0.16);
  hillside = mix(hillside, mix(vec3f(0.15, 0.15, 0.145), vec3f(0.36, 0.355, 0.335), fr.r) * (0.6 + 0.8 * c.r), bone * 0.85);
  hillside *= 1.0 - 0.5 * step(0.5, bigShade.w) * bigSeen;
  ground = mix(ground, hillside, wild * smoothstep(30.0, 110.0, dist));
  // dry-stone terraces follow the contours in patches, with a row of vines on each
  let patchy = smoothstep(0.44, 0.52, a.g * 0.35 + far1.a * 0.4 + p1.a * 0.25) * wild * smoothstep(60.0, 100.0, d) * (1.0 - smoothstep(330.0, 470.0, d)) * (1.0 - oak * 0.7)
               *smoothstep(76.,187.,dist)*smoothstep(.59,.83,n.y);
  let level = (wp.y + (b.r - 0.5) * 0.35 + (a.r - 0.5) * 1.6) / 3.4;
  let lf = fract(level);
  let stone = smoothstep(0.0, 0.03, lf) * (1.0 - smoothstep(0.2, 0.23, lf));
  let vines = mix(vec3f(0.05, 0.062, 0.016), vec3f(0.15, 0.122, 0.06), smoothstep(0.42, 0.78, lf)) * (0.55 + 0.9 * fr.r);
  ground = mix(ground, vines, patchy * 0.8);
  ground = mix(ground, vec3f(0.33, 0.32, 0.295) * (0.45 + 0.9 * c.r), stone * patchy * 0.85 * smoothstep(0.25, 0.5, p2.r + 0.12) * (1.0 - smoothstep(500.0, 1200.0, dist)));
  // the town's own ground: trodden earth and old paving
  let seam = 1.0 - smoothstep(0.0, 0.1, c.b);
  var paved = mix(vec3f(0.36, 0.345, 0.31), vec3f(0.27, 0.26, 0.235), b.r) * (0.72 + 0.5 * c.r) * (1.0 - seam * 0.3 * near);
  // the plants themselves, over whatever they grow on
  let idB = fract(big.w);
  let idS = fract(small1.w);
  let leafB = mix(mix(vec3f(0.034, 0.044, 0.018), vec3f(0.066, 0.076, 0.027), idB), vec3f(0.098, 0.1, 0.052), step(0.8, idB)) * (0.6 + 0.8 * c.r);
  let leafS = mix(mix(vec3f(0.046, 0.052, 0.021), vec3f(0.094, 0.09, 0.033), idS), vec3f(0.14, 0.12, 0.05), step(0.82, idS)) * (0.6 + 0.8 * c.r);
  ground = mix(ground, leafS, isSmall);
  ground = mix(ground, leafB, isBig);
  ground = mix(paved, ground, smoothstep(0.25, 0.75, wild + (b.r - 0.5) * 0.5));
  let coord=(wp.xz-vec2f(-1600.,-2790.))/1.25;
  let maskUV=(coord+.5)/vec2f(textureDimensions(parcels));
  let inside=smoothstep(0.,8.,min(min(coord.x,coord.y),min(4000.-coord.x,1972.-coord.y)));
  let drainage=textureSample(catchment,sr,clamp((coord*.5+.5)/vec2f(textureDimensions(catchment)),vec2f(.0006),vec2f(.9994)));
  let flow=mix(vec4f(.47,0.,0.,0.),drainage,inside);
  let plot=textureSample(parcels,sr,maskUV)*inside;
  let ragged=(b.a-.5)*.24+(c.g-.5)*.31+(a.r-.5)*.16;
  let trail=smoothstep(.31,.98,plot.a+ragged)*smoothstep(.012,.065,plot.r);
  let mask=vec4f(plot.r*(1.-trail),plot.gba);
  let laneOffset=abs(8.*(plot.r/max(.001,plot.a)-.5));
  let across=mix((4.0-info.x)*1.2,laneOffset,trail);
  let jitter = (c.a-.5)*.32+(b.r-.5)*.41;
  let farm = max(trail,1.-smoothstep(1.92,3.28,across+jitter*2.));
  let stones = textureSample(nz,sr,wp.xz*.91+vec2f(.33,.17)+.54*bend.xz+.026*a.rg);
  let groove = abs(across-.84+jitter*.34+(geology.x-.5)*.24+(a.b-.5)*.18);
  let run = (1.-smoothstep(.12,.37+pix*.7,groove))*closeBy;
  let centreGrass = (1.-smoothstep(.05,.59,across+jitter))*smoothstep(.3,.68,b.a)*closeBy;
  let loose = smoothstep(.55,.76,stones.a*.72+c.r*.28)*(1.-run)*closeBy;
  var dirt = mix(vec3f(.118,.066,.042),vec3f(.30,.262,.205),c.r*.48+b.g*.52);
  dirt = mix(dirt,vec3f(.36,.33,.275),run*.52);
  dirt = mix(dirt,vec3f(.056,.064,.021),centreGrass*.84);
  dirt = mix(dirt,vec3f(.42,.40,.36),loose*.76);
  dirt *= (.69+.6*fr.r)*(1.+(stones.b-.5)*.65*closeBy);
  let forest = smoothstep(1278.,1310.,wp.x)*smoothstep(1608.,1560.,wp.x)*smoothstep(-50.,-97.,wp.z)*smoothstep(-307.,-270.,wp.z);
  let litter = mix(vec3f(.091,.055,.025),vec3f(.046,.073,.021),smoothstep(.27,.67,b.g*.64+c.a*.36));
  let leafPatch = smoothstep(.59,.76,.5*stones.g+.3*stones.a+.2*c.r);
  let floorTint = mix(litter,vec3f(.224,.129,.044),leafPatch*.64) * (.7+.45*fr.b+.28*(stones.b-.5));
  ground = mix(ground,floorTint,forest*(.82-.3*stony));
  dirt = mix(dirt,dirt*vec3f(.87,.89,.94)+.033*run,forest);
  ground = mix(ground,dirt,farm);
  n = normalize(n + vec3f(stones.g-.5,0.,stones.a-.5)*(.28-.19*run)*farm*closeBy);

  // rock: slabs lying at a tilt, split by joints running across them, each slab its own grey. Read on three planes
  // so nothing is ever stretched down a face.
  let pw = pow(w, vec3f(5.0)) / dot(pow(w, vec3f(5.0)), vec3f(1.0));
  let tilt = vec3f(wp.x * 0.82 + wp.y * 0.57, wp.y * 0.82 - wp.x * 0.57, wp.z);
  let k1 = rockAt(tilt+bend*39., 0.0062, pw, nz, sr);
  let high = max(smoothstep(330.0, 800.0, d), smoothstep(90.0, 170.0, wp.y));
  // bare only where it is too steep to grow, broken up so that it comes in crags and never as a band
  let lean = n.y + (k1.r - 0.5) * 0.7 + (fr.r - 0.5) * 0.3 + (a.r - 0.5) * 0.5 + (far1.r - 0.46) * 1.2;
  var steep = smoothstep(mix(0.72, 0.5, high), mix(0.52, 0.24, high), lean) * max(smoothstep(0.1, 0.5, wild), smoothstep(0.86, 0.72, n.y));
  let scarp=smoothstep(.09,.42,1.-n.y+(a.r-.5)*.24+.12*(geology.y-.5));
  steep=max(steep,max(scarp*smoothstep(.43,.81,wild),smoothstep(.39,.86,flow.g)));
  // blocks split along joints, read straight out of a solid, so no face of the mountain is ever stretched
  let cell = vec3f(1.0, 1.7, 1.0);
  let eps = max(0.8, pix * 1.3);
  var h0 = 0.45;
  var bump3 = vec3f(0.0);
  var facet = vec3f(0.0);
  var crack = 0.0;
  var tone = 1.0;
  let sunHere = weatherLight(wp)*sunAt(wp + normalize(nrm) * 0.5, 1.6, smat, smap, sh, wmat, wmap, cmat, cmap);
  if (steep > 0.03) {
    h0 = rockHeight(tilt * cell, pix, rk, rs);
    // which way every block faces matters most where the sun lands
    if (sunHere > 0.02) {
      let hc = rockLow(tilt * cell, pix, rk, rs);
      bump3 = (vec3f(rockLow((tilt + vec3f(eps, 0.0, 0.0)) * cell, pix, rk, rs), rockLow((tilt + vec3f(0.0, eps, 0.0)) * cell, pix, rk, rs), rockLow((tilt + vec3f(0.0, 0.0, eps)) * cell, pix, rk, rs)) - hc) / eps * smoothstep(0.02, 0.2, sunHere);
    }
    // the face is split into blocks, big ones and within them small ones: each leans its own way and has its own grey,
    // with an open joint between it and the next
    if (pix < 0.8 && steep > 0.05) {
      // bent only gently: joints in rock run nearly straight, and a strong bend curls them into rings
      let q1 = tilt + rough3 * 0.035 + vec3f(far1.r - 0.5, far1.a - 0.5, far1.g - 0.4) * 5.0;
      let b1 = blocks(q1 / vec3f(7.2, 3.4, 7.2));
      let w1 = max(0.006 + 0.016 * smoothstep(0.4, 0.6, b.r), pix * 0.2);
      let k1c = (1.0 - smoothstep(0.22, 0.8, pix)) * mix(1.0, 0.3, smoothstep(0.4, 0.6, b.a));
      crack = (1.0 - smoothstep(w1 * 0.4, w1 * 1.7, b1.w)) * k1c;
      facet = b1.xyz * 1.5 * k1c;
      tone = 1.0 + (fract(b1.x * 7.3 + b1.z * 3.1) - 0.5) * 0.2 * k1c;
      if (pix < 0.34) {
        let b2 = blocks((q1 + rough3 * 0.06) / vec3f(2.2, 1.1, 2.2) + 31.0);
        let w2 = max(0.008 + 0.03 * smoothstep(0.4, 0.62, b.a), pix * 0.55);
        let k2c = 1.0 - smoothstep(0.14, 0.34, pix);
        crack = max(crack, (1.0 - smoothstep(w2 * 0.4, w2 * 1.6, b2.w)) * 0.7 * k2c);
        facet += b2.xyz * 1.0 * k2c;
        tone *= 1.0 + (fract(b2.y * 5.7 + b2.z * 9.1) - 0.5) * 0.16 * k2c;
        if (pix < 0.09) {
          // close by, the blocks themselves are chipped
          let b3 = blocks((q1 + rough3 * 0.03) / vec3f(0.62, 0.34, 0.62) + 77.0);
          let k3c = 1.0 - smoothstep(0.03, 0.09, pix);
          facet += b3.xyz * 0.55 * k3c;
          crack = max(crack, (1.0 - smoothstep(0.01, 0.05, b3.w)) * 0.35 * k3c * smoothstep(0.4, 0.6, c.r));
          tone *= 1.0 + (fract(b3.x * 9.7 + b3.z * 4.3) - 0.5) * 0.22 * k3c;
        }
      }
      // it ends at a joint, not in a blur
      steep = mix(steep, smoothstep(0.32, 0.52, steep + (tone - 1.0) * 0.5), k1c);
    }
  }
  // back out of the tilted frame
  let slope3 = vec3f(bump3.x * 0.82 - bump3.y * 0.57, bump3.x * 0.57 + bump3.y * 0.82, bump3.z);
  let joint = smoothstep(0.42, 0.29, h0);
  var rock = mix(vec3f(0.105, 0.106, 0.104), vec3f(0.250, 0.256, 0.254), smoothstep(0.3, 0.6, h0));
  rock = mix(rock, vec3f(0.27, 0.205, 0.135), smoothstep(0.52, 0.7, k1.a * 0.6 + fr.g * 0.4) * 0.4);
  rock *= (1.0 - joint * 0.45) * (0.8 + 0.4 * c.a) * tone * (1.0 - crack * 0.12);
  // laid down in beds that run straight and slanting across the whole face, some harder and paler than others
  let lie = tilt.y + (far1.r - 0.5) * 6.0;
  let beds = smoothstep(0.36, 0.6, textureSampleLevel(nz, sr, vec2f(lie * 0.034, 0.31), 2.5).r);
  rock *= mix(0.62, 1.3, mix(0.5, beds, smoothstep(0.35, 0.6, k1.b * 0.4 + a.r * 0.6)));
  // scrub hangs on wherever there is a ledge
  let hold = smoothstep(0.5, 0.6, k1.g * 0.3 + fr.r * 0.3 + (n.y + slope3.y * 6.0) * 0.4);
  rock = mix(rock, mix(bush * 1.3, sward * 0.75, closeBy), hold * 0.85);
  rock = mix(rock, leafB, isBig);
  rock = mix(rock, leafS, isSmall * 0.8);
  // Weathered limestone exposed by the road cut. Three spatial bands
  // define strata, mineral veins and surface chips in the same frame.
  let fault=geology.y*4.6+geology.x*9.1+wp.y*.74+wp.x*.11-wp.z*.094+1.4*(a.b-.5)+.31*(b.a-.5)+.063*(c.r-.5);
  let density=fract(fault);
  let bedding=1.-smoothstep(.008,.052,min(density,1.-density));
  let mineral=smoothstep(.47,.73,.49*fr.a+.31*c.g+.2*b.b);
  let mineralTint=mix(vec3f(.71,.76,.83),vec3f(1.07,1.01,.92),smoothstep(.22,.76,geology.x));
  let limestone=mix(vec3f(.150,.152,.150),vec3f(.35,.352,.34),.23+.6*mineral+.17*fr.r)*mineralTint;
  let strata=(1.-.41*bedding)*(.68+.58*c.r+.12*b.g)*(.69+.47*tone);
  let reliefAmount=steepness*(1.-smoothstep(120.,480.,dist))*(1.-smoothstep(.08,.51,pix));
  rock=mix(rock,limestone*strata,.51*reliefAmount*(1.-.56*hold));
  ground=mix(ground,limestone*strata,.55*reliefAmount*(1.-hold*.56));
  var col = mix(ground, rock, steep);
  // Offshore rocks and the foot of every sea cliff: grey-white Dalmatian limestone in tilted beds, bleached by the
  // spray, with open joints between the beds. The dip follows the steps cut in stackBed.
  let offshore = smoothstep(-2.5, -9.0, d) * smoothstep(-60.0, -20.0, wp.z);
  let spray = (1.0 - smoothstep(2.4, 6.8, wp.y + (b.r - 0.5) * 5.0 + (a.r - 0.5) * 4.0)) * smoothstep(30.0, 9.0, d) * smoothstep(-60.0, -20.0, wp.z) * smoothstep(0.93, 0.62, n.y - offshore * 0.25);
  // The game sets these to false for tiles away from the sea and from the beach.
  let coastal = true;
  let pebbly = true;
  let marineStone = select(0.0, max(offshore, spray), coastal);
  if (marineStone > 0.003) {
    let dip = select(wp.y + 0.21 * (wp.x - 0.57 * wp.z), wp.y + 0.18 * wp.x + 0.29 * wp.z, wp.x < 652.0) + (a.r - 0.5) * 1.5 + (b.r - 0.5) * 0.3 + (c.r - 0.5) * 0.12;
    let layer = dip / 1.75;
    let sheet = floor(layer);
    let gap = min(fract(layer), 1.0 - fract(layer)) * 1.75;
    let own = fract(sin(sheet * 12.9898) * 43758.5453);
    var pale = mix(vec3f(0.25, 0.24, 0.212), vec3f(0.455, 0.44, 0.39), clamp(0.12 + 0.55 * own + 0.45 * (c.g - 0.35) + 0.5 * (fr.a - 0.5), 0.0, 1.0));
    pale *= (0.80 + 0.30 * tone * smoothstep(0.2, 0.5, h0)) * (1.0 - 0.5 * crack) * (1.0 - 0.42 * smoothstep(0.38, 0.62, b.g * 0.6 + a.g * 0.5) * (1.0 - smoothstep(0.012 + pix * 0.3, 0.075 + pix, gap)) * (1.0 - smoothstep(0.7, 2.2, pix)));
    // rust runs from the joints, grey lichen on the backs
    pale = mix(pale, vec3f(0.36, 0.255, 0.155), smoothstep(0.60, 0.80, k1.a * 0.5 + fr.g * 0.5) * 0.35);
    // macchia in rounded cushions above the splash belt: mastic, juniper, heather and grey sage, with shade between them
    let scrubby = offshore * smoothstep(4.2, 6.2, wp.y + (b.r - 0.5) * 7.0 + (a.r - 0.5) * 4.0) * smoothstep(0.34, 0.5, n.y * 0.4 + a.b * 0.3 + b.b * 0.3);
    if (scrubby > 0.004) {
      let tuft = mix(cushions(wp.xz), vec2f(0.62, 0.5), smoothstep(0.7, 2.6, pix));
      var leaf = mix(vec3f(0.020, 0.036, 0.013), vec3f(0.044, 0.060, 0.021), smoothstep(0.15, 0.55, tuft.y));
      leaf = mix(leaf, vec3f(0.076, 0.082, 0.050), smoothstep(0.82, 0.95, tuft.y));
      leaf *= (0.26 + 0.94 * tuft.x) * (0.62 + 0.76 * c.r) * (0.8 + 0.4 * fr.b);
      // painted cushions are for looking at across the water: beside the road the turf and the broken stone take over
      leaf = mix(leaf, sward * (0.72 + 0.5 * c.a), closeBy);
      pale *= mix(1.0, 0.44 + 0.62 * crumb.a, closeBy * scrubby);
      pale = mix(pale, leaf, smoothstep(0.0, 0.26 + 0.5 * closeBy, tuft.x + 1.45 * scrubby - 1.05 + 0.5 * (c.g - 0.5) + closeBy * (0.3 + 1.3 * (crumb.r - 0.5) + 0.7 * (stony - 0.5) * -1.0)) * 0.96);
    }
    // no sky reaches the back of the sea cave
    pale *= 1.0 - 0.82 * smoothstep(3.0, -5.0, wp.x - ${spilja.x.toFixed(1)}) * smoothstep(4.4, 3.2, abs(wp.z - ${spilja.z.toFixed(1)})) * smoothstep(4.6, 2.8, wp.y) * step(${(spilja.back - 4).toFixed(1)}, wp.x);
    col = mix(col, pale, marineStone * 0.92);
  }
  // white pebbles, darker where the last wave has been
  // its inland side breaks up into tufts and drifts
  let drift = (b.r - 0.5) * 5.0 + (c.a - 0.5) * 2.4;
  var sandy = smoothstep(109.0, 112.0, wp.x + drift) * (1.0 - smoothstep(354.0, 366.0, wp.x + drift * 3.0)) * (1.0 - smoothstep(31.2, 32.6, d + drift * 0.4));
  // at its east end the shingle runs up to the foot of the rock and stops there
  sandy *= mix(1.0, smoothstep(0.80, 0.94, n.y), smoothstep(330.0, 340.0, wp.x));
  // the storms sort it into steps along the shore: coarse and bright, then fine and grey
  let berm = 0.5 + 0.5 * sin(d * 0.92 + 1.7 * sin(wp.x * 0.041) + (b.r - 0.5) * 4.0);
  var sand = mix(vec3f(0.37, 0.35, 0.305), vec3f(0.485, 0.462, 0.405), clamp(0.55 * b.r + 0.5 * berm, 0.0, 1.0)) * (0.82 + 0.30 * c.a);
  sand *= 1.0 - smoothstep(0.55, 0.7, b.a) * 0.10;
  let wet = 1.0 - smoothstep(0.35, 0.95, wp.y + (b.r - 0.5) * 0.5);
  // Low wind ripples break up the long foreground. Fade before their spacing
  // reaches a pixel and leave the swash line smooth enough for reflections.
  let wave = groundField(wp.xz*.38)*7.+dot(wp.xz,vec2f(-6.7,17.5)) + 1.4*sin(wp.x*1.9+wp.z*.71) + b.r*5.0;
  let ridge = sin(wave) + .32*sin(2.0*wave+.85);
  let ripples = (1.0-wet)*(1.0-smoothstep(9.0,32.0,length(cam-wp))) * smoothstep(.22,.66,c.a);
  sand *= 1.0 + .03*ridge*ripples;
  n = normalize(n + vec3f(0.,0.,1.)*(.07*cos(d*.92+1.7*sin(wp.x*.041)+(b.r-.5)*4.)*sandy*(1.-wet)));
  sand *= mix(vec3f(1.0), vec3f(0.50, 0.485, 0.43), wet * 0.9);
  // At low water a film remains where the last crest ran up the beach.
  // Reconstruct recent wetting locally, with no full-screen history pass.
  var sheen=0.;
  if(pebbly && sandy>.001 && pix<.09){
    let grains=textureSampleLevel(nz,sr,wp.xz*.86,0.);
    let flecks=textureSampleLevel(nz,sr,wp.xz*3.6,0.);
    let fade=1.-smoothstep(.006,.09,pix);
    let shell=smoothstep(.7,.87,grains.a)*smoothstep(.55,.84,flecks.r);
    var lean=vec2f(0.);
    sand*=shingle(wp.xz,pix,&lean);
    n=normalize(n+vec3f(lean.x,0.,lean.y)*sandy);
    if(log0.x>100. && log0.x<345. && d<8.){
      let nearby=array<vec4f,3>(log0,log1,thirdLog);
      for(var k=0;k<3;k++){
        let radius=-contacts[k];
        if(radius<=0.){continue;}
        let branch=nearby[k];
        let rel=wp.xz-branch.xy;
        let u=clamp(dot(rel,branch.zw)/max(.001,dot(branch.zw,branch.zw)),-1.,1.);
        let gap=length(rel-u*branch.zw);
        let r=radius*(.96-.19*u);
        sand*=1.-fade*(.47*(1.-smoothstep(.012,2.2*r,gap))+.19*(1.-smoothstep(.0,4.*r,gap)));
      }
    }
    if(d<4.65 && wp.y<.43){
      let phase=-d*.62+sin(wp.x*.19)*2.+sin(wp.z*.23)*2.;
      let gain=.8*(1.-smoothstep(1.8,4.6,d));
      let h=wp.y+.038*(grains.r-.5)+.014*(flecks.a-.5);
      for(var k=0;k<5;k++){
        let t=time-f32(k)*.31;
        let surge=sin(wp.x*1.3+t*3.1)*sin(wp.z*1.1-t*2.7);
        let crest=gain*(.1+.26*sin(phase+t*1.65)+.1*surge);
        sheen=max(sheen,smoothstep(-.036,.018,crest-h)*(1.-.19*f32(k)));
      }
      sheen*=sandy*fade;
      sand*=1.-.24*sheen;
    }
  }
  col = mix(col, sand, sandy);
  // weed and wet rock at the tide line
  let tide = (1.0 - smoothstep(0.35, 1.05, wp.y + (b.r - 0.5) * 0.9)) * (1.0 - sandy);
  col = mix(col, mix(vec3f(0.028, 0.029, 0.02), mix(vec3f(0.115, 0.088, 0.045), vec3f(0.062, 0.060, 0.044), offshore), smoothstep(0.5, 0.05, wp.y + (c.r - 0.5) * 0.6) * 0.7), tide * 0.88);

  let t1 = normalize(cross(vec3f(0.0, 1.0, 0.03), n));
  let t2 = cross(n, t1);
  let bump = vec2f(cx.r - b.r, cz.r - b.r) * 2.2 * (1.0 - steep) * near;
  n = normalize(n - (t1 * bump.x + t2 * bump.y) * (1.0 - sandy * 0.75));
  // every block of rock faces its own way
  n = normalize(n - (slope3 - n * dot(slope3, n)) * 9.0 * steep * (1.0 - hold * 0.6));
  n = normalize(n + (facet - n * dot(facet, n)) * steep * (1.0 - hold * 0.7));
  // and every crown is round
  let round1 = isBig * big.xyz + isSmall * small1.xyz * 0.85;
  let bulge = clamp(dot(round1, round1), 0.0, 0.9);
  n = normalize(mix(n, normalize(nrm), clamp(isBig + isSmall, 0.0, 1.0)) * sqrt(1.0 - bulge) + round1 + (vec3f(c.r, c.a, fr.r) - 0.5) * 0.7 * (isBig + isSmall));
  // Rounded, sun-bleached limestone over recessed damp silt.
  if (info.x > 4.0) {
    let bed = smoothstep(4.0,8.6,info.x+(c.g-.5)*2.7+(fr.r-.5)*1.8);
    let p = wp.xz * vec2f(5.9,7.7) + (stones.rg-.5)*.47 + (b.ra-.5)*.64;
    var nearStone = 2.;
    var tint = 0.;
    var radial = vec2f(0.);
    for(var i=-1;i<=1;i++){
      for(var j=-1;j<=1;j++){
        let cellId = floor(p)+vec2f(f32(i),f32(j));
        let seed = fract(vec3f(cellId.xyx)*vec3f(.1031,.11369,.13787));
        let hash3 = seed + dot(seed,seed.yzx+19.19);
        let jitter3 = fract((hash3.xxy+hash3.yzx)*hash3.zyx);
        let r = p-cellId-.04-.92*jitter3.xy;
        let d2 = dot(r,r)/(.29+.91*jitter3.z);
        if(d2<nearStone){nearStone=d2; radial=r; tint=jitter3.z;}
      }
    }
    let stone = 1.-smoothstep(.114,.27,nearStone);
    let patches = smoothstep(.27,.74,c.g*.42+fr.b*.30+b.r*.28);
    let baseGrain = mix(vec3f(.11,.084,.062),vec3f(.25,.235,.20),patches);
    let grain = mix(baseGrain*.75,mix(vec3f(.084,.081,.071),vec3f(.36,.345,.31),
                    fract(tint*4.81))*(.78+.5*fr.a),stone*(.23+.77*patches));
    let detail = 1.-smoothstep(.018,.12,pix);
    let colour = mix(baseGrain,grain,detail)*(.69+.46*fr.g+.18*b.r);
    col = mix(col,colour,bed);
    n = normalize(mix(n,normalize(nrm+vec3f(radial.x,.0,radial.y)*stone*1.25*detail),bed));
  }

  // Contour farming on the broad north slopes. A broken edge of green
  // grass follows the warm fields, with clay showing in the wheel ruts.
  let valley=fieldsNorth;
  let uvClay=wp.xz*.19;
  let loamPatch=groundPatch(wp.xz*.27);
  let scan=patchGrad(soil,sr,uvClay,loamPatch);
  let grit=patchGrad(soil,sr,vec2f(uvClay.y,-uvClay.x)*.427+vec2f(.31,.13)+.23*geology,loamPatch);
  let soilTint=mix(scan.rgb,grit.rgb,smoothstep(.29,.72,a.a));
  let loam=dot(soilTint,vec3f(.31,.58,.11));
  let cultivation=valley*smoothstep(.59,.96,nrm.y)*(1.-farm);
  // Sun-baked cuttings above the viaduct, with scrub on the gentler ledges.
  let scree=mix(vec3f(.17,.132,.09),vec3f(.31,.30,.25),a.g)*(.61+.78*fr.r);
  col=mix(col,scree,valley*.77*(1.-.82*steep));
  n=normalize(mix(n,nrm,valley*.87*(1.-.87*steep)));

  let heading=(info.y-8192.)/64.;
  let row=dot(wp.xz,vec2f(-sin(heading),cos(heading)));
  let furrow=cos(row*9.65)*(1.-smoothstep(.08,.6,pix));
  let tram=abs(fract(row/13.)-.5)*13.;
  let twin=(1.-smoothstep(.14,.32+pix*.35,abs(tram-.95)))*(1.-smoothstep(.26,1.06,pix));
  let gold=mask.r;
  let hay=mix(vec3f(.153,.083,.025),vec3f(.334,.207,.061),a.g*.54+far1.r*.46);
  let clover=mix(vec3f(.046,.061,.019),vec3f(.165,.161,.054),a.r*.67+b.g*.33);
  let chaff=textureSample(nz,sr,wp.xz*vec2f(1.23,1.71)+b.ag*.43).b;
  // Young barley over dark soil: the earth shows between the drills.
  let sprout=mix(vec3f(.074,.067,.034),vec3f(.071,.092,.030),clamp(.35+.5*b.g+.35*furrow+.3*(geology.x-.5),0.,1.));
  let green=mix(clover,sprout,mask.g);
  let stubble=mix(vec3f(.166,.092,.035),vec3f(.359,.219,.096),b.r);
  var field=mix(mix(green,hay,gold),stubble,mask.b);
  field=mix(field,vec3f(.176,.094,.057)*(.61+.8*fr.b),mask.a);
  let tilled=clamp(gold+mask.b+mask.g,0.,1.);
  let swale=textureSample(nz,sr,wp.xz*.00223+.038*a.gr+.118*geology);
  let distant=smoothstep(34.,275.,dist);
  let moisture=clamp(flow.r*.76+.24*geology.y+.17*(fr.g-.5),0.,1.);
  let arid=mix(vec3f(.145,.114,.048),vec3f(.292,.189,.074),smoothstep(.25,.79,swale.a*.42+geology.x*.58));
  let herbs=mix(vec3f(.097,.122,.037),vec3f(.026,.061,.024),smoothstep(.56,.92,moisture));
  // Aspect, water and long sweeps of wind-blown seed heads. The same
  // rotated field in meadow.cpp controls the height and tint of the tufts.
  let stand=groundField(vec2f(.041*wp.x+.023*wp.z,.041*wp.z-.023*wp.x));
  let basinSeed=groundField(vec2f(wp.x*.0049-wp.z*.0027,wp.z*.0053+wp.x*.0021));
  let sunFace=clamp(.46+.43*nrm.z+.46*(basinSeed-.5)+.22*(stand-.5),0.,1.);
  let dryGrass=mix(vec3f(.19,.156,.054),arid*vec3f(1.25,1.12,.92),sunFace);
  let pasture=mix(dryGrass,herbs,smoothstep(.13,.76,moisture+.32*(.52-sunFace)));
  let meadowEdge=smoothstep(.25,.65,.47*flow.r+.27*stand+.26*basinSeed);
  let fallow=1.-clamp(tilled+mask.a+farm,0.,1.);
  field=mix(field,pasture,.52*fallow);
  field*=1.+fallow*(.37*(.51-meadowEdge)+.24*(stand-.5));
  field*=mix(vec3f(.88,.94,.86),vec3f(1.12,1.02,.95),geology.y);
  field=mix(field,pasture,(.31+.52*distant)*(1.-clamp(tilled+mask.a,0.,1.)));
  field*=.42+.46*b.g+.42*fr.a+.32*chaff+tilled*(.085*furrow-.34*twin)+.041*(1.-distant)*cos(wp.x*.64+wp.z*.84);
  field*=1.+distant*.51*(swale.b-.5);
  // Match the ground tint to unsown patches when individual flowers
  // become too small to cover a pixel. Crop / wheel / path masks win.
  let meadowWave=4.3*(groundField(wp.xz*.021+vec2f(17.,-31.))-.5)+1.93*(groundField(wp.xz*.083)-.5);
  let flowerBand=4.2*(groundField(wp.xz*.016+vec2f(8.7,17.6))-.5)+1.51*(groundField(wp.xz*.069)-.5);
  let daisies=mix(vec3f(.63,.48,.18),vec3f(.63,.55,.397),smoothstep(-.87,-.3,flowerBand));
  let poppies=mix(daisies,vec3f(.503,.061,.021),smoothstep(.22,.66,flowerBand));
  let meadowTint=mix(vec3f(.243,.205,.39),poppies,smoothstep(-1.44,-1.05,flowerBand));
  let bloomCover=smoothstep(.35,1.53,meadowWave)*smoothstep(56.,216.,dist)*treeline*
    smoothstep(.84,.954,nrm.y)*clamp(1.-tilled-mask.a,0.,1.)*wild*(1.-farm)*(1.-onSand);
  let localWeather=weatherAt(wp.xz);
  let dampSoil=valley*localWeather.y*smoothstep(.18,.7,b.r*.51+fr.g*.27+far1.b*.22);
  let clay=clamp(dampSoil*(1.-.77*tilled)+mask.a+farm,0.,1.);
  let closeSoil=1.-smoothstep(27.,115.,dist);
  col=mix(col,field*(.74+.35*c.a+clamp(loam-.11,-.1,.25)*closeSoil*2.1),cultivation);
  n=normalize(mix(n,nrm+vec3f(fr.r-.5,0.,b.b-.5)*.19,cultivation*.83));
  var glaze=localWeather.y*smoothstep(.06,.24,.21-loam)*clay;
  var puddle=0.;
  col=mix(col,soilTint*vec3f(1.20,.78,.60)*(.99-.53*glaze),closeSoil*clay*.91);
  n=normalize(n+vec3f(scan.r-grit.r,0.,grit.g-scan.g)*closeSoil*clay*.65);
  // The same stochastic triangle selects grain relief, colour and normals.
  let coastalSlope=(1.-valley)*(1.-sandy)*smoothstep(.85,3.5,wp.y);
  let bankAmount=coastalSlope*smoothstep(.52,.91,nrm.y)*(.55+.36*c.r);
  let soilArea=max(bankAmount,max(valley*smoothstep(.66,.93,nrm.y),farm*(1.-smoothstep(4.,4.3,info.x))));
  let soilBlend=soilArea*(1.-smoothstep(36.,92.,dist));
  if(soilBlend>.002){
    let stain=a.rg-.5;
    let uvA=wp.xz*.5+stain*.029;
    let uvB=uvA*1.143+vec2f(.41,.236)+.29*bend.xy;
    // Retain gravel across the tyre tracks at shallow viewing angles.
    // Bound the minor-axis detail to four times the longer footprint.
    let l=clamp(log2(max(.01,groundPixel*f32(textureDimensions(chips).x)*.35)),0.,9.);
    let gravelPatch=groundPatch(wp.xz*.77);
    let gravelMix=patchLevel(chips,sr,uvA,gravelPatch,l);
    let reliefStone=patchLevel(chipNR,sr,uvA,gravelPatch,l);
    let fine=patchLevel(chips,sr,uvB*1.636,gravelPatch,l+.9);
    let dust=patchLevel(fines,sr,uvA+stain*.01,gravelPatch,l);
    let dustNormal=patchLevel(dustNR,sr,uvA+stain*.01,gravelPatch,max(0.,l-1.));
    let soilNR=mix(patchLevel(relief,sr,uvClay,loamPatch,max(0.,l-1.4)),dustNormal,.57+.39*run);
    let pebble=smoothstep(.31,.64,gravelMix.a*.66+fine.a*.34+(b.r-.5)*.53);
    let verge=valley*smoothstep(.18,.57,1.-wild+(c.r-.5)*.27);
    // Washed chalk on the river side. The traffic lane is compacted,
    // stones collect in fans at its edges and in the middle of the track.
    let chalk=trail*smoothstep(.27,.71,.59*a.g+.24*geology.y+.17*b.a);
    let driftGravel=trail*clamp(.58+chalk*.34+(fr.b-.5)*.24-.31*run,0.,1.);
    let bedrock=clamp(pebble*.73+run*.18+.08+verge*.27+driftGravel,0.,1.);
    let earth=mix(dust.rgb,gravelMix.rgb,bedrock)*vec3f(.92,.69,.52);
    let level=b.r*.47+a.b*.27+fr.g*.16+stain.r*.18+run*.11;
    let rainwater=localWeather.y;
    let pocket=.64*groundField(vec2f(.57*wp.x+.19*wp.z,.53*wp.z-.13*wp.x))+
               .36*groundField(wp.xz*vec2f(.107,.173));
    let depth=.73*pocket+.27*level+rainwater*.262+.072*run-.066*centreGrass-
              (gravelMix.a-.5)*.157-(fine.a-.5)*.08-(soilNR.b-.5)*.051;
    let shoulder=verge*(.83+.17*stones.g);
    let exposed=max(max(shoulder,farm*(1.-centreGrass*.81)),max(clay,smoothstep(.42,.65,level)*.58));
    let saturation=smoothstep(.23,.83,depth)*rainwater*(1.-.57*gold);
    puddle=smoothstep(.802,.862,depth)*smoothstep(.958,.999,nrm.y)*rainwater*soilBlend*(1.-gold*.86);
    let dustBed=mix(soilTint*vec3f(1.04,.72,.54),earth,.38+bedrock*.53);
    let screeTone=mix(vec3f(1.26,1.12,.96),vec3f(1.47,1.61,1.77),chalk);
    let dirtTone=mix(dustBed,gravelMix.rgb*screeTone,trail*(.58+.26*run));
    let grainAO=clamp(.76+(fine.a-.4)*.95+(gravelMix.a-.39)*1.36,.48,1.27);
    let rutBank=(1.-smoothstep(.04,.156+pix,abs(groove-.29)))*farm;
    let wheelDirt=mix(vec3f(.82,.77,.69),vec3f(.56,.54,.53),rainwater);
    let rutTint=mix(vec3f(1.),wheelDirt,run)*mix(vec3f(1.),vec3f(.79,.89,.98),trail)*(.79+.35*geology.y+.08*fr.r+.12*rutBank+trail*(b.b-.5)*.28);
    let silt=smoothstep(.24,.73,.48*fr.g+.23*geology.x+.29*a.a);
    let calcareous=mix(vec3f(.87,.83,.81),vec3f(1.04,1.1,1.21),silt);
    let wetMud=dirtTone*rutTint*(1.-saturation*.63)*(.54+fine.r*1.5+gravelMix.a*.41)*grainAO*
      mix(vec3f(1.),calcareous,farm);
    let bankGrain=clamp(.73+.8*loam+.7*(gravelMix.a-.36)+.65*(fine.g-.2),.56,1.53);
    col*=1.+(bankGrain-1.)*coastalSlope*soilBlend;
    let outcrop=bankAmount*smoothstep(.41,.72,pebble*.4+.35*fr.b+.25*a.r);
    col=mix(col,wetMud,soilBlend*clamp(exposed*.95+saturation*.28+outcrop*.48,0.,1.));
    let liveStrip=centreGrass*farm*(1.-puddle)*(.42+.41*trail)*smoothstep(.19,.58,a.r*.64+b.g*.36);
    col=mix(col,vec3f(.078,.091,.027)*(.62+.74*stones.b),liveStrip);
    // Raking light catches one edge of each rut. Keep the stone layer
    // continuous across the two shoulders and out into the bare patches.
    let crushed=farm*(1.-smoothstep(4.,4.29,info.x));
    let gutter=1.-smoothstep(.09,.36+groundPixel,groove);
    let trackDetail=crushed*(1.-smoothstep(.052,.23,groundPixel));
    let vergeDry=trackDetail*smoothstep(1.45,2.8,across+.39*(c.r-.5)+.27*(a.b-.5));
    let litterTinge=mix(vec3f(.111,.078,.038),vec3f(.079,.089,.028),.53*a.r+.47*geology.x);
    col=mix(col,litterTinge*(.65+.59*stones.g),vergeDry*smoothstep(.34,.67,.42*fr.r+.58*b.g)*.55);
    col*=1.+trackDetail*(.48*(stones.b-.5)+.31*(c.g-.5)-.20*gutter+.17*rutBank);
    let finesPatch=smoothstep(.51,.78,.59*stones.a+.41*c.r)*(1.-gutter);
    col=mix(col,mix(vec3f(.102,.081,.052),vec3f(.38,.365,.33),b.g),finesPatch*trackDetail*.68*(1.-saturation));
    let gravelNormal=mix(soilNR.rg,reliefStone.rg,bedrock)-.5;
    let grainNormal=gravelNormal*(.65+exposed*1.83)*(1.-run*.37);
    n=normalize(n+vec3f(grainNormal.x,0.,-grainNormal.y)*soilBlend);
    // Expanding rings on the wet clay. Their centres stay fixed in world space.
    let impact=dropNormal(wp.xz,time,dist,localWeather.x);
    let wave=(fr.rg-.5)*1.7+impact*7.8;
    n=normalize(mix(n,vec3f(wave.x*.013,1.,wave.y*.012),puddle*.98));
    glaze=max(glaze,saturation*exposed*soilBlend*.73);
  }
  col=mix(col,meadowTint,bloomCover*(.014+.085*fr.g)*(1.-.63*localWeather.y));
  // Irregular willow margins, sand fans and a dark wet lip along Alba.
  let bankDistance=wp.y-130.3+(wp.z+1780.)*.0048;
  let lacustrine=inside*mask.a*smoothstep(1220.,1320.,wp.x)*(1.-trail);
  let waterline=wp.y-${lake.level}+.19*(c.r-.5)+.08*(b.g-.5);
  // tufa and pale karst gravel round the clear water
  let gravelShore=mix(vec3f(.33,.315,.262),vec3f(.68,.65,.565),smoothstep(.18,.80,stones.r*.6+stones.b*.5));
  col=mix(col,gravelShore*(.50+.36*fr.a+.30*c.g),lacustrine*(.62+.30*closeBy));
  let strand=1.-smoothstep(.02,.26,waterline);
  col*=1.-lacustrine*strand*.34;
  glaze=max(glaze,lacustrine*strand);
  let flood=inside*smoothstep(-106.,226.,wp.x)*smoothstep(1240.,953.,wp.x)*smoothstep(-994.,-1120.,wp.z);
  let bankSpread=.4+2.35*smoothstep(.24,.79,geology.y*.48+a.g*.36+b.r*.16);
  let fan=flood*(1.-smoothstep(.14,bankSpread,bankDistance+(c.r-.5)*.24+(fr.b-.5)*.45));
  let shingle=mix(vec3f(.105,.084,.061),vec3f(.374,.322,.242),smoothstep(.17,.77,.31*a.b+.29*geology.x+.4*fr.r));
  col=mix(col,shingle*(.63+.62*b.g+.32*(c.g-.5)),fan*(.86-.47*closeBy));
  let lip=flood*(1.-smoothstep(.02,.37,bankDistance+(c.r-.5)*.084));
  col*=1.-.53*lip;
  glaze=max(glaze,lip*.63);
  let ledge=vec3f(.11,.74,-.094);
  let exposedFace=reliefAmount*(.5+.5*steep);
  n=normalize(n+(ledge-n*dot(ledge,n))*(.24*bedding+.12*(c.r-.5))*exposedFace);
  // The far silhouette, scree and shadowed gullies share a geological
  // frame. Broad seams follow the fold, thinner beds disappear before
  // they become sub-pixel. Keep rock visible through the farm overlay.
  let openLand=(1.-farm)*(1.-clamp(tilled+mask.a,0.,1.))*wild*(1.-sandy);
  let cirque=smoothstep(278.,482.,wp.y+90.*(geology.x-.5)-nrm.z*61.);
  let chalk=smoothstep(-140.,-313.,wp.x)*smoothstep(-900.,-1150.,wp.z)*smoothstep(-1800.,-1330.,wp.z);
  let face=clamp((flow.g+.24*(a.r-.5)+.13*(fr.g-.5))*(.82+chalk*.54),0.,1.);
  let highCliff=max(cirque,face)*openLand;
  // Thermal break-up peters out into scree. Use the same skew as the
  // full-scale rock folds, preserving bedding across all three projections.
  let bareBank=max(flow.g,smoothstep(.11,.42,1.-nrm.y)*(1.-valley)*wild);
  let outcropMask=smoothstep(.13,.42,1.-nrm.y+.12*(a.r-.5))*smoothstep(.08,.72,bareBank);
  var splitRock=vec4f(.0,.0,.0,1.);
  if(outcropMask>.002){splitRock=blocks((tilt+11.*bend+rough3*.42)/vec3f(15.8,7.2,16.1));}
  let chunk=smoothstep(.28,.06,splitRock.w);
  let fractured=outcropMask*(.41+.59*smoothstep(.27,.73,k1.r))*(1.-smoothstep(104.,534.,dist));
  let plane=vec3f(splitRock.x*.82-splitRock.y*.57,splitRock.x*.57+splitRock.y*.82,splitRock.z);
  n=normalize(n+fractured*(plane-n*dot(n,plane))*.92);
  let fissure=fractured*(.31*chunk-.28*splitRock.y);
  let forestBand=smoothstep(182.,288.,wp.y)*(1.-smoothstep(387.,506.,wp.y));
  let dense=forestBand*smoothstep(.28,.63,.46*geology.x+.31*p1.r+.23*a.r)*smoothstep(.69,.93,nrm.y)*openLand;
  let canopy=mix(vec3f(.021,.039,.021),vec3f(.091,.095,.041),smoothstep(.32,.68,.41*b.g+.29*fr.r+.30*(warpXY.y+.5)));
  col=mix(col,canopy*(.57+.84*p2.g+.36*(c.g-.5)),.87*dense);
  let gully=groundField(vec2f(.017*wp.x+.024*wp.z,.006*wp.y-.005*wp.z)+.81*geology);
  let foldLine=wp.y*.051+wp.x*.009-wp.z*.015+geology.x*2.1+1.51*(a.g-.5)+.34*(b.g-.5);
  let band=groundField(vec2f(foldLine,.0017*wp.x+.0023*wp.z));
  let veins=groundField(vec2f(foldLine*3.3,.013*wp.x+.009*wp.z));
  let flutes=smoothstep(.32,.66,gully*.44+geology.y*.22+.34*p2.g);
  let screeCol=mix(vec3f(.075,.078,.079),vec3f(.40,.39,.365),smoothstep(.21,.8,band*.5+veins*.24+flutes*.26));
  let marl=mix(screeCol,vec3f(.36,.32,.25)*(.57+.51*band+.36*a.r),chalk*.82);
  let stratum=marl*(.75+.36*fr.a+.16*(b.g-.5))*mix(.64,1.18,smoothstep(.2,.62,flutes+.23*geology.x));
  let ledges=smoothstep(.69,.93,nrm.y+.27*(p2.r-.5))*(1.-smoothstep(490.,627.,wp.y));
  let alp=mix(stratum,mix(vec3f(.072,.091,.042)*(.56+.72*fr.g),canopy,dense),ledges*.93*(1.-face));
  // Differentiate the iron-rich western scarps, pale north-facing limestone
  // and blue-grey eastern slate. Talus fans run down the gully walls.
  let flank=wp.x+.29*wp.z+415.*(geology.x-.5);
  let oxide=smoothstep(-915.,-1870.,flank);
  let schist=smoothstep(1090.,2310.,flank);
  let pigment=mix(mix(vec3f(1.03,1.05,1.06),vec3f(1.15,.98,.82),oxide),
    vec3f(.77,.89,1.06),schist);
  let chute=groundField(vec2f(.041*wp.x+.027*wp.z+2.5*(geology.x-.5),
    .0063*wp.y-.004*wp.z+.002*wp.x));
  let channelRock=smoothstep(.33,.64,chute*.68+veins*.21+fr.b*.11);
  let weathered=1.+(.43*(channelRock-.5)+.22*(p2.g-.5))*smoothstep(.04,.36,1.-nrm.y);
  // Vertical gullies survive across the valley. Broad dark spurs catch
  // early snow in sheltered folds, with distinct iron and slate beds.
  let ridgeMask=smoothstep(284.,572.,wp.y)*smoothstep(136.,634.,dist);
  let spurFrame=vec2f(.023*wp.x+.014*wp.z+.0042*wp.y,.0026*wp.y-.004*wp.z)+2.9*bend.xy;
  let spine=groundField(spurFrame);
  let ribsFine=groundField(spurFrame*3.37+vec2f(.72*spine,.32*veins));
  let grooveRock=smoothstep(.09,.37,abs(.52*spine+.28*ribsFine+.2*veins-.49));
  let foldedStone=mix(vec3f(.066,.073,.088),vec3f(.40,.395,.38),
    smoothstep(.19,.83,.42*band+.17*veins+.21*spine+.20*grooveRock));
  let highStone=mix(alp,foldedStone*(.71+.34*flutes+.16*chute),ridgeMask*.82);
  let sediment=mix(highStone,rock*(.91+.29*band),fractured*.54)*pigment*weathered;
  col=mix(col,sediment*(1.-fissure),highCliff*(.82+.12*steep));
  let scrape=(1.-valley)*openLand*bareBank*smoothstep(5.,28.,wp.y)*(1.-ridgeMask);
  let seamTone=mix(vec3f(.117,.093,.065),vec3f(.41,.40,.37),.37*band+.42*fr.a+.21*chute);
  col=mix(col,seamTone*(1.-fissure)*(.61+.72*c.g)*(1.-.48*crack),.58*scrape);
  let apron=valley*openLand*smoothstep(.17,.63,flow.g+.25*(fr.a-.5))*(1.-cirque);
  let shards=mix(vec3f(.112,.079,.048),vec3f(.42,.405,.37),.28*chute+.39*fr.r+.33*band);
  // Let resistant strata show through the loose talus, especially in
  // dry, eroded gullies. Dark vegetation gathers on the shaded shelves.
  let descent=clamp((1.-nrm.y)*3.3+.21*(p2.g-.5),0.,1.);
  let bladeEdge=1.-smoothstep(.026,.185+min(.24,pix*.011),abs(fract(foldLine*.87+.32*a.g)-.5));
  let scoured=valley*openLand*smoothstep(.14,.65,flow.g+.33*descent);
  let gash=smoothstep(.27,.72,.52*flow.b+.27*(1.-veins)+.21*(1.-a.r)+.21*chute);
  let scrub=smoothstep(.25,.71,.52*flow.r+.4*stand+.08*fr.g+.28*(1.-sunFace))*
    smoothstep(.52,.94,nrm.y)*(1.-smoothstep(306.,411.,wp.y));
  let scar=shards*weathered*pigment*(.61+.64*b.r)*(1.04-.47*gash+.14*bladeEdge);
  col=mix(col,scar,apron*(.64-.36*steep));
  let ribs=mix(rock*(.64+.46*band),shards,clamp(.8-.52*descent-.26*bladeEdge,0.,1.));
  col=mix(col,ribs*pigment*(.65+.57*veins)*(1.-.32*gash),scoured*(.23+.43*descent));
  col=mix(col,canopy*(.65+.46*fr.r),scoured*scrub*.51);
  // Continuous rocky outcrops. Blend gradients in world space, projecting
  // the result onto the tangent plane only once, even at a three-way seam.
  let cliffWall=smoothstep(.074,.33,1.-nrm.y+.12*(fr.r-.5)+.095*flow.g)
    *(1.-smoothstep(196.,720.,dist))*openLand*smoothstep(1.,5.,wp.y);
  // Close by, the limestone breaks through the turf stone by stone, in the same scan as the walls.
  let knuckle=stony*closeBy*openLand*smoothstep(1.,5.,wp.y);
  var cliffMask=max(cliffWall,knuckle);
  if(cliffMask>.001){
    let q=wp+vec3f(bend.x,bend.z,bend.y)*5.7+vec3f(warpXY.x,warpXY.y,warpXY.x)*1.16;
    let weights=pw;
    var gradient=vec3f(0.);
    var response=vec2f(0.);
    // Combine a coarse fracture network with finer grains near the camera.
    let scale=1./6.85;
    let mip=max(.0,log2(max(.00001,pix)*f32(textureDimensions(cliff).x)*scale*.64));
    for(var planeId=0;planeId<3;planeId++){
      let weight=weights[planeId];
      if(weight<.002){continue;}
      let axis=select(vec3f(1.,0.,0.),vec3f(0.,0.,1.),planeId==0);
      let down=select(vec3f(0.,-1.,0.),vec3f(0.,0.,1.),planeId==1);
      let uv=vec2f(dot(q,axis),dot(q,down))*scale;
      let rockPatch=groundPatch(uv*1.49);
      var tex=patchLevel(cliff,sr,uv,rockPatch,mip);
      let micro=1.-smoothstep(.026,.11,pix);
      if(micro>.005){
        let grain=patchLevel(cliff,sr,uv*3.278+.172,groundPatch(uv*4.42),mip+1.71);
        tex+=vec4f(grain.rg-.5,grain.b-.415,grain.a-.912)*(.37*micro);
      }
      gradient+=(axis*(tex.r-.5)-down*(tex.g-.5))*weight;
      response+=tex.ba*weight;
    }
    cliffMask=max(cliffWall,smoothstep(.30,.72,knuckle+(response.x-.414)*2.2)*smoothstep(0.,.25,knuckle));
    let chipsRock=clamp(1.+(response.x-.414)*4.38,.23,1.82);
    let cavities=clamp(.28+.78*response.y,.32,1.);
    let shade=mix(.52,1.14,smoothstep(.32,.71,.4*chute+.37*a.r+.23*b.g));
    let mineralBase=mix(col,vec3f(.24,.238,.232)*pigment*(.48+.83*band),.67)*shade;
    let wetFace=mix(vec3f(1.),vec3f(.71,.78,.823),localWeather.y*gash);
    col=mix(col,mineralBase*chipsRock*cavities*wetFace,cliffMask);
    let faceN=normalize(mix(n,nrm,.38*cliffMask));
    n=normalize(faceN+cliffMask*1.94*(gradient-faceN*dot(gradient,faceN)));
  }
  // Stratified loam in the bare spots between stems. Retain the fine
  // normal and gravel occlusion on the steep chalk as well as the trail.
  let mulch=smoothstep(.04,.42,loam)*openLand*valley*closeSoil;
  col*=1.+mulch*clamp((scan.g-grit.g)*2.6+(fr.g-.5)*.35,-.48,.49);
  col*=1.-.31*flow.b-.48*flow.a;
  // Accumulation follows surface inclination and wind exposure. Give the
  // high cirques a summer snow line, leaving the tide and fords clear.
  // Runoff exposes ribs aligned with gravity. Chalk and iron beds change
  // dip across the range, without a continuous stripe around the horizon.
  let erosion=clamp(.41*spine+.26*ribsFine+.23*veins+.10*fr.r,0.,1.);
  let fluteShade=smoothstep(.09,.31,abs(erosion-.47));
  let fracture=smoothstep(.34,.73,abs(nrm.y-.94)+.42*fluteShade);
  let cirqueFace=mix(vec3f(.082,.086,.098),vec3f(.40,.39,.37),
      smoothstep(.21,.79,erosion+.12*(p2.g-.5)+.17*grooveRock));
  col=mix(col,cirqueFace*(.75+.37*channelRock+.27*bladeEdge)*pigment,ridgeMask*(.19+.47*fracture));
  // Windward/sheltered faces keep different mixtures of iron-rich chips,
  // lichen and soil in the upper valley. Reuse the existing erosion inputs.
  let headwall=valley*smoothstep(215.,315.,wp.y)*(1.-smoothstep(408.,535.,wp.y))*openLand;
  let flake=smoothstep(.34,.71,.39*channelRock+.31*gash+.3*veins);
  let lichen=mix(vec3f(.058,.068,.038),vec3f(.193,.167,.102),sunFace);
  let shelfLife=smoothstep(.56,.92,nrm.y+.26*(gully-.5))*(1.-flake*.78);
  col=mix(col,mix(stratum*pigment*(.54+.83*flake),lichen*(.67+.72*fr.g),shelfLife),headwall*.41);
  let snowline=wp.y+geology.x*68.+(a.r-.5)*66.+(b.g-.5)*25.-nrm.z*79.+
      156.*(1.-fluteShade)*ridgeMask-98.*fracture;
  let icefield=smoothstep(694.,882.,snowline+67.*(far1.g-.5)+72.*(gully-.5)+82.*(.43-grooveRock)+
    (1.-channelRock)*127.*smoothstep(532.,703.,wp.y));
  col=seasonal(col,wp.y);
  let pack=max(icefield,snowCover(wp.y)*smoothstep(.06,.55,wp.y));
  if(pack>.001){
    let flurry=.44*geology.y+.31*a.a+.16*b.r+.09*c.a;
    let drift=pack*(.68+.59*flurry-.32*run-.09*forest);
    let stick=smoothstep(.31,.84,nrm.y+.32*(flurry-.5))*(1.-.83*tide);
    let snow=smoothstep(.08,.85,drift)*stick;
    let crystals=vec3f(.78,.842,.89)*(.79+.24*flurry+.11*fr.g);
    col=mix(col,crystals,snow);
    n=normalize(mix(n,nrm+vec3f(fr.r-.5,0.,fr.g-.5)*.111,snow*.93));
    glaze*=1.-snow;
    puddle*=1.-snow;
  }
  let sunlit = (1.0 - max(joint * 0.4, crack * 0.10) * steep) * sunHere;
  // Low sun skims a rock face: the shadow map then alternates triangle by triangle. Let it fade out first.
  let skim = mix(1.0, smoothstep(0.02, 0.36, dot(nrm, SUN)), smoothstep(0.22, 0.46, 1.0 - nrm.y));
  let wrap = skim * clamp((dot(n, SUN) + 0.12 * cover) / (1.0 + 0.12 * cover), 0.0, 1.0);
  let open = skyView(hmap, sr, wp, vec3f(0.0));
  let amb = mix(GNDAMB, SKYAMB, n.y * 0.5 + 0.5) * (0.2 + 0.8 * open) + vec3f(0.05, 0.03, 0.016) * (1.0 - open);
  // light in the shade still has a direction: most of it comes from the bright side of the sky
  let side = mix(0.36, 1.6, dot(n, normalize(vec3f(SUN.x, 0.62, SUN.z))) * 0.5 + 0.5);
  let cool = mix(vec3f(1.0), vec3f(1.19, 1.21, 1.25), wild * (1.0 - sunHere));
  col *= 1.0 - localWeather.y * (0.21 + 0.28 * farm) * smoothstep(.45,.90,n.y);
  var out = col * (SUNCOL * wrap * sunlit * 0.9 + amb * side * cool + localLight(wp,n));
  if(solar.headlights[0].w>0.){out+=col*trafficLight(wp,n,cam,localWeather.y);}
  out += SKYAMB*localWeather.y*farm*pow(1.-clamp(dot(n,normalize(cam-wp)),0.,1.),4.)*.18;
  out+=SKYAMB*glaze*(.06+.36*pow(1.-clamp(dot(n,V),0.,1.),4.));
  if(puddle>.005){
    let ray=reflect(-V,n);
    let reflection=stormBank(ray,bank,bs,1.7);
    let surface=mix(atmos(ray),reflection.rgb,reflection.a);
    let gloss=pow(max(dot(ray,SUN),0.),196.)*sunlit;
    out=mix(out,surface,puddle*(.19+.68*pow(1.-clamp(dot(V,n),0.,1.),3.)))+SUNCOL*gloss*puddle;
  }
  // wet sand mirrors the sky at a low angle
  let F = pow(1.0 - max(dot(n, V), 0.0), 5.0);
  out += atmos(reflect(-V, vec3f(0.0, 1.0, 0.0)) * vec3f(1.0, 1.0, 1.0)) * F * wet * sandy * 0.7;
  out += SKYAMB*sheen*(.096+.61*F);
  // sunlit shallows and white pebbles throw their light back up the rocks, into the overhangs most of all
  let fromSea=select(0.,1.,coastal)*marineStone*exp(-max(wp.y,0.)*.028)*(.62-.38*n.y)*max(SUN.y,0.)*(1.-.8*localWeather.x);
  out += col*SUNCOL*vec3f(.235,.275,.255)*fromSea;
  // A puddle directly beneath the chassis cannot see the open sky. Fade
  // contact as the suspension lifts, and never shadow the floor under a bridge.
  let chassis=(solar.carInv*vec4f(wp,1.)).xyz;
  if(abs(chassis.x)<4. && abs(chassis.z)<2.8 && abs(chassis.y)<1.55){
    let bodyD=max(abs(chassis.xz)-vec2f(1.78,.63),vec2f(0.));
    let tyreD=abs(chassis.xz)-vec2f(1.34,.82);
    let contactShadow=exp(-dot(bodyD,bodyD)*4.8);
    let tyres=exp(-dot(tyreD,tyreD)*13.);
    let floorMask=1.-smoothstep(.34,1.55,abs(chassis.y));
    out*=1.-floorMask*max(.91*contactShadow,.97*tyres);
  }
  if(dist<108.){out*=trafficContact(wp);}
  out = aerial(out, cam, wp);
  if(solar.zen.w>.001 && dist>300. && wp.y>cam.y){
    let bankHaze=stormBank(-V,bank,bs,4.);
    let spray=max(smoothstep(980.,3850.,dist),
      solar.weather.x*smoothstep(300.,1350.,dist)*smoothstep(0.,.16,-V.y))*bankHaze.a;
    out=mix(out,bankHaze.rgb,spray*(.53+.37*solar.weather.x));
  }
  return vec4f(out, 2.0 + log(max(dist, 1.0)));
}
// Never finer than the picture can show: from afar the small cracks would only flicker, and cost the most to read.
${lattice}
${scans}
${impacts}
fn rockHeight(q: vec3f, pix: f32, rk: texture_3d<f32>, rs: sampler) -> f32 {
  var h = rockLow(q, pix, rk, rs);
  let k = 1.0 - smoothstep(0.3, 0.6, pix);
  if (k > 0.0) { h = mix(h, textureSampleLevel(rk, rs, q.yzx * 0.043 + vec3f(0.6, 0.2, 0.4), 0.0).b, 0.18 * k); }
  return h;
}
fn rockLow(q: vec3f, pix: f32, rk: texture_3d<f32>, rs: sampler) -> f32 {
  var h = textureSampleLevel(rk, rs, q * 0.0058, 0.0).g;
  let k = 1.0 - smoothstep(0.8, 1.6, pix);
  if (k > 0.0) { h = mix(h, textureSampleLevel(rk, rs, q.zxy * 0.0171 + vec3f(0.3, 0.7, 0.1), 0.0).g, 0.4 * k); }
  return h;
}
// A solid broken into blocks: which way this one leans (-0.5..0.5 each way), and how far it is to the nearest joint.
fn blocks(p: vec3f) -> vec4f {
  let i = floor(p - 0.5);
  var f1 = 9.0;
  var f2 = 9.0;
  var own = vec3f(0.0);
  for (var k = 0; k < 8; k++) {
    let c = i + vec3f(f32(k & 1), f32((k >> 1) & 1), f32((k >> 2) & 1));
    let v = p - (c + 0.16 + 0.68 * cell3(c + 11.5));
    let d = dot(v, v);
    if (d < f1) { f2 = f1; f1 = d; own = c; } else if (d < f2) { f2 = d; }
  }
  return vec4f(cell3(own + 5.5) - 0.5, sqrt(f2) - sqrt(f1));
}
fn cell3(p: vec3f) -> vec3f {
  var q = fract(p * vec3f(0.1031, 0.1030, 0.0973));
  q += dot(q, q.yxz + 33.33);
  return fract((q.xxy + q.yxx) * q.zyx);
}
// Round plants scattered in space: where the ground cuts through one, it grows there. Gives the way its crown bulges, and
// in w one plus a number of its own, or nothing at all.
fn plants(p: vec3f, n: vec3f, size: f32, keep: f32) -> vec4f {
  let q = p / size;
  let i = floor(q - 0.5);
  var best = 0.0;
  var found = vec4f(0.0);
  for (var k = 0; k < 8; k++) {
    let c = i + vec3f(f32(k & 1), f32((k >> 1) & 1), f32((k >> 2) & 1));
    let h = cell3(c + 0.5);
    if (h.x > keep) { continue; }
    let v = q - (c + 0.28 + 0.44 * cell3(c + 37.5));
    let dn = dot(v, n);
    let r = 0.25 + 0.2 * h.y;
    let rr = r * r - dn * dn;
    if (rr < 0.012) { continue; }
    let t = v - n * dn;
    let up = rr - dot(t, t);
    if (up > best) { best = up; found = vec4f(t / sqrt(rr), 1.0 + h.z * 0.999); }
  }
  return found;
}
fn rockAt(p: vec3f, f: f32, w: vec3f, nz: texture_2d<f32>, sr: sampler) -> vec4f {
  let q = p * f;
  return textureSample(nz, sr, q.zy) * w.x + textureSample(nz, sr, q.xz) * w.y + textureSample(nz, sr, q.xy) * w.z;
}
`, [skyLib, shadowLib, tunnelLib, heightLib, shingleLib]);

const holed = wgslFn(/* wgsl */`
fn holed(wp: vec3f) -> vec4f { if (inHole(wp)) { discard; } return vec4f(0.0); }
`, [tunnelLib]);

/** The land as a few meshes, and what each must be drawn with to cast a shadow (the tunnel is open at both ends). */
export function buildTerrain(deps) {
  const mat = new THREE.NodeMaterial(), geometry=gridGeometry();
  landTiles(geometry);
  drainage();
  const hydro=new THREE.DataTexture(basin,basinWidth,basinHeight);
  hydro.minFilter=THREE.LinearMipmapLinearFilter;
  hydro.magFilter=THREE.LinearFilter;
  hydro.generateMipmaps=true;
  hydro.needsUpdate=true;
  const map=new THREE.DataTexture(maskPixels(),layout.w,layout.h);
  map.minFilter=THREE.LinearMipmapLinearFilter;
  map.magFilter=THREE.LinearFilter;
  map.generateMipmaps=true;
  map.needsUpdate=true;
  const nz = texture(deps.noise2D), rk = texture3D(deps.rock);
  mat.fragmentNode = groundShade({ wp: positionWorld, nrm: normalWorld, info: uv(), cam: U.camPos, time: U.time,
    log0:U.rioLog0, log1:U.rioLog1, thirdLog:U.rioLog2, contacts:U.rioSlip,
    catchment:texture(hydro),parcels:texture(map),cliff:texture(deps.cliff),chips:texture(deps.chips),chipNR:texture(deps.chipNR),fines:texture(deps.fines),dustNR:texture(deps.dustNR),relief:texture(deps.relief),
    bank:texture(deps.storm),bs:sampler(texture(deps.storm)),soil:texture(deps.soil), hmap: texture(deps.heights), nz, sr: sampler(nz), rk, rs: sampler(rk), ...lightInputs(deps) });
  const grid = new THREE.Mesh(geometry, mat);
  grid.frustumCulled = false;
  // the dearest thing to shade, so it waits until whatever stands in front of it is there
  grid.renderOrder = 2;
  const strips = [];
  for (const [a, b] of [[0, TUNNEL.s0 - 1], [TUNNEL.s1 + 1, AT.gate - 14]]) {
    const parts = Math.ceil((b - a) / 130);
    for (let i = 0; i < parts; i++) for (const side of [-1, 1]) { const m = new THREE.Mesh(stripGeometry(side, lerp(a, b, i / parts), lerp(a, b, (i + 1) / parts)), mat); m.renderOrder = 1; strips.push(m); }
  }
  // Share the cliff shader, continuous normals, and world-space strata.
  // A separate solid spans open water above the bathymetry.
  const roof=arcoMarino();
  const rock=ground(roof.pos,roof.info,roof.index);
  rock.userData.solids=roof.solids;
  const arch=new THREE.Mesh(rock,mat);
  arch.renderOrder=1;
  arch.frustumCulled=false;
  strips.push(arch);
  return { grid, strips, river: streamMesh(deps), caster: holed({ wp: positionWorld }) };
}

// The bottom and water share integer grid corners and the NE/SW diagonal.
// The hardware depth test cuts the channel around shoals as the level falls.
const streamShade=wgslFn(`
fn streamShade(wp:vec3f, st:vec2f, normal:vec3f, cam:vec3f, time:f32, bow:vec4f, path:vec4f,
               ripple0:vec4f, ripple1:vec4f, ripple2:vec4f, ripple3:vec4f,
               limb0:vec4f, limb1:vec4f, limb2:vec4f, slip:vec3f,
               mirror:texture_2d<f32>, skyline:texture_2d<f32>, dome:texture_2d<f32>, ds:sampler,
               nz:texture_2d<f32>, sr:sampler, ${LIGHT_PARAMS})->vec4f {
  let depth=wp.y-st.y;
  let braid=vec2f(groundField(wp.xz*.047),groundField(wp.xz*.131));
  let eddy=(braid-.5)*2.57+sin(wp.zx*.27)*.23;
  let p=select(vec2f(st.x*3.6,wp.z)+eddy*.29,wp.xz+eddy*1.42,wp.z< -400.);
  let rip=textureSample(nz,sr,p*vec2f(.43,.18)-vec2f(0.,time*.29));
  let lace=textureSample(nz,sr,p*vec2f(.93,.67)-vec2f(.08,time*1.12)+.14*rip.rg);
  let chop=textureSample(nz,sr,wp.xz*.22+eddy*.47);
  let view=normalize(cam-wp);
  let seg=path.xy-bow.xy;
  let along=clamp(dot(wp.xz-bow.xy,seg)/max(.01,dot(seg,seg)),0.,1.);
  let gap=length(wp.xz-bow.xy-along*seg);
  let wake=mix(bow.z,path.z,along)*(1.-smoothstep(.25,1.32+along,gap));
  let edge=1.-smoothstep(.006,.085,depth+.058*(lace.b-.5));
  let bubbles=smoothstep(.52,.81,.53*rip.b+.47*lace.r);
  let riffle=(1.-smoothstep(.02,.27,depth))*.28+smoothstep(.48,.74,chop.r)*.29;
  var foam=0.;
  var slope=dropNormal(wp.xz,time,length(cam-wp),weatherAt(wp.xz).x)*.17;
  if(ripple0.z>0.){
    let impacts=array<vec4f,4>(ripple0,ripple1,ripple2,ripple3);
    for(var j=0;j<4;j++){
      let e=impacts[j];
      if(e.z<=0.){break;}
      let d=wp.xz-e.xy;
      let r=length(d);
      let radius=.045+e.w*(.88+.38*e.z);
      let wave=r-radius+.032*(lace.b-.5);
      let power=sqrt(e.z)*(1.-smoothstep(.03,1.38,e.w))*smoothstep(.003,.075,depth);
      let crest=1.-smoothstep(.012,.095+.055*e.w,abs(wave));
      let train=1.-smoothstep(.025,.18,abs(wave+.17));
      slope+=d/max(.012,r)*power*(.49*crest-.28*train)*sin(23.*wave+.68);
      foam+=power*((.52+lace.b)*crest+.19*train+1.32*(1.-smoothstep(.0,.32,r))*(1.-smoothstep(.02,.48,e.w)));
    }
  }
  var contact=0.;
  if(dot(limb0.zw,limb0.zw)>.0001){
    let limbs=array<vec4f,3>(limb0,limb1,limb2);
    for(var j=0;j<3;j++){
      let limb=limbs[j];
      let span2=dot(limb.zw,limb.zw);
      if(span2<.0001){break;}
      let rel=wp.xz-limb.xy;
      let d=rel-limb.zw*clamp(dot(rel,limb.zw)/span2,-1.,1.);
      let dist=length(d);
      contact=max(contact,1.-smoothstep(.02,.175,dist));
      let wave=dist+.036*(lace.g-.5);
      let lip=1.-smoothstep(.018,.09,abs(wave-.086));
      foam+=lip*(.095+.78*slip[j])*(.23+.77*lace.r);
      slope+=d/max(.02,dist)*lip*(.11+.24*slip[j]);
    }
  }
  let froth=clamp((.09+2.3*bubbles)*(riffle+edge*.22+wake*1.2)+foam,0.,1.);
  let longWave=textureSample(nz,sr,vec2f(.023*wp.x+.009*wp.z,.031*wp.z)+eddy*.036-vec2f(time*.003,time*.015));
  let calm=smoothstep(7.,123.,length(cam-wp));
  let bump=((rip.ra-.5)*.36+(lace.bg-.5)*(.24+froth*.35))*(1.-.74*calm)+slope+(longWave.ra-.5)*(.095+.086*calm);
  let n=normalize(normal+vec3f(bump.x,0.,bump.y));
  let sunlit=weatherLight(wp)*sunAt(wp+.12*n,.85,smat,smap,sh,wmat,wmap,cmat,cmap);
  let scatter=mix(vec3f(.125,.105,.072),vec3f(.025,.063,.047),smoothstep(.02,.36,depth));
  let albedo=mix(scatter*(.61+.66*chop.b+.21*lace.g),vec3f(.68,.73,.669),froth);
  let refl=reflect(-view,n);
  let fresnel=.055+.80*pow(1.-clamp(dot(view,n),0.,1.),4.);
  let light=SKYAMB*.72+SUNCOL*sunlit*max(.0,dot(SUN,n))*.66+localLight(wp,n);
  let sky=atmos(normalize(vec3f(refl.x,max(.02,refl.y),refl.z)));
  let glint=pow(max(0.,dot(refl,SUN)),172.)*sunlit;
  let pool=textureSample(nz,sr,p*.013+eddy*.032).ga;
  if(depth<.002 || abs(st.x)>1.){discard;}
  if(wp.y>235. && wp.z< -700.){
    // Wind streaks, a shallow stony shelf, then blue-green absorption.
    // March a reflected ray against the actual contours and canopy heights.
    let gust=smoothstep(.27,.76,.55*longWave.b+.45*pool.x);
    let tiltLake=(longWave.rg-.5)*.056+(rip.gb-.5)*(.022+.057*gust)*(1.-.56*calm)+slope;
    let up=normalize(vec3f(tiltLake.x,1.,tiltLake.y));
    let ray=reflect(-view,up);
    let eye=clamp(dot(view,up),0.,1.);
    let F=.032+.954*pow(1.-eye,5.);
    let skyRay=normalize(vec3f(ray.x,max(.023,ray.y),ray.z));
    var reflected=skyWithClouds(skyRay,dome,ds,1.7+gust).rgb;
    let mountain=textureSampleLevel(skyline,sr,vec2f(domeUV(ray).x,.5),0.).rgb;
    let slopeSky=ray.y/max(.01,length(ray.xz));
    let heightSky=mountain.r*(255./478.);
    let white=smoothstep(.54,.98,mountain.b)*smoothstep(heightSky*.76,heightSky+.014,slopeSky);
    let needles=mix(vec3f(.099,.106,.116),vec3f(.47,.51,.56),white);
    let farLight=needles*(SKYAMB+SUNCOL*(.28+.2*pool.x));
    let peaks=mix(farLight,atmos(skyRay),.19+.54*mountain.g);
    reflected=mix(reflected,peaks,1.-smoothstep(heightSky-.013,heightSky+.017,slopeSky));
    let origin=wp.xz-vec2f(${lake.x}.,${lake.z}.);
    var r=.74;
    for(var i=0;i<68;i++){
      let uv=(origin+ray.xz*r)/512.+.5;
      if(any(uv<vec2f(.003))||any(uv>vec2f(.997))){break;}
      let t=textureSampleLevel(mirror,sr,uv,0.);
      let h=(t.r*255.-32.)*.5;
      if(h>max(.07,ray.y*r+.03)){
        let crag=smoothstep(3.,38.,h);
        let grass=mix(vec3f(.074,.079,.037),vec3f(.16,.153,.137),crag);
        let wood=mix(grass,vec3f(.195,.046,.021),t.b);
        let tint=mix(wood,vec3f(.024,.043,.024),t.g);
        let off=vec2f(.004,0.);
        let norm=normalize(vec3f(t.r-textureSampleLevel(mirror,sr,uv+off,0.).r,.016,
          t.r-textureSampleLevel(mirror,sr,uv+off.yx,0.).r));
        let sunFace=clamp(dot(norm,SUN),0.,1.)*(.47+.53*pool.y);
        reflected=mix(tint*(SKYAMB*.93+SUNCOL*sunFace*sunlit),reflected,.08+.09*crag);
        break;
      }
      r+=max(1.85,t.a*166.-1.);
    }
    // karst water: white tufa and sunken logs under it, turquoise over the shelf, a blue eye in the middle
    let tufa=smoothstep(.02,.34,chop.b);
    let floorCol=mix(vec3f(.20,.205,.15),vec3f(.63,.61,.51),.25+.75*tufa)*(.45+.95*lace.a)*mix(1.,.36,smoothstep(.56,.70,pool.x));
    let water=mix(vec3f(.016,.170,.158),vec3f(.004,.050,.098),smoothstep(1.2,8.5,depth+1.3*(pool.y-.5)));
    let absorb=exp(-vec3f(.86,.235,.215)*depth*(1.+.75/max(.42,eye)));
    let lakeLight=mix(water,floorCol,absorb)*light;
    let solarGlitter=pow(max(0.,dot(ray,SUN)),650.)*sunlit;
    let out=mix(lakeLight,reflected,F*.87)+solarGlitter*SUNCOL*1.48+light*(foam+.44*wake)*.26;
    return vec4f(aerial(out,cam,wp),2.+log(max(1.,length(cam-wp))));
  }
  let bottom=groundField(wp.xz*.021+vec2f(5.,9.))*.62+.38*pool.x;
  let deep=mix(vec3f(.005,.025,.021),vec3f(.04,.119,.087),smoothstep(.07,.91,bottom+.14*(longWave.a-.5)));
  let shelf=smoothstep(.03,.73,depth+.24*(bottom-.5));
  let sediment=vec3f(.068,.082,.042)*smoothstep(.54,.91,pool.y)*(1.-smoothstep(.32,1.08,depth));
  let flowTint=select(albedo,mix(albedo,deep+sediment,shelf*.92),wp.z< -400.);
  let colour=(flowTint*light+(sky*fresnel*(.41+.34*calm)+glint*SUNCOL*.85)*(1.-.79*froth)*smoothstep(0.,.09,depth))*(1.-.64*contact);
  return vec4f(aerial(colour,cam,wp),2.+log(max(1.,length(cam-wp))));
}
${lattice}
${impacts}`,[skyLib,shadowLib]);
function streamMesh(deps){
  const pos=[],st=[],index=[],ids=new Map();
  function corner(x,j){
    const z=rio.z+j,id=x-bounds.x+(z-bounds.z)*bounds.w;
    if(!ids.has(id)){
      const [cx,y,w,fade]=rio.rows[j];
      ids.set(id,pos.length/3);
      pos.push(x,y-(1-fade)*1.35,z);
      st.push((x-cx)/w,woodGrid[id]);
    }
    return ids.get(id);
  }
  for(let j=0;j<rio.rows.length-1;j++){
    const [x,,w]=rio.rows[j];
    for(let a=Math.floor(x-w-2);a<=x+w+2;a++){
      const l=corner(a,j),r=corner(a+1,j),u=corner(a,j+1),v=corner(a+1,j+1);
      index.push(l,u,r,r,u,v);
    }
  }
  // Rio Alba is on the same two triangles as the physical bed. The river
  // surface meets each gravel bar by depth test rather than a hard shoreline.
  const {x:x0,z:z0,w,h,step}=valleyGrid;
  const pool=new Map();
  const addWater=k=>{
    if(!pool.has(k)){
      const x=x0+(k%w)*step,z=z0+Math.floor(k/w)*step;
      const v=floodplain(x,z);
      pool.set(k,pos.length/3);
      pos.push(x,x>1300?lake.level:waterLevel(z),z);
      st.push(Math.max(-.94,Math.min(.94,(v?.edge??5)*.025)),valleyHeights[k]);
    }
    return pool.get(k);
  };
  for(let j=1;j<h-1;j++)for(let i=340;i<541;i++){
    const x=x0+i*step,z=z0+j*step,k=j*w+i;
    const v=floodplain(x,z);
    if(!v||v.edge>16||Math.min(valleyHeights[k],valleyHeights[k+1],valleyHeights[k+w],valleyHeights[k+w+1])>v.level+.06)continue;
    const l=addWater(k),r=addWater(k+1),u=addWater(k+w),b=addWater(k+w+1);
    index.push(l,u,r,r,u,b);
  }
  // Clip interpolated depth on the same diagonal as the driveable mesh.
  for(let j=(lake.z-z0-lake.rz-4)/step|0;j<=(lake.z-z0+lake.rz)/step;j++)
  for(let i=(lake.x-x0-lake.rx-4)/step|0;i<=(lake.x-x0+lake.rx)/step;i++){
    const x=x0+i*step,z=z0+j*step,k=j*w+i;
    if(shore(x,z)>13||Math.min(valleyHeights[k],valleyHeights[k+1],valleyHeights[k+w],valleyHeights[k+w+1])>lake.level+.01)continue;
    const a=addWater(k),b=addWater(k+1),c=addWater(k+w),d=addWater(k+w+1);
    index.push(a,c,b,b,c,d);
  }
  const mirror=new THREE.DataTexture(reflection,512,512);
  const horizon=new THREE.DataTexture(skyline,2048,1);
  horizon.minFilter=horizon.magFilter=THREE.LinearFilter;
  horizon.wrapS=THREE.RepeatWrapping;
  horizon.needsUpdate=true;
  mirror.minFilter=mirror.magFilter=THREE.LinearFilter;
  mirror.needsUpdate=true;
  const g=new THREE.BufferGeometry(),m=new THREE.NodeMaterial(),nz=texture(deps.noise2D);
  g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
  g.setAttribute('uv',new THREE.Float32BufferAttribute(st,2));
  g.setIndex(index);
  g.computeVertexNormals();
  m.positionNode=positionLocal.sub(vec3(0,U.rioDrop.mul(positionLocal.z.greaterThan(-400).select(1,0)),0));
  m.fragmentNode=streamShade({wp:positionWorld,st:uv(),normal:normalWorld,cam:U.camPos,time:U.time,
    bow:U.rioBow,path:U.rioTrail,ripple0:U.rioRipple0,ripple1:U.rioRipple1,
    ripple2:U.rioRipple2,ripple3:U.rioRipple3,limb0:U.rioLog0,limb1:U.rioLog1,limb2:U.rioLog2,
    slip:U.rioSlip,mirror:texture(mirror),skyline:texture(horizon),dome:texture(deps.sky.texture),ds:sampler(texture(deps.sky.texture)),
    nz,sr:sampler(nz),...lightInputs(deps)});
  const mesh=new THREE.Mesh(g,m);
  mesh.renderOrder=3;
  return mesh;
}

/** RGBA half float: ground height, distance out from the shore, rockiness, openness to the waves. */
export function buildCoastMap() {
  const W = 1024, N = 512;
  const box = new THREE.Vector4(-700, -260, 2560, 1000);
  const data = new Uint16Array(W * N * 4);
  const half = THREE.DataUtils.toHalfFloat;
  for (let j = 0; j < N; j++) {
    for (let i = 0; i < W; i++) {
      const x = box.x + ((i + 0.5) / W) * box.z, z = box.y + ((j + 0.5) / N) * box.w;
      const d = inland(x, z);
      const off = Math.min(-d + cove(x, z) * rockCoast(x), breakwaterDistance(x, z) - 9);
      const reef=stackBed(x,z);
      const rocky = reef?1:rockCoast(x);
      const k = (j * W + i) * 4;
      data[k] = half(d < 0 ? groundHeight(x, z) : Math.max(groundHeight(x, z), 0.2));
      data[k + 1] = half(Math.min(off,reef?.distance??Infinity));
      data[k + 2] = half(rocky);
      data[k + 3] = half(openness(x, z));
    }
  }
  const t = new THREE.DataTexture(data, W, N, THREE.RGBAFormat, THREE.HalfFloatType);
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return { texture: t, box };
}
