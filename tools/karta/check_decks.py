"""At 41 points per landing, compare the quantized deck edge actually drawn
to the terrain triangle which carries it. Compare to an unpacked prior version.
"""
import sys
import numpy as np
from survey_detail import Survey,terrain

def inspect(s):
    geom=s.sites
    verts=s.view('sites',geom['vertices'],np.dtype([('p','<i2',3),('uv','<i2',2),('n','i1',2),('c','u1',4)]))
    frames=s.view('sites',geom['frames'],'<f4').reshape(-1,8)
    indices=s.view('sites',geom['indices'],'<u2')
    parts=[i for i,c in enumerate(geom['chunks']) if c['reach'] in (5200.,9000.) and verts['c'][c['base'],3]==11]
    stats=[]
    uv=[]
    for name,w in s.ways.items():
        line=s.lines[name]
        for bore,lo,hi in w['spans']:
            if bore:continue
            a,b=max(0,lo-1),min(len(line)-1,hi+1)
            previous=None
            for start in range(a,b,48):
                end=min(b,start+48)
                j=parts.pop(0)
                c=geom['chunks'][j]
                f=frames[j]
                v=verts[c['base']:c['base']+5*(end-start+1)]
                assert np.all(v['c'][:,3]==11)
                T=f[4:6]+v['uv'].astype(float)*(f[6]/32767.)
                T[:,1]+=max(0.,f[7]-1.)
                uv.append([np.max(abs(T[:,1]-np.repeat(2*np.arange(start,end+1),5))),
                           np.max(abs(T[:,0]-np.outer(line[start:end+1,5],np.linspace(-1.,1.,5)).ravel()))])
                deck=f[:3]+v['p'].astype(float)*(f[3]/32767.)
                assert np.linalg.norm(deck[2]-line[start,:3])<.86
                if previous is not None:assert np.max(abs(previous-deck[:5]))<.005
                previous=deck[-5:]
                for k,edge,valid in ((a,deck[:5],start==a),(b,deck[-5:],end==b)):
                    if not valid:continue
                    # Read inserted edge vertices as well as the five source columns.
                    index=indices[c['first']:c['first']+c['count']]
                    active=verts[c['base']:c['base']+int(index.max())+1]
                    road=active[active['c'][:,3]==11]
                    coords=f[4:6]+road['uv'].astype(float)*(f[6]/32767.)
                    run=coords[:,1]+max(f[7]-1.,0.)
                    mask=abs(run-2*k)<.4
                    strip=road[mask][np.argsort(coords[mask,0])]
                    actual=f[:3]+strip['p'].astype(float)*(f[3]/32767.)
                    u=np.linalg.norm(actual[:,[0,2]]-actual[0,[0,2]],axis=1)
                    assert len(u)>=5 and np.all(np.diff(u)>0)
                    p=np.array([np.interp(np.linspace(0,u[-1],41),u,col) for col in actual.T]).T
                    err=p[:,1]-terrain(s,p[:,[0,2]])
                    stats.append((float(max(abs(err))),name,k*2,float(min(err)),float(max(err))))
    assert not parts
    data=np.array([a for a,*_ in stats])
    print('Bridge ends',len(data),'points per end',41,'over 8 cm',int((data>.08).sum()))
    print('Edge mismatch per end in mm, median / p95 / worst',np.round(np.percentile(data,[50,95,100])*1000.,2))
    print('Peak UV error in mm, along / across',np.round(np.max(uv,axis=0)*1000,3))
    for error,name,at,low,high in sorted(stats,reverse=True)[:8]:
        print(name,at,'m',round(low,4),round(high,4))
    return data

if __name__=="__main__":
    old,new=map(Survey,sys.argv[1:3])
    assert np.array_equal(old.mark,new.mark)
    assert np.array_equal(old.boxes,new.boxes)
    a,b=inspect(old),inspect(new)
    assert len(a)==len(b) and np.quantile(b,.95)<.08 and (b>.08).sum()<(a>.08).sum()
    print('Verified original stations, collision volumes and bridge joins')
