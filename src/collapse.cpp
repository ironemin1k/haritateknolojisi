#include "game.h"

namespace coast {
namespace {
using Solid = Road::Landscape::Object;
using Basis = glm::dmat3;
const V up(0., 1., 0.);
Basis axes(const Solid &o) {
    return {V(o.cosine, 0., -o.sine), up, V(o.sine, 0., o.cosine)};
}
struct Box {
    V centre, half;
    Basis basis;
    double reach(V n) const { return dot(glm::abs(n * basis), half); }
    V closest(V p) const { return centre + basis * glm::clamp((p - centre) * basis, -half, half); }
    V bounds() const {
        return glm::abs(basis[0]) * half.x + glm::abs(basis[1]) * half.y + glm::abs(basis[2]) * half.z;
    }
};
Box panelBox(const Solid &top, const Farm::Section &part, const M &pose) {
    V base = part.pivot + up * part.extent.y;
    return {V(pose * glm::dvec4(base, 1.)), part.extent, Basis(pose) * axes(top)};
}

// Use all 15 separating axes. A tilted corner can pass above a table
// without the two objects touching even when their map outlines overlap.
bool touches(const Box &a, const Box &b, V &normal, V &point) {
    V d = b.centre - a.centre;
    double closest = 1.e6;
    auto separate = [&](V n) {
        double sq = dot(n, n);
        if (sq < 1.e-10)
            return false;
        double s = dot(n, d), overlap = a.reach(n) + b.reach(n) - abs(s);
        if (overlap < 0.)
            return true;
        if (overlap * overlap < closest * closest * sq) {
            closest = overlap / sqrt(sq);
            normal = n * copysign(1. / sqrt(sq), s);
        }
        return false;
    };
    for (int i = 0; i < 3; ++i)
        if (separate(a.basis[i]) || separate(b.basis[i]))
            return false;
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j)
            if (separate(cross(a.basis[i], b.basis[j])))
                return false;
    point = b.closest(a.closest(b.centre));
    return true;
}

// Clip actual canopy triangles and skirt quads against the rotated
// section. The air under the cloth isn't a collider.
bool canopyContact(const Box &box, const Solid &o, V &point) {
    auto vertex = [&](int i) {
        const float *p = o.source + 3 * i;
        return V(p[0], p[1], p[2]);
    };
    auto rim = [&](int i) {
        V d = vertex(i) - o.centre;
        return d.y > .4 && d.x * d.x + d.z * d.z > .25;
    };
    auto intersects = [&](int start, int size) {
        // A convex quad clipped by six planes has at most ten corners.
        V v[12];
        for (int i = 0; i < size; ++i)
            v[i] = (vertex(start + i) - box.centre) * box.basis;
        for (int k = 0; k < 6 && size; ++k) {
            V output[12];
            int used = 0;
            auto distance = [&](V p) { return box.half[k / 2] - (k % 2 ? -1. : 1.) * p[k / 2]; };
            for (int i = 0; i < size; ++i) {
                V a = v[i], b = v[(i + 1) % size];
                double u = distance(a), w = distance(b);
                if (u >= 0.)
                    output[used++] = a;
                if ((u >= 0.) != (w >= 0.))
                    output[used++] = a + (b - a) * (u / (u - w));
            }
            copy_n(output, used, v);
            size = used;
        }
        if (!size)
            return false;
        point = box.centre + box.basis * v[0];
        return true;
    };
    // Each fan has two outer vertices and the central cap. Where the
    // model has a hanging valance, four more rim vertices follow it.
    for (int i = 0; i + 2 < o.count; ++i) {
        if (!rim(i) || !rim(i + 1) || rim(i + 2) || vertex(i + 2).y < vertex(i).y)
            continue;
        if (intersects(i, 3))
            return true;
        i += 2;
        if (i + 4 < o.count && rim(i + 1) && rim(i + 2) && rim(i + 3) && rim(i + 4)) {
            if (intersects(i + 1, 4))
                return true;
            i += 4;
        }
    }
    return false;
}
} // namespace

void Farm::indexFall(const Solid &top, double height, Section &part) {
    part.extent = V(top.half.x, height * .5, top.half.z);
    if (part.side < 4) {
        bool across = part.side == 0 || part.side == 3;
        part.extent = V(across ? part.half : .12, height * .5, across ? .12 : part.half);
    }
    // Cache local candidates once. No whole-map scan during the fall.
    const auto &world = road.world;
    double r = length(part.extent) + height * .5 + length(part.drift) * (part.impact - part.start);
    for (int z = int(floor((part.pivot.z - r) / 12.)); z <= int(floor((part.pivot.z + r) / 12.)); ++z)
        for (int x = int(floor((part.pivot.x - r) / 12.)); x <= int(floor((part.pivot.x + r) / 12.)); ++x) {
            auto cell = world.cells.find(x + 4096 * z);
            if (cell == world.cells.end())
                continue;
            for (int id : cell->second) {
                const auto &o = world.objects[id];
                if (o.building == top.building || o.kind == "gravel" || o.kind == "pool" || o.kind == "finish")
                    continue;
                double extra = o.kind == "parasol" ? 1.9 : o.half.x + o.half.z;
                V d = o.centre - part.pivot;
                if (abs(d.x) > r + extra || abs(d.z) > r + extra || d.y > height + o.half.y + 1. ||
                    o.centre.y + o.half.y < part.ground - .2)
                    continue;
                part.neighbours.push_back(id);
            }
        }
    auto &ids = part.neighbours;
    sort(ids.begin(), ids.end());
    ids.erase(unique(ids.begin(), ids.end()), ids.end());
}

void Farm::sectionContacts(double dt) {
    sectionHits.clear();
    const auto &world = road.world;
    for (auto &[house, parts] : collapsing) {
        int root = world.upper[house].front();
        const auto &top = world.objects[root];
        double age = impacts.at(root).age;
        for (int i = 0; i < int(parts.size()); ++i) {
            auto &part = parts[i];
            if (age <= part.start || age >= part.finish || part.neighbours.empty())
                continue;
            M pose = part.pose(age);
            Box box = panelBox(top, part, pose);
            V span = box.bounds();
            auto &ids = part.neighbours;
            // Remove each pair on the first closing contact. A panel
            // leaning on a wall cannot charge it again every 120 Hz tick.
            erase_if(ids, [&](int id) {
                const auto &o = world.objects[id];
                auto prior = impacts.find(id);
                if (prior != impacts.end() && prior->second.broken())
                    return true;
                Box prop{o.centre, o.half, axes(o)};
                if (o.cargo >= 0) {
                    const auto &body = cargo[o.cargo].body;
                    prop.centre = body.pos;
                    prop.basis = glm::mat3_cast(body.rotation);
                }
                V distance = glm::abs(box.centre - prop.centre);
                bool shade = o.kind == "parasol";
                V bounds = shade ? V(1.9, 1.6, 1.9) : prop.bounds();
                if (glm::any(glm::greaterThan(distance, span + bounds)))
                    return false;
                V n(0.), point(0.);
                bool canopy = shade && canopyContact(box, o, point);
                if (canopy)
                    n = -up;
                else if (!touches(box, prop, n, point))
                    return false;
                // Ignore intersections already authored into adjoining
                // buildings. Resting party walls carry no impact energy.
                if (age - part.start < .035)
                    return true;
                V local = (point - V(pose[3])) * Basis(pose);
                V velocity = (point - V(part.pose(age - dt) * glm::dvec4(local, 1.))) / dt;
                double closing = dot(velocity, n);
                if (closing < .14)
                    return false;
                double mass =
                    min(8200., 8. * box.half.x * box.half.y * box.half.z * (part.side == 5 ? 470. : 1510.));
                double work = .5 * mass * closing * closing;
                // The horizontal component topples street furniture.
                // Never normalise a purely vertical vector in fracture().
                V dir(velocity.x, 0., velocity.z);
                if (dot(dir, dir) < .01)
                    dir = cross(part.axis, up);
                sectionHits.push_back({house, i, id, point, normalize(dir), length(velocity), work, canopy});
                return true;
            });
        }
    }
    // Fracture may release another storey or recycle a fragment. Apply
    // hits after traversing the active set, strongest contact first.
    sort(sectionHits.begin(), sectionHits.end(), [](const SectionHit &a, const SectionHit &b) {
        if (a.work != b.work)
            return a.work > b.work;
        if (a.house != b.house)
            return a.house < b.house;
        return a.part != b.part ? a.part < b.part : a.id < b.id;
    });
    for (const auto &hit : sectionHits) {
        const auto &target = world.objects[hit.id];
        auto &part = collapsing.at(hit.house)[hit.part];
        if (part.obstructed || hit.work < 5.)
            continue;
        auto &state = impacts[hit.id];
        if (state.broken() || target.energy <= 0.)
            continue;
        double available = hit.work * part.residual;
        if (available < 5.)
            continue;
        double remaining = target.energy * (1. - state.damage);
        if (available >= remaining && !target.overhead()) {
            part.residual *= 1. - remaining / available;
            fracture(hit.id, hit.direction, hit.point, clip(hit.speed, .8, 19.));
            continue;
        }
        // A stronger structure arrests the impacting piece, not its
        // neighbours. The fragment burst uses this earlier contact time.
        if (target.stone() || target.tree() || target.kind == "lamp") {
            double age = impacts.at(world.upper[hit.house].front()).age;
            part.finish = age;
            part.stop = hit.point;
            part.obstructed = true;
            source = hit.point;
            stoneHit = max(stoneHit, clip(.12 + sqrt(available) * .0025));
            if (available > 1300.) {
                // Chips rebound toward the source even if this panel has
                // already started shedding pieces on the way down.
                V tangent = cross(up, hit.direction);
                for (int sign : {-1, 1}) {
                    V p = hit.point - hit.direction * .17 + tangent * (.09 * sign);
                    V v = tangent * (1.25 * sign) - hit.direction * min(3., .31 * hit.speed) + up * .61;
                    releaseBrick({p, V(.14, .078, .09), glm::angleAxis(.52 * sign, up), .91, -1}, v, sign * 5.,
                                 false);
                }
            }
        }
        if (target.overhead()) {
            // A blow against a neighbour's upper storey marks only its
            // exposed wall. The load-bearing bays still carry its weight.
            if (available <= max(225., state.strongest))
                continue;
            Basis frame = axes(target);
            V d = glm::abs((hit.point - target.centre) * frame) - target.half;
            V seam = d.x > d.z ? frame[2] : frame[0];
            double severity = min(.84, sqrt(available / 180000.));
            for (int range : world.upper[target.building]) {
                auto &finish = impacts[range];
                finish.damage = max(finish.damage, severity);
                finish.strongest = available;
                finish.axis = seam;
                finish.strike = hit.point;
                wake(range, finish);
            }
            continue;
        }
        if (state.delay > 0.)
            continue;
        if (target.cargo >= 0) {
            auto &load = cargo[target.cargo];
            load.damage += available / target.energy;
            if (load.damage >= 1.)
                splitLoad(load, hit.direction, hit.speed);
            continue;
        }
        state.damage += available / target.energy;
        if (available > state.strongest) {
            state.strongest = available;
            state.axis = axes(target)[0];
            state.strike = hit.point;
        }
        state.delay = .12;
        wake(hit.id, state);
    }
}
} // namespace coast
