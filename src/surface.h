#pragma once
#include "game.h"

namespace coast::surface {
// Integer lattice shared with generators/core/surfaces.js. Wrapping unsigned
// products keep the result stable across devices and on the negative axes.
inline double corner(int x, int z) {
    uint32_t h = (uint32_t(x) * 0x9e3779b1u) ^ (uint32_t(z) * 0x85ebca77u) ^ 0x526b912du;
    h = (h ^ (h >> 16)) * 0x7feb352du;
    h = (h ^ (h >> 15)) * 0x846ca68bu;
    return ((h ^ (h >> 16)) >> 8) / 16777216.;
}
inline double field(double x, double z) {
    int i = int(floor(x)), j = int(floor(z));
    double a = smooth(0., 1., x - i), b = smooth(0., 1., z - j);
    return mix(mix(corner(i,j), corner(i+1,j), a), mix(corner(i,j+1), corner(i+1,j+1), a), b);
}
inline double wheelBand(double s, double u, double hw) {
    const double f = clip((hw - 3.5) / 7.25), a = abs(u);
    const double line = s < 16000. ? abs(a - hw*.5) : min(abs(a-mix(1.62,2.825,f)),abs(a-mix(1.62,6.535,f)));
    return 1.-smooth(.07,.44,abs(line-.78));
}
inline double roadBasin(double s, double u, const Point& p, double film) {
    if (film <= .24) return 0.;
    const double swale = field(u*.263,s*.071);
    const double twist = field(u*.54+31.,s*.39-27.)-.5;
    const double low = field(u*.83+s*.077+twist*.68,s*.437-u*.19+swale*.42);
    const double pits = field(u*2.52-s*.47,s*1.89+u*.73);
    const double bank = clip(p.bank*u*.32,-.11,.11);
    const double runoff = .047*smooth(.025,.18,abs(p.grade))+.048*(1.-smooth(.06,.74,abs(u)));
    const double depth = .28*swale+.55*low+.17*pits+bank-runoff+
                         .075*wheelBand(s,u,p.hw)+.046*smooth(p.hw-.69,p.hw,abs(u));
    // Pitted coastal tarmac retains more spray than the draining cut
    // beyond the tunnel. Ease the change across the resurfaced approach.
    const double coastal = 1. - smooth(810.,1230.,s);
    const double lip = .89-.196*film-.08*coastal;
    return smooth(lip-.034,lip+.124,depth)*smooth(.24,.79,film);
}
inline double roadSnow(double s, double u, double hw, double pack) {
    const double drift = field(u*.73+9.,s*.26+54.);
    const double rut = field(u*.44+44.,s*.095+1.);
    const double lane = wheelBand(s,u+.27*(rut-.5)+.083*(drift-.5),hw);
    const double edge = smooth(hw-1.04,hw+.06,abs(u));
    return smooth(.11,.93,pack*(.64+.48*drift+.31*edge-(.28+.31*rut)*lane));
}
// A moist binder changes grip before there is free water to throw. Peaks
// drain first. Millimetres of standing water only survive in filled basins.
inline double filmDepth(double water, double basin) {
    return water * (.00032 * smooth(.08,.64,water) + .00868 * basin);
}
// Ground positions are not route stations. In particular the ground above
// the tunnel is exposed to weather, even when its x is inside the bore range.
inline double soilWater(double x, double z, double water) {
    if (water <= 0.) return 0.;
    double pocket = .64*field(.57*x+.19*z,.53*z-.13*x)+.36*field(.107*x,.173*z);
    return water*(.68+.32*smooth(.79,.91,pocket+.24*water));
}
}
