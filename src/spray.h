#pragma once
#include <glm/glm.hpp>
#include <vector>
// What wheels tear out of the ground: chips of stone, clods, mud, blades of grass, dead leaves, sand, snow, and the dust above it.
// Every piece leaves the tread where the tread lets go of it, flies, lands, bounces and lies there for a while. The colour is not
// decided here: shaders/spray.wgsl looks up the ground at the very place it was torn from.
namespace coast {
struct Road;
struct Car;
struct Traffic;
struct Frame;
class Spray {
  public:
    using V = glm::dvec3;
    enum Kind { Chip, Clod, Blade, Sand, Snow, Mud, Leaf, Drop, Dust, SnowDust };
    struct Bit { // as the graphics card reads it
        glm::vec4 at;     // place, size
        glm::vec4 from;   // where it was torn out, kind + seed
        glm::vec4 going;  // speed, how much of it there is (0 to 1)
        glm::vec4 turn;   // spin so far, how flat it lies, age, wet
    };
    static constexpr int most = 3500, mostClouds = 560;
    explicit Spray(const Road& r) : road(r) {}
    void clear() { bits.clear(), clouds.clear(); }
    // Once a frame, however many look at it.
    void step(double dt, V wind);
    // The four wheels of a car that is driven, and one of the many.
    void tear(const Car& c, double dt);
    void tear(const Traffic& traffic, V eye, double dt, double wet);
    // A body that hits the ground: earth and stones go up round it.
    void burst(V at, V velocity, double strength);
    // A snow-laden tree struck by a car shakes clumps and powder out of its crown.
    void snowBurst(V crown, V velocity, double radius, double height, double strength);
    void collect(V eye, std::vector<Bit>& solid, std::vector<Bit>& soft) const;

  private:
    struct Piece {
        V at, vel, from;
        float size, seed, age = 0.f, life, spin, rate, flat = 0.f, wet;
        Kind kind;
        bool down = false;
    };
    struct Ground { double stone = 0., earth = 0., grass = 0., sand = 0., snow = 0., mud = 0., leaves = 0., dust = 0.; double loose() const { return stone + earth + grass + sand + snow + mud + leaves; } };
    struct Wheel { V at, fwd, side; double along, across, surface, load; Ground on; double wet; bool front; };
    Ground ground(double x, double z, double s, double u) const;
    void wheel(const Wheel& w, double dt, double share);
    void put(Piece p);
    void cloud(V at, V vel, V from, double size, double life, double strength, bool snow = false);
    const Road& road;
    std::vector<Piece> bits, clouds;
    unsigned seed = 7331;
    double rnd() { seed = seed * 1664525u + 1013904223u; return double(seed >> 8) / 16777216.; }
    double bell() { return rnd() + rnd() + rnd() - 1.5; }
    size_t oldest = 0;
};
} // namespace coast
