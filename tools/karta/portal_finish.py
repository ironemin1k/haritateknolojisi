"""Finish the openings after the eastern A1 has reached its final position.
Usage: portal_finish.py packed-wild separate-output
The road mask and masonry change. All collision IDs and floor triangles stay put.
"""
from pathlib import Path
import sys
import shutil
import numpy as np
from survey_detail import Survey, Masonry, unit
from kit import Site, BLOCK, IRON, ASPHALT
from tube_detail import VAULT, WALL, WALK

REFLECT=33
Y=np.array([0.,1.,0.])

def facades(m):
    # Twelve pairs of springers, coping, two returns, optional wing walls.
    result=[]
    for j,c in enumerate(m.chunks):
        if c['reach']!=3600 or c['count'] not in (264,336,408): continue
        v,p=m.part(j)
        if (v['c'][:56,3]!=BLOCK).any(): continue
        if abs(p[1,1]-p[44,1])>.003 or abs(p[1,1]+4.092-p[20,1])>.003: continue
        result.append(j)
    return result

def cladding(m,j):
    v,p=m.part(j)
    ring=p[[1]+list(range(0,48,4))]
    origin=(ring[0]+ring[-1])*.5
    u=unit(ring[0]-ring[-1])
    forward=np.cross(u,Y)
    radius=np.linalg.norm(ring[0]-origin)
    # The old outline jumped from a point on the side to one on the
    # horizontal coping, leaving a triangular window in both corners.
    high=18
    for k in (11,14,35,38):
        v['p'][k,1]=v['p'][high,1]
        v['uv'][k,1]=v['uv'][high,1]
    # Pin all joints on the same texture courses. Darken the stone just
    # under the drip edge and at the feet of both piers.
    v['c'][[11,14,15,18,19,22,23,26,27,30,31,34,35,38],:3]=[115,111,103]
    v['c'][[48,49,52,53],:3]=[84,81,73]
    wings=set()
    for i in range(176,len(v),48):
        # Wings project 2.6 m farther than the face. Place the chevrons
        # on their end caps rather than hiding them behind the stone.
        wing=p[i:i+24]-origin
        assert abs((wing@forward).max()-2.6)<.005
        wings.add(np.sign(wing.mean(0)@u))
    return origin,u,forward,radius,wings

def fittings(m,origin,u,forward,radius,wings):
    # All ironwork and reflectors are on the outside face of existing
    # solids. Keep the detailed pieces out of the distant draw list.
    near=Site(*origin,reach=285.)
    def box(x,y,z,a,b,c,material,tint):
        near.box(*(x*u+y*Y+z*forward),a,b,c,material,tint,turn=np.arctan2(-u[2],u[0]))
    def panel(coords,z,tint):
        points=np.array([x*u+y*Y+z*forward for x,y in coords])
        idx=[[0,k,k+1] for k in range(1,len(points)-1)]
        near.add(points,forward,coords,idx,REFLECT,tint)
    steel=(.42,.44,.43)
    white=(1.61,1.56,1.41)
    for side in (-1,1):
        x=side*(radius+2.51)
        # Cast rainwater leader with saddles and a low stone splash block.
        near.tube([x*u+h*Y+forward*z for h,z in [(-3.6,.105),(5.59,.105),(5.98,.255),(6.18,.255)]],
                  .074,IRON,9,steel)
        for height in (-1.52,.44,2.4,4.36,5.47):
            box(x,height,.107,.092,.028,.084,IRON,(.79,.76,.70))
        box(x,-2.59,.094,.17,.76,.17,BLOCK,(.86,.82,.73))
        # Inward-pointing hazard stripes outside the dressed arch.
        depth=2.6 if side in wings else 0.
        mid=side*(radius+(.30 if side in wings else .745))
        box(mid,-.71,depth+.047,.205,.685,.045,IRON,steel)
        for k in range(4):
            lo=-1.366+k*.304
            for off,tint in ((0.,white),(.152,(1.42,.07,.026))):
                y=lo+off
                panel([(mid-.176,y+.092*(1+side)),(mid+.176,y+.092*(1-side)),
                       (mid+.176,y+.151+.092*(1-side)),(mid-.176,y+.151+.092*(1+side))],depth+.099,tint)
    # Tunnel pictogram in enamel. A white arch and the road in perspective.
    x=radius+1.575
    box(x,1.42,.092,.571,.66,.07,IRON,steel)
    def sign(coords,depth,colour):
        panel([(x+w,1.42+h) for w,h in coords],depth,colour)
    for w,h,z,tint in [(.556,.646,.168,white),(.52,.61,.175,(.026,.165,.67))]:
        sign([(-w,-h),(w,-h),(w,h),(-w,h)],z,tint)
    def hoop(r,z,tint):
        sign([(-r,-.308),(r,-.308)]+[(r*np.cos(a),.019+r*np.sin(a)) for a in np.linspace(0,np.pi,19)],z,tint)
    hoop(.427,.184,white)
    hoop(.302,.191,(.035,.037,.046))
    sign([(-.336,-.454),(.336,-.454),(.067,-.084),(-.067,-.084)],.199,white)
    sign([(-.028,-.454),(.028,-.454),(.006,-.16),(-.006,-.16)],.205,(.07,.082,.094))
    m.add(near)

def throat(m,j,origin,u,forward,radius):
    # One cylindrical stone reveal. Join all 26 triangles in a common
    # coordinate system instead of projecting each triangular face.
    v,world=m.part(j)
    assert len(v)==496 and (v['c'][:104,3]==20).all()
    local=world[:104]-origin
    depth=-(local@forward)
    radiusX=local@u/radius
    radiusY=local[:,1]/4.092
    angle=np.arctan2(np.maximum(0.,radiusY),radiusX)
    angle=np.where(abs(radiusX)>.987,np.where(radiusX<0.,np.pi,0.),angle)
    normal=unit(-np.cos(angle)[:,None]*u/radius-np.sin(angle)[:,None]*Y/4.092)
    octa=normal/np.sum(abs(normal),axis=1)[:,None]
    horizontal=octa[:,[0,2]]
    encoded=(1.-abs(horizontal[:,::-1]))*np.where(horizontal>=0.,1.,-1.)
    v['n'][:104]=np.rint(127*np.where(octa[:,1:2]<0,encoded,horizontal))
    frame=m.frames[j].astype(float)
    uv=frame[4:6]+v['uv'].astype(float)*(frame[6]/32767.)
    uv[:104,0]=depth+2.
    uv[:104,1]=angle*(radius+4.092)*.5
    lo,hi=uv.min(0),uv.max(0)
    frame[4:6]=(lo+hi)*.5
    frame[6]=float((hi-lo).max())*.50002
    v['uv']=np.rint((uv-frame[4:6])*(32767./frame[6]))
    v['c'][:104]=[76,0,72,VAULT]
    m.f[j]=frame

def lining(m,j,name,first,last,start):
    v,xyz=m.part(j)
    n=min(40,last-start)+1
    arch=v['c'][:,3]==VAULT
    wall=v['c'][:,3]==WALL
    assert arch.sum()==n*15 and wall.sum()==n*4
    # The extra channel is interpolated per 2 m ring. Daylight depends
    # on the distance to the nearest opening, even with thin rock overhead.
    step=start+np.arange(n)
    distance=np.minimum(step-first,last-step)*2.
    value=np.rint(np.clip(distance*8.,0.,255.))
    v['c'][arch,1]=np.repeat(value,15)
    v['c'][wall,1]=np.tile(np.repeat(value,2),2)
    v['c'][v['c'][:,3]==WALK,1]=np.tile(np.repeat(value,2),4)
    frame=m.frames[j].astype(float)
    tc=frame[4:6]+v['uv'].astype(float)*(frame[6]/32767.)
    # Close the texture seam where the beginning of the next 80 m
    # batch used to pick up a new vertical offset and a different pitch.
    for mask,width in ((wall,2),(v['c'][:,3]==WALK,4)):
        assert mask.sum()==n*2*width
        tc[mask,0]=np.tile(np.repeat(np.arange(n)*2.,2),width)/2.6
    tc[wall,1]=np.tile([0.,3.808],2*n)/2.6
    lo,hi=tc.min(0),tc.max(0)
    frame[4:6]=(lo+hi)*.5
    frame[6]=max(.01,(hi-lo).max()*.50002)
    v['uv']=np.rint((tc-frame[4:6])*(32767./frame[6]))
    m.f[j]=frame
    # End grain of both concrete walks, up to their actual banked top.
    walk=xyz[v['c'][:,3]==WALK].reshape(4,n,2,3)
    for row,direction in [(0,-1),(-1,1)]:
        if distance[row]>0.: continue
        r=m.s.lines[name][step[row]]
        front=np.array([r[3],0.,r[4]])*direction
        site=Site(*r[:3],reach=200.)
        for pair in (1,3):
            a,b=walk[pair,row]-r[:3]
            if np.dot(np.cross(b-a,-Y),front)<0: a,b=b,a
            site.quad(a,b,b-Y*.74,a-Y*.74,BLOCK,(.86,.84,.76))
        m.add(site)

def portal_masks(s,out):
    # Terrain segments are shared by several 16 m cells. A segment whose
    # endpoint touches the deck used to cut a hole *outside* the tunnel.
    # Mark each actual terminal segment with its survey cut plane. The
    # asphalt centres, driving surface and network are not rewritten.
    shutil.copyfile(s.src/'roads.bin',out/'roads.bin')
    start,size=s.net['segments']
    packed=np.memmap(out/'roads.bin',mode='r+',dtype='<f4',offset=start,shape=(size//48,12))
    ids=np.flatnonzero((packed[:,9].astype(int)&32)!=0)
    pieces=packed[ids].copy()
    flags=pieces[:,9].astype(int)
    assert not (flags&24).any()
    trim=marked=0
    for i,(name,w) in enumerate(s.ways.items()):
        own=((flags>>6)&127)==i
        for tube,a,b in w['spans']:
            if not tube:continue
            for first,k,bit in [(True,a,8),(False,b,16)]:
                row=s.lines[name][k]
                centre=row[[0,2]]
                begins=own&(np.linalg.norm(pieces[:,:2]-centre,axis=1)<.02)
                ends=own&(np.linalg.norm(pieces[:,2:4]-centre,axis=1)<.02)
                edge,exterior=(begins,ends) if first else (ends,begins)
                assert edge.any() and len(np.unique(pieces[edge,:4],axis=0))==1
                # Bits 3 and 4 are free between the road class and bore bit.
                # For a terminal only, bend stores the exact turn tangent.
                assert not np.any((flags[edge]>>13)&384)
                start=pieces[edge,:2]
                d=unit(pieces[edge,2:4]-start)
                h=row[3:5]
                pieces[edge,10]=(d[:,0]*h[1]-d[:,1]*h[0])/(d@h)
                flags[edge]|=bit
                flags[exterior]&=~32
                marked+=1
                trim+=int(exterior.any())
    pieces[:,9]=flags
    packed[ids]=pieces
    packed.flush()
    print('Terrain cut planes',marked,'removed external cuts',trim)

def finish(src,out):
    if src.resolve()==out.resolve():raise ValueError('Separate portal staging directory required')
    s=Survey(src)
    assert s.sites.get('fittedTunnels') and not s.sites.get('portalFinish')
    m=Masonry(s)
    names=list(s.ways)
    parts={(name,k):(a,b) for name,w in s.ways.items()
           for bore,a,b in w['spans'] if bore for k in range(a,b,40)}
    openings=[s.lines[name][k,:3] for name,w in s.ways.items()
              for bore,a,b in w['spans'] if bore for k in (a,b)]
    fronts=facades(m)
    throats={i for i,c in enumerate(m.chunks) if c['reach']==3600 and c['count']==666
             and m.vertices[c['base']]['c'][3]==20}
    assert len(fronts)==len(openings),(len(fronts),len(openings))
    for j in fronts:
        origin,u,forward,r,wings=cladding(m,j)
        d=np.linalg.norm(openings-origin,axis=1)
        assert min(d)<4.
        openings.pop(int(np.argmin(d)))
        liner=min(throats,key=lambda i:np.linalg.norm(origin-m.chunks[i]['centre']))
        assert np.linalg.norm(origin-m.chunks[liner]['centre'])<4.
        throats.remove(liner)
        throat(m,liner,origin,u,forward,r)
        fittings(m,origin,u,forward,r,wings)
    for j,c in enumerate(m.chunks[:len(m.frames)]):
        if c['reach']!=900 or m.vertices[c['base']]['c'][3]!=ASPHALT: continue
        start=int(m.frames[j,7]-1)//2
        name=names[int(m.vertices[c['base']]['c'][2])-128]
        a,b=parts.pop((name,start))
        lining(m,j,name,a,b,start)
    assert not parts and not openings
    s.sites['portalFinish']=1
    out.mkdir(exist_ok=True,parents=True)
    portal_masks(s,out)
    m.save(out)
    print('Facades',len(fronts),'sealed corners',len(fronts)*2)

if __name__=='__main__':finish(*map(Path,sys.argv[1:3]))
