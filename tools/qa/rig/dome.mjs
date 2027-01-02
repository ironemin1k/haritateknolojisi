// The sky of the game: the cumulus that generators/sky/dome.js marches once into a dome, and the function that lays it, the cirrus
// and the low cloud over the blue. The game keeps the dome in its recording. Here it is marched from the same source and kept in work/.
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { createHash } from 'node:crypto'

const quoted = (text, from, k = 0) => { let at = text.indexOf(from); if (at < 0) throw Error('no ' + from); for (; ; k--) { const a = text.indexOf('`', at) + 1, b = text.indexOf('`', a); if (!k) return text.slice(a, b); at = b + 1 } }
const names = { SUNCOL: 'solar.suncol.xyz', SUN: 'solar.sun.xyz', GLOW: 'solar.glow.xyz', SKYAMB: 'solar.skyamb.xyz', ZEN: 'solar.zen.xyz', HOR: 'solar.hor.xyz' }
export const live = code => code.replace(/\b(SUNCOL|SUN|GLOW|SKYAMB|ZEN|HOR)\b/g, n => names[n])
const SIZE = [4096, 1024], STEPS = 80, TAKES = 4      // tier "high" of generators/config.js, which the recording was made with

/** `file` reads from the checkout whose sky is wanted. Answers with the code of skyFrag and the group it reads. */
export async function sky(device, file, kept) {
  const q = device.queue, TU = GPUTextureUsage, BU = GPUBufferUsage, clouds = file('generators/sky/dome.js'), noise = file('generators/sky/cloudnoise.js'), lib = file('bin/data/wild/sky.wgsl')
  const bake = quoted(clouds, 'bakeFn = wgslFn'), volume = (size) => device.createTexture({ size: [size, size, size], dimension: '3d', format: 'rgba8unorm', usage: TU.STORAGE_BINDING | TU.TEXTURE_BINDING })
  const grow = (size, from, name) => {
    const to = volume(size), m = device.createShaderModule({ code: quoted(noise, 'const lib = wgslFn') + quoted(noise, from) + `@group(0) @binding(0) var o:texture_storage_3d<rgba8unorm,write>; @compute @workgroup_size(4,4,4) fn main(@builtin(global_invocation_id) i:vec3u){textureStore(o,i,${name}((vec3f(i)+.5)/${size}.));}` })
    const p = device.createComputePipeline({ layout: 'auto', compute: { module: m, entryPoint: 'main' } }), e = device.createCommandEncoder(), c = e.beginComputePass(); c.setPipeline(p); c.setBindGroup(0, device.createBindGroup({ layout: p.getBindGroupLayout(0), entries: [{ binding: 0, resource: to.createView() }] })); c.dispatchWorkgroups(size / 4, size / 4, size / 4); c.end(); q.submit([e.finish()]); return to
  }
  const shape = grow(128, 'const shape = wgslFn', 'cnShape'), smp = device.createSampler({ addressModeU: 'repeat', addressModeV: 'repeat', addressModeW: 'repeat', minFilter: 'linear', magFilter: 'linear' })
  const round = device.createSampler({ addressModeU: 'repeat', addressModeV: 'clamp-to-edge', minFilter: 'linear', magFilter: 'linear', mipmapFilter: 'linear' })
  const dome = device.createTexture({ size: SIZE, format: 'rgba16float', usage: TU.TEXTURE_BINDING | TU.RENDER_ATTACHMENT | TU.COPY_DST | TU.COPY_SRC }), [w, h] = SIZE
  const key = join(kept, 'dome-' + createHash('sha1').update(bake + noise + lib.slice(0, lib.indexOf('// By day: deep blue')) + SIZE + STEPS + TAKES).digest('hex').slice(0, 10) + '.bin')
  if (existsSync(key)) q.writeTexture({ texture: dome }, readFileSync(key), { bytesPerRow: w * 8 }, [w, h])
  else {
    const detail = grow(64, 'const detail = wgslFn', 'cnDetail'), solar = device.createBuffer({ size: 812 * 4, usage: BU.UNIFORM | BU.COPY_DST }), f = new Float32Array(812), n = Math.hypot(-.875, .262, .408)
    // the light of the film, in generators/core/env.js and the evening of src/daylight.cpp
    f.set([-.875 / n, .262 / n, .408 / n, 18.6, 5.6, 3.72, 2.05, 0, .10, .20, .36, 0, .60, .47, .38, 0, 1.5, .8, .34, 0, .36, .42, .56, 0, .36, .25, .165, 0]); q.writeBuffer(solar, 0, f)
    const code = lib + live(bake) + `@group(0) @binding(0) var a:texture_3d<f32>; @group(0) @binding(1) var b:texture_3d<f32>; @group(0) @binding(2) var s:sampler; @group(0) @binding(3) var<uniform> take:vec4f;
@vertex fn vs(@builtin(vertex_index) i:u32)->@builtin(position) vec4f{return vec4f(f32(i&1u)*4.-1.,f32(i>>1u)*4.-1.,0.,1.);}
@fragment fn fs(@builtin(position) p:vec4f)->@location(0) vec4f{return domeBake(p.xy,vec2f(${w}.,${h}.),take,a,b,s,${STEPS}.);}`, m = device.createShaderModule({ code }), add = { srcFactor: 'one', dstFactor: 'one' }
    const p = device.createRenderPipeline({ layout: 'auto', vertex: { module: m, entryPoint: 'vs' }, fragment: { module: m, entryPoint: 'fs', targets: [{ format: 'rgba16float', blend: { color: add, alpha: add } }] } })
    const strips = 32; for (let i = 0; i < strips; i++) for (let k = 0; k < TAKES; k++) {
      const take = device.createBuffer({ size: 16, usage: BU.UNIFORM | BU.COPY_DST }); q.writeBuffer(take, 0, new Float32Array([(k * .755 + .37) % 1 - .5, (k * .57 + .5) % 1 - .5, k / TAKES, 1 / TAKES]))
      const e = device.createCommandEncoder(), r = e.beginRenderPass({ colorAttachments: [{ view: dome.createView(), loadOp: i + k ? 'load' : 'clear', storeOp: 'store' }] }); r.setPipeline(p); r.setBindGroup(0, device.createBindGroup({ layout: p.getBindGroupLayout(0), entries: [{ binding: 0, resource: shape.createView() }, { binding: 1, resource: detail.createView() }, { binding: 2, resource: smp }, { binding: 3, resource: { buffer: take } }, { binding: 31, resource: { buffer: solar } }] })); r.setScissorRect(0, h / strips * i, w, h / strips); r.draw(3); r.end(); q.submit([e.finish()]); await q.onSubmittedWorkDone()
    }
    const back = device.createBuffer({ size: w * h * 8, usage: BU.COPY_DST | BU.MAP_READ }), e = device.createCommandEncoder(); e.copyTextureToBuffer({ texture: dome }, { buffer: back, bytesPerRow: w * 8 }, [w, h]); q.submit([e.finish()]); await back.mapAsync(GPUMapMode.READ); mkdirSync(kept, { recursive: true }); writeFileSync(key, Buffer.from(back.getMappedRange())); back.destroy()
  }
  const calm = device.createTexture({ size: [1, 1], format: 'rgba8unorm', usage: TU.TEXTURE_BINDING | TU.COPY_DST }) // the bank of a storm, which these scenes do not have
  return { code: live(quoted(clouds, 'skyFrag = wgslFn')), entries: [dome.createView(), round, shape.createView(), smp, calm.createView()] }
}
