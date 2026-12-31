// Survey in metres. The plot map is also the native planting and clearance
// mask. Its 1.25 m pixels are independent of the vegetation draw distance.
import {gradeAlba,carveRocca} from './alba-trail.js';
import {erodeSlopes} from './erosion.js';
import {glacialBasin,surveyShore,easeCuts,nearHut,hutTerrace} from './lago.js';
import {layVines} from './vigne-layout.js';
import {rng,clamp,lerp,smoothstep,fbm2} from '../core/math.js';
import {valleyAt,nearValley,bridge,bridgeHalf,length} from '../road/valle.js';
import {floodplain,waterLevel} from '../road/alba.js';
import {trackDistance} from '../road/tracks.js';

export const grid={x:-1600,z:-2790,w:1001,h:494,step:5};
export const heights=new Float32Array(grid.w*grid.h);
const res=4;
export const layout={x:grid.x,z:grid.z,w:(grid.w-1)*res+1,h:(grid.h-1)*res+1,step:grid.step/res};
export const crops=new Uint8Array(layout.w*layout.h);
const offsets=new Map();
export const parcels=[],workers=[],equipment=[],plots=[];
export const classes=['uncultivated','grain','lucerne','stubble','orchard','track','yard','gravel','lakeshore'];
export const channel=(x,z)=> {
  const i=Math.round((x-layout.x)/layout.step),j=Math.round((z-layout.z)/layout.step);
  return i<0||j<0||i>=layout.w||j>=layout.h?0:crops[j*layout.w+i];
};
export function elevation(x,z){
  const u=clamp((x-grid.x)/grid.step,0,grid.w-1.001),v=clamp((z-grid.z)/grid.step,0,grid.h-1.001);
  const i=Math.floor(u)+Math.floor(v)*grid.w,a=u%1,b=v%1,y=heights,w=grid.w;
  return a+b<1?y[i]*(1-a-b)+y[i+1]*a+y[i+w]*b:
    y[i+w+1]*(a+b-1)+y[i+1]*(1-b)+y[i+w]*(1-a);
}
export function point(p,a,b){
  const x=p.x+a*p.dx-b*p.dz,z=p.z+a*p.dz+b*p.dx;
  return [x,elevation(x,z),z];
}
export function excluded(x,z,r=0){
  if(nearHut(x,z,r)||Math.hypot(x-1760,z+1365)<4+r)return true;
  if(Math.abs(x+905)<26+r && Math.abs(z+1332)<19+r)return true;
  if((x+918.4)**2+(z+1210)**2<32 || (x+799)**2+(z+1186)**2<32)return true;
  if(Math.abs(x+1130)<50+r && Math.abs(z+2070)<34+r)return true;
  if(channel(x,z) || Math.hypot(x-275,z+1440)<11+r)return true;
  if(r && (channel(x+r,z)||channel(x-r,z)||channel(x,z+r)||channel(x,z-r)))return true;
  const v=floodplain(x,z);
  return !!v && v.edge<r+3 && elevation(x,z)<v.level+1.2;
}
function visit(area,p,pad,fn) {
  const r=Math.hypot(p.a+pad,p.b+pad);
  for(let j=Math.max(0,Math.floor((p.z-r-area.z)/area.step));j<area.h;j++){
    const z=area.z+j*area.step;
    if(z>p.z+r)break;
    for(let i=Math.max(0,Math.floor((p.x-r-area.x)/area.step));i<area.w;i++){
      const x=area.x+i*area.step;
      if(x>p.x+r)break;
      const u=(x-p.x)*p.dx+(z-p.z)*p.dz;
      const v=(z-p.z)*p.dx-(x-p.x)*p.dz;
      const edge=Math.max(Math.abs(u)-p.a,Math.abs(v)-p.b);
      if(edge<=pad)fn(i+j*area.w,u,v,edge,x,z);
    }
  }
}

// Remove the sharp seam between the grading strip and the rolling hills.
// This is a mesh operation: tyre heights, tree roots and rendering all read it.
function smoothHills(){
  const w=grid.w;
  const weights=new Float32Array(heights.length);
  for(let j=2;j<grid.h-2;j++)for(let i=2;i<w-2;i++){
    const x=grid.x+i*5,z=grid.z+j*5,n=nearValley(x,z);
    const bank=floodplain(x,z);
    weights[i+j*w]=smoothstep(16,52,n?n.d:100)*smoothstep(-330,-410,z)*
      (bank?smoothstep(9,53,bank.edge):1);
  }
  for(const step of [2,2,2,1,1]){
    const original=heights.slice();
    for(let i=0;i<heights.length;i++)if(weights[i]){
      const mean=(original[i-step]+original[i+step]+original[i-step*w]+original[i+step*w])*.25;
      heights[i]=lerp(original[i],mean,weights[i]*.67);
    }
  }
}

// Pocket vineyards, lavender and olive terraces on the slopes over the road.
// [from, to, side, near, far, cell along, cell up, crop, cells left to the trees]
const slopes=[[918,1096,1,31,92,9.2,6.8,'vines',
    '12.1 13.1 12.2 13.2 15.2 16.2 17.2 18.2 11.3 12.3 13.3 14.3 15.3 16.3 18.3 11.4 13.4 15.4 16.4 17.4 18.4 10.5 12.5 14.5 '+
    '15.5 17.5 10.6 12.6 16.6 10.7 13.7 14.7 15.7 10.8 13.8 14.8'],
  [1488,1662,1,31,92,9.2,6.7,'vines',
    '0.1 1.1 3.1 4.1 5.1 6.1 9.1 0.2 1.2 3.2 4.2 5.2 0.3 1.3 2.3 3.3 4.3 8.3 9.3 0.4 1.4 2.4 3.4 4.4 5.4 6.4 7.4 8.4 9.4 0.5 '+
    '1.5 2.5 3.5 5.5 6.5 7.5 8.5 10.5 1.6 2.6 5.6 6.6 11.6'],
  [6726,6900,-1,37,83,8.7,9.2,'lavender',
    '2.0 3.0 18.0 19.0 2.1 3.1 18.2 19.2 18.3 3.4 4.4 5.5 6.5 7.5 6.6 7.6 16.6 17.6 18.6'],
  [6132,6304,1,37,97,9.1,6.7,'vines',
    '0.0 1.0 2.0 8.0 9.0 10.0 11.0 15.0 16.0 17.0 18.0 1.1 9.1 10.1 11.1 12.1 14.1 18.1 0.2 1.2 9.2 10.2 11.2 12.2 13.2 15.2 '+
    '16.2 17.2 18.2 0.3 1.3 8.3 9.3 10.3 11.3 12.3 15.3 16.3 17.3 18.3 0.4 1.4 2.4 10.4 11.4 13.4 14.4 15.4 16.4 17.4 18.4 '+
    '0.5 1.5 2.5 3.5 13.5 16.5 17.5 18.5 0.6 1.6 2.6 7.6 8.6 16.6 17.6 18.6 0.7 1.7 7.7 8.7 17.7 0.8 1.8 2.8 17.8']];
function layPlots(){
  const r=rng(80917);
  for(const [from,to,side,near,far,along,up,crop,trees] of slopes){
    const wood=new Set(trees.split(' '));
    const n=Math.round((to-from)/along),k=Math.round((far-near)/up),nodes=[],cells=[];
    for(let j=0;j<=k;j++)for(let i=0;i<=n;i++){
      const edge=near+up*j+1.1*(r()-.5)+2.2*Math.sin(i*.41+from),s=from+along*i+1.5*(r()-.5);
      const {x,z}=valleyAt(s,side*edge),road=nearValley(x,z);
      const steep=Math.hypot(elevation(x+3,z)-elevation(x-3,z),elevation(x,z+3)-elevation(x,z-3))/6;
      nodes.push(steep>.56||excluded(x,z,2.2)||(road&&road.d<road.hw+20)?null:[x,z]);
    }
    for(let j=0;j<k;j++)for(let i=0;i<n;i++){
      const q=[j*(n+1)+i,j*(n+1)+i+1,(j+1)*(n+1)+i+1,(j+1)*(n+1)+i];
      if(!q.every(a=>nodes[a])||wood.has(i+'.'+j))continue;
      // A dirt track runs between closed walls.
      if(q.some((a,e)=>{const [x,z]=nodes[a],[u,v]=nodes[q[(e+1)%4]];return [0,.25,.5,.75].some(t=>trackDistance(lerp(x,u,t),lerp(z,v,t))<5);}))continue;
      cells.push({q,i,j});
    }
    plots.push({crop,side,columns:n+1,nodes,cells});
  }
  for(const {nodes,cells} of plots)for(const {q} of cells){
    const [a,b,c,d]=q.map(i=>nodes[i]);
    for(let v=0;v<=1;v+=.07)for(let u=0;u<=1;u+=.06){
      const at=i=>lerp(lerp(a[i],b[i],u),lerp(d[i],c[i],u),v);
      const o=Math.round((at(1)-layout.z)/layout.step)*layout.w+Math.round((at(0)-layout.x)/layout.step);
      if(!crops[o])crops[o]=6;
    }
  }
}

export function survey(){
  smoothHills();
  const rand=rng(10931);
  function field(s,side,kind,a,b,offset,rotation=0,hero=false) {
    const centre=valleyAt(s,side*offset);
    const angle=Math.atan2(centre.hz,centre.hx)+rotation;
    const p={s,side,kind,a,b,x:centre.x,z:centre.z,dx:Math.cos(angle),dz:Math.sin(angle),angle,hero};
    let low=Infinity,high=-Infinity;
    const h=elevation(p.x,p.z);
    for(let i=-4;i<=4;i++)for(let j=-3;j<=3;j++){
      const [x,y,z]=point(p,i*a/4,j*b/3);
      const n=nearValley(x,z),bank=floodplain(x,z);
      if(z> -408||z< -2620||x< -1540||x>3330||channel(x,z)||
        (n && n.d<n.hw+6.5) || (bank && bank.edge<21))return;
      low=Math.min(low,y);high=Math.max(high,y);
    }
    if(high-low>(hero?32:20))return;
    const gradU=clamp((point(p,a,0)[1]-point(p,-a,0)[1])/(2*a),-.072,.072);
    const gradV=clamp((point(p,0,b)[1]-point(p,0,-b)[1])/(2*b),-.068,.068);
    let conflict=false;
    visit(layout,p,5,k=>{if(crops[k])conflict=true;});
    if(conflict)return;
    const id=parcels.length;
    parcels.push(p);
    // Fit a low-gradient bench to each field and ease the perimeter into the slope.
    visit(grid,p,36,(i,u,v,edge,x,z)=>{
      const n=nearValley(x,z),f=floodplain(x,z);
      let weight=(1-smoothstep(-2,36,edge))*smoothstep(16,27,n?n.d:100);
      if(f)weight*=smoothstep(13,36,f.edge);
      if(edge>0&&channel(x,z))return;
      const y=h+gradU*u+gradV*v+.33*Math.sin(v*.094+u*.043);
      heights[i]=lerp(heights[i],y,weight*.91);
    });
    const lane=-side*(b+2.1);
    const entry=(id%2===0?1:-1)*(a-10);
    visit(layout,p,5,(k,u,v,edge,x,z)=>{
      if(edge<=0)crops[k]=kind;
      if(Math.abs(v-lane)<1.88 && Math.abs(u)<a+1)crops[k]=5;
      if(Math.abs(u-entry)<2 && Math.abs(v-lane)<3.5)crops[k]=5;
    });
    // A drive-in at the lower end of the headland. Never cross the carriageway.
    if(offset<96){
      for(let v=lane;Math.abs(v)<offset;v-=side*.8){
        const [x,,z]=point(p,entry,v);
        const near=nearValley(x,z);
        if(!near || near.d<near.hw+1.2)break;
        for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){
          const k=(Math.round((z-layout.z)/layout.step)+j)*layout.w+Math.round((x-layout.x)/layout.step)+i;
          if(!crops[k])crops[k]=5;
        }
      }
    }
    if(kind===3 || kind===4 || (kind===1 && hero)) {
      const machine=kind===3&&a>45?'combine':'tractor';
      const u=hero?9:-a*.39,v=-side*(b-5.5);
      if(hero||id%3===0){
        const sign=side===1?-1:1;
        const site={...p,u,v,sign,machine};
        equipment.push(site);
        const padY=point(p,u,v)[1];
        visit(grid,p,12,(k,x,z)=>{
          const r=Math.hypot(x-u,z-v);
          if(r<18)heights[k]=lerp(padY,heights[k],smoothstep(6,18,r));
        });
        visit(layout,p,0,(k,x,z)=>{
          if(Math.abs(u-x)<8.2 && Math.abs(v-z)<5.3)crops[k]=6;
        });
        const start=u-7,end=u+14;
        if(hero || id%2===0)workers.push({farmer:true,a:start,b:end,speed:.67+rand()*.39,at:t=>point(p,t,lane)});
      }
    }
    return p;
  }
  const offer=(s,dir,kind,a,b,d)=>{
    for(const length of [a,.83*a,.66*a]){
      for(const delta of [0,6,12,-3])if(field(s,dir,kind,length,b,d+delta,0,true))return;
    }
  };
  // Productive plains, with meadow and wooded stretches deliberately left between farms.
  offer(4020,1,1,89,29,59);
  offer(4012,-1,3,76,27,59);
  offer(3814,-1,1,79,31,63);
  offer(3798,1,4,67,24,56);
  offer(3550,1,2,82,35,69);
  offer(1790,-1,4,59,29,60);
  offer(2125,1,3,72,32,68);
  offer(5430,1,1,69,36,76);
  offer(6660,-1,3,67,31,70);
  offer(7020,1,4,64,32,64);
  offer(7480,-1,1,91,35,78);
  for(const side of [-1,1])for(let s=766;s<length-710;s+=155+rand()*142){
    if(Math.abs(s-bridge)<bridgeHalf+145 || rand()<.24)continue;
    const b=22+rand()*29;
    field(s,side,[1,2,3,1,4,2][Math.floor(rand()*6)],48+rand()*58,b,36+b+rand()*15,(rand()-.5)*.115);
    if(rand()<.68)field(s+18,side,[2,1,3][Math.floor(rand()*3)],65+rand()*45,39+rand()*31,171+rand()*55,(rand()-.5)*.36);
  }
  carveRocca(grid,heights);
  // Ease cuts left by levelling a field. Protect the deck approaches,
  // stream bed and the machine pads. Relax the steep side of each edge
  // without smoothing out the undulations on low slopes.
  const steep=[];
  for(let j=2;j<grid.h-2;j++)for(let i=2;i<grid.w-2;i++){
    const k=i+grid.w*j,x=grid.x+i*grid.step,z=grid.z+j*grid.step;
    if(Math.max(...[1,-1,grid.w,-grid.w].map(d=>Math.abs(heights[k+d]-heights[k])))<2.1)continue;
    if(channel(x,z)===6 || (nearValley(x,z)?.d??100)<18 || (floodplain(x,z)?.edge??100)<15)continue;
    steep.push(k);
  }
  for(let j=0;j<7;j++){
    const old=heights.slice();
    for(const k of steep){
      let change=0;
      for(const d of [1,-1,grid.w,-grid.w]){
        const dy=old[k+d]-old[k];
        change+=dy-clamp(dy,-2.65,2.65);
      }
      heights[k]+=.224*change;
    }
  }
  // Resolve resistant beds *after* the agricultural smoothing pass. The
  // continuous road and field platforms get no displacement. Limit each
  // contribution to half the remaining rise budget on every shared edge.
  const old=heights.slice();
  for(const k of steep){
    const x=grid.x+k%grid.w*grid.step,z=grid.z+Math.floor(k/grid.w)*grid.step;
    const y=old[k];
    if(channel(x,z)||(nearValley(x,z)?.d??100)<66||z> -560)continue;
    let rise=0;
    for(const d of [1,-1,grid.w,-grid.w])rise=Math.max(rise,Math.abs(y-old[k+d]));
    const spur=smoothstep(1.94,4.,rise)*smoothstep(174,218,y);
    if(!spur)continue;
    const bend=fbm2(x*.012,z*.017,3)-.5;
    const flutes=fbm2(x*.039+z*.027+bend*.49,z*.014-y*.006,3);
    const cut=1-smoothstep(.015,.29,Math.abs(flutes-.5));
    const bed=y*.077+x*.012-z*.016+bend*.61;
    const seam=bed-Math.floor(bed);
    const lift=spur*(3.9*(.46-cut)+2.75*(smoothstep(.33,.72,seam)-seam));
    const limit=Math.max(0,9.61-rise)*.49;
    heights[k]+=clamp(lift,-limit,limit);
  }
  glacialBasin(grid,heights);
  gradeAlba(grid,heights,elevation,layout,crops,offsets);
  hutTerrace(grid,heights,channel);
  surveyShore(layout,crops,elevation);
  easeCuts(grid,heights,channel);
  // Limit neighbouring height steps across the overlapping thrust sheets
  // before forest placement, weathering and collision mesh extraction.
  easeCuts(grid,heights,channel,-1580,3380,-2775,-1850);
  layVines(grid,heights,layout,crops,elevation);
  layPlots();
  erodeSlopes(grid,heights,channel);
  // Leave exposed gravel at the stream's high-water line.
  for(let j=0;j<layout.h;j++){
    const z=layout.z+j*layout.step;
    if(z> -1000)break;
    for(let i=1350;i<2170;i++){
      const x=layout.x+i*layout.step,v=floodplain(x,z);
      if(v&&v.edge<6&&elevation(x,z)<waterLevel(z)+1.5)crops[j*layout.w+i]=7;
    }
  }
  const counts=classes.map((_,i)=>parcels.filter(p=>p.kind===i).length);
  console.log('[valley farms]',counts.join('/'),'equipment',equipment.map(p=>p.s+' '+p.machine).join(', '),'workers',workers.length);
}
export function maskPixels(){
  const out=new Uint8Array(crops.length*4);
  for(let i=0;i<crops.length;i++){
    const type=crops[i];
    if(type===1)out[4*i]=255;
    if(type===2)out[4*i+1]=255;
    // Vines and olives stand on bare, hoed red earth.
    if(type===3 || type===4 || type===6)out[4*i+2]=255;
    if(type===5 || type===7 || type===8)out[4*i+3]=255;
  }
  // With alpha set these are track offsets, never crop varieties.
  for(const [k,v] of offsets)out[4*k]=v;
  return out;
}
export function headings(){
  const values=new Float32Array(heights.length);
  for(const p of parcels)visit(grid,p,7,k=>values[k]=p.angle);
  return values;
}
