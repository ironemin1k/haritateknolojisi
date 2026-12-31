"""Audit the entire packed draw list, including the 16-bit page overlap,
and the integrity of the new site records before packaging.
"""
import sys
from pathlib import Path
import numpy as np
from thin_panels import SitePack
from survey_detail import Masonry

def audit(folder):
    s=SitePack(folder)
    m=Masonry(s)
    size=1<<23
    n=len(m.vertices)
    assert len(m.frames)==len(m.chunks)
    assert m.indices.nbytes%4==0, 'Site indices must support a 4-byte GPU write'
    pages=[m.vertices[i:i+size+65535] for i in range(0,n,size)]
    cross=[]
    for j,c in enumerate(m.chunks):
        b=c['base']
        start=c['first']
        indices=m.indices[start:start+c['count']]
        assert b>=0 and len(indices)==c['count'] and c['count']%3==0
        if not len(indices): continue
        high=int(indices.max())+1
        page,local=divmod(b,size)
        if (b+high-1)//size!=page:cross.append(j)
        assert local+high<=len(pages[page]) and b+high<=n
        assert np.array_equal(pages[page][local:local+high],m.vertices[b:b+high])
    print('Verified',len(m.chunks),'site ranges,',len(pages),'vertex pages, spanning',cross)
    db=s.sites
    assert db['boxes'][1]==db['boxCount']*7*4
    assert db['weak'][1]==db['weakCount']*2*4
    assert len(db['marina']['hulls'])*2==np.count_nonzero(m.frames[:,7]<0)
    for label in ('bedding','shoulderBeds'):
        span=db[label]
        count=len(span['chunks']) if label=='bedding' else span['count']
        end=span['first']+count
        assert end<=len(m.chunks)
        for j in range(span['first'],end):
            v,p=m.part(j)
            assert len(v)<65536 and (v['c'][:,3]==37).all() and np.isfinite(p).all()
        print(label,count,'chunks,',sum(c['count']//3 for c in m.chunks[span['first']:end]),'triangles')
    print('Verified',len(db['marina']['hulls']),'berths,',db['boxCount'],'collision boxes')
if __name__=='__main__':audit(Path(sys.argv[1]))
