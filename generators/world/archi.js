// Put lukova. The chapel sits on the saddle, the Roman water
// channel spans the hollow below. The central span clears the graded track.
import {rng} from '../core/math.js';
import {MAT} from './mesher.js';
import {elevation} from './fields.js';
import {tone,boulder,seat} from './clutter.js';

const chalk=[.60,.57,.495], travertine=[.49,.465,.405], clay=[.46,.155,.072], course=[.55,.52,.45];
const coal=[.038,.027,.016], bronze=[.109,.103,.055];
const cover=[.052,.087,.018];

function arcade(blocks){
  const r=rng(52179), pitch=15.7, width=3.28, radius=(pitch-width)*.5;
  const spring=168.1, crown=176.25, x=-450;
  const z=i=>-1130+i*pitch;
  const at=i=>blocks.at(x,z(i)).push([x,0,z(i)],-Math.PI*.5);
  // The lost bays have separate stumps on either side of the gap.
  const spans=new Set([-6,-5,-4,-2,-1,0,1,2,3,4,6]);
  for(let j=-6;j<=7;j++){
    const k=j-.5,m=at(k),start=m.count;
    const floor=elevation(x,z(k))-2.15;
    const top=spans.has(j)||spans.has(j-1)?spring:floor+4;
    const stone=tone(travertine,.77+.37*r());
    m.setWear(.8,12);
    m.box(0,floor,0,width,top-floor,3.53,stone,MAT.ashlar);
    m.box(0,floor-.52,0,width+.56,3.16,4.13,tone(stone,.8),MAT.stone);
    for(let y=spring-2.6;y>floor+2.8;y-=2.78){
      m.box(0,y,0,width+.11,.224,3.66,tone(course,.76+r()*.26),MAT.dressed);
      for(const side of [-1,1])for(const u of [-.91,.19,.95])
        if(r()>.24)m.plate(u*side,y+.26,side*1.773,.18,.22,coal,MAT.dressed);
    }
    m.box(0,top-.4,0,width+.51,.41,4.02,travertine,MAT.ashlar);
    m.box(0,top-.56,0,width+.27,.16,3.78,chalk,MAT.dressed);
    m.solid(start,'tower',0,(top+floor)*.5,0,width,top-floor,3.55);
    const deck=m.count;
    const rise=(j===7||j===-6)?.27:1.33;
    m.box(0,top,0,width,crown-top,3.41,stone,MAT.stone);
    m.box(0,crown-.31,0,width,.32,3.77,chalk,MAT.ashlar);
    m.box(0,crown,0,width,rise,3.21,stone,MAT.rubble);
    if(r()<.74)for(let i=0;i<12;i++){
      const u=r()*2.7-1.35,v=r()*3-1.5;
      m.box(u,crown+rise-.19,v,.27+r()*.44,.21+.39*r(),.41,tone(chalk,.6+.47*r()),MAT.rock);
    }
    m.solid(deck,'wall',0,(crown+rise+top)*.5,0,width,crown+rise-top,3.41);
    m.pop();
  }
  for(const bay of spans){
    const m=at(bay),wedges=26;
    // Radial joints, a projecting inner ring and a true curved soffit.
    // Fit each pair of wedges to its own vertical interval above the road.
    const curve=(i,d)=>[Math.cos(i*Math.PI/wedges)*d,spring+Math.sin(i*Math.PI/wedges)*d];
    const vertex=(i,d,v)=>[...curve(i,d),v];
    const outer=(i,v)=>[curve(i,radius)[0],crown,v];
    for(let i=0;i<wedges;i++){
      const start=m.count,j=i+1;
      const shade=tone(r()<.115?course:chalk,.61+r()*.55);
      const a=curve(i,radius),b=curve(j,radius),low=(a[1]+b[1])*.5;
      m.face([vertex(i,radius,-1.83),vertex(j,radius,-1.83),vertex(j,radius,1.83),vertex(i,radius,1.83)],tone(shade,.64),MAT.dressed);
      for(const side of [-1,1]){
        const v=side*1.705;
        const face=[vertex(i,radius,v),outer(i,v),outer(j,v),vertex(j,radius,v)];
        m.face(side>0?face:face.reverse(),travertine,MAT.ashlar);
        // The outer ring oversails the pier's projecting impost.
        const rim=t=>[curve(t,radius+.82)[0],
          curve(t,radius+.82)[1],side*1.83];
        const ring=[vertex(i,radius,side*1.83),rim(i),rim(j),vertex(j,radius,side*1.83)];
        m.face(side>0?ring:ring.reverse(),shade,MAT.dressed);
        m.face([rim(i),rim(j),[...rim(j).slice(0,2),v],[...rim(i).slice(0,2),v]],tone(shade,.66),MAT.dressed);
      }
      m.solid(start,'stone',(a[0]+b[0])*.5,(low+crown)*.5,0,a[0]-b[0],crown-low,3.49);
    }
    const deck=m.count;
    const height=bay===6?.39:1.33;
    m.box(0,crown-.31,0,2*radius,.32,3.77,chalk,MAT.ashlar);
    m.box(0,crown,0,2*radius,height,3.21,travertine,MAT.rubble);
    for(const side of [-1,1]){
      m.box(0,crown+.11,side*1.61,2*radius,.19,.14,course,MAT.dressed);
      m.box(0,crown+height-.07,side*1.26,2*radius,.2,.84,travertine,MAT.ashlar);
      for(let j=0;j<3;j++){
        const root=(r()-.5)*11;
        if(r()>.27)continue;
        for(let k=0;k<14;k++){
          const t=(r()-.5)*1.98,drop=.53+(1-Math.abs(t))*r()*2.42;
          const v=side*(1.93+r()*.09);
          m.face([[root+t-.23,crown+.53,v],[root+t+.23,crown+.54,v],
            [root+t+.05,crown-drop,v+.08*side],[root+t-.17,crown-drop*.81,v]],tone(cover,.65+.88*r()),MAT.leaf);
        }
      }
    }
    m.solid(deck,'wall',0,crown+height*.5,0,2*radius,height+.43,3.45);
    m.pop();
  }
  for(const bay of [-3,5]){
    for(let i=0;i<25;i++){
      const u=x+(r()-.5)*14,v=z(bay)+(r()-.5)*12;
      const size=.23+r()**2*1.25;
      boulder(blocks.at(u,v),r,u,seat(elevation,u,v,size),v,size);
    }
  }
}

function oratory(blocks){
  const x=-960,z=-1156,level=elevation(x,z),m=blocks.at(x,z);
  // The facade looks back over the approach from the west.
  m.push([x,level,z],-2.57);
  m.setWear(.63,6.3);
  const start=m.count, wall=[.57,.54,.465], roof=[.47,.165,.075];
  m.box(0,-2.74,0,9,8.74,14,wall,MAT.ashlar);
  m.box(0,-2.8,0,9.27,3.23,14.2,travertine,MAT.ashlar);
  for(const side of [-1,1]){
    const eave=side*4.92;
    m.face([[0,8.88,-7.45],[eave,6,-7.45],[eave,6,7.45],[0,8.88,7.45]],roof,MAT.tile);
    m.rod([eave,5.98,-7.48],[eave,5.98,7.48],.21,tone(clay,.69),MAT.dressed);
    m.box(side*4.32,-1.47,0,.54,7.45,14.4,wall,MAT.ashlar);
    m.box(side*4.55,5.67,0,.38,.29,14.61,chalk,MAT.dressed);
    const end=side*7;
    m.face([[-4.57,5.98,end],[4.57,5.98,end],[0,8.88,end]],tone(wall,.96),MAT.ashlar);
    for(let j=0;j<3;j++){
      m.box(side*4.58,-1,-4.28+4.21*j,.57,6.82,.62,travertine,MAT.ashlar);
      m.box(side*4.6,2.7,-2.2+4.2*j,.062,2.25,.64,coal,MAT.glass);
    }
    m.box(side*3.95,.32,7,.53,5.52,.48,chalk,MAT.ashlar);
    m.rod([0,8.75,end*1.049],[eave,5.88,end*1.049],.21,chalk,MAT.dressed);
  }
  m.rod([0,8.88,-7.56],[0,8.88,7.57],.24,clay,MAT.dressed);
  // Recessed walnut doors, iron straps, concentric stone archivolts.
  for(const side of [-1,1]){
    m.box(side*.609,.17,7.14,1.206,3.13,.12,[.096,.047,.019],MAT.wood);
    m.box(side*1.426,.15,7.14,.41,3.18,.46,chalk,MAT.ashlar);
    for(const y of [.62,1.86,2.84])m.box(side*.72,y,7.219,1,.078,.04,coal,MAT.metal);
  }
  const round=(y,r)=>Array.from({length:25},(_,i)=>{
    const a=i*Math.PI/12;
    return [r*Math.cos(a),y+r*Math.sin(a),7.21];
  });
  for(const [y,r,n] of [[3.24,1.24,12],[6.38,.69,24]]){
    const a=round(y,r),b=round(y,r+.31);
    m.face(a.slice(0,n===12?13:24),coal,MAT.glass);
    for(let j=0;j<n;j++){
      m.face([a[j],b[j],b[j+1],a[j+1]],tone(chalk,j%3?.97:1.18),MAT.dressed);
      if(j%2===0)m.rod([0,y,7.23],[a[j][0],a[j][1],7.23],.052,bronze,MAT.metal);
    }
  }
  m.box(0,8.33,6.7,.14,2.06,.15,bronze,MAT.metal);
  m.box(0,9.87,6.7,1.05,.15,.15,bronze,MAT.metal);
  m.solid(start,'tower',0,2.86,0,9.48,10.5,14.24);
  m.push([5.26,0,-4.94]);
  const tower=m.count;
  m.box(0,-3,0,3.51,14.8,3.51,travertine,MAT.ashlar);
  for(const h of [3.23,8.4,11.49,14.91]){
    m.box(0,h,0,3.86,.23,3.86,chalk,MAT.dressed,{bottom:true});
    m.box(0,h+.23,0,3.69,.14,3.69,course,MAT.dressed);
  }
  for(const i of [-1,1])for(const j of [-1,1])m.box(i*1.435,11.7,j*1.435,.65,3.23,.65,chalk,MAT.ashlar);
  m.lathe(0,0,[[.88,12.3],[.81,12.46],[.62,12.61],[.44,13.51],[.32,13.72],[.11,13.89],[.09,14.86]],20,bronze,MAT.metal);
  m.box(0,14.66,0,3.48,.37,3.48,travertine,MAT.stone,{bottom:true});
  for(let i=0;i<4;i++){
    m.push([0,0,0],i*Math.PI/2);
    m.face([[-2.02,15.24,2.02],[2.02,15.24,2.02],[0,19.53,0]],clay,MAT.tile);
    m.rod([-2.02,15.24,2.02],[0,19.53,0],.138,chalk,MAT.dressed);
    m.pop();
  }
  m.box(0,19.43,0,.092,1.14,.092,bronze,MAT.metal);
  m.solid(tower,'tower',0,7.4,0,3.6,21,3.6);
  m.pop();m.pop();
}

export function buildArchi(blocks){
  arcade(blocks);
  oratory(blocks);
}
