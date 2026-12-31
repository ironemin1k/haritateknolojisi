// One five-metre survey for erosion, wheel contacts, tree roots and the atlas.
// The flow pass follows the fall line. Weathering across beds makes a
// different cross section on the marl and the hard eastern limestone.
import {clamp,fbm2,smoothstep} from '../core/math.js';
import {nearValley} from '../road/valle.js';
import {floodplain} from '../road/alba.js';

export function erodeSlopes(grid,y,channel){
  const {w,h,step}=grid;
  const mass=new Float32Array(y.length),active=new Float32Array(y.length);
  const relief=new Float32Array(y.length),drain=new Float32Array(y.length);
  const beds=new Float32Array(y.length),weak=new Float32Array(y.length);
  const offsets=[1,-1,w,-w,w-1,w+1,-w-1,1-w];
  const cells=[];
  for(let j=4;j<h-4;j++)for(let i=4;i<w-4;i++){
    const k=i+w*j,x=grid.x+step*i,z=grid.z+step*j;
    if(z> -465 || y[k]<153)continue;
    const spur=smoothstep(.06,.34,Math.hypot(y[k+1]-y[k-1],y[k+w]-y[k-w])/(2*step));
    if(!spur)continue;
    const edge=Math.min(i,w-i-1,j,h-j-1);
    const arch=Math.hypot((x+450)/26,(z+1130)/137);
    const tower=Math.hypot((x+1130)/69,(z+2070)/46);
    const shrine=Math.hypot(x+960,z+1156);
    const mask=spur*smoothstep(4,16,edge)*smoothstep(-465,-649,z)*smoothstep(153,187,y[k])*
      smoothstep(1,1.46,Math.min(arch,tower,shrine/29))*
      smoothstep(33,75,nearValley(x,z)?.d??100)*smoothstep(17,52,floodplain(x,z)?.edge??100);
    if(mask<=0)continue;
    // A diagonal strip can pass between the grid vertices. Include
    // half-steps around each edge of this cell in the protection mask.
    let clear=5;
    for(let a=-4;a<=4;a++)for(let b=-4;b<=4;b++){
      const distance=Math.hypot(a,b);
      if(distance<clear && channel(x+a*step*.5,z+b*step*.5))clear=distance;
    }
    if(clear<2.5)continue;
    const core=mask*smoothstep(2.5,5,clear);
    const marl=smoothstep(-235,-420,x)*smoothstep(-960,-1220,z)*smoothstep(-1920,-1480,z);
    const grain=fbm2(x*.022+.008*z,z*.031-y[k]*.008,3);
    const seam=y[k]*.082+.0091*x-.014*z+.73*(grain-.5);
    const bed=seam-Math.floor(seam);
    beds[k]=(smoothstep(.24,.76,bed)-bed)*3.78*(1-.59*marl);
    weak[k]=(.51+grain*.83+.38*marl);
    active[k]=core;
    cells.push(k);
  }
  // A small amount of loose material stops on a shelf. Each iteration
  // recomputes the watersheds, so incised tributaries collect more runoff.
  const share=new Float64Array(8);
  for(let pass=0;pass<4;pass++){
    mass.fill(1);
    cells.sort((a,b)=>y[b]-y[a]);
    for(const k of cells){
      let out=0,maxDrop=0;
      for(let n=0;n<8;n++){
        const drop=Math.max(0,y[k]-y[k+offsets[n]])*(n<4?1:Math.SQRT1_2);
        maxDrop=Math.max(maxDrop,drop);
        share[n]=drop**3;
        out+=share[n];
      }
      if(out>0)for(let n=0;n<8;n++)mass[k+offsets[n]]+=mass[k]*share[n]/out;
      const trench=smoothstep(.3,3.68,Math.log(mass[k]));
      const fast=smoothstep(.47,2.83,maxDrop);
      const erosion=(.21-.97*trench)*weak[k]*fast+.18*trench*(1-fast);
      drain[k]=erosion;
    }
    for(const k of cells){
      const local=offsets.reduce((a,d)=>a+drain[k+d],0)*.125;
      const carve=drain[k]*.84+local*.16+beds[k]*.43;
      // Both endpoints can move. Reserve half the remaining rise on
      // every edge so no step can exceed the two-metre-per-metre limit.
      let limit=9.58;
      for(let n=0;n<4;n++)limit=Math.min(limit,9.58-Math.abs(y[k]-y[k+offsets[n]]));
      const cap=Math.max(0,limit)*.49;
      relief[k]=clamp(active[k]*carve,-cap,cap);
    }
    for(const k of cells)y[k]+=relief[k];
  }
  console.log('[relief]',cells.length,'weathered samples');
}
