"""Audit the installed streets against the pre-streetscape files.
Run: check_streets.py installed-data/wild [prior-data/wild]
The baseline directory needs only sites.bin, sites.json and maps.bin.
"""
import sys
from pathlib import Path
import numpy as np
from survey_detail import Survey,terrain
from streetscape import Belvedere
from thin_panels import SitePack
from courtyards import SQUARE,LANE

def check_mask(s,prior):
    maps=s.meta('maps')
    g=maps['give']
    h,w=g['h'],g['w']
    def field(p):
        return np.memmap(p/'maps.bin',dtype='u1',mode='r',offset=g['data'][0],shape=(h,w,4))
    a,b=field(prior),field(s.src)
    changed=(a[:,:,2]!=b[:,:,2])
    assert changed.any()
    assert not a[:,:,2][changed].any() and (b[:,:,2][changed]==16).all()
    assert (a[:,:,0][changed]<24).all() and (a[:,:,1][changed]<55).all()
    assert all(np.array_equal(a[:,:,i],b[:,:,i]) for i in (0,1,3))
    # A modified BC5 block must not change a single bit of its yard channel.
    layers=maps['textures']['dress']['levels'][0]
    old=np.memmap(prior/'maps.bin',mode='r',dtype='u1')
    new=np.memmap(s.src/'maps.bin',mode='r',dtype='u1')
    cursor=0
    for start,size in [g['data'],*layers[:5]]:
        assert np.array_equal(old[cursor:start],new[cursor:start])
        if start!=g['data'][0]:
            yard=lambda raw: raw[start:start+size].reshape(-1,16)[:,8:]
            assert np.array_equal(yard(old),yard(new))
        cursor=start+size
    assert np.array_equal(old[cursor:],new[cursor:])
    print('New town cells',int(changed.sum()),'other channels and map textures bitwise unchanged')
    for p in (SQUARE,LANE):
        x,z=np.floor((p-s.origin-1.)/4.).astype(int)
        assert (b[z:z+2,x:x+2,2]&16).all()
    trees=s.meta('woods')
    for key in ('trees','shrubs','rocks'):
        wood=s.view('woods',trees[key]['data'],np.dtype([('p','<f4',3),('w','<u4')]))
        x,z=((wood['p'][:,[0,2]]-s.origin+1)/4).astype(int).T
        near=(x>=0)&(z>=0)&(x<w)&(z<h)
        assert not changed[z[near],x[near]].any(),key
    print('No new town cell contains a tree, shrub or rock anchor')

def check(src,prior=None):
    s=Survey(src)
    e=Belvedere(s)
    wing=s.sites['belvedere']
    furniture=s.sites['streetFurniture']
    assert wing['first']+wing['count']==furniture['first']
    end=furniture['first']+furniture['count']
    if 'pagStructure' in s.sites and 'bedding' in s.sites:
        # On the finished map the new Pag supports occupy the exact span
        # between the street furniture and the first limestone core.
        core=s.sites['bedding']['core']
        supports=s.sites['pagStructure']['supports']
        added=[i for i in supports if i>=wing['first']]
        assert end<core<=len(s.boxes)==s.sites['boxCount']
        assert added==list(range(end,core))
    else:
        assert end==len(s.boxes)
    entry=s.boxes[wing['first']:furniture['first']].astype(float)
    assert len(entry)==8
    # Every horizontal ray from the approach must terminate inside stone.
    o=e.o+np.arange(-1.6,5.1,.005)[:,None]*e.u
    direction=e.t
    c,t=np.cos(entry[:,6]),np.sin(entry[:,6])
    axes=np.stack([np.stack([c,-t],axis=1),np.stack([t,c],axis=1)],axis=1)
    p=np.einsum('abk,bjk->abj',o[:,None,:]-entry[:,[0,2]],axes)
    d=axes@direction
    d=np.where(abs(d)<1e-12,1e-12,d)
    a=(-entry[:,[3,5]]-p)/d
    b=(entry[:,[3,5]]-p)/d
    near=np.minimum(a,b).max(2)
    far=np.maximum(a,b).min(2)
    hit=np.where((far>=near)&(near>=0.),near,np.inf).min(1)
    assert np.isfinite(hit).all() and hit.max()<2.65
    print('Closed parapet over',len(hit),'rays at 5 mm pitch, furthest contact m',round(hit.max(),3))
    u,t=np.mgrid[-1.1:4.6:.2,-6.5:2.11:.2]
    level=terrain(s,e.o+u[...,None]*e.u+t[...,None]*e.t)
    assert np.hypot(*np.gradient(level,.2)).max()<.14
    if prior:
        base=SitePack(prior)
        assert np.array_equal(base.view('sites',base.sites['boxes'],'<f4').reshape(-1,7),s.boxes[:wing['first']])
        for key in ('weak','spots','streams','fallVertices','fallIndices','mist'):
            if not base.sites[key][1]:
                assert not s.sites[key][1]
                continue
            assert np.array_equal(base.view('sites',base.sites[key],'u1'),s.view('sites',s.sites[key],'u1')),key
        check_mask(s,prior)
    print('Street audit passed')

if __name__=='__main__':check(*map(Path,sys.argv[1:]))
