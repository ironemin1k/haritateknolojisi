#pragma once
#include "gpu.h"
#include <filesystem>
#include <memory>
#include <span>
#include <atomic>
#include <thread>

// The mountains around the driving survey, their woods and undergrowth.
// Heights stream from one packed survey. Level of detail for the ground is
// chosen on the CPU in a quadtree with a few hundred nodes. Every plant and
// boulder is culled and sorted into detail levels by compute shaders, so the
// number of draw calls stays constant however dense the forest is.
namespace coast {
struct MappedFile {
    HANDLE file = INVALID_HANDLE_VALUE, view = nullptr;
    const char* data = nullptr;
    size_t size = 0;
    explicit MappedFile(const std::filesystem::path& path);
    ~MappedFile();
    MappedFile(const MappedFile&) = delete;
};

// The same packed heights feed the renderer and the tyres.
struct WildGround {
    double x0 = 0, z0 = 0, step = 2;
    int w = 0, h = 0;
    double left = -1600, right = 3400, north = -2790; // the driving survey keeps its own mesh
    const uint16_t* heights = nullptr;
    const float* ranges = nullptr; // base and scale for each block of 64 x 64
    explicit operator bool() const { return heights; }
    bool covers(double x, double z) const {
        return heights && (x < left || x > right || z < north) && x >= x0 && z >= z0 && x < x0 + (w - 1) * step &&
               z < z0 + (h - 1) * step;
    }
    double at(int i, int j) const {
        const float* r = ranges + 2 * ((j >> 6) * ((w + 63) >> 6) + (i >> 6));
        return double(r[0]) + heights[size_t(j) * w + i] * double(r[1]);
    }
    double height(double x, double z) const;
};

// Loaded before the renderer, by the road and contact code.
struct WildSurvey {
    WildGround ground;
    struct Mooring { glm::dvec3 at; double yaw, halfLength; bool sail; double depth; };
    vector<Mooring> moorings;
    std::shared_ptr<const struct BridgeContact> bridges;
    std::shared_ptr<MappedFile> file;
    Json db;
    // Trees, shrubs and boulders as the bumper meets them.
    struct Plant {
        glm::vec3 p;
        uint32_t w;
        int kind() const { return w & 63; }
        double yaw() const { return (w >> 6 & 255) * .02454369; }
        double scale() const { return (w >> 14 & 255) / 255. * 1.7 + .3; }
    };
    struct Body {
        std::string name;
        double scale = 1, trunk = .2, height = 1, spread = 1; // metres at scale one
        glm::dvec3 low{0}, high{0};
        vector<glm::vec3> skin; // triangles of a boulder, for what the bodywork touches
    };
    enum List { Trees, Shrubs, Rocks };
    static constexpr int buffer = 0x7ffffff0, block = 8'000'000; // stands for a recorded instance buffer
    static constexpr double cell = 24.;
    struct Stand {
        vector<Plant> data;
        size_t count = 0;
        vector<uint32_t> start, order; // by 24 m cell
    };
    vector<Body> bodies;
    Stand stands[3];
    int cellsX = 0, cellsZ = 0;
    // Grass, worn track, snow and stones on a grid of four metres, as the tyres feel them.
    // Mud pits: how muddy, and how much water stands in the middle. brim: how full the rain has made them.
    static constexpr double deepest = .46;
    inline static double brim = .56;
    static double sunk(double m) { const double t = std::clamp((m - .30) / .70, 0., 1.); return deepest * t * t * (3. - 2. * t); }
    double mire(double x, double z, double* beach = nullptr) const;
    double puddle(double m) const { return m <= brim ? 0. : sunk(m) - sunk(brim); }
    struct Pit { double x, z, a, b, yaw, level, seed; };
    vector<Pit> pits;
    const uint8_t* gives = nullptr;
    struct Soil {
        double grass = 0, track = 0, snow = 0, stones = 0;
    };
    const uint8_t* soils = nullptr;
    int soilW = 0, soilH = 0;
    Soil soil(double x, double z) const;
    struct Lake {
        std::string name;
        double x, z, a, b, yaw, level;
    };
    vector<Lake> lakes;
    struct Reach {
        float x, z, level, half; // every two metres down a stream
    };
    vector<Reach> reaches;
    struct Berth { glm::dvec3 at; double yaw; int use; };
    vector<Berth> carParks; // places for cars in the yards, see tools/karta/radovi.py
    // Where a trade is carried on: salon, rabljeni, motor, lim, lak, gume, tuning, vuca, benzin. yaw: the way a car leaves again.
    struct Service { std::string kind; int zone; glm::dvec3 at; double yaw; };
    vector<Service> services;
    struct Garden { std::string name; glm::dvec3 at; double yaw; };
    vector<Garden> gardens;
    struct Hedge { glm::dvec3 at; double yaw,half,width,height; };
    vector<Hedge> hedges; // individual crowns, from the planted strips in the packed yards
    // Where people have something to do, see spots_ in tools/karta/dom.py.
    struct Errand { float kind, x, y, z, face; };
    vector<Errand> errands;
    unordered_map<int, vector<int>> brooks; // by 24 m cell
    vector<vector<glm::dvec2>> links; // dirt tracks from the valley roads up to the mountains
    // Walls of the refuges and towers, piers of the arches.
    struct Box {
        float x, y, z, hx, hy, hz, yaw;
    };
    vector<Box> boxes;
    unordered_map<int, int> weak; // boxes a car can knock down: 1 post 2 arrows 3 board 4 lamp 5 dry wall 6 parapet
    int weakness(int box) const { const auto it = weak.find(box); return it == weak.end() ? 0 : it->second; }
    // Summits, lakes, waterfalls and shelters to come across.
    struct Find {
        std::string name, note;
        double x, z, r;
    };
    vector<Find> finds;
    vector<glm::dvec3> lights; // street lamps
    glm::dvec3 organ{0.};      // the middle of the sea organ, and which way its steps look
    double organYaw = 0.;
    // Water level of the lake that covers a point, or far below.
    double level(double x, double z) const;
    // The same for the brook that runs there.
    double brook(double x, double z) const;
    double stream(double x, double z, glm::dvec3* at = nullptr) const; // metres to the nearest running water, at most seventy
    vector<glm::dvec3> cascades; // where water falls
    // Lakes above this height carry ice, and a car once the ice has grown thick. Running water closes higher up.
    double iceLine = 1e9, lasting = .30;
    double water(double x, double z) const {
        const double lake = level(x, z);
        if (lake > -1e5) return lake > iceLine + 60. ? -1e6 : lake;
        const double run = brook(x, z);
        return run > iceLine + 270. ? -1e6 : run;
    }
    double ice(double x, double z) const {
        const double lake = level(x, z);
        if (lake > -1e5) return lake > iceLine + 60. ? lake : -1e6;
        const double run = brook(x, z);
        return run > iceLine + 270. ? run : -1e6;
    }
    // Ground, or the ice over it.
    double surface(double x, double z) const {
        const double y = ground.height(x, z);
        if (iceLine > 3000.) return y;
        return glm::max(y, ice(x, z));
    }
    bool onIce(double x, double z) const {
        if (iceLine > 3000.) return false;
        return ice(x, z) > ground.height(x, z);
    }
    // How closely the trees stand around a point, from open ground to deep forest.
    double canopy(double x, double z) const;
    void load();
    // Plants inside the recorded valley stand on its own mesh.
    template <class F> void settle(F height) {
        for (auto& stand : stands)
            for (auto& a : stand.data)
                if (a.p.x > ground.left && a.p.x < ground.right && a.p.z > ground.north) a.p.y = float(height(a.p.x, a.p.z)) - .12f;
        if (!ground) return;
        crestW = int(ground.w * ground.step / crestCell);
        crestH = int(ground.h * ground.step / crestCell);
        crest.assign(size_t(crestW) * crestH, 0.f);
        std::atomic_int row = 0;
        vector<std::jthread> crew;
        for (int t = 0; t < 6; ++t)
            crew.emplace_back([&] {
                for (int j; (j = row++) < crestH;)
                    for (int i = 0; i < crestW; ++i) {
                        const double x = ground.x0 + i * crestCell, z = ground.z0 + j * crestCell;
                        const bool own = ground.covers(x, z) && ground.covers(x + crestCell, z + crestCell) && ground.covers(x, z + crestCell) && ground.covers(x + crestCell, z);
                        double low = 1e9;
                        for (double b = 0.; b <= crestCell; b += own ? 4. : 8.)
                            for (double a = 0.; a <= crestCell; a += own ? 4. : 8.) low = std::min(low, double(height(x + a, z + b)));
                        crest[size_t(j) * crestW + i] = float(low - 3.);
                    }
            });
    }
    // Stones were laid on the plain survey. Where the drawn ground dips below it they come down with it, so that none hangs in the air:
    // each goes as deep as the lowest place under its foot.
    template <class F> void seat(F rise) {
        auto& data = stands[Rocks].data;
        std::atomic_size_t next = 0;
        vector<std::jthread> crew;
        for (int t = 0; t < 7; ++t)
            crew.emplace_back([&] {
                for (size_t from; (from = next.fetch_add(512)) < data.size();)
                    for (size_t i = from; i < std::min(data.size(), from + 512); ++i) {
                        auto& p = data[i];
                        const auto& b = bodies[p.kind()];
                        if (p.p.y < .5f || b.name.starts_with("crag") || b.name.starts_with("cliff") || b.name.starts_with("face")) continue;
                        const double r = b.spread * b.scale * p.scale() * .5;
                        const double plain = ground.height(p.p.x, p.p.z);
                        double low = rise(p.p.x, p.p.z);
                        for (int k = 0; k < 5; ++k) {
                            const double x = p.p.x + r * cos(k * 1.2566 + p.yaw()), z = p.p.z + r * sin(k * 1.2566 + p.yaw());
                            low = std::min(low, ground.height(x, z) + rise(x, z) - plain);
                        }
                        // What it has already been sunk for the slope counts.
                        const double lift = low + r * .22; // a stone rests in the ground, not on its edge
                        p.p.y = float(std::min(double(p.p.y), plain + lift));
                    }
            });
    }
    // Lowest ground in cells of 32 m, with a margin: what surely hides the land behind it.
    static constexpr double crestCell = 32.;
    vector<float> crest;
    int crestW = 0, crestH = 0;
    float crestAt(double x, double z) const {
        const int i = int(floor((x - ground.x0) / crestCell)), j = int(floor((z - ground.z0) / crestCell));
        return i < 0 || j < 0 || i >= crestW || j >= crestH ? -1e4f : crest[size_t(j) * crestW + i];
    }

  private:
    std::shared_ptr<MappedFile> maps;
};

struct WildView {
    enum Id { Main, District, Near, Cube0, Mirror0 = Cube0 + 6, Count = Mirror0 + 3 };
    glm::mat4 projected{1};
    glm::dvec3 eye{};
};

// An animal as the graphics card reads it: place and bearing; size, species, phase, pace; head down, turn, bank, seed; colour.
struct FaunaRow { glm::vec4 at, form, pose, tint; };
class Wild {
  public:
    struct FrameInput {
        glm::dmat4 view, proj;
        glm::dvec3 eye, sun, centre; // centre: the car, for reflections
        double fov = 50, time = 0, wind = 1;
        int viewer = 0; // the second of two players keeps close shadows and a skyline of its own
        glm::mat4 town{1}, coast{1}, car{1};
        glm::vec4 floorpan{}, axles{};
        double snow = 0;
        glm::vec4 season{0}, climate{1e6f, 20.f, 1e6f, .30f}; // as in SkyLight, with the reach of the lasting snowfields
        glm::dvec3 mouth[2]{}; // both ends of the tunnel: what is seen through it stands behind a mountain and still counts
        double finer = 0.; // textures by so many steps sharper than the pixels ask for; an upscaler puts them together
        int phase = 0;     // which of its pictures this is
        struct Imprint* prints = nullptr; // what the wheels have left round here
        bool cut = false, buried = false; // buried: inside the tunnel, where the land overhead hides nothing
    };
    Wild(Renderer& renderer, const Assets& assets, const WildSurvey& survey);
    ~Wild();
    void prepare(gpu::CommandEncoder& enc, const FrameInput& in, bool districtChanged, const glm::dmat4& district);
    const struct Wake& stir(const struct Frame&, const struct Road&, int viewer);
    glm::dvec3 lag{0.}; // for the tests: detail as it was from another place, seen from here
    void reflection(WildView::Id id, const glm::dmat4& projView, const glm::dvec3& centre);
    void flush(gpu::CommandEncoder& enc);
    // Bend, fell or restore a tree that used to belong to a recorded instance buffer.
    bool pose(int buffer, int instance, const float* original, const float* now, glm::vec4 wound=glm::vec4(0.f));
    // Boulders on the move belong to no place in the survey. They share the models, lights and shadows of the rest.
    struct Stone {
        glm::dvec3 pos;
        glm::dquat turn;
        double radius;
        int model;
        bool snow;
    };
    static constexpr int mostStones = 48;
    // The parts of what gives way, and the holes it has left in the mesh of the map.
    struct Chip { glm::vec4 a, b, c, size, tint; };
    struct Hole { glm::dvec3 at, half; double yaw; };
    static constexpr int mostChips = 26000, mostHoles = 2000;
    void chips(const vector<Chip>& all);
    void holes(const vector<Hole>& all);
    void loose(const vector<Stone>& stones);
    // What the wheels throw up: pieces drawn with the land, and dust drawn after everything else. See spray.h.
    void sprayed(const void* bits, int count, const void* clouds, int cloudCount); // rows of Spray::Bit
    void dust(gpu::RenderPassEncoder& pass) const;
    void beasts(const vector<FaunaRow>& rows, const glm::dvec3& eye);
    void nothing(gpu::RenderPassEncoder& pass) const; // for the search for holes in the world, see COAST_HOLES
    void draw(gpu::RenderPassEncoder& pass, WildView::Id view);
    // True when a hill surely stands between the eye of this frame and all of the box.
    bool hides(const glm::dvec3& low, const glm::dvec3& high) const;
    // Index ranges of the recorded ground that are in view.
    int patches = 0;
    // For other native renderers that stand in the same light.
    gpu::BindGroupLayout frame() const;
    gpu::ShaderModule code(initializer_list<string> files) const;
    void bindFrame(gpu::RenderPassEncoder& pass, WildView::Id id, bool shadows = false) const;

  private:
    struct Impl;
    std::unique_ptr<Impl> impl;
    Renderer& r;
};
} // namespace coast
