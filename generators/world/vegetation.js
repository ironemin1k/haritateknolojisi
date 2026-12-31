// What grows here: Aleppo pines, holm oaks and olives, cypresses, palms along the front, and the scrub between
// them. Leaf cards painted in code and instanced over the hills.
import * as THREE from 'three/webgpu';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { wgslFn, float, texture, sampler, attribute, uv, positionWorld, positionLocal, normalWorldGeometry, vec3, sin, cos } from 'three/tsl';
import {LEAF,leafRect} from '../storm/vegetation/textures.js';
import {woodlandAtlas,stonePine} from './pineta.js';
import {pocketPlants} from './loza.js';
import { config } from '../config.js';
import { U } from '../core/uniforms.js';
import { rng, fbm2, clamp } from '../core/math.js';
import { skyLib, shadowLib, lightInputs, LIGHT_PARAMS } from '../sky/lib.js';
import { offRoad, roadAt, AT, TUNNEL } from '../road/path.js';
import { clearField, textureMask, width as fieldWidth, trailMask, avenue, broomPatches } from '../road/hills.js';
import { valleyAt,length as highway,nearValley,bridge,bridgeHalf,portals } from '../road/valle.js';
import {floodplain} from '../road/alba.js';
import {habitat,canopyShade} from './catchment.js';
import {nearHut,reflectBasin,shore,lake} from './lago.js';
import {exposedRock} from './scarps.js';
import {albaTrail,archesTrail,roccaTrail,vigneTrail} from './alba-trail.js';
import {excluded,parcels,point as farmPoint,channel,elevation} from './fields.js';
import {trackDistance} from '../road/tracks.js';
import { valleyGrid,valleyHeights } from './terrain.js';
import { passAt,passLength,nearPass,room,village,lookout } from '../road/pass.js';
import { originalLand, groundHeight, inland, wildness, isBeach, shoreZ, QUAY } from './land.js';
import { forestMask, plantWood, gates } from './bosco.js';
import { townOffset, site, olives } from '../road/borgo.js';

/** Dry grass: blades standing up from the foot of the card and bending over at the top. */
function bladeTexture() {
  const c = document.createElement('canvas'), r = rng(77);
  c.width = c.height = 256;
  const g = c.getContext('2d');
  for (let i = 0; i < 150; i++) {
    const x = 128 + (r() - 0.5) * 150, h = 90 + r() * 150, lean = (x - 128) * 0.5 + (r() - 0.5) * 90, w = 1.6 + r() * 2.2, k = 0.6 + r() * 0.55;
    g.fillStyle = `rgb(${[[178, 150, 92], [150, 128, 76], [196, 172, 116], [112, 110, 62]][(r() * 4) | 0].map((v) => (v * k) | 0).join(',')})`;
    g.beginPath();
    g.moveTo(x - w, 256);
    g.quadraticCurveTo(x - w, 256 - h * 0.6, x + lean, 256 - h);
    g.quadraticCurveTo(x + w, 256 - h * 0.6, x + w, 256);
    g.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}
function tuftGeometry() {
  const r = rng(3), q = new THREE.Quaternion(), e = new THREE.Euler();
  return mergeGeometries([0, 1, 2, 3].map((i) => { e.set((r() - 0.5) * 0.5, i * 0.8 + r() * 0.4, 0); q.setFromEuler(e); return card(2.0, 1.5, new THREE.Vector3((r() - 0.5) * 0.5, 0.66, (r() - 0.5) * 0.5), q, new THREE.Vector3(0, 1, 0), 0.85); }));
}

/** One palm frond lying along the card: slim leaflets with daylight between them, hanging from a pale rib. */
function frondTexture() {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 256;
  const g = c.getContext('2d'), r = rng(17), n = 124;
  for (let i = 0; i < n; i++) {
    const f = i / n, x = 30 + f * 452, side = i % 2 ? 1 : -1;
    const len = (118 * Math.pow(Math.sin(Math.PI * Math.pow(0.1 + f * 0.88, 0.75)), 0.7) + 8) * (0.72 + r() * 0.4);
    const k = 0.6 + r() * 0.7, dry = r() < 0.12;
    g.fillStyle = `rgb(${(dry ? [128, 112, 62] : [72, 88, 42]).map((v) => (v * k) | 0).join(',')})`;
    const tx = x + 34 + r() * 26, ty = 128 + side * len, bx = x + 12, by = 128 + side * len * 0.55, t = 3.4;
    g.beginPath();
    g.moveTo(x - t, 128);
    g.quadraticCurveTo(bx - t, by, tx, ty);
    g.quadraticCurveTo(bx + t, by, x + t, 128);
    g.fill();
  }
  g.strokeStyle = 'rgb(138,126,70)';
  g.lineWidth = 6;
  g.beginPath();
  g.moveTo(0, 128);
  g.lineTo(490, 128);
  g.stroke();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  t.flipY = false;
  return t;
}

// Leaves right before the lens step aside, in the depth pass as in the picture.
const lensLib = wgslFn(/* wgsl */`
fn atLens(uvv:vec2f,dist:f32) -> bool {
  return fract(52.9829189*fract(dot(floor(uvv*211.),vec2f(.06711056,.00583715))))>smoothstep(.85,2.3,dist);
}
`);
const leafShade = wgslFn(/* wgsl */`
fn leafShade(wp: vec3f, nrm: vec3f, uvv: vec2f, part: vec2f, cam: vec3f, fadeEnd:f32, leaves: texture_2d<f32>, s: sampler, pine:texture_2d<f32>, ps:sampler, ${LIGHT_PARAMS}) -> vec4f {
  // part.x: 0 bark, 1 leaves. part.y: how open to the sky this card sits in its crown
  // Preserve the spaces between leaflets at the middle mip levels.
  let tex = textureSampleBias(leaves, s, uvv, -.79);
  let toEye = cam - wp;
  let dist = length(toEye);
  let V = toEye / dist;
  let atlas=part.x>1.5 && part.x<4.9;
  let cutoff=select(mix(.48,.31,smoothstep(30.,260.,dist)),mix(.54,.418,smoothstep(22.,190.,dist)),atlas);
  if (part.x > 0.5 && part.x<4.9 && tex.a < cutoff) { discard; }
  if (part.x > 0.5 && part.x<4.9 && atLens(uvv, dist)) { discard; }
  // Fade each plant before its spatial batch leaves the view. The leaf
  // alpha and a stable object-space threshold hide the last silhouettes.
  if(fadeEnd>0. && dist>fadeEnd*.63){
    let loss=smoothstep(fadeEnd*.63,fadeEnd,dist);
    let threshold=fract(52.9829189*fract(dot(floor(uvv*163.),vec2f(.06711056,.00583715))+.31*part.y));
    if(loss>=threshold){discard;}
  }
  var n = normalize(nrm);
  // Leaf angles vary within the same spray. A smooth field avoids straight
  // colour boundaries cutting horizontally through a tree.
  let tint = .5+.22*sin(dot(wp.xz,vec2f(.414,.253)))+.16*sin(dot(wp.xz,vec2f(.119,-.472)))+
    .12*sin(dot(wp,vec3f(.032,.56,-.077)));
  if(atlas){
    let angle=fract(dot(wp,vec3f(.72,1.94,.86))*.1)*6.28318;
    n=normalize(n+vec3f(tex.g-.3,tex.r-.45,.6*tex.r-tex.g)*.68+
      vec3f(cos(angle),.46,sin(angle))*(tex.r-.41)*1.48);
  }
  let shadow = weatherLight(wp)*sunAt(wp + n * select(.11,.36,part.x>.5), 1.35, smat, smap, sh, wmat, wmap, cmat, cmap);
  var albedo = tex.rgb / max(tex.a, 0.35) * mix(vec3f(0.66, 0.72, 0.62), vec3f(1.1, 0.96, 0.74), tint) * mix(0.42, 1.0, part.y);
  // leaves by a dry coast are nearer grey than paint
  albedo = mix(vec3f(dot(albedo, vec3f(0.3, 0.6, 0.1))), albedo, 0.64);
  // The demo canopy stores luminance, leaf yellowing and twigs separately.
  if (part.x > 1.5) {
    let pineLeaf=part.x>2.5 && part.x<3.5;
    let undergrowth=part.x>3.5;
    let baseGreen=select(vec3f(.038,.081,.032),vec3f(.023,.061,.038),pineLeaf);
    let dryGreen=select(vec3f(.162,.174,.05),vec3f(.105,.132,.053),pineLeaf);
    let yellow=clamp(tex.g*.81+tint*.26,0.,1.);
    let blade=mix(baseGreen,dryGreen,yellow)*(.31+tex.r*1.27);
    let twig=mix(blade,vec3f(.091,.059,.029),tex.b*.91);
    let silver=smoothstep(2.12,2.4,part.x)*(1.-step(2.5,part.x));
    albedo=mix(twig,twig*vec3f(1.13,1.19,1.12)+vec3f(.023,.037,.033)*tex.r,silver)*(.49+.51*part.y)*select(1.,1.18,undergrowth);
  }
  if(part.x>3.14 && part.x<3.26){albedo*=vec3f(.73,.81,.64);}
  if(part.x>3.27 && part.x<3.5){
    let springTip=smoothstep(.37,.86,tex.r)*smoothstep(.16,.87,part.y);
    let larch=step(3.41,part.x);
    let needle=mix(vec3f(.65,.88,.91),vec3f(1.24,1.27,.83),larch);
    albedo=albedo*needle*(.85+.41*springTip)+vec3f(.039,.057,.009)*springTip;
  }
  if(part.x>3.51 && part.x<4.9){
    let lightTip=smoothstep(.37,.91,tex.r)*(1.-tex.b);
    let flower=step(4.41,part.x)*smoothstep(.78,.92,tex.g)*lightTip;
    let sage=mix(vec3f(.96,1.,.79),vec3f(.93,1.12,1.33),step(4.15,part.x));
    albedo=mix(albedo*sage,vec3f(.86,.52,.066),flower);
  }
  if(part.x>4.9){albedo=mix(vec3f(.61,.065,.007),vec3f(.88,.31,.016),part.y);}
  if (part.x < 0.5) {
    // Split the bark into vertical scales with shorter, irregular cross cracks.
    let a = uvv.x * 6.2831853;
    let r = uvv.y;
    let warp=sin(4.1*wp.y+.84*wp.x)+.61*sin(2.7*wp.z-5.9*wp.y);
    let groove = a * 17.0 + 1.72 * sin(31.0*r + 5.0*a +warp) + .81 * sin(55.0*r - 8.0*a);
    let cut = smoothstep(.45,.93,cos(groove));
    let split = smoothstep(.74,.98,cos(116.0*r + 3.2*sin(a*13.0) + 1.3*sin(a*7.0+9.0*r)));
    let grain = sin(groove*3.0+.6*sin(78.0*r + 11.0*a))*.14 + sin(groove*5.0)*.09;
    let detail = 1.0-smoothstep(21.0,72.0,dist);
    let base = mix(vec3f(.049,.037,.027),vec3f(.116,.081,.054),.48+.25*sin(7.0*a+3.1*r+warp)+.18*cos(13.0*a-13.0*r+warp));
    let twist=.021*sin(a*4.0+r*14.)+.034*sin(a*1.0-r*7.);
    let wood = textureSampleLevel(pine,ps,(uvv+vec2f(twist+.013*warp,.03*cos(3.*a)))*vec2f(1.,3.)+wp.xz*.18,max(0.,log2(dist*.24))).rgb;
    let bark = mix(base*vec3f(.77,.89,1.02),wood*vec3f(.356,.463,.522),.74*detail) * (1.02+detail*(.47*grain-.29*cut-.27*split));
    let moss = (1.0-smoothstep(.03,.24,r+.043*warp))*(.31+.18*sin(a*6.0+sin(31.0*r)));
    albedo = mix(bark,vec3f(.042,.058,.018),moss) * (.69+.58*smoothstep(.02,.23,r));
  }
  let wrap = clamp((dot(n, SUN) + 0.3) / 1.3, 0.0, 1.0);
  let through = pow(max(dot(-V, SUN), 0.0), 3.0) * 0.45 * min(1.,part.x);
  let amb = mix(GNDAMB, SKYAMB, n.y * 0.39 + 0.55) * mix(0.58, 1.0, part.y);
  let side = mix(0.5, 1.5, dot(n, normalize(vec3f(SUN.x, 0.62, SUN.z))) * 0.5 + 0.5);
  let cool = mix(vec3f(1.0), vec3f(1.12, 1.22, 1.42), 1.0 - shadow);
  let diffuse = mix(side,1.,.48);
  let direct=wrap*select(.73,.87,part.x>.5)+through;
  var col = albedo * (SUNCOL * direct * shadow + amb * diffuse * cool);
  if(atlas){
    // An opposing low sun transmits through leaf blades but not through wood.
    let rim=pow(max(dot(-V,SUN),0.),5.)*(1.-tex.b);
    let trans=.075*max(-dot(n,SUN),0.)+.29*rim;
    col+=albedo*SUNCOL*vec3f(1.2,1.,.64)*trans*(.21+.79*shadow);
  }
  if(wp.z < -325. && part.x>.5 && part.x<4.9){
    let growth=smoothstep(.44,.93,part.y);
    let variation=.5+.27*sin(wp.x*.51+wp.z*.34)+.23*sin(wp.z*.78-wp.x*.54);
    let green=mix(vec3f(.42,.59,.37),vec3f(.94,.88,.69),variation);
    col*=mix(vec3f(.86),green,growth*.91)*(1.-weatherAt(wp.xz).x*.21);
  }
  if (snowCover(wp.y)>.01 && part.x>.5) {
    let snow=snowCover(wp.y)*smoothstep(.05,.77,n.y+.35*tex.g)*smoothstep(.08,.66,part.y);
    let frost=vec3f(.65,.73,.78)*(amb+SUNCOL*shadow*wrap*.77);
    col=mix(col,frost,snow*.88);
  }
  col = aerial(col, cam, wp);
  return vec4f(col, 2.0 + log(max(dist, 1.0)));
}
`, [skyLib, shadowLib, lensLib]);

const setPart = (g, kind, open) => {
  const n = g.attributes.position.count, a = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) { a[i * 2] = kind; a[i * 2 + 1] = open; }
  g.setAttribute('part', new THREE.BufferAttribute(a, 2));
  return g;
};

function card(w, h, center, quaternion, normal, open) {
  const g = new THREE.PlaneGeometry(w, h);
  g.applyQuaternion(quaternion);
  g.translate(center.x, center.y, center.z);
  const n = g.attributes.normal;
  const p=g.attributes.position;
  for (let i = 0; i < n.count; i++) {
    const bend=new THREE.Vector3().fromBufferAttribute(p,i).sub(center).multiplyScalar(.72/w);
    const v=bend.add(normal).normalize();
    n.setXYZ(i,v.x,v.y,v.z);
  }
  // Shade the lower, inward-facing attachment more than the free tips.
  // Interpolate across each spray so that a whole card never lights as one.
  setPart(g,1,open);
  for(let i=0;i<n.count;i++){
    const f=(p.getY(i)-center.y)/h;
    g.attributes.part.setY(i,clamp(open*.73+.13+f*.46));
  }
  return g;
}

/** Cards scattered inside an ellipsoid, lit as if they were its surface, darker the deeper they sit. */
function cluster(r, count, rx, ry, rz, at, size) {
  const parts = [], q = new THREE.Quaternion(), e = new THREE.Euler();
  for (let i = 0; i < count; i++) {
    const dir = new THREE.Vector3(r() - 0.5, (r() - 0.36) * 0.95, r() - 0.5).normalize();
    const d = 0.35 + r() * 0.65;
    const c = new THREE.Vector3(at[0] + dir.x * rx * d, at[1] + dir.y * ry * d, at[2] + dir.z * rz * d);
    e.set((r() - 0.5) * 1.5, r() * Math.PI * 2, (r() - 0.5) * 1.5);
    q.setFromEuler(e);
    const n = new THREE.Vector3(dir.x, dir.y + 0.35, dir.z).normalize();
    const s = size * (0.57 + r() * 0.75);
    parts.push(card(s, s * 0.9, c, q, n, clamp((d * 0.7 + dir.y * 0.5 + 0.1))));
  }
  return parts;
}

function trunk(r0, r1, height, lean = 0) {
  const g = new THREE.CylinderGeometry(r1, r0, height, height>6 ? 7 : 9, height>6 ? 5 : 6);
  g.translate(0, height / 2, 0);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const f = p.getY(i) / height;
    const theta=Math.atan2(p.getZ(i),p.getX(i));
    const flare=1+(.41+.23*Math.sin(theta*5))*Math.max(0,1-f*5)+.088*Math.sin(3*theta+f*2)+.047*Math.sin(theta*7+f*9);
    p.setX(i, p.getX(i)*flare + lean * f * f);
    p.setZ(i, p.getZ(i)*flare+.22*r0*Math.sin(f*6.283)*Math.sin(f*Math.PI));
  }
  g.computeVertexNormals();
  g.userData.trunk = [r0, r1, height, lean];
  return setPart(g, 0, 0.6);
}

// Keep the dimensions used for rendering when the branches are merged.
function treeGeometry(parts) {
  const tree = mergeGeometries(parts);
  tree.userData.trunk = parts[0].userData.trunk;
  return tree;
}

/** A low thicket several metres wide: a few broad cards, for covering far slopes. */
function thicketGeometry(seed,kind) {
  const r=rng(seed),h=.59+.62*r(),spread=1.27+.96*r(),parts=[];
  // Rooted fans. Keep the bottom edge of each shoot buried even when
  // neighbouring roots sit on different sides of a rock shelf.
  for(let j=0;j<11;j++){
    const a=j*2.4+r(),reach=r()**.72;
    const len=h*(1.62-.52*reach+.43*r());
    const q=new THREE.Quaternion().setFromEuler(new THREE.Euler(.12+reach*.73,a,r()*.51-.255,'YXZ'));
    const root=new THREE.Vector3(Math.sin(a)*reach*spread*.67,-.16,Math.cos(a)*reach*.8);
    const axis=new THREE.Vector3(0,1,0).applyQuaternion(q);
    parts.push(card((1.23+r()*.87)*spread*.54,len,root.addScaledVector(axis,len*.44),q,
      new THREE.Vector3(Math.sin(a),.43,Math.cos(a)).normalize(),.32+.46*r()));
  }
  return canopy(mergeGeometries(parts),[4.21,4.04,4.57][kind],
    [[LEAF.BUSH_A,LEAF.BRACKEN,LEAF.BIRCH],[LEAF.BUSH_B,LEAF.BUSH_A],[14,LEAF.BUSH_B,14]][kind]);
}

function bushGeometry(seed){
  const r=rng(seed),width=.45+.63*r(),h=.59+.88*r(),parts=[];
  const variant=seed%3;
  for(let i=0;i<5;i++){
    const a=2.4*i+r()*.8,x=Math.sin(a),z=Math.cos(a);
    const rise=h*(.55+r()*.63),lean=width*(.14+.76*r());
    const fork=new THREE.Vector3(x*lean*.43,rise*.41-.07,z*lean*.43);
    const tip=new THREE.Vector3(x*lean,rise*.91,z*lean);
    if(i<3)parts.push(bough(new THREE.Vector3(0,-.14,0),fork,tip,.018+.012*r(),1));
    for(let j=0;j<3;j++){
      const q=new THREE.Quaternion().setFromEuler(new THREE.Euler(.26+r()*.63,a+1.79*j,r()*.8-.4,'YXZ'));
      const dir=new THREE.Vector3(0,1,0).applyQuaternion(q);
      const len=.61+.56*rise+.42*r();
      const at=fork.clone().lerp(tip,.22*j).addScaledVector(dir,len*.19);
      parts.push(card(len*(.61+r()*.35),len,at,q,new THREE.Vector3(x,.62,z).normalize(),.23+.24*j+.12*r()));
    }
  }
  return canopy(mergeGeometries(parts),[4.57,4.28,4.03][variant],
    [[14,LEAF.BUSH_A,14],[LEAF.BUSH_A,LEAF.BRACKEN],[LEAF.BUSH_B,LEAF.BUSH_A,LEAF.BEECH]][variant]);
}

// Each leaf plane uses a padded atlas cell, alternating branch silhouettes.
function canopy(geo,kind,family){
  const {part,uv}=geo.attributes;
  let index=0,rect;
  for(let i=0;i<part.count;i++){
    if(part.getX(i)<.5)continue;
    if(index%4===0)rect=leafRect(family[(index/4)%family.length]);
    part.setX(i,kind);
    const [u,v,x,y]=rect;
    uv.setXY(i,u+(x-u)*uv.getX(i),y-(y-v)*uv.getY(i));
    index++;
  }
  return geo;
}
function bough(start,control,end,radius,segments=3) {
  const path=new THREE.QuadraticBezierCurve3(start,control,end);
  const geo=new THREE.TubeGeometry(path,segments,1,segments===1?4:5,false);
  const {position:p,normal:n,uv}=geo.attributes;
  for(let i=0;i<p.count;i++){
    const f=uv.getX(i), c=path.getPointAt(f);
    const t=radius*(1.-.87*f);
    p.setXYZ(i,c.x+n.getX(i)*t,c.y+n.getY(i)*t,c.z+n.getZ(i)*t);
    uv.setXY(i,uv.getY(i),.25+f*.73);
  }
  return setPart(geo,0,.61);
}

// P. pinea has a flattened crown made of separate fans. Build outward
// from the actual trunk axis so that the bare branch forks meet it.
function pineGeometry(seed) {
  const r=rng(seed), V=THREE.Vector3;
  const trunkHeight=5.17+2.25*r(),sweep=.12+1.06*r(),forks=5+Math.floor(4*r());
  const parts=[trunk(.34,.17,trunkHeight,sweep)];
  const tilt=1.35*r()-.62,phase=6.28*r(),spread=.82+.57*r();
  const skirt=.31+.22*r();
  for(let j=0;j<forks;j++){
    const a=phase+j*2.39996+(r()-.5)*.47;
    const axis=new V(Math.cos(a),0,Math.sin(a)), lateral=new V(-axis.z,0,axis.x);
    const h=trunkHeight*(skirt+(.94-skirt)*(j+r()*.45)/forks);
    const base=new V(sweep*(h/trunkHeight)**2,h,0);
    const reach=spread*(2.8+(r()-.5)*1.54-.084*j);
    const tip=new V(sweep*.81,trunkHeight-.86+.19*j+r()*.61+axis.x*tilt,0).addScaledVector(axis,reach);
    const bend=base.clone().lerp(tip,.51).addScaledVector(lateral,r()-.5);
    bend.y-=.26+r()*.48;
    parts.push(bough(base,bend,tip,.134-j*.009));
    const fork=new THREE.QuadraticBezierCurve3(base,bend,tip).getPoint(.64);
    for(const sign of [-1,1]){
      const end=tip.clone().addScaledVector(lateral,sign*(.49+r()*.47)).addScaledVector(axis,r()*.46);
      end.y+=.35+r()*.46;
      parts.push(bough(fork,fork.clone().lerp(end,.57),end,.052,2));
      if(sign===1){
        const outer=tip.clone().addScaledVector(axis,.38+r()*.64);
        outer.y+=.04+r()*.46;
        parts.push(bough(fork,tip,outer,.038,2));
        parts.push(...cluster(r,3,.89,.38,.83,outer.toArray(),1.22+r()*.45));
      }
      parts.push(...cluster(r,6,1.41,.51,1.28,end.toArray(),1.63+r()*.56));
    }
  }
  parts.push(...cluster(r,22,2.11*spread,.61+.43*r(),2.27,[sweep,trunkHeight+1.07,.24],2.34));
  return treeGeometry(parts);
}

// White poplars carry ascending forks on a long leader. Willows fork
// lower and carry loose curtains on the outside of the curved limbs.
function riverside(seed,willow){
  const r=rng(seed),V=THREE.Vector3,h=willow?3.44:8.35;
  const parts=[trunk(willow?.34:.235,.089,h,.34)];
  for(let j=0;j<9;j++){
    const yaw=j*2.4+r()*.52,axis=new V(Math.cos(yaw),0,Math.sin(yaw));
    const s=(.24+.072*j)*h,base=new V(.34*(s/h)**2,s,0);
    const length=willow?2.04+1.36*r():1.34+.68*r()-.098*j;
    const tip=new V(.34,s+(willow?1.85:2.39)+r()*.8,0).addScaledVector(axis,length);
    const fork=base.clone().lerp(tip,.45).addScaledVector(axis,.52);
    fork.y+=willow?.64:-.47;
    parts.push(bough(base,fork,tip,(willow?.133:.08)*(1-.061*j)));
    parts.push(...cluster(r,7,1.14,willow?.72:1.56,1.16,tip.toArray(),willow?2.05:1.9));
    if(willow){
      const p=tip.clone().addScaledVector(axis,.72);
      p.y-=1.41;
      parts.push(...cluster(r,5,.54,1.75,.62,p.toArray(),1.66));
    }
  }
  parts.push(...cluster(r,14,1.18,1.39,1.11,[.34,h+1.4,0],1.87));
  return canopy(treeGeometry(parts),willow?2.27:2.4,willow?[LEAF.BIRCH,LEAF.BEECH]:[LEAF.POPLAR,LEAF.BIRCH]);
}

function orchardGeometry(){
  const r=rng(5177),parts=[trunk(.149,.082,1.78,.1)];
  for(let j=0;j<6;j++){
    const angle=j*2.4, d=j===5?.15:1.02;
    const x=d*Math.cos(angle),z=d*Math.sin(angle),y=j===5?3.14:2.15+r()*.68;
    const start=new THREE.Vector3(0,.93,0),end=new THREE.Vector3(x,y,z);
    const v=end.clone().sub(start);
    const b=new THREE.CylinderGeometry(.029,.083,v.length(),6,1,true);
    b.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0),v.normalize()));
    b.translate(...start.lerp(end,.5).toArray());
    parts.push(setPart(b,0,.55),...cluster(r,16,.9,.92,.9,[x,y,z],1.38));
  }
  const g=canopy(treeGeometry(parts),2,[LEAF.BUSH_A,LEAF.BEECH,LEAF.DENSE]);
  const fruit=[g];
  for(let i=0;i<37;i++){
    const a=i*2.4,d=1.35+r()*.48,h=1.5+r()*1.32;
    const orange=new THREE.SphereGeometry(.069+r()*.034,6,4);
    orange.translate(d*Math.cos(a),h,d*Math.sin(a));
    fruit.push(setPart(orange,5,r()));
  }
  return treeGeometry(fruit);
}
function oakGeometry(seed) {
  const r=rng(seed),V=THREE.Vector3;
  const lean=.1+.52*r(),H=2.26+r()*.96,spread=.81+r()*.59;
  const twig=rng(59166+seed);
  const forks=4+Math.floor(3*r()),parts=[trunk(.26,.112,H,lean)];
  for(let k=0;k<forks;k++){
    const a=k*2.4+r()*.84,h=H*(.28+.62*k/forks),L=spread*(1.09+r()*.89);
    const base=new V(lean*(h/H)**2,h,0),radial=new V(Math.cos(a),0,Math.sin(a));
    const tip=new V(lean,H+.19+r()*.97,0).addScaledVector(radial,L);
    const elbow=base.clone().lerp(tip,.58).addScaledVector(radial,.39);
    elbow.y-=.21+r()*.51;
    parts.push(bough(base,elbow,tip,.127-k*.007));
    const fork=new THREE.QuadraticBezierCurve3(base,elbow,tip).getPoint(.63);
    const bud=tip.clone().addScaledVector(new V(-radial.z,0,radial.x),.53+.46*r());
    bud.y+=.28+r()*.59;
    parts.push(bough(fork,fork.clone().lerp(bud,.47).addScaledVector(radial,.21),bud,.054,2));
    // The inside of a crown is airy. Keep a few lower secondary forks
    // visible between the large fans, some with a bare broken tip.
    if(twig()>.22){
      const side=new V(radial.z,.47+twig()*.68,-radial.x);
      const start=new THREE.QuadraticBezierCurve3(base,elbow,tip).getPoint(.35+.17*twig());
      const end=start.clone().addScaledVector(side,.48+twig()*.76).addScaledVector(radial,.42);
      const mid=start.clone().lerp(end,.37).addScaledVector(radial,.19);
      parts.push(bough(start,mid,end,.048,2));
      if(twig()>.19)parts.push(...cluster(twig,3,.56,.42,.46,end.toArray(),.94));
    }
    parts.push(...cluster(r,7,1.1,.78,.94,tip.toArray(),1.43),...cluster(r,5,.86,.63,.87,bud.toArray(),1.24));
  }
  parts.push(...cluster(r,16,1.51,1.17,1.48,[lean,H+.61+r()*.89,0],1.76));
  return treeGeometry(parts);
}

// Broken whorls and a single leader distinguish the high forest from
// the clipped cypress avenues and the broad parasol pines at the coast.
function mountainFir(seed){
  const r=rng(seed),V=THREE.Vector3,height=8.31+4.52*r(),lean=(r()-.5)*.95;
  const parts=[trunk(.218,.025,height,lean)],leaders=[];
  const larch=seed%3===1;
  const spread=(larch?2.19:1.82)+1.08*r(),foot=(larch?1.8:.42)+1.61*r(),exposure=r()*6.28;
  const layers=12+Math.floor(3*r()),shape=larch?.54:.64+.23*r();
  const tuft=rng(seed*7919+642);
  for(let i=0;i<layers;i++){
    const t=i/layers,h=foot+(height-foot)*t,width=spread*(1-t)**shape;
    const dim=.23+.46*t,count=5+Math.floor(r()*2);
    for(let j=0;j<count;j++){
      const a=i*2.4+6.283*j/count+.46*r(),wind=Math.cos(a-exposure);
      if(t<.7 && r()<.11-.09*wind)continue;
      const x=Math.sin(a),z=Math.cos(a);
      // The atlas branch begins at u=0 and grows along +u. Anchor the
      // petiole at the bole, then roll each fan around its own stem.
      const dir=new V(x,-.34+.51*t+.45*(r()-.5)-(larch?.16:0),z).normalize();
      const side=new V(z,0,-x).applyAxisAngle(dir,1.04*(r()-.5));
      const q=new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(dir,side,dir.clone().cross(side)));
      const length=.18+width*(.84+.37*r()+.13*wind);
      const y=h+.57*(r()-.5);
      const center=new V(lean*(y/height)**2,y,0).addScaledVector(dir,.486*length);
      const normal=new V(x,.57+.5*t,z).normalize();
      parts.push(card(length,length*(.64+r()*.41),center,q,normal,dim+.24*r()));
      if(t<.86 && tuft()<(larch?.34:.67)){
        // Drooping lateral sprays viewed edge-on expose the branch underside.
        // Keep them short near the terminal bud to preserve the taper.
        const fold=q.clone().multiply(new THREE.Quaternion().setFromAxisAngle(new V(1,0,0),1.28+tuft()*.54));
        const sprig=center.clone().addScaledVector(dir,-.067*length);
        sprig.y-=length*.087;
        parts.push(card(.86*length,.61*length,sprig,fold,normal,dim+.06));
      }
    }
    if(i%2===0 || t>.48){
      const y=h+.24;
      for(let j=0;j<2;j++){
        const q=new THREE.Quaternion().setFromEuler(new THREE.Euler(.08,i*1.04+j*1.57,.14*r()-.07,'YXZ'));
        leaders.push(card(.45+.88*width,1.27+r()*.47,new V(lean*(y/height)**2,y,0),q,new V(0,1,0),dim+.06));
      }
    }
  }
  const kind=larch?3.46:3.36;
  const branches=canopy(treeGeometry(parts),kind,[LEAF.SPRUCE_A,LEAF.SPRUCE_B]);
  return treeGeometry([branches,canopy(mergeGeometries(leaders),kind,[LEAF.SPRUCE_TOP])]);
}

function cypressGeometry(seed) {
  const r=rng(seed),parts=[trunk(.22,.1,2.2)];
  const height=7.83+.81*r(),sway=r()-.5;
  // Narrow evergreen shell. The foliage surges upward in overlapping
  // fans around a shaded core, leaving daylight only at the tips.
  for(let i=0;i<14;i++){
    const f=i/13, radius=.91*Math.pow(Math.sin((.21+.79*f)*Math.PI),.69)+.08;
    const y=1.43+height*f;
    for(let j=0;j<7;j++){
      const a=j*2.39996+1.89*i+r()*.46,d=(.51+r()*.35)*radius;
      const q=new THREE.Quaternion().setFromEuler(new THREE.Euler(-.31,a,r()*.42-.21,'YXZ'));
      const x=Math.sin(a),z=Math.cos(a);
      const center=new THREE.Vector3(x*d+sway*f*f,y+(r()-.5)*.47,z*d);
      const n=new THREE.Vector3(x,.31+.53*f,z).normalize();
      parts.push(card(.56+radius*.97,1.54+.81*r(),center,q,n,.23+.43*f+.21*r()));
    }
  }
  parts.push(...cluster(r,26,.19,3.46,.19,[0,4.84,0],1.64));
  return canopy(treeGeometry(parts),3.2,[LEAF.SPRUCE_TOP,LEAF.DENSE,LEAF.SPRUCE_TOP]);
}

/** A palm: a ball of arching fronds, upright in the middle, hanging and dry round the trunk. `old` gives a fuller, heavier crown. */
function palmGeometry(seed, height, lean, old) {
  const r = rng(seed), parts = [trunk(0.26, 0.19, height, lean)], n = old ? 46 : 34;
  for (let i = 0; i < n; i++) {
    const f0 = i / n, a = i * 2.39996 + (r() - 0.5) * 0.5, lift = 1.25 - f0 * (old ? 2.1 : 1.75) + (r() - 0.5) * 0.25, len = (2.5 + r() * 0.8) * (old ? 1.12 : 1) * (0.75 + 0.5 * Math.sin(Math.PI * (0.2 + f0 * 0.7)));
    const bend = 0.55 + r() * 0.5, twist = (r() - 0.5) * 0.9, wide = 0.92 + r() * 0.3;
    const g = new THREE.PlaneGeometry(1, 1, 5, 2), p = g.attributes.position, nn = g.attributes.normal, t = g.attributes.uv;
    for (let k = 0; k < p.count; k++) {
      const f = p.getX(k) + 0.5, w = p.getY(k) * wide;
      // along the rib: out and up, then over under its own weight
      const ang = lift - bend * 1.5 * f * f, out = f * len * Math.cos(lift - bend * 0.5 * f), y = f * len * Math.sin(ang * 0.75 + lift * 0.25);
      // leaflets hang either side of the rib like a roof
      const sag = Math.abs(w) * 0.62, across = w * Math.cos(twist * f), up = w * Math.sin(twist * f);
      p.setXYZ(k, lean + Math.cos(a) * out - Math.sin(a) * across, height + 0.05 + y - sag + up, Math.sin(a) * out + Math.cos(a) * across);
      const s = Math.sign(w) * 0.55, o = Math.sin(Math.max(-1.2, -ang)) * 0.5 + 0.25;
      const v = new THREE.Vector3(Math.cos(a) * o - Math.sin(a) * s, 0.75, Math.sin(a) * o + Math.cos(a) * s).normalize();
      nn.setXYZ(k, v.x, v.y, v.z);
      t.setXY(k, f, w / wide + 0.5);
    }
    parts.push(setPart(g, 1, clamp(0.3 + 0.55 * (1 - f0) + r() * 0.25)));
  }
  return treeGeometry(parts);
}

const bendBrush=wgslFn(`
fn pressLeaves(p:vec3f, height:f32, car:mat4x4f) -> vec3f {
  let local=(car*vec4f(p,1.)).xyz;
  if(abs(local.x)>2.85 || abs(local.z)>1.58 || abs(local.y)>1.6){return p;}
  let push=(1.-smoothstep(1.87,2.85,abs(local.x)))*
     (1.-smoothstep(.82,1.58,abs(local.z)))*(1.-smoothstep(1.,1.6,abs(local.y)));
  let side=vec3f(car[0].z,car[1].z,car[2].z);
  let flex=clamp(height*2.7,0.,1.)*push;
  return p+side*(.39*clamp(local.z*4.,-1.,1.)*flex)-vec3f(0.,max(0.,local.y+.04)*flex,0.);
}`);
// Only the broadleaf crowns in the Bosco change. The tint varies
// over a stand and within a crown, leaving the shaded bark untouched.
const oakColour = wgslFn(`
fn oakColour(col:vec4f, p:vec3f, part:vec2f, autumn:f32) -> vec4f {
  if (part.x<.5 || autumn<.001 || p.x<1280. || p.x>1605. || p.z< -298. || p.z> -43.) { return col; }
  let phase=sin(.37*p.x+.55*p.z)+.5*cos(1.35*p.y+1.15*p.x);
  let gold=smoothstep(-1.2,1.2,phase+.4*part.y);
  let chroma=mix(vec3f(1.62,.38,.14),vec3f(2.55,1.49,.23),gold);
  let light=dot(col.rgb,vec3f(.25,.65,.10));
  let tint=mix(col.rgb,light*chroma,autumn*(.61+.38*part.y));
  return vec4f(tint,col.a);
}`);
// The static depth map must use the same UVs and silhouettes as the
// colour pass. Bark and fruit are solid, even over an empty atlas texel.
const cutoutDepth=wgslFn(/* wgsl */`
fn cutoutDepth(uvv:vec2f, part:vec2f, leaves:texture_2d<f32>, s:sampler, wp:vec3f, cam:vec3f)->vec4f {
  let opacity=textureSample(leaves,s,uvv).a;
  if(part.x>.5 && part.x<4.9 && atLens(uvv,distance(wp,cam))){discard;}
  if(part.x>.5 && part.x<4.9 && opacity<.41){discard;}
  return vec4f(0.);
}
`,[lensLib]);
const seaBreeze = wgslFn(/* wgsl */`
fn seaBreeze(p: vec3f, phase: f32, ripple: f32) -> vec3f {
  let t = solar.wind.z; let w = solar.wind.xy;
  let air = airAt(p.xz).x; let squall = frontAt(p.xz, 34.0);
  let flutter = ripple * sin(phase + t * 3.4) * 0.18;
  let along = sin(t * 1.3 + phase) * 0.5 + 0.3 + flutter + 0.35 * max(0.0, air - 1.0) + 0.9 * squall;
  let across = cos(t * 0.9 + phase * 1.7) * 0.4;
  let force = air + 0.8 * squall;
  return vec3f(w.x * along - w.y * across, flutter * 0.28, w.y * along + w.x * across) * force;
}`, [skyLib]);
function material(tex, deps, sway, soft=false, seasonal=false, reach=0) {
  const m = new THREE.NodeMaterial();
  m.side = THREE.DoubleSide;
  const t = texture(tex), phase = positionLocal.x.mul(0.21).add(positionLocal.z.mul(0.17));
  if(!soft)m.leafDepth=cutoutDepth({uvv:uv(),part:attribute('part','vec2'),leaves:t,s:sampler(t),wp:positionWorld,cam:U.camPos});
  const ripple=attribute('part','vec2').y;
  const gust = seaBreeze({p:positionLocal,phase,ripple});
  // the higher up a plant, the further it moves
  m.positionNode = positionLocal.add(gust.mul(attribute('position', 'vec3').y.mul(sway)));
  if(soft)m.positionNode=bendBrush({p:m.positionNode,height:attribute('position','vec3').y,car:U.carInv});
  m.fragmentNode = leafShade({ wp: positionWorld, nrm: normalWorldGeometry, uvv: uv(), part: attribute('part', 'vec2'), cam: U.camPos, fadeEnd:float(reach), leaves: t, s: sampler(t), pine:texture(deps.pine), ps:sampler(texture(deps.pine)), ...lightInputs(deps) });
  if(seasonal) m.fragmentNode=oakColour({col:m.fragmentNode,p:positionWorld,part:attribute('part','vec2'),autumn:U.boscoAutumn});
  return m;
}

/** One kind of plant, split into blocks of hillside so that what is out of the picture is never drawn. */
function planted(geo, mat, places, cell = 170, reach = Infinity) {
  const blocks = new Map();
  for (const p of places) {
    const key = `${Math.floor(p[0] / cell)},${Math.floor(p[2] / cell)}`;
    if (!blocks.has(key)) blocks.set(key, []);
    blocks.get(key).push(p);
  }
  const result=[];
  for(const [key,b] of blocks){
    const add=(geometry,points)=>result.push(Object.assign(instanced(geometry,mat,points),{reach}));
    if(!Array.isArray(geo)){add(geo,b);continue;}
    const [x,z]=key.split(',').map(Number);
    const seed=rng(11071*x+33013*z+149);
    const i=Math.floor(seed()*geo.length);
    if(b.length<24||!geo[i].userData.trunk){add(geo[i],b);continue;}
    // Dense stands used to share one identical crown in every 170 m cell.
    const j=(i+1+Math.floor(seed()*(geo.length-1)))%geo.length;
    const pairs=[[],[]];
    for(let k=0;k<b.length;k++)pairs[k<2?k:seed()<.48?0:1].push(b[k]);
    add(geo[i],pairs[0]);add(geo[j],pairs[1]);
  }
  return result;
}

function instanced(geo, mat, places) {
  const mesh = new THREE.InstancedMesh(geo, mat, places.length), d = new THREE.Object3D();
  places.forEach(([x, y, z, s, a, sy = 1], i) => {
    d.position.set(x, y, z);
    d.rotation.set(0, a, 0);
    const aspect=1.+.12*Math.sin(x*1.673+z*.393)+.066*Math.cos(z*1.87-x*.51);
    d.scale.set(s, s * sy, s*aspect);
    d.updateMatrix();
    mesh.setMatrixAt(i, d.matrix);
  });
  mesh.computeBoundingSphere();
  return mesh;
}

/** `blocked(x, z)` keeps plants out of houses, streets and the quay. */
export function buildVegetation(deps, blocked) {
  const r = rng(404), k = config.plants;
  // Keep the coast's seed sequence independent of cuts for the northern
  // road. Reject candidates on the original slopes, then replant on the
  // actual terrain. In particular, do not move palms on the waterfront.
  const steep = (x, z) => { const y = originalLand(x, z); return Math.max(Math.abs(originalLand(x + 2, z) - y), Math.abs(originalLand(x, z + 2) - y)) / 2; };
  const sow = (count, { box, road, accept = () => true, scale, sink = 0.15, limit = 0.9, cling = 0 }) => {
    const out = [];
    for (let tries = 0; out.length < count && tries < count * 16; tries++) {
      let x, z;
      if (road) {
        // beside the road: so many metres out from its edge, either side, thickest close by
        const at = roadAt(r() * (AT.gate - 20), {}), u = (r() < 0.6 ? 1 : -1) * (at.hw + road[0] + r() ** 1.4 * (road[1] - road[0]));
        x = at.x - at.hz * u; z = at.z + at.hx * u;
      } else { x = box[0] + r() * (box[1] - box[0]); z = box[2] + r() * (box[3] - box[2]); }
      const d = inland(x, z);
      if ((d < 6 && !(x > 390 && offRoad(x, z) < 60)) || isBeach(x, z) || blocked(x, z) || offRoad(x, z) < scale[1] * 1.2 + 0.6 || !accept(x, z, d)) continue;
      // the drawn ground is coarser than the true one: stand on the lowest of it
      const e = 2.2 + Math.max(0, d - 150) * 0.012;
      const y = Math.min(originalLand(x, z), originalLand(x + e, z), originalLand(x - e, z), originalLand(x, z + e), originalLand(x, z - e));
      const fall = steep(x, z);
      if (y < 3 && !cling || fall > limit || fall < cling) continue;
      const s = scale[0] + r() * r() * (scale[1] - scale[0]);
      // on a cliff a shrub hangs from where it is rooted, anywhere up the face
      out.push([x, cling ? groundHeight(x, z) - r() * 1.5 : y - sink * s, z, s, r() * 6.283, 0.8 + r() * 0.4]);
    }
    for(const p of out){
      const [x,,z] = p;
      if(z< -190) p[1]=groundHeight(x,z)-sink*p[3];
      else if(z< -42) p[1]+=groundHeight(x,z)-originalLand(x,z);
    }
    return out;
  };
  const wood = (x, z) => fbm2(x * 0.011 + 3, z * 0.011 + 9, 4);
  const hills = [-420, 470, -470, 190];
  const oaks = [0, 1].map(() => sow(Math.round(3000 * k), { box: hills, accept: (x, z, d) => d > 24 && wood(x, z) * 0.6 + fbm2(x * 0.05 + 1, z * 0.05 + 6, 2) * 0.4 + r() * 0.06 > 0.5, scale: [0.5, 2.0] }));
  const pines = sow(Math.round(560 * k), { box: hills, accept: (x, z) => fbm2(x * 0.017 + 9, z * 0.017, 3) > 0.53, scale: [0.6, 1.25] });
  const bushes = sow(Math.round(15000 * k), { box: hills, accept: (x, z) => wildness(x, z) > 0.4 && fbm2(x * 0.03, z * 0.03, 3) > 0.4, scale: [0.7, 2.9], sink: 0.22, limit: 2.4 });
  const slope = [-560, 620, -760, -60];
  const thickets = [0, 1, 2].map((i) => sow(Math.round([5200, 3400, 2600][i] * k), { box: slope, accept: (x, z, d) => d > 70 && wildness(x, z) > 0.6 && fbm2(x * 0.016 + i * 17, z * 0.016 + i * 5, 4) > 0.49, scale: [0.6, 1.7], sink: 0.3, limit: 1.6 }));
  const cypresses = sow(Math.round(170 * k), { box: [-300, 380, -330, 100], accept: (x, z) => fbm2(x * 0.03 + 40, z * 0.03, 2) > 0.56, scale: [0.65, 1.25] });
  // palms along the front stand in twos and threes of different ages, with pines and oleander between them
  const palms = [[], []];
  const ashore = (x, d) => { const s = (shoreZ(x + 3) - shoreZ(x - 3)) / 6; return shoreZ(x) - d * Math.sqrt(1 + s * s); };
  for (let x = 108; x < 334;) {
    const some = 1 + ((r() * 3) | 0);
    for (let i = 0; i < some; i++, x += 3.2 + r() * 3.6) palms[(r() * 2) | 0].push([x, QUAY + 1.5, ashore(x, 41 + r() * 3.4), 0.72 + r() * r() * 0.75, r() * 6.283, 0.8 + r() * 0.45]);
    x += 4 + r() * 10;
  }
  for (let x = -120; x < 92; x += 15 + r() * 9) if (offRoad(x, 22) > 1.5) palms[(r() * 2) | 0].push([x, QUAY, 21.6 + r() * 0.8, 0.85 + r() * 0.35, r() * 6.283]);
  // the slope and the point under the cloud bank: scrub and low oaks holding on between the rocks
  const point = [-345, -70, -210, 158];
  [0, 1].forEach((i) => thickets[i].push(...sow(Math.round([1500, 900][i] * k), { box: point, accept: (x, z, d) => d > 13 && wildness(x, z) > 0.5 && fbm2(x * 0.03 + i * 17, z * 0.03 + i * 5, 3) > 0.4, scale: [0.35, 1.25], sink: 0.3, limit: 1.7 })));
  oaks[1].push(...sow(Math.round(650 * k), { box: point, accept: (x, z, d) => d > 18 && wildness(x, z) > 0.5 && fbm2(x * 0.024 + 2, z * 0.024, 3) > 0.46, scale: [0.4, 1.35], sink: 0.4, limit: 1.4 }));
  [0, 1].forEach((i) => thickets[i].push(...sow(Math.round([1900, 1300][i] * k), { box: point, accept: (x, z) => originalLand(x, z) > 7 && wildness(x, z) > 0.5 && fbm2(x * 0.05 + i * 11, z * 0.05 + i * 3, 3) > 0.43, scale: [0.22, 0.95], limit: 14, cling: 1.1 })));
  // gardens and waste ground behind the beach: hedges, oleander, shrubs of all sizes growing into each other
  const gardens = [0, 1, 2].map((i) => sow(Math.round([900, 800, 420][i] * k), { box: [100, 372, -190, 165], accept: (x, z, d) => d > 45 && d < 170 && fbm2(x * 0.045 + i * 9, z * 0.045 + 4, 3) > 0.42, scale: [0.35, 1.15], sink: 0.2, limit: 1.4 }));
  gardens.forEach((g, i) => thickets[i].push(...g));
  oaks[0].push(...sow(Math.round(420 * k), { box: [100, 372, -190, 165], accept: (x, z, d) => d > 47 && d < 190, scale: [0.45, 1.7] }));
  bushes.push(...sow(Math.round(1500 * k), { box: [100, 372, -150, 165], accept: (x, z, d) => d > 44 && d < 130, scale: [0.6, 1.9], sink: 0.2, limit: 1.4 }));

  // the coast the road comes along: wind-bent pines over the drop, scrub on every ledge, thick along the verge
  const coast = [366, 1740, -60, 570], verge = (x, z, a, b) => { const o = offRoad(x, z); return o > a && o < b; };
  bushes.push(...sow(Math.round(13000 * k), { box: coast, accept: (x, z) => verge(x, z, 1.2, 60) && fbm2(x * 0.04, z * 0.04, 3) > 0.42, scale: [0.35, 1.7], sink: 0.2, limit: 2.6 }));
  bushes.push(...sow(Math.round(9000 * k), { road: [0.9, 16], accept: (x, z) => fbm2(x * 0.09, z * 0.09 + 7, 2) > 0.4, scale: [0.2, 0.95], sink: 0.1, limit: 4 }));
  // hanging on the rock itself, wherever a ledge holds a handful of soil
  bushes.push(...sow(Math.round(5200 * k), { road: [1.5, 15], scale: [0.22, 0.85], limit: 14, cling: 0.9 }));
  const tufts = sow(Math.round(24000 * k), { road: [0.3, 14], accept: (x, z) => fbm2(x * 0.11 + 4, z * 0.11, 2) > 0.36, scale: [0.12, 0.42], sink: 0.05, limit: 2.2 });
  pines.push(...sow(Math.round(330 * k), { box: coast, accept: (x, z) => verge(x, z, 3.2, 85) && fbm2(x * 0.02 + 9, z * 0.02, 3) > 0.45, scale: [0.55, 1.2], limit: 1.7 }));
  oaks[0].push(...sow(Math.round(900 * k), { box: coast, accept: (x, z) => verge(x, z, 4, 120) && fbm2(x * 0.03 + 2, z * 0.03, 3) > 0.47, scale: [0.45, 1.5], limit: 1.4 }));
  cypresses.push(...sow(Math.round(60 * k), { box: coast, accept: (x, z) => verge(x, z, 3, 26), scale: [0.6, 1.1], limit: 1.2 }));
  [0, 1].forEach((i) => thickets[i].push(...sow(Math.round([4800, 3000][i] * k), { box: coast, accept: (x, z) => verge(x, z, 3, 170) && fbm2(x * 0.026 + i * 17, z * 0.026 + i * 5, 3) > 0.44, scale: [0.35, 1.3], sink: 0.3, limit: 1.9 })));
  const overPortal = ([x, , z]) => Math.min(Math.hypot(x - TUNNEL.x, z - TUNNEL.z), Math.hypot(x - TUNNEL.x - TUNNEL.dx * TUNNEL.length, z - TUNNEL.z - TUNNEL.dz * TUNNEL.length)) > 12;
  // nothing tall between the opening shot and the sun
  pines.splice(0, pines.length, ...pines.filter(([x, , z]) => !(x > 1120 && x < 1310 && z > 462)));
  for (const list of [bushes, pines, oaks[0], cypresses, ...thickets]) list.splice(0, list.length, ...list.filter(overPortal));
  for (const list of [bushes, pines, ...oaks, cypresses, ...thickets])
    list.splice(0,list.length,...list.filter(clearField));
  tufts.splice(0,tufts.length,...tufts.filter(([x,,z])=>textureMask(x,z)<.1));
  // Mark the edge of the playable field with a cypress windbreak.
  for (let s=86;s<549;s+=8.5) {
    if(s>193 && s<447)continue;
    const p=roadAt(s),u=p.hw+fieldWidth(s)+2.1;
    const x=p.x-p.hz*u,z=p.z+p.hx*u;
    if(Math.sin(s*.051) > -.62)
      cypresses.push([x,groundHeight(x,z)-.45,z,.78+Math.sin(s*.32)*.16,s,.95]);
  }

  // Forest stands, cypress alleys and low verge cover. Keep the seaward
  // face of the terrace clear so the coast is visible below the pass.
  const treesRand=rng(1728);
  for(let i=0;i<Math.round(7800*k);i++) {
    const s=92+treesRand()*(passLength-182),side=treesRand()>.5?1:-1;
    if(village(s)>.05 || (lookout(s)>.02 && side<0))continue;
    const low=treesRand()<.62;
    const p=passAt(s,side*(room(s)+(low?.3:1.9)+treesRand()**2*(low?14:32)));
    const y=groundHeight(p.x,p.z);
    if(y<68) continue;
    const list=low ? bushes : p.y>145?pines:oaks[1];
    list.push([p.x,y-(low?.23:.65),p.z,(low?.36:.6)+treesRand()*.75,treesRand()*6.28,1]);
  }
  for(let s=24;s<passLength-33;s+=9)if((s<203||s>passLength-245||village(s)>.1)&&village(s)<.82)
    for(const sign of [-1,1]){
      const p=passAt(s,sign*6.9);
      cypresses.push([p.x,groundHeight(p.x,p.z)-.48,p.z,.83+treesRand()*.26,s,1]);
    }
  for(const list of [bushes,pines,...oaks,cypresses,...thickets,tufts]){
    const small=list===bushes||list===tufts;
    const filtered=list.filter(([x,,z])=>{
      if(z < -325)return false;
      const v=nearValley(x,z);
      if(v && v.d<v.hw+(small?1.2:3.7))return false;
      if((townOffset(x,z)?.dist??99)<2.2)return false;
      const p=nearPass(x,z);
      if(p && p.d<12 && portals.some(s=>Math.abs(Math.abs(p.s-s)-35)<15))return false;
      if(p && p.u>0 && p.u<11.5 && gates.some(s=>p.s>s-46 && p.s<s-15))return false;
      return !p||p.d>room(p.s)+(small?.1:1.4)+village(p.s)*15;
    });
    list.length=0;
    for(const plant of filtered)list.push(plant);
  }
  // The lower switchback overlaps the farm track west of the pass.
  // Use the same footprint for the late plantings as for the first pass.
  for(const list of [bushes,pines,...oaks,cypresses,...thickets]){
    const survivors=list.filter(clearField);
    list.length=0;
    for(const p of survivors) list.push(p);
  }
  for(const list of [bushes,pines,...oaks,cypresses,...thickets,tufts]){
    const keep=list.filter(([x,,z])=>forestMask(x,z)<.05);
    list.length=0;
    for(const p of keep)list.push(p);
  }
  plantWood(groundHeight,pines,oaks[1],bushes,tufts);
  for(const [t,u,scale] of olives){
    const p=site(t,u);
    oaks[0].push([p.x,p.y-.16,p.z,scale,t*.37,.94]);
  }
  for(const [s,u,scale] of avenue){
    const r=roadAt(s),x=r.x-r.hz*u,z=r.z+r.hx*u;
    cypresses.push([x,groundHeight(x,z)-.18,z,scale,s,.97]);
  }
  const vergeRand=rng(11509);
  for(const {s,u,size,angle,aspect} of broomPatches()){
    const r=roadAt(s),x=r.x-r.hz*u,z=r.z+r.hx*u;
    bushes.push([x,groundHeight(x,z)-size*.14,z,size,angle,aspect]);
  }
  for(let j=0;j<Math.round(1700*k);j++){
    const s=205+vergeRand()*212,u=19+vergeRand()*(fieldWidth(s)-17);
    if(trailMask(s,u)>.12 || Math.sin(s*.29+u*.11)+vergeRand()<.24)continue;
    const r=roadAt(s),x=r.x-r.hz*u,z=r.z+r.hx*u;
    for(let w=0;w<4;w++){
      const a=x+(vergeRand()-.5)*1.7,b=z+(vergeRand()-.5)*1.7;
      const size=.1+vergeRand()**2*.28;
      if(textureMask(a,b)<.12)
        tufts.push([a,groundHeight(a,b)-size*.25-.023,b,size,vergeRand()*6.28,.63+vergeRand()*.63]);
    }
  }
  // Root the pass on the final triangles, including the lower side of
  // each road cut. Evaluating the slope analytically can leave the tree
  // above a chord connecting two coarse terrain samples.
  settlePassTrees([...oaks,pines,cypresses,bushes,...thickets],deps.landMesh);
  const poplars=[],willows=[];
  plantValley(k,oaks,pines,cypresses,tufts,bushes,thickets,poplars,willows);
  const firs=[];
  clotheSlopes(firs,thickets,bushes,oaks);
  const highFirs=[];
  const tarn=rng(314179);
  // Dark fir tongues in the gullies, white-barked trees on the margins.
  // Keep the western view, the grassy landing and the hut facade open.
  for(let i=0;i<7300;i++){
    const x=lake.x+(tarn()-.5)*824,z=lake.z+(tarn()-.5)*515;
    if(excluded(x,z,3)||exposedRock(x,z,.74))continue;
    const d=shore(x,z),y=elevation(x,z);
    const cover=fbm2(x*.017-z*.007,z*.019+x*.003,4);
    if(d<3||y<225||cover<.436||Math.hypot(elevation(x+2,z)-y,elevation(x,z+2)-y)>1.43)continue;
    const margin=d<23 && y<260;
    const open=z> -1127 && x<1610 || nearHut(x,z,22);
    const tall=(!open||cover>.663) && tarn()<.55;
    const size=tall?.51+tarn()*.76:.32+tarn()*.92;
    const group=tall?(margin?poplars:firs):tarn()>.5?bushes:thickets[1];
    group.push([x,y-size*.29,z,size,tarn()*6.283,.74+tarn()*.47]);
  }
  // Keep the ruined arcade, oratory and their sightlines open.
  for(const group of [...oaks,pines,cypresses,poplars,willows,firs,bushes,...thickets]){
    let n=0;
    for(const plant of group){
      const [x,,z]=plant;
      if(nearHut(x,z,2)||Math.hypot(x-1760,z+1365)<6)continue;
      // The dirt tracks to the mountains stay open: a trunk stops a car, a bush only brushes it.
      if(trackDistance(x,z)<(group===bushes||thickets.includes(group)?3:5.2))continue;
      if(x>1353 && x<1469 && Math.abs(z+1089+(x-1358)*.067)<6+.32*(x-1353))continue;
      if(x>1200 && x<2000 && z< -900 && z> -1240){
        if(channel(x,z)===8 || (z> -1187 && z< -1150 && Math.abs(x-1649)<17))continue;
        if(z> -1110 && z< -985 && x<1580 && x>1390 && group===firs)continue;
      }
      if(Math.abs(x+450)<6 && Math.abs(z+1130)<113)continue;
      if(Math.abs(x+960)<13 && Math.abs(z+1156)<17)continue;
      if(exposedRock(x,z,.75))continue;
      group[n++]=plant;
    }
    group.length=n;
  }
  for(let i=highFirs.length;i--;)if(trackDistance(highFirs[i][0],highFirs[i][2])<5.2)highFirs.splice(i,1);
  const atlas = woodlandAtlas();
  const fronds = material(frondTexture(), deps, 0.02);
  const rows=[],seedFruit=rng(49172);
  for(const p of parcels)if(p.kind===4){
    for(let u=-p.a+5;u<p.a-3;u+=7.2)for(let v=-p.b+4;v<p.b-3;v+=6.4){
      const [x,y,z]=farmPoint(p,u,v);
      if(channel(x,z)===4 && channel(x+2,z)===4 && channel(x-2,z)===4)
        rows.push([x,y-.12,z,.87+seedFruit()*.25,seedFruit()*6.28,.93+seedFruit()*.13]);
    }
  }
  const trees = [
    ...planted([3,56,831,148].map(seed=>canopy(oakGeometry(seed),2,[LEAF.OAK_A,LEAF.BEECH])), material(atlas, deps, 0.018), oaks[0]),
    ...planted([19,48,122,511].map(seed=>canopy(oakGeometry(seed),2,[LEAF.OAK_B,LEAF.OAK_A])), material(atlas, deps, 0.018, false, true), oaks[1]),
    ...planted([23,196,84,303,1728,9407,72,552].map(seed=>canopy(pineGeometry(seed),3,stonePine)),material(atlas,deps,.012),pines),
    ...planted([31,591,78].map(cypressGeometry),material(atlas,deps,.014),cypresses),
    ...planted(palmGeometry(41, 7.2, 0.5, false), fronds, palms[0]),
    ...planted(palmGeometry(43, 5.4, -0.25, true), fronds, palms[1]),
    ...planted(orchardGeometry(),material(atlas,deps,.016,false,false,1050),rows,118,1050),
    ...planted([33,195,816].map(seed=>riverside(seed,false)),material(atlas,deps,.023),poplars),
    ...planted([54,237].map(seed=>riverside(seed,true)),material(atlas,deps,.018),willows),
    ...planted([108,49,365,771,92,613,148,1123].map(mountainFir),material(atlas,deps,.011),firs,238),
    ...planted([146,217,509,925].map(mountainFir),material(atlas,deps,.012,false,false,1520),highFirs,320,1520),
  ];
  canopyShade(trees);
  reflectBasin(elevation,trees,deps.landMesh);
  const shrubMat=material(atlas,deps,.023,true,false,970);
  const scrub = [
    ...planted([7,132,1010,63,67,314].map(bushGeometry),material(atlas, deps, 0.03,true,false,590), bushes, 120, 590),
    ...planted(tuftGeometry(), material(bladeTexture(), deps, 0.12,true,false,285), tufts, 90, 285),
    ...thickets.flatMap((points,i)=>planted([61,181,947].map(seed=>thicketGeometry(seed,i)),shrubMat,points,250,970)),
    ...pocketPlants((art,sway,reach)=>material(art,deps,sway,true,false,reach)),
  ];
  console.log(`[plants] ${oaks.flat().length} oaks, ${pines.length} pines, ${cypresses.length} cypresses, ${palms.flat().length} palms, ${bushes.length} shrubs, ${tufts.length} tufts, ${thickets.flat().length} thickets`);
  return { casters: trees, all: [...trees, ...scrub] };
}

function settlePassTrees(groups,mesh){
  const buckets=new Map();
  const tall=new Set(groups.slice(0,4).flat());
  const cliffTrees=new Set();
  for(const list of groups)for(const p of list){
    const [x,,z]=p;
    if(x<360 || x>1760 || z< -323 || z>550 || forestMask(x,z)>.05 ||
       (townOffset(x,z)?.dist??99)<6)continue;
    const key=Math.floor(x/8)*1024+Math.floor(z/8);
    if(!buckets.has(key))buckets.set(key,[]);
    buckets.get(key).push(p);
  }
  const a=mesh.attributes.position.array,idx=mesh.index.array;
  for(let i=0;i<idx.length;i+=3){
    const u=3*idx[i],v=3*idx[i+1],w=3*idx[i+2];
    const x=a[u],z=a[u+2];
    if(x<340 || x>1780 || z< -335 || z>565)continue;
    const dx=a[v]-x,dz=a[v+2]-z,ex=a[w]-x,ez=a[w+2]-z;
    const det=dx*ez-ex*dz;
    if(Math.abs(det)<1e-6)continue;
    for(let j=Math.floor((x+Math.min(0,dx,ex))/8);j<=Math.floor((x+Math.max(0,dx,ex))/8);j++)
    for(let k=Math.floor((z+Math.min(0,dz,ez))/8);k<=Math.floor((z+Math.max(0,dz,ez))/8);k++){
      const plants=buckets.get(j*1024+k);
      if(!plants)continue;
      for(const p of plants){
        const s=((p[0]-x)*ez-(p[2]-z)*ex)/det,t=(dx*(p[2]-z)-dz*(p[0]-x))/det;
        if(s<0||t<0||s+t>1)continue;
        const surface=a[u+1]*(1-s-t)+s*a[v+1]+t*a[w+1];
        const dy=a[v+1]-a[u+1],ey=a[w+1]-a[u+1];
        const grade=Math.hypot(dy*ez-ey*dz,dx*ey-ex*dy)/Math.abs(det);
        if(tall.has(p) && grade>1.37 && offRoad(p[0],p[2])>14)cliffTrees.add(p);
        const bury=tall.has(p)?.24+.34*Math.min(grade,2):.21;
        p[1]=Math.min(p[1],surface-bury*p[3]);
      }
    }
  }
  for(const list of groups){
    let i=0;
    for(const p of list)if(!cliffTrees.has(p))list[i++]=p;
    list.length=i;
  }
  console.log('[cliffs]',cliffTrees.size,'unsupported trunks removed');
}

// Wind and exposure break the treeline into sheltered tongues. Use the
// survey triangles on both sides of each root, including the scree fans.
// Beyond the surveyed farms the mesh uses alternating diagonals. Place
// wind-pruned trees directly on those faces. Share existing batches, with
// empty ridgelines and islands of trees in sheltered ravines.
function outerForest(geometry,firs,thickets){
  const {row,rows,x1,x2,z1,z2}=geometry.userData.outer;
  const p=geometry.attributes.position.array, r=rng(315735);
  let total=0,under=0;
  for(let j=0;j<rows-1;j++)for(let i=0;i<row-1;i++){
    if(i>=x1 && i<x2 && j>=z1 && j<z2)continue;
    const a=3*(j*row+i),x=p[a],z=p[a+2],y=p[a+1];
    if(z> -647||z< -3500||x< -2140||x>3930||y<226||y>514)continue;
    const damp=fbm2(x*.005-z*.003,z*.006+24,4);
    if(damp<.473||r()>.102)continue;
    const dx=p[a+3]-x,dz=p[a+3*row+2]-z;
    for(let k=0;k<4;k++){
      const u=r(),v=r(),px=x+dx*u,pz=z+dz*v;
      const tri=(i+j)&1;
      const b=p[a+4],c=p[a+3*row+1],d=p[a+3*row+4];
      const gx=tri ? u+v<=1?b-y:d-c : u>v?b-y:d-c;
      const gz=tri ? u+v<=1?c-y:d-b : u>v?d-b:c-y;
      const h=tri&&u+v>1 ? d+gx*(u-1)+gz*(v-1) : y+gx*u+gz*v;
      const grade=Math.hypot(gx/dx,gz/dz);
      if(grade>.84 || h>363+185*damp || fbm2(px*.031,pz*.016,3)<.75-damp*.57)continue;
      const tall=grade<.65 && h<345+170*damp && r()<.66;
      const group=tall?firs:thickets[0];
      const size=(.51+.73*r())*(tall?1.-.36*grade:1.55);
      group.push([px,h-size*(.17+.24*grade),pz,size,r()*6.283,.84+.39*r()]);
      if(tall)total++;else under++;
    }
  }
  console.log('[outer forest]',total,under);
}

function clotheSlopes(firs,thickets,bushes,oaks){
  const r=rng(507131);
  const cover=[
    [1670,-1136,762,446,404,'fir'],[2224,-2295,847,372,287,'fir'],
    [3071,-1374,362,681,137,'fir'],[-728,-2434,784,336,244,'fir'],
    [-1110,-2032,261,169,101,'oak'],[-488,-1305,300,127,144,'marl'],
    [-1310,-1751,215,701,142,'fir'],[2604,-2240,577,375,128,'fir'],
    [1146,-2422,403,261,97,'fir'],[144,-2439,313,251,78,'fir']
  ];
  for(const [cx,cz,rx,rz,count,region] of cover){
    for(let j=0;j<count;j++){
      const angle=r()*6.283,range=Math.sqrt(r());
      const anchorX=cx+rx*range*Math.sin(angle),anchorZ=cz+rz*range*Math.cos(angle);
      const dx=elevation(anchorX+8,anchorZ)-elevation(anchorX-8,anchorZ);
      const dz=elevation(anchorX,anchorZ+8)-elevation(anchorX,anchorZ-8);
      const direction=Math.atan2(dx,-dz)+.71*(r()-.5);
      const length=12+r()*58,clumps=6+Math.floor(22*r());
      for(let i=0;i<clumps;i++){
        const u=(r()-.5)*length,v=(r()-.5)*23;
        const x=anchorX+u*Math.cos(direction)-v*Math.sin(direction);
        const z=anchorZ+u*Math.sin(direction)+v*Math.cos(direction);
        if(x< -1510||x>3330||z< -2700||z> -625||excluded(x,z,4.2)||
           (nearValley(x,z)?.d??100)<28||exposedRock(x,z,.86))continue;
        const y=elevation(x,z);
        if(y<169)continue;
        const sx=elevation(x+1.4,z)-y,sz=elevation(x,z+1.4)-y;
        const slope=Math.hypot(sx,sz)/1.4;
        const damp=habitat(x,z),stand=fbm2(x*.012+.006*z,.021*z-.003*x,3);
        const alpine=region==='fir';
        const treeline=349+131*stand-28*sz;
        if(slope>1.09 || y>treeline+52 || stand+.24*damp<.37)continue;
        const forest=alpine && y>203+26*(1-stand) && y<treeline && slope<.78;
        const broad=region==='oak' && slope<.55 && stand>.53 && y<238;
        const tall=(forest||broad) && r()<.29+.37*stand;
        const list=tall?(forest?firs:oaks[j%2]):r()<.26?bushes:thickets[region==='marl'||sz<-.34&&stand<.56?2:stand>.55?0:1];
        const timber=clamp((treeline-y)/53);
        const s=tall?(.62+.85*r())*(1-.22*slope)*(.48+.52*timber):.49+1.24*r()**2;
        list.push([x,y-(tall?.26:.135)*s-.096*slope,z,s,r()*Math.PI*2,.73+.49*r()]);
      }
    }
  }
  console.log('[treeline]',firs.length,'firs');
}

// Place the roots on the same two triangles the tyres sample, including
// plants well away from the road. All tree trunks have physical instances.
function plantValley(k,oaks,pines,cypresses,tufts,bushes,thickets,poplars,willows){
  const r=rng(371948);
  const root=(x,z)=>{
    const {x:x0,z:z0,w,h,step}=valleyGrid;
    const u=(x-x0)/step,v=(z-z0)/step;
    if(u<0||v<0||u>=w-1||v>=h-1)return groundHeight(x,z);
    const i=Math.floor(u)+Math.floor(v)*w,a=u%1,b=v%1,y=valleyHeights;
    return a+b<1?y[i]*(1-a-b)+y[i+1]*a+y[i+w]*b:
      y[i+w+1]*(a+b-1)+y[i+1]*(1-b)+y[i+w]*(1-a);
  };
  // Maquis tracing field boundaries beyond the mobile grass ring. These share
  // the existing spatial batches and bend on contact, including below the deck.
  // Small groves on alluvium, clustered at bends with gaps for access.
  // Root each plant on dry ground and leave the navigable underpass clear.
  // The track leaves open pasture, skirts a ruined watchtower, then
  // runs in and out of shaded groves before reaching the gravel shore.
  const seed=rng(58136);
  for(let i=12;i<albaTrail.length-19;i+=3+Math.floor(8*seed())){
    const a=albaTrail[i],b=albaTrail[i+1];
    const bearing=Math.atan2(b.z-a.z,b.x-a.x),side=seed()<.5?1:-1;
    const water=a.s>510 && a.s<1080;
    const stand=fbm2(a.x*.012+46,a.z*.017-7,3);
    if(stand<.41 || (water && side===1 && seed()<.76))continue;
    const tower=a.s>215 && a.s<426;
    const family=tower?cypresses:water?oaks[0]:seed()>.55?pines:oaks[1];
    const group=tower?3:3+Math.floor(8*seed());
    for(let n=0;n<group;n++){
      const offset=side*(6+seed()**2*(tower?8:26)), shift=(seed()-.5)*23;
      const x=a.x+shift*Math.cos(bearing)-offset*Math.sin(bearing);
      const z=a.z+shift*Math.sin(bearing)+offset*Math.cos(bearing);
      if(excluded(x,z,3)||(nearValley(x,z)?.d??110)<26)continue;
      const scale=.63+seed()*.79;
      family.push([x,root(x,z)-scale*.42,z,scale,seed()*6.28,.71+seed()*.58]);
      for(let k=0;k<3;k++){
        const u=x+seed()*8-4,v=z+seed()*8-4,sz=.46+seed()**2*1.13;
        if(!excluded(u,v,1.3))bushes.push([u,root(u,v)-sz*.16,v,sz,seed()*6.28,.7+seed()*.52]);
      }
    }
  }
  const wet=rng(231165);
  for(let z=-2560;z< -1175;z+=2.75+wet()*6.7){
    for(let X=325;X<936;X+=5){
      const x=X+5*wet(),edge=floodplain(x,z)?.edge;
      if(!Number.isFinite(edge)||edge<3||edge>29||excluded(x,z,1.2))continue;
      const moisture=fbm2(.012*x,.016*z,3);
      if(moisture<.42 || wet()>.29+moisture*.29 || (nearValley(x,z)?.d??100)<25)continue;
      const high=wet()<.14 && edge>11, size=high?.54+wet()*.67:.47+wet()*.97;
      const patch=high?oaks[0]:wet()>.54?bushes:thickets[0];
      patch.push([x,root(x,z)-(high?.33:.15)*size,z,size,wet()*6.28,.65+wet()*.41]);
    }
  }
  // Mirror the enclosing terrain. A river bend holds willow stools and
  // poplars, the pale upper slope holds wind-shaped pines. Keep the gap
  // under the bridge, the three shores and the field entrances accessible.
  const woods=rng(241115);
  const seedling=(list,x,z,size,tall=1)=>{
    if(excluded(x,z,2.9)||(nearValley(x,z)?.d??102)<25)return;
    const y=root(x,z);
    if(Math.hypot(root(x+2,z)-y,root(x,z+2)-y)>.94)return;
    list.push([x,y-.32*size,z,size,woods()*6.283,tall]);
  };
  for(let z=-2540;z< -1190;z+=1.3+woods()*2.6){
    for(let start=337;start<936;start+=6){
      const x=start+6*woods(),v=floodplain(x,z);
      if(v.edge<5||v.edge>43||excluded(x,z,1.6))continue;
      const grove=fbm2(x*.0081+46,z*.018+13,3);
      if(grove<.38||woods()>.76-(v.edge-5)*.013)continue;
      const gap=nearValley(x,z);
      if(gap && gap.d<26)continue;
      if(woods()<.39 && v.edge>8){
        const willow=v.edge<16 && woods()<.68;
        seedling(willow?willows:poplars,x,z,.68+woods()*.63,.68+woods()*.54);
      }else {
        const size=.51+woods()**2*1.31;
        bushes.push([x,root(x,z)-.19*size,z,size,woods()*6.28,.73+woods()*.62]);
      }
    }
  }
  for(let i=0;i<1160;i++){
    const cx=-1450+woods()*4670,cz=-580-woods()*2070;
    const damp=habitat(cx,cz);
    if(damp<.62)continue;
    const family=damp>.84?poplars:woods()<.68?oaks[i%2]:pines;
    const count=6+Math.floor(woods()**2*21);
    const bearing=woods()*Math.PI;
    for(let j=0;j<count;j++){
      const u=(woods()-.5)*87,v=(woods()-.5)*31;
      const x=cx+u*Math.cos(bearing)-v*Math.sin(bearing),z=cz+v*Math.cos(bearing)+u*Math.sin(bearing);
      if(habitat(x,z)<.42)continue;
      seedling(family,x,z,.65+woods()*.87,.78+woods()*.59);
    }
  }
  // A few tilted avenues rather than continuous hedges on both verges.
  for(let i=16;i<archesTrail.length-23;i+=3+Math.floor(woods()*4)){
    const a=archesTrail[i],b=archesTrail[i+1];
    const angle=Math.atan2(b.z-a.z,b.x-a.x);
    const stand=fbm2(a.x*.011+11,a.z*.018+114,3);
    const nearChurch=Math.abs(a.x+960)<84;
    if(!nearChurch && stand<.49)continue;
    const side=nearChurch?1:woods()<.5?-1:1;
    const depth=nearChurch?1:2+Math.floor(woods()*5);
    for(let j=0;j<depth;j++){
      const offset=side*(nearChurch?6.9:5.5+woods()*28);
      const x=a.x-Math.sin(angle)*offset,z=a.z+Math.cos(angle)*offset;
      seedling(nearChurch?cypresses:stand>.68?pines:oaks[i%2],x,z,.66+woods()*.74,.81+woods()*.44);
    }
  }
  console.log('[groves]',poplars.length,'poplars',willows.length,'willows');
  // The sheltered western approach closes in before the castle. Keep
  // the valley side of the eastern descent open between limestone spurs.
  const falco=rng(571546);
  for(let i=14;i<roccaTrail.length-16;i+=2+Math.floor(falco()*4)){
    const a=roccaTrail[i],b=roccaTrail[i+1];
    const dx=(b.x-a.x)/(b.s-a.s),dz=(b.z-a.z)/(b.s-a.s);
    const wood=fbm2(a.x*.008-.1,a.z*.011+18,3);
    const avenue=a.s>892 && a.s<1030;
    const valley=a.s>1110;
    for(const side of [-1,1]){
      if(valley && side>0 && wood<.71)continue;
      const depth=avenue?1:wood>.52?7:2;
      for(let n=0;n<depth;n++){
        const dist=(avenue?6.9:5.6+falco()**1.41*32)*side;
        const t=avenue?0:(falco()-.5)*17;
        const x=a.x-dz*dist+t*dx,z=a.z+dx*dist+t*dz;
        if(excluded(x,z,2.65)||(nearValley(x,z)?.d??100)<25)continue;
        const y=root(x,z);
        const grade=Math.hypot(root(x+2,z)-y,root(x,z+2)-y)*.5;
        const high=avenue || (grade<.39 && falco()<wood*.73 && !valley);
        const species=avenue?cypresses:high?(wood>.59?pines:oaks[n%2]):wood>.46?bushes:thickets[2];
        const size=high?.78+falco()*.59:.39+falco()**2*1.06;
        species.push([x,y-(high?.36:.16)*size,z,size,falco()*6.28,.79+falco()*.5]);
      }
    }
  }
  // Scrub follows the broken masonry, with a few cypresses left in the
  // lee of the keep. Keep the two views through the arch clear.
  for(const [u,v,s] of [[-31,-21,1.31],[-28,-24,.87],[-24,20,.94],[19,-23,1.06],[12,-22,.78]]){
    const x=-1130+u,z=-2070+v;
    if(!channel(x,z))cypresses.push([x,root(x,z)-.31*s,z,s,6.28*falco(),.76+.32*falco()]);
  }
  for(const [u,v] of [[-26,-17],[-24,-9],[-24,12],[-17,24],[-5,22],[22,19],[30,-9],[13,-16],[-12,-15]]){
    for(let i=0;i<9;i++){
      const x=-1130+u+8*(falco()-.5),z=-2070+v+6*(falco()-.5);
      if(Math.abs(z+2070)<7.1 || channel(x,z))continue;
      const size=.36+falco()**2*1.03;
      (i%3?thickets[i%2]:bushes).push([x,root(x,z)-.14*size,z,size,6.28*falco(),.74+.53*falco()]);
    }
  }
  const hedges=rng(364911);
  // Leave a clear prospect from the loggia over the vines. Narrow
  // windbreaks at the turns lead back to the saddle and the chapel.
  const estate=rng(94733);
  for(const [cx,cz,dx,dz,count] of [[-931,-1325,-1.4,-6,7],[-880,-1321,.58,-4.3,6],
    [-832,-1390,1.91,4.8,5],[-954,-1422,-1.8,6.2,7],[-829,-1217,-4.1,.5,5]]){
    for(let i=0;i<count;i++){
      const x=cx+i*dx+estate()-.5,z=cz+i*dz+estate()-.5;
      if(channel(x,z)||vigneTrail.some(a=>(a.x-x)**2+(a.z-z)**2<48))continue;
      cypresses.push([x,root(x,z)-.29,z,.76+.42*estate(),estate()*6.28,.91+.49*estate()]);
    }
  }
  for(let s=280;s<highway-300;s+=16+hedges()*39){
    const side=hedges()<.5?-1:1;
    const width=38+hedges()*128;
    const family=thickets[hedges()<.42?0:1];
    const extent=4+Math.floor(hedges()*16);
    for(let i=0;i<extent;i++){
      const d=width+Math.sin(.4*i)*4+hedges()*5;
      const a=valleyAt(s+3*i,side*d);
      if(a.z> -375 || excluded(a.x,a.z,3) || (nearValley(a.x,a.z)?.d??101)<27)continue;
      const y=root(a.x,a.z);
      if(Math.abs(y-root(a.x+2,a.z))>1.85)continue;
      const size=.46+hedges()*.93;
      family.push([a.x,y-.2*size,a.z,size,hedges()*6.28,.42+hedges()*.57]);
    }
  }
  for(let i=0;i<570;i++){
    const cx=-1400+r()*4470,cz=-520-r()*1950;
    const family=r()<.37?pines:oaks[i%2];
    const count=4+Math.floor(r()**2*23);
    for(let j=0;j<count;j++){
      const x=cx+(r()-.5)*75,z=cz+(r()-.5)*52;
      if((nearValley(x,z)?.d??101)<24 || excluded(x,z,5))continue;
      const size=.67+r()*.83;
      family.push([x,root(x,z)-size*.46,z,size,r()*6.28,.85+r()*.45]);
    }
  }
  for(let s=215;s<highway-230;s+=24){
    if(Math.abs(s-bridge)<bridgeHalf+3)continue;
    const p=valleyAt(s),dir=r()<.5?-1:1;
    if(r()<.11){
      const d=p.hw+18+62*r();
      for(let j=0;j<8;j++){
        const a=valleyAt(s+6*j,dir*d);
        if(excluded(a.x,a.z,3))continue;
        cypresses.push([a.x,root(a.x,a.z)-.38,a.z,.8+.38*r(),r()*6,.86+r()*.41]);
      }
    }
    for(const side of [-1,1]){
      const patch=.51+.28*Math.sin(s*.085+side*3)+.22*r();
      for(let j=0;j<Math.floor((184+134*patch)*k);j++){
        const shrub=j%46===0,d=shrub?3.4+r()*16:1.02+r()**1.74*8;
        const a=valleyAt(s+24*r(),side*(p.hw+d));
        const scale=shrub?.32+r()**2*1.02:.14+.31*r()**2+.115*patch;
        // The streamed meadow supplies the fine cover. Retain a sparse layer
        // of persistent crushable stems without changing the tree seed sequence.
        const yaw=r()*6.28,aspect=.33+.34*r();
        if((shrub || j%6===0) && !excluded(a.x,a.z,shrub?1:0))
          (shrub?bushes:tufts).push([a.x,root(a.x,a.z)-scale*.065-.015,a.z,scale*1.7,yaw,aspect]);
      }
    }
  }
}
