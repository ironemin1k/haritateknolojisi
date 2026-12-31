"""Compare the prior release with the packed street furniture pass.
Usage: py -3.12 tools/karta/check_quays.py before/data/wild after/data/wild
"""
from pathlib import Path
import sys
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import Survey,Masonry
from terraces import PavedEdges
from quays import faces,PAINT,SHOP,GLASS,FAN

def audit(old,new):
    assert new.sites['shopDetail']==1 and old.ways==new.ways
    assert np.array_equal(old.mark,new.mark) and np.array_equal(old.boxes,new.boxes)
    for key in ('weak','streams','fallVertices','fallIndices','mist'):
        assert np.array_equal(old.view('sites',old.sites[key],'u1'),new.view('sites',new.sites[key],'u1'))
    print('Road samples',len(new.mark),'collision volumes',len(new.boxes),'unchanged')
    spots=[s.view('sites',s.sites['spots'],'<f4').reshape(-1,5) for s in (old,new)]
    a,b=spots
    assert a.shape==b.shape and np.all(a[:,0]==b[:,0])
    assert np.all(a[~np.isin(a[:,0],[0,1,2,4])]==b[~np.isin(b[:,0],[0,1,2,4])])
    edges=PavedEdges(new)
    margins=[edges.margin(x[:,1:4]) for x in spots]
    for k,label in [(0,'door'),(1,'window'),(2,'seat'),(4,'stall')]:
        ids=b[:,0]==k
        print(label,'count',int(ids.sum()),'repositioned',int(np.any(a[ids]!=b[ids],axis=1).sum()))
        for d,name in zip(margins,('before','after')):
            print(' ',name,'in road',sum(d[ids]<0.),'within .45 m of road or closer',sum(d[ids]<.45),
                  'min distance m',round(float(min(d[ids])),4))
        assert min(margins[1][ids])>.5
    m=Masonry(new)
    chairs=[]
    panes=doors=stable=fans=caps=0
    codes=set()
    for j,c in enumerate(m.chunks):
        if not c['count']:continue
        assert c['first']+c['count']<=len(m.indices)
        if c['reach']==335.:
            v,p=m.part(j)
            if v['c'][0,3]==30:
                caps+=(len(v)%12)//7 if len(v)%12==7 else (2 if len(v)%12==2 else 0)
            continue
        if c['reach'] not in (340.,5200.):continue
        col,p,t=faces(m,j)
        if c['reach']==340.:
            fans+=int((col[:,0,3]==FAN).sum())
            painted=np.flatnonzero(np.all(col[:,0]==[54,33,19,PAINT],axis=1))
            if not len(painted):continue
            for i in painted[np.r_[True,np.diff(painted)>1]]:
                seat=p[i:i+6]
                if len(seat)==6 and abs(np.ptp(seat[:,:,1])-.04)<.009:
                    chairs.append(seat.mean((0,1))-[0,.44,0])
            continue
        shop=col[(col[:,0,3]==SHOP)&(col[:,0,1]>=64)]
        assert np.all(shop==shop[:,0:1,:])
        panes+=int((shop[:,0,1]<96).sum())
        doors+=int((shop[:,0,1]>=96).sum())
        codes.update(map(int,shop[:,0,1]%32))
        room=col[(col[:,0,3]==GLASS)&(col[:,0,1]>=52)&(col[:,0,1]<=75)]
        assert np.all(room==room[:,0:1,:])
        stable+=len(room)
    ids=(b[:,0]==2)&np.any(a!=b,axis=1)
    d,idx=cKDTree(chairs).query(b[ids,1:4])
    assert len(set(idx))==len(idx) and d.max()<.009
    print('Repositioned chairs aligned to their seating points',len(idx),'max error in mm',round(float(d.max())*1000,2))
    print('Shop displays',panes,'doors',doors,'sign types',len(codes),'residential windows',stable)
    print('Condenser grilles',fans,'closed kerb ends',caps)
    assert len(codes)==22 and doors>150 and panes>200 and stable>50000 and fans>4000 and caps>200
    print('Street furniture checks passed')

if __name__=='__main__':audit(*map(Survey,sys.argv[1:3]))

