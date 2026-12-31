#include "game.h"

namespace coast {
namespace {
using Solid = Road::Landscape::Object;
using Part = Road::Landscape::Part;
using Basis = glm::dmat3;
const V up(0., 1., 0.);

// The bend belongs to the bar, in its original local frame. Both end
// sockets stay on the uprights, even if the bumper hits off centre.
struct Shape {
    V along, across, foot, dent{};
    double span, peak = 0.;
    glm::dquat lean{1., 0., 0., 0.};
    Shape(const Solid& o, const Farm::Blow* b)
        : along(o.cosine, 0., -o.sine), across(o.sine, 0., o.cosine),
          foot(o.centre - up * o.half.y), span(o.half.x) {
        if (!b || b->damage == 0.)
            return;
        if (o.kind == "sign") {
            if (!b->broken())
                lean = glm::angleAxis(.34 * b->damage, b->axis);
            return;
        }
        peak = clip(dot(b->strike - foot, along), -.76 * span, .76 * span);
        double pressure = dot(cross(b->axis, up), across);
        double stress = b->broken() ? b->tilt : b->damage;
        dent = (across * (.23 * pressure) - up * .043) * (min(1., span) * stress);
    }
    double weight(double x) const {
        double t = x < peak ? (x + span) / (span + peak) : (span - x) / (span - peak);
        return smooth(0., 1., t);
    }
    V bar(V p) const { return p + dent * weight(dot(p - foot, along)); }
    V barNormal(V p, V n) const {
        double x = dot(p - foot, along);
        double slope = (weight(x + .01) - weight(x - .01)) * 50.;
        V corrected = n - along * (slope * dot(n, dent));
        return dot(corrected, corrected) > .1 ? normalize(corrected) * length(n) : n;
    }
};

struct Box {
    V centre, half;
    Basis axes;
    double projection(V n) const { return dot(half, glm::abs(n * axes)); }
    V closest(V p) const { return centre + axes * glm::clamp((p - centre) * axes, -half, half); }
};

// Test the vertical separating axes too. A bonnet can pass below a sign
// and through the space between two bars. The car resolves horizontal
// travel, while free pieces can also land on or pass under other objects.
double intersect(const Box& car, const Box& piece, V& normal, bool spatial = false, const V* travel = nullptr) {
    V delta = car.centre - piece.centre;
    double depth = 1.e6, enter = 0., leave = 1.;
    V entryAxis(0.);
    bool inside = true;
    auto separates = [&](V n) {
        double s = dot(n, delta);
        double span = car.projection(n) + piece.projection(n);
        double overlap = span - abs(s);
        // Intersect the time intervals occupied along all 15 axes. Even
        // a full crossing between ticks must stop at the entry face.
        double step = travel ? dot(n, *travel) : 0.;
        if (abs(step) > 1.e-10) {
            double start = 1. - s / step, radius = span / abs(step);
            if (start - radius > enter) {
                enter = start - radius;
                entryAxis = step > 0. ? -n : n;
            }
            leave = min(leave, start + radius);
            if (leave < enter)
                return true;
        } else if (overlap < 0.)
            return true;
        if (overlap < 0.)
            inside = false;
        V axis = spatial ? n : V(n.x, 0., n.z);
        double k = dot(axis, axis);
        if (k > 1.e-10 && overlap * overlap < depth * depth * k) {
            depth = overlap / sqrt(k);
            normal = axis * copysign(1. / sqrt(k), s);
        }
        return false;
    };
    for (int i = 0; i < 3; ++i)
        if (separates(car.axes[i]) || separates(piece.axes[i]))
            return 0.;
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j)
            if (separates(cross(car.axes[i], piece.axes[j])))
                return 0.;
    if (enter > 0.) {
        normal = normalize(entryAxis);
        return (enter - 1.) * dot(*travel, normal);
    }
    return inside ? depth : 0.;
}
template<class F>
void fittings(const Solid& o, const vector<Part>& parts, const Shape& shape, F check) {
    Basis base(shape.along, up, shape.across);
    for (const auto& part : parts) {
        if (part.kind != Part::Bar) {
            check({shape.foot + shape.lean * (part.centre - shape.foot),
                   part.size * .5, glm::mat3_cast(shape.lean) * base});
            continue;
        }
        // Each square tube section has four quads, with the two end
        // collars stored after the sections. Use the actual grade.
        auto vertex = [&](int j) { return V(glm::make_vec3(o.source + 3 * (part.first + j))); };
        int stride = dot(shape.dent, shape.dent) > 0. ? 1 : 8;
        for (int i = 0; i < 8; i += stride) {
            int first = i * 16, last = (i + stride - 1) * 16;
            V a = shape.bar((vertex(first) + vertex(first + 5)) * .5);
            V c = shape.bar((vertex(last + 3) + vertex(last + 6)) * .5);
            V x = normalize(c - a), z = normalize(cross(x, up));
            check({(a + c) * .5, V(.5 * length(c - a), .0205, .0205), Basis(x, cross(z, x), z)});
        }
    }
}
} // namespace

glm::dquat Road::Landscape::Object::partBasis() const {
    auto yaw = glm::angleAxis(atan2(sine, cosine), up);
    return kind == "fence" || kind == "driftwood" ? yaw * glm::angleAxis(double(lean), V(0, 0, 1)) : yaw;
}

double Farm::fittingContact(int id, const Car& car, V centre, V forward, V side, V& normal, V& contact) const {
    const auto& o = road.world.objects[id];
    auto it = impacts.find(id);
    const auto* b = it == impacts.end() ? nullptr : &it->second;
    if (b && b->broken())
        return 0.;
    Shape shape(o, b);
    V f = normalize(forward + up * car.ride.pitch);
    V vertical = normalize(cross(side + up * car.ride.bank, f));
    Basis axes(f, vertical, cross(f, vertical));
    const Box body{centre + axes * V(car.centre(), .4125, 0.),
                   V(.5 * (car.nose() + car.tail()), .3375, car.width()), axes};
    const Box roof{centre + axes * V(-.1, 1.025, 0.), V(1.17, .275, car.width() * .88), axes};
    double depth = 0.;
    auto check = [&](const Box& piece) {
        for (const Box* part : {&body, &roof}) {
            V axis(0.);
            double overlap = intersect(*part, piece, axis);
            if (overlap > depth) {
                depth = overlap;
                normal = axis;
                contact = piece.closest(part->closest(piece.centre));
            }
        }
    };
    fittings(o, road.world.wares.at(id), shape, check);
    return depth;
}

double Farm::loosePair(const Loose& a, const Loose& b, V& normal, V& point) {
    Box first{*a.pos, a.half, a.axes}, second{*b.pos, b.half, b.axes};
    double depth = intersect(second, first, normal, true);
    if (depth > 0.)
        point = .5 * (first.closest(second.closest(first.centre)) + second.closest(first.closest(second.centre)));
    return depth;
}

double Farm::looseContact(const Loose& body, int id, V& normal, V& point) const {
    const auto& o = road.world.objects[id];
    const Box free{*body.pos, body.half, body.axes};
    const V* travel = body.piece && dot(body.piece->travel, body.piece->travel) > .0004
                          ? &body.piece->travel : nullptr;
    double depth = 0.;
    auto check = [&](const Box& part) {
        V axis(0.);
        double overlap = intersect(free, part, axis, true, travel);
        if (overlap > depth) {
            depth = overlap;
            normal = axis;
            Box surface = free;
            surface.centre += axis * depth;
            point = part.closest(surface.closest(part.centre));
        }
    };
    if (o.fitting()) {
        auto hit = impacts.find(id);
        fittings(o, road.world.wares.at(id), Shape(o, hit == impacts.end() ? nullptr : &hit->second), check);
    } else if (o.segmented()) {
        auto axes = glm::mat3_cast(o.partBasis());
        for (const auto& part : road.world.wares.at(id))
            check({part.centre, part.size * .5, axes});
    } else {
        check({o.centre, o.half, Basis(V(o.cosine,0.,-o.sine), up, V(o.sine,0.,o.cosine))});
    }
    return depth;
}

void Farm::cacheBar(int id, int part, Shop& shop) const {
    const auto& o = road.world.objects[id];
    const auto& bar = road.world.wares.at(id).at(part);
    const Shape shape(o, &impacts.at(id));
    auto vertex = [&](int i) { return V(glm::make_vec3(o.source + 3 * (bar.first + i))); };
    shop.bentBars.resize(part + 1);
    auto local = glm::angleAxis(-atan2(o.sine, o.cosine), up);
    for (int k = 0; k <= 8; ++k) {
        int i = min(k, 7) * 16;
        V c = k == 8 ? (vertex(i + 3) + vertex(i + 6)) * .5 : (vertex(i) + vertex(i + 5)) * .5;
        shop.bentBars[part][k] = {local * (shape.bar(c) - bar.centre), k == 0 || k == 8 ? .032 : .0205};
    }
}

void Farm::fittingMesh(int id, vector<glm::vec3>& vertices, vector<array<int8_t, 4>>& normals) const {
    const auto& o = road.world.objects[id];
    const auto& b = impacts.at(id);
    const auto& parts = road.world.wares.at(id);
    Shape shape(o, &b);
    auto local = glm::conjugate(o.partBasis());
    const auto& surface = road.world.surfaces.at(o.buffer);
    vertices.resize(o.count);
    normals.resize(o.count);
    memcpy(normals.data(), surface.normals + size_t(o.first) * 4, size_t(o.count) * 4);
    for (int k = 0; k < int(parts.size()); ++k) {
        const auto& part = parts[k];
        const auto* loose = b.broken() ? &shops.at(id).parts.at(k) : nullptr;
        auto rotation = loose ? loose->rotation * local : shape.lean;
        V pivot = loose ? part.centre : shape.foot;
        V origin = loose ? loose->pos : shape.foot;
        for (int i = part.first; i < part.first + part.count; ++i) {
            V p(glm::make_vec3(o.source + 3 * i));
            auto& packed = normals[i];
            V n(packed[0], packed[1], packed[2]);
            if (part.kind == Part::Bar) {
                n = shape.barNormal(p, n);
                p = shape.bar(p);
            }
            vertices[i] = glm::vec3(origin + rotation * (p - pivot));
            n = rotation * n;
            for (int j = 0; j < 3; ++j)
                packed[j] = int8_t(lround(clip(n[j], -127., 127.)));
        }
    }
}
} // namespace coast
