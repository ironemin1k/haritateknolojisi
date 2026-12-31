"""Seasonal cultivation, watercourses and windbreaks on the final 4 m survey.

Static tree transmittance and first height moment are prefiltered together.
The sun direction and the actual length of the shadow are evaluated at runtime.
"""
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from numba import njit
from survey_detail import smooth, terrain
from polja import COS, SIN, STRIP, strips

STEP = 4.
PLANT = np.dtype([('p','<f4',3),('w','<u4')])


@njit(cache=True)
def upstream(h, order):
    # Multiple flow direction. A closed depression really is a sink here.
    H,W = h.shape
    area = np.ones((H,W),np.float32)
    for n in order:
        z,x = n//W, n%W
        if z==0 or z==H-1 or x==0 or x==W-1:
            continue
        total = 0.
        for j in range(-1,2):
            for i in range(-1,2):
                grade = max(0., h[z,x]-h[z+j,x+i])*(.70710678 if i*j else 1.)
                total += grade*grade
        if total>1.e-12:
            flow = area[z,x]/total
            for j in range(-1,2):
                for i in range(-1,2):
                    grade = max(0.,h[z,x]-h[z+j,x+i])*(.70710678 if i*j else 1.)
                    area[z+j,x+i] += flow*grade*grade
    return area


def drainage(ground, slope, mire):
    h = ndi.gaussian_filter(ground,1.9)
    area = upstream(h,np.argsort(h.ravel(),kind='stable')[::-1])
    # At equal drained area, favour low-gradient swales over steep gullies.
    spread = np.log1p(area/(1.+16.*slope))
    wet = .45*ndi.gaussian_filter(spread,1.35) + .55*ndi.gaussian_filter(spread,4.8)
    relief = ndi.gaussian_filter(h,5.)-h
    wet = smooth(1.12,4.4,wet+np.clip(relief,-.85,.85)*.8)
    return np.maximum(wet,ndi.gaussian_filter(mire.astype('f4')/255.,1.25)*.92)


def holdings(s, soil, gradient, wide, bands, wet, drive, rng):
    # Each property contains several of the survey's long, narrow strips.
    # Group grain and hay into larger inclined plots. Keep permanent crop
    # rows, roadside yards and greenhouse sites at their surveyed locations.
    j,i = np.nonzero(wide)
    x,z = s.origin[0]+STEP*i, s.origin[1]+STEP*j
    u = .976*x+.218*z + 57*bands(355,j,i)+3.4*bands(98,j,i)
    v = .976*z-.218*x + 36*bands(402,j,i)+2.6*bands(83,j,i)
    # Vary the local alignment with the valley floor, up to ~12 degrees.
    v += np.clip(gradient[0][j,i]*125.,-15.,15.)
    u += np.clip(gradient[1][j,i]*125.,-15.,15.)
    spans = np.array([151.,67.])
    dims = (np.ceil(np.max(np.abs(np.c_[u,v]),axis=0)/spans)+3).astype(int)
    pins = np.indices(2*dims+1).reshape(2,-1).T-dims
    pins = pins+rng.uniform(-.39,.39,pins.shape)
    d,a = cKDTree(pins).query(np.column_stack([u,v])/spans,k=2)
    dp = (pins[a[:,0]]-pins[a[:,1]])/spans
    border = (d[:,1]**2-d[:,0]**2)*.5/np.maximum(.0001,np.linalg.norm(dp,axis=1))
    # One sowing date per farm, fine soil differences inside the parcel.
    crop = soil[j,i,2]
    stock = rng.uniform(.13,.94,len(pins))[a[:,0]]
    cereal = np.where(crop==1,.87,.33)
    keep = ndi.maximum_filter(drive[...,1],11)[j,i]>0
    blend = np.where(keep,0.,.74)
    stage = cereal*(1-blend)+stock*blend
    stage = np.where(crop==2,.07+.2*stock,stage)
    stage += .048*bands(46,j,i)-.21*(wet[j,i]-.34)
    stage -= .14*smooth(4.8,.5,border)
    managed = np.zeros_like(wet)
    managed[j,i] = np.clip(stage,.025,.99)
    return managed


def windbreaks(s, original, shrubs, wet, grass, soil, drive, slope, rng, bands):
    # Two habitats: shelter along established field edges and gallery woods
    # where tributaries meet. Leave the mud itself and access roads open.
    free = (soil[...,2]==0)&(soil[...,0]<12)&(soil[...,1]==0)&(drive[...,1]==0)
    free &= slope<.225
    free[:8] = free[-8:] = False
    free[:,:8] = free[:,-8:] = False
    farm = ndi.maximum_filter((soil[...,2]>0)&(soil[...,2]<=6),5)
    margin = (grass[...,1]>.055)|farm
    site = (grass[...,0]>.04)&(margin | (wet>.34))
    j,i = np.nonzero(site&free)
    copse = bands(90,j,i)+.45*bands(27,j,i)
    keep = (copse+.62*wet[j,i]>.38)&(rng.random(len(i))<(.19+.28*wet[j,i]+.21*margin[j,i]))
    j,i = j[keep],i[keep]
    p = s.origin+np.stack([i,j],1)*STEP+rng.uniform(-1.94,1.94,(len(i),2))
    # Keep all roots off tilled ground, including the analytical lookup
    # at the centre of a parcel (a 4 m nearest-texel test alone can miss it).
    _,_,a,b,span,off = strips(*p.T)
    u,v = (a+.5)*span-off,(b+.5)*STRIP
    pivot = np.stack([u*COS-v*SIN,u*SIN+v*COS],1)
    x,z = np.floor((pivot-s.origin)/STEP).astype(int).T
    ok = (x>=0)&(z>=0)&(x<free.shape[1])&(z<free.shape[0])
    ok[ok] &= soil[z[ok],x[ok],2]==0
    for box in s.boxes:
        cx,cz = (box[[0,2]]-s.origin)/STEP
        reach = (np.hypot(box[3],box[5])+10.)/STEP
        free[max(0,int(cz-reach)):max(0,int(cz+reach)+1),
             max(0,int(cx-reach)):max(0,int(cx+reach)+1)] = False
    ok &= free[j,i]
    road = cKDTree(s.mark[:,[0,2]])
    dist,idx = road.query(p,k=8)
    ok &= (dist-s.mark[idx,5]).min(axis=1)>27.
    for plants,gap in [(original['trees'],5.6),(original['rocks'],3.6),(original['shrubs'],1.9),(shrubs,1.55)]:
        ok[ok] &= cKDTree(plants['p'][:,[0,2]]).query(p[ok],distance_upper_bound=gap)[0]>gap
    p = p[ok]
    damp = wet[j[ok],i[ok]]
    # Sequential thinning, never drop a tree just because it is close to
    # an earlier candidate which was itself discarded.
    order = rng.permutation(len(p))
    p,damp = p[order],damp[order]
    neighbours = cKDTree(p).query_ball_point(p,5.15)
    use = np.ones(len(p),bool)
    for k,near in enumerate(neighbours):
        if use[k]:
            use[near] = False
            use[k] = True
    p,damp = p[use],damp[use]
    names = {m['name']:k for k,m in enumerate(s.meta('plants')['models'])}
    wetKinds = np.array([names[t] for t in ('ash','poplar','ash','oak2','poplar','walnut')])
    dryKinds = np.array([names[t] for t in ('oak1','oak2','oak2','walnut','ash','oak1')])
    k = rng.integers(0,len(wetKinds),len(p))
    kind = np.where(damp>rng.uniform(.16,.72,len(p)),wetKinds[k],dryKinds[k]).astype('u4')
    scale = rng.uniform(.52,.99,len(p))*(1.+.13*damp)
    out = np.zeros(len(p),PLANT)
    out['p'] = np.c_[p[:,0],terrain(s,p)-.107,p[:,1]]
    out['w'] = (kind|(rng.integers(0,256,len(p),dtype='u4')<<6)|
                (np.rint((scale-.3)*150).astype('u4')<<14)|(rng.integers(0,1024,len(p),dtype='u4')<<22))
    print('Windbreaks',len(p),'Levantska',np.count_nonzero((p[:,0]>8300)&(p[:,1]<-6400)),flush=True)
    return out


@njit(cache=True)
def project(positions, heights, radii, H, W):
    # Integrate a porous ellipsoidal crown at four subcell positions.
    # The optical depth sum is stable even when the crowns overlap.
    mass = np.zeros((H,W),np.float32)
    moment = np.zeros_like(mass)
    for k in range(len(heights)):
        x,z = positions[k]
        r = radii[k]/STEP
        for j in range(max(0,int(z-r-.5)),min(H,int(z+r+.5)+1)):
            for i in range(max(0,int(x-r-.5)),min(W,int(x+r+.5)+1)):
                v = 0.
                for u in (-.25,.25):
                    for w in (-.25,.25):
                        q = ((i+u-x)**2+(j+w-z)**2)/(r*r)
                        if q<1.:
                            v += .53*np.sqrt(1.-q)
                mass[j,i] += v
                moment[j,i] += v*heights[k]
    alpha = 1.-np.exp(-mass)
    return alpha,moment*alpha/np.maximum(mass,1.e-5)/32.


def crowns(s,trees,shape):
    models = s.meta('plants')['models']
    # Recover crown widths from vertices in the high-detail model. Using
    # the culling sphere here would turn every slender poplar into an oak.
    from brnistra import VERTEX
    verts = s.view('plants',s.meta('plants')['vertices'],VERTEX)
    tri = s.view('plants',s.meta('plants')['indices'],'<u4')
    radii = np.zeros(len(models))
    ids = trees['w']&63
    for k in np.unique(ids):
        m = models[k]
        a,n,b = m['lods'][0]
        pts = verts[b+tri[a:a+n]]['p']
        pts = pts[pts[:,1]>.24*m['height']]
        radii[k] = np.quantile(np.linalg.norm(pts[:,[0,2]],axis=1),.92)*m['scale']
    size = .3+((trees['w']>>14)&255)/150.
    height = np.array([m['height']*m['scale'] for m in models])[ids]*size
    radius = np.clip(radii[ids]*size,1.05,9.)
    a,b = project((trees['p'][:,[0,2]]-s.origin)/STEP,height,radius,*shape)
    print('Crowns',len(ids),'radius percentiles',np.round(np.percentile(radius,[5,50,95]),2),
          'cover km2',round(a.sum()*16/1e6,2),flush=True)
    return np.stack([a,np.minimum(1.,b)],axis=2).astype('f4')


def bake_valleys(s,original,shrubs,grass,soil,drive,ground,slope):
    rng = np.random.default_rng(351061)
    H,W = slope.shape
    def bands(span,j,i):
        shape = np.ceil(np.array([H,W])*STEP/span).astype(int)+3
        field = rng.standard_normal(shape).astype('f4')
        return ndi.map_coordinates(field,[j*STEP/span+1,i*STEP/span+1],order=3)
    wet = drainage(ground,slope,soil[...,0])
    tilled = ndi.maximum_filter((soil[...,2]>0)&(soil[...,2]<=6),5)
    gradient = np.gradient(ndi.gaussian_filter(ground,12.),STEP)
    season = holdings(s,soil,gradient,tilled,bands,wet,drive,rng)
    trees = windbreaks(s,original,shrubs,wet,grass,soil,drive,slope,rng,bands)
    atlas = crowns(s,np.concatenate([original['trees'],trees]),(H,W))
    hydro = np.stack([season,wet],axis=2)
    assert len(trees) and np.isfinite(atlas).all() and np.isfinite(hydro).all()
    return trees,hydro,atlas
