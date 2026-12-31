"""Fit the anchored craft after the final shore pass. Positions, headings,
draw IDs, collision references and texture chains belong to the survey.
Only the two levels of each boat use a negative depth in the frame record.
"""
from pathlib import Path
import math
import sys
import numpy as np
from kit import Site, IRON, PAINT, PLANK, unit
from shipwright import house, fittings
from survey_detail import Masonry, Survey, terrain
from thin_panels import SitePack

WHITE=(1.82,1.80,1.68)
NAVY=(.035,.094,.182)
METAL=(1.58,1.68,1.71)
OAK=(1.66,1.12,.67)
ROPE=(.56,.50,.39)
VERMILION=(1.96,.225,.085)
COATS=[(.06,.48,.52),(.08,.27,.56),(.82,.21,.10),(.06,.24,.37),(.16,.59,.56)]
PENNANT=35

def signal(a,x,y):
    # The GPU unfurls both edges from the same halyard. Keep a real taper
    # across the strip even when the boat faces into the wind.
    p=[]; uv=[]; idx=[]
    for j in range(11):
        s=j/10
        for h in (-1,1):
            p.append((x,y+h*(.235-.207*s),0))
            uv.append((s,.5+.5*h))
        if j:
            i=2*j
            idx.extend([i-2,i,i-1,i-1,i,i+1])
    a.add(p,(0,0,1),uv,idx,PENNANT,VERMILION)

def strake(site,a,b,colour,material=PAINT,reverse=False):
    # Smooth normals along the sheer, hard chines between planks.
    if reverse: a,b=b,a
    count=len(a)
    norm=unit(np.cross(np.gradient((a+b)*.5,axis=0),b-a))
    uv=lambda p: np.column_stack([p[:,0],p[:,2]-p[:,1]])
    i=np.arange(count-1)
    ind=np.stack([i,i+1,i+count,i+count,i+1,i+count+1],1)
    site.add(np.vstack([a,b]),np.vstack([norm,norm]),np.vstack([uv(a),uv(b)]),ind,material,colour)

def craft(h,d,L,sailing,num):
    accent=COATS[num%len(COATS)]
    B=L*(.335 if sailing else .39)
    paint=WHITE if sailing or num%3 else accent
    stripe=accent if paint==WHITE else WHITE
    x=np.array([-1,-.92,-.78,-.60,-.40,-.2,0,.16,.32,.47,.61,.73,.83,.91,.97,1.])
    width=B*np.array([.58,.666,.79,.903,.97,.997,1.,.98,.918,.828,.7,.544,.389,.225,.092,.012])
    sheer=.62+.135*x*x+.108*x
    def edge(s,y,b,rake=0.):
        return np.column_stack([x*(L-rake),sheer+y,width*s*b])
    # Keel, underwater paint, boot top, freeboard, cove stripe and rub rail.
    shape=[(-1.32,0.,.53),(-1.12,.51,.34),(-.765,.831,.17),(-.66,.89,.121),(-.61,.909,.106),
           (-.164,.99,.028),(-.104,.997,.018),(-.044,1.,.008),(0.,1.01,0.)]
    colours=[NAVY,NAVY,accent,WHITE,paint,stripe,paint,NAVY]
    for s in (-1,1):
        points=[edge(s,*q) for q in shape]
        for i,colour in enumerate(colours):
            strake(h,points[i],points[i+1],colour,reverse=s<0)
        strake(h,points[-1],edge(s,0.,.89),WHITE,reverse=s<0)
        # Transom and stem
        if s<0: port=points
        else:
            for k in (0,-1):
                for j,colour in enumerate(colours):
                    quad=[port[j][k],points[j][k],points[j+1][k],port[j+1][k]]
                    if not j:
                        quad[0]=points[j+1][k]*.001+quad[0]*.999
                    h.quad(*(quad if k==0 else quad[::-1]),PAINT,colour)
        # Bow pulpit and low lifelines follow the sheer.
        rail=edge(s,.354,.963)
        d.tube(rail,.014,IRON,5,METAL)
        for k in (0,3,6,9,12,15):
            d.tube([rail[k]-(0,.38,0),rail[k]],.019,IRON,5,METAL,False)
        d.tube(edge(s,.014,1.),.025,PLANK,6,OAK)
        for k in (3,7):
            X,Y,Z=edge(s,0.,1.)[k]
            d.tube([(X,Y+.345,Z*.957),(X,Y+.06,Z+s*.1),(X,Y-.26,Z+s*.089)],.012,PLANK,4,ROPE)
            d.tube([(X,Y+dy,Z+s*.086) for dy in (-.493,-.43,-.135,-.07)], [.052,.111,.111,.044],PAINT,9,WHITE)
            d.tube([(X,Y+dy,Z+s*.086) for dy in (-.145,-.11)], [.116,.106],PAINT,9,accent,False)
    strake(h,edge(1,0.,.89),edge(-1,0.,.89),OAK,PLANK)
    # Low yacht coachroof or a glazed wheelhouse. Keep silhouettes, hull
    # stripes, windows and sail covers in the long-distance mesh.
    top=1.36 if sailing else 2.03
    cx=.065*L
    length=(.393 if sailing else .337)*L
    beam=B*(.592 if sailing else .652)
    sill=top-(.36 if sailing else .64)
    house(h,d,cx,length,beam,top,sill,sailing,accent)
    fittings(h,d,L,B,sailing,num,accent)
    for s in (-1,1):
        d.box(-L*.619,.761,s*B*.566,L*.232,.128,.139,PAINT,WHITE)
        d.box(-L*.619,.916,s*B*.566,L*.237,.036,.144,PLANK,OAK)
        for u in (-.828,.663):
            z=s*B*.568
            d.box(u*L,.803 if u>0 else .709,z,.095,.027,.025,IRON,METAL)
    # Lifebuoy hung on the stern rail, with four canvas bindings.
    X=-L*.992
    for j in range(16):
        def at(t): return (X-.04,.864+.221*math.cos(t),.221*math.sin(t))
        d.tube([at(j*math.pi/8),at((j+1)*math.pi/8)],.052,PAINT,6,WHITE if j%4==0 else VERMILION,False)
    d.tube([(X,1.,-B*.56),(X,1.,B*.56)],.021,IRON,6,METAL)
    if sailing:
        mast=.17*L
        peak=L*2.23
        h.tube([(mast,top,0),(mast,peak,0)],[.077,.041],IRON,8,METAL)
        h.tube([(mast,1.86,0),(-.79*L,1.95,0)],.067,IRON,6,METAL)
        h.tube([(mast-.09,2.05,0),(-.06*L,2.13,0),(-.65*L,2.145,0),(-.795*L,2.1,0)],
               [.153,.217,.185,.091],PAINT,10,accent)
        d.tube([(mast,.60*peak,-.7*B),(mast,.60*peak,.7*B)],.026,IRON,6,METAL)
        for s in (-1,1):
            d.tube([(s*.94*L,.69,0),(mast,peak-.05,0)],.013,IRON,4,ROPE,False)
            d.tube([(mast-.17,.63,s*B*.965),(mast,.60*peak,s*.7*B),(mast,peak-.55,0)],.012,IRON,4,ROPE,False)
        for f in (.02,.31,.65):
            d.tube([(-f*L,2.134,0),(-f*L-.044,2.134,0)],.221,PAINT,10,WHITE,False)
    else:
        mast=-.13*L
        peak=3.12
        h.tube([(mast,top,0),(mast,peak,0)],.036,IRON,6,METAL)
        d.box(-L-.133,.395,0,.197,.319,.193,PAINT,NAVY)
        d.box(-L-.133,.52,0,.203,.038,.199,PAINT,accent)
        d.tube([(.18*L,top,0),(.18*L,top+.22,0)],.104,PAINT,8,WHITE)
    signal(h,mast,peak-.31)

def build(root,src,out):
    survey=Survey(root)
    m=Masonry(SitePack(src))
    db=m.s.sites
    if 'marina' in db: raise ValueError('Use the pre-marina streetscape pack')
    ids=[i for i,c in enumerate(m.chunks) if c['reach']==2200 and c['count'] in (444,276)]
    if not ids or ids!=list(range(ids[0],ids[-1]+1)): raise ValueError('Expected a contiguous mooring group')
    unused=m.ni-sum(c['count'] for c in m.chunks)
    boats=[]
    for i in ids:
        v,p=m.part(i)
        if set(v['c'][:,3])!={PAINT,PLANK} or len(p) not in (114,176):
            raise ValueError(f'Unexpected boat topology at {i}')
        centre=np.round((p[1]+p[17])*512)/1024
        centre[1]=0
        delta=(p[17]-p[1])*.5
        depth=float(-terrain(survey,centre[[0,2]]))
        if depth<=0.: raise ValueError(f'Dry berth at {i}')
        boats.append((centre,math.atan2(-delta[2],delta[0]),np.linalg.norm(delta),len(p)==176,depth))
    # Excise the old contiguous mesh block while retaining every other ID.
    a,b=m.chunks[ids[0]],m.chunks[ids[-1]+1]
    for attr,key,count in (('v','base','nv'),('i','first','ni')):
        start,stop=a[key],b[key]
        old=getattr(m,attr)[0]
        setattr(m,attr,[old[:start],old[stop:]])
        setattr(m,count,len(old)-(stop-start))
        for c in m.chunks:
            if c[key]>=stop: c[key]-=stop-start
    for i,(anchor,yaw,L,sail,depth) in zip(ids,boats):
        h,d=[Site(*anchor,yaw,reach=r) for r in (2200.,235.)]
        craft(h,d,L,sail,i)
        for site in (h,d):
            m.add(site)
            frame=m.f[-1]
            shift=np.rint((np.array(frame[:3])-anchor)/(frame[3]/32767.))
            packed=m.v[-1]['p'].astype(float)+shift
            assert np.max(abs(packed))<=32767
            m.v[-1]['p']=packed
            frame[:3]=anchor.tolist()
            frame[7]=-depth
            m.chunks[-1]['radius']+=2.
            if site is h:
                m.chunks[i]=m.chunks.pop()
                m.f[i]=m.f.pop()
    db['marina']=dict(yachts=sum(int(q[3]) for q in boats),launches=sum(int(not q[3]) for q in boats),
                      first=ids[0],hardware=len(m.chunks)-len(ids),
                      hulls=[[*q[0].tolist(),q[1],float(q[2]),q[3],q[4]] for q in boats])
    assert sum(c['count'] for c in m.chunks)+unused==m.ni
    assert np.sum(np.array(m.f)[:,7]<0)==len(boats)*2
    print('Moorings', {k:v for k,v in db['marina'].items() if k!='hulls'}, flush=True)
    out.mkdir(exist_ok=True,parents=True)
    m.save(out)

if __name__=='__main__':
    build(*(Path(x) for x in sys.argv[1:]))

