"""Final karst pass over the packed survey. Never resample the driving line."""
import math
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
from survey_detail import terrain, side, unit, smooth
from kit import Site, ROCK, PAINT, IRON, PLANK

def ranges(src,out):
    # Keep the existing 64 m sampling budget and the seam with the close survey.
    # Flow along the downhill gradient, incise converging channels, and
    # suppress single-sample peaks from the reflected border.
    f=src.meta('land')['far']
    a=np.memmap(out/'land.bin',offset=f['heights'][0],mode='r+',dtype='<f4',shape=(f['h'],f['w']))
    z,x=np.indices(a.shape,dtype=float)
    edge=np.maximum(abs(x*f['step']+f['x0'])-10240.,abs(z*f['step']+f['z0'])-8192.)
    envelope=smooth(90.,960.,edge)*smooth(24.,260.,a)
    rng=np.random.default_rng(131)
    def noise(r):
        q=gaussian_filter(rng.standard_normal(a.shape),r)
        return q/q.std()
    field=gaussian_filter(a,1.4)
    dz,dx=np.gradient(field)
    slope=np.hypot(dx,dz)
    s=np.maximum(slope,12.)
    # Erode the same branch down several hundred metres, with no new
    # vertices, draw commands or per-fragment iterations.
    ridged=abs(noise(2.6)+.24*noise(.87))
    ravine=np.exp(-2.8*ridged)
    for i in range(5):
        ravine=.41*ravine+.59*map_coordinates(ravine,[z+dz/s,x+dx/s],order=1,mode='nearest')
    lift=14.*noise(3.4)+7.*noise(1.2)-92.*ravine+17.
    shaped=.58*(gaussian_filter(a,.85)-a)+lift*smooth(2.,41.,slope)
    before=a.copy()
    a[:]=a+envelope*shaped
    assert np.array_equal(before[edge<=90],a[edge<=90]) and np.isfinite(a).all()
    print('Ranges changed samples',np.sum(a!=before),'peak delta',abs(a-before).max())
    a.flush()

def escarpments(s,roads):
    changes=[]
    # Shoulder protection includes intersecting roads and those below a deck.
    for road,a,b,pad,scale in [('bol',650,1050,100,3.9),('d8a',4840,5110,73,2.35),
                               ('t_torre',1360,1625,48,1.45),('jure',225,422,55,1.75)]:
        q=s.lines[road][a:b]
        lo=np.floor((q[:,[0,2]].min(0)-s.origin-pad)/2).astype(int)
        hi=np.ceil((q[:,[0,2]].max(0)-s.origin+pad)/2).astype(int)
        ij=np.stack(np.meshgrid(*[np.arange(a,b) for a,b in zip(lo,hi)]),-1)
        p=s.origin+ij*2.
        y=terrain(s,p)
        near,idx=roads.query(p)
        edge=near-s.mark[idx,5]
        dist=cKDTree(q[:,[0,2]]).query(p)[0]
        low=gaussian_filter(y,scale)
        dz,dx=np.gradient(low,2.)
        weight=smooth(3.4,9.,edge)*smooth(pad-11,pad*.55,dist)*smooth(.26,.82,np.hypot(dx,dz)+abs(low-y)*.32)
        x,z=p[...,0],p[...,1]
        # Dissolution joints dip inland. Their displacement dies away at
        # the foot of the cut, around gentle meadows and near every road.
        joint=np.sin(.22*x+.14*z+.68*np.sin(.12*z)+low*.046)
        bed=np.tanh(1.62*np.sin(low*.81+.18*z-.11*x+joint*.44))
        delta=weight*((low-y)*.93+.28*bed+.32*joint-.48*np.exp(-7.*abs(joint)))
        mask=abs(delta)>.012
        changes.append((ij[mask],(y+delta)[mask]))
        print('Escarpment',road,len(ij[mask]),'min distance outside road',round(edge[mask].min(),2))
    return changes

def ribs(s,m,roads):
    # Groups of rounded, tilted stratified limestone blocks with a solid
    # core. Discard roots close to any road or already built over.
    rng=np.random.default_rng(15621)
    blocks=cKDTree(s.boxes[:,[0,2]])
    count=0
    for road,a,b in [('bol',645,1060),('d8a',4820,5100),('t_torre',1340,1635),('jure',220,430),
                     ('l_vento_a',28,440),('alta',100,600)]:
        if road not in s.lines:continue
        path=s.lines[road]
        for k in range(a,min(len(path),b),17):
            mesh=Site(*path[k,:3],reach=395.)
            for i in range(k,min(k+17,b,len(path)),3):
                for sign in (-1.,1.):
                    q=path[i]
                    if rng.random()<.23:continue
                    u=q[3:5]; n=sign*side(u)
                    base=q[[0,2]]+n*(q[5]+rng.uniform(2.8,9.5))
                    y=terrain(s,base)
                    steep=(terrain(s,base+n*2)-terrain(s,base-n*2))/4
                    if abs(steep)<.43 or abs(y-q[1])>16 or y<2:continue
                    for j in range(rng.integers(2,5)):
                        centre=base+u*rng.uniform(-2.1,2.1)+n*rng.uniform(-1.1,1.1)
                        d,w=roads.query(centre)
                        size=rng.uniform(.69,1.60)*(1.48 if road=='bol' else 1.)
                        if d-s.mark[w,5]<size*1.5+.9 or blocks.query(centre)[0]<size+1.3:continue
                        foot=terrain(s,centre)
                        h=size*rng.uniform(.59,1.42)
                        pos=np.array([centre[0],foot,centre[1]])
                        yaw=-math.atan2(u[1],u[0])+rng.uniform(-.39,.39)
                        tint=rng.uniform(.77,1.1)*np.array([1.02,1.,.95])
                        # Common bedding, fractured perimeter, rounded crown.
                        theta=np.arange(9)*(math.pi/4)+.18
                        rim=rng.uniform(.82,1.15,8);rim=np.r_[rim,rim[0]]
                        rings=[]
                        for height,radius in [(-1.65,.82),(.19,1.),(.74,.82),(.93,.48),(1.,.001)]:
                            x=np.cos(theta)*radius*rim*size
                            z=np.sin(theta)*radius*rim*.65*size
                            poly=np.stack([x, h*height+.19*x+.08*z, z+height*.15*size],1)
                            c,t=np.cos(yaw),np.sin(yaw)
                            rings.append(pos-mesh.o+poly@np.array([[c,0,-t],[0,1,0],[t,0,c]]))
                        for l,r in zip(rings,rings[1:]):
                            for ix in range(8):
                                mesh.quad(l[ix],r[ix],r[ix+1],l[ix+1],ROCK,tint)
                        m.fixed_walls.append([pos[0],foot-.07*h,pos[2],.70*size,.85*h,.445*size,yaw])
                        count+=1
            m.add(mesh)
    print('Solid karst blocks',count)

def glasshouses(s,m,roads,root):
    # Place polytunnels inside actual field cells, clear of roads, houses,
    # olives and vineyards. Keep the end hoop and ridge vent at a distance.
    import json
    tex=json.loads((root/'maps.json').read_text())['give']
    assert (tex['w'],tex['h'])==(5120,4096)
    data=np.memmap(root/'maps.bin',mode='r',offset=tex['data'][0],dtype='u1',shape=(4096,5120,4))
    rng=np.random.default_rng(283)
    along=np.array([.9130889,.4077605]); across=side(along)
    blocks=cKDTree(s.boxes[:,[0,2]])
    total=0
    for j in range(-336,337):
        length=84+12*((j*7)%6)
        for i in range(-101,102):
            p=along*((i+.5)*length-(j*37)%91)+across*((j+.5)*34)
            x,z=((p-s.origin)/4).astype(int)
            if not(10<x<5110 and 10<z<4086) or data[z,x,2]!=2: continue
            if rng.random()>.18 or min(roads.query(p)[0],blocks.query(p)[0])<29:continue
            y=terrain(s,p+np.array([a*along+b*across for a in [-10,0,10] for b in [-10,0,10]]))
            if np.ptp(y)>1.32 or y.min()<1.2 or y.max()>430:continue
            yaw=-math.atan2(along[1],along[0])
            site=Site(p[0],y.min()-.16,p[1],yaw,reach=2450.)
            for dz in [-7.,0.,7.]:
                # Vaulted film with seam shadows under the steel hoops.
                arch=[(2.76*math.cos(t),1.63+2.12*math.sin(t)) for t in np.linspace(0,math.pi,9)]
                arch=[(2.76,0.),*arch,(-2.76,0.)]
                for k,((a,b),(c,d)) in enumerate(zip(arch,arch[1:])):
                    site.quad((-10,b,dz+a),(10,b,dz+a),(10,d,dz+c),(-10,d,dz+c),PAINT,(.87,.94,.94))
                for end in (-10,10):
                    for (a,b),(c,d) in zip(arch[1:-2],arch[2:-1]):
                        pts=[(end,0.,dz+a),(end,b,dz+a),(end,d,dz+c),(end,0.,dz+c)]
                        site.quad(*(pts if end>0 else pts[::-1]),PAINT,(.68,.79,.78))
                    site.box(end,1.13,dz,.034,1.13,1.,PLANK,(.62,.76,.75))
                for x0 in np.linspace(-10,10,9):
                    site.tube([(x0,b,dz+a) for a,b in arch],.044,IRON,5,(.80,.85,.84))
                pos=p+across*dz
                m.fixed_walls.append([pos[0],site.o[1]+1.57,pos[1],10.,1.64,2.62,yaw])
                total+=1
            m.add(site)
    print('Glasshouses',total)

