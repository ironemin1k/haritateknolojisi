"""Ease isolated bulges at grade-level crossings in the *packed* terrain.
Only the individual ground vertices are moved. Never change a road station,
the protected footprint of an original stage, or a neighbouring bridge bed.
"""
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from survey_detail import smooth,side,unit
from abutments import store,current,grid,ends
from survey_detail import terrain

def grade(s,blocks,tree,rows,approaches):
    centre=cKDTree(np.concatenate(approaches)) if approaches else None
    barriers=cKDTree([s.lines[n][i,[0,2]] for n,i,d in ends(s)])
    keys=list(s.ways)
    protected=np.array([w['old'] for w in s.ways.values()])
    dirt=np.array([w['kind']==5 for w in s.ways.values()])
    sites=[]
    for name,w in s.ways.items():
        if w['old']:continue
        path=s.lines[name]
        line=.5*(path[1:]+path[:-1])
        u=line[:,5:6]*np.linspace(-.92,.92,9)
        p=line[:,None,[0,2]]+u[...,None]*side(unit(line[:,3:5]))[:,None,:]
        err=terrain(s,p)-line[:,1:2]+u*line[:,7:8]
        take=(np.max(err,axis=1)>.184)|(np.min(err,axis=1)<-.265)
        for _,a,b in w['spans']:take[max(0,a-3):b+3]=False
        for x,_,z,*rest in line[take]:
            if not any(np.hypot(px-x,pz-z)<9. for px,pz in sites):sites.append((x,z))
    adjusted=0
    for o in sites:
        i,j,p=grid(s,np.array(o),8)
        base=current(s,i,j)
        delta=np.zeros_like(base);mass=np.zeros_like(base)
        free=smooth(3.8,7.2,barriers.query(p)[0])
        # Keep every triangle that carries a smoothed approach intact.
        # The longest edge of a 2m terrain triangle is sqrt(8) metres.
        if centre is not None:free*=smooth(2.84,4.3,centre.query(p)[0])
        close=rows[tree.query_ball_point(o,24)]
        # Each arm contributes one local plane, weighted by distance to the edge.
        for number in np.unique(close[:,8].astype(int)):
            line=close[close[:,8]==number]
            distance,near=cKDTree(line[:,[0,2]]).query(p)
            q=line[near]
            along=np.sum((p-q[:,:,[0,2]])*q[:,:,3:5],axis=-1)
            n=keys[number]
            run=s.lines[n]
            # The survey rows are contiguous along a road except at structures.
            ids=cKDTree(run[:,[0,2]]).query(line[:,[0,2]])[1]
            pos=np.clip(ids[near]+along*.5,0,len(run)-1)
            ix=np.minimum(pos.astype(int),len(run)-2)
            points=run[ix]+(run[ix+1]-run[ix])*(pos-ix)[...,None]
            shift=p-points[:,:,[0,2]]
            off=np.sum(shift*side(unit(points[:,:,3:5])),axis=-1)
            margin=np.linalg.norm(shift,axis=-1)-points[:,:,5]
            gap=points[:,:,1]-off*points[:,:,7]-base
            if protected[number]:
                free*=smooth(1.7,3.7,distance-q[:,:,5])
                continue
            wt=smooth(2.65,-.25,margin)*smooth(1.35,.64,abs(gap))
            wt*=smooth(3.6,.1,distance-q[:,:,5])
            wt*=.48 if dirt[number] else 1.
            delta+=wt*gap
            mass+=wt
        move=gaussian_filter(delta,.67)/np.maximum(.65,gaussian_filter(mass,.67))
        move*=smooth(13.,6.,np.linalg.norm(p-o,axis=-1))*free
        move=np.clip(move,-.33,.33)
        adjusted+=store(s,i,j,base+move,blocks)
    print('Crossfall corrections',len(sites),'adjusted samples',adjusted)
