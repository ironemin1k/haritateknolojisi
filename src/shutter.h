#pragma once
#include "gpu.h"
#include "numbers.h"
#include "wreck.h"

// What stands between the drawing and the film while an upscaler is at work: it is told how everything moved,
// and the blur of the open shutter, which wants the full size, comes after it.
namespace coast {
class Shutter {
public:
    explicit Shutter(Renderer& r) : r(r) {}
    struct Look {
        M view{1}, proj{1}, last{1}; // without the shift; last: view and projection of the picture before
        V eye{0};
        glm::vec2 lens{1.f}, shift{0.f}; // half the view at one metre; pixels right and down
        float exposure = 1.f, open = 0.f;
        M wake{1};           // into a box on the road under and behind the car
        float stirred = 0.f; // how fast the light changes there
        glm::mat4 own{1}, ownLast{1}, palA{0}, palB{0}; // the car that is driven and two beside it, see Scene::render
    };
    void begin(const Look& l, int viewer);
    // Something that went its own way: a box in its own axes, where it stands and where it stood.
    void moved(const M& now, const M& before, V low, V high, bool detail=false);
    void vehicle(const M& now, const M& before, V low, V high, int id, const Wreck* w, bool same);
    void gather(gpu::CommandEncoder& enc);  // into the textures of the upscaler
    void develop(gpu::CommandEncoder& enc); // from its result into Renderer::developed

private:
    struct Mover {
        glm::mat4 inside, back;
        glm::vec4 rect, fold{};
    };
    struct Surface { int id; V low, high; Wreck::Grid grid; };
    struct Flow { glm::mat4 sample; Wreck::Grid delta; };
    vector<Surface> history[2], prior;
    vector<Flow> flows;
    int seat = 0;
    static constexpr size_t most = 64;
    Renderer& r;
    Look look;
    M clip{1};
    vector<pair<double, Mover>> movers;
    gpu::RenderPipeline gatherPipe, developPipe;
    gpu::Buffer viewBuffer, moverBuffer, shutterBuffer, flowBuffer;
    gpu::Sampler soft;
    gpu::BindGroup gatherGroup, developGroup;
    gpu::Texture boundTo; // the groups are for these targets
    void make();
};
} // namespace coast
