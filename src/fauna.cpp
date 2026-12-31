// See fauna.h.
#include "fauna.h"
#include "game.h"
#include "relief.h"
namespace coast {
namespace {
double turned(double a) { return atan2(sin(a), cos(a)); }
struct Nature_ { double size, walk, run, flee; int least, most; double spread; };
constexpr Nature_ natures[Fauna::Count] = {{1., .55, 6.2, 17., 9, 26, 22.}, {1., .6, 7., 19., 5, 12, 20.}, {1., .5, 6., 13., 1, 4, 12.}, {1., .5, 5., 13., 5, 12, 30.}, {1., .8, 11., 24., 4, 9, 30.}, {1., .7, 11., 42., 2, 5, 16.}, {1., 1.1, 7., 9., 1, 1, 6.}, {1., .7, 7., 8., 1, 1, 5.}, {1., .4, 4.2, 8., 4, 9, 6.},
                                             {1., 9., 13., 16., 7, 18, 60.}, {1., 13., 19., 0., 9, 22, 70.}, {1., 8., 12., 24., 5, 12, 50.}, {1., 11., 12., 0., 3, 6, 160.}};
} // namespace
bool Fauna::pasture(double x, double z, double steep) const {
    const auto& wild = road.world.wild;
    if (!wild.ground || x < wild.ground.x0 + 40. || z < wild.ground.z0 + 40. || x > wild.ground.x0 + (wild.ground.w - 24) * wild.ground.step || z > wild.ground.z0 + (wild.ground.h - 24) * wild.ground.step) return false;
    const double y = wild.ground.height(x, z), d = 3.;
    if (y < 2.5 || y > 1650. || hypot(wild.ground.height(x + d, z) - wild.ground.height(x - d, z), wild.ground.height(x, z + d) - wild.ground.height(x, z - d)) / (2. * d) > steep) return false;
    if (wild.water(x, z) > y - .3 || wild.mire(x, z) > .05) return false;
    const int i = int((x - wild.ground.x0) / 4.), j = int((z - wild.ground.z0) / 4.);
    if (wild.gives && i >= 0 && j >= 0 && i < wild.soilW && j < wild.soilH && wild.gives[4 * (size_t(j) * wild.soilW + i) + 2]) return false; // fields, yards and paving
    const auto n = road.nearest(x, z, y);
    return n.d > road.at(n.s).hw + 5.;
}
// What lives in a square of the country is decided once, by the square itself.
void Fauna::settle(int i, int j) {
    auto& list = cells[int64_t(i) << 32 | uint32_t(j)];
    seed = unsigned(i * 73856093) ^ unsigned(j * 19349663) ^ 0x51ed27u, rnd(), rnd();
    const auto& wild = road.world.wild;
    const double x0 = i * cell, z0 = j * cell;
    const auto put = [&](Species k, V at, int flock, double seedy) {
        Beast b{};
        b.kind = k, b.at = b.was = b.home = b.goal = at, b.yaw = b.wasYaw = rnd() * 6.283, b.size = .88 + .24 * rnd(), b.phase = rnd() * 6.283, b.clock = rnd() * 6., b.seed = rnd(), b.flock = flock;
        const auto c = [&](double r, double g, double bl) { return glm::vec4(float(r), float(g), float(bl), 0.f); };
        switch (k) {
        case Sheep: b.tint = rnd() < .08 ? c(.09, .075, .065) : c(.62 + .1 * rnd(), .58 + .08 * rnd(), .50 + .06 * rnd()); break;
        case Goat: b.tint = rnd() < .5 ? c(.66, .63, .58) : rnd() < .5 ? c(.22, .13, .08) : c(.10, .09, .085); break;
        case Donkey: b.tint = rnd() < .7 ? c(.27, .25, .24) : c(.17, .12, .09); break;
        case Cow: b.tint = seedy < .6 ? c(.58, .42, .25) : c(.30, .16, .085); break;
        case Horse: b.tint = rnd() < .4 ? c(.27, .13, .06) : rnd() < .5 ? c(.12, .08, .06) : c(.46, .42, .37); break;
        case Deer: b.tint = c(.36, .19, .09); break;
        case Dog: b.tint = rnd() < .4 ? c(.10, .09, .085) : rnd() < .5 ? c(.44, .29, .15) : c(.62, .58, .52); break;
        case Cat: b.tint = rnd() < .35 ? c(.52, .27, .10) : rnd() < .5 ? c(.12, .115, .11) : c(.36, .33, .30); break;
        case Hen: b.tint = rnd() < .5 ? c(.34, .17, .09) : rnd() < .5 ? c(.70, .68, .63) : c(.13, .11, .10); break;
        case Gull: b.tint = c(.80, .81, .82); break;
        case Vulture: b.tint = c(.34, .25, .16); break;
        default: b.tint = c(.045, .048, .060);
        }
        list.push_back(b);
    };
    const auto flockOf = [&](Species k, V mid) {
        const auto& n = natures[k];
        const int count = n.least + int(rnd() * (n.most - n.least + 1)), flock = int(rnd() * 1e6);
        const double kin = rnd();
        for (int q = 0, tries = 0; q < count && tries < count * 6; ++tries) {
            const double a = rnd() * 6.283, r = n.spread * sqrt(rnd());
            const V at(mid.x + cos(a) * r, 0., mid.z + sin(a) * r);
            if (k < birds && !pasture(at.x, at.z)) continue;
            put(k, V(at.x, road.skin(at.x, at.z), at.z), flock, kin), ++q;
        }
    };
    // Which kind belongs here: by height, by wood, by how far the sea is.
    for (int go = 0; go < 2; ++go) {
        const V at(x0 + rnd() * cell, 0., z0 + rnd() * cell);
        const double pick = rnd();
        if (!pasture(at.x, at.z, .34)) continue;
        const double y = wild.ground.height(at.x, at.z), wood = road.relief ? road.relief->wood(at.x, at.z) : 0.;
        const auto soil = wild.soil(at.x, at.z);
        if (wood > .45) { if (pick < .16) flockOf(Deer, at); continue; }
        if (soil.snow > .4) continue;
        if (y > 620.) { if (pick < .10) flockOf(Horse, at); else if (pick < .30) flockOf(Sheep, at); else if (pick < .38) flockOf(Goat, at); }
        else if (y > 240.) { if (pick < .12) flockOf(Cow, at); else if (pick < .26) flockOf(Sheep, at); else if (pick < .32) flockOf(Horse, at); }
        else { if (pick < .16) flockOf(Sheep, at); else if (pick < .24) flockOf(Goat, at); else if (pick < .31) flockOf(Donkey, at); }
    }
    // Round the houses: hens and dogs at the farms, cats in the towns.
    for (const auto& e : wild.errands) {
        if (e.kind != 0.f || e.x < x0 || e.x >= x0 + cell || e.z < z0 || e.z >= z0 + cell) continue;
        const double pick = rnd(), a = rnd() * 6.283;
        const V at(e.x + cos(a) * 2.2, e.y, e.z + sin(a) * 2.2);
        const bool town = [&] { for (const auto& f : wild.finds) if (f.r > 60. && hypot(e.x - f.x, e.z - f.z) < f.r * 1.2) return true; return false; }();
        const auto n = road.nearest(at.x, at.z, at.y);
        if (n.d < road.at(n.s).hw + 1.4) continue;
        if (town) { if (pick < .10) put(Cat, V(at.x, road.skin(at.x, at.z), at.z), 0, 0.); }
        else if (pick < .42) { const V mid(e.x + cos(a) * 7., 0., e.z + sin(a) * 7.); const int flock = int(rnd() * 1e6); for (int k = 0; k < 7; ++k) { const V p(mid.x + (rnd() - .5) * 9., 0., mid.z + (rnd() - .5) * 9.); const auto m = road.nearest(p.x, p.z, e.y); if (m.d > road.at(m.s).hw + 2.) put(Hen, V(p.x, road.skin(p.x, p.z), p.z), flock, 0.); } }
        else if (pick < .62) put(Dog, V(at.x, road.skin(at.x, at.z), at.z), 0, 0.);
    }
    // And the air above it.
    const V mid(x0 + cell * .5, 0., z0 + cell * .5);
    const double y = wild.ground.height(mid.x, mid.z), here = rnd();
    bool harbour = false, town = false;
    for (const auto& f : wild.finds) if (f.r > 60. && hypot(mid.x - f.x, mid.z - f.z) < f.r + 130.) town = true, harbour |= wild.ground.height(f.x, f.z) < 26.;
    const auto fly = [&](Species k, double up) { flockOf(k, mid); for (auto& b : list) if (b.kind == k) b.at.y = b.was.y = b.home.y = max(0., wild.ground.height(b.at.x, b.at.z)) + up * (.7 + .6 * rnd()); };
    if (harbour && here < .62) fly(Gull, 19.);
    else if (town && here < .55) fly(Swallow, 13.);
    else if (y < 3. && here < .12) fly(Gull, 16.);
    else if (y > 260. && here > .955) fly(Vulture, 90.);
    else if (y > 8. && here > .88 && here < .94) fly(Crow, 13.);
}
void Fauna::ground(Beast& b, double dt, const vector<Danger>& cars) {
    const auto& n = natures[b.kind];
    b.clock -= dt;
    // ---- a car?
    V away(0.);
    double near_ = 1e9;
    for (const auto& c : cars) {
        const V d(b.at.x - c.at.x, 0., b.at.z - c.at.z);
        const double l = length(d), v = length(c.vel);
        if (l > 90. || abs(b.at.y - c.at.y) > 6.) continue;
        near_ = min(near_, l);
        // It counts where it will be, not where it is.
        const V soon = c.at + c.vel * clip(l / max(4., v), 0., 1.6), e(b.at.x - soon.x, 0., b.at.z - soon.z);
        const double m = min(l, length(e)), reach = n.flee * (.6 + .4 * clip(v / 12.)) + c.reach;
        if (m < reach) {
            const V side = v > 1. ? V(-c.vel.z, 0., c.vel.x) / v : V(0.);
            away += normalize(e + V(1e-3)) * (1.2 - m / reach) + side * (dot(d, side) < 0. ? -.9 : .9) * (1. - m / reach);
            b.fright = max(b.fright, 1.2 + 1.5 * (1. - m / reach));
        }
    }
    b.fright = max(0., b.fright - dt);
    double want = 0., head = b.yaw;
    if (b.fright > 0.) {
        if (length(away) > .01) b.goal = b.at + normalize(away) * 14.;
        const V d = b.goal - b.at;
        want = n.run * clip(b.fright * .8 + .2), head = atan2(d.z, d.x);
    } else {
        if (b.clock <= 0.) {
            const double r = rnd();
            b.wander = r < .30 ? 3. + 5. * rnd() : 0., b.clock = r < .30 ? b.wander : 5. + 12. * rnd();
            const V d = b.home - b.at;
            const double a = length(d) > n.spread * .7 ? atan2(d.z, d.x) + (rnd() - .5) : rnd() * 6.283;
            b.goal = b.at + V(cos(a), 0., sin(a)) * 9.;
            b.look = (rnd() - .5) * 1.7;
        }
        b.wander = max(0., b.wander - dt);
        if (b.wander > 0.) { const V d = b.goal - b.at; want = n.walk, head = atan2(d.z, d.x); }
    }
    b.pace += (want - b.pace) * min(1., dt * (want > b.pace ? 3.5 : 2.2));
    const double turn = clip(turned(head - b.yaw), -1., 1.) * (b.fright > 0. ? 5.5 : 1.7);
    b.yaw += turn * dt * smooth(0., .15, b.pace + (b.fright > 0. ? .2 : 0.));
    if (b.pace > .02) {
        const V next = b.at + V(cos(b.yaw), 0., sin(b.yaw)) * (b.pace * dt);
        const bool tame = b.kind >= Dog;
        const auto r = road.nearest(next.x, next.z, b.at.y);
        // Nobody walks onto a road or into a wall by himself; whoever flees looks for another way.
        if (r.d > road.at(r.s).hw + .8 && (tame || pasture(next.x, next.z, .85) || b.fright > 0.)) b.at.x = next.x, b.at.z = next.z;
        else b.goal = b.home, b.yaw += (rnd() < .5 ? -1. : 1.) * dt * 3.5, b.pace *= .9;
        b.phase += b.pace * dt * (b.kind == Hen || b.kind == Cat ? 9. : b.kind == Sheep || b.kind == Goat || b.kind == Dog ? 5.2 : 3.4) / max(.5, b.size);
    }
    b.at.y = road.skin(b.at.x, b.at.z);
    const bool eats = b.kind <= Deer || b.kind == Hen;
    b.graze += ((eats && b.fright <= 0. && near_ > n.flee * 1.5 && b.wander <= 0. && b.clock > 1.2 ? 1. : 0.) - b.graze) * min(1., dt * 1.8);
}
void Fauna::air(Beast& b, double dt, double t, const vector<Danger>&) {
    const auto& n = natures[b.kind];
    // A wide ring round the place, each on its own, all of them drawn to where the flock is.
    const double w = n.walk / (n.spread * (.55 + .5 * b.seed)), a = t * w * (b.flock & 1 ? 1. : -1.) + b.seed * 6.283, wob = .35 * sin(t * .23 + b.seed * 40.) + .2 * sin(t * .61 + b.seed * 17.);
    const V goal = b.home + V(cos(a), 0., sin(a)) * (n.spread * (.55 + .5 * b.seed) * (1. + .4 * wob)) + V(0., 4. * sin(t * .31 + b.seed * 9.) * (b.kind == Vulture ? 3. : 1.), 0.);
    V d = goal - b.at;
    const double l = max(1e-3, length(d));
    b.vel += (d / l * n.walk * clip(l / 9., .4, 1.5) - b.vel) * min(1., dt * (b.kind == Swallow ? 2.6 : 1.1));
    const double was = b.yaw;
    b.at += b.vel * dt;
    b.yaw = atan2(b.vel.z, b.vel.x);
    b.bank += (clip(turned(b.yaw - was) / max(dt, 1e-3) * .55, -1.1, 1.1) - b.bank) * min(1., dt * 4.);
    // Beats and glides: the vulture hardly ever moves a wing.
    const double beat = b.kind == Vulture ? .06 : b.kind == Swallow ? smooth(-.2, .5, sin(t * 1.9 + b.seed * 30.)) : b.kind == Gull ? smooth(.1, .8, sin(t * .7 + b.seed * 20.)) : .9;
    b.graze += (1. - beat - b.graze) * min(1., dt * 3.);
    b.phase += dt * (b.kind == Swallow ? 22. : b.kind == Crow ? 13. : b.kind == Gull ? 11. : 7.);
    b.pace = beat;
    if (const double y = road.world.height(b.at.x, b.at.z) + 3.; b.at.y < y) b.at.y += (y - b.at.y) * min(1., dt * 3.);
}
void Fauna::step(double dt, double t, V eye, const vector<Danger>& cars, double dark, double rain) {
    if (dt <= 0.) return;
    const int i0 = int(floor(eye.x / cell)), j0 = int(floor(eye.z / cell));
    // One new square a frame is enough: they lie two hundred metres off when they are asked for.
    // One jump of the player, and all of them at once.
    bool made = false;
    const bool leap = !cells.contains(int64_t(i0) << 32 | uint32_t(j0));
    for (int r = 0; r <= 2 && !made; ++r)
        for (int j = j0 - r; j <= j0 + r && !made; ++j) for (int i = i0 - r; i <= i0 + r && !made; ++i)
            if (max(abs(i - i0), abs(j - j0)) == r && !cells.contains(int64_t(i) << 32 | uint32_t(j))) settle(i, j), made = !leap;
    if (cells.size() > 90) erase_if(cells, [&](const auto& c) { return abs(int(c.first >> 32) - i0) > 5 || abs(int(int32_t(c.first)) - j0) > 5; });
    for (int j = j0 - 2; j <= j0 + 2; ++j) for (int i = i0 - 2; i <= i0 + 2; ++i) {
        const auto it = cells.find(int64_t(i) << 32 | uint32_t(j));
        if (it == cells.end()) continue;
        for (auto& b : it->second) {
            b.was = b.at, b.wasYaw = b.yaw;
            if (b.kind < birds) ground(b, dt, cars);
            else if (b.sits) b.phase += dt * 6., b.pace = 1.;
            else if (dark < .8 && rain < .6) air(b, dt, t, cars);
        }
    }
    asleep_ = dark, wet_ = rain;
}
void Fauna::collect(V eye, vector<Row>& out) const {
    const int i0 = int(floor(eye.x / cell)), j0 = int(floor(eye.z / cell));
    for (int j = j0 - 2; j <= j0 + 2; ++j) for (int i = i0 - 2; i <= i0 + 2; ++i) {
        const auto it = cells.find(int64_t(i) << 32 | uint32_t(j));
        if (it == cells.end()) continue;
        for (const auto& b : it->second) {
            const double d = length(b.at - eye);
            if (d > (b.kind == Vulture ? 700. : b.kind >= birds ? 380. : b.kind >= Dog ? 90. : 330.) || (b.kind >= birds && (asleep_ > .8 || wet_ > .6))) continue;
            const auto& n = natures[b.kind];
            out.push_back({glm::vec4(glm::vec3(b.at), float(b.yaw)), glm::vec4(float(b.size), float(b.kind), float(fmod(b.phase, 6.2831853)), float(b.kind >= birds ? b.pace : clip(b.pace / n.run))), glm::vec4(float(b.graze), float(b.look), float(b.bank), float(b.seed)), b.tint});
            if (out.size() >= 620) return;
        }
    }
}
void Fauna::moved(V eye, vector<Moved>& out) const {
    const int i0 = int(floor(eye.x / cell)), j0 = int(floor(eye.z / cell));
    for (int j = j0 - 1; j <= j0 + 1; ++j) for (int i = i0 - 1; i <= i0 + 1; ++i)
        if (const auto it = cells.find(int64_t(i) << 32 | uint32_t(j)); it != cells.end())
            for (const auto& b : it->second) {
                if (length(b.at - eye) > 70. || length(b.at - b.was) < .004 || length(b.at - b.was) > 3. || out.size() > 60) continue;
                const auto place = [](V p, double yaw) { return glm::translate(glm::dmat4(1.), p) * glm::rotate(glm::dmat4(1.), -yaw, V(0., 1., 0.)); };
                const double r = b.kind >= birds ? .8 : b.kind <= Horse && b.kind >= Donkey ? 1.6 : 1.;
                out.push_back({place(b.at, b.yaw), place(b.was, b.wasYaw), V(-r, b.kind >= birds ? -r : 0., -r), V(r, r * 1.1, r)});
            }
}
void Fauna::line(V at, V along) {
    for (auto& [k, l] : cells) l.clear();
    static constexpr glm::vec3 coats[Count] = {{.66f, .62f, .54f}, {.22f, .13f, .08f}, {.27f, .25f, .24f}, {.30f, .16f, .085f}, {.27f, .13f, .06f}, {.36f, .19f, .09f}, {.44f, .29f, .15f}, {.36f, .33f, .30f}, {.42f, .17f, .07f}, {.80f, .81f, .82f}, {.05f, .05f, .06f}, {.045f, .048f, .06f}, {.34f, .25f, .16f}};
    static constexpr double wide[Count] = {1.5, 1.5, 1.8, 2.6, 2.6, 1.5, 1.1, .7, .6, .9, .5, .9, 2.2};
    double x = 0.;
    for (int k = 0; k < Count; ++k) {
        Beast b{};
        x += wide[k] * .5;
        const V p = at + along * x;
        x += wide[k] * .5;
        b.kind = Species(k), b.at = b.was = b.home = b.goal = V(p.x, k < birds ? road.skin(p.x, p.z) : p.y + 1.2, p.z), b.yaw = b.wasYaw = atan2(along.z, along.x), b.clock = 1e9, b.seed = .31, b.tint = glm::vec4(coats[k], 0.f), b.sits = k >= birds;
        cells[int64_t(int(floor(p.x / cell))) << 32 | uint32_t(int(floor(p.z / cell)))].push_back(b);
    }
}
int Fauna::near_(V eye, double r) const {
    int n = 0;
    for (const auto& [k, l] : cells) for (const auto& b : l) n += length(b.at - eye) < r;
    return n;
}
} // namespace coast
