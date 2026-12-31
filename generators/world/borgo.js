import * as THREE from 'three/webgpu';
import {rng} from '../core/math.js';
import {portals} from '../road/valle.js';
import {passAt,passLength,room,sites,village,lookout,junctions} from '../road/pass.js';
import {roadAt} from '../road/path.js';
import { gates, lodge, forks, rocks, posts, rio, trail } from './bosco.js';
import { groundHeight, shoreZ } from './land.js';
import {parapetSkin} from './parapets.js';
import {signpost,signPlate,facing} from './znakovi.js';
import {MAT} from './mesher.js';
import {house} from './house.js';
import {arcade,belfry,course,shaft} from './zvonik.js';
import {flag} from './insegne.js';
import {pot,lampPost,bunting,stall,cafe,tone,pick,basinRing,boulder} from './clutter.js';
import {center,extent,limit,mouth,orchard,olives,site,promenades,posts as furniture,boxes} from '../road/borgo.js';

const pale=[.62,.59,.505], iron=[.047,.05,.047], tile=[.43,.205,.115], stone=[.5,.47,.395];
const rot=p=>Math.atan2(-p.hz,p.hx);
const xyz=p=>[p.x,p.y,p.z];
function tower(m,p) {
  // The village zvonik: a plain shaft, a pair of lights over the door, the clock, open arches and a stone spire.
  m.push(xyz(p),rot(p));
  m.setWear(.29,14).masonry(7,7);
  shaft(m,5.1,-6,14,[.58,.55,.465],MAT.limestone);
  m.box(0,-6,0,5.5,6.5,5.5,stone,MAT.dressed);
  course(m,5.6,5.1);course(m,10.15,5.1);course(m,13.67,5.1);
  belfry(m,5.1,14,4.5,2,[.58,.55,.465],MAT.limestone,4.1,false);
  m.masonry();
  for(let i=0;i<4;i++){
    m.push([0,0,0],i*Math.PI/2);
    // Limestone voussoirs over a double door.
    const oak=[.105,.055,.026], limestone=[.62,.59,.5];
    m.box(0,-.55,2.56,2.26,2.98,.07,oak,MAT.wood);
    for(const k of [-1,1]){
      m.box(1.24*k,-.66,2.62,.29,3.15,.19,limestone,MAT.dressed);
      m.box(1.24*k,2.23,2.64,.41,.21,.27,stone,MAT.dressed);
      m.box(.53*k,1.53,2.63,.94,.082,.091,iron,MAT.metal);
      m.box(.53*k,.41,2.63,.94,.082,.091,iron,MAT.metal);
    }
    m.box(0,-.42,2.61,.046,2.84,.083,iron,MAT.metal);
    for(let j=0;j<17;j++){
      const arch=(k,r)=>[Math.cos(k*Math.PI/17)*r,2.38+Math.sin(k*Math.PI/17)*r,2.731];
      m.face([[0,2.38,2.71],arch(j,1.12),arch(j+1,1.12)],oak,MAT.wood);
      m.face([arch(j,1.11),arch(j,j===8?1.56:1.4),arch(j+1,j===8?1.56:1.4),arch(j+1,1.11)],
        tone(limestone,j%2?.9:1.06),MAT.dressed);
    }
    arcade(m,{z:2.55+.14,w:2.3,y0:6.95,spring:8.5,top:9.35,n:2,d:.14,pier:.24});
    m.slab(0,6.8,2.67,2.6,.15,.28,limestone,MAT.dressed,true);
    for(const [r,z,c] of [[1.30,2.59,iron],[1.16,2.6,[.92,.85,.61]]])
      for(let k=0;k<36;k++){
        const edge=a=>[r*Math.cos(a),12+r*Math.sin(a),z];
        const verts=[[0,12,z],edge(k*Math.PI/18),edge((k+1)*Math.PI/18)];
        m.face(verts,c,r<1.2?MAT.clock:MAT.paint).lastUVs(verts.map(([x,y])=>[x,y-12]));
      }
    for(let j=0;j<12;j++)m.rod([Math.cos(j*Math.PI/6)*.9,12+Math.sin(j*Math.PI/6)*.9,2.63],
      [Math.cos(j*Math.PI/6)*1.1,12+Math.sin(j*Math.PI/6)*1.1,2.63],.037,iron,MAT.metal);
    m.pop();
  }
  m.pop();
}
function streets(blocks){
  // A connected apron with the same metre samples as the wheel contacts.
  const curb=[.56,.53,.45], road=[.245,.234,.205], brick=[.57,.545,.47];
  for(let t=-extent;t<extent;t++)for(const dir of [-1,1]){
    const end=limit(t,dir), next=limit(t+1,dir);
    const points=(s,r)=>{
      const p=site(s,r*dir);
      return [p.x,p.y,p.z];
    };
    const a=site(t,dir*12),m=blocks.at(a.x,a.z);
    const size=Math.ceil(Math.max(end,next));
    for(let i=3;i<size;i++){
      const v=i===3?3.6:i, k=i+1;
      const verts=[points(t,Math.min(end,v)),points(t,Math.min(end,k)),
        points(t+1,Math.min(next,k)),points(t+1,Math.min(next,v))];
      const u=dir*(v+k)*.5;
      const rim=mouth(t+.5)>4 && (i===4||i===16||i===23);
      const plaza=t>=-17&&t<14&&u<-4&&u>-24;
      const inlay=plaza&&(i===6||i===22||t===-16||t===12);
      const garden=orchard(t,u)>.4;
      const color=garden?[.153,.132,.068]:inlay?brick:rim?curb:plaza?[.32,.303,.255]:road;
      const face=dir<0?verts.reverse():verts;
      const unique=face.filter((a,i)=>!i||a[0]!==face[i-1][0]||a[2]!==face[i-1][2]);
      if(unique.length>=3)m.face(unique,color,garden?MAT.rock:MAT.cobble)
        .lastUVs(unique.map(([x,,z])=>[x,z]));
    }
    const [x,y,z]=points(t,end),[b,h,c]=points(t+1,next);
    const wall=(bottom,top,radius,color,material)=>{
      const d=Math.hypot(b-x,c-z),nx=(z-c)/d*radius,nz=(b-x)/d*radius;
      // run a hand's breadth past both ends, so that no gap opens where the wall bends
      const e=.13/d,ex=(b-x)*e,ez=(c-z)*e;
      const row=(k,sign)=>[[x-ex+sign*nx,y+k,z-ez+sign*nz],[b+ex+sign*nx,h+k,c+ez+sign*nz]];
      const [A,B]=row(bottom,1),[C,D]=row(bottom,-1),[E,F]=row(top,1),[G,H]=row(top,-1);
      m.face([A,B,F,E],color,material);m.face([D,C,G,H],color,material);m.face([E,F,H,G],color,material);
    };
    const start=m.count;
    wall(-16,.76,.23,stone,MAT.stone);
    wall(.76,.9,.29,curb,MAT.dressed);
    m.solid(start,'wall',(x+b)/2,(y+h)/2+.34,(z+c)/2,Math.hypot(b-x,c-z),1.22,.46,-Math.atan2(c-z,b-x));
  }
}
function hamlet(blocks,rand){
  furniture.length=boxes.length=0;
  streets(blocks);
  const walls=[[.55,.52,.44],[.51,.49,.43],[.58,.53,.43],[.53,.5,.42],[.56,.54,.47]];
  const at=p=>blocks.at(p.x,p.z);
  const solid=(p,r)=>furniture.push([p.x,p.z,r]);
  const box=(p,w,d)=>boxes.push([p.x,p.z,rot(p),w*.5,d*.5,p.y-.8,p.y+3]);
  const home=(t,u,w,d,floors,shop=false,more={})=>{
    const p=site(t,u);
    const ledge=site(t,u-Math.sign(u)*d*.5);
    house(at(p),rand,{x:p.x,y:ledge.y-.08,z:p.z,rot:rot(p)+(u>0?Math.PI:0),w,d,floors,
      wall:pick(rand,walls),roof:tone(tile,.78+rand()*.4),deep:5,shop,rich:true,lime:.9,slabs:.42,style:rand()<.52?'hip':'gable',...more});
    return p;
  };
  // Leave the approaches and the square open. Upper houses have their
  // shopfronts towards the back street, with the ridge rising behind them.
  for(const side of [-1,1]){
    const sites=side<0?[-37,-26,21,31,39]:[-37,-26,-16,6,16,26,36];
    for(const t of sites)home(t,side*11.65,t>=31?7.3:8.85,8.2,2+Math.floor(rand()*2),Math.abs(t)<32);
    for(const t of [-59,58]){
      // The two ends of the village keep their outside stairs, and a vine on the far side.
      const inward=(t<0?1:-1)*(side<0?1:-1);
      const p=home(t,side*11,6.65,7.8,2,false,{stair:inward,vine:-inward,slabs:side<0?1:0});
      const near=(a,b)=>({...p,x:p.x+Math.sign(t)*a*p.hx-side*b*p.hz,z:p.z+Math.sign(t)*a*p.hz+side*b*p.hx});
      box(near(-3.89,-1.1),1.14,5.5);
      for(const z of [2.81,-2.34])solid(near(5.93,inward*z),.19);
    }
  }
  for(const t of [-51,-38,-27,-16,-5,6,17,29,43,54])
    home(t,-29.6,t===54?8:9.55,8.25,2+Math.floor(rand()*2),Math.abs(t)<21);
  home(38,26.5,6,5,2);
  const clock=site(10,-11);
  const clockStart=at(clock).count;
  tower(at(clock),clock);
  at(clock).solid(clockStart,'tower',clock.x,clock.y+8,clock.z,5.16,21,5.16,rot(clock));
  boxes.push([clock.x,clock.z,rot(clock),2.58,2.58,clock.y-6,clock.y+22]);
  const fountain=site(2,-15),basin=at(fountain);
  basin.push(xyz(fountain),0);
  basinRing(basin,-102,20,[[1.88,-.21],[1.88,.18],[1.69,.23],[1.69,.68],[1.79,.72],[1.79,.81],[1.52,.81],[1.52,-.09]],1.88,1.52,.62,pale);
  const basinStart=basin.count;
  basin.lathe(0,0,[[.49,-.16],[.49,.45],[.42,.94],[.23,1.12],[.21,1.49],[.83,1.64],[.87,1.81],[.27,1.84],[.14,2.35],[.02,2.42]],16,pale,MAT.dressed);
  for(let i=0;i<8;i++){
    basin.push([0,0,0],i*Math.PI/4);
    const jet=t=>[.77+.58*t,1.83+.28*t-1.51*t*t,0];
    for(let j=0;j<9;j++)basin.rod(jet(j/9),jet((j+1)/9),.021,[.34,.577,.609],MAT.metal);
    basin.pop();
  }
  basin.solid(basinStart,'stone',0,1.19,0,.93,2.47,.93);
  basin.pop();
  for(const [t,u] of [[-10,-15],[6,-17]]){
    const p=site(t,u);
    lampPost(at(p),p.x,p.y-.12,p.z);solid(p,.15);
  }
  for(const t of [-12,5]){
    const a=site(t,-7.48),b=site(t-1,-25.7);
    at(a).rod([a.x,a.y-.16,a.z],[a.x,a.y+6.,a.z],.054,iron,MAT.metal);
    solid(a,.064);
    bunting(at(a),rand,[a.x,a.y+5.86,a.z],[b.x,b.y+6.45,b.z]);
  }
  for(const sign of [-1,1])for(const [a,b] of promenades){
    for(let t=a;t<b;t+=2){
      const stop=Math.min(t+2,b);
      const q=site(t,sign*4.61),v=site(stop,sign*4.61),m=at(q);
      const span=Math.hypot(q.x-v.x,q.z-v.z);
      const base={x:(q.x+v.x)/2,y:(q.y+v.y)/2,z:(q.z+v.z)/2,hx:(v.x-q.x)/span,hz:(v.z-q.z)/span};
      const start=m.count, parts=[];
      // Each bar keeps its cross section at a dent. The two sockets
      // remain fixed until the impact tears their welds apart.
      m.push([base.x,base.y,base.z],rot(base));
      for(const y of [.31,.85]) {
        const first=m.count;
        const at = i => [span*(i/8-.5), y+(v.y-q.y)*(i/8-.5),0];
        for(let k=0;k<8;k++) m.rod(at(k),at(k+1),.041,iron,MAT.metal);
        for(const k of [0,8]) {
          const [x,h]=at(k);
          m.box(x,h-.032,0,.065,.064,.064,iron,MAT.metal,{bottom:true});
        }
        parts.push(['bar',first-start,m.count-first]);
      }
      const upright=m.count;
      m.box(-span*.5,(q.y-v.y)*.5-.1,0,.053,1.04,.053,iron,MAT.metal,{bottom:true});
      m.box(-span*.5,(q.y-v.y)*.5+.018,0,.125,.042,.111,iron,MAT.metal,{bottom:true});
      parts.push(['post',upright-start,m.count-upright]);
      m.pop();
      m.solid(start,'rail',base.x,base.y+.42,base.z,span,1.05,.12,rot(base));
      m.solids.at(-1).push(parts);
    }
    for(const t of [a,b]){
      const p=site(t,sign*5.84),m=at(p);
      m.push(xyz(p),rot(p));
      const start=m.count;
      m.box(0,-.18,0,.61,.71,2.48,stone,MAT.dressed);
      for(const dz of [-.8,0,.8])pot(m,rand,0,.53,dz,1.12);
      m.solid(start,'wall',0,.27,0,.61,.86,2.48);
      m.pop();
    }
  }
  for(const t of [-17,-12]){
    const p=site(t,-9);
    const m=at(p);m.push(xyz(p),rot(p)+Math.PI);
    stall(m,rand,0,-.08,0);m.pop();
  }
  for(const t of [-14,5]){
    const p=site(t,-23.7);
    const m=at(p);m.push(xyz(p),rot(p));cafe(m,rand,0,0,0);m.pop();
  }
  for(const [t,u,s] of olives)solid(site(t,u),.26*s);
  for(const t of [-58,-36,-17,8,26,38,58]){
    const a=site(t,-7.75),b=site(t,7.75);
    if(t===-58||t===-36||t===26||t===38)bunting(at(a),rand,[a.x,a.y+6.6,a.z],[b.x,b.y+6.45,b.z]);
    for(const u of [-6.37,6.37,-24.4,16.37]){
      if(u===-24.4&&(t===-17||t===8))continue;
      if(t===-17 && Math.abs(u)<8)continue;
      const p=site(t,u);
      lampPost(at(p),p.x,p.y-.18,p.z);solid(p,.14);
      if(Math.abs(u)<8 || u>10){
        const f=site(t+2,u+Math.sign(u)*.34);
        pot(at(f),rand,f.x,f.y-.03,f.z,1.21);solid(f,.31);
      }
    }
  }
}
// Join adjacent lengths on the true road cross-section. Only the stone
// courses are stepped. End joints, bevels and caps all follow the grade.
function parapet(m,s,side,p,b,len,masonry){
  const first=m.count;
  const section=(t,u,h)=>{
    // Interpolate this unsnapped position on the original two-metre
    // wall chord. Corners agree at both ends even through a hairpin.
    const f=(t-s)*.5;
    return [p.x+f*(b.x-p.x)-u*(p.hz+f*(b.hz-p.hz)),
      p.y+f*(b.y-p.y)+h-u*(p.bank+f*(b.bank-p.bank)),
      p.z+f*(b.z-p.z)+u*(p.hx+f*(b.hx-p.hx))];
  };
  parapetSkin(m,section,s,2,.19,-1.12,.685,-side,false,masonry);
  // Damage and collision still own one contiguous two-metre section.
  m.solid(first,'wall',(p.x+b.x)*.5,.5*(p.y+b.y)+.23,(p.z+b.z)*.5,len,1.14,.38,Math.atan2(p.z-b.z,b.x-p.x));
}

function edges(blocks,rand) {
  for(let s=79;s<passLength-54;s+=2){
    if(Math.abs(s+1-center)<=extent)continue;
    const a=passAt(s);
    for(const side of [-1,1]){
      if(side<0 && s>=1553 && s<1803)continue;
      const p=passAt(s,side*(room(s)+.16)),b=passAt(s+2,side*(room(s+2)+.16));
      const m=blocks.at(p.x,p.z),len=Math.hypot(p.x-b.x,p.z-b.z);
      const turn=Math.abs(a.k)>.021;
      const drop=p.y>100 && (side*a.k<0 || side<0);
      if(village(s)>.18) {
        // Adjacent sections share the same vertices along the grade and bank.
        const curb = (d, off, rise) => {
          const v=passAt(d, side*(room(d)+off));
          return [v.x,v.y+rise,v.z];
        };
        const strip = (u0,y0,u1,y1,color,material) => {
          const points=[curb(s,u0,y0),curb(s,u1,y1),curb(s+2,u1,y1),curb(s+2,u0,y0)];
          m.face(side>0?points:points.reverse(),color,material);
        };
        strip(-1.22,-.48,-1.22,.1,stone,MAT.dressed);
        strip(-1.22,.1,-.96,.1,pale,MAT.dressed);
        strip(-.96,.1,2.18,.1,[.29,.275,.235],MAT.cobble);
        strip(2.18,.1,2.18,-.53,stone,MAT.dressed);
      } else if(drop||lookout(s)>.1||turn){
        // Preserve the established masonry colours and the downstream
        // village seed even at the two gaps in the parapet.
        const masonry=tone(stone,.67+rand()*.27);
        if(side<0 && portals.some(v=>Math.abs(v-s-1)<10))continue;
        parapet(m,s,side,p,b,len,masonry);
      } else if(s%12===7) {
        m.push(xyz(p),rot(p));
        const begin=m.count;
        m.box(0,-.105,0,.13,1.055,.14,pale,MAT.paint,{bottom:true});
        m.box(0,.65,0,.14,.24,.15,iron,MAT.metal);
        m.box(0,.7,0,.16,.105,.10,[.88,.09,.018],MAT.paint);
        m.solid(begin,'marker',0,.42,0,.14,1.05,.14);
        m.pop();
      }
      if(turn&&side*a.k<0&&s%8===7){
        // A bend is a left turn from one approach and a right turn from
        // the other. Align the plate across the road, outside the lane.
        m.push(xyz(p),rot(a)-Math.PI*.5);
        const begin=m.count;
        m.box(0,.67,0,.055,.91,.055,iron,MAT.metal,{bottom:true});
        const plate=m.count;
        m.box(0,1.15,0,1.35,.91,.072,iron,MAT.paint,{bottom:true});
        const zinc=[.32,.318,.294];
        for(const approach of [-1,1]){
          m.push([0,0,0],approach===1?0:Math.PI);
          const arrow=-side*approach;
          for(const k of [-.54,.02])for(const d of [-1,1]){
            const pts=[[k,1.6+d*.397],[k+.218,1.6+d*.397],[k+.52,1.6],[k+.302,1.6]]
              .map(([x,y])=>[x*arrow,y,.039]);
            m.face(d*arrow<0?pts:pts.reverse(),[.91,.89,.76],MAT.paint);
          }
          for(const x of [-.652,.652]){
            m.box(x,1.159,.037,.013,.889,.009,zinc,MAT.metal);
            for(const h of [1.28,1.84])m.box(x*.93,h,.04,.023,.023,.009,zinc,MAT.metal);
          }
          for(const y of [1.159,2.036])m.box(0,y,.037,1.31,.012,.009,zinc,MAT.metal);
          m.pop();
        }
        m.solid(begin,'sign',0,1.305,0,.046,1.27,.046);
        m.solids.at(-1).push([['post',0,plate-begin],['plate',plate-begin,m.count-plate]]);
        m.pop();
      }
    }
    if(gates.some(g=>Math.abs(s-(g-20))<8))continue;
    if((s%44===35&&village(s)<.05) || (lookout(s)>.7&&s%14===9)){
      const p=passAt(s,room(s)+.55);lampPost(blocks.at(p.x,p.z),p.x,p.y-.28,p.z);
    }
  }
}
// Stormfall on the gravel bars. Keep the ford clear. The trunk and
// its stump are one mesh that can be carried off by the next flood.
function stormfall(blocks) {
  const random=rng(41327);
  let last=-100;
  for(let j=17;j<rio.rows.length-18;j++){
    const [cx,level,width,fade]=rio.rows[j], z=rio.z+j;
    if(fade<.99 || j-last<12 || Math.abs(z+174)<5)continue;
    const x=cx+(random()<.5?-1:1)*width*(.26+.4*random());
    if(trail(x,z)<3.7)continue;
    const radius=.056+.031*random(),len=.92+random()*.84, yaw=.48+random()*2.03;
    const floor=t=>groundHeight(x+t*Math.cos(yaw),z-t*Math.sin(yaw));
    const a=floor(-len*.5), b=floor(len*.5), pitch=Math.atan2(b-a,len);
    const y=Math.max((a+b)*.5,floor(0))+radius;
    if(level-y<.065 || Math.abs(pitch)>.32 || Math.abs(a+b-2*floor(0))>.115)continue;
    last=j;
    fallenBranch(blocks,random,x,y,z,len,radius,yaw,pitch,false);
  }
  // Salt-bleached wood at the two quieter ends of the strand. Start
  // some on the last high-water line and others just above a trough.
  const tide=rng(11826);
  for(const [x,d,yaw,len,radius] of [
    [124.7,2.62,-.28,1.48,.057],[127.1,3.93,1.08,.78,.036],
    [287.9,3.22,.57,.96,.044],[304.2,2.67,-.41,1.73,.058],
    [305.6,4.62,.88,.76,.033],[316.4,2.86,1.48,1.19,.05]
  ]){
    const slope=(shoreZ(x+4)-shoreZ(x-4))/8;
    const z=shoreZ(x)-d*Math.hypot(1,slope);
    const floor=t=>groundHeight(x+t*Math.cos(yaw),z-t*Math.sin(yaw));
    const a=floor(-len*.5),b=floor(len*.5);
    const pitch=Math.atan2(b-a,len),y=Math.max((a+b)*.5,floor(0))+radius;
    fallenBranch(blocks,tide,x,y,z,len,radius,yaw,pitch,true);
  }
}
function fallenBranch(blocks,random,x,y,z,len,radius,yaw,pitch,bleached){
  const m=blocks.at(x,z),first=m.count;
  m.push([x,y,z],yaw);
  m.matrix.multiply(new THREE.Matrix4().makeRotationZ(pitch));
  function limb(offset,direction,span,r){
    const N=11,bark=bleached?[.261,.176,.109]:[.137,.075,.037],wood=bleached?[.48,.368,.217]:[.42,.263,.14];
    const grain=Array.from({length:N},(_,i)=>.72+.52*random());
    const rings=[0,.08,.26,.41,.65,.89,1].map((t,k)=>Array.from({length:N},(_,i)=>{
      const theta=i*2*Math.PI/N, rad=r*(1-.39*t)*(.85+.08*random()+.12*grain[i]);
      const h=t*span+(k===6?(random()-.5)*r*2.5:k===0?random()*.52*r:0);
      const rise=rad*Math.cos(theta)+.18*r*Math.sin(t*5);
      return [offset[0]+h*Math.cos(direction)-rise*Math.sin(direction),
        offset[1]+rise*Math.cos(direction)+h*Math.sin(direction),offset[2]+rad*Math.sin(theta)+r*(.64*Math.sin(t*5.8)+.16*Math.sin(t*15))];
    }));
    for(let i=0;i<N;i++){
      const q=(i+1)%N,c=random()<.15?wood:bark;
      for(let k=1;k<rings.length;k++){
        const l=rings[k-1],u=rings[k],tint=tone(k===1&&i%3===0?wood:c,grain[i]*(.86+.23*random()));
        m.face([l[i],l[q],u[q],u[i]],tint,MAT.wood)
          .lastUVs([[.04,k-1],[.09,k-1],[.09,k],[.04,k]]);
      }
    }
    m.face([...rings[0]].reverse(),wood,MAT.wood);
    m.face(rings.at(-1),tone(wood,.84),MAT.wood);
  }
  limb([-len*.5,0,0],0,len,radius);
  limb([-.16*len,0,.46*radius],.56+.57*random(),.19+.21*random(),radius*.48);
  limb([.13*len,0,-.4*radius],2.44,.13+.082*random(),radius*.34);
  // Store the pitch separately from the heading. The local collider
  // follows the long load-bearing portion, clear of the root splinters.
  m.pop();
  m.solid(first,'driftwood',x,y,z,len,1.86*radius,1.86*radius,yaw);
  m.solids.at(-1).push(pitch);
}
export function buildPass(blocks) {
  stormfall(blocks);
  posts.length=0;
  const shingle=rng(6812);
  for(let i=0;i<190;i++){
    const j=6+Math.floor(shingle()*(rio.rows.length-12)),[cx,,w]=rio.rows[j];
    const side=shingle()<.5?-1:1,z=rio.z+j;
    const offset=(.42+.7*shingle())*w;
    for(let k=0;k<4;k++){
      const x=cx+side*offset+(shingle()-.5)*1.1,t=z+(shingle()-.5)*1.24;
      const s=.095+.135*shingle();
      boulder(blocks.at(x,t),shingle,x,groundHeight(x,t)+.018,t,s);
    }
  }
  const rockRand=rng(187);
  let marked=0;
  for(const [x,z,r] of rocks){
    const m=blocks.at(x,z);
    const start=m.count;
    m.push([x,groundHeight(x,z),z],rockRand()*6.28);
    const layer=(y,radius)=>Array.from({length:8},(_,i)=>{
      const a=-i*Math.PI/4,d=r*radius*(.88+rockRand()*.21);
      return [d*Math.cos(a),r*(y+rockRand()*.17),d*Math.sin(a)];
    });
    const flank=layer(-.62,.91),belt=layer(.24,1),cap=layer(.69+rockRand()*.35,.61);
    const shade=tone([.4,.385,.34],.7+rockRand()*.4);
    for(const [lo,hi] of [[flank,belt],[belt,cap]])for(let i=0;i<8;i++){
      const j=(i+1)%8;
      m.face([lo[i],lo[j],hi[j]],shade,MAT.rock);
      m.face([lo[i],hi[j],hi[i]],shade,MAT.rock);
    }
    m.face(cap,shade,MAT.rock);
    // The red ring and white middle that mark a path in these mountains.
    if(++marked%3===0)for(const i of [0,3,5]){
      const [a,b,c]=[belt[i],belt[(i+1)%8],cap[(i+1)%8]].map(p=>new THREE.Vector3(...p));
      const u=b.clone().sub(a).normalize(),n=u.clone().cross(c.clone().sub(a)).normalize(),v=n.clone().cross(u);
      const mid=a.add(b).add(c).multiplyScalar(1/3),size=Math.min(.17,r*.2);
      for(const [q,h,colour] of [[size,.014,[.62,.03,.022]],[size*.55,.022,[.82,.8,.74]]])
        m.face(Array.from({length:14},(_,k)=>mid.clone().addScaledVector(u,q*Math.cos(k*Math.PI/7)).addScaledVector(v,q*Math.sin(k*Math.PI/7)).addScaledVector(n,h)),colour,MAT.paint);
    }
    m.solid(start,'rock',0,.17*r,0,1.78*r,1.46*r,1.78*r);
    m.pop();
  }
  const rand=rng(67513);
  edges(blocks,rand);
  hamlet(blocks,rand);
  const [x,z,rx,rz]=lodge,level=groundHeight(x,z);
  const refuge=blocks.at(x,z);
  house(refuge,rng(38422),{x,y:level-.05,z,w:rx*2,d:rz*2,rot:0,wall:[.6,.57,.49],
    roof:[.42,.17,.09],lime:1,floors:2,style:'gable',age:.61,rich:true});
  // Pair of lanterns and terracotta planters on the front apron.
  const patio=rng(4446);
  for(const side of [-1,1]){
    const px=x+side*6.45,pz=z+rz+1.45;
    lampPost(refuge,px,level-.14,pz);
    posts.push([px,pz,.15]);
    for(const dx of [1.2,3.9]){
      pot(refuge,patio,x+side*dx,level-.035,z+rz+.47,1.46);
      posts.push([x+side*dx,z+rz+.47,.38]);
    }
  }
  refuge.push([x,level,z],0);
  refuge.box(0,-.75,0,rx*2+.19,1.06,rz*2+.17,stone,MAT.stone);
  refuge.rod([5.28,1.1,rz+.12],[5.28,5,rz+1.23],.041,iron,MAT.metal);
  flag(refuge,5.3,3.72,rz+1.02,1.5,MAT.direction);
  refuge.pop();
  // Direction boards, from the shared Croatian sign kit.
  const board=(p,dir,plates,{off=0,...options}={})=>{
    const x=p.x-p.hz*off,z=p.z+p.hx*off,g=groundHeight(x,z),y=Math.min(p.y,Math.max(p.y-.6,g));
    const m=blocks.at(x,z);
    m.push([x,y,z],facing(p,dir));
    signpost(m,plates,{foot:Math.min(0,g-y)-.45,...options});
    m.pop();
  };
  const legs=(p,list,half,r)=>{for(const u of [-half,half])list.push([p.x-p.hz*u,p.z+p.hx*u,r]);};
  const tri={shape:'triangle'};
  for(const [i,s] of junctions.entries()){
    const name=i?'toVillage':'toPass';
    board(roadAt(s-19),1,[[name,1.62,{point:1,k:1.18}]],{off:7.35});
    board(roadAt(s+18),-1,[[name,1.62,{point:-1,k:1.18}]],{off:-6.98});
  }
  // Each stands where neither a crown nor a chevron board hides it from 45 m on.
  const stations=[[84,106,'toPass','toCoast'],[sites.tornanti-55,sites.tornanti-63,'serpentine','serpentine'],
    [sites.panorama-103,sites.panorama-61,'terrace','terrace'],[sites.borgo-103,sites.borgo+117,'village','village'],
    [passLength-79,passLength-64,'toCoast','toVillage']];
  for(const [s,e,on,back] of stations)for(const dir of [1,-1]) {
    const d=dir===1?s:e,name=dir>0?on:back;
    const plates=[[name,1.5,{}]];
    if(name==='serpentine')plates.push(['bends',2.12,tri]);
    board(passAt(d,(room(d)+1.95)*dir),dir,plates);
  }
  // The bura comes over the saddle without warning, so the road gives one.
  for(const dir of [1,-1]){
    const d=sites.summit-dir*230+6;
    board(passAt(d,(room(d)+1.5)*dir),dir,[['wind',1.66,tri],['bura',1.34]]);
    const e=sites.summit-dir*560+(dir<0?6:0);
    board(passAt(e,(room(e)+1.5)*dir),dir,[[dir>0?'rocks':'deer',1.62,tri]]);
    board(passAt(1016+dir*4,(room(1016)+1.1)*dir),dir,[['kmD512-1',.85]]);
    board(passAt(2010+dir*4,(room(2010)+1.1)*dir),dir,[['kmD512-2',.85]]);
  }
  board(passAt(sites.borgo-196,room(sites.borgo-196)+2.2),1,[['honey',.95,{}]]);
  for(const [d,name] of [[120,'start'],[sites.summit,'finish']])
    board({...passAt(d),y:passAt(d).y},1,[[name,5.25,{k:1.2}]],{posts:[-5.15,5.15],foot:-1.1,top:6.35,solid:false});
  for(const [u,v,name,y] of [[-11,-6.07,'square',2.02],[-11,5.92,'olives',2.02],[-39,-16.84,'market',1.9],[39,-16.84,'market',1.9]]){
    const p=site(u,v),m=blocks.at(p.x,p.z);
    legs(p,furniture,.45,.05);
    m.push(xyz(p),facing(p,1));
    signpost(m,[[name,y,{k:1.25,back:false}]],{posts:[-.45,.45],foot:-.65,solid:false,top:y+.3});
    m.push([0,0,-.066],Math.PI);
    signPlate(m,name,0,y,0,{k:1.25,back:false});
    m.pop();m.pop();
  }
  for(const s of gates){
    board(passAt(s-20,6.94),1,[['toPines',1.6,{point:-1,k:1.2}]]);
    const q=passAt(s+18,-6.6);
    legs(q,posts,.75,.065);
    board(q,-1,[['toPines',1.6,{point:1,k:1.2}]],{posts:[-.75,.75],solid:false});
    // The hikers' mark, a white dot in a red ring, makes the entrance
    // visible before the tyre tracks come into view.
    for(const side of [-1,1]){
      const p=passAt(s+side*5,-5.9),m=blocks.at(p.x,p.z);
      m.push([p.x,groundHeight(p.x,p.z),p.z],rot(p));
      m.box(0,-.24,0,.25,1.58,.26,[.125,.061,.024],MAT.wood);
      for(const x of [-1,1])for(const [r,c,d] of [[.105,[.70,.025,.011],.128],[.055,[.93,.92,.88],.131]])
        m.face(Array.from({length:12},(_,i)=>[x*d,1.08+r*Math.sin(i*Math.PI/6),-x*r*Math.cos(i*Math.PI/6)]),c,MAT.paint);
      m.pop();
      posts.push([p.x,p.z,.155]);
    }
  }
  forks.forEach(([x,z,hx,hz],i)=>{
    const p={x,z,hx,hz,y:groundHeight(x,z)};
    legs(p,posts,.6,.065);
    board(p,1,[['toLodge',1.3,{point:i?1:-1,k:1.1}]],{posts:[-.6,.6],solid:false});
  });
  {
    const m=blocks.at(x,z);
    m.push([x,level,z+rz+.36],0);
    signPlate(m,'lodge',0,3.02,0);
    m.pop();
  }
  return new THREE.Group();
}
