struct Cull {
  caps: vec4u,      // near, middle, far mesh, image
  mode: vec4u,      // 0 main, 1 close shadows, 2 regional shadows, 3 cube, 4 driving mirror | kinds
  lens: vec4f,      // pixels per radian, near size, far size, smallest size
  receivers: array<vec4f,12>,
};
@group(1) @binding(0) var<storage,read> plants: array<Plant>;
@group(1) @binding(1) var<storage,read> kinds: array<Kind>;
@group(1) @binding(2) var<storage,read> jobs: array<vec4u>;
@group(1) @binding(3) var<storage,read_write> calls: array<atomic<u32>>;
@group(1) @binding(4) var<storage,read_write> shown: array<vec2u>;
@group(1) @binding(5) var<storage,read> poses: array<Pose>;
@group(1) @binding(6) var<uniform> cull: Cull;
fn put(kind:u32,lod:u32,id:u32,fade:u32) {
  let K=cull.mode.y;
  let bucket=select(lod*K+kind,3u*K,lod==3u);
  let slot=atomicAdd(&calls[bucket*5u+1u],1u);
  let cap=cull.caps[lod];
  if(slot>=cap){atomicSub(&calls[bucket*5u+1u],1u);return;}
  var base=0u;
  if(lod>0u){base+=K*cull.caps.x;}
  if(lod>1u){base+=K*cull.caps.y;}
  if(lod>2u){base+=K*cull.caps.z;}
  shown[base+select(kind*cap,0u,lod==3u)+slot]=vec2u(id,fade|canopy);
}
@compute @workgroup_size(64) fn main(@builtin(workgroup_id) g:vec3u,@builtin(local_invocation_index) i:u32) {
  let job=jobs[g.x];
  if(i>=job.y){return;}
  let id=job.x+i;
  var a=plants[id];
  var felled=false;
  var pressed=false;
  var warp=mat4x4f(1.,0.,0.,0., 0.,1.,0.,0., 0.,0.,1.,0., 0.,0.,0.,1.);
  if(((a.w>>14u)&255u)==255u){
    let q=poses[u32(a.p.x)];
    warp=q.m; a=Plant(q.plant.xyz,q.w.x); felled=q.plant.w>=1.;
    pressed=q.plant.w<0.;
  }
  let r=rooted(a);
  let kind=kinds[r.kind];
  let size=r.scale*kind.tint.w*f32(job.z)*.01;
  let c=(warp*vec4f(r.p+turn(kind.centre.xyz,r.yaw)*size,1.)).xyz;
  let radius=kind.centre.w*size;
  let trained=kind.info.y<.5&&r.p.y>540.;
  // A crown on an exposed slope can overhang its original sphere.
  // Reserve room for it in the frustum and shadow tests only. Retain
  // the original projected radius for mesh selection and thinning.
  let bound=radius+select(0.,kind.info.w*size*.57*smoothstep(540.,1140.,r.p.y),trained)
                   +select(0.,kind.info.w*size*.77,pressed);
  for(var k=0;k<6;k++){if(dot(frame.planes[k].xyz,c)+frame.planes[k].w < -bound){return;}}
  let d=max(.1,distance(c,frame.lodEye.xyz)-radius*.3);
  if(d>kind.info.x){return;}
  let s=radius*cull.lens.x/d;
  let image=kind.info.z>=0.;
  // Reuse the six least significant bits of open sun on upland
  // trees for the local slope. Sample once per tree, including
  // shadows. Nine light bits and all eight wetness bits remain.
  var site=0u;
  if(trained){
    let down=textureSampleLevel(landNormal,edgeSmp,landUV(r.p.xz),0.).xy;
    let q=vec2u(round(down*6.));
    site=(q.x<<9u)|(q.y<<12u);
    canopy=site;
  }
  if(cull.mode.x==0u){
    // Grow in from nothing at the edge of view.
    if(s<cull.lens.w){return;}
    canopy=(skyOver(r.p)&select(0xffffffffu,0xffff81ffu,trained))|site;
    // Complementary dithering keeps the two meshes from drawing the same sample.
    var edge=clamp((kind.info.x-d)/(kind.info.x*.22),0.,1.);
    if(edge<1.){put(r.kind,select(2u,3u,image),id,u32(edge*255.));return;}
    // Trees and bushes have three meshes (tools/karta/stabla.py) and a picture. The first two go by the size of a leaf on the screen, for a bush has the
    // same leaves as an oak, and only the last by the size of the whole plant. Stones have three meshes and go by their size alone.
    // Preserve the centre and the visual weight of each transition. Don't
    // submit a second mesh for a nearly invisible fraction of the samples.
    let metre=cull.lens.x/max(.1,distance(c,frame.lodEye.xyz)-radius*.7);
    let full=select(clamp((s-cull.lens.y*.98)/(cull.lens.y*.47),0.,1.),clamp((metre-40.)/12.,0.,1.),image);
    let near=clamp((full-.12)/.76,0.,1.);
    let mid=select(clamp((s-cull.lens.z*.99)/(cull.lens.z*.43),0.,1.),clamp((metre-17.)/6.,0.,1.),image);
    let middle=clamp((mid-.13)/.74,0.,1.);
    // Three photographs laid over each other blur a bush that stands by the road. Its mesh has a few hundred triangles: keep it.
    // A tree has some two thousand, so it changes a little later than before, where its photograph is sharp.
    let small=select(.42,.70,kind.info.y<.5);
    // A photograph facing the camera cannot represent a felled tree.
    let last=select(select(1.,clamp(((s-cull.lens.z*.99*small)/(cull.lens.z*.43*small)-.13)/.74,0.,1.),image),1.,felled||pressed);
    if(near>0.){put(r.kind,0u,id,u32(near*255.));}
    if(near<1.){
      if(near>0.){put(r.kind,1u,id,256u+u32(near*255.));return;}
      if(middle>0.){put(r.kind,1u,id,u32(middle*255.));}
      if(middle<1.){
        if(middle>0.){put(r.kind,2u,id,256u+u32(middle*255.));return;}
        if(last>0.){put(r.kind,2u,id,u32(last*255.));}
        if(last<1.){put(r.kind,3u,id,select(255u,256u+u32(last*255.),last>0.));}
      }
    }
    return;
  }
  if(cull.mode.x==1u){
    if(s<5.){return;}
    for(var k=0u;k<cull.mode.z;k++){
      if(dot(cull.receivers[k].xyz,c)+cull.receivers[k].w < -bound){return;}
    }
    // Outside the foreground the shadow uses the same direction-dependent
    // silhouette as a distant tree. Large nearby canopies retain all branches.
    let detail=select(1.,1.48+1.11*smoothstep(86.,158.,d),image);
    let detailed=felled||pressed||s>cull.lens.z*detail;
    // Only what stands over the road needs the finer bunches in its shadow.
    let fine=select(detailed,detailed&&cull.lens.x/d>26.,image);
    if(detailed||!image){put(r.kind,select(2u,1u,fine),id,255u);}
    else{put(r.kind,3u,id,255u);}
    return;
  }
  if(cull.mode.x==2u){
    if(radius<.8){return;}
    put(r.kind,select(2u,3u,image&&!felled),id,255u);
    return;
  }
  if(cull.mode.x==4u){
    // Atlas texels remain fixed across frames. Subpixel and distant crowns
    // trade coverage continuously rather than vanishing one cell at a time.
    let fade=smoothstep(.80,2.35,s)*(1.-smoothstep(1330.,1730.,d))
             *(1.-smoothstep(kind.info.x*.75,kind.info.x,d));
    if(fade<.004){return;}
    canopy=(skyOver(r.p)&select(0xffffffffu,0xffff81ffu,trained))|site;
    let mesh=select(smoothstep(57.,102.,s),1.,felled||pressed);
    let low=select(2u,3u,image);
    if(mesh<=0.){put(r.kind,low,id,u32(255.*fade));return;}
    let close=select(1u,2u,image);
    if(mesh>=1.){put(r.kind,close,id,u32(255.*fade));return;}
    let cut=u32(255.*mesh);
    put(r.kind,close,id,cut);
    put(r.kind,low,id,256u+cut);
    return;
  }
  if(s<3.){return;}
  canopy=(skyOver(r.p)&select(0xffffffffu,0xffff81ffu,trained))|site;
  put(r.kind,select(2u,3u,image&&!(felled||pressed)),id,255u);
}
