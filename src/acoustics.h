#pragma once
#include "game.h"

namespace coast {
// Geometry queries run on the simulation thread. The device only receives
// small parameter sets and interpolates them at 48 kHz.
struct AcousticPath {
    double pan = 0., direct = 1., pitch = 1., filter = 1., distance = 0.;
    static AcousticPath trace(const Road& road, const Farm& damage, V ear, V right,
                              V source, V relativeVelocity, bool tunnel);
};
struct Enclosure {
    double left = 0., right = 0., delayL = 640., delayR = 740., decay = 0.;
    static Enclosure probe(const Road& road, const Farm& damage, V ear, V right, double tunnel);
};
struct Reflections {
    static constexpr int frames = 8192;
    vector<float> early = vector<float>(frames);
    vector<array<float,4>> diffuse = vector<array<float,4>>(4096);
    array<double,4> low{};
    Enclosure current;
    int cursor = 0;
    void clear();
    void process(double& left, double& right, const Enclosure& room);
};
}
