// Walls, furniture and plants that break, fall and come to rest.
#include "world_parts.h"
#include "paving.h"
namespace coast {

namespace {
double gravelSupport(const Road::Landscape::Object& o, const Farm::Blow& b) {
    V n = glm::angleAxis(-b.tilt,b.axis)*b.bed.normal;
    if (o.count != 96)
        return dot(glm::abs(n),o.half);
    // All 24 distinct corners occur on the last eight triangles.
    double extent = 0.;
    for (int i=72; i<96; ++i) {
        V corner(glm::make_vec3(o.source+3*i));
        extent = max(extent,dot(o.centre-corner,n));
    }
    return extent;
}

} // namespace
bool Farm::collapsed(int house) const {
    const auto& pieces = road.world.upper.at(house);
    if (pieces.empty())
        return false;
    auto it = impacts.find(pieces.front());
    return it != impacts.end() && it->second.broken();
}

void Farm::wake(int id, Blow& b) {
    if (!b.moving) {
        b.moving = true;
        activeImpacts.push_back(id);
    }
    ++damageRevision;
}

// The ground under a loose object may be far from the car. Cache the
// local grade and surface mix, not the car's last four tyre readings.
void Farm::sampleRoll(RollSurface& bed, V at, double spread) const {
    V delta = at - bed.sampled;
    if (dot(delta, delta) < spread * spread * .56 && abs(bed.rain - rollWet) < .035)
        return;
    bed.sampled = at;
    bed.rain = rollWet;
    bed.softness = 0.;
    bed.slick = rollWet;
    if (onQuay(at)) {
        bed.normal = up;
        return;
    }
    double level;
    if (int board = deckAt(at.x, at.z, at.y, level); board >= 0) {
        bed.normal = normalize(V(0., 1., -road.world.objects[board].lean));
        return;
    }
    auto slope = [&](V axis) {
        return clip((debrisFloor(at-axis) - debrisFloor(at+axis)) / (2.*spread), -2., 2.);
    };
    bed.normal = normalize(V(slope(V(spread,0,0)), 1., slope(V(0,0,spread))));
    auto patch = road.nearest(at.x,at.z,at.y);
    double s = patch.s, u = patch.u;
    if (road.bridge(s) && at.y < road.at(s).y - 1.2) {
        bed.softness = .67 + .3*rollWet;
        bed.slick = surface::soilWater(at.x,at.z,rollWet);
        return;
    }
    const auto ground = road.world.wild.soil(at.x, at.z);
    const bool away = road.offRoute(patch);
    const double hard=road.gravel(s) && abs(u)<road.at(s).hw+.4?0.:hardGround(road.world.wild,at.x,at.z);
    const double soil=(away?1.:road.loose(s,u))*(1.-hard);
    const auto pool = road.water(at.x, at.z);
    double wet = away ? surface::soilWater(at.x, at.z, rollWet) : road.surfaceWater(s, u, rollWet);
    const double gravel = pool.depth > 0. ? pool.gravel : .5 * ground.stones, grass = ground.grass * (1. - gravel);
    if (pool.depth > 0.) wet = max(wet, smooth(0., .025, pool.depth));
    double mud = smooth(.21,.78,wet) * (.92 - .34*grass);
    bed.softness = clip(soil * mix(.23 + .26*grass + .72*mud, .24, gravel));
    bed.slick = wet * (1. - soil);
}

glm::dmat3 Farm::Blow::wheelFrame() const {
    // A wheel released by an external impulse may not have a fork pose.
    // Orient the tread along travel even before the first ground contact.
    V forward = heading;
    if (dot(forward,forward) < .001) {
        forward = V(wheelVel.x,0.,wheelVel.z);
        if (dot(forward,forward) < .0001)
            forward = V(1.,0.,0.);
    }
    V n = bed.normal, axle = normalize(cross(forward,n));
    return {cross(n,axle), n*cos(lean) - axle*sin(lean), axle*cos(lean) + n*sin(lean)};
}

void Farm::fracture(int id, V dir, V point, double speed, bool propagate) {
    ++smashed;
    if (!supported.empty())
        releaseSupport(id);
    int load = road.world.objects[id].cargo;
    if (load >= 0) {
        splitLoad(cargo[load], dir, speed);
        return;
    }
    auto& state = impacts[id];
    wake(id, state);
    const auto& item = road.world.objects[id];
    state.contactDelay = .32;
    V axis = normalize(cross(up, dir));
    if (item.fitting()) {
        state.tilt = item.kind == "rail" ? clip(max(state.damage, speed / 28.), .36, 1.) : state.damage * .34;
        state.strike = point;
    }
    if (item.kind == "lamp")
        state.tilt = state.damage * .34 * dot(state.axis, axis);
    state.damage = 1;
    state.age = 0.;
    state.axis = axis;
    state.spin = clip(speed * .62, 2.4, 11.);
    state.base = item.centre;
    if (item.kind == "wall" || item.kind == "masonry" || item.kind == "lining")
        state.base.y = road.ground(state.base.x, state.base.z);
    state.velocity = dir * min(8., speed * .41) + up * min(3.8, speed * .12);
    if (item.kind == "rim")
        breach(id);
    if (road.world.wares.contains(id)) {
        scatterWares(id, dir, point, speed);
        if (item.kind == "stake") {
            // An uprooted post pulls the fixings out of both adjacent
            // sections. The next upright still carries the farther boards.
            for (int rail : road.world.fenceLinks.at(item.building)) {
                if (impacts.contains(rail) && impacts.at(rail).broken())
                    continue;
                fracture(rail, dir, item.centre, min(4., speed * .23), false);
            }
        }
        return;
    }
    if (item.kind == "marker" || item.kind == "vinepost" || item.kind == "rope") {
        state.spin = clip(speed * .94, 1., 18.);
        state.velocity *= .74;
        return;
    }
    if (item.jetty()) {
        bool deck = item.kind == "deck";
        source = point;
        snap = max(snap, clip(.29 + speed * .032));
        for (int j = 0; j < (deck ? 10 : 5); ++j) {
            if (fragments.size() >= 420)
                fragments.pop_front();
            double a = id * 1.28 + j * 2.4, z = j < 8 ? j * .25 - .875 : 0.;
            V origin = deck ? item.centre + V(j >= 8 ? (j == 8 ? .86 : -.86) : 0.,
                                              z * item.lean + state.lift - (j >= 8 ? .12 : 0.), z)
                            : point;
            V size = deck ? (j < 8 ? V(2.34, .084, .235) : V(.13, .16, 1.96)) : V(.49 + .11 * j, .12, .095);
            V kick = dir * min(4., speed * .19) + V(sin(a) * 1.35, .18 + .84 * cos(a), cos(a) * .88);
            fragments.push_back(
                {origin, kick, normalize(V(cos(a), .42, sin(a))), size, 0., sin(a) * 3.1, 0., false, .1});
        }
        if (!deck) {
            for (int panel : road.world.spans.at(item.building)) {
                auto& part = impacts[panel];
                if (part.broken())
                    continue;
                const auto& plank = road.world.objects[panel];
                double side = sign(item.centre.x - plank.centre.x);
                if (part.unsupported * side < 0.)
                    fracture(panel, dir, plank.centre, speed, false);
                else {
                    part.unsupported = side;
                    part.damage = max(part.damage, .33);
                    part.delay = 1.15;
                    wake(panel, part);
                }
            }
        }
        return;
    }
    if (item.kind == "scooter") {
        // The stand folds first. A broken fork releases the front wheel
        // without detaching the rear axle or losing either draw instance.
        state.axis = normalize(V(item.cosine, 0, -item.sine) + .26 * cross(up, dir));
        state.spin = clip(speed * .78, 3., 15.);
        state.detached = speed > 14.;
        state.wheelPos = V(item.wheels[12], item.wheels[13], item.wheels[14]);
        state.wheelVel = dir * min(11., speed * .63) + up * min(4., speed * .16) + state.axis * 1.15;
        state.heading = V(item.cosine, 0., -item.sine);
        state.wheelRate = dot(state.heading, state.wheelVel) / .215;
        state.contactDelay = .32;
        return;
    }
    if (item.kind == "lamp") {
        // The iron post tears free at its mounting. Keep the lantern
        // and the bracket attached to the shaft through the fall.
        state.base = item.centre - up * item.half.y;
        state.base.y = max(state.base.y, debrisFloor(state.base) + .082);
        state.spin = clip(.085 * speed, .82, 2.65);
        state.velocity = V(0.);
        startFall(id, state);
        source = point;
        knock = max(knock, clip(.18 + speed * .032));
        return;
    }
    if (item.kind=="tree" && item.buffer==WildSurvey::buffer) {
        const V foot=item.centre-up*item.half.y;
        // Break above the root collar and preserve the bumper's strike
        // height for both the upper stem and the fixed, torn stump.
        const double cut=clip(point.y-foot.y,.26,min(1.1,item.half.y));
        state.strike=point;
        state.strike.y=foot.y+cut;
        state.base=foot+up*cut;
        state.tilt=.022;
        state.velocity=V(0.);
        startFall(id,state);
        const double inertia=max(1.,falling.at(id).inertia);
        state.spin=clip(min(.062*speed,sqrt(.36*item.energy/inertia)),.18,2.);
        source=state.strike;
        snap=max(snap,clip(.28+speed*.026));
        shedBark(id,state,speed,1.);
        // The stump remains a short tapered obstacle under the tyres.
        const double r=item.half.x;
        for (int z=int(floor((foot.z-r-.33)/12.));z<=int(floor((foot.z+r+.33)/12.));++z)
            for(int x=int(floor((foot.x-r-.33)/12.));x<=int(floor((foot.x+r+.33)/12.));++x)
                fallen[x+4096*z].push_back({state.base-up*r,V(0.),r,r,0.});
        return;
    }
    if (item.tree()) {
        state.spin = clip(speed * .065, .73, 2.8);
        state.velocity.y = 0.;
        double y = road.ground(item.centre.x, item.centre.z);
        state.base.y = y + item.half.x * .52;
        startFall(id, state);
        source = point;
        snap = max(snap, clip(.19 + speed * .021));
    }
    // Small objects retain their actual upholstery and paint as they tumble.
    // Heavy sections split into separate chunks with independent inertia.
    bool heavy = item.stone();
    bool bay = item.kind == "masonry" && item.building >= 0;
    if (bay)
        breakBay(id, dir, point, speed, propagate);
    int amount = bay ? (propagate ? 7 : 2) : heavy ? 14 : item.kind == "hut" ? 11 : 3;
    unsigned seed = (unsigned(id) + 1) * 1717 + unsigned(speed * 244);
    auto rand = [&]() {
        seed = 1664525u * seed + 1013904223u;
        return double(seed >> 8) / 16777216.;
    };
    for (int j = 0; j < amount; j++) {
        if (fragments.size() >= 420)
            fragments.pop_front();
        V axis = normalize(V(rand() - .5, rand() + .15, rand() - .5));
        double extent = bay ? .046 + rand() * .086 : heavy ? .09 + rand() * .385 : .05 + rand() * .07;
        V shape = heavy ? V(extent, .55 * extent, extent * (.57 + rand() * .5))
                        : V(.21 + rand() * .58, extent, extent * .68);
        V velocity =
            dir * min(speed * .44, 3. + rand() * 7.) + V(rand() * 7. - 3.5, rand() * 5. + 1, rand() * 7. - 3.5);
        fragments.push_back({point + V(rand() - .5, rand() * .8, rand() - .5), velocity, axis, shape, 6. * rand(),
                             rand() * 15. - 7.5, 0., heavy});
        auto& chip = fragments.back();
        chip.keep = item.kind == "wall" && j % 3 == 0;
        chip.scree = chip.keep || item.kind == "slab" || cutRock(item);
        if (chip.scree && j % 3 != 0) {
            // Spall comes off the exposed face, while heavier pieces
            // carry part of the car's momentum through the opening.
            chip.velocity -= dir * (dot(chip.velocity, dir) + rand() * 3.8);
            chip.velocity.y += 1.3;
        }
    }
    if (!propagate || item.building < 0)
        return;
    const auto& walls = road.world.facades[item.building];
    const auto& shell = road.world.upper[item.building];
    if (walls.empty() || shell.empty())
        return;
    const auto& top = road.world.objects[shell.front()];
    // Project the surviving footings onto the four axes of the building
    // and the two corner diagonals. Equal lengths on opposite sides keep
    // the load centred. The same length on two adjacent sides can tip.
    V x(top.cosine, 0., -top.sine), z(top.sine, 0., top.cosine);
    V direction[] = {x, -x, z, -z, x + z, x - z, -x + z, -x - z};
    double extent[8]{};
    V centre(0.);
    double span = 0., bearing = 0.;
    for (int panel : walls) {
        const auto& bay = road.world.objects[panel];
        span += bay.half.x;
        auto b = impacts.find(panel);
        if (b != impacts.end() && b->second.broken())
            continue;
        double strength = 1. - .26 * (b == impacts.end() ? 0. : b->second.damage);
        bearing += bay.half.x * strength;
        V delta = bay.centre - top.centre;
        delta.y = 0.;
        centre += delta * (bay.half.x * strength);
        V edge = V(bay.cosine, 0., -bay.sine) * bay.half.x;
        for (int i = 0; i < 8; ++i)
            extent[i] = max(extent[i], dot(delta, direction[i]) + abs(dot(edge, direction[i])));
    }
    double margin = 1.;
    for (int i = 0; i < 8; ++i) {
        double radius = top.half.x * abs(dot(x, direction[i])) + top.half.z * abs(dot(z, direction[i]));
        margin = min(margin, extent[i] / max(.1, radius));
    }
    double demand = .38 + .19 * smooth(.52, .09, margin);
    if (!item.overhead() && bearing >= span * demand)
        return;
    auto& support = road.world.objects[walls.front()];
    double floor = support.centre.y - support.half.y + .24;
    V tipping = length(centre) > .05 ? cross(up, -normalize(centre)) : state.axis;
    loseFooting(top, floor, tipping);
    for (int panel : walls) {
        if (impacts[panel].broken())
            continue;
        const auto& bay = road.world.objects[panel];
        V out = bay.centre - top.centre;
        out.y = 0;
        fracture(panel, length(out) > .01 ? normalize(out) : dir, bay.centre, 7., false);
    }
    for (int part : shell) {
        auto& b = impacts[part];
        wake(part, b);
        b.damage = 1.;
        b.age = 0.;
        b.base = V(top.centre.x, floor, top.centre.z);
        b.axis = tipping;
    }
}

void Farm::splash(V point, double energy, V outward, V carry, double level) {
    if (energy < .035)
        return;
    point.y = level;
    if (splashes.size() >= 18) {
        // Preserve fresh car impacts in a cloud of small falling boards.
        auto it = find_if(splashes.begin(), splashes.end(),
                          [](const Splash& w) { return w.age > .77 || dot(w.outward, w.outward) < .1; });
        if (it == splashes.end())
            it = splashes.begin();
        splashes.erase(it);
    }
    splashes.push_back({point, 0., clip(energy), outward, carry});
    if (energy > splashSound) {
        splashSound = clip(energy);
        splashPoint = point;
    }
}

namespace {
// The back of a chair and the ends of a sunbed can touch down well
// before their centres. Project the original mesh onto the ground normal
// and apply a contact impulse at the lowest edge of the current pose.
void supportFurniture(const Road::Landscape::Object& o, Farm::Blow& b, double floor, double dt) {
    auto rotation = glm::angleAxis(b.tilt, b.axis);
    V vertical = glm::conjugate(rotation) * up;
    double lowest = 1e6;
    V contact(0.);
    int count = 0;
    for (int i = 0; i < o.count; ++i) {
        const float* v = o.source + i * 3;
        V d = V(v[0], v[1], v[2]) - o.centre;
        double y = dot(vertical, d);
        if (y < lowest - .002) {
            contact = V(0.);
            count = 0;
        }
        if (y <= lowest + .002) {
            lowest = min(lowest, y);
            contact += d;
            ++count;
        }
    }
    if (b.base.y + lowest > floor)
        return;
    b.base.y = floor - lowest;
    V arm = rotation * (contact / double(count));
    double inertia = max(.018, dot(o.half, o.half) / 3.);
    double lever = dot(cross(b.axis, arm), up);
    double incoming = max(0., -b.velocity.y - lever * b.spin);
    double impulse = (1. + .18 * smooth(.5, 3., incoming)) * incoming / (1. + lever * lever / inertia);
    b.velocity.y += impulse;
    b.spin += impulse * lever / inertia;
    V tangent = cross(b.axis, up);
    double slip = dot(b.velocity, tangent) + b.spin * arm.y;
    double friction = clip(-slip / (1. + arm.y * arm.y / inertia), -.58 * impulse, .58 * impulse);
    b.velocity += tangent * friction;
    b.spin = clip((b.spin + friction * arm.y / inertia) * exp(-dt * 3.8), -12., 12.);
    double drag = exp(-dt * 4.1);
    b.velocity.x *= drag;
    b.velocity.z *= drag;
}

} // namespace
void Farm::settle(double dt, const Car& car, double wet) {
    rollWet = wet;
    if (!rubble.empty() && hypot(car.v, car.vy) > .055)
        looseRubble(V(car.x, car.ride.active ? car.ride.y : road.ground(car.x,car.z), car.z), 3.45);
    if (!spills.empty())
        drain(dt);
    if (!shops.empty())
        marketStep(car, dt);
    for (auto& wave : splashes)
        wave.age += dt;
    while (!splashes.empty() && splashes.front().age > 1.45)
        splashes.pop_front();
    auto streamAt = [&](V pos) { return road.water(pos.x, pos.z); };
    auto drift = [&](V& pos, V& vel, double buoyancy, double area, double halfHeight = 0.) {
        vel.y -= dt * 9.81;
        double start = pos.y;
        pos += vel * dt;
        auto stream = streamAt(pos);
        double level = stream.depth > .002 ? stream.level : .055;
        if (pos.y - halfHeight >= level)
            return false;
        if (start - halfHeight >= level)
            splash(pos, area * glm::length(vel - stream.flow) * .15, V(0.), vel, level);
        double h = halfHeight > 0. ? clip(.5 + (level - pos.y) / (2. * halfHeight))
                                   : smooth(level, level - .12, pos.y);
        vel.y += dt * h * buoyancy;
        if (halfHeight > 0.)
            vel.y *= exp(-dt * h * 7.);
        vel = stream.flow + (vel - stream.flow) * exp(-dt * h * 3.1);
        return true;
    };
    // Keep permanent damage out of the 120 Hz simulation once it has settled.
    for (size_t i = 0; i < activeImpacts.size();) {
        int id = activeImpacts[i];
        auto& b = impacts.at(id);
        b.delay = max(0., b.delay - dt);
        b.contactDelay = max(0., b.contactDelay - dt);
        auto& item = road.world.objects[id];
        if ((item.jetty() || item.boards() || item.fitting()) && b.broken()) {
            b.moving = false;
            activeImpacts[i] = activeImpacts.back();
            activeImpacts.pop_back();
            continue;
        }
        if (item.kind == "deck") {
            // Flex along the span and lower only the edge that lost a pile.
            auto shape = [&] { return pair(lround(b.lift * 2000.), lround(b.tilt * 2000.)); };
            auto before = shape();
            double target = -.14 * abs(b.unsupported) - min(.082, .0035 * b.pressure);
            b.velocity.y += dt * (920. * (target - b.lift) - 37. * b.velocity.y);
            b.lift += dt * b.velocity.y;
            b.tilt += dt * 10. * (-.116 * b.unsupported - b.tilt);
            b.pressure = 0.;
            if (b.delay <= 0.) {
                b.lift = -.14 * abs(b.unsupported);
                b.tilt = -.116 * b.unsupported;
                b.velocity.y = 0.;
            }
            // Sub-millimetre changes at rest need no new shadow or GPU upload.
            if (before != shape() || b.delay <= 0.) {
                b.age += dt;
                ++damageRevision;
            }
        }
        bool wheelStill = !b.detached || (b.lean > 1.53 && dot(b.wheelVel,b.wheelVel) < .009);
        bool settled = !item.topples() && item.kind != "deck" && b.age >= 4. &&
                       (item.stone() || (wheelStill && dot(b.velocity,b.velocity) < .09 &&
                                        (item.kind != "gravel" || b.idle > .24)));
        if ((!b.broken() && b.delay <= 0.) || settled ||
            (item.topples() && b.tilt >= b.restAngle && b.lift <= 0. &&
             (item.kind!="tree" || item.buffer!=WildSurvey::buffer || b.velocity.y==0.))) {
            if (item.kind == "upper" && b.broken())
                collapsing.erase(item.building);
            if (b.broken() && !item.topples() && !item.stone()) {
                b.velocity = b.wheelVel = V(0.);
                b.spin = 0.;
                ++damageRevision;
                auto key = road.world.key(b.base.x, b.base.z);
                resting[key].push_back(id);
                if (b.detached) {
                    auto other = road.world.key(b.wheelPos.x, b.wheelPos.z);
                    if (other != key)
                        resting[other].push_back(id);
                }
            }
            b.moving = false;
            activeImpacts[i] = activeImpacts.back();
            activeImpacts.pop_back();
            continue;
        }
        ++i;
        if (!b.broken())
            continue;
        if (item.topples()) {
            moveTrunk(id, b, car, dt, wet);
            continue;
        }
        b.age += dt;
        if (item.kind == "upper")
            roofFall(id, b, b.age - dt);
        if (item.stone() && !item.overhead())
            continue; // Keep the dust clock running without another GPU upload.
        ++damageRevision;
        if (item.stone())
            continue;
        if (b.detached) {
            bool afloat = drift(b.wheelPos, b.wheelVel, 16.4, .36, b.tyreRadius());
            double floor = debrisFloor(b.wheelPos);
            if (b.wheelPos.y < floor + b.tyreRadius() / max(.5,b.bed.normal.y) + .003) {
                sampleRoll(b.bed, b.wheelPos, .16);
                V n = b.bed.normal;
                double vn = dot(n,b.wheelVel);
                V rolling = b.wheelVel - n*vn;
                // Linear gravity is already integrated by drift(). A share
                // of the downhill work goes into spinning the rim, I/mr² ≈ .68.
                double linear = mix(1./1.68,1.,sin(b.lean));
                rolling += (up - n*n.y) * (9.81*dt*(1.-linear));
                double speed = length(rolling);
                // A spinning wheel can keep its balance on a long descent.
                // Let a slow wheel start under gravity before it tips over.
                if (speed < .38 || b.lean > .83)
                    b.idle += dt;
                else if (speed > .58)
                    b.idle = max(0., b.idle - dt*2.);
                b.lean = .5*pi*smooth(.58,1.26,b.idle);
                double fallen = sin(b.lean);
                double braking = mix(b.bed.resistance(.024), b.bed.slide(.54), fallen);
                double retain = max(0.,1. - linear*braking*9.81*dt*n.y / max(.001,speed));
                rolling *= retain * exp(-dt * (.12 + .85*b.bed.softness + 3.9*fallen));
                if (speed > .06 && fallen < .88) {
                    V travel(rolling.x,0.,rolling.z);
                    if (dot(travel,travel) > .0001) {
                        travel = normalize(travel);
                        if (dot(travel,b.heading) < 0.) travel = -travel;
                        b.heading = normalize(mix(b.heading,travel, min(1.,dt*20.)));
                    }
                }
                double target = dot(rolling,b.wheelFrame()[0]) / .215;
                b.wheelRate = mix(b.wheelRate, target*(1.-fallen), min(1.,dt*26.));
                b.wheelPos.y = floor + b.tyreRadius()/max(.5,n.y);
                b.wheelVel = rolling + n*(vn < -.65 ? -vn*b.bed.bounce(.44) : max(0.,vn));
            } else {
                b.wheelRate *= exp(-dt*(afloat ? 3. : .12));
                if (afloat)
                    b.lean = mix(b.lean, pi*.5, min(1.,dt*4.));
            }
            b.wheelTurn += dt * b.wheelRate;
        }
        if (item.kind == "gravel") {
            drift(b.base,b.velocity,3.6,.06);
            // Compose the next rotation with the current pose. Replacing
            // the axis after a deflection would rotate every earlier turn.
            if (abs(b.spin) > .001) {
                V axis = cross(b.bed.normal,b.velocity);
                V about = dot(axis,axis) > .0004 ? normalize(axis) : b.axis;
                auto pose = normalize(glm::angleAxis(b.spin*dt,about) * glm::angleAxis(b.tilt,b.axis));
                if (pose.w < 0.)
                    pose = -pose;
                V imaginary(pose.x,pose.y,pose.z);
                double sine = length(imaginary);
                if (sine > 1.e-9)
                    b.axis = imaginary/sine;
                b.tilt = 2.*atan2(sine,pose.w);
            }
            double floor = debrisFloor(b.base);
            bool still = false;
            if (b.base.y < floor + .6)
                sampleRoll(b.bed,b.base,.12);
            V n = b.bed.normal;
            double support = b.base.y < floor + .6 ? gravelSupport(item,b) : 0.;
            if (b.base.y < floor + support / n.y + .002) {
                double vn = dot(b.velocity,n);
                V slide = b.velocity - n*vn;
                constexpr double linear = 1./1.4;
                slide += (up - n*n.y) * (9.81*dt*(1.-linear));
                double speed = length(slide);
                double loss = linear*b.bed.resistance(speed < .09 ? .125 : .073)*9.81*dt*n.y + .18*max(0.,-vn-.75);
                slide *= max(0.,1. - loss/max(.001,speed))*exp(-dt*(.39 + b.bed.softness));
                b.velocity = slide + n*(vn < -.63 ? -vn*b.bed.bounce(.34) : max(0.,vn));
                if (dot(slide,slide) > .0004)
                    b.spin = min(36.,length(slide)/max(.025,support));
                else
                    b.spin *= exp(-dt*15.);
                b.base.y = floor + support/n.y;
                still = dot(b.velocity,b.velocity) < .0025 && abs(b.spin) < .12;
            }
            b.idle = still ? b.idle + dt : 0.;
            continue;
        }
        bool floats = item.kind == "lounger" || item.kind == "chair" || item.kind == "rope";
        drift(b.base, b.velocity, floats ? 15.5 : 3.6, 1.);
        b.tilt += dt * b.spin;
        if (item.kind == "chair" || item.kind == "lounger" || item.kind == "marker" || item.kind == "vinepost" ||
            item.kind == "bollard" || item.kind == "parasol") {
            supportFurniture(item, b, debrisFloor(b.base), dt);
            continue;
        }
        bool table = item.kind == "bistro", lemon = item.kind == "lemon";
        double tableHeight = .38 * abs(cos(b.tilt)) + .33 * abs(sin(b.tilt));
        double floor = debrisFloor(b.base) + (item.kind == "rope"      ? .095
                                              : table                  ? tableHeight
                                              : lemon                  ? .24
                                              : item.kind == "scooter" ? .31
                                                                       : .19);
        if (b.base.y < floor) {
            b.base.y = floor;
            b.velocity.y = abs(b.velocity.y) * .22;
            b.velocity *= exp(-dt * 9.);
            b.spin *= exp(-dt * 7.);
            double target = item.kind == "scooter" ? 1.64 : (table || lemon) ? pi*.5 : pi;
            b.tilt += angle(target - b.tilt) * min(1.,dt*6.);
        }
    }
    if (!collapsing.empty() || !sectionHits.empty())
        sectionContacts(dt);
    sweep.clear();
    auto retire = [&](const Fragment& piece) {
        if (!piece.keep)
            return piece.age >= 14.;
        if (!piece.sleeping || piece.age < 1.8)
            return false;
        double dx = piece.pos.x - car.x, dz = piece.pos.z - car.z;
        return dx * dx + dz * dz > 4.5 * 4.5 || piece.age >= 14.;
    };
    bool expired = false;
    for (size_t index = 0; index < fragments.size(); ++index) {
        auto& f = fragments[index];
        f.age += dt;
        expired |= retire(f);
        f.rest = max(0., f.rest - dt);
        if (f.sleeping) {
            if (f.stone)
                continue;
            if (streamAt(f.pos).depth < f.size.y)
                continue;
            f.sleeping = false;
        }
        if (abs(f.spin) > .001)
            f.rotation = normalize(glm::angleAxis(f.spin * dt, f.axis) * f.rotation);
        // The projected draft includes both ends of the board. A long
        // plank meets the water long before its centre crosses sea level.
        auto align = [&](V target, double strength) {
            V n = f.rotation * up;
            if (dot(n, target) < 0.)
                n = -n;
            V axis = cross(n, target);
            if (dot(axis, axis) < 1e-9)
                return;
            Q turn = normalize(Q(1. + dot(n, target), axis.x, axis.y, axis.z));
            f.rotation = normalize(glm::slerp(Q(1., 0., 0., 0.), turn, clip(strength)) * f.rotation);
        };
        double level = .055;
        if (f.stone) {
            if (drift(f.pos, f.velocity, 4.2, f.size.y))
                f.spin *= exp(-dt * 3.);
        } else {
            f.velocity.y -= dt * 9.81;
            f.pos += dt * f.velocity;
            auto stream = streamAt(f.pos);
            bool creek = stream.depth > .002;
            if (creek)
                level = stream.level;
            if (f.pos.y < level + .065 + .5 * (f.size.x + f.size.y + f.size.z)) {
                double draft = .5 * dot(glm::abs(glm::conjugate(f.rotation) * up), f.size);
                double phase = f.pos.z * .93 + f.pos.x * .42 - seaTime * 2.14;
                double surface = creek ? level : .025 + .024 * sin(phase);
                double immersion = clip((surface + draft - f.pos.y) / max(.02, 2. * draft));
                if (immersion > 0.) {
                    if (!f.floating && f.velocity.y < -.9)
                        splash(f.pos, clip(-f.velocity.y * .21 * sqrt(f.size.x * f.size.z)), V(0.), f.velocity, level);
                    f.floating = true;
                    f.velocity.y += dt * 17.6 * immersion;
                    f.velocity.y *= exp(-dt * 12. * immersion);
                    V current(.06 + .16 * cos(phase), f.velocity.y, .13 + .11 * sin(phase));
                    if (creek)
                        current = stream.flow + up * f.velocity.y;
                    V d(f.pos.x - car.x, 0, f.pos.z - car.z);
                    double r2 = dot(d, d);
                    if (r2 < 20. && car.ride.active && car.ride.y < level + .265)
                        current +=
                            d * min(2.5, hypot(car.v, car.ride.vy) * .28) * smooth(20., 1., r2) / sqrt(.15 + r2);
                    f.velocity += (current - f.velocity) * (1. - exp(-dt * 4.3 * immersion));
                    f.spin *= exp(-dt * 8. * immersion);
                    align(normalize(V(-.01 * cos(phase), 1., -.023 * cos(phase))), dt * 18. * immersion);
                } else if (f.pos.y > surface + draft + .09)
                    f.floating = false;
            } else
                f.floating = false;
        }
        if (f.floating) {
            // A floating board can slide along the body but not through it.
            V axis = f.rotation * V(1., 0., 0.), across = f.rotation * V(0., 0., 1.);
            V ext = (glm::abs(axis) * f.size.x + glm::abs(across) * f.size.z) * .5;
            if (car.ride.active && abs(car.ride.y - level) < 1.4 && abs(car.x - f.pos.x) < 4. &&
                abs(car.z - f.pos.z) < 4.) {
                V fw(cos(car.h), 0, sin(car.h)), rt(-fw.z, 0, fw.x), d(f.pos.x - car.x, 0, f.pos.z - car.z);
                double x = dot(d, fw), z = dot(d, rt), y = car.ride.y + x * car.ride.pitch + z * car.ride.bank;
                auto reach = [&](V n) {
                    return .5 * (abs(dot(axis, n)) * f.size.x + abs(dot(across, n)) * f.size.z);
                };
                double a = min(car.nose() - x, x + car.tail()) + reach(fw), b = car.width() - abs(z) + reach(rt);
                if (y < level + .095 && y > level - 1.335 && a > 0. && b > 0.) {
                    V n = a < b ? fw * sign(x - car.centre()) : rt * sign(z);
                    double speed = dot(fw * car.v + rt * car.vy - f.velocity, n);
                    f.velocity += n * clip(speed, 0., 5.);
                    f.pos += n * min(.14, .45 * min(a, b));
                }
            }
            sweep.push_back({index, f.pos - ext, f.pos + ext});
        }
        V vertical = glm::abs(glm::conjugate(f.rotation) * up);
        double floor = debrisFloor(f.pos) + .5 * dot(vertical, f.size);
        if (f.pos.y < floor) {
            f.pos.y = floor;
            f.floating = false;
            if (f.scree) {
                sampleRoll(f.bed, f.pos, .26);
                V n = f.bed.normal;
                double vn = dot(f.velocity, n);
                V slide = f.velocity - n * vn;
                double speed = length(slide);
                double mu = f.clay >= 0. ? f.bed.slide(speed < .12 ? .47 : .36)
                                         : f.bed.resistance(speed < .12 ? .19 : .12);
                double friction = mu * 9.81 * dt * n.y + .21 * max(0., -vn - 1.);
                slide *= max(0., 1. - friction / max(.001, speed)) * exp(-dt * (.6 + f.bed.softness));
                f.velocity = slide + n * (vn < -.82 ? -vn * f.bed.bounce(.31) : max(0., vn));
                V axis = cross(n, slide);
                if (speed > .16 && length(axis) > .01) {
                    f.axis = normalize(axis);
                    f.spin = min(26., length(slide) / max(.06, .37 * f.size.x));
                } else
                    f.spin *= exp(-dt * 13.);
                if (f.clay >= 0. && speed < .9 && abs(vn) < 1.2) {
                    // A brick balances on a face, not on one chipped
                    // corner. Keep its yaw and follow the actual slope.
                    align(n, dt * (18. + 12. * smooth(.9, .12, speed)));
                    if (speed < .09 && abs(f.spin) < .12)
                        align(n, 1.);
                    V projected = glm::abs(glm::conjugate(f.rotation) * n);
                    f.pos.y = debrisFloor(f.pos) + .5 * dot(projected, f.size) / max(.55, n.y);
                }
            } else {
                if (!f.stone)
                    align(up, dt * 25.);
                f.velocity.y = abs(f.velocity.y) * .31;
                f.velocity *= exp(-dt * 18.);
                f.spin *= exp(-dt * 13.);
            }
            if (length(f.velocity) < .09 && abs(f.spin) < .12) {
                f.sleeping = true;
                f.velocity = {};
                if (!f.stone)
                    align(up, 1.);
            }
        }
    }
    // At the waterline, buoyancy keeps each plank on the same plane.
    // Use the existing debris sweep, then test both boards' local axes.
    sort(sweep.begin(), sweep.end(), [](const Bounds& a, const Bounds& b) { return a.lo.x < b.lo.x; });
    for (size_t i = 0; i < sweep.size(); ++i) {
        const auto& left = sweep[i];
        auto& a = fragments[left.id];
        for (size_t j = i + 1; j < sweep.size() && sweep[j].lo.x < left.hi.x; ++j) {
            const auto& right = sweep[j];
            if (right.lo.z >= left.hi.z || right.hi.z <= left.lo.z)
                continue;
            auto& b = fragments[right.id];
            if (abs(a.pos.y - b.pos.y) > .15)
                continue;
            auto A = glm::mat3_cast(a.rotation), B = glm::mat3_cast(b.rotation);
            V delta = a.pos - b.pos, normal(0.);
            double depth = 1e6;
            for (V n : {A[0], A[2], B[0], B[2]}) {
                n.y = 0.;
                if (dot(n, n) < 1e-6)
                    continue;
                n = normalize(n);
                double sep = dot(n, delta);
                double overlap = .5 * (dot(glm::abs(n * A), a.size) + dot(glm::abs(n * B), b.size)) - abs(sep);
                if (overlap < depth) {
                    normal = sep >= 0. ? n : -n;
                    depth = overlap;
                }
                if (overlap <= 0.)
                    break;
            }
            if (depth <= 0.)
                continue;
            double ma = a.size.x * a.size.y * a.size.z, mb = b.size.x * b.size.y * b.size.z;
            V shift = normal * (min(.085, depth * .54) / (ma + mb));
            a.pos += shift * mb;
            b.pos -= shift * ma;
            V dv = normal * (1.08 * max(0., dot(b.velocity - a.velocity, normal)) / (ma + mb));
            a.velocity += dv * mb;
            b.velocity -= dv * ma;
        }
    }
    if (expired)
        erase_if(fragments, [&](const Fragment& piece) {
            if (!retire(piece))
                return false;
            if (piece.keep) {
                rubble[road.world.key(piece.pos.x, piece.pos.z)].push_back(
                    {piece.pos, piece.size, piece.rotation, piece.clay, -1});
            }
            return true;
        });
}

// Contact and recovery share the same time step. Analytical critical
// damping stays stable when a frame is late or the car pauses on a bush.
void Farm::bendPlants(double dt, Car& car, Lom& lom) {
    brushTime += dt;
    if (brushTime < 1. / 60. - 1.e-9) return;
    dt = brushTime;
    brushTime = 0.;
    rustleDelay = max(0., rustleDelay - dt);
    double loudest = 0.;
    V at{};
    const auto& terrain = road.world;
    for (auto i = pressed.begin(); i != pressed.end();) {
        auto& v = i->second;
        if (v.flexible) {
            const double target = max(v.pressure, v.set);
            const double w = target > v.bend ? 39. : 8.7;
            const double x = v.bend - target, q = v.rate + w*x, decay = exp(-w*dt);
            v.bend = float(clip(target + (x + q*dt)*decay, 0., .985));
            v.rate = float((v.rate - w*q*dt)*decay);
            v.set *= float(exp(-dt*.39));
            bool resting = target < .004 && v.bend < .005 && abs(v.rate) < .03;
            v.pressure = 0;
            ++brushRevision;
            if (resting) i = pressed.erase(i);
            else ++i;
            continue;
        }
        v.hold -= float(dt);
        if (v.hold > 0.f) {
            ++i;
            continue;
        }
        auto& shrub = terrain.plants[i->first];
        v.bend -= float(dt * (shrub.tuft ? .49 : .15));
        ++brushRevision;
        if (v.bend <= .01)
            i = pressed.erase(i);
        else
            ++i;
    }
    if (car.ride.airborne() || !car.ride.active)
        return;
    double cx = cos(car.h), cz = sin(car.h), speed = hypot(car.v, car.vy);
    const double dx = (cx * car.v - cz * car.vy) / max(.1, speed), dz = (cz * car.v + cx * car.vy) / max(.1, speed);
    double drag = 0.;
    // At high speeds include the distance travelled between vegetation checks.
    double reach = 4.5 + speed * dt;
    for (int iz = int(floor((car.z - reach) / 12.)); iz <= int(floor((car.z + reach) / 12.)); ++iz)
        for (int ix = int(floor((car.x - reach) / 12.)); ix <= int(floor((car.x + reach) / 12.)); ++ix) {
            auto group = terrain.vegetation.find(ix + 4096 * iz);
            if (group == terrain.vegetation.end())
                continue;
            for (int key : group->second) {
                const auto& p = terrain.plants[key];
                const float* m = p.matrix;
                V base = m ? V(m[12], m[13], m[14]) : terrain.flowers.at(key).root;
                double x = base.x - car.x, z = base.z - car.z;
                double t = clip(-(x * dx + z * dz), 0., speed * dt);
                x += t * dx;
                z += t * dz;
                double along = cx * x + cz * z, side = cx * z - cz * x;
                double y = car.ride.y + car.ride.pitch * along + car.ride.bank * side - base.y;
                if (y > p.height + .03 || y < -.45)
                    continue;
                double clearance = min({car.nose() - along, along + car.tail(), car.width() - abs(side)});
                if (clearance < -p.radius)
                    continue;
                const bool local = !p.tuft && m && p.buffer == WildSurvey::buffer;
                const double a = clip(along,-car.tail(),car.nose()) - along;
                const double b = clip(side,-car.width(),car.width()) - side;
                // A corner must actually reach the foliage. Two rectangular
                // bands used independently include a phantom corner contact.
                if (local && clearance < 0.) clearance = -hypot(a,b);
                double through = smooth(-p.radius, .12, clearance);
                double tyre = smooth(.26 + .27 * p.radius, .12, abs(abs(side) - .825));
                if (!m && p.tuft) {
                    // Short poppies fit below the floorpan. Only flatten
                    // them along the swept path of a loaded tyre.
                    tyre = 0.;
                    for (int w = 0; w < 4; ++w) {
                        if (car.ride.load[w] < .04)
                            continue;
                        double a = base.x - car.x - cx * car.axle(w) + cz * car.trackOffset(w);
                        double b = base.z - car.z - cz * car.axle(w) - cx * car.trackOffset(w);
                        double back = clip(-(a * dx + b * dz), 0., speed * dt);
                        tyre = max(tyre, smooth(.23, .09, hypot(a + dx * back, b + dz * back)));
                    }
                }
                double target =
                    through * (p.tuft ? .32 + .65 * tyre : .62 + .24 * tyre + .12 * smooth(1., 12., speed));
                if (target < .04 || (p.tuft && tyre < .08))
                    continue;
                if (pressed.size() >= 768 && !pressed.contains(key))
                    continue;
                auto& v = pressed[key];
                if (local) {
                    if (!v.flexible && v.hold > 0.) continue;
                    const bool starting = !v.flexible || (v.rate < -.07f && target > v.bend + .055);
                    const double r = max(.10, double(p.radius));
                    const double ex = (cx*a-cz*b)/r, ez = (cz*a+cx*b)/r;
                    double fx = dx-.84*ex, fz = dz-.84*ez;
                    const double f = hypot(fx,fz);
                    if (f < .08) fx=cx, fz=cz;
                    else fx/=f, fz/=f;
                    const float follow = starting ? 1.f : float(1.-exp(-dt*24.));
                    v.contactX += follow*(float(ex)-v.contactX);
                    v.contactZ += follow*(float(ez)-v.contactZ);
                    if (starting || speed > .22) {
                        v.dx += follow*(float(fx)-v.dx);
                        v.dz += follow*(float(fz)-v.dz);
                    }
                    v.flexible = true;
                    v.pressure = float(target);
                    // A tyre over the centre leaves a slow residual bend.
                    // Mere brushing of the tips springs back immediately.
                    v.set = max(v.set, float(.68*tyre*smooth(.49,.95,target)*target));
                    drag += max(0., target-v.bend)*clip(p.height*.26,.04,.80)*min(speed*.025,.15);
                    if (speed > .58 && rustleDelay <= 0. && target > v.bend+.032) {
                        const double energy = (34.+speed*speed*6.)*sqrt(target-v.bend)*clip(p.height,.4,2.);
                        if (energy > loudest) {
                            loudest=energy;
                            at=base+V(ex*r,p.height*.52,ez*r);
                        }
                    }
                    ++brushRevision;
                    continue;
                }
                v.hold = max(v.hold, float(p.tuft ? (car.z < -325. ? 300. : 1.7) : 2. + 12. * target));
                if (v.bend >= target - .008)
                    continue;
                if (!p.tuft)
                    drag += max(0., target - v.bend) * clip(p.height * .32, .04, .91) * min(speed * .025, .17);
                v.bend = float(target);
                v.dx = float(dx - cz * .34 * sign(side));
                v.dz = float(dz + cx * .34 * sign(side));
                ++brushRevision;
            }
        }
    if (loudest > 10. && lom.noises.size() < 64) {
        lom.noises.push_back({at,Lom::Leaf,loudest,false});
        ++rustles;
        rustleDelay=.22+.08*clip(1.-speed*.06);
    }
    double retain = 1. - min(drag, dt * 2.1) / max(.5, speed);
    car.v *= retain;
    car.vy *= retain;
}

} // namespace coast
