// A working vineyard below the oratory. The access lane, low cover, posts,
// leaf walls and the journal are all built from the same curved rows.
import {rng,lerp,smoothstep} from '../core/math.js';
import {vigneTrail} from './alba-trail.js';

export const vines=[];
export const villa={x:-905,z:-1332};
export function layVines(grid,heights,layout,crops,elevation){
  vines.length=0;
  const {x:cx,z:cz}=villa;
  const y=elevation(cx,cz);
  // Dress the house platform without grading over the road in the foreground.
  for(let j=0;j<grid.h;j++){
    const z=grid.z+j*grid.step;
    if(Math.abs(z-cz)>26)continue;
    for(let i=0;i<grid.w;i++){
      const x=grid.x+i*grid.step,k=j*grid.w+i;
      const dist=Math.max(Math.abs(x-cx)-18,Math.abs(z-cz)-9);
      if(dist>12)continue;
      const lane=smoothstep(11,16,z-cz);
      heights[k]=lerp(y,heights[k],Math.max(lane,smoothstep(.7,11,dist)));
    }
  }
  const mark=(x,z,r,kind)=>{
    const i=(x-layout.x)/layout.step,j=(z-layout.z)/layout.step,p=r/layout.step;
    for(let b=Math.ceil(j-p);b<=j+p;b++)for(let a=Math.ceil(i-p);a<=i+p;a++){
      const k=a+b*layout.w;
      if(!crops[k] && (a-i)**2+(b-j)**2<=p*p)crops[k]=kind;
    }
  };
  for(let i=-17;i<=18;i++)for(let j=-9;j<=12;j++)mark(cx+i,cz+j,1.12,6);
  const r=rng(679231);
  for(const [x,z,w,h,a,curve] of [[-900,-1256,62,33,.049,4.7],
      [-881,-1431,42,22,-.18,-4.1],[-969,-1386,45,31,1.19,3.8],
      [-894,-1361,30,11,.23,-1.8]]){
    for(let v=-h;v<h;v+=3.67+.52*r()){
      const half=w*(.93-.31*(v/h)**2);
      let row=[];
      const stop=()=>{if(row.length>3)vines.push(row);row=[];};
      for(let u=-half+3*r();u<=half;u+=3.34){
        const bend=v+curve*((u/w)**2-.53)+Math.sin(u*.047)*.61;
        const X=x+u*Math.cos(a)-bend*Math.sin(a),Z=z+u*Math.sin(a)+bend*Math.cos(a);
        const slope=Math.hypot(elevation(X+2,Z)-elevation(X,Z),elevation(X,Z+2)-elevation(X,Z))*.5;
        if((z===-1256 && Math.abs(X+905)<4.5) || slope>.27 ||
           Math.abs(X-cx)<21 && Math.abs(Z-cz)<14 ||
           vigneTrail.some(p=>(p.x-X)**2+(p.z-Z)**2<82)){stop();continue;}
        row.push({x:X,z:Z});
      }
      stop();
    }
  }
  for(const row of vines)for(let i=1;i<row.length;i++){
    const a=row[i-1],b=row[i];
    for(let j=0;j<=4;j++)mark(lerp(a.x,b.x,j*.25),lerp(a.z,b.z,j*.25),1.63,4);
  }
}
