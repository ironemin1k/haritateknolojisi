#pragma once
#include <glm/glm.hpp>
#include <array>
#include <cstdint>
#include <vector>
#include <memory>

namespace coast {
struct Frame;
struct Casting;
struct Articulation;
struct Wake;
// Local coordinates are metres on the pane or the horizontal body plane.
// Volume is proportional to the cube of a drop's radius in millimetres.
struct RainFilm {
    static constexpr int width = 1536, height = 3584;
    static constexpr int hz = 90, capacity = 12288;
    // Windshield, deck, back, left and right. Boundaries in dew.wgsl.
    static constexpr int boundary[6] = {0,640,2048,2560,3072,3584};
    struct Panel {
        float half, high;
        int first=0, pitch=0, rows=0;
    };
    std::array<Panel,5> panels{};
    struct Bead {
        glm::vec2 at, velocity;
        float volume, pin, trail;
        int panel;
        // Recomputed once after evaporation, reused by the next step and the renderer.
        float mm = 0.f;
        float radius() const { return mm>0.f ? mm : cbrtf(volume); }
    };
    struct Blade { glm::vec2 pivot; float reach, angle; };
    struct Layout {
        glm::vec4 glass{}; // half width, sill height, rise, wiper phase
        glm::vec4 shell{}; // frontmost x, total length, half width, live film
        glm::vec4 blade[2]{}; // pivot, reach, angle in pane metres
    } layout;
    std::vector<Bead> drops;
    struct Splat { glm::vec4 point, shape; };
    std::vector<Splat> splats;
    static_assert(capacity<32767);
    std::vector<int16_t> bins, links;
    std::array<float,5> due{};
    std::array<Blade,2> blades{};
    std::shared_ptr<const Articulation> tracks;
    Blade rubber(int index,float stroke) const;
    double last = -1.;
    float oldPhase = 0.f, rain = 0.f;
    int64_t tick = 0;
    int recipe = -1;
    uint32_t rng = 1;
    unsigned merges = 0, swept = 0, drained = 0;
    struct Parcel {
        glm::vec3 at, velocity;
        float age, radius;
    };
    std::vector<Parcel> spray;
    std::array<float,6> thrown{};
    glm::vec3 nose{}, sill{};
    glm::dvec3 origin{};
    unsigned placement=0, glassLandings=0, bonnetLandings=0;
    void splash(const Frame&,const Wake&,glm::vec3 originShift);
    bool update(const Frame&, const Casting&, double shelter,const Wake* wake=nullptr,
                std::shared_ptr<const Articulation> active={});
    void mount(std::shared_ptr<const Articulation> active);
    void fit(const Casting&);
    void step(float phase, glm::vec2 wind, glm::vec2 grade);
    void join();
    void paint();
    float random();
};
} // namespace coast
