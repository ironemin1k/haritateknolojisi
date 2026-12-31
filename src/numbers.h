#pragma once
// Lengths, angles and the few functions everything counts with.
#include "gpu.h"
#include "weather.h"
#include "wild.h"
#include "slope.h"
#include "livery.h"
#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/quaternion.hpp>
#include <cmath>
#include <deque>
#include <unordered_set>
namespace coast {
inline constexpr double stepTime = 1. / 120, turnInertia = 1.62;
using V = glm::dvec3;
using M = glm::dmat4;
constexpr double pi = 3.141592653589793;
inline double clip(double x, double a = 0, double b = 1) {
    return min(max(x, a), b);
}
inline double mix(double a, double b, double x) {
    return a + (b - a) * x;
}
inline double smooth(double a, double b, double x) {
    x = clip((x - a) / (b - a));
    return x * x * (3 - 2 * x);
}
inline double sign(double x) {
    return (x > 0) - (x < 0);
}
inline double angle(double x) {
    return atan2(sin(x), cos(x));
}
inline M trans(double x, double y, double z) {
    return glm::translate(M(1), V(x, y, z));
}
inline M rx(double a) {
    return glm::rotate(M(1), a, V(1, 0, 0));
}
inline M ry(double a) {
    return glm::rotate(M(1), a, V(0, 1, 0));
}
inline M rz(double a) {
    return glm::rotate(M(1), a, V(0, 0, 1));
}
inline V vec(const Json& a) {
    return V(a[0].get<double>(), a[1].get<double>(), a[2].get<double>());
}
inline M matrix(const Json& a) {
    M m;
    for (int i = 0; i < 16; i++)
        glm::value_ptr(m)[i] = a[i];
    return m;
}

struct Point {
    double x, y, z, hx, hz, hw, k, bank, grade;
};
struct Spot {
    double s, u, d;
};
struct Pose {
    V pos, look;
    double roll = 0, fov = 45;
};
} // namespace coast
