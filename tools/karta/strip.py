"""Take the first map out of the recorded frame: only the sky, the cars, the debris, the dust and the picture stay.
   py -3.12 tools/karta/strip.py OLD_DATA OUT"""
import sys, json, collections
SRC, OUT = sys.argv[1:3]; FARO = json.load(open(sys.argv[3] + '/faro.json')) if len(sys.argv) > 3 else (-1950., 8.4, 760.); d = json.load(open(SRC + '/scene.json', encoding='utf-8')); R, N, B = d['resources'], d['nodes'], d['buffers']; raw = open(SRC + '/world.bin', 'rb')
gone = {v for k, v in B.items() if k.split('.')[0] in ('people', 'birds')}; meadow = {m['root'] for m in d['meadow']}; land = d['landTiles']['object']
def keep(dr):
    if dr['obj'] == 0: return True
    name = N.get(str(dr['obj']), {}).get('name', '').split('.')[0]
    if name in ('sky', 'car', 'traffic'): return True
    if name: return False
    if dr['obj'] == land or any(v in gone or v in meadow for v in dr['v']): return False
    if any(v in B.values() for v in dr['v']): return True
    p = R[dr['pipe']]; code = R[p['fragment']['module']]['code'] if p.get('fragment') else ''
    return 'fn carShade' in code
passes = []
for p in d['passes']:
    if p['stage'].startswith('district'): p['draws'] = []
    elif p['stage'] != 'init' and len(p['draws']) > 1: p['draws'] = [q for q in p['draws'] if keep(q)]
    if p['stage'] == 'sea': continue                                                    # the water is drawn by shaders/sea.wgsl now
    if p['draws'] or p['stage'].startswith('district'): passes.append(p)
out = {k: d[k] for k in ('lighting', 'output', 'width', 'height', 'sferza', 'cube', 'foam', 'air', 'sun', 'sunProj', 'cast', 'perm', 'val', 'volScale', 'quality', 'version', 'uploads')}
out['passes'] = passes; out['buffers'] = {k: v for k, v in B.items() if v not in gone}; out['mapVersion'] = 1
# What is still spoken of, followed to the end.
seen, todo = set(), [d['lighting'], d['output'], *d['foam'], *d['air'], *out['buffers'].values()]
def ids(v):
    if isinstance(v, bool) or v is None: return
    if isinstance(v, int): yield v
    elif isinstance(v, dict):
        for x in v.values(): yield from ids(x)
    elif isinstance(v, list):
        for x in v: yield from ids(x)
for p in passes:
    for a in p.get('colorAttachments') or []: todo += [a[k] for k in ('view', 'resolveTarget') if a.get(k)]
    if p.get('depthStencilAttachment'): todo.append(p['depthStencilAttachment']['view'])
    for q in p['draws']: todo += [q['pipe'], q['idx'] or 0, *q['v'], *q['bg']]
while todo:
    i = todo.pop()
    if not i or i in seen or i >= len(R) or R[i] is None: continue
    seen.add(i); x = R[i]; t = x['type']; more = []
    if t == 'view': more = [x['texture']]
    elif t == 'group' or t == 'binding': more = [x['layout']] + [v for e in x['entries'] for v in ([e['resource']] if isinstance(e['resource'], int) else [e['resource'].get('buffer')])]
    elif t == 'pipelineLayout': more = x['bindGroupLayouts']
    elif t in ('render', 'compute'): more = [x.get('layout') if isinstance(x.get('layout'), int) else 0] + [x[k]['module'] for k in ('vertex', 'fragment', 'compute') if x.get(k)]
    elif t == 'auto': more = [x['pipeline']]
    elif t == 'buffer' and x.get('source'): more = [x['source']]
    todo += [m for m in more if m]
out['uploads'] = [u for u in d['uploads'] if u['dst']['texture'] in seen]
used = {str(q['obj']) for p in passes for q in p['draws'] if q['obj']}; out['nodes'] = {k: v for k, v in N.items() if k in used}
f = open(OUT + '/world.bin', 'wb'); moved = {}
def move(r):
    k = tuple(r)
    if k not in moved:
        while f.tell() % 8: f.write(b'\0')
        raw.seek(r[0]); a = f.tell(); f.write(raw.read(r[1])); moved[k] = [a, r[1]]
    return moved[k]
res = [None] * len(R)
for i in seen:
    x = dict(R[i])
    if 'data' in x: x['data'] = move(x['data'])
    res[i] = x
def clean(code):
    """Places of the first map that were written into the shaders."""
    code = code.replace('if (wp.x < 322.000 && wp.z > -320.)', 'if (false)')
    code = code.replace('smoothstep(-2720.,-2110.,p.z)*smoothstep(-893.,-1330.,p.z)', 'smoothstep(-6600.,-5900.,p.z)*smoothstep(-1500.,-2200.,p.z)').replace('let flood=valley*', 'let flood=0.*valley*')
    code = code.replace('valley*smoothstep(221.,154.,p.y-12.*roll)*smoothstep(-1600.,-1070.,p.x)*smoothstep(3250.,2800.,p.x)', 'valley*smoothstep(306.,250.,p.y-12.*roll)*smoothstep(1100.,1900.,p.x)*smoothstep(5200.,4400.,p.x)')
    code = code.replace('varyings.builtinClipSpace.z = VERTEX_v_modelViewProjection.w;', 'varyings.builtinClipSpace.z = 0.;')   # the sky lies at the far end of the turned depth
    code = code.replace('let east = q.x >= 322.0;', 'let east = true;').replace('const TUN0 = vec3f(663.866, 44.899, 166.595);', 'const TUN0 = vec3f(1e7, -1e5, 1e7);').replace('const FARO = vec3f(37.0,27.12,139.0);', 'const FARO = vec3f(%.2f,%.2f,%.2f);' % tuple(FARO))
    code = code.replace('let shift=p.xz/reach;', 'let shift=p.xz*.10/reach;')                                                 # a country is wider than the layer of clouds is high
    return code.replace('let bosco=smoothstep(383.,120.,', 'let bosco=0.*smoothstep(383.,120.,')
for x in res:
    if x and x['type'] == 'shader': x['code'] = clean(x['code'])
sky = open(SRC + '/wild/sky.wgsl', encoding='utf-8').read(); open(OUT + '/wild/sky.wgsl', 'w', encoding='utf-8', newline='\n').write(clean(sky))
for u in out['uploads']: u['data'] = move(u['data'])
out['resources'] = res; out['bytes'] = f.tell(); f.close(); json.dump(out, open(OUT + '/scene.json', 'w'), separators=(',', ':'))
c = collections.Counter(x['type'] for x in res if x); print('kept', dict(c), round(out['bytes'] / 1e6, 1), 'MB,', len(passes), 'passes,', len(out['nodes']), 'nodes')
