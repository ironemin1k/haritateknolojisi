"""Collapse matched front/back sheets after packing on the common world grid.
The site pipeline rasterises both windings. Opposite copies with different
diagonals used to compete in depth, often with conflicting shading and UVs.
Run: thin_panels.py packed-directory [output-directory]
Omit output to audit an installed pack.
"""
from pathlib import Path
from collections import Counter
import sys
import numpy as np
from survey_detail import Masonry, Survey
from kit import GLASS, RAIL, SLATS, CLOTH

class SitePack(Survey):
    def __init__(self,directory):
        self.src=directory
        self.sites=self.meta('sites')

# The two cities are independent samples of the same country-wide test.
VIEWS={'Sinj':(-514.093,482.766,-4595.612),'Makarska':(5656.645,10.182,4038.098)}
LAYERS={GLASS:'glass',RAIL:'rail',SLATS:'shutter',CLOTH:'cloth'}

def duplicate_triangles(m,j):
    c=m.chunks[j]
    tri=m.indices[c['first']:c['first']+c['count']].reshape(-1,3)
    # dom.D.done writes all first triangles, then the remaining halves.
    # Some umbrellas have triangles only. Never pair by proximity or by
    # material alone: all corners must correspond in the very same frame.
    a=tri[:,0]
    start=a[(tri[:,1]==a+1)&(tri[:,2]==a+2)].astype(int)
    if not len(start):return
    base=c['base']
    v=m.vertices
    start=start[np.isin(v['c'][base+start,3],list(LAYERS))]
    if not len(start):return
    keys=start[np.isin(start+4,start)]
    if not len(keys):return
    last=a[(tri[:,1]==a+2)&(tri[:,2]==a+3)].astype(int)
    kk=keys+base
    complete=np.isin(keys,last)&np.isin(keys+4,last)
    for layer,order in ((RAIL,[1,0,3,2]),(GLASS,[1,0,3,2]),(SLATS,[3,2,1,0]),
                        (CLOTH,[3,2,1,0]),(CLOTH,[1,0,2])):
        hit=(v['c'][kk,3]==layer)&(v['c'][kk+4,3]==layer)
        hit&=complete if len(order)==4 else ~(np.isin(keys,last)|np.isin(keys+4,last))
        ix=kk[hit]
        if not len(ix):continue
        first=ix[:,None]+np.arange(len(order))
        back=ix[:,None]+4+order
        match=(v['p'][first]==v['p'][back]).all((1,2))
        if layer!=CLOTH:match&=(v['c'][first]==v['c'][back]).all((1,2))
        # Old yard fences used a mirrored, out-of-phase UV on their backs.
        if layer!=RAIL:match&=(v['uv'][first]==v['uv'][back]).all((1,2))
        good=ix[match]
        if not len(good):continue
        rows=np.flatnonzero(np.isin(a,good-base+4))
        assert len(rows)==len(good)*(len(order)-2)
        frame=m.frames[j]
        pos=frame[:3]+v['p'][good]*float(frame[3]/32767.)
        yield layer,rows,pos

def scan(m):
    count=Counter()
    local={name:Counter() for name in VIEWS}
    skip=np.zeros(len(m.indices),bool)
    for j,c in enumerate(m.chunks):
        for layer,rows,pts in duplicate_triangles(m,j):
            count[LAYERS[layer]]+=len(pts)
            for name,eye in VIEWS.items():
                local[name][LAYERS[layer]]+=int(np.count_nonzero(np.linalg.norm(pts-eye,axis=1)<85.))
            where=c['first']+rows[:,None]*3+np.arange(3)
            assert not skip[where].any()
            skip[where]=True
    for name,totals in [('Country',count),*local.items()]:
        print(name,dict(totals),'pairs',sum(totals.values()))
    return skip,count,local

def finish(src,out=None):
    pack=SitePack(src)
    m=Masonry(pack)
    skip,count,local=scan(m)
    if out is None:
        if pack.sites.get('singleSheets'):
            assert not skip.any(),'Two-sided sheets have been drawn twice'
        return
    if src.resolve()==out.resolve() or pack.sites.get('singleSheets'):
        raise ValueError('Use a fresh portal pack and a separate destination')
    # Retain every existing coordinate, cell, instance number and material.
    # Both the colour and the shadow passes consume the reduced draw ranges.
    old=len(m.indices)
    ends=np.r_[0,np.cumsum(skip,dtype=np.uint32)]
    for c in m.chunks:
        start=c['first']
        stop=start+c['count']
        c['first']-=int(ends[start])
        c['count']-=int(ends[stop]-ends[start])
        assert c['count']>0 and c['count']%3==0
    m.indices=m.indices[~skip]
    if len(m.indices)%2:m.indices=np.r_[m.indices,np.uint16(0)]
    m.i=[m.indices]
    m.ni=len(m.indices)
    pack.sites['singleSheets']={'pairs':dict(count),'triangles':int(skip.sum()//3)}
    from yard_cargo import cargo
    pack.sites['yardFittings']=cargo(m)
    out.mkdir(exist_ok=True,parents=True)
    m.save(out)
    print('Removed triangles',int(skip.sum()//3),'index bytes saved',2*(old-len(m.indices)))
    check=Masonry(SitePack(out))
    assert not scan(check)[0].any()
    assert np.array_equal(m.vertices,check.vertices[:len(m.vertices)])
    assert np.array_equal(m.frames,check.frames[:len(m.frames)])
    original=SitePack(src)
    for key in ('boxes','weak','spots','streams','fallVertices','fallIndices','mist'):
        if not original.sites[key][1]:
            assert not check.s.sites[key][1]
            continue
        a=original.view('sites',original.sites[key],'u1')
        b=check.s.view('sites',check.s.sites[key],'u1')
        assert np.array_equal(a,b),key

if __name__=='__main__':finish(*map(Path,sys.argv[1:]))
