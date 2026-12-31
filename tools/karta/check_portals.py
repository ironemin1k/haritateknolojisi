"""Check final, packed tunnel masks in all tiles against the actual asphalt.
Usage: check_portals.py final-wild
"""
from pathlib import Path
import sys
import numpy as np
from portal_finish import facades, VAULT, WALL, WALK, ASPHALT
from survey_detail import Survey, Masonry, side, unit
from check_tunnel_floor import inspect

def check(src):
    s=Survey(src)
    assert s.sites.get('portalFinish')==1
    m=Masonry(s)
    fronts=facades(m)
    for i in fronts:
        v,p=m.part(i)
        top=p[[11,14,18,35,38],1]
        assert np.ptp(top)<.002
        assert (v['uv'][[11,14,35,38],1]==v['uv'][18,1]).all()
    tubes={}
    ends={}
    count=0
    for j,c in enumerate(m.chunks):
        if c['reach']!=900 or m.vertices[c['base']]['c'][3]!=ASPHALT:continue
        v,xyz=m.part(j)
        start=int(m.frames[j,7]-1)//2
        route=int(v['c'][0,2])-128
        way=s.net['roads'][route]
        a,b=next((a,b) for t,a,b in way['spans'] if t and a<=start<b)
        n=min(40,b-start)+1
        end=start+n-1
        pos=np.arange(start,end+1)
        expected=np.minimum(255,16*np.minimum(pos-a,b-pos))
        for layer,width,reps in [(VAULT,15,1),(WALL,2,2),(WALK,2,4)]:
            green=v['c'][v['c'][:,3]==layer,1]
            assert (green==np.tile(np.repeat(expected,width),reps)).all()
        if start==a: ends[route,a,8]=xyz[:5]
        if end==b: ends[route,b,16]=xyz[5*n-5:5*n]
        tubes[route,a]=b
        count+=1
    assert len(fronts)==len(ends)==2*len(tubes)>0
    pieces=s.view('roads',s.net['segments'],'<f4').reshape(-1,12)
    tags=pieces[:,9].astype(int)
    rows=np.flatnonzero((tags&32)!=0)
    tags=tags[rows]
    active=pieces[rows].astype(float)
    worst=0.
    found=0
    for (route,k,bit),edge in ends.items():
        way=s.net['roads'][route]
        r=s.lines[way['name']][k]
        scope=active[((tags>>6)&127)==route]
        front=bit==8
        outer,inner=(scope[:,:2],scope[:,2:4]) if front else (scope[:,2:4],scope[:,:2])
        assert (np.linalg.norm(inner-r[[0,2]],axis=1)>.02).all()
        chosen=scope[np.linalg.norm(outer-r[[0,2]],axis=1)<.02]
        assert len(chosen) and len(np.unique(chosen,axis=0))==1
        assert (int(chosen[0,9])&24)==bit
        d=unit(chosen[0,2:4]-chosen[0,:2])
        normal=d+side(d)*chosen[0,10]
        signed=(edge[:,[0,2]]-r[[0,2]])@normal
        err=float(abs(signed).max())
        worst=max(err,worst)
        assert err<.004,(way['name'],k,err)
        found+=len(chosen)
    assert found==((tags&24)!=0).sum()
    print('Tubes',len(tubes),'corner pairs sealed',len(fronts),'lining batches',count)
    print('Portal tiles',found,'maximum cut plane error at deck vertices mm',round(worst*1000,3))
    print('Portal mask and lining passed')

if __name__=='__main__':
    src=Path(sys.argv[1])
    inspect(src)
    check(src)
