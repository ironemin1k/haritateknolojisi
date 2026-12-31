"""Match the portal to the actual first ring of the packed curved tunnel.
Keep the original stone front and its retaining wings and collision shapes."""
import numpy as np
from kit import Site, BLOCK, IRON, PAINT, LAMP, CONCRETE
from survey_detail import side, unit
from math import atan2

WALL, VAULT, WALK = 27,28,29

def panel(mesh, corners, facing, layer, tint):
    pts=np.array(corners)
    if np.dot(np.cross(pts[1]-pts[0],pts[-1]-pts[0]),facing)<0:
        pts=pts[::-1]
    if len(pts)==3:
        pts=pts[[0,1,2,2]]
        normal=unit(np.cross(pts[1]-pts[0],pts[2]-pts[0]))
        mesh.add(pts,normal,[[0.,0.],[1.,0.],[1.,1.],[1.,1.]],[0,1,2],layer,tint)
    else:
        mesh.quad(*pts,layer,tint)

def mouth(m,index,lip):
    entry=m.chunks[index]
    verts,wp=m.part(index)
    # The old 12-sided sleeve was straight, overlapping the 14-sided bore.
    # Its last 612 indices also included the upright liner and the old voussoirs.
    assert entry['count'] in (876,948,1020)
    entry['count']-=612
    ring=wp[[1]+[i*4 for i in range(12)]]
    centre=(ring[0]+ring[-1])*.5
    east=unit(ring[0]-ring[-1])
    forward=np.array([-east[2],0.,east[0]])
    body=lip if np.dot(lip[0]-lip[-1],east)>0 else lip[::-1]
    origin=centre.copy()
    mesh=Site(*origin,reach=3600.)
    a=ring-origin; b=body-origin
    stone=(1.08,1.035,.96)
    pale=(1.32,1.26,1.14)
    crown=(.68,.66,.61)
    # A zipper with the exact boundary edges on both sides: there are no
    # hanging vertices or coplanar cylinders, even on a banked entry.
    i=j=0
    while i<12 or j<14:
        if (i+1)*14 <= (j+1)*12 and i<12:
            tri=[a[i],b[j],a[i+1]];i+=1
        else:
            tri=[a[i],b[j],b[j+1]];j+=1
        panel(mesh,tri,-np.mean(tri,axis=0),CONCRETE,crown)
    down=np.array([0.,-4.2,0.])
    for k in (0,-1):
        panel(mesh,[a[k],a[k]+down,b[k]+down,b[k]],-a[k],BLOCK,stone)
    # Wedge-shaped cut limestone, with narrow recessed reveals and a proud keystone.
    radial=unit(a)
    for k in range(12):
        x,y=a[k:k+2]; u,v=radial[k:k+2]
        A=x*.006+y*.994; B=x*.994+y*.006
        wide=.48 if k in (5,6) else .395
        outerA=A+wide*v;outerB=B+wide*u
        face=forward*(.21 if k in (5,6) else .155)
        tint=tuple(np.array(pale)*(.925+.035*(k*7%4)))
        panel(mesh,[B+face,A+face,outerA+face,outerB+face],forward,BLOCK,tint)
        for start,end,normal in ((A,B,-u-v),(outerA,outerB,u+v),(A,outerA,A-B),(B,outerB,B-A)):
            panel(mesh,[start,end,end+face,start+face],normal,BLOCK,stone)
    # The square footing carries the arch down to the maintenance ledge.
    for k,sg in ((0,1),(-1,-1)):
        axis=east*sg
        for j in range(6):
            top=a[k]+[0.,-.56*j,0.]
            lower=top-[0.,.549,0.]
            F=forward*.16
            panel(mesh,[top+F,lower+F,lower+axis*.4+F,top+axis*.4+F],forward,BLOCK,pale)
            panel(mesh,[top,lower,lower+F,top+F],-axis,BLOCK,stone)
            panel(mesh,[top+axis*.4,lower+axis*.4,lower+F+axis*.4,top+F+axis*.4],axis,BLOCK,stone)
    m.add(mesh)

def tube(m,chunk,road,first,last,begin,end):
    v,p=m.part(chunk)
    n=end-begin+1
    extra=int(begin==first)+int(end==last)
    i=5*n+40+extra*50
    assert np.all(v['c'][:5*n,3]==11) and np.all(v['c'][i:i+n*15,3]<11)
    arch=p[i:i+15*n].reshape(n,15,3)
    v['c'][i:i+15*n,3]=VAULT
    i+=n*15
    assert np.all(v['c'][i:i+n*12,3]==BLOCK)
    v['c'][i:i+4*n,3]=WALL
    v['c'][i+4*n:i+12*n,3]=WALK
    services(m,road,first,last,begin,end)
    return arch[0],arch[-1]

def services(m,road,first,last,begin,end):
    n=end-begin+1
    # Cable runs track every road section. Supports, reflectors and safety
    # cabinets sit on the service walk outside the vehicle envelope.
    near=Site(*road[begin,:3],reach=385.)
    q=road[begin:end+1]
    X=q[:,:3]-near.o
    U=np.column_stack([-q[:,4],np.zeros(n),q[:,3]])
    Y=np.array([0.,1.,0.])
    for sg in (-1,1):
        bottom=X+U*(sg*(q[:,5]+1.05))[:,None]
        for h,depth,r,tint in [(1.78,.064,.046,(.46,.46,.43)),(1.91,.065,.029,(.65,.63,.59))]:
            inner=bottom+Y*h-U*sg*depth
            for w in range(n-1):
                a=inner[w];b=inner[w+1]
                panel(near,[a,b,b+Y*r,a+Y*r],-sg*U[w],IRON,tint)
                panel(near,[a,b,b+U[w+1]*sg*depth,a+U[w]*sg*depth],-Y,IRON,tint)
        for k in range(n-1):
            d=begin+k-first
            turn=-atan2(q[k,4],q[k,3])
            def box(y,offset,sz,layer,tint):
                near.box(*(bottom[k]-U[k]*offset*sg+Y*y),*sz,layer,tint,turn=turn)
            if d%4==1:box(1.87,.074,(.034,.145,.03),IRON,(1.35,1.29,1.18))
            if d%6==3:
                box(.69,.059,(.12,.15,.06),IRON,(.3,.32,.35))
                box(.69,.125,(.047,.104,.012),LAMP,(.25,.12,.018) if sg>0 else (.1,.15,.15))
            if d%34==18 and last-begin-k>6 and sg>0:
                box(1.04,.145,(.44,.62,.15),IRON,(.46,.43,.4))
                box(1.04,.31,(.39,.56,.028),PAINT,(1.68,.12,.055))
                box(1.33,.348,(.19,.14,.012),PAINT,(1.8,1.72,1.66))
                box(1.08,.362,(.034,.18,.018),IRON,(1.25,1.23,1.19))
    m.add(near)

def tunnels(m):
    s=m.s
    cs=m.chunks
    candidates=[i for i,c in enumerate(cs[:-1]) if c['reach']==3600. and c['count'] in (876,948,1020)
                and cs[i+1]['reach']==3600. and cs[i+1]['count'] in (876,948,1020) and cs[i-1]['reach']==900.]
    total=0
    for name,r in s.ways.items():
        for kind,a,b in r['spans']:
            if not kind:continue
            line=s.lines[name]
            port=min(candidates,key=lambda j:np.linalg.norm(np.array(cs[j]['centre'])-line[a,:3]))
            assert np.linalg.norm(np.array(cs[port]['centre'])-line[a,:3])<18.,(name,a,port)
            candidates.remove(port)
            parts=list(range(a,b,40))
            for j,start in enumerate(parts):
                chunk=port-len(parts)+j
                assert cs[chunk]['reach']==900.
                left,right=tube(m,chunk,line,a,b,start,min(start+40,b))
                from deck_detail import rebase
                v,_=m.part(chunk)
                n=min(start+40,b)-start+1
                rebase(m,chunk,v,n,2*start,list(s.ways).index(name),line[start:start+n],np.full(n,31))
                if j==0:mouth(m,port,left)
                if j==len(parts)-1:mouth(m,port+1,right)
            total+=1
    print('Tunnels re-lined',total,'mouths',total*2)

