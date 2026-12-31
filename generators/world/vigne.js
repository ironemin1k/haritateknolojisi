// OPG Pod lukovima, facing the open grove below the chapel.
import {rng,lerp} from '../core/math.js';
import {vines,villa} from './vigne-layout.js';
import {elevation} from './fields.js';
import {MAT} from './mesher.js';
import {signPlate,signSize} from './znakovi.js';
import {tone} from './clutter.js';

const terra=[.47,.165,.075],lime=[.565,.54,.47],stone=[.47,.445,.385];
const wall=MAT.limestone??MAT.ashlar;
const nut=[.081,.039,.019],cream=[.64,.615,.545],iron=[.016,.021,.021];
const wash=[.045,.125,.075],shade=[.015,.013,.012];

function board(m,x,y,z,w){
  const k=w/signSize('vineyard')[0];
  signPlate(m,'vineyard',x,y+.05,z+.052,{k});
}

function windowBay(m,x,y,z,color){
  m.box(x,y-.15,z,1.42,.16,.36,cream,MAT.dressed);
  m.box(x,y+1.69,z,1.32,.21,.26,stone,MAT.dressed);
  m.box(x,y,z,1.07,1.7,.066,shade,MAT.wood);
  for(const side of [-1,1]){
    m.plate(x+side*.249,y+.09,z+.041,.44,1.53,[.037,.054,.059],MAT.glass);
    const folded=Math.sin(1.37*x+2.12*y);
    const turn=folded<-.71?Math.PI:folded>.52?(side<0?.76:1.29):.12;
    m.push([x+side*.551,0,z+.098],-side*turn);
    const u=side*.267;
    m.box(u,y,0,.535,1.68,.071,color,MAT.wood);
    m.plate(u,y,.043,.526,1.66,color,MAT.shutter)
      .lastUVs([[0,0],[1,0],[1,1.66],[0,1.66]]);
    m.plate(u,y,-.043,.526,1.66,color,MAT.shutter)
      .lastUVs([[0,0],[1,0],[1,1.66],[0,1.66]]);
    for(const h of [.25,1.42])m.box(u-.21*side,y+h,.063,.17,.049,.036,iron,MAT.metal);
    m.pop();
  }
  m.box(x,y+.82,z+.05,1,.066,.093,nut,MAT.wood);
}

function roof(m,w,d,h,peak){
  const a=w*.5+.56,b=d*.5+.61,r=Math.max(.15,a-b*.89);
  for(const side of [-1,1]){
    const p=[-a,h,b*side],q=[a,h,b*side],u=[r,h+peak,0],v=[-r,h+peak,0];
    const end=[side*r,h+peak,0];
    m.face(side>0?[p,q,u,v]:[q,p,v,u],terra,MAT.tile);
    m.face([[a*side,h,b*side],[a*side,h,-b*side],end],tone(terra,.83),MAT.tile);
    m.box(0,h-.19,b*side,w+1.14,.19,.23,nut,MAT.wood,{bottom:true});
    m.box(a*side,h-.17,0,.16,.17,d+1.12,nut,MAT.wood,{bottom:true});
    for(const t of [-1,1])m.rod([a*side,h+.02,b*t],end,.17,tone(terra,1.19),MAT.dressed);
    for(let x=-w*.5;x<w*.5;x+=.64)m.box(x,h-.31,side*(b-.43),.134,.19,.73,nut,MAT.wood);
  }
  m.rod([-r,h+peak,0],[r,h+peak,0],.21,tone(terra,1.28),MAT.dressed);
}

function house(m,r,x,z,w,d,h,paint,loft=false){
  m.push([x,0,z]);
  const first=m.count;
  m.box(0,-2,0,w,h+2,d,paint,loft?MAT.rubble:wall);
  m.box(0,-2,0,w+.26,2.68,d+.25,stone,MAT.rubble);
  m.box(0,h-.39,0,w+.39,.4,d+.42,cream,MAT.ashlar);
  const N=loft?2:w>15?5:3;
  for(const side of [-1,1]){
    m.push([0,0,0],side===1?0:Math.PI);
    const front=d*.5;
    if(!loft){
      for(let j=0;j<N;j++){
        const u=(j-(N-1)/2)*w/N;
        windowBay(m,u,h-2.79,front,tone(wash,.67+r()*.56));
        if(j!==Math.floor(N/2))windowBay(m,u,1.24,front,side===1?wash:nut);
      }
      for(const s of [-1,1]){
        m.box(s*.738,0,front+.04,1.45,3.07,.11,tone(nut,.86),MAT.wood);
        for(let j=0;j<6;j++)m.box(s*(.13+j*.24),0,front+.114,.232,2.98,.036,tone(nut,.77+r()*.6),MAT.wood);
        for(const y of [.27,1.27,2.58])m.box(s*.76,y,front+.15,1.41,.081,.04,iron,MAT.metal);
        m.box(s*1.55,0,front+.04,.24,3.07,.31,cream,MAT.dressed);
      }
      m.box(0,3.,front,3.65,.36,.49,cream,MAT.ashlar);
    }
    m.pop();
  }
  for(const side of [-1,1]){
    m.push([0,0,0],side*Math.PI*.5);
    windowBay(m,0,h-2.81,w*.5,wash);
    if(!loft)windowBay(m,0,1.28,w*.5,nut);
    m.pop();
  }
  if(loft){
    m.box(0,h-3.33,0,w+.42,.24,d+.46,stone,MAT.ashlar);
    for(const sign of [-1,1])for(const lateral of [-1,1]){
      m.box(lateral*1.1,h-2.92,sign*d*.5,.92,1.89,.12,shade,MAT.wood);
      m.box(lateral*1.1,h-2.96,sign*d*.5,1.22,.16,.46,cream,MAT.dressed);
      for(let k=0;k<3;k++)m.box(lateral*1.1+.264*(k-1),h-2.92,sign*(d*.5+.06),.078,1.91,.16,terra,MAT.dressed);
    }
  }
  roof(m,w,d,h,loft?1.68:2.13);
  m.solid(first,'tower',0,(h-1)*.5,0,w+.21,h+3,d+.21);
  m.pop();
}

function loggia(m){
  // Four walk-through arch openings cast real shadows on the facade.
  for(let i=-2;i<=2;i++){
    const k=m.count,u=i*3.97;
    m.box(u,-1,8.84,.62,3.43,.72,stone,MAT.ashlar);
    m.box(u,.02,8.84,.84,.41,.94,cream,MAT.ashlar);
    m.box(u,2.13,8.84,.81,.26,.94,cream,MAT.dressed);
    m.solid(k,'tower',u,.69,8.84,.7,3.45,.84);
    if(i===2)continue;
    const x=u+1.985;
    const p=(t,v,z)=>[x+(1.695+v)*Math.cos(t),2.38+(1.18+v)*Math.sin(t),z];
    for(let j=0;j<15;j++){
      const a=j*Math.PI/15,b=(j+1)*Math.PI/15;
      m.face([p(a,0,9.19),p(b,0,9.19),[x+1.695*Math.cos(b),4.13,9.19],[x+1.695*Math.cos(a),4.13,9.19]],lime,MAT.ashlar);
      m.face([p(a,0,9.24),p(b,0,9.24),p(b,.249,9.24),p(a,.249,9.24)],tone(cream,j%3?.93:.8),MAT.dressed);
      m.face([p(a,0,9.24),p(a,0,8.49),p(b,0,8.49),p(b,0,9.24)],stone,MAT.ashlar);
    }
    m.box(u,2.36,8.83,.59,1.78,.72,lime,MAT.ashlar);
  }
  m.box(7.94,2.36,8.83,.59,1.78,.72,lime,MAT.ashlar);
  m.box(0,4.09,7.14,17.39,.17,4.92,nut,MAT.wood,{bottom:true});
  m.face([[-8.78,4.26,9.61],[8.78,4.26,9.61],[8.78,4.93,4.9],[-8.78,4.93,4.9]],terra,MAT.tile);
  m.box(0,4.17,9.61,17.69,.156,.19,terra,MAT.dressed);
  board(m,-6.03,3.41,9.41,2.87);
  // Flagstones terminate in a worn, slightly staggered lip facing the road.
  for(let i=0;i<9;i++){
    const size=16.78/(i%2?21:22),z=5.31+i*.609;
    for(let j=0;j<(i%2?21:22);j++){
      const worn=Math.sin(i*59+j*37);
      const x=-8.39+size*(j+.5);
      m.box(x,-.14,z,size-.009,.226+.011*worn,.601,
        tone(stone,.59+.21*worn),MAT.dressed);
    }
  }
}

function creepers(m,r){
  // Individual tendrils run up the end columns and follow the eaves.
  for(const [u,side,reach] of [[-7.96,1,2.72],[7.91,-1,5.04],[3.98,-1,1.73]]){
    let prev=[u,0,9.37];
    for(let j=0;j<43;j++){
      const f=j/42,t=Math.max(0,f-.51)/.49;
      const x=u+t*side*reach+.11*Math.sin(15*f),y=Math.min(4.13,7.9*f)-.17*Math.sin(11.*t);
      const p=[x,y,9.4+.11*Math.sin(j*.66)];
      m.rod(prev,p,.042,nut,MAT.wood);prev=p;
      const count=j<10?1:3+Math.floor(3*r());
      for(let k=0;k<count;k++){
        const w=.09+r()*.23,a=x+(r()-.5)*.47,b=y+.24*r()-.15*k,d=9.48+r()*.32;
        const tint=r()<.084?[.39,.065,.079]:tone([.056,.105,.021],.74+.72*r());
        m.face([[a-w,b,d],[a+w,b+.17,d-.15],[a+w*.83,b+.49,d+.07],[a-w*.73,b+.36,d+.19]],tint,MAT.leaf);
      }
    }
  }
  for(const u of [-8,0,4]){
    m.box(u,5.1,5.39,1.61,.33,.43,tone(terra,1.12),MAT.dressed);
    for(let j=0;j<29;j++){
      const x=u+(r()-.5)*1.47,y=5.27+r()*.34,z=5.5+.27*r();
      m.face([[x-.16,y,z],[x+.18,y-.08,z],[x+.13,y+.36,z-.08],[x-.18,y+.31,z-.05]],
        j%3?tone([.039,.117,.028],.7+.64*r()):u===4?[.53,.37,.22]:[.45,.028,.041],MAT.leaf);
    }
  }
}

function estate(blocks,r){
  const {x,z}=villa,y=elevation(x,z);
  const m=blocks.at(x,z).push([x,y,z]);
  m.setWear(.67,8.46);
  house(m,r,0,0,20,10.24,8.31,lime);
  house(m,r,12.6,-2.74,5.53,6.25,12.89,stone,true);
  house(m,r,-12.2,-3.3,9.11,8.04,6.39,[.53,.505,.435]);
  loggia(m);
  creepers(m,r);
  for(const u of [-7.46,4.79]){
    m.box(u,8.59,1.05,.76,2.91,.79,stone,MAT.ashlar);
    m.box(u,11.32,1.05,1.04,.17,1.03,terra,MAT.dressed);
    for(const s of [-1,1])m.box(u+.29*s,11.48,1.05,.14,.33,.69,terra,MAT.ashlar);
    m.box(u,11.81,1.05,1.13,.12,1.11,terra,MAT.tile);
  }
  for(const [u,vv,scale] of [[-8.91,10.18,.89],[-8.1,10.4,.55],[-3.66,10.22,.67],[6.72,9.89,1.07],[7.64,10.18,.61]]){
    const start=m.count;
    m.push([u,0,vv],0,scale);
    m.lathe(0,0,[[.27,-.18],[.45,.7],[.44,.81],[.5,.846],[.48,.91]],12,tone(terra,.68+.7*r()),MAT.dressed);
    m.lathe(0,0,[[.48,.91],[0,.91]],12,nut,MAT.dressed);
    for(let j=0;j<14;j++){
      const a=r()*6.28,d=.51*r(),v=Math.cos(a)*d,w=Math.sin(a)*d;
      const h=.95+r()*.46;
      m.face([[v-.25,.81,w],[v+.23,.76,w],[v+.22,h,w+.21],[v-.21,h+.12,w+.11]],j%4?[.07,.115,.022]:[.58,.028,.041],MAT.leaf);
    }
    m.pop();
    m.solid(start,'pot',u,.44*scale,vv,.83*scale,scale,.83*scale);
  }
  m.pop();
}
function rowMasts(blocks,row,r){
  const m=blocks.at(row[0].x,row[0].z);
  const colour=tone(r()<.5?[.079,.114,.023]:[.117,.137,.027],.66+r()*.53);
  for(let j=0;j<row.length;j++){
    const a=row[j],y=elevation(a.x,a.z);
    const first=m.count,edge=j===0||j+1===row.length,diameter=edge?.122:.079;
    m.box(a.x,y-.25,a.z,diameter,2.01+(.13*r()),diameter,tone(nut,1+r()),MAT.wood);
    // Free-standing trellis supports. These have no rigid roadside
    // fence panel or rail fasteners. The vines grow from their own roots.
    m.solid(first,'vinepost',a.x,y+.8,a.z,diameter,2.08,diameter);
    if(!j)continue;
    const b=row[j-1],yb=elevation(b.x,b.z);
    const dx=b.x-a.x,dz=b.z-a.z,len=Math.hypot(dx,dz);
    const p=(t,h,u=0)=>[a.x+dx*t-u*dz/len,lerp(y,yb,t)+h,a.z+dz*t+u*dx/len];
    for(const wire of [.71,1.53])m.rod(p(0,wire),p(1,wire),.014,iron,MAT.metal);
    for(let k=0;k<3;k++){
      const t=(k+.11+.52*r())/3;
      if(r()<.046)continue;
      const stem=p(t,.72,.078);
      m.rod(p(t-.037,-.12),stem,.057,nut,MAT.wood);
      m.rod(stem,p(t+.21,1.14,.04),.042,nut,MAT.wood);
      const high=1.22+.66*r(),leaf=tone(colour,.74+.58*r());
      for(const side of [-1,1]){
        const w=side*(.23+.13*r());
        m.face([p(t-.19,.52,w),p(t+.23,.61,w),p(t+.17,high+.16*r(),.42*w),p(t-.15,high,w)],leaf,MAT.leaf);
        m.face([p(t-.13,.75,w),p(t+.12,.62,w),p(t+.19,high-.16,-w),p(t-.14,high+.24*r(),-.59*w)],tone(leaf,1.23),MAT.leaf);
      }
      m.face([p(t-.13,high-.23,-.36),p(t+.23,high,.11),p(t+.13,high+.13,.41),p(t-.18,high-.21,.23)],tone(leaf,1.24),MAT.leaf);
      if(r()<.36){
        const side=r()<.5?1:-1;
        const [x,h,z]=p(t,.67+.21*r(),.31*side);
        m.lathe(x,z,[[.018,h-.12],[.083,h+.036],[.039,h+.091]],5,[.052,.019,.033],MAT.paint);
      }
    }
  }
}

export function buildVigne(blocks){
  const r=rng(963118);
  estate(blocks,r);
  for(const row of vines)rowMasts(blocks,row,r);
  for(const [x,z,yaw] of [[-918.4,-1210,-.61],[-799,-1186,.76]]){
    const m=blocks.at(x,z).push([x,elevation(x,z),z],yaw),first=m.count;
    m.box(0,-.42,0,.173,2.84,.17,nut,MAT.wood);
    const plate=m.count;
    board(m,0,1.37,.124,3.26);
    m.solid(first,'sign',0,.92,0,.17,2.57,.17);
    m.solids.at(-1).push([['post',0,plate-first],['plate',plate-first,m.count-plate]]);
    m.pop();
  }
  console.log('[vigne]',vines.length,'terraced rows',vines.reduce((n,row)=>n+row.length,0),'posts');
}
