#include "lom.h"
#include "debris_contact.h"
#include "debris_scenery.h"
#include "foundry.h"
#include <algorithm>
#include <cmath>
#include <functional>
#include <numeric>
namespace coast {
using Q = glm::dquat;
Lom::~Lom() = default;
static M frameOf(V at, Q rot) { return glm::translate(M(1.), at) * glm::mat4_cast(rot); }
static Q about(double yaw) { return glm::angleAxis(yaw, V(0., 1., 0.)); }
#include "hedge.h"
// ---------------------------------------------------------------- plans
int Lom::Plan::add(V at, V half, int layer, glm::vec3 tint, double dense, int shape, Q turn, double brittle) {
    parts.push_back({at, turn, half, uint8_t(layer), uint8_t(shape), tint, float(dense), float(brittle)});
    return int(parts.size()) - 1;
}
void Lom::Plan::close() {
    low = V(1e9), high = V(-1e9), mass = 0.;
    for (const auto& p : parts) {
        const auto m = glm::mat3_cast(p.turn);
        const V reach = glm::abs(m[0]) * p.half.x + glm::abs(m[1]) * p.half.y + glm::abs(m[2]) * p.half.z;
        low = min(low, p.at - reach), high = max(high, p.at + reach), mass += p.mass();
    }
}
static array<Cuboid, 2> hullOf(const Car& c) {
    const V fwd(cos(c.h), 0., sin(c.h)), side(-sin(c.h), 0., cos(c.h)), up(0., 1., 0.);
    const glm::dmat3 axes(fwd, up, side);
    const double base = c.ride.active ? c.ride.y : c.pos.y, high = c.stance.on ? c.stance.height : 1.3, mid = .5 * (c.nose() - c.tail());
    const V o(c.x, base, c.z);
    return {Cuboid{o + fwd * mid + up * .47, axes, V(.5 * (c.nose() + c.tail()), .31, c.width())},
            Cuboid{o + fwd * (c.nose() * .30 - c.tail() * .72) * .5 + up * (.5 * (.78 + high)), axes, V(.5 * (c.nose() * .30 + c.tail() * .72), .5 * (high - .78), c.width() * .78)}};
}
double Lom::ground(double x, double z, double y, V* normal) const {
    const double h = road.level(x, z, y);
    if (normal) {
        constexpr double e = .25;
        *normal = normalize(V(road.level(x - e, z, y) - road.level(x + e, z, y), 2. * e, road.level(x, z - e, y) - road.level(x, z + e, y)));
    }
    return h;
}
Lom::Body& Lom::spawn(Body b) {
    b.last = b.pos, b.lastRot = b.rot;
    if (bodies.size() >= 1100) {
        // Room for new pieces: the smallest and oldest that lie still go first.
        size_t gone = 0;
        double best = -1.;
        for (size_t i = 0; i < bodies.size(); ++i) {
            const auto& o = bodies[i];
            const double worth = (o.asleep ? 30. : 0.) + o.age + (o.chip ? 60. : 0.) - (o.fixed ? 40. : 0.) - 4. * length(o.half);
            if (worth > best) best = worth, gone = i;
        }
        bodies[gone] = move(b), ++revision;
        return bodies[gone];
    }
    ++revision;
    return bodies.emplace_back(move(b));
}
// ---------------------------------------------------------------- breaking
void Lom::shards(V at, V vel, int count, double strength, int layer, glm::vec3 tint) {
    for (int k = 0; k < count; ++k) {
        Body b;
        b.chip = true, b.life = 5. + 9. * rnd();
        Part p;
        const double s = layer == Glass ? .004 + .008 * rnd() * rnd() : layer == Straw ? .04 + .09 * rnd() : .015 + .045 * rnd() * strength;
        const bool splinter = layer == Plank || layer == Log;
        p.half = splinter ? V(s * (1.6 + 3. * rnd()), s * .28, s * .35) : layer == Glass ? V(s, .003, s * (.5 + rnd() * .6)) : V(s, s * (.5 + .5 * rnd()), s * (.6 + .4 * rnd()));
        p.layer = uint8_t(layer), p.shape = uint8_t(layer == Dry || layer == Block || layer == Wall || layer == Straw ? Stone : Box), p.dense = 700.f;
        if (layer==Leaf) p.half=V(s*.83,.0018,s*.46),p.dense=130.f,p.shape=Ball;
        p.tint = layer == Glass ? glm::vec3(2.4f, 2.9f, 2.8f) : tint * float(.8 + .4 * rnd());
        b.parts = {p}, b.half = p.half, b.mass = p.mass();
        b.pos = at + V(rnd() - .5, rnd() - .3, rnd() - .5) * .3;
        b.vel = vel * (.35 + .75 * rnd()) + V(rnd() - .5, .2 + rnd(), rnd() - .5) * (1.2 + 3.4 * strength);
        b.spin = V(rnd() - .5, rnd() - .5, rnd() - .5) * 26.;
        b.rot = glm::angleAxis(rnd() * 6.28, normalize(V(rnd() - .5, rnd() - .5, rnd() - .5) + V(1e-3)));
        spawn(move(b));
    }
}
// A window comes down grain by grain from where it was: side and rear glass as crumbs, a windscreen as a few flakes.
void Lom::window(const M& body, V vel, const Livery& look, int side, V blow, double speed) {
    const Casting* shape = shapeOf ? shapeOf(look) : nullptr;
    if (!shape || shape->panes[side].empty()) return;
    const auto turn = glm::dmat3(V(body[0]), V(body[1]), V(body[2]));
    const auto& all = shape->panes[side];
    const bool sheet = side == 0;
    size_t left = size_t(sheet ? 26 : 210);
    for (size_t k = 0; k < all.size() && left; k += sheet ? all.size() / 26 + 1 : 1, --left) {
        const auto& g = all[k];
        Body b;
        b.chip = true, b.life = 14. + 22. * rnd();
        Part p;
        const double s = sheet ? .006 + .012 * rnd() : .0045 + .0055 * rnd() * (1. + (rnd() < .08 ? 2.4 : 0.));
        p.half = V(s, sheet ? .0028 : s * (.45 + .4 * rnd()), s * (.6 + .5 * rnd())), p.layer = Glass, p.shape = Box, p.dense = 2500.f, p.tint = glm::vec3(2.2f, 2.9f, 2.7f);
        b.parts = {p}, b.half = p.half, b.mass = max(.001, p.mass());
        const V at(g.at), out(g.out);
        b.pos = V(body * glm::dvec4(at + V(rnd() - .5, rnd() - .5, rnd() - .5) * .012, 1.));
        const double near_ = exp(-length(at - blow) * 1.3);
        b.vel = vel * (.90 + .10 * rnd()) + turn * (out * (.4 + speed * (.05 + .16 * near_)) * (rnd() - .32) + V(rnd() - .5, rnd() * .9, rnd() - .5) * (.7 + speed * .06 * near_));
        b.spin = V(rnd() - .5, rnd() - .5, rnd() - .5) * 34.;
        b.rot = glm::angleAxis(rnd() * 6.28, normalize(V(rnd() - .5, rnd() - .5, rnd() - .5) + V(1e-3)));
        spawn(move(b));
    }
}
void Lom::release(const vector<Part>& given, const vector<Bond>& ties, V at, Q rot, int struck, V point, V dir, double speed, double heavy, bool, const Body* from) {
    vector<Part> parts = given;
    vector<Bond> bonds = ties;
    const auto world = glm::mat3_cast(rot);
    const auto where = [&](const Part& p) { return at + world * p.at; };
    const double reach = .28 + .040 * speed;
    vector<char> dead(parts.size(), 0);
    // A board gives where it is struck.
    if (struck >= 0) {
        const Part p = parts[struck];
        const int l = p.half.x >= p.half.y && p.half.x >= p.half.z ? 0 : p.half.y >= p.half.z ? 1 : 2;
        const bool wood = p.layer == Plank || p.layer == Log, bends = p.layer == Paint || p.layer == Iron;
        const auto m = world * glm::mat3_cast(p.turn);
        const double u = dot(point - where(p), m[l]);
        if (wood && p.half[l] > .28 && speed > 2.2) {
            const double cut = clamp(u, -.75 * p.half[l], .75 * p.half[l]);
            Part a = p, b = p;
            a.half[l] = .5 * (p.half[l] + cut) * .985, b.half[l] = .5 * (p.half[l] - cut) * .985;
            const V axis = glm::mat3_cast(p.turn)[l];
            a.at = p.at + axis * (-p.half[l] + a.half[l]), b.at = p.at + axis * (p.half[l] - b.half[l]);
            parts[struck] = a, parts.push_back(b), dead.push_back(0);
            const int other = int(parts.size()) - 1;
            for (auto& q : bonds) {
                if (q.a != struck && q.b != struck) continue;
                const int far_ = q.a == struck ? q.b : q.a;
                const V to = far_ < 0 ? p.at - V(0., 9., 0.) : parts[far_].at;
                if (dot(to - p.at, axis) > cut) (q.a == struck ? q.a : q.b) = other;
            }
            shards(point, dir * speed * .5, 3 + int(speed * .35), min(1., speed / 14.), p.layer, p.tint);
        } else if (bends && speed > 6. && p.half[l] > .4)
            parts[struck].turn = glm::angleAxis(min(.5, speed * .018), normalize(cross(V(0., 1., 0.), glm::transpose(world) * dir) + V(1e-4))) * p.turn;
    }
    for (size_t i = 0; i < parts.size(); ++i) {
        const auto& p = parts[i];
        const double d = length(nearestIn({where(p), world * glm::mat3_cast(p.turn), p.half}, point) - point), here = speed * exp(-d * d / (reach * reach * 2.));
        if (p.brittle > 0.f && here > p.brittle) {
            dead[i] = 1;
            const double size = cbrt(p.half.x * p.half.y * p.half.z);
            shards(where(p), dir * here * .5, 5 + int(min(16., size * 60.)), clamp(size * 7., .4, 1.6), p.layer, p.tint);
        }
    }
    // Which bonds hold?
    vector<int> root(parts.size());
    iota(root.begin(), root.end(), 0);
    const function<int(int)> top = [&](int i) { return root[i] == i ? i : root[i] = top(root[i]); };
    vector<char> footed(parts.size(), 0);
    vector<Bond> held;
    for (const auto& q : bonds) {
        if (dead[q.a] || (q.b >= 0 && dead[q.b])) continue;
        const V place = q.b < 0 ? where(parts[q.a]) - world * V(0., parts[q.a].half.y, 0.) : .5 * (where(parts[q.a]) + where(parts[q.b]));
        const double d = length(place - point), stress = heavy * speed * exp(-d * d / (reach * reach * 2.6)) * (q.a == struck || q.b == struck ? 1.6 : 1.);
        if (stress > q.hold) continue;
        held.push_back(q);
        if (q.b >= 0) root[top(q.a)] = top(q.b);
    }
    for (const auto& q : held) if (q.b < 0) footed[top(q.a)] = 1;
    unordered_map<int, vector<int>> groups;
    for (int i = 0; i < int(parts.size()); ++i) if (!dead[i]) groups[top(i)].push_back(i);
    for (auto& [key, list] : groups) {
        Body b;
        if (from) b.wreck = from->wreck, b.panel = from->panel, b.livery = from->livery, b.hub = from->hub;
        V c(0.);
        double m = 0.;
        for (int i : list) c += parts[i].at * parts[i].mass(), m += parts[i].mass();
        c /= m;
        vector<int> renamed(parts.size(), -2);
        V low(1e9), high(-1e9);
        for (int i : list) {
            renamed[i] = int(b.parts.size());
            auto p = parts[i];
            p.at -= c;
            const auto t = glm::mat3_cast(p.turn);
            const V r = glm::abs(t[0]) * p.half.x + glm::abs(t[1]) * p.half.y + glm::abs(t[2]) * p.half.z;
            low = min(low, p.at - r), high = max(high, p.at + r);
            b.parts.push_back(p);
        }
        for (const auto& q : held)
            if (renamed[q.a] >= 0 && (q.b < 0 || renamed[q.b] >= 0)) b.bonds.push_back({renamed[q.a], q.b < 0 ? -1 : renamed[q.b], q.hold});
        b.half = .5 * (high - low), b.mass = m, b.pos = at + world * c, b.rot = rot;
        if (footed[key]) b.fixed = b.asleep = true;
        else {
            const V arm = b.pos - point;
            const double far_ = length(arm), share = exp(-far_ * far_ / (reach * reach * 9.)) * heavy / (heavy + m);
            b.vel = (from ? from->vel : V(0.)) + dir * speed * share * (.62 + .34 * rnd()) + V(0., min(5., speed * share * (.03 + .11 * rnd())), 0.) + arm / max(.2, far_) * speed * share * .11;
            const double size = max(.15, length(b.half));
            V w = cross(-arm, dir) * speed * share * .42 / (size * size + .1) + V(rnd() - .5, rnd() - .5, rnd() - .5) * speed * share * .35;
            if (length(w) > 9.) w *= 9. / length(w);
            b.spin = w;
        }
        spawn(move(b));
    }
}
void Lom::smash(Prop& p, int part, V point, V dir, double speed, double heavy) {
    if (p.broken) return;
    p.broken = true, ++smashed, ++revision;
    const auto& plan = *p.plan;
    if (plan.name == "wall") return wallHole(p, point, dir, speed);
    if (plan.name == "hives") swarm = p.at, swarmAt = clock;
    if (p.box >= 0) {
        const auto& b = road.world.wild.boxes[p.box];
        const double more = plan.name == "lamp" ? 1.25 : .05;
        holes.push_back({V(b.x, b.y + (plan.name == "lamp" ? .1 : 0.), b.z), V(b.hx + more, b.hy + .22, b.hz + max(more, .10)), b.yaw}), ++holeVersion;
    }
    auto parts = plan.parts;
    for (auto& q : parts) q.tint *= p.tone;
    noises.push_back({point, parts[part].layer, .5 * min(plan.mass, 400.) * speed * speed, true});
    points += clamp(plan.mass * .05, 4., 60.);
    release(parts, plan.bonds, p.at, about(p.yaw), part, point, dir, speed, heavy, true, nullptr);
    if (speed > 5.) puffs.push_back({point, dir * speed * .25 + V(0., .8, 0.), .35 + .02 * speed, 1.1, clamp(speed / 30., .2, .7)});
}
void Lom::crack(Body& b, int part, V point, V dir, double speed, double heavy) {
    if (b.parts.size() < 2 && !(b.parts[0].layer == Plank && max({b.parts[0].half.x, b.parts[0].half.y, b.parts[0].half.z}) > .5) && !(b.parts[0].brittle > 0.f)) return;
    const Body old = b;
    noises.push_back({point, old.parts[max(0, part)].layer, .3 * min(old.mass, 200.) * speed * speed, true});
    // Its pieces take its place.
    b = move(bodies.back()), bodies.pop_back();
    release(old.parts, old.bonds, old.pos, old.rot, part, point, dir, speed, heavy, old.fixed, &old);
}
// A dry wall: a gap as wide as the blow, the stones that stood there on their way, and ragged ends.
void Lom::wallHole(const Prop& p, V point, V dir, double speed) {
    const auto& part = p.plan->parts[0];
    const auto r = glm::mat3_cast(about(p.yaw));
    const double u = clamp(dot(point - p.at, r[0]), -part.half.x, part.half.x), wide = clamp(.95 + .035 * speed, 1., 2.1);
    const double from = max(-part.half.x, u - wide), to = min(part.half.x, u + wide), mid = .5 * (from + to), half = .5 * (to - from);
    const V at = p.at + r[0] * mid;
    const double foot = ground(at.x, at.z, at.y + 1.), top = p.at.y + part.half.y, tall = max(.3, top - foot + .12);
    holes.push_back({V(at.x, foot + .5, at.z), V(half + .02, 2.2, part.half.z + .30), p.yaw}), ++holeVersion;
    // What is left of it stands on, shorter.
    auto& cellOf = cells[keyOf(int(floor(p.at.x / cell)), int(floor(p.at.z / cell)))];
    vector<Prop> rest;
    for (const auto& [a, b] : {pair{-part.half.x, from}, pair{to, part.half.x}}) {
        if (b - a < .5) continue;
        static deque<Plan> shorter;
        auto& plan = shorter.emplace_back(*p.plan);
        plan.parts[0].half.x = .5 * (b - a), plan.close();
        Prop q = p;
        q.plan = &plan, q.at = p.at + r[0] * (.5 * (a + b)), q.broken = false;
        rest.push_back(q);
    }
    const auto stone = [&](V where, double size, V vel, bool still) {
        Body b;
        Part s;
        s.half = V(size * (.85 + .5 * rnd()), size * (.55 + .25 * rnd()), size * (.7 + .3 * rnd()));
        s.layer = Dry, s.shape = uint8_t(array{int(Stone), 4, 5}[int(rnd() * 2.99)]), s.dense = 2300.f, s.tint = glm::vec3(float((.82 + .36 * rnd()) * p.tone));
        b.parts = {s}, b.half = s.half, b.mass = s.mass(), b.pos = where, b.rot = glm::angleAxis(rnd() * 6.28, V(0., 1., 0.)) * glm::angleAxis((rnd() - .5) * .5, V(1., 0., 0.));
        b.vel = vel, b.asleep = still, b.mass = min(b.mass, 22.);
        if (!still) b.spin = V(rnd() - .5, rnd() - .5, rnd() - .5) * min(12., speed * .8);
        spawn(move(b));
    };
    const int rows = max(2, int(tall / .24)), across = max(2, int(half * 2. / .33));
    for (int j = 0; j < rows; ++j)
        for (int i = 0; i < across; ++i)
            for (int k : {-1, 1}) {
                const double a = from + (i + .5 + .3 * (rnd() - .5)) * (to - from) / across, y = foot + (j + .5) * tall / rows;
                const V place = p.at + r[0] * a + r[2] * (k * part.half.z * .42);
                const double off = (a - u) / wide, share = exp(-off * off * 1.4) * (.45 + .55 * rnd()) * (.55 + .45 * (j + 1.) / rows);
                stone(V(place.x, y, place.z), .125 + .05 * rnd(), dir * speed * share * .62 + V((rnd() - .5) * 1.4, speed * share * (.08 + .22 * rnd()), (rnd() - .5) * 1.4), false);
            }
    // Loose stones lean against the broken ends.
    for (double e : {from, to})
        for (int k = 0; k < 9; ++k) {
            const double layer = floor(k / 3.), y = .12 + layer * .24;
            if (y > tall) break;
            const V place = p.at + r[0] * (e + (e == from ? 1. : -1.) * (.02 + .10 * rnd() - .04 * layer)) + r[2] * ((k % 3 - 1) * part.half.z * .62);
            stone(V(place.x, foot + y, place.z), .15 + .04 * rnd(), V(0.), true);
        }
    for (int k = 0; k < 4; ++k) puffs.push_back({at + V(rnd() - .5, .3 + .4 * rnd(), rnd() - .5) * 1.4, dir * speed * (.10 + .16 * rnd()) + V(0., .9, 0.), .6 + .03 * speed, 1.9, .65});
    noises.push_back({point, Dry, 900. * speed * speed * .5, true});
    points += 40.;
    cellOf.insert(cellOf.end(), rest.begin(), rest.end());
}
void Lom::breach(V point, V out, double yaw, double speed, int layer, double thick, double high) {
    const double foot = ground(point.x, point.z, point.y + .6), wide = clamp(.85 + .030 * speed, 1., 1.9), tall = min(high, .9 + .050 * speed);
    const auto r = glm::mat3_cast(about(yaw));
    // Along the wall is the way across the blow.
    const V along = normalize(cross(V(0., 1., 0.), out));
    holes.push_back({V(point.x, foot + tall * .5 - .3, point.z) - out * (thick * .5), abs(dot(along, r[0])) > .7 ? V(wide, tall * .5 + .3, thick * .5 + .28) : V(thick * .5 + .28, tall * .5 + .3, wide), yaw}), ++holeVersion;
    ++smashed, ++revision;
    const int rows = max(2, int(tall / .27)), across = max(4, int(wide * 2. / .32));
    for (int j = 0; j < rows; ++j) for (int i = 0; i < across; ++i) for (int k = 0; k < 2; ++k) {
        const double a = (i + .5 + .3 * (rnd() - .5)) / across * 2. - 1., share = exp(-a * a * 1.3) * (.5 + .5 * rnd()), edge = abs(a) > .82 && rnd() < .7;
        Body b;
        Part s;
        const double size = .115 + .07 * rnd();
        s.half = V(size * (.9 + .6 * rnd()), size * (.6 + .3 * rnd()), size * (.7 + .3 * rnd()));
        s.layer = uint8_t(k ? Dry : layer), s.shape = uint8_t(array{int(Stone), 4, 5}[int(rnd() * 2.99)]), s.dense = 2300.f, s.tint = glm::vec3(float(.85 + .4 * rnd()));
        b.parts = {s}, b.half = s.half, b.mass = min(24., s.mass()), b.rot = glm::angleAxis(rnd() * 6.28, V(0., 1., 0.));
        b.pos = V(point.x, foot + (j + .5) * tall / rows, point.z) + along * (a * wide) - out * (thick * (.2 + .6 * k));
        b.vel = (k ? -out : out * .35) * speed * share * (edge ? .1 : .42) + V((rnd() - .5) * 1.6, speed * share * .10 * rnd(), (rnd() - .5) * 1.6), b.spin = V(rnd() - .5, rnd() - .5, rnd() - .5) * 8.;
        spawn(move(b));
    }
    for (int k = 0; k < 7; ++k) puffs.push_back({point + along * ((rnd() - .5) * wide * 1.6) + V(0., .4 + tall * .6 * rnd(), 0.), out * (1. + 2.5 * rnd()) + V(0., .6 + rnd(), 0.), .8 + .035 * speed, 2.6, .8});
    noises.push_back({point, Dry, 1400. * speed * speed * .5, true});
    points += 80.;
}
// ---------------------------------------------------------------- the car
Lom::Shove Lom::meet(const Car& c, double dt) {
    Shove out;
    if (c.ghost > 0. || c.protection > 0.) return out;
    const auto hull = hullOf(c);
    const V fwd(cos(c.h), 0., sin(c.h)), side(-sin(c.h), 0., cos(c.h)), v = fwd * c.v + side * c.vy + V(0., c.ride.vy, 0.), o(c.x, c.ride.active ? c.ride.y : c.pos.y, c.z);
    const double heavy = c.impactMass;
    const auto speedAt = [&](V p) { return v + cross(V(0., -c.r, 0.), p - o); };
    const int ci = int(floor(c.x / cell)), cj = int(floor(c.z / cell));
    struct Hit { Prop* prop; int body, part; V n, at; double deep; };
    Hit best{nullptr, -1, -1, {}, {}, 0.};
    const auto test = [&](const Cuboid& b, Prop* prop, int body, int part) {
        for (const auto& h : hull) {
            V n;
            const double deep = touch(h, b, n);
            if (deep <= 0.) continue;
            // From straight above or below nothing is torn down.
            if (abs(n.y) > .8 && deep < .25) continue;
            const V p = nearestIn(b, nearestIn(h, b.at));
            if (deep > best.deep) best = {prop, body, part, n, p, deep};
        }
    };
    const auto props = [&](vector<Prop>& list) {
        for (auto& p : list) {
            if (p.broken) continue;
            const double r = max(length(V(p.plan->low.x, 0., p.plan->low.z)), length(V(p.plan->high.x, 0., p.plan->high.z))) + 3.1;
            if (abs(p.at.x - c.x) > r || abs(p.at.z - c.z) > r || abs(p.at.y - o.y) > 9.) continue;
            if (p.hedge>=0) {
                brushHedge(*this,p,c,v,dt,out);
                continue;
            }
            const auto w = glm::mat3_cast(about(p.yaw));
            for (int i = 0; i < int(p.plan->parts.size()); ++i) {
                const auto& q = p.plan->parts[i];
                test({p.at + w * q.at, w * glm::mat3_cast(q.turn), q.half}, &p, -1, i);
            }
        }
    };
    for (int j = cj - 1; j <= cj + 1; ++j) for (int i = ci - 1; i <= ci + 1; ++i) {
        around(i, j);
        if (auto it = cells.find(keyOf(i, j)); it != cells.end()) props(it->second);
    }
    props(set);
    for (int i = 0; i < int(bodies.size()); ++i)
        if (const auto& b = bodies[i]; b.fixed && abs(b.pos.x - c.x) < 6. && abs(b.pos.z - c.z) < 6.) {
            const auto w = glm::mat3_cast(b.rot);
            for (int k = 0; k < int(b.parts.size()); ++k) test({b.pos + w * b.parts[k].at, w * glm::mat3_cast(b.parts[k].turn), b.parts[k].half}, nullptr, i, k);
        }
    if (best.part >= 0) {
        V n = V(best.n.x, 0., best.n.z);
        if (length(n) < .3) n = -(length(v) > .5 ? normalize(V(v.x, 0., v.z)) : fwd);
        n = normalize(n);
        const V going = speedAt(best.at);
        const bool masonry = best.prop && best.prop->plan->name == "wall";
        // Once the car is through a wall, its flanks tear down what still leans against them.
        const double into = max(-dot(going, n), masonry ? .45 * length(V(going.x, 0., going.z)) : -1e9), way = max(into, .8 * length(V(going.x, 0., going.z)) * (into > .3 ? 1. : 0.));
        const auto& parts = best.prop ? best.prop->plan->parts : bodies[best.body].parts;
        const auto& bonds = best.prop ? best.prop->plan->bonds : bodies[best.body].bonds;
        double hold = 0., m = 0.;
        for (const auto& q : bonds) if (q.a == best.part || q.b == best.part) hold += q.hold;
        for (const auto& q : parts) m += q.mass();
        if (masonry) hold = 2200.;
        const V arm = best.at - o;
        const double lever = arm.x * n.z - arm.z * n.x, eff = heavy / (1. + lever * lever / max(.5, c.yawRadius2));
        if (into > .25 && eff * into * 1.35 > hold) {
            const double lost = masonry ? .16 + into * .035 : min(into, hold / heavy * .55 + into * min(m, 260.) / (min(m, 260.) + heavy) * .62);
            out.dv += n * lost, out.dr += lever * lost / max(.5, c.yawRadius2) * .5;
            out.worst = lost, out.arm = arm, out.normal = n, out.reach = max(.08, min(.6, parts[best.part].half.x));
            const V dir = normalize(V(going.x, 0., going.z) * .75 - n * into * .5 + V(0., .02, 0.));
            if (best.prop) smash(*best.prop, best.part, best.at, dir, max(way, 1.2), heavy);
            else crack(bodies[best.body], best.part, best.at, dir, max(way, 1.2), heavy);
        } else out.wall = true, out.normal = n, out.arm = arm, out.depth = min(best.deep, .25), out.reach = max(.08, parts[best.part].half.x);
    }
    // Loose pieces.
    for (size_t i = 0; i < bodies.size(); ++i) {
        auto& b = bodies[i];
        if (b.fixed || b.chip || (b.panel>=0 && b.age<.14) || abs(b.pos.x - c.x) > 5.5 || abs(b.pos.z - c.z) > 5.5 || abs(b.pos.y - o.y) > 3.) continue;
        if(b.panel>=0) {
            for(const auto& h:hull) {
                PartImpulse hit;
                if(!hitPart(b,h,o,v+out.dv,c.r+out.dr,heavy,c.yawRadius2,hit)) continue;
                out.dv+=hit.velocity;
                out.dr+=hit.yaw;
                const double cost=length(hit.velocity);
                if(cost>out.worst && !out.wall) {
                    out.worst=cost; out.arm=hit.at-o; out.normal=hit.normal;
                    out.reach=b.panel>=Wreck::Wheel?b.half.x:.24;
                }
                if(hit.closing>1.5) noises.push_back({hit.at,b.parts[0].layer,hit.energy,false});
                break;
            }
            continue;
        }
        const Cuboid q{b.pos, glm::mat3_cast(b.rot), b.half};
        const V up(abs(q.axes[0].y) * q.half.x + abs(q.axes[1].y) * q.half.y + abs(q.axes[2].y) * q.half.z);
        if (b.pos.y + up.y < o.y + .17) continue; // under the sill
        for (const auto& h : hull) {
            V n;
            const double deep = touch(h, q, n); // towards the car
            if (deep <= 0.) continue;
            const V at = nearestIn(q, nearestIn(h, q.at)), rel = speedAt(at) - (b.vel + cross(b.spin, at - b.pos));
            const double into = -dot(rel, n);
            b.pos -= n * min(deep, .22), b.asleep = false, b.still = 0.;
            if (into <= 0.) continue;
            const double share = heavy / (heavy + b.mass), j = into * 1.12 * b.mass * share;
            const V kick = -n * j;
            b.vel += kick / b.mass + V(0., min(2.2, into * .07), 0.);
            const double size = dot(b.half, b.half) / 3. + .01;
            b.spin += cross(at - b.pos, kick) / (b.mass * size) * .7;
            if (length(b.spin) > 18.) b.spin *= 18. / length(b.spin);
            // What it costs the car is played down: rubble slows it, it does not stop it dead.
            out.dv += n * (j / heavy * (b.parts[0].layer == Dry ? .10 : .42));
            if (j / heavy > out.worst) out.worst = j / heavy, out.arm = at - o, out.normal = n, out.reach = max(.1, min({b.half.x, b.half.y, b.half.z}));
            if (into > 1.5) noises.push_back({at, b.parts[0].layer, .5 * min(b.mass, 300.) * into * into, false});
            if (into > 6. && b.parts.size() > 1) { crack(b, 0, at, normalize(-n + V(0., .1, 0.)), into, heavy); }
            break;
        }
    }
    (void)dt;
    return out;
}
double Lom::lift(double x, double z, double y) const {
    double most = 0.;
    for (const auto& b : bodies) {
        if (b.chip || abs(b.pos.x - x) > .9 || abs(b.pos.z - z) > .9 || abs(b.pos.y - y) > .5) continue;
        const auto m = glm::mat3_cast(b.rot);
        const V r = glm::abs(m[0]) * b.half.x + glm::abs(m[1]) * b.half.y + glm::abs(m[2]) * b.half.z;
        const double out = max(abs(b.pos.x - x) - r.x, abs(b.pos.z - z) - r.z), top = b.pos.y + r.y - y;
        if (top < .02 || top > .34 || out > .16) continue;
        const double k = clamp(1. - max(0., out) / .16, 0., 1.);
        most = max(most, min(.13, top) * k * k * (3. - 2. * k));
    }
    return most;
}
void Lom::wind(V at, double speed, double dt) {
    if (speed < 12.) return;
    for (auto& b : bodies) {
        if (b.fixed || b.mass > 6. || length(b.pos - at) > 3.4) continue;
        const V d = b.pos - at;
        b.vel += (normalize(d + V(0., .6, 0.)) * speed * .55 - b.vel * .2) * dt * 2. / (1. + b.mass), b.asleep = false;
    }
}
// Roughly where a panel sits on a car of this shape.
static pair<V, V> panelBox(int part, const Stance& s) {
    const double n = s.nose, t = s.tail, w = s.width, h = s.height;
    switch (part) {
    case Wreck::Nose: return {V(n - .40, .18, -w * .96), V(n, .64, w * .96)};
    case Wreck::Tail: return {V(-t, .24, -w * .96), V(-t + .38, .72, w * .96)};
    case Wreck::Hood: return {V(n * .42, h * .56, -w * .74), V(n - .22, h * .56 + .09, w * .74)};
    case Wreck::Trunk: return {V(-t + .05, h * .62, -w * .66), V(-t + .72, h * .62 + .12, w * .66)};
    case Wreck::DoorL: return {V(-.52, .28, -w), V(.55, h * .92, -w + .15)};
    case Wreck::DoorR: return {V(-.52, .28, w - .15), V(.55, h * .92, w)};
    case Wreck::MirrorL: return {V(.36, h * .66, -w - .17), V(.56, h * .66 + .16, -w + .02)};
    case Wreck::MirrorR: return {V(.36, h * .66, w - .02), V(.56, h * .66 + .16, w + .17)};
    default: return {V(-t - .04, h * .78, -w * .72), V(-t + .32, h * .78 + .14, w * .72)};
    }
}
void Lom::shed(const M& body, V velocity, const Wreck& w, const Livery& l, const Wreck::Shed& s, const Stance& shape) {
    Body b;
    b.panel = s.part, b.livery = l;
    auto [low, high] = panelBox(s.part, shape);
    const Casting* cast = shapeOf ? shapeOf(l) : nullptr;
    // Some bodies have no wing, separate splitter or detachable lamp.
    // Do not leave an invisible rigid body in the road for an absent part.
    if (cast && s.part < Casting::Parts && !cast->bounds[s.part].any()) return;
    b.piece = ++lastPiece;
    if (s.part >= Wreck::Wheel) {
        // A wheel rolls on by itself.
        const int k = s.part - Wreck::Wheel;
        const double r = cast ? cast->radius[k / 2] : .34;
        const V hub = cast ? cast->hubs[k] : V(k < 2 ? 1.3 : -1.3, .34, k % 2 ? .8 : -.8);
        Part p;
        p.half = V(r, .11, r), p.layer = Rubber, p.shape = Drum, p.dense = float(20. / (8. * r * r * .11));
        b.wreck.reset(), b.parts = {p}, b.half = p.half, b.mass = 20.;
        const auto m = glm::dmat3(V(body[0]), V(body[1]), V(body[2]));
        b.pos = V(body * glm::dvec4(hub, 1.)), b.rot = glm::normalize(glm::quat_cast(m) * glm::angleAxis(1.5707963, V(1., 0., 0.)));
        b.vel = velocity * .95 + m * s.velocity, b.spin = m * V((k&1)?.9:-.9, 0., -dot(velocity,m[0]) / r);
        noises.push_back({b.pos, Iron, 2600., true});
        spawn(move(b));
        return;
    }
    b.wreck = make_shared<Wreck>(w);
    if (cast && s.part < Casting::Parts) low = V(cast->bounds[s.part].low), high = V(cast->bounds[s.part].high);
    {
        // Where the blow has left it, not where it was made.
        V lo(1e9), hi(-1e9);
        for (int i = 0; i < 27; ++i) {
            const V q = w.move(glm::mix(low, high, V(i % 3, i / 3 % 3, i / 9) * .5));
            lo = glm::min(lo, q), hi = glm::max(hi, q);
        }
        low = lo, high = hi;
    }
    const V middle = .5 * (low + high);
    Part p;
    p.half = glm::max(.5 * (high - low), V(.04)), p.layer = Paint, p.dense = float(clamp((s.part == Wreck::DoorL || s.part == Wreck::DoorR ? 22. : 8.) / max(.004, 8. * p.half.x * p.half.y * p.half.z), 20., 900.));
    b.parts = {p}, b.half = p.half, b.mass = clamp(p.mass(), 1.5, 18.);
    const auto m = glm::dmat3(V(body[0]), V(body[1]), V(body[2]));
    b.pos = V(body * glm::dvec4(middle, 1.)), b.rot = glm::normalize(glm::quat_cast(m)), b.hub = -middle;
    b.vel = velocity * .82 + m * s.velocity, b.spin = V(rnd() - .5, rnd() - .5, rnd() - .5) * 7.;
    // Fleet rotates the already deformed metal around the authored pivot.
    // Preserve that exact pose and the hinge's tangential velocity on release.
    const int carrier = s.part==Wreck::Wing ? Wreck::Trunk : s.part==Wreck::MirrorL ? Wreck::DoorL :
                        s.part==Wreck::MirrorR ? Wreck::DoorR : s.part;
    const int joint = s.part==Wreck::Wing ? Wreck::Wing : carrier;
    if (cast && joint<Casting::Parts && cast->hinges[joint].present && w.panel[carrier].angle>0.) {
        const auto& hinge=cast->hinges[joint];
        const auto& state=w.panel[carrier];
        const V axis=normalize(hinge.axis);
        const auto turn=glm::angleAxis(hinge.angle*state.angle,axis);
        const V arm=turn*(middle-hinge.pivot);
        b.pos=V(body*glm::dvec4(hinge.pivot+arm,1.));
        b.rot=glm::normalize(b.rot*turn);
        const V spin=axis*(hinge.angle*state.rate);
        b.vel+=m*cross(spin,arm);
        b.spin=b.spin*.35+m*(spin+axis*(s.part==Wreck::Hood?3.:.75));
    }
    noises.push_back({b.pos, Paint, 260., true});
    spawn(move(b));
}
bool Lom::contact(Body& a, Body& b) {
    const Cuboid p{a.pos, glm::mat3_cast(a.rot), a.half}, q{b.pos, glm::mat3_cast(b.rot), b.half};
    V n;
    const double deep = touch(p, q, n);
    if (deep <= 0.) return false;
    const V at = .5 * (nearestIn(q, a.pos) + nearestIn(p, b.pos));
    const bool vehiclePart=a.panel>=0 || b.panel>=0;
    const bool wall=b.fixed || (b.asleep && !vehiclePart);
    const double ia = 1. / a.mass, ib = wall ? 0. : 1. / b.mass, sum = ia + ib;
    a.pos += n * min(.05, max(0., deep - .004)) * (ia / sum) * .6;
    if (!wall) b.pos -= n * min(.05, max(0., deep - .004)) * (ib / sum) * .6;
    const V ra = at - a.pos, rb = at - b.pos, rel = a.vel + cross(a.spin, ra) - (wall ? V(0.) : b.vel + cross(b.spin, rb));
    const double into = -dot(rel, n);
    if (into <= 0.) return true;
    if(vehiclePart) {
        // Includes impacts between a dropped panel and a rolling wheel.
        auto response=[&](V dir) {
            return dir*sum+cross(partResponse(a,cross(ra,dir)),ra)*ia+
                cross(partResponse(b,cross(rb,dir)),rb)*ib;
        };
        const V along=response(n);
        const double normalMass=1./dot(n,along);
        const double j=into*(into>.8?1.16:1.)*normalMass;
        const V after=rel+along*j,slide=after-n*dot(n,after);
        const double speed=length(slide);
        V kick=n*j;
        if(speed>1e-4) {
            const V t=slide/speed;
            kick-=t*min(.48*j,speed/dot(t,response(t)));
        }
        a.vel+=kick*ia;
        a.spin+=partResponse(a,cross(ra,kick))*ia;
        if(!wall) {
            b.vel-=kick*ib;
            b.spin-=partResponse(b,cross(rb,kick))*ib;
            b.asleep=false; b.still=0.;
        }
        if(into>2.5) noises.push_back({at,a.parts[0].layer,.5*normalMass*into*into,false});
        return true;
    }
    const double ka = dot(a.half, a.half) / 3. + 1e-3, kb = dot(b.half, b.half) / 3. + 1e-3;
    const double bend = ia * (1. + dot(cross(ra, n), cross(ra, n)) / ka) + ib * (1. + dot(cross(rb, n), cross(rb, n)) / kb);
    const double j = into * (into > .8 ? 1.22 : 1.) / bend;
    const V slide = rel - n * dot(rel, n);
    const double sl = length(slide);
    const V rub = sl > 1e-4 ? -slide / sl * min(.6 * j, sl / bend * .5) : V(0.), kick = n * j + rub;
    a.vel += kick * ia, a.spin += cross(ra, kick) * ia / ka;
    if (!wall) b.vel -= kick * ib, b.spin -= cross(rb, kick) * ib / kb;
    else if (!b.fixed && j > .55 * b.mass) b.asleep = false, b.still = 0., b.vel -= kick / b.mass * .5;
    if (into > 2.5) noises.push_back({at, a.parts[0].layer, .5 * min(a.mass, b.mass) * into * into, false});
    return true;
}
// ---------------------------------------------------------------- time
void Lom::step(double dt, V eye) {
    if (bodies.empty() || dt <= 0.) return;
    const int rounds = clamp(int(ceil(dt * 119.)), 1, 6);
    const double h = dt / rounds;
    for (auto& b : bodies) b.last = b.pos, b.lastRot = b.rot, b.age += dt;
    for (int round = 0; round < rounds; ++round) {
        grid.clear();
        bool any = false;
        double widestPanel=0.;
        const auto key = [](double x, double z) { return int(floor(x / 1.2)) * 73856093 ^ int(floor(z / 1.2)) * 19349663; };
        for (int i = 0; i < int(bodies.size()); ++i)
            if (!bodies[i].chip && length(bodies[i].half) < 2.6) {
                grid[key(bodies[i].pos.x, bodies[i].pos.z)].push_back(i);
                any=true;
                if(bodies[i].panel>=0) widestPanel=max(widestPanel,length(bodies[i].half));
            }
        for (int i = 0; i < int(bodies.size()); ++i) {
            auto& b = bodies[i];
            if (b.asleep || b.fixed) continue;
            b.vel.y -= 9.81 * h;
            if (b.chip && !b.parts.empty() && b.parts[0].layer==Leaf) {
                // A leaf tumbles broadside and drifts to earth.
                const double phase=b.pos.x*1.5+b.pos.z*.4+b.age*12.;
                b.vel+=V(2.6*sin(phase),0.,1.6*cos(phase))*h;
                b.vel.y*=exp(-5.7*h);
            }
            const double size = max(.02, length(b.half)), drag = b.chip ? 1.4 : min(3.5, 2.4 * max({b.half.x * b.half.y, b.half.y * b.half.z, b.half.x * b.half.z}) / b.mass * length(b.vel));
            b.vel *= 1. - min(.5, drag * h), b.spin *= 1. - min(.5, .35 * h);
            if(b.panel>=0 && !Road::proving) scenery::movePart(b,h,road.world,noises);
            else scenery::advance(b,h,false,[]{});
            // ---- the ground, by the corners of its largest parts
            V n;
            const double y = ground(b.pos.x, b.pos.z, b.pos.y + size, &n);
            if (b.pos.y - size * 1.05 < y + .3) {
                const auto m = glm::mat3_cast(b.rot);
                const double inertia = dot(b.half, b.half) / 3. + 2e-4, soft = b.parts[0].layer == Straw || b.parts[0].layer == Rubber ? .12 : .22;
                int touching = 0;
                double deepest = 0.;
                const auto press = [&](V corner) {
                    const V r = corner - b.pos;
                    const double over = (y - corner.y) * n.y + (b.pos.x - corner.x) * n.x + (b.pos.z - corner.z) * n.z;
                    if (over <= 0.) return;
                    deepest = max(deepest, over), ++touching;
                    const V vel = b.vel + cross(b.spin, r);
                    const double into = -dot(vel, n);
                    if (into <= 0.) return;
                    const double k = 1. + dot(cross(r, n), cross(r, n)) / inertia, j = into * (into > 1. ? 1. + soft : 1.) / k;
                    const V slide = vel - n * dot(vel, n);
                    const double sl = length(slide);
                    const V kick = n * j + (sl > 1e-4 ? -slide / sl * min(.62 * j + .002, sl / k) : V(0.));
                    b.vel += kick, b.spin += cross(r, kick) / inertia;
                    if (into > 2.2 && !b.chip) noises.push_back({corner, b.parts[0].layer, .5 * b.mass * into * into, false});
                    if (into > b.parts[0].brittle && b.parts[0].brittle > 0.f && b.parts.size() == 1) b.life = min(b.life, b.age), shards(b.pos, b.vel * .4, 7, 1., b.parts[0].layer);
                };
                const auto corners = [&](V at, const glm::dmat3& t, V half, double round_) {
                    for (int k = 0; k < 8; ++k) press(at + t * (V(k & 1 ? 1. : -1., k & 2 ? 1. : -1., k & 4 ? 1. : -1.) * half * round_));
                };
                if (b.parts.size() == 1) {
                    const auto& p = b.parts[0];
                    const auto t = m * glm::mat3_cast(p.turn);
                    if (p.shape == Ball) press(b.pos - n * p.half.x);
                    else if (b.panel>=Wreck::Wheel) {
                        // Exact low point of each tyre bead, independent of spin angle.
                        const V radial=n-t[1]*dot(t[1],n);
                        const double l=length(radial);
                        if (l>1e-5) {
                            const V tread=b.pos-radial*(p.half.x/l);
                            for (double e:{-1.,1.}) press(tread+t[1]*(e*p.half.y));
                        } else for (int k=0;k<4;k++) press(b.pos+t[k%2?2:0]*(k<2?p.half.x:-p.half.x)-n*p.half.y);
                    } else if (p.shape == Drum) {
                        // A barrel rolls on its rim.
                        for (int k = 0; k < 10; ++k) for (double e : {-1., 1.}) press(b.pos + t * V(cos(k * .6283) * p.half.x, e * p.half.y, sin(k * .6283) * p.half.z));
                    } else corners(b.pos, t, p.half, p.shape == Box ? 1. : .80);
                } else if (b.parts.size() <= 4)
                    for (const auto& p : b.parts) corners(b.pos + m * p.at, m * glm::mat3_cast(p.turn), p.half, 1.);
                else corners(b.pos, m, b.half, .97);
                if (deepest > 0.) b.pos += n * min(deepest, .20) * .7;
                const double stir = length(b.vel) + length(b.spin) * size;
                if (touching && stir < .22) {
                    b.vel *= .80, b.spin *= .72;
                    if ((b.still += h) > .35) b.asleep = true, b.vel = b.spin = V(0.);
                } else b.still = 0.;
            } else b.still = 0.;
            if (!b.chip && any) {
                // Houses, rocks and trees do not give way to rubble.
                if (b.panel<0 && length(b.vel) > .8 && !Road::proving) {
                    road.world.grow(b.pos.x, b.pos.z);
                    if (const auto it = road.world.cells.find(road.world.key(b.pos.x, b.pos.z)); it != road.world.cells.end())
                        for (int id : it->second) {
                            const auto& o = road.world.objects[id];
                            if (o.energy < 1e11 && o.kind != "tree") continue;
                            const V d = b.pos - o.centre;
                            if (abs(d.y) > o.half.y + size) continue;
                            const double a = o.cosine * d.x - o.sine * d.z, c = o.sine * d.x + o.cosine * d.z, r = min({b.half.x, b.half.y, b.half.z}) + .05, ox = o.half.x + r - abs(a), oz = o.half.z + r - abs(c);
                            if (ox <= 0. || oz <= 0.) continue;
                            const V x(o.cosine, 0., -o.sine), z(o.sine, 0., o.cosine), out = ox < oz ? x * (a < 0. ? -1. : 1.) : z * (c < 0. ? -1. : 1.);
                            b.pos += out * min(min(ox, oz), .4);
                            if (const double into = -dot(b.vel, out); into > 0.) {
                                b.vel += out * into * 1.25, b.spin *= .8;
                                if (into > 2.) noises.push_back({b.pos, b.parts[0].layer, .5 * b.mass * into * into, false});
                            }
                        }
                }
                const int gx = int(floor(b.pos.x / 1.2)), gz = int(floor(b.pos.z / 1.2));
                const double reach=b.panel>=0 ? 2.6 : widestPanel;
                const int span=reach>0.?int(ceil((size+reach)/1.2)):1;
                for (int j = gz - span; j <= gz + span; ++j) for (int k = gx - span; k <= gx + span; ++k)
                    if (const auto it = grid.find(k * 73856093 ^ j * 19349663); it != grid.end())
                        for (int o : it->second)
                            if (o != i && (o > i || bodies[o].asleep || bodies[o].fixed) && length(bodies[o].pos - b.pos) < size + length(bodies[o].half)) contact(b, bodies[o]);
            }
            if (!isfinite(b.pos.x + b.pos.y + b.pos.z + b.rot.w) || b.pos.y < y - 60.) b.life = 0.;
        }
        if(widestPanel>0. && !Road::proving) for(auto& b:bodies)
            if(b.panel>=0 && !b.fixed && !b.asleep && b.life>0.) scenery::finish(b,road.world);
    }
    const size_t was = bodies.size();
    erase_if(bodies, [&](const Body& b) { return b.age > b.life || (length(b.pos - eye) > 520. && !b.fixed) || length(b.pos - eye) > 1500.; });
    if (bodies.size() != was) ++revision;
    if (noises.size() > 64) noises.erase(noises.begin(), noises.end() - 64);
}
void Lom::forget() {
    bodies.clear(), holes.clear(), cells.clear(), noises.clear(), puffs.clear();
    ++holeVersion, ++revision, smashed = 0;
}
// ---------------------------------------------------------------- the picture
void Lom::draw(V eye, double range, vector<Chip>& out, const function<bool(V, double)>& seen) {
    const auto add = [&](V at, const glm::dmat3& m, const Part& p, float tone) {
        const auto t = m * glm::mat3_cast(p.turn);
        const V c = at + m * p.at;
        out.push_back({glm::vec4(glm::vec3(t[0].x, t[1].x, t[2].x), float(c.x)), glm::vec4(glm::vec3(t[0].y, t[1].y, t[2].y), float(c.y)), glm::vec4(glm::vec3(t[0].z, t[1].z, t[2].z), float(c.z)),
                       glm::vec4(glm::vec3(p.half), float(p.layer)), glm::vec4(p.tint * tone, p.layer==Crown?6.f:float(p.shape))});
    };
    const int n = int(ceil(range / cell)), ci = int(floor(eye.x / cell)), cj = int(floor(eye.z / cell));
    const auto prop = [&](const Prop& p) {
        if (p.hedge>=0) {
            const double distance=length(p.at-eye);
            if (distance<(p.opened?range:104.) && seen(p.at+V(0.,.6,0.),1.65))
                drawHedge(p,road.world.wild.hedges[p.hedge],clock,distance,add);
            return;
        }
        if (p.broken || p.box >= 0) return;
        const double r = max(length(p.plan->low), length(p.plan->high)), d = length(p.at - eye);
        if (d > range * clamp(.35 + r * .28, .35, 1.) || !seen(p.at + V(0., .5 * p.plan->high.y, 0.), r)) return;
        const auto m = glm::mat3_cast(about(p.yaw));
        for (const auto& q : p.plan->parts)
            if (max({q.half.x, q.half.y, q.half.z}) * 900. > d) add(p.at, m, q, p.tone);
    };
    for (int j = cj - n; j <= cj + n; ++j) for (int i = ci - n; i <= ci + n; ++i) {
        const V middle((i + .5) * cell, eye.y, (j + .5) * cell);
        if (hypot(middle.x - eye.x, middle.z - eye.z) > range + cell) continue;
        if (const auto* list = around(i, j)) for (const auto& p : *list) prop(p);
    }
    for (const auto& p : set) prop(p);
    for (const auto& b : bodies) {
        if (b.panel >= 0) continue;
        const double r = length(b.half), d = length(b.pos - eye);
        if (d > min(range, 30. + r * 900.) || !seen(b.pos, r)) continue;
        const auto m = glm::mat3_cast(b.rot);
        for (const auto& q : b.parts) add(b.pos, m, q, 1.f);
    }
}
void Lom::place(const char* name, V at, double yaw, float tone) { set.push_back({&plan(name), at, yaw, tone}), ++revision; }
void Lom::clearSet() { set.clear(), ++revision; }
} // namespace coast
