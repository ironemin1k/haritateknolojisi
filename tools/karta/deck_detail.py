"""Fit bridge joints to packed terrain and restore road coordinates across spans.
No overlay pavement. The source deck, kerbs and posts move together at landings.
"""
import math
import numpy as np
from survey_detail import unit,side,smooth,terrain
from deck_edges import stitch
from kit import Site,IRON,PAINT,ASPHALT,CONCRETE
REFLECT=33

def rebase(m,j,v,length,base,number,original,joint):
    """The original UV domain often stretched from zero to 12 km, which
    rounded lines by several centimetres. Carry the station base separately."""
    frame=m.frames[j].astype(float)
    tc=frame[4:6]+(v['uv'].astype(float)/32767.)*frame[6]
    head=length*5
    assert np.all(v['c'][:head,3]==ASPHALT)
    u=np.linspace(-1,1,5)[None,:]*original[:,5:6]
    tc[:head,0]=u.ravel()
    tc[:head,1]=np.repeat(np.arange(length)*2.,5)
    # The two short, lowered strips at a tunnel mouth.
    extra=np.flatnonzero(v['c'][head:,3]==ASPHALT)+head
    if len(extra):
        tc[extra,1]-=base
        tc[extra,0]=np.rint(tc[extra,0]/original[0,5]*2.)*original[0,5]*.5
    g=v['c'][:head,1].astype(int)
    assert np.all(g==g[0]) and g[0]<=5
    v['c'][:head,1]=g*32+np.repeat(joint,5)
    v['c'][extra,1]=g[0]*32+31
    v['c'][:head,0]=np.repeat(np.rint(original[:,5]*20),5)
    v['c'][v['c'][:,3]==ASPHALT,2]=128+number
    lo,hi=tc.min(0),tc.max(0)
    frame[4:6]=(lo+hi)*.5
    frame[6]=max(.001,float((hi-lo).max())*.50002)
    frame[7]=base+1.
    v['uv']=np.rint((tc-frame[4:6])*(32767./frame[6]))
    m.f[j]=frame

def seat(path,k,s):
    q=path[k]
    u=np.linspace(-1.,1.,5)*q[5]
    xz=q[[0,2]]+u[:,None]*side(q[3:5])
    # Exactly the same terrain diagonal and crossfall as Road::deck.
    return np.clip(terrain(s,xz)-(q[1]-q[7]*u),-.85,.85)

def fit(m,j,v,p,path,first,last,a,b,left,right):
    frame=m.frames[j]
    unit_=frame[3]/32767.
    for k,sg,offset in ((a,1,left),(b,-1,right)):
        if k<first-4 or k>last+4:continue
        end=path[k]
        local=p[:,[0,2]]-end[[0,2]]
        along=local@end[3:5]*sg
        across=local@side(end[3:5])
        rise=np.interp(across/end[5],np.linspace(-1.,1.,5),offset)
        change=(rise-.010)*smooth(6.,0.,along)
        change*=smooth(-2.,-.25,along)
        v['p'][:,1]+=np.rint(change/unit_).astype('<i2')
    # The exposed lip is sealant, not a second line of white masonry.
    v['c'][5*(last-first+1):5*(last-first+1)+40]=[13,14,15,PAINT]
    # Slope and bank also belong to the lighting, not only to contact.
    deck=v[:5*(last-first+1)]
    xyz=deck['p'].astype(float).reshape(-1,5,3)
    normal=unit(np.cross(np.gradient(xyz,axis=1),np.gradient(xyz,axis=0)))
    assert np.all(normal[:,:,1]>.5)
    octa=normal/np.abs(normal).sum(axis=2,keepdims=True)
    deck['n']=np.rint(octa[:,:,[0,2]].reshape(-1,2)*127.)

def details(m,path,a,b,kind,tint,offsets):
    # Fixings and small reflectors on the actual inner face of the parapet.
    # Omit fittings if the generator left the guard open at an intersection.
    total=0
    for k0 in range(a,b,42):
        mesh=Site(*path[k0,:3],reach=245.)
        start=a+1+int(math.ceil((k0-a)/5))*5
        for k in range(start,min(k0+42,b),5):
            q=path[k]; f=q[3:5]; n=side(f)
            yaw=-math.atan2(f[1],f[0])
            for sg in (-1,1):
                edge=q[5]+(1.1 if kind<3 else .75)
                face=edge-.22
                pt=q[[0,2]]+sg*n*face
                if m.bridgeGuards.query(pt)[0]>3.32:continue
                y=q[1]-sg*edge*q[7]
                for w,delta in ((k-a,offsets[0]),(b-k,offsets[1])):
                    y+=(delta[0 if sg<0 else -1]-.01)*smooth(6.,0.,2*w)
                p=np.array([pt[0],y,pt[1]])-mesh.o
                def box(x,h,d,w,r,thick,layer,colour):
                    foot=p+np.array([x*f[0]-d*sg*n[0],h,x*f[1]-d*sg*n[1]])
                    mesh.box(*foot,w,r,thick,layer,colour,turn=yaw)
                box(0.,.49,.022,.10,.088,.029,IRON,(.48,.46,.42))
                box(0.,.493,.059,.079,.059,.014,REFLECT,(1.55,1.41,1.14) if sg<0 else (1.82,.48,.17))
                total+=1
        m.add(mesh)
    # The old end sections had an open, paper-thin side when approached.
    for k,d,change in ((a,1,offsets[0]),(b,-1,offsets[1])):
        q=path[k]; f=q[3:5]; n=side(f)
        for sg in (-1,1):
            outside=q[5]+(1.1 if kind<3 else .75)
            pt=q[[0,2]]+sg*n*outside
            if m.bridgeGuards.query(pt)[0]>3.35:continue
            y=q[1]-sg*outside*q[7]+change[0 if sg<0 else -1]-.01
            end=Site(pt[0],y,pt[1],-math.atan2(f[1],f[0]),reach=420.)
            width=outside-q[5]
            end.box(0.,-.234,-sg*width*.5,.047,.394,width*.5,CONCRETE,(.86,.84,.79))
            if tint:
                end.box(0.,.55,-sg*.11,.034,.391,.113,CONCRETE,(1.06,1.03,.94))
            else:
                end.box(0.,.509,-sg*.22,.063,.349,.051,IRON,(.95,.96,.94))
            if sg==d:
                end.box(-.065*d,.52,-sg*.155,.026,.302,.146,PAINT,(.25,.255,.24))
                for h in (.326,.512,.698):
                    end.box(-.096*d,h,-sg*.155,.009,.055,.114,REFLECT,(1.82,1.65,1.27))
            m.add(end)
    return total

def decks(m):
    from scipy.spatial import cKDTree
    s=m.s
    # Source guard collision modules in gradnja are aligned with the edge,
    # at most 3.1 metres from a real fastener. Never create new colliders.
    box=s.boxes
    mask=(abs(box[:,3]-3.1)<.002)&(abs(box[:,4]-.55)<.002)&(abs(box[:,5]-.16)<.002)
    m.bridgeGuards=cKDTree(box[mask][:,[0,2]])
    decks=[i for i,c in enumerate(m.chunks[:len(m.frames)]) if c['reach'] in (5200.,9000.) and m.vertices[c['base']]['c'][3]==ASPHALT]
    numbers=list(s.ways)
    count=reflectors=0
    for name,w in s.ways.items():
        path=s.lines[name]
        for bore,lo,hi in w['spans']:
            if bore:continue
            a,b=max(0,lo-1),min(len(path)-1,hi+1)
            left,right=seat(path,a,s),seat(path,b,s)
            for first in range(a,b,48):
                last=min(b,first+48)
                chunk=decks.pop(0)
                v,p=m.part(chunk)
                assert np.linalg.norm(p[2]-path[first,:3])<.09,(name,chunk,first,p[2],path[first,:3])
                length=last-first+1
                q=np.arange(first,last+1)
                gap=np.minimum(31,np.minimum(q-a,b-q)*2)
                rebase(m,chunk,v,length,2*first,numbers.index(name),path[first:last+1],gap)
                fit(m,chunk,v,p,path,first,last,a,b,left,right)
                stitch(m,chunk,v,length,first==a,last==b)
            drop=path[a:b+1,1]-np.maximum(s.height(path[a:b+1][:,[0,2]]),0.)
            stone=w['kind']>=3 or (46<2*(hi-lo)<230 and drop.max()>14 and w['kind']==2)
            reflectors+=details(m,path,a,b,w['kind'],stone,(left,right))
            count+=1
    assert not decks
    print('Bridges',count,'reflectors',reflectors)
