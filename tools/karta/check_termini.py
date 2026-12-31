"""Check the packed end treatments, optionally against a prior road survey."""
from pathlib import Path
import sys
import numpy as np
from survey_detail import Survey, terrain, side
from termini import End

def coverage(e,boxes):
    # Intersect forward rays with both slabs of every local collider,
    # including the tips of mitred joints and the outside return legs.
    w=e.line[0,5]
    sel=np.linalg.norm(boxes[:,[0,2]]-e.o,axis=1)<25.
    b=boxes[sel].astype(float)
    c,s=np.cos(b[:,6]),np.sin(b[:,6])
    x=np.column_stack([c,-s])
    axes=np.stack([x,side(x)],axis=1)
    u=np.linspace(-w,w,1+int(np.ceil(w/.025)))
    points=e.o+np.outer(u,e.u)
    delta=points[:,None,:]-b[None,:,[0,2]]
    pos=np.einsum('nkd,ked->nke',delta,axes)
    v=axes@e.t
    v=np.where(abs(v)<1.e-10,1.e-10,v)
    size=b[:,[3,5]]
    a=(-size-pos)/v
    z=(size-pos)/v
    entry=np.minimum(a,z).max(axis=2)
    exit_=np.maximum(a,z).min(axis=2)
    valid=(exit_>=entry)&(entry>0.)&(entry<22.)
    dist=np.where(valid,entry,np.inf)
    pick=dist.argmin(axis=1)
    start=dist.min(axis=1)
    assert np.isfinite(start).all(),(e.name,u[~np.isfinite(start)])
    h=terrain(e.s,points+np.outer(start,e.t))
    clear=b[pick,1]+b[pick,4]-h
    print(e.name,len(u),'rays, setback m',round(start.min(),2),'..',round(start.max(),2),
          'minimum exposed barrier m',round(clear.min(),3))
    assert clear.min()>.36,e.name

def check(root,before=None):
    s=Survey(root)
    info=s.sites['endWorks']
    boxes=s.boxes[info['first']:info['first']+info['count']]
    assert len(boxes)==info['count'] and np.isfinite(boxes).all()
    a=End(s,'a1a',-1)
    alpine=End(s,'t_levante',1)
    for e in [a,alpine,End(s,'d8a',-1),End(s,'d8f',1),End(s,'motovun',1)]:
        coverage(e,boxes)
    t,u=np.mgrid[0.:10.8:.10,-10.7:10.8:.10]
    h=terrain(s,a.o+t[...,None]*a.t+u[...,None]*a.u)
    high=np.hypot(*np.gradient(h,.1))[np.hypot(t,u)<10.7].max()
    print('A1 return max grade %',round(high*100,3))
    assert high<.055
    t,u=np.mgrid[6.5:15.:.1,-6.5:4.5:.1]
    h=terrain(s,alpine.o+t[...,None]*alpine.t+u[...,None]*alpine.u)
    high=np.hypot(*np.gradient(h,.1)).max()
    print('Alpine bench max grade %',round(high*100,3))
    assert high<.062
    if before:
        b=Survey(before)
        assert s.net['roads']==b.net['roads'] and np.array_equal(s.mark,b.mark)
        assert np.array_equal(s.boxes[:len(b.boxes)],b.boxes)
        # Every triangle traversed in the last 40 m of the old stage.
        q=alpine.line[:21]
        row=np.arange(0.,20.001,.05)
        dense=np.column_stack([np.interp(row,np.arange(len(q)),col) for col in q.T])
        p=dense[:,None,[0,2]]+np.linspace(-2.7,2.7,55)[None,:,None]*side(dense[:,None,3:5])
        jump=abs(terrain(s,p)-terrain(b,p))
        print('Preserved',len(b.mark),'stations,',len(b.boxes),'original colliders,',jump.size,
              'stage samples, max delta mm',round(1000*jump.max(),3))
        assert jump.max()<.001
    print('Road ends passed')

if __name__=='__main__':check(*map(Path,sys.argv[1:]))
