// Service track west of the Alba. All distances are in metres. Passing
// under the bridge at station 4540 leaves a full half-span on either side.
import {valleyAt,nearValley} from '../road/valle.js';
import {floodplain} from '../road/alba.js';
import {lerp,clamp,smoothstep,noise2} from '../core/math.js';

const cross=(s,u)=>{
  const p=valleyAt(s,u);
  return [p.x,p.z];
};
const controls=[
  cross(4866,-10.7),cross(4866,-24),[149,-1620],[186,-1584],
  [199,-1513],[257,-1424],[316,-1413],[364,-1445],[406,-1440],
  [433,-1480],[419,-1576],[443,-1650],cross(4540,-28),cross(4540,0),cross(4540,31),
  [386,-1836],[363,-1915],[363,-1992],[314,-2029],[237,-2015],[144,-1915],
  [88,-1906],[42,-1936],[-65,-1930],[-117,-1884],[-107,-1792],
  cross(5094,37),cross(5094,10.7)
];
export const albaTrail=trace(controls);
// The inside of the eastern hairpin. The southern traverse gains height
// gradually, the exposed northern rim looks down over the tarn.
export const lakeAccess=[1510,2030];
const lakeKnots=[
  cross(lakeAccess[0],-10.7),cross(lakeAccess[0],-44),[2665,-940],[2593,-977],
  [2507,-962],[2438,-894],[2376,-872],[2281,-906],[2194,-898],
  [2134,-846],[2052,-832],[1987,-876],[1919,-883],[1860,-845],
  [1796,-835],[1742,-874],[1684,-911],[1608,-925],[1530,-962],
  [1451,-978],[1393,-1015],[1358,-1089],[1367,-1152],[1427,-1195],
  [1504,-1219],[1576,-1258],[1640,-1270],[1693,-1328],
  [1762,-1350],[1820,-1325],[1853,-1264],[1915,-1237],[1967,-1264],
  [2001,-1342],[2067,-1389],[2126,-1384],[2210,-1327],[2305,-1344],
  [2398,-1410],[2450,-1416],[2534,-1371],[2608,-1383],
  cross(lakeAccess[1],-37),cross(lakeAccess[1],-10.7)
];
export const lagoTrail=trace(lakeKnots);
// Via degli Archi climbs the western saddle and drops through the
// central opening. Keep clear of the groves, farm yards and cereal plots.
export const archesTrail=trace([
  cross(6280,-10.7),cross(6280,-29),[-1075,-1304],[-1056,-1245],
  [-1022,-1190],[-980,-1180],[-925,-1202],[-861,-1204],[-790,-1178],
  [-718,-1182],[-635,-1223],[-580,-1201],[-524,-1144],[-482,-1130],
  [-450,-1130],[-418,-1130],[-376,-1146],[-310,-1187],[-261,-1179],
  [-218,-1137],[-136,-1100],[-82,-1117],[-15,-1151],[86,-1124],
  [165,-1075],[290,-1040],[350,-992],[433,-974],[540,-919],
  [632,-909],[700,-868],[683,-791],cross(8490,-45),cross(8490,-10.7)
]);
// Two mouths on the existing saddle road. Descend past the farmhouse
// and round the rows below the cypress windbreak before climbing back.
export const vigneTrail=trace([
  [-925,-1202],[-946,-1222],[-968,-1258],[-954,-1294],
  [-925,-1309],[-904,-1312],[-879,-1315],[-851,-1334],[-851,-1366],
  [-888,-1390],[-921,-1407],[-934,-1435],[-916,-1464],[-877,-1476],
  [-827,-1451],[-796,-1401],[-802,-1346],[-820,-1294],[-807,-1221],[-790,-1178]
]);
// The old supply road reaches the gate from the wooded side, crosses
// the courtyard and winds back down the exposed face to SS 48.
export const roccaTrail=trace([
  cross(6174,10.7),cross(6174,35),[-1188,-1482],[-1229,-1527],
  [-1247,-1604],[-1294,-1661],[-1375,-1693],[-1423,-1740],
  [-1420,-1810],[-1364,-1872],[-1359,-1942],[-1404,-2015],
  [-1384,-2061],[-1324,-2098],[-1263,-2108],[-1217,-2080],
  [-1172,-2070],[-1130,-2070],[-1088,-2070],[-1025,-2098],
  [-979,-2092],[-919,-2044],[-903,-1989],[-927,-1931],
  [-911,-1893],[-846,-1875],[-791,-1896],[-746,-1882],
  [-716,-1826],cross(5706,39),cross(5706,10.7)
]);

// Jurassic cap rock above softer marls. The plateau is continuous
// with the survey. The channels fan out as they reach the valley floor.
export function carveRocca(grid,heights){
  const {w,h,x:x0,z:z0,step}=grid;
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const x=x0+i*step,z=z0+j*step,k=i+j*w;
    if(x< -1580||x> -775||z< -2300||z> -1650)continue;
    const u=x+1130,v=z+2070;
    const meander=noise2(.014*x,.011*z)-.5;
    const rill=noise2((u+.23*v)*.043+meander*1.6,v*.009+39)-.5;
    const radius=Math.hypot(u/292,(v+.13*u)/186);
    const ribs=Math.abs(noise2((u+meander*26)/(48+.065*v),v*.0032)-.5);
    const fan=smoothstep(15,136,v)*smoothstep(1.34,.75,radius);
    const edge=radius+.18*meander+.21*fan*(.27-ribs)+.047*rill;
    const cap=smoothstep(1.16,.24,edge);
    const teeth=smoothstep(.41,.64,edge)*smoothstep(1.27,.77,edge);
    const seam=4.8*cap+.012*u+.007*v+meander*.48;
    const f=seam-Math.floor(seam);
    const lift=cap*(247-heights[k])+teeth*(13*meander+8*(smoothstep(.24,.81,f)-f))+
      fan*((ribs-.22)*33+7*rill);
    const spur=Math.hypot((u+191+.29*v)/108,(v-172)/181);
    const ledge=34*smoothstep(1,.1,spur+.17*meander);
    heights[k]+=Math.max(ledge,lift)*smoothstep(-780,-918,x)*smoothstep(-1660,-1830,z);
    // A flat natural apron, including the return space on the valley side.
    heights[k]=lerp(247,heights[k],smoothstep(1,2.45,Math.hypot(u/60,v/33)));
  }
}
function trace(controls){
  const points=[];
  let length=0;
  for(let i=1;i<controls.length;i++) {
    const a=controls[Math.max(i-2,0)],b=controls[i-1],c=controls[i],d=controls[Math.min(i+1,controls.length-1)];
    const count=Math.ceil(Math.hypot(b[0]-c[0],b[1]-c[1])/2.6);
    for(let j=i===1?0:1;j<=count;j++){
      const t=j/count;
      const [x,z]=b.map((v,k)=>lerp(v,c[k],smoothstep(0,1,t))+
        .5*t*(1-t)*((1-t)*(c[k]-a[k])-t*(d[k]-v)));
      const last=points.at(-1);
      if(last)length+=Math.hypot(x-last.x,z-last.z);
      points.push({x,z,s:length});
    }
  }
  
  return points;
}

// Rasterise a continuous signed distance, retaining the closest segment.
// This avoids stair steps through a hairpin and gaps at polyline joints.
function visitStrip(points,area,r,visit){
  const {x:x0,z:z0,w,step}=area;
  const nearest=new Map();
  for(let n=1;n<points.length;n++){
    const a=points[n-1],b=points[n];
    const dx=b.x-a.x,dz=b.z-a.z,len=b.s-a.s;
    const pad=r+len;
    for(let j=Math.ceil((a.z-pad-z0)/step);j<=(a.z+pad-z0)/step;j++){
      for(let i=Math.ceil((a.x-pad-x0)/step);i<=(a.x+pad-x0)/step;i++){
        const x=x0+i*step,z=z0+j*step,k=i+w*j;
        const t=clamp(((x-a.x)*dx+(z-a.z)*dz)/(len*len));
        const u=x-a.x-t*dx,v=z-a.z-t*dz;
        const dist=Math.hypot(u,v);
        if(dist>r || dist>=(nearest.get(k)?.dist??Infinity))continue;
        nearest.set(k,{x,z,dist,side:(dx*v-dz*u)/len,n,t});
      }
    }
  }
  for(const [k,p] of nearest)visit(k,p,points[p.n-1],points[p.n]);
}

export function gradeAlba(grid,heights,elevation,layout,crops,offsets){
  for(const points of [albaTrail,archesTrail,roccaTrail,vigneTrail,lagoTrail])gradeTrack(points,grid,heights,elevation,layout,crops,offsets);
  for(const p of archesTrail)p.y=elevation(p.x,p.z);
}
function gradeTrack(points,grid,heights,elevation,layout,crops,offsets){
  const vineyard=points===vigneTrail;
  const arches=points===archesTrail;
  const rocca=points===roccaTrail;
  const lake=points===lagoTrail;
  const limit=lake?.127:vineyard?.118:rocca?.125:arches?.129:.159;
  const bed=points.map(p=>elevation(p.x,p.z));
  if(lake){
    // Vertical alignment at the surveyed bends. Smooth and constrain
    // slopes in metres below, independently of the spline sample count.
    const controls=[[0,bed[0]],[5,184],[9,196],[14,228],[17,251],[19,259.7],
      [21,261.4],[23,266],[26,281],[28,284],[31,259],[33,243],
      [36,217],[39,191],[42,bed.at(-1)],[43,bed.at(-1)]];
    const keys=controls.map(([i,y])=>{
      const [x,z]=lakeKnots[i];
      return [points.find(p=>Math.hypot(x-p.x,z-p.z)<.001).s,y];
    });
    let j=1;
    for(let i=0;i<points.length;i++){
      const s=points[i].s;
      while(s>keys[j][0])j++;
      const [start,lo]=keys[j-1],[end,hi]=keys[j];
      bed[i]=lerp(lo,hi,(s-start)/(end-start));
    }
  }
  if(rocca){
    // Distribute the climb over the full approach. A local slope clamp
    // alone would saw a trench through the high point at the gate.
    const gate=points.find(p=>p.x>=-1130 && p.z<-2040).s;
    const length=points.at(-1).s;
    for(let i=0;i<points.length;i++){
      const s=points[i].s;
      const start=s<gate;
      const d=start?s:length-s,run=(start?gate:length-gate)-60;
      const ramp=clamp((d-24)/(run-24));
      const eased=.77*ramp+.23*smoothstep(0,1,ramp);
      bed[i]=lerp(bed[i],lerp(start?bed[0]:bed.at(-1),247,eased),smoothstep(21,91,d));
    }
  }
  // Follow the hillside with short vertical easements. Limit longitudinal
  // gradient, then feather into the original terrain outside the wheel paths.
  for(let pass=0;pass<38;pass++){
    const old=bed.slice();
    for(let i=1;i<bed.length-1;i++){
      const left=points[i].s-points[i-1].s,right=points[i+1].s-points[i].s;
      bed[i]=lerp(old[i],lerp(old[i-1],old[i+1],left/(left+right)),.76);
    }
    for(let i=1;i<bed.length;i++){
      const dh=limit*(points[i].s-points[i-1].s);
      bed[i]=clamp(bed[i],bed[i-1]-dh,bed[i-1]+dh);
    }
    for(let i=bed.length-2;i>=0;i--){
      const dh=limit*(points[i+1].s-points[i].s);
      bed[i]=clamp(bed[i],bed[i+1]-dh,bed[i+1]+dh);
    }
  }
  const reach=lake?79:vineyard?15:rocca?67:25;
  visitStrip(points,grid,reach,(k,{x,z,dist,n,t})=>{
    const v=nearValley(x,z),f=floodplain(x,z);
    const clear=v && (arches || Math.abs(v.s-4540)>50) ? smoothstep(15,28,v.d) : 1;
    const junction=vineyard?smoothstep(1,10,Math.min(points[n-1].s,points.at(-1).s-points[n].s)):1;
    const weight=junction*clear*(1-smoothstep(lake?8:rocca?6:4,reach,dist))*(f?smoothstep(9,24,f.edge):1);
    const y=lerp(bed[n-1],bed[n],t)-Math.min(dist,6)*.017+.052*(noise2(x*.17,z*.19)-.5);
    heights[k]=lerp(heights[k],y,weight);
  });
  visitStrip(points,layout,4.1,(k,{x,z,dist,side})=>{
    const edge=2.65+.59*noise2(x*.053,z*.067);
    if(dist>edge || crops[k])return;
    crops[k]=5;
    offsets.set(k,Math.round(clamp(.5+side/8,.025,.973)*254));
  });
  for(const p of points)p.y=elevation(p.x,p.z);
  console.log(lake?'[Lago]':vineyard?'[Vigne]':rocca?'[Rocca]':arches?'[Archi]':'[Alba]','gravel track',Math.round(points.at(-1).s),'m');
}
