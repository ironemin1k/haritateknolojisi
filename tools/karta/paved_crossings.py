"""Smooth the shared surface of paved junctions without changing the road network.
The standalone pass accepts an already finished survey. It writes only land.bin.
"""
from pathlib import Path
import os, sys, shutil
import numpy as np
from scipy.spatial import cKDTree
from scipy.optimize import minimize
from survey_detail import Survey, terrain, side, unit, smooth
from abutments import ends, grid, current, store
from gravel_crossings import rows

def strip(s,name,station,lanes):
    r=s.lines[name]
    ix=np.minimum(station.astype(int),len(r)-2)
    q=r[ix]+(r[ix+1]-r[ix])*(station-ix)[:,None]
    u=q[:,5,None]*lanes
    p=q[:,None,[0,2]]+side(unit(q[:,3:5]))[:,None,:]*u[:,:,None]
    return p,q[:,1,None]-q[:,7,None]*u

def ground_stations(w,at):
    keep=np.ones(len(at),bool)
    for tube,a,b in w['spans']:
        # Include the actual approach only. A deck starts one station
        # before the span and extends one station beyond the other end.
        extra=0 if tube else 1
        keep&=(at<a-extra)|(at>b+extra)
    return keep

def areas(s):
    # Find local departures from the intended crossfall, not named coordinates.
    centers=[]
    for name,w in s.ways.items():
        if w['old'] or w['kind']==5:continue
        pos=np.arange(0.,w['count']-1,.5)
        pos=pos[ground_stations(w,pos)]
        p,y=strip(s,name,pos,np.linspace(-.94,.94,13))
        gap=terrain(s,p)-y
        risk=np.max(np.maximum(gap,-gap*.74),axis=1)
        hot=np.flatnonzero(risk>.207)
        for group in np.split(hot,np.where(np.diff(pos[hot])>7)[0]+1):
            if not len(group):continue
            ids=group[risk[group].argmax()]
            i=abs(gap[ids]).argmax()
            centers.append((float(risk[ids]),p[ids,i],name,int(pos[ids]*2)))
    used=[]
    for strength,o,name,at in sorted(centers,key=lambda c:-c[0]):
        if any(np.linalg.norm(o-x)<20 for x in used):continue
        used.append(o)
        yield o,name,at

def fit(s,blocks,o,segments,bridges):
    # A two metre height grid with the same diagonal as WildGround::height.
    ix,iz,p=grid(s,o,11)
    n=len(p)
    base=current(s,ix,iz).astype(float)
    distance=np.linalg.norm(p-o,axis=2)
    radius=smooth(15.,8.,distance)
    clearance=np.full((n,n),1e3)
    # Preserve the full support of the terrain triangles along each old
    # stage, including the outer edge, and both sides of every deck seam.
    for q in bridges:
        v=p-q[[0,2]]
        along=abs(v@q[3:5])
        outside=abs(v@side(q[3:5]))-q[5]
        radius*=smooth(3.1,6.,np.maximum(along,outside))
    # Skip stacked roads and switchbacks. The material between them is a
    # retaining bank, not a common plane to be graded.
    approaches=0
    levels=[]
    for key,indices in segments.items():
        r=s.lines[key][indices]
        if s.ways[key]['kind']!=5:
            d=np.linalg.norm(r[:,[0,2]]-o,axis=1)-r[:,5]
            if d.min()<11.:
                k=d.argmin()
                levels.append(r[k,1]-((o-r[k,[0,2]])@side(r[k,3:5]))*r[k,7])
                approaches+=1
        if s.ways[key]['old']:
            t=cKDTree(r[:,[0,2]])
            d,j=t.query(p)
            radius*=smooth(3.2,5.7,d-r[j,5])
        if s.ways[key]['kind']==5:continue
        valid=ground_stations(s.ways[key],indices)
        for q in r[valid]:
            dx=p-q[[0,2]]
            offset=dx@side(q[3:5])
            gap=base-q[1]+q[7]*offset
            clearance=np.minimum(clearance,np.where(abs(gap)<.87,np.linalg.norm(dx,axis=2)-q[5],1e3))
    if approaches<2 or np.ptp(levels)>1.6:return 0,0.
    radius*=smooth(3.,.1,clearance)
    active=(radius>.045).ravel()
    if active.sum()<6:return 0,0.
    # Local least squares. Penalize vertical curvature and twist across
    # both wheel tracks. Protect the existing cut outside the carriageway.
    index=np.flatnonzero(active)
    ident=np.eye(n*n)[:,index].reshape(n,n,-1)
    mats=[];rhs=[]
    def add(a,b,w):
        mats.append(a.reshape(-1,len(index))*np.broadcast_to(w,a.shape[:-1]).reshape(-1,1))
        rhs.append((np.broadcast_to(b,a.shape[:-1])*w).ravel())
    add(ident,0.,.55+2.8*(1.-radius))
    for axis in [0,1]:
        add(np.diff(ident,2,axis=axis),-np.diff(base,2,axis=axis),.83*radius[1:-1] if not axis else .83*radius[:,1:-1])
    add(np.diff(np.diff(ident,axis=0),axis=1),-np.diff(np.diff(base,axis=0),axis=1),.75*radius[1:,1:])
    heights=[]; errors=[]; guards=[]; previous=[]; rates=[]
    for key,indices in segments.items():
        w=s.ways[key]
        if w['old']:continue
        pos=np.arange(indices.min(),indices.max()+.1,.5)
        pos=pos[ground_stations(w,pos)]
        if not len(pos):continue
        lanes=np.linspace(-.90,.90,21 if w['kind']<=1 else 13)
        xy,y=strip(s,key,pos,lanes)
        local=np.max(abs(xy-p[n//2,n//2]),axis=2)<21.95
        delta=terrain(s,xy)-y
        valid=local&(abs(delta)<.69)
        if not valid.any():continue
        a=np.zeros((*y.shape,len(index)))
        a[valid]=rows(xy[valid],p[0,0],n)[:,index]
        used=np.any(a>0,axis=2)
        # Keep the dirt track continuous even where its nominal grade
        # differs from the motorway it joins. Asphalt carries the crossing.
        guards.append(a[used])
        previous.append(delta[used])
        rates.append(np.full(int(used.sum()),35. if w['kind']==5 else 650.))
        if w['kind']==5:
            add(a,-delta,.17)
            continue
        add(a,-delta,1.-.18*abs(lanes))
        heights.append(a[used])
        errors.append(delta[used])
        for axis in (0,1):
            ok=valid.copy()
            if not axis:ok[1:][np.diff(pos)>.51]=False
            leads=np.moveaxis(ok,axis,0)
            triplet=np.moveaxis(leads[:-2]&leads[1:-1]&leads[2:],0,axis)
            if triplet.any():
                add(np.diff(a,2,axis=axis),-np.diff(terrain(s,xy),2,axis=axis),triplet*(6.0 if not axis else 3.))
    if not heights:return 0,0.
    M=np.vstack(mats)
    target=np.concatenate(rhs)
    A=np.vstack(heights)
    e=np.concatenate(errors)
    # Resolve competing crossfalls together rather than letting whichever
    # road was processed last cut a trough through the other one.
    H=M.T@M
    b=M.T@target
    G=np.vstack(guards)
    prior=np.concatenate(previous)
    hi=np.maximum(.185,prior)
    lo=np.minimum(-.28,prior)
    weight=np.concatenate(rates)
    # Existing depressions within tolerance may not be deepened to offset
    # a high shoulder on the crossing road.
    weight[(weight<100)&(prior<-.16)&(prior>-.35)]=1900.
    weight[(weight==650.)&(prior<-.23)&(prior>-.35)]=14000.
    def objective(d):
        h=H@d
        v=A@d+e
        exceed=v-np.clip(v,-.277,.134)
        y=G@d+prior
        excess=y-np.clip(y,lo,hi)
        return (.5*d@h-d@b+77.*(exceed@exceed)+.5*(weight*excess)@excess,
                h-b+154.*(A.T@exceed)+G.T@(weight*excess))
    bound=radius.ravel()[active]*.37
    sol=minimize(objective,np.zeros(len(index)),jac=True,method='L-BFGS-B',
                 bounds=list(zip(-bound,bound)),options={'maxiter':900,'ftol':1.e-10})
    if not sol.success:raise ValueError(sol.message)
    result=base.copy()
    result.ravel()[active]+=sol.x
    count=store(s,ix,iz,result,blocks)
    return count,float(np.max(abs(sol.x)))

def blend(s,blocks):
    tags=list(s.ways)
    rows_=np.concatenate([np.column_stack([q[:,[0,2]],np.full(len(q),i),np.arange(len(q))]) for i,q in enumerate(s.lines.values())])
    tree=cKDTree(rows_[:,:2])
    seams=np.array([s.lines[k][i] for k,i,d in ends(s)])
    count=0
    for o,name,at in areas(s):
        near=rows_[tree.query_ball_point(o,38)]
        segments={tags[t]:near[near[:,2]==t,3].astype(int) for t in np.unique(near[:,2]).astype(int)}
        if sum(s.ways[k]['kind']<5 for k in segments)<2:continue
        seams_here=seams[np.linalg.norm(seams[:,[0,2]]-o,axis=1)<34]
        changes,peak=fit(s,blocks,o,segments,seams_here)
        if changes:
            print('Junction',name,at,changes,'samples, peak m',round(peak,4))
            count+=changes
    print('Paved junctions adjusted vertices',count,'tiles',len(blocks))

def refine(src,dst):
    from junctions import update_normals
    s=Survey(src)
    if not s.sites.get('streetDetail'):raise ValueError('Use finish_world.py on raw surveys')
    if s.sites.get('shoreGuards'):raise ValueError('Use the original pre-guard survey for a single incremental pass')
    dst.mkdir(parents=True,exist_ok=True)
    path=dst/'land.bin'
    if path.resolve()==(src/'land.bin').resolve():raise ValueError('Use a separate staging directory')
    shutil.copyfile(src/'land.bin',path)
    s.hm=np.memmap(path,dtype='<u2',mode='r+',offset=s.land['heights'][0],shape=s.hm.shape)
    changed=set()
    blend(s,changed)
    s.hm.flush()
    update_normals(s,path,changed)

if __name__=='__main__':
    os.environ.setdefault('NUMBA_NUM_THREADS','1')
    refine(*map(Path,sys.argv[1:3]))
