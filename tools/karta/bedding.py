"""Rebuild the road-cut limestone from its solid cores on the FINAL survey.
No changes to road, terrain, collision, boat or other site records. Can be run
against an original atlas or its own output. Only sites.{bin,json} are written.
"""
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey, Masonry, terrain, unit
from kit import Site, ROCK

BED = 37

def source(m):
    meta=m.s.sites.get('bedding')
    if meta:
        return meta['first'],meta['chunks'],meta['core']
    ids=[j for j,c in enumerate(m.chunks) if c['reach']==395.]
    assert ids and list(range(ids[0],ids[-1]+1))==ids
    sizes=[]
    for j in ids:
        v,_=m.part(j)
        assert len(v)%128==0 and np.all(v['c'][:,3]==ROCK)
        sizes.append(len(v)//128)
    # Match the contiguous band of original ribs by its dimensions AND its
    # centre in each mesh. Never assume other street passes preserve offsets.
    b=m.s.boxes
    sel=np.flatnonzero((abs(b[:,5]-b[:,3]*(.445/.70))<1.e-5)&(b[:,3]>.45)&(b[:,3]<1.70))
    runs=np.split(sel,np.flatnonzero(np.diff(sel)!=1)+1)
    rows,=[r for r in runs if len(r)==sum(sizes)]
    centers=np.concatenate([m.part(j)[1].reshape(-1,128,3).mean(1) for j in ids])
    assert np.max(np.linalg.norm(centers[:,[0,2]]-b[rows][:,[0,2]],axis=1))<.65
    return ids[0],sizes,int(rows[0])

def body(s,site,cores,seed,roads,step):
    """Zero set of joined, fractured beds, clipped below the surface."""
    from skimage.measure import marching_cubes
    from scipy.ndimage import label, gaussian_filter
    rng=np.random.default_rng(321410+seed)
    # Shared metric world grid. Density does not depend on camera or speed.
    radius=cores[:,3]*1.57+1.33
    c=cores[:,[0,2]]
    low=np.floor((c-radius[:,None]).min(0)/step)*step
    high=np.ceil((c+radius[:,None]).max(0)/step)*step
    ax,az=[np.arange(a,b+step*.5,step) for a,b in zip(low,high)]
    x,z=np.meshgrid(ax,az,indexing='ij')
    xz=np.stack([x,z],-1)
    land=terrain(s,xz)
    clear,j=roads.query(xz)
    clear-=s.mark[j,5]
    ymin=np.floor(max((cores[:,1]-cores[:,4]*1.44-1.).min(),land.min()-.44)/step)*step
    ymax=max((cores[:,1]+cores[:,4]*1.19+.91).max(),ymin+step*4)
    ay=np.arange(ymin,ymax,step)
    y=ay[None,:,None].astype('f4')
    X,Z=(q[:,None,:].astype('f4') for q in (x,z))
    # A continuous family of joints across the approach, turned with the
    # regional bed dip. One set cuts across, the other along the grain.
    u=X*.78+Z*.625
    v=Z*.78-X*.625
    strata=y+.24*u-.175*v+.058*np.sin(v*2.7+u*.94)
    joint=v-.33*y+.18*np.sin(u*1.85+v*.77)+.038*np.sin(strata*8.9+u*.48)
    cleft=np.maximum(0.,1.-np.abs(np.sin(joint*2.18)) * 2.95)
    crack=np.maximum(0.,1.-np.abs(np.sin(strata*4.71+.48*np.sin(joint*2.6))) * 2.20)
    # Use two octaves for actual silhouette wear. Smaller grains use the
    # filtered material normal in the fragment shader, never pixel noise.
    flake=.086*np.sin(u*3.81+y*2.78)*np.cos(v*4.71-y*.95)
    flake+=.041*np.sin(v*8.6+strata*7.2)*np.cos(joint*6.34+u*8.51)
    wear=cleft*(.091+.18*(.5+.5*np.sin(u*1.93+strata*1.17)))+crack*.108-flake
    base=land[:,None,:].astype('f4')
    field=np.full(wear.shape,100.,'f4')
    # Some convex crests occur one survey triangle in front of the core.
    # Detect them in metres, then extend the bed along just those ridges.
    # Leave hollows and the flat shoulder free of rock. The filtered crest
    # sets a broad bearing instead of duplicating the sharp triangle.
    rounded=gaussian_filter(land,.79/step)
    crest=land-rounded
    rise=np.clip((crest-.105)*1.8,0.,1.)
    ridge=gaussian_filter(rise,.42/step)
    ridge_top=rounded+.45*crest+np.clip(.72*crest,0.,.56)+np.clip(1.8*ridge-.32,-.47,.45)
    ridge_top=np.minimum(ridge_top,land+.54)
    edge=np.full(land.shape,100.)
    for x0,_,z0,a,_,_,_ in cores:
        edge=np.minimum(edge,np.hypot(x-x0,z-z0)-1.51*a)
    ridge_top-=np.maximum(0.,edge-.12)*.95
    ridge_top-=np.maximum(0.,2.08-clear)*1.32
    for k,(px,py,pz,a,h,d,yaw) in enumerate(cores):
        # A battered toe, inclined split faces and a broken shoulder. The
        # field stays tied to the original collision box in its local axes.
        ct,st=np.cos(yaw),np.sin(yaw)
        dx=(X-px)*ct-(Z-pz)*st
        dz=(Z-pz)*ct+(X-px)*st
        r=rng.uniform
        top=py+h
        depth=np.clip((top-y)/h,0.,2.)
        up=y-py
        along=dx+up*r(-.23,.23)
        across=dz+up*r(-.26,.26)
        # Clamp shearing high on the face. A few planes are deeply eroded
        # while other faces run on for several metres through the bed.
        ra=(.82+.27*depth)*a
        rb=(.81+.28*depth)*d
        rock=np.maximum(abs(along)-ra,abs(across)-rb)
        rock=np.maximum(rock,abs(.76*along+.65*across)-(.66*ra+.30*rb))
        rock=np.maximum(rock,abs(.68*along-.73*across)-(.51*ra+.57*rb))
        dip=dx*r(-.35,.33)+dz*r(-.58,.51)
        crest=top+.72*dip
        rock=np.maximum(rock,(y-crest)*.91)
        rock=np.maximum(rock,y-top-.08+.14*dx-.11*dz)
        rock=np.maximum(rock,.48*(y-top)+.26*dx+.62*abs(dz+.36*dx)-.27*d)
        rock=np.maximum(rock,.58*(y-top)-.39*dx+.43*abs(dz-.34*dx)-.30*a)
        # Fill a low shoulder over the sharp triangles where two rocks
        # meet. Thin out before reaching the road and the outer rim.
        radius=np.hypot(dx,dz)
        skirt=np.maximum(radius-1.38*a-.12,y-base-.11-np.maximum(0.,1.31*a-radius)*.48)
        skirt=np.maximum(skirt,y-top-.06+radius*.19)
        rock=np.minimum(rock,skirt)
        # Smooth union at the base, discrete joints above. No internal
        # stacked faces, overlapping caps or contact z-fighting.
        blend=np.maximum(0.,.38-np.abs(rock-field))
        field=np.minimum(field,rock)-blend*blend*(.25/.38)
    ridge_field=y-ridge_top[:,None,:].astype('f4')
    seam=np.maximum(0.,.32-np.abs(ridge_field-field))
    field=np.minimum(field,ridge_field)-seam*seam*(.25/.32)
    field+=wear
    field=np.maximum(field,.99-clear[:,None,:])
    field=np.maximum(field,base-y-.46)
    # Close the entire volume before marching. Remove hidden undersides
    # only after normals have been computed. Discard detached chips.
    for axis in range(3):
        for i in (0,-1):
            a=field.swapaxes(0,axis)[i]
            np.maximum(a,.21,out=a)
    solid,N=label(field<0.)
    if not N:return
    if N>1:
        keep=np.unique(solid[(base-y>.03)&(field<0.)])
        field[(solid>0)&(~np.isin(solid,keep))]=.08
        if field.min()>=0.:return
    pts,tris,normal,_=marching_cubes(field,0.,allow_degenerate=False)
    p=pts.astype(float)*step+[ax[0],ay[0],az[0]]
    clearance=p[:,1]-terrain(s,p[:,[0,2]])
    tris=tris[clearance[tris].max(1)>-.26]
    if not len(tris):return
    idx,tris=np.unique(tris.ravel(),return_inverse=True)
    p=p[idx]
    # skimage normals point towards lower values of the distance field.
    normal=-normal[idx]
    tri=tris.reshape(-1,3)
    q=p[tri[:50]]
    if np.sum(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])*normal[tri[:50,0]])<0.:
        tri=tri[:,::-1]
    # Estimate accessibility from the field outward along the normal.
    # Concavities retain dirt, water and lichens at all viewing distances.
    from scipy.ndimage import map_coordinates
    cavity=np.zeros(len(idx))
    for r,w in [(.16,.42),(.38,.33),(.69,.25)]:
        value=map_coordinates(field,(pts[idx]+normal*(r/step)).T,order=1,mode='constant',cval=r)
        cavity+=w*np.clip(1.-value/r,0.,1.)
    ao=1.-.78*cavity
    rgb=rng.uniform(.94,1.065)*np.array([1.035,1.008,.951])
    site.add(p,normal,np.stack([ao,clearance[idx]],1),tri,BED,rgb)

def cliff(s,boxes,j,cursor,marks):
    from scipy.spatial.distance import cdist
    from scipy.sparse.csgraph import connected_components
    # Connected in plan and elevation, using the original solid extents.
    r=boxes[:,3]
    h=boxes[:,4]
    linked=(cdist(boxes[:,[0,2]],boxes[:,[0,2]])<1.39*(r[:,None]+r)+.29)
    linked&=np.abs(np.subtract.outer(boxes[:,1],boxes[:,1]))<1.37*(h[:,None]+h)+.78
    n,ids=connected_components(linked,directed=False)
    for step in [.137,.165,.20,.24]:
        site=Site(0.,0.,0.,reach=655.)
        for group in range(n):
            take=np.flatnonzero(ids==group)
            body(s,site,boxes[take],cursor+int(take[0]),marks,step)
        if 0<site.n<65000:return site
    raise ValueError(f'Overflow in bed {j}: {site.n}')

def build(src,out):
    if src.resolve()==out.resolve():raise ValueError('Use a separate output folder')
    out.mkdir(exist_ok=True,parents=True)
    s=Survey(src)
    m=Masonry(s)
    first,sizes,core=source(m)
    end=first+len(sizes)
    boxes=s.boxes[core:core+sum(sizes)].astype(float)
    assert np.max(abs(boxes[:,1]+boxes[:,4]*.07/.85-terrain(s,boxes[:,[0,2]])))<.01
    # Ensure that replacement cannot cut through any other vertex stream.
    lo=m.chunks[first]['base']
    hi=m.chunks[end]['base']
    idx=[m.indices[c['first']:c['first']+c['count']] for c in m.chunks]
    for j,c in enumerate(m.chunks):
        if first<=j<end:continue
        if c['base']<hi:assert c['base']+int(idx[j].max())<lo
    m.v=[m.vertices[:lo]]
    m.nv=lo
    marks=cKDTree(s.mark[:,[0,2]])
    minimum=np.inf
    cursor=0
    for j,count in enumerate(sizes,first):
        site=cliff(s,boxes[cursor:cursor+count],j,cursor,marks)
        cursor+=count
        m.add(site)
        m.f[j]=m.f.pop()
        m.chunks[j]=m.chunks.pop()
        idx[j]=m.i.pop()
        pts=m.v[-1]['p']*(m.f[j][3]/32767.)+m.f[j][:3]
        d,k=marks.query(pts[:,[0,2]])
        minimum=min(minimum,float(np.min(d-s.mark[k,5])))
        assert idx[j].max()<site.n
    print('Chunks',len(sizes),'cores',cursor,'triangles',sum(len(i)//3 for i in idx[first:end]),
          'minimum vertex clearance from road %.3f m'%minimum)
    assert minimum>.65
    for j,c in enumerate(m.chunks):
        if not first<=j<end and c['base']>=hi:c['base']+=m.nv-hi
    m.v.append(m.vertices[hi:])
    m.nv+=len(m.vertices)-hi
    count=0
    for c,i in zip(m.chunks,idx):
        c['first']=count
        assert len(i)==c['count']
        count+=len(i)
    m.i=idx if count%2==0 else idx+[np.zeros(1,'<u2')]
    s.sites['bedding']=dict(first=first,core=core,chunks=sizes)
    m.save(out)
    # Verify the complete unmodified tail including collision data and every
    # texture plus ALL unrelated mesh/index streams in the written file.
    from thin_panels import SitePack
    original=Masonry(SitePack(src))
    result=Masonry(SitePack(out))
    assert np.array_equal(result.vertices[:lo],m.vertices[:lo])
    assert np.array_equal(result.vertices[-(len(m.vertices)-hi):],m.vertices[hi:])
    for j,c in enumerate(result.chunks):
        assert np.array_equal(idx[j],result.indices[c['first']:c['first']+c['count']])
        assert np.array_equal(result.part(j)[0],m.v[j-first+1] if first<=j<end else original.part(j)[0])
        if not first<=j<end:assert np.array_equal(result.frames[j],m.frames[j])
    with (src/'sites.bin').open('rb') as f,(out/'sites.bin').open('rb') as g:
        f.seek(s.meta('sites')['boxes'][0])
        g.seek(result.s.sites['boxes'][0])
        while True:
            a=f.read(1<<20)
            assert a==g.read(1<<20)
            if not a:break
    print('Collision records, other meshes and textures preserved.')
if __name__=='__main__':build(Path(sys.argv[1]),Path(sys.argv[2]))
