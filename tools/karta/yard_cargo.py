"""Ironwork fitted to six-metre corrugated bodies already in the industrial yards."""
import numpy as np
from kit import Site,IRON,PAINT,SHEET

def cargo(m):
    s=m.s
    boxes=s.view('sites',s.sites['boxes'],'<f4').reshape(-1,7)
    bodies=boxes[(abs(boxes[:,3:6]-[3.03,1.30,1.22])<.0001).all(1)].astype(float)
    steel=(.64,.66,.65)
    dark=np.array([.115,.132,.145])
    light=(1.36,1.36,1.22)
    amber=(1.49,.83,.063)
    # Match each collision volume to the pigment on its long face. The same
    # rounded dimensions on an unrelated object must never create fittings.
    v=m.vertices
    ii=np.flatnonzero(v['c'][:,3]==SHEET)
    bases=np.array([c['base'] for c in m.chunks])
    order=bases.argsort()
    chunks=order[np.searchsorted(bases[order],ii,side='right')-1]
    f=m.frames[chunks].astype(float)
    p=f[:,:3]+v['p'][ii]*f[:,3:4]/32767.
    total=0
    for x,y,z,l,h,b,angle in bodies:
        frame=Site(x,y,z,angle,reach=385.)
        face=np.array([frame.o+frame.out([u,-h+.12,b]) for u in (-l,l)])
        ids=np.linalg.norm(p[:,None]-face,axis=-1).argmin(0)
        if np.max(np.linalg.norm(p[ids]-face,axis=1))>.02:continue
        col=v['c'][ii[ids[0]],:3]/127.5
        paint=.63*col+.032
        # Seat the lower rails on the corner shoes. The upper body spans
        # two lower roofs, with a 20 mm gap for the locks.
        fine=Site(x,y,z,angle,reach=138.)
        for d in (-1,1):
            for hh,hh2 in [(-1.22,.079),(1.24,.056)]:
                frame.box(0,hh,d*1.22,2.986,hh2,.055,PAINT,paint)
                frame.box(d*3.03,hh,0,.054,hh2,1.165,PAINT,paint)
            # The fork pockets have a recessed, dark bottom with a steel lip.
            for a in (-1,1):
                frame.box(a*1.04,-1.212,d*1.278,.176,.061,.009,IRON,steel)
                frame.box(a*1.04,-1.212,d*1.289,.149,.043,.007,PAINT,dark*.51)
                for top in (-1,1):
                    frame.box(2.96*a,1.231*top,1.164*d,.123,.087,.121,IRON,paint+.068)
                    fine.box(2.96*a,1.231*top,1.29*d,.052,.025,.008,PAINT,dark*.32)
                    fine.box(3.087*a,1.231*top,1.164*d,.008,.025,.052,PAINT,dark*.32)
            # Stops are offset from the pressed uprights of the original kit.
            frame.box(d*2.962,.02,1.238,.065,1.165,.038,PAINT,paint)
            frame.box(d*2.962,.02,-1.238,.065,1.165,.038,PAINT,paint)
            for yy in (-1.,1.05):
                fine.box(2.62,yy,d*1.243,.218,.042,.018,PAINT,amber)
                fine.box(-2.62,yy,d*1.243,.215,.042,.018,PAINT,light)
        # Twin doors on the west end. A dark gasket separates the leaves.
        frame.box(-3.047,0,0,.028,1.157,.037,PAINT,dark)
        for d in (-1,1):
            for zh in (.27,.86):
                vz=d*zh
                frame.tube([(-3.109,-1.197,vz),(-3.109,1.196,vz)],.029,IRON,7,steel)
                for yy in (-1.09,-.51,.45,1.09):
                    fine.box(-3.086,yy,vz,.068,.046,.065,IRON,paint)
                fine.box(-3.127,-.27,vz-.137*d,.03,.032,.162,IRON,(1.04,1.02,.88))
                fine.box(-3.098,-.27,vz-.24*d,.072,.067,.037,IRON,steel)
            for yy in (-.86,.0,.86):
                frame.box(-3.091,yy,1.079*d,.055,.067,.126,IRON,steel)
                fine.box(-3.121,yy,1.184*d,.04,.096,.035,IRON,paint)
        # Weight plate and three recessed vents, visible at walking distance.
        fine.box(-3.052,.58,.565,.019,.188,.206,PAINT,light)
        for yy,w in [(.697,.14),(.63,.11),(.56,.114),(.49,.155)]:
            fine.box(-3.076,yy,.562,.009,.012,w,PAINT,dark)
        for d in (-1,1):
            fine.box(-2.46,.795,d*1.231,.21,.119,.018,PAINT,paint)
            for yy in (.726,.79,.854):
                fine.box(-2.46,yy,d*1.259,.166,.014,.016,IRON,dark)
        m.add(frame)
        m.add(fine)
        total+=1
    print('Cargo frames fitted',total,'of',len(bodies))
    return total
