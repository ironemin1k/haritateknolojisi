"""Stitch the cultivated strips into the grazed margins of the poljes.
Run on the final seated survey. The cover map and extra shrubs share a pack.
The original crop codes, trees, rocks, road heights and buildings are immutable.
"""
from pathlib import Path
import sys
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from bc import normal_chain
from store import Pack
from polja import COS, SIN, STRIP, strips
from survey_detail import Survey, terrain, smooth

STEP = 4.
H, W = 4096, 5120
PLANT = np.dtype([('p', '<f4', 3), ('w', '<u4')])


def undergrowth(s, original, rng, j, i, moisture):
    # Breaks in the hedges are intentional. Cattle and machinery enter
    # fields through the driest parts of their margins.
    centre = s.origin + STEP * np.stack((i, j), 1)
    which = np.repeat(np.arange(len(i)), rng.integers(1, 4, len(i)))
    p = centre[which] + rng.uniform(-2.15, 2.15, (len(which), 2))
    wet = moisture[which]
    # No new tire contacts on the road, in the ruts or at existing objects.
    road = cKDTree(s.mark[:, [0, 2]])
    near, ix = road.query(p)
    keep = near > np.maximum(26., s.mark[ix, 5]+18.)
    clear = np.ones((H, W), bool)
    for k in ('trees', 'shrubs', 'rocks'):
        pts = original[k]['p']
        x = np.rint((pts[:, 0]-s.origin[0])/STEP).astype(int).clip(0, W-1)
        z = np.rint((pts[:, 2]-s.origin[1])/STEP).astype(int).clip(0, H-1)
        clear[z,x] = False
    clear = ndi.minimum_filter(clear, 3)
    keep &= clear[j[which],i[which]]
    # Exclude the footprint of every oriented obstacle conservatively.
    for box in s.boxes:
        x,z = (box[[0,2]]-s.origin)/STEP
        extent = (np.hypot(box[3], box[5])+5.)/STEP
        clear[max(0,int(z-extent)):max(0,int(z+extent)+1),
              max(0,int(x-extent)):max(0,int(x+extent)+1)] = False
    keep &= clear[j[which],i[which]]
    p, wet = p[keep], wet[keep]
    # Thin close pairs in a fixed order, without changing old plants.
    pairs = cKDTree(p).query_pairs(1.25, output_type='ndarray')
    use = np.ones(len(p), bool)
    use[pairs[:,1]] = False
    p, wet = p[use], wet[use]
    q = np.rint((p-s.origin)/STEP).astype(int)
    h = terrain(s,p)
    n = len(p)
    names = {item['name']:i for i,item in enumerate(s.meta('plants')['models'])}
    lush = ['lucida1','lucida2','burch1','burch2','lucida1','heath1']
    dry = ['broom1','broom2','heath1','heath2','lucida2','burch2']
    pick = rng.integers(0, len(dry), n)
    kind = np.where(wet>rng.uniform(.14,.83,n), np.array([names[a] for a in lush])[pick],
                    np.array([names[a] for a in dry])[pick]).astype('<u4')
    scale = (.56+.5*wet+rng.uniform(0.,.58,n))
    size = np.rint((scale-.3)*(255./1.7)).astype('<u4')
    out = np.zeros(n, PLANT)
    out['p'] = np.column_stack([p[:,0],h-.085,p[:,1]])
    out['w'] = kind | (rng.integers(0,256,n,dtype='u4')<<6) | (size<<14) | (rng.integers(0,1024,n,dtype='u4')<<22)
    # Jittering along the natural border can cross a cultivated parcel.
    # Check both the final raster and the analytical centre lookup used
    # by frame.wgsl. A sapling may overhang a strip but cannot root in it.
    actual = out['p'][:,[0,2]].astype(float)
    _,_,ci,cj,width,offset = strips(*actual.T)
    cu = (ci+.5)*width-offset
    cv = (cj+.5)*STRIP
    centre = np.stack([cu*COS-cv*SIN,cu*SIN+cv*COS],axis=1)
    cx,cz = np.floor((centre-s.origin)/STEP).astype(int).T
    mask = s.view('maps',s.meta('maps')['give']['data'],'u1').reshape(H,W,4)
    keep = ((cx>=0)&(cx<W)&(cz>=0)&(cz<H)&(mask[q[:,1],q[:,0],2]==0))
    keep &= (mask[cz.clip(0,H-1),cx.clip(0,W-1),2]&15)==0
    out,actual,q,scale,kind = out[keep],actual[keep],q[keep],scale[keep],kind[keep]
    n = len(out)
    gap = out['p'][:,1]-terrain(s,actual)
    models = s.meta('plants')['models']
    radius = np.array([model['radius']*model['scale'] for model in models])[kind]
    quantized = .3+1.7*((out['w']>>14)&255)/255.
    distances, posts = road.query(actual,k=8)
    clearance = (distances-s.mark[posts,5]).min(axis=1)-radius*quantized
    assert clearance.min()>8 and np.unique(actual,axis=0).shape[0]==n
    print('After crop clearance:',n,'distinct, species',len(np.unique(kind)),
          'min road clearance including crown sphere',round(clearance.min(),3),'m',flush=True)
    assert n and gap.max() < -.04 and size.max() < 255
    print('New shrubs',n,'max foot vs ground',round(gap.max(),4),'min road centre',
          round(road.query(actual)[0].min(),2),'m, shrubs over Levantska valley',
          np.count_nonzero((actual[:,0]>8450)&(actual[:,0]<9980)&(actual[:,1]<-6600)),flush=True)
    mask = np.zeros((H,W),np.float32)
    np.add.at(mask,(q[:,1],q[:,0]),scale*.59)
    return out, np.clip(ndi.gaussian_filter(mask,.65)*1.65,0,1)


def pasture(s, original, rng):
    meta = s.meta('maps')
    a = s.view('maps',meta['give']['data'],'u1').reshape(H,W,4)
    drive = s.view('maps',meta['drive']['data'],'u1').reshape(H,W,4)
    crops = (a[...,2]>0)&(a[...,2]<7)
    # Preserve clearance at settlements, protected areas and water.
    occupied = (a[...,2]>=7)|(a[...,0]>4)|(a[...,1]>2)|(drive[...,1]>0)
    ground = np.empty((H,W),'f4')
    for z in range(0,H,32):
        lo, gain = s.bounds[z//32].repeat(32,axis=0).T
        ground[z:z+32] = s.hm[z*2:z*2+64:2,::2]*gain+lo
    # Support from nearby farmland, with a gradual decline in uncultivated
    # uplands. Estimate basin moisture from the valley floor, not screen size.
    extent = ndi.maximum_filter(crops, size=9)[::4,::4]
    distance = ndi.distance_transform_edt(~extent)*16.
    reach = ndi.zoom(smooth(550.,55.,distance).astype('f4'),4,order=1)
    h = ndi.gaussian_filter(ground,2.)
    slope = np.hypot(*np.gradient(h,STEP))
    valley = ndi.zoom(ndi.gaussian_filter(h[::4,::4],5.),4,order=1)-h
    openness = smooth(.14,.032,slope)*smooth(980.,710.,h)*smooth(13.,46.,h)
    openness *= smooth(.48,.045,a[...,3].astype('f4')/255.)*reach
    openness[ndi.maximum_filter(occupied,7)|crops] = 0.
    openness[:4] = 0.
    openness[-4:] = 0.
    openness[:,:4] = openness[:,-4:] = 0.
    j,i = np.nonzero(openness>.01)
    print('Potential grassland',round(len(i)*STEP**2/1e6,2),'km2',flush=True)
    x,z = i*STEP+s.origin[0], j*STEP+s.origin[1]
    def band(metres):
        shape = np.ceil(np.array([H,W])*STEP/metres).astype(int)+3
        image = rng.standard_normal(shape).astype('f4')
        return ndi.map_coordinates(image,[j*STEP/metres+1,i*STEP/metres+1],order=3)
    wet = smooth(-1.4,1.6, .72*valley[j,i] + .83*band(168) + .28*band(62))
    # Local direction of elongated holdings varies gently across the floor.
    # Slightly staggered seeds soften the right angles of the main survey.
    u = x*.84 + z*.54 + 23*band(325) + 2.1*band(80)
    v = z*.84 - x*.54 + 18*band(290) + 1.3*band(60)
    u,v = u/123.,v/58.
    points = np.indices((246,510)).reshape(2,-1).T-[123,255]
    points = points+rng.uniform(-.39,.39,points.shape)
    d, ids = cKDTree(points).query(np.column_stack((u,v)),k=2)
    # True perpendicular distance to each bisector, in metres.
    dp = (points[ids[:,0]]-points[ids[:,1]])/[123.,58.]
    edge = .5*(d[:,1]**2-d[:,0]**2)/np.maximum(.0001,np.linalg.norm(dp,axis=1))
    stock = rng.random(len(points))[ids[:,0]]
    # A cut of hay or regrowth, with drier stubble on raised ground.
    moisture = np.clip(.42*wet+.53*stock+.05*band(46),0,1)
    boundary = ndi.maximum_filter(crops,5)[j,i]
    fringe = np.minimum(edge,np.where(boundary,1.,125.))
    strip = smooth(6.,1.,fringe)
    growth = .24+.63*moisture+.11*strip
    richness = np.zeros((H,W),'f4')
    richness[j,i] = openness[j,i]*growth
    hedge = (fringe<2.65)&(openness[j,i]>.49)&(band(48)+.44*band(19)+wet*1.1>.84)
    # Take consecutive runs of candidates, so there are gaps and clumps,
    # not an evenly-spaced dotted outline of every holding.
    seedlings, canopy = undergrowth(s,original,rng,j[hedge],i[hedge],wet[hedge])
    assert not richness[crops|occupied].any() and np.isfinite(richness).all()
    print('Grassland effective area',round(openness.sum()*16/1e6,2),'km2',flush=True)
    from polje_cover import bake_valleys
    grass = np.stack([richness,canopy],axis=2)
    trees,hydro,canopies = bake_valleys(s,original,seedlings,grass,a,drive,ground,slope)
    return seedlings,trees,[grass,hydro,canopies]


def bake(src,dst):
    s = Survey(src)
    woods = s.meta('woods')
    original = {k:s.view('woods',woods[k]['data'],PLANT) for k in ('trees','shrubs','rocks')}
    shrubs,trees,layers = pasture(s,original,np.random.default_rng(616028))
    packed = Pack(dst,'pastures')
    packed.texture('pastures','bc5-rg-unorm',W,H,
                   [normal_chain(mask*2.-1.) for mask in layers],dim='2d-array')
    # The game appends these to its existing stand before building the
    # cell index. This preserves every existing contact and save ID.
    packed.db['shrubs'] = packed.put(shrubs)
    packed.db['trees'] = packed.put(trees)
    packed.close()


if __name__=='__main__':
    bake(Path(sys.argv[1]),Path(sys.argv[2]))
