"""Fit D106 to a 100 m radius mainland bend and the fixed limits of the
compressed atlas. Stations increase towards Pag. No raw map tiles are used.
Geometry reference: Ille & Kopljar (HKIG 2020, p. 5). Orientation checked
against OpenStreetMap contributors, way 145558689. See licenses/Pag.txt.
"""
import sys
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline, BPoly
from scipy.integrate import cumulative_trapezoid
from scipy.spatial import cKDTree
from survey_detail import Survey, Masonry, unit, side, smooth, terrain
from hill_roads import write_ground
from pag import reframe
from pag_lanes import align as align_lanes
from store import Pack

class Alignment:
    def __init__(self,s):
        road=s.lines['pag']
        assert not s.ways['pag']['old'] and 'pagBend' not in s.sites
        self.o=road[340,[0,2]]
        self.f=unit(road[340,3:5])
        self.r=side(self.f)
        self.road=road
        # Tangent, short curvature transition and constant radius, then
        # ease back to the tangent along the mainland headland.
        t=np.linspace(0.,193.,1931)
        k=.01*smooth(88.,96.,t)*smooth(147.,135.,t)
        heading=cumulative_trapezoid(k,t,initial=0.)
        u=cumulative_trapezoid(np.cos(heading),t,initial=0.)
        v=cumulative_trapezoid(np.sin(heading),t,initial=0.)
        # A fair return to the pre-existing landing at station 280. The
        # mainland beyond the headland belongs to the smaller-scale map.
        end=400.
        start=u[-1]
        join=BPoly.from_derivatives([start,268.,end],
            [[v[-1],np.tan(heading[-1]),0.],[59.,-.13,-.012],[0.,0.,0.]])
        a=np.linspace(start,end,2401)[1:]
        d=np.r_[u,a]
        w=np.r_[v,join(a)]
        self.extent=end
        self.bend=CubicSpline(d,w,bc_type='clamped')
        # Work in arc length around the bend. Tie to exact 2 m samples
        # at both ends and distribute the sub-metre residual off the bridge.
        length=np.r_[0.,np.hypot(np.diff(d),np.diff(w)).cumsum()]
        self.extra=int(round((length[-1]-end)/2))
        self.delta=2*self.extra
        self.length=length[-1]
        self.param=CubicSpline(length,d)
        self.dist=CubicSpline(d,length)
        self.origin_index=340+self.extra

    def local(self,p):
        delta=p-self.o
        return delta@self.f,delta@self.r

    def location(self,x):
        # x denotes station on the unbent deck, negative to the mainland.
        # Ease the reparameterisation in after the end bearing so neither
        # the 193.2 m arch nor the 23.3 m bays can be stretched.
        d=np.clip(-x,0.,self.extent)
        travel=d+smooth(153.,400.,d)*(self.length-self.extent)
        along=self.param(travel)
        a=np.where((x<0)&(x>=-400.),-along,x)
        return a,self.bend(along),-self.bend(along,1)

    def place(self,x,z):
        u,v,slope=self.location(x)
        normal=(self.r-slope[...,None]*self.f)/np.hypot(1.,slope)[...,None]
        return self.o+u[...,None]*self.f+v[...,None]*self.r+np.asarray(z)[...,None]*normal

    def arclength(self,x):
        return np.asarray(x)+self.delta-self.delta*smooth(153.,400.,-x)

    def from_station(self,t):
        # t is signed metric distance to the crown after repacking.
        xs=np.linspace(-400.,0.,4001)
        return np.interp(t,self.arclength(xs)-self.delta,xs)


def resample(c):
    # Keep every survey mark outside the structure, including the junction
    # with D8 and both of Pag's traffic hand-offs, exactly where it was.
    before=c.road
    t=np.arange(-400.-c.delta,0.,2.)
    x=c.from_station(t)
    b=before[140:340]
    u,_=c.local(b[:,[0,2]])
    q=np.empty((len(t),8))
    q[:,[0,2]]=c.place(x,0.)
    q[:,1]=np.interp(x,u,b[:,1],right=before[340,1])
    q[:,5]=3.60+.2*smooth(-166.,-130.,x)
    du,_,slope=c.location(x)
    q[:,3:5]=unit(c.f+slope[:,None]*c.r)
    q[:,6]=c.bend(-du,2)/(1.+slope*slope)**1.5
    q[:,7]=0.
    line=np.concatenate((before[:140],q,before[340:]))
    # Match the widening on the island end as well.
    sel=line[c.origin_index:c.origin_index+100]
    sel[:,5]=3.60+.2*smooth(188.,152.,c.local(sel[:,[0,2]])[0])
    distances=np.linalg.norm(np.diff(line[139:c.origin_index+1][:,[0,2]],axis=0),axis=1)
    assert max(abs(distances-2.))<.025
    print('D106 added',c.extra,'stations, length delta',c.delta,'m, step min/max',distances.min(),distances.max())
    return line

def relocate(s,c,out):
    line=resample(c)
    r=s.ways['pag']
    owner=list(s.ways).index('pag')
    # All bends lie above an already modelled bridge. Painted road cells
    # have no span here. Only their station numbers need adjusting.
    seg=s.view('roads',s.net['segments'],'<f4').reshape(-1,12).copy()
    mine=seg[:,9].astype(int)//64==owner
    assert not np.any(mine&(seg[:,8]>275.)&(seg[:,8]<690.))
    seg[mine&(seg[:,8]>680.),8]+=c.delta
    cells=s.view('roads',s.net['cells'],'<u4')
    def index(i):return i+c.extra if i>=340 else i
    for way in s.ways.values():
        if way['first']>r['first']:way['first']+=c.extra
        for j in way['joins']:
            if j and j[0]=='pag':j[1]=index(j[1])
        for j in way['meets']:
            if j[1]=='pag':j[2]=index(j[2])
    assert not r['meets'] and not r.get('accesses')
    for j in r['spans']:j[1:]=list(map(index,j[1:]))
    r['count']=len(line)
    s.lines['pag']=line
    p=Pack(out,'roads')
    p.db=s.net.copy()
    p.db.update(line=p.put(np.concatenate(list(s.lines.values())).astype('<f4')),
                cells=p.put(cells),segments=p.put(seg))
    p.close()

def restation(m,j,v,c):
    fr=np.array(m.f[j],float)
    start=fr[7]-1.
    if start>680:
        fr[7]+=c.delta
    else:
        uv=v['uv'].astype(float)*fr[6]/32767.+fr[4:6]
        select=v['c'][:,3]==11
        # Road UV is local to the tile, the high part lives in frame.w.
        uv[select,1]=c.arclength(start+uv[select,1]-680.)+680.-start
        fr[4:6]=(uv.max(0)+uv.min(0))*.5
        fr[6]=np.ptp(uv,axis=0).max()*.50005
        v['uv']=np.rint((uv-fr[4:6])*32767./fr[6])
    m.f[j]=fr

def turn_normals(v,angle):
    octa=v['n'].astype(float)/127.
    y=1.-np.abs(octa).sum(1)
    xz=np.where(y[:,None]<0.,(1.-abs(octa[:,::-1]))*np.where(octa>=0,1.,-1.),octa)
    turned=xz*np.cos(angle)[:,None]+side(xz)*np.sin(angle)[:,None]
    turned/=np.maximum(np.abs(turned).sum(1)+abs(y),1.e-9)[:,None]
    v['n']=np.rint(127*np.where(y[:,None]<0.,(1.-abs(turned[:,::-1]))*np.where(turned>=0,1.,-1.),turned))

def warp(m,c):
    db=m.s.sites['pagStructure']
    first,n,start,number=db['coast']
    hand,rails=db['hardware']
    shifted=[]
    owner=list(m.s.ways).index('pag')
    for j,chunk in enumerate(m.chunks):
        cx,z=c.local(np.array(chunk['centre'])[::2])
        near=-441.<cx<-43. and abs(z)<36.
        deck=chunk['reach'] in (5200.,9000.) and m.vertices[chunk['base']]['c'][2]==128+owner
        arch=j==db['arch']
        if not (arch or deck or (near and (chunk['reach'] in (245.,1670.) or
                first<=j<first+n or hand<=j<hand+rails))):continue
        v,p=m.part(j)
        x,w=c.local(p[:,[0,2]])
        sel=(x< -88.)&(x> -400.)
        if arch:
            # Retain the concrete arch and its springing. It is the
            # superstructure, not the arch ring, which rounds the bend.
            sel[:193*2*8]=False
            sel&=~((p[:,1]<7.78)&(x>-101.))
        if sel.any():
            p[sel,0:3:2]=c.place(x[sel],w[sel])
            angle=np.where(sel,np.arctan(c.location(x)[2]),0.)
            turn_normals(v,angle)
            reframe(m,j,p)
            shifted.append(j)
        if deck and m.frames[j,7]>220:
            restation(m,j,v,c)
    b=m.revised=m.s.boxes.copy()
    x,z=c.local(b[:,[0,2]])
    ids=np.arange(len(b))
    sel=(x< -88.)&(x> -400.)&((abs(z)<6.)|((ids>=start)&(ids<start+number)))
    assert not np.isin(ids[sel],m.s.view('sites',m.s.sites['weak'],'<u4').reshape(-1,2)[:,0]).any()
    b[sel,0:3:2]=c.place(x[sel],z[sel])
    b[sel,6]-=np.arctan(c.location(x[sel])[2])
    # Six-metre collision intervals become longer on the outside of a
    # bend. Measure the two real half-lengths instead of inflating all.
    guard=sel&(abs(b[:,3]-3.1)<.02)
    centres=c.place(x[guard],z[guard])
    lengths=[np.linalg.norm(c.place(x[guard]+k,z[guard])-centres,axis=1) for k in (-3.,3.)]
    b[guard,3]=np.maximum(*lengths)+.10
    print('Repositioned groups',len(shifted),'boxes',sel.sum(),'rails',guard.sum())
    m.s.sites['pagBend']=dict(crown=c.origin_index,extra=c.extra,moved=shifted)

def ground(s,c,out):
    # Inverse-map every height sample to the original cross-section.
    # Keep the untouched bank at the waterline and the opposite shore
    # outside the local displacement, including the D8 junction.
    ij=np.stack(np.meshgrid(np.arange(-248,249),np.arange(-248,249)),-1)
    ij+=np.floor((c.o-s.origin)/2.).astype(int)
    p=s.origin+2.*ij
    x,z=c.local(p)
    area=(x> -400)&(x< -88)&(abs(z)<138)
    p,x,z,ij=p[area],x[area],z[area],ij[area]
    base=terrain(s,p)
    grid=np.linspace(-400.,-88.,6241)
    near=cKDTree(c.place(grid,0.)).query(p)[1]
    u=grid[near]
    slope=c.location(u)[2]
    n=(c.r-c.f*slope[:,None])/np.hypot(1.,slope)[:,None]
    v=((p-c.place(u,0.))*n).sum(1)
    sample=c.o+u[:,None]*c.f+v[:,None]*c.r
    h=terrain(s,sample)
    influence=smooth(138.,95.,abs(z))*smooth(-400.,-378.,x)*smooth(-88.,-98.,x)
    lifted=base+influence*(h-base)
    mask=abs(lifted-base)>.005
    write_ground(s,out,[(ij[mask],lifted[mask])])
    print('Redirected ramp and banks',mask.sum(),'samples')

def replant(before,after,folder,out):
    # Carry the root or rock attachment depth with the terrain, even if a
    # rising bank would otherwise bury the object completely. Horizontal
    # positions and cell membership are fixed. Refresh vertical cull spans.
    import json
    data=np.fromfile(folder/'woods.bin','u1')
    meta=json.loads((folder/'woods.json').read_text(encoding='utf8'))
    crown=before.lines['pag'][340]
    for name in ('trees','shrubs','rocks'):
        desc=meta[name]
        def view(key,fmt):
            start,size=desc[key]
            return np.frombuffer(data,dtype=fmt,count=size//4,offset=start)
        p=view('data','<f4').reshape(-1,4)
        points=p[:,[0,2]]
        delta=points-crown[[0,2]]
        x=delta@crown[3:5]
        z=delta@side(crown[3:5])
        ids=np.flatnonzero((x<-82.)&(x>-405.)&(abs(z)<142.))
        if not len(ids):continue
        xy=points[ids]
        height=terrain(after,xy)-terrain(before,xy)
        p[ids,1]+=height
        start=view('start','<u4')
        spans=view('span','<f4').reshape(-1,2)
        for i in np.unique(np.searchsorted(start,ids,side='right')-1):
            h=p[start[i]:start[i+1],1]
            spans[i]=[h.min(),h.max()]
        print('Adjusted',name,int(np.sum(abs(height)>.01)),'above 1 cm, max %.3f m'%abs(height).max())
    data.tofile(out/'woods.bin')

def build(root,out):
    assert root.resolve()!=out.resolve()
    s=Survey(root)
    m=Masonry(s)
    out.mkdir(parents=True,exist_ok=True)
    c=Alignment(s)
    warp(m,c)
    relocate(s,c,out)
    align_lanes(s, m)
    ground(s,c,out)
    m.save(out)
    result=Survey(out)
    assert np.array_equal(result.lines['pag'][340+c.extra,:5],c.road[340,:5])
    for name,way in s.ways.items():
        if name!='pag':assert np.array_equal(s.lines[name],result.lines[name])
    replant(Survey(root),result,root,out)
    print('Preserved',len(s.ways)-1,'other alignments')
if __name__=='__main__':build(Path(sys.argv[1]),Path(sys.argv[2]))
