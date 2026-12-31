// The two junctions share the coast's metric coordinates. All other points
// are world X, altitude, Z. Resample by horizontal arc length for the tyre model.
import { roadAt, nearest } from './path.js';
import { width } from './hills.js';
import { clamp, lerp, smoothstep } from '../core/math.js';
export const junctions = [420, 145];
const joint = s => { const p=roadAt(s); return [p.x,p.y,p.z]; };
const controls = [
  joint(junctions[0]),[1303,60.7,511],[1281,63,482],[1279,66,453],
  [1310,71,425],[1395,81,415],[1429,85,395],[1420,89,368],
  [1343,98,361],[1251,109,340],[1215,114,310],[1228,117,284],
  [1312,128,271],[1375,136,280],[1416,142,254],[1398,147,219],
  [1311,158,213],[1245,166,196],[1196,173,170],[1184,177,132],
  [1214,182,106],[1269,188,105],[1316,194,92],[1336,198,56],
  [1307,204,16],[1230,214,-7],[1198,219,-39],[1226,223,-76],
  [1296,228,-82],[1385,229,-54],[1451,222,-67],[1514,214,-95],
  [1580,204,-84],[1614,198,-48],[1593,192,-10],[1512,181,4],
  [1440,172,36],[1428,167,78],[1465,160,112],
  [1516,155,116],[1564,154,113],[1617,153,121],[1647,149,149],
  [1626,143,182],[1534,131,196],[1475,123,224],[1486,117,265],
  [1540,108,285],[1618,99,278],[1650,93,305],[1635,88,341],
  [1569,80,355],[1501,73,367],[1488,70,395],[1512,68,417],[1556,66,428],
  [1571,64.9,447],joint(junctions[1])
];
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[2]-b[2]);
const path=[{p:controls[0],s:0}];
const marks=[0];
for (let i=0;i<controls.length-1;i++) {
  const a=controls[Math.max(0,i-1)],b=controls[i],c=controls[i+1],d=controls[Math.min(i+2,controls.length-1)];
  const len=dist(b,c),k=Math.ceil(len*4);
  for (let j=1;j<=k;j++) {
    const u=j/k,v=1-u;
    const p=b.map((_,n)=>lerp(b[n],c[n],u*u*(3-2*u))+u*v*len*(
      v*(c[n]-a[n])/(dist(a,b)+len)-u*(d[n]-b[n])/(len+dist(c,d))));
    const last=path.at(-1);
    path.push({p,s:last.s+dist(last.p,p)});
  }
  marks.push(path.at(-1).s);
}
export const passLength=Math.round(path.at(-1).s*2)*.5;
export const sites = { tornanti:marks[10], panorama:marks[19], summit:marks[28], borgo:marks[40] };
const points=[];
for(let i=0,k=1;i<=passLength*2;i++) {
  const s=i*.5;
  while(k+1<path.length && path[k].s<s)k++;
  const a=path[k-1],b=path[k];
  const [x,y,z]=b.p.map((v,j)=>lerp(a.p[j],v,(s-a.s)/(b.s-a.s)));
  points.push({x,y,z,s});
}
const at=i=>points[clamp(i,0,points.length-1)];
const grid=new Map();
const key=(x,z)=>Math.floor(x/32)*1024+Math.floor(z/32);
export const village=s=>smoothstep(105,54,Math.abs(s-sites.borgo));
export const lookout=s=>smoothstep(65,31,Math.abs(s-sites.panorama));
export const room=s=>4.62+lookout(s)*3.9+village(s)*.87;
for(let i=0;i<points.length;i++) {
  const p=points[i],a=at(i-2),b=at(i+2),l=dist([a.x,0,a.z],[b.x,0,b.z]);
  p.hx=(b.x-a.x)/l; p.hz=(b.z-a.z)/l;
}
for(let i=0;i<points.length;i++) {
  const p=points[i],a=at(i-5),b=at(i+5);
  p.k=(a.hx*b.hz-b.hx*a.hz)/5;
  p.hw=3.35+.25*village(p.s)+3.9*lookout(p.s);
  p.bank=clamp(p.k*1.18,-.057,.057)*smoothstep(55,100,Math.min(p.s,passLength-p.s));
  if(i%8===0 || i===points.length-1) {
    const id=key(p.x,p.z);
    if(!grid.has(id))grid.set(id,[]);
    grid.get(id).push(i);
  }
}
export function passAt(s,u=0){
  const p=at(Math.round(s*2));
  return {...p, x:p.x-u*p.hz, z:p.z+u*p.hx, y:p.y-p.bank*u};
}
export function nearPass(x,z) {
  if (x<1140 || x>1700 || z< -140 || z>552) return null;
  const center=key(x,z);
  let k=-1,best=32*32;
  for (let i=-1;i<=1;i++) for(let j=-1;j<=1;j++) {
    const bucket=grid.get(center+1024*i+j);
    if(!bucket) continue;
    for(const id of bucket) {
      const p=points[id],d=(x-p.x)**2+(z-p.z)**2;
      if(d<best){k=id;best=d;}
    }
  }
  if(k<0)return null;
  const p=points[k],a=at(Math.round(2*(p.s+(x-p.x)*p.hx+(z-p.z)*p.hz)));
  const dx=x-a.x,dz=z-a.z,u=dz*a.hx-dx*a.hz,along=dx*a.hx+dz*a.hz;
  return {s:a.s+along, u, d:Math.hypot(dx,dz), y:a.y-u*a.bank+along*(at(2*a.s+1).y-at(2*a.s-1).y), hw:a.hw};
}
export function passGround(x,z,prior) {
  if (x<1110 || x>1730 || z< -200 || z>550) return prior;
  // A common hillside between successive hairpins. Interpolate distant samples
  // first, then cut a precise bed only where a tyre can reach the road.
  if (z<466) {
    const i=Math.floor(x/6),j=Math.floor(z/6),fx=x/6-i,fz=z/6-j;
    const heights=k=>lerp(hill(i,k),hill(i+1,k),fx);
    const target=lerp(heights(j),heights(j+1),fz);
    const blend=smoothstep(1110,1175,x)*smoothstep(1730,1640,x)*smoothstep(-200,-94,z)*
        smoothstep(466,365,z)*smoothstep(1150,1230,x+.31*(320-z));
    const coast=nearest(x,z);
    const pasture=coast && coast.u>0 ? width(coast.s)-48 : 0;
    const start=52+Math.max(0,pasture);
    prior=lerp(prior,target,blend*smoothstep(start+4*smoothstep(0,8,pasture),start+22,coast?.d??100));
  }
  const p=nearPass(x,z);
  if(!p || p.s<2 || p.s>passLength-2)return prior;
  const edge=Math.min(p.s,passLength-p.s);
  const join=smoothstep(2,5,edge);
  const shoulder=room(p.s)+.9+village(p.s)*9;
  const reach=lerp(11,23,smoothstep(40,115,edge));
  const weight=1-smoothstep(shoulder,reach,p.d);
  const roadbed=p.y-.19+.11*smoothstep(p.hw-.4,p.hw+1,p.d);
  return lerp(prior,roadbed,weight*join);
}
const hills = new Map();
function hill(i,j) {
  const id=i*4096+j;
  if(hills.has(id))return hills.get(id);
  let weight=0,sum=0;
  for(let k=0;k<points.length;k+=26) {
    const p=points[k],w=1/((6*i-p.x)**2+(6*j-p.z)**2+600)**2;
    weight+=w;sum+=p.y*w;
  }
  const h=sum/weight+Math.sin(i*.44)*Math.cos(j*.31)*2.5+Math.sin(i*.19-j*.26)*3;
  hills.set(id,h);
  return h;
}
export const passSamples=()=>Float64Array.from(points.flatMap(p=>[p.x,p.y,p.z,p.hx,p.hz,p.hw,p.k,p.bank]));
