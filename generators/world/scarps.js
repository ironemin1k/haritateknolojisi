// Broken beds daylight on the steep side of the Dalmatian foothills. Each
// outcrop runs along the local contour and disappears into the hillside.
import {rng,fbm2,smoothstep} from '../core/math.js';
import {nearValley} from '../road/valle.js';
import {elevation,excluded} from './fields.js';
import {MAT} from './mesher.js';
import {tone,boulder,seat} from './clutter.js';
import {groundHeight} from './land.js';
import {nearPass} from '../road/pass.js';
import {forestMask} from './bosco.js';
import {offRoad} from '../road/path.js';

// West: pale calanchi opposite the arcade. East: grey jointed blocks
// on the long divide. North: darker ledges below the ruined fortress.
const chalk=[.262,.258,.242],dolomite=[.236,.240,.240],shale=[.205,.202,.190];
const sites=[
  [-480,-1301,214,97,74,7.3,13,4.6,9, chalk],
  [-1109,-2042,170,115,65,9.2,14,5.4,8, shale],
  [1710,-1140,538,264,151,14,24,9.1,17,dolomite],
  [2136,-2330,497,232,86,13,15,7.2,12,shale],
  [-777,-2358,575,240,84,12,16,6.7,10, chalk],
  [3124,-1507,160,469,47,12,18,8.4,15,dolomite],
  [-1243,-2260,217,384,39,10,19,6.8,19,dolomite],
  [-441,-2400,198,177,31,8,12,6.1,14,shale],
  [2630,-2420,389,206,52,9,16,6.2,18,dolomite],
  [1798,-2431,235,188,32,11,19,8.3,15,chalk]
];
const ledges=new Map();
const cell=(x,z)=>Math.floor(x/25)+Math.floor(z/25)*1024;
// Bosco owns a second list of trunks used for the woodland paths.
// Reserve the whole rock footprint before planting, including the toe.
function touchesWood(x,z,radius){
  if(x+radius<1292 || x-radius>1590 || z+radius< -283 || z-radius> -53)return false;
  const reach=Math.ceil(radius+1);
  for(let a=-reach;a<=reach;a+=2)for(let b=-reach;b<=reach;b+=2)
    if(forestMask(x+a,z+b)>.01)return true;
  return false;
}
export function exposedRock(x,z,extra=0){
  const id=cell(x,z);
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
    const bucket=ledges.get(id+i*1024+j);
    if(bucket)for(const r of bucket){
      const u=(x-r.x)*r.c-(z-r.z)*r.s,v=(x-r.x)*r.s+(z-r.z)*r.c;
      if(Math.abs(u)<r.w+extra && Math.abs(v)<r.d+extra)return true;
    }
  }
  return false;
}

function scarp(blocks,rand,x,z,angle,w,d,lift,tint,bed=elevation){
  const y=bed(x,z),s=Math.sin(angle),c=Math.cos(angle);
  const m=blocks.at(x,z).push([x,y,z],angle),first=m.count;
  // Corners are shared by neighbouring beds. A torn front lip and
  // staggered cross joints produce independent sun and shadow silhouettes.
  const polygon=[[-.98,-.26],[-.59,-.92],[.47,-.89],[.97,-.56],[1,.42],
    [.76,.83],[.31,.98],[.08,.79],[-.32,.91],[-.77,.7],[-1,.22]];
  const lean=rand()*.57-.285,fall=rand()*.39-.195;
  let bottom=-lift;
  for(const p of polygon){
    p[0]*=w*(.84+rand()*.21);
    p[1]*=d*(.83+rand()*.31);
    p[2]=rand()*.71-.355;
    bottom=Math.min(bottom,bed(x+c*p[0]+s*p[1],z-s*p[0]+c*p[1])-y-2.5);
  }
  const ring=(h,r,ragged)=>polygon.map(([u,v,n])=>[
    u*(r+.34*n*ragged)+lean*h,h+u*fall-v*.35+n*lift*ragged,
    v*r-(.25*h)+d*ragged*(rand()-.5)*.36]);
  let p=ring(bottom,1.12,0);
  const next=(q,col)=>{
    for(let j=0;j<p.length;j++){
      const k=(j+1)%p.length;
      const local=tone(col,.64+rand()*.53);
      m.face([p[j],q[j],p[k]],tone(local,.76+.36*rand()),MAT.rock);
      m.face([p[k],q[j],q[k]],local,MAT.rock);
    }
    p=q;
  };
  // A fractured wedge with a buried heel and a ragged, receding crest.
  // Keep bedding in the material, never as repeated geometric courses.
  next(ring(-lift*.48,1.13,.41),tone(tint,.71));
  next(ring(lift*.13,.93,.86),tint);
  const shoulder=.5+rand()*.38;
  next(ring(lift*shoulder,.43+rand()*.32,1.26),tone(tint,1.07));
  const tip=[lean*lift+.44*w*(rand()-.5),lift*(.91+.44*rand()),-.45*d];
  for(let j=0;j<p.length;j++)m.face([p[(j+1)%p.length],p[j],tip],tone(tint,.78+rand()*.28),MAT.rock);
  m.solid(first,'rock',0,(lift*.87+bottom)*.5,-.11*d,1.46*w,lift*.87-bottom,1.42*d);
  m.pop();
  const key=cell(x,z);
  if(!ledges.has(key))ledges.set(key,[]);
  ledges.get(key).push({x,z,c,s,w,d});
  // Thin aprons below some ledges. The car can still follow the
  // unbroken grass strips between the rock groups.
  const stones=Math.floor(rand()*5);
  for(let j=0;j<stones;j++){
    const u=(rand()-.5)*2.4*w,v=d*(1.07+rand()*1.14);
    const a=x+c*u+s*v,b=z-s*u+c*v;
    const r=.56+rand()**2*2.65;
    if(excluded(a,b,3) || (nearValley(a,b)?.d??100)<25)continue;
    if(bed===groundHeight && ((nearPass(a,b)?.d??50)<10 || touchesWood(a,b,r+1) || offRoad(a,b)<13))continue;
    boulder(m,rand,a,seat(bed,a,b,r),b,r);
  }
}

// Locate ridge markers on the finished collision mesh. The west summit
// has an iron cross anchored in rough masonry. The east cairn has a pair
// of faded white and red hiking blazes. Both leave a flat arrival side.
function summit(blocks,cx,cz,iron){
  let score=-Infinity,x,z,y;
  for(let i=cx-134;i<=cx+134;i+=4)for(let j=cz-104;j<=cz+104;j+=4){
    if(excluded(i,j,7)||exposedRock(i,j,6)||(nearValley(i,j)?.d??140)<85)continue;
    const top=elevation(i,j);
    const grade=Math.max(...[[4,0],[-4,0],[0,4],[0,-4]].map(([u,v])=>Math.abs(elevation(i+u,j+v)-top)));
    const merit=top-11*grade;
    if(merit>score){score=merit;x=i;z=j;y=top;}
  }
  if(!Number.isFinite(y))throw Error('No stable summit');
  const m=blocks.at(x,z).push([x,y,z],iron?.39:-.51),first=m.count,r=rng(iron?461:311);
  const rock=[.27,.268,.255],metal=[.06,.039,.023];
  const n=iron?5:12;
  for(let i=0;i<n;i++){
    const radius=(iron?.97:1.33)*(1-.83*i/n);
    const count=3+Math.floor(radius*6);
    for(let j=0;j<count;j++){
      const a=6.283*(j+i*.364)/count;
      m.push([Math.sin(a)*radius*.73,.194*i-.069,Math.cos(a)*radius*.73],a+(r()-.5)*.32);
      const width=5.43*radius/count,depth=radius*(.51+.17*r()),h=.209+.055*r();
      const corners=[[-.46,-.29],[-.28,-.51],[.35,-.47],[.5,-.2],[.43,.31],[.16,.5],[-.31,.48],[-.5,.2]];
      const low=corners.map(([u,v])=>[u*width,-.047,v*depth]);
      const high=corners.map(([u,v])=>[u*width*(.79+.28*r()),h-.024*r(),v*depth*(.81+.24*r())]);
      const pigment=tone(rock,.56+.75*r());
      for(let k=0;k<low.length;k++){
        const next=(k+1)%low.length;
        m.face([low[k],high[k],high[next],low[next]],tone(pigment,.83+.31*r()),MAT.rock);
      }
      m.face(high.reverse(),pigment,MAT.rock);
      m.pop();
    }
    m.box(0,i*.194-.083,0,radius,.211,radius,tone(rock,.78),MAT.rubble);
  }
  if(iron){
    m.box(0,.38,0,.156,4.77,.173,metal,MAT.metal);
    m.box(0,3.92,0,2.46,.15,.16,metal,MAT.metal,{bottom:true});
    for(const s of [-1,1]){
      m.rod([.79*s,.35,0],[0,1.89,0],.062,metal,MAT.metal);
      m.rod([.54*s,3.98,0],[0,3.36,0],.052,metal,MAT.metal);
      m.box(0,3.81,.087*s,.37,.37,.03,[.13,.081,.035],MAT.metal);
    }
  }else{
    m.box(0,1.14,.67,.36,.18,.14,rock,MAT.rock);
    m.box(0,1.15,.741,.33,.16,.025,[.67,.62,.53],MAT.paint);
    m.box(0,1.2,.757,.31,.064,.012,[.48,.024,.012],MAT.paint);
  }
  m.solid(first,'rock',0,iron?2.26:.94,0,iron?1.28:1.74,iron?5.54:2.64,iron?1.28:1.74);
  m.pop();
  const key=cell(x,z);
  if(!ledges.has(key))ledges.set(key,[]);
  ledges.get(key).push({x,z,c:1,s:0,w:5.7,d:5.7});
  console.log('[summit]',x,y,z);
}

export function buildScarps(blocks){
  ledges.clear();
  for(const [cx,cz,rx,rz,count,radius,length,depth,height,palette] of sites){
    const r=rng(37281+cx+cz);
    let placed=0;
    for(let i=0;i<12*count && placed<count;i++){
      const x=cx+(r()-.5)*2*rx,z=cz+(r()-.5)*2*rz;
      if(x< -1520||x>3320||z< -2690 || Math.abs(x+450)<23 && Math.abs(z+1130)<144)continue;
      const y=elevation(x,z);
      if(y<175 || excluded(x,z,radius+4) || exposedRock(x,z,radius*.54) ||
          (nearValley(x,z)?.d??100)<54 || Math.hypot(x+960,z+1156)<58)continue;
      const dx=elevation(x-4,z)-elevation(x+4,z),dz=elevation(x,z-4)-elevation(x,z+4);
      const grade=Math.hypot(dx,dz)/8;
      if(grade<.35 || Math.abs(y-elevation(x+4,z+4))>8)continue;
      const fault=fbm2(x*.023+z*.006,z*.015+y*.024,3);
      if(fault<.446)continue;
      const extent=.38+.37*r()+.32*smoothstep(.34,.91,grade);
      const turn=Math.atan2(dx,dz)+(r()-.5)*.49;
      const w=(.49+.29*r())*length*extent,d=.54*depth*extent;
      const lift=(.12+.49*r()**1.5)*height*extent;
      scarp(blocks,r,x,z,turn,w,d,lift,tone(palette,.74+.56*fault));
      placed++;
    }
    console.log('[strata]',cx,cz,placed);
  }
  summit(blocks,-1020,-2508,true);
  summit(blocks,2307,-2507,false);
  // Road cuts near Serra, and the exposed seaward escarpments. Always
  // build against their own fine mesh. The valley survey ends at z=-325.
  const r=rng(76102);
  const ranges=[
    [1286,-115,31,22,52,6.2,dolomite],[1252,-148,43,22,29,5.7,shale],
    [1172,141,21,51,24,5.1,chalk],[1399,254,47,42,25,3.8,shale],
    [835,38,118,91,47,7.1,dolomite],[1136,235,102,107,45,6.8,chalk],
    [487,52,42,71,21,5.1,shale],[-301,3,84,131,33,7.4,chalk]
  ];
  for(const [cx,cz,rx,rz,count,scale,col] of ranges){
    let placed=0;
    for(let t=0;t<count*11&&placed<count;t++){
      const x=cx+(r()-.5)*2*rx,z=cz+(r()-.5)*2*rz;
      const y=groundHeight(x,z),p=nearPass(x,z);
      if(y<9 || forestMask(x,z)>.01 || (nearValley(x,z)?.d??99)<45 ||
         offRoad(x,z)<17 || (p && p.d<13) || exposedRock(x,z,.9))continue;
      const dx=groundHeight(x-2,z)-groundHeight(x+2,z);
      const dz=groundHeight(x,z-2)-groundHeight(x,z+2);
      const grade=Math.hypot(dx,dz)/4;
      if(grade<.53||grade>3.7)continue;
      const w=scale*(.39+.74*r()),d=scale*(.28+.21*r());
      const rise=scale*(.31+r()*.73);
      if(p && p.d<9+w || offRoad(x,z)<12+w || touchesWood(x,z,Math.hypot(w,d)+1.5))continue;
      scarp(blocks,r,x,z,Math.atan2(dx,dz)+.47*(r()-.5),w,d,rise,tone(col,.79+.59*r()),groundHeight);
      placed++;
    }
    console.log('[cuts]',cx,cz,placed);
  }
}
