"""Finish the walkable spaces between house footprints on the packed survey.
Input paths: roadEnds, panels, separate-output. Use just the first channel
of the dress map for town paving and preserve the field/yard channel bitwise.
"""
import os,sys,shutil
if __name__=='__main__':os.environ.setdefault('NUMBA_NUM_THREADS','1')
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from survey_detail import Survey,Masonry,unit,side,smooth,terrain
from thin_panels import SitePack
from hill_roads import footprint,write_ground
from termini import wall
from kit import Site,BLOCK,DRY
from courtyards import furniture

class Belvedere:
    # Local distances along the west wall of the house beside the D8.
    # The lamp on the existing parapet marks the other end of the bay.
    name='baska'
    o=np.array([4770.06,3025.805])
    t=unit(np.array([-.377,.926]))
    u=side(t)
    def __init__(self,s):
        self.s=s
        p=s.lines['d8d'][3882]
        assert abs((p[[0,2]]-self.o)@self.t+12.3)<.1 and abs(p[1]-83.5)<.05
    def point(self,u,t):return self.o+self.u*u+self.t*t
    def grade(self):
        ij,p=footprint(self.s,self.s.lines['d8d'][3882:3883],24.)
        u=(p-self.o)@self.u
        t=(p-self.o)@self.t
        existing=terrain(self.s,p)
        # Leave the highway triangles alone. A gentle crossfall continues
        # the approach without exposing the threshold under the house.
        w=smooth(-6.25,-4.65,t)*smooth(6.40,4.65,t)
        w*=smooth(-6.95,-1.82,u)*smooth(8.,6.46,u)
        level=83.59+.031*u+.018*(t+5.)-.0016*(t+2.)**2
        top=existing+w*(level-existing)
        # The old cliff had a spike behind the parapet. Cut back the spur
        # around the corner, leaving a bearing for the outer face.
        edge=np.maximum.reduce([u-5.5,t-2.72,.66*(u-4.1)+.75*(t-2.8)])
        blend=smooth(-6.2,-4.8,t)*smooth(7.4,5.5,t)*smooth(-5.,-2.,u)*smooth(13.,9.,u)
        limit=level-.53*np.maximum(0.,edge-1.26)**1.5
        top-=blend*np.maximum(0.,top-limit)
        take=abs(top-existing)>.0005
        return ij[take],top[take]

    def pier(self,m):
        x,z=p=self.point(5.34,-7.22)
        h=terrain(self.s,p)
        yaw=np.arctan2(-self.u[1],self.u[0])
        post=Site(x,h,z,yaw,reach=560.)
        post.box(0,.16,0,.438,.47,.438,DRY,(.96,.93,.84))
        post.box(0,.77,0,.412,.15,.412,BLOCK,(.91,.89,.83))
        post.box(0,.924,0,.448,.038,.448,BLOCK,(.62,.58,.51))
        post.box(0,1.01,0,.484,.063,.484,BLOCK,(1.04,1.02,.92))
        m.add(post)
        m.fixed_walls.append([x,h+.38,z,.445,.695,.445,yaw])

def mask(s,e,out):
    # Select gaps with opposing building fronts, not the open fields
    # behind the last house. Never consume a crop, dirt track or mud pit.
    maps=s.meta('maps')
    g=maps['give']
    raw=s.view('maps',g['data'],'u1').reshape(g['h'],g['w'],4)
    flags=raw[:,:,2]
    paved=(flags&16)!=0
    free=(flags==0)&(raw[:,:,0]<24)&(raw[:,:,1]<55)
    b=s.boxes
    houses=b[(b[:,3]>1.85)&(b[:,4]>2.4)&(b[:,5]>2.)&(b[:,3]<11.)&(b[:,5]<12.)].astype(float)
    candidates=np.unique(((houses[:,[0,2]]-s.origin)/4).astype(int),axis=0)
    offsets=np.indices((11,11)).reshape(2,-1).T-5
    ij=np.unique((candidates[:,None,:]+offsets).reshape(-1,2),axis=0)
    i,j=ij.T
    ok=(i>=5)&(j>=5)&(i<g['w']-5)&(j<g['h']-5)
    i,j=i[ok],j[ok]
    inside=free[j,i]
    i,j=i[inside],j[inside]
    o=s.origin+np.column_stack([4*i+1,4*j+1])
    bld=cKDTree(houses[:,[0,2]])
    dist,idx=bld.query(o,k=8)
    q=houses[idx]
    x,z=np.moveaxis(o[:,None]-q[:,:,[0,2]],-1,0)
    c,t=np.cos(q[:,:,6]),np.sin(q[:,:,6])
    dx=np.maximum(abs(c*x-t*z)-q[:,:,3],0.)
    dz=np.maximum(abs(t*x+c*z)-q[:,:,5],0.)
    gap=np.hypot(dx,dz)
    near=gap<11.6
    closest=np.argmin(gap,axis=1)
    opposite=(x*x[np.arange(len(o)),closest,None]+z*z[np.arange(len(o)),closest,None])<-.31*dist*dist[np.arange(len(o)),closest,None]
    grouped=(near.sum(1)>=2)&((near&opposite).any(1))&((gap<16.).sum(1)>=3)
    p=o[grouped]
    i,j=i[grouped],j[grouped]
    y=terrain(s,p)
    grade=np.maximum(abs(terrain(s,p+[2.,0.])-terrain(s,p-[2.,0.])),
                     abs(terrain(s,p+[0.,2.])-terrain(s,p-[0.,2.])))/4.
    # At least two directions already have paving within three cells.
    count=np.zeros(len(i),int)
    for x,z in [(1,0),(-1,0),(0,1),(0,-1)]:
        count+=np.any([paved[j+n*z,i+n*x] for n in range(1,4)],axis=0)
    use=(y>1.8)&(grade<.32)&(count>=2)
    gravel=np.vstack([s.lines[k][:,[0,2]] for k,w in s.ways.items() if w['kind']==5])
    use&=cKDTree(gravel).query(p)[0]>9.
    # Test the actual plant positions. Do not fill the base of a tree or
    # a shrub in a garden, even when several buildings surround it.
    tree=s.meta('woods')
    for key in ['trees','shrubs','rocks']:
        a=s.view('woods',tree[key]['data'],np.dtype([('p','<f4',3),('w','<u4')]))
        x,z=((a['p'][:,[0,2]]-s.origin+1)/4).astype(int).T
        valid=(x>=0)&(z>=0)&(x<g['w'])&(z<g['h'])
        free[z[valid],x[valid]]=False
    patch=np.zeros_like(paved)
    patch[j[use],i[use]]=True
    # Give the new landing the same material as the adjoining pavement.
    i,j=np.rint((e.o-s.origin-1)/4).astype(int)
    for z in range(j-3,j+3):
        for x in range(i-3,i+3):
            rel=s.origin+np.array([4*x+1,4*z+1])-e.o
            if -3.6<rel@e.u<7.2 and -6.3<rel@e.t<4.6:patch[z,x]=True
    patch&=free
    print('Town cells',int(patch.sum()),'old',int(paved.sum()))
    path=out/'maps.bin'
    shutil.copyfile(s.src/'maps.bin',path)
    tags=np.memmap(path,mode='r+',dtype='u1',offset=g['data'][0],shape=raw.shape)
    tags[:,:,2][patch]|=16
    tags.flush()
    # Regenerate only modified BC5 blocks. Preserve each block's second
    # 8 bytes (the crops and concrete yards) and all other map textures.
    from bc import bc4,byte,halve
    layers=maps['textures']['dress']['levels'][0]
    delta=gaussian_filter(patch.astype('f4'),.7)
    value=gaussian_filter((paved|patch).astype('f4'),.7)
    for level,loc in enumerate(layers[:5]):
        nx,ny=value.shape[1]//4,value.shape[0]//4
        update=delta.reshape(ny,4,nx,4).max((1,3))>.001
        blocks=value.reshape(ny,4,nx,4).transpose(0,2,1,3)[update]
        layer=np.memmap(path,mode='r+',offset=loc[0],dtype='u1',shape=(ny,nx,16))
        layer[:,:,:8][update]=bc4(byte(blocks.reshape(-1,4)))
        layer.flush()
        print('Paving LOD',level,'blocks',len(blocks))
        value=halve(value)
        delta=halve(delta)
    for x,z in [(4770.06,3025.805),(5586.24,3940.09),(5656.65,4038.10)]:
        i,j=np.floor((np.array([x,z])-s.origin-1)/4.).astype(int)
        print('material',x,z,'old',paved[j:j+2,i:i+2].sum(),'new',((tags[j:j+2,i:i+2,2]&16)>0).sum(),'of 4')
    return patch

def finish(src,panels,out):
    if out.resolve() in (src.resolve(),panels.resolve()):raise ValueError('Use a separate output')
    out.mkdir(exist_ok=True,parents=True)
    s=Survey(src)
    e=Belvedere(s)
    write_ground(s,out,[e.grade()])
    mask(s,e,out)
    m=Masonry(SitePack(panels))
    assert not m.s.sites.get('belvedere') and m.s.sites.get('singleSheets')
    m.extra_walls=[]
    m.fixed_walls=[]
    m.s.boxes=m.s.view('sites',m.s.sites['boxes'],'<f4').reshape(-1,7)
    wall(m,e,[(-2.25,2.57),(.3,2.57),(2.38,2.57),(4.10,1.99),
              (5.02,.87),(5.43,-.5),(5.43,-3.72),(5.38,-7.26)],
              DRY,(1.02,.97,.84),.926,.28,True)
    e.pier(m)
    m.s.sites['belvedere']={'first':len(m.s.boxes),'count':len(m.fixed_walls)}
    furniture(m,e)
    m.save(out)
    # The four original contact strips must still be seated on the D8.
    q=s.lines['d8d'][3865:3900]
    a=q[:,None,[0,2]]+np.linspace(-4.35,4.35,21)[None,:,None]*side(q[:,None,3:5])
    h=abs(terrain(s,a)-terrain(Survey(src),a))
    print('D8 approach samples',h.size,'max change m',h.max())
    assert h.max()<.002
    u,t=np.mgrid[-1.1:4.6:.2,-6.5:2.11:.2]
    top=terrain(s,e.o+u[...,None]*e.u+t[...,None]*e.t)
    grade=np.hypot(*np.gradient(top,.2)).max()
    print('Landing grade',grade,'height',top.min(),top.max())
    assert grade<.14

if __name__=='__main__':finish(*map(Path,sys.argv[1:]))
