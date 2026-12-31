#include "festival_parts.h"

namespace coast {
// A deliberate service call must leave even a perfectly driveable clearing.
// Automatic recovery can still use a recent safe point on the same trail.
bool Driver::returnToLane() {
    struct Lane { double dist, s, u; int dir; };
    vector<Lane> choices;
    const auto closest = road.nearest(q.x, q.z, q.pos.y);
    const double nearRadius = closest.d + 80.;
    const double cx = cos(q.h), cz = sin(q.h);
    Car test{};
    for (double radius : {nearRadius, 1.e6}) {
        choices.clear();
        for (const auto& w : road.ways) {
            for (double station = w.base; station < w.end(); station += 4.) {
                const auto m = road.at(station);
                const double dx = q.x - m.x, dz = q.z - m.z;
                if (dx*dx + dz*dz > radius*radius) continue;
                const double s = road.bounded(station + clamp(dx*m.hx + dz*m.hz, 0., 4.), 8.);
                const auto a = road.at(s);
                const double lane = min(road.travelLane(s), a.hw - q.width() - .27);
                if (lane < 0.) continue;
                const int dir = cx*a.hx + cz*a.hz >= 0. ? 1 : -1;
                for (int side : {dir, -dir}) {
                    const double u = lane * side;
                    const V delta = V(a.x - a.hz*u, a.y, a.z + a.hx*u) - q.pos;
                    // Prefer the original heading between equally near lanes.
                    choices.push_back({dot(delta,delta) + (dir == side ? 0. : 9.), s, u, side});
                }
            }
        }
        sort(choices.begin(), choices.end(), [](const Lane& a, const Lane& b){ return a.dist < b.dist; });
        for (auto [dist,s,u,dir] : choices) {
            if (!safeSurface(s,u)) continue;
            const auto a = road.at(s);
            test.x = a.x - a.hz*u;
            test.z = a.z + a.hx*u;
            test.h = atan2(a.hz * dir, a.hx * dir);
            if (!clearOfTraffic(test,.9) || traffic.farm.occupied(test.x,test.z,q.sferza ? 2.63 : 2.5)) continue;
            const V axis = V(a.hx,a.grade,a.hz) * double(dir), side(-a.hz,0.,a.hx);
            const V centre(test.x,a.y + road.surface(s,u,a.bank) + .73,test.z);
            bool blocked = false;
            for (double off : {-q.width(), 0., q.width()})
                if (road.wallClearance(centre + side*off - axis*q.tail(), axis*(q.nose()+q.tail()), nullptr, &traffic.farm, .53) < 1.)
                    blocked = true;
            if (blocked) continue;
            place(s,u,0.,dir);
            q.protection = protectionSeconds;
            q.ghost = 1.;
            road.finish(q);
            was = q;
            havens.clear();
            mired = 0.;
            return true;
        }
    }
    return false;
}

void Festival::fullService() {
    auto& d = p.driver;
    d.repair();
    d.bodywork.restore({});
    d.rubber.wheels = {};
    p.trip.tyres().active() = d.rubber;
    p.trip.damage = {};
    p.trip.changed();
    p.frame.wreck.reset();
    p.frame.bodywork = d.bodywork;
    p.hud.damaged = false;
}

int Festival::serviceCost() const { return int(min(250ll, money)); }

void Festival::roadsideService() {
    if (mode != Mode::Roam || towing() || behind || rewinding || serviceCooldown > 0.) return;
    auto& d = p.driver;
    if (!d.returnToLane()) {
        toast(L"Yol yardımı", L"Güvenli yer bulunamadı", tint::stone);
        return;
    }
    const int fee = serviceCost();
    if (fee) pay(fee);
    fullService();
    serviceCooldown = Driver::protectionSeconds;
    past.clear();
    chain = {}, banked = {};
    activeStunt = wildOffer = -1;
    riders[0].lost = riders[0].drift = stranded = 0.;
    lastPos = d.q.pos;
    p.trip.prevS = lastS = d.q.s;
    p.camera.ready = false;
    p.cut = true;
    p.fade = .24;
    p.rumble();
    dress(true);
    p.sound.chime(Sound::Accept);
    toast(L"Onarım tamamlandı", p.road.way(lastS).label + L"   ·   " + coins(fee), tint::teal);
    save();
}

void Festival::startWild() {
    if (wildOffer < 0 || activeStunt >= 0 || rewinding || towing()) return;
    const auto& s = stunts[wildOffer];
    if (flatRange(p.driver.q.pos, s.at) > 20. || abs(p.driver.q.v) > 12.) return;
    activeStunt = wildOffer;
    wildOffer = -1;
    stuntClock = stuntSum = 0.;
    p.sound.chime(Sound::Gate);
    dress(true);
}

void Festival::stopWild(bool timedOut) {
    const auto& s = stunts[activeStunt];
    dismissedWild = activeStunt;
    activeStunt = wildOffer = -1;
    stuntClock = stuntSum = 0.;
    toast(s.name, timedOut ? L"Süre doldu" : L"Etkinlik iptal edildi", tint::stone);
    p.sound.chime(timedOut ? Sound::Lost : Sound::Back);
    dress(true);
}
} // namespace coast
