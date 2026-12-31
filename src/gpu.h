#pragma once
#include <windows.h>
#include <dawn/webgpu_cpp.h>
#include <json.hpp>
#include <glm/glm.hpp>
#include <glm/gtc/type_ptr.hpp>
#include <fstream>
#include <iostream>
#include <unordered_map>
#include <map>
#include <set>
#include <array>
#include <atomic>
#include <vector>
#include <string>
#include <stdexcept>
#include <functional>
#include <memory>

using Json = nlohmann::json;
using namespace std;
namespace gpu = wgpu;
struct Assets {
    Json db;
    vector<char> bytes;
    Assets();
    template <class T> const T* data(const Json& range) const {
        size_t start = range[0], length = range[1];
        if (start > bytes.size() || length > bytes.size() - start)
            throw runtime_error("Incomplete world.bin");
        return reinterpret_cast<const T*>(bytes.data() + start);
    }
};

struct Uniform {
    struct Field {
        string key;
        int offset, count;
        const float* input = nullptr;
        bool model = false;
    };
    vector<Field> fields;
    size_t offset = 0, bytes = 0;
};
struct Draw {
    int object = 0, pipe = 0, index = 0;
    bool shortIndex = false, player = false;
    vector<int> groups, vertices, uniforms;
    uint32_t args[5] = {0, 1, 1};
};
struct Pass {
    string stage;
    bool compute = false;
    bool world = false; // the picture itself: the land, the cars and all that stands on it
    gpu::RenderPassColorAttachment color;
    gpu::RenderPassDepthStencilAttachment depth;
    uint32_t scissor[4]{};
    vector<Draw> draws;
    int target = 0;
};
// Depth runs from one at the lens to zero at the horizon. Floating point is finest around zero,
// so surfaces a hand apart stay apart from the bonnet to the far mountains.
inline gpu::CompareFunction inFront(gpu::TextureFormat depth) {
    return depth == gpu::TextureFormat::Depth24Plus ? gpu::CompareFunction::GreaterEqual : gpu::CompareFunction::LessEqual;
}
namespace coast { class Upscaler; }
class PipelineBatch;
struct Renderer {
    // How many samples a pixel of the world has: four, or one when an upscaler gathers them over time.
    inline static int samples = 4;
    inline static bool checked = true; // set before the renderer is made: let Dawn test every command
    function<bool(const glm::dvec3&, const glm::dvec3&)> hidden; // is a box behind the hills? asked for the ground, when set
    inline static atomic_int errors = 0; // what Dawn has complained about since the last check
    gpu::Instance instance;
    gpu::Device device;
    bool openCard(); // see card.cpp; true if passes can be timed
    gpu::Queue queue;
    vector<gpu::Texture> textures;
    vector<gpu::TextureView> views;
    vector<gpu::Buffer> buffers;
    vector<gpu::BindGroup> groups;
    vector<gpu::RenderPipeline> pipelines;
    vector<char> solid; // pipelines that write depth
    vector<gpu::ComputePipeline> kernels;
    vector<Uniform> params;
    // 256-byte aligned constant records referenced by static bind groups.
    gpu::Buffer frameConstants;
    vector<float> constants;
    static constexpr size_t pageBytes = 16384;
    vector<uint8_t> dirty;
    float* record(const Uniform& u) { return constants.data()+u.offset/4; }
    void change(const Uniform& u) {
        dirty[u.offset/pageBytes]=1;
        dirty[(u.offset+u.bytes-1)/pageBytes]=1;
    }
    void uploadConstants();
    vector<Pass> passes;
    gpu::Texture behind;
    gpu::TextureView backdrop;
    gpu::RenderPipeline blendCar;
    gpu::BindGroup background;
    void prepareRecovery(const gpu::Texture& scene);
    int width, height, output, air[2], foam[2], cubeMap = -1; // width and height of what is drawn
    int pictureW=0, pictureH=0; // of what comes out: larger when an upscaler works in between
    int baseWidth=0,baseHeight=0,mode=0;
    // The upscaler stands between the lit world and the lens: glow, film and blur follow at the full size.
    shared_ptr<coast::Upscaler> gatherer;
    int method = 0;       // Upscaler::Kind that was asked for
    bool gathers = false; // and one is really at work
    int lit = -1;         // the texture with the world as it is lit, before the lens
    int seen = -1, seenDepth = -1; // the world as it was drawn, with the distance in its alpha
    size_t afterLight = 0, lastPass = 0; // the first pass that reads `lit`, and the one that finishes the picture
    gpu::Texture developed;              // `lit` at the full size, blurred by the shutter
    // Pipelines of the world with one sample, made when they are first needed.
    vector<gpu::RenderPipeline> single;
    vector<char> many;
    function<void(gpu::RenderPipeline&, int, int, PipelineBatch*)> assemble;
    const gpu::RenderPipeline& pipeline(int id);
    gpu::RenderPipeline clearFilm; // the finishing pass without its smoothing of edges, which an upscaler has done already
    int film = -1;
    // How fine the drawn things should be, as the height of a picture: between what is drawn and what is shown.
    double fineness() const { return gathers ? sqrt(double(height) * pictureH) : height; }
    double share=1.; // of the size asked for that is really drawn; the display enlarges the rest
    double shape=16./9.; // width to height of the whole picture; it follows the window
    struct ScreenGroup {
        int id;
        gpu::BindGroupLayout layout;
        vector<gpu::BindGroupEntry> entries;
        vector<pair<int,int>> refs;
    };
    struct Attachment { int pass,color,resolve,depth; };
    vector<pair<int,gpu::TextureDescriptor>> targets;
    struct TargetView { int id,texture; gpu::TextureViewDescriptor desc; };
    vector<TargetView> targetViews;
    vector<ScreenGroup> screenGroups;
    vector<Attachment> attachments;
    void resizeTargets(int requested);
    // Two players: every target is half as high, and each view is copied into its half of the whole picture.
    bool halves = false;
    gpu::Texture whole;
    const gpu::Texture& picture() const { return whole ? whole : textures[output]; }
    int tall() const { return halves ? pictureH * 2 : pictureH; }
    // Draws issued at the start of a world pass, before the recorded ones.
    function<void(gpu::RenderPassEncoder&)> opening;
    // Draws that must blend over everything, at the end of a world pass. While the car is faded in,
    // the pass runs twice: (true, false) for the world and (true, true) for the car alone.
    function<void(gpu::RenderPassEncoder&, bool, bool)> closing;
    // Optional pass after the opaque scene has been resolved for refraction.
    function<void(gpu::RenderPassEncoder&)> glazing;
    unordered_map<const Pass*, int> depthIds;
    gpu::Texture depthTexture(const Pass& p) const { return textures[depthIds.at(&p)]; }
    // Only active while the main thread is constructing the first scene.
    function<void(double)> progress;
    void loading(double fraction) const { if (progress) progress(fraction); }
    Renderer(const Assets& a, function<void(double)> notify = {});
    void check();
    void run(gpu::CommandEncoder& enc, const Pass& p, const function<bool(const Draw&)>& visible = {},
             double transparency = 0, const vector<const Draw*>* additional = nullptr,
             const glm::dvec4* planes = nullptr);
    void submit(gpu::CommandEncoder& enc, const function<void()>& beforeSubmit = {});
    void save(const string& filename);
    vector<uint8_t> pixels(int& width, int& height, gpu::Texture source = {}); // packed rows, four bytes a pixel
    void init(const function<void(double)>& progress = {});
};
// A pipeline of the world: one for four samples a pixel and one for a single sample. The second kind is made when
// it is first asked for, so whoever never uses an upscaler never waits for it.
class Twin {
    function<gpu::RenderPipeline(int)> make;
    mutable gpu::RenderPipeline kept[2];

public:
    Twin() = default;
    gpu::RenderPipeline& prepare(function<gpu::RenderPipeline(int)> how) {
        make = move(how);
        return kept[Renderer::samples == 1];
    }
    Twin(function<gpu::RenderPipeline(int)> how) : make(move(how)) { get(); }
    const gpu::RenderPipeline& get() const {
        auto& p = kept[Renderer::samples == 1];
        if (!p) p = make(Renderer::samples);
        return p;
    }
    operator const gpu::RenderPipeline&() const { return get(); }
};
