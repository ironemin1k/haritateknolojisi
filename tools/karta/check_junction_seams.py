"""Verify a finished prior pack against a graded pack; no unpacked workspace required."""
from pathlib import Path
import sys
import numpy as np
from survey_detail import Survey,terrain
from paved_crossings import strip,ground_stations
from check_decks import inspect
from check_shelves import height,shelves

def supporting_slabs(s):
    # The road survey excludes the nominal span. The rendered bridge starts
    # one row earlier. Use a separate vertical ray test against actual packed
    # triangles, never a wider exclusion band in the world scan.
    dtype=np.dtype([('p','<i2',3),('uv','<i2',2),('n','i1',2),('c','u1',4)])
    mesh=s.sites
    v=s.view('sites',mesh['vertices'],dtype)
    f=s.view('sites',mesh['frames'],'<f4').reshape(-1,8)
    indices=s.view('sites',mesh['indices'],'<u2')
    by_road={}
    for j,c in enumerate(mesh['chunks']):
        first=c['base']
        if c['reach'] not in (5200.,9000.) or v[first]['c'][3]!=11:continue
        ix=indices[c['first']:c['first']+c['count']].astype(int).reshape(-1,3)+first
        ix=ix[np.all(v[ix]['c'][:,:,3]==11,axis=1)]
        t=f[j,:3]+v[ix]['p'].astype(float)*(f[j,3]/32767.)
        road=list(s.ways)[int(v[first]['c'][2])-128]
        by_road.setdefault(road,[]).append(t)
    return {k:np.concatenate(v) for k,v in by_road.items()}

def floor_at(triangles,p):
    xy=triangles[:,:,[0,2]]
    # Solve the three barycentric coefficients by a 3x3 linear system.
    m=np.concatenate([xy,np.ones((*xy.shape[:2],1))],axis=2).transpose(0,2,1)
    v=np.linalg.solve(m,np.broadcast_to(np.r_[p,1.][None,:,None],(len(m),3,1)))[:,:,0]
    mask=np.all(v>=-1.e-6,axis=1)
    return np.sum(triangles[mask,:,1]*v[mask],axis=1)

def audit(old,new):
    assert old.net==new.net
    assert not old.sites.get('gradedJunctions') and new.sites['gradedJunctions']==1
    assert np.array_equal(old.mark[:,[0,2,3,4,5,6]],new.mark[:,[0,2,3,4,5,6]])
    assert np.isfinite(new.mark).all()
    print('Survey plan, width, headings, curvature unchanged',len(new.mark))
    profiles=shelves(new)
    high=np.zeros(2,int);low=high.copy()
    slabs=supporting_slabs(new)
    changes=[];stations=0;old_error=0.
    for name,w in new.ways.items():
        a,b=old.lines[name],new.lines[name]
        assert (a[[0,-1]]==b[[0,-1]])[:,1].all()
        if w['old']:
            assert np.array_equal(a,b)
            stations+=len(a)
            xz=a[:,[0,2]]
            old_error=max(old_error,float(abs(terrain(old,xz)-terrain(new,xz)).max()))
        if not np.array_equal(a[:,1],b[:,1]):
            assert name in ('polje_k','l_alba_b','l_corno_a','l_sella2_a'), name
        if not np.array_equal(a[:,7],b[:,7]):
            assert name in ('polje_k','l_alba_b','l_corno_a','l_sella2_a','klis','milna','brac','d8d'),name
        at=np.arange(.5,w['count']-1.5)
        for _,start,end in w['spans']:at=at[(at<start)|(at>end)]
        tracks=np.linspace(-.90,.90,5)
        _,ya=strip(old,name,at,tracks)
        xz,yb=strip(new,name,at,tracks)
        diff=np.stack((height(old,xz,profiles)-ya,height(new,xz,profiles)-yb))
        above=diff>.22;below=diff<-.35
        if w['kind']!=5:
            high+=above.sum(axis=(1,2));low+=below.sum(axis=(1,2))
        assert not np.any(above[1]&~above[0]),name
        # Every low asphalt sample, including any crossing the threshold
        # this time, must have a real supporting face near its design grade.
        if w['kind']==5:
            assert not np.any(below[1]&~below[0]),name
        else:
            for i,j in zip(*np.where(below[1])):
                hit=floor_at(slabs[name],xz[i,j])
                assert len(hit) and np.min(abs(hit-yb[i,j]))<.20,(name,at[i]*2,j,hit)
                print('Slab',name,at[i]*2,'track',j,'old/new ground delta',np.round(diff[:,i,j],3),
                      'slab vs grade',np.round(hit-yb[i,j],3))
        # Half-metre steps away from both the optimisation samples and
        # the engine's two-metre scan. Measure change in grade over 1 m.
        pos=ground_stations(w,np.arange(.125,w['count']-1,.25))
        at=np.arange(.125,w['count']-1,.25)[pos]
        xz,_=strip(new,name,at,np.linspace(-.89,.89,11))
        keep=abs(np.diff(at))<.251
        ground=np.stack([terrain(t,xz) for t in (old,new)])
        grade=np.diff(ground,axis=1)*200.
        change=abs(np.diff(grade,axis=1))
        changed=(abs(change[1]-change[0])>.0005)&(keep[:-1]&keep[1:])[:,None]
        if changed.any():
            values=change[:,changed]
            changes.append(values)
            print('Changed',name,values.shape[1],'p95',np.round(np.percentile(values,95,axis=1),3))
    all_=np.concatenate(changes,axis=1)
    print('Original race stations',stations,'max terrain difference at original stations mm',round(old_error*1000,4))
    print('Asphalt high',high,'low',low)
    print('Grade change percentage points on',all_.shape[1],'affected strips p95',np.round(np.percentile(all_,95,axis=1),3),
          'rms',np.round(np.mean(all_**2,axis=1)**.5,3),'max',np.round(all_.max(axis=1),3))
    assert old_error<.0005 and high[1]==0 and low[1]<=low[0]
    assert np.percentile(all_[1],95)<np.percentile(all_[0],95)
    assert new.boxes.shape==old.boxes.shape
    moved=np.flatnonzero(np.any(new.boxes!=old.boxes,axis=1))
    assert len(moved)==6 and np.allclose(old.boxes[moved,3:6],[3.1,.55,.16],atol=.001)
    print('Modified rail boxes',moved)
    at=np.arange(1011,1029,.025)
    points,_=strip(new,'obala',at,np.linspace(-1,1,61))
    for db in (old,new):
        distances=[]
        for x,y,z,a,h,b,t in db.boxes[moved]:
            dx,dz=points[...,0]-x,points[...,1]-z
            distances.append(np.hypot(np.maximum(0,abs(dx*np.cos(t)-dz*np.sin(t))-a),
                                      np.maximum(0,abs(dx*np.sin(t)+dz*np.cos(t))-b)))
        gap=np.min(distances,axis=0)
        print('Obala carriageway distance to guard boxes m',round(float(gap.min()),4),'interior samples',np.sum(gap==0))
        if db is new:assert gap.min()>.04
    for k in ('spots','streams','fallVertices','fallIndices','mist','weak','frames','indices'):
        assert np.array_equal(old.view('sites',old.sites[k],'u1'),new.view('sites',new.sites[k],'u1'))
    a,b=inspect(old),inspect(new)
    assert len(a)==len(b) and b.max()<=a.max()+.0001 and np.count_nonzero(abs(a-b)>1.e-6)<=1
    print('Junction and bridge checks passed')

if __name__=='__main__':audit(*map(Survey,sys.argv[1:3]))

