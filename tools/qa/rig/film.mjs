// From the raw light of render.mjs to the picture, with the passes of generators/post: contact shade and bounce, beams in
// the air, bloom and the film curve. Alone it develops raw frames again, so that a change there shows within seconds:
//   node tools/qa/rig/film.mjs OUT RAW [--kok DIR] [scene ...]      RAW is what render.mjs --ham RAW wrote
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { deflateSync } from 'node:zlib'

export function png(rgba, w, h) {
  const table = png.t ??= Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n }), raw = Buffer.alloc(h * (w * 3 + 1))
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) for (let c = 0; c < 3; c++) raw[y * (w * 3 + 1) + 1 + x * 3 + c] = rgba[(y * w + x) * 4 + c]
  const chunk = (n, d) => { const b = Buffer.concat([Buffer.from(n), d]), o = Buffer.alloc(8 + b.length); o.writeUInt32BE(d.length); b.copy(o, 4); let c = ~0; for (const v of b) c = table[(c ^ v) & 255] ^ c >>> 8; o.writeUInt32BE(~c >>> 0, 4 + b.length); return o }
  const head = Buffer.alloc(13); head.writeUInt32BE(w); head.writeUInt32BE(h, 4); head.set([8, 2, 0, 0, 0], 8); return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', deflateSync(raw, { level: 4 })), chunk('IEND', Buffer.alloc(0))])
}

/** `file` reads from the checkout whose passes are wanted. Returns draw(hdr, look), which answers with RGBA bytes. */
export function film(device, file, W, H) {
  const q = device.queue, TU = GPUTextureUsage, BU = GPUBufferUsage
  const target = (format, w = W, h = H, usage = 0) => device.createTexture({ size: [Math.max(1, w), Math.max(1, h)], format, usage: TU.RENDER_ATTACHMENT | TU.TEXTURE_BINDING | usage })
  const cut = (t, from, k = 0) => { let at = t.indexOf(from); if (at < 0) throw Error('no ' + from); for (; ; k--) { const a = t.indexOf('`', at) + 1, b = t.indexOf('`', a); if (!k) return t.slice(a, b); at = b + 1 } }
  const postJs = file('generators/post/post.js'), contactJs = file('generators/post/contact.js'), airJs = file('generators/post/air.js')
  const vs = '@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f{return vec4f(f32(i&1u)*4.-1.,f32(i>>1u)*4.-1.,0.,1.);}\n'
  const head = vs + '@group(0) @binding(0) var a:texture_2d<f32>; @group(0) @binding(1) var b:texture_2d<f32>; @group(0) @binding(2) var s:sampler; @group(0) @binding(3) var<uniform> u:Look; @group(0) @binding(4) var c:texture_2d<f32>; @group(0) @binding(5) var d:texture_depth_2d; @group(0) @binding(6) var dc:sampler_comparison;\n'
    + 'struct Look{lens:vec4f, light:vec4f, cam:vec4f, fwd:vec4f, right:vec4f, up:vec4f, step_:vec4f, cmat:mat4x4f}\n'
  const sizes = 'vec2f(textureDimensions(a))'
  const own = code => device.createShaderModule({ code: 'diagnostic(off, derivative_uniformity);\n' + code })
  const pipe = (code, format) => { const m = own(head + code); return device.createRenderPipeline({ layout: 'auto', vertex: { module: m, entryPoint: 'vs' }, fragment: { module: m, entryPoint: 'main', targets: [{ format }] } }) }
  const main = body => `\n@fragment fn main(@builtin(position) p:vec4f)->@location(0) vec4f{${body}}`
  const hw = Math.ceil(W / 2), hh = Math.ceil(H / 2), aw = Math.ceil(W / 3), ah = Math.ceil(H / 3), HDR = 'rgba16float'
  const contactP = pipe(cut(contactJs, 'contact = wgslFn') + main(`return contactVisibility(p.xy,${sizes},vec2f(${hw}.,${hh}.),u.lens.xy,a);`), HDR)
  const mergeP = pipe(cut(contactJs, 'resolveContact') + main(`let c0=textureLoad(a,vec2i(p.xy),0); let v=textureSampleLevel(c,s,p.xy/${sizes},0.); return vec4f(c0.rgb*contactAt(p.xy/${sizes},c0.a,b,c0.rgb)*v.a+v.rgb,c0.a);`), HDR)
  // Everything beyond the town uses the map of the district: put the seam between the two far to the west.
  const march = cut(airJs, 'airMarch = wgslFn').replaceAll('${SHADOW_SAMPLER}', 'sampler_comparison').replaceAll('${SPLIT.toFixed(1)}', '-1e9').replace(/\bSUNCOL\b/g, 'solar.suncol.xyz').replace(/\bSUN\b/g, 'solar.sun.xyz')
  const skyCode = file('bin/data/wild/sky.wgsl') + '\nfn daylight(q:vec3f)->f32{return 1.;}\n'
  const airP = pipe(skyCode + march + main(`return airMarch(p.xy,vec2f(${aw}.,${ah}.),vec2f(0.),u.step_.x,a,s,b,u.cam.xyz,u.fwd.xyz,u.right.xyz,u.up.xyz,u.lens.xy,d,dc,u.cmat,d,u.cmat,18.);`), HDR)
  const resolveP = pipe(cut(airJs, 'resolve = wgslFn') + main(`return airResolve(p.xy,${sizes},vec2f(${aw}.,${ah}.),vec2f(0.),a,b,c,s,u.cam.xyz,u.fwd.xyz,u.right.xyz,u.up.xyz,u.lens.xy,mat4x4f(),1.);`), HDR)
  const downP = pipe(cut(postJs, 'bloomDown = wgslFn') + main('return bloomDown(p.xy,u.step_.yz,a,s,u.step_.w);'), HDR), upP = pipe(cut(postJs, 'bloomUp = wgslFn') + main('return bloomUp(p.xy,u.step_.yz,a,b,s);'), HDR)
  const filmP = pipe(cut(postJs, 'const finish = wgslFn') + main(`return finish(p.xy,${sizes},a,b,s,u.light.x,0.,1.,vec4f(0.),0.,u.light.y);`), 'rgba8unorm')
  const smp = device.createSampler({ minFilter: 'linear', magFilter: 'linear' }), cmp = device.createSampler({ minFilter: 'linear', magFilter: 'linear', compare: 'less-equal' })
  const grain = device.createTexture({ size: [64, 64], format: 'r8unorm', usage: TU.TEXTURE_BINDING | TU.COPY_DST }), noise = new Uint8Array(4096).map((_, i) => 256 * ((52.9829189 * (((i & 63) * .06711056 + (i >> 6) * .00583715) % 1)) % 1)); q.writeTexture({ texture: grain }, noise, { bytesPerRow: 64 }, [64, 64])
  const AIRS = 12, shade = target(HDR, hw, hh), low = Array.from({ length: AIRS }, () => target(HDR, aw, ah)), sum = target(HDR, aw, ah), airs = target(HDR), merged = target(HDR), ldr = target('rgba8unorm', W, H, TU.COPY_SRC)
  const addP = (() => { const m = own(vs + '@group(0) @binding(0) var a:texture_2d<f32>;' + main(`return textureLoad(a,vec2i(p.xy),0)/${AIRS}.;`)); return device.createRenderPipeline({ layout: 'auto', vertex: { module: m, entryPoint: 'vs' }, fragment: { module: m, entryPoint: 'main', targets: [{ format: HDR, blend: { color: { srcFactor: 'one', dstFactor: 'one' }, alpha: { srcFactor: 'one', dstFactor: 'one' } } }] } }) })()
  const down = [], up = []; { let w = W, h = H; for (let i = 0; i < 6; i++) { w = Math.max(1, w >> 1); h = Math.max(1, h >> 1); down.push([target(HDR, w, h), w, h]) } for (let i = 4; i >= 0; i--) up.push([target(HDR, down[i][1], down[i][2]), down[i][1], down[i][2]]) }
  const looks = Array.from({ length: 48 }, () => device.createBuffer({ size: 192, usage: BU.UNIFORM | BU.COPY_DST }))
  return async function draw(hdr, { lens, exposure, fill, cam, fwd, right, up: upward, cmat, solar, district }) {
    const enc = device.createCommandEncoder(); let n = 0
    const pass = (p, to, { a, b, c, d }, step = [0, 0, 0, 0], clear = true) => {
      const u = looks[n++]; q.writeBuffer(u, 0, new Float32Array([...lens, 0, 0, exposure, fill, 0, 0, ...cam, 0, ...fwd, 0, ...right, 0, ...upward, 0, ...step, ...cmat]))
      const list = { 0: a?.createView(), 1: b?.createView(), 2: smp, 3: { buffer: u }, 4: c?.createView(), 5: d?.createView(), 6: cmp, 31: { buffer: solar } }, entries = []
      for (const k of p.uses) entries.push({ binding: k, resource: list[k] })
      const r = enc.beginRenderPass({ colorAttachments: [{ view: to.createView(), loadOp: clear ? 'clear' : 'load', storeOp: 'store', clearValue: [0, 0, 0, 0] }] }); r.setPipeline(p.it); r.setBindGroup(0, device.createBindGroup({ layout: p.it.getBindGroupLayout(0), entries })); r.draw(3); r.end()
    }
    const P = (it, ...uses) => ({ it, uses })
    pass(P(contactP, 0, 3), shade, { a: hdr })
    low.forEach((t, k) => pass(P(airP, 0, 1, 2, 3, 5, 6, 31), t, { a: hdr, b: grain, d: district }, [k * 1.0, 0, 0, 0]))
    low.forEach((t, k) => pass(P(addP, 0), sum, { a: t }, undefined, !k))
    pass(P(resolveP, 0, 1, 2, 3, 4), airs, { a: hdr, b: sum, c: sum })
    pass(P(mergeP, 0, 1, 2, 4), merged, { a: hdr, b: shade, c: airs })
    down.forEach(([t, w, h], i) => pass(P(downP, 0, 2, 3), t, { a: i ? down[i - 1][0] : merged }, [0, w, h, i ? 0 : 1]))
    up.forEach(([t, w, h], i) => pass(P(upP, 0, 1, 2, 3), t, { a: i ? up[i - 1][0] : down[5][0], b: down[4 - i][0] }, [0, w, h, 0]))
    pass(P(filmP, 0, 1, 2, 3), ldr, { a: merged, b: up.at(-1)[0] })
    const row = Math.ceil(W * 4 / 256) * 256, back = device.createBuffer({ size: row * H, usage: BU.COPY_DST | BU.MAP_READ }); enc.copyTextureToBuffer({ texture: ldr }, { buffer: back, bytesPerRow: row }, [W, H])
    q.submit([enc.finish()]); await back.mapAsync(GPUMapMode.READ)
    const bytes = new Uint8Array(back.getMappedRange()), px = Buffer.alloc(W * H * 4); for (let y = 0; y < H; y++) px.set(bytes.subarray(y * row, y * row + W * 4), y * W * 4); back.destroy()
    return px
  }
}

// ---- on its own: develop what render.mjs --ham has kept
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const { create, globals } = await import('webgpu'); Object.assign(globalThis, globals)
  const args = process.argv.slice(2), i = args.indexOf('--kok'), ROOT = i < 0 ? join(dirname(fileURLToPath(import.meta.url)), '../../..') : args.splice(i, 2)[1], [OUT, RAW, ...names] = args
  process.env.GALLIVM_PERF ??= 'no_aos_sampling'; const gpu = globalThis.gpu = create(process.platform === 'linux' ? ['backend=vulkan'] : [])
  const adapter = await gpu.requestAdapter(), device = await adapter.requestDevice({ requiredFeatures: ['float32-filterable'].filter(f => adapter.features.has(f)) }); device.addEventListener('uncapturederror', e => { console.error(e.error.message.slice(0, 3000)); process.exit(1) })
  mkdirSync(OUT, { recursive: true }); let draw, size
  for (const name of names.length ? names : readdirSync(RAW).filter(f => f.endsWith('.json')).map(f => f.slice(0, -5))) {
    const look = JSON.parse(readFileSync(join(RAW, name + '.json'), 'utf8')), { W, H, N } = look, TU = GPUTextureUsage
    if (size !== W + 'x' + H) { draw = film(device, f => readFileSync(join(ROOT, f), 'utf8'), W, H); size = W + 'x' + H }
    const hdr = device.createTexture({ size: [W, H], format: 'rgba16float', usage: TU.TEXTURE_BINDING | TU.COPY_DST }); device.queue.writeTexture({ texture: hdr }, readFileSync(join(RAW, name + '.hdr')), { bytesPerRow: W * 8 }, [W, H])
    // A depth texture takes no copy: draw the kept map into one.
    const flat = device.createTexture({ size: [N, N], format: 'r32float', usage: TU.TEXTURE_BINDING | TU.COPY_DST }), district = device.createTexture({ size: [N, N], format: 'depth32float', usage: TU.TEXTURE_BINDING | TU.RENDER_ATTACHMENT }); device.queue.writeTexture({ texture: flat }, readFileSync(join(RAW, name + '.sm')), { bytesPerRow: N * 4 }, [N, N])
    const m = device.createShaderModule({ code: '@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f{return vec4f(f32(i&1u)*4.-1.,f32(i>>1u)*4.-1.,0.,1.);} @group(0) @binding(0) var a:texture_2d<f32>; @fragment fn fs(@builtin(position) p:vec4f)->@builtin(frag_depth) f32{return textureLoad(a,vec2i(p.xy),0).x;}' })
    const bl = device.createBindGroupLayout({ entries: [{ binding: 0, visibility: GPUShaderStage.FRAGMENT, texture: { sampleType: 'unfilterable-float' } }] }), copy = device.createRenderPipeline({ layout: device.createPipelineLayout({ bindGroupLayouts: [bl] }), vertex: { module: m }, fragment: { module: m, targets: [] }, depthStencil: { format: 'depth32float', depthWriteEnabled: true, depthCompare: 'always' } })
    const e = device.createCommandEncoder(), r = e.beginRenderPass({ colorAttachments: [], depthStencilAttachment: { view: district.createView(), depthLoadOp: 'clear', depthStoreOp: 'store', depthClearValue: 1 } }); r.setPipeline(copy); r.setBindGroup(0, device.createBindGroup({ layout: bl, entries: [{ binding: 0, resource: flat.createView() }] })); r.draw(3); r.end(); device.queue.submit([e.finish()])
    const solar = device.createBuffer({ size: look.solar.length * 4, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST }); device.queue.writeBuffer(solar, 0, new Float32Array(look.solar))
    writeFileSync(join(OUT, name + '.png'), png(await draw(hdr, { ...look, solar, district }), W, H)); console.log(name); for (const t of [hdr, flat, district]) t.destroy()
  }
  device.destroy(); process.exit(0)
}
