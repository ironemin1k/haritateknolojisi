// Sample the triangles sent to the renderer, including the narrow cliff strips.
// Use a second, coarser field for the mountains beyond the settled coast.
function heightField(world,store,x,z,w,h,step){
  const data=new Float32Array(w*h).fill(-50);
  const paint=(mesh,street=false)=>{
    const g=mesh.geometry, a=g.attributes.position.array,ix=g.index.array;
    const info=street?g.attributes.info.array:null;
    for(let k=0;k<ix.length;k+=3){
      const i=ix[k]*3, j=ix[k+1]*3, l=ix[k+2]*3;
      if(street && (info[2*ix[k]]!==10 || a[i]<-165 || a[i]>345))continue;
      const ax=(a[i]-x)/step,az=(a[i+2]-z)/step;
      const bx=(a[j]-x)/step,bz=(a[j+2]-z)/step;
      const cx=(a[l]-x)/step,cz=(a[l+2]-z)/step;
      const det=(bx-ax)*(cz-az)-(bz-az)*(cx-ax);
      if(Math.abs(det)<1.e-7)continue;
      const left=Math.max(0,Math.ceil(Math.min(ax,bx,cx))),right=Math.min(w-1,Math.max(ax,bx,cx));
      const low=Math.max(0,Math.ceil(Math.min(az,bz,cz))),high=Math.min(h-1,Math.max(az,bz,cz));
      for(let row=low;row<=high;row++)for(let col=left;col<=right;col++){
        const b=((col-ax)*(cz-az)-(row-az)*(cx-ax))/det;
        const c=((row-az)*(bx-ax)-(col-ax)*(bz-az))/det;
        if(b<-.0001||c<-.0001||b+c>1.0001)continue;
        const id=row*w+col, y=a[i+1]*(1-b-c)+a[j+1]*b+a[l+1]*c;
        if(!street||Math.abs(y-data[id])<1.65)data[id]=Math.max(data[id],y);
      }
    }
  };
  paint(world.terrain);
  for(const mesh of world.strips)if(!mesh.geometry.userData.solids)paint(mesh);
  for(const mesh of world.buildings)paint(mesh,true);
  return {x,z,w,h,step,data:store(data)};
}

export function landscape(w,r,store){
  const solids=[],flowers=[],surfaces=[];
  for(const mesh of w.buildings){
    const g=mesh.geometry;
    if(!g.userData.solids?.length) continue;
    const buf=r.backend.get(g.attributes.position).buffer.id;
    const info=r.backend.get(g.attributes.info).buffer;
    if(info)surfaces.push([buf,info.id,r.backend.get(g.attributes.normal).buffer.id]);
    for(const o of g.userData.solids){
      if(o[0]==='bloom'||o[0]==='flower')flowers.push([buf,o[1],o[2],o[3],o[4],o[5],o[8],2*o[9],o[0]==='bloom']);
      else solids.push([buf,...o]);
    }
  }
  // An overhang needs volume contacts, otherwise sampling the highest
  // point in each column would replace the passage below it with land.
  for(const mesh of w.strips){
    const g=mesh.geometry;
    if(!g.userData.solids)continue;
    const buf=r.backend.get(g.attributes.position).buffer.id;
    for(const section of g.userData.solids)solids.push([buf,...section]);
  }
  const trees=[];
  for(const mesh of w.trees){
    const attr=mesh.instanceMatrix,buffer=r.backend.get(attr).buffer;
    if(!buffer)continue;
    const trunk = mesh.geometry.userData.trunk;
    if (!trunk) throw new Error('Missing tree dimensions');
    trees.push([buffer.id,attr.count,...trunk]);
  }
  // Reuse the actual render transforms, including the two independent
  // wheel instances of every parked scooter. No parallel placement list.
  const instanceId = mesh => {
    const buffer=r.backend.get(mesh.instanceMatrix).buffer;
    if(!buffer)throw new Error('Missing world instance buffer');
    return buffer.id;
  };
  const parked=[];
  for(let i=0;i<w.traffic.parked.length;i+=2){
    const body=w.traffic.parked[i], wheels=w.traffic.parked[i+1];
    if(wheels.count!==body.count*2)throw new Error('Scooter wheel count');
    parked.push([instanceId(body),instanceId(wheels),body.count]);
  }
  const brush=[];
  for(const mesh of w.plants){
    if(mesh.geometry.userData.trunk)continue;
    const g=mesh.geometry;
    if(!g.boundingBox)g.computeBoundingBox();
    const {min,max}=g.boundingBox;
    brush.push([instanceId(mesh),mesh.count,Math.max(max.x-min.x,max.z-min.z)*.5,max.y,mesh.reach===150]);
  }
  console.log('[contact] '+parked.reduce((n,a)=>n+a[2],0)+' scooters, '+brush.reduce((n,a)=>n+a[1],0)+' ground plants');
  console.log('[world] '+solids.length+' solids, '+trees.length+' tree patches');
  const land=w.terrain.geometry;
  const {stitches,...grid}=land.userData.outer;
  const outer={...grid,positions:r.backend.get(land.attributes.position).buffer.id,stitches:store(stitches)};
  return {solids, trees, parked, brush, flowers, surfaces, outer, terrain:[heightField(w,store,-440,-480,2941,1281,1),
                                  heightField(w,store,-7400,-6100,1851,963,8)]};
}
