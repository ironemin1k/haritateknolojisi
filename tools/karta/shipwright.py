"""Details shared by the coastal survey and in-place marina refits."""
import math
import numpy as np
from kit import IRON, PLANK, PAINT, GLASS

INOX=(1.54,1.69,1.73)
GEL=(1.55,1.58,1.52)
SEAL=(.025,.035,.047)
TEAK=(1.46,.85,.39)
LINE=(.69,.59,.46)
def house(h,d,cx,L,B,top,sill,yacht,accent):
    # Rounded, canted doghouse. Different rake at the windscreen, sides and
    # aft bulkhead. Keep the reveal under the visor on the distant model.
    Y=.58
    arc=[(-1,-.74),(-.953,-.918),(-.84,-1),(-.39,-1),(.124,-.987),
         (.571,-.927),(.867,-.828),(.973,-.582),(1.,0.)]
    perimeter=np.array(arc+[(x,-z) for x,z in arc[-2::-1]])
    def belt(y,size=1.):
        t=(y-Y)/(top-Y)
        x,z=perimeter.T
        x=cx+L*(x*size*(1.-.11*t)-.065*t)
        return np.stack([x,0.*x+y,z*B*size*(1.-.112*t)],1)
    def section(a,b,material,colour):
        for k in range(len(a)):
            h.quad(a[k],a[k-1],b[k-1],b[k],material,colour)
    profile=[(Y,1.06),(sill-.069,1.022),(sill,1.),(sill+.026,.975),
             (top-.079,.975),(top-.069,1.065),(top-.003,1.084),(top+.047,1.015)]
    rim=[belt(*p) for p in profile]
    for j,a in enumerate(rim[:-1]):
        mat,col=[(PAINT,GEL),(PAINT,accent),(PAINT,SEAL),(GLASS,(.16,.34,.42)),
                 (PAINT,SEAL),(PAINT,accent),(PAINT,GEL)][j]
        section(a,rim[j+1],mat,col)
    # Convex camber on top, finished around a raised skylight.
    peak=(cx-.067*L,top+.093,0.)
    for k,p in enumerate(rim[-1]):
        q=rim[-1][k-1]
        h.add([q,p,peak],(0.,1.,0.),[(0,0),(1,0),(.5,.5)],[0,1,2],PAINT,GEL)
    for k in [0,2,3,4,5,6,8,10,11,12,13,14,16]:
        d.tube([rim[2][k],rim[4][k]],.027 if k in (2,6,10,14) else .019,PAINT,6,GEL,False)
    for k in (3,4):
        d.tube([*rim[k],rim[k][0]],.018,PAINT,5,SEAL,False)
    d.box(cx+.13,top+.094,0,L*.294,.028,B*.471,IRON,INOX)
    d.box(cx+.13,top+.133,0,L*.269,.014,B*.422,GLASS,(.10,.27,.37))
    for side in (-1,1):
        d.tube([(cx+u*L,top+y,side*.63*B) for u,y in
                [(-.71,.032),(-.63,.115),(.43,.115),(.53,.032)]],.018,IRON,6,INOX)
    if not yacht:
        # A pair of stiff wiper blades leans against the curved windscreen.
        for k in (7,9):
            p=rim[3][k]*.78+rim[3][8]*.22
            q=rim[4][k]*.27+rim[4][8]*.73
            d.tube([p+(.025,0,0),q+(.036,0,0)],.014,PAINT,5,SEAL,False)
    else:
        # Aluminium winch with a coiled tail on either cockpit coaming.
        for s in (-1,1):
            x=cx-1.21*L
            z=B*s*.94
            d.tube([(x,y,z) for y in (.79,.91,1.018,1.066)],[.092,.061,.065,.086],IRON,9,INOX)
            angles=np.linspace(0,math.pi*5.,22)
            d.tube([(x+.074*math.cos(a),.942+.004*a,z+.074*math.sin(a)) for a in angles],
                   .012,PLANK,4,LINE,False)
def fittings(h,d,L,B,sailing,num,accent):
    # Narrow stern platform with teak slats, folded stainless ladder,
    # instrument binnacle, companionway and a wheel with separate spokes.
    if sailing:
        x=-1.041*L
        for j in range(4):
            d.box(x-.075*j,.328,0,.034,.032,B*(.46-.024*j),PLANK,TEAK)
        for side in (-1,1):
            d.tube([(-.965*L,.12,side*.28*B),(x-.206,.304,side*.28*B)],.026,IRON,6,INOX)
        z=-.298*B
        for side in (-1,1):
            d.tube([(x+u,y,z+side*.139) for u,y in [(.03,.386),(-.302,.386),(-.379,.28),(-.379,-.34)]],
                   .018,IRON,7,INOX)
        for y in (.24,.06,-.12):
            d.tube([(x-.379,y,z-.148),(x-.379,y,z+.148)],.026,IRON,6,INOX)
        x=-.715*L
        d.tube([(x,.59,0),(x,1.06,0),(x+.036,1.26,0)],[.131,.082,.109],PAINT,9,GEL)
        d.box(x+.052,1.286,0,.095,.058,.164,PAINT,SEAL)
        def rim(a):return (x-.111,1.161+.273*math.cos(a),.273*math.sin(a))
        d.tube([rim(j*math.pi/14) for j in range(29)],.019,PLANK,6,TEAK,False)
        for j in range(6):
            d.tube([(x-.071,1.161,0),rim(j*math.pi/3)],.009,IRON,4,INOX,False)
    # A canvas sunshade for some of the launches. The top sags between
    # bowed rails. The aluminium hoops and lashings disappear separately.
    if (not sailing and num%3!=1) or (sailing and num%4==2):
        cover=(.118,.218,.398) if num%2 else (1.25,1.13,.948)
        ht=1.79 if sailing else 1.98
        def awning(t,u):
            return ((-.937+t*.44)*L, ht+.104*(1-u*u)-.075*math.sin(t*math.pi),u*B*.707)
        for t in (0.,1.):
            arc=[awning(t,j*.25) for j in range(-4,5)]
            x=arc[0][0]+(.22 if t==0 else -.21)
            d.tube([(x,.744,-B*.68),*arc,(x,.744,B*.68)],.016,IRON,6,INOX)
        for j in range(8):
            u=j*.25-1.
            for k in range(4):
                t=k*.25
                h.quad(awning(t,u),awning(t,u+.25),awning(t+.25,u+.25),awning(t+.25,u),PAINT,cover)
    # Bow roller, projecting anchor stock and two navigation lenses.
    d.box(.936*L,.868,0,.097*L,.025,.059,IRON,INOX)
    d.tube([(.949*L,.922,0),(1.017*L,.792,0),(1.03*L,.546,0)],.033,IRON,7,INOX)
    for side in (-1,1):
        d.tube([(1.031*L,.538,0),(1.038*L,.642,.162*side)], [.044,.067],IRON,6,INOX)
        z=side*.377*B
        d.box(.83*L,1.116,z,.067,.05,.048,PAINT,SEAL)
        d.box(.83*L,1.124,z+side*.035,.059,.033,.031,PAINT,
              (.066,.876,.373) if side>0 else (1.48,.04,.015))
    d.tube([(.09*L,.713,0),(.31*L,.753,0),(.74*L,.827,0),(.962*L,.92,0)],.018,PLANK,5,LINE)
