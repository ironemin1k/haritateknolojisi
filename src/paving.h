#pragma once
#include "wild.h"
#include "numbers.h"
namespace coast {
// tools/karta/pack.py stores the same mask as the terrain's dress map in
// the survey. Code 7 is concrete. Bit 4 is town paving. Other low bits
// are crops, and must not turn a field into a paved surface.
inline double hardGround(const WildSurvey& wild,double x,double z) {
    if (!wild.gives || wild.soilW<2 || wild.soilH<2) return 0.;
    const double u=(x-wild.ground.x0)*.25-.25,v=(z-wild.ground.z0)*.25-.25;
    if (u<0. || v<0. || u>=wild.soilW-1 || v>=wild.soilH-1) return 0.;
    const int i=int(u),j=int(v);
    const size_t at=4*(size_t(j)*wild.soilW+i)+2;
    const auto tag=[&](size_t d) {return wild.gives[at+d];};
    const int a=tag(0),b=tag(4),c=tag(4*wild.soilW),d=tag(4*wild.soilW+4);
    if (!((a|b|c|d)&31)) return 0.;
    const auto blend=[&](auto sample) {
        const double s=u-i,t=v-j;
        return (1.-t)*((1.-s)*sample(a)+s*sample(b))+t*((1.-s)*sample(c)+s*sample(d));
    };
    // Filter categories separately. Follow land.wgsl's slab transition
    // and allow a narrow mixed contact patch on the boundary.
    const double slab=blend([](int code){return (code&15)==7;});
    const double street=blend([](int code){return (code&16)!=0;});
    return std::max(smooth(.79,.84,slab*.875),smooth(.34,.62,street));
}
// The mire survey predates the yards. Road::footprint already applies
// paving and asphalt together. Off-road emitters and old ruts need the
// same exclusion, without changing snow prints on concrete.
inline double exposedMire(const WildSurvey& wild,double x,double z) {
    const double raw=wild.mire(x,z);
    return raw>0.?raw*(1.-hardGround(wild,x,z)):0.;
}
} // namespace coast
