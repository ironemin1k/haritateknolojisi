#pragma once
#include "wild.h"
#include <array>
// The animals of the country: flocks on the karst pastures, cows on the plains, donkeys on the islands, horses under Velebit, deer in the
// woods, hens round the farms, cats and dogs in the towns; gulls over the harbours, swallows, crows, and vultures along the cliffs.
// They graze, walk, look up, and run from a car long before it reaches them: nothing is ever hit.
namespace coast {
struct Road;
class Fauna {
  public:
    using V = glm::dvec3;
    enum Species { Sheep, Goat, Donkey, Cow, Horse, Deer, Dog, Cat, Hen, Gull, Swallow, Crow, Vulture, Count };
    static constexpr int birds = Gull;
    explicit Fauna(const Road& r) : road(r) {}
    struct Danger { V at, vel; double reach; };
    void step(double dt, double t, V eye, const vector<Danger>& cars, double dark, double rain);
    using Row = FaunaRow;
    void collect(V eye, vector<Row>& out) const;
    // For the shutter: where the near ones are and were.
    struct Moved { glm::dmat4 now, was; V low, high; };
    void moved(V eye, vector<Moved>& out) const;
    int near_(V eye, double r) const;
    void line(V at, V along); // one of each side by side, to look at them

  private:
    struct Beast {
        Species kind;
        V at, was, home, vel{0.};
        double yaw = 0., wasYaw = 0., size = 1., phase = 0., pace = 0., graze = 0., look = 0., bank = 0., clock = 0., fright = 0., seed = 0., wander = 0.;
        V goal{0.};
        glm::vec4 tint{1.f};
        bool sits = false;   // a bird on the ground
        int flock = 0;
    };
    void settle(int i, int j);
    void ground(Beast& b, double dt, const vector<Danger>& cars);
    void air(Beast& b, double dt, double t, const vector<Danger>& cars);
    bool pasture(double x, double z, double steep = .42) const;
    const Road& road;
    static constexpr double cell = 192.;
    unordered_map<int64_t, vector<Beast>> cells;
    double rnd() { seed = seed * 1664525u + 1013904223u; return double(seed >> 8) / 16777216.; }
    unsigned seed = 4021;
    double asleep_ = 0., wet_ = 0.;
};
} // namespace coast
