#include "game.h"
#include <glm/gtc/type_ptr.hpp>
namespace coast {
namespace {
V rightOf(V a) { return {-a.z, 0., a.x}; }
double sq(double x) { return x * x; }
}
double Slope::random() {
    seed = seed * 1664525u + 1013904223u;
    return double(seed >> 8) / 16777216.;
}
double Slope::height(double x, double z) const { return road.world.height(x, z); }
V Slope::normal(double x, double z, double step) const {
    return normalize(V(height(x - step, z) - height(x + step, z), 2. * step, height(x, z - step) - height(x, z + step)));
}
glm::dmat4 Slope::Boulder::matrix() const {
    return glm::translate(glm::dmat4(1.), pos) * glm::mat4_cast(turn * inverse(homeTurn)) * glm::translate(glm::dmat4(1.), -homeCentre) * glm::dmat4(glm::make_mat4(home));
}
void Slope::wake(int stone, int object, const float* home, V centre, V half, double yaw, double weight, V velocity) {
    if (count_if(boulders.begin(), boulders.end(), [](const Boulder& b) { return b.stone >= 0; }) >= mostWoken) {
        auto old = boulders.end();
        for (auto it = boulders.begin(); it != boulders.end(); ++it)
            if (it->stone >= 0 && it->asleep && (old == boulders.end() || length(it->pos - centre) > length(old->pos - centre))) old = it;
        if (old == boulders.end()) return;
        giveBack(*old), boulders.erase(old);
    }
    Boulder b;
    b.stone = stone, b.object = object, b.home = home, b.half = half, b.weight = weight;
    b.pos = b.homeCentre = centre, b.turn = b.homeTurn = glm::angleAxis(yaw, V(0., 1., 0.));
    b.radius = cbrt(half.x * half.y * half.z), b.velocity = velocity;
    b.spin = cross(V(0., 1., 0.), velocity) / max(.12, b.radius) * .6;
    if (object >= 0) const_cast<Road::Landscape&>(road.world).objects[object].centre.y -= 400.;
    boulders.push_back(b);
}
void Slope::giveBack(Boulder& b) {
    if (b.stone < 0) return;
    auto& world = const_cast<Road::Landscape&>(road.world);
    if (b.object >= 0) world.objects[b.object].centre.y += 400.;
    else
        for (auto& p : world.pebbles[int(floor(b.homeCentre.x / 12.)) + 4096 * int(floor(b.homeCentre.z / 12.))])
            if (p.instance == b.stone) p.away = false;
    b.stone = -1;
}
// How far the stone reaches down along a direction: an egg with three different axes.
double Slope::reach(const Boulder& b, V n) const {
    if (b.stone < 0) return b.radius * .86;
    const auto m = glm::mat3_cast(b.turn);
    return .92 * sqrt(sq(b.half.x * dot(m[0], n)) + sq(b.half.y * dot(m[1], n)) + sq(b.half.z * dot(m[2], n)));
}
// A tyre that runs over a loose stone squeezes it out to the side.
void Slope::tread(const Car& c) {
    if (!c.stance.on || hypot(c.v, c.vy) < 2.5 || c.ride.airborne()) return;
    auto& world = const_cast<Road::Landscape&>(road.world);
    const V front(cos(c.h), 0., sin(c.h)), side = rightOf(front);
    for (int w = 0; w < 4; ++w) {
        const V at = V(c.x, 0., c.z) + front * c.axle(w) + side * c.trackOffset(w);
        const auto it = world.pebbles.find(int(floor(at.x / 12.)) + 4096 * int(floor(at.z / 12.)));
        if (it == world.pebbles.end()) continue;
        for (auto& p : it->second) {
            const double weight = 2500. * 4.1 * p.half.x * p.half.y * p.half.z, dx = p.centre.x - at.x, dz = p.centre.z - at.z;
            if (p.away || weight > 420. || dx * dx + dz * dz > sq(.12 + max(p.half.x, p.half.z)) || abs(p.centre.y - c.ride.y) > 1.2) continue;
            const double out = dx * side.x + dz * side.z, pace = hypot(c.v, c.vy), kick = min(6., pace * .16) * 60. / (60. + weight);
            p.away = true;
            wake(p.instance, -1, p.matrix, p.centre, p.half, p.yaw, weight,
                 side * (out >= 0. ? 1. : -1.) * kick * (.5 + random()) - front * (c.v > 0. ? 1. : -1.) * kick * (.2 + .7 * random()) + V(0., kick * (.25 + .4 * random()), 0.));
            if (knocks.size() < 24) knocks.push_back({p.centre, clip(.05 + pace * .012), .25});
            break;
        }
    }
}
void Slope::clear() {
    for (auto& b : boulders) giveBack(b);
    boulders.clear();
    billows.clear();
    knocks.clear();
    front.clear();
    roar = hazard = 0.;
    quiet = 12.;
    fresh = -1;
}
bool Slope::moving() const {
    return !front.empty() || any_of(boulders.begin(), boulders.end(), [](const Boulder& b) { return !b.asleep; });
}
void Slope::puff(V at, V velocity, double size, double life, double density, bool snow) {
    if (billows.size() >= size_t(mostBillows)) return;
    billows.push_back({at, velocity, 0., life, size, density, random(), snow});
}
bool Slope::source(Kind kind, V target, const Load& load, V& from, V& aim) {
    // Look for a steep place above, then follow the fall line down and keep the one that passes closest.
    const double y0 = height(target.x, target.z);
    double best = kind == Rocks ? 13. : 34.;
    const double turn = random() * 2. * pi;
    for (int k = 0; k < 44; ++k) {
        const double a = turn + k * 2.39996323, d = kind == Rocks ? 34. + 3.9 * k : 80. + 6.5 * k;
        const V at(target.x + cos(a) * d, 0., target.z + sin(a) * d);
        const auto& wild = road.world.wild;
        if (!wild.ground.covers(at.x, at.z)) continue;
        const double y = height(at.x, at.z), rise = y - y0;
        if (rise < (kind == Rocks ? 17. : 45.) || rise < d * .30) continue;
        const V n = normal(at.x, at.z, 3.);
        const double steep = hypot(n.x, n.z) / max(.05, n.y);
        // A slab needs snow that holds: the same limit as the drawn cover, bare from 46 degrees on.
        if (kind == Rocks ? steep < .62 : steep < .46 || load.cover(y) * smooth(1.55, .5, steep) < .5) continue;
        // The same forces as in the fall itself, in coarse steps: what stops short is no use.
        V p(at.x, y, at.z), v = V(n.x, 0., n.z) * (3. / max(.05, hypot(n.x, n.z)));
        double miss = 1e9;
        V closest(0.);
        for (int i = 0; i < 90; ++i) {
            const V m = normal(p.x, p.z, 2.5);
            v += V(m.x, 0., m.z) * m.y * 9.81 * .2;
            const double pace = hypot(v.x, v.z);
            v *= max(0., 1. - (kind == Rocks ? 3.3 + .0125 * pace * pace : 1.2 + .0060 * pace * pace) * .2 / max(pace, .05));
            if (pace < .9) break;
            p += v * .2;
            p.y = height(p.x, p.z);
            const double off = hypot(p.x - target.x, p.z - target.z);
            if (off < miss) miss = off, closest = p;
        }
        if (miss < best) {
            best = miss;
            from = V(at.x, y, at.z);
            aim = closest;
        }
    }
    return best < (kind == Rocks ? 13. : 34.);
}
bool Slope::release(Kind kind, V target, const Load& load) {
    V from, aim;
    if (!source(kind, target, load, from, aim)) return false;
    const V down = normalize(V(aim.x - from.x, 0., aim.z - from.z)), across(-down.z, 0., down.x);
    const int count = kind == Rocks ? 7 + int(8 * random()) : 16;
    // The oldest resting stones make room.
    int over = int(count_if(boulders.begin(), boulders.end(), [](const Boulder& b) { return b.stone < 0; })) + count - mostBoulders;
    erase_if(boulders, [&](const Boulder& b) { return b.stone < 0 && over-- > 0; });
    for (int i = 0; i < count; ++i) {
        Boulder b;
        b.snow = kind == Snow;
        // Many small ones, few large ones.
        b.radius = b.snow ? .22 + .55 * random() * random() : .16 + .80 * pow(random(), 2.6);
        const double x = from.x + across.x * (random() - .5) * (b.snow ? 26. : 7.) + down.x * random() * 5.;
        const double z = from.z + across.z * (random() - .5) * (b.snow ? 26. : 7.) + down.z * random() * 5.;
        b.pos = V(x, height(x, z) + b.radius + (b.snow ? .2 : 1.6 * random()), z);
        b.velocity = down * (b.snow ? 6. + 5. * random() : 1.5 + 3. * random()) + across * (random() - .5) * 1.6;
        b.spin = across * (-b.velocity.x * down.x - b.velocity.z * down.z) / b.radius;
        b.turn = glm::angleAxis(random() * 6.283, normalize(V(random() - .5, random() - .4, random() - .5)));
        b.model = int(3. * random());
        b.age = -random() * (b.snow ? .2 : 1.3); // they do not all let go at once
        boulders.push_back(b);
    }
    if (kind == Snow) {
        front.clear();
        for (int i = 0; i < lanes; ++i) {
            const double o = (i - (lanes - 1) * .5) * 4.6;
            Lane l;
            l.pos = from + across * o;
            l.pos.y = height(l.pos.x, l.pos.z);
            l.velocity = down * 9.;
            l.alive = 24.;
            front.push_back(l);
        }
        ++slides;
    } else {
        for (int i = 0; i < 5; ++i)
            puff(from + across * (random() - .5) * 7. + V(0., 1., 0.), down * 2.5, 2.1, 3.2, .38, false);
        ++falls;
    }
    knocks.push_back({from, .8, 1.});
    fresh = kind;
    return true;
}
void Slope::fly(Boulder& b, double dt) {
    b.age += dt;
    if (b.age < 0.) return;
    b.velocity.y -= 9.81 * dt;
    b.pos += b.velocity * dt;
    const double bed = road.skin(b.pos.x, b.pos.z), bed0 = max(.6, b.radius);
    const V lie = normalize(V(road.skin(b.pos.x - bed0, b.pos.z) - road.skin(b.pos.x + bed0, b.pos.z), 2. * bed0, road.skin(b.pos.x, b.pos.z - bed0) - road.skin(b.pos.x, b.pos.z + bed0)));
    const double depth = bed + reach(b, b.stone < 0 ? V(0., 1., 0.) : lie) / (b.stone < 0 ? 1. : max(.5, lie.y)) - b.pos.y;
    if (depth > 0.) {
        V n = lie;
        if (b.stone >= 0) {
            // It comes to rest on its broad side.
            const auto m = glm::mat3_cast(b.turn);
            const int k = b.half.x < b.half.y && b.half.x < b.half.z ? 0 : b.half.y < b.half.z ? 1 : 2;
            const V flat = m[k] * (dot(m[k], n) < 0. ? -1. : 1.), about = cross(flat, n);
            const double off = length(about), calm = smooth(3.2, .6, length(b.velocity));
            if (off > 1e-4) b.turn = normalize(glm::angleAxis(asin(min(1., off)) * min(1., 7. * calm * dt), about / off) * b.turn);
        }
        b.pos.y += depth;
        // Corners of the stone and the ground: every touch throws it a little differently.
        const double pace = length(b.velocity);
        if (pace > 2.) n = normalize(n + V(random() - .5, 0., random() - .5) * .34 * smooth(2., 9., pace));
        const double into = dot(b.velocity, n);
        if (into < 0.) {
            const auto soil = road.world.wild.soil(b.pos.x, b.pos.z);
            const double soft = b.snow ? 1. : clip(soil.grass * .8 + soil.snow);
            const double spring = into < -1.2 ? mix(.42, .16, soft) : 0.;
            b.velocity -= n * into * (1. + spring);
            const V slide = b.velocity - n * dot(b.velocity, n);
            // A blow turns sliding into rolling and takes its share. A stone that rolls on loses only the drag below.
            if (into < -.5) b.velocity -= slide * min(.36, .024 * -into) * mix(.8, 1.4, soft);
            b.spin = .45 * b.spin + .55 * cross(n, slide) / b.radius;
            if (into < -1.6) {
                const double strength = clip(-into * .055 * (.4 + b.radius));
                if (knocks.size() < 24) knocks.push_back({b.pos, strength * (b.snow ? .25 : 1.), b.radius});
                if (into < -3.) puff(b.pos, b.velocity * .22 + V(0., .5, 0.), .55 + b.radius * 1.3, 1.5 + random(), b.snow ? .42 : .24, b.snow);
                // Blocks of snow break up as they come down.
                if (b.snow && into < -6.) b.radius *= .90;
            }
        }
    }
    // A stone that skips along the ground rubs on it all the same.
    if (depth > -.10) {
        const double speed = length(b.velocity);
        // Corners wear off and gaps between other stones catch what is still on its way after a while.
        // Rolling comes to an end on slopes below about seventeen degrees, sooner for small stones in the grass.
        const double drag = ((b.snow ? 2.1 : 3.0 + .7 * smooth(.6, .2, b.radius)) + .0085 * speed * speed + (b.snow ? .40 * max(0., b.age - 10.) : .22 * max(0., b.age - 13.))) * dt;
        b.velocity *= max(0., 1. - drag / max(speed, .05));
        b.rest = speed < .45 ? b.rest + dt : 0.;
        if (b.rest > .35) {
            b.asleep = true;
            b.velocity = b.spin = V(0.);
        }
    }
    const double rate = length(b.spin);
    if (rate > .01) b.turn = normalize(glm::angleAxis(rate * dt, b.spin / rate) * b.turn);
    // A trunk turns a stone aside and takes most of its way.
    if (!b.asleep && b.radius > .2) {
        const auto& world = road.world;
        auto it = world.cells.find(int(floor(b.pos.x / 12.)) + 4096 * int(floor(b.pos.z / 12.)));
        if (it != world.cells.end())
            for (int id : it->second) {
                const auto& o = world.objects[id];
                if (o.kind != "tree") continue;
                const V off(b.pos.x - o.centre.x, 0., b.pos.z - o.centre.z);
                const double d = length(off), gap = o.half.x + b.radius * .9;
                if (d >= gap || d < 1e-6) continue;
                const V n = off / d;
                b.pos += n * (gap - d);
                const double into = dot(b.velocity, n);
                if (into >= 0.) continue;
                b.velocity -= n * into * 1.35;
                b.velocity *= .62;
                if (into < -2. && knocks.size() < 24) knocks.push_back({b.pos, clip(-into * .05), .3});
            }
    }
    if (b.pos.y < -20. || (b.radius < .12 && b.stone < 0)) b.gone = true;
}
void Slope::collide(Boulder& b, Car& c, Bodywork* work, bool protectedCar) {
    if (b.age < 0. || b.radius < .17 || (b.asleep && b.stone >= 0 && b.pos.y + b.radius < c.ride.y + .16)) return;
    const V front(cos(c.h), 0., sin(c.h)), side = rightOf(front);
    const V centre(c.x, (c.ride.active ? c.ride.y : road.world.height(c.x, c.z)) + .62, c.z);
    const V d = b.pos - centre;
    if (dot(d, d) > sq(4. + b.radius)) return;
    const V local(dot(d, front), d.y, dot(d, side));
    const V nearest(clip(local.x, -c.tail(), c.nose()), clip(local.y, -.42, .66), clip(local.z, -c.width(), c.width()));
    V gap = local - nearest;
    double off = length(gap);
    if (off >= b.radius) return;
    // From the stone to the body, level: the wheels keep the car on the ground.
    V n = off > 1e-6 ? -gap / off : V(0., 0., local.z > 0. ? -1. : 1.);
    const bool roof = n.y < -.75;
    n.y = roof ? n.y : 0.;
    if (length(n) < .2) return;
    n = normalize(n);
    const V world = front * n.x + V(0., n.y, 0.) + side * n.z;
    const V arm = front * nearest.x + side * nearest.z;
    const V body = front * c.v + side * c.vy + c.r * rightOf(arm);
    const double closing = -dot(body - b.velocity, world);
    const double depth = b.radius - off, mr = b.mass(), mc = c.impactMass;
    b.asleep = false;
    b.rest = 0.;
    const double give = mc / (mc + mr);
    b.pos -= world * depth * (roof ? 1. : give);
    if (!roof && !protectedCar) {
        c.x += world.x * depth * (1. - give);
        c.z += world.z * depth * (1. - give);
    }
    if (closing <= 0.) return;
    const double impulse = (b.snow ? 1.02 : 1.16) * closing / (1. / mc + 1. / mr);
    b.velocity -= world * impulse / mr;
    b.velocity.y += min(2.2, .10 * closing) * (roof ? 0. : 1.);
    if (protectedCar) return;
    const double kick = impulse / mc;
    if (!roof) {
        c.v += dot(world, front) * kick;
        c.vy += dot(world, side) * kick;
        c.r = clip(c.r + clip(dot(rightOf(arm), world) * kick * .30, -.7, .7), -3., 3.);
    }
    c.shake = max(c.shake, clip(kick * .22 + closing * .012, 0., .8));
    if (closing > 1.2) {
        ++hits;
        // A stone hurts by its own speed as well as by what it does to the car's.
        const double felt = b.snow ? kick : min(closing, kick + .32 * closing * smooth(.18, .7, b.radius));
        if (work && felt > .5) work->strike(c, world, arm, felt, road);
        if (knocks.size() < 24) knocks.push_back({b.pos, clip(.2 + closing * .05) * (b.snow ? .4 : 1.), b.radius});
    }
    if (b.snow && closing > 3.) {
        for (int i = 0; i < 3; ++i) puff(b.pos, body * .4 + V(random() - .5, 1., random() - .5) * 2., .9 + b.radius, 1.6, .5, true);
        b.radius *= .6;
    }
}
void Slope::separate() {
    for (size_t i = 0; i < boulders.size(); ++i) {
        auto& a = boulders[i];
        if (a.asleep || a.age < 0.) continue;
        for (size_t j = 0; j < boulders.size(); ++j) {
            auto& b = boulders[j];
            if (i == j || b.age < 0. || (!b.asleep && j < i)) continue;
            const V d = a.pos - b.pos;
            const double reach = .88 * (a.radius + b.radius), l2 = dot(d, d);
            if (l2 >= reach * reach || l2 < 1e-9) continue;
            const double l = sqrt(l2), ma = a.mass(), mb = b.mass(), share = mb / (ma + mb);
            const V n = d / l;
            a.pos += n * (reach - l) * share;
            b.pos -= n * (reach - l) * (1. - share);
            const double into = dot(a.velocity - b.velocity, n);
            if (into >= 0.) continue;
            const double p = -1.25 * into / (1. / ma + 1. / mb);
            a.velocity += n * p / ma;
            b.velocity -= n * p / mb;
            if (into < -1.) b.asleep = false, b.rest = 0.;
        }
    }
}
void Slope::flow(double dt, Car& c) {
    roar = 0.;
    const V car(c.x, c.ride.active ? c.ride.y : road.world.height(c.x, c.z), c.z);
    double nearest = 1e9;
    for (auto& l : front) {
        l.alive -= dt;
        const V n = normal(l.pos.x, l.pos.z, 4.);
        const V fall(n.x * n.y, 0., n.z * n.y);
        const double speed = hypot(l.velocity.x, l.velocity.z);
        // Powder hardly rubs on the bed; the air holds it back.
        l.velocity += (fall * 9.81 * 1.15 - l.velocity * (.10 + .0055 * speed) - l.velocity / max(speed, .3) * .75) * dt;
        l.velocity.y = 0.;
        l.pos += l.velocity * dt;
        l.pos.y = height(l.pos.x, l.pos.z);
        const double strength = smooth(2., 13., speed);
        l.puff -= dt * (3. + speed * .34);
        if (l.puff <= 0. && speed > 2.) {
            l.puff += 1.;
            puff(l.pos + V(random() - .5, .8 + 1.4 * random() * strength, random() - .5) * 2.4, l.velocity * (.45 + .35 * random()) + V(0., 1.2 * strength, 0.),
                 2.2 + 3.4 * strength * (.5 + random()), 3.4 + 2.2 * random(), .34 + .40 * strength, true);
        }
        const V to = car - l.pos;
        const double d = length(to);
        if (d < nearest) nearest = d, roarFrom = l.pos;
        roar = max(roar, strength * smooth(420., 25., d));
        const double push = strength * smooth(7.5, 2.5, d);
        if (push > 0. && c.protection <= 0.) {
            const V ahead(cos(c.h), 0., sin(c.h)), side = rightOf(ahead);
            const V drive = l.velocity - ahead * c.v - side * c.vy;
            c.v += dot(drive, ahead) * push * .55 * dt;
            c.vy += dot(drive, side) * push * .75 * dt;
            c.r = clip(c.r + (random() - .5) * push * 3. * dt, -3., 3.);
        }
        c.shake = max(c.shake, .34 * strength * smooth(70., 8., d));
    }
    erase_if(front, [](const Lane& l) { return l.alive <= 0. || (l.alive < 20. && hypot(l.velocity.x, l.velocity.z) < 1.6); });
}
void Slope::update(double dt, const Load& load, Car& c, Bodywork* work, bool protectedCar) {
    fresh = -1;
    knocks.clear();
    if (dt <= 0.) return;
    const bool wild = road.world.wild.ground.covers(c.x, c.z);
    if (!wild && boulders.empty() && front.empty() && billows.empty()) return;
    const V here(c.x, c.ride.active ? c.ride.y : height(c.x, c.z), c.z);
    // ---- how close the slopes are to letting go
    quiet = max(0., quiet - dt);
    look -= dt;
    if (wild && look <= 0. && quiet <= 0.) {
        look = 1.5;
        const double cold = smooth(2., -1., load.degrees(here.y + 120.));
        const double soaked = load.rain * smooth(.55, .95, load.soaked) * (1. - cold);
        const double thaw = load.spring * load.sunshine * smooth(700., 1200., here.y) * .55;
        const double rocks = max(soaked, thaw) / 46.;
        const double loaded = load.cover(here.y + 130.) * cold;
        const double snow = loaded * (max(load.snowfall, load.rain) / 70. + load.sunshine / 260.);
        const double chance = 1. - exp(-1.5 * (rocks + snow));
        if (random() < chance) {
            // Aim where the car will be when the first stones arrive.
            const double ahead = clip(c.v * 3.2, -30., 70.);
            const V target = here + V(cos(c.h), 0., sin(c.h)) * ahead;
            const Kind kind = random() * (rocks + snow) < rocks ? Rocks : Snow;
            if (release(kind, target, load)) quiet = kind == Rocks ? 38. + 30. * random() : 110. + 60. * random();
            else quiet = 4.;
        }
    }
    tread(c);
    // ---- motion, in steps short enough for the fastest stone
    const int steps = clamp(int(ceil(dt / .011)), 1, 6);
    for (int k = 0; k < steps; ++k) {
        const double h = dt / steps;
        for (auto& b : boulders) {
            if (!b.asleep) fly(b, h);
            collide(b, c, work, protectedCar);
        }
        if (k == 0) separate();
    }
    if (!front.empty()) flow(dt, c);
    else roar = max(0., roar - dt * .5);
    for (auto& b : billows) {
        b.age += dt;
        b.pos += b.velocity * dt;
        b.velocity *= exp(-dt * .85);
        b.pos.y = max(b.pos.y, height(b.pos.x, b.pos.z) + .3);
    }
    erase_if(billows, [](const Billow& b) { return b.age >= b.life; });
    for (auto& b : boulders) if (b.gone || length(b.pos - here) > 620.) giveBack(b), b.gone = true;
    erase_if(boulders, [&](const Boulder& b) { return b.gone; });
}
}
