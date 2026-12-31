#include "crowd.h"
#include <fstream>
namespace coast {
using namespace gpu;
using glm::quat;
using glm::vec3;
using glm::vec4;
namespace {
enum { Pelvis, Chest, Head, ArmL, ArmR, ForeL, ForeR, ThighL, ThighR, ShinL, ShinR, FootL, FootR };
constexpr int parent[] = {0, Pelvis, Chest, Chest, Chest, ArmL, ArmR, Pelvis, Pelvis, ThighL, ThighR, ShinL, ShinR};
constexpr uint32_t stride = 256;
constexpr float turnOf = 6.2831853f;
struct Views {
    glm::mat4 view;
    vec4 eye, misc;
};
float chance(uint32_t& s) {
    s = s * 1664525u + 1013904223u;
    uint32_t x = s ^ s >> 15;
    x = x * 0x2c1b3c6du ^ (x * 0x2c1b3c6du) >> 12;
    return float(x >> 8) / 16777216.f;
}
float ease(float a, float b, float x) {
    x = glm::clamp((x - a) / (b - a), 0.f, 1.f);
    return x * x * (3 - 2 * x);
}
quat around(vec3 axis, float a) { return glm::angleAxis(a, axis); }
// Left, over to the right side, back: the three turns of a trunk.
quat trunk(vec3 a) { return around({0, 1, 0}, a.x) * around({1, 0, 0}, a.y) * around({0, 0, 1}, a.z); }
glm::mat3 frameOf(vec3 along, vec3 ahead) {
    const vec3 u = normalize(along);
    vec3 f = ahead - u * dot(ahead, u);
    const float l = length(f);
    f = l > 1e-4f ? f / l : normalize(cross(u, abs(u.y) < .9f ? vec3(0, 1, 0) : vec3(1, 0, 0)));
    return {u, f, cross(u, f)};
}
quat between(vec3 restAlong, vec3 restAhead, vec3 along, vec3 ahead) { return glm::quat_cast(frameOf(along, ahead) * transpose(frameOf(restAlong, restAhead))); }
quat mirrored(quat q) { return quat(q.w, -q.x, -q.y, q.z); }
constexpr vec3 flip{1, 1, -1};
vec3 linear(int hex) {
    auto one = [](int c) { return pow(c / 255.f, 2.2f); };
    return {one(hex >> 16 & 255), one(hex >> 8 & 255), one(hex & 255)};
}
template <size_t N> vec3 pick(const int (&list)[N], uint32_t& s) { return linear(list[min(size_t(chance(s) * N), N - 1)]); }
// Linen and cotton of a summer by the sea.
const int shirts[] = {0xf1ede2, 0xf1ede2, 0xdfe6ea, 0x24507e, 0x9cc2d6, 0xc4483a, 0xe3b33f, 0x3e6b58, 0xe08a6d, 0x20242c, 0x6f8fae, 0xcfc4a4, 0x7d2f3a};
const int dresses[] = {0xf3efe6, 0xd9543f, 0x2c6d8f, 0xf0c04a, 0x2f4a74, 0x7fae9a, 0xe58c72, 0x4c7a4a, 0xb8456a, 0x22262e};
const int trousers[] = {0x2c3a54, 0x3d4e6a, 0xc9b994, 0xe6dfcf, 0x4d5340, 0x23262c, 0x7c8ca0, 0x8c7656};
const int swims[] = {0x16365f, 0xc22f35, 0x0f7f7c, 0x17191f, 0xe9b52c, 0x2d8c56, 0x2b62b5, 0x8a2a5c, 0xe8622c};
const int seconds[] = {0xf4f0e6, 0xf4f0e6, 0xf4f0e6, 0x1c3557, 0xe6b43c, 0xc9443a};
const int works[] = {0x5c7494, 0x5c7494, 0x46607f, 0xa07848, 0x7d7f63, 0xcabfa4};
const int shoes[] = {0xeeeae0, 0xeeeae0, 0x2d3038, 0x8a6644, 0x34507a, 0xb8493c};
} // namespace

void Crowd::join(Kind kind, double phase, double size, V at) {
    Look l;
    uint32_t s = uint32_t(int64_t(phase * 100003.) + int64_t(at.x * 131.) * 7919 + int64_t(at.z * 131.) * 104729) ^ 0x5bd1e995u;
    for (int i = 0; i < 4; ++i) chance(s);
    const bool woman = chance(s) < .5f, bare = kind == Bather || kind == Sunbed;
    l.seed = chance(s) * 100.f;
    l.figure = bare ? (woman ? 5 : 4) : kind == Farmer ? (chance(s) < .7f ? 1 : 3) : woman ? (chance(s) < .55f ? 2 : 3) : (chance(s) < .55f ? 0 : 1);
    const bool her = l.figure == 2 || l.figure == 3 || l.figure == 5;
    // Pale guests, brown locals, and everything between.
    const float tan = pow(chance(s), 1.35f);
    const vec3 skin = glm::mix(glm::mix(vec3(.560f, .372f, .276f), vec3(.390f, .228f, .148f), min(1.f, tan * 1.6f)), vec3(.135f, .069f, .042f), max(0.f, tan * 2.4f - 1.4f));
    const float old = chance(s);
    vec3 hair = glm::mix(vec3(.016f, .0095f, .006f), vec3(.115f, .058f, .024f), pow(chance(s), 1.6f));
    if (tan < .3f && chance(s) < .45f) hair = glm::mix(vec3(.30f, .185f, .080f), vec3(.21f, .075f, .024f), chance(s) * chance(s));
    const float grey = old > .80f ? .45f + .55f * chance(s) : 0.f;
    hair = glm::mix(hair, vec3(.46f, .45f, .43f), grey);
    l.hair = her ? (chance(s) < .5f ? 2 : chance(s) < .74f ? 3 : 1) : chance(s) < .62f ? 0 : 1;
    if (kind == Farmer) l.hair = 4;
    else if (kind != Sunbed && chance(s) < (bare ? .22f : .17f)) l.hair = chance(s) < .5f ? 4 : 5;
    l.glasses = chance(s) < (kind == Sunbed ? .62f : kind == Farmer ? 0.f : .36f);
    const float beard = her ? 0.f : max(0.f, chance(s) * 1.7f - .7f);
    vec3 top = pick(shirts, s), second = pick(seconds, s), bottom = pick(trousers, s);
    float pattern = 0.f, lower = 0.f;
    const float p = chance(s);
    if (l.figure == 0) pattern = p < .24f ? 1.f : p < .32f ? 5.f : 0.f;
    if (l.figure == 1) pattern = p < .22f ? 2.f : p < .40f ? 4.f : p < .52f ? 3.f : 0.f;
    if (l.figure == 3) pattern = p < .30f ? 1.f : 0.f;
    if (l.figure == 2) top = pick(dresses, s), pattern = p < .34f ? 3.f : p < .46f ? 1.f : p < .56f ? 2.f : p < .66f ? 5.f : 0.f;
    if (l.figure == 5) top = pick(swims, s), second = linear(0xf4f0e6), pattern = p < .20f ? 1.f : p < .36f ? 3.f : p < .5f ? 5.f : 0.f;
    if (l.figure == 4) bottom = pick(swims, s), second = linear(0xf4f0e6), lower = p < .22f ? 2.f : p < .42f ? 3.f : p < .62f ? 6.f : 0.f;
    if (kind == Farmer) top = pick(works, s), bottom = chance(s) < .5f ? linear(0x4b4a3e) : linear(0x39455a), pattern = l.figure == 1 && p < .4f ? 4.f : 0.f, second = top * 1.7f + .04f;
    // Second colours have to be seen.
    if (length(second - top) < .25f && l.figure != 4) second = dot(top, vec3(.33f)) > .3f ? linear(0x24507e) : linear(0xf1ede2);
    l.skin = vec4(skin, beard), l.hairs = vec4(hair, grey), l.top = vec4(top, pattern), l.trim = vec4(second, chance(s) < .7f ? .66f : .06f), l.bottom = vec4(bottom, lower);
    l.shoe = vec4(her ? glm::mix(vec3(.16f, .075f, .035f), vec3(.50f, .42f, .30f), chance(s)) : pick(shoes, s), 0.f);
    l.hat = l.hair == 5 ? vec4(pick(shirts, s), 1.f) : vec4(glm::mix(vec3(.56f, .42f, .21f), vec3(.66f, .57f, .38f), chance(s)), 0.f);
    l.umbrella = kind == Townsfolk && l.hair < 4 && chance(s) < .8f;
    if (l.umbrella) {
        const int cloths[] = {0x1f3a5f, 0xb8342f, 0x23262c, 0xe3b33f, 0x2f6f66, 0x7a2f4a, 0xe9e3d3};
        l.hat = vec4(pick(cloths, s), chance(s) < .35f ? 1.f : 0.f);
    }
    l.size = float(size) * (.975f + .05f * chance(s));
    l.stout = max(0.f, pow(chance(s), 2.2f) * (her ? .013f : .020f) - .004f);
    if (l.figure == 0 && chance(s) < .3f) l.stout += .010f;
    l.habit = int(chance(s) * 6.f), l.side = chance(s) < .8f;
    l.phone = kind == Townsfolk ? l.habit == 2 : kind == Sunbed ? chance(s) < .2f : false;
    if (l.phone) l.side = 1;
    l.hardy = kind == Farmer ? .55f : bare ? .35f : 1.f + .5f * chance(s);
    if (!bare && kind != Farmer && chance(s) < .45f) l.hardy = .62f;
    looks.push_back(l);
    acts.emplace_back();
    for (auto& m : minds) m.emplace_back();
}

void Crowd::step(double t, double dt, bool cut) {
    clock = t;
    dt = clip(dt, 0., .1);
    tick = cut ? 1. : dt;
    auto& all = minds[mind];
    for (size_t i = 0; i < acts.size(); ++i) {
        const auto& a = acts[i];
        auto& m = all[i];
        const V moved = a.at - m.at;
        const double gone = hypot(moved.x, moved.z);
        if (cut || !m.ready || gone > 2.5) {
            const bool ready = m.ready && !cut;
            m = {a.at, a.head, looks[i].seed * .37 + t * a.pace / (.62 + .52 * a.pace), a.pace, a.pace > .1 ? 1. : 0., 0., a.notice, 0., -1., ready ? m.gone : -1., ready ? m.dry : 0., 0., 0.f, true};
        } else if (dt > 0.) {
            m.at = a.at;
            const double travel=min(gone,dt*6.5);
            m.speed += (travel / dt - m.speed) * min(1., dt * 12.);
            if (a.pace > 0. && !a.startled) m.speed = a.pace;
            m.stride += travel / (looks[i].size * clip(.62 + .52 * m.speed, .74, 2.05));
            m.gait += (smooth(.10, .42, m.speed) - m.gait) * min(1., dt * 8.);
            const double rate=a.startled?12.:7.;
            m.head += clip(angle(a.head - m.head) * (1.-exp(-dt*(a.startled?18.:5.))),-dt*rate,dt*rate);
            m.fright += ((a.startled ? 1. : 0.) - m.fright) * min(1., dt * (a.startled ? 14. : 1.2));
            m.notice += (a.notice - m.notice) * min(1., dt * 3.);
            // A wave as the car comes by, not a salute for as long as it stands there.
            if (a.greet < .1) m.hail = -1.;
            else if (m.hail < 0. && a.greet > .5) m.hail = 0.;
            if (m.hail >= 0.) m.hail += dt;
            const double after = m.hail - looks[i].seed * .028;
            m.greet += ((after > 0. && after < 2.1 + looks[i].seed * .011 ? 1. : 0.) - m.greet) * min(1., dt * 5.);
        }
        m.dry += ((wet > .30 && looks[i].umbrella && !a.lying ? 1. : 0.) - m.dry) * (cut ? 1. : min(1., dt * 4.));
        const double want = clip(angle(a.gaze - m.head), -1.25, 1.25) * m.notice * (abs(angle(a.gaze - m.head)) < 2.5 ? 1. : 0.);
        m.yaw += float((want - m.yaw) * (dt > 0. && !cut ? min(1., dt * 5.) : 1.));
    }
}

Crowd::Pose Crowd::mix(const Pose& a, const Pose& b, float k) {
    if (k <= 0.f) return a;
    if (k >= 1.f) return b;
    Pose o;
    o.hip = glm::mix(a.hip, b.hip, k), o.pelvis = glm::mix(a.pelvis, b.pelvis, k), o.chest = glm::mix(a.chest, b.chest, k), o.head = glm::mix(a.head, b.head, k);
    for (int i = 0; i < 2; ++i) {
        auto &l = a.leg[i], &m = b.leg[i];
        o.leg[i] = {glm::mix(l.foot, m.foot, k), glm::mix(l.yaw, m.yaw, k), glm::mix(l.pitch, m.pitch, k), glm::mix(l.out, m.out, k)};
        auto &c = a.arm[i], &d = b.arm[i];
        o.arm[i] = {glm::mix(normalize(c.upper), normalize(d.upper), k), glm::mix(normalize(c.fore), normalize(d.fore), k), glm::mix(c.thumb, d.thumb, k)};
        o.curl[i] = glm::mix(a.curl[i], b.curl[i], k);
    }
    return o;
}
// The two bones of the right arm that bring the wrist to a place on a body at rest.
Crowd::Arm Crowd::reach(const Figure& f, vec3 wrist, vec3 elbow, vec3 thumb) const {
    const vec3 s = f.joint[ArmR];
    const float a = length(f.joint[ForeR] - s), b = length(f.wrist - f.joint[ForeR]);
    vec3 d = wrist - s;
    const float l = glm::clamp(length(d), abs(a - b) + .02f, (a + b) * .998f);
    d = normalize(d);
    const float x = (a * a + l * l - b * b) / (2 * l), y = sqrt(max(0.f, a * a - x * x));
    const vec3 out = normalize(elbow - d * dot(elbow, d)), e = d * x + out * y;
    return {e, d * l - e, thumb};
}

Crowd::Pose Crowd::walking(const Look& l, const Act&, const Mind& m, double) const {
    const auto& f = figures[l.figure];
    const float v = float(m.speed) / l.size, run = ease(1.9f, 3.2f, v), beta = glm::mix(.62f, .42f, run);
    const float D = glm::clamp(.62f + .52f * v, .74f, 2.05f), leg = f.joint[ThighR].y / .925f;
    const float phase = float(m.stride - floor(m.stride));
    Pose p;
    const float c = cos(turnOf * phase), s = sin(turnOf * phase), twice = cos(2 * turnOf * (phase - .06f)), lively = min(1.f, .45f + .5f * v);
    p.hip = {.01f + .05f * run, -.020f - .012f * v - .02f * run - .015f * lively * twice, .018f * sin(turnOf * (phase - .06f))};
    p.pelvis = {.10f * c * lively, .040f * sin(turnOf * (phase - .06f)) * lively, -.03f - .09f * run};
    p.chest = {-.13f * c * lively, -.022f * s * lively, -.035f - .15f * run};
    p.head = {m.yaw, 0.f, .02f};
    for (int i = 0; i < 2; ++i) { // the right foot comes down at 0, the left one half a stride later
        float q = phase + (i ? 0.f : .5f);
        q -= floor(q);
        auto& o = p.leg[i];
        const float span = D * beta, front = span * .44f;
        float x, tilt, lift = 0.f;
        if (q < beta) {
            x = front - D * q;
            tilt = .24f * (1 - ease(0.f, .10f, q)) - (.80f + .2f * run) * pow(ease(beta * .58f, beta * 1.04f, q), 1.3f);
        } else {
            const float u = (q - beta) / (1 - beta), u2 = u * u, u3 = u2 * u, k = -D * (1 - beta) * .55f;
            x = (2 * u3 - 3 * u2 + 1) * (front - span) + (u3 - 2 * u2 + u) * k + (3 * u2 - 2 * u3) * front + (u3 - u2) * k;
            tilt = glm::mix(-.80f - .2f * run, .24f, ease(.04f, .82f, u));
            lift = (.032f + .13f * run) * sin(3.14159f * pow(u, .8f));
        }
        // The heel or the ball stays where it is while the foot tips over it.
        const vec3 rest = f.joint[FootR];
        const float ball = tilt < 0 ? .115f : -.045f, h = rest.y, ct = cos(tilt), st = sin(tilt);
        const vec3 a(rest.x - ball, h, 0);
        o.foot = {x + ball + a.x * ct - a.y * st + .02f, a.x * st + a.y * ct + lift, rest.z * glm::mix(.86f, .55f, run)};
        o.pitch = tilt;
        o.yaw = i ? -.10f : .10f;
        o.foot.x *= leg;
    }
    for (int i = 0; i < 2; ++i) { // against the legs
        const float w = (i ? -c : c) * lively, swing = w * glm::mix(.40f, .85f, run) + .03f, bend = glm::mix(.24f + .20f * max(0.f, w), 1.45f + .2f * w, run);
        auto& a = p.arm[i];
        a.upper = {sin(swing), -cos(swing), .12f + (l.stout > .01f ? .05f : 0.f)};
        a.fore = {sin(swing + bend), -cos(swing + bend), .05f - .05f * max(0.f, w)};
        a.thumb = {cos(swing + bend), sin(swing + bend), -.25f};
        p.curl[i] = .55f + 2.4f * run;
    }
    if (l.phone && run < .5f) {
        p.arm[1] = reach(f, {.235f, f.joint[Chest].y + .165f, .075f}, {-.35f, -.9f, .5f}, {.05f, .35f, 1.f});
        p.head = {m.yaw * float(m.notice), 0.f, -.42f * (1.f - float(m.notice))};
    }
    return p;
}

Crowd::Pose Crowd::standing(const Look& l, const Act&, const Mind& m, double t) const {
    const auto& f = figures[l.figure];
    const float T = float(fmod(t, 4096.)) + l.seed * 7.f, up = f.joint[Chest].y;
    auto slow = [&](float rate, float shift) { return sin(T * rate + shift) + .5f * sin(T * rate * 2.3f + shift * 1.7f); };
    // The weight goes from one leg to the other now and then.
    const float over = ease(-.45f, .45f, slow(.11f, l.seed)) * 2.f - 1.f, much = .55f + .45f * float(l.habit % 3) * .5f;
    const float breath = sin(T * 1.35f);
    Pose p;
    p.hip = {.004f * slow(.4f, 1.f), -.012f - .012f * abs(over) * much, .036f * over * much};
    p.pelvis = {.05f * over + .03f * slow(.17f, 2.f), -.085f * over * much, -.02f};
    p.chest = {.06f * slow(.21f, 4.f) - .04f * over, .060f * over * much + .006f * slow(.7f, 1.f), .015f + .010f * breath};
    p.head = {.30f * ease(-.2f, .9f, slow(.16f, l.seed * 2.f)) - .30f * ease(-.2f, .9f, slow(.13f, l.seed * 3.f)), .035f * slow(.23f, 5.f), .03f * slow(.31f, 6.f)};
    for (int i = 0; i < 2; ++i) {
        const float side = i ? 1.f : -1.f, free = max(0.f, -over * side) * much, z = f.joint[FootR].z;
        const bool ahead = (l.habit & 1) == i;
        p.leg[i] = {{f.joint[FootR].x + (ahead ? .055f : -.035f), f.joint[FootR].y + .012f * free, z * 1.22f + .012f}, -side * (.20f + .10f * (ahead ? 1.f : 0.f)), -.05f * free, .10f + .22f * free};
        const float drift = .05f * slow(.27f, 7.f + i);
        p.arm[i] = {{.03f + drift, -1.f, .13f + (l.stout > .01f ? .05f : 0.f) - .03f * over * side}, {.20f + drift, -1.f, .03f}, {1.f, .15f, -.45f}};
    }
    const int hand = l.side;
    switch (l.habit) {
    case 0: // a hand on the hip
    case 1: {
        const float on = l.habit ? ease(-.1f, .5f, slow(.07f, l.seed * 5.f)) : 1.f;
        const Arm hip = reach(f, {-.02f, f.joint[Pelvis].y + .085f, f.joint[ThighR].z + (f.woman ? .078f : .088f)}, {-.35f, -.1f, 1.f}, {-.75f, .55f, .2f});
        Pose q = p;
        q.arm[hand] = hip;
        if (l.habit == 0 && l.seed > 60.f) q.arm[1 - hand] = hip;
        p = mix(p, q, on);
        break;
    }
    case 2: // looking at the telephone, or shading the eyes
        if (l.phone) {
            p.arm[1] = reach(f, {.235f, up + .165f + .006f * breath, .070f}, {-.35f, -.9f, .5f}, {.05f, .35f, 1.f});
            p.arm[0] = l.seed > 50.f ? reach(f, {.16f, up + .10f, -.05f}, {-.3f, -.8f, .6f}, {.3f, .8f, .2f}) : p.arm[0];
            p.head = {.05f * slow(.2f, 3.f), 0.f, -.44f};
        } else {
            const float on = ease(.1f, .7f, slow(.09f, l.seed * 3.f));
            Pose q = p;
            q.arm[hand] = reach(f, {.115f, f.eyes.y + .010f, .165f}, {.15f, .05f, 1.f}, {-1.f, .15f, 0.f});
            q.head = {p.head.x * .5f, 0.f, .06f};
            p = mix(p, q, on);
        }
        break;
    case 3: // telling something with both hands
    case 4: {
        const float talk = ease(-.35f, .35f, slow(.19f, l.seed * 4.f));
        Pose q = p;
        for (int i = 0; i < 2; ++i) {
            const float a = sin(T * 2.1f + i * 1.3f) * .5f + sin(T * 3.4f + i * 2.f + l.seed) * .5f, b = sin(T * 2.7f + i * 2.2f + l.seed);
            if (l.habit == 4 && i != hand) continue;
            q.arm[i] = reach(f, {.225f + .035f * a, up + .055f + .060f * b, .150f + .045f * a}, {-.5f, -1.f, .55f}, {.25f, 1.f, .35f + .3f * b});
        }
        q.head.z += .035f * sin(T * 2.3f), q.chest.x += .04f * sin(T * 1.1f);
        p = mix(p, q, talk);
        break;
    }
    default: // the hands together behind the back
        for (int i = 0; i < 2; ++i) p.arm[i] = reach(f, {-.150f - .01f * i, f.joint[Pelvis].y + .055f - .03f * i, .020f}, {-.7f, -.1f, 1.f}, {.1f, -.3f, -1.f});
        p.chest.z += .03f;
    }
    const float care = float(m.notice);
    p.head = glm::mix(p.head, vec3(m.yaw, 0.f, .02f), max(care, min(1.f, abs(m.yaw) * 2.f)));
    p.chest.x += m.yaw * .28f;
    if (m.greet > .01) { // a wave with the whole forearm
        Pose q = p;
        const float w = sin(T * 7.5f) * .34f;
        q.arm[hand] = {{.25f, .42f + .10f * w, .90f}, {.12f, 1.f, .12f + w}, {.15f, .1f, -1.f}};
        q.chest.y -= (hand ? 1.f : -1.f) * .07f;
        p = mix(p, q, ease(.0f, 1.f, float(m.greet)));
    }
    if (m.fright > .01) { // both hands up before the chest, a step back
        Pose q = p;
        for (int i = 0; i < 2; ++i) q.arm[i] = reach(f, {.20f, up + .21f, .17f}, {-.3f, -.8f, .8f}, {-.1f, .6f, -1.f});
        q.chest.z += .10f, q.hip.y -= .03f, q.hip.x -= .02f;
        p = mix(p, q, float(m.fright) * .85f);
    }
    return p;
}

// What a car that comes too fast makes of them.
Crowd::Pose Crowd::daring(Pose p, const Look& l, const Act& a, const Mind& m, double t) const {
    const auto& f = figures[l.figure];
    const float up = f.joint[Chest].y, hip = f.joint[Pelvis].y, z = f.joint[FootR].z, leg = f.joint[ThighR].y - f.joint[FootR].y, T = float(fmod(t, 4096.)) + l.seed * 7.f;
    if (a.lean > .01) { // the shoulders and one sole against the wall, the arms folded
        Pose q = p;
        q.hip = {-.06f, -.045f, 0.f}, q.pelvis = {.03f * sin(T * .2f), 0.f, .10f}, q.chest = {.04f * sin(T * .17f), 0.f, .13f + .008f * sin(T * 1.3f)};
        const int raised = l.side;
        q.leg[raised] = {{-.17f, .34f, z * 1.1f}, 0.f, -.95f, .20f}, q.leg[1 - raised] = {{.16f, f.joint[FootR].y, z * 1.05f}, raised ? .12f : -.12f, 0.f, .05f};
        if (l.habit % 3 != 2) {
            q.arm[0] = reach(f, {.165f, up + .075f, -.085f}, {-.15f, -.9f, 1.f}, {.2f, 1.f, 0.f}), q.arm[1] = reach(f, {.185f, up + .045f, -.075f}, {-.15f, -.9f, 1.f}, {.2f, 1.f, 0.f});
        } else for (int i = 0; i < 2; ++i) q.arm[i] = reach(f, {.02f, hip - .02f, f.joint[ThighR].z + .06f}, {-.6f, -.1f, .8f}, {.6f, .3f, -.3f});
        q.head = {m.yaw, 0.f, .02f + .02f * sin(T * .3f)};
        p = mix(p, q, float(a.lean));
    }
    if (a.sit > .01) { // on a chair or a bench: the thighs level, the feet under the knees or one leg over the other, a cup in the hand now and then
        Pose q = p;
        const float seat = .47f / l.size, sip = l.habit % 2 ? ease(.55f, .95f, sin(T * .31f + l.seed)) : 0.f, talk = ease(-.1f, .6f, sin(T * .13f + l.seed * 3.f));
        q.hip = {-.03f, seat + .085f - hip, 0.f}, q.pelvis = {0.f, 0.f, .16f}, q.chest = {.05f * sin(T * .19f), .02f * sin(T * .23f), .06f - .10f * talk + .008f * sin(T * 1.3f)}, q.head = {m.yaw * .6f + .30f * sin(T * .17f + l.seed), 0.f, .02f - .10f * sip};
        for (int i = 0; i < 2; ++i) {
            const bool over = l.habit % 3 == 1 && i == l.side;
            q.leg[i] = over ? Leg{{.50f, .26f, -z * .35f}, 0.f, .25f, .1f} : Leg{{.40f + .06f * i, f.joint[FootR].y, z * 1.35f}, i ? .12f : -.12f, 0.f, .15f};
            q.arm[i] = reach(f, {.29f, seat + .20f, .115f}, {-.5f, -.5f, .8f}, {.3f, 1.f, -.2f});
        }
        if (sip > .01f) q.arm[l.side] = reach(f, glm::mix(vec3(.38f, seat + .34f, .10f), vec3(.17f, f.eyes.y + q.hip.y - .13f, .04f), sip), {-.2f, -.9f, .8f}, {.1f, 1.f, .1f}), q.curl[l.side] = 1.5f;
        else if (talk > .3f) q.arm[l.side] = reach(f, {.33f + .03f * sin(T * 2.4f), seat + .42f + .06f * sin(T * 3.1f), .16f}, {-.4f, -1.f, .6f}, {.25f, 1.f, .4f});
        p = mix(p, q, float(a.sit));
    }
    if (a.mend > .01) { // leaning in over an engine, both hands busy
        Pose q = p;
        const float w = sin(T * 5.2f), u = sin(T * .41f + l.seed);
        q.hip = {-.12f, -.05f, .02f * u}, q.pelvis = {.05f * u, 0.f, -.34f}, q.chest = {.12f * u, 0.f, -.52f}, q.head = {.15f * u, 0.f, -.35f};
        q.leg[0].foot.x += .16f, q.leg[1].foot.x -= .12f;
        for (int i = 0; i < 2; ++i) q.arm[i] = reach(f, {.40f + (i == l.side ? .05f * w : 0.f), up - .10f + (i == l.side ? .02f * w : 0.f), .12f}, {-.5f, .2f, 1.f}, {.5f, .6f, -.4f}), q.curl[i] = 2.2f;
        p = mix(p, q, float(a.mend));
    }
    if (a.wall > .01) { // flat against it, the arms spread, holding their breath
        Pose q = p;
        q.hip = {-.07f, -.01f, 0.f}, q.pelvis = {0.f, 0.f, .05f}, q.chest = {0.f, 0.f, .12f}, q.head = {m.yaw, 0.f, .10f};
        for (int i = 0; i < 2; ++i) q.leg[i] = {{-.02f, f.joint[FootR].y + .02f, z * .9f}, i ? -.5f : .5f, -.10f, .3f}, q.arm[i] = {{-.12f, -.62f, .78f}, {-.06f, .15f, 1.f}, {0.f, 1.f, 0.f}}, q.curl[i] = .05f;
        p = mix(p, q, float(a.wall));
    }
    if (a.cross > .01) { // a fist shaken after it, or a hand on the heart
        Pose q = p;
        const int hand = l.side;
        if (a.temper > .38) {
            const float w = sin(T * 13.f);
            q.arm[hand] = {{.55f, .10f + .05f * w, .55f}, {.35f + .28f * w, 1.f, -.05f}, {-.2f, .2f, -1.f}}, q.curl[hand] = 3.6f;
            q.arm[1 - hand] = reach(f, {-.02f, hip + .085f, f.joint[ThighR].z + .085f}, {-.35f, -.1f, 1.f}, {-.75f, .55f, .2f});
            q.chest = {(hand ? -.2f : .2f), 0.f, -.12f + .03f * w}, q.head = {m.yaw, .03f * w, .06f};
        } else {
            q.arm[hand] = reach(f, {.150f, up + .14f, -.02f}, {-.2f, -.9f, .7f}, {.1f, .9f, .3f});
            q.arm[1 - hand] = reach(f, {.20f, hip - .42f, .16f}, {-.4f, .2f, .9f}, {.4f, .6f, -.3f});
            q.chest.z = -.30f + .05f * sin(T * 5.f), q.hip = {-.06f, -.07f, 0.f}, q.head = {m.yaw * .5f, 0.f, -.15f};
        }
        p = mix(p, q, float(a.cross));
    }
    if (a.guard>.01) {
        // Keep the feet in the gait cycle through an evasive step. Protect
        // the face without pitching the spine down into the pavement.
        Pose q=p;
        const float hurry=ease(1.f,4.5f,float(m.speed)),lead=l.side?1.f:-1.f;
        q.hip.y-=.075f-.04f*hurry;
        q.pelvis.z-=.08f;
        q.chest.z-=.14f;
        q.chest.x+=lead*.09f;
        q.head={glm::clamp(m.yaw,-.85f,.85f),-.04f*lead,.06f};
        for (int i=0;i<2;++i) {
            const bool high=i==l.side;
            q.arm[i]=reach(f,{.24f,up+(high?.25f:.12f),.21f},
                           {-.15f,-.77f,.56f},{.15f,.6f,-.7f});
            q.curl[i]=.3f;
        }
        p=mix(p,q,float(a.guard)*(1.f-.42f*hurry));
    }
    return p;
}

// On a sunbed, the feet along +x. Its back rest comes up at 43 degrees behind the hips.
Crowd::Pose Crowd::lying(const Look& l, double t) const {
    const auto& f = figures[l.figure];
    const float T = float(fmod(t, 4096.)) + l.seed * 7.f, breath = sin(T * 1.1f), bed = -.02f;
    Pose p;
    p.pelvis = {0.f, 0.f, 1.10f};
    p.chest = {.03f * sin(l.seed), 0.f, .82f - .012f * breath};
    p.head = {(l.seed > 50.f ? .40f : -.30f) * ease(-.3f, .6f, sin(T * .07f + l.seed)), 0.f, .56f};
    p.hip = {-.425f, bed + .118f - f.joint[Pelvis].y, 0.f};
    const int way = l.phone ? 3 : int(l.seed * 7.3f) % 3, tall = int(l.seed * 3.1f) % 2;
    const float leg = f.joint[ThighR].y - f.joint[FootR].y, z = f.joint[FootR].z;
    for (int i = 0; i < 2; ++i) {
        // Stretched out with the toes up, or one knee drawn up and the sole on the bed.
        const float sway = .015f * sin(T * .23f + i * 2.f);
        const Leg flat{{p.hip.x + leg * .985f, bed + .058f, z * 1.25f + sway}, i ? -.25f : .25f, 1.36f, .25f};
        const Leg bent{{p.hip.x + leg * .60f, bed + f.joint[FootR].y, z * 1.10f + sway}, 0.f, 0.f, .12f};
        p.leg[i] = way == 3 || (way != 2 && i == tall) ? bent : flat;
        p.arm[i] = reach(f, {.135f, f.joint[Pelvis].y + .085f, .085f}, {-.6f, -.1f, 1.f}, {.1f, 1.f, -.2f}); // a hand on the belly
    }
    auto behind = [&](int i) { p.arm[i] = reach(f, {-.125f, f.eyes.y + .010f, .060f}, {.10f, .45f, 1.f}, {-.2f, -1.f, .1f}); };
    if (way == 0) behind(1 - tall);
    if (way == 1) p.arm[tall] = {{-.12f, -1.f, .34f}, {.10f, -1.f, .12f}, {.4f, .1f, -1.f}};
    if (way == 2) behind(0), behind(1);
    if (l.phone) p.arm[1] = reach(f, {.30f, f.joint[Chest].y + .26f, .07f}, {-.2f, -.9f, .6f}, {.05f, .35f, 1.f}), p.head = {0.f, 0.f, .40f};
    return p;
}

void Crowd::set(const Look& l, const Pose& p, Guest& g) const {
    const auto& f = figures[l.figure];
    const auto& J = f.joint;
    auto put = [&](int bone, quat q, vec3 at) { g.bone[bone * 2] = vec4(q.x, q.y, q.z, q.w), g.bone[bone * 2 + 1] = vec4(at, 0.f); };
    const vec3 root = J[Pelvis] + p.hip;
    const quat pelvis = trunk(p.pelvis), chest = trunk(p.chest);
    const vec3 waist = root + pelvis * (J[Chest] - J[Pelvis]), neck = waist + chest * (J[Head] - J[Chest]);
    put(Pelvis, pelvis, root), put(Chest, chest, waist), put(Head, trunk(p.head), neck);
    for (int i = 0; i < 2; ++i) {
        // Both sides are worked out as the right one; the left is its picture in the mirror.
        const vec3 side = i ? vec3(1.f) : flip;
        auto out = [&](int right, quat q, vec3 at) { put(right - 1 + i, i ? q : mirrored(q), at * side); };
        const quat hips = i ? pelvis : mirrored(pelvis), trunkQ = i ? chest : mirrored(chest);
        const vec3 at = root * side + hips * (J[ThighR] - J[Pelvis]);
        const auto& leg = p.leg[i];
        const vec3 thigh = J[ShinR] - J[ThighR], shin = J[FootR] - J[ShinR];
        const float a = length(thigh), b = length(shin);
        vec3 d = leg.foot - at;
        const float dist = glm::clamp(length(d), abs(a - b) + .02f, (a + b) * .9995f);
        d = normalize(d);
        const float yaw = i ? leg.yaw : -leg.yaw;
        vec3 pole = vec3(cos(yaw * .6f), 0.f, leg.out - sin(yaw * .6f));
        if (abs(d.y) < .7f) pole = vec3(.25f, 1.f, leg.out); // lying: the knee goes up
        pole = normalize(pole - d * dot(pole, d));
        const float x = (a * a + dist * dist - b * b) / (2 * dist), y = sqrt(max(0.f, a * a - x * x));
        const vec3 knee = at + d * x + pole * y, foot = at + d * dist, front(1, 0, 0);
        const quat upper = between(thigh, front, knee - at, pole), lower = between(shin, front, foot - knee, pole);
        out(ThighR, upper, at), out(ShinR, lower, knee), out(FootR, around({0, 1, 0}, yaw) * around({0, 0, 1}, leg.pitch), foot);
        const auto& arm = p.arm[i];
        const vec3 shoulder = waist * side + trunkQ * (J[ArmR] - J[Chest]), up = normalize(arm.upper), fore = normalize(arm.fore);
        const vec3 armRest = J[ForeR] - J[ArmR], foreRest = f.wrist - J[ForeR];
        vec3 bend = fore - up * dot(fore, up);
        bend = bend + normalize(arm.thumb - up * dot(arm.thumb, up) + vec3(1e-4f)) * .12f * max(0.f, 1.f - length(bend) * 3.f);
        const quat ua = trunkQ * between(armRest, front, up, bend), fa = trunkQ * between(foreRest, front, fore, arm.thumb);
        const vec3 elbow = shoulder + ua * armRest;
        out(ArmR, ua, shoulder), out(ForeR, fa, elbow);
    }
}

void Crowd::gather(vector<Batch>& out, const vector<pair<uint32_t, uint32_t>>& who, bool sun) {
    out.clear();
    vector<uint32_t> perMesh[(Figures + Trims) * Levels];
    for (auto [seat, level] : who) {
        const auto& l = looks[shown[seat]];
        perMesh[l.figure * Levels + level].push_back(seat);
        perMesh[(Figures + l.hair) * Levels + level].push_back(seat);
        if (minds[mind][shown[seat]].dry > .5) perMesh[(Figures + (figures[l.figure].woman ? 10 : 9)) * Levels + level].push_back(seat);
        if (sun) continue;
        if (l.glasses && level < 3 && max(wet, dark) < .5) perMesh[(Figures + 6) * Levels + level].push_back(seat);
        if (l.phone && level < 2 && minds[mind][shown[seat]].dry < .5) perMesh[(Figures + (figures[l.figure].woman ? 8 : 7)) * Levels + level].push_back(seat);
    }
    for (uint32_t i = 0; i < size(perMesh); ++i)
        if (!perMesh[i].empty()) {
            out.push_back({i, uint32_t(order.size()), uint32_t(perMesh[i].size())});
            order.insert(order.end(), perMesh[i].begin(), perMesh[i].end());
        }
}

Crowd::Pose Crowd::poseFor(const Look& l, const Act& a, const Mind& m) const {
    const float gait = float(m.gait);
    Pose pose = a.lying ? lying(l, clock) : gait >= .999f ? walking(l, a, m, clock) : gait <= .001f ? standing(l, a, m, clock) : mix(standing(l, a, m, clock), walking(l, a, m, clock), gait);
    const double dared = a.guard + a.wall + a.lean + a.cross + a.sit + a.mend;
    if (dared > .01) pose = daring(pose, l, a, m, clock);
    if (m.dry > .01 && a.guard < .01) {
        const auto& f = figures[l.figure];
        Pose held = pose;
        // The fist goes round the grip that halk.py draws; the wrist follows from the way the forearm comes in.
        const vec3 grip(.215f, f.joint[Chest].y + .160f, .150f);
        const vec3 stick = normalize(vec3(.10f, f.top + .24f, .06f) - grip);
        const float hand = f.woman ? .90f : 1.f;
        vec3 wrist = grip - vec3(.08f, 0.f, -.02f) * hand;
        for (int i = 0; i < 4; ++i) {
            held.arm[1] = reach(f, wrist, {-.45f, -1.f, .35f}, stick);
            const vec3 u = normalize(held.arm[1].fore), up = normalize(stick - u * dot(stick, u));
            wrist = grip - u * (.083f * hand) + cross(u, up) * (.0205f * hand);
        }
        held.curl[1] = 3.9f;
        pose = mix(pose, held, float(m.dry));
    }
    return pose;
}

// Measure the same skinned pose as the renderer, also for off-camera tests.
double Crowd::torsoRise(size_t i) const {
    const auto& l = looks.at(i);
    Guest g{};
    set(l, poseFor(l, acts[i], minds[mind][i]), g);
    return (g.bone[Head*2+1].y - g.bone[Pelvis*2+1].y) * l.size;
}

void Crowd::prepare(const glm::dmat4& vp, V eye, double height, V car, V sun) {
    shown.clear(), guests.clear(), order.clear();
    const auto clipT = transpose(vp);
    glm::dvec4 planes[] = {clipT[3] + clipT[0], clipT[3] - clipT[0], clipT[3] + clipT[1], clipT[3] - clipT[1], clipT[2]};
    for (auto& row : planes) row /= length(V(row));
    vector<pair<uint32_t, uint32_t>> seen, lit;
    vector<uint32_t> ground;
    const double high = max(.12, sun.y), throwOf = min(7., 1.8 * hypot(sun.x, sun.z) / high);
    for (uint32_t i = 0; i < acts.size(); ++i) {
        const auto& a = acts[i];
        if (a.away) continue; // indoors
        const V middle = a.at + V(0, a.lying ? .3 : .9, 0);
        const double d = max(.5, length(middle - eye)), tall = height * 1.8 / d;
        const bool close = max(abs(a.at.x - car.x), abs(a.at.z - car.z)) < 17. && abs(a.at.y - car.y) < 12. && sun.y > .01;
        bool inside = tall > 3.2, near_ = inside;
        for (const auto& row : planes) {
            const double k = dot(V(row), middle) + row.w;
            inside &= k > -1.25, near_ &= k > -1.25 - throwOf;
        }
        const auto& l = looks[i];
        auto& m = minds[mind][i];
        // Rain and night send the bathers home, but nobody vanishes under the player's eyes.
        const bool home = max(wet, dark) > l.hardy;
        if (m.gone < 0. || (home != (m.gone >= 1.) && (!inside || d > 140.))) m.gone = home;
        // Whoever comes right before the lens steps out of the picture, all of them at once.
        const double by = hypot(a.at.x - eye.x, a.at.z - eye.z);
        const bool veiled = (by < (m.veil > .5 ? 1.55 : 1.25)) && eye.y < a.at.y + 2.4 && eye.y > a.at.y - .5;
        m.veil = clip(m.veil + (veiled ? tick : -tick) * 5.);
        if (m.gone >= 1. || (!inside && !close && !near_)) continue;
        inside &= m.veil < 1.;
        const uint32_t seat = uint32_t(shown.size());
        const uint32_t level = tall > 175. ? 0 : tall > 62. ? 1 : tall > 21. ? 2 : 3;
        shown.push_back(i);
        auto& g = guests.emplace_back();
        const Pose pose = poseFor(l, a, m);
        set(l, pose, g);
        g.at = vec4(vec3(a.at - eye), l.size);
        g.turn = vec4(cos(m.head), sin(m.head), l.stout, l.seed);
        g.skin = l.skin, g.hairs = l.hairs, g.top = l.top, g.trim = l.trim, g.bottom = l.bottom, g.shoe = l.shoe, g.hat = l.hat;
        g.more = vec4(float(l.figure), float(max(1. - smooth(3.2, 5.5, tall), m.veil)), pose.curl[1], float(l.hair));
        g.shoe.w = pose.curl[0];
        if (inside) seen.push_back({seat, level});
        if (close) lit.push_back({seat, min(3u, max(1u, level))});
        if (!a.lying && near_ && tall > 7.) ground.push_back(seat);
    }
    gather(scene, seen, false);
    gather(sunward, lit, true);
    shadeFirst = uint32_t(order.size()), shades = uint32_t(ground.size());
    order.insert(order.end(), ground.begin(), ground.end());
    stand = eye;
    if (order.empty()) return; // nobody to draw, and perhaps no buffer yet
    if (guests.size() > room) {
        room = guests.size() * 3 / 2 + 32;
        BufferDescriptor d{};
        d.size = room * sizeof(Guest), d.usage = BufferUsage::Storage | BufferUsage::CopyDst;
        people = r.device.CreateBuffer(&d);
        bind();
    }
    if (order.size() > seats) {
        seats = order.size() * 3 / 2 + 64;
        BufferDescriptor d{};
        d.size = seats * 4, d.usage = BufferUsage::Vertex | BufferUsage::CopyDst;
        slots = r.device.CreateBuffer(&d);
    }
    r.queue.WriteBuffer(people, 0, guests.data(), guests.size() * sizeof(Guest));
    r.queue.WriteBuffer(slots, 0, order.data(), order.size() * 4);
    const Views v{glm::mat4(vp * glm::translate(glm::dmat4(1.), eye)), vec4(vec3(eye), 1.f), vec4(vec3(sun), 0.f)};
    r.queue.WriteBuffer(views, 0, &v, sizeof v);
}
void Crowd::draw(RenderPassEncoder& pass, const vector<Batch>& list) {
    pass.SetVertexBuffer(0, points);
    pass.SetVertexBuffer(1, slots);
    pass.SetIndexBuffer(indices, IndexFormat::Uint16);
    for (const auto& b : list) {
        const auto& m = meshes[b.mesh];
        pass.DrawIndexed(m.count, b.count, m.first, int(m.base), b.first);
    }
}
void Crowd::solid(RenderPassEncoder& pass) {
    if (scene.empty()) return;
    const uint32_t offset = 0;
    pass.SetPipeline(solidPipe);
    wild.bindFrame(pass, WildView::Main);
    pass.SetBindGroup(1, group, 1, &offset);
    draw(pass, scene);
}
void Crowd::shade(RenderPassEncoder& pass) {
    if (!shades) return;
    const uint32_t offset = 0;
    pass.SetPipeline(shadePipe);
    wild.bindFrame(pass, WildView::Main);
    pass.SetBindGroup(1, group, 1, &offset);
    pass.SetVertexBuffer(0, slots);
    pass.Draw(6, shades, 0, shadeFirst);
}
void Crowd::shadow(RenderPassEncoder& pass, const glm::dmat4& vp) {
    if (sunward.empty()) return;
    // Everybody stands relative to the eye, so the light looks from there too.
    const Views v{glm::mat4(vp * glm::translate(glm::dmat4(1.), stand)), vec4(vec3(stand), 1.f), vec4(0.f)};
    r.queue.WriteBuffer(views, stride, &v, sizeof v);
    const uint32_t offset = stride;
    pass.SetPipeline(shadowPipe);
    wild.bindFrame(pass, WildView::Main, true);
    pass.SetBindGroup(1, group, 1, &offset);
    draw(pass, sunward);
}

Crowd::Crowd(Renderer& renderer, Wild& w) : r(renderer), wild(w) {
    ifstream in("data/halk.bin", ios::binary);
    vector<char> data((istreambuf_iterator<char>(in)), {});
    uint32_t head[8]{};
    if (data.size() > sizeof head) memcpy(head, data.data(), sizeof head);
    if (head[0] != 0x4b4c4148 || head[1] != 1 || head[2] != Figures || head[3] != Trims || head[4] != Levels) throw runtime_error("Cannot read data/halk.bin");
    const char* p = data.data() + sizeof head;
    const vec4* rows = reinterpret_cast<const vec4*>(p);
    for (int i = 0; i < Figures; ++i, rows += 16) {
        auto& f = figures[i];
        for (int j = 0; j < Bones; ++j) f.joint[j] = vec3(rows[j]);
        f.eyes = vec3(rows[13]), f.scale = rows[13].w, f.wrist = vec3(rows[14]), f.top = rows[14].w, f.hand = vec3(rows[15]), f.woman = rows[15].w > .5f;
    }
    const char* ranges = p + Figures * 256;
    meshes.resize((Figures + Trims) * Levels);
    memcpy(meshes.data(), ranges, meshes.size() * sizeof(Range));
    const char* verts = ranges + meshes.size() * sizeof(Range);
    const size_t vertexBytes = head[5] * sizeof(Vertex), indexBytes = head[6] * 2;
    if (size_t(verts - data.data()) + vertexBytes + indexBytes > data.size()) throw runtime_error("data/halk.bin is cut short");
    auto make = [&](const void* bytes, size_t size, BufferUsage usage) {
        BufferDescriptor d{};
        d.size = (size + 3) / 4 * 4, d.usage = usage | BufferUsage::CopyDst;
        auto b = r.device.CreateBuffer(&d);
        if (bytes) r.queue.WriteBuffer(b, 0, bytes, size);
        return b;
    };
    points = make(verts, vertexBytes, BufferUsage::Vertex);
    indices = make(verts + vertexBytes, indexBytes, BufferUsage::Index);
    table = make(p, Figures * 256, BufferUsage::Storage);
    views = make(nullptr, stride * 2, BufferUsage::Uniform);
    room = 64;
    people = make(nullptr, room * sizeof(Guest), BufferUsage::Storage);

    BindGroupLayoutEntry e[3]{};
    e[0].visibility = ShaderStage::Vertex | ShaderStage::Fragment;
    e[0].buffer.type = BufferBindingType::Uniform, e[0].buffer.hasDynamicOffset = true, e[0].buffer.minBindingSize = sizeof(Views);
    e[1].binding = 1, e[1].visibility = ShaderStage::Vertex | ShaderStage::Fragment, e[1].buffer.type = BufferBindingType::ReadOnlyStorage;
    e[2].binding = 2, e[2].visibility = ShaderStage::Vertex | ShaderStage::Fragment, e[2].buffer.type = BufferBindingType::ReadOnlyStorage;
    BindGroupLayoutDescriptor ld{};
    ld.entryCount = 3, ld.entries = e;
    layout = r.device.CreateBindGroupLayout(&ld);
    bind();

    static const VertexAttribute at[] = {{nullptr, VertexFormat::Snorm16x4, 0, 0}, {nullptr, VertexFormat::Snorm8x4, 8, 1}, {nullptr, VertexFormat::Uint8x4, 12, 2}};
    static const VertexAttribute seat[] = {{nullptr, VertexFormat::Uint32, 0, 3}};
    VertexBufferLayout vb[2]{};
    vb[0].arrayStride = sizeof(Vertex), vb[0].attributeCount = 3, vb[0].attributes = at;
    vb[1].arrayStride = 4, vb[1].stepMode = VertexStepMode::Instance, vb[1].attributeCount = 1, vb[1].attributes = seat;
    BindGroupLayout full[2]{wild.frame(), layout};
    PipelineLayoutDescriptor pd{};
    pd.bindGroupLayoutCount = 2, pd.bindGroupLayouts = full;
    const auto pl = r.device.CreatePipelineLayout(&pd);
    const auto code = wild.code({"sky", "frame", "light", "crowd"});
    auto pipe = [device = r.device, pl, code, one = vb[0], two = vb[1]](const char* vertex, const char* fragment, int samples, TextureFormat colour, TextureFormat depth, bool blob, ColorWriteMask mask, int bias) {
        const VertexBufferLayout vb[] = {one, two};
        RenderPipelineDescriptor d{};
        d.layout = pl;
        d.vertex.module = code, d.vertex.entryPoint = vertex, d.vertex.bufferCount = blob ? 1 : 2, d.vertex.buffers = blob ? vb + 1 : vb;
        d.primitive.topology = PrimitiveTopology::TriangleList;
        DepthStencilState z{};
        z.format = depth, z.depthWriteEnabled = !blob, z.depthCompare = inFront(depth);
        z.depthBias = bias, z.depthBiasSlopeScale = bias > 0 ? 1.6f : 0.f;
        d.depthStencil = &z;
        d.multisample.count = samples;
        ColorTargetState t{};
        t.format = colour, t.writeMask = mask;
        BlendState b{};
        b.color.srcFactor = BlendFactor::Zero, b.color.dstFactor = BlendFactor::OneMinusSrcAlpha;
        b.alpha.srcFactor = BlendFactor::Zero, b.alpha.dstFactor = BlendFactor::One;
        if (blob) t.blend = &b;
        FragmentState f{};
        f.module = code, f.entryPoint = fragment, f.targetCount = 1, f.targets = &t;
        d.fragment = &f;
        return device.CreateRenderPipeline(&d);
    };
    const auto wide = TextureFormat::RGBA16Float;
    solidPipe = Twin([pipe, wide](int samples) { return pipe("vsCrowd", "fsCrowd", samples, wide, TextureFormat::Depth24Plus, false, ColorWriteMask::All, 0); });
    shadePipe = Twin([pipe, wide](int samples) { return pipe("vsShade", "fsShade", samples, wide, TextureFormat::Depth24Plus, true, ColorWriteMask::All, 0); });
    for (const auto& pass : r.passes)
        if (pass.stage == "shadow") {
            shadowPipe = pipe("vsCrowd", "fsNothing", 1, r.textures[pass.target].GetFormat(), r.depthTexture(pass).GetFormat(), false, ColorWriteMask::None, 2);
            break;
        }
    r.check();
}
Crowd::~Crowd() = default;
void Crowd::bind() {
    BindGroupEntry g[3]{};
    g[0].buffer = views, g[0].size = sizeof(Views);
    g[1].binding = 1, g[1].buffer = people;
    g[2].binding = 2, g[2].buffer = table;
    BindGroupDescriptor gd{};
    gd.layout = layout, gd.entryCount = 3, gd.entries = g;
    group = r.device.CreateBindGroup(&gd);
}
} // namespace coast
