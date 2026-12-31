#pragma once
// Use the same turn for the route ribbon, an ordinary car and a companion.
// The station jumps at the node, but the tangent of the driven path must not.
namespace coast {
struct StreetArc {
    V a, b, c, d;
    static double lead(const Road& road, double from, double to) {
        return max(8.5, max(road.at(from).hw, road.at(to).hw) + 4.);
    }
    static V point(const Road& road, double s, double dir) {
        const auto p = road.at(s);
        const double u = dir * road.travelLane(s);
        return V(p.x - p.hz * u, p.y - p.bank * u, p.z + p.hx * u);
    }
    StreetArc(const Road& road, double from, double to, double in, double out, double reach) {
        const double begin = from - in * reach, end = to + out * reach;
        const auto p = road.at(begin), q = road.at(end);
        a = point(road, begin, in);
        d = point(road, end, out);
        const V f(in * p.hx, 0., in * p.hz), g(out * q.hx, 0., out * q.hz);
        // A tight turn on the inside has much less space than one across a dual carriageway.
        const double h = min(.86 * reach, glm::length(d - a) * mix(.48, 1. / 3., max(0., glm::dot(f, g))));
        b = a + f * h;
        c = d - g * h;
        b.y = mix(a.y, d.y, 1. / 3.);
        c.y = mix(a.y, d.y, 2. / 3.);
    }
    V sample(double t, double* yaw = nullptr) const {
        const V centre = glm::mix(b, c, t);
        const V u = glm::mix(glm::mix(a, b, t), centre, t), v = glm::mix(centre, glm::mix(c, d, t), t);
        if (yaw) *yaw = atan2(v.z - u.z, v.x - u.x);
        return glm::mix(u, v, t);
    }
};
} // namespace coast
