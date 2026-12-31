#pragma once
#include <glm/gtc/quaternion.hpp>
#include <algorithm>
#include <vector>
namespace coast {
struct Road;
struct Car;
struct Bodywork;
// The mountains move. Soaked or thawing walls let go of boulders, fresh snow slides off
// loaded slopes. Everything lives in fixed pools and sleeps once it lies still.
class Slope {
  public:
    using V = glm::dvec3;
    enum Kind { Rocks, Snow };
    // What the weather does to the slopes. Filled from the player's clock every step.
    struct Load {
        double rain = 0., soaked = 0., snowfall = 0., sunshine = 0., spring = 0., shore = 20., snowpack = 0., snowLine = 1e6;
        double degrees(double y) const { return shore - .0065 * std::max(0., y); }
        double cover(double y) const {
            const double t = std::min(std::max((y - snowLine + 110.) / 280., 0.), 1.);
            return std::max(snowpack, t * t * (3. - 2. * t));
        }
    };
    struct Boulder {
        V pos{}, velocity{}, spin{};
        glm::dquat turn{1., 0., 0., 0.};
        double radius = 0., rest = 0., age = 0.;
        int model = 0;
        bool snow = false, asleep = false, gone = false;
        // A stone of the country itself, lying where the map put it until somebody drives into it.
        int stone = -1, object = -1;
        V half{}, homeCentre{};
        glm::dquat homeTurn{1., 0., 0., 0.};
        const float* home = nullptr;
        double weight = 0.;
        glm::dmat4 matrix() const; // where it is drawn now
        double mass() const { return weight > 0. ? weight : (snow ? 260. : 1960.) * 4.18879 * radius * radius * radius; }
    };
    struct Billow {
        V pos{}, velocity{};
        double age = 0., life = 1., size = 1., density = 0., spin = 0.;
        bool snow = false;
    };
    struct Knock {
        V at{};
        double strength = 0.; // 0..1 for the mixer
        double radius = 0.;
    };
    static constexpr int mostWoken = 90, mostBoulders = 48, mostBillows = 150, lanes = 9;
    std::vector<Boulder> boulders;
    std::vector<Billow> billows;
    std::vector<Knock> knocks; // since the mixer last looked
    double roar = 0.;          // strength of a running avalanche at the car
    V roarFrom{};
    int falls = 0, slides = 0, hits = 0;
    int fresh = -1; // kind of the event that has just begun

    explicit Slope(const Road& r) : road(r) {}
    void clear();
    void update(double dt, const Load& load, Car& car, Bodywork* work, bool protectedCar);
    // Starts an event from the best slope above a point. Returns false where nothing can reach it.
    bool release(Kind kind, V target, const Load& load);
    bool moving() const;
    // Lets a stone of the map loose. It keeps its own shape and lies wherever it ends up; the oldest go home once nobody is near.
    void wake(int stone, int object, const float* home, V centre, V half, double yaw, double weight, V velocity);

  private:
    struct Lane {
        V pos{}, velocity{};
        double puff = 0., alive = 0.;
    };
    const Road& road;
    std::vector<Lane> front;
    double look = 1.5, quiet = 12., hazard = 0.;
    unsigned seed = 90210;
    double random();
    void giveBack(Boulder& b);
    void tread(const Car& car);
    double reach(const Boulder& b, V n) const;
    double height(double x, double z) const;
    V normal(double x, double z, double step = 1.) const;
    bool source(Kind kind, V target, const Load& load, V& from, V& aim);
    void fly(Boulder& b, double dt);
    void collide(Boulder& b, Car& car, Bodywork* work, bool protectedCar);
    void separate();
    void flow(double dt, Car& car);
    void puff(V at, V velocity, double size, double life, double density, bool snow);
};
}
