"""Rebuild both draw levels at every existing berth without changing any
site id, stream, collision record or city mesh. Input is a finished atlas.
Run refit.py bin/data/wild OUTPUT, then install OUTPUT/sites.{bin,json}.
"""
from pathlib import Path
import sys
import numpy as np
from kit import Site
from marina import craft
from survey_detail import Masonry
from thin_panels import SitePack

def build(src,out):
    if src.resolve()==out.resolve():
        raise ValueError("Keep the source pack separate from output")
    out.mkdir(exist_ok=True,parents=True)
    m=Masonry(SitePack(src))
    db=m.s.sites['marina']
    old=len(m.frames)
    boats=db['hulls']
    ids=[db[k]+n for n in range(len(boats)) for k in ('first','hardware')]
    assert len(set(ids))==2*len(boats)
    # Vertex streams are interleaved by berth. Index streams are in draw
    # order and can contain a single alignment word at the very end.
    parts=sorted(m.chunks[i]['base'] for i in ids)
    start=parts[0]
    stop=min(c['base'] for c in m.chunks if c['base']>parts[-1])
    old_ids=set(ids)
    regular=[i for i in range(old) if i not in old_ids]
    for i in regular:
        c=m.chunks[i]
        if c['base']>=stop:continue
        assert c['base']<start
        if c['base']+65536>=start:
            assert c['base']+int(m.indices[c['first']:c['first']+c['count']].max())<start
    m.v=[m.vertices[:start]]
    m.nv=start
    idx=[m.indices[c['first']:c['first']+c['count']] for c in m.chunks]
    m.i=[]
    for n,(x,y,z,yaw,L,sail,depth) in enumerate(boats):
        ident=db['first']+n
        anchor=np.array([x,y,z])
        h,d=[Site(x,y,z,yaw,reach=r) for r in (2200.,235.)]
        craft(h,d,L,sail,ident)
        for j,site in zip((ident,db['hardware']+n),(h,d)):
            m.add(site)
            frame=m.f.pop()
            packed=m.v[-1]['p'].astype(float)+np.rint((np.array(frame[:3])-anchor)/(frame[3]/32767.))
            assert np.max(abs(packed))<=32767
            m.v[-1]['p']=packed
            frame[:3]=anchor.tolist()
            frame[7]=-depth
            m.f[j]=frame
            m.chunks[j]=m.chunks.pop()
            m.chunks[j]['radius']+=2.
            idx[j]=m.i.pop()
            assert np.all(np.isfinite(packed)) and int(idx[j].max())<site.n
    for i in regular:
        c=m.chunks[i]
        if c['base']>=stop:c['base']+=m.nv-stop
    m.v.append(m.vertices[stop:])
    m.nv+=len(m.vertices)-stop
    cursor=0
    for c,indices in zip(m.chunks,idx):
        assert len(indices)==c['count'] and len(indices)%3==0
        c['first']=cursor
        cursor+=len(indices)
    if cursor%2:idx.append(np.zeros(1,'<u2'))
    m.i=idx
    assert len(m.f)==len(m.chunks)==old and (np.array(m.f)[:,7]<0).sum()==len(ids)
    m.save(out)
    check=Masonry(SitePack(out))
    for i in regular:
        j=check.chunks[i]
        assert np.array_equal(check.frames[i],m.frames[i])
        assert np.array_equal(check.indices[j['first']:j['first']+j['count']],idx[i])
    assert np.array_equal(check.vertices[:start],m.vertices[:start])
    assert np.array_equal(check.vertices[m.nv-len(m.vertices)+stop:],m.vertices[stop:])
    print(f'Verified {len(ids)} boat chunks, {len(regular)} unchanged site draws')
if __name__=='__main__':build(*map(Path,sys.argv[1:3]))
