#pragma once
// A row of clipped shrubs. The old opaque centre remains at a distance.
// A first brush cuts its own section out of both the colour and shadow
// passes. From then on, draw the stems and crowns, even after springback.
namespace {
double flexOf(const Lom::Prop& p,double now) {
    if (p.broken) return 1.;
    const double time=max(0.,now-p.touched-.07);
    return p.bend*(1.+time*5.)*exp(-time*5.);
}
void brushHedge(Lom& lom,Lom::Prop& p,const Car& c,const V& velocity,double dt,Lom::Shove& out) {
    const auto& row=lom.road.world.wild.hedges[p.hedge];
    const V front(cos(c.h),0.,sin(c.h)),side(-front.z,0.,front.x);
    const double base=c.ride.active?c.ride.y:c.pos.y;
    if (base+.16>p.at.y+row.height || base+1.22<p.at.y) return;
    const auto axes=glm::mat3_cast(about(p.yaw));
    const V from(c.x,base,c.z),mid=from+front*c.centre();
    const V delta=p.at-mid;
    const double len=.5*(c.nose()+c.tail());
    double overlap=1e8;
    for (V axis:{front,side,axes[0],axes[2]}) {
        const double reach=abs(dot(axis,front))*len+abs(dot(axis,side))*c.width()+
            abs(dot(axis,axes[0]))*row.half+abs(dot(axis,axes[2]))*row.width;
        overlap=min(overlap,reach-abs(dot(delta,axis)));
    }
    if (overlap<=.002) return;
    const V arm=p.at-from;
    const V move=V(velocity.x,0.,velocity.z)+cross(V(0.,-c.r,0.),arm);
    const double speed=length(move);
    const V through=speed>.05?move/speed:front;
    const double into=dot(through,axes[2]);
    // A shallow brush parts the new growth. Driving over a stem breaks
    // the woody branches. At rest, keep the existing bend, with no kicks.
    const double before=flexOf(p,lom.clock);
    const double flex=clip(overlap/(row.width*1.6));
    const bool snap=overlap>row.width*(1.19-.42*smooth(.5,9.,speed));
    if (!p.opened) {
        p.opened=true;
        lom.holes.push_back({p.at+V(0.,row.height*.5,0.),V(row.half+.005,row.height*.5+.115,row.width+.012),p.yaw});
        ++lom.holeVersion;
        if (speed>.35) lom.noises.push_back({p.at,Lom::Leaf,8.+16.*speed,false});
    }
    if (before<.04) p.direction=abs(into)>.15?(into>0.?1.f:-1.f):(dot(arm,axes[2])>0.?1.f:-1.f);
    p.touched=lom.clock;
    p.bend=float(max(before,flex));
    if (snap) {
        // Several roots can break under one bumper. It is one skill,
        // including when the row crosses a spatial cell boundary.
        bool continuation=false;
        const int ci=int(floor(p.at.x/Lom::cell)),cj=int(floor(p.at.z/Lom::cell));
        for (int i=ci-1;i<=ci+1;++i) for (int j=cj-1;j<=cj+1;++j)
            if (const auto* list=lom.around(i,j)) for (const auto& prev:*list)
                if (prev.hedge>=0 && prev.broken && abs(prev.hedge-p.hedge)<=4 &&
                    abs(lom.clock-prev.touched)<.9 && length(prev.at-p.at)<2.9) continuation=true;
        p.broken=true;
        if (!continuation && speed>.15) ++lom.smashed;
        ++lom.revision;
        const V struck=p.at+V(0.,row.height*.67,0.);
        if (speed>.15) {
            const V drift=through*min(7.,speed*.5)+V(0.,.65,0.);
            const double strength=clip(speed/16.,.25,1.);
            lom.shards(struck,drift,6+int(9.*strength),strength,Lom::Leaf,{.24f,.43f,.085f});
            lom.shards(struck,drift*.77,2,strength,Lom::Log,{.64f,.53f,.39f});
            lom.noises.push_back({struck,Lom::Leaf,44.+speed*speed*3.2,true});
        }
    }
    if (speed<.08 || dot(arm,through)<-.4) return;
    // Drag from the foliage, plus the once-only impulse of snapped wood.
    // No rigid wall response, and no extra energy from reversing through it.
    const double work=(42.+135.*flex)*dt+(snap?38.+min(92.,speed*5.):0.);
    const double lost=min(speed*.085,work/c.impactMass);
    const V force=-through*lost;
    out.dv+=force;
    out.dr+=(arm.x*force.z-arm.z*force.x)*.5/max(.5,c.yawRadius2);
}
template<class Draw>
void drawHedge(const Lom::Prop& p,const WildSurvey::Hedge& row,double clock,double d,Draw add) {
    const auto world=glm::mat3_cast(about(p.yaw));
    const double t=flexOf(p,clock),dir=p.direction;
    // Deterministic leaf clusters follow a bent spine. The last remnants
    // rest below the sill and stay down when the car backs out.
    unsigned seed=uint32_t(p.hedge+1)*0x9e3779b9u;
    auto rand01=[&](){seed=seed*1664525u+1013904223u;return double(seed>>8)/16777216.;};
    const double h=row.height,w=row.width,l=row.half;
    const double high=h*(1.-(p.broken?.90:.71)*t),lean=dir*t*h*.57;
    const double j=rand01();
    const glm::vec3 tone(.120f+float(j)*.034f,.218f+float(j)*.051f,.069f+float(j)*.015f);
    auto emit=[&](V at,V half,int layer,int shape,glm::vec3 colour,Q rot) {
        Lom::Part bit;
        bit.layer=uint8_t(layer),bit.shape=uint8_t(shape);
        bit.at=at,bit.half=half,bit.tint=colour,bit.turn=rot;
        add(p.at,world,bit,1.f);
    };
    if (d<46. || p.opened) {
        const V tip(0.,high*.77,lean*.72);
        const auto rot=glm::angleAxis(atan2(tip.z,tip.y),V(1.,0.,0.));
        emit(tip*.5,V(.026,length(tip)*.5,.026),Lom::Log,Lom::Drum,{.56f,.48f,.35f},rot);
    }
    if (p.opened) {
        emit(V(0.,high*.50,lean*.49),V(l*1.26,max(.068,high*.55),w*1.04),Lom::Crown,Lom::Ball,tone*.66f,about(.06));
    }
    const double detail=1.-smooth(38.,96.,d);
    if (detail<.01) return;
    // A low irregular ridge shadows the centre seam of the old strip.
    if (!p.broken) {
        const double y=.95+.055*rand01();
        emit(V(0.,high*y,lean*y),V(1.21*l,.16*high,w*.97)*detail,Lom::Crown,Lom::Ball,
             tone*float(.78+.23*rand01()),about(.14*(j-.5)));
    }
    for (int i=0;i<12;++i) {
        if (i>=8 && d>46.) break;
        const double sign=i%2?1.:-1.;
        const double y=i<4?.32+.24*rand01():i<8?.76+.146*rand01():.16+.72*rand01();
        const double x=(i/2%2?.50:-.50)+.54*(rand01()-.5);
        const double z=sign*(i<8?.54+.24*rand01():.91+.18*rand01());
        const double a=(rand01()-.5)*1.35;
        const double yRad=i<4?.46:i<8?.24+.075*rand01():.19;
        const double rad=.93+.18*rand01();
        const double size=detail*rad*(i<8?1.:.68*(1.-smooth(25.,47.,d)));
        const auto tint=tone*float(.54+.32*y+.30*rand01());
        const V pos(l*x,high*y,lean*y+w*z);
        const V half(1.12*l*size,max(.048,high*yRad)*size,(i>=8?.44:.85)*w*size);
        emit(pos,half,Lom::Crown,Lom::Ball,tint,about(a)*glm::angleAxis(.54*a,V(1.,0.,0.)));
    }
}
} // namespace
