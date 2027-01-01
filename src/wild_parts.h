#pragma once
// Inside the mountain renderer: what its parts (land, woods, undergrowth, lakes and sites) share.
#include "wild.h"
#include "pipeline_batch.h"
#include "imprint.h"
#include "wake.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <unordered_set>
#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/type_ptr.hpp>
using namespace wgpu;
namespace coast {
namespace wildparts {
inline constexpr int stride = 1024, patchCells = 64, levels = 6;
struct FrameData {
    glm::mat4 vp;
    glm::vec4 eye;
    glm::mat4 town, coast, car, close;
    glm::vec4 centre, opts, dir, lodEye, planes[6];
    glm::vec4 season, climate;
    glm::vec4 grain{0.f, 1.f, 0.f, 4.f}; // sharper textures: steps, and as a factor; a shift for what is scattered over the pixels; samples of a pixel
    glm::vec4 relief{0.f};
    glm::vec4 bank{}; // origin of bank map, viewer, active
    glm::vec4 floorpan{}, axles{};
    glm::vec4 boats[10]{}; // x, z, signed half length, yaw
    glm::vec4 waterGrid{};
};
static_assert(sizeof(FrameData) <= stride);
struct PatchData {
    glm::vec4 place, morph;
};
struct Plant {
    glm::vec3 p;
    uint32_t w;
};
struct Kind {
    glm::vec4 centre, tint, info, leaf{0};
};
// Autumn colour as a multiple of brightness, and the share of leaves a kind drops. Evergreens are not listed.
inline glm::vec4 autumnOf(const string& name) {
    static const pair<const char*, glm::vec4> kinds[]{
        {"larch", {1.95f, 1.24f, .28f, 1.f}}, {"beech", {1.95f, 1.08f, .28f, .96f}}, {"oak", {1.52f, 1.02f, .44f, .86f}},
        {"ash", {1.88f, 1.42f, .34f, 1.f}},   {"walnut", {1.75f, 1.30f, .38f, 1.f}}, {"poplar", {2.10f, 1.52f, .24f, 1.f}},
        {"burch", {2.05f, 1.42f, .26f, 1.f}}};
    for (const auto& [key, leaf] : kinds)
        if (name.starts_with(key)) return leaf;
    return glm::vec4(0);
}
struct Posed {
    glm::mat4 m;
    glm::vec4 plant;
    glm::uvec4 w;
};
struct CullData {
    glm::uvec4 caps, mode;
    glm::vec4 lens;
    glm::vec4 receivers[12]; // six planes extruded towards the sun, at most twelve faces
};
struct Part {
    unique_ptr<MappedFile> file;
    Json db;
    template <class T> const T* at(const Json& range) const {
        const size_t start = range.at(0), length = range.at(1);
        if (start > file->size || length > file->size - start) throw runtime_error("Incomplete mountain data");
        return reinterpret_cast<const T*>(file->data + start);
    }
};
inline bool hasPart(const string& name) { return ifstream("data/wild/" + name + ".json").good(); }
inline Part openPart(const string& name) {
    Part p;
    ifstream index("data/wild/" + name + ".json");
    if (!index) throw runtime_error("Missing data/wild/" + name + ".json. Run setup.ps1 to rebuild the assets.");
    index >> p.db;
    p.file = make_unique<MappedFile>("data/wild/" + name + ".bin");
    return p;
}
inline string readText(const string& name) {
    ifstream f("data/wild/" + name, ios::binary);
    if (!f) throw runtime_error("Missing data/wild/" + name);
    return string(istreambuf_iterator<char>(f), {});
}
} // namespace wildparts
using namespace wildparts;
struct Wild::Impl {
    Renderer& r;
    Device device;
    Queue queue;
    Part land, maps, scans, roads;
    unordered_map<string, Texture> textures;
    Sampler repeat, edge, compare;
    Buffer frames, patchBuffer, grid;
    BindGroupLayout frameLayout, depthLayout;
    BindGroup frameGroup, depthGroup, shadowGroup;
    Texture blankDepth;
    Twin ground;
    RenderPipeline groundCube, groundDepth, groundNear;
    Texture nearMap, nearColor, printMap, treadMap;
    void sendPrints(struct Imprint& prints, int layer, const glm::dvec3& eye);
    FrameData view[WildView::Count]{};
    CullData sunVolume{};
    void shadowVolume(const glm::dvec3& sun);
    vector<PatchData> patches;
    struct Run {
        uint32_t first = 0, count = 0, close = 0;
    };
    // whole patches, then the four quarters
    array<array<Run, 5>, WildView::Count> runs{};
    vector<vector<glm::vec2>> bounds; // min and max heights per level
    static constexpr int rangeLevels=4;
    static constexpr double farStep=16., farX=-32768., farZ=-32768.;
    static constexpr int farCells=4096;
    const WildGround& land_;
    glm::dvec3 eye{};
    uint32_t gridCount = 0;

    const WildSurvey& survey_;
    Impl(Renderer& renderer, const WildSurvey& s);

    static TextureFormat format(const string& f);
    Texture upload(const Part& part, const string& name);
    Texture raw(const char* name, TextureFormat f, uint32_t w, uint32_t h, const void* data, uint32_t texel);
    Buffer buffer(size_t size, BufferUsage usage, const void* data = nullptr);
    ShaderModule shader(initializer_list<string> files);

    void layouts();
    Texture shadowTarget(const char* stage);
    // The painted clouds, kept in one wide half-float map.
    Texture dome(const Json& db) const;
    const Json* source = nullptr;
    void groups(const Json& db);
    struct PipelineSpec {
        const char *vertex = "vs", *fragment = "fs";
        vector<BindGroupLayout> extra;
        vector<VertexBufferLayout> buffers;
        WildView::Id target = WildView::Main;
        CullMode cull = CullMode::Back;
        bool blend = false, strip = false;
        bool scans = false; // a shadow that needs the textures of the ground
        float bias = 0;
        bool waterSurface = false, waterDistance = false;
    };
    PipelineBatch builds{r};
    void pipeline(RenderPipeline& target, const ShaderModule& code, const PipelineSpec& s, int samples = 1, bool async = true);
    // The same for the picture itself, whichever number of samples it has.
    // ---- what the wheels throw up, wild_spray.cpp
    static constexpr int mostBits = 3500, mostDust = 560;
    Buffer bitBuffer;
    Texture swatches;
    BindGroupLayout bitLayout, bitPaintLayout;
    BindGroup bitGroup, bitPaintGroup;
    RenderPipeline swatchPipe;
    Twin bitMain, dustMain;
    int bitCount = 0, dustCount = 0;
    void initSpray();
    Wake wakes[2];
    Texture waveMap, waves[2][2];
    int parity[2]{};
    Buffer impulses, slices;
    BindGroup waveGroup[2][2], sheetGroup;
    ComputePipeline propagate;
    Twin sheetMain;
    uint32_t sheetCount = 0;
    void initWake();
    // The two views sample one ocean in world coordinates.
    Texture swell, oceanHistory;
    Buffer spectrumPass, oceanClock;
    BindGroup spectrumGroup;
    ComputePipeline rowTransform, columnTransform;
    double oceanTime=-1.;
    void initOcean();
    void evolveOcean(CommandEncoder&, double);
    void evolve(CommandEncoder&, int viewer);
    void drawWake(RenderPassEncoder&);
    // ---- animals, wild_fauna.cpp
    Buffer faunaCorners, faunaOrder, faunaJoints, faunaRows;
    BindGroup faunaGroup;
    Twin faunaMain, faunaBlot;
    RenderPipeline faunaNear;
    int faunaBase[16][3]{};
    uint32_t faunaFirst[16][3]{}, faunaSize[16][3]{};
    vector<array<uint32_t, 3>> faunaRuns; // species and fineness, first row, how many
    int faunaGround = 0;
    void initFauna();
    void drawFauna(RenderPassEncoder& pass, WildView::Id id);
    void drawBlots(RenderPassEncoder& pass) const;
    void paintSwatches(CommandEncoder& enc);
    void drawBits(RenderPassEncoder& pass);
    Twin bare;           // COAST_HOLES: what nothing covers, painted loud
    void twin(Twin& out, const ShaderModule& code, const PipelineSpec& s) {
        auto& target = out.prepare([this, code, s](int samples) {
            RenderPipeline other;
            pipeline(other, code, s, samples, false);
            return other;
        });
        pipeline(target, code, s, Renderer::samples);
    }

    void init(const Json& scene, const Assets& assets);

    // ---- ground patches
    static constexpr int finest = -4; // the grid of the survey cut in half four times: a hand's breadth
    static double reach(int level) {
        static constexpr double close[] = {230., 104., 46., 19.};
        return level < 0 ? close[-level - 1] : 560. * (1 << level);
    }
    glm::dvec4 views[WildView::Count][6]{};
    // ---- the skyline around the eye. Land and woods that lie wholly behind it are never sent to the card.
    struct Skyline {
        static constexpr int turns = 1440, slices = 8;
        vector<double> radius;
        vector<float> top; // steepest line of sight blocked so far, by direction and distance
        glm::dvec3 from[slices];
        int next = 0;
        bool open = true;
        double through = 0., wide = -1.; // the way that looks through the tunnel, and half its angle; none below zero
        void pierce(const glm::dvec3& eye, const glm::dvec3 (&mouth)[2]) {
            wide = -1.;
            double a[2], w[2];
            for (int k = 0; k < 2; ++k) {
                const double x = mouth[k].x - eye.x, z = mouth[k].z - eye.z;
                a[k] = atan2(z, x), w[k] = asin(min(1., 9. / max(9., hypot(x, z))));
            }
            const double apart = remainder(a[1] - a[0], 6.283185307179586), lo = max(-w[0], apart - w[1]), hi = min(w[0], apart + w[1]);
            if (lo < hi) through = a[0] + (lo + hi) * .5, wide = (hi - lo) * .5 + .006;
        }
        void sweep(const WildSurvey& s, int slice, const glm::dvec3& eye) {
            const size_t n = radius.size();
            for (int a = turns / slices * slice; a < turns / slices * (slice + 1); ++a) {
                const double angle = (a + .5) * 6.283185307179586 / turns, c = cos(angle), q = sin(angle);
                float best = -1e6f;
                for (size_t k = 0; k < n; ++k) {
                    best = max(best, float((s.crestAt(eye.x + c * radius[k], eye.z + q * radius[k]) - eye.y) / radius[k]));
                    top[a * n + k] = best;
                }
            }
            from[slice] = eye;
        }
        void look(const WildSurvey& s, const glm::dvec3& eye, bool buried) {
            if (radius.empty()) {
                for (double d = 90.; d < 14000.; d += max(26., d * .035)) radius.push_back(d);
                top.resize(turns * radius.size());
                for (auto& f : from) f = glm::dvec3(1e9);
            }
            open = buried || s.crest.empty() || eye.y < s.crestAt(eye.x, eye.z);
            if (open) return;
            for (int k = 0; k < slices; ++k)
                if (k == next || length(from[k] - eye) > 14. || abs(from[k].y - eye.y) > 1.2) sweep(s, k, eye);
            next = (next + 1) % slices;
        }
        bool hides(const glm::dvec3& eye, const glm::dvec3& lo, const glm::dvec3& hi) const {
            if (open) return false;
            const double dx = max({lo.x - eye.x, eye.x - hi.x, 0.}), dz = max({lo.z - eye.z, eye.z - hi.z, 0.}), close = hypot(dx, dz);
            if (close < 170.) return false;
            const double rise = hi.y + 3. - eye.y, away = hypot(max(abs(lo.x - eye.x), abs(hi.x - eye.x)), max(abs(lo.z - eye.z), abs(hi.z - eye.z)));
            const float line = float(rise / (rise > 0. ? close : away));
            size_t k = upper_bound(radius.begin(), radius.end(), close - 46.) - radius.begin();
            if (!k) return false;
            --k;
            const double middle = atan2((lo.z + hi.z) * .5 - eye.z, (lo.x + hi.x) * .5 - eye.x);
            double left = 0., right = 0.;
            for (double x : {lo.x, hi.x})
                for (double z : {lo.z, hi.z}) {
                    const double a = remainder(atan2(z - eye.z, x - eye.x) - middle, 6.283185307179586);
                    left = min(left, a);
                    right = max(right, a);
                }
            if (wide > 0.) {
                const double a = remainder(through - middle, 6.283185307179586);
                if (a > left - wide && a < right + wide) return false;
            }
            const double unit = turns / 6.283185307179586;
            for (int a = int(floor((middle + left) * unit)) - 1; a <= int(floor((middle + right) * unit)) + 1; ++a)
                if (top[size_t((a % turns + turns) % turns) * radius.size() + k] < line) return false;
            return true;
        }
    } horizon;
    void select(WildView::Id id, const FrameData& base, const glm::dvec4* planes, const glm::dvec3& from, double shrink, double limit);
    static void planesOf(const glm::dmat4& vp, glm::dvec4* out);
    // Eroded banks and roots. Each view owns its own ground film and mesh.
    struct RootMesh {
        glm::vec3 centre;
        Buffer vertices, indices;
        uint32_t count = 0, mainCount = 0;
        glm::ivec2 origin;
        vector<glm::u8vec4> soil;
    };
    struct BankPage {
        glm::vec2 centre{1e6f};
        unordered_map<uint32_t, RootMesh> trees;
        vector<glm::u8vec4> bed;
    };
    BankPage banks[2];
    Texture bankMap;
    BindGroup bankGroup, rootGroup;
    BindGroupLayout bankLayout;
    Twin rootMain;
    RenderPipeline rootShadow;
    array<int, 64> barkLayer{};
    void loadBanks();
    void prepareBanks(FrameData& frame, const glm::dvec3& from);
    void drawBanks(RenderPassEncoder& pass, WildView::Id id);
    // ---- trees, shrubs and rocks
    static constexpr int cellsX = 160, cellsZ = 128, maxPoses = 1024;
    uint32_t looseBase = 0, looseCount = 0;
    array<int, 3> looseKinds{};
    static constexpr double cellSize = 128.;
    struct Wood {
        vector<uint32_t> start;    // by cell
        vector<glm::vec3> span;    // low, high, crown overhang past the cell edge
        double reach = 1e9, tall = 30., margin = 6.;
    };
    vector<Wood> woods;
    vector<Plant> plants;
    vector<Kind> kinds;
    vector<string> kindNames;
    vector<uint32_t> planted[3]; // survey order to buffer order
    vector<array<array<uint32_t, 3>, 3>> meshes; // first index, count, base vertex
    unordered_map<int64_t, uint32_t> origin;     // recorded buffer and instance to plant
    unordered_map<uint32_t, uint32_t> posed;
    vector<uint32_t> freePoses;
    Buffer plantBuffer, kindBuffer, poseBuffer, vertexBuffer, indexBuffer;
    BindGroupLayout cullLayout, drawLayout;
    ComputePipeline cullPipeline;
    unordered_map<uint32_t, glm::vec3> stumps;
    Twin stumpMain;
    RenderPipeline stumpCube, stumpShadow;
    Twin treeMain, imageMain;
    RenderPipeline treeCube, treeShadow, imageCube, imageShadow;
    struct ViewWoods {
        Buffer jobs, calls, shown, info;
        BindGroup cull, draw;
        glm::uvec4 caps{0};
        uint32_t jobCount = 0, maxJobs = 0;
        bool active = false;
    };
    array<ViewWoods, WildView::Count> viewWoods;
    vector<uint32_t> template_;
    Texture pack(const Part& part, const char* name) { return upload(part, name); }

    int kindId(const string& name) const;
    static uint32_t code(int kind, double yaw, double scale, uint32_t shade);
    void loadWoods(const Json& scene, const Assets& assets);
    unordered_set<int> old; // instance buffers of the recorded trees

    BindGroupLayout layoutOf(initializer_list<BindGroupLayoutEntry> list);
    static BindGroupLayoutEntry bufferEntry(uint32_t binding, ShaderStage stage, BufferBindingType type);
    static BindGroupLayoutEntry textureEntry(uint32_t binding, ShaderStage stage);
    BindGroup groupOf(const BindGroupLayout& layout, initializer_list<Buffer> buffers, initializer_list<const char*> maps = {});
    ComputePipeline compute(const ShaderModule& code, const BindGroupLayout& own, const char* entry = "main");
    void initWoods();
    void selectWoods(WildView::Id id, const glm::dvec4* planes, const glm::dvec3& from, double limit, double ppr);
    void cullWoods(CommandEncoder& enc, WildView::Id id);
    void drawWoods(RenderPassEncoder& pass, WildView::Id id);
    // ---- grass, flowers, ferns and pebbles around the eye
    struct StrewLayer {
        glm::vec4 a, b;
        glm::uvec4 grid{}; // first group, groups per row, past last group, radius in cells
    };
    struct StrewData {
        glm::uvec4 caps;
        glm::vec4 lens;
        StrewLayer layers[10];
    };
    static constexpr uint32_t nearBlades = 90000, farBlades = 200000, strewCap = 9000, strewTotal = 160000;
    vector<Kind> herbKinds;
    vector<string> herbNames;
    vector<array<array<uint32_t, 3>, 3>> herbMeshes;
    Buffer herbKindBuffer, strewPlants, strewCalls, strewShown, bladeBuffer, bladeIndices, strewInfo, tally;
    BindGroupLayout strewLayout, bladeLayout;
    BindGroup strewGroup, bladeGroup, herbGroup;
    ComputePipeline strewPipeline, closePipeline;
    Twin grassNear, grassFar, gritMain;
    void initScatter();
    int herbId(const string& name) const;
    void strew(CommandEncoder& enc, double ppr, bool split);
    void drawScatter(RenderPassEncoder& pass);
    double lens = 1400;
    bool fresh = false; // close shadows drawn anew in this frame
    glm::dmat4 close{1};
    glm::dvec3 lit{1e9};
    // What belongs to the player who is not being drawn.
    struct Aside {
        Texture map;
        BindGroup frame;
        bool fresh = false;
        glm::dmat4 close{1};
        glm::dvec3 lit{1e9};
        Skyline horizon;
    } aside;
    int viewer = 0, stagger = 0;
    void turnTo(int which);
    // ---- mountain lakes
    Twin lakeMain, seaMain, seaDistance, lakeDistance;
    Buffer roadCells, roadLine;
    array<vector<glm::vec2>, rangeLevels> farBounds;
    Buffer lakeBuffer;
    uint32_t lakeCount = 0;
    BindGroup lakeGroup;
    void initLakes(const Json& survey, const Json& scene);
    void drawLakes(RenderPassEncoder& pass);
    // ---- buildings, crosses, arches and waterfalls
    struct Chunk {
        uint32_t first, count;
        glm::dvec3 centre;
        double radius, reach;
        int32_t base = 0; // of its corners
    };
    Buffer siteFrames; // where each chunk of the buildings lies and how large it is: its corners are measured from there
    vector<Chunk> sites, falls;
    Buffer holeBuffer, chipBuffer, chipVertices, chipIndices;
    BindGroup chipGroup;
    Twin chipMain;
    RenderPipeline chipNear;
    static constexpr int chipShapes = 7;
    array<uint32_t, chipShapes> chipFirst{}, chipCount{}, chipBase{}, chipRun{}, chipStart{};
    void initChips(const BindGroupLayout& textures);
    void drawChips(RenderPassEncoder& pass, WildView::Id id);
    // All site indices are local uint16. Keep the GPU pages small on
    // adapters with a 256 MiB maximum buffer, irrespective of map size.
    static constexpr uint32_t sitePage = 1u << 23;
    vector<Buffer> siteVertices;
    Buffer siteIndices, fallVertices, fallIndices, mistBuffer;
    uint32_t mistCount = 0;
    BindGroup siteGroup;
    Twin siteMain, fallMain, mistMain;
    RenderPipeline siteCube, siteDepth, siteNear;
    void initSites();
    bool shows(const Chunk& c, WildView::Id id, double scale) const;
    void drawSites(RenderPassEncoder& pass, WildView::Id id);
    void drawFalls(RenderPassEncoder& pass);
    void bind(RenderPassEncoder& pass, WildView::Id id);
    enum Reach { All, Close, Distant };
    void drawGround(RenderPassEncoder& pass, WildView::Id id, Reach part = All);

};
} // namespace coast
