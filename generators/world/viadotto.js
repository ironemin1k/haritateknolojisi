import {valleyAt,bridge,bridgeHalf,length,portals} from '../road/valle.js';
import {passAt} from '../road/pass.js';
import {groundHeight} from './land.js';
import {MAT} from './mesher.js';
import {paintShops,signRows} from './insegne.js';
import {paintSigns,signpost,facing,delineator} from './znakovi.js';
import {lakeAccess} from './alba-trail.js';

const cement=[.43,.42,.39],stone=[.31,.30,.275],zinc=[.42,.43,.43],dark=[.046,.054,.059];
const xyz=p=>[p.x,p.y,p.z];
const yaw=p=>Math.atan2(-p.hz,p.hx);

// Cast in place box girders. Each section meets the next on the very same
// banked cross section, even where the deck curves in plan.
function deck(blocks){
  for(let s=bridge-bridgeHalf;s<bridge+bridgeHalf;s+=4){
    const p=valleyAt(s+2),m=blocks.at(p.x,p.z);
    for(const side of [-1,1]){
      const corner=(t,u,h)=>{
        const v=valleyAt(t,side*u);
        return [v.x,v.y+h,v.z];
      };
      const profile=[[.02,-.12],[11.35,-.18],[11.35,-.68],[8.9,-.94],[8.1,-2.24],
        [2.45,-2.24],[1.8,-.93],[.02,-.66]];
      for(let j=0;j<profile.length;j++){
        const a=profile[j],b=profile[(j+1)%profile.length];
        m.face([corner(s,...a),corner(s,...b),corner(s+4,...b),corner(s+4,...a)],
          j===1?cement:j>2?stone:[.19,.18,.16],MAT.dressed);
      }
      const q=valleyAt(s+2,10.95*side),begin=m.count;
      m.push(xyz(q),yaw(q));
      // Low concrete plinth, galvanised twin beams and a red reflector.
      m.box(0,-.29,0,4.04,.48,.52,cement,MAT.dressed);
      m.box(-1.85,.11,0,.128,.92,.126,dark,MAT.metal);
      for(const h of [.41,.88]){
        const grade=(valleyAt(s+4).y-valleyAt(s).y)*.5;
        m.rod([-2.02,h-grade,0],[2.02,h+grade,0],.145,zinc,MAT.metal);
      }
      if((s-bridge)%12===0)m.box(-1.85,.91,0,.16,.085,.16,[.78,.035,.02],MAT.paint);
      m.solid(begin,'wall',0,.41,0,4.,1.22,.52);
      m.pop();
    }
  }
  arch(blocks);
  // Paired piers leave the central transverse crossing clear. Those over
  // the river stand on the arch.
  for(let t=-198;t<=198;t+=36){
    const s=bridge+t,p=valleyAt(s),m=blocks.at(p.x,p.z);
    const over=Math.abs(t-crown)<reach-1;
    m.push(xyz(p),yaw(p));
    for(const side of [-1,1]){
      const u=5.5*side,v=valleyAt(s,u);
      const base=over?rib(t)[0]+rib(t)[1]*.5-p.y-.3:groundHeight(v.x,v.z)-p.y-1.15;
      const h=-2.92-base,w=over?1.5:2.56,d=over?2.5:3.14;
      if(h<=0)continue;
      const first=m.count;
      // Slip-formed shaft with bevelled corners, so each one draws two edges of light.
      const c=.34,plan=[[w/2-c,d/2],[w/2,d/2-c],[w/2,c-d/2],[w/2-c,-d/2],[c-w/2,-d/2],[-w/2,c-d/2],[-w/2,d/2-c],[c-w/2,d/2]];
      for(let i=0;i<8;i++){
        const [a,b]=plan[i],[e,f]=plan[(i+1)%8];
        m.face([[a,base,u+b],[e,base,u+f],[e,base+h,u+f],[a,base+h,u+b]],i%2?cement:stone,MAT.lining);
      }
      if(h>1.2){
        m.box(0,-3.15,u,w+.5,.86,6.6,cement,MAT.lining,{bottom:true});
        for(const r of [-1,1])m.box(0,-2.29,u+r*1.81,1.24,.31,.88,dark,MAT.metal);
      }
      m.solid(first,'tower',0,base+h*.5,u,w,h,d);
    }
    m.pop();
  }
}

// The river span: two concrete ribs, 144 m from spring to spring, tied by
// cross beams. The third pier from either side stands on their footings.
const crown=54,reach=72;
/** Height of the middle of a rib and its depth, at t metres from the middle of the bridge. */
function rib(t){
  const x=Math.min(1,Math.abs(t-crown)/reach),level=valleyAt(bridge+crown).y;
  return [level-4.55-25.2*x*x,1.65+1.05*x];
}
function arch(blocks){
  const steps=28;
  for(const side of [-1,1]){
    const corner=(t,du,dv)=>{
      const [y,depth]=rib(t),slope=(rib(t+.5)[0]-rib(t-.5)[0]),k=dv*depth*.5/Math.hypot(1,slope);
      const v=valleyAt(bridge+t-slope*k,side*5.5+du);
      return [v.x,y+k,v.z];
    };
    for(let i=0;i<steps;i++){
      const a=crown-reach+2*reach*i/steps,b=a+2*reach/steps,mid=valleyAt(bridge+(a+b)/2,side*5.5);
      const m=blocks.at(mid.x,mid.z),first=m.count;
      const w=1.6,c=.28;
      const ring=[[-w,-1+c],[-w,1-c],[-w+c,1],[w-c,1],[w,1-c],[w,-1+c],[w-c,-1],[-w+c,-1]];
      for(let j=0;j<8;j++){
        const p=ring[j],q=ring[(j+1)%8];
        m.face([corner(a,...p),corner(b,...p),corner(b,...q),corner(a,...q)],j===3||j===2?cement:j===7||j===6?stone:[.38,.372,.345],MAT.lining);
      }
      // Only the lowest part of a rib can be reached from the river bank.
      const lo=Math.min(rib(a)[0],rib(b)[0])-1.4,hi=Math.max(rib(a)[0],rib(b)[0])+1.4;
      if(lo-groundHeight(mid.x,mid.z)<6)m.solid(first,'tower',mid.x,(lo+hi)/2,mid.z,b-a,hi-lo,2*w,yaw(mid));
    }
  }
  for(const t of [-9,9,33,75,99,117]){
    const [y]=rib(t),v=valleyAt(bridge+t),m=blocks.at(v.x,v.z);
    m.push([v.x,y,v.z],yaw(v));
    m.box(0,-.6,0,1.1,1.2,8.2,cement,MAT.lining,{bottom:true});
    m.pop();
  }
  for(const t of [crown-reach,crown+reach])for(const side of [-1,1]){
    const v=valleyAt(bridge+t,side*5.5),m=blocks.at(v.x,v.z),first=m.count,g=groundHeight(v.x,v.z);
    const top=rib(t)[0]+1.5-g+.8;
    m.push([v.x,g-.8,v.z],yaw(v));
    m.box(0,0,0,5.6,top,4.6,cement,MAT.lining);
    m.solid(first,'tower',0,top/2,0,5.6,top,4.6);
    m.pop();
  }
}

export function signTexture(){
  const canvas=document.createElement('canvas');
  canvas.width=1024;canvas.height=256*signRows;
  const g=canvas.getContext('2d');
  paintShops(g);
  paintSigns(g);
  return canvas;
}

function sign(blocks,p,dir,name,options,plates=[[name,1.72,options]]){
  const m=blocks.at(p.x,p.z);
  m.push([p.x,groundHeight(p.x,p.z),p.z],facing(p,dir));
  signpost(m,plates);
  m.pop();
}

export function dressValley(blocks){
  deck(blocks);
  for(const dir of [-1,1]){
    const forward=(s,name,off=4.3,plates)=>{
      const p=valleyAt(s);
      sign(blocks,valleyAt(s,dir*(p.hw+off)),dir,name,{},plates);
    };
    for(const door of portals)sign(blocks,passAt(door-30*dir,dir*6.75),dir,'toValley',{point:-dir});
    forward(dir>0?301:length-301,'d62north');
    forward(dir>0?length-200:200,'pass200');
    forward(dir>0?length-500:500,dir>0?'coast500':'village500');
    forward(bridge-dir*(bridgeHalf+110),'bridge');
    forward(bridge-dir*(bridgeHalf+58),'wind',3.4,[['wind',1.72,{shape:'triangle'}],['bura',1.40]]);
    forward(dir>0?bridge+bridgeHalf+140:bridge-bridgeHalf-420,'d62south');
    forward(dir>0?5094-50:4866+50,'fortress');
    if(dir<0)for(const station of [6280,8490])forward(station+50,'river');
    if(dir<0)for(const station of lakeAccess)forward(station+50,'lake');
    if(dir>0)for(const station of [5706,6174])forward(station-50,'arches');
    forward(1500+dir*9,'kmD62-11',2.1,[['kmD62-11',.85]]);
    forward(4712+dir*9,'kmD62-14',2.1,[['kmD62-14',.85]]);
    for(let s=36;s<length-36;s+=36){
      if(dir<0 && lakeAccess.some(entry=>Math.abs(entry-s)<6))continue;
      if(Math.abs(s-bridge)<bridgeHalf+4)continue;
      const v=valleyAt(s,dir*(valleyAt(s).hw+1.39)),m=blocks.at(v.x,v.z),first=m.count;
      m.push([v.x,groundHeight(v.x,v.z),v.z],yaw(v));
      delineator(m,dir,-.21);
      m.solid(first,'marker',0,.42,0,.13,1.19,.16);
      m.pop();
    }
  }
}
