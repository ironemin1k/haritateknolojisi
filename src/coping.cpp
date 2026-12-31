#include "game.h"

namespace coast {
namespace {
constexpr double apron = 2.66;
constexpr double lip = 35.39;
constexpr double edge = 36.01;
} // namespace

// The capping stones form a single row. Look up only those under the
// rounded contact patch, even when the wheel straddles two stones.
int Farm::copingAt(double x, double z, double radius, double& level) const {
    const auto& w = road.world;
    if (z < lip - radius || z > edge + radius || w.copingIds.empty())
        return -1;
    double dz = max({0., lip - z, z - edge});
    double span = radius + .58;
    auto first = lower_bound(w.copingIds.begin(), w.copingIds.end(), x - span,
                             [&](int id, double lo) { return w.objects[id].centre.x < lo; });
    int best = -1;
    for (; first != w.copingIds.end(); ++first) {
        const auto& o = w.objects[*first];
        if (o.centre.x > x + span)
            break;
        double dx = max(0., abs(o.centre.x - x) - o.half.x);
        double reach = radius * radius - dx * dx - dz * dz;
        if (reach < 0.)
            continue;
        auto b = impacts.find(*first);
        if (b != impacts.end() && b->second.broken())
            continue;
        // The tyre centre follows a circular arc over the upper corner.
        double y = o.centre.y + o.half.y - radius + sqrt(reach);
        if (y > level) {
            level = y;
            best = *first;
        }
    }
    return best;
}

double Farm::hitCoping(int id, V point, V direction, double speed, double energy) {
    if (energy < 26.)
        return 0.;
    const auto& o = road.world.objects[id];
    auto& b = impacts[id];
    if (b.broken())
        return 0.;
    double work = min(energy, (1. - b.damage) * o.energy);
    source = point;
    stoneHit = max(stoneHit, clip(.008 * sqrt(work), .055, .84));
    if (energy >= (1. - b.damage) * o.energy) {
        fracture(id, direction, point, speed);
        return work;
    }
    if (energy >= 220.) {
        wake(id, b);
        b.damage = min(.999, b.damage + .67 * work / o.energy);
        b.delay = .15;
        if (energy > b.strongest) {
            b.strike = point;
            b.axis = normalize(cross(V(0, 1, 0), direction));
            b.strongest = energy;
        }
    }
    return .67 * work;
}

void Farm::copingContacts(Car& car) {
    const bool close = !road.world.copingIds.empty() && car.z > lip - 3.1 && car.z < edge + 3.1 && car.x > -168. && car.x < 104.;
    const double c = close ? cos(car.h) : 0., s = close ? sin(car.h) : 0.;
    const auto& r = car.ride;
    for (int i = 0; i < 4; ++i) {
        auto& p = car.patch[i];
        int previous = p.coping;
        p.coping = -1;
        p.copingY = -1.e6;
        if (!close || p.deck >= 0)
            continue;
        double a = car.axle(i), t = car.trackOffset(i);
        double dx = c * a - s * t, x = car.x + dx, z = car.z + s * a + c * t;
        if (z < lip - .55 || z > edge + .32)
            continue;
        double y = r.active ? r.y + r.pitch * a + r.bank * t : apron;
        if (y < apron - .54)
            continue; // A wheel in the sea cannot climb through the wall.
        double vz = car.v * s + car.vy * c + car.r * dx;
        double vx = car.v * c - car.vy * s - car.r * (s * a + c * t);
        double drop = r.active ? max(0., -r.vy - r.dp * a - r.db * t) : 0.;
        if (z < edge && onQuay(V(x, 0, z)))
            p.copingY = apron;
        double level = apron;
        int id = copingAt(x, z, Gearbox::radius(), level);
        p.coping = id;
        if (id >= 0)
            p.copingY = level;
        // Sweep across the near corner too. A fast car can travel farther
        // than the rounding radius during a single 120 Hz world tick.
        double z0 = z - vz * stepTime;
        bool entering = vz > .1 && z0 < lip && z >= lip - Gearbox::radius();
        bool landing = drop > 1.8 && y <= level + .065 && y + drop * stepTime > level + .065;
        if (!entering && !landing)
            continue;
        double hitX = x;
        if (entering && z >= lip) {
            hitX -= vx * (z - lip) / vz;
            double top = apron;
            id = copingAt(hitX, lip, .09, top);
        }
        if (id < 0 || (previous == id && !landing))
            continue;
        const auto& o = road.world.objects[id];
        double top = o.centre.y + o.half.y;
        if (y > top + .07)
            continue;
        // Only the normal component loads the joint. Rolling along the
        // row or standing still never adds fatigue to a stone.
        double load = r.active ? clip(r.support[i], 0., 1.55) : 1.;
        double entry = entering && y < top ? vz : 0.;
        double vertical = landing ? drop : 0.;
        double mass = car.impactMass * (.075 + .034 * load);
        double strength = clip((top - apron) / .19, .68, 1.18);
        double energy = .5 * mass * entry * entry * strength + .125 * car.impactMass * vertical * vertical;
        if (energy < 26. || (r.active && r.airborne() && !landing))
            continue;
        V point(clip(hitX, o.centre.x - o.half.x, o.centre.x + o.half.x), top, entering ? lip : z);
        V dir = normalize(V(.24 * vx, 0., max(1., entry)));
        double work = hitCoping(id, point, dir, hypot(entry, vertical), energy);
        if (work <= 0.)
            continue;
        if (entry > 0.) {
            double loss = min(entry * .19, work / (car.impactMass * max(.5, entry)));
            car.v -= s * loss;
            car.vy -= c * loss;
            car.r = clip(car.r - dx * loss / car.yawRadius2, -3., 3.);
        }
        car.shake = max(car.shake, clip(.0021 * sqrt(work), .012, .32));
    }
    // Both wheels must see a gap immediately when one breaks the stone.
    if (close)
        for (int i = 0; i < 4; ++i) {
            auto& p = car.patch[i];
            if (p.coping < 0)
                continue;
            auto hit = impacts.find(p.coping);
            if (hit != impacts.end() && hit->second.broken()) {
                double a = car.axle(i), t = car.trackOffset(i);
                double x = car.x + c * a - s * t, z = car.z + s * a + c * t;
                double y = apron;
                p.coping = copingAt(x, z, Gearbox::radius(), y);
                p.copingY = p.coping >= 0 || onQuay(V(x, 0, z)) ? y : -1.e6;
            }
        }
}
} // namespace coast
