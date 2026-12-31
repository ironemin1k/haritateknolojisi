#pragma once
#include "tumble.h"
// What the driver asks for, bodies on the move and everything that can break.
#include "road.h"
#include "wreck.h"
namespace coast {
struct Input {
    double steer = 0, gas = 0, brake = 0;
    bool boost = false, hand = false;
    double lookX = 0, lookY = 0;
    bool rear = false;
    bool wheel = false;
    double clutch = 0.;
    bool digitalSteer = false;
    bool aimed = false; // a pilot asks for an angle of the front wheels, in radians to the right
    double aim = 0.;
};
struct Vehicle {
    int kind;
    double length, width, s, u = 1.75, speed, limit, dist = 0;
    struct Bend {
        double from = 0., to = 0., in = 0., out = 1., progress = 10.;
    } turn; // out of one road into the next
    M m{1};
    bool visible = true;
    // Racers steer themselves; the traffic rules leave them alone.
    bool racer = false, home = false; // home: over the line, and in nobody's way
    bool parked = false; // stands at a kerb, see kerb.cpp
    int kerb = -1;       // which one
    Livery livery, own; // own: of a parked car, while it stands in for one that is for sale
    M body{1};
    double steer = 0., dirt = 0.;
    array<double, 6> dents{};
    V velocity{0.};
    double spin = 0.; // yaw rate a blow has left it with
    double struck = 0.; // m/s of the last blow from a player
    shared_ptr<Wreck> wreck;
    shared_ptr<Tumble> loose; // nobody steers it any more: see tumble.h
    M shown{1};               // where the free body stood when it was last asked
    V drove{0.};              // and how fast it went
    double ease = 0.;         // still finding back into its lane
    double tall = 1.42;       // height of the body
    // Body bounds can be asymmetric about the axle datum used by the mesh.
    double overhang = 0.;
    shared_ptr<const BodyOutline> outline;
    double frontExtent() const { return length+overhang; }
    double rearExtent() const { return length-overhang; }
    int fitted = -1;          // the design these measures were taken from
    // Fixed wheel centres and radii stay solid beneath folded panels.
    // Each vector holds the axle, radius and half-track of one pair.
    array<V,2> wheels{V(0.),V(0.)};
    void fitBody(const Stance& s) {
        outline=s.outline;
        length=.5*(s.nose+s.tail),overhang=.5*(s.nose-s.tail);
        width=s.width,tall=s.height;
        for (int i=0;i<2;i++) wheels[i]=V(s.axle[i],s.radius[i],s.track[i]);
    }
    Wreck& metal() {
        if (!wreck) wreck=make_shared<Wreck>(), wreck->fit(frontExtent(),rearExtent(),width,tall);
        wreck->axles=wheels;
        wreck->looseWheels=racer || bool(loose);
        return *wreck;
    }
    double tons() const; // collision mass in kg, including the assigned festival model
    struct Manoeuvre {
        double phase = 0., warning = 0., brake = 0.;
        int signal = 0; // -1 left, +1 right, relative to travel
        bool passing = false;
        // A local obstruction can require borrowing the other lane. The
        // trajectory is fixed on entry, even if the obstruction moves away.
        struct Detour {
            int obstacle = -1;
            double centre = 0., entry = 0., clear = 0., offset = 0., start = 0., end = 0.;
            double span = 0.; // distance to the last wreck on this side
            int last = -1;
            int backing = 0; // forward direction while reversing for turning room
            double reverseTo = 0., retry = 0.;
        } detour;
    } lane;
};
struct Bodywork;
struct Lom;
struct Farm {
    const Road& road;
    using Q = glm::dquat;
    enum Kind { Rail, Crate, Tree, Pennant, Board, Orange, Stone, Brick, Leaf, Count };
    static constexpr array<const char*, Count> names{"rail",  "crate",  "tree",  "pennant",
                                                     "board", "orange", "stone", "brick", "leaf"};
    struct RollSurface {
        V sampled{1.e6}, normal{0.,1.,0.};
        double rain = -1., softness = 0., slick = 0.;
        double resistance(double hard) const { return hard * (1. - .15 * slick) + .26 * softness; }
        double slide(double hard) const { return hard * (1. - .31 * slick) + .18 * softness; }
        double bounce(double hard) const { return hard * (1. - .76 * softness); }
    };
    double rollWet = 0.;
    double lastRiverDrop = -1.;
    bool riverChanged = false;
    double nextShoreProbe = 0.;
    bool shoreProbe = false;
    void sampleRoll(RollSurface& bed, V at, double spread) const;
    struct Blow {
        double damage = 0, age = 0, spin = 0, tilt = 0, delay = 0;
        double restAngle = 1.55, lift = 0.;
        double pressure = 0., unsupported = 0.;
        V strike{};
        double strongest = 0.;
        V base{}, velocity{}, axis{1, 0, 0};
        bool moving = false;
        double contactDelay = 0.;
        bool detached = false;
        V wheelPos{}, wheelVel{};
        RollSurface bed;
        V heading{0.};
        double wheelTurn = 0., wheelRate = 0., lean = 0., idle = 0.;
        glm::dmat3 wheelFrame() const;
        double tyreRadius() const {
            // Support of the tread, shoulder and sidewall rings in the scooter mesh.
            double r = cos(lean), z = sin(lean);
            return max({.2151*r + .0142*z, .2121*r + .0356*z, .1951*r + .0476*z});
        }
        bool broken() const { return damage >= 1.; }
    };
    struct Fragment {
        V pos, velocity, axis, size;
        double angle, spin, age;
        bool stone;
        double rest = 0.;
        bool sleeping = false;
        Q rotation = glm::angleAxis(angle, axis);
        bool floating = false;
        bool scree = false;
        RollSurface bed;
        double clay = -1.;
        bool keep = false;
    };
    struct Pressed {
        float bend = 0, hold = 0;
        float dx = 0, dz = 0;
        // A bumper loads the near shoots first. A log resting on a
        // plant uses the separate sustained load (hold, above).
        float contactX = 0, contactZ = 0, pressure = 0, rate = 0, set = 0;
        bool flexible = false;
    };
    unordered_map<int, Pressed> pressed;
    double rustleDelay = 0.;
    uint64_t rustles = 0;
    uint64_t brushRevision = 0;
    double brushTime = 0.;
    unordered_map<int, vector<int>> resting;
    struct Piece;
    bool wakesInWater(const Piece& b) const;
    struct Shop;
    struct Loose {
        int id;
        Blow* prop;
        Fragment* fragment;
        V *pos, *velocity;
        glm::dmat3 axes;
        V half, extent;
        double kg;
        bool wheel, low, hard;
        Piece* piece = nullptr;
        Shop* assembly = nullptr;
        bool asleep() const;
        double radius(V n) const { return dot(glm::abs(n * axes), half); }
    };
    struct LooseHit {
        int id;
        V normal, point;
        double energy, speed;
    };
    vector<Loose> looseBodies;
    vector<LooseHit> looseHits;
    vector<int> looseNearby;
    void bendPlants(double dt, Car& car, Lom& lom);
    void scatterLoose(double dt, Car& car);
    double looseContact(const Loose& body, int id, V& normal, V& point) const;
    static double loosePair(const Loose& a, const Loose& b, V& normal, V& point);
    struct Hull {
        V offset{}, velocity{};
        double damage = 0, roll = 0, rate = 0, list = 0, stoppedAt = 0, flood = 0, draft = 0;
        bool breached() const { return damage >= 1.; }
    };
    vector<Hull> hulls;
    double seaTime = 0;
    double harbour(Car& car, double dt, Bodywork& body);
    void hitHull(size_t i, V point, V normal, double energy, double speed, bool deck, double direction);
    // A quay whose kerb stones break one by one. No harbour of the new country has one yet.
    static bool onQuay(V) { return false; }
    int copingAt(double x, double z, double radius, double& level) const;
    void copingContacts(Car& car);
    double hitCoping(int id, V point, V direction, double speed, double energy);
    int deckAt(double x, double z, double bottom, double& height) const;
    double debrisFloor(V pos) const;
    void planks(Car& car, Road::Footprint& tyres, double wet);
    unordered_map<int, Blow> impacts;
    vector<int> activeImpacts;
    struct Timber {
        V start, span;
        double rootRadius, tipRadius, invLength2;
    };
    unordered_map<int, vector<Timber>> fallen;
    struct Fall {
        vector<int> neighbours;
        double groundAngle = 0., inertia = 0.;
        int support = -1;
        bool bumper = false;
    };
    unordered_map<int, Fall> falling;
    unordered_map<int, vector<int>> supported;
    void shedBark(int id, const Blow& b, double speed, double amount);
    void startFall(int id, Blow& b);
    void releaseSupport(int id);
    void moveTrunk(int id, Blow& b, const Car& car, double dt, double wet);
    void nudgeTrunks(Car& car);
    void sweepTrunk(int id, Blow& b, double previous);
    void landTrunk(int id, const Blow& b, double wet);
    void layTree(int id, const Blow& b);
    double trunkLift(double x, double z, double ground) const;
    uint64_t damageRevision = 0;
    void wake(int id, Blow& b);
    deque<Fragment> fragments;
    struct Brickwork {
        V pos, size;
        Q rotation;
        double clay;
        int support;
    };
    unordered_map<int, vector<Brickwork>> returns, rubble;
    void breakBay(int id, V dir, V point, double speed, bool propagate);
    void releaseBrick(const Brickwork& block, V velocity, double spin, bool keep);
    void looseRubble(V centre, double radius);
    struct Section {
        V pivot, axis, drift;
        double start, impact, finish, turn, ground;
        int side;
        double half, roll;
        V extent{}, stop{};
        double residual = 1.;
        bool obstructed = false;
        vector<int> neighbours;
        M pose(double age) const;
    };
    struct SectionHit {
        int house, part, id;
        V point, direction;
        double speed, work;
        bool canopy;
    };
    vector<SectionHit> sectionHits;
    void indexFall(const Road::Landscape::Object& top, double height, Section& part);
    void sectionContacts(double dt);
    unordered_map<int, vector<Section>> collapsing;
    void loseFooting(const Road::Landscape::Object& top, double floor, V tipping);
    void roofFall(int id, const Blow& b, double previous);
    struct Splash {
        V point;
        double age, strength;
        V outward{}, carry{};
    };
    deque<Splash> splashes;
    void splash(V point, double energy, V outward = V(0.), V carry = V(0.), double level = .055);
    double splashSound = 0.;
    V splashPoint{};
    int smashed = 0; // things broken so far
    void fracture(int id, V direction, V point, double speed, bool propagate = true);
    bool collapsed(int house) const;
    void settle(double dt, const Car& car, double wet);
    using Counts = array<uint32_t, Count>;
    struct Material {
        double span, width, fractureEnergy, yieldRate, drag;
    };
    static constexpr array<Material, 3> materials{
        {{1.59, .126, 30900., 1.7, .026}, {.5, .37, 10300., 4.2, .012}, {.112, .112, 62700., .58, .052}}};
    struct Object {
        V home, axis;
        Q orientation;
        Kind kind;
        double s, damage = 0, bend = 0, rate = 0, tilt = 0, age = 0, strain = 0;
        bool touching = false;
        V hinge{1, 0, 0};
        double scale = 1;
        V base{}, drift{};
        Q rotation() const;
        bool broken() const { return damage >= 1.; }
    };
    struct Piece {
        V pos, velocity, spin, size;
        Q rotation;
        int owner;
        bool fruit, asleep = false;
        double station, rest = 0;
        bool crushed = false, afloat = false;
        double wet = 0., tyreDelay = 0.;
        V travel{0.};
        double lift = 0.;
    };
    vector<Object> items;
    vector<Piece> pieces;
    struct Load {
        Piece body;
        Q initial;
        double mass, damage = 0.;
        bool moved = false;
        int support = -1, revision = 0;
        RollSurface bed;
    };
    vector<Load> cargo;
    V cargoMin{1.e6}, cargoMax{-1.e6};
    bool cargoMoving = false;
    void loadCargo();
    void cargoStep(Car& car, double dt);
    void floatCargo(Piece& b, double dt, double floor, double height, double density, bool plank);
    void splitLoad(Load& load, V direction, double speed);
    static double pieceContact(const Piece& a, const Piece& b, V& normal);
    struct Shop {
        struct Seam {
            int a, b;
            double rest;
        };
        struct Node {
            V p, prev;
            double floor;
        };
        struct Shard {
            int owner, sector;
            V pos, velocity;
            double turn, rate;
        };
        vector<Piece> parts;
        vector<Node> canopy;
        vector<Seam> seams;
        vector<Shard> shards;
        struct SectionPoint {
            V centre;
            double radius;
        };
        vector<array<SectionPoint, 9>> bentBars;
        unordered_map<uint64_t, double> heights;
        double age = 0, quiet = 0;
        int revision = 0, crushed = 0;
        V lo{}, hi{};
    };
    unordered_map<int, Shop> shops;
    void cacheBar(int id, int part, Shop& shop) const;
    double fittingContact(int id, const Car& car, V centre, V forward, V side, V& normal, V& contact) const;
    void fittingMesh(int id, vector<glm::vec3>& vertices, vector<array<int8_t, 4>>& normals) const;
    struct Spill {
        int pool;
        V start, dir, slope;
        double age = 0., head = 0., life = 0.;
        double radius() const { return .25 + 1.32 * smooth(0., 1.6, age); }
        V centre() const { return start + dir * (radius() * .78); }
    };
    vector<Spill> spills;
    void breach(int id);
    void drain(double dt);
    void wetPaving(const Car& car, Road::Footprint& tyres) const;
    void scatterWares(int id, V dir, V point, double speed);
    void marketStep(const Car& car, double dt);
    void marketVertices(int id, vector<glm::vec3>& vertices) const;
    struct Bounds {
        size_t id;
        V lo, hi;
    };
    vector<Bounds> sweep;
    V source{};
    double snap = 0, knock = 0, stoneHit = 0, soundDelay = 0;
    double share = 1.; // of the time that passes: half for each of two drivers
    unsigned sequence = 1;
    explicit Farm(const Road& r);
    void step(Car& c, double dt, const vector<Vehicle>& traffic, Bodywork* work = nullptr);
    void shatter(int index, V drive, double speed, double strike);
    void scatter(Car& c, double dt);
    void topple(Object& tree, const Car& c, double dt);
    void separate(vector<Piece>& group);
    void separate() { separate(pieces); }
    bool occupied(double x, double z, double radius) const;
    Counts draw(unordered_map<string, vector<glm::vec4>>& streams, bool live, V eye, V focus) const;
};
} // namespace coast
