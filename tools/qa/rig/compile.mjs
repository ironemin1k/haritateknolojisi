// Compile every combination of WGSL files that the C++ sources put together, as Wild::Impl::shader does.
//   node tools/qa/rig/compile.mjs
import { create, globals } from 'webgpu'
import { readFileSync, readdirSync } from 'node:fs'
Object.assign(globalThis, globals)
const gpu = globalThis.gpu = create(process.platform === 'linux' ? ['backend=vulkan'] : []), adapter = await gpu.requestAdapter(), device = await adapter.requestDevice()
device.addEventListener('uncapturederror', () => {})
const read = f => readFileSync(f, 'utf8'), surfaces = read('generators/core/surfaces.js'), drainage = ['lattice', 'pavement'].map(k => surfaces.match(new RegExp('export const ' + k + ' = [^`]*`([^`]+)`'))[1]).join('\n')
const sets = new Set(readdirSync('src').flatMap(f => [...read('src/' + f).matchAll(/(?:shader|code)\(\{("sky"[^}]*)\}\)/g)].map(m => m[1].replace(/["\s]/g, ''))))
let bad = 0
for (const set of sets) {
  const code = 'diagnostic(off, derivative_uniformity);\n' + set.split(',').map(f => (f === 'land' ? 'fn roadBench(p:vec2f,bed:f32)->f32{return bed;}\n' + drainage + '\n' + read('shaders/ranges.wgsl') + read('shaders/rut.wgsl') : '') + read(f === 'sky' ? 'bin/data/wild/sky.wgsl' : `shaders/${f}.wgsl`)).join('\n')
  const errors = (await device.createShaderModule({ code }).getCompilationInfo()).messages.filter(m => m.type === 'error'); if (errors.length) { bad++; console.log(set, '\n  ', errors[0].lineNum, errors[0].message.slice(0, 300)) }
}
console.log(sets.size - bad, 'of', sets.size, 'combinations compile'); process.exit(bad ? 1 : 0)
