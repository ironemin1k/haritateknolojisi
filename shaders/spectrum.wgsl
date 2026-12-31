// Two complex transforms per row. The first pair carries elevation and
// the divergence of horizontal displacement, the second the two slopes.
@group(1) @binding(0) var<storage,read_write> intermediate:array<vec4f>;
@group(1) @binding(1) var previousWater:texture_2d_array<f32>;
@group(1) @binding(2) var seaBands:texture_storage_2d_array<rgba16float,write>;
@group(1) @binding(3) var<uniform> oceanClock:vec4f;
var<workgroup> waveLine:array<vec4f,128>;

fn waveRandom(index:vec2i,band:u32) -> vec2f {
  var h=bitcast<vec2u>(index)*vec2u(1597334677u,3812015801u)+(band+7u)*2246822519u;
  h=(h^(h.yx*2246822519u))*vec2u(3266489917u,668265263u);
  h=(h^(h>>vec2u(16u)))*2246822519u;
  let r=(vec2f((h^(h>>vec2u(13u)))>>vec2u(9u))+.5)/8388608.;
  let a=6.2831853*r.x;
  return sqrt(-2.*log(r.y))*vec2f(cos(a),sin(a));
}
fn modeAt(x:u32,z:u32,band:u32)->vec4f {
  let i=vec2i((vec2u(x,z)+64u)%128u)-64;
  let radius=length(vec2f(i));
  if(radius<=3.||radius>=59.){return vec4f(0.);}
  let dk=6.2831853/waveSize(band);
  let k=vec2f(i)*dk;
  let m=radius*dk;
  // Band-limited Phillips density with a gravity/capillary dispersion
  // relation. Fixed world wave vectors allow the wind to turn in place.
  let heading=dot(k/m,solar.wind.xy);
  let spread=mix(6.,2.4,smoothstep(.34,9.,m));
  let a=sqrt(.034+.966*pow(max(0.,heading),spread));
  let b=sqrt(.034+.966*pow(max(0.,-heading),spread));
  let energy=smoothstep(3.,8.,radius)*(1.-smoothstep(42.,59.,radius));
  let gain=vec3f(.012,.016,.014)[band]*dk*energy/(m*m);
  let phase=sqrt(m*(9.81+.000074*m*m))*solar.wind.z;
  let s=sin(phase); let c=cos(phase);
  let l=waveRandom(i,band)*a; let r=waveRandom(-i,band)*b;
  let h=(l*c+l.yx*vec2f(s,-s)+(r*c+r.yx*vec2f(s,-s))*vec2f(1.,-1.))*gain;
  let ih=vec2f(-h.y,h.x);
  return vec4f(h+m*ih,k.x*ih-k.y*h);
}
fn inverseLine(id:u32) {
  for(var span=1u;span<128u;span*=2u) {
    workgroupBarrier();
    let slot=id%span;
    let j=(id/span)*span*2u+slot;
    let u=waveLine[j]; let v=waveLine[j+span];
    let angle=3.14159265*f32(slot)/f32(span);
    let w=v*cos(angle)+v.yxwz*vec4f(-1.,1.,-1.,1.)*sin(angle);
    waveLine[j]=u+w;
    waveLine[j+span]=u-w;
  }
  workgroupBarrier();
}
@compute @workgroup_size(64)
fn rows(@builtin(workgroup_id) group:vec3u,@builtin(local_invocation_index) id:u32){
  let row=group.x; let band=group.y;
  let j=reverseBits(id)>>25u;
  waveLine[j]=modeAt(id,row,band);
  waveLine[j+1u]=modeAt(id+64u,row,band);
  inverseLine(id);
  let index=band*16384u+id*128u+row;
  intermediate[index]=waveLine[id];
  intermediate[index+8192u]=waveLine[id+64u];
}
fn publishWave(x:u32,z:u32,band:u32){
  let data=waveLine[z];
  let dt=oceanClock.x;
  let drift=solar.wind.xy*vec3f(1.34,.83,.38)[band];
  let uv=(vec2f(f32(x),f32(z))+.5)/128.-drift*dt/waveSize(band);
  let prev=textureSampleLevel(previousWater,smp,uv,i32(band),0.).w;
  let decay=exp(-dt*vec3f(.95,1.54,2.47)[band]);
  let breaking=smoothstep(.088,.176,data.y);
  textureStore(seaBands,vec2i(i32(x),i32(z)),i32(band),vec4f(data.xzw,max(breaking,prev*decay*oceanClock.y)));
}
@compute @workgroup_size(64)
fn columns(@builtin(workgroup_id) group:vec3u,@builtin(local_invocation_index) id:u32){
  let column=group.x; let band=group.y;
  let j=reverseBits(id)>>25u;
  let index=band*16384u+column*128u+id;
  waveLine[j]=intermediate[index];
  waveLine[j+1u]=intermediate[index+64u];
  inverseLine(id);
  publishWave(column,id,band);
  publishWave(column,id+64u,band);
}
