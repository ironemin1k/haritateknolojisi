"""Audit final field positions, crown LOD envelopes and the texture chains.
Usage: py -3.12 tools/karta/check_pastures.py bin/data/wild
"""
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey, terrain
from pastures import PLANT, H, W, STEP
from polja import COS, SIN, STRIP, strips
from brnistra import VERTEX


def audit_trees(s,patch,models,mask):
    tex=patch['textures']['pastures']
    assert (tex['dim'],tex['layers'],tex['mips'])==('2d-array',3,13)
    trees=s.view('pastures',patch['trees'],PLANT)
    n=s.meta('woods')['trees']['count']
    assert len(trees)+n<8_000_000 and len(trees)>0
    p=trees['p'][:,[0,2]].astype(float)
    height=terrain(s,p)-trees['p'][:,1]
    assert .10<height.min() and height.max()<.12
    ids=trees['w']&63
    radius=np.array([m['scale']*m['radius'] for m in models])[ids]
    size=.3+((trees['w']>>14)&255)/150.
    assert np.all(radius>=3.2) and np.all(size<2.)
    x,z=np.rint((p-s.origin)/STEP).astype(int).T
    assert not mask[z,x,2].any() and mask[z,x,0].max()<12
    separation=cKDTree(p).query(p,k=2)[0][:,1].min()
    assert separation>5.14
    # Compare with all possible nearby road samples, even on tight bends.
    search=cKDTree(p)
    nearby=search.query(s.mark[:,[0,2]],k=1)[0]-s.mark[:,5]
    clearance=nearby.min()-(radius*size).max()
    assert clearance>10.
    # Compare to every oriented footprint, first using its enclosing circle.
    gap=search.query(s.boxes[:,[0,2]])[0]-np.hypot(s.boxes[:,3],s.boxes[:,5])
    assert gap.min()>5.
    print('Trees added',len(p),'species',len(np.unique(ids)),'total',n+len(p),
          'min separation',round(separation,3),'m, root burial range',np.round([height.min(),height.max()],4))
    print('Bounds: road to crown',round(clearance,3),'m, trunk to site',round(gap.min(),3),'m')


def audit(folder):
    s=Survey(folder)
    flora=s.meta('plants')
    patch=s.meta('pastures')
    models=flora['models']
    a=s.view('pastures',patch['shrubs'],PLANT)
    old=s.meta('woods')['shrubs']['count']
    assert old+len(a)<8_000_000 and patch['shrubs'][1]==len(a)*PLANT.itemsize
    p=a['p'][:,[0,2]].astype(float)
    kinds=a['w']&63
    scale=.3+1.7*((a['w']>>14)&255)/255.
    assert np.isfinite(p).all() and np.max(scale)<2.
    r=np.array([t['radius']*t['scale'] for t in models])[kinds]
    height=np.array([t['height']*t['scale'] for t in models])[kinds]
    assert np.max(r)<3.2 and (height*scale).max()<6.
    assert np.all(np.array([t['image'] for t in models])[kinds]>=0)
    print('Shrubs',len(a),'model variants',np.unique(kinds).size,
          'IDs',old,'to',old+len(a)-1,'peak height',round(max(height*scale),3))
    gap=terrain(s,p)-a['p'][:,1]
    assert gap.min()>.04 and gap.max()<.12
    print('Foot below local triangle range (m)',np.round([gap.min(),gap.max()],4))
    maps=s.meta('maps')
    mask=s.view('maps',maps['give']['data'],'u1').reshape(H,W,4)
    audit_trees(s,patch,models,mask)
    x,z=np.rint((p-s.origin)/STEP).astype(int).T
    _,_,i,j,span,off=strips(*p.T)
    u=(i+.5)*span-off
    v=(j+.5)*STRIP
    middle=np.stack([u*COS-v*SIN,u*SIN+v*COS],axis=1)
    cx,cz=np.floor((middle-s.origin)/STEP).astype(int).T
    assert np.all((cx>=0)&(cx<W)&(cz>=0)&(cz<H))
    assert not np.any(mask[z,x,2]) and not np.any(mask[cz,cx,2]&15)
    print('Crop samples at root and parcel centre: both clear')
    d,ids=cKDTree(s.mark[:,[0,2]]).query(p,k=8)
    clearance=(d-s.mark[ids,5]).min(axis=1)-r*scale
    separation=np.min(cKDTree(p).query(p,k=2)[0][:,1])
    assert clearance.min()>8. and separation>1.245
    print('Minimum sampled road edge clearance incl. crown (m)',round(clearance.min(),3),
          'minimum separation (m)',round(separation,4))
    for key,db in [('plants',flora),('pastures',patch)]:
        size=(folder/(key+'.bin')).stat().st_size
        for tex in db['textures'].values():
            assert len(tex['levels'])==tex['layers']
            for chain in tex['levels']:
                assert len(chain)==tex['mips']
                for lod,(start,length) in enumerate(chain):
                    cols=max(1,((tex['w']>>lod)+3)//4)
                    rows=max(1,((tex['h']>>lod)+3)//4)
                    assert length==cols*rows*16 and 0<=start<=size-length
    v=s.view('plants',flora['vertices'],VERTEX)
    tri=s.view('plants',flora['indices'],'<u4')
    assert flora['brnistra']<flora['textures']['leaf']['layers']<=64
    for model in models:
        for lod,(a,n,b) in enumerate(model['lods']):
            assert a+n<=len(tri) and n%3==0 and b+int(tri[a:a+n].max())<len(v)
            if model['name'] not in ('broom1','broom2'):continue
            verts=v[b+tri[a:a+n]]
            pos=verts['p']
            assert np.isfinite(pos).all() and np.isfinite(verts['t']).all()
            assert np.max(np.linalg.norm(pos-model['centre'],axis=1))<model['radius']+.001
            assert abs(pos[:,1].max()-model['height'])<.01
            p0,p1,p2=pos.reshape(-1,3,3).transpose(1,0,2)
            areas=np.linalg.norm(np.cross(p1-p0,p2-p0),axis=1)*.5
            assert areas.min()>1.e-8
            assert set(verts['d'][:,3])=={64,flora['brnistra']}
            print(model['name'],'LOD',lod,'triangles',n//3,'min area',round(areas.min(),8))
    print('Verified',len(models),'models and all vegetation texture chains')


if __name__=='__main__':
    audit(Path(sys.argv[1]))
