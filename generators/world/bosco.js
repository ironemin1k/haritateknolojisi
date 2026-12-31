// The north slope of Prijevoj Bura. Coordinates here are world metres, not
// offsets along the pass: two drivers can cut across the clearing independently
// of which bend of the main road happens to be closest.
import { passAt, nearPass } from '../road/pass.js';
import { clamp, lerp, smoothstep, rng, noise2 } from '../core/math.js';

export const bounds={x:1270,z:-310,w:341,h:281};
export const gates=[1599,1765];
export const lodge=[1436,-245,7,4.5];
export const clearing=[1436,-230];
export const forks=[[1348,-151,.91,-.415],[1516,-170,-.88,-.475]];
export const posts=[];
export const rocks=[];
const gate=(id,u)=>{
  const p=passAt(gates[id],u);
  return [p.x,p.z];
};
// Continuous tangents at the bends. Store the very same polylines for the map.
function path(nodes) {
  const out=[];
  for(let i=0;i<nodes.length-1;i++){
    const a=nodes[Math.max(i-1,0)],b=nodes[i],c=nodes[i+1],d=nodes[Math.min(i+2,nodes.length-1)];
    const n=Math.ceil(Math.hypot(c[0]-b[0],c[1]-b[1])/1.65);
    for(let j=0;j<n;j++){
      const t=j/n;
      out.push(b.map((p,k)=>lerp(p,c[k],t*t*(3-2*t))+
        .5*t*(1-t)*((1-t)*(c[k]-a[k])-t*(d[k]-p))));
    }
  }
  return [...out,nodes.at(-1)];
}
const west=[1351,-146],east=[1511,-165];
export const paths=[
  path([gate(0,0),gate(0,-10),[1373,-85],[1340,-106],[1332,-127],west,
    [1387,-164],[1392,-186],[1379,-207],[1387,-226],[1411,-234],clearing]),
  path([gate(1,0),gate(1,-11),[1543,-128],[1540,-149],east,[1499,-183],
    [1511,-211],[1503,-236],[1482,-244],[1458,-233],clearing]),
  path([west,[1381,-139],[1418,-112],[1444,-114],[1461,-138],[1481,-151],east])
];
const cells=new Map();
const cell=(x,z)=>Math.floor(x/12)*1024+Math.floor(z/12);
for(const route of paths)for(let i=1;i<route.length;i++){
  const [x,z]=route[i-1],dx=route[i][0]-x,dz=route[i][1]-z;
  const seg={x,z,dx,dz,inv:1/(dx*dx+dz*dz)};
  for(let a=-1;a<=1;a++)for(let b=-1;b<=1;b++){
    const id=cell(x,z)+1024*a+b;
    if(!cells.has(id))cells.set(id,[]);
    cells.get(id).push(seg);
  }
}
export function trail(x,z) {
  let best=81;
  const bucket=cells.get(cell(x,z));
  if(bucket)for(const p of bucket){
    const a=x-p.x,b=z-p.z,t=clamp((a*p.dx+b*p.dz)*p.inv,0,1);
    best=Math.min(best,(a-p.dx*t)**2+(b-p.dz*t)**2);
  }
  return Math.min(Math.sqrt(best),Math.max(0,Math.hypot(x-1436,(z+232)*1.5)-9));
}
export const inBox=(x,z)=>x>=bounds.x && x<bounds.x+bounds.w-1 && z>=bounds.z && z<bounds.z+bounds.h-1;
// Signed distance to a winding rock escarpment. The outside rise and the
// collision normals both use this profile, including the rounded corners.
export function rim(x,z){
  const dx=Math.abs(x-1440+5*Math.sin(z*.087))-96;
  const dz=Math.max(-z-231+5*Math.sin(x*.084)+2*Math.cos(x*.19),z-10);
  return 42-Math.hypot(Math.max(0,dx),Math.max(0,dz))-Math.min(Math.max(dx,dz),0);
}
const passLine=[];
for(let s=1506;s<=1835;s+=.5){
  const p=passAt(s);
  passLine[Math.round(p.x)]=p.z;
}
export function info(x,z){
  if(z>(passLine[Math.round(x)]??-102))return null;
  const p=nearPass(x,z);
  if(p && p.u>0)return null;
  const d=p?.d??36;
  const edge=rim(x,z);
  const flow=d<12 && p ? Math.min(p.s-1553,1803-p.s) : edge;
  const clearance=lerp(flow,edge,smoothstep(5,12,d));
  return {p,d,edge,clearance};
}
const yard=(x,z)=>smoothstep(29,12,Math.hypot(x-1436,z+239));
function naturalWood(x,z,prior){
  if(!inBox(x,z))return prior;
  const region=info(x,z);
  if(!region)return prior;
  const {p,d,edge}=region;
  const blend=smoothstep(-26,-6,edge)*smoothstep(1.5,3.6,d)*smoothstep(-30,-48,z);
  if(blend<=0)return prior;
  const rough=smoothstep(1.8,6,trail(x,z));
  const fall=(x-1390)*.108;
  let y=228.7-fall+.109*(-z-80)+1.42*Math.sin(.034*x+.017*z)+.64*Math.sin(.048*z-.012*x);
  y-=1.62*smoothstep(1480,1530,x)*smoothstep(-184,-128,z);
  y+=rough*(.28*Math.sin(.17*x)*Math.cos(.23*z)+.095*(noise2(x*.73,z*.73)-.5));
  y=lerp(y,242.4,yard(x,z));
  if(p){
    // Match the crossfall of the pass first, then turn into the hillside.
    const shoulder=p.y-.006-.09*smoothstep(3.7,2.3,d);
    y=lerp(shoulder,y,smoothstep(5,31,d));
  }
  const rise=(15+7*noise2(x*.07,z*.11))*smoothstep(1,-8,region.clearance);
  return lerp(prior,y+rise*smoothstep(5,15,d),blend);
}
// A seasonal torrent descending from the limestone escarpment. Each
// metre-wide section is shared by the water sheet and the wheel solver.
export const rio={z:-258,drop:.56,rows:[]};
const centre=z=>1360+(z+262)*.55+6*Math.sin(z*.093);
for(let z=rio.z;z<=-94;z++){
  const x=centre(z),dx=.5*(centre(z+1)-centre(z-1));
  const fade=smoothstep(-258,-247,z)*smoothstep(-94,-108,z);
  const span=(3.35+.52*Math.sin(z*.24)+.35*Math.sin(z*.52))*Math.hypot(1,dx);
  let base=0;
  for(let d=-4;d<=4;d++)base+=naturalWood(centre(z+d),z+d,230)*(5-Math.abs(d))*.04;
  const high=Math.min(base-.12,(rio.rows.at(-1)?.[1]??300)-.036);
  rio.rows.push([x,high,span,fade]);
}
export function channel(x,z){
  const i=Math.floor(z)-rio.z;
  if(i<0||i>=rio.rows.length-1||x<1340||x>1470)return;
  const a=rio.rows[i],b=rio.rows[i+1],t=z-Math.floor(z);
  const dist=Math.abs(x-lerp(a[0],b[0],t)),width=lerp(a[2],b[2],t);
  if(dist>width+6.25)return;
  const fade=lerp(a[3],b[3],t);
  return {level:lerp(a[1],b[1],t),dist,width,fade,edge:dist-width};
}
export function woodHeight(x,z,prior){
  const y=naturalWood(x,z,prior),r=channel(x,z);
  if(!r)return y;
  const bar=.055*Math.sin(1.85*x+.7*z)+.047*Math.cos(1.4*z-.62*x)+
            .07*(noise2(.91*x,.84*z)-.5);
  const ford=smoothstep(5,1,trail(x,z));
  const depth=.36+.068*Math.sin(z*.32)-.10*ford;
  // The two worn shallows have a broader transition to the hillside.
  // Avoid a second crest where the raised bank rejoins the natural grade.
  const bank=smoothstep(.32-.29*ford,1.35-.15*ford,r.dist/r.width);
  const bed=r.level-depth+(depth+.32-.22*ford)*bank+bar*(1.-.80*ford);
  return lerp(y,bed,r.fade*smoothstep(4.5+1.75*ford,.25-.45*ford,r.edge));
}
export function gravel(x,z){
  const r=channel(x,z);
  return r?r.fade*smoothstep(2.35,-.6,r.edge):0;
}
export function forestMask(x,z){
  if(!inBox(x,z))return 0;
  const a=info(x,z);
  return a ? smoothstep(3.3,4.8,a.d)*smoothstep(-1,1,a.edge) : 0;
}
export const trunks=[];
export const oaks=[];
const stoneRand=rng(2982);
for(let i=0;i<220;i++){
  const x=1304+stoneRand()*268,z=-271+stoneRand()*198;
  const a=info(x,z),r=.45+stoneRand()**2*1.18;
  if(!a || a.clearance<.6 || a.d<10 || trail(x,z)<5.2+r || yard(x,z)>.015 ||
      (a.edge>18 && stoneRand()>.29) || forks.some(([u,v])=>Math.hypot(x-u,z-v)<6))continue;
  rocks.push([x,z,r]);
}
const bankRand=rng(2983);
for(let i=0;i<105;i++){
  const z=-250+bankRand()*144,side=bankRand()<.5?-1:1;
  const x=centre(z)+side*(2.5+bankRand()*3.4),r=.29+.67*bankRand()**2;
  if(trail(x,z)>3.1+r&&!rocks.some(([a,b,k])=>Math.hypot(x-a,z-b)<r+k+.25))
    rocks.push([x,z,r]);
}
export function plantWood(ground,pines,oak,bushes,tufts){
  const random=rng(38419);
  trunks.length=0;
  oaks.length=0;
  // Thin trees by actual spacing, leave gaps between stands and preserve
  // sight lines on the inside of the bends and in front of the rifugio.
  for(let i=0;i<3800;i++){
    const x=1292+random()*298,z=-283+random()*230;
    const nearby=nearPass(x,z);
    if(nearby && nearby.d<12 && gates.some(s=>nearby.s>s+12 && nearby.s<s+44))continue;
    if(forestMask(x,z)<.95||trail(x,z)<4.4||yard(x,z)>.04||gravel(x,z)>.12||forks.some(([a,b])=>Math.hypot(a-x,b-z)<5.8)
        ||rocks.some(([a,b,r])=>Math.hypot(x-a,z-b)<r+.6))continue;
    const local=1.2+noise2(x*.036,z*.038)*5;
    if(local<2.52||trunks.some(([a,b])=>(a-x)**2+(b-z)**2<(8.6-local)**2))continue;
    const pine=random()>.22,s=.68+.66*random();
    trunks.push([x,z,(pine?.34:.26)*s]);
    if(!pine)oaks.push([x,z,s]);
    (pine?pines:oak).push([x,ground(x,z)-.29,z,s,random()*6.28,1]);
  }
  for(let i=0;i<18600;i++){
    const x=1294+random()*294,z=-277+random()*221;
    if(forestMask(x,z)<.95||trail(x,z)<2.68||yard(x,z)>.42||gravel(x,z)>.34)continue;
    const bush=random()<.23 && trail(x,z)>3.9;
    const s=bush?.33+.64*random():.13+.29*random();
    (bush?bushes:tufts).push([x,ground(x,z)-s*.19,z,s,random()*6.28,.86]);
  }
}
