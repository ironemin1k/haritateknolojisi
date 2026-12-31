#pragma once
#include "game.h"
#include "wild.h"
#include <glm/gtc/quaternion.hpp>

// The people of the island. tools/halk.py draws the figures, this gives each of them a face, clothes and a way
// to move. Scene::life says where everybody is and what they are up to; the walk comes from the way they really go.
namespace coast {
class Crowd {
public:
    Crowd(Renderer& r, Wild& wild);
    ~Crowd();
    enum Kind { Townsfolk, Bather, Sunbed, Farmer };
    void join(Kind kind, double phase, double size, V at); // in the order of Scene::people
    struct Act {
        V at{0};
        double head = 0.;               // the way they face
        double gaze = 0., notice = 0.;  // where the car is, and how much they care
        double greet = 0.;              // 0 to 1: would like to wave
        double pace = 0.;               // m/s of a walk that never stops, for the first frame after a cut
        bool lying = false, startled = false;
        double guard = 0., wall = 0., lean = 0., cross = 0., temper = 0.;
        double sit = 0., mend = 0.; // on a chair, bent over an engine
        bool away = false;          // indoors
    };
    vector<Act> acts; // one for everybody
    void turnTo(int view) { mind = view; } // two players see two crowds that look at two cars
    void step(double t, double dt, bool cut);
    void weather(double rain, double night) { wet = rain, dark = night; } // who stays out
    // Once per view, before anything is drawn. height: pixels per metre at one metre.
    void prepare(const glm::dmat4& vp, V eye, double height, V car, V sun);
    void solid(gpu::RenderPassEncoder& pass);
    void shade(gpu::RenderPassEncoder& pass); // what they keep the sun from, beyond the shadow map around the car
    void shadow(gpu::RenderPassEncoder& pass, const glm::dmat4& vp);
    int seen() const { return int(shown.size()); }
    double torsoRise(size_t i) const;

private:
    static constexpr int Bones = 13, Figures = 6, Trims = 11, Levels = 4;
    struct Vertex {
        int16_t p[4]; // from the joint, and how much it goes with the child bone
        int8_t n[4];
        uint8_t b[4]; // child bone, material, light in the folds, see crowd.wgsl
    };
    struct Look {
        int figure = 0, hair = 0;
        bool glasses = false, phone = false, umbrella = false;
        float size = 1.f, stout = 0.f, seed = 0.f;
        int habit = 0, side = 1; // a way of standing, a better hand
        float hardy = 1.f;       // stays out in the rain and at night: the lower the longer
        glm::vec4 skin, hairs, top, trim, bottom, shoe, hat; // w: beard, grey, pattern, vest, pattern, -, -
    };
    struct Guest { // as crowd.wgsl reads it
        glm::vec4 at, turn, skin, hairs, top, trim, bottom, shoe, hat, more;
        glm::vec4 bone[Bones * 2]; // turn, joint
    };
    struct Mind { // how they stood a frame ago
        V at{0};
        double head = 0., stride = 0., speed = 0., gait = 0., fright = 0., notice = 0., greet = 0.;
        double hail = -1., gone = -1., dry = 0.; // since when they have been waving; 1 at home; 1 under an umbrella
        double veil = 0.;              // 1 right before the lens
        float yaw = 0.f;
        bool ready = false;
    };
    struct Leg {
        glm::vec3 foot{0};
        float yaw = 0.f, pitch = 0.f, out = 0.f;
    };
    struct Arm {
        glm::vec3 upper{0, -1, 0}, fore{0, -1, 0}, thumb{1, 0, 0};
    };
    struct Pose {
        glm::vec3 hip{0}, pelvis{0}, chest{0}, head{0}; // turns: left, to the right side, back
        Leg leg[2];
        Arm arm[2];
        float curl[2]{.45f, .45f}; // the fingers: 0 flat, 4 round a stick
    };
    struct Figure {
        glm::vec3 joint[Bones]{}, eyes{0}, wrist{0}, hand{0};
        float scale = 1.f, top = 1.8f;
        bool woman = false;
    };
    struct Range {
        uint32_t first, count, base, points;
    };
    struct Batch {
        uint32_t mesh, first, count;
    };
    static Pose mix(const Pose& a, const Pose& b, float k);
    Arm reach(const Figure& f, glm::vec3 wrist, glm::vec3 elbow, glm::vec3 thumb) const;
    Pose standing(const Look& l, const Act& a, const Mind& m, double t) const;
    Pose walking(const Look& l, const Act& a, const Mind& m, double t) const;
    Pose lying(const Look& l, double t) const;
    Pose poseFor(const Look& l, const Act& a, const Mind& m) const;
    Pose daring(Pose p, const Look& l, const Act& a, const Mind& m, double t) const;
    void set(const Look& l, const Pose& p, Guest& g) const;
    void gather(vector<Batch>& out, const vector<pair<uint32_t, uint32_t>>& who, bool sun);
    void draw(gpu::RenderPassEncoder& pass, const vector<Batch>& list);

    Renderer& r;
    Wild& wild;
    Figure figures[Figures];
    vector<Range> meshes;
    vector<Look> looks;
    vector<Mind> minds[2];
    int mind = 0;
    double clock = 0., tick = 0., wet = 0., dark = 0.;
    vector<uint32_t> shown;
    vector<Guest> guests;
    vector<uint32_t> order;
    vector<Batch> scene, sunward;
    uint32_t shades = 0, shadeFirst = 0;
    V stand{0}; // the eye that all of them stand relative to
    size_t room = 0, seats = 0;
    gpu::Buffer points, indices, table, views, people, slots;
    gpu::BindGroupLayout layout;
    gpu::BindGroup group;
    Twin solidPipe, shadePipe;
    gpu::RenderPipeline shadowPipe;
    void bind();
};
} // namespace coast
