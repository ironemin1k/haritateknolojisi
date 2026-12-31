"""Paški most after the steel reconstruction (Ille & Kopljar, HKIG 2020,
pp. 2, 5-6). Distances along the existing D106 alignment increase towards Pag.
Work in metres about the crown. The in-game roads, grades and islands retain
the compressed map alignment. Bearing shoes, bracing and finishes are modelled.
"""
import math
from pathlib import Path
import sys
import numpy as np
from pag_coast import banks, outcrops
from kit import Site, CONCRETE, IRON, PAINT, ASPHALT
from survey_detail import Survey, Masonry, side, smooth, terrain, unit

AXES = np.array([-128.15,-104.85,-81.55,-58.25,-34.95,-23.30,
                  23.30,34.95,58.25,81.55,104.85,128.15,151.45])
LINES = (-2.30,2.30)
SHELL = .32
GIRDER = 1.50
CONC = (.99,1.00,.98)
SHADE = (.79,.80,.79)
STEEL = (.52,.65,.71)
RIM = (.69,.78,.81)
SHOE = (.33,.38,.40)

def crown(x):
    return -2.40-27.60*(x/96.60)**2

def underside(x):
    return crown(x)-3.+.7*(x/96.60)**2

def sweep(site, xs, section, layer, colours):
    """A closed profile in z,y order. Share adjacent stations, keep edges
    sharp across the profile. Tangent normals and UV arc lengths follow the
    two rails of each face independently, even along the variable arch."""
    p=np.array([[(x,y,z) for z,y in section(x)] for x in xs])
    tri=np.arange(len(xs)-1)[:,None]*2+np.array([0,1,2,1,3,2])
    for k,col in enumerate(colours):
        pair=p[:,[k,(k+1)%p.shape[1]]]
        delta=pair[:,1]-pair[:,0]
        tangent=np.gradient(pair,axis=0)
        normals=unit(np.cross(delta[:,None],tangent))
        distance=np.linalg.norm(np.diff(pair.mean(1),axis=0),axis=1)
        uv=np.zeros((len(xs),2,2))
        uv[:,1,1]=np.linalg.norm(delta,axis=1)
        uv[:,:,0]=np.r_[0.,distance.cumsum()][:,None]
        site.add(pair.reshape(-1,3),normals.reshape(-1,3),uv.reshape(-1,2),tri,layer,col)

def concrete(site):
    def section(x):
        y,b=crown(x),underside(x)
        return [(-3.39,y),(3.39,y),(3.5,y-.11),(3.5,b+.15),
                (3.35,b),(-3.35,b),(-3.5,b+.15),(-3.5,y-.11)]
    sweep(site,np.linspace(-96.6,96.6,193),section,CONCRETE,
          [SHADE,CONC,CONC,(.90,.91,.89),SHADE,(.90,.91,.89),CONC,CONC])
    # Reinforced longitudinal walls over the crown descend to the haunches.
    for z in LINES:
        def wall(x):
            t,b=-SHELL+.02,crown(x)-.06
            return [(z-.38,t),(z+.38,t),(z+.38,b),(z-.38,b)]
        sweep(site,np.linspace(-23.30,23.30,49),wall,CONCRETE,[SHADE,CONC,SHADE,CONC])
    for sign in (-1,1):
        site.box(sign*23.,-1.85,0.,.36,1.55,2.74,CONCRETE,CONC)
        site.box(sign*96.6,-32.80,0.,3.10,3.34,4.08,CONCRETE,SHADE)
        site.box(sign*97.6,-30.00,0.,2.58,.98,3.79,CONCRETE,CONC)

def steelwork(site,level,run):
    # Both flanges and the web are one outline, with no internal caps at
    # station joins and no coincident faces between the rolled sections.
    xs=np.linspace(run[0],run[-1],round((run[-1]-run[0])/2.33)+1)
    for z in LINES:
        def beam(x):
            t=level(x)-SHELL+.009
            b=t-GIRDER
            return [(z-.36,t),(z+.36,t),(z+.36,t-.075),(z+.029,t-.075),
                    (z+.029,b+.085),(z+.40,b+.085),(z+.40,b),(z-.40,b),
                    (z-.40,b+.085),(z-.029,b+.085),(z-.029,t-.075),(z-.36,t-.075)]
        sweep(site,xs,beam,PAINT,[STEEL,RIM,SHOE,STEEL,RIM,RIM,STEEL,RIM,RIM,STEEL,SHOE,RIM])
    # Tapered cantilevers under both footways, stiffeners at the floor beams.
    for i,x in enumerate(xs):
        y=level(x)-SHELL
        main=np.min(abs(run-x))<.001
        d=.78 if main else .45
        site.box(x,y-d*.5,0.,.047,d*.5,2.30,PAINT,STEEL)
        site.box(x,y-d,0.,.122,.034,2.29,PAINT,RIM)
        for sign in (-1,1):
            z=sign*2.30
            site.box(x,y-.75,z,.043,.687,.324,PAINT,RIM)
            # Inclined lower flange returns the load to the web.
            a,b=(2.33,5.11)
            low,high=y-d,y-.105
            outline=[(x,y+.01,sign*a),(x,y+.01,sign*b),(x,high,sign*b),(x,low,sign*a)]
            front=[(x+.031,y1,z1) for _,y1,z1 in outline]
            back=[(x-.031,y1,z1) for _,y1,z1 in outline]
            site.quad(*front[::sign],PAINT,STEEL)
            site.quad(*back[::-sign],PAINT,STEEL)
            site.quad(*[front[1],back[1],back[2],front[2]][::sign],PAINT,RIM)
            # Roll a small lip on the bottom of each cantilever.
            def lip(v):
                h=low+(high-low)*(v-a)/(b-a)
                return [(x-.11,h+.026,sign*v),(x+.11,h+.026,sign*v),
                        (x+.11,h-.026,sign*v),(x-.11,h-.026,sign*v)]
            l,r=lip(a),lip(b)
            for k in range(4):
                quad=[l[k-1],l[k],r[k],r[k-1]]
                site.quad(*quad[::-sign],PAINT,RIM)
        if i%2==0 and i+2<len(xs):
            other=xs[i+2]
            a,b=y-1.31,level(other)-SHELL-1.31
            for sign in (-1,1):
                site.tube([(x,a+.052*sign,-2.30*sign),(other,b+.052*sign,2.30*sign)],
                          .07,PAINT,6,STEEL,False)

def octagon(site,x,z,start,end):
    # Flat facets on the jackets, with two short darkened collars.
    angle=np.arange(9)*math.pi/4+math.pi/8
    rings=np.array([start,start+.10,start+.18,end-.15,end-.10,end])
    radius=np.array([.656,.656,.620,.620,.65,.65])
    tones=np.array([(.53,.58,.60),(.60,.65,.68),(.79,.84,.86),
                    (.84,.88,.89),(.65,.71,.74),(.56,.59,.62)])
    tri=2*np.arange(5)[:,None]+[0,2,1,1,2,3]
    for a,b in zip(angle,angle[1:]):
        rim=np.array([[math.cos(a),math.sin(a)],[math.cos(b),math.sin(b)]])
        p=np.zeros((6,2,3))
        p[:,:,[0,2]]=radius[:,None,None]*rim+[x,z]
        p[:,:,1]=rings[:,None]
        n=rim.mean(0)
        uv=np.zeros((6,2,2))
        uv[:,1,0]=.47
        uv[:,:,1]=-rings[:,None]
        site.add(p.reshape(-1,3),[n[0],0.,n[1]],uv.reshape(-1,2),tri,PAINT,
                 np.repeat(tones,2,axis=0))

def supports(site,level,floor,abutments):
    contacts=[]
    for x in AXES:
        seat=level(x)-SHELL-GIRDER
        cap=seat-.23
        for z in LINES:
            site.box(x,seat-.045,z,.56,.052,.52,PAINT,STEEL)
            site.box(x,seat-.114,z,.385,.056,.37,IRON,SHOE)
            site.box(x,seat-.193,z,.57,.048,.53,PAINT,RIM)
        if x==AXES[0] or x==AXES[-1]:
            # The island end is already in the ramp. Do not cut the hill
            # down to expose a footing that is naturally buried there.
            out=np.sign(x)
            low=min(cap-1.,floor(x-out*1.6,0.)-1.)
            site.box(x,(low+cap)*.5,0.,1.14,(cap-low)*.5,4.96,CONCRETE,SHADE)
            site.box(x+out*1.08,seat+.74,0.,.31,.76,5.15,CONCRETE,CONC)
            abutments.append((x,low,cap,1.14,4.96))
            # End diaphragm, wing walls and buried plinth follow the grade
            # until the full depth of the original causeway is reached.
            xs=np.linspace(x+out*.94,out*192.,34)
            for sign in (-1,1):
                def wall(u):
                    z=sign*(4.18+.60*blend(u))
                    t=level(u)-1.15+blend(u)*(1.15-SHELL)+.022
                    b=min(t-1.75,floor(u,z)-.40)
                    return [(z-.18,t),(z+.18,t),(z+.18,b),(z-.18,b)]
                sweep(site,np.sort(xs),wall,CONCRETE,[SHADE,CONC,SHADE,CONC])
            continue
        bottom=cap-.70
        site.box(x,cap-.35,0.,.84,.35,3.46,CONCRETE,CONC)
        for z in LINES:
            on_arch=abs(x)<96.6
            foot=crown(x) if on_arch else floor(x,z)
            bury=.47 if on_arch else 1.15
            pad=foot+(.29 if abs(x)<30 else .56)
            site.box(x,(foot-bury+pad)*.5,z,.94,(pad-foot+bury)*.5,.886,CONCRETE,SHADE)
            assert bottom-pad>.40,(x,pad,bottom)
            octagon(site,x,z,pad-.015,bottom+.015)
            contacts.extend([(x,foot-bury,pad,z,.94,.886),(x,pad,bottom,z,.574,.574)])
    return contacts

def railings(m,origin,base,f,yaw,level):
    # Keep fine, separately culled hardware off the long-range arch draw.
    # Each module starts at the last upright of its neighbour.
    for i,(start,end) in enumerate(zip(AXES,AXES[1:])):
        mid=(start+end)*.5
        o=origin+mid*f
        mesh=Site(o[0],base,o[1],yaw,reach=1450.)
        stations=np.linspace(start,end,round((end-start)/2.33)+1)
        for sign in (-1,1):
            z=sign*5.103
            for x in stations if i==0 else stations[1:]:
                y=level(x)
                mesh.box(x-mid,y+.191,z,.14,.035,.123,IRON,STEEL)
                mesh.box(x-mid,y+.769,z,.037,.569,.043,PAINT,RIM)
                for v in (-.093,.093):
                    mesh.box(x-mid+v,y+.235,z,.019,.014,.019,IRON,SHOE)
            for height,radius in ((.34,.025),(.66,.025),(.98,.025),(1.33,.046)):
                pts=[(x-mid,level(x)+height,z) for x in stations]
                mesh.tube(pts,radius,PAINT,8,RIM,i in (0,len(AXES)-2))
            # Metal edge and a reveal below the walkway.
            for a,b in zip(stations,stations[1:]):
                y,y2=level(a),level(b)
                tilt=math.atan2(y2-y,b-a)
                for h,d,w,col in ((.087,.07,.034,RIM),(-.238,.048,.024,STEEL)):
                    mesh.box((a+b)*.5-mid,(y+y2)*.5+h,sign*5.254,
                             math.hypot(y2-y,b-a)*.5+.002,d,w,PAINT,col,tilt=tilt)
        m.add(mesh)

def blend(x):
    # Keep the old kerbs unchanged outside the transition. The 2 m road
    # grid has a full-width sample just beyond each end bearing.
    return smooth(-166.,-130.,x)*smooth(188.,152.,x)

def deck(m,origin,f,level):
    affected=[]
    for j,c in enumerate(m.chunks):
        if c['reach']!=9000:continue
        delta=np.array(c['centre'])[::2]-origin
        if abs(delta@side(f))>12. or abs(delta@f)>251.:continue
        v,p=m.part(j)
        layer=v['c'][:,3]
        if ASPHALT not in layer:continue
        x=(p[:,[0,2]]-origin)@f
        z=(p[:,[0,2]]-origin)@side(f)
        w=blend(x)
        if not np.any(w):continue
        assert np.max(abs(z))<5.
        affected.append(j)
        # Match 10.50 m over the slab and 7.60 m between curbs. No overlays:
        # BridgeContact reads exactly these asphalt vertices for wheel hits.
        sel=(layer==ASPHALT)|(layer==CONCRETE)
        delta=np.where(abs(z)<4.,z*(.2/3.6),np.sign(z)*(5.25-abs(z)))
        p[:,[0,2]]+=(sel*w*delta)[:,None]*side(f)
        soffit=(layer==CONCRETE)&(p[:,1]<level(x)+m.s.lines['pag'][340,1]-.8)
        p[soffit,1]+=w[soffit]*(1.15-SHELL)
        frame=m.frames[j]
        packed=np.rint((p-frame[:3])*(32767./frame[3]))
        assert abs(packed).max()<=32767
        assert np.all(v['p'][:,1][layer==ASPHALT]==packed[:,1][layer==ASPHALT])
        v['p'][:]=packed
        c['radius']=float(np.linalg.norm(p-frame[:3],axis=1).max()+.1)
    return affected

def replace(m,j,mesh):
    """Replace the legacy arch in place. Keep draw IDs used by moorings,
    breakables and terrain, and discard the original vertex/index ranges."""
    old=m.chunks[j]
    lo,first=old['base'],old['first']
    v,_=m.part(j)
    hi,last=lo+len(v),first+old['count']
    assert m.chunks[j+1]['base']==hi and m.chunks[j+1]['first']==last
    m.add(mesh)
    new=m.chunks.pop()
    m.f[j]=m.f.pop()
    dv,di=len(m.v[-1])-len(v),new['count']-old['count']
    for c in m.chunks:
        if c['base']>=hi:c['base']+=dv
        if c['first']>=last:c['first']+=di
    new.update(first=first,base=lo)
    m.chunks[j]=new
    m.v=[m.vertices[:lo],m.v[-1],m.vertices[hi:]]
    m.i=[m.indices[:first],m.i[-1],m.indices[last:]]
    m.nv-=len(v)
    m.ni-=old['count']

def build(root,out):
    assert root.resolve()!=out.resolve()
    s=Survey(root)
    assert not s.ways['pag']['old'] and 'pagStructure' not in s.sites
    m=Masonry(s)
    road=s.lines['pag']
    base,origin,f=road[340,1],road[340,[0,2]],unit(road[340,3:5])
    yaw=-math.atan2(f[1],f[0])
    u=(road[129:600][:,[0,2]]-origin)@f
    assert abs(base-36.5)<.01 and np.all(np.diff(u)>0.)
    def level(x):return np.interp(x,u,road[129:600,1])-base
    def floor(x,z):return terrain(s,origin+x*f+z*side(f))-base
    out.mkdir(parents=True,exist_ok=True)
    banks(s,out,origin,f,base,level)
    (j,)=[i for i,c in enumerate(m.chunks) if c['reach']==8400 and
          np.linalg.norm(np.array(c['centre'])[::2]-origin)<3.]
    deck_ids=deck(m,origin,f,level)
    arch=Site(origin[0],base,origin[1],yaw,reach=8400.)
    concrete(arch)
    for run in (AXES[:6],AXES[6:]):steelwork(arch,level,run)
    ends=[]
    volumes=supports(arch,level,floor,ends)
    m.extra_walls=[]
    m.fixed_walls=[]
    for x,low,top,a,d in ends:
        loc=origin+x*f
        m.fixed_walls.append([loc[0],base+(low+top)*.5,loc[1],a,(top-low)*.5,d,yaw])
    b=m.revised=s.boxes.copy()
    bx=(b[:,[0,2]]-origin)@f
    bz=(b[:,[0,2]]-origin)@side(f)
    slots=np.flatnonzero((abs(bx)<151)&(abs(bz)<3)&(abs(b[:,3]-.47)<.01))
    assert len(volumes)==len(slots)==44
    weak=s.view('sites',s.sites['weak'],'<u4').reshape(-1,2)
    assert not np.isin(slots,weak[:,0]).any()
    for idx,(x,y0,y1,z,a,d) in zip(slots,volumes):
        loc=origin+f*x+side(f)*z
        b[idx]=[loc[0],base+(y0+y1)*.5,loc[1],a,(y1-y0)*.5,d,yaw]
    replace(m,j,arch)
    first=len(m.chunks)
    railings(m,origin,base,f,yaw,level)
    s.sites['pagStructure']=dict(arch=j,deck=deck_ids,hardware=[first,len(m.chunks)-first],
                                 supports=slots.tolist(),axes=AXES.tolist())
    s.sites['pagStructure']['coast']=outcrops(m,origin,f,yaw)
    print('Paški most',j,'deck',deck_ids,'axial distances',np.diff(AXES).round(2))
    print('Structure',arch.n,'vertices,',m.chunks[j]['count']//3,'triangles. Reassigned',len(slots),'fixed IDs')
    assert m.nv==sum(map(len,m.v)) and m.ni==sum(map(len,m.i))
    # WriteBuffer accepts multiples of four bytes. Count the padding word
    # outside every draw range so the final rock cannot gain a triangle.
    if m.ni%2:m.i.append(np.zeros(1,'<u2'))
    m.save(out)

if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
