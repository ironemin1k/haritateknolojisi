"""Fit a single road bed where a level gravel link cuts a steep old stage.
Keep all survey stations unchanged. Fit the packed terrain triangles to the
through grade and ease the side road across it over both wheel tracks.
"""
import numpy as np
from survey_detail import smooth,side,unit
from abutments import grid,current,store

def rows(p,origin,n):
    # Barycentric heights in the same two triangles as Road::wheelHeight.
    q=(p-origin)*.5
    ij=np.floor(q).astype(int)
    u,v=(q-ij).T
    k=ij[:,0]+n*ij[:,1]
    assert np.all(ij>=0) and np.all(ij<n-1)
    result=np.zeros((len(p),n*n))
    result[np.arange(len(p))[:,None],k[:,None]+[0,1,n,n+1]]=np.stack(
        [np.maximum(0,1-u-v), np.minimum(u,1-v), np.minimum(v,1-u), np.maximum(0,u+v-1)],axis=1)
    return result

def fit(s,blocks,main,i,branch,j):
    through=s.lines[main]
    at=through[i]
    ox,oz,p=grid(s,at[[0,2]],10)
    n=len(p)
    base=current(s,ox,oz).astype(float)
    r=np.linalg.norm(p-at[[0,2]],axis=-1)
    active=(r<13.).ravel()
    ident=np.eye(n*n).reshape(n,n,-1)
    matrices=[];targets=[]
    def add(a,b,weights):
        mat=a.reshape(-1,n*n)
        w=np.broadcast_to(weights,a.shape[:-1]).ravel()
        matrices.append(mat[:,active]*w[:,None])
        targets.append((np.broadcast_to(b,a.shape[:-1]).ravel()-mat@base.ravel())*w)
    add(ident,base,.18+2.5*smooth(7.,13.,r))
    # Limit changes of slope inside the shared footprint. Penalize twist
    # as well, so a diagonal ridge cannot pass between the two tracks.
    for axis in [0,1]:
        add(np.diff(ident,2,axis=axis),0,1.3)
    add(np.diff(np.diff(ident,axis=0),axis=1),0,1.4)
    for key,k,primary in [(main,i,True),(branch,j,False)]:
        run=s.lines[key][k-7:k+8]
        for u in (-2.4,-1.2,0.,1.2,2.4):
            locations=run[:,[0,2]]+u*side(unit(run[:,3:5]))
            a=rows(locations,p[0,0],n)
            y=run[:,1]-u*run[:,7]
            strength=(3.5 if primary else 2.8) if abs(u)<2 else (2.3 if primary else 2.2)
            add(a,y,strength)
            add(np.diff(a,2,axis=0),np.diff(y,2) if primary else 0.,7. if primary else 6.)
    A=np.vstack(matrices)
    b=np.concatenate(targets)
    delta=np.linalg.solve(A.T@A,A.T@b)
    target=base.copy()
    target.ravel()[active]+=np.clip(delta,-1.25,1.25)
    count=store(s,ox,oz,target,blocks)
    print('Gravel saddle',main,i*2,branch,j*2,'samples',count,'peak adjustment',round(float(max(abs(delta))),3))

def gravel_crossings(s,blocks):
    for key,w in s.ways.items():
        if w['kind']!=5:continue
        for i,other,j in w.get('meets',[]):
            t=s.ways[other]
            if t['kind']!=5 or w['old']==t['old']:continue
            a,k,b,m=(key,i,other,j) if w['old'] else (other,j,key,i)
            if any(min(n,len(s.lines[way])-1-n)<9 or any(lo-10<=n<=hi+10 for _,lo,hi in s.ways[way]['spans']) for way,n in [(a,k),(b,m)]):continue
            if abs(s.lines[a][k,1]-s.lines[b][m,1])>.08:continue
            if abs(s.lines[a][k+1,1]-s.lines[a][k-1,1])<.65:continue
            fit(s,blocks,a,k,b,m)

