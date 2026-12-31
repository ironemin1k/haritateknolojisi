#pragma once
#include <array>
namespace coast {
// Regular world-space lattice. Each node owns its water history, even if
// the player is kilometres away. Matches weatherAt() in generators/core/env.js.
struct WeatherField {
    static constexpr int columns = 12, rows = 9;
    static constexpr double x0 = -1750., z0 = -3100., spacing = 500.;
    using Cell = std::array<double, 2>; // precipitation, surface saturation
    std::array<Cell, columns * rows> cells{};
    bool active = false;
    Cell at(double x, double z) const;
    void advance(double dt, int sky, double hour, double x, double z, double& rain, double& water);
};
}
