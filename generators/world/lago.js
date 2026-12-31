// Lago di Vetro. Signed shore distance, negative below the water line.
// The lip encloses the low side even where the old ground was below the
// lake. Use the final triangles to decide which side of the shore is wet.
import {clamp,lerp,noise2,fbm2,smoothstep} from '../core/math.js';
export const lake={x:1564,z:-1096,level:256.8,rx:190,rz:110};
export const rifugio={x:1649,z:-1187};
export const nearHut=(x,z,pad=0)=>Math.abs(x-rifugio.x)<8+pad && Math.abs(z-rifugio.z)<6+pad;
export function shore(x,z){
  const a=x-lake.x,b=z-lake.z;
  const u=a+.23*b,v=b-.091*a+7*Math.sin(a*.034);
  const drift=fbm2(x*.022+4,z*.016,4)-.5;
  const notch=24*Math.exp(-(((a+54)/23)**2+((b-48)/34)**2));
  const east=12*Math.exp(-(((a-75)/43)**2+((b+38)/29)**2));
  return Math.hypot(.51*u,v)-67+19*drift+notch+east;
}

export function glacialBasin(grid,h){
  const {w,step}=grid;
  for(let j=0;j<grid.h;j++)for(let i=0;i<w;i++){
    const x=grid.x+i*step,z=grid.z+j*step,k=i+j*w;
    if(Math.abs(x-lake.x)>320||Math.abs(z-lake.z)>214)continue;
    const d=shore(x,z);
    if(d>122)continue;
    const a=x-lake.x,b=z-lake.z;
    const moraine=fbm2(x*.036+2,z*.029,3)-.5;
    const north=smoothstep(-8,-65,b);
    const point=smoothstep(-57,64,a);
    const spit=7.6*smoothstep(1,.12,Math.hypot((a-62+.64*b)/21,(b+13)/11)+.21*moraine);
    const water=-.5*smoothstep(0,9,-d)-4.4*smoothstep(7,49,-d)+spit;
    const back=4.3+17*north+11*point;
    const ridge=smoothstep(6,52,d)*back*(.92+.64*moraine);
    const high=4.2*smoothstep(0,32,d)+ridge;
    const apron=clamp(d,-6,7)*(.095+.065*moraine);
    h[k]=lerp(lake.level+water+apron+high,h[k],smoothstep(20,121,d));
  }
}

// Local height and cover map for reflected rays. This data is populated
// after planting, before the first upload. One texel per square metre.
export const reflection=new Uint8Array(512*512*4);
export const skyline=new Uint8Array(2048*4);
export function reflectBasin(elevation,trees,mesh){
  // Measured silhouette outside the local reflection map. Overlap the
  // angular footprints of coarse vertices on the high watershed.
  const pos=mesh.attributes.position.array;
  for(let i=0;i<pos.length;i+=3){
    if(pos[i+1]<lake.level+2)continue;
    const x=pos[i]-lake.x,z=pos[i+2]-lake.z,d=Math.hypot(x,z);
    if(d<245)continue;
    const az=Math.floor((Math.atan2(x,-z)/(2*Math.PI)+.5)*2048);
    const slope=clamp(Math.round(478*(pos[i+1]-lake.level)/d),0,255);
    const width=Math.min(6,Math.ceil((d<1160?4:19)*325/d));
    for(let j=-width;j<=width;j++){
      const k=((az+j+2048)%2048)*4;
      if(slope<=skyline[k])continue;
      skyline[k]=slope;
      skyline[k+1]=clamp(Math.round(d/18),0,255);
      skyline[k+2]=clamp(Math.round((pos[i+1]-350)*.42),0,255);
      skyline[k+3]=255;
    }
  }
  const encode=y=>clamp(Math.round((y-lake.level)*2+32),0,255);
  const x0=lake.x-256,z0=lake.z-256;
  for(let j=0;j<512;j++)for(let i=0;i<512;i++){
    const x=x0+i+.5,z=z0+j+.5,k=4*(i+j*512),y=elevation(x,z);
    const roof=nearHut(x,z,-1);
    reflection[k]=encode(roof?elevation(rifugio.x,rifugio.z)+6.7-.5*Math.abs(z-rifugio.z):y);
    reflection[k+1]=0;
    reflection[k+2]=roof?255:0;
    reflection[k+3]=y>lake.level+.02?0:255;
  }
  for(const tree of trees){
    const t=tree.instanceMatrix.array,[r,,h]=tree.geometry.userData.trunk;
    for(let i=0;i<t.length;i+=16){
      const x=t[i+12]-x0,z=t[i+14]-z0;
      if(x<0||x>512||z<0||z>512)continue;
      const radius=(r*9+.68)*Math.hypot(t[i],t[i+2]);
      for(let a=Math.max(0,Math.floor(x-radius));a<Math.min(512,x+radius);a++)
      for(let b=Math.max(0,Math.floor(z-radius));b<Math.min(512,z+radius);b++){
        const d=Math.hypot(a+.5-x,b+.5-z)/radius;
        if(d>1)continue;
        const k=(a+512*b)*4,y=encode(t[i+13]+(h+1.9)*t[i+5]*(1-.47*d));
        if(y>reflection[k]){reflection[k]=y;reflection[k+1]=255;}
      }
    }
  }
  // A conservative distance-to-land field skips open water. Never increase
  // the step with ray length on land, which skips thin, distant treetops.
  for(const dir of [1,-1]){
    for(let b=1;b<511;b++)for(let a=1;a<511;a++){
      const i=dir===1?a:511-a,j=dir===1?b:511-b;
      const k=4*(j*512+i)+3;
      reflection[k]=Math.min(reflection[k],1+reflection[k-4*dir],1+reflection[k-2048*dir]);
    }
  }
}

// Shape a walk-out terrace sloping gently from the door to the shore.
// Protect this after trail grading, including the diagonal under the eaves.
export function hutTerrace(grid,y,channel){
  for(let j=0;j<grid.h;j++)for(let i=0;i<grid.w;i++){
    const a=grid.x+i*grid.step-rifugio.x,b=grid.z+j*grid.step-rifugio.z;
    if(Math.abs(a)>49||b< -46||b>52)continue;
    const walk=Math.hypot((a+.52*Math.max(0,b-6))/17,Math.min(0,b+4)/13);
    const apron=1-smoothstep(31,52,b);
    const flat=263.8-6.65*smoothstep(7,34,b);
    const k=j*grid.w+i;
    const target=lerp(flat,Math.min(flat,y[k]),smoothstep(20,31,b));
    y[k]=lerp(y[k],target,(1-smoothstep(.78,2.42,walk))*apron);
  }
  // A shallow open combe on the western side. Preserve the outer bend
  // and the original wet line, lowering only the ground between them.
  for(let j=0;j<grid.h;j++)for(let i=0;i<grid.w;i++){
    const x=grid.x+i*grid.step,z=grid.z+j*grid.step;
    if(x<1370||x>1445||Math.abs(z+1092)>66)continue;
    const k=j*grid.w+i;
    // A triangle may carry the graded track even when this particular
    // vertex is in the meadow. Protect a full cell around each verge.
    let free=12;
    for(let a=-4;a<=4;a++)for(let b=-4;b<=4;b++){
      const dx=a*grid.step*.5,dz=b*grid.step*.5;
      if(channel(x+dx,z+dz)===5)free=Math.min(free,Math.hypot(dx,dz));
    }
    const ramp=smoothstep(1370,1399,x)*(1-smoothstep(1404,1445,x))*smoothstep(7.5,12,free);
    const mask=1-smoothstep(11,49,Math.abs(z+1092+.18*(x-1380)));
    y[k]-=ramp*mask*smoothstep(257.45,259.8,y[k])*(2.05+.29*noise2(x*.12,z*.09));
  }
}

export function surveyShore(layout,crops,elevation){
  const {x,z,rx,rz,level}=lake;
  for(let j=0;j<layout.h;j++){
    const b=layout.z+j*layout.step;
    if(Math.abs(b-z)>rz)continue;
    for(let i=0;i<layout.w;i++){
      const a=layout.x+i*layout.step,k=j*layout.w+i;
      if(Math.abs(a-x)>rx||crops[k])continue;
      const u=a-rifugio.x,v=b-rifugio.z;
      if(Math.abs(u)<7.24 && Math.abs(v)<5.68 ||
         v>4 && v<22 && Math.abs(u+.39*(v-4)+.48*Math.sin(v*.45))<1.53+.75*noise2(a*.6,b*.6)){
        crops[k]=6;
        continue;
      }
      const y=elevation(a,b);
      if(shore(a,b)<16 && y<level+.43+.74*noise2(a*.094,b*.082))crops[k]=8;
    }
  }
}

// Remove steps where neighbouring bends meet on the reverse slope.
// Conserve mass across each over-steep edge, keeping the road and water
// bed fixed. The existing erosion pass respects this slope budget.
export function easeCuts(grid,y,channel,minX=1200,maxX=2790,minZ=-1550,maxZ=-690){
  const {w,step}=grid;
  const start=Math.floor((minX-grid.x)/step),end=Math.ceil((maxX-grid.x)/step);
  for(let pass=0;pass<40;pass++){
    let worst=0;
    for(let j=(minZ-grid.z)/step;j<(maxZ-grid.z)/step;j++)
    for(let i=start;i<end;i++){
      const a=j*w+i;
      for(const b of [a+1,a+w]){
        const slope=y[b]-y[a],excess=Math.abs(slope)-1.49*step;
        if(excess<=.001)continue;
        const x=i*step+grid.x,z=j*step+grid.z;
        const left=channel(x,z),right=channel(x+(b===a+1?step:0),z+(b===a+w?step:0));
        if(left&&right)continue;
        const delta=Math.sign(slope)*excess;
        if(!left)y[a]+=right?delta:delta*.5;
        if(!right)y[b]-=left?delta:delta*.5;
        worst=Math.max(excess,worst);
      }
    }
    if(worst<.03)break;
  }
}
