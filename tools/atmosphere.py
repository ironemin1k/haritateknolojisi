"""Sync the exported weather functions without re-exporting terrain or audio."""
from pathlib import Path
import json, re, sys
root=Path(__file__).resolve().parents[1]
data=root/'bin/data'
sky=(root/'generators/sky/lib.js').read_text(encoding='utf8')
dust=(root/'generators/car/dust.js').read_text(encoding='utf8')
# The sources speak of the sun by short names. In the recording they stand written out.
names={'SUNCOL':'suncol','SUN':'sun','GLOW':'glow','SKYAMB':'skyamb','ZEN':'zen','HOR':'hor'}
def live(s): return re.sub(r'\b('+'|'.join(names)+r')\b',lambda m:f'solar.{names[m[1]]}.xyz',s)
def part(s,a,b):
    i=s.index(a)
    return s[i:s.index(b,i)]
def update(s):
    if 'fn hazeAmount(' in s:
        start='// Fog and rain mist' if '// Fog and rain mist' in s else '// Optical depth along'
        s=s.replace(part(s,start,'// Sun behind, rain ahead:'),part(sky,'// Optical depth along','// Sun behind, rain ahead:'))
        marker='// A common radiance at the vanishing point'
        start=marker if marker in s else 'fn aerial('
        s=s.replace(part(s,start,'fn domeUV('),part(sky,marker,'fn domeUV('))
        # The blue itself, and the clouds lit by the sun of the hour. Whoever reads the dome asks cloudLit for its colour.
        s=s.replace(part(s,'fn atmos(','// Optical depth along'),live(part(sky,'fn atmos(','// Optical depth along')))
        s=s.replace('cloudColor(c.rgb)','cloudLit(c,d)')
    if 'fn skyFrag' in s:
        dome=(root/'generators/sky/dome.js').read_text(encoding='utf8')
        dip_start='  let horizonDip =' if '  let horizonDip =' in s else '  if (d.y < 0.0)'
        s=s.replace(part(s,dip_start,'  if (solar.phase.x > 0.0 && d.y > 0.0)'),
                    part(dome,'  let horizonDip =','  if (solar.phase.x > 0.0 && d.y > 0.0)'))
        # The evening tint that made up for clouds lit by another hour would now count twice.
        for old in ('  col=mix(col,col*vec3f(1.09,.923,.836),dusk*c.a*.41);\n','  col=mix(col,atmos(d),.16*(1.-smoothstep(.032,.24,d.y))*c.a);\n'):
            s=s.replace(old,'')
        marker='  // Same radiance at the horizon'
        start=marker if marker in s else '  col+=rainbow(d,cam)'
        s=s.replace(part(s,start,'// cubic filter'),part(dome,marker,'// cubic filter'))
    if '--sky-only' in sys.argv:
        return s
    if '// Periodic volume in world space.' in s:
        a,b='// Periodic volume in world space.', '  if (kind.x > 3.5)'
        s=s.replace(part(s,a,b),part(dust,a,b))
    if 'let alpha=(1.-q.x*q.x)*(1.-abs(q.y))' in s:
        a,b='let alpha=(1.-q.x*q.x)*(1.-abs(q.y))','  if(kind.x < -2.5)'
        s=s.replace(part(s,a,b),part(dust,a,b).replace('SKYAMB','solar.skyamb.xyz'))
    if '// One expanding spray packet' in s:
        a,b='// One expanding spray packet','    let dirt=select(vec3f(.48'
        s=s.replace(part(s,a,b),part(dust,a,b).replace('SKYAMB','solar.skyamb.xyz').replace('SUNCOL','solar.suncol.xyz'))
    if '    let tex=textureSampleLevel(nz,sr,wp.xz*2.1,0.);' in s:
        a,b='    let tex=textureSampleLevel(nz,sr,wp.xz*2.1,0.);','  if (kind.x > 2.5)'
        s=s.replace(part(s,a,b),part(dust,a,b).replace('SUNCOL','solar.suncol.xyz').replace('SKYAMB','solar.skyamb.xyz').replace('SUN.y','solar.sun.xyz.y'))
    return s
def write(file,text):
    tmp=file.with_suffix('.new')
    tmp.write_text(text,encoding='utf8',newline='\n')
    tmp.replace(file)
scene=data/'scene.json'
d=json.loads(scene.read_bytes())
shaders=[x for x in d['resources'] if x and x['type']=='shader']
for r in shaders:
    r['code']=update(r['code'])
checks=['fn columnDensity','fn airDepth','fn distantAir','col=mix(distantAir(d),col','fn cloudLit','cloudLit(c,d)']
if '--sky-only' not in sys.argv:
    checks+=['let fall=vec3f(.6*at.z','smoothstep(1.75,3.20,range)']
for fn in checks:
    n=sum(fn in r['code'] for r in shaders)
    print(fn,n)
    assert n
lib=data/'wild/sky.wgsl'
write(lib,update(lib.read_text(encoding='utf8')))
write(scene,json.dumps(d,separators=(',',':')))

