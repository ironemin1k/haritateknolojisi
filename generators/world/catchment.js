// Bake the hydrology once from the final tyre mesh, after field grading.
// R root-zone moisture, G exposed marl, B sky occlusion, A crown shadow.
import {grid, heights, elevation, channel} from './fields.js';
import {floodplain} from '../road/alba.js';
import {clamp, fbm2, smoothstep} from '../core/math.js';

const {w,h,step}=grid;
const cell=step/2;
export const width=w*2-1, height=h*2-1;
export const basin=new Uint8Array(width*height*4);
export const soilWater=new Float32Array(w*h);
const bare=new Float32Array(w*h), cavity=new Float32Array(w*h);
const around=[-w-1,-w,-w+1,-1,1,w-1,w,w+1];
const distance=[Math.SQRT1_2,1,Math.SQRT1_2,1,1,Math.SQRT1_2,1,Math.SQRT1_2];

export function drainage(){
  basin.fill(0);
  const flux=new Float32Array(w*h).fill(1);
  // Multiple downhill receivers avoid single-pixel staircases. A strict
  // drop makes this a topological order, including basins with no outlet.
  const order=Uint32Array.from(heights,(_,k)=>k);
  order.sort((a,b)=>heights[b]-heights[a]);
  const shares=new Float64Array(8);
  for(const k of order){
    const i=k%w,j=(k/w)|0;
    if(!i||!j||i===w-1||j===h-1)continue;
    let total=0;
    for(let t=0;t<8;t++){
      const drop=Math.max(0,heights[k]-heights[k+around[t]])*distance[t];
      shares[t]=drop*drop;
      total+=shares[t];
    }
    if(total>0)for(let t=0;t<8;t++)flux[k+around[t]]+=flux[k]*shares[t]/total;
  }
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const k=i+j*w,x=grid.x+i*step,z=grid.z+j*step,y=heights[k];
    const dx=(heights[k+(i<w-1?1:0)]-heights[k-(i?1:0)])*.1;
    const dz=(heights[k+(j<h-1?w:0)]-heights[k-(j?w:0)])*.1;
    let bowl=0,shade=0;
    if(i>=12&&i<w-12&&j>=12&&j<h-12)for(let t=0;t<8;t++){
      const d=around[t];
      const a=(heights[k+3*d]-y)/15,b=(heights[k+12*d]-y)/60;
      bowl+=(a+b)*.0625*distance[t];
      shade+=clamp(Math.max(a,b)*distance[t])*.125;
    }
    const rain=smoothstep(.3,5.9,Math.log(flux[k]));
    const meadow=fbm2(.0034*x+.0015*z,.0047*z-.002*x+40,4);
    const bank=floodplain(x,z);
    const wet=bank?smoothstep(63,1,bank.edge)*smoothstep(15,0,y-bank.level):0;
    const m=clamp(.47+1.14*(meadow-.5)+.37*rain+1.24*bowl-.63*dz-.084*Math.abs(dx)+.6*wet);
    const marl=smoothstep(-1230,-1450,z)*smoothstep(-1460,-1340,x)*smoothstep(-85,-383,x);
    soilWater[k]=m;
    bare[k]=clamp(smoothstep(.13,.62,Math.hypot(dx,dz))*(.99-.37*m)+
      .45*marl*(1-m)+.17*rain*smoothstep(.13,.34,Math.abs(dx)+Math.abs(dz)));
    cavity[k]=clamp(shade*1.48+.34*rain);
  }
  for(let j=0;j<height;j++)for(let i=0;i<width;i++){
    const k=(j>>1)*w+(i>>1),a=i&1,b=(j&1)*w;
    const at=4*(i+j*width);
    const read=v=>(v[k]+v[k+a]+v[k+b]+v[k+a+b])*63.75;
    basin[at]=read(soilWater);
    basin[at+1]=read(bare);
    basin[at+2]=read(cavity);
  }
}

export function habitat(x,z){
  const i=Math.round((x-grid.x)/step),j=Math.round((z-grid.z)/step);
  const k=i+j*w;
  if(i<1||j<1||i>=w-1||j>=h-1||bare[k]>.54||channel(x,z))return 0;
  return soilWater[k];
}

// Stamp the footprint of each actual instance, including orchard rows.
// Ambient shade stays anchored under the crown, direct light still uses
// the sun's live cascades. The texture is uploaded after planting.
export function canopyShade(trees){
  for(const mesh of trees){
    const p=mesh.instanceMatrix.array;
    const r=mesh.geometry.userData.trunk[0];
    for(let o=0;o<p.length;o+=16){
      const x=p[o+12],z=p[o+14];
      const i=(x-grid.x)/cell,j=(z-grid.z)/cell;
      if(i<0||i>=width||j<0||j>=height||Math.abs(p[o+13]-elevation(x,z))>4)continue;
      const size=Math.max(1.2,(r*10+1.4)*Math.hypot(p[o],p[o+2])/cell);
      for(let v=Math.max(0,Math.ceil(j-size));v<=Math.min(height-1,j+size);v++)
      for(let u=Math.max(0,Math.ceil(i-size));u<=Math.min(width-1,i+size);u++){
        const intensity=clamp(1-((u-i)**2+(v-j)**2)/(size*size));
        const k=(u+v*width)*4+3;
        basin[k]+=(255-basin[k])*intensity*.89;
      }
    }
  }
}
