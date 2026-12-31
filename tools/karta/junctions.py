"""Build junction aprons, ease abrupt changes of grade and refresh local BC5 normals.
Only changes the ground, never station positions, banks or the tested racing lines.
"""
import shutil
import numpy as np
from scipy.ndimage import gaussian_filter1d, gaussian_filter
from scipy.spatial import cKDTree
from survey_detail import smooth, side
from bc import normal_chain

def connections(s):
    for key,end,other,k,r,p in s.joins():
        w=s.ways[key]
        t=s.ways[other]
        if w['kind']==5 and t['kind']==5: continue
        if min(k,t['count']-1-k) < 4 and key>other and any(j and j[0]==key for j in t['joins']): continue
        yield key,end,other,k,r,p

def markings(s,out,walks,cuts):
    # High bits are only used by the GPU. The low six still identify tunnel and surface.
    rows=s.view('roads',s.net['segments'],'<f4').reshape(-1,12).copy()
    way=rows[:,9].astype(int)>>6
    flags=np.zeros(len(rows),int)
    ids={k:i for i,k in enumerate(s.ways)}
    for key,end,other,k,r,p in connections(s):
        first=s.ways[key]
        last=s.ways[other]
        arm=(r[0,3:5] * (1-2*end))
        angle=abs(arm @ p[3:5])
        turning=min(k,last['count']-1-k)<4
        if turning and angle>.97: continue
        a=(way==ids[key]) & (abs(rows[:,8]-2*end*(len(r)-1))<=36)
        b=(way==ids[other]) & (abs(rows[:,8]-2*k)<=36)
        # 1 through, 2/3 incoming, 4 turn or fork. A through street keeps its centreline.
        if first['kind']==5 or last['kind']==5:
            flags[a|b]|=8
        else:
            flags[a]|=4 if turning or angle>.64 else 2+end
            flags[b]|=4 if turning else 1
    for key,tags in walks.items():
        choose=np.where(way==ids[key])[0]
        flags[choose]|=tags[(rows[choose,8]*.5).astype(int)]
    # The motorway never consults curvature for its markings. Store the
    # signed distance of this segment start to the nearest concrete nose.
    for key,k,lo,hi in cuts:
        use=(way==ids[key]) & (abs(rows[:,8]-2*k)<=40.)
        choose=np.where(use)[0]
        ahead=rows[choose,8] < (lo+hi)/2
        flags[choose]|=np.where(ahead,128,256)
        rows[choose,10]=np.where(ahead,lo,hi)
    rows[:,9]+=8192*flags
    target=out/'roads.bin'
    shutil.copyfile(s.src/'roads.bin',target)
    with target.open('r+b') as f:
        f.seek(s.net['segments'][0]);f.write(rows)
    print('Junction and town segments in cells',np.count_nonzero(flags))

def roadbed(s,out):
    meta=s.land
    path=out/'land.bin'
    shutil.copyfile(s.src/'land.bin',path)
    samples=np.memmap(path,dtype='<u2',mode='r+',offset=meta['heights'][0],shape=s.hm.shape)
    blocks=set()
    changes=[]
    approaches=[]
    # Each candidate is graded along the actual travel axis. The through road and
    # the ramp of a bridge must not move to accommodate an approaching branch.
    for key,end,other,k,r,p in connections(s):
        w=s.ways[key]
        if w['old'] or w['kind']==5: continue
        start=w['count']-1 if end else 0
        stop=min([abs(start-i) for _,a,b in w['spans'] for i in (a,b)]+[30])
        if stop < 10: continue
        n=min(stop,27)
        run=r[:n]
        axis=run[:,[0,2]]
        y=s.height(axis)
        if np.max(abs(y-run[:,1]))>.42: continue
        # A short quadratic vertical curve in place of a break of grade.
        g=gaussian_filter1d(y,2.25,mode='nearest')
        weight=smooth(0.,4.,np.arange(n))*smooth(n-1,n-8,np.arange(n))
        offset=np.clip((g-y)*weight,-.235,.235)
        if max(abs(offset))<.018: continue
        low,high=[np.floor((f(axis,axis=0)-s.origin)/2).astype(int)+d for f,d in [(np.min,-6),(np.max,7)]]
        ix,iz=np.meshgrid(np.arange(low[0],high[0]),np.arange(low[1],high[1]))
        pts=np.stack([ix,iz],-1)*2+s.origin
        dist,j=cKDTree(axis).query(pts)
        v=pts-axis[j]
        u=np.sum(v*side(run[j,3:5]),axis=-1)
        along=np.sum(v*run[j,3:5],axis=-1)*(1-2*end)
        dy=np.interp(j+along/2,np.arange(n),offset)
        dy*=smooth(run[j,5]+2.6,run[j,5]-.4,dist)
        otherAxis=s.lines[other][max(0,k-28):k+29]
        mind,m=cKDTree(otherAxis[:,[0,2]]).query(pts)
        guard=mind-otherAxis[m,5]
        dy=gaussian_filter(dy,.67)*smooth(-.3,3.8,guard)
        dy*=smooth(.60,.22,abs(s.height(pts)-run[j,1]+u*run[j,7]))
        lo,step=np.moveaxis(s.bounds[iz//64,ix//64],-1,0)
        intended=np.rint(dy/step)
        valid=abs(intended)>0
        if not valid.any(): continue
        samples[iz,ix]=np.clip(samples[iz,ix].astype(float)+intended,0,65535).astype(np.uint16)
        for i,j in zip(ix[valid],iz[valid]):
            for a in (i-1,i+1):
                for b in (j-1,j+1): blocks.add((a//64,b//64))
        changes.append((key,end,round(float(np.max(abs(dy))),4)))
        approaches.append(axis)
    from abutments import bed
    from crossfall import grade
    s.hm=samples
    tree,road=bed(s,blocks)
    grade(s,blocks,tree,road,approaches)
    from gravel_crossings import gravel_crossings
    gravel_crossings(s,blocks)
    from paved_crossings import blend
    blend(s,blocks)
    samples.flush()
    update_normals(s,path,blocks)
    print('Vertical curves',len(changes),'normal patches',len(blocks),changes)

def update_normals(s,path,blocks):
    samples=s.hm
    meta=s.land
    # Regenerate the changed tiles and their first four mips with a one-sample
    # halo. At 64+ metres per texel the residual lies below BC5 quantisation.
    with path.open('r+b') as stream:
        for x,z in sorted(blocks):
            i,j=x*64,z*64
            ix,iz=np.meshgrid(np.arange(i-1,i+65),np.arange(j-1,j+65))
            ix=ix.clip(0,meta["w"]-1); iz=iz.clip(0,meta["h"]-1)
            lo,scale=np.moveaxis(s.bounds[iz//64,ix//64],-1,0)
            dz,dx=np.gradient(lo+scale*samples[iz,ix],2.)
            norm=np.stack([-dx,-dz],-1)/np.sqrt(1.+dx*dx+dz*dz)[...,None]
            levels=s.meta('land')['textures']['normal']['levels'][0]
            for m,data in enumerate(normal_chain(norm[1:-1,1:-1],5)):
                count=16>>m;stride=meta['w']>>(m+2)
                for row in range(count):
                    stream.seek(levels[m][0]+((z*count+row)*stride+x*count)*16)
                    stream.write(data[row*count*16:(row+1)*count*16])

