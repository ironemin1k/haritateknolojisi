// See spray.h.
#include "spray.h"
#include "game.h"
#include "relief.h"
#include "paving.h"
namespace coast {
Spray::Ground Spray::ground(double x, double z, double s, double u) const {
    Ground g;
    const auto n = road.at(s);
    const double off = abs(u) - n.hw;
    const double hard=road.gravel(s) && off<.4?0.:hardGround(road.world.wild,x,z);
    if (hard>.999) return g;
    const auto soil = road.world.wild.soil(x, z);
    if (road.gravel(s) && off < .4) g.stone = .85, g.earth = .30, g.dust = 1.;
    else if (off < 0.) {
        // Asphalt gives nothing but what lies on its edge.
        const double edge = smooth(-.9, -.1, off);
        g.stone = .30 * edge, g.dust = .22 * edge;
    } else {
        const double verge = smooth(2.6, .3, off), bare = clamp(1. - soil.grass, 0., 1.), wood = road.relief ? road.relief->wood(x, z) : 0.;
        g.stone = clamp(.55 * verge + .75 * soil.stones + .30 * soil.track, 0., 1.);
        g.earth = clamp(.20 + .45 * bare * (1. - soil.stones) + .25 * soil.grass, 0., 1.) * (1. - .5 * wood);
        g.grass = .85 * soil.grass * (1. - .8 * wood) * (1. - .7 * verge);
        g.leaves = .9 * smooth(.3, .62, wood);
        g.dust = clamp(.35 + .6 * bare + .3 * verge - .4 * wood, 0., 1.);
    }
    // Snow is supplied at the wheel by the live weather/terrain contact.
    // A static accumulation map alone would throw snow long after a thaw.
    const double soilShare=1.-hard;
    g.stone*=soilShare,g.dust*=soilShare,g.earth*=soilShare,g.grass*=soilShare,g.leaves*=soilShare,g.snow*=soilShare;
    return g;
}
void Spray::put(Piece p) {
    if (bits.size() < size_t(most)) { bits.push_back(p); return; }
    bits[oldest = (oldest + 1) % bits.size()] = p;
}
void Spray::cloud(V at, V vel, V from, double size, double life, double strength, bool snow) {
    Piece p{};
    p.at = at, p.vel = vel, p.from = from, p.size = float(size), p.seed = float(rnd()), p.life = float(life), p.wet = float(strength), p.kind = snow ? SnowDust : Dust;
    p.spin = float(rnd() * 6.28), p.rate = float((rnd() - .5) * .9);
    if (clouds.size() >= size_t(mostClouds)) clouds.erase(clouds.begin());
    clouds.push_back(p);
}
void Spray::wheel(const Wheel& w, double dt, double share) {
    if (w.load < .05) return;
    const auto& g = w.on;
    const double loose = g.loose();
    if (loose < .02) return;
    // How hard it works: a wheel that spins or is dragged across digs, one that only rolls lifts what sticks to it.
    const double surplus = max(0., abs(w.surface) - abs(w.along)), drag = max(0., abs(w.along) - abs(w.surface)), aside = abs(w.across), pace = max(abs(w.along), abs(w.surface));
    const double dig = clip(surplus / 7.) + .8 * clip(aside / 5.) + .55 * clip(drag / 9.);
    const double rate = (150. * smooth(3., 24., pace) * (w.front ? .55 : 1.) + 520. * dig * smooth(.6, 4., pace)) * min(1.2, w.load) * clip(loose) * share;
    double count = rate * (1. + 1.4 * g.mud + 1.75 * g.snow) * dt;
    int n = int(count);
    n += rnd() < count - n;
    const double turning = w.surface >= 0. ? 1. : -1.;
    for (int k = 0; k < n; ++k) {
        double pick = rnd() * loose;
        Piece p{};
        p.kind = (pick -= g.stone) < 0. ? Chip : (pick -= g.earth) < 0. ? Clod : (pick -= g.grass) < 0. ? Blade : (pick -= g.sand) < 0. ? Sand : (pick -= g.snow) < 0. ? Snow : (pick -= g.mud) < 0. ? Mud : Leaf;
        // The tread lets go somewhere on its way up behind the contact. A rolling tyre carries the piece with the car for a moment; only what it has too much of throws it back.
        const double a = .10 + 1.05 * rnd() * rnd(), hold = p.kind == Mud || p.kind == Clod ? .55 + .45 * rnd() : p.kind == Blade || p.kind == Leaf ? .35 + .35 * rnd() : .45 + .5 * rnd();
        const double spin = abs(w.surface) * hold;
        V v = w.fwd * (w.along * hold - turning * spin * cos(a)) + V(0., 1., 0.) * (spin * sin(a) * .62 + .5 * rnd());
        v += w.side * (bell() * (.35 + .05 * pace) + w.across * (.35 + .75 * rnd()));
        const double fast = length(v);
        if (fast > 24.) v *= 24. / fast;
        p.at = p.from = w.at + w.side * (bell() * .085) + w.fwd * ((rnd() - .7) * .16) + V(0., .02 + .05 * rnd(), 0.);
        p.vel = v, p.seed = float(rnd()), p.wet = float(w.wet), p.spin = float(rnd() * 6.28), p.rate = float((rnd() - .5) * 46.);
        const double r = rnd(), few = r * r * r;
        switch (p.kind) {
        case Chip: p.size = float(.0045 + .008 * r + .016 * few * few), p.life = float(2.5 + 3.5 * rnd()); break;
        case Clod: p.size = float(.006 + .012 * r + .030 * few), p.life = float(2. + 3. * rnd()); break;
        case Blade: p.size = float(.03 + .06 * r), p.life = float(1.6 + 2. * rnd()), p.vel *= .7; break;
        case Sand: p.size = float(.0035 + .004 * r), p.life = float(.9 + .7 * rnd()); break;
        case Snow: {
            // Small, dry grains separate low at the tyre shoulders. Wet,
            // compacted lumps keep more of the tread's tangential speed.
            const double wet=clip(w.wet), slab=pow(r,4.)*(.44+.56*wet);
            p.size=float(.003+.008*r+.026*slab);
            p.life=float(.8+1.4*rnd());
            const double edge=rnd()<.5 ? -1. : 1.;
            p.at=p.from=w.at+w.side*(edge*(.066+.066*rnd()))-w.fwd*(turning*.11)+V(0.,.045,0.);
            p.vel*=.67+.30*wet;
            p.vel+=w.side*(edge*(.25+1.7*rnd())*smooth(1.,17.,pace));
            break;
        }
        case Mud: p.size = float(.0026 + .0065 * r + .024 * few * few), p.life = float(2.2 + 3. * rnd()); break;
        default: p.size = float(.024 + .03 * r), p.life = float(2.4 + 2.5 * rnd()), p.vel *= .6; break;
        }
        put(p);
    }
    // In a pit the tyre drives a wave before it, out to both sides.
    if (g.mud > .35 && pace > 3.) {
        double wave = 900. * smooth(3., 16., pace) * g.mud * share * dt;
        for (int k = int(wave) + (rnd() < wave - int(wave)); k-- > 0;) {
            Piece p{};
            const double r = rnd(), out = rnd() < .5 ? -1. : 1.;
            p.kind = Mud, p.at = p.from = w.at + w.side * (out * .12) + w.fwd * (.1 * rnd());
            p.vel = w.fwd * (w.along * (.25 + .4 * rnd())) + w.side * (out * (1.2 + 4.2 * rnd()) * smooth(2., 18., pace)) + V(0., 1. + 4.6 * rnd() * smooth(2., 18., pace), 0.);
            p.size = float(.0026 + .0060 * r + .026 * pow(r, 7.)), p.life = float(2. + 3. * rnd()), p.seed = float(rnd()), p.wet = 1.f, p.rate = float((rnd() - .5) * 20.);
            put(p);
        }
    }
    // Dust and powder snow: the finest of it stays in the air and drifts.
    const double dry = 1. - smooth(.03, .22, w.wet), snowPowder = 1.16 * g.snow * (1. - .78 * smooth(.06, .72, w.wet));
    const double thick = clip((g.dust * dry + .8 * g.sand * dry + snowPowder) * (.58 * smooth(3., 22., pace) + .92 * dig * smooth(.6, 4.5, pace)) * (1. - g.mud));
    if (thick > .025) {
        const bool whitePowder = snowPowder > .18 && snowPowder >= (g.dust + .8 * g.sand) * dry;
        double puffs = (10. + 18. * smooth(3., 26., pace) + 12. * clip(dig)) * (whitePowder ? 1.20 : 1.) * (w.front ? .58 : 1.) * share * dt;
        for (int k = int(puffs) + (rnd() < puffs - int(puffs)); k-- > 0;) {
            const V v = w.fwd * (w.along * (.10 + .12 * rnd()) - turning * surplus * .26 * rnd()) + w.side * (bell() * 1.15 + w.across * .38) + V(0., .38 + 1.05 * rnd() * (.5 + thick), 0.);
            const double loft=whitePowder ? .52+min(.43,.21*dig+.12*smooth(9.,25.,pace)) : 1.;
            cloud(w.at + V(0., .10, 0.) + w.side * (bell() * .13), v, w.at, (.24 + .24 * rnd()) * (whitePowder ? .89 : 1.),
                  (1.3 + 2.4 * rnd()) * (.7 + .6 * thick) * loft, thick * (.58 + .45 * rnd()) * loft, whitePowder);
        }
    }
}
void Spray::tear(const Car& c, double dt) {
    if (!c.stance.on || c.ride.airborne()) return;
    const V fwd = normalize(V(c.frame[0])), side = normalize(V(c.frame[2]));
    for (int i = 0; i < 4; ++i) {
        const auto& p = c.patch[i];
        if (p.deck >= 0 || (p.mire < .06 && p.snow < .08 && (p.water > .02 || p.filmDepth > .001))) continue; // bridges are swept, water has its own way
        Wheel w;
        w.at = V(c.frame * glm::dvec4(c.axle(i) - .10, c.ride.travel[i] + .02, c.trackOffset(i), 1.));
        w.fwd = fwd, w.side = side, w.along = c.v, w.across = c.vy + c.r * c.axle(i), w.load = c.ride.load[i], w.front = i < 2, w.wet = c.wheelWater[i];
        w.surface = c.v + (c.drive[i].speed - c.v) * 1.;
        if (c.skid(i) > .3) w.surface = c.v * (1. - c.skid(i));
        w.on = ground(w.at.x, w.at.z, c.s, -(w.at.x - road.at(c.s).x) * road.at(c.s).hz + (w.at.z - road.at(c.s).z) * road.at(c.s).hx);
        w.on.sand = p.sand, w.on.snow = p.snow, w.on.mud = max(clip(p.mire * 3.2), p.mud * .9);
        const double left = (1. - w.on.mud) * (1. - w.on.snow) * (1. - .8 * w.on.sand);
        w.on.stone *= left, w.on.earth *= left, w.on.grass *= left, w.on.leaves *= left;
        w.on.dust *= 1. - w.on.snow;
        w.on.sand *= 1. - w.on.snow;
        if (w.on.mud > .05) w.wet = max(w.wet, .6 * w.on.mud);
        else if (p.carry > .3) w.on.mud = .25 * p.carry * (1. - w.on.snow); // what still sticks to the tread flies off on the road
        // A submerged tyre churns sediment into the water instead of
        // flinging dry stones and intact turf through the sheet.
        const double solid = 1. - smooth(.012, .115, p.water);
        if (solid > .001) wheel(w, dt, solid);
    }
}
void Spray::tear(const Traffic& traffic, V eye, double dt, double wet) {
    for (const auto& o : traffic.cars) {
        if (!o.visible || o.home || o.parked) continue;
        const V at(o.m[3]);
        const double away = length(at - eye), pace = length(o.velocity);
        if (away > 130. || away < 1.2) continue;
        const bool wild = o.racer || o.loose;
        const double speed = wild ? pace : abs(o.speed);
        if (speed < 3. || (o.loose && (o.loose->asleep || !o.loose->upright()))) continue;
        const V fwd = normalize(V(o.m[0])), side = normalize(V(o.m[2])), v = wild ? V(o.velocity) : fwd * abs(o.speed);
        const auto n = road.at(o.s);
        for (int i = 0; i < 4; ++i) {
            Wheel w;
            w.at = at + fwd * ((i < 2 ? .62 : -.62) * o.length) + side * ((i % 2 ? 1. : -1.) * (o.width - .12)) + V(o.m[1]) * .03;
            const double u = -(w.at.x - n.x) * n.hz + (w.at.z - n.z) * n.hx;
            w.fwd = fwd, w.side = side, w.along = dot(v, fwd), w.across = dot(v, side), w.load = 1., w.front = i < 2, w.wet = wet;
            w.surface = w.along * (o.racer && !o.loose && i >= 2 ? 1.10 : 1.);
            w.on = ground(w.at.x, w.at.z, o.s, u);
            const double mire=exposedMire(road.world.wild,w.at.x,w.at.z);
            w.on.snow=smooth(.08,.88,traffic.cover(w.at.y))*(1.-road.tunnel(o.s,7.));
            w.on.mud=clip(mire*3.2)*(1.-w.on.snow);
            const double left=(1.-w.on.snow)*(1.-w.on.mud);
            w.on.stone*=left, w.on.earth*=left, w.on.grass*=left, w.on.leaves*=left, w.on.sand*=left, w.on.dust*=left;
            wheel(w, dt, .55 * smooth(130., 40., away));
        }
    }
}
void Spray::burst(V at, V velocity, double strength) {
    const auto near_ = road.nearest(at.x, at.z, at.y);
    const auto n = road.at(near_.s);
    const auto g = ground(at.x, at.z, near_.s, -(at.x - n.x) * n.hz + (at.z - n.z) * n.hx);
    const double loose = g.loose();
    if (loose < .1) return;
    for (int k = int(14 + 60 * strength); k-- > 0;) {
        Piece p{};
        double pick = rnd() * loose;
        p.kind = (pick -= g.stone) < 0. ? Chip : (pick -= g.earth) < 0. ? Clod : (pick -= g.grass) < 0. ? Blade : (pick -= g.snow) < 0. ? Snow : Leaf;
        const double a = rnd() * 6.283, r = rnd();
        p.at = p.from = at + V(cos(a), .05, sin(a)) * (.5 * rnd());
        p.vel = velocity * (.25 + .4 * rnd()) + V(cos(a), .7 + 1.2 * rnd(), sin(a)) * ((1. + 3.4 * strength) * (.3 + rnd()));
        p.size = float(.006 + .016 * r + .03 * r * r * r * r), p.life = float(2.5 + 3. * rnd()), p.seed = float(rnd()), p.rate = float((rnd() - .5) * 40.);
        put(p);
    }
    for (int k = int(3 + 7 * strength); k-- > 0;) cloud(at + V(bell() * .6, .1, bell() * .6), velocity * .18 + V(bell(), .5 + rnd(), bell()), at, .35 + .3 * rnd(), 1.8 + 2. * rnd(), clip(g.dust * (.4 + .5 * strength)));
}
void Spray::snowBurst(V crown, V velocity, double radius, double height, double strength) {
    // One call per sampled limb, with the branch's release velocity.
    const int clumps = int(4 + 10 * strength);
    for (int k = 0; k < clumps; ++k) {
        Piece p{};
        p.kind = Snow;
        const double a = rnd() * 6.2831853, rr = sqrt(rnd()) * radius, h = (rnd() - .35) * height;
        p.at = p.from = crown + V(cos(a) * rr, h, sin(a) * rr);
        p.vel = velocity + V(cos(a) * (.4 + 1.8 * rnd()), -.4 - 1.6 * rnd(), sin(a) * (.4 + 1.8 * rnd())) * (.65 + .6 * strength);
        const double r = rnd();
        p.size = float(.016 + .028 * r + .046 * r * r * r), p.life = float(2.4 + 2.8 * rnd());
        p.seed = float(rnd()), p.wet = 0.f, p.spin = float(rnd() * 6.28), p.rate = float((rnd() - .5) * 32.);
        put(p);
    }
    const int puffs = strength>.48 ? 2 : 1;
    for (int k = 0; k < puffs; ++k) {
        const double a = rnd() * 6.2831853, rr = sqrt(rnd()) * radius * .85;
        const V pos = crown + V(cos(a) * rr, (rnd() - .3) * height * .8, sin(a) * rr);
        const V vel = velocity * .45 + V(cos(a) * (.3 + .9 * rnd()), -.65 - 1.1 * rnd(), sin(a) * (.3 + .9 * rnd()));
        cloud(pos, vel, pos, .21 + .22 * rnd(), 1.45 + 1.8 * rnd(), clip(.21 + .38 * strength), true);
    }
}
void Spray::step(double dt, V wind) {
    if (dt <= 0.) return;
    vector<Piece> broken;
    for (auto& p : bits) {
        p.age += float(dt);
        if (p.down) continue;
        // Air stops the light and flat ones first.
        const double drag = p.kind == Blade || p.kind == Leaf ? 3.6 : p.kind == Sand ? 2.2 : p.kind == Snow ? clamp(.067 / max(.002f, p.size), .82, 8.) : .10 + .0012 / max(.004f, p.size);
        const V rel = p.vel - wind;
        p.vel -= rel * (1. - exp(-drag * dt));
        p.vel.y -= (p.kind == Blade || p.kind == Leaf ? 5.6 : 9.81) * dt;
        if (p.kind == Blade || p.kind == Leaf) p.vel += V(sin(p.age * 9.f + p.seed * 40.f), 0., cos(p.age * 7.f + p.seed * 60.f)) * (1.6 * dt);
        p.at += p.vel * dt, p.spin += float(p.rate * dt);
        if (p.vel.y > 0. && p.age > .05f) continue;
        const double bed = road.skin(p.at.x, p.at.z) + p.size * .4;
        if (p.at.y > bed) continue;
        p.at.y = bed;
        const double into = -p.vel.y;
        const bool hard = p.kind == Chip || (p.kind == Clod && p.size < .012f);
        if (hard && into > .9) {
            p.vel.y = into * (.18 + .22 * rnd()), p.vel.x = p.vel.x * (.45 + .3 * rnd()) + bell() * into * .2, p.vel.z = p.vel.z * (.45 + .3 * rnd()) + bell() * into * .2, p.rate *= .6f;
            continue;
        }
        // Break the parent up on impact. Leaving it next to all its
        // fragments created a second, intact layer of golf-ball-sized ice.
        if (p.kind == Snow && p.size > .016f && into > 1.4 && broken.size() <= 196) {
            for (int k=0;k<4;++k) {
                auto q=p;
                q.size*=float(.33+.18*rnd());
                q.vel=V(p.vel.x*.28+bell(),into*(.09+.17*rnd()),p.vel.z*.28+bell());
                q.seed=float(rnd()), q.age=0.f, q.life=float(.5+.8*rnd());
                broken.push_back(q);
            }
            if (p.size>.035f && into>2.8)
                cloud(p.at+V(0.,.06,0.), V(p.vel.x*.15,.33,p.vel.z*.15),p.from,.11+.09*rnd(),.81,.23,true);
            p.age=p.life+1.f;
            continue;
        }
        // A larger clod does not survive its landing.
        if (p.kind == Clod && p.size > .016f && into > 1.4 && broken.size() < 200)
            for (int k = 0; k < 4; ++k) {
                auto q = p;
                q.size *= float(.35 + .25 * rnd()), q.vel = V(p.vel.x * .4 + bell() * 1.4, into * (.2 + .3 * rnd()), p.vel.z * .4 + bell() * 1.4), q.seed = float(rnd()), q.age = p.age * .5f;
                broken.push_back(q);
            }
        p.down = true, p.flat = p.kind == Mud ? 1.f : p.kind == Blade || p.kind == Leaf ? .8f : .25f, p.vel = V(0.), p.life = max(p.life, p.age + 1.2f);
    }
    erase_if(bits, [&](const Piece& p) { return p.age > p.life || p.at.y < -1.; });
    for (auto& p : broken) if (bits.size() < size_t(most)) bits.push_back(p);
    for (auto& p : clouds) {
        p.age += float(dt);
        const V air = wind * .8 + V(sin(p.age * 1.3f + p.seed * 30.f), 0., cos(p.age * 1.1f + p.seed * 50.f)) * .35;
        p.vel += (air - p.vel) * (1. - exp(-1.5 * dt));
        // Powder settles through the wake. The finer fraction drifts farther.
        const double drift=p.kind==SnowDust ? -.18-.51*p.seed : .12;
        p.vel.y += (drift - p.vel.y) * (1. - exp(-1.1 * dt));
        if (p.kind==SnowDust && p.age>.1f && p.vel.y<0.) p.vel.y-=.72*dt;
        p.at += p.vel * dt, p.spin += float(p.rate * dt);
        if (const double y = road.world.height(p.at.x, p.at.z) + .06; p.at.y < y) p.at.y = y;
    }
    erase_if(clouds, [](const Piece& p) { return p.age > p.life; });
}
void Spray::collect(V eye, vector<Bit>& solid, vector<Bit>& soft) const {
    const auto pack = [](const Piece& p, double size, double much) {
        return Bit{glm::vec4(glm::vec3(p.at), float(size)), glm::vec4(glm::vec3(p.from), float(p.kind) + min(p.seed, .999f)), glm::vec4(glm::vec3(p.vel), float(much)), glm::vec4(p.spin, p.flat, p.age / p.life, p.wet)};
    };
    for (const auto& p : bits) {
        const double d = length(p.at - eye);
        // What is smaller than half a pixel is not worth a triangle.
        if (d > 90. || p.size / max(d, .1) < .00022) continue;
        solid.push_back(pack(p, p.size * smooth(1., .8, double(p.age / p.life)), 1.));
    }
    vector<pair<double, const Piece*>> far_;
    for (const auto& p : clouds) far_.push_back({length(p.at - eye), &p});
    sort(far_.begin(), far_.end(), [](auto& a, auto& b) { return a.first > b.first; });
    for (const auto& [d, p] : far_) {
        const double t = p->age / p->life;
        const bool snow=p->kind==SnowDust;
        const double expansion=1.+(snow ? 1.84 : 3.224)*sqrt(double(p->age));
        const double opacity=p->wet*smooth(0.,.05,t)*smooth(1.,.25,t);
        const double dilution=snow ? 1./(1.+.19*(expansion*expansion-1.)) : 1.;
        soft.push_back(pack(*p,p->size*expansion,opacity*dilution));
    }
}
} // namespace coast
