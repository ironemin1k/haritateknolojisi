"""Compare the drawn deck with the terrain at 41 points per landing.
Pass one packed survey to inspect it, or two to compare a landing repair.
Use --lanes to require corrected Pag lane coordinates on a finished pack.
"""
import argparse
import sys
import numpy as np
from survey_detail import Survey,terrain,smooth

def inspect(s, verify_lanes=False):
    geom=s.sites
    verts=s.view('sites',geom['vertices'],np.dtype([('p','<i2',3),('uv','<i2',2),('n','i1',2),('c','u1',4)]))
    frames=s.view('sites',geom['frames'],'<f4').reshape(-1,8)
    indices=s.view('sites',geom['indices'],'<u2')
    parts=[i for i,c in enumerate(geom['chunks']) if c['reach'] in (5200.,9000.) and verts['c'][c['base'],3]==11]
    stats=[]
    uv=[]
    widened=set(s.sites['pagStructure']['deck']) if verify_lanes else set()
    checked=set()
    for owner,(name,w) in enumerate(s.ways.items()):
        line=s.lines[name]
        sample=2.*np.arange(len(line))
        for bore,lo,hi in w['spans']:
            if bore:continue
            a,b=max(0,lo-1),min(len(line)-1,hi+1)
            # Pag kept the same deck rows when the survey gained 14
            # stations. Reconstruct their distances from the original grid
            # so the longitudinal UV check is independent of the packed UVs.
            bend=s.sites.get('pagBend') if name=='pag' else None
            if bend and a<bend['crown']<b:
                extra=bend['extra']
                crown=2.*(bend['crown']-extra)
                run=2.*np.arange(a,b-extra+1)
                run+=2.*extra*(1.-smooth(153.,400.,crown-run))
            else:
                run=2.*np.arange(a,b+1)
            previous=None
            for start in range(0,len(run)-1,48):
                stations=run[start:start+49]
                j=parts.pop(0)
                c=geom['chunks'][j]
                f=frames[j]
                v=verts[c['base']:c['base']+5*len(stations)]
                assert np.all(v['c'][:,3]==11)
                if s.sites.get('streetDetail'):
                    assert np.all(v['c'][:,2]==128+owner), (name,j)
                T=f[4:6]+v['uv'].astype(float)*(f[6]/32767.)
                T[:,1]+=max(0.,f[7]-1.)
                width=np.interp(stations,sample,line[:,5])
                across=np.outer(width,np.linspace(-1.,1.,5))
                uv.append([np.max(abs(T[:,1]-np.repeat(stations,5))),
                           np.max(abs(T[:,0]-across.ravel()))])
                deck=f[:3]+v['p'].astype(float)*(f[3]/32767.)
                centre=np.stack([np.interp(stations,sample,col) for col in line[:,:3].T],axis=1)
                assert np.linalg.norm(deck[2::5]-centre,axis=1).max()<.86,(name,j)
                if j in widened:
                    # Check the independently decoded mesh as well as the
                    # survey. Colour.r stores half-width in 5 cm increments.
                    xz=deck[:,[0,2]].reshape(-1,5,2)
                    distance=np.linalg.norm(xz-xz[:,2:3],axis=2)
                    assert name=='pag' and max(uv[-1])<.002,(name,j,uv[-1])
                    assert np.max(abs(distance-abs(across)))<.005,j
                    coded=v['c'][:,0].reshape(-1,5)/20.
                    assert np.max(abs(coded-width[:,None]))<.0251,j
                    checked.add(j)
                if previous is not None:assert np.max(abs(previous-deck[:5]))<.005
                previous=deck[-5:]
                for k,valid in ((a,start==0),(b,start+len(stations)==len(run))):
                    if not valid:continue
                    # Read inserted edge vertices as well as the five source columns.
                    index=indices[c['first']:c['first']+c['count']]
                    active=verts[c['base']:c['base']+int(index.max())+1]
                    road=active[active['c'][:,3]==11]
                    coords=f[4:6]+road['uv'].astype(float)*(f[6]/32767.)
                    mask=abs(coords[:,1]+max(f[7]-1.,0.)-2*k)<.4
                    strip=road[mask][np.argsort(coords[mask,0])]
                    actual=f[:3]+strip['p'].astype(float)*(f[3]/32767.)
                    u=np.linalg.norm(actual[:,[0,2]]-actual[0,[0,2]],axis=1)
                    assert len(u)>=5 and np.all(np.diff(u)>0)
                    p=np.array([np.interp(np.linspace(0,u[-1],41),u,col) for col in actual.T]).T
                    err=p[:,1]-terrain(s,p[:,[0,2]])
                    stats.append((float(max(abs(err))),name,k*2,float(min(err)),float(max(err))))
    assert not parts
    if verify_lanes:
        assert checked and checked==widened, (checked,widened)
        print('Verified widened D106 deck chunks',len(checked))
    data=np.array([a for a,*_ in stats])
    print('Bridge ends',len(data),'points per end',41,'over 8 cm',int((data>.08).sum()))
    print('Edge mismatch per end in mm, median / p95 / worst',np.round(np.percentile(data,[50,95,100])*1000.,2))
    print('Peak UV error in mm, along / across',np.round(np.max(uv,axis=0)*1000,3))
    for error,name,at,low,high in sorted(stats,reverse=True)[:8]:
        print(name,at,'m',round(low,4),round(high,4))
    return data

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('after',nargs='?')
    parser.add_argument('--lanes',action='store_true')
    args=parser.parse_args()
    old=Survey(args.source)
    if args.after is None:
        inspect(old, args.lanes)
        sys.exit(0)
    new=Survey(args.after)
    assert np.array_equal(old.mark,new.mark)
    assert np.array_equal(old.boxes,new.boxes)
    a,b=inspect(old),inspect(new,args.lanes)
    assert len(a)==len(b) and np.quantile(b,.95)<.08 and (b>.08).sum()<(a>.08).sum()
    print('Verified original stations, collision volumes and bridge joins')
