"""Match the crown and crossfall at short paved/gravel approaches.
Run once on a finished world, never on the live survey. Units are metres.
"""
from pathlib import Path
import sys, shutil, json
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey,terrain,unit,side,smooth
from paved_crossings import strip,ground_stations
from abutments import grid,current,store
from gravel_crossings import rows

# Main road, station near the merge, connecting roads. Never include a
# separate grade of a multi-level interchange in the same least squares fit.
sites=[
    ('a1a',690,('l_alba_b','plitvice')),
    ('a1b',2714,('polje_k',)),
    ('a1b',2722,('l_sella2_a','polje_k')),
    ('zavizan',2048,('l_corno_a',)),
    ('hvar',10188,('brac',)),
    ('brac',10074,('milna',)),
    ('polje',3668,('klis',)),
    ('obala',2040,('d8d',))
]

def transitions(s):
    # A curve's own superelevation is wrong while it still occupies the
    # other road. Project the through slope onto the approach normal, then
    # progressively restore banking after the turn. No centreline is moved.
    for key,end,main,k,r,q in s.joins():
        if (key,main) not in {('d8d','obala'),('brac','hvar'),('klis','polje'),('milna','brac'),('polje_k','a1b')}:
            continue
        if key=='milna' and not end:continue
        assert not s.ways[key]['old']
        path=s.lines[main]
        grade=(path[k+2,1]-path[k-2,1])/8.
        plane=q[3:5]*grade-side(q[3:5])*q[7]
        length=20. if key=='d8d' else 17.
        if key=='polje_k':
            # Here the branch dips into the shoulder 16 m before it reaches
            # the centre of the dual carriageway. Meet its grade at the edge.
            length=24.
            approach=r[:14]
            target_y=q[1]+(approach[:,[0,2]]-q[[0,2]])@plane
            target_y+=(q[1]-target_y[0])*smooth(10.,0.,2*np.arange(len(approach)))
            approach[:,1]+=(target_y-approach[:,1])*smooth(24.,10.,2*np.arange(len(approach)))
        target=np.clip(-plane@side(r[0,3:5]),-.082,.082)
        w=smooth(length,min(q[5]*.6,5.),np.arange(len(r))*2.)
        print('Crossfall',key,main,'at',2*k,'old/new',round(r[0,7],4),round(target,4))
        r[:,7]+=(target-r[:,7])*w
    # Gravel ramps must meet the outside lane before continuing to the
    # network node in the middle of the motorway. Project their last metres
    # onto the banked through road and ease the transition well uphill.
    for name,primary,station in [('l_alba_b','a1a',690),('l_sella2_a','a1b',2722),('l_corno_a','zavizan',2048)]:
        q=s.lines[name][-24:]
        assert not s.ways[name]['old']
        r=s.lines[primary]
        i=station//2
        tangent=r[i,3:5]
        grade=(r[i+1,1]-r[i-1,1])/4.
        plane=grade*tangent-side(tangent)*r[i,7]
        pos=q[:,[0,2]]-r[i,[0,2]]
        distance=np.arange(len(q)-1,-1,-1)*2.
        limit=15. if primary=='a1a' else 15.5 if primary=='a1b' else 4.
        w=smooth(limit+18.,limit-2.,distance)
        profile=r[i,1]+pos@plane
        if primary=='zavizan':
            profile=np.clip(profile,q[:,1]-.2,q[:,1]+.2)
        else:
            profile+=(q[-1,1]-profile[-1])*smooth(11.,0.,distance)
        q[:,1]+=(profile-q[:,1])*w
        if primary=='zavizan':q[-1,1]=r[i,1]
        q[:,7]+=(np.clip(-side(q[:,3:5])@plane,-.085,.085)-q[:,7])*w
        # Maintain a smooth difference of grade through the last crest.
        # Constrain the last station to the receiving node.
        from scipy.ndimage import gaussian_filter1d
        profile=gaussian_filter1d(q[:,1],1.55,mode='nearest')
        q[:,1]+=(profile-q[:,1])*smooth(39.,31.,distance)*smooth(0.,6.,distance)
    # The tight bend entering Milna is shared with the last part of the
    # connector. Bleed off its cant on the shared platform.
    path=s.lines['brac']
    path[:,7]*=1.-.87*smooth(15.,3.,abs(2*np.arange(len(path))-10074.))

def landing(s,blocks,main,station,others):
    q=s.lines[main][station//2]
    nrm=side(q[3:5])
    o=q[[0,2]]
    if main in ('a1a','a1b'):o=o-nrm*q[5]
    if main=='a1b' and station==2714:o=q[[0,2]]+nrm*q[5]
    if main=='polje':o=o-nrm*q[5]
    x,z,p=grid(s,o,12)
    n=len(x)
    base=current(s,x,z).astype(float)
    fade=smooth(21.,11.,np.linalg.norm(p-o,axis=-1))
    if main=='a1b':fade*=smooth(-1.,4.,(p-q[[0,2]])@nrm*(1. if station==2714 else -1.))
    mask=np.zeros_like(fade)
    arms=[]
    anchors=[]
    for name in (main,*others):
        w=s.ways[name]
        r=s.lines[name]
        i=np.linalg.norm(r[:,[0,2]]-o,axis=1).argmin()
        pos=np.arange(max(0,i-19),min(i+20,len(r)-1)+.01,.5)
        pos=pos[ground_stations(w,pos)]
        if not len(pos):continue
        points,y=strip(s,name,pos,np.linspace(-1.,1.,29 if w['kind']<=1 else 13))
        a=terrain(s,points)
        ok=np.max(abs(points-p[n//2,n//2]),axis=2)<23.99
        ok&=abs(a-y)<1.55
        if not ok.any():continue
        dist,idx=cKDTree(points[ok]).query(p)
        close=abs(base-y[ok][idx])<1.8
        mask=np.maximum(mask,smooth(4.5,.4,dist)*close)
        if w['old']:
            # Constrain ground height at every original race station.
            line,_=strip(s,name,np.arange(pos.min(),pos.max(),1.),np.zeros(1))
            c=line[:,0];c=c[np.max(abs(c-p[n//2,n//2]),axis=1)<23.99]
            anchors.append(rows(c,p[0,0],n))
        arms.append((name,points,y,a,ok))
    fade*=mask
    if main=='obala':
        # Keep the bridge soffit and the ravine clear behind the bearing.
        edge=s.lines['d8d'][1]
        fade*=smooth(2.95,.6,(p-edge[[0,2]])@edge[3:5])
    active=np.flatnonzero(fade.ravel()>.05)
    if len(active)<4:return
    E=np.eye(n*n)[:,active].reshape(n,n,-1)
    A=[];b=[]
    def add(mat,goal,weight):
        weight=np.broadcast_to(weight,mat.shape[:-1])
        use=weight>0.
        A.append(mat[use]*weight[use,None])
        b.append((np.broadcast_to(goal,use.shape)*weight)[use])
    add(E,0.,.52+1.9*(1.-fade))
    for axis in range(2):
        val=fade[1:-1] if axis==0 else fade[:,1:-1]
        add(np.diff(E,2,axis=axis),-np.diff(base,2,axis=axis),val*1.35)
    add(np.diff(np.diff(E,axis=0),axis=1),-np.diff(np.diff(base,axis=0),axis=1),fade[1:,1:]*1.55)
    for name,points,y,a,ok in arms:
        w=s.ways[name]
        B=np.zeros((*a.shape,len(active)))
        B[ok]=rows(points[ok],p[0,0],n)[:,active]
        distance=np.linalg.norm(points-o,axis=2)
        weight=smooth(21.,13.,distance)*ok
        t=1. if name==main else .68
        if w['kind']==5:t=.90
        if w['kind']<=1:t=3.3
        if main=='obala':t=2. if name==main else 1.5
        add(B,y-a,t*weight)
        # Working in world height rather than centreline error suppresses
        # creases even where the two surveys have opposite crossfalls.
        for axis in [0,1]:
            strength=6. if axis==0 else 3.
            if w['kind']==5:strength*=.7
            c=np.moveaxis(weight,axis,0)
            valid=np.moveaxis(np.minimum(np.minimum(c[:-2],c[1:-1]),c[2:]),0,axis)
            add(np.diff(B,2,axis=axis),-np.diff(a,2,axis=axis),valid*strength)
    for constraint in anchors:
        add(constraint[:,active],0.,2000.)
    M=np.concatenate(A); g=np.concatenate(b)
    step=np.linalg.solve(M.T@M,M.T@g)
    new=base.copy()
    bound=fade.ravel()[active]*(1.55 if main in ("a1a","a1b") else .8)
    new.ravel()[active]+=np.clip(step,-bound,bound)
    count=store(s,x,z,new,blocks)
    print('Landing',main,station,'vertices',count,'peak',round(float(abs(new-base).max()),3))

def pack_lines(s):
    # Update both consumers of the survey. Surface flags, segment lengths,
    # cell lists, junction topology and x/z coordinates are left untouched.
    def array(name,n):
        start,size=s.net[name]
        return np.memmap(s.src/'roads.bin',dtype='<f4',mode='r+',offset=start,shape=(size//(n*4),n))
    marks=array('line',8)
    segs=array('segments',12)
    ways=(segs[:,9].astype(int)>>6)&127
    for number,(key,w) in enumerate(s.ways.items()):
        r=s.lines[key].astype('<f4')
        orig=marks[w['first']:w['first']+len(r)]
        if np.array_equal(orig,r):continue
        assert not w['old'] and np.array_equal(orig[:,[0,2,3,4,5,6]],r[:,[0,2,3,4,5,6]])
        assert np.array_equal(orig[[0,-1],1],r[[0,-1],1]),key
        ix=np.flatnonzero(ways==number)
        start=np.rint(segs[ix,8]*.5).astype(int)
        end=start+1
        end+=np.any(segs[ix,2:4]!=r[end][:,[0,2]],axis=1)
        assert np.array_equal(segs[ix,2:4],r[end][:,[0,2]])
        segs[ix,4]=r[start,1]
        segs[ix,5]=r[end,1]
        segs[ix,11]=r[start,7]
        print('Survey',key,'changed',np.any(orig!=r,axis=1).sum(),'of',len(r))
        orig[:]=r
    marks.flush();segs.flush()

def finish(folder):
    from approach_deck import abutment
    from junctions import update_normals
    s=Survey(folder)
    if not s.sites.get('shoreGuards') or s.sites.get('gradedJunctions'):
        raise ValueError('Run once on a finished survey with shore guards')
    s.hm=np.memmap(folder/'land.bin',mode='r+',dtype='<u2',offset=s.land['heights'][0],shape=s.hm.shape)
    changes=set()
    transitions(s)
    for args in sites:landing(s,changes,*args)
    s.hm.flush()
    print('Updated tiles',len(changes))
    update_normals(s,folder/'land.bin',changes)
    pack_lines(s)
    abutment(s)
    s.sites['gradedJunctions']=1
    (folder/'sites.json').write_text(json.dumps(s.sites),encoding='utf-8')

def incremental(src,dst):
    if src.resolve()==dst.resolve():raise ValueError('Use an independent staging directory')
    if (dst/'sites.json').exists():raise ValueError('Output folder already has survey data')
    dst.mkdir(parents=True,exist_ok=True)
    for kind in ('sites','roads','land'):
        for ext in ('bin','json'):
            name=kind+'.'+ext
            shutil.copyfile(src/name,dst/name)
    finish(dst)

if __name__=='__main__':incremental(*map(Path,sys.argv[1:3]))

