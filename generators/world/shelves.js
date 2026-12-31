// Raised beds at the waterline and block falls at the foot of Monte Lunga.
import {rng,noise2,noise3,fbm2,smoothstep} from '../core/math.js';
import {inland,spilja,stackBed} from './land.js';
import {elevation,excluded} from './fields.js';
import {nearValley} from '../road/valle.js';
import {floodplain} from '../road/alba.js';
import {boulder,seat} from './clutter.js';

// The opening passes through rock, so a height field alone cannot
// describe it. The two feet are in stackBed, also read by the ocean.
// A low window under a roof of tilted beds, like the ones in the skerries off Lokrum and Kornat.
export function arcoMarino(){
  const pos=[],info=[],index=[],solids=[];
  const n=56, slices=104;
  const signed=x=>Math.sign(x)*Math.pow(Math.abs(x),.5);
  for(let j=0;j<=slices;j++){
    const v=(j-slices*.5)*.5,z=620+v,u=v/26;
    const fault=fbm2(z*.177,34,3)-.5;
    const embed=smoothstep(12,26,Math.abs(v));
    const high=11.6+fault*4.2-.13*v-6.2*embed;
    const low=-2.8+10.3*Math.sqrt(Math.max(.0,1-((v+.9)/12.6)**2))+1.5*fault;
    const width=5.3+3.1*smoothstep(3,13,Math.abs(v))+2.6*fault-4.6*smoothstep(15,26,Math.abs(v));
    const cx=1006.4-.05*v+.9*Math.sin(.23*v);
    let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
    for(let i=0;i<n;i++){
      const angle=i*2*Math.PI/n,a=signed(Math.cos(angle)),b=signed(Math.sin(angle));
      const h=low+(high-low)*(.5+.5*b);
      const x=cx+a*(width-.12*(h-8))+(h-6)*.17;
      // open joints between the beds stand back from the face
      const bed=(h+.21*(x-.57*z))/1.75,gap=Math.abs(bed-Math.floor(bed)-.5);
      const stratum=noise3(x*.24,z*.21,h*.47+v*.071,.36)-.5;
      const chip=noise3(x*.53,z*.59,h*.67,.25)-.5;
      const split=noise3(x*.093+18,z*.123,h*.128+z*.03,.18)-.5;
      // each bed ends a little further out or in than the next one
      const own=noise3(Math.floor(bed)*3.7,z*.06,11,.3)-.5;
      const r=1.3*stratum+.9*chip+1.5*split+(2.6*own-.7*smoothstep(.36,.5,gap))*Math.abs(a);
      const X=x+a*r,Y=h+b*(.6*stratum+.5*chip+.8*split);
      x0=Math.min(x0,X);x1=Math.max(x1,X);y0=Math.min(y0,Y);y1=Math.max(y1,Y);
      pos.push(X,Y,z);
      info.push(1,inland(X,z));
      if(j<slices){
        const p=j*n+i,k=j*n+(i+1)%n;
        index.push(p,k,p+n,k,k+n,p+n);
      }
    }
    solids.push(['rock',j*n,n,(x0+x1)*.5,(y0+y1)*.5,z,0,(x1-x0)*.5,(y1-y0)*.5,.25,-1]);
  }
  roof(pos,info,index,solids);
  return {pos,info,index,solids};
}
/** Roof of the sea cave: the skerry as it was above, a rough vault below. */
function roof(pos,info,index,solids){
  const n=64,half=n/2,slices=26,span=13,first=pos.length/3;
  // the very triangles of the ground, had the cleft not been cut
  const at=(x,z)=>stackBed(x,z,true)?.height??-9;
  const rock=(x,z)=>{
    const i=Math.floor(x),j=Math.floor(z),a=x-i,b=z-j;
    return a+b<1?at(i,j)*(1-a-b)+at(i+1,j)*a+at(i,j+1)*b:at(i+1,j+1)*(a+b-1)+at(i+1,j)*(1-b)+at(i,j+1)*(1-a);
  };
  for(let j=0;j<=slices;j++){
    const w=(j/slices-.5)*span,z=spilja.z+w,arc=Math.pow(Math.max(0,1-Math.abs(w/(spilja.half+.5))**2.6),.5);
    const vault=x=>-1.2+(4.8-.17*Math.max(0,spilja.x+4-x)+.34*w)*arc+1.9*(noise3(x*.4,z*.43,3,.3)-.5);
    // the lip stands where the face is a good metre thicker than the opening
    let lip=spilja.x+14;while(lip>spilja.back+4&&rock(lip,z)<vault(lip)+1.3)lip-=.5;
    const back=spilja.back-1.5;
    let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
    for(let i=0;i<n;i++){
      const over=i<half,x=Math.max(back,lip-.5*(over?i:n-1-i));
      const y=over?rock(x,z)+.04-.6*smoothstep(5.1,6.4,Math.abs(w)):Math.min(vault(x),rock(x,z)-.6);
      x0=Math.min(x0,x);x1=Math.max(x1,x);y0=Math.min(y0,y);y1=Math.max(y1,y);
      pos.push(x,y,z);
      info.push(1,inland(x,z));
      if(j<slices){
        const p=first+j*n+i,k=first+j*n+(i+1)%n;
        index.push(p,k,p+n,k,k+n,p+n);
      }
    }
    solids.push(['rock',first+j*n,n,(x0+x1)*.5,(y0+y1)*.5,z,0,(x1-x0)*.5,(y1-y0)*.5,.5*span/slices,-1]);
  }
}

export function rockShelves(blocks){
  const r=rng(121117);
  // Small fans of split limestone. Keep the two trails, fields, graded
  // shoulders, the Alba crossing and the bridge abutments unobstructed.
  for(let i=0;i<830;i++){
    const bank=i<480;
    const x=bank?260+r()*700:r()<.5?-807+r()*547:937+r()*1240;
    const z=bank?-2470+r()*1210:-1590+r()*675;
    const f=floodplain(x,z), y=elevation(x,z);
    const grade=Math.hypot(elevation(x+4,z)-y,elevation(x,z+4)-y)/4;
    if(bank){
      if(!f || f.edge>33 || f.edge<3 || Math.abs(z+1780)<117)continue;
    }else if(grade<.28 || grade>.94 || y<184)continue;
    const count=3+Math.floor(r()**2*12),size=bank?1.33:2.82;
    for(let j=0;j<count;j++){
      const u=x+(r()-.5)*13,v=z+(r()-.5)*15;
      const s=size*(.23+.84*r()**2);
      if(excluded(u,v,s+2.15)||(nearValley(u,v)?.d??102)<34)continue;
      const h=elevation(u,v);
      if(bank && h<f.level+.14)continue;
      boulder(blocks.at(u,v),r,u,seat(elevation,u,v,s),v,s);
    }
  }
}
