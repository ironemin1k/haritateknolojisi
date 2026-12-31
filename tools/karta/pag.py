"""Re-fit the D106 deck to a 301 m concrete arch crossing between rock approaches.
The two abutments and the existing junctions are fixed in the compressed map.
Longitudinal section: HKIG, Sanacija Paškog mosta, 2020.
"""
import numpy as np
import math, shutil
from survey_detail import terrain, side, smooth
from kit import Site, IRON, CONCRETE, PAINT, BLOCK, PLANK
from scipy.spatial import cKDTree

def reframe(m,j,p):
    v,_=m.part(j)
    c=m.chunks[j]
    step=1/1024
    mid=.5*(p.min(0)+p.max(0))
    while abs(p-mid).max()>=32766*step:step*=2
    mid=np.rint(mid/step)*step
    fr=m.frames[j].copy()
    fr[:3]=mid;fr[3]=32767*step
    v['p']=np.rint((p-mid)/step)
    m.f[j]=fr
    c['centre']=mid.tolist()
    c['radius']=float(np.linalg.norm(p-mid,axis=1).max()+.15)

def cut(m,j,remove):
    c=m.chunks[j]
    at=c['first']; ix=m.i[0][at:at+c['count']].reshape(-1,3)
    ix[remove[ix].all(1)]=0

def crossing(s,m,out):
    meta=s.ways['pag']
    assert not meta['old'] and [0,129,600] in meta['spans']
    road=s.lines['pag']
    origin=road[340,[0,2]]
    f=road[340,3:5]
    right=side(f)
    yaw=-math.atan2(f[1],f[0])
    def local(p):return (p-origin)@f,(p-origin)@right
    def rise(x):
        # Transition curves in elevation. Lengthen the crest over the
        # spandrels to retain wheel contact at high speed in both directions.
        start,end,length=58.,116.,303.
        d=np.clip(397.-abs(x),0.,length)
        grade=29.5/(length-(start+end)*.5)
        return grade*(d-start*.5+np.maximum(start-d,0.)**2/(2.*start)
                      -np.maximum(d-length+end,0.)**2/(2.*end))
    x,z=local(road[:,[0,2]])
    dy=rise(x)*(abs(z)<1.)
    dy[:129]=0.; dy[600:]=0.
    assert np.flatnonzero(dy)[[0,-1]].tolist()==[142,538]
    shutil.copyfile(s.src/'roads.bin',out/'roads.bin')
    new=np.memmap(out/'roads.bin',mode='r+',dtype='<f4',offset=s.net['line'][0],shape=s.mark.shape)
    new[meta['first']:meta['first']+len(road),1]+=dy
    new.flush()
    newY=road[:,1]+dy
    assert max(abs(np.diff(newY[129:536])))/2<.14
    print('D106',origin,'top',newY[340],'peak ramp grade',max(abs(np.diff(newY[129:536])))/2)
    # Move all of the packed carriageway, depth pass, curbs and reflectors
    # together. Keep the UV stationing and draw IDs of other structures.
    decks=0; replaced=0
    for j,c in enumerate(m.chunks):
        cx,cz=local(np.asarray(c['centre'])[::2])
        if abs(cx)>442 or abs(cz)>24:continue
        v,p=m.part(j)
        u,w=local(p[:,[0,2]])
        layer=v['c'][:,3]
        if c['reach']==9000 and np.ptp(u)>700 and set(layer)=={PAINT}:
            cut(m,j,np.ones(len(v),bool))
            replaced+=1
            continue
        if max(abs(w))>21:continue
        if c['reach']==9000 and 11 in layer:
            decks+=1
            # Replace masonry on the straight with a steel fence.
            cut(m,j,(layer==BLOCK)&(abs(u)<403.))
            # Outside edge of the central deck is 4.5 m from centre.
            p[:,[0,2]]+=(np.sign(w)*.15*smooth(3.65,4.34,abs(w))*smooth(185,150,abs(u)))[:,None]*right
        elif c['reach']!=245:continue
        p[:,1]+=rise(u)
        reframe(m,j,p)
    assert decks==9 and replaced==1,(decks,replaced)
    b=m.revised
    bx,bz=local(b[:,[0,2]])
    guard=(abs(bx)<405)&(abs(abs(bz)-4.25)<.16)&(abs(b[:,3]-3.1)<.01)
    b[guard,1]+=rise(bx[guard])
    b[guard,4]=.65
    b[guard,1]+=.10
    pier=(abs(bx)<460)&(abs(bz)<18)&(abs(b[:,3]-.7)<.01)&(b[:,4]>2.)
    # Piers of the old flat viaduct are now buried in the approaches.
    # Reuse their collision indices on the new spandrel columns.
    old=list(np.where(pier)[0])
    def support(x,y,z,a,h,d):
        pt=origin+x*f+z*right
        value=[pt[0],y,pt[1],a,h,d,yaw]
        if old:b[old.pop()]=value
        else:m.fixed_walls.append(value)
    base=36.5
    chalk=(1.04,1.045,1.03)
    stone=(.92,.90,.84)
    arch=Site(origin[0],base,origin[1],yaw,reach=8400.)
    def crown(x):return -2.4-27.6*(x/96.6)**2
    def toe(x):return crown(x)-3.+.7*(x/96.6)**2
    def ring(x):
        return [(x,crown(x),-3.5),(x,crown(x),3.5),(x,toe(x),3.5),(x,toe(x),-3.5)]
    ts=np.linspace(-96.6,96.6,97)
    for a,d in zip(ts,ts[1:]):
        A,B=ring(a),ring(d)
        for i in range(4):arch.quad(A[i-1],A[i],B[i],B[i-1],CONCRETE,chalk if i!=3 else stone)
    for sign in [-1,1]:
        arch.box(96.6*sign,-32.,0.,5.4,4.15,4.9,CONCRETE,stone)
        for t in [12.075,24.15,36.225,48.3,60.375,72.45,84.525,96.6,114.57,132.53,150.5]:
            x=sign*t
            bottom=crown(x)-.2 if t<=96.6 else -34.
            top=rise(x)-29.5-1.42
            y=(bottom+top)*.5
            h=(top-bottom)*.5
            for z in (-2.29,2.29):
                arch.box(x,y,z,.47,h,.83,CONCRETE,chalk)
                support(x,base+y,z,.47,h,.83)
            arch.box(x,top-.07,0.,.74,.35,3.83,CONCRETE,stone)
    assert not old
    for a in np.arange(-150.5,150.5,2.):
        d=min(a+2.,150.5)
        y,y1=rise(a)-29.5-1.72,rise(d)-29.5-1.72
        for z in (-3.37,0.,3.37):
            arch.box((a+d)*.5,(y+y1)*.5,z,math.hypot(d-a,y1-y)*.5+.008,.65,.31,
                     CONCRETE,stone,tilt=math.atan2(y1-y,d-a))
    m.add(arch)
    # Handrails and two heights of crash rail, with red/white reflectors.
    for st in range(-400,400,40):
        hand=Site(origin[0]+st*f[0],0.,origin[1]+st*f[1],yaw,reach=1670.)
        for sign in (-1,1):
            for t in range(0,40,2):
                x=st+t
                y=7.+rise(x)
                nextY=7.+rise(x+2.)
                z=sign*(4.22+.15*smooth(185.,150.,abs(x)))
                tone=(.52,.62,.69)
                hand.box(t,y+.69,z,.046,.54,.046,IRON,tone)
                for h,width in [(1.19,.036),(.76,.103),(.43,.077)]:
                    hand.box(t+1.,(y+nextY)*.5+h,z-.06*sign,math.hypot(1.,(nextY-y)/2),width,.048,PAINT,(.79,.85,.89),tilt=math.atan2(nextY-y,2))
                if x%16==0:
                    hand.box(t,y+1.22,z,.065,.119,.055,33,(1.85,.32,.13) if sign>0 else (1.72,1.5,1.05))
        m.add(hand)
    # Bring the karst banks to the arch springings, leave the navigation
    # channel open, and keep the old land untouched at both road joints.
    lo=np.floor((origin-396-s.origin)/2).astype(int)
    ij=np.stack(np.meshgrid(np.arange(396),np.arange(396)),-1)+lo
    p=s.origin+2.*ij
    x,z=local(p)
    y=terrain(s,p)
    d=abs(x)
    surface=7.+rise(x)
    ribs=.94*np.sin(x*.25+np.sin(z*.22))+.69*np.sin(z*.37-x*.11)+.48*np.sin(z*.58+x*.48)
    edge=abs(z)+ribs*smooth(5.,12.,abs(z))
    shelf=np.minimum(surface-1.28,3.9+(d-93.)*.54)
    landing=shelf-.73*np.maximum(edge-4.1,0.)+ribs*smooth(5,16,edge)
    landing=np.minimum(landing,6.+(d-96.)*1.3)
    target=np.maximum(y,landing)
    blend=smooth(65.,88.,d)*smooth(395.,350.,d)*smooth(73.,44.,abs(z))
    mask=(blend>.001)&(target>y)&(y<surface-1.)
    return ij[mask],(y+(target-y)*blend)[mask]

def timber(s,m):
    # Short forest spans get a dressed stone base, oak cap and guard.
    # Retain openings, deck joins and the existing contact volume.
    pts=s.lines['l_vento_a'][1:17]
    tree=cKDTree(pts[:,[0,2]])
    for j,c in enumerate(m.chunks):
        if tree.query(np.array(c['centre'])[::2])[0]>18 or c['reach']!=5200:continue
        v,p=m.part(j); layer=v['c'][:,3]
        if 11 not in layer: continue
        wall=layer==BLOCK
        v['c'][layer==CONCRETE,3]=BLOCK
        v['c'][layer==BLOCK,:3]=[107,99,83]
        p[wall,1]-=.48*np.clip((p[wall,1]-pts[tree.query(p[wall][:,[0,2]])[1],1]-.15)/.8,0.,1.)
        reframe(m,j,p)
        print('Woodland deck',j)
    mesh=Site(*pts[0,:3],reach=630.)
    boxes=cKDTree(m.revised[:,[0,2]])
    for sg in (-1,1):
        n=side(pts[:,3:5])
        rim=pts[:,:3].copy()
        rim[:,[0,2]]+=n*(sg*(pts[:,5:6]+.64))
        rim[:,1]-=sg*(pts[:,5]+.64)*pts[:,7]
        for i in range(len(pts)-1):
            a,b=rim[i:i+2]-mesh.o
            if boxes.query(rim[i,[0,2]])[0]>3.35:continue
            u=b-a; yaw=-math.atan2(u[2],u[0])
            tilt=math.atan2(u[1],math.hypot(*u[::2]))
            mesh.box(*(a+[0,.68,0]),.092,.45,.089,PLANK,(.68,.56,.42),turn=yaw)
            for h in [.64,1.01]:
                mesh.box(*((a+b)*.5+[0,h,0]),np.linalg.norm(u)*.507,.073,.078,PLANK,(.97,.83,.64),turn=yaw,tilt=tilt)
            mesh.box(*(a+[0,1.12,0]),.10,.033,.097,IRON,(.59,.59,.54),turn=yaw)
    m.add(mesh)

