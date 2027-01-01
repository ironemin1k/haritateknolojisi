// Run from the repository root with Node 24 and webgpu 0.6.2.
// Optional argument: directory with a different shaders/ tree, same world.
import {create,globals} from 'webgpu'
import {readFileSync,openSync,readSync,closeSync} from 'node:fs'
import {join} from 'node:path'
import assert from 'node:assert/strict'

Object.assign(globalThis,globals)
const gpu=create(process.platform==='linux'?['backend=vulkan']:[])
const adapter=await gpu.requestAdapter()
const device=await adapter.requestDevice({requiredFeatures:['texture-compression-bc']})
device.addEventListener('uncapturederror',e=>{console.error(e.error.message);process.exit(1)})
const read=f=>readFileSync(f,'utf8')
const shader=name=>read(join(process.argv[2]||'.','shaders',name+'.wgsl'))
const frame=shader('frame')
const shaderPart=(text,start,end)=>{
  const a=text.indexOf(start), b=text.indexOf(end,a)
  assert(a>=0&&b>a)
  return text.slice(a,b)
}
const entries=[{binding:1,resource:device.createSampler({
  addressModeU:'repeat',addressModeV:'repeat',minFilter:'linear',magFilter:'linear',
  mipmapFilter:'linear',maxAnisotropy:4
})}]
for(const [name,key,binding] of [['scans','ground',15],['scans','groundNormal',16],['maps','noise',17]]){
  const root='bin/data/wild/'+name
  const q=JSON.parse(read(root+'.json')).textures[key]
  const fd=openSync(root+'.bin','r')
  const t=device.createTexture({size:[q.w,q.h,q.layers],format:q.format,mipLevelCount:q.mips,
    usage:GPUTextureUsage.TEXTURE_BINDING|GPUTextureUsage.COPY_DST})
  const block=q.format.startsWith('bc')?4:1
  for(const [layer,levels] of q.levels.entries())for(const [mipLevel,[offset,n]] of levels.entries()){
    const size=[q.w,q.h].map(d=>Math.max(block,d>>mipLevel))
    const data=Buffer.allocUnsafe(n)
    assert.equal(readSync(fd,data,0,n,offset),n)
    device.queue.writeTexture({texture:t,mipLevel,origin:[0,0,layer]},data,{bytesPerRow:n*block/size[1]},size)
  }
  closeSync(fd)
  entries.push({binding,resource:t.createView()})
}
// Keep the world position and the derivatives fixed while crossing each LOD.
// Also sample one *physical* scan period east and north on a horizontal plane.
// Count calls in each invocation of ground(), including both noise and
// surface reads. Counts are per lane before driver optimisations, filtering
// and cache effects. A single texture instruction may read many texels.
function instrument(source){
  return source.replaceAll('textureSampleLevel(', 'measureLevel(').replaceAll('textureSampleGrad(', 'measureGrad(')
}
const code=[
  `var<private> taps:u32;
  fn measureLevel(t:texture_2d<f32>,s:sampler,p:vec2f,l:f32) -> vec4f {
    taps++;
    return textureSampleLevel(t,s,p,l);
  }
  fn measureGrad(t:texture_2d_array<f32>,s:sampler,p:vec2f,l:i32,x:vec2f,y:vec2f) -> vec4f {
    taps++;
    return textureSampleGrad(t,s,p,l,x,y);
  }`,
  frame.split('\n').filter(s=>/var (smp|groundMap|groundNormal|noiseMap):/.test(s)).join('\n'),
  shaderPart(frame,'fn unpackNormal','fn landUV'),
  shaderPart(shader('relief'),'const SPAN','fn scanHeight'),
  instrument(shaderPart(shader('ranges'),'struct Sample','fn rows')),
  `@group(0) @binding(0) var<storage,read_write> out:array<vec4f>;
  @compute @workgroup_size(8,8) fn probe(@builtin(global_invocation_id) id:vec3u){
    let layer=i32(id.z%16u);
    let index=id.z/16u;
    let w=SPAN[layer];
    let step_=array<f32,10>(23.99,24.01,59.99,60.01,100.,100.,100.,10.,45.,1200.)[index];
    let offset_=vec2f(select(0.,w,index==5u),select(0.,w,index==6u));
    let p=vec2f(179.31,-313.13)+vec2f(id.xy)*vec2f(1.739,1.379)*w+offset_;
    let px=array<f32,10>(.024,.024,.06,.06,.1,.1,.1,.01,.045,1.2)[index];
    let a=ground(layer,p,vec2f(px,0.),vec2f(0.,px),step_,.5);
    let j=(id.z*4096u+id.y*64u+id.x)*2u;
    out[j]=vec4f(a.c,a.h);
    out[j+1]=vec4f(a.n,f32(taps));
  }`
].join('\n')
const mod=device.createShaderModule({code})
for(const m of (await mod.getCompilationInfo()).messages)console.log(m.message,code.split('\n')[m.lineNum-1])
const pipeline=await device.createComputePipelineAsync({layout:'auto',compute:{module:mod,entryPoint:'probe'}})
const count=16*4096, size=count*10*8*4
const buffer=device.createBuffer({size,usage:GPUBufferUsage.STORAGE|GPUBufferUsage.COPY_SRC})
const dest=device.createBuffer({size,usage:GPUBufferUsage.MAP_READ|GPUBufferUsage.COPY_DST})
entries.push({binding:0,resource:{buffer}})
const enc=device.createCommandEncoder(), pass=enc.beginComputePass()
pass.setPipeline(pipeline)
pass.setBindGroup(0,device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries}))
pass.dispatchWorkgroups(8,8,16*10)
pass.end()
enc.copyBufferToBuffer(buffer,0,dest,0,size)
device.queue.submit([enc.finish()])
await dest.mapAsync(GPUMapMode.READ)
const data=new Float32Array(dest.getMappedRange())
assert(data.every(Number.isFinite))
const error=[0,2].map(i=>{
  let sum=0,peak=0
  for(let s=0;s<count;s++)for(let c=0;c<7;c++){
    const j=(i*count+s)*8+c, d=Math.abs(data[j]-data[j+count*8])
    if(c<3)sum+=d
    peak=Math.max(peak,d)
  }
  return {rgbMAE:sum/(count*3),maxDelta:peak}
})
const luma=j=>data[j]*.2126+data[j+1]*.7152+data[j+2]*.0722
const corr=(layer,axis)=>{
  let a=0,b=0,aa=0,bb=0,ab=0
  const n=4096
  for(let s=0;s<n;s++){
    const j=(4*count+layer*n+s)*8
    const x=luma(j),y=luma(j+axis*count*8)
    a+=x;b+=y;aa+=x*x;bb+=y*y;ab+=x*y
  }
  return [(ab-a*b/n)/Math.sqrt((aa-a*a/n)*(bb-b*b/n)),Math.sqrt((aa-a*a/n)/n)]
}
// Only scans actually routed through ground() in the terrain shader.
const layers=[0,2,3,4,5,6,7,8,10,13,15]
const metrics=layers.map(i=>{
  const [x,sigma]=corr(i,1),[z]=corr(i,2)
  return {layer:i,x,z,sigma}
})
const mean=f=>metrics.reduce((a,v)=>a+f(v),0)/metrics.length
function calls(i){
  let sum=0,peak=0
  for(const layer of layers)for(let s=0;s<4096;s++){
    const taps=data[(i*count+layer*4096+s)*8+7]
    sum+=taps
    peak=Math.max(peak,taps)
  }
  return {mean:sum/(4096*layers.length),peak}
}
const samples={m10:calls(7),m45:calls(8),m100:calls(4),m1200:calls(9)}
const meanAbsoluteCorrelation=mean(m=>(Math.abs(m.x)+Math.abs(m.z))/2)
console.log(JSON.stringify({samples,distance24:error[0],distance60:error[1],
  meanAbsoluteCorrelation,contrast:mean(m=>m.sigma),metrics},null,2))
if(!process.argv[2]){
  // Regression gates for this fixed camera sweep and the harita-v1 scans.
  for(const transition of error)assert(transition.maxDelta<.002)
  assert(meanAbsoluteCorrelation<.08)
  assert(mean(m=>m.sigma)>.045)
  assert(samples.m10.mean>=3 && samples.m10.peak<=5 && samples.m45.peak<=10)
  assert(samples.m1200.mean<samples.m100.mean)
}
dest.unmap()
device.destroy()
process.exit(0)
