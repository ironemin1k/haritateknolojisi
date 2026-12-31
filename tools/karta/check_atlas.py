"""Regression checks on packed sites and road data. Run on the two packs
surrounding atlas_finish.py, e.g. check_atlas.py BEFORE bin/data/wild.
"""
from collections import Counter
import sys
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey, Masonry, side

def verify(orig, game):
    pre,post=Survey(orig),Survey(game)
    assert pre.net==post.net and pre.ways.keys()==post.ways.keys()
    assert np.array_equal(pre.mark[:,[0,2,3,4,5,6,7]],post.mark[:,[0,2,3,4,5,6,7]])
    edits=[name for name in pre.lines if not np.array_equal(pre.lines[name],post.lines[name])]
    assert edits==['pag'] and not post.ways['pag']['old']
    print('Roads',len(post.lines),'old',sum(bool(r['old']) for r in post.ways.values()),
          'plans unchanged, elevations changed only on',edits)
    q=pre.lines['pag']
    y=post.lines['pag'][:,1]
    lift=y-q[:,1]
    assert abs(lift.max()-29.5)<1e-4 and np.all(lift>=0)
    assert np.flatnonzero(lift)[[0,-1]].tolist()==[142,538]
    origin=q[340,[0,2]]
    f=q[340,3:5]
    u=(q[129:600][:,[0,2]]-origin)@f
    # Past the ramp the road bends, shortening its projection.
    assert np.all(np.diff(u)>0) and np.all(np.diff(u[abs(u)<397.])>1.95)
    grade=np.diff(y[129:600])/np.diff(u)
    curvature=np.diff(grade)/np.diff(u)[1:]
    print('Approach max grade %.4f%%, crest radius %.1f m'%(100*max(abs(grade)),-1/min(curvature)))
    assert max(abs(grade))<.14 and min(curvature)>-.0014
    # The renderer uses compressed vertices, while the wheels follow the
    # road samples. Check every strip independently of generator culling.
    a,b=Masonry(pre),Masonry(post)
    errors=[]
    for j,c in enumerate(a.chunks):
        if c['reach']!=9000:continue
        v,p=a.part(j)
        asphalt=v['c'][:,3]==11
        xz=p[:,[0,2]]-origin
        x=xz@f
        test=asphalt&(abs(xz@side(f))<5.)&(abs(x)<397.)
        if not test.any():continue
        i=np.flatnonzero(test)
        w,r=b.part(j)
        assert np.all(w['c'][i,3]==11)
        expected=np.interp(x[i],u,lift[129:600])
        error=np.abs(r[i,1]-p[i,1]-expected)
        assert error.max()<.013,(j,error.max())
        errors.append(error)
    assert len(errors)==9
    print('D106 strips',len(errors),'asphalt vertices',sum(map(len,errors)),
          'worst lift error %.3f mm'%(1000*max(map(max,errors))))
    garden=Counter(o[0] for o in post.sites['gardens'])
    assert garden['garden']==garden['pergola']>0 and garden['pot']>0
    print('Garden components',dict(garden))
    boxes=post.boxes[len(pre.boxes):]
    rocks=boxes[(boxes[:,3]<2.) & (boxes[:,5]<1.2) & (boxes[:,5]<.7*boxes[:,3])]
    d,k=cKDTree(post.mark[:,[0,2]]).query(rocks[:,[0,2]])
    gap=d-post.mark[k,5]-np.hypot(rocks[:,3],rocks[:,5])
    assert len(rocks)>1500 and gap.min()>1.
    print('Rock volumes',len(rocks),'nearest sampled road clearance %.2f m'%gap.min())
    print('Packed world checks passed')

if __name__=='__main__':verify(*sys.argv[1:3])
