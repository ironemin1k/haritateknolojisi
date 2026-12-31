"""Reduce trunks and rocks with Blender's edge collapse.
   blender -b --factory-startup -P tools/alpi/simplify.py -- MODELS OUT jobs.json
   A job: {"model": folder, "node": substring, "materials": [substring...], "targets": [triangles...], "out": name, "weld": true}"""
import bpy, sys, json, os, numpy as np
models, out, jobs = sys.argv[sys.argv.index('--') + 1:][:3]
jobs = json.load(open(jobs))
last = None
for j in jobs:
    if j['model'] != last:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        folder = os.path.join(models, j['model'])
        bpy.ops.import_scene.gltf(filepath=os.path.join(folder, [f for f in os.listdir(folder) if f.endswith('.gltf')][0]))
        last = j['model']
        for ob in list(bpy.context.scene.objects):
            if ob.type == 'MESH' and len(ob.data.materials) > 1:
                bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
                bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.separate(type='MATERIAL'); bpy.ops.object.mode_set(mode='OBJECT')
    chosen = [o for o in bpy.context.scene.objects if o.type == 'MESH' and j.get('node', '') in o.name and o.data.materials
              and any(m in o.data.materials[0].name for m in j.get('materials', ['']))
              and not any(m in o.data.materials[0].name for m in j.get('except', []))]
    total = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in chosen)
    data = {}
    for k, target in enumerate(j['targets']):
        parts = []
        for o in chosen:
            me = o.data
            c = o.copy(); c.data = me.copy(); bpy.context.scene.collection.objects.link(c)
            bpy.context.view_layer.objects.active = c
            if j.get('weld', True):
                w = c.modifiers.new('w', 'WELD'); w.merge_threshold = 1e-4
            d = c.modifiers.new('d', 'DECIMATE'); d.ratio = min(1., target / max(1, total)); d.use_collapse_triangulate = True
            g = bpy.context.evaluated_depsgraph_get(); e = c.evaluated_get(g); m = e.to_mesh(); m.calc_loop_triangles()
            n = len(m.loop_triangles)
            L = np.empty(n * 3, np.int32); m.loop_triangles.foreach_get('loops', L)
            V = np.empty(n * 3, np.int32); m.loop_triangles.foreach_get('vertices', V)
            P = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get('co', P)
            N = np.empty(len(m.loops) * 3, np.float32); m.corner_normals.foreach_get('vector', N)
            P = P.reshape(-1, 3)[V]; N = N.reshape(-1, 3)[L]
            T = np.zeros((len(m.loops), 2), np.float32)
            if m.uv_layers.active: q = T.ravel(); m.uv_layers.active.uv.foreach_get('vector', q); T = q.reshape(-1, 2)
            T = T[L]; T = np.stack([T[:, 0], 1 - T[:, 1]], 1)
            y = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)   # back to y up
            sc = np.array(o.scale, np.float32)
            parts.append((y(P * sc), y(N), T, me.materials[0].name))
            e.to_mesh_clear(); bpy.data.objects.remove(c, do_unlink=True)
        data[f'p{k}'] = np.concatenate([q[0] for q in parts]).reshape(-1, 3, 3); data[f'n{k}'] = np.concatenate([q[1] for q in parts]).reshape(-1, 3, 3)
        data[f't{k}'] = np.concatenate([q[2] for q in parts]).reshape(-1, 3, 2)
        data[f'm{k}'] = np.concatenate([np.full(len(q[0]) // 3, q[3]) for q in parts])
    np.savez(os.path.join(out, j['out'] + '.npz'), **data)
    print('DONE', j['out'], total, [len(data[f'p{k}']) for k in range(len(j['targets']))], flush=True)
