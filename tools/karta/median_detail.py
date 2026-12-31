"""Open only the six planned at-grade side-road connections in the A1 median."""
from math import atan2
import numpy as np
from scipy.spatial import cKDTree
from kit import Site, IRON, PAINT, CONCRETE, LAMP
from survey_detail import side

def interchanges(m):
    s=m.s
    m.revised=s.boxes.copy()
    m.indices=m.indices.copy()
    m.i[0]=m.indices
    cuts=[]
    medians=[(j,c) for j,c in enumerate(m.chunks[:len(m.frames)]) if c['reach']==2600 and c['count']==1800]
    for name,end,main,k,r,p in s.joins():
        if s.ways[main]['kind']!=0 or s.ways[name]['kind'] not in (2,3,4):continue
        road=s.lines[main]
        tree=cKDTree(road[:,[0,2]])
        q=s.boxes
        mask=(abs(q[:,3]-3.1)<.001)&(abs(q[:,4]-.45)<.001)&(abs(q[:,5]-.3)<.001)
        ids=np.flatnonzero(mask&(np.linalg.norm(q[:,:3]-p[:3],axis=1)<18.))
        d,n=tree.query(q[ids][:,[0,2]])
        lo,hi=min(n)-1,max(n)+2
        assert len(ids)>=5 and d.max()<.01 and hi-lo==3*len(ids)
        # Each of the five longitudinal faces is a strip with its own 2 m stations.
        seen=0
        for j,c in medians:
            if np.linalg.norm(c['centre']-p[:3])>92:continue
            v,P=m.part(j)
            if len(P)!=610: continue
            mid=(P[:122:2]+P[122:244:2])*.5
            delta,indices=tree.query(mid[:,[0,2]])
            if max(delta)>.02 or not np.all(np.diff(indices)==1): continue
            erase=(indices[:-1]>=lo)&(indices[:-1]<hi)
            sub=m.indices[c['first']:c['first']+1800].reshape(5,60,6)
            sub[:,erase,:]=0
            seen+=erase.sum()
        assert seen==hi-lo,(name,seen,hi-lo)
        # Reuse the exact collision slots for the shorter, sloping concrete noses.
        # All destructible and saved-world identifiers therefore remain stable.
        for station,sg,g in ((lo,1,ids[:len(ids)//2]),(hi,-1,ids[len(ids)//2:])):
            at=road[station]; yaw=-atan2(at[4],at[3])
            mesh=Site(*at[:3],yaw=yaw,reach=850.)
            def deck(x):return x*(road[station+sg*2,1]-at[1])/4.
            def high(x):return deck(x)+.82-.27*x/3.4
            for z in [-1,1]:
                for bottom,top,w0,w1 in ((-.04,.1,.31,.24),(.1,.82,.24,.11)):
                    a,b=0.,3.4
                    h=lambda x:high(x) if top>.2 else deck(x)+top
                    face=[(sg*a,deck(a)+bottom,w0*z),(sg*b,deck(b)+bottom,w0*z),(sg*b,h(b),w1*z),(sg*a,h(a),w1*z)]
                    mesh.quad(*(face if sg*z>0 else face[::-1]),CONCRETE,(1.1,1.08,1.04))
            top=[(0,.82,.11),(sg*3.4,high(3.4),.11),(sg*3.4,high(3.4),-.11),(0,.82,-.11)]
            mesh.quad(*(top if sg>0 else top[::-1]),CONCRETE,(1.2,1.16,1.1))
            for i,slot in enumerate(g):
                length=3.4/len(g); x=(i+.5)*length
                dx,dz=at[3:5]*x*sg
                m.revised[slot]=[at[0]+dx,at[1]+(high(x)+deck(x))*.5,at[2]+dz,length*.5+.015,(high(x)-deck(x))*.5,.28,yaw]
            y=high(3.4)
            mesh.box(3.36*sg,y-.28,0.,.11,.32,.265,PAINT,(.31,.32,.315))
            mesh.box(3.48*sg,y-.22,0.,.025,.19,.20,PAINT,(1.9,1.14,.08))
            mesh.box(3.515*sg,y-.23,0.,.013,.04,.17,IRON,(.18,.20,.23))
            mesh.box(3.32*sg,y+.21,0.,.038,.23,.035,IRON,(.59,.60,.58))
            mesh.box(3.32*sg,y+.44,0.,.08,.10,.09,LAMP,(.42,.18,.022))
            m.add(mesh)
        cuts.append((main,k,lo*2+3.5,hi*2-3.5))
    print('Clear widths between median noses',[(name,i,b-a) for name,i,a,b in cuts])
    return cuts

