#pragma once
#include "lom.h"

namespace coast {
struct Cuboid {
    V at;
    glm::dmat3 axes;
    V half;
    double radius(V n) const {
        return dot(half,glm::abs(transpose(axes)*n));
    }
};
// Face normals alone can report contact across a visible gap between two
// skew edges. Use all separating axes; normal always points towards a.
inline double touch(const Cuboid& a,const Cuboid& b,V& normal) {
    const V d=a.at-b.at;
    double least=1e9;
    auto axis=[&](V n){
        const double l2=dot(n,n);
        if(l2<1e-12) return true;
        const double g=dot(d,n), overlap=a.radius(n)+b.radius(n)-abs(g);
        if(overlap<=0.) return false;
        if(overlap*overlap<least*least*l2) {
            const double inv=1./sqrt(l2);
            least=overlap*inv;
            normal=n*(g<0.?-inv:inv);
        }
        return true;
    };
    for(int k=0;k<3;k++) if(!axis(a.axes[k]) || !axis(b.axes[k])) return 0.;
    for(int k=0;k<3;k++) for(int j=0;j<3;j++) if(!axis(cross(a.axes[k],b.axes[j]))) return 0.;
    return least;
}
inline V nearestIn(const Cuboid& b, V p) {
    V o = b.at;
    for (int k = 0; k < 3; ++k) o += b.axes[k] * clamp(dot(p - b.at, b.axes[k]), -b.half[k], b.half[k]);
    return o;
}

// Principal inverse inertia per unit mass in the body's own axes.
// Detached wheels are hollow cylinders with their axle along local Y.
inline V partResponse(const Lom::Body& b,V torque) {
    const V h=b.half*b.half;
    V moment(h.y+h.z,h.x+h.z,h.x+h.y);
    moment/=3.;
    if(b.panel>=Wreck::Wheel)
        moment=V(.42*h.x+h.y/3.,.84*h.x,.42*h.x+h.y/3.);
    return b.rot*((glm::conjugate(b.rot)*torque)/glm::max(moment,V(.0003)));
}

struct PartImpulse {
    V velocity{0.},at{0.},normal{0.};
    double yaw=0., closing=0., energy=0.;
};
// One impulse shared by the vehicle and the loose part. Resolve the spin of
// thin panels about each axis. Sleeping debris wakes on a real contact.
inline bool hitPart(Lom::Body& b,const Cuboid& hull,V origin,V velocity,double yaw,
                    double mass,double yawRadius2,PartImpulse& hit) {
    const Cuboid piece{b.pos,glm::mat3_cast(b.rot),b.half};
    V n;
    const double overlap=touch(hull,piece,n);
    if(overlap<=0.) return false;
    const V at=nearestIn(piece,nearestIn(hull,piece.at));
    const V rb=at-b.pos,rc=at-origin;
    const auto moment=[&](V d){return rc.x*d.z-rc.z*d.x;};
    const V rel=velocity+cross(V(0.,-yaw,0.),rc)-b.vel-cross(b.spin,rb);
    const double into=-dot(rel,n);
    b.pos-=n*min(.28,overlap+.0002);
    b.asleep=false; b.still=0.;
    if(into<=0.) return true;
    auto response=[&](V d) {
        const V spin=partResponse(b,cross(rb,d));
        return (d+cross(spin,rb))/b.mass+
            (d+cross(V(0.,-moment(d)/yawRadius2,0.),rc))/mass;
    };
    const V along=response(n);
    const double inverse=dot(n,along);
    const double restitution=into<.65?0.:b.panel>=Wreck::Wheel?.26:.09;
    const double j=into*(1.+restitution)/inverse;
    const V after=rel+along*j, slide=after-n*dot(after,n);
    const double speed=length(slide);
    V kick=n*j;
    if(speed>.0001) {
        const V t=slide/speed;
        const double friction=b.panel>=Wreck::Wheel?.68:.36;
        kick-=t*min(j*friction,speed/dot(t,response(t)));
    }
    b.vel-=kick/b.mass;
    b.spin-=partResponse(b,cross(rb,kick))/b.mass;
    hit={kick/mass,at,n,moment(kick)/(mass*yawRadius2),into,.5*into*into/inverse};
    return true;
}
} // namespace coast
