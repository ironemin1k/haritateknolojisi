#pragma once
#include <glm/glm.hpp>
#include <cstdint>
#include <array>
#include <deque>
#include <vector>

namespace coast {
struct Frame;
struct Road;

// The wave solver and the free sheets consume the same fixed-time samples.
// A wheel cutting water and the two ends of a bumper have separate histories.
struct Wake {
    static constexpr int N = 256, rate = 120, limit = 24, sources = 6, life = 108;
    static constexpr float cell = .125f;
    struct Jet {
        glm::vec4 point{}; // xyz, submerged depth
        glm::vec4 flow{};  // horizontal travel direction, horizontal speed, upward launch speed
        glm::vec4 face{};  // outward normal xz, aeration, sediment
    };
    using Row = std::array<Jet, sources>;
    struct Slice {
        Jet a, b;
        glm::vec4 phase; // age of a, time of launch, source number, span across half the bumper
    };
    struct alignas(256) Step {
        glm::vec4 grid; // lower left corner, cell shift from the previous step
        glm::vec4 water; // reset, water level, source on muddy ground, step duration
        Row jets;
    };
    static_assert(sizeof(Step)==512 && sizeof(Slice)==112);
    std::vector<Step> steps;
    std::vector<Slice> sheets;
    glm::vec4 area{}; // grid origin, inverse size in metres, visible energy envelope
    double last = -1., until = -1.;
    int64_t tick = 0;
    glm::dvec3 centre{};
    uint64_t placement = 0;
    bool valid = false;
    float level = 0.f, pit = 0.f;
    Row previous{};
    struct Sample { Row jets; double time; float span; };
    std::deque<Sample> history;
    void advance(const Frame&, const Road&);
    static double spray(double depth, double speed, double tread, double drop);
    static Row contacts(const Frame&, const Road&);
};
} // namespace coast
