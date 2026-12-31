"""Street furniture fitted to the house footprints at the foot of Biokovo."""
import numpy as np
from kit import Site, BLOCK, IRON, PLANK, PAINT, LEAF, DRY, PLASTER, lathe
from survey_detail import terrain

STONE=(.96,.94,.84)
BRONZE=(.18,.32,.27)
OAK=(1.16,.83,.62)
SQUARE=np.array([5586.243,3940.087])
LANE=np.array([5656.645,4038.1])

def planter(a,seed,scale):
    rng=np.random.default_rng(seed)
    profile=[(.235,-.29),(.24,.04),(.214,.063),(.278,.17),(.323,.39),
             (.32,.455),(.353,.475),(.358,.53),(.343,.554),(.294,.554),(.29,.481)]
    clay=[(.75,.315,.17),(.264,.446,.46),(.89,.435,.265)][seed%3]
    lathe(a,np.array(profile)*scale,PAINT,18,clay)
    lathe(a,np.array([(.292,.482),(.001,.50)])*scale,PAINT,18,(.073,.036,.028))
    lathe(a,np.array([(.318,.392),(.33,.399),(.33,.414),(.318,.421)])*scale,PAINT,18,(.95,.76,.52))
    dye=[(1.29,.074,.416),(.87,.30,1.08),(1.27,.42,.21)][seed%3]
    # Seven woody shoots, with angled, individually tilted flower clusters.
    for j in range(7):
        theta=2.4*j
        r=np.array([np.cos(theta),0.,np.sin(theta)])
        start=np.array([0.,.47,0.])
        top=np.array([0.,rng.uniform(.82,1.15),0.])+r*(.34 if j else .03)
        a.tube(np.stack([start,start+.46*(top-start)+.065*r,top])*scale,
               np.array([.026,.021,.008])*scale,PLANK,6,(.53,.47,.29))
        for k in range(5):
            angle=theta+2.4*k
            f=np.array([np.cos(angle),0.,np.sin(angle)])
            w=np.array([-f[2],0.,f[0]])*rng.uniform(.156,.268)
            d=rng.uniform(.18,1.25)
            h=(f*np.cos(d)+np.array([0.,np.sin(d),0.]))*rng.uniform(.21,.345)
            c=top+.05*f-np.array([0.,.05*k,0.])
            a.quad(*(scale*q for q in (c-w-h,c+w-h,c+w+h,c-w+h)),LEAF,
                   dye if k<3 else (.13,.52,.17),uv=[(0,0),(1,0),(1,1),(0,1)])

def bench(a):
    for x in (-.694,.694):
        a.box(x,.016,0,.107,.216,.23,BLOCK,STONE)
        a.box(x,.316,0,.075,.115,.255,IRON,BRONZE)
        a.tube([(x,.32,-.18),(x,.51,-.197),(x,.911,-.288)],.032,IRON,8,BRONZE)
        a.tube([(x,.405,.191),(x,.631,.189),(x,.662,.134),(x,.662,-.22)],.024,IRON,8,BRONZE)
    for j in range(5):
        a.box(0,.445,.092*(j-2),.934,.025,.041,PLANK,OAK,grain=True)
    for j in range(3):
        a.box(0,.61+.117*j,-.177-.026*j,.934,.049,.024,PLANK,OAK,grain=True)

def tap(a):
    # Old public drinking fountain. Stepped corner stones and a copper spout.
    a.box(0,-.059,0,.695,.27,.579,BLOCK,(.76,.73,.69))
    a.box(0,.236,0,.653,.06,.555,BLOCK,STONE)
    a.box(0,.83,-.288,.365,.56,.185,BLOCK,STONE)
    a.box(0,1.41,-.288,.425,.085,.229,BLOCK,(.77,.74,.68))
    a.box(0,1.518,-.288,.474,.045,.274,BLOCK,STONE)
    a.box(0,1.137,-.098,.246,.19,.032,PAINT,(.105,.29,.29))
    a.tube([(0,1.14,-.072),(0,1.14,-.023)],.119,IRON,14,(.78,.58,.37))
    a.tube([(0,1.14,-.03),(0,1.14,.155),(0,1.09,.218),(0,1.01,.22)],
           [.065,.039,.036,.041],IRON,12,BRONZE)
    a.tube([(0,1.0,.22),(0,1.061,.22)],.052,IRON,12,(.95,.63,.28))
    lathe(a,[(.35,.275),(.425,.39),(.438,.643),(.463,.65),(.463,.71),
             (.446,.727),(.375,.727),(.338,.465),(.001,.434)],BLOCK,20,STONE,z=.152)
    lathe(a,[(.345,.51),(.001,.51)],PAINT,20,(.091,.238,.225),z=.152)
    for x in (-.52,.52):
        a.box(x,.36,-.227,.075,.109,.239,BLOCK,(.814,.79,.70))

def flight(s,m,p,yaw,n,street):
    # A shallow flight tracking the exact rise between two doors. Keep
    # the retaining cheeks, tread edges and rail on a single profile.
    w=.595
    step=.61
    u=np.array([np.cos(yaw),-np.sin(yaw)])
    v=np.array([-u[1],u[0]])
    x=np.arange(n+1)*step
    b=p+x[:,None]*u
    y=terrain(s,b)
    a=Site(p[0],y[0],p[1],yaw,reach=385.)
    edge=np.maximum(terrain(s,b+.56*v),terrain(s,b-.56*v))
    h=edge[1:]-y[0]+.068
    assert .085<np.diff(h).min() and np.diff(h).max()<.183
    bottom=y-y[0]-.31
    for j in range(n):
        l,r=x[j:j+2]
        high=h[j]
        low=bottom[j] if not j else h[j-1]
        a.quad((l,low,-w),(l,low,w),(l,high,w),(l,high,-w),BLOCK,(.78,.74,.66))
        a.quad((l,high,-w),(l,high,w),(r,high,w),(r,high,-w),BLOCK,STONE)
        for k in [-w,w]:
            a.quad((l,bottom[j],k),(r,bottom[j+1],k),(r,high,k),(l,high,k),BLOCK,(.81,.78,.68))
        a.box(l+.008,high-.025,0,.027,.021,w+.009,BLOCK,(1.13,1.08,.97))
        centre=.5*(b[j]+b[j+1])
        m.fixed_walls.append([centre[0],y[0]+high-.298,centre[1],step*.5,.3,w,yaw])
    a.quad((x[-1],bottom[-1],-w),(x[-1],bottom[-1],w),(x[-1],h[-1],w),(x[-1],h[-1],-w),BLOCK,STONE)
    k=street*.51
    for j in range(0,n,2):
        t=x[j]+.235
        a.box(t,h[j]+.05,k,.055,.06,.055,IRON,BRONZE)
        a.tube([(t,h[j],k),(t,h[j]+.78,k)],.025,IRON,8,BRONZE)
        centre=p+u*t+v*k
        m.fixed_walls.append([centre[0],y[0]+h[j]+.34,centre[1],.59,.44,.055,yaw])
    for high,r in [(.788,.036),(.449,.02)]:
        a.tube([(x[j]+.235,h[j]+high,k) for j in range(n)],r,IRON,10,BRONZE)
    m.add(a)
    return b,y[0]+h

def fit_window(m,b,sill,head,centre,half,flight,wall):
    # Refit both detail levels in their original frames. Translate whole
    # courses rather than just moving the glass and leaving the old opening.
    from kit import GLASS,DRY
    x,_,z,hx,_,hz,yaw=b
    u=np.array([-np.sin(yaw),-np.cos(yaw)])*(1 if wall==DRY else -1)
    v=np.array([-u[1],u[0]])
    org=np.array([x,z])+hx*v
    p,steps=flight
    at=(p-org)@u
    overlap=(np.maximum(at[1:],at[:-1])>=centre-half-.19)&(np.minimum(at[1:],at[:-1])<=centre+half+.19)
    peak=steps[overlap].max()
    delta=np.ceil((peak+.38-sill)*512.)/512.
    rise=min(delta,.62 if wall==DRY else 0.)
    assert 0.<delta<.99 and head+rise-(sill+delta)>.85
    moved={GLASS:0,BLOCK:0,wall:0}
    for j,frame in enumerate(m.frames):
        if np.linalg.norm(frame[[0,2]]-org)>frame[3]*1.8+12:continue
        vert,pos=m.part(j)
        a=(pos[:,[0,2]]-org)@u
        d=(pos[:,[0,2]]-org)@v
        y=pos[:,1]
        layer=vert['c'][:,3]
        face=(abs(d)<.004)&(abs(a)<hz+.004)&(layer==wall)
        trim=(abs(a-centre)<half+.20)&(abs(d)<.19)&np.isin(layer,(wall,BLOCK,GLASS))
        sel=face|trim
        for h,dy in [(sill,delta),(head,rise)]:
            lo=sel&((abs(y-h)<.004)|((layer==BLOCK)&(y<h)&(y>h-.108)))
            if not lo.any():continue
            off=int(round(dy*32767./frame[3]))
            yp=vert['p'][lo,1].astype(int)+off
            assert np.max(abs(yp))<=32767
            vert['p'][lo,1]=yp
            if wall==DRY:
                tex=lo&face&(abs(abs(a)-hz)<.005)
                # Texture coordinates on the large outer face are in metres.
                if tex.any():
                    vert['uv'][lo&face,1]-=int(round(dy/2.1*32767./frame[6]))
            for mat in moved:moved[mat]+=int((lo&(layer==mat)).sum())
    assert moved[GLASS]==4 and moved[BLOCK]==12 and moved[wall]>=24,moved
    print('Window sill clearance m',round(sill-.10-peak,3),'to',round(sill+delta-.10-peak,3),moved)
    # Dressed stone returns, a drip edge and a shallow coping on the
    # lower terrace. Keep the handrail side of the walk clear.
    a=Site(org[0],sill+delta,org[1],np.arctan2(-u[1],u[0]),reach=250.)
    high=head+rise-sill-delta
    for side in (-1.,1.):
        a.box(centre+side*(half+.054),high*.5,.017,.056,high*.5+.004,.056,BLOCK,STONE)
    a.box(centre,high+.063,.028,half+.16,.062,.071,BLOCK,STONE)
    a.box(centre,high+.145,.046,half+.184,.023,.09,BLOCK,(.77,.76,.69))
    if wall==DRY:
        for k in range(10):
            a.box((k-4.5)*hz/5.,13.697-sill-delta,-.09,hz/10.-.002,.043,.165,BLOCK,STONE)
        for k in (-1,1):
            a.box(k*(hz-.09),13.696-sill-delta,-hx-.085,.156,.045,hx-.09,BLOCK,STONE)
        for k in range(-3,4):
            a.box(centre+k*.217,high*.5,.015,.012,high*.5,.012,IRON,BRONZE)
        for h in (.19,high-.19):
            a.box(centre,h,.027,half+.025,.014,.016,IRON,BRONZE)
    m.add(a)

def furniture(m,e):
    s=e.s
    first=len(m.s.boxes)+len(m.fixed_walls)
    def place(p,yaw,shape,half,high):
        y=terrain(s,p)
        a=Site(p[0],y,p[1],yaw,reach=230.)
        shape(a)
        m.add(a)
        m.fixed_walls.append([p[0],y+high*.5-.12,p[1],half[0],high*.5+.12,half[1],yaw])
    def pot(p,seed,scale):
        place(p,0.,lambda a:planter(a,seed,scale),[.306*scale]*2,.54*scale)
    pot(e.point(4.11,.434),6,1.11)
    place(SQUARE+[4.38,5.34],-1.88,tap,[.69,.59],1.56)
    place(SQUARE+[-8.19,5.61],1.514,bench,[.93,.244],.91)
    pot(SQUARE+[-8.12,7.57],3,1.33)
    pot(SQUARE+[-8.31,4.04],1,.96)
    pot(SQUARE+[5.42,6.99],4,1.15)
    pot(SQUARE+[-2.85,13.39],5,1.31)
    pot(SQUARE+[-3.91,13.74],7,.91)
    right=flight(s,m,LANE+[9.35,5.78],.201,13,-1)
    left=flight(s,m,LANE+[-4.33,-6.11],.201,13,1)
    def building(centre):
        dist=np.linalg.norm(s.boxes[:,[0,2]]-LANE-centre,axis=1)
        assert dist.min()<.02
        return s.boxes[dist.argmin()].astype(float)
    fit_window(m,building([-.84,-10.]),10.914,12.264,0.,.847,left,DRY)
    fit_window(m,building([13.84,11.55]),12.785,14.135,3.293,.777,right,PLASTER)
    pot(LANE+[-5.16,-5.91],6,1.09)
    pot(LANE+[4.21,-7.91],2,1.14)
    # Check the central paths against the actual oriented collision boxes.
    solids=np.array(m.fixed_walls[first-len(m.s.boxes):])
    for p,d in [(SQUARE+np.array([.22,1.])*np.arange(-7.,13.1,.2)[:,None],2.1),
                (LANE+np.array([1.,-.022])*np.arange(-15.,23.,.2)[:,None],3.8)]:
        x,z=np.moveaxis(p[:,None]-solids[:,[0,2]],-1,0)
        c,t=np.cos(solids[:,6]),np.sin(solids[:,6])
        gap=np.hypot(np.maximum(0.,abs(c*x-t*z)-solids[:,3]),np.maximum(0.,abs(t*x+c*z)-solids[:,5]))
        print('Path clearance to new furniture m',gap.min())
        assert gap.min()>d
    m.s.sites['streetFurniture']={'first':first,'count':len(solids)}

