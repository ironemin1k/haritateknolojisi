"""Ljubačka vrata. Local D106 cut and fill on the collidable two-metre terrain.
Dress the exposed bank using joined bedding planes and inset collision cores.
"""
import numpy as np
from scipy.spatial import cKDTree
from survey_detail import terrain, side, smooth
from hill_roads import write_ground
from bedding import cliff

def banks(s,out,origin,f,base,level):
    # Retain the navigation channel, the unmodified width of the causeway
    # beyond the transition and the founding levels beneath the arch.
    ij=np.stack(np.meshgrid(np.arange(-100,101),np.arange(-100,101)),-1)
    ij+=np.floor((origin-s.origin)/2.).astype(int)
    p=s.origin+2.*ij
    x=(p-origin)@f
    z=(p-origin)@side(f)
    h=terrain(s,p)
    d,w=abs(x),abs(z)
    reach=smooth(86.,100.,d)*smooth(202.,160.,d)*smooth(66.,38.,w)
    # Terrestrial spurs narrow towards the channel, with asymmetric gullies
    # either side. Keep their axes independent of the embankment slope.
    relief=np.zeros_like(d)
    for a,b,width,depth,rise,skew in (
            (-116.,-18.,26.,10.,6.8,-.63),(-146.,-39.,23.,13.,5.3,-.44),
            (-139.,14.,37.,13.,8.6,.35),(-119.,29.,16.,9.,3.9,-.55),
            (120.,-24.,29.,12.,9.2,.26),(159.,-16.,19.,9.,3.8,.26),
            (141.,37.,31.,17.,9.2,.45),(105.,14.,13.,12.,4.2,-.17)):
        u,v=x-a,z-b-skew*(x-a)
        relief+=rise*np.maximum(0.,1.-(u/width)**2-(v/depth)**2)**1.3
    # Broad bedding ledges, separated by softer seams.
    q=.21*x+.34*z+.74*np.sin(z*.29)+.51*np.cos(.13*x)
    ribs=1.65*np.tanh(1.33*np.sin(q))+.68*np.sin(1.91*q-.21*x)+.38*np.cos(x*.9-z*.59)
    lifted=h+reach*smooth(4.,12.,w)*(relief+ribs)
    top=base+level(x)
    # Backfill immediately behind the mainland and island end walls.
    start=np.where(x<0.,128.15,151.45)
    embankment=top-1.12-.78*np.maximum(w-4.68,0.)+ribs*smooth(6.,14.,w)
    ramp=smooth(start-3.,start+2.,d)*smooth(195.,169.,d)*smooth(29.,14.,w)
    lifted+=ramp*np.maximum(0.,embankment-lifted)
    lifted=np.minimum(lifted,top-1.05)
    mask=(d>85.)&(d<202.)&(w<66.)&(abs(lifted-h)>.006)
    # Never stamp a neighbouring road or an unrelated hillside.
    assert np.max(abs(lifted[mask]-h[mask]))<16.
    print('D106 backfill and fractured shore, modified samples',mask.sum(),
          'highest rise %.3f m'%(lifted-h)[mask].max())
    write_ground(s,out,[(ij[mask],lifted[mask])])

def outcrops(m,origin,f,yaw):
    s=m.s
    roads=cKDTree(s.mark[:,[0,2]])
    random=np.random.default_rng(133071)
    first=len(m.chunks)
    begin=len(m.fixed_walls)
    # Separate exposed ribs reach into the water, then climb the spurs.
    for i,(x,z) in enumerate([(-97.,-8.),(-102.,-13.),(-110.,-18.),(-116.,-21.),
            (-129.,-15.),(-144.,-11.),(-119.,10.),(-136.,13.),(-157.,15.),
            (94.,9.),(99.,12.),(113.,14.),(115.,25.),(128.,18.),(136.,11.),
            (101.,-9.),(109.,-17.),(119.,-13.),(128.,-20.),(146.,-10.),(150.,-24.)]):
        cores=[]
        for k in range(5):
            a=random.uniform(1.19,2.10)
            b=random.uniform(.76,1.59)
            along=(k-2)*1.82
            u=x+along
            v=np.sign(z)*max(7.92,abs(z)+.32*along+random.uniform(-1.08,1.08))
            centre=origin+u*f+v*side(f)
            y=terrain(s,centre)
            if y<-.72 or y>30.:continue
            cores.append([centre[0],y,centre[1],a,random.uniform(1.19,2.48),b,yaw+random.uniform(-.83,.43)])
        if not cores:continue
        mesh=cliff(s,np.array(cores),i,193200+i*10,roads)
        mesh.reach=770.
        m.add(mesh)
        frame=m.f[-1]
        p=frame[:3]+m.v[-1]['p']*(frame[3]/32767.)
        for x0,y,z0,a,h,b,angle in cores:
            c,t=np.cos(angle),np.sin(angle)
            dx=(p[:,0]-x0)*c-(p[:,2]-z0)*t
            dz=(p[:,0]-x0)*t+(p[:,2]-z0)*c
            ceiling=p[(abs(dx)<a*.6)&(abs(dz)<b*.6),1]
            if not len(ceiling):continue
            cap=min(y+h*.71,float(np.quantile(ceiling,.83)))
            toe=y-h*.95
            if cap>y+.15:
                m.fixed_walls.append([x0,(cap+toe)*.5,z0,a*.69,(cap-toe)*.5,b*.7,angle])
    print('Coast outcrops',len(m.chunks)-first,'groups',len(m.fixed_walls)-begin,'collision cores')
    return [first,len(m.chunks)-first,len(s.boxes)+begin,len(m.fixed_walls)-begin]
