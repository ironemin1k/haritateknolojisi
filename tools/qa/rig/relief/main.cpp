// Reads x, height, z of the plain survey from standard input and writes where src/relief.cpp moves each point.
#include "relief.h"
#include "wild_parts.h"
#include <cstdio>
int main() {
    using namespace coast;
    const Part land = openPart("land");
    WildSurvey s;
    const auto& l = land.db.at("land");
    s.ground.w = l.at("w"), s.ground.h = l.at("h"), s.ground.x0 = l.at("x0"), s.ground.z0 = l.at("z0"), s.ground.step = l.at("step");
    s.ground.heights = land.at<uint16_t>(l.at("heights")), s.ground.ranges = land.at<float>(l.at("ranges"));
    const Relief relief(s);
    for (double x, y, z; scanf("%lf %lf %lf", &x, &y, &z) == 3;) {
        const auto o = relief.raised({x, y, z});
        printf("%.5f %.5f %.5f %.5f\n", s.ground.height(x, z), o.x, o.y, o.z);
    }
}
