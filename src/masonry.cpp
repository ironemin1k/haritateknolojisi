#include "game.h"

namespace coast {
namespace {
const V up(0., 1., 0.);
using Wall = Road::Landscape::Object;
V along(const Wall& o) { return V(o.cosine, 0., -o.sine); }
V face(const Wall& o) { return V(o.sine, 0., o.cosine); }
struct Pattern {
    unsigned seed;
    double operator()() {
        seed = 1664525u * seed + 1013904223u;
        return double(seed >> 8) / 16777216.;
    }
};
}

void Farm::releaseBrick(const Brickwork& block, V velocity, double spin, bool keep) {
    if (fragments.size() >= 420)
        fragments.pop_front();
    V axis = normalize(block.rotation * V(.22, .51, .82));
    fragments.push_back({block.pos, velocity, axis, block.size, 0., spin, 0., true});
    auto& f = fragments.back();
    f.rotation = block.rotation;
    f.clay = block.clay;
    f.keep = keep;
    f.scree = true;
}

// Only the short broken ends remain bonded. Each end remembers the
// neighbouring pier that carries it, including a return around a corner.
void Farm::breakBay(int id, V dir, V point, double speed, bool propagate) {
    const auto& objects = road.world.objects;
    const auto& wall = objects[id];
    const auto& walls = road.world.facades.at(wall.building);
    V x = along(wall), z = face(wall);
    const double bottom = wall.centre.y - wall.half.y + .24;
    const double height = 2. * wall.half.y - .32;
    const double strike = clip(dot(point - wall.centre, x), -wall.half.x, wall.half.x);
    Pattern rand{uint32_t(id + 1) * 43933u};
    Q orientation = glm::angleAxis(atan2(wall.sine, wall.cosine), up);
    // Dislodge the actual toothed edges of any earlier breach.
    for (int adjacent : walls) {
        auto group = returns.find(adjacent);
        if (group == returns.end())
            continue;
        erase_if(group->second, [&](const Brickwork& block) {
            if (block.support != id)
                return false;
            releaseBrick(block, dir * (.45 + 1.85 * rand()) + x * (rand() - .5),
                         4. * rand() - 2., false);
            return true;
        });
        if (group->second.empty())
            returns.erase(group);
    }
    if (propagate) {
        for (double sign : {-1., 1.}) {
            V end = wall.centre + x * (sign * wall.half.x);
            int anchor = -1;
            double nearest = .38;
            for (int adjacent : walls) {
                if (adjacent == id || (impacts.contains(adjacent) && impacts.at(adjacent).broken()))
                    continue;
                const auto& other = objects[adjacent];
                V span = along(other) * other.half.x;
                double distance = min(length(end - other.centre + span), length(end - other.centre - span));
                if (distance < nearest) {
                    anchor = adjacent;
                    nearest = distance;
                }
            }
            if (anchor < 0)
                continue;
            const auto& pier = objects[anchor];
            double transfer = smooth(3., .04, abs(sign * wall.half.x - strike)) * smooth(7., 34., speed);
            auto& state = impacts[anchor];
            // Stress is local to the struck joint. Secondary cracking
            // cannot itself remove a second load bearing wall.
            double strain = min(.24 * transfer, max(0., .92 - state.damage));
            if (strain > .004) {
                state.damage += strain;
                if (strain * pier.energy > state.strongest) {
                    state.strongest = strain * pier.energy;
                    state.strike = end;
                    state.strike.y = clip(point.y + .42, bottom + .3, bottom + height);
                    state.axis = along(pier);
                }
                wake(anchor, state);
            }
            auto& edge = returns[id];
            const int courses = max(8, int(round(height / .146)));
            const double h = height / courses;
            for (int row = 0; row < courses; ++row) {
                double y = (row + .5) * h;
                double reach = .035 + .103 * rand() + .065 * (row % 2);
                // The blow strips plaster at bumper height. Above the
                // head opening, stagger courses towards the lintel.
                double top = smooth(height - 1.08, height + .04, y);
                reach *= 1. - .62 * smooth(.85, .04, abs(bottom + y - point.y));
                reach += top * top * min(wall.half.x - .22, .77 + .33 * rand());
                double limit = min(wall.half.x, max(.04, reach));
                for (double t = -.033; t < limit - .014;) {
                    double w = min(limit - t, .265 + .144 * rand());
                    auto centre = end - x * (sign * (t + .5 * w)) + z * (.048 * rand() - .009);
                    centre.y = bottom + y;
                    Q q = orientation * glm::angleAxis((rand() - .5) * .087, V(0,0,1));
                    edge.push_back({centre, V(w, h * .987, .31 + .073 * rand()), q, rand(), anchor});
                    t += w;
                }
            }
        }
    }
    // The ejected courses span the actual opening. A fraction spalls
    // outwards while the struck core follows the incoming momentum.
    const int count = propagate ? 22 : 10;
    for (int i = 0; i < count; ++i) {
        double lateral = ((i % 5 + .14 + .72 * rand()) * .4 - 1.) * wall.half.x;
        double y = .21 + (i / 5 + .72 * rand()) * (height - .26) / ceil(count / 5.);
        V p = wall.centre + x * lateral;
        p.y = bottom + y;
        double distance = hypot(lateral - strike, p.y - point.y);
        double transfer = smooth(3.9, .26, distance);
        double impulse = min(9.8, .27 * speed) * (.16 + .84 * transfer);
        bool spall = i % 4 == 1;
        V v = dir * (spall ? -.46 * impulse : impulse) + x * ((rand() - .5) * 3.3) +
              up * (rand() * 2.35 * transfer);
        V size(.135 + .221 * rand(), .083 + .073 * rand(), .114 + .113 * rand());
        releaseBrick({p, size, orientation, rand(), -1}, v, (rand() - .5) * (4. + impulse), i % 3 == 0);
    }
    source = point;
    stoneHit = max(stoneHit, clip(.25 + .026 * speed));
}

// Every floor has four load-bearing leaves and an independent slab.
// A single final section carries the roof and its fixtures.
M Farm::Section::pose(double age) const {
    double time = max(0., age - start);
    double u = min(1.22, time / (impact - start));
    V centre = pivot + drift * time - up * (4.905 * time * time);
    auto rotation = glm::angleAxis(turn * u * u, axis) * glm::angleAxis(roll * u * u, cross(axis, up));
    return glm::translate(M(1.), centre) * glm::mat4_cast(rotation) *
           glm::translate(M(1.), -pivot);
}

void Farm::loseFooting(const Wall& top, double floor, V tipping) {
    const auto& plan = road.world.storeys.at(top.building);
    const auto& levels = plan.levels;
    V x = along(top), z = face(top);
    V normals[] = {z, x, -x, -z};
    V weak = cross(tipping, up);
    V origin = top.centre - up * top.half.y;
    auto& parts = collapsing[top.building];
    parts.clear();
    parts.reserve(plan.panels.size());
    for (const auto& panel : plan.panels) {
        int level = panel.level, side = panel.side;
        bool roof = side == 5, slab = side >= 4;
        V n = slab ? weak : normals[side];
        double radius = slab ? 0. : (side == 0 || side == 3 ? top.half.z : top.half.x) - .12;
        V pivot = origin + up * levels[level] + n * radius + cross(up,n) * panel.middle;
        bool unsupported = false;
        if (!slab) {
            // Look up this window's own footing before clearing the
            // remaining foundation. A pier already lost has no hold time.
            for (int id : road.world.facades[top.building]) {
                const auto& bay = road.world.objects[id];
                if (dot(face(bay), n) < .99 || abs(dot(pivot - bay.centre, along(bay))) > bay.half.x)
                    continue;
                unsupported = impacts.contains(id) && impacts.at(id).broken();
                break;
            }
        }
        Pattern material{unsigned(top.building + 1) * 11027u + unsigned(parts.size()) * 17293u};
        double exposure = slab ? .5 : .5 + .5 * dot(n, weak);
        V swing = n;
        double angle = slab ? (roof ? .162 : .085) : .19 + .22 * exposure + .32 * material();
        double roll = slab ? 0. : (material() - .5) * .39;
        double lead = slab ? sin(angle) * (abs(dot(x,n)) * top.half.x + abs(dot(z,n)) * top.half.z)
                           : abs(sin(roll)) * panel.half;
        double ground = clip(debrisFloor(pivot), floor - .45, floor + .45);
        double height = max(.4, pivot.y - ground - lead);
        double delay = slab ? .055 : .084 * (1. - exposure) + (unsupported ? 0. : .06) + material() * .043;
        double start = .077 * level + delay + (roof ? .034 : 0.);
        double impact = start + sqrt(height / 4.905);
        double finish = impact + (roof ? .14 : slab ? .083 : .074 + .053 * material());
        V drift = swing * (slab ? .23 : .14 + .31 * exposure + material() * .31);
        parts.push_back({pivot, cross(up, swing), drift, start, impact, finish, angle, ground, side, panel.half, roll});
        indexFall(top, slab ? (roof ? .38 : .17) : levels[level + 1] - levels[level], parts.back());
    }
}

// The masonry, rafters, sound and dust share the landing time of the
// actual section. Spawn free pieces just before contact so roof rebounds
// and secondary strikes go through the ordinary debris solver.
void Farm::roofFall(int id, const Blow& b, double previous) {
    const auto& o = road.world.objects[id];
    const auto& parts = collapsing.at(o.building);
    V x = along(o), z = face(o);
    int perWall = max(2, 102 / int(parts.size()));
    for (int i = 0; i < int(parts.size()); ++i) {
        const auto& part = parts[i];
        bool roof = part.side == 5, slab = part.side >= 4;
        if (part.finish >= part.impact && previous < part.impact && b.age >= part.impact) {
            source = part.pivot + part.drift * (part.impact - part.start);
            source.y = part.ground;
            stoneHit = max(stoneHit, roof ? .94 : slab ? .76 : .52);
        }
        double release = min(part.impact - .145, part.finish + .5 * stepTime);
        if (previous >= release || b.age < release)
            continue;
        Pattern rand{unsigned(id) * 8191u + unsigned(i + 1) * 233u};
        M pose = part.pose(release);
        V outward = cross(part.axis, up);
        bool across = part.side == 0 || part.side == 3;
        int count = roof ? 22 : slab ? perWall + 4 : perWall;
        for (int k = 0; k < count; ++k) {
            double u = (k + rand()) / count * 2. - 1.;
            V offset = slab ? x * (u * o.half.x) + z * ((2. * rand() - 1.) * o.half.z)
                            : (across ? x : z) * (part.half * u) + up * (.23 + rand() * 1.38);
            V p = V(pose * glm::dvec4(part.pivot + offset, 1.));
            if (part.obstructed)
                p = part.stop + (p - part.stop)*.4;
            p.y = max(p.y, debrisFloor(p) + .24);
            V velocity = part.drift + outward * ((slab ? .7 : 2.2) * rand()) -
                         up * (9.81 * (release - part.start));
            if (part.obstructed)
                velocity -= outward * (1.7 * dot(outward,velocity));
            velocity *= sqrt(clip(part.residual));
            Q q = glm::quat_cast(glm::dmat3(pose)) * glm::angleAxis(rand() * pi, up);
            if ((roof && k % 4 == 0) || (!slab && k == 0 && rand() < .36)) {
                if (fragments.size() >= 420)
                    fragments.pop_front();
                fragments.push_back({p, velocity, x, V(.7 + rand() * .94,.103,.144), 0., 4. * rand() - 2., 0., false});
                fragments.back().rotation = q;
                continue;
            }
            V size(.21 + .217 * rand(), .11 + .065 * rand(), .14 + .112 * rand());
            if (slab)
                size *= roof ? V(.88, .53, 1.21) : V(1.38, .91, 1.48);
            double fired = roof ? .12 + .36 * rand() : slab ? .8 + .2 * rand() : rand();
            releaseBrick({p, size, q, fired, -1}, velocity, rand() * 8. - 4., slab || k % 3 == 0);
        }
    }
}

// Rehydrate only the stones within reach. The old pose is removed from
// the resting cell so a brick never reappears at the original breach.
void Farm::looseRubble(V centre, double radius) {
    if (rubble.empty())
        return;
    for (int z = int(floor((centre.z-radius)/12.)); z <= int(floor((centre.z+radius)/12.)); ++z)
        for (int x = int(floor((centre.x-radius)/12.)); x <= int(floor((centre.x+radius)/12.)); ++x) {
            auto cell = rubble.find(x + z * 4096);
            if (cell == rubble.end())
                continue;
            erase_if(cell->second, [&](const Brickwork& block) {
                if (fragments.size() >= 420 || dot(block.pos - centre, block.pos - centre) > radius * radius)
                    return false;
                releaseBrick(block, V(0.), 0., true);
                auto& piece = fragments.back();
                piece.age = .1;
                piece.sleeping = true;
                return true;
            });
            if (cell->second.empty())
                rubble.erase(cell);
        }
}
} // namespace coast
