"""Turning space at five unconnected road ends. Run after dalmatina, before portal_finish.
Keep survey lines, race distances, collider IDs and the old stage surfaces intact.
"""
from pathlib import Path
import os,sys
if __name__=='__main__': os.environ.setdefault('NUMBA_NUM_THREADS','1')
import numpy as np
from hill_roads import footprint, write_ground, road_masks, forests
from survey_detail import Survey, Masonry, terrain, unit, side, smooth
from store import Pack
from kit import Site, IRON, BLOCK, DRY, PLANK, ROCK

class End:
    def __init__(self,s,name,direction):
        self.s=s
        self.name=name
        self.line=s.lines[name][::-direction]
        assert not s.ways[name]['joins'][(direction+1)//2]
        self.d=direction
        p=self.line[0]
        self.t=unit(p[3:5])*direction
        self.u=side(self.t)
        self.o=p[[0,2]]
        self.y=p[1]

    def point(self,u,t):
        return self.o+self.u*u+self.t*t

    def pad(self,u,t,w):
        a=np.tile(self.line[0],(len(t),1))
        a[:,[0,2]]=self.o+np.outer(t,self.t)+np.outer(u,self.u)
        a[:,5]=w
        a[:,6:8]=0.
        return a

def grade(e):
    ij,p=footprint(e.s,e.line[:1],28.)
    t=(p-e.o)@e.t
    u=(p-e.o)@e.u
    h=terrain(e.s,p)
    if e.name=='a1a':
        # Carry the last grade around the painted return. Roll the
        # crown away from the island and drain behind the parapet.
        w=smooth(-1.,1.7,t)*smooth(19.,13.1,np.hypot(u,t))
        top=e.y+.024*t-.00095*t*t-.00019*u*u
    else:
        # Excavate a bench into the uphill side. Preserve every 2 m
        # triangle touched by the original stage, including both verges.
        left=-11.7+smooth(6.1,1.9,t)*6.7
        right=7.75-smooth(6.,2.,t)*3.4
        w=smooth(1.4,3.7,t)*smooth(25.,19.2,t)
        w*=smooth(left-4.,left,u)*smooth(right+4.,right,u)
        edge=np.linalg.norm(np.maximum(0.,np.stack([-t,abs(u)-2.72],1)),axis=1)
        w[(t<2.84)&(edge<2.84)]=0.
        top=e.y+.019*t+.012*u
    keep=abs(w*(top-h))>.0005
    return ij[keep],(h+w*(top-h))[keep]

def gravel(s,out,pad):
    # This is a gravel pull-off in the terrain material atlas, not a
    # navigable extension of the timed stage. Never add a route station.
    cells=s.view('roads',s.net['cells'],'<u4').copy()
    seg=s.view('roads',s.net['segments'],'<f4').reshape(-1,12)
    owner=list(s.ways).index('t_levante')
    a,b=pad
    row=np.array([a[0],a[2],b[0],b[2],a[1],b[1],a[5],b[5],
                  2.*(len(s.lines['t_levante'])-1),5+64*owner,0.,0.],dtype='<f4')
    points=pad[:,[0,2]]-s.origin
    margin=max(pad[:,5])+3.
    x,z=np.floor((points.min(0)-margin)/s.net['cell']).astype(int)
    u,v=np.floor((points.max(0)+margin)/s.net['cell']).astype(int)
    first=len(seg)
    parts=[seg]
    for j in range(z,v+1):
        for i in range(x,u+1):
            cell=j*s.net['cw']+i
            code=int(cells[cell])
            base=(code>>8)&0x7fffff
            batch=np.vstack([seg[base:base+(code&255)],row])
            assert first<0x800000 and len(batch)<256
            cells[cell]=(code&0x80000000)|(first<<8)|len(batch)
            first+=len(batch)
            parts.append(batch)
    pack=Pack(out,'roads')
    pack.db=dict(s.net)
    pack.db.update(line=pack.put(s.mark),cells=pack.put(cells),segments=pack.put(np.vstack(parts)))
    pack.close()
    road_masks(s,out,s.src,{'levante_bay':(pad,0)})

WHITE=(1.65,1.62,1.52)
RED=(1.44,.043,.016)
BLUE=(.019,.13,.59)
STEEL=(.48,.52,.51)
REFLECT=33

def face(site,points,z,tint):
    # Convex symbols on an enamel plate. Front faces the approaching driver.
    site.add([(x,y,z) for x,y in points],[0,0,1],points,
             [(0,i,i+1) for i in range(1,len(points)-1)],REFLECT,tint)

def rectangle(site,x,y,w,h,z,tint):
    face(site,[(x-w,y-h),(x+w,y-h),(x+w,y+h),(x-w,y+h)],z,tint)

def plate(m,p,y,axis,hw,hh):
    sign=Site(p[0],y,p[1],np.arctan2(-axis[1],axis[0]),reach=475.)
    sign.box(0,0,0,hw,hh,.036,IRON,STEEL)
    for r in [-.61,.61]:
        sign.box(0,hh*r,-.05,hw*.92,.024,.021,IRON,(.88,.91,.94))
    rectangle(sign,0,0,hw-.012,hh-.012,.04,WHITE)
    return sign

def warning(m,e,metres,turn=False):
    a=e.line[metres//2]
    axis=side(e.d*unit(a[3:5]))
    big=e.name=='a1a'
    p=a[[0,2]]+axis*(a[5]+(1.97 if big else 1.12))
    ground=float(terrain(e.s,p))
    radius=.73 if big else .48 if e.name!='t_levante' else .38
    height=max(ground+radius+1.42,a[1]+radius+1.62)
    sign=plate(m,p,height,axis,radius,radius)
    h=height-ground
    sign.tube([(0,-h-.3,-.11),(0,radius*.85,-.11)],.057 if big else .042,IRON,8,STEEL)
    sign.box(0,-h-.15,-.11,.153,.24,.153,BLOCK,(.86,.85,.82))
    r=radius-.055
    rectangle(sign,0,0,r,r,.047,BLUE)
    if turn:
        # U-shaped arrow, with a continuous arc tangential to both stems.
        for a,b in zip(np.linspace(0,np.pi,19),np.linspace(0,np.pi,19)[1:]):
            face(sign,[(r*d*np.cos(z),r*(.17+d*np.sin(z)))
                       for d,z in ((.30,a),(.53,a),(.53,b),(.30,b))],.057,WHITE)
        rectangle(sign,r*.415,-r*.26,r*.115,r*.43,.057,WHITE)
        rectangle(sign,-r*.415,-r*.055,r*.115,r*.225,.057,WHITE)
        face(sign,[(-r*.78,-r*.26),(-r*.415,-r*.775),(-r*.05,-r*.26)],.062,WHITE)
    else:
        rectangle(sign,0,-.06*r,.13*r,.66*r,.056,WHITE)
        rectangle(sign,0,.51*r,.64*r,.265*r,.057,WHITE)
        rectangle(sign,0,.51*r,.564*r,.19*r,.065,RED)
    m.add(sign)
    post=p-.11*side(axis)
    m.fixed_walls.append([post[0],ground+.67,post[1],.076,.76,.076,sign.yaw])

def wall(m,e,points,material,tint,high,depth=.25,retaining=False):
    # One mitred cross section at each survey vertex. The paired coping
    # and skirt share the exact corner even on the highway's large arc.
    p=np.array([e.point(*x) for x in points])
    ground=terrain(e.s,p)
    tangent=unit(np.diff(p,axis=0))
    inward=side(tangent)
    n=unit(np.vstack([inward[0],inward[:-1]+inward[1:],inward[-1]]))
    n/=np.maximum(.5,np.sum(n*np.vstack([inward,inward[-1]]),axis=1))[:,None]
    length=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    y=e.y+np.array([.019*t+.012*u for u,t in points]) if e.name=='t_levante' else ground
    if e.name in ('d8a','d8f','motovun'):
        y=np.clip(ground,e.y-.125,e.y+.095)
    top=y+high
    base=np.minimum(y,ground)-.56
    if retaining:
        base=np.minimum(base,terrain(e.s,p-n*(depth+1.25))-.24)
    anchor=np.array([p[0,0],y[0],p[0,1]])
    site=Site(*anchor,reach=870.)
    near=Site(*anchor,reach=265.)
    def line(offset,height):
        pt=p+offset*n
        return np.column_stack([pt[:,0],height,pt[:,1]])-anchor
    cap=(1.15,1.09,.99) if material==BLOCK else (.98,.97,.86)
    # Clockwise around the section, starting at the foot of the inner face.
    profile=[(depth,base,material,tint),(depth,top-.13,BLOCK,(.49,.46,.42)),
             (depth+.047,top-.13,BLOCK,cap),(depth+.047,top-.025,BLOCK,cap),
             (depth+.021,top,BLOCK,cap),(-depth-.021,top,BLOCK,cap),
             (-depth-.047,top-.025,BLOCK,cap),(-depth-.047,top-.13,BLOCK,(.54,.51,.46)),
             (-depth,top-.13,material,tint),(-depth,base,None,None)]
    strips=[line(x,h) for x,h,mat,tone in profile]
    for j,(off,h,mat,tone) in enumerate(profile[:-1]):
        a,b=strips[j:j+2]
        for k in range(len(p)-1):
            site.quad(a[k],a[k+1],b[k+1],b[k],mat,tone,uv=(length[k]/(2.6 if mat==BLOCK else 2.1),0.))
    for k in (0,-1):
        for a,b,c,d in [(0,1,8,9),(2,3,6,7),(3,4,5,6)]:
            v=[strips[z][k] for z in (a,b,c,d)]
            site.quad(*(v if k==0 else v[::-1]),BLOCK,cap)
    for i,axis in enumerate(tangent):
        yaw=np.arctan2(-axis[1],axis[0])
        centre=.5*(p[i]+p[i+1])
        lo=min(y[i:i+2])-.3
        hi=max(top[i:i+2])
        m.fixed_walls.append([centre[0],(lo+hi)*.5,centre[1],
                              (length[i+1]-length[i])*.5+.024,(hi-lo)*.5,depth+.018,yaw])
        # Inset reflectors at the centre of straight blocks, not in the joints.
        if i%2==0 or e.name!='a1a':
            pos=centre+inward[i]*(depth+.045)
            x,z=pos-anchor[[0,2]]
            h=hi-anchor[1]-.333
            near.box(x,h,z,.113,.073,.034,IRON,STEEL,turn=yaw)
            near.box(x,h,z,.090,.046,.04,REFLECT,(1.68,.54,.024),turn=yaw)
    m.add(site)
    m.add(near)
    return p,top

def chevrons(m,p,h,axis,count=1):
    a=plate(m,p,h,axis,.52*count,.50)
    a.tube([(0,-1.03,-.11),(0,.38,-.11)],.054,IRON,8,STEEL)
    if count>1:
        a.box(0,-.33,-.085,.52*count-.11,.04,.023,IRON,STEEL)
    for i in range(count):
        x=1.04*(i-(count-1)*.5)
        for d in (-1,1):
            q=[(x-.43,0.),(x+.07,0.),(x+.45,.472*d),(x-.05,.472*d)]
            face(a,q if d==1 else q[::-1],.05,RED)
    m.add(a)

def closure(m,e,width,h):
    # White and red gate board with real posts embedded in the retaining wall.
    a=plate(m,e.o+e.t*width,e.y+h,e.u,1.59,.25)
    for x in (-1.2,1.2):
        a.box(x,-.42,-.10,.061,.63,.061,IRON,STEEL)
    for x in np.arange(-1.2,1.25,.6):
        face(a,[(x-.30,-.23),(x-.008,-.23),(x+.30,.23),(x+.008,.23)],.048,RED)
    m.add(a)

def markers(m,e,t,h,off):
    # A pair of separate end delineators on the lower stone overlooks.
    for d in (-1,1):
        a=plate(m,e.point(off*d,t),e.y+h,e.u,.173,.485)
        a.box(0,-.40,-.105,.045,.59,.045,IRON,STEEL)
        for y in (-.339,-.021,.297):
            face(a,[(-.157,y-.075+.073*d),(.157,y-.075-.073*d),
                    (.157,y+.075-.073*d),(-.157,y+.075+.073*d)],.05,RED)
        m.add(a)

def summit(m,e):
    # Timber marker above the old stone seat, trail blaze and a hand-laid cairn.
    p=e.point(-1.6,18.36)
    site=Site(p[0],e.y+1.19,p[1],np.arctan2(-e.u[1],e.u[0]),reach=280.)
    wood=(.72,.58,.43)
    for x in (-1.22,1.22):
        site.box(x,.44,0.,.085,.68,.084,PLANK,wood,grain=True)
        site.box(x,1.12,0.,.102,.031,.101,IRON,STEEL)
        site.box(x,.52,.205,.12,.07,.019,REFLECT,WHITE)
    for y in (.5,.86):
        site.box(0,y,.139,1.56,.137,.054,PLANK,(.76,.61,.43))
        for x in (-1.22,1.22):
            site.box(x,y,.201,.024,.024,.014,IRON,STEEL)
    for radius,z,tint in [(.127,.202,RED),(.074,.209,WHITE)]:
        face(site,[(np.cos(theta)*radius,.86+np.sin(theta)*radius)
                   for theta in np.arange(20)*np.pi*.1],z,tint)
    for j,(y,w) in enumerate([(.025,.32),(.25,.255),(.423,.216),(.564,.17),(.675,.11)]):
        site.stone([2.52+np.sin(3.*j)*.04,y,0.],(w,.45*w,w*.85),ROCK,(1.01,.99,.94),j+780)
    m.add(site)

def fixtures(m,a,alpine,local):
    for dist in (290,152,56):warning(m,a,dist,dist<200)
    # The central reserve ends just beyond station zero. Leave a full
    # 11.7 m outside radius and meet both longitudinal rails at their ends.
    theta=np.linspace(-np.pi*.5,np.pi*.5,21)
    arc=[(-12.,-7.1)]+[(12*np.sin(v),12*np.cos(v)) for v in theta]+[(12.,-7.1)]
    p,h=wall(m,a,arc,BLOCK,(.78,.79,.76),1.04,.28)
    for i in (6,9,12,15,18):
        chevrons(m,p[i],h[i]+.79,unit(p[i+1]-p[i-1]),3 if i in (12,15) else 1)
    # Local end treatments follow the existing abutment or contour.
    for e in local:
        warning(m,e,82)
        if e.name=='d8a':
            wall(m,e,[(-5.64,-7.38),(-5.68,.3),(-3.40,4.1),(-1.1,5.25),
                       (1.1,5.25),(3.6,4.6),(5.25,2.9)],DRY,(1.04,1.,.86),.88,.34,True)
            markers(m,e,5.25,1.39,.75)
        elif e.name=='d8f':
            wall(m,e,[(-5.1,-2.92),(-5.1,.8),(-3.75,3.6),(-1.75,5.09),
                      (1.75,5.09),(3.75,3.6),(5.1,.8),(5.1,-2.92)],BLOCK,(.82,.84,.78),1.05,.24,True)
            closure(m,e,5.09,1.52)
        else:
            wall(m,e,[(-5.8,.3),(-3.5,3.7),(-1.6,4.65),(1.6,4.65),
                      (4.65,3.65),(5.85,1.45)],DRY,(.78,.71,.59),.93,.33)
            markers(m,e,4.65,1.4,1.22)
    warning(m,alpine,82)
    # Long downhill return on the outside of the old shelf. The last
    # support stops inside the cut, leaving the approach unencumbered.
    wall(m,alpine,[(-3.92,-3.5),(-4.04,1.95),(-8.6,4.55),(-10.1,7.45),
                    (-10.1,12.4),(-8.84,15.52),(-6.18,17.51),(-3.62,18.36),
                    (1.47,18.36),(4.29,16.60),(5.98,13.91),(6.24,10.6),
                    (5.85,7.7),(4.52,4.35),(3.72,2.3)],
                    DRY,(.98,.92,.81),.90,.36,True)
    summit(m,alpine)

def finish(src,out,plants):
    if out.resolve() in (src.resolve(),plants.resolve()):
        raise ValueError('Separate staging directory required')
    s=Survey(src)
    if s.sites.get('endWorks') or not s.sites.get('fittedTunnels'):
        raise ValueError('Start with the eastern A1 pack')
    a=End(s,'a1a',-1)
    alpine=End(s,'t_levante',1)
    local=[End(s,n,d) for n,d in [('d8a',-1),('d8f',1),('motovun',1)]]
    out.mkdir(exist_ok=True,parents=True)
    write_ground(s,out,[grade(a),grade(alpine)])
    pad=alpine.pad([-1.75,-1.96],[7.8,10.87],[7.29,7.37])
    gravel(s,out,pad)
    tracks={'a1a':(a.pad([0.,0.],[-1.2,.92],[10.85,10.9]),0),'t_levante':(pad,0)}
    forests(s,out,src,tracks,plants=plants)
    m=Masonry(s)
    m.fixed_walls=[]
    m.extra_walls=[]
    fixtures(m,a,alpine,local)
    s.sites['endWorks']={'first':len(s.boxes),'count':len(m.fixed_walls)}
    m.save(out)
    print('Road ends',len(local)+2,'colliders',len(m.fixed_walls),flush=True)

if __name__=='__main__':finish(*map(Path,sys.argv[1:4]))
