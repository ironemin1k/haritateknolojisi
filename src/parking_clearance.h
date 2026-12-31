#pragma once
// Static parking clearance. The narrow part is only solid at its own
// location and height. Mirrors must not push a moving car off its line.
#include "foundry.h"
#include "vehicle_contact.h"
namespace coast::contact {
struct ParkedMirrors {
    V offset[2]{},half[2]{};
    int count=0;
    ParkedMirrors(const Vehicle& o,const Lom& lom) {
        if(!o.parked || o.loose || o.wreck || abs(o.spin)>.001 ||
           dot(o.velocity,o.velocity)>.000001 || !lom.shapeOf || o.livery.recipe<0)return;
        const auto* shape=lom.shapeOf(o.livery);
        if(!shape)return;
        for(int slot:{Casting::MirrorL,Casting::MirrorR}) {
            const auto& bounds=shape->bounds[slot];
            if(!bounds.any())continue;
            const V lo(bounds.low),hi(bounds.high);
            // The mounting foot is inside the door. Only the outside
            // section can hit a neighbour. Allow 5 mm around the housing.
            if(max(hi.z,-lo.z)<=o.width)continue;
            V low=lo,high=hi;
            if(slot==Casting::MirrorL)high.z=min(high.z,-o.width);
            else low.z=max(low.z,o.width);
            if(low.z>=high.z)continue;
            half[count]=(high-low)*.5+V(.005);
            offset[count++]=glm::dmat3(o.body)*((high+low)*.5);
        }
    }
    Box housing(const Vehicle& v,int i) const {
        return {V(v.body[3])+offset[i],{V(v.body[0]),V(v.body[1]),V(v.body[2])},half[i]};
    }
};
inline bool mirrorClearance(const Vehicle& a,const ParkedMirrors& ma,
                            const Vehicle& b,const ParkedMirrors& mb,Patch& hit) {
    if(!a.parked || !b.parked || a.loose || b.loose || a.wreck || b.wreck ||
       abs(a.spin)+abs(b.spin)>.001 || dot(a.velocity,a.velocity)+dot(b.velocity,b.velocity)>.000001 ||
       !(ma.count+mb.count))return false;
    const V gap=V(a.m[3])-V(b.m[3]);
    if(dot(gap,gap)>49.)return false;
    double worst=0.;
    auto check=[&](const Box& l,const Box& r) {
        Patch p;
        if(between(l,r,p) && p.depth>worst)hit=p,worst=p.depth;
    };
    for(int i=0;i<ma.count;++i) {
        const Box left=ma.housing(a,i);
        check(left,box(b));
        for(int j=0;j<mb.count;++j)check(left,mb.housing(b,j));
    }
    for(int j=0;j<mb.count;++j)check(box(a),mb.housing(b,j));
    return worst>0.;
}
} // namespace coast::contact
