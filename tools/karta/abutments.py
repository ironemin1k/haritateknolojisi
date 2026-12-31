"""Seat the first and last strip of the real bridge mesh in the ground.
Deck limits in gradnja.bridge are one survey station before/after the span.
Both physics and rasterization use the SW-NE diagonal, not bilinear heights.
"""
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import unit,side,smooth

def ends(s):
    for key,w in s.ways.items():
        for tube,a,b in w['spans']:
            if not tube:
                yield key,max(0,a-1),1
                yield key,min(w['count']-1,b+1),-1

def grid(s,o,r):
    q=np.floor((o-s.origin)/2).astype(int)
    i,j=np.meshgrid(*(np.arange(k-r,k+r+1) for k in q))
    return i,j,s.origin+2*np.stack([i,j],-1)

def current(s,i,j):
    low,step=np.moveaxis(s.bounds[j//64,i//64],-1,0)
    return low+s.hm[j,i]*step

def store(s,i,j,target,blocks):
    low,step=np.moveaxis(s.bounds[j//64,i//64],-1,0)
    fixed=np.rint((target-low)/step).clip(0,65535).astype('<u2')
    edits=s.hm[j,i]!=fixed
    s.hm[j,i]=fixed
    for x,y in zip(i[edits],j[edits]):
        for a in (x-1,x+1):
            for b in (y-1,y+1):blocks.add((a//64,b//64))
    return edits.sum()

def protection(s):
    # Include roads under and over each approach. Skip the middle of a deck.
    rows=[]
    for n,(name,w) in enumerate(s.ways.items()):
        use=np.ones(w['count'],bool)
        for _,a,b in w['spans']:use[a:b+1]=False
        rows.append(np.column_stack([s.lines[name][use],np.full(use.sum(),n)]))
    row=np.concatenate(rows)
    return cKDTree(row[:,[0,2]]),row

def bed(s,blocks):
    tree,road=protection(s)
    edits=count=0
    for name,k,sign in ends(s):
        path=s.lines[name]
        q=path[k]
        origin=q[[0,2]]
        i,j,p=grid(s,origin,int(q[5]/2)+6)
        v=p-origin
        t=v@q[3:5]
        u=v@side(q[3:5])
        depth=sign*t
        # Sample the approach and deck along their own changing grades.
        pos=np.clip(k+t*.5,0,len(path)-1)
        ix=np.minimum(pos.astype(int),len(path)-2)
        a=path[ix]+(path[ix+1]-path[ix])*(pos-ix)[...,None]
        du=np.sum((p-a[:,:,[0,2]])*side(unit(a[:,:,3:5])),axis=-1)
        top=a[:,:,1]-np.clip(du,-a[:,:,5],a[:,:,5])*a[:,:,7]
        gap=current(s,i,j)-top
        # All corners of every triangle touched by the seam need bearing.
        # The neighbouring row falls slightly below the underside of the joint.
        weight=smooth(-4.6,-2.4,depth)*smooth(4.15,3.18,depth)
        weight*=smooth(3.35,2.36,abs(u)-q[5])
        # Don't cut a roadside bank or fill a ravine beside a pier.
        weight*=smooth(1.5,.4,gap)
        weight*=smooth(2.4,.5,abs(u)-q[5])*smooth(19.,11.,-gap)
        if s.ways[name]['old']:
            weight*=smooth(-.8,.05,depth)
        other=list(tree.query_ball_point(origin,q[5]+19))
        for row in road[other]:
            if int(row[8])==list(s.ways).index(name) and abs(row[1]-q[1])<3.:continue
            distance=np.linalg.norm(p-row[[0,2]],axis=-1)-row[5]
            weight*=smooth(.6,3.,distance)
        drop=.008+.024*smooth(.45,2.7,depth)
        # A slight recess stops the two surfaces fighting for depth.
        y=top+gap+weight*(-drop-gap)
        changed=store(s,i,j,y,blocks)
        edits+=changed
        count+=int(changed>0)
    # At the gravel link below Levante the radial protection for the
    # old stage extends behind its start. Fill the bearing on the deck
    # side only. No point of the old road samples these triangles.
    if 'l_levante_a' in s.ways:
        q=s.lines['l_levante_a'][1]
        old=s.lines['t_levante'][0]
        i,j,p=grid(s,q[[0,2]],3)
        t=(p-q[[0,2]])@q[3:5]
        u=(p-q[[0,2]])@side(q[3:5])
        behind=(p-old[[0,2]])@old[3:5]
        height=current(s,i,j)
        target=q[1]-u*q[7]-.065
        low=(t>0.)&(t<2.5)&(abs(u)<q[5])&(behind<-3.)&(target-height>.30)
        edits+=store(s,i,j,np.where(low,target,height),blocks)
    print('Seated bridge ends',count,'adjusted samples',edits)
    return tree,road
