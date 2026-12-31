// Harvest equipment is part of the farm it belongs to. All measurements in m,
// nose along +X. The cutter has a separate contact from the combine body.
import {Matrix4,Vector3} from 'three/webgpu';
import {MAT} from './mesher.js';
import {equipment,parcels,plots,point,channel,elevation} from './fields.js';
import {rng,lerp,clamp} from '../core/math.js';
import {tone} from './clutter.js';
import {signpost,facing} from './znakovi.js';
import {pocket} from './loza.js';
import {valleyAt,nearValley,bridge,bridgeHalf,length} from '../road/valle.js';
import {trackDistance} from '../road/tracks.js';
const dark=[.029,.032,.032], tyre=[.015,.014,.013],tread=[.032,.029,.025];
const red=[.54,.039,.014],yellow=[.93,.48,.028],ivory=[.72,.68,.51];
const steel=[.24,.235,.20],glass=[.057,.12,.142],amber=[1,.25,.006];
const P=MAT.paint,M=MAT.metal,full={bottom:true};
const axial=new Matrix4().makeRotationX(Math.PI/2);
const pair=[-1,1],TAU=Math.PI*2;
function across(m,x,y,z,profile,n,c,mat){
  m.push([x,y,z]);
  m.matrix.multiply(axial);
  m.lathe(0,0,profile,n,c,mat);
  m.pop();
}
function wheels(m,x,r,width,track){
  const h=r-.034,b=width*.5;
  across(m,x,h,0,[[.11,-track],[.11,track]],10,dark,M);
  for(const side of pair){
    const z=side*track;
    across(m,x,h,z,[[r*.48,-b],[r*.78,-b],[r*.95,-b*.74],[r*.95,b*.74],[r*.78,b],[r*.48,b]],24,tyre,P);
    across(m,x,h,z,[[0,-b],[r*.4,-b],[r*.53,-b*1.06],[r*.53,b*1.06],[r*.4,b],[0,b]],16,ivory,M);
    across(m,x,h,z,[[0,-b-.066],[r*.206,-b-.066],[r*.206,b+.066],[0,b+.066]],12,steel,M);
    for(let i=0;i<18;i++){
      const a=i*Math.PI/9;
      for(const s of pair){
        m.rod([x+r*.952*Math.cos(a),h+r*.952*Math.sin(a),z],
              [x+r*.952*Math.cos(a+.17),h+r*.952*Math.sin(a+.17),z+s*b*.89],r*.087,tread,P);
      }
      if(!(i%3))m.box(x+r*.29*Math.cos(a),h+r*.29*Math.sin(a)-.024,z+side*b,.044,.048,.067,dark,M);
    }
  }
}
function cab(m,x,y,w,d,col) {
  m.push([x,y,0]);
  m.box(0,0,0,2*w,.19,2*d,col,P,full);
  m.box(0,.19,0,2*w-.04,1.18,2*d-.04,glass,MAT.glass);
  m.box(0,1.37,0,2*w+.15,.063,2*d+.16,dark,P,full);
  m.box(-.025,1.43,0,2*w+.19,.113,2*d+.19,ivory,P);
  for(const s of pair){
    for(const e of pair)m.box(s*(w-.035),.16,e*(d-.04),.09,1.23,.089,dark,P);
    m.box(-w*.33,.18,s*d,.043,1.2,.031,dark,P);
    m.rod([w,1.32,s*d],[w+.05,1.26,s*(d+.32)],.034,dark,P);
    m.box(w+.05,1.05,s*(d+.32),.07,.25,.15,dark,P);
    m.box(w+.07,1.41,s*(d-.18),.09,.097,.19,[.85,.81,.6],M);
    m.box(-w-.012,.09,s*(d-.14),.095,.1,.18,red,P);
  }
  m.rod([w,.2,0],[w,.99,-d*.56],.026,dark,P);
  m.lathe(-w+.16,d-.12,[[.052,1.54],[.052,1.63],[.085,1.64],[.07,1.78],[0,1.79]],10,k=>k<2?dark:amber,P);
  m.pop();
}
function tractor(m,col){
  const first=m.count;
  wheels(m,-1.28,.917,.55,.91);
  wheels(m,1.25,.604,.412,.915);
  m.box(-.14,.46,0,3.95,.45,1.04,dark,P,full);
  m.box(-.93,.83,0,1.53,.54,1.29,col,P);
  m.box(1,.85,0,2.03,.84,1.08,col,P,full);
  m.box(.95,1.68,0,1.96,.074,.98,col,P);
  m.box(2.019,.91,0,.042,.65,.94,dark,M);
  for(let i=0;i<9;i++)m.box(2.043,.94+i*.063,0,.018,.017,.84,steel,M);
  m.box(2.14,.51,0,.54,.34,1.01,steel,M,full);
  m.box(-2.13,.47,0,.67,.16,.38,steel,M);
  for(const s of pair){
    m.box(2.06,1.41,s*.34,.046,.14,.24,ivory,M);
    m.box(-1.28,1.82,s*.937,1.42,.093,.584,col,P,full);
    m.box(.946,1.337,s*.545,1.87,.073,.026,ivory,P);
    for(let i=0;i<9;i++)m.box(1.762-.054*i,.97,s*.546,.029,.31,.026,dark,P);
    for(let i=0;i<3;i++)m.box(.021,.37+.29*i,s*(.95-.08*i),.557,.06,.38,steel,M,full);
    m.rod([-.17,.4,s*.98],[-.17,1.34,s*.68],.068,dark,M);
    m.rod([-1.44,.83,s*.38],[-2.23,.5,s*.31],.078,dark,M);
  }
  cab(m,-.81,1.355,.779,.72,col);
  m.lathe(.26,-.596,[[.071,.86],[.071,1.6],[.109,1.64],[.109,2.29],[.065,2.35],[.065,2.98],[0,2.98]],10,dark,M);
  m.solid(first,'implement',.09,1.43,0,4.52,2.9,2.24);
}
function combine(m){
  let first=m.count;
  wheels(m,1.42,.98,.657,1.28);
  wheels(m,-2.43,.657,.45,1.14);
  m.box(-.25,.64,0,6.27,.87,1.97,dark,P,full);
  m.box(-1.085,1.37,0,4.94,1.679,2.657,yellow,P,full);
  m.box(-1.075,3.04,0,4.77,.179,2.532,ivory,P);
  m.box(-.304,3.2,0,2.84,.374,2.48,steel,M);
  for(const s of pair){
    m.box(-.3,3.53,s*1.251,3.08,.427,.094,dark,P);
    m.box(-.306+s*1.5,3.53,0,.096,.427,2.42,dark,P);
    m.box(-1.07,2.072,s*1.331,4.96,.226,.033,dark,P);
    for(let i=0;i<16;i++)m.box(-3.386+.078*i,2.45,s*1.331,.035,.44,.033,dark,M);
    m.rod([.97,2.32,s*1.34],[1.35,3.46,s*1.34],.045,ivory,M);
    m.box(1.58,1.976,s*1.377,1.805,.087,.48,yellow,M,full);
  }
  m.rod([.4,2.79,-1.47],[-4.452,3.44,-1.47],.34,yellow,P);
  m.rod([-4.4,3.44,-1.47],[-4.595,2.89,-1.47],.355,dark,P);
  for(const x of [.876,1.53])m.rod([x,.378,1.735],[x,2.82,1.63],.056,yellow,M);
  for(let i=0;i<7;i++)m.box(1.2,.386+i*.289,1.68,.664,.048,.19,steel,M,full);
  cab(m,2.183,2.055,.932,1.176,yellow);
  m.rod([1.25,1.05,0],[3.526,.648,0],1.055,steel,M);
  m.solid(first,'implement',-.23,1.922,0,6.64,3.79,3.137);
  first=m.count;
  m.box(4.53,.239,0,2.09,.139,6.82,yellow,P,full);
  m.box(3.57,.37,0,.16,.785,6.8,yellow,P);
  across(m,4,.71,0,[[.33,-3.3],[.33,3.3]],16,steel,M);
  across(m,4.91,1.06,0,[[.1,-3.41],[.1,3.41]],10,dark,M);
  for(const s of pair){
    m.box(4.184,.337,3.337*s,1.597,.59,.167,yellow,P);
    m.rod([3.52,.79,3.337*s],[4.94,1.07,3.337*s],.142,yellow,M);
    m.rod([4.73,.66,3.337*s],[5.91,.35,3.337*s],.134,red,P);
  }
  for(let i=0;i<6;i++){
    const x=4.91+.62*Math.cos(i*Math.PI/3),y=1.06+.62*Math.sin(i*Math.PI/3);
    for(const z of [-3.23,-1.65,0,1.65,3.23])m.rod([4.91,1.06,z],[x,y,z],.048,dark,M);
    m.rod([x,y,-3.28],[x,y,3.28],.057,dark,M);
    for(let k=-15;k<=15;k++)m.rod([x,y,k*.21],[x+.03,y-.182,k*.21],.016,steel,M);
  }
  m.solid(first,'implement',4.57,.951,0,2.245,1.45,6.82);
}
function bale(m){
  const first=m.count;
  const straw=[.56,.40,.17],edge=[.44,.29,.11];
  const profile=[[0,-.67],[.222,-.674],[.232,-.666],[.536,-.667],[.55,-.674],[.719,-.663],[.77,-.6],[.77,.6]];
  across(m,0,.685,0,[...profile,...profile.slice(0,-2).reverse().map(([r,y])=>[r,-y])],20,
    k=>[1,3,5,7,9,11].includes(k)?edge:straw,MAT.cloth);
  for(const z of [-.416,.416])across(m,0,.685,0,[[.776,z-.012],[.776,z+.012]],20,ivory,MAT.cloth);
  m.solid(first,'bale',0,.699,0,1.45,1.458,1.32);
}
// The country behind Biokovo: walls of field stone laid dry, heaps cleared
// from the red earth, round huts, bush vines in walled pockets.
const lime=[.52,.50,.445],hollow=[.017,.015,.012];
/** What already stands here, so that no wall runs through a post, a house or a gate. */
function standing(blocks){
  const cells=new Map(),key=(x,z)=>Math.floor(x/8)*4096+Math.floor(z/8);
  for(const m of blocks.cells.values())for(const q of m.solids){
    const reach=Math.hypot(q[7],q[9]),k=key(q[3],q[5]);
    if(!cells.has(k))cells.set(k,[]);
    cells.get(k).push([q[3],q[5],Math.min(6,reach)]);
  }
  return (x,z,pad)=>{
    for(let a=-1;a<=1;a++)for(let b=-1;b<=1;b++)
      for(const [u,v,reach] of cells.get(key(x+8*a,z+8*b))??[])if(Math.hypot(u-x,v-z)<reach+pad)return false;
    return true;
  };
}
const looseStone=MAT.fieldstone??MAT.stone;
/**
 * One field stone: an uneven pillow. `x` runs along the course, `z` out of the wall, `tilt` leans its face down the slope.
 * Eight shared corners and a crown, with normals that round it off.
 */
function pillow(m,r,[x,y,z],turn,[w,h,d],c,tilt=0){
  h=Math.min(h,.62*w,.62*d);
  const ct=Math.cos(tilt),st=Math.sin(tilt),cy=Math.cos(turn),sy=Math.sin(turn),first=m.count;
  const put=(a,b,e,na,nb,ne,k)=>{
    const v=b*ct-e*st,u=b*st+e*ct,nv=nb*ct-ne*st,nu=nb*st+ne*ct;
    const X=x+a*cy+u*sy,Y=y+v,Z=z-a*sy+u*cy;
    m.vertex({x:X,y:Y,z:Z},{x:na*cy+nu*sy,y:nv,z:-na*sy+nu*cy},[c[0]*k,c[1]*k,c[2]*k],looseStone,X*.21+Y*.1,Z*.21-Y*.13);
  };
  const skew=[0,1,2,3].map(()=>[.8+.32*r(),.8+.32*r(),.66+.56*r()]);
  for(const top of [0,1])for(let i=0;i<4;i++){
    const u=i===0||i===3?-1:1,v=i<2?1:-1,[p,q,t]=skew[i],k=top?.74:1;
    put(u*w*.5*p*k,top?h*.74*t:-.2*h,v*d*.5*q*k,u*(top?.5:1),top?1:.12,v*(top?.5:1),top?.92+.1*r():.36);
  }
  put((r()-.5)*w*.42,h*(.96+.16*r()),(r()-.5)*d*.44,0,1,0,1.05);
  for(let i=0;i<4;i++){
    const n=(i+1)%4,q=[first+i,first+n,first+4+n,first+4+i];
    m.index.push(q[0],q[1],q[2],q[0],q[2],q[3],q[3],q[2],first+8);
  }
}
// Looks draw from their own seed: the lay of the walls never moves when a stone changes.
const look=rng(90217);
const weathered=r=>{const k=r(),c=tone([.5,.465,.39],.7+.5*r());return k<.16?[c[0]*.76,c[1]*.77,c[2]*.72]:k<.24?tone(c,.66):k<.36?[c[0]*1.04,c[1]*.98,c[2]*.86]:c;};
/** Dry-stone wall along ground points about a pace or two apart. A null leaves a gap, false one for a dirt track. */
function dryWall(blocks,r,line,{high=.92,wide=.66}={}){
  const tops=line.map(()=>high*(.84+.3*r()));
  for(let i=0;i+1<line.length;i++){
    const a=line[i],b=line[i+1];
    if(!a||!b){if(a!==null&&b!==null)r();continue;}
    const x=(a[0]+b[0])/2,z=(a[1]+b[1])/2,m=blocks.at(x,z),first=m.count;
    const len=Math.hypot(b[0]-a[0],b[1]-a[1]),dx=(b[0]-a[0])/len,dz=(b[1]-a[1])/len,turn=Math.atan2(-dz,dx);
    const ya=elevation(...a),yb=elevation(...b),c=tone(lime,.8+.32*r());
    const p=(e,h,k)=>{const o=e?b:a;return [o[0]-dz*k,(e?yb:ya)+h,o[1]+dx*k];};
    const base=wide/2,top=wide*.35,cope=.1;
    m.setWear(.35,13);
    // the dark of the heart, seen between the coping stones; rubble marks a field wall for the checks
    m.face([p(0,tops[i]-cope,top),p(1,tops[i+1]-cope,top),p(1,tops[i+1]-cope,-top),p(0,tops[i]-cope,-top)],tone(c,.45),MAT.rubble);
    for(const s of pair){
      const face=[p(0,-.3,s*base),p(1,-.3,s*base),p(1,tops[i+1]-cope,s*top),p(0,tops[i]-cope,s*top)];
      m.face(s>0?face:face.reverse(),c,MAT.stone);
    }
    for(const [e,next] of [[0,line[i-1]],[1,line[i+2]]])if(!next){
      const end=[p(e,-.3,-base),p(e,-.3,base),p(e,tops[i+e]-cope,top),p(e,tops[i+e]-cope,-top)];
      m.face(e?end.reverse():end,c,MAT.stone);
    }
    // The coping: whatever stone came to hand, set close, no two alike.
    for(let u=0;u<len-.08;){
      const w=Math.min(len-u,.32+.38*look()*look()+.16*look()),t=(u+w/2)/len,h=lerp(ya+tops[i],yb+tops[i+1],t)-cope-.03;
      const at=k=>[lerp(a[0],b[0],t)-dz*k,h,lerp(a[1],b[1],t)+dx*k],yaw=turn+(look()-.5)*.24;
      if(look()<.09){
        const q=.42+.16*look();
        pillow(m,look,at(top*1.08*(1-q)),yaw,[w*.99,.14+.1*look(),top*2.3*q],weathered(look));
        pillow(m,look,at(-top*q),yaw,[w*.98,.13+.12*look(),top*2.36*(1-q)],weathered(look));
      }else pillow(m,look,at((look()-.5)*.06),yaw,[w*1.04,.15+.15*look()*look()+.06*look(),top*2*(1.12+.26*look())],weathered(look),(look()-.5)*.14);
      u+=w;
    }
    m.solid(first,'wall',x,(ya+yb)/2+high/2-.08,z,len,high+.16,wide,turn);
  }
}
/** Bunja: a round shepherd's hut, corbelled without mortar. The door looks along +Z. */
function bunja(m,r=look){
  const first=m.count;
  m.setWear(.45,13);
  m.lathe(0,0,[[2.86,-.7],[2.78,.1],[2.6,1.74]],20,tone(lime,.93),MAT.stone,1,19);
  m.lathe(0,0,[[2.64,1.42],[2.6,1.74]],20,tone(lime,.8),MAT.stone,-1,1);
  m.lathe(0,0,[[2.6,1.7],[2.1,2.3],[1.4,2.95],[.6,3.5],[0,3.72]],12,tone(lime,.3),MAT.dressed);
  // a ledge of long slabs, then ring upon ring, each drawn in over the one below
  const course=(R,y,h,long,deep,tilt)=>{
    const n=Math.max(3,Math.round(TAU*R/long)),from=r()*TAU;
    for(let i=0;i<n;i++){
      const a=from+(i+.12*(r()-.5))/n*TAU,k=R-deep*.36+.05*(r()-.5);
      pillow(m,r,[Math.sin(a)*k,y+.03*(r()-.5),Math.cos(a)*k],a,[TAU*R/n*1.02,h*(.92+.3*r()),deep],weathered(r),tilt);
    }
  };
  course(2.8,1.64,.17,.62,.7,.05);
  for(let k=0;k<10;k++){const t=k/10;course(2.6*Math.cos(t*1.5)**.86,1.82+1.86*Math.sin(t*1.5),.25-.05*t,.5-.1*t,.72,.12+.5*t);}
  pillow(m,r,[0,3.66,0],0,[.62,.2,.56],weathered(r));
  m.box(0,-.4,2.1,1.9,1.9,.2,hollow,MAT.wood);
  for(const s of pair)for(let j=0;j<4;j++)pillow(m,r,[s*(.64+.03*(j%2)),.02+j*.35,2.6],s*.2,[.6+.1*(j%2),.24,.4],weathered(r),Math.PI/2);
  pillow(m,r,[0,1.49,2.56],0,[1.95,.24,.42],tone(lime,.95),Math.PI/2);
  pillow(m,r,[0,-.12,3.12],.06,[1.45,.18,.66],tone(lime,.9));
  m.solid(first,'tower',0,1.5,0,4.8,4,4.8);
}
/** Gromaca: stones carried off the field for a few hundred years. */
function heap(blocks,r,x,z){
  const m=blocks.at(x,z),y=elevation(x,z),first=m.count,size=1.9+1.5*r(),high=.9+.75*r();
  m.push([x,y,z],look()*TAU);
  m.setWear(.45,3);
  m.lathe(0,0,[[size*1.05,-.5],[size*.93,.1],[size*.66,high*.52],[size*.3,high*.84],[0,high*.94]],9,tone(lime,.36),MAT.dressed);
  for(let k=0;k<6;k++){
    const t=k/5.6,R=size*Math.cos(t*1.45)+.05,h=high*Math.sin(t*1.45)-.06,n=Math.max(2,Math.round(TAU*R/(.46+.2*look())));
    for(let i=0;i<n;i++){
      const a=(i+.5*(k%2)+.4*(look()-.5))/n*TAU,s=.3+.28*look(),q=R*(.92+.14*look());
      pillow(m,look,[Math.sin(a)*q,h+.06*(look()-.5),Math.cos(a)*q],a+(look()-.5)*.9,[s*1.25,s*(.5+.32*look()),s*1.05],tone(weathered(look),.86),(.9-.6*t)*(.4+.8*look()));
    }
  }
  m.solid(first,'rock',0,high*.35,0,size*1.5,high*.9,size*1.5);
  m.pop();
  for(let i=0;i<7;i++){
    const a=i*.9+look()*.7,d=size*(1.02+.4*look()),u=x+d*Math.cos(a),v=z+d*Math.sin(a),s=.2+.3*look();
    pillow(blocks.at(u,v),look,[u,elevation(u,v)+.02,v],look()*TAU,[s*1.3,s*.6,s],weathered(look));
  }
}
/** The dark heart of a bush: it throws the shadow, and closes the crown for a far eye. */
function heart(m,[x,y,z],R,h,c){
  const first=m.count,ring=[[.8,.14],[1,.62]];
  for(const [k,v] of ring)for(let i=0;i<5;i++){
    const a=i/5*TAU+v*2;
    m.vertex({x:x+Math.cos(a)*R*k,y:y+h*v,z:z+Math.sin(a)*R*k},{x:Math.cos(a),y:v*1.6-.5,z:Math.sin(a)},tone(c,.5+.6*v),MAT.dressed,a,v);
  }
  m.vertex({x,y:y+h,z},{x:0,y:1,z:0},c,MAT.dressed,0,1);
  for(let i=0;i<5;i++){const a=first+i,b=first+(i+1)%5;m.index.push(a,a+5,b+5,a,b+5,b,a+5,first+10,b+5);}
}
const crljenica=[.185,.078,.041],soilKind=MAT.soil??MAT.dressed;
function plant(blocks,r,{crop,columns,nodes,cells}){
  const step=(a,b)=>{
    const n=Math.max(1,Math.round(Math.hypot(b[0]-a[0],b[1]-a[1])/3.1));
    return Array.from({length:n+1},(_,i)=>[lerp(a[0],b[0],i/n),lerp(a[1],b[1],i/n)]);
  };
  const used=new Set(cells.flatMap(c=>c.q)),filled=new Set(cells.map(c=>c.j*columns+c.i));
  const has=(i,j)=>i>=0&&j>=0&&i<columns-1&&filled.has(j*columns+i);
  const rows=nodes.length/columns;
  const wall=(i,j,k,l,open)=>{
    const a=nodes[j*columns+i],b=nodes[l*columns+k];
    if(!a||!b||!used.has(j*columns+i)||!used.has(l*columns+k))return;
    const line=step(a,b);
    if(open&&r()<.42)line[Math.floor(r()*line.length)]=null;
    dryWall(blocks,r,line,{high:crop==='vines'?.86:.7,wide:.74});
  };
  // Every wall is drawn once: along the slope, then up it.
  for(let j=0;j<rows;j++)for(let i=0;i+1<columns;i++)
    if(has(i,j)||has(i,j-1))wall(i,j,i+1,j,has(i,j)&&has(i,j-1));
  for(let j=0;j+1<rows;j++)for(let i=0;i<columns;i++)
    if((has(i,j)||has(i-1,j)) && (crop==='vines'||has(i,j)!==has(i-1,j)))wall(i,j,i,j+1,has(i,j)&&has(i-1,j));
  const NU=12,NV=10;
  for(const {q,i,j} of cells){
    const [a,b,c,d]=q.map(k=>nodes[k]);
    const at=(u,v)=>[0,1].map(k=>lerp(lerp(a[k],b[k],u),lerp(d[k],c[k],u),v));
    const centre=at(.5,.5),m=blocks.at(...centre),fallow=crop==='vines'&&(i*7+j*5)%13===0,roots=[];
    if(crop==='vines'&&!fallow)
      for(const v of [.2,.5,.8])for(const u of [.17,.5,.83])if(look()>.05)roots.push(at(u+.05*(look()-.5),v+.05*(look()-.5)));
    const dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz),ridges=[.12,.32,.52,.72,.92];
    // Hoed red earth, laid just over the ground it was carried to and drawn up round every root.
    const soil=[],first=m.count;
    m.setWear(0,1);
    for(let y=0;y<=NV;y++)for(let x=0;x<=NU;x++){
      const u=x/NU,v=y/NV,[X,Z]=at(u,v);
      let bank=0;
      for(const [p,o] of roots)bank=Math.max(bank,Math.exp(-((p-X)**2+(o-Z)**2)*3.1));
      if(crop!=='vines')for(const w of ridges)bank=Math.max(bank,Math.exp(-(((v-w)*NV)**2)*3.4)*.7);
      const rough=.022*Math.sin(X*3.1+Z*1.7)+.018*Math.sin(Z*4.3-X*1.1);
      soil.push([X,elevation(X,Z)+.082+.1*bank+rough,Z,bank]);
    }
    const node=(x,y)=>soil[Math.min(NV,Math.max(0,y))*(NU+1)+Math.min(NU,Math.max(0,x))];
    const normal=(x,y)=>{
      const e=node(x+1,y),w=node(x-1,y),n=node(x,y+1),s=node(x,y-1),p=[e[0]-w[0],e[1]-w[1],e[2]-w[2]],o=[n[0]-s[0],n[1]-s[1],n[2]-s[2]];
      const k=[p[1]*o[2]-p[2]*o[1],p[2]*o[0]-p[0]*o[2],p[0]*o[1]-p[1]*o[0]],f=k[1]<0?-1:1,l=Math.hypot(...k)||1;
      return {x:f*k[0]/l,y:f*k[1]/l,z:f*k[2]/l};
    };
    const flip=(b[0]-a[0])*(d[1]-a[1])-(b[1]-a[1])*(d[0]-a[0])>0;
    for(let y=0;y<=NV;y++)for(let x=0;x<=NU;x++){
      const [X,Y,Z,bank]=node(x,y),damp=clamp(.5+.55*Math.sin(X*.83+Z*.41)*Math.sin(Z*.67-X*.29)+.5*(look()-.5));
      const edge=x===0||y===0||x===NU||y===NV?.72:1,k=(1.16-.52*damp)*(1-.16*bank)*edge*(.9+.2*look());
      m.vertex({x:X,y:Y,z:Z},normal(x,y),[crljenica[0]*k,crljenica[1]*k*(1-.07*damp),crljenica[2]*k*(1.04-.1*damp)],soilKind,X*3.4+Z*1.2,Z*3.4-X*1.2);
      if(x&&y){
        const A=first+(y-1)*(NU+1)+x-1,B=A+1,C=A+NU+2,D=A+NU+1;
        m.index.push(...(flip?[A,D,C,A,C,B]:[A,B,C,A,C,D]));
      }
    }
    const level=(u,v)=>{
      const x=clamp(u)*NU,y=clamp(v)*NV,p=Math.min(NU-1,Math.floor(x)),o=Math.min(NV-1,Math.floor(y)),f=x-p,g=y-o;
      return lerp(lerp(node(p,o)[1],node(p+1,o)[1],f),lerp(node(p,o+1)[1],node(p+1,o+1)[1],f),g);
    };
    // Limestone the hoe turns up every spring.
    for(const v of [.17,.5,.83])for(const u of [.13,.38,.63,.88]){
      const U=u+.08*(look()-.5),W=v+.1*(look()-.5),[X,Z]=at(U,W),n=normal(Math.round(U*NU),Math.round(W*NV));
      const e=1.1/len,g=.16,plane=[[e,0],[-e,0],[0,g],[0,-g]].reduce((s,[p,o])=>s+level(U+p,W+o),0)/4;
      pocket.litter.push([X,Math.min(level(U,W),plane)-.004,Z,.92+.22*look(),look()*TAU,1,new Vector3(n.x,n.y,n.z)]);
    }
    for(let k=0;k<11;k++){
      const s=look(),e=.035+.05*look(),[u,v]=[[s,e],[s,1-e],[e,s],[1-e,s]][k%4],[X,Z]=at(u,v);
      pocket.weeds.push([X,level(u,v)-.02,Z,.7+.8*look(),look()*TAU,.8+.5*look()]);
    }
    if(fallow)continue; // one pocket in a dozen
    if(crop==='vines'){
      for(const [X,Z] of roots){
        const Y=elevation(X,Z)+.16,s=.92+.34*look(),tall=.88+.26*look(),turn=look()*TAU;
        heart(m,[X+.03*Math.cos(turn),Y+.33*s*tall,Z],.17*s,.27*s*tall,[.026,.042,.012]);
        pocket.vines.push([X,Y,Z,s,turn,tall]);
      }
    }else for(const v of ridges){
      // one low dark ridge under each row, for the shadow and the gaps
      const from=m.count,N=11,w=.2/Math.max(1,Math.hypot(d[0]-a[0],d[1]-a[1]));
      for(let k=0;k<=N;k++)for(const [o,h,side] of [[-w,-.02,-1],[0,k%N?.1+.03*look():.02,0],[w,-.02,1]]){
        const u=.03+.94*k/N,[X,Z]=at(u,v+o);
        m.vertex({x:X,y:elevation(X,Z)+.12+h,z:Z},{x:side*(d[0]-a[0])*w*3,y:.7,z:side*(d[1]-a[1])*w*3},[.05,.058,.038],MAT.dressed,X,Z);
        if(k&&side<1){const q=from+k*3+side+1;m.index.push(...(flip?[q-3,q,q+1,q-3,q+1,q-2]:[q-3,q+1,q,q-3,q-2,q+1]));}
      }
      const n=Math.max(2,Math.round(len*.94/.62));
      for(let k=0;k<n;k++){
        if(look()<.03)continue;
        const u=.03+.94*(k+.5+.2*(look()-.5))/n,[X,Z]=at(u,v+.012*(look()-.5)),Y=elevation(X,Z)+.1,s=.88+.3*look();
        pocket.lavender.push([X,Y,Z,s,look()*TAU,.9+.22*look()]);
      }
    }
  }
}
/** A family's stand by the road: jars, bottles and the day's figs under a canvas. */
function stand(m,r){
  const first=m.count,wood=[.30,.185,.095],parts=[];
  let from=first;
  const piece=kind=>{parts.push([kind,from-first,m.count-from]);from=m.count;};
  m.box(0,.7,0,2.5,.06,.86,wood,MAT.wood,{bottom:true});piece('timber');
  m.box(0,.96,-.24,2.4,.04,.3,wood,MAT.wood,{bottom:true});piece('timber');
  for(const s of pair)for(const t of pair){
    m.box(s*1.14,-.2,t*.36,.07,.9,.07,wood,MAT.wood);piece('timber');
    m.rod([s*1.4,-.2,t*.72],[s*1.4,t>0?2.02:2.36,t*.72],.045,[.6,.6,.58],MAT.metal);piece('timber');
  }
  // The same nodes as a market awning: eight stripes, the last row hanging.
  const node=(u,v)=>{
    const t=Math.min(1,v/5);
    return [-1.5+u*.375,2.4-.38*t-.07*Math.sin(.393*u)-.04*Math.sin(t*Math.PI)-(v===6?.17:0),-.86+1.76*t+(v===6?.018:0)];
  };
  for(let j=0;j<6;j++)for(let i=0;i<8;i++){
    const quad=[node(i,j),node(i,j+1),node(i+1,j+1),node(i+1,j)],c=i%2?[.80,.79,.74]:[.07,.19,.37];
    m.face(quad,c,MAT.cloth);
    m.face(quad.reverse(),tone(c,.8),MAT.cloth);
  }
  piece('canvas');
  for(let i=0;i<9;i++){
    const honey=i%3!==2,u=-1.05+i*.262;
    m.lathe(u,-.24,honey?[[.062,1],[.062,1.12],[.05,1.14],[.05,1.17],[0,1.172]]:[[.04,1],[.04,1.2],[.014,1.27],[.014,1.33],[0,1.332]],7,
      honey?[.52,.21,.018]:[.21,.23,.035],MAT.paint);
    piece('fruit');
  }
  for(const [u,c] of [[-.8,[.13,.035,.075]],[-.1,[.36,.05,.03]],[.62,[.17,.2,.03]]]){
    m.box(u,.76,.14,.56,.13,.36,[.47,.32,.17],MAT.wood);piece('timber');
    for(let i=0;i<8;i++)m.lathe(u-.2+.133*(i%4),.05+.17*(i>>2),[[.052,.875],[.058,.92],[.02,.955]],6,tone(c,.8+.5*r()),MAT.paint);
    piece('fruit');
  }
  m.solid(first,'stall',0,.5,0,2.6,1.05,1.1);
  m.solids.at(-1).push(parts);
}
function dressCountry(blocks){
  const r=rng(71503),begin=[...blocks.cells.values()].reduce((n,m)=>n+m.count,0);
  let free=standing(blocks);
  const open=(x,z,pad=1.3)=>free(x,z,pad)&&[[0,0],[2,0],[-2,0],[0,2],[0,-2]].every(([a,b])=>!channel(x+a,z+b));
  // The dirt tracks to the mountains pass through a gap.
  const clear=(x,z,pad=1.3)=>trackDistance(x,z)>3.4+pad;
  for(const [dir,name,choices] of [[1,'honey',[3000,3270,2740,8300]],[-1,'figs',[5960,6004,1240,7700]],[1,'vineyard',[6262,6240,6225]],
      [-1,'vineyard',[6560,6590,6620]],[-1,'honey',[2320,2480,8460,8700]]]){
    const s=choices.find(s=>[0,5].every(t=>{
      const c=valleyAt(s+t*dir),v=valleyAt(s+t*dir,dir*(c.hw+5.4));
      return open(v.x,v.z,1.6)&&clear(v.x,v.z,1.6)&&Math.abs(elevation(v.x,v.z)-c.y)<1.3;
    }));
    if(!s)continue;
    const v=valleyAt(s,dir*(valleyAt(s).hw+5.2)),m=blocks.at(v.x,v.z);
    m.push([v.x,elevation(v.x,v.z),v.z],facing(v,dir));
    signpost(m,[[name,.95,{}]]);
    m.pop();
    if(name==='vineyard')continue;
    const q=valleyAt(s+5*dir,dir*(valleyAt(s).hw+5.4)),b=blocks.at(q.x,q.z);
    b.push([q.x,elevation(q.x,q.z),q.z],Math.atan2(dir*q.hz,-dir*q.hx));
    stand(b,r);
    b.pop();
  }
  free=standing(blocks);
  // Low walls keep company with the road, a stretch here and a stretch there.
  for(const side of pair)for(let s=330;s<length-360;){
    const run=48+r()*105,off=6.4+r()*1.8,line=[];
    if(Math.abs(s+run/2-bridge)>bridgeHalf+130 && r()<.5){
      for(let t=s;t<s+run;t+=2.9){
        const road=valleyAt(t),u=road.hw+off+.5*Math.sin(t*.043),v=valleyAt(t,side*u),near=nearValley(v.x,v.z);
        const y=elevation(v.x,v.z);
        line.push(near&&near.d>near.hw+4.7&&Math.abs(y-road.y)<4.5&&open(v.x,v.z)&&r()>.012?clear(v.x,v.z)&&[v.x,v.z]:null);
      }
      dryWall(blocks,r,line,{high:.82+.2*r()});
    }
    s+=run+20+r()*95;
  }
  // Farm walls stand clear of the track along the headland.
  parcels.forEach((p,id)=>{
    const road=nearValley(p.x,p.z);
    if(!road||road.d>p.b+64||id%5===3)return;
    const w=-p.side*(p.b+5.3);
    const walk=(from,to)=>{
      const n=Math.max(1,Math.round(Math.hypot(to[0]-from[0],to[1]-from[1])/3.3));
      dryWall(blocks,r,Array.from({length:n+1},(_,i)=>{
        const [x,,z]=point(p,lerp(from[0],to[0],i/n),lerp(from[1],to[1],i/n)),near=nearValley(x,z);
        return open(x,z)&&(!near||near.d>near.hw+5)&&r()>.02?clear(x,z)&&[x,z]:null;
      }),{high:.95});
    };
    walk([-p.a-3.5,w],[p.a+3.5,w]);
    for(const s of pair)walk([s*(p.a+3.5),w],[s*(p.a+3.5),w+p.side*(18+r()*22)]);
    const s=id%2?1:-1,[x,,z]=point(p,s*(p.a+6.5),p.side*p.b*(.2+.5*r()));
    if(open(x,z,3)){if(clear(x,z,4))heap(blocks,r,x,z);else{r();r();}}
    if(id%4!==1)return;
    // A hut by the corner of the field, its door to the road.
    const [u,y,v]=point(p,-s*(p.a+8),w+p.side*5),m=blocks.at(u,v);
    if(!open(u,v,4)||!clear(u,v,4))return;
    m.push([u,y,v],Math.atan2(road.d?valleyAt(road.s).x-u:0,valleyAt(road.s).z-v));bunja(m);m.pop();
  });
  for(const plot of plots){
    plant(blocks,r,plot);
    // Some huts belong to the vineyards. They take a pocket for themselves.
    const spare=plot.cells.filter(({i,j})=>(i*7+j*5)%13===0);
    spare.forEach(({q},k)=>{
      const [x,z]=[0,1].map(a=>q.reduce((n,i)=>n+plot.nodes[i][a],0)/4);
      if(plot.crop!=='vines')return;
      if(k%5===1){
        const m=blocks.at(x,z),near=nearValley(x,z),road=valleyAt(near?.s??0);
        m.push([x,elevation(x,z)-.12,z],Math.atan2(road.x-x,road.z-z),.92);bunja(m);m.pop();
      }else if(k%2)heap(blocks,r,x,z);
    });
  }
  const total=[...blocks.cells.values()].reduce((n,m)=>n+m.count,0)-begin;
  console.log('[suhozid]',plots.map(p=>p.crop+' '+p.cells.length).join(', '),'pockets,',(total/1000).toFixed(0)+'k vertices');
}
export function dressFarms(blocks){
  dressCountry(blocks);
  for(const p of equipment){
    const site=point(p,p.u,p.v);
    const m=blocks.at(site[0],site[2]);
    m.push(site,-p.angle+(p.sign<0?Math.PI:0));
    if(p.machine==='combine')combine(m);
    else tractor(m,p.kind===4?[.023,.16,.28]:red);
    m.pop();
  }
  for(const p of parcels)if(p.kind===3){
    for(let v=-p.b+15;v<p.b-9;v+=22){
      for(let u=-p.a+12+(v+90)%22;u<p.a-5;u+=36){
        const site=point(p,u,v);
        if(channel(site[0],site[2])!==3)continue;
        const m=blocks.at(site[0],site[2]);
        m.push(site,-p.angle+.06*Math.sin(u));bale(m);m.pop();
      }
    }
  }
}
