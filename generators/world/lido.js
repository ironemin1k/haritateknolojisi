// Plaža Jedra. The shingle, tyre contacts and navigation share the shore profile.
import { AT, roadAt } from '../road/path.js';
import { shoreZ, inland, groundHeight } from './land.js';
import { lerp, smoothstep } from '../core/math.js';
import { MAT } from './mesher.js';


// Keep a margin for the outer tyres beyond the last navigation sample.
export const beach = {x:78, z:3, w:271, h:133};
export const apron = new Float32Array(beach.w*beach.h*3);
// Navigation samples follow the shore, without building a lane on the sand.
const gate=roadAt(AT.quayEnd);
const coast=x=>Math.hypot(1,(shoreZ(x+4)-shoreZ(x-4))/8);
const at=(x,d)=>shoreZ(x)-coast(x)*d;
const middle=x=>lerp(gate.z-.13*(x-gate.x),at(x,5.65),smoothstep(100,141,x));
const far=332;
export function beachVertex(x,z,n) {
  const h=groundHeight(x,z);
  apron[3*n]=h;
  apron[3*n+1]=inland(x,z);
  apron[3*n+2]=smoothstep(109,112,x)*smoothstep(340,332,x)*smoothstep(32.6,31.2,inland(x,z));
  return h;
}
// Arc length samples use the same half-metre station convention as the coast.
export function beachData(store) {
  const line=[];
  let x=gate.x, goal=0;
  const slope = x => (middle(x+.1)-middle(x-.1))*5;
  while(x<far+1) {
    const dz=slope(x), n=Math.hypot(1,dz), z=middle(x);
    if(x<291)goal=line.length/16;
    const curvature=(slope(x+.25)-slope(x-.25))*2/(n*n*n);
    line.push(x,groundHeight(x,z),z,1/n,dz/n,3.5,curvature,0);
    x+=.5/Math.hypot(1,slope(x+.25/n));
  }
  return {...beach,goal,line:store(new Float64Array(line)),grid:store(apron)};
}
const timber=[.33,.21,.115], ivory=[.72,.7,.62], red=[.6,.045,.025], sea=[.09,.27,.36];
function station(m,x,z) {
  // The lifeguard's hut on legs. The viewing deck faces the surf.
  const y=groundHeight(x,z);
  const begin=m.count;
  m.push([x,y,z],-Math.atan((shoreZ(x+3)-shoreZ(x-3))/6));
  for(const a of [-1.34,1.34]) for(const b of [-1,1]){
    m.box(a,-.55,b,.18,2.6,.18,timber,MAT.wood);
    m.rod([a,-.12,b],[a,1.8,-b],.058,timber,MAT.wood);
  }
  m.box(0,1.88,0,3.45,.18,2.8,timber,MAT.wood,{bottom:true});
  m.box(0,2.02,-.21,2.9,1.03,2.07,ivory,MAT.paint);
  for(let i=0;i<15;i++)
    m.box((i-7)*.192,2.07,.84,.18,.85,.04,[.41+.05*Math.sin(i*2.3),.31+.04*Math.sin(i*2.3),.2],MAT.wood);
  for(const a of [-1.37,1.37])for(const b of [-1.18,.72])
    m.box(a,3,b,.115,1.13,.115,ivory,MAT.paint);
  m.box(0,4.09,-.16,3.56,.18,2.82,timber,MAT.wood,{bottom:true});
  m.box(0,3.98,1.21,3.5,.12,.08,sea,MAT.paint);
  for(const a of [-.57,.57])m.rod([a,-.35,2.07],[a,2.35,1.22],.054,timber,MAT.wood);
  for(let i=0;i<8;i++)m.box(0,i*.25,1.97-.09*i,1.2,.077,.26,timber,MAT.wood);
  const point=a=>[.99+.35*Math.cos(a),2.64+.35*Math.sin(a),1.02];
  for(let j=0;j<24;j++)m.rod(point(j*Math.PI/12),point((j+1)*Math.PI/12),.1,j%6<3?ivory:red,MAT.paint);
  m.rod([-1.26,3,0],[-1.26,6.75,0],.04,ivory,MAT.metal);
  for(let i=0;i<6;i++) {
    const edge=(k,h)=>[-1.26+k*.33,6.64-k*.058+h,.18*Math.sin(k*1.14)];
    // the red over yellow of a watched beach
    m.face([edge(i,-.485),edge(i,-.97),edge(i+1,-.97),edge(i+1,-.485)],[.75,.5,.04],MAT.cloth);
    m.face([edge(i,0),edge(i,-.485),edge(i+1,-.485),edge(i+1,0)],red,MAT.cloth);
  }
  m.solid(begin, 'hut',0,1.94,.25,3.46,4.15,3.26);
  m.pop();
}
export function dressBeach(blocks) {
  for(const x of [143,275]){
    const z=at(x,28);
    station(blocks.at(x,z),x,z);
  }
}
