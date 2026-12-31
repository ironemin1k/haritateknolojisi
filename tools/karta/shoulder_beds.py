"""Attach broken lips and spurs to the most exposed banks of Velika kula.

Run after bedding, using a separate output directory. Never edit road samples
or the collision volumes of prior passes. Origins use the packed country grid.
"""
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey,Masonry,terrain,side
from bedding import cliff
from thin_panels import SitePack

def patches(s,roads):
    line=s.lines['t_torre']
    occupied=cKDTree(s.boxes[:,[0,2]])
    rng=np.random.default_rng(151753)
    u=rng.uniform
    for sign in [-1,1]:
        # Look for a steep cut just outside the shoulder, or a local crest
        # with an abrupt fall on its far side. Avoid the approach to the
        # old bridge and places with an existing freestanding object.
        places=[]
        for station in range(1340,min(len(line)-4,1625)):
            q=line[station]
            tangent=q[3:5]
            normal=side(tangent)*sign
            o=q[[0,2]]
            profile=terrain(s,o+np.arange(3.,10.)[:,None]*normal)-q[1]
            exposed=profile[4]-profile[1]
            peak=int(np.argmax(profile[1:5]))+1
            spur=profile[peak]>.44 and profile[peak]-profile[-1]>.76
            if not spur and (exposed<1.8 or profile[1]<-.38):continue
            radius=(3+peak) if spur else 5.27
            c=o+radius*normal
            if occupied.query(c)[0]<1.37:continue
            if places and np.linalg.norm(c-places[-1])<2.58:continue
            # Dissolution leaves long unbroken gaps as well as clusters.
            # Strong crests and severe slopes always earn treatment.
            if not spur and exposed<3.1 and rng.random()<.47:continue
            if not spur and np.sin(station*.335)+np.sin(station*.83)<-1.23:continue
            core=[]
            bearing=-np.arctan2(tangent[1],tangent[0])
            length=u(.75,1.34)
            # Stagger attached flakes along the dip. The smallest solid
            # is the talus step beneath the leading face.
            for j in range(rng.integers(2,5)):
                if j==0:
                    p=c
                    a=length
                    b=u(.40,.69)
                else:
                    scale=u(.31,.83)
                    p=c+tangent*(u(.55,1.90)*length*(-1 if j%2 else 1))
                    p+=normal*u(-.74,.59)
                    a=scale*length
                    b=scale*u(.41,.73)
                d,k=roads.query(p)
                if d-s.mark[k,5]-np.hypot(a,b)<.82:continue
                if occupied.query(p)[0]<.92:continue
                h=terrain(s,p)
                rise=a*u(.49,1.06)*(1. if not spur else .68)
                # Seats have an embedded heel on the uphill side. Keep
                # the solid core inset from the three fractured planes.
                core.append([p[0],h+.075*rise,p[1],a,rise,b,bearing+u(-.42,.42)])
            if not core:continue
            places.append(c)
            yield np.array(core)

def build(src,out):
    if src.resolve()==out.resolve():raise ValueError("Keep input and output separate")
    out.mkdir(exist_ok=True,parents=True)
    s=Survey(src)
    assert 'bedding' in s.sites
    m=Masonry(s)
    if 'shoulderBeds' in s.sites:raise ValueError('Use the pack before shoulder beds')
    start=len(m.chunks)
    m.extra_walls=[]
    m.fixed_walls=[]
    roads=cKDTree(s.mark[:,[0,2]])
    near=100.
    triangles=0
    # Follow the whole road with five transverse probes. The new geometry
    # must stay away from all lanes including a neighbouring hairpin.
    for i,boxes in enumerate(patches(s,roads)):
        mesh=cliff(s,boxes,i,171000+len(m.fixed_walls),roads)
        mesh.reach=360.
        m.add(mesh)
        f=m.f[-1]
        p=m.v[-1]['p']*(f[3]/32767.)+f[:3]
        d,k=roads.query(p[:,[0,2]])
        near=min(near,float(np.min(d-s.mark[k,5])))
        triangles+=len(m.i[-1])//3
        # Inscribe within the ledge. Check each height against the actual
        # shell so a clipped or missing crest cannot carry an invisible cap.
        for x,y,z,a,h,b,yaw in boxes:
            c,t=np.cos(yaw),np.sin(yaw)
            dx=(p[:,0]-x)*c-(p[:,2]-z)*t
            dz=(p[:,0]-x)*t+(p[:,2]-z)*c
            top=p[(abs(dx)<a*.67)&(abs(dz)<b*.71),1]
            if not len(top):continue
            crown=min(y+.72*h,float(np.quantile(top,.86)))
            toe=y-.78*h
            if crown<y+.11:continue
            m.fixed_walls.append([x,(crown+toe)*.5,z,a*.73,(crown-toe)*.5,b*.77,yaw])
    assert near>.68 and m.fixed_walls
    boxes=np.array(m.fixed_walls)
    d,k=roads.query(boxes[:,[0,2]])
    gap=np.min(d-s.mark[k,5]-np.hypot(boxes[:,3],boxes[:,5]))
    assert gap>.75
    if sum(len(i) for i in m.i)%2:m.i.append(np.zeros(1,'<u2'))
    s.sites['shoulderBeds']=dict(first=start,count=len(m.chunks)-start,boxes=len(m.fixed_walls))
    m.save(out)
    packed=SitePack(out)
    b=packed.view('sites',packed.sites['boxes'],'<f4').reshape(-1,7)
    assert len(b)==len(s.boxes)+len(boxes) and np.array_equal(b[:len(s.boxes)],s.boxes)
    a=Survey(src)
    for name in ('weak','spots','streams','fallVertices','fallIndices','mist'):
        assert np.array_equal(a.view('sites',a.sites[name],'u1'),packed.view('sites',packed.sites[name],'u1'))
    print('Velika kula:',len(m.chunks)-start,'sites,',len(boxes),'solid cores,',triangles,'triangles')
    print('Minimum road edge distance: mesh %.3f m, solid %.3f m'%(near,gap))
if __name__=='__main__':build(Path(sys.argv[1]),Path(sys.argv[2]))
