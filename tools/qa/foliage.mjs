// Run from the repository root with Node 24 and webgpu 0.6.2 (Dawn).
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { create, globals } from 'webgpu'
Object.assign(globalThis, globals)
const gpu = create(process.platform === 'linux' ? ['backend=vulkan'] : [])
const adapter = await gpu.requestAdapter()
const device = await adapter.requestDevice()
device.addEventListener('uncapturederror', (event) => {
  throw event.error
})
const names = ['bin/data/wild/sky', 'shaders/frame', 'shaders/light', 'shaders/plants', 'shaders/tree']
const shader = names.map((file) => readFileSync(file + '.wgsl', 'utf8')).join('\n')
const probe = `
struct Result {
  coverage:vec4f,
  detail:vec4f,
  light:vec4f,
  tone:vec4f,
}
@group(1) @binding(12) var<storage,read_write> samples:array<Result>;
fn cover(pos:vec2f,seed:u32)->u32{
  return coverage(.5,pos,f32(seed));
}
@compute @workgroup_size(64) fn test(@builtin(global_invocation_id) gid:vec3u) {
  let i=gid.x;
  let pos=vec2f(f32(i%256u),f32(i/256u))+.5;
  // One, two and four overlapping half-covered sprays from the same tree.
  let seed=u32(hash12(pos+7.)*1024.);
  let a=cover(pos,seed^u32(hash12(pos.yx+8.1)*256.));
  let b=cover(pos,seed^u32(hash12(pos.yx*1.7+27.7)*256.));
  let c=cover(pos,seed^u32(hash12(pos*2.13+5.4)*256.));
  let d=cover(pos,seed^u32(hash12(pos*1.414+9.7)*256.));
  samples[i].coverage=vec4f(f32(countOneBits(a)),f32(countOneBits(a|b)),f32(countOneBits(a|b|c|d)),f32(a|b|c|d));
  // Count candidate views, before rejecting empty texture regions.
  // These are branch decisions, not hardware fetches or timings.
  let v=imageVertex(i,3u);
  let used=v.w>vec3f(.07);
  let reads=vec3<bool>(any(v.a.zw!=vec2f(0.)),any(v.b.zw!=vec2f(0.)),any(v.c.zw!=vec2f(0.)));
  let lookups=dot(select(vec3f(0.),vec3f(1.),used),vec3f(1.));
  let requested=dot(select(vec3f(0.),vec3f(1.),used&reads),vec3f(1.));
  samples[i].detail=vec4f(lookups,requested,v.spray.xy);
  // Include looking straight at the sun, wet/dry and leaf/bare.
  let y=f32(i%256u)/127.5-1.;
  let V=vec3f(sqrt(max(0.,1.-y*y)),y,0.);
  let t=f32(i/256u)/255.;
  let n=normalize(vec3f(1.-abs(2.*t-1.),2.*t-1.,0.));
  let wet=select(0.,255.,(i&256u)!=0u);
  let leaf=select(0.,1.,(i&512u)!=0u);
  let lit=foliage(vec3f(.073,.14,.035),n,-V,t,.3,wet+.98,leaf);
  samples[i].light=vec4f(lit,v.f0.x);
  samples[i].tone=v.tint;
}`
const code = 'diagnostic(off, derivative_uniformity);\n' + shader + '\n' + probe
const mod = device.createShaderModule({ code })
const info = await mod.getCompilationInfo()
for (const m of info.messages) console.log(m.type, m.lineNum, m.message)
assert.equal(info.messages.filter((m) => m.type === 'error').length, 0)
const pipeline = await device.createComputePipelineAsync({
  layout: 'auto',
  compute: { module: mod, entryPoint: 'test' },
})
const B = GPUBufferUsage,
  Q = device.queue
function buffer(v, usage = B.STORAGE) {
  const out = device.createBuffer({ size: v.byteLength || v, usage: usage | B.COPY_DST })
  if (v.byteLength) Q.writeBuffer(out, 0, v)
  return out
}
const N = 65536
const sun = new Float32Array(1024)
sun.set([
  0, 1, 0, 12, 3.9, 3.8, 3.6, 0, 0.05, 0.21, 0.6, 0, 0.53, 0.73, 0.94, 0, 1, 0.92, 0.84, 0, 0.49, 0.62, 0.8, 0, 0.4,
  0.35, 0.32, 0,
])
const f = new Float32Array(256)
// Frame offsets in shaders/frame.wgsl. Keep the test outside the shadow maps.
f[12 * 4 + 2] = 2
f[12 * 4 + 3] = 1
const pixelsPerRadian = 1000
f[22 * 4 + 1] = pixelsPerRadian
const plants = new Float32Array(4 * N),
  bits = new Uint32Array(plants.buffer)
const ids = new Uint32Array(2 * N)
// Uniform azimuth, 8 projected radii between 1.2 and 80 px.
// Pairs sit either side of the same atlas boundary in the seam sweep.
const radii = [1.2, 2, 3, 5, 9, 17, 35, 80]
function arrange(seams) {
  for (let i = 0; i < N; i++) {
    const d = pixelsPerRadian / radii[Math.floor(i / 8192)]
    const u = seams ? (2 * (((i >> 1) % 6) + 1)) / 7 - 1 + (i % 2 ? 1 : -1) * 0.0001 : 0
    const a = seams ? Math.atan2(u - 0.13, u + 0.13) : ((i % 8192) * 2 * Math.PI) / 8192
    const y = seams ? (1 - Math.max(Math.abs(u), 0.13)) / Math.hypot((u - 0.13) / 2, (u + 0.13) / 2) : 0
    plants.set([-d * Math.sin(a), -d * y, -d * Math.cos(a)], i * 4)
    // Unit scale, static tree, shared colour seed within each seam pair.
    bits[i * 4 + 3] = (105 << 14) | (((i >> (seams ? 1 : 0)) & 1023) << 22)
    ids[2 * i] = i
    ids[2 * i + 1] = 255
  }
}
arrange(false)
const p = buffer(plants),
  frame = buffer(f, B.UNIFORM)
const k = buffer(new Float32Array([0, 0, 0, 1, 1, 1, 1, 1, 60000, 0, 0, 2, 1, 1, 1, 1]))
const bytes = N * 64
const out = buffer(bytes, B.STORAGE | B.COPY_SRC),
  dst = buffer(bytes, B.MAP_READ)
const shadow = device.createTexture({ size: [4, 4], format: 'depth32float', usage: GPUTextureUsage.TEXTURE_BINDING })
const groups = [
  {
    0: frame,
    3: device.createSampler({ compare: 'less-equal' }),
    5: shadow.createView(),
    7: shadow.createView(),
    31: buffer(sun, B.UNIFORM),
  },
  { 0: p, 1: k, 2: buffer(ids), 3: buffer(96), 12: out },
].map((items, n) =>
  device.createBindGroup({
    layout: pipeline.getBindGroupLayout(n),
    entries: Object.entries(items).map(([i, b]) => ({
      binding: Number(i),
      resource: b instanceof GPUBuffer ? { buffer: b } : b,
    })),
  }),
)
for (const samples of [1, 4]) {
  f[33 * 4 + 3] = samples
  Q.writeBuffer(frame, 0, f)
  if (samples === 4) {
    arrange(true)
    Q.writeBuffer(p, 0, plants)
  }
  const enc = device.createCommandEncoder(),
    pass = enc.beginComputePass()
  pass.setPipeline(pipeline)
  groups.forEach((g, i) => pass.setBindGroup(i, g))
  pass.dispatchWorkgroups(N / 64)
  pass.end()
  enc.copyBufferToBuffer(out, 0, dst, 0, bytes)
  Q.submit([enc.finish()])
  await dst.mapAsync(GPUMapMode.READ)
  const data = new Float32Array(dst.getMappedRange())
  assert(data.every(Number.isFinite))
  const sums = [0, 0, 0],
    depth = radii.map(() => [0, 0])
  let jump = 0,
    swaps = 0
  for (let i = 0; i < N; i++) {
    const n = i * 16
    for (let j = 0; j < 3; j++) {
      sums[j] += data[n + j]
      assert(data[n + 8 + j] >= 0)
      assert(data[n + 12 + j] > 0)
    }
    assert(data[n + 3] < 1 << samples)
    for (let j = 0; j < 2; j++) depth[i >> 13][j] += data[n + 4 + j]
    if (samples === 4 && i % 2) {
      const prev = n - 16
      if (data[n + 11] !== data[prev + 11]) swaps++
      jump = Math.max(jump, Math.hypot(data[n + 6] - data[prev + 6], data[n + 7] - data[prev + 7]))
    }
  }
  const values = sums.map((s) => s / (N * samples))
  console.log({ samples, coverage: values, finite: N })
  assert(Math.abs(values[0] - 0.5) < 0.01)
  assert(Math.abs(values[1] - 0.75) < 0.025)
  assert(Math.abs(values[2] - 0.9375) < 0.025)
  if (samples === 1) {
    console.table(radii.map((radius, i) => ({ radius, eligible: depth[i][0], requested: depth[i][1] })))
    assert(depth[0][1] < depth[0][0])
    assert(depth.at(-1)[1] > 0.95 * depth.at(-1)[0])
  } else {
    console.log('max detail coordinate jump at seam (m)', jump)
    console.log('pairs across cell boundaries', swaps)
    assert.equal(swaps, N / 2)
    assert(jump < 0.0001)
  }
  dst.unmap()
}
device.destroy()
