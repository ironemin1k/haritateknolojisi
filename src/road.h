#pragma once
// The road network, the land beside it and what stands there.
#include "car.h"
namespace coast {
struct Farm;
struct Road {
    static constexpr int mapVersion = 1;
    // Every road has a range of stations of its own, so one number says which road and how far along.
    static constexpr double span = 65536.;
    enum Kind { Motorway, Expressway, Coastal, Country, Mountain, Gravel };
    struct Stretch {
        bool tunnel = false;
        double from = 0., to = 0.; // stations
    };
    struct Way {
        string name;
        wstring label;
        Kind kind = Country;
        bool old = false; // one of the race roads
        double base = 0., length = 0.;
        int first = 0, count = 0;
        vector<Stretch> spans;
        struct Access { double from, to; int side; };
        vector<Access> accesses; // openings in the kerb to leave free of parked cars
        double end() const { return base + length; }
    };
    vector<Way> ways;
    int indexOf(double s) const { return clamp(int(floor(s / span)), 0, int(ways.size()) - 1); }
    const Way& way(double s) const { return ways[indexOf(s)]; }
    const Way* find(const string& name) const {
        for (const auto& w : ways)
            if (w.name == name) return &w;
        return nullptr;
    }
    // Station on a road by its name; metres below zero count from its end.
    double on(const string& name, double metres) const {
        const auto* w = find(name);
        if (!w) throw runtime_error("No road " + name);
        return w->base + clip(metres < 0. ? w->length + metres : metres, 0., w->length);
    }
    // Two roads that meet: the same place by two stations.
    struct Meeting {
        double a, b;
    };
    vector<Meeting> meetings;
    vector<vector<int>> meetingsOf;

    bool highway(double s) const { return way(s).kind <= Expressway; } // two lanes each way
    bool mountain(double s) const { return way(s).kind == Country || way(s).kind == Mountain; }
    bool coastRoad(double s) const { return way(s).kind == Coastal; }
    bool gravel(double s) const { return way(s).kind == Gravel; }
    const Stretch* stretch(double s) const {
        for (const auto& k : way(s).spans)
            if (s >= k.from && s <= k.to) return &k;
        return nullptr;
    }
    bool bridge(double s) const {
        const auto* k = stretch(s);
        return k && !k->tunnel;
    }
    bool bored(double s) const {
        const auto* k = stretch(s);
        return k && k->tunnel;
    }
    // Under a bridge, or on the hill over a tunnel.
    bool below(const Car& c) const {
        if (!c.ride.active) return false;
        const auto* k = stretch(c.s);
        if (!k) return false;
        const double y = at(c.s).y;
        return k->tunnel ? c.ride.y > y + 6.4 : c.ride.y < y - 1.2;
    }
    double tunnel(double s, double soft) const {
        double in = 0.;
        for (const auto& k : way(s).spans)
            if (k.tunnel) in = max(in, smooth(k.from - soft, k.from + soft, s) * (1. - smooth(k.to - soft, k.to + soft, s)));
        return in;
    }
    // The tunnel closest along this road, or an empty stretch far away.
    Stretch nearestTunnel(double s) const;
    inline static int proving = 0; // --lab: 1 level asphalt everywhere, 2 level dirt
    inline static double plain = 0., proven = 0.;
    double contactHeight(double x, double z, const Car& c) const;
    bool boreSupport(double x, double z, double height, double station, double across, double& y) const;
    double skin(double x, double z) const;                                  // the land as it is drawn, with its rocks
    double skin(double x, double z, double round) const;                    // the highest of it within so many metres
    // Where a wheel comes to rest: the highest thing under its round, not only what lies below its hub. hx, hz: the way it rolls.
    double wheelHeight(double x, double z, double hx, double hz, double radius, const Car& c) const;
    std::shared_ptr<const class Relief> relief; // the ground as it is drawn, not only as it was surveyed
    double travelLane(double s, bool passing = false) const {
        const auto& w = way(s);
        if (w.kind > Expressway) return clip(at(s).hw - 1.55, .95, 1.85);
        return mix(1.55, passing ? 2.825 : 6.535, broad(s));
    }
    // One where the wide road has both its lanes on either side, nothing where it has narrowed to an ordinary one.
    double broad(double s) const { return highway(s) ? smooth(4.6, 9.2, at(s).hw) : 0.; }
    // From the middle of the road to the middle of the half one drives on.
    double carriage(double s) const { return 4.68 * broad(s); }
    double edge(double s, double = 0.) const { return at(s).hw + 1.05; }
    double bounded(double s, double margin = 0) const {
        const auto& w = way(s);
        return clip(s, w.base + min(margin, w.length * .5), w.end() - min(margin, w.length * .5));
    }
    struct Route {
        struct Leg {
            double from, to;
        };
        vector<Leg> legs;
        int count = 0;
        double distance = 0;
        void add(double a, double b) {
            legs.push_back({a, b});
            ++count;
            distance += abs(a - b);
        }
    };
    Route route(double from, double to) const;
    Spot navigation(const Car& car) const { return {car.s, car.u, abs(car.u)}; }
    struct Trunk {
        double x, z, radius;
    };
    vector<Trunk> cypresses;
    double ground(double x, double z) const;
    // The surface under something at height y: beneath a bridge the road below it, on the bridge the bridge.
    double level(double x, double z, double y) const;
    double ground(double x, double z, Spot projection) const;
    // Height of a roadway that stands clear of the land here and could carry something at height y.
    bool deck(double x, double z, double y, double& height, Spot* spot = nullptr) const;
    struct Stream {
        double level = .055, depth = 0., gravel = 0.;
        V flow{0.};
    };
    // Sea, lakes and brooks.
    Stream water(double x, double z) const;
    struct House {
        V centre, half;
        double cosine, sine;
    };
    vector<House> houses;
    // Survey boxes cover many cells. Index their footprint, not just their centre.
    struct SightCell { int id, left, top; };
    unordered_map<int, vector<SightCell>> sightCells;
    vector<House> sightWalls;
    void indexSight();
    struct Landscape {
        struct Object : House {
            string kind;
            int buffer, first, count, building;
            double energy;
            const float* source;
            float tipRadius = 0, lean = 0, leanZ = 0;
            int wheelBuffer = -1;
            const float* wheels = nullptr;
            int cargo = -1;
            bool instanced() const { return kind == "tree" || wheelBuffer >= 0; }
            bool tree() const { return kind == "tree" || kind == "garden"; }
            bool topples() const { return tree() || kind == "lamp"; }
            V trunkOffset() const {
                return kind == "tree" ? V(source[0], 0, source[2]) * double(lean) : V(lean, 0, leanZ);
            }
            bool jetty() const { return kind == "deck" || kind == "pile"; }
            bool boards() const { return kind == "fence" || kind == "stake" || kind == "stall" || kind == "driftwood"; }
            bool fitting() const { return kind == "sign" || kind == "rail"; }
            bool segmented() const { return fitting() || kind == "fence" || kind == "stake" || kind == "driftwood"; }
            glm::dquat partBasis() const;
            bool movable() const {
                return !tree() && !stone() && !jetty() && !boards() && !fitting() && cargo < 0 &&
                       kind != "lamp" && kind != "pool";
            }
            bool overhead() const { return kind == "upper" || kind == "finish"; }
            bool stone() const {
                return overhead() || kind == "slab" || kind == "rim" || kind == "lining" || kind == "masonry" ||
                       kind == "wall" || kind == "stone" || kind == "tower" || kind == "rock" || kind == "pot" ||
                       kind == "coping";
            }
        };
        struct Plant {
            int buffer, instance;
            const float* matrix;
            float radius, height;
            bool tuft;
        };
        vector<Plant> plants;
        // A stone the bodywork passes over: only the wheels meet it. Cells of twelve metres, as `cells`.
        struct Pebble {
            int instance;
            V centre, half;
            double yaw;
            const float* matrix;
            bool away = false; // knocked out of its place
        };
        unordered_map<int, vector<Pebble>> pebbles;
        double pebble(double x, double z, double y) const; // the height a wheel finds on one of them, or y
        vector<int> cargoIds;
        vector<int> driftwood;
        vector<int> copingIds;
        struct Flowers {
            int buffer, first, count;
            const float* source;
            V root;
        };
        unordered_map<int, Flowers> flowers;
        unordered_map<int, vector<int>> fenceLinks;
        struct Surface {
            int buffer;
            const float* data;
            size_t count;
            int normalBuffer;
            const int8_t* normals;
        };
        unordered_map<int, Surface> surfaces;
        struct Part {
            enum Kind { Fruit, Board, Cloth, Cup, Bottle, Limestone, Post, Bar, Plate } kind;
            int first, count;
            V centre, size;
            bool metal() const { return kind == Post || kind == Bar || kind == Plate; }
            double weight() const {
                if (kind == Board)
                    return 510. * size.x * size.y * size.z;
                if (kind == Plate)
                    return 1.25 + size.x * size.y * 6.8;
                return (kind == Bar ? 4.3 : 5.7) * max(size.x, size.y);
            }
        };
        unordered_map<int, vector<Part>> wares;
        unordered_map<int, int> pools;
        void loadWares(int id, const Json& parts);
        unordered_map<int, vector<int>> deckCells, spans;
        V pierMin{1e6}, pierMax{-1e6};
        struct Boat {
            double x, z, speed, phase, heading, calm, heel, span, beam;
            double yaw(double t) const {
                return speed < .00001 ? heading + (sin(t * .31 + phase) - sin(phase)) * .05 : heading;
            }
            V centre(double t) const {
                if (speed < .00001)
                    return {x, 0, z};
                double dist = fmod(t * speed + 40., 420.) - 40.;
                return {x + cos(heading) * dist, 0, z - sin(heading) * dist};
            }
            double bob(double t) const {
                return (sin(t * 1.5 + phase) * .12 + sin(t * 2.3 + phase * 2.) * .05) * calm * 1.6;
            }
        };
        vector<Boat> boats;
        unordered_map<int, vector<int>> vegetation;
        // The whole country.
        WildSurvey wild;
        unordered_map<int, vector<int>> blocks; // masonry by cell of the survey
        vector<Object> objects;
        struct Lamp {
            int owner;
            V bulb;
        };
        vector<Lamp> lamps;
        unordered_map<int, vector<int>> cells;
        vector<vector<int>> facades, upper;
        struct Storeys {
            struct Panel {
                int level, side;
                double middle, half;
            };
            vector<Panel> panels;
            vector<double> levels;
            vector<array<int, 2>> runs;
        };
        vector<Storeys> storeys;
        static int key(double x, double z) { return int(floor(x / 12.)) + 4096 * int(floor(z / 12.)); }
        double height(double x, double z) const;
        void load(const Assets& assets);
        // Trees, shrubs and boulders of the mountains join the contact map as a car comes near.
        void grow(double x, double z) const;
        unordered_set<int> grown;
        deque<array<float, 16>> stems;
    } world;
    bool offRoute(Spot a) const { return a.d > at(a.s).hw + .32; }
    // Whether a car set down here stands on the road, not beside it nor on a track under a bridge.
    bool carries(Spot a, double height = 1e9) const;
    bool freeGround(const Car& c) const { return below(c) || offRoute({c.s, c.u, abs(c.u)}); }
    double wallClearance(V start, V offset, V* normal = nullptr, const Farm* damage = nullptr, double padding = .22) const;
    struct Footprint {
        array<Stream, 4> stream{};
        array<double, 4> soil{}, grass{}, wet{}, sand{}, depth{}, ice{}, snow{};
        array<double, 4> mire{}, film{}; // liquid above the binder, in metres
        array<double, 4> rough{}, loose{}; // unevenness finer than the survey, and grit on a dirt road
        double dirt = 0, turf = 0, sandDrag = 0;
    };
    Footprint footprint(double s, double u, double h, bool sferza = false, bool wide = false, double water = 0,
                        const Car* vehicle = nullptr, double seaTime = 0., const WeatherField* field = nullptr) const;
    static double bumps(double x, double z, double rough, double grit);
    double surfaceWater(double s, double u, double water) const;
    double loose(double s, double u) const;
    double home = 0.; // where a new game begins
    double show = 0.; // the quay of Split, where cars are shown
    int perm[512];
    double val[256];
    explicit Road(const Assets& a);
    Point at(double s) const;
    // The road under or closest to a point. Where one crosses over another, y chooses.
    Spot nearest(double x, double z, double y = 1e9) const;
    double noise(double x, double y) const;
    double surface(double s, double u, double bank) const;
    M stand(double x, double z, double h, double s) const;
    void finish(Car& c) const;

  private:
    struct Mark {
        float x, y, z, hx, hz, hw, k, bank;
    };
    std::shared_ptr<struct MappedFile> store;
    const Mark* marks = nullptr;
    static constexpr double step = 2., cell = 32.;
    unordered_map<int, vector<uint32_t>> grid; // samples by cell
    vector<int> owner;                         // way of every sample
    static int key(double x, double z) { return int(floor(x / cell)) + 4096 * int(floor(z / cell)); }
};
} // namespace coast
