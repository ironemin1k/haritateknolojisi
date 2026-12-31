#pragma once
#include "road.h"
#include "wreck.h"

namespace coast {
struct Casting;
// Everything along the road that gives way. A thing is a plan of parts held together by bonds: boards by nails,
// stones by their weight, a post by the earth it stands in. A blow breaks the bonds round the place it lands; what is
// no longer joined to the ground flies off in one piece and breaks again on the next blow. Boards split where they are
// hit, pots and glass go to shards. What the map has baked into its mesh (dry walls, posts, signs) gets a hole there
// and the same parts take its place.
struct Car;
struct Lom {
    using Q = glm::dquat;
    enum Layer { Wall, Dry, Plank, Shingle, Block, Iron, Log, Glass, Paint, Straw = 16, Rubber, Cloth, Leaf, Fruit, Clay, Crown }; // as in tools/karta/kit.py, then our own
    enum Shape { Box, Drum, Stone, Ball, Shapes = 6 };  // three kinds of stone: Stone, and 4, 5
    struct Part {
        V at{};
        Q turn{1, 0, 0, 0};
        V half{.1};
        uint8_t layer = Plank, shape = Box;
        glm::vec3 tint{1.f};
        float dense = 500.f, brittle = 0.f;    // kg/m3; speed in m/s at which it goes to pieces, 0 never
        double mass() const { return max(.02, 8. * half.x * half.y * half.z * dense * (shape == Box ? 1. : .72)); }
    };
    struct Bond {
        int a, b;                              // b = -1: the ground
        float hold;                            // newton seconds
    };
    struct Plan {
        string name;
        vector<Part> parts;
        vector<Bond> bonds;
        V low{}, high{};
        double mass = 0.;
        void close();
        int add(V at, V half, int layer, glm::vec3 tint = glm::vec3(1.f), double dense = 500., int shape = Box, Q turn = Q(1, 0, 0, 0), double brittle = 0.);
        void tie(int a, int b, double hold) { bonds.push_back({a, b, float(hold)}); }
    };
    // A thing in its place.
    struct Prop {
        const Plan* plan = nullptr;
        V at{};
        double yaw = 0.;
        float tone = 1.f;
        bool broken = false;
        int box = -1;                          // of the map, whose mesh it stands for
        int hedge = -1;
        float bend = 0.f, direction = 1.f;
        double touched = -1e6;
        bool opened = false;
    };
    // Something that moves, or has come to rest.
    struct Body {
        V pos{}, vel{}, spin{};
        Q rot{1, 0, 0, 0};
        vector<Part> parts;
        vector<Bond> bonds;
        V half{}, last{};
        Q lastRot{1, 0, 0, 0};
        double mass = 1., still = 0., age = 0., life = 1e9;
        bool asleep = false, fixed = false, chip = false;
        // A panel of a car goes on in the car's own colours.
        shared_ptr<const Wreck> wreck;
        int panel = -1;
        unsigned piece = 0;
        Livery livery;
        V hub{};                               // where the car's origin is from here
    };
    struct Hole {
        V at{}, half{};
        double yaw = 0.;
    };
    struct Noise {
        V at{};
        int layer = 0;
        double energy = 0.;                    // joules
        bool broke = false;
    };
    const Road& road;
    vector<Body> bodies;
    vector<Hole> holes;
    unsigned holeVersion = 1, revision = 1;
    unsigned lastPiece = 0;
    vector<Noise> noises;                      // since the mixer last looked
    struct Puff { V at{}, vel{}; double size = .5, life = 1., strength = .5; bool earth = false, snow = false; }; // earth: ground flies up; snow: crown sheds snow
    vector<Puff> puffs;                        // dust, for the particles
    int smashed = 0;
    V swarm{};
    double swarmAt = -1., clock = 0.;           // bees whose home has gone
    double points = 0.;                        // for the skills of the festival

    explicit Lom(const Road& r) : road(r) {}
    ~Lom();
    // Against a car: returns the change of its velocity, and its yaw rate.
    struct Shove { V dv{}; double dr = 0., worst = 0.; V arm{}, normal{}; double reach = .2; bool wall = false; double depth = 0.; };
    Shove meet(const Car& c, double dt);
    // A wall of the map that is struck too hard: a parapet goes down, the front of a house gets a hole.
    void breach(V point, V out, double yaw, double speed, int layer, double thick, double high);
    unordered_map<int, int> breached; // how often each box has been
    double lift(double x, double z, double ground) const; // small rubble under a wheel
    void step(double dt, V eye);
    void wind(V at, double speed, double dt);
    // Panels of a car on their way.
    void shed(const M& body, V velocity, const Wreck& w, const Livery& l, const Wreck::Shed& s, const Stance& shape);
    // Where the parts and the windows of a car really are; set by whoever has the castings.
    function<const Casting*(const Livery&)> shapeOf;
    void window(const M& body, V vel, const Livery& look, int side, V blow, double speed);
    void shards(V at, V vel, int count, double strength, int layer, glm::vec3 tint = glm::vec3(1.f));
    const vector<Prop>* around(int i, int j);
    static constexpr double cell = 32.;
    void forget();
    // For the picture: every part within `range`.
    struct Chip { glm::vec4 a, b, c, size, tint; };
    void draw(V eye, double range, vector<Chip>& out, const function<bool(V, double)>& seen);
    // Things of a festival that come and go with an event.
    vector<Prop> set;
    void place(const char* plan, V at, double yaw, float tone = 1.f);
    void clearSet();
    static const Plan& plan(const string& name);
    vector<pair<V, double>> find(const string& name); // for the tests: every one of its kind, and which way it faces

  private:
    struct Scene_ { double s, side; int kind; };
    unordered_map<int64_t, vector<Prop>> cells;
    unordered_map<int, vector<int>> grid;
    vector<int> free_;
    void grow(int i, int j, vector<Prop>& out);
    void along();                              // scenes beside the roads, once
    unordered_map<int64_t, vector<Prop>> beside;
    struct Front { V at; double radius; };
    unordered_map<int64_t, vector<Front>> fronts;
    bool obstructs(const Plan& p, V at, double yaw) const;
    bool laid = false;
    void smash(Prop& p, int part, V point, V dir, double speed, double heavy);
    void crack(Body& b, int part, V point, V dir, double speed, double heavy);
    void release(const vector<Part>& parts, const vector<Bond>& bonds, V at, Q rot, int part, V point, V dir, double speed, double heavy, bool grounded, const Body* from);
    void wallHole(const Prop& p, V point, V dir, double speed);
    Body& spawn(Body b);
    double ground(double x, double z, double y, V* normal = nullptr) const;
    bool contact(Body& a, Body& b);
    static int64_t keyOf(int i, int j) { return (int64_t(i) + (1 << 20)) << 24 | (int64_t(j) + (1 << 20)); }
    unsigned dice = 991;
    double rnd() { dice = dice * 1664525u + 1013904223u; return double(dice >> 8) / 16777216.; }
};
} // namespace coast
