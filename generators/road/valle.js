// SP 21 joins the two ends of the Val d'Oro expressway on the outside
// of the two bends. Coordinates, lane widths and banking are in metres.
import {folds,crags} from '../world/divides.js';
import {carveAlba} from './alba.js';
import {passAt,nearPass} from './pass.js';
import {clamp,lerp,smoothstep,noise2,fbm2} from '../core/math.js';
export const valleyBase=16000;
export const portals=[1860,1420];
const approach=(i,rise)=>{
  const s=portals[i],a=passAt(s,-rise);
  return [a.x,a.y,a.z];
};
const route=[
  approach(0,0),approach(0,12),[1664,200,-86],[1740,202,-142],[1920,196,-241],
  [2230,181,-366],[2570,169,-570],[2765,174,-920],[2770,187,-1270],[2590,195,-1550],
  [2230,197,-1760],[1780,191,-1980],[1350,182,-2080],[920,168,-1985],
  [535,167,-1780],[110,173,-1700],[-315,187,-1625],[-715,186,-1690],[-1035,171,-1530],
  [-1160,165,-1210],[-1040,172,-895],[-730,181,-725],[-305,193,-694],
  [137,190,-783],[520,182,-702],[785,190,-520],[975,206,-291],[1110,219,-143],
  [1170,221,-87],approach(1,12),approach(1,0)
];
const distance=(a,b)=>Math.hypot(b[0]-a[0],b[2]-a[2]);
const raw=[{v:route[0],s:0}],marks=[0];
// Cubic Hermite segments with chord-length tangents, reparameterized by
// measured horizontal arc length. Avoid stretching the stripes in curves.
for(let i=0;i<route.length-1;i++){
  const a=route[Math.max(i-1,0)],b=route[i],c=route[i+1],d=route[Math.min(i+2,route.length-1)];
  const len=distance(b,c),n=Math.ceil(len*3);
  for(let j=1;j<=n;j++){
    const t=j/n,u=1-t;
    const v=b.map((k,m)=>lerp(k,c[m],t*t*(3-2*t))+t*u*len*(
      u*(c[m]-a[m])/(len+distance(a,b))-t*(d[m]-k)/(len+distance(c,d))));
    const prev=raw.at(-1);
    raw.push({v,s:prev.s+distance(prev.v,v)});
  }
  marks.push(raw.at(-1).s);
}
export const length=Math.round(marks.at(-1)*2)/2;
export const bridge=Math.round(marks[14]);
export const bridgeHalf=236;
export const highwaySites={east:Math.round(marks[6]),west:Math.round(marks[21]),bridge,
  half:bridgeHalf,portals,length};
const points=[],cells=new Map();
const cell=(x,z)=>Math.floor(x/64)*4096+Math.floor(z/64);
const sample=i=>points[clamp(i,0,points.length-1)];
export const split=s=>smoothstep(65,248,Math.min(s,length-s));
for(let i=0,j=1;i<=2*length;i++){
  const s=i*.5;
  while(j+1<raw.length&&raw[j].s<s)++j;
  const a=raw[j-1],b=raw[j];
  const [x,y,z]=a.v.map((v,k)=>lerp(v,b.v[k],(s-a.s)/(b.s-a.s)));
  points.push({x,y,z,s,hw:3.5+7.25*split(s)});
}
for(let i=0;i<points.length;i++){
  const a=sample(i-3),b=sample(i+3),p=points[i],ds=Math.hypot(b.x-a.x,b.z-a.z);
  p.hx=(b.x-a.x)/ds;p.hz=(b.z-a.z)/ds;
  p.grade=(b.y-a.y)/ds;
}
for(let i=0;i<points.length;i++){
  const a=sample(i-16),b=sample(i+16),p=points[i];
  p.k=(a.hx*b.hz-a.hz*b.hx)/16;
  p.bank=clamp(p.k*6,-.032,.032)*smoothstep(16,78,Math.min(p.s,length-p.s));
  if(i%16===0||i===points.length-1){
    // Cache all candidates for the 100 m grading strip during export.
    for(let u=-2;u<=2;u++)for(let v=-2;v<=2;v++){
      const h=cell(p.x,p.z)+4096*u+v;
      if(!cells.has(h))cells.set(h,[]);
      cells.get(h).push(i);
    }
  }
}
export function valleyAt(s,u=0){
  const p=sample(Math.round(2*s));
  return {...p,x:p.x-u*p.hz,y:p.y-u*p.bank,z:p.z+u*p.hx};
}
export function nearValley(x,z){
  const group=cells.get(cell(x,z));
  if(!group)return null;
  let best=100**2,i=-1;
  for(const k of group){
    const a=points[k],d=(a.x-x)**2+(a.z-z)**2;
    if(d<best){i=k;best=d;}
  }
  if(i<0)return null;
  let p=points[i];
  p=sample(i+Math.round(2*((x-p.x)*p.hx+(z-p.z)*p.hz)));
  const dx=x-p.x,dz=z-p.z,t=dx*p.hx+dz*p.hz,u=dz*p.hx-dx*p.hz;
  return {s:clamp(p.s+t,0,length),d:Math.hypot(dx,dz),u,y:p.y+t*p.grade-u*p.bank,hw:p.hw};
}
export function valleySamples(){
  return Float64Array.from(points.flatMap(p=>[p.x,p.y,p.z,p.hx,p.hz,p.hw,p.k,p.bank]));
}
// Folded northern watershed. The limestone horns, western shoulder and
// long eastern dip slope have separate footprints. Their saddles stay open.
const divides=[
  [-1880,-3200,1130,965,416,-.42],[-860,-3920,1190,790,607,.24],
  [560,-3670,1030,842,466,-.49],[1300,-3960,935,963,691,-.31],
  [1690,-3740,692,854,516,.37],[2980,-3590,1610,808,418,.39],
  [3870,-2370,817,1440,332,-.28],[-2290,-1410,771,1310,314,.42]
];
function watershed(x,z){
  if(z>-2450 && x>-1420 && x<3100)return 0;
  const fold=fbm2(x*.0027,z*.0029,4)-.5;
  const fault=fbm2(z*.0057+24,x*.0042+17,3)-.5;
  const u=x+fold*245+fault*69,v=z+fault*171;
  let lift=0;
  for(const [a,b,w,d,h,k] of divides){
    const dx=(u-a+k*(v-b))/w,dz=(v-b-k*(u-a))/d;
    const r=Math.hypot(dx,dz);
    if(r>=1)continue;
    const spine=Math.pow(1-r,1.07)*(.94+.09*Math.sin(16*dx+6*dz));
    const gullies=1-.55*Math.abs(fold*2+fault)+.12*(noise2(u*.013,v*.014)-.5);
    lift=Math.max(lift,h*spine*gullies);
  }
  return lift*Math.max(smoothstep(-2450,-2930,z),smoothstep(-1420,-1790,x),smoothstep(3100,3630,x));
}
export function valleyFloor(x,z,prior){
  if(z> -42)return prior;
  // The original shoreline mesh rises linearly all the way to its far
  // boundary. Roll that distant wall into a succession of lower ridges.
  if(z< -515 || x>2160 || x< -720){
    const foothills=Math.max(smoothstep(-515,-1160,z),smoothstep(2160,3100,x),smoothstep(-720,-1650,x));
    const crest=277+195*fbm2(x*.00135+5,z*.0021,5)+55*Math.sin(x*.0028-z*.0031);
    const soft=(prior+crest-Math.hypot(prior-crest,45))*.5;
    prior=lerp(prior,soft,foothills);
  }
  const peaks=watershed(x,z)+crags(x,z);
  if(z< -3480||x< -2520||x>4360)return prior+peaks;
  const n=nearValley(x,z);
  const edge=n?Math.min(n.s,length-n.s):Infinity;
  const north=smoothstep(-313,-620,z);
  const plain=Math.max(north,smoothstep(1690,1930,x)*smoothstep(-62,-257,z),
    smoothstep(440,790,x)*smoothstep(1125,845,x)*smoothstep(-115,-415,z));
  const mask=plain*smoothstep(-2520,-1560,x)*smoothstep(4360,3080,x)*smoothstep(-3480,-2550,z);
  if(mask>0){
    const rolls=fbm2(x*.0023+8,z*.0026-19,4)-.5;
    // Leave the farm platforms and transport corridors to the survey pass.
    // Sweep shallow fluted draws into the western pasture, with a wooded
    // saddle between two eastern knolls and an open ramp on the south side.
    const bent=fbm2(x*.0053+13,z*.0037+49,3)-.5;
    const waves=12*Math.sin(x*.009+z*.003+bent*2)*Math.cos(z*.011)+8*bent;
    const west=smoothstep(210,-642,x)*smoothstep(-450,-950,z);
    const draws=(Math.sqrt((bent+.08*rolls)**2+.003)-.134)*44*west;
    const ridgeX=x-2020+z*.18;
    const hollow=17*Math.exp(-(((ridgeX-178)/278)**2+((z+1160)/364)**2));
    const spur=31*Math.exp(-(((ridgeX-462)/244)**2+((z+1150)/490)**2));
    const banks=spur-hollow+draws;
    const ridge=smoothstep(-2100,-2650,z)+smoothstep(-1180,-1740,x)+smoothstep(2810,3370,x);
    const y=178+folds(x,z)+rolls*60+waves*.81+banks+ridge*(48+87*fbm2(x*.0044,z*.0041,4));
    prior=lerp(prior,y,mask);
  }
  prior=carveAlba(x,z,prior+peaks);
  if(!n||edge<1.7)return prior;
  // A transverse ravine, with ground continuous under the entire deck.
  const span=bridgeHalf-Math.abs(n.s-bridge);
  const drop=35.8*smoothstep(-3,128,span);
  const shoulder=n.hw+lerp(3,10,smoothstep(20,155,edge));
  const reach=lerp(15,99,smoothstep(14,185,edge));
  const weight=smoothstep(reach,shoulder,n.d);
  const gorge=smoothstep(45,118,span);
  const approach=1-smoothstep(5,16,edge);
  let bed=n.y-.19-drop;
  if(approach>0){
    const p=nearPass(x,z);
    if(p){
      if(p.u> -3.35)return prior;
      bed=lerp(bed,p.y-.16,approach);
    }
  }
  const cut=lerp(prior,bed,weight*smoothstep(1.7,4.6,edge));
  return gorge>0 ? lerp(cut,carveAlba(x,z,cut),gorge) : cut;
}
