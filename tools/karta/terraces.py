"""Lay out street cafés parallel to the wall, including the actual chair
meshes, table legs, umbrellas, and the matching simulation destinations."""
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import unit,terrain
from quays import faces,UP
from kit import PAINT,IRON,CLOTH

class PavedEdges:
    def __init__(self,s):
        seg=[]
        for name,w in s.ways.items():
            if w['kind']==5:continue
            r=s.lines[name]
            mask=np.ones(len(r)-1,bool)
            for tube,a,b in w['spans']:
                if tube:mask[a:b]=False
            seg.append(np.stack([r[:-1][mask],r[1:][mask]],1))
        r=np.concatenate(seg)
        self.a=r[:,0]
        self.b=r[:,1]-self.a
        self.tree=cKDTree((self.a+.5*self.b)[:,[0,2]])
    def margin(self,p):
        # Exact distance to the projected segment, including the road ends.
        _,k=self.tree.query(p[:,[0,2]],k=20)
        a,b=self.a[k],self.b[k]
        d=p[:,None,[0,2]]-a[:,:,[0,2]]
        axis=b[:,:,[0,2]]
        t=np.clip(np.sum(d*axis,2)/np.maximum(.0001,np.sum(axis**2,2)),0.,1.)
        gap=np.linalg.norm(d-t[:,:,None]*axis,axis=2)-a[:,:,5]-b[:,:,5]*t
        return np.min(np.where(abs(p[:,None,1]-a[:,:,1]-b[:,:,1]*t)<2.5,gap,100.),axis=1)

def place(m):
    s=m.s
    spots=s.view('sites',s.sites['spots'],'<f4').reshape(-1,5).copy()
    edges=PavedEdges(s)
    before=edges.margin(spots[:,1:4])
    seats=np.flatnonzero(spots[:,0]==2)
    a=spots[seats]
    centres=a[:,1:4]+.68*np.column_stack([np.cos(a[:,4]),np.zeros(len(a)),-np.sin(a[:,4])])
    tables=cKDTree(centres)
    count=0
    adjusted=[]
    for j,c in enumerate(m.chunks[:len(m.frames)]):
        if c['reach']!=340. or not c['count']:continue
        col,p,t=faces(m,j)
        tops=np.flatnonzero(np.all(col[:,0]==[153,150,140,PAINT],axis=1))
        if not len(tops):continue
        starts=tops[np.r_[True,np.diff(tops)!=1]]
        selected=set()
        def move(ids,q):
            p[ids]=q
            selected.update(np.arange(len(p))[ids].tolist())
        for k in starts:
            original=p[k:k+6].mean(axis=(0,1))-UP*.72
            who=seats[tables.query_ball_point(original,.034)]
            if len(who) not in (2,3) or min(before[who])>.66:continue
            # Local basis follows the actual furniture, even on a bend.
            z=unit(p[k,1]-p[k,0])
            x=unit(p[k+4,0]-p[k+4,1])
            assert abs(z@x)<.012 and abs(z[1])<.01
            leg=np.flatnonzero((col[:,0,3]==IRON)&(np.linalg.norm(p.mean(1)-original-UP*.35,axis=1)<.356))
            # Identify the .06 x .06 m pedestal by its four upright faces.
            leg=leg[(abs(p[leg,0,1]-original[1])<.01)&(abs(p[leg,2,1]-original[1]-.70)<.01)]
            assert len(leg)==4,(j,k,leg)
            # Put the two outer seats along the frontage, the third against
            # the wall. Leave clearance for the chair backs on the inside.
            rows=np.array([-.59*x,.59*x,-.53*z][:len(who)])
            trials=original-np.arange(.0,1.46,.025)[:,None]*z
            choices=trials[:,None,:]+rows[None,:,:]
            gaps=edges.margin(choices.reshape(-1,3)).reshape(len(trials),-1)
            space=edges.margin(trials)
            # The slab of shop glazing is recessed .22 m behind the wall.
            # Never move a seat past that wall even on a narrow street.
            safe=(gaps.min(1)>.66)&(space>.73)
            if safe.any():n=np.flatnonzero(safe)[0]
            else:n=np.argmax(np.minimum(space-.07,gaps.min(1)))
            center=trials[n]
            center[1]=terrain(s,center[None,[0,2]])[0]
            shift=center-original
            q=p[k:k+6]-original
            q[:,:,[0,2]]*=.77
            move(slice(k,k+6),q+center)
            move(slice(leg[0],leg[0]+6),p[leg[0]:leg[0]+6]+shift)
            # Move whole chairs. Replace the wide old backs with narrow slats
            # aligned to the seat, not the building axes.
            for i,(target,delta) in enumerate(zip(sorted(who),rows)):
                a=k+6+i*32
                assert np.all(col[a,0]==[54,33,19,PAINT])
                old=p[a:a+6].mean(axis=(0,1))-UP*.44
                at=center+delta
                at[1]=terrain(s,at[None,[0,2]])[0]
                back=unit(delta)
                # The seat and four feet have square profiles. Their axes
                # already match the new cardinal directions of the chairs.
                q=p[a:a+32]-old
                q[:,:,[0,2]]*=.90
                q[6:10]+=back*.178-q[6:10].mean(axis=(0,1))*[1,0,1]
                # Transform a canonical box; the supplied faces retain outward normals.
                box=p[a:a+6]-old-UP*.44
                wide=.165 if i<2 else .021
                deep=.021 if i<2 else .165
                q[10:16]=box@(np.outer(x,x)*wide/.2+np.outer(z,z)*deep/.2+np.outer(UP,UP)*5.9)+UP*.723+back*.178
                # Keep the four legs planted even on an inclined promenade.
                base=q[16:32]+at
                base[:,:,1]+=np.maximum(0.,1.-(base[:,:,1]-at[1])/.4)*(terrain(s,base[:,:,[0,2]])-at[1]-.018)
                q[16:32]=base-at
                move(slice(a,a+32),q+at)
                spots[target,1:4]=at
                spots[target,4]=np.arctan2(back[2],-back[0])
                adjusted.append(target)
            # The tabletop, sunshade hub and pole originally share the same XZ.
            pole=np.flatnonzero((col[:,0,3]==PAINT)&(np.linalg.norm(p.mean(1)-original-UP*1.225,axis=1)<.04))
            if len(pole):
                assert len(pole)==4
                move(pole,p[pole]+shift)
                fabric=np.flatnonzero((col[:,0,3]==CLOTH)&(abs(t[:,0,1]-20.)<.01)&
                    (np.min(np.linalg.norm(p-original-UP*2.62,axis=2),axis=1)<.015))
                q=p[fabric]-original
                q[:,:,[0,2]]*=.48
                q[:,:,1]=2.47+(q[:,:,1]-2.62)*.58
                move(fabric,q+center)
            count+=1
        if selected:
            ids=np.array(sorted(selected))
            fr=m.frames[j]
            values=np.rint((p[ids]-fr[:3])*32767/fr[3])
            assert abs(values).max()<=32767
            offset=c['base']+ids[:,None]*4+np.arange(4)
            m.vertices['p'][offset]=values
            c['radius']=max(c['radius'],float(np.linalg.norm(p[ids]-c['centre'],axis=2).max()+.1))
    # The pedestrians waiting for a door, a window or a market stall have
    # to stand on the pavement, never on the live carriageway or the kerb.
    ids=np.flatnonzero(np.isin(spots[:,0],[0,1,4])&(before<.62))
    f=spots[ids,4]
    normal=np.stack([np.cos(f),np.zeros(len(f)),-np.sin(f)],axis=1)
    normal[spots[ids,0]==0]*=-1
    trial=spots[ids,None,1:4]+normal[:,None,:]*np.arange(0.,1.11,.035)[None,:,None]
    gap=edges.margin(trial.reshape(-1,3)).reshape(len(ids),-1)
    best=np.argmax(np.minimum(gap,.64),axis=1)
    pos=trial[np.arange(len(ids)),best]
    pos[:,1]=terrain(s,pos[:,[0,2]])
    spots[ids,1:4]=pos
    # A browsing point used to share a chair at many cafés. Try either side
    # of it along the frontage. The viewer stays on the same side of the road.
    tableBase=spots[seats,1:4]+.59*np.column_stack([np.cos(spots[seats,4]),np.zeros(len(seats)),-np.sin(spots[seats,4])])
    assets=cKDTree(np.vstack([spots[seats,1:4],tableBase]))
    houses=s.boxes[(s.boxes[:,3]>2.)&(s.boxes[:,4]>2.)&(s.boxes[:,5]>2.)]
    walls=cKDTree(houses[:,[0,2]])
    windows=np.flatnonzero(spots[:,0]==1)
    anchors=np.flatnonzero(np.isin(spots[:,0],[0,1,2,3,4]))
    moved=0
    for n in windows:
        p=spots[n,1:4]
        others=spots[anchors[anchors!=n],1:4]
        if assets.query(p)[0]>.58 and np.min(np.linalg.norm(others-p,axis=1))>.50:continue
        tangent=np.array([np.sin(spots[n,4]),0.,np.cos(spots[n,4])])
        offsets=np.arange(-4.,4.01,.10)
        cand=p+offsets[:,None]*tangent
        cand[:,1]=terrain(s,cand[:,[0,2]])
        closest=houses[walls.query(cand[:,[0,2]],k=5)[1]]
        xx=cand[:,None,0]-closest[:,:,0];zz=cand[:,None,2]-closest[:,:,2]
        co=np.cos(closest[:,:,6]);si=np.sin(closest[:,:,6])
        gap=np.minimum.reduce(np.maximum(abs(xx*co-zz*si)-closest[:,:,3],abs(zz*co+xx*si)-closest[:,:,5]),axis=1)
        prox=others[np.linalg.norm(others-p,axis=1)<6.]
        clear=(gap>.38)&(gap<2.6)&(edges.margin(cand)>.57)&(abs(cand[:,1]-p[1])<.65)
        dist=assets.query(cand)[0]
        if len(prox):dist=np.minimum(dist,cKDTree(prox).query(cand)[0])
        valid=clear&(dist>.55)
        if valid.any():
            choice=np.argmin(np.where(valid,abs(offsets),1e3))
            spots[n,1:4]=cand[choice]
            moved+=1
    print('Browsers moved off furniture or another destination',moved)
    use=np.isin(spots[:,0],[0,1,2,4])
    assert min(edges.margin(spots[use,1:4]))>.5
    m.spots=spots
    print('Terraces',count,'seats',len(adjusted),'other destinations',len(ids))
    after=edges.margin(spots[:,1:4])
    for k in (0,1,2,4):
        use=spots[:,0]==k
        for tag,d in [('before',before),('after',after)]:
            print('Spot type',k,tag,'on asphalt',int(sum(d[use]<0)),'within .45m',int(sum(d[use]<.45)),'minimum',round(float(d[use].min()),3))
    return spots

