// Draw the world of bin/data/wild with the shaders of the game, without the game.
// Ground with its relief, woods, grass and everything scattered, houses, near and regional shadows, and the
// passes of generators/post (film.mjs). The sky is the game's own (dome.mjs). Missing here: the sea, cars, people and roots.
//   node tools/qa/rig/render.mjs OUT [--kok DIR] [--dunya DIR] [--boy 1280x720] [scene ...]
// --ham DIR keeps the raw light of every picture for film.mjs. --sure 1 tells what each part of a picture takes.
// --olc FILE draws nothing: it asks raised() of relief.wgsl for 4096 places round the eye of each scene (see check_relief.py).
// A scene with an hour behind it, like sahil@18.8, is drawn in the light of that hour.
// --sastav 0 leaves out the composed stands of tools/karta/sastav.py.
// --kok takes shaders/, src/ and generators/ from another checkout. --dunya takes single parts (woods, plants ...) from elsewhere.
import { create, globals } from 'webgpu'
import { readFileSync, openSync, readSync, writeFileSync, mkdirSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { film, png } from './film.mjs'
import { sky as skyOf } from './dome.mjs'
Object.assign(globalThis, globals)

const HOME = join(dirname(fileURLToPath(import.meta.url)), '../../..')
const args = process.argv.slice(2)
const option = (name, or) => { const i = args.indexOf('--' + name); return i < 0 ? or : args.splice(i, 2)[1] }
const ROOT = option('kok', HOME), WORLD = option('dunya', ''), BARE = option('sastav', '1') === '0', TIMED = option('sure', '0') === '1', RAW = option('ham', ''), PROBE = option('olc', ''), [W, H] = option('boy', '1280x720').split('x').map(Number)
const OUT = args.shift() ?? 'work/rig', SCENES = JSON.parse(readFileSync(join(HOME, 'tools/qa/rig/scenes.json'), 'utf8'))
const wanted = args.length ? args : Object.keys(SCENES)
mkdirSync(OUT, { recursive: true })
const t0 = Date.now(), say = (...a) => console.log(((Date.now() - t0) / 1000).toFixed(1).padStart(6), ...a)

// ---- device
// lavapipe of Mesa 25.2 writes past its alignment in the quad sampler.
process.env.GALLIVM_PERF ??= 'no_aos_sampling'
const gpu = globalThis.gpu = create(process.platform === 'linux' ? ['backend=vulkan'] : []) // Dawn dies with its instance: keep it out of reach of the collector
const adapter = await gpu.requestAdapter()
const limits = {}
for (const k of ['maxTextureDimension2D', 'maxBufferSize', 'maxStorageBufferBindingSize', 'maxSampledTexturesPerShaderStage', 'maxStorageBuffersPerShaderStage', 'maxTextureArrayLayers', 'maxInterStageShaderVariables', 'maxStorageBuffersInVertexStage', 'maxBindingsPerBindGroup']) if (adapter.limits[k] !== undefined) limits[k] = adapter.limits[k]
const device = await adapter.requestDevice({ requiredFeatures: ['texture-compression-bc', 'float32-filterable', 'indirect-first-instance'].filter(f => adapter.features.has(f)), requiredLimits: limits })
device.addEventListener('uncapturederror', e => { console.error(e.error.message.slice(0, 3000)); process.exit(1) })
device.lost.then(i => { if (i.reason !== 'destroyed') { console.error('device lost', i.message); process.exit(1) } })
const q = device.queue, TU = GPUTextureUsage, BU = GPUBufferUsage

// ---- data
const parts = {}
function part(name) {
  if (parts[name]) return parts[name]
  const base = WORLD && existsSync(join(WORLD, name + '.json')) ? WORLD : join(HOME, 'bin/data/wild')
  const fd = openSync(join(base, name + '.bin'), 'r')
  return parts[name] = { db: JSON.parse(readFileSync(join(base, name + '.json'), 'utf8')), read: ([at, n]) => { const b = Buffer.from(new ArrayBuffer(n)); for (let k = 0; k < n;) k += readSync(fd, b, k, Math.min(n - k, 1 << 28), at + k); return b } }
}
const tex = {}
function upload(p, name) {
  const t = p.db.textures[name], unit = t.format.startsWith('bc4') ? 8 : t.format.startsWith('bc') ? 16 : 4, block = t.format.startsWith('bc') ? 4 : 1
  const o = tex[name] = device.createTexture({ size: [t.w, t.h, t.layers], format: t.format, mipLevelCount: t.mips, usage: TU.TEXTURE_BINDING | TU.COPY_DST })
  t.levels.forEach((levels, layer) => levels.forEach((range, mipLevel) => {
    const w = Math.ceil(Math.max(1, t.w >> mipLevel) / block) * block, h = Math.ceil(Math.max(1, t.h >> mipLevel) / block) * block
    q.writeTexture({ texture: o, mipLevel, origin: [0, 0, layer] }, p.read(range), { bytesPerRow: w / block * unit, rowsPerImage: h / block }, [w, h])
  }))
}
function raw(name, format, w, h, data, texel) {
  tex[name] = device.createTexture({ size: [w, h], format, usage: TU.TEXTURE_BINDING | TU.COPY_DST })
  q.writeTexture({ texture: tex[name] }, data, { bytesPerRow: w * texel, rowsPerImage: h }, [w, h])
}
function buffer(size, usage, data) { const b = device.createBuffer({ size: Math.max(16, Math.ceil(size / 4) * 4), usage: usage | BU.COPY_DST }); if (data) q.writeBuffer(b, 0, data); return b }
const blank = (format, layers = 1, usage = 0) => device.createTexture({ size: [1, 1, layers], format, usage: TU.TEXTURE_BINDING | TU.COPY_DST | usage })

const land = part('land'), L = land.db.land, heightBytes = land.read(L.heights), rangeBytes = land.read(L.ranges)
const heights = new Uint16Array(heightBytes.buffer), rangesF = new Float32Array(rangeBytes.buffer)
raw('heights', 'r16uint', L.w, L.h, heightBytes, 2); raw('ranges', 'rg32float', L.w / 64, L.h / 64, rangeBytes, 8)
const sky = part('skyline'), far = sky.read(sky.db.packed), farWords = new Uint32Array(far.buffer); raw('far', 'r32uint', 4097, 4097, far, 4)
upload(land, 'normal'); for (const n of ['eco', 'eco2', 'road', 'horizon', 'noise', 'dress', 'mire']) upload(part('maps'), n)
const composed = !BARE && (existsSync(join(WORLD || '.', 'sastav.json')) || existsSync(join(HOME, 'bin/data/wild/sastav.json'))) ? part('sastav') : null
upload(part('pastures'), 'pastures'); if (composed) upload(composed, 'sastav'); else tex.sastav = device.createTexture({ size: [1, 1], format: 'rgba8unorm', usage: TU.TEXTURE_BINDING | TU.COPY_DST }); for (const n of ['ground', 'groundNormal']) upload(part('scans'), n)
for (const n of ['leaf', 'leafNormal', 'bark', 'barkNormal', 'crown', 'crownNormal', 'rock', 'rockNormal']) upload(part('plants'), n)
for (const n of ['build', 'buildNormal']) upload(part('sites'), n)
say('textures')
const height = (x, z) => {
  const u = (x - L.x0) / 2, v = (z - L.z0) / 2, i = Math.floor(u), j = Math.floor(v), a = u - i, b = v - j
  const at = (i, j) => { const r = ((j >> 6) * (L.w / 64) + (i >> 6)) * 2; return rangesF[r] + heights[j * L.w + i] * rangesF[r + 1] }
  return a + b < 1 ? at(i, j) * (1 - a - b) + at(i + 1, j) * a + at(i, j + 1) * b : at(i + 1, j + 1) * (a + b - 1) + at(i + 1, j) * (1 - b) + at(i, j + 1) * (1 - a)
}

// ---- shaders, put together as Wild::Impl::shader does
const file = f => readFileSync(join(ROOT, f), 'utf8')
const surfaces = file('generators/core/surfaces.js'), drainage = ['lattice', 'pavement'].map(k => surfaces.match(new RegExp('export const ' + k + ' = [^`]*`([^`]+)`'))[1]).join('\n')
const shelf = (() => {
  const body = file('src/road_shelves.h').match(/shelves\[\] = \{([\s\S]*?)\n\};|shelves\[\] = \{([\s\S]*?\}\s*)\};/), text = (body[1] ?? body[2])
  const n = text.match(/-?\d*\.\d+(?:e-?\d+)?|-?\d+\.(?!\d)/g).map(Number); let o = 'fn roadBench(p:vec2f, bed:f32) -> f32 { var h=bed;\n'
  if (n.length % 21) throw Error('road_shelves.h ' + n.length)
  const f = v => v.toFixed(8), cubic = c => 'vec4f(' + c.map(v => f(v * 1e5)).join(',') + ')*.00001'
  for (let k = 0; k < n.length; k += 21) {
    const a = n.slice(k, k + 21), [x, z, tx, tz, side] = a, [run, apron, blend, sense] = a.slice(17)
    o += `{let v=p-vec2f(${f(x)},${f(z)}); if(all(abs(v)<vec2f(15.))){let t=vec2f(${f(tx)},${f(tz)});let s=dot(v,t);let basis=vec4f(1.,s,s*s,s*s*s);let d=${f(side)}*dot(v,vec2f(-t.y,t.x))-dot(basis,${cubic(a.slice(5, 9))});`
      + `let sense=${f(sense)};let grade=dot(basis,${cubic(a.slice(9, 13))})+d*dot(basis,${cubic(a.slice(13, 17))})-sense*.012;let factor=(1.-smoothstep(${f(run - 2)},${f(run)},abs(s)))*(1.-smoothstep(1.4,2.6,-d))*(1.-smoothstep(${f(apron)},${f(blend)},d));h+=sense*max(0.,sense*(grade-h))*factor;}}\n`
  }
  return o + 'return h;}\n'
})()
function shader(...names) {
  let code = 'diagnostic(off, derivative_uniformity);\n'
  for (const f of names) {
    if (f === 'land') code += shelf + drainage + '\n' + file('shaders/ranges.wgsl') + '\n' + file('shaders/rut.wgsl') + '\n'
    code += file(f === 'sky' ? 'bin/data/wild/sky.wgsl' : `shaders/${f}.wgsl`) + '\n'
  }
  return device.createShaderModule({ code })
}

// ---- layouts and groups
const V = GPUShaderStage.VERTEX, F = GPUShaderStage.FRAGMENT, C = GPUShaderStage.COMPUTE
const layout = shadows => {
  const e = [{ binding: 0, visibility: V | F | C, buffer: { type: 'uniform' } }, { binding: 1, visibility: V | F | C, sampler: {} }, { binding: 2, visibility: V | F | C, sampler: {} }]
  const t = (binding, visibility, sampleType = 'float', viewDimension = '2d') => e.push({ binding, visibility, texture: { sampleType, viewDimension } })
  t(8, V | F | C, 'uint'); t(9, V | F | C, 'unfilterable-float'); t(18, V | F, 'uint')
  for (const k of [10, 11, 12, 13, 17, 19, 20, 23, 26]) t(k, V | F | C)
  t(24, V | F | C, 'float', '2d-array'); t(27, V | F | C, 'float', '2d-array'); t(28, F, 'float', '2d-array'); t(15, V | F | C, 'float', '2d-array')
  for (const k of [21, 22, 25]) e.push({ binding: k, visibility: k === 25 ? F : V | F | C, buffer: { type: 'read-only-storage' } })
  if (shadows) { e.push({ binding: 3, visibility: V | F, sampler: { type: 'comparison' } }); for (const k of [4, 5, 6, 7]) t(k, V | F, 'depth'); t(16, F, 'float', '2d-array') }
  const s = shadows ? V | F : V | C; t(14, s, 'float', '2d-array'); e.push({ binding: 31, visibility: s, buffer: { type: 'uniform' } })
  return device.createBindGroupLayout({ entries: e })
}
const frameLayout = layout(true), depthLayout = layout(false)
const repeat = device.createSampler({ addressModeU: 'repeat', addressModeV: 'repeat', minFilter: 'linear', magFilter: 'linear', mipmapFilter: 'linear', maxAnisotropy: 8 })
const edge = device.createSampler({ minFilter: 'linear', magFilter: 'linear', mipmapFilter: 'linear' }), compare = device.createSampler({ minFilter: 'linear', magFilter: 'linear', compare: 'less-equal' })
const roads = part('roads'), S = BU.STORAGE, roadCells = buffer(roads.db.cells[1], S, roads.read(roads.db.cells)), roadLine = buffer(roads.db.segments[1], S, roads.read(roads.db.segments)), holes = buffer(1024 * 16, S)
const solar = buffer(812 * 4, BU.UNIFORM), frames = { main: buffer(1024, BU.UNIFORM), near: buffer(1024, BU.UNIFORM), district: buffer(1024, BU.UNIFORM) }
const NEAR = 4096, depthTex = (w, h = w) => device.createTexture({ size: [w, h], format: 'depth32float', usage: TU.RENDER_ATTACHMENT | TU.TEXTURE_BINDING | TU.COPY_SRC })
const nearMap = depthTex(NEAR), districtMap = depthTex(NEAR), noDepth = depthTex(1), prints = blank('rgba8unorm', 2), wake = blank('rgba16float')
function group(frame, mode) {
  const e = [{ binding: 0, resource: { buffer: frame } }, { binding: 1, resource: repeat }, { binding: 2, resource: edge }]
  const t = (binding, t, array) => e.push({ binding, resource: t.createView({ dimension: array ? '2d-array' : '2d' }) })
  t(8, tex.heights); t(9, tex.ranges); t(18, tex.far); t(10, tex.normal); t(11, tex.eco); t(12, tex.eco2); t(13, tex.road); t(17, tex.noise); t(19, tex.sastav); t(20, tex.dress); t(23, tex.mire); t(26, wake)
  t(24, prints, 1); t(27, tex.pastures, 1); t(28, prints, 1); t(15, tex.ground, 1); t(14, tex.horizon, 1)
  for (const [binding, b] of [[21, roadCells], [22, roadLine], [25, holes]]) e.push({ binding, resource: { buffer: b } })
  if (mode) { e.push({ binding: 3, resource: compare }); t(4, noDepth); t(5, mode === 'lit' ? districtMap : noDepth); t(6, noDepth); t(7, mode === 'lit' ? nearMap : noDepth); t(16, tex.groundNormal, 1) }
  e.push({ binding: 31, resource: { buffer: solar } })
  return device.createBindGroup({ layout: mode ? frameLayout : depthLayout, entries: e })
}
const groups = { main: group(frames.main, 'lit'), near: group(frames.near, 'blank'), district: group(frames.district, 'blank') }
const thin = { main: group(frames.main), near: group(frames.near), district: group(frames.district) }
const own = e => device.createBindGroupLayout({ entries: e.map(([kind, visibility], binding) => kind === 'tex' ? { binding, visibility, texture: { viewDimension: '2d-array' } } : { binding, visibility, buffer: { type: kind } }) })
const bind = (layout, list) => device.createBindGroup({ layout, entries: list.map((r, binding) => ({ binding, resource: r instanceof GPUBuffer ? { buffer: r } : r.createView({ dimension: '2d-array' }) })) })

const color = { format: 'rgba16float' }, pipes = [], plain = device.createShaderModule({ code: '@fragment fn none() -> @location(0) vec4f {return vec4f(0.);}' })
function pipeline(code, { vs = 'vs', fs = 'fs', extra = [], buffers = [], strip = false, cull = 'none', shadow = false, base = frameLayout, blend, equal = false }) {
  const p = {}
  pipes.push(device.createRenderPipelineAsync({
    layout: device.createPipelineLayout({ bindGroupLayouts: [base, ...extra] }), vertex: { module: code, entryPoint: vs, buffers },
    primitive: { topology: strip ? 'triangle-strip' : 'triangle-list', cullMode: cull },
    depthStencil: shadow ? { format: 'depth32float', depthWriteEnabled: true, depthCompare: 'less', depthBias: 2, depthBiasSlopeScale: 1.6 } : { format: 'depth32float', depthWriteEnabled: !blend, depthCompare: equal ? 'greater-equal' : 'greater' },
    multisample: { count: shadow ? 1 : 4 }, fragment: { module: fs ? code : plain, entryPoint: fs ?? 'none', targets: [{ ...(shadow ? { format: 'rgba8unorm', writeMask: 0 } : color), ...(blend ? { blend } : {}) }] }
  }).then(r => p.it = r))
  return p
}
const patchLayout = [{ arrayStride: 32, stepMode: 'instance', attributes: [{ format: 'float32x4', offset: 0, shaderLocation: 0 }, { format: 'float32x4', offset: 16, shaderLocation: 1 }] }]
const treeLayout = [{ arrayStride: 28, attributes: [{ format: 'float32x3', offset: 0, shaderLocation: 0 }, { format: 'float32x2', offset: 12, shaderLocation: 1 }, { format: 'snorm8x4', offset: 20, shaderLocation: 2 }, { format: 'unorm8x4', offset: 24, shaderLocation: 3 }] }]
const siteLayout = attributes => [{ arrayStride: 16, attributes }, { arrayStride: 32, stepMode: 'instance', attributes: [{ format: 'float32x4', offset: 0, shaderLocation: 4 }, { format: 'float32x4', offset: 16, shaderLocation: 5 }] }]
const sa = [{ format: 'snorm16x4', offset: 0, shaderLocation: 0 }, { format: 'snorm16x2', offset: 8, shaderLocation: 1 }, { format: 'snorm8x4', offset: 8, shaderLocation: 2 }, { format: 'unorm8x4', offset: 12, shaderLocation: 3 }]
const bankLayout = device.createBindGroupLayout({ entries: [{ binding: 15, visibility: F, texture: { viewDimension: '2d-array' } }] }), bankGroup = device.createBindGroup({ layout: bankLayout, entries: [{ binding: 15, resource: blank('rgba8unorm').createView({ dimension: '2d-array' }) }] })
const R = 'read-only-storage', drawLayout = own([[R, V], [R, V], [R, V], [R, V], ...Array(8).fill(['tex', F])]), cullLayout = own([[R, C], [R, C], [R, C], ['storage', C], ['storage', C], [R, C], ['uniform', C]])
const strewLayout = own([['storage', C], [R, C], ['storage', C], ['storage', C], ['storage', C], ['uniform', C], ['storage', C]]), bladeLayout = own([[R, V]]), siteTex = own([['tex', F], ['tex', F]])

const landCode = shader('sky', 'frame', 'light', 'road', 'relief', 'land', 'landdepth'), treeCode = shader('sky', 'frame', 'light', 'plants', 'tree', 'treedepth', 'stump')
const grassCode = shader('sky', 'frame', 'light', 'road', 'relief', 'plants', 'grass'), siteCode = shader('sky', 'frame', 'light', 'road', 'relief', 'land', 'fronts', 'ironwork', 'adriatic', 'mooring', 'sites'), siteDepthCode = shader('sky', 'frame', 'ironwork', 'adriatic', 'mooring', 'sitedepth')
const P = {
  ground: pipeline(landCode, { extra: [bankLayout], buffers: patchLayout, cull: 'back' }), groundDepth: pipeline(landCode, { vs: 'vsDepth', fs: null, buffers: patchLayout, shadow: true }),
  tree: pipeline(treeCode, { extra: [drawLayout], buffers: treeLayout }), treeDepth: pipeline(treeCode, { extra: [drawLayout], buffers: treeLayout, fs: 'fsDepth', shadow: true }),
  image: pipeline(treeCode, { extra: [drawLayout], vs: 'vsImage', fs: 'fsImage', strip: true }), imageDepth: pipeline(treeCode, { extra: [drawLayout], vs: 'vsImage', fs: 'fsImageDepth', strip: true, shadow: true }),
  grassNear: pipeline(grassCode, { extra: [bladeLayout], vs: 'vsNear' }), grassFar: pipeline(grassCode, { extra: [bladeLayout], vs: 'vsFar' }),
  grit: pipeline(shader('sky', 'frame', 'light', 'road', 'relief', 'land', 'grit'), { extra: [bladeLayout], vs: 'vsGrit', fs: 'fsGrit', cull: 'back' }),
  site: pipeline(siteCode, { extra: [siteTex], vs: 'vsSite', fs: 'fsSite', buffers: siteLayout(sa) }),
  siteDepth: pipeline(siteDepthCode, { vs: 'vsDepth', fs: 'fsSolid', buffers: siteLayout([sa[0], sa[1], sa[3]]), shadow: true, base: depthLayout })
}
// The sky of the game and a plain sheet of sea, so that the horizon is no hole.
const heaven = await skyOf(device, file, join(HOME, 'work')), skyLayout = device.createBindGroupLayout({ entries: [{ binding: 0, visibility: V, buffer: { type: 'uniform' } }, { binding: 1, visibility: F, texture: {} }, { binding: 2, visibility: F, sampler: {} }, { binding: 3, visibility: F, texture: { viewDimension: '3d' } }, { binding: 4, visibility: F, sampler: {} }, { binding: 5, visibility: F, texture: {} }] }); say('sky')
P.sky = pipeline(device.createShaderModule({ code: file('bin/data/wild/sky.wgsl') + file('shaders/frame.wgsl') + heaven.code + `
struct Lens{r:vec4f,u:vec4f,f:vec4f}; @group(1) @binding(0) var<uniform> lens:Lens; @group(1) @binding(1) var dome:texture_2d<f32>; @group(1) @binding(2) var around:sampler; @group(1) @binding(3) var volume:texture_3d<f32>; @group(1) @binding(4) var tile:sampler; @group(1) @binding(5) var bank:texture_2d<f32>;
struct O{@builtin(position) pos:vec4f,@location(0) d:vec3f};
@vertex fn vs(@builtin(vertex_index) i:u32)->O{let p=vec2f(f32(i&1u)*4.-1.,f32(i>>1u)*4.-1.);return O(vec4f(p,0.,1.),lens.f.xyz+lens.r.xyz*p.x+lens.u.xyz*p.y);}
@fragment fn fs(o:O)->@location(0) vec4f{let d=normalize(o.d);
  if(d.y<-.001&&frame.eye.y/-d.y<9e4){let w=frame.eye.xyz+d*(frame.eye.y/-d.y);return vec4f(aerial(mix(vec3f(.006,.045,.085)*(solar.suncol.xyz*.5+solar.skyamb.xyz),atmos(reflect(d,vec3f(0.,1.,0.))),.02+.9*pow(1.+d.y,5.)),frame.eye.xyz,w),2.+log(distance(w,frame.eye.xyz)));}
  return vec4f(skyFrag(frame.eye.xyz+d,frame.eye.xyz,dome,around,volume,tile,bank,around).rgb,1.);}` }), { extra: [skyLayout], equal: true })
const cullPipe = device.createComputePipeline({ layout: device.createPipelineLayout({ bindGroupLayouts: [depthLayout, cullLayout] }), compute: { module: shader('sky', 'frame', 'light', 'plants', 'plantlight', 'cull'), entryPoint: 'main' } })
const strewCode = shader('sky', 'frame', 'light', 'road', 'relief', 'plants', 'plantlight', 'scatter'), strewPL = device.createPipelineLayout({ bindGroupLayouts: [depthLayout, strewLayout] })
const strewPipe = device.createComputePipeline({ layout: strewPL, compute: { module: strewCode, entryPoint: 'main' } }), closePipe = device.createComputePipeline({ layout: strewPL, compute: { module: strewCode, entryPoint: 'close' } })
await Promise.all(pipes); say('pipelines')

// ---- plants
const plantPart = part('plants'), kinds = [], meshes = [], names = [], herbs = [], herbMeshes = [], herbNames = []
const autumn = { larch: [1.95, 1.24, .28, 1], beech: [1.95, 1.08, .28, .96], oak: [1.52, 1.02, .44, .86], ash: [1.88, 1.42, .34, 1], walnut: [1.75, 1.3, .38, 1], poplar: [2.1, 1.52, .24, 1], burch: [2.05, 1.42, .26, 1] }
for (const m of plantPart.db.models) {
  const rock = m.image < 0, shrub = !rock && m.radius * m.scale < 3.2, herb = m.image === -2
  const k = [...m.centre, m.radius, ...m.tint, m.scale, rock ? Math.min(4000, m.radius * m.scale * 420) : shrub ? 420 + m.radius * m.scale * 300 : 60000, rock ? 2 : shrub ? 1 : 0, m.image, m.height, ...(Object.entries(autumn).find(([n]) => m.name.startsWith(n))?.[1] ?? [0, 0, 0, 0])]
  if (herb) { k[8] = 120; k[9] = 1; k[10] = -2; k[15] = -1 }
  const mesh = [0, 1, 2].map(i => m.lods[i] ?? [0, 0, 0])
  if (herb) { herbs.push(k); herbMeshes.push(mesh); herbNames.push(m.name) } else { kinds.push(k); meshes.push(mesh); names.push(m.name) }
}
const wildWoods = file('src/wild_woods.cpp'), strewSize = Number(file('src/wild_parts.h').match(/StrewLayer layers\[(\d+)\]/)[1])
// initScatter: which models lie about small, and how small
for (const [, list, scale, reach] of [...wildWoods.matchAll(/for \(auto name : \{([^}]*)\}\) \{\s*const int k = kindId\(name\);[\s\S]*?tint\.w \*= ([\d.]+)f;[\s\S]*?info\.x = ([\d.]+)f;/g)])
  for (const [, n] of list.matchAll(/"(\w+)"/g)) small(n, scale, reach)
for (const [, n, scale, reach] of wildWoods.matchAll(/small\("(\w+)", ([\d.]+)f, ([\d.]+)f\)/g)) small(n, scale, reach)
function small(n, scale, reach) { const i = names.indexOf(n), k = [...kinds[i]]; k[7] *= Number(scale); k[8] = Number(reach); k[10] = -2; herbs.push(k); herbNames.push(n); herbMeshes.push([meshes[i][1], meshes[i][2], meshes[i][2]]) }
const vertexBuffer = buffer(plantPart.db.vertices[1], BU.VERTEX, plantPart.read(plantPart.db.vertices)), indexBuffer = buffer(plantPart.db.indices[1], BU.INDEX, plantPart.read(plantPart.db.indices))
const woodsPart = part('woods'), pasture = part('pastures'), CELLS = [160, 128], stands = []
let total = 0
for (const [name, reach, tall] of [['trees', 1e9, 34], ['shrubs', 1500, 6], ['rocks', 4200, 24]]) {
  const a = [woodsPart.read(woodsPart.db[name].data)]; if (pasture.db[name]) a.push(pasture.read(pasture.db[name])); if (composed) a.push(composed.read(composed.db[name]))
  const b = Buffer.concat(a), all = new Float32Array(b.buffer, b.byteOffset, b.length / 4), word = new Uint32Array(b.buffer, b.byteOffset, b.length / 4), n = all.length / 4
  const cell = new Uint32Array(n), start = new Uint32Array(20481), lo = new Float32Array(20480).fill(1e9), hi = new Float32Array(20480).fill(-1e9)
  for (let i = 0; i < n; i++) { const c = Math.min(159, Math.max(0, Math.floor((all[i * 4] - L.x0) / 128))) + 160 * Math.min(127, Math.max(0, Math.floor((all[i * 4 + 2] - L.z0) / 128))); cell[i] = c; start[c + 1]++; lo[c] = Math.min(lo[c], all[i * 4 + 1]); hi[c] = Math.max(hi[c], all[i * 4 + 1]) }
  for (let c = 0; c < 20480; c++) start[c + 1] += start[c]
  const at = start.slice(), out = new Uint32Array(n * 4)
  for (let i = 0; i < n; i++) { const o = at[cell[i]]++ * 4; for (let k = 0; k < 4; k++) out[o + k] = word[i * 4 + k]; if ((out[o + 3] >>> 14 & 255) === 255) out[o + 3] -= 1 << 14 }
  stands.push({ name, reach, tall, start, lo, hi, base: total, data: out }); total += n
}
const plantBuffer = buffer(total * 16, S); for (const s of stands) { q.writeBuffer(plantBuffer, s.base * 16, s.data); s.data = null }
const kindBuffer = buffer(kinds.length * 64, S, new Float32Array(kinds.flat())), poses = buffer(4096, S), K = kinds.length, maps8 = ['leaf', 'leafNormal', 'bark', 'barkNormal', 'crown', 'crownNormal', 'rock', 'rockNormal'].map(n => tex[n])
const wood = {}
for (const [id, caps] of [['main', wildWoods.match(/Main\s*\? glm::uvec4\((.*?)\)/)[1].split(',').map(Number)], ['near', [4, 1500, 3000, 60000]], ['district', [4, 64, 4000, 200000]]]) {
  const w = wood[id] = { caps, jobs: buffer(40000 * 16, S), calls: buffer((3 * K + 1) * 20, S | BU.INDIRECT | BU.COPY_SRC), shown: buffer((K * (caps[0] + caps[1] + caps[2]) + caps[3]) * 8, S), info: buffer(240, BU.UNIFORM) }
  w.cull = bind(cullLayout, [plantBuffer, kindBuffer, w.jobs, w.calls, w.shown, poses, w.info]); w.draw = bind(drawLayout, [plantBuffer, kindBuffer, w.shown, poses, ...maps8])
}
// ---- what is strewn round the eye, with the numbers of Wild::Impl::strew
const number = n => Number(wildWoods.match(new RegExp(n + ' = (\\d+)'))?.[1] ?? file('src/wild_parts.h').match(new RegExp(n + ' = (\\d+)'))[1])
const nearBlades = number('nearBlades'), farBlades = number('farBlades'), strewCap = number('strewCap'), strewTotal = number('strewTotal'), HK = herbs.length
const layers = [...wildWoods.matchAll(/d\.layers\[(\d+)\] = \{\{(.*?)\}, \{(.*?)\}\};/g)].map(m => [m[2], m[3]].map(s => s.replace(/float\(herbId\("(\w+)"\)\)/g, (_, n) => { const i = herbNames.indexOf(n); if (i < 0) throw Error('no herb ' + n); return i }).replace(/split \? [\d.]+f : /, '').split(',').map(v => parseFloat(v))))
const herbKinds = buffer(HK * 64, S, new Float32Array(herbs.flat())), strewPlants = buffer(strewTotal * 16, S), strewCalls = buffer(3 * HK * 20 + 52, S | BU.INDIRECT | BU.COPY_SRC), strewShown = buffer(3 * HK * strewCap * 8, S)
const blades = buffer((nearBlades + farBlades + strewCap * 2) * 16, S), strewInfo = buffer(32 + 48 * strewSize, BU.UNIFORM), tally = buffer(16, S | BU.COPY_SRC)
const bi = new Uint16Array(270), one = [0, 1, 2, 1, 3, 2, 2, 3, 4, 3, 5, 4, 4, 5, 6]; bi.forEach((_, i) => bi[i] = 7 * Math.floor(i / 15) + one[i % 15])
const bladeIndex = buffer(540, BU.INDEX, bi), strewGroup = bind(strewLayout, [strewPlants, herbKinds, strewCalls, strewShown, blades, strewInfo, tally]), bladeGroup = bind(bladeLayout, [blades]), herbGroup = bind(drawLayout, [strewPlants, herbKinds, strewShown, poses, ...maps8])
// ---- houses
const sites = part('sites'), siteV = buffer(sites.db.vertices[1], BU.VERTEX, sites.read(sites.db.vertices)), siteI = buffer(sites.db.indices[1], BU.INDEX, sites.read(sites.db.indices)), siteF = buffer(sites.db.frames[1], BU.VERTEX, sites.read(sites.db.frames)), siteGroup = bind(siteTex, [tex.build, tex.buildNormal])
// ---- the net of the ground
const idx = []; for (let k = 0; k < 4; k++) for (let y = 0; y < 32; y++) for (let x = 0; x < 32; x++) { const a = (y + (k >> 1) * 32) * 65 + x + (k & 1) * 32; idx.push(a, a + 65, a + 1, a + 1, a + 65, a + 66) }
const grid = buffer(idx.length * 4, BU.INDEX, new Uint32Array(idx)), patchBuffer = buffer(32 * 16384, BU.VERTEX), bounds = []
{ let w = L.w / 64, h = L.h / 64, b = new Float32Array(w * h * 2)
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let lo = 1e9, hi = -1e9; for (let k = 0; k < 4; k++) { const r = 2 * (Math.min(h - 1, y + (k >> 1)) * w + Math.min(w - 1, x + (k & 1))); lo = Math.min(lo, rangesF[r]); hi = Math.max(hi, rangesF[r] + rangesF[r + 1] * 65535) } b[2 * (y * w + x)] = lo; b[2 * (y * w + x) + 1] = hi }
  bounds.push(b); while (bounds.length < 6) { const o = bounds.at(-1), p = w; w /= 2; h /= 2; b = new Float32Array(w * h * 2); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { let lo = 1e9, hi = -1e9; for (let k = 0; k < 4; k++) { const i = 2 * ((2 * y + (k >> 1)) * p + 2 * x + (k & 1)); lo = Math.min(lo, o[i]); hi = Math.max(hi, o[i + 1]) } b[2 * (y * w + x)] = lo; b[2 * (y * w + x) + 1] = hi } bounds.push(b) } }
const farBounds = [new Float32Array(64 * 64 * 2)]
for (let y = 0; y < 64; y++) for (let x = 0; x < 64; x++) { let lo = 1e9, hi = -1e9; for (let j = 0; j <= 64; j += 2) for (let i = 0; i <= 64; i += 2) { const v = (farWords[(y * 64 + j) * 4097 + x * 64 + i] & 65535) / 16 - 256; lo = Math.min(lo, v); hi = Math.max(hi, v) } farBounds[0][2 * (y * 64 + x)] = lo - 20; farBounds[0][2 * (y * 64 + x) + 1] = hi + 20 }
for (let n = 32; n >= 8; n /= 2) { const o = farBounds.at(-1), b = new Float32Array(n * n * 2); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let lo = 1e9, hi = -1e9; for (let k = 0; k < 4; k++) { const i = 2 * ((2 * y + (k >> 1)) * n * 2 + 2 * x + (k & 1)); lo = Math.min(lo, o[i]); hi = Math.max(hi, o[i + 1]) } b[2 * (y * n + x)] = lo; b[2 * (y * n + x) + 1] = hi } farBounds.push(b) }
say('world', total, 'plants')

// ---- vectors; matrices are columns
const sub = (a, b) => a.map((v, i) => v - b[i]), add = (a, b, k = 1) => a.map((v, i) => v + b[i] * k), dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0), cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = a => { const n = Math.hypot(...a); return a.map(v => v / n) }
const mul = (a, b) => { const o = Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o }
const view = (e, f, u = [0, 1, 0]) => { const s = unit(cross(f, u)), t = cross(s, f); return [s[0], t[0], -f[0], 0, s[1], t[1], -f[1], 0, s[2], t[2], -f[2], 0, -dot(s, e), -dot(t, e), dot(f, e), 1] }
const ortho = (w, h, n, f) => [1 / w, 0, 0, 0, 0, 1 / h, 0, 0, 0, 0, -1 / (f - n), 0, 0, 0, -n / (f - n), 1]
const planesOf = m => { const r = k => [m[k], m[4 + k], m[8 + k], m[12 + k]], [x, y, z, w] = [0, 1, 2, 3].map(r); return [add(w, x), sub(w, x), add(w, y), sub(w, y), z, sub(w, z)].map(p => { const n = Math.hypot(p[0], p[1], p[2]) || 1; return p.map(v => v / n) }) }
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }, mix = (a, b, t) => a + (b - a) * t
const boxOut = (planes, lo, hi) => planes.some(p => { let s = p[3]; for (let k = 0; k < 3; k++) s += p[k] * (p[k] > 0 ? hi[k] : lo[k]); return s < 0 })
const boxFar = (e, lo, hi) => Math.hypot(...e.map((v, k) => Math.max(lo[k] - v, v - hi[k], 0)))
const reach = l => l < 0 ? [230, 104, 46, 19][-l - 1] : 560 * (1 << l)

function ground(eye, planes, least, limit) {
  const list = [[], [], [], [], []]
  const data = (x, y, l) => { const w = 2 ** l, e = reach(l); return [x * 64 * w, y * 64 * w, w, l, e * .72, e * .97, 0, 0] }
  const walk = (x, y, l) => {
    const c = Math.max(l, 0), s = c - l, i = 2 * ((y >> s) * (L.w / (64 << c)) + (x >> s)), b0 = bounds[c][i], b1 = bounds[c][i + 1], size = 128 * 2 ** l
    const lo = [L.x0 + x * size, b0 - 2, L.z0 + y * size], hi = [lo[0] + size, b1 + 3, lo[2] + size], d = boxFar(eye, lo, hi)
    if (d > reach(l) && l < 5) return false
    if (d > limit || boxOut(planes, lo, hi)) return true
    if (l === least || d > reach(l - 1)) { list[0].push([d, data(x, y, l)]); return true }
    for (let k = 0; k < 4; k++) if (!walk(2 * x + (k & 1), 2 * y + (k >> 1), l - 1)) { const a = [lo[0] + (k & 1) * size / 2, lo[1], lo[2] + (k >> 1) * size / 2], z = [a[0] + size / 2, hi[1], a[2] + size / 2]; if (!boxOut(planes, a, z)) list[1 + k].push([boxFar(eye, a, z), data(x, y, l)]) }
    return true
  }
  for (let y = 0; y < L.h / 2048; y++) for (let x = 0; x < L.w / 2048; x++) walk(x, y, 5)
  if (limit > 8000) {
    const outer = (x, z, l) => {
      const n = 64 >> l, b = farBounds[l], i = 2 * (z * n + x), st = 1 << l, span = 1024 * st, lo = [-32768 + x * span, b[i] - 112, -32768 + z * span], hi = [lo[0] + span, b[i + 1] + 1, lo[2] + span]
      if (lo[0] >= L.x0 && hi[0] <= L.x0 + 20480 && lo[2] >= L.z0 && hi[2] <= L.z0 + 16384) return
      if (b[i + 1] < -3 || boxOut(planes, lo, hi)) return
      const d = boxFar(eye, lo, hi), end = 4600 * st
      if (l && d < end * .5) { for (let k = 0; k < 4; k++) outer(x * 2 + (k & 1), z * 2 + (k >> 1), l - 1); return }
      const f = l === 3 ? 1e9 : end; list[0].push([d, [x * st * 64, z * st * 64, st, l, f * .71, f * .97, 1, 0]])
    }
    for (let z = 0; z < 8; z++) for (let x = 0; x < 8; x++) outer(x, z, 3)
  }
  return list.map(l => l.sort((a, b) => a[0] - b[0]).map(a => a[1]))
}
function select(id, mode, eye, planes, limit, ppr) {
  const w = wood[id], seen = []
  for (const s of stands) {
    const most = Math.min(limit, s.reach), margin = s.name === 'trees' ? 20 : 6, c = (v, z, n) => Math.min(n - 1, Math.max(0, Math.floor((v - z) / 128)))
    for (let cz = c(eye[2] - most - margin, L.z0, 128); cz <= c(eye[2] + most + margin, L.z0, 128); cz++) for (let cx = c(eye[0] - most - margin, L.x0, 160); cx <= c(eye[0] + most + margin, L.x0, 160); cx++) {
      const i = cz * 160 + cx; let n = s.start[i + 1] - s.start[i]; if (!n) continue
      const lo = [L.x0 + cx * 128 - margin, s.lo[i] - 2, L.z0 + cz * 128 - margin], hi = [lo[0] + 128 + 2 * margin, s.hi[i] + s.tall, lo[2] + 128 + 2 * margin], d = boxFar(eye, lo, hi)
      if (d > most || boxOut(planes, lo, hi)) continue
      const keep = mode === 0 ? Math.min(1, Math.max(.3, 1.35 - d / 5200)) : 1; n = Math.max(1, Math.floor(n * keep)); seen.push([d, s.base + s.start[i], n, Math.floor(100 * (1 / keep) ** .42)])
    }
  }
  seen.sort((a, b) => a[0] - b[0]); const jobs = []; for (const [, f, n, g] of seen) for (let k = 0; k < n; k += 64) jobs.push(f + k, Math.min(64, n - k), g, 0)
  w.count = Math.min(40000, jobs.length / 4); if (w.count) q.writeBuffer(w.jobs, 0, new Uint32Array(jobs.slice(0, w.count * 4)))
  const calls = []; let base = 0; for (let l = 0; l < 3; l++) for (let k = 0; k < K; k++) { const m = meshes[k][l]; calls.push(m[1], 0, m[0], m[2], base); base += w.caps[l] } calls.push(4, 0, 0, base, 0); q.writeBuffer(w.calls, 0, new Uint32Array(calls))
  const info = new ArrayBuffer(240), u = new Uint32Array(info), f = new Float32Array(info); u.set([...w.caps, mode, K, 0, 0]); f.set([ppr, 210, mode === 1 ? 58 : 72, 1.1], 8); q.writeBuffer(w.info, 0, info)
}
// ---- light of Daylight::update, live, in summer unless the scene names another season
const YEAR = { ilkbahar: [[1, 0, .1, 0], 1380, .95, .46], yaz: [[0, 0, 0, 0], 2600, .1, 1], sonbahar: [[0, 1, .16, .22], 1860, .3, .34], kis: [[0, .5, .97, .9], 480, 1.4, .04] }
let solarData
function light(s, eye) {
  const h = s.hour, rain = s.rain ?? 0, arc = (h - 13) * Math.PI / 14, hgt = Math.cos(arc), dark = smooth(.16, -.14, hgt), day = smooth(.31, .83, hgt), year = YEAR[s.season ?? 'yaz']
  const fog = Math.max(.48 * rain, .52 * smooth(3.7, 6.1, h) * smooth(9.4, 6.3, h)), haze = Math.max(day, dark, smooth(.307, 0, hgt) * .72, fog), rise = .262 * Math.max(.014, hgt) / Math.cos(.4 * Math.PI)
  const sun = unit([-.875 * Math.sin(arc) / Math.sin(.4 * Math.PI), rise > .262 ? mix(.262, rise, year[3]) : rise, .408]), col = (a, b, c) => a.map((v, i) => mix(mix(v, b[i], day), c[i], dark)), lerp = (a, b, k) => a.map((v, i) => mix(v, b[i] * (1 - .9 * dark), k))
  const power = smooth(.01, .28, hgt); let suncol = [5.6, 3.72, 2.05].map((v, i) => (mix(v, [3.94, 3.85, 3.63][i], day) * power + [.044, .064, .106][i] * dark) * (1 - .91 * fog) * (1 - .975 * rain))
  let zen = col([.10, .20, .36], [.045, .235, .60], [.006, .014, .045]), hor = col([.60, .47, .38], [.55, .77, .98], [.036, .064, .127]), glow = col([1.5, .8, .34], [.9, .94, 1.04], [.065, .082, .13]).map(v => v * (1 - .93 * rain)), amb = col([.36, .42, .56], [.49, .62, .8], [.034, .052, .104]), gnd = col([.36, .25, .165], [.4, .35, .32], [.044, .032, .025])
  hor = hor.map((v, i) => mix(v, [.51, .59, .64][i], fog)); if (rain) { zen = lerp(zen, [.095, .127, .169], rain); hor = lerp(hor, [.33, .395, .46], rain); amb = lerp(amb, [.31, .379, .465], rain); gnd = lerp(gnd, [.17, .19, .22], rain) }
  const f = new Float32Array(812), put = (at, ...v) => f.set(v.flat(), at); put(0, sun, h); put(4, suncol); put(8, zen, rain); put(12, hor); put(16, glow); put(20, amb); put(24, gnd); put(28, dark, haze, fog, 0); put(32, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1e5, 1e5, 1e5, 1)
  put(96, rain, s.wet ?? rain, 20, 0); put(100, 0, 0, 0, 1); put(784, 0, 0, -1e6, -1e6 + 1); put(788, year[0]); put(792, year[1], 24, 4000, 0); put(796, .76, .65, 20, 40); put(800, 1, 0, 0, 0); put(804, .8, .8, .8, .6, .8, .8, .8, .6)
  if (eye) put(44, -eye[0], -eye[1] - 60, -eye[2], 1)   // the clouds are seen from the car, which hangs out of sight over the eye
  solarData = f; q.writeBuffer(solar, 0, f); return { sun, year, dark, low: smooth(.5, .12, sun[1]) }
}

// ---- targets and the film
const target = (format, count = 1, usage = TU.TEXTURE_BINDING, w = W, h = H) => device.createTexture({ size: [w, h], format, sampleCount: count, usage: TU.RENDER_ATTACHMENT | usage })
const ms = target('rgba16float', 4), msz = target('depth32float', 4), hdr = target('rgba16float', 1, TU.TEXTURE_BINDING | TU.COPY_SRC), sink = { near: target('rgba8unorm', 1, 0, NEAR, NEAR) }
const develop = film(device, file, W, H), lensBuffer = buffer(48, BU.UNIFORM), lensGroup = device.createBindGroup({ layout: skyLayout, entries: [{ buffer: lensBuffer }, ...heaven.entries].map((resource, binding) => ({ binding, resource })) })

for (const name of wanted) {
  const [known, hour] = name.split('@'), s = SCENES[known] && { ...SCENES[known], ...(hour ? { hour: Number(hour) } : {}) }; if (!s) throw Error('no scene ' + name)
  let [ex, ey, ez, tx, ty, tz, fov] = s.lens
  // Heights below 50 m count from the ground where the scene says so.
  if (s.above) { ey += height(ex, ez); ty += height(tx, tz) }
  if (PROBE) ey = height(ex, ez) + 1.5     // the ground beside a wheel, whatever the scene looks at
  const eye = [ex, ey, ez], f = unit(sub([tx, ty, tz], eye)), { sun, year, low, dark } = light(s, eye), th = Math.tan(fov * Math.PI / 360), as = W / H, n = .12, z = 60000
  const proj = [1 / th / as, 0, 0, 0, 0, 1 / th, 0, 0, 0, 0, n / (z - n), -1, 0, 0, z * n / (z - n), 0], vp = mul(proj, view(eye, f)), ppr = Math.min(H / (fov * Math.PI / 180), 1750 * 60 / Math.max(20, fov))
  const shadow = (wide, c, near, farz, snap) => { const x = unit(cross([0, 1, 0], sun)), y = cross(sun, x), t = 2 * wide / NEAR, a = Math.round(dot(c, x) / t) * t, b = Math.round(dot(c, y) / t) * t, at = add(add(x.map(v => v * a), y, b), sun, dot(c, sun)); return mul(ortho(wide, wide, 1, farz), view(add(at, sun, near), sun.map(v => -v))) }
  const flat = unit([f[0], 0, f[2]]), close = shadow(92, add(eye, flat, 62), 420, 840), wide = shadow(690, [Math.round(ex / 320) * 320, height(ex, ez), Math.round(ez / 320) * 320], 1600, 3200)
  // grain: lavapipe has no long filter for slanted ground, one step sharper comes closest to what a card shows
  const write = (id, m, relief, dir) => {
    const d = new Float32Array(256), put = (at, ...v) => d.set(v.flat(), at); put(0, m); put(16, eye, 20); put(20, wide); put(36, wide); put(52, mul(ortho(1, 1, 1, 2), view([0, -9000, 0], [0, 0, -1]))); put(68, close); put(84, 0, -9000, 0, .8); put(88, 0, H / (fov * Math.PI / 180), 0, 0); put(92, sun, dir); put(96, eye, 0); put(100, planesOf(m).flat())
    put(124, year[0]); put(128, year[1], 24, 4000, year[2]); put(132, -1, .5, 0, 4); put(136, relief, 0, 0, .46); q.writeBuffer(frames[id], 0, d); return planesOf(m)
  }
  const planes = { main: write('main', vp, 1, 0), near: write('near', close, 1, 1), district: write('district', wide, 0, 1) }
  const runs = {}; let at = 0; for (const [id, least, limit] of [['main', -4, 1e6], ['near', -4, 400], ['district', 0, 2600]]) { runs[id] = ground(eye, planes[id], least, limit).map(l => { const first = at; if (l.length) q.writeBuffer(patchBuffer, at * 32, new Float32Array(l.flat())); at += l.length; return [first, l.length] }) }
  select('main', 0, eye, planes.main, 1e6, ppr); select('near', 1, eye, planes.near, 600, ppr); select('district', 2, eye, planes.district, 3000, ppr)
  // strew
  const info = new ArrayBuffer(32 + 48 * strewSize), u = new Uint32Array(info), fl = new Float32Array(info); u.set([nearBlades, farBlades, HK, strewCap]); fl.set([ppr, strewTotal, 0, 0], 4); let gs = 0
  layers.forEach(([a, b], k) => { const r = a[0] > 0 && a[1] > 0 ? Math.ceil(a[1] / a[0]) : 0, side = r ? Math.floor((2 * r + 8) / 8) : 0; fl.set([...a, ...b], 8 + 12 * k); u.set([gs, side, gs + side * side, r], 16 + 12 * k); gs += side * side }); q.writeBuffer(strewInfo, 0, info)
  const sc = []; let base = 0; for (let l = 0; l < 3; l++) for (let k = 0; k < HK; k++, base += strewCap) { const m = herbMeshes[k][l]; sc.push(m[1], 0, m[0], m[2], base) } sc.push(270, 0, 0, 0, 0, 60, 0, 0, nearBlades, 60, 0, 0, nearBlades + farBlades); q.writeBuffer(strewCalls, 0, new Uint32Array(sc)); q.writeBuffer(tally, 0, new Uint32Array(4))
  if (PROBE) {
    const n = 4096, out = buffer(n * 32, S | BU.COPY_SRC), back = device.createBuffer({ size: n * 32, usage: BU.COPY_DST | BU.MAP_READ }), at = new Float32Array(n * 4), e = device.createCommandEncoder()
    for (let k = 0, x = .5, z = .5; k < n; k++) { x = (x + .7548776662) % 1; z = (z + .5698402909) % 1; at.set([ex + (x - .5) * 24, 0, ez + (z - .5) * 24, 0], k * 4) }
    const code = device.createShaderModule({ code: ['sky', 'frame', 'light', 'road', 'relief'].map(f => file(f === 'sky' ? 'bin/data/wild/sky.wgsl' : `shaders/${f}.wgsl`)).join('\n') + '@group(1) @binding(0) var<storage,read> places:array<vec4f>; @group(1) @binding(1) var<storage,read_write> found:array<vec4f>; @compute @workgroup_size(64) fn probe(@builtin(global_invocation_id) i:vec3u){let p=places[i.x].xz; let y=landAt(p); found[i.x*2u]=vec4f(p.x,y,p.y,mireAt(p).x); found[i.x*2u+1u]=vec4f(raised(vec3f(p.x,y,p.y)),0.);}' })
    const layout = own([[R, C], ['storage', C]]), c = e.beginComputePass(); c.setPipeline(device.createComputePipeline({ layout: device.createPipelineLayout({ bindGroupLayouts: [depthLayout, layout] }), compute: { module: code, entryPoint: 'probe' } })); c.setBindGroup(0, thin.main); c.setBindGroup(1, bind(layout, [buffer(at.byteLength, S, at), out])); c.dispatchWorkgroups(n / 64); c.end()
    e.copyBufferToBuffer(out, 0, back, 0, n * 32); q.submit([e.finish()]); await back.mapAsync(GPUMapMode.READ); (globalThis.found ??= {})[name] = [...new Float32Array(back.getMappedRange().slice(0))]; writeFileSync(PROBE, JSON.stringify(globalThis.found)); say(name, n, 'places'); continue
  }
  const right = unit(cross(f, [0, 1, 0])), up = cross(right, f); q.writeBuffer(lensBuffer, 0, new Float32Array([...right.map(v => v * th * as), 0, ...up.map(v => v * th), 0, ...f, 0]))
  const under = s.under ?? 0, into = dot(f, sun), exposure = (s.light ?? 1) * mix(mix(.66, .94, smooth(-.8, .1, into)), .64, smooth(.15, .92, into)) * mix(1, 1.42 + .3 * low, under), fill = mix(.25, 1.1, under * .55)

  let enc = device.createCommandEncoder(); const lap = async what => { if (!TIMED) return; q.submit([enc.finish()]); await q.onSubmittedWorkDone(); say('  ' + what); enc = device.createCommandEncoder() }; say('  ready'); let cp = enc.beginComputePass(); cp.setPipeline(cullPipe)
  for (const id of ['main', 'near', 'district']) { cp.setBindGroup(0, thin[id]); cp.setBindGroup(1, wood[id].cull); if (wood[id].count) cp.dispatchWorkgroups(wood[id].count) }
  cp.setBindGroup(0, thin.main); cp.setBindGroup(1, strewGroup); cp.setPipeline(strewPipe); cp.dispatchWorkgroups(gs); cp.setPipeline(closePipe); cp.dispatchWorkgroups(1); cp.end(); await lap('cull')
  const draw = (pass, id) => {
    const main = id === 'main'; pass.setPipeline(main ? P.ground.it : P.groundDepth.it); pass.setBindGroup(0, groups[id]); if (main) pass.setBindGroup(1, bankGroup)
    pass.setVertexBuffer(0, patchBuffer); pass.setIndexBuffer(grid, 'uint32'); runs[id].forEach(([first, n], k) => n && pass.drawIndexed(k ? idx.length / 4 : idx.length, n, k ? (k - 1) * idx.length / 4 : 0, 0, first))
    const w = wood[id]; pass.setPipeline(main ? P.tree.it : P.treeDepth.it); pass.setBindGroup(1, w.draw); pass.setVertexBuffer(0, vertexBuffer); pass.setIndexBuffer(indexBuffer, 'uint32')
    for (let l = main ? 0 : 1; l < 3; l++) for (let k = 0; k < K; k++) if (meshes[k][l][1]) pass.drawIndexedIndirect(w.calls, (l * K + k) * 20)
    pass.setPipeline(main ? P.image.it : P.imageDepth.it); pass.drawIndirect(w.calls, 3 * K * 20)
    pass.setPipeline(main ? P.site.it : P.siteDepth.it); pass.setBindGroup(0, main ? groups.main : thin[id]); if (main) pass.setBindGroup(1, siteGroup); pass.setVertexBuffer(0, siteV); pass.setVertexBuffer(1, siteF); pass.setIndexBuffer(siteI, 'uint16')
    sites.db.chunks.forEach((c, i) => { if (Math.hypot(...sub(c.centre, eye)) - c.radius < (c.reach ?? 12000) * ppr / 1400 && !planes[id].some(p => dot(p.slice(0, 3), c.centre) + p[3] < -c.radius)) pass.drawIndexed(c.count, 1, c.first, c.base ?? 0, i) })
  }
  for (const [id, map] of [['near', nearMap], ['district', districtMap]]) { const p = enc.beginRenderPass({ colorAttachments: [{ view: sink.near.createView(), loadOp: 'clear', storeOp: 'discard' }], depthStencilAttachment: { view: map.createView(), depthLoadOp: 'clear', depthStoreOp: 'store', depthClearValue: 1 } }); draw(p, id); p.end(); await lap('shadow ' + id) }
  const pass = enc.beginRenderPass({ colorAttachments: [{ view: ms.createView(), resolveTarget: hdr.createView(), loadOp: 'clear', storeOp: 'discard', clearValue: [0, 0, 0, 1] }], depthStencilAttachment: { view: msz.createView(), depthLoadOp: 'clear', depthStoreOp: 'discard', depthClearValue: 0 } })
  draw(pass, 'main'); pass.setPipeline(P.tree.it); pass.setBindGroup(0, groups.main); pass.setBindGroup(1, herbGroup); pass.setVertexBuffer(0, vertexBuffer); pass.setIndexBuffer(indexBuffer, 'uint32'); for (let k = 0; k < 3 * HK; k++) if (sc[k * 5]) pass.drawIndexedIndirect(strewCalls, k * 20)
  pass.setPipeline(P.grassNear.it); pass.setBindGroup(1, bladeGroup); pass.setIndexBuffer(bladeIndex, 'uint16'); pass.drawIndexedIndirect(strewCalls, 3 * HK * 20); pass.setPipeline(P.grassFar.it); pass.drawIndirect(strewCalls, 3 * HK * 20 + 20); pass.setPipeline(P.grit.it); pass.drawIndirect(strewCalls, 3 * HK * 20 + 36)
  pass.setPipeline(P.sky.it); pass.setBindGroup(1, lensGroup); pass.draw(3); pass.end(); await lap('picture')
  const back = device.createBuffer({ size: 16, usage: BU.COPY_DST | BU.MAP_READ }); enc.copyBufferToBuffer(tally, 0, back, 0, 16); q.submit([enc.finish()])
  if (TIMED) {   // what a card would have to draw, in millions of triangles: plants near, in the middle, far, pictures; then both shadow maps; then what is strewn round the eye
    const count = async (b, n) => { const r = device.createBuffer({ size: n * 20, usage: BU.COPY_DST | BU.MAP_READ }), e = device.createCommandEncoder(); e.copyBufferToBuffer(b, 0, r, 0, n * 20); q.submit([e.finish()]); await r.mapAsync(GPUMapMode.READ); const v = new Uint32Array(r.getMappedRange().slice(0)); r.destroy(); return v }
    const sum = (v, n) => [0, 1, 2].map(l => { let t = 0; for (let k = 0; k < n; k++) t += v[(l * n + k) * 5] * v[(l * n + k) * 5 + 1] / 3; return +(t / 1e6).toFixed(2) }), m = await count(wood.main.calls, 3 * K + 1), top = [0, 1, 2].map(l => { let t = 0; for (let k = 0; k < K; k++) t += m[(l * K + k) * 5 + 1]; return t })
    say('  triangles', 'main', ...sum(m, K), 'plants', ...top, 'pictures', m[3 * K * 5 + 1], 'near shadow', ...sum(await count(wood.near.calls, 3 * K + 1), K), 'wide shadow', ...sum(await count(wood.district.calls, 3 * K + 1), K), 'strewn', ...sum(await count(strewCalls, 3 * HK), HK))
    const h = await count(strewCalls, 3 * HK); say('  strewn', herbNames.map((n, k) => n + ' ' + [0, 1, 2].map(l => h[(l * HK + k) * 5 + 1]).join('/')).join(', '))
  }
  const look = { lens: [th * as, th], exposure, fill, cam: eye, fwd: f, right, up, cmat: wide }
  if (RAW) {
    mkdirSync(RAW, { recursive: true }); const keep = async (texture, w, h, unit, to) => { const row = w * unit, b = device.createBuffer({ size: row * h, usage: BU.COPY_DST | BU.MAP_READ }), e = device.createCommandEncoder(); e.copyTextureToBuffer({ texture }, { buffer: b, bytesPerRow: row }, [w, h]); q.submit([e.finish()]); await b.mapAsync(GPUMapMode.READ); writeFileSync(join(RAW, name + to), Buffer.from(b.getMappedRange())); b.destroy() }
    await keep(hdr, W, H, 8, '.hdr'); await keep(districtMap, NEAR, NEAR, 4, '.sm'); writeFileSync(join(RAW, name + '.json'), JSON.stringify({ W, H, N: NEAR, ...look, solar: [...solarData] }))
  }
  writeFileSync(join(OUT, name + '.png'), png(await develop(hdr, { ...look, solar, district: districtMap }), W, H)); await back.mapAsync(GPUMapMode.READ); say(name, 'blades', ...new Uint32Array(back.getMappedRange().slice(0))); back.destroy()
}
device.destroy(); process.exit(0)
