#pragma once
#include "spray.h"
#include "fauna.h"
#include "daylight.h"
#include "livery.h"
#include "wind.h"
#include "rain_volume.h"
namespace coast {
class Crowd;
class Fleet;
class Stage;
class Shutter;
struct Showcar;
struct Casting;
struct Frame {
    Livery livery;
    int dashLap = 0;
    double dashTime = 0.;
    int signal = 0; // -1 left, 1 right, 2 both
    Conditions clock;
    int paint = 0;
    int wing = 0;
    bool sferza = false, titanium = false, tuned = false, roundel = false;
    bool hideWheel = false;
    array<double, 6> opening{};
    Bodywork bodywork;
    shared_ptr<Wreck> wreck;
    Car car;
    Pose pose;
    double t = 0, dt = 0, shutter = .5, fade = 1;
    bool live = false, cut = false, photo = false, balanced = false;
};
// How high the view opens. shape is that of the whole picture: a wide one shows more to the sides, one higher than
// 16:9 more above and below. Each of two halves shows less above and below, and a little more to the sides.
inline double lensOf(double fov, double shape, bool half) {
    const double k = (half ? .68 : 1.) * max(1., 16. / 9. / shape);
    return k == 1. ? fov : atan(tan(fov * pi / 360.) * k) * 360. / pi;
}
struct Scene {
    bool showHidden = false; // for the tests: draw what stands behind the hills as well
    Renderer& gpu;
    const Road& road;
    const Assets& assets;
    Daylight sky;
    Wind wind;
    unique_ptr<Wild> wild;
    unique_ptr<Fleet> fleet;
    unique_ptr<Crowd> crowd;
    int peopleBuffer = -1; // the recorded figures, which the crowd replaces
    Stage* stage = nullptr; // what the festival has put up, if there is one
    vector<Showcar> extras; // cars on show: garages, start grids, tests
    Showcar mounted(const Car& c, const Livery& look, const Casting& shape, double shutter) const;
    void parade(const Frame& f, const Traffic& traffic);
    ~Scene();
    bool contactLight = true;
    double shadeAdapt = 0.;
    double moonAdapt = 0.;
    // What each of two players' views remembers from its own last frame.
    struct Sight {
        double shade = 0., moon = 0.;
        V probe[6]{};
        int face = 0;
        gpu::Texture air, foam, cube;
        bool ready = false;
    } sights[2];
    double aspect = 16. / 9.;
    void forgetSights() { for (auto& s : sights) s = {}; }
    // Where everything stood in the picture before, one memory for each view. The upscalers want to know.
    struct Past {
        int frame = -9;
        vector<M> cars, stones, shows;
        unordered_map<int,M> shrubs;
        Wind breeze;
        vector<pair<V, double>> people;
    } pasts[2];
    unique_ptr<Shutter> shutter;
    Spray spray{road}; // what the wheels throw up
    Fauna fauna{road};  // herds, pets and birds
    void motion(const Frame& f, const Frame& prev, const Traffic& traffic, int viewer);
    struct Node {
        string name;
        M m{1};
        V center{0};
        double radius = -1, reach = 0;
    };
    vector<Node> nodes;
    struct Model {
        M m{1};
        bool visible = true;
    };
    unordered_map<string, Model> models;
    using Values = array<float, 24>;
    void tyrePatch(int corner, double turn, bool flip, double radius, double drop) {
        set("car.tyre" + to_string(corner), glm::vec4((flip ? 1. : -1.) * sin(turn), cos(turn), radius, drop));
    }
    unordered_map<string, Values> values;
    template <class T> void set(const string& name, T x) {
        auto& v = values[name];
        if constexpr (is_arithmetic_v<T>)
            v[0] = float(x);
        else
            memcpy(v.data(), glm::value_ptr(x), sizeof(T));
    }
    M sunProj, sunCam, cubeProj, cube[6];
    int frameNo = 0, face = 0;
    vector<int> written;
    V probe[6]{};
    struct Person {
        V here, spot;
        double phase = 0., face = 0., reach = 9., arm = 0., speed = 0., b = 0.;
        vector<V> path;          // a stroll up and down
        double way = 0., ahead = 1.;
        bool leans = false;      // stands with the back to a house
        // What they are about: an errand of the map, the way there, and how long it takes.
        int errand = -1, next = -1;
        double busy = 0.;        // seconds left at the place
        double stuck = 0.;
        double nerve = 1., temper = 0.;
        // What they are doing about the car that comes.
        enum Doing { Calm, Run, Sidestep, Brace, Recover, Cross, States } doing = Calm;
        double since = 9., lift = 0., head = 0., wallFace = 0.;
        double hurry = 0., clearTime = 0., guard = 0.;
        V at{0.}, vel{0.}, to{0.};
        bool wall = false;
    };
    bool wallBehind(V at, double reach, V& spot, V& out) const;
    // For the tests: where somebody stands, and how near a car has come to anybody.
    size_t folk() const { return people.size(); }
    V somebody(size_t n) const { return people[n % people.size()].at; }
    double nearestTo(const Car& c, int* doing = nullptr, string* tale = nullptr) const;
    vector<Person> people;
    unordered_map<int, double> shownDamage;
    struct PlantState { glm::vec3 bend; glm::vec2 contact; };
    unordered_map<int, PlantState> shownPlants;
    void brushMotion(const Farm& farm, Past& was, V eye, bool known);
    uint64_t brushRevision = 0;
    void vegetation(const Farm& farm, bool live);
    const Farm* damageSource = nullptr;
    uint64_t damageRevision = 0;
    bool shadowDirty = false;
    double nextDamageShadow = 0.;
    void damage(const Farm& world, bool live);
    unordered_map<int, Draw> propShadows;
    vector<const Draw*> nearbyShadows;
    // Additional world-space bounds for objects that left their source cell.
    vector<vector<glm::dvec4>> displaced;
    vector<int> displacedBuffers;
    void gatherShadows(const Farm& farm, const Pass& shadow, V centre);
    unordered_map<string, vector<glm::vec4>> streams;
    array<vector<Draw*>, Farm::Count> farmDraws;
    unordered_map<string, int> farmStreams;
    double volScale = 3;
    deque<pair<double, Car>> trail;
    static constexpr int maxMarks = 2048;
    struct Track {
        glm::vec4 from, to, material, imprint;
        double born;
        float depth = 0, flow = 0, washed = 0;
    };
    struct Contact {
        V point{};
        double heading = 0, pressure = 0;
        bool valid = false;
        double phase = 0., width = 0., rise = 0., sand = 0.;
    };
    deque<Track> marks;
    unsigned holesShown = 0;
    struct Puffed { V at, vel; double size, life, strength, born; };
    vector<Puffed> puffs_;
    array<Contact, 4> tread{};
    double weatherAge = 0;
    size_t printSlots = 0;
    size_t drawTracks(const Frame& f, const Imprint& imprints);
    vector<int> born;
    vector<Draw*> dustDraws;
    size_t activeDust = 0;
    Scene(Renderer& renderer, const Road& road, const Assets& data, unique_ptr<Fleet> cars);
    RainVolume falling[2];
    void animate(const Frame& f, const Traffic& traffic, int viewer);
    void sferza(const Frame& f);
    bool footRoom(V pos, const Farm* damage = nullptr) const;
    void settle(); // people in the towns
    void crews();  // the errands of the map, sorted by the road they lie on
    bool plan(Person& p, unsigned& seed); // chooses where to go next and the way along the pavement
    struct Call { int errand; double s, u; }; // an errand and its place along the road before it
    unordered_map<int, vector<Call>> calls;   // by road
    unordered_map<int, pair<int, double>> doorstep; // errand -> road, station
    vector<char> takenErrands;
    void life(const Frame& f, const Traffic& traffic);
    void dust(const Frame& f, const Traffic& traffic, int viewer);
    void swapSight(gpu::CommandEncoder& enc, Sight& s, bool out);
    void render(const Frame& f, const Frame& prev, const Traffic& traffic,
                const function<void()>& beforeSubmit = {}, int viewer = -1);
};
} // namespace coast
