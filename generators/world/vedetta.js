// The keeper's tower is open on the collapsed side. Each bay is anchored
// to the surveyed triangles and owns its stonework when hit.
import {MAT} from './mesher.js';
import {albaTrail} from './alba-trail.js';
import {elevation} from './fields.js';
import {rng} from '../core/math.js';

export function vedetta(blocks){
  const random=rng(25108),x=275,z=-1440,y=elevation(x,z);
  const m=blocks.at(x,z),tau=Math.PI*2,r=5.25,count=16;
  const heights=[2.2,.63,0,0,.92,2.1,5.5,7.9,9.15,10.3,11.7,11.6,10.9,8.9,6.7,3.8];
  const block=[.47,.45,.395],brick=[.44,.415,.355],rim=[.58,.555,.48];
  const tint=(c,k)=>c.map(v=>v*k);
  const ring=(a,b)=>[x+Math.sin(a)*b,z+Math.cos(a)*b];
  for(let i=0;i<count;i++){
    const h=heights[i];
    if(!h)continue;
    const angle=tau*i/count,[X,Z]=ring(angle,r);
    const first=m.count;
    const foot=Math.min(-.42,elevation(X,Z)-y-1.25);
    const slope=Math.tan(Math.PI/count);
    const span=2*(r+.59)*slope;
    // Wedge faces share the same inner and outer edges. Unwrap the
    // masonry around the circumference, including both window reveals.
    const stone=(l,d,a,b,inner,outer,tone,mat)=>{
      const edge=(v,z)=>v===1 || v===-1 ? v*(r+z)*slope : v;
      const front=[edge(l,outer),edge(d,outer)],back=[edge(l,inner),edge(d,inner)];
      const A=[front[0],a,outer],B=[front[1],a,outer],C=[front[1],b,outer],D=[front[0],b,outer];
      const E=[back[0],a,inner],F=[back[1],a,inner],G=[back[1],b,inner],H=[back[0],b,inner];
      const u=i*span;
      m.face([A,B,C,D],tone,mat).lastUVs([A,B,C,D].map(([x,y])=>[x+u,y]));
      m.face([F,E,H,G],tone,mat).lastUVs([F,E,H,G].map(([x,y])=>[u-x,y]));
      m.face([D,C,G,H],tone,mat);
      m.face([E,F,B,A],tone,mat);
      m.face([E,A,D,H],tone,mat);
      m.face([B,F,G,C],tone,mat);
    };
    const body=tint(block,.78+.35*random());
    m.push([X,y,Z],angle);
    m.setWear(.92,h);
    const wall=(a,b)=>{
      if(b<=a)return;
      stone(-1,1,a,b,-.59,.59,body,MAT.stone);
    };
    const opening=h>7.6 && i%2===1;
    if(opening){
      wall(foot,5.06);
      for(const side of [-1,1]){
        stone(side<0?-1:.24,side<0?-.24:1,5.06,6.74,-.59,.59,body,MAT.stone);
        m.box(side*.302,5.06,.575,.124,1.68,.107,rim,MAT.dressed);
      }
      wall(6.74,h);
      for(const k of [4.93,6.74])m.box(0,k,.527,.97,.13,.32,rim,MAT.dressed,{bottom:true});
    }else wall(foot,h);
    stone(-1,1,foot,.87,-.53,.765,tint(block,.81),MAT.stone);
    if(h>.85)stone(-1,1,.85,1.03,.55,.81,tint(rim,.83),MAT.dressed);
    for(const level of [3.62,8.12])if(h>level+.24){
      for(let j=0;j<6;j++){
        m.box(((j+.5)/6-.5)*span,level,.604,span/6-.009,.137,.16,tint(brick,.66+.59*random()),MAT.dressed);
      }
      stone(-1,1,level+.137,level+.218,.54,.708,rim,MAT.dressed);
    }
    if(h>10.5) {
      for(const side of [-1,0,1])m.box(side*.69,9.52,.61,.256,.46,.49,body,MAT.stone,{bottom:true});
      stone(-1,1,9.94,10.2,.32,.9,rim,MAT.dressed);
    }
    for(let j=0;j<5;j++){
      const crumbled=j<2?heights[(i+count-1)%count]:heights[(i+1)%count];
      const lip=.077+random()**2*.42+Math.max(0,crumbled-h)*Math.min(.71,Math.abs(j-2)*.27);
      m.box((j-2)*span/5,h-.036,.04,span/5-.009,lip,1.04+random()*.19,tint(block,.73+.39*random()),MAT.rock);
    }
    m.solid(first,'wall',0,(h+foot)*.5,0,span-.1,h-foot,1.25);
    m.pop();
  }
  // Limestone chips scatter in short fans, kept away from the wheel tracks. The pebbles
  // are too small for a rigid body and share the nearest static mesh.
  const gravel=rng(40170);
  for(let i=8;i<albaTrail.length-12;i+=2+Math.floor(gravel()*6)){
    const a=albaTrail[i],b=albaTrail[i+1],dx=(b.x-a.x)/(b.s-a.s),dz=(b.z-a.z)/(b.s-a.s);
    const flank=(gravel()<.5?-1:1)*(1.61+1.48*gravel());
    const count=3+Math.floor(14*gravel()),chalk=gravel()>.53;
    for(let j=0;j<count;j++){
      const along=(gravel()-.5)*6.1,across=flank+(gravel()-.5)*.93;
      const X=a.x+dx*along-dz*across,Z=a.z+dz*along+dx*across;
      const part=blocks.at(X,Z),angle=gravel()*tau;
      const size=.024+.108*gravel()**2;
      const color=tint(chalk?[.50,.475,.42]:[.33,.305,.26],.54+.56*gravel());
      part.push([X,elevation(X,Z)-size*.22,Z],angle,size);
      const rim=Array.from({length:5},(_,k)=>{
        const phi=k*tau/5+.4*gravel();
        return [Math.cos(phi)*(.69+.51*gravel()),-.42*gravel(),Math.sin(phi)*.66];
      });
      const apex=[.39*gravel()-.2,.43+.44*gravel(),.31*gravel()-.17];
      for(let k=0;k<5;k++)part.face([rim[(k+1)%5],rim[k],apex],color,MAT.rock);
      part.pop();
    }
  }
  // Fallen voussoirs down the shoulder, buried on their low side.
  for(let j=0;j<32;j++){
    const a=random()*tau,[X,Z]=ring(a,6.65+random()**2*5.7);
    if(a>.24 && a<1.56)continue;
    const scale=.22+.71*random(),first=m.count;
    m.push([X,elevation(X,Z),Z],a+.64*random());
    m.box(0,-.36,0,scale,.36+.39*scale,scale*.61,tint(block,.6+random()*.47),MAT.rock);
    m.solid(first,'wall',0,.16*scale,0,scale,.46*scale,.61*scale);
    m.pop();
  }
}
