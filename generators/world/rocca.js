// Utvrda Sokolgrad: a pale stone fortress grown out of its crag. Local x runs through the open gate. Both towers,
// every length of curtain and the lintel have distinct contact volumes.
import {flag} from './insegne.js';
import {rng,lerp} from '../core/math.js';
import {channel,elevation} from './fields.js';
import {MAT} from './mesher.js';
import {tone,boulder,seat} from './clutter.js';

const chalk=[.60,.59,.545],stone=[.475,.468,.435],course=[.40,.39,.355],crag=[.43,.415,.375];
const dark=[.032,.022,.014],ivy=[.043,.073,.018];

function creeper(m,r,x,y,z,length){
  for(let i=0;i<5;i++){
    let u=x+r()*.98-.49,h=y;
    const fall=length*(.47+.53*r());
    for(let j=0;j<fall/.26;j++){
      const w=(.43+.22*r())*(1-.69*j*.26/fall);
      const v=z+r()*.12;
      m.face([[u-w,h,v],[u+w*.66,h+.14,v],[u+w*.5,h-.44,v+.14],[u-.58*w,h-.46,v+.06]],
        tone(ivy,.52+.94*r()),MAT.leaf);
      h-=.26;u+=.28*(r()-.5);
    }
  }
}

function keep(m,r,x,z,w,height,roof=false){
  m.push([x,0,z]);
  const first=m.count;
  m.box(0,-6,0,w,height+6,w,stone,MAT.rubble);
  m.box(0,-6,0,w+.74,8.38,w+.74,tone(stone,.86),MAT.ashlar);
  for(let j=0;j<4;j++){
    m.push([0,0,0],j*Math.PI/2);
    const v=w/2;
    for(const side of [-1,1]){
      for(let y=2.29;y<height-.72;y+=.56)
        m.box(side*(v-.25),y,v,.63+r()*.36,.553,.16,tone(chalk,.59+r()*.52),MAT.dressed);
      // Deep splayed arrow loops, with projecting stone sills.
      for(let y=4.7;y<height-2.8;y+=5.1){
        const u=side*w*.21;
        m.box(u,y,v,.29,1.46,.053,dark,MAT.dressed);
        m.box(u,y-.13,v,.69,.14,.46,chalk,MAT.dressed);
        m.box(u,y+1.46,v,.72,.21,.28,stone,MAT.dressed);
        for(const s of [-1,1])m.box(u+.21*s,y,v,.15,1.46,.19,stone,MAT.ashlar);
      }
    }
    // Plain square merlons, a few of them shot away or fallen.
    const n=roof?0:Math.round(w/1.62);
    for(let i=0;i<n;i++){
      const u=(w+.3)*(i+.5)/n-(w+.3)/2;
      m.box(u,height+.28,v-.16,(w+.3)/n,.42,.62,tone(stone,.95+.1*r()),MAT.rubble);
      if((j===2 && i<2) || r()<.1)continue;
      const h=.92+.16*r();
      m.box(u,height+.70,v-.16,.98,h,.62,tone(stone,1.04+.12*r()),MAT.rubble);
      m.box(u,height+.70+h,v-.16,1.06,.09,.72,chalk,MAT.dressed);
    }
    if(j===1)creeper(m,r,w*(r()-.5)*.6,height*.45,v+.13,2.5+r()*3);
    m.pop();
  }
  for(const [y,size,h,c] of [[2.19,.96,.34,chalk],[height*.62,.2,.2,course],
    [height-.05,.34,.33,chalk]])
    m.box(0,y,0,w+size,h,w+size,c,MAT.ashlar,{bottom:true});
  if(roof){
    // Four hips of clay tile under a stone finial.
    const e=w/2+.55,b=height+.28,t=b+w*.30;
    for(let j=0;j<4;j++){
      m.push([0,0,0],j*Math.PI/2);
      m.face([[-e,b,e],[e,b,e],[0,t,0]],[.47,.165,.075],MAT.tile);
      m.face([[-e,b-.02,e],[-e,b-.02,e-1],[e,b-.02,e-1],[e,b-.02,e]],course,MAT.dressed);
      m.pop();
    }
    m.lathe(0,0,[[.2,t-.12],[.24,t+.1],[.1,t+.24],[.2,t+.44],[.02,t+.66]],8,chalk,MAT.dressed);
  }
  m.solid(first,'tower',0,(height-5)/2,0,w+.73,height+7,w+.73);
  m.pop();
}

// Bevelled sandstone escutcheon on the western keep. Individually
// cut primaries catch light along the tips of the falcon's wings.
function falcon(m){
  m.push([-23.84,10.64,-14.44],-Math.PI/2);
  const outline=[[0,-1.97],[.84,-1.37],[1.32,-.53],[1.47,1.52],[-1.47,1.52],[-1.32,-.53],[-.84,-1.37]];
  const rim=(s,d)=>outline.map(([x,y])=>[x*s,y*s,d]);
  const back=rim(1,-.1),edge=rim(1,.19),lip=rim(.914,.28);
  for(let i=0;i<edge.length;i++){
    const j=(i+1)%edge.length;
    m.face([back[i],back[j],edge[j],edge[i]],stone,MAT.dressed);
    m.face([edge[i],edge[j],lip[j],lip[i]],chalk,MAT.dressed);
  }
  m.face(lip,[.22,.024,.009],MAT.paint);
  const gilt=[.485,.25,.056];
  for(const side of [-1,1]){
    const cut=(points,depth,light)=>{
      if(side<0)points.reverse();
      m.face(points.map(([u,h])=>[side*u,h,depth+.039*u]),tone(gilt,light),MAT.metal);
    };
    cut([[0,-.39],[.5,.14],[.78,.81],[.53,.72],[0,.29]],.302,.86);
    for(let i=0;i<4;i++){
      const y=.7-i*.27;
      cut([[.24,y-.34],[1.-i*.082,y+.04],[1.15-i*.08,y+.33],[.34,y-.12]],.321+i*.003,1.-i*.114);
    }
    cut([[0,-1.37],[.4,-1.02],[0,-.24]],.312,.79);
  }
  m.face([[0,-.58,.39],[.235,.33,.39],[.11,.79,.39],[-.19,.72,.39],[-.22,.28,.39]],gilt,MAT.metal);
  m.face([[.07,.55,.402],[.43,.47,.402],[.29,.72,.402],[.09,.77,.402]],gilt,MAT.metal);
  m.pop();
}

function gate(m,r){
  m.push([-19,0,0],-Math.PI/2);
  const span=5.8,rise=4.93,top=12.23;
  for(const side of [-1,1]){
    const first=m.count,u=side*(span+2.03);
    m.box(u,-3,0,4.06,top+3,4.2,stone,MAT.rubble);
    m.box(u,-3,0,4.48,4.38,4.62,stone,MAT.ashlar);
    m.box(u,rise-.34,0,4.61,.41,4.76,chalk,MAT.ashlar);
    for(const v of [-1,1])for(let i=0;i<7;i++)
      m.box(side*(span+.36),i*.69,2.13*v,.73,.68,.29,tone(chalk,.68+.43*r()),MAT.dressed);
    m.solid(first,'tower',u,(top-3)*.5,0,4.24,top+3,4.36);
  }
  const bridge=m.count;
  for(let i=0;i<25;i++){
    const a=i*Math.PI/25,b=(i+1)*Math.PI/25;
    const p=(t,d,v)=>[d*Math.cos(t),rise+d*Math.sin(t),v];
    const lintel=(t,v)=>[span*Math.cos(t),top,v];
    m.face([p(a,span,2.1),p(a,span,-2.1),p(b,span,-2.1),p(b,span,2.1)],tone(stone,.68),MAT.ashlar);
    const tint=tone(chalk,.65+.46*r());
    for(const side of [-1,1]){
      const v=2.1*side,k=v+side*(i===12?.43:.225),d=span+(i===12?1.02:.76);
      m.face([p(a,span,v),p(b,span,v),lintel(b,v),lintel(a,v)],stone,MAT.rubble);
      m.face([p(a,span,k),p(b,span,k),p(b,d,k),p(a,d,k)],tint,MAT.dressed);
      for(const t of [span,d])m.face([p(a,t,v),p(b,t,v),p(b,t,k),p(a,t,k)],tint,MAT.dressed);
    }
  }
  m.box(0,top-.26,0,20.12,.35,4.68,course,MAT.ashlar);
  m.box(0,top,0,20.24,.25,4.81,chalk,MAT.dressed);
  for(let j=-6;j<=6;j++)for(const side of [-1,1]){
    if(r()<.12)continue;
    const h=.86+.14*r();
    m.box(j*1.5,top+.25,side*1.84,.96,h,.6,tone(stone,1.02+.1*r()),MAT.rubble);
    m.box(j*1.5,top+.25+h,side*1.84,1.04,.09,.7,chalk,MAT.dressed);
  }
  m.solid(bridge,'stone',0,(rise+top)*.5,0,19.68,top-rise,4.31);
  m.pop();
}

/** One bedded tooth of limestone: tilted, fluted by rain, broken off in steps. */
function outcrop(m,r,x,y,z,size,high){
  const first=m.count,turn=r()*6.28,lean=[(r()-.5)*.4,(r()-.5)*.4],n=15,rows=9;
  const flute=Array.from({length:n},()=>.78+.38*r()),drop=Array.from({length:n},()=>r()),step=Array.from({length:rows+1},()=>(r()-.5)*.13);
  const at=(i,k)=>{
    const t=k/rows,a=turn+(i%n)*Math.PI*2/n,f=lerp(flute[i%n],.97,t*t*.7),bed=Math.floor(t*4+drop[i%n]*.9)/4;
    // Beds step back one after the other, each corner breaking at its own height.
    const d=size*f*(1.02-.30*bed-.42*t*t*t+step[k]),up=-1.4+(high*(.90+.09*drop[(i+3)%n]+.12*Math.sin((i%n)*Math.PI*2/n+turn))+1.4)*t;
    return [x+d*Math.cos(a)+lean[0]*up,y+up,z+d*.82*Math.sin(a)+lean[1]*up];
  };
  for(let k=0;k<rows;k++)for(let i=0;i<n;i++){
    const [a,b,c,d]=[at(i+1,k),at(i,k),at(i,k+1),at(i+1,k+1)],shade=tone(crag,.82+.36*r());
    m.face([a,b,c],shade,MAT.rock);
    m.face([a,c,d],tone(shade,.94+.12*r()),MAT.rock);
  }
  const top=[x+lean[0]*high,y+high*1.03,z+lean[1]*high];
  for(let i=0;i<n;i++)m.face([at(i+1,rows),at(i,rows),top],tone(crag,.95+.2*r()),MAT.rock);
  m.solid(first,'rock',x+lean[0]*high*.4,y+high*.4-.5,z+lean[1]*high*.4,size*1.35,high*.8+1,size*1.1);
}

/** The flag over the keep: red, white and blue with the chequered arms, streaming in the bura. */
function banner(m,x,y,z){
  const mast=8.4,w=4.6,h=2.3;
  m.push([x,y,z],-.5);
  m.lathe(0,0,[[.085,-.4],[.075,1.2],[.04,mast],[.09,mast+.03],[.02,mast+.16]],8,[.62,.62,.60],MAT.metal);
  const top=mast-.22;
  flag(m,.05,top-h,0,w);
  m.pop();
}

export function buildRocca(blocks){
  const r=rng(90845),x=-1130,z=-2070,y=elevation(x,z);
  const m=blocks.at(x,z).push([x,y,z]);
  m.setWear(.55,17);
  gate(m,r);
  keep(m,r,-19,-14.44,9.67,24.84);
  falcon(m);
  banner(m,-19,24.84+.3,-14.44);
  keep(m,r,21.6,-17,7.15,14.49,true);
  // The living rock the walls are built on, breaking through at their feet.
  const cliff=rng(5512);
  for(const [u,v,size,high] of [[-26.5,-20.5,4.2,4.6],[-26,-9.8,3.1,3.3],[-13,-21.8,3.9,4.1],[-5,-21.5,3.4,3.0],[4.5,-22,4.4,3.7],
    [13.6,-22,3.6,3.9],[27.2,-20.4,4.3,5.2],[28.4,-12.4,3.2,3.1],[-25.6,14.6,3.3,2.6],[-24.5,24.4,3.9,3.4],[8,24.2,3.5,2.2],[22,25.4,4.2,3.1]]){
    if(Math.abs(v)<8 || channel(x+u,z+v))continue;
    outcrop(m,cliff,u,elevation(x+u,z+v)-y,v,size,high);
  }
  // The collapsed south wall frames the view towards the olive plain.
  for(const [u,v,len,angle,h] of [[-15,-18,33,0,8.8],[-21,10,12,-1.45,6.1],
    [-20,22,14,.08,3.9],[14,20,18,.31,2.79],[26,-15,13,-1.23,5.8]]){
    m.push([u,0,v],angle);
    for(let a=0;a<len;){
      const w=Math.min(len-a,1.6+3.9*r()),b=a+w*.5;
      const height=.64+h*(.28+.68*r())*(1-.5*b/len);
      const first=m.count;
      m.box(b,-4,0,w,height+4,1.87,tone(stone,.9+.16*r()),MAT.rubble);
      m.box(b,-3,0,w,3.77,2.17,tone(stone,.82),MAT.ashlar);
      for(let j=0;j<Math.floor(w/.52);j++){
        const c=a+.29+.52*j;
        m.box(c,height-.07,.47*r(),.51,.17+.66*r(),1.12,tone(chalk,.51+.48*r()),MAT.stone);
      }
      if(height>3 && r()<.51)creeper(m,r,b,height*.6,.98,height*.4);
      m.solid(first,'tower',b,(height-4)*.5,0,w,height+4,2.04);
      a+=w;
    }
    m.pop();
  }
  // Talus is densest beside broken ends and fans out into the meadow.
  // Leave both entrances and the centre of the courtyard drivable.
  for(const [u,v,scale] of [[-25,-16,1.32],[-23,-8,.7],[-23,13,1.17],
    [-19,23,1.51],[-6,20,1.16],[12,19,1.54],[29,14,.89],[29,-10,1.31],[9,-16,.79]]){
    for(let j=0;j<13;j++){
      const s=scale*(1-j/15)*(.71+.68*r()),a=r()*Math.PI*2,d=.56+j*.32;
      const px=u+d*Math.cos(a),pz=v+.68*d*Math.sin(a);
      if(Math.abs(pz)<7 || channel(x+px,z+pz))continue;
      const rest=seat(elevation,x+px,z+pz,s);
      boulder(m,r,px,rest===null?null:rest-y,pz,s);
    }
  }
  m.pop();
}
