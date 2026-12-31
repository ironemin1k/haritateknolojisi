"""Check the final packed tunnel floors against the graded terrain and survey."""
from pathlib import Path
import sys
import numpy as np
from survey_detail import Survey, Masonry, terrain

def inspect(src):
    s=Survey(src)
    assert s.sites.get('fittedTunnels')
    m=Masonry(s)
    names=list(s.ways)
    parts={(name,k):(a,b) for name,w in s.ways.items()
           for bore,a,b in w['spans'] if bore for k in range(a,b,40)}
    worst=0.
    count=0
    for j,c in enumerate(m.chunks):
        if c['reach']!=900 or m.vertices[c['base']]['c'][3]!=11:continue
        v,p=m.part(j)
        f=m.frames[j]
        start=int(f[7]-1)//2
        name=names[int(v[0]['c'][2])-128]
        a,b=parts.pop((name,start))
        end=min(b,start+40)
        n=end-start+1
        uv=f[4:6]+v['uv']*float(f[6]/32767.)
        tris=m.indices[c['first']:c['first']+c['count']].reshape(-1,3)
        floor=tris[(v['c'][tris,3]==11).all(axis=1)]
        assert len(floor)>=8*(n-1)
        assert abs(uv[:5*n,1]-np.repeat(np.arange(n)*2.,5)).max()<.01
        assert abs(uv[:5*n,0].reshape(n,5)-s.lines[name][start:end+1,5,None]*np.linspace(-1.,1.,5)).max()<.01
        for row,portal in [(0,start==a),(n-1,end==b)]:
            if not portal:continue
            at=abs(uv[floor,1]-row*2.)<.012
            mask=at.sum(axis=1)==2
            edge=floor[mask][at[mask]].reshape(-1,2)
            width=s.lines[name][start+row,5]*2
            assert abs(abs(uv[edge[:,0],0]-uv[edge[:,1],0]).sum()-width)<.03
            t=np.linspace(0.,1.,101)[None,:,None]
            xy=p[edge[:,0],None]*(1-t)+p[edge[:,1],None]*t
            gap=xy[...,1]-terrain(s,xy[...,[0,2]])
            worst=max(worst,float(abs(gap).max()))
            count+=1
    print('Portals',count,'maximum packed seam gap mm',round(1000*worst,3))
    assert count and not parts and worst<.008
    print('Portal edge and lane UV checks passed')

if __name__=='__main__':inspect(Path(sys.argv[1]))

