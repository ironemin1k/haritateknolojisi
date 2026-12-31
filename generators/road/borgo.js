import {passAt,sites} from './pass.js';
import {surface} from './path.js';
import {smoothstep,lerp} from '../core/math.js';

// Keep the centre on a half-metre pass sample. Every lane, facade and
// roadside object is specified in the same station/lateral coordinates.
export const center=Math.round(sites.borgo*2)/2;
export const gates=[-49,-5,48];
export const piazza=[-5,-15];
export const sides=[-21,20];
export const promenades=[[-40,-21],[15,40]];
export const extent=74, reach=36;
export const posts=[], boxes=[];
export const olives=[];
for(let t=-39;t<=24;t+=6)for(let j=0;j<2;j++)
  olives.push([t+j*2,24.6+j*3.85+.35*Math.sin(t),.71+.18*Math.cos(t*1.29+j)]);
export const limit=(t,side)=>lerp(4.4,side<0?35:30,smoothstep(74,57,Math.abs(t)));
export const mouth=t=>Math.min(...gates.map(g=>Math.abs(g-t)));
export function orchard(t,u){
  return smoothstep(22.4,24.1,u)*smoothstep(-46,-41,t)*smoothstep(32,27,t);
}
const stations=Array.from({length:extent*2+1},(_,i)=>passAt(center+i-extent));
export function elevation(t,u){
  const p=stations[t+extent],v=Math.abs(u);
  const lip=surface(4096+p.s,u,p.bank);
  if(v<3.65)return p.y+lip;
  const garden=orchard(t,u);
  const cross=mouth(t);
  const pavement=smoothstep(3.5,4.8,cross)*smoothstep(4.1,4.65,v)*smoothstep(7.8,6.7,v);
  const slope=(u<0?.079:-.096)*Math.max(v-6,0)*smoothstep(6,15,v);
  const crown=.042*smoothstep(4,0,Math.abs(v-(u<0?21:20)));
  const level=p.y-u*p.bank*.45+slope+.03+crown+.084*pavement+
    garden*(.085*Math.sin(.74*t-.6*u)+.05*Math.cos(1.23*t+.68*u));
  const plaza=smoothstep(-19,-11,t)*smoothstep(13,5,t)*smoothstep(-5,-12,u)*smoothstep(-27,-21,u);
  return lerp(p.y+lip-.009,lerp(level,154.38,plaza),smoothstep(3.55,5,v));
}
export function site(t,u){
  const p=passAt(center+t,u);
  return {...p,y:elevation(t,u)};
}
// Lower the coarse hillside beneath the cobbled streets, with a full stone
// retaining face around the apron. The next hairpin keeps its own roadbed.
export function townOffset(x,z){
  if(x<1468||x>1664||z<64||z>180)return null;
  let i=0,best=1e9;
  for(let k=0;k<stations.length;k+=4){
    const p=stations[k],d=(x-p.x)**2+(z-p.z)**2;
    if(d<best){i=k;best=d;}
  }
  const p=stations[i],dx=x-p.x,dz=z-p.z;
  const u=dz*p.hx-dx*p.hz;
  const t=i-extent+(dx*p.hx+dz*p.hz)/Math.max(.43,1-p.k*u);
  return {t,u,dist:Math.max(Math.abs(t)-extent,Math.abs(u)-limit(t,u))};
}
export function townBed(x,z,height){
  const a=townOffset(x,z);
  if(!a||a.dist>8||Math.abs(a.t)>78)return height;
  const y=elevation(Math.max(-extent,Math.min(extent,Math.round(a.t))),a.u);
  const w=smoothstep(8,2,a.dist)*smoothstep(78,73,Math.abs(a.t));
  return lerp(height,Math.min(height,y-.62),w);
}
const polyline=nodes=>{
  const out=[];
  for(let k=1;k<nodes.length;k++){
    let [t,u]=nodes[k-1], [a,b]=nodes[k];
    const n=Math.max(Math.abs(a-t),Math.abs(b-u));
    for(let i=0;i<n;i++)out.push([lerp(t,a,i/n),lerp(u,b,i/n)]);
  }
  return [...out,nodes.at(-1)];
};
export const lanes=[
  ...gates.map(t=>polyline([[t,sides[0]],[t,0],[t,sides[1]]])),
  ...sides.map(u=>polyline(gates.map(t=>[t,u])))
];
export function townData(store){
  const grid=[];
  for(let t=-extent;t<=extent;t++){
    grid.push(limit(t,-1),limit(t,1));
    for(let u=-reach;u<=reach;u++)grid.push(elevation(t,u),orchard(t,u));
  }
  const paths=lanes.map(line=>line.map(([t,u])=>{
    const p=passAt(center+t,u);
    return [p.x,p.z];
  }));
  return {center,extent,reach,posts,boxes,paths,gates:gates.map(t=>t+center),piazza,surface:store(Float32Array.from(grid))};
}
