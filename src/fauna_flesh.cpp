// See fauna_flesh.h.
#include "fauna_flesh.h"
namespace coast::flesh {
namespace {
using glm::vec3, glm::vec4;
// ---- flesh: a rounded cone from a to b, flattened across the animal; `melt` is how softly it runs into the rest
struct Muscle { vec3 a; float ra; vec3 b; float rb; float flat = 1.f; int bone = Trunk, stuff = Coat; float melt = .03f; bool lone = false; };
float cone(const Muscle& m, vec3 p) {
    const float mid = (m.a.z + m.b.z) * .5f;
    p.z = mid + (p.z - mid) / m.flat;
    vec3 a = m.a, b = m.b;
    a.z = mid + (a.z - mid) / m.flat, b.z = mid + (b.z - mid) / m.flat;
    const vec3 ba = b - a, pa = p - a;
    const float l2 = dot(ba, ba), rr = m.ra - m.rb, a2 = l2 - rr * rr, il2 = 1.f / max(l2, 1e-9f), y = dot(pa, ba), z = y - l2;
    if (a2 <= 0.f) return (rr > 0.f ? length(pa) - m.ra : length(p - b) - m.rb) * min(1.f, m.flat);
    const vec3 q = pa * l2 - ba * y;
    const float x2 = dot(q, q), y2 = y * y * l2, z2 = z * z * l2, k = (rr > 0.f ? 1.f : rr < 0.f ? -1.f : 0.f) * rr * rr * x2;
    float d;
    if ((z > 0.f ? 1.f : -1.f) * a2 * z2 > k) d = sqrt(x2 + z2) * il2 - m.rb;
    else if ((y > 0.f ? 1.f : -1.f) * a2 * y2 < k) d = sqrt(x2 + y2) * il2 - m.ra;
    else d = (sqrt(x2 * a2 * il2) + y * rr) * il2 - m.ra;
    return d * min(1.f, m.flat);
}
float hash(int x, int y, int z) { uint32_t h = uint32_t(x) * 73856093u ^ uint32_t(y) * 19349663u ^ uint32_t(z) * 83492791u; h = (h ^ h >> 13) * 1274126177u; return float((h ^ h >> 16) & 0xffffff) / 16777215.f; }
float bumps(vec3 p) {
    const vec3 f = floor(p), t = p - f, u = t * t * (3.f - 2.f * t);
    const int x = int(f.x), y = int(f.y), z = int(f.z);
    const auto row = [&](int j, int k) { return glm::mix(hash(x, y + j, z + k), hash(x + 1, y + j, z + k), u.x); };
    return glm::mix(glm::mix(row(0, 0), row(1, 0), u.y), glm::mix(row(0, 1), row(1, 1), u.y), u.z);
}
struct Anatomy {
    vector<Muscle> parts;
    float wool = 0.f, curl = 20.f, least = 0.f; // height of the locks, how many to the metre; nothing thinner than this
    float sample(const vec3& p) const {
        const vec3 half(p.x, p.y, abs(p.z));
        float d = 1e3f;
        for (const auto& m : parts) {
            float e = cone(m, m.lone ? p : half) - least * (max(m.ra, m.rb) < least * 1.6f ? 1.f : 0.f);
            const float h = max(m.melt - abs(d - e), 0.f) / m.melt;
            d = min(d, e) - h * h * m.melt * .25f;
        }
        if (wool > 0.f && d < wool * 4.f && d > -wool * 4.f) {
            const float on = clamp((p.y - .16f) / .12f, 0.f, 1.f) * (p.x > .42f ? clamp((.50f - p.x) / .08f, 0.f, 1.f) : 1.f);
            d -= wool * on * (bumps(p * curl) + .5f * bumps(p * curl * 2.1f + 7.f) - .6f);
        }
        return d;
    }
    vec3 slope(const vec3& p, float e) const {
        const vec3 g(sample(p + vec3(e, 0, 0)) - sample(p - vec3(e, 0, 0)), sample(p + vec3(0, e, 0)) - sample(p - vec3(0, e, 0)), sample(p + vec3(0, 0, e)) - sample(p - vec3(0, 0, e)));
        return g / max(1e-8f, 2.f * e);
    }
};
/** One skin over all of it: a corner in every box the surface goes through, laid exactly onto the surface afterwards. */
void skin(const Anatomy& a, float step, Body& out) {
    vec3 lo(1e3f), hi(-1e3f);
    for (const auto& m : a.parts) for (const float s : {1.f, m.lone ? 1.f : -1.f}) for (const auto& [c, r] : {pair{m.a, m.ra}, pair{m.b, m.rb}}) { const vec3 q(c.x, c.y, c.z * s); lo = min(lo, q - r - step * 2.f), hi = max(hi, q + r + step * 2.f); }
    const glm::ivec3 n = glm::ivec3((hi - lo) / step) + 3;
    const auto id = [&](int x, int y, int z) { return (size_t(z) * n.y + y) * n.x + x; };
    vector<float> d(size_t(n.x) * n.y * n.z, 1.f);
    constexpr int B = 4;
    float melt = 0.f;
    for (const auto& m : a.parts) melt = max(melt, m.melt);
    // Whole blocks far from the skin are only asked once.
    for (int z = 0; z < n.z; z += B) for (int y = 0; y < n.y; y += B) for (int x = 0; x < n.x; x += B) {
        const float mid = a.sample(lo + vec3(x + B * .5f, y + B * .5f, z + B * .5f) * step), away = step * B * 1.9f + melt;
        for (int k = z; k < min(z + B, n.z); ++k) for (int j = y; j < min(y + B, n.y); ++j) for (int i = x; i < min(x + B, n.x); ++i) d[id(i, j, k)] = abs(mid) > away ? mid : a.sample(lo + vec3(i, j, k) * step);
    }
    vector<int> corner(d.size(), -1);
    for (int z = 0; z + 1 < n.z; ++z) for (int y = 0; y + 1 < n.y; ++y) for (int x = 0; x + 1 < n.x; ++x) {
        vec3 sum(0);
        int cuts = 0;
        for (int e = 0; e < 12; ++e) {
            const int axis = e / 4, u = e & 1, v = e >> 1 & 1;
            glm::ivec3 p(x, y, z), q;
            p[(axis + 1) % 3] += u, p[(axis + 2) % 3] += v, q = p, ++q[axis];
            const float A = d[id(p.x, p.y, p.z)], C = d[id(q.x, q.y, q.z)];
            if ((A < 0.f) == (C < 0.f)) continue;
            sum += glm::mix(vec3(p), vec3(q), A / (A - C)), ++cuts;
        }
        if (!cuts) continue;
        vec3 p = lo + sum / float(cuts) * step;
        vec3 g(0, 1, 0);
        for (int k = 0; k < 3; ++k) { g = a.slope(p, step * .3f); const vec3 move = g * (a.sample(p) / max(.2f, dot(g, g))); p -= move * min(1.f, step * .7f / max(1e-6f, length(move))); }
        // Whose flesh is it: the nearest bone, and the next one.
        const vec3 half(p.x, p.y, abs(p.z));
        float near_[Bones];
        fill(near_, near_ + Bones, 1e3f);
        float best = 1e3f;
        int stuff = Coat;
        for (const auto& m : a.parts) {
            const float e = cone(m, m.lone ? p : half);
            const int bone = m.bone >= LegFL && m.bone < Tail && p.z > 0.f ? m.bone + 1 : m.bone;
            near_[bone] = min(near_[bone], e);
            if (e < best) best = e, stuff = m.stuff;
        }
        int one = 0, two = 1;
        for (int k = 0; k < Bones; ++k) if (near_[k] < near_[one]) one = k;
        two = one ? 0 : 1;
        for (int k = 0; k < Bones; ++k) if (k != one && near_[k] < near_[two]) two = k;
        const float band = one >= ShinFL && one < Tail || two >= ShinFL && two < Tail ? .05f : .16f, w = clamp(.5f + .5f * (near_[two] - near_[one]) / band, .5f, 1.f);
        corner[id(x, y, z)] = int(out.corners.size());
        out.corners.push_back({vec4(p, w), vec4(normalize(g + vec3(1e-7f)), float(one + 16 * two + 256 * stuff))});
    }
    for (int z = 1; z + 1 < n.z; ++z) for (int y = 1; y + 1 < n.y; ++y) for (int x = 1; x + 1 < n.x; ++x) for (int axis = 0; axis < 3; ++axis) {
        glm::ivec3 p(x, y, z), q = p, u(0), v(0);
        ++q[axis], u[(axis + 1) % 3] = 1, v[(axis + 2) % 3] = 1;
        const float A = d[id(p.x, p.y, p.z)], C = d[id(q.x, q.y, q.z)];
        if ((A < 0.f) == (C < 0.f)) continue;
        const auto at = [&](glm::ivec3 k) { return corner[id(k.x, k.y, k.z)]; };
        const int c[4] = {at(p - u - v), at(p - v), at(p), at(p - u)};
        if (min({c[0], c[1], c[2], c[3]}) < 0) continue;
        for (const int k : A < 0.f ? array<int, 6>{0, 1, 2, 0, 2, 3} : array<int, 6>{0, 2, 1, 0, 3, 2}) out.order.push_back(uint32_t(c[k]));
    }
}
// ---- small hard things stand on their own: eyes, horns, ears, beaks, feathers
struct Ring { vec3 c; float up, wide; };
void tube(Body& b, const vector<Ring>& r, int bone, int stuff, int sides, vec3 side = {0, 0, 1}) {
    const float code = float(bone + 16 * bone + 256 * stuff);
    const int first = int(b.corners.size()), n = sides;
    for (size_t k = 0; k < r.size(); ++k) {
        const vec3 d = normalize(r[min(k + 1, r.size() - 1)].c - r[k ? k - 1 : 0].c + vec3(1e-6f)), s = normalize(side - d * dot(side, d)), u = cross(s, d);
        const float slant = k + 1 < r.size() ? (r[k].up - r[k + 1].up) / max(1e-5f, length(r[k + 1].c - r[k].c)) : (r[k - 1].up - r[k].up) / max(1e-5f, length(r[k].c - r[k - 1].c));
        for (int i = 0; i < n; ++i) { const float a = i * 6.2831853f / n; b.corners.push_back({vec4(r[k].c + s * (cos(a) * r[k].wide) + u * (sin(a) * r[k].up), 1.f), vec4(normalize(s * (cos(a) * r[k].up) + u * (sin(a) * r[k].wide) + d * slant * min(r[k].up, r[k].wide) + vec3(1e-7f)), code)}); }
    }
    for (size_t k = 0; k + 1 < r.size(); ++k) for (int i = 0; i < n; ++i) { const uint32_t p = first + int(k) * n + i, q = first + int(k) * n + (i + 1) % n; for (const uint32_t v : {p, p + n, q, q, p + n, q + n}) b.order.push_back(v); }
    for (const size_t k : {size_t(0), r.size() - 1}) {
        const uint32_t c = uint32_t(b.corners.size());
        b.corners.push_back({vec4(r[k].c, 1.f), vec4(normalize(r[k].c - r[k ? k - 1 : 1].c), code)});
        for (int i = 0; i < n; ++i) for (const uint32_t v : {c, uint32_t(first + int(k) * n + i), uint32_t(first + int(k) * n + (i + 1) % n)}) b.order.push_back(v);
    }
}
void ball(Body& b, vec3 c, float r, int bone, int stuff, int sides) { tube(b, {{c - vec3(r * .92f, 0, 0), r * .38f, r * .38f}, {c - vec3(r * .5f, 0, 0), r * .87f, r * .87f}, {c + vec3(r * .05f, 0, 0), r, r}, {c + vec3(r * .55f, 0, 0), r * .83f, r * .83f}, {c + vec3(r * .92f, 0, 0), r * .38f, r * .38f}}, bone, stuff, sides); }
void leaf(Body& b, const vec3 (&q)[4], vec3 n, int bone, int second, const float (&w)[4], int stuff) {
    const uint32_t f = uint32_t(b.corners.size());
    for (int k = 0; k < 4; ++k) b.corners.push_back({vec4(q[k], w[k]), vec4(n, float(bone + 16 * second + 256 * stuff))});
    for (const uint32_t k : {0u, 1u, 2u, 0u, 2u, 3u}) b.order.push_back(f + k);
}
// ---- measures in metres: axis of the trunk over the shoulder and the hip, half depths of chest, belly and rump, half width; neck and its
// rise, throat; head, brow, how far it hangs; bone of the leg, hoof, height of the knee as a share of the elbow's; tail, ear
struct Build { float len, front, back, chest, belly, rump, wide, neck, rise, throat, head, brow, hang, leg, hoof, tail, ear; };
constexpr Build builds[Fauna::Hen] = {{.52f, .505f, .515f, .195f, .205f, .185f, .180f, .20f, .62f, .088f, .235f, .068f, .72f, .024f, .027f, .20f, .105f},
                                      {.56f, .565f, .580f, .170f, .180f, .145f, .130f, .25f, .92f, .062f, .225f, .055f, .78f, .021f, .025f, .11f, .150f},
                                      {.74f, .860f, .880f, .235f, .245f, .210f, .175f, .43f, .72f, .098f, .440f, .088f, .86f, .034f, .037f, .46f, .250f},
                                      {1.16f, .980f, 1.010f, .355f, .390f, .315f, .285f, .42f, .30f, .150f, .480f, .118f, .80f, .050f, .056f, .82f, .180f},
                                      {.98f, 1.200f, 1.215f, .330f, .310f, .290f, .235f, .66f, .74f, .125f, .570f, .102f, .84f, .042f, .055f, .66f, .150f},
                                      {.58f, .600f, .625f, .148f, .146f, .142f, .100f, .33f, 1.06f, .050f, .215f, .049f, .66f, .0145f, .017f, .05f, .145f},
                                      {.41f, .430f, .440f, .118f, .098f, .098f, .080f, .165f, .88f, .055f, .205f, .054f, .22f, .018f, .023f, .30f, .085f},
                                      {.25f, .185f, .195f, .055f, .056f, .055f, .042f, .075f, .72f, .031f, .078f, .036f, .28f, .0095f, .0125f, .27f, .045f}};
Body beast(int kind, int level) {
    Body out;
    const auto& f = builds[kind];
    const bool wool = kind == Fauna::Sheep, paw = kind >= Fauna::Dog, horse = kind == Fauna::Horse, ass = kind == Fauna::Donkey, cow = kind == Fauna::Cow, cat = kind == Fauna::Cat;
    const float L = f.len, C = f.chest, R = f.rump, W = f.wide, e = C * .28f;
    Anatomy a;
    auto& m = a.parts;
    const auto lay = [&](vec3 p, float rp, vec3 q, float rq, float flat, int bone, int stuff, float melt) { m.push_back({p, rp, q, rq, flat, bone, stuff, melt}); };
    const vec3 S(L * .5f, f.front, 0), H(-L * .5f, f.back, 0);
    // ---- the trunk: ribs, belly, loins, croup, breast, withers
    lay(S + vec3(-C * .42f, -C * .02f, 0), C * .96f, {L * .02f, (f.front + f.back) * .5f - f.belly * .04f, 0}, f.belly, W / C, Trunk, Coat, e);
    lay({L * .02f, (f.front + f.back) * .5f - f.belly * .04f, 0}, f.belly, H + vec3(R * .55f, R * .10f, 0), R * .86f, W / f.belly * 1.02f, Trunk, Coat, e);
    lay(H + vec3(R * .10f, R * .10f, 0), R * .88f, H + vec3(-R * .62f, 0, 0), R * .64f, W / R * .90f, Trunk, Coat, e);
    lay(S + vec3(C * .30f, -C * .22f, 0), C * .56f, S + vec3(C * .02f, -C * .40f, 0), C * .56f, .82f, Trunk, Coat, e);
    lay(S + vec3(-C * .02f, C * (horse ? .82f : .72f), 0), C * .22f, {L * .05f, f.front + C * .72f, 0}, C * .20f, .75f, Trunk, Coat, e);
    lay(H + vec3(R * .35f, R * (cow ? .84f : .66f), W * .30f), R * .26f, H + vec3(-R * .2f, R * .62f, W * .28f), R * .26f, 1.f, Trunk, Coat, e);
    if (cow) {
        lay(H + vec3(R * .18f, R * .70f, W * .72f), R * .15f, H + vec3(R * .05f, R * .60f, W * .66f), R * .13f, 1.f, Trunk, Coat, .06f);                  // hip bones
        lay(H + vec3(R * .30f, -R * 1.02f, W * .18f), R * .30f, H + vec3(-R * .28f, -R * .90f, W * .20f), R * .30f, 1.f, Trunk, Pale, .05f);              // udder
        lay(S + vec3(C * .55f, -C * .62f, 0), C * .20f, S + vec3(-C * .1f, -C * 1.02f, 0), C * .16f, .35f, Trunk, Coat, .06f);                            // brisket
    }
    // ---- fore leg
    const float elbow = f.front - C * .78f, knee = elbow * (paw ? .46f : .50f), fet = elbow * (paw ? .10f : .135f), Z = W * (paw ? .66f : .62f), b = f.leg;
    const vec3 E(S.x - C * .18f, elbow, Z), K(S.x - C * .06f, knee, Z * .95f), F(S.x - C * .06f, fet, Z * .94f), T(F.x + f.hoof * (paw ? .55f : .85f), f.hoof * .55f, F.z);
    lay(S + vec3(-C * .30f, C * .52f, W * .52f), C * .28f, S + vec3(C * .22f, -C * .22f, W * .66f), C * .31f, .52f, Trunk, Coat, e * .7f);
    lay(S + vec3(C * .20f, -C * .26f, W * .64f), C * .28f, E, C * (paw ? .24f : .22f), .66f, LegFL, Coat, e * .6f);
    lay(E, C * (paw ? .20f : .205f), glm::mix(E, K, .55f), b * 1.28f, .82f, LegFL, Coat, b * .9f);
    lay(glm::mix(E, K, .5f), b * 1.30f, K, b * 1.06f, .9f, LegFL, Coat, b * .6f);
    lay(K + vec3(b * .12f, b * .5f, 0), b * 1.08f, K - vec3(0, b * .55f, 0), b * .98f, .95f, ShinFL, Coat, b * .5f);
    const int shank = wool || cow && false ? Dark : Coat;
    lay(K - vec3(0, b * .5f, 0), b * .86f, F, b * .76f, .88f, ShinFL, shank, b * .5f);
    lay(F, b * .98f, F - vec3(b * .15f, 0, 0), b * .80f, .95f, ShinFL, shank, b * .5f);
    lay(F, b * .78f, T + vec3(-f.hoof * .2f, f.hoof * .7f, 0), b * .80f, 1.f, ShinFL, shank, b * .5f);
    // ---- hind leg
    const float hock = f.back * (paw ? .335f : .385f), hz = W * (paw ? .66f : .60f);
    const vec3 hip = H + vec3(-R * .05f, R * .20f, W * .52f), knee2 = H + vec3(R * .62f, -R * .86f, W * .70f), hk(H.x - R * (paw ? .92f : .84f), hock, hz), hf(H.x - R * (paw ? .82f : .70f), fet * 1.05f, hz * .98f), ht(hf.x + f.hoof * (paw ? .55f : .85f), f.hoof * .55f, hf.z);
    lay(hip, R * .62f, knee2, R * .31f, .64f, LegBL, Coat, e * .7f);
    lay(H + vec3(-R * .60f, R * .02f, W * .40f), R * .40f, H + vec3(-R * .42f, -R * .95f, W * .60f), R * .23f, .72f, LegBL, Coat, e * .6f);
    lay(knee2 + vec3(-R * .10f, -R * .06f, 0), R * .31f, glm::mix(knee2, hk, .62f), max(b * 1.25f, R * .15f), .74f, ShinBL, Coat, e * .45f);
    lay(H + vec3(-R * .42f, -R * .90f, W * .62f), R * .20f, hk + vec3(-b * .45f, b * 1.1f, 0), b * .52f, .8f, ShinBL, Coat, e * .3f);
    lay(glm::mix(knee2, hk, .55f), max(b * 1.25f, R * .15f), hk, b * 1.10f, .84f, ShinBL, Coat, b * .8f);
    lay(hk + vec3(-b * .55f, b * .75f, 0), b * .56f, hk + vec3(b * .1f, -b * .5f, 0), b * 1.0f, .8f, ShinBL, Coat, b * .5f);
    lay(hk, b * .92f, hf, b * .82f, .86f, ShinBL, shank, b * .5f);
    lay(hf, b * 1.02f, hf - vec3(b * .15f, 0, 0), b * .82f, .95f, ShinBL, shank, b * .5f);
    lay(hf, b * .80f, ht + vec3(-f.hoof * .2f, f.hoof * .7f, 0), b * .82f, 1.f, ShinBL, shank, b * .5f);
    for (const auto& [t, bone] : {pair{T, int(ShinFL)}, pair{ht, int(ShinBL)}}) {
        if (paw) lay(t + vec3(-f.hoof * .5f, f.hoof * .25f, 0), f.hoof * .85f, t + vec3(f.hoof * .55f, 0, 0), f.hoof * .74f, 1.05f, bone, Coat, b * .5f);
        else lay(t + vec3(-f.hoof * .12f, f.hoof * .55f, 0), f.hoof * .80f, t + vec3(f.hoof * .10f, -f.hoof * .05f, 0), f.hoof * .96f, .96f, bone, Dark, b * .15f);
    }
    // ---- neck and head
    const vec3 root = S + vec3(C * .22f, C * .30f, 0), poll = root + vec3(cos(f.rise), sin(f.rise), 0) * f.neck, up(-sin(f.rise), cos(f.rise), 0);
    const vec3 face(cos(-f.hang), sin(-f.hang), 0), top(-face.y, face.x, 0);
    const float t = f.throat, B = f.brow, N = f.head;
    lay(root - vec3(t * .5f, t * .5f, 0), t * 1.65f, glm::mix(root, poll, .55f) - up * t * .10f, t * 1.02f, .62f, Neck, Coat, e);
    lay(glm::mix(root, poll, .5f) - up * t * .08f, t * 1.05f, poll - up * t * .28f + face * B * .15f, t * .80f, .64f, Neck, Coat, t * .5f);
    lay(root + up * t * 1.05f - vec3(t * .6f, 0, 0), t * .55f, poll + up * t * .12f, t * .42f, .62f, Neck, Coat, t * .6f);
    if (cow) lay(root - up * t * 1.35f, t * .30f, glm::mix(root, poll, .85f) - up * t * .95f, t * .14f, .22f, Neck, Coat, .07f);
    const float slim = cat ? 1.f : .76f;
    lay(poll + face * N * .02f, B * .98f, poll + face * N * .22f, B * .96f, slim * 1.04f, Head, wool ? Dark : Coat, B * .4f);
    if (cat) {
        lay(poll + face * N * .30f - top * B * .22f, B * .62f, poll + face * N * .56f - top * B * .34f, B * .36f, 1.f, Head, Pale, B * .4f);
        lay(poll + face * N * .18f - top * B * .20f, B * .68f, poll + face * N * .20f - top * B * .22f, B * .66f, 1.25f, Head, Coat, B * .4f);
        lay(poll + face * N * .64f - top * B * .20f, B * .10f, poll + face * N * .65f - top * B * .20f, B * .09f, 1.f, Head, Dark, B * .1f);
    } else if (paw) {
        lay(poll + face * N * .30f - top * B * .30f, B * .60f, poll + face * N * .80f - top * B * .52f, B * .36f, .86f, Head, Coat, B * .35f);
        lay(poll + face * N * .24f - top * B * .62f, B * .38f, poll + face * N * .72f - top * B * .82f, B * .20f, .8f, Head, Coat, B * .25f);
        lay(poll + face * N * .88f - top * B * .34f, B * .15f, poll + face * N * .90f - top * B * .36f, B * .13f, 1.1f, Head, Dark, B * .1f);
    } else {
        const int skin_ = wool ? Dark : Coat;
        lay(poll + face * N * .20f - top * B * .42f, B * .84f, poll + face * N * .34f - top * B * .50f, B * .66f, slim * .86f, Head, skin_, B * .5f);                       // jowl
        lay(poll + face * N * .22f - top * B * .02f, B * .84f, poll + face * N * .80f - top * B * .34f, B * .52f, slim * .94f, Head, skin_, B * .45f);                      // bridge of the nose
        lay(poll + face * N * .76f - top * B * .40f, B * .53f, poll + face * N * .93f - top * B * .50f, B * (cow ? .54f : .43f), slim * (cow ? 1.22f : 1.05f), Head, skin_, B * .4f); // muzzle
        lay(poll + face * N * .36f - top * B * .92f, B * .32f, poll + face * N * .86f - top * B * .86f, B * .26f, slim * .85f, Head, skin_, B * .35f);                      // lower jaw
        lay(poll + face * N * .20f + top * B * .18f + vec3(0, 0, B * .52f), B * .26f, poll + face * N * .30f + top * B * .05f + vec3(0, 0, B * .52f), B * .20f, 1.f, Head, skin_, B * .3f); // the ridge over the eye
    }
    // ---- tail and hair
    const vec3 dock = H + vec3(-R * 1.12f, R * .40f, 0);
    const auto hair = [&](vec3 p, float rp, vec3 q, float rq, float flat, int bone, int stuff, float melt) { m.push_back({p, rp, q, rq, flat, bone, stuff, melt, true}); };
    if (horse) {
        hair(dock + vec3(R * .15f, 0, 0), .045f, dock + vec3(-.10f, -.10f, 0), .055f, 1.f, Tail, Hair, .05f), hair(dock + vec3(-.10f, -.10f, 0), .055f, dock + vec3(-.13f, -f.tail * .55f, 0), .072f, .85f, Tail, Hair, .03f), hair(dock + vec3(-.13f, -f.tail * .55f, 0), .070f, dock + vec3(-.09f, -f.tail, 0), .018f, .8f, Tail, Hair, .03f);
        // The mane: a crest from the withers to between the ears, and locks that hang from it down one side of the neck.
        const auto crest = [&](float u) { return glm::mix(root + up * t * 1.50f - vec3(t * .9f, 0, 0), poll + up * t * .52f + face * B * .1f, u); };
        hair(crest(0.f), .020f, crest(.5f), .028f, .9f, Neck, Hair, .03f), hair(crest(.5f), .028f, crest(1.f), .026f, .9f, Neck, Hair, .03f);
        for (int k = 0; k < 15; ++k) {
            const float u = (k + .4f) / 15.f, long_ = t * (1.15f + .16f * float(k * 7 % 4));
            const vec3 r0 = crest(u), r1 = r0 - up * long_ * .45f + vec3(-.006f, 0, t * .74f), r2 = r0 - up * long_ + vec3(-.030f, 0, t * .92f);
            hair(r0, .024f, r1, .024f, 1.f, Neck, Hair, .022f), hair(r1, .023f, r2, .010f, 1.f, Neck, Hair, .022f);
        }
        hair(poll + top * B * .95f, .032f, poll + face * N * .30f + top * B * .85f + vec3(0, 0, .015f), .012f, 1.2f, Head, Hair, .03f);
    } else if (ass) {
        for (int k = 0; k < 6; ++k) { const vec3 r0 = glm::mix(root + up * t * 1.45f - vec3(t * .5f, 0, 0), poll + up * t * .50f, (k + .3f) / 6.f); hair(r0, .022f, r0 + up * .035f, .011f, .7f, Neck, Hair, .02f); }
        hair(dock, .026f, dock + vec3(-.05f, -f.tail * .6f, 0), .016f, 1.f, Tail, Coat, .03f), hair(dock + vec3(-.05f, -f.tail * .58f, 0), .018f, dock + vec3(-.045f, -f.tail, 0), .030f, 1.f, Tail, Hair, .02f);
    } else if (cow) hair(dock, .036f, dock + vec3(-.05f, -f.tail * .7f, 0), .018f, 1.f, Tail, Coat, .05f), hair(dock + vec3(-.05f, -f.tail * .68f, 0), .022f, dock + vec3(-.045f, -f.tail, 0), .042f, 1.f, Tail, Hair, .02f);
    else if (wool) hair(dock + vec3(.02f, 0, 0), .040f, dock + vec3(-.03f, -f.tail, 0), .028f, 1.f, Tail, Coat, .04f);
    else if (paw) { // a curve that rises to the tip
        vec3 at_ = dock + vec3(R * .2f, 0, 0);
        for (int k = 0; k < 6; ++k) { const float q = -.55f + (cat ? .42f : .36f) * k; const vec3 to = at_ + vec3(-cos(q), sin(q), 0) * (f.tail * .19f); hair(at_, b * (1.22f - .10f * k), to, b * (1.12f - .10f * k), 1.f, Tail, Coat, b * .8f), at_ = to; }
    }
    else hair(dock + vec3(R * .15f, 0, 0), .022f, dock + vec3(-f.tail * .7f, f.tail * (kind == Fauna::Goat ? .7f : -.3f), 0), .012f, .9f, Tail, kind == Fauna::Deer ? Pale : Coat, .02f);
    if (kind == Fauna::Goat) hair(poll + face * N * .74f - top * B * 1.0f, .017f, poll + face * N * .66f - top * B * 2.5f, .004f, .7f, Head, Hair, .012f);
    if (wool) a.wool = .017f, a.curl = 24.f;
    const float tall = f.front + C, step = tall / (level == 0 ? (horse || cow ? 78.f : 62.f) : level == 1 ? 40.f : 22.f);
    a.least = level == 0 ? 0.f : step * .42f;
    skin(a, step, out);
    // ---- joints
    const auto joint = [&](int k, vec3 p) { out.joint[k] = vec4(p, 0.f); };
    out.joint[Neck] = vec4(root - vec3(t * .4f, 0, 0), f.hang), out.joint[Head] = vec4(poll - up * t * .2f, N), joint(Tail, dock + vec3(R * .1f, 0, 0));
    for (int k = 0; k < 2; ++k) { const vec3 s(1, 1, k ? 1.f : -1.f); joint(LegFL + k, (S + vec3(-C * .02f, -C * .10f, W * .6f)) * s), joint(ShinFL + k, K * s), joint(LegBL + k, hip * s), joint(ShinBL + k, knee2 * s); }
    out.joint[Trunk] = vec4(L, tall, C, W);
    // ---- eyes, ears, horns
    const int sides = level == 0 ? 10 : level == 1 ? 6 : 4;
    for (const float s : {-1.f, 1.f}) {
        const vec3 z(0, 0, s);
        const float eye = paw ? (cat ? .20f : .17f) : .15f, wideAt = cat ? .56f : paw ? .60f : .66f;
        if (level < 2) ball(out, poll + face * N * (paw ? .30f : .27f) + top * B * (paw ? .18f : .10f) + z * B * wideAt, B * eye, Head, Eye, sides);
        if (level == 0 && !paw) ball(out, poll + face * N * .955f - top * B * .34f + z * B * .24f, B * .10f, Head, Dark, 6);
        const bool erect = horse || ass || cat || kind == Fauna::Dog;
        const vec3 root_ = poll + top * B * (paw ? .62f : .66f) + z * B * (erect ? .46f : .62f) - face * B * .15f;
        const vec3 dir = normalize(erect ? top * 1.f + z * .28f - face * .12f : z + top * (cow ? .05f : .10f) - face * .30f), tip = root_ + dir * f.ear;
        const vec3 across = normalize(cross(dir, erect ? z : top));
        const float w = f.ear * (cat ? .34f : cow ? .30f : ass ? .16f : .22f);
        tube(out, {{root_ - dir * f.ear * .10f, w * .45f, w * .55f}, {glm::mix(root_, tip, .22f), w * .50f, w * .95f}, {glm::mix(root_, tip, .52f), w * .36f, w}, {glm::mix(root_, tip, .82f), w * .20f, w * .58f}, {tip, w * .05f, w * .08f}}, Head, wool ? Dark : Coat, max(5, sides - 2), across);
        const vec3 h = poll + top * B * .78f + z * B * .40f;
        if (cow) tube(out, {{h - z * .02f, .030f, .030f}, {h + z * .10f + top * .02f, .027f, .027f}, {h + z * .19f + top * .09f + face * .02f, .018f, .018f}, {h + z * .21f + top * .20f + face * .05f, .004f, .004f}}, Head, Horn, max(5, sides - 2), face);
        if (kind == Fauna::Goat) { vector<Ring> r; for (int k = 0; k <= 7; ++k) { const float u = k / 7.f, q = u * 1.7f; r.push_back({h + top * .20f * sin(q) - face * .20f * (1.f - cos(q)) + z * (.015f + .05f * u), .019f * (1.f - .85f * u) * (k % 2 ? 1.f : 1.10f), .013f * (1.f - .85f * u)}); } tube(out, r, Head, Horn, max(5, sides - 2)); }
        if (wool && level < 2) { vector<Ring> r; for (int k = 0; k <= 10; ++k) { const float u = k / 10.f, q = u * 5.2f, rad = .060f * (1.f - .35f * u); r.push_back({h - face * .035f + top * .012f - top * (1.f - cos(q)) * rad - face * sin(q) * rad * .8f + z * (.012f + .060f * u), .019f * (1.f - .8f * u) * (k % 2 ? 1.f : 1.12f), .016f * (1.f - .8f * u)}); } tube(out, r, Head, Horn, max(5, sides - 2)); }
        if (kind == Fauna::Deer) {
            const vec3 a1 = h + top * .10f + z * .035f - face * .01f, a2 = h + top * .20f + z * .055f - face * .02f;
            tube(out, {{h, .012f, .012f}, {a1, .010f, .010f}, {a2, .0065f, .0065f}, {a2 + top * .055f - face * .045f, .0015f, .0015f}}, Head, Horn, max(4, sides - 4)), tube(out, {{a1, .008f, .008f}, {a1 + top * .035f + face * .055f, .0015f, .0015f}}, Head, Horn, max(4, sides - 5)), tube(out, {{a2, .006f, .006f}, {a2 + top * .060f + face * .025f, .0015f, .0015f}}, Head, Horn, max(4, sides - 5));
        }
    }
    return out;
}
Body hen(int level) {
    Body out;
    Anatomy a;
    const auto lay = [&](vec3 p, float rp, vec3 q, float rq, float flat, int bone, int stuff, float melt, bool lone = false) { a.parts.push_back({p, rp, q, rq, flat, bone, stuff, melt, lone}); };
    lay({.055f, .205f, 0}, .078f, {-.045f, .215f, 0}, .070f, .86f, Trunk, Coat, .04f), lay({-.04f, .222f, 0}, .062f, {-.115f, .265f, 0}, .034f, .7f, Trunk, Coat, .04f), lay({.06f, .19f, 0}, .070f, {.01f, .175f, 0}, .062f, .9f, Trunk, Coat, .03f);
    lay({.075f, .245f, 0}, .050f, {.100f, .325f, 0}, .026f, .9f, Neck, Coat, .04f), lay({.100f, .325f, 0}, .026f, {.104f, .352f, 0}, .024f, .95f, Neck, Coat, .02f), lay({.108f, .362f, 0}, .026f, {.118f, .362f, 0}, .021f, .9f, Head, Coat, .012f);
    lay({.045f, .225f, .055f}, .044f, {-.070f, .225f, .050f}, .022f, .34f, Trunk, Coat, .012f);
    lay({.005f, .165f, .034f}, .034f, {-.008f, .105f, .034f}, .012f, 1.f, LegFL, Coat, .02f), lay({-.008f, .110f, .034f}, .0085f, {.004f, .012f, .034f}, .0068f, 1.f, ShinFL, Beak, .006f);
    for (int k = -1; k <= 1; ++k) lay({.004f, .008f, .034f}, .0062f, {.048f, .005f, .034f + k * .022f}, .0038f, 1.f, ShinFL, Beak, .004f);
    lay({.004f, .008f, .034f}, .0056f, {-.022f, .005f, .034f}, .0034f, 1.f, ShinFL, Beak, .004f);
    for (int k = 0; k < 4; ++k) lay({-.100f, .262f, .004f}, .024f, {-.150f - .020f * k * .5f, .345f - .026f * k, .010f + .006f * k}, .012f, .5f, Tail, k ? Coat : Hair, .012f);
    lay({.108f, .384f, 0}, .009f, {.122f, .386f, 0}, .010f, .35f, Head, Comb, .004f), lay({.096f, .386f, 0}, .008f, {.100f, .392f, 0}, .007f, .35f, Head, Comb, .004f), lay({.128f, .346f, .006f}, .007f, {.126f, .332f, .007f}, .0065f, .5f, Head, Comb, .003f);
    const float step = level == 0 ? .0055f : level == 1 ? .009f : .016f;
    a.least = level == 0 ? .0008f : step * .4f;
    skin(a, step, out);
    tube(out, {{{.128f, .361f, 0}, .009f, .008f}, {{.146f, .358f, 0}, .005f, .004f}, {{.156f, .353f, 0}, .001f, .001f}}, Head, Beak, 6);
    for (const float s : {-1.f, 1.f}) if (level < 2) ball(out, {.120f, .368f, s * .0185f}, .0042f, Head, Eye, 6);
    out.joint[Trunk] = vec4(.14f, .30f, .08f, .07f), out.joint[Neck] = vec4(.070f, .250f, 0, 0), out.joint[Head] = vec4(.104f, .352f, 0, .055f), out.joint[Tail] = vec4(-.10f, .255f, 0, 0);
    for (int k = 0; k < 2; ++k) { const float s = k ? 1.f : -1.f; out.joint[LegFL + k] = out.joint[LegBL + k] = vec4(.005f, .175f, s * .034f, 0), out.joint[ShinFL + k] = out.joint[ShinBL + k] = vec4(-.008f, .108f, s * .034f, 0); }
    return out;
}
// ---- birds of the air: the body is flesh, the wings are laid out feather by feather
struct Bird { float length, body, span, arm, hand, sweep, tail, fork; };
constexpr Bird flyers[4] = {{.42f, .058f, .62f, .135f, .105f, .115f, .125f, .0f}, {.155f, .0195f, .165f, .042f, .034f, .075f, .085f, .55f}, {.45f, .058f, .46f, .150f, .125f, .05f, .165f, -.15f}, {1.00f, .125f, 1.28f, .40f, .34f, .02f, .24f, -.1f}};
Body bird(int kind, int level) {
    Body out;
    const auto& f = flyers[kind - Fauna::Gull];
    const float L = f.length * .5f, B = f.body;
    const bool gull = kind == Fauna::Gull, swift = kind == Fauna::Swallow, crow = kind == Fauna::Crow, vulture = kind == Fauna::Vulture;
    Anatomy a;
    const auto lay = [&](vec3 p, float rp, vec3 q, float rq, float flat, int stuff, float melt) { a.parts.push_back({p, rp, q, rq, flat, Trunk, stuff, melt}); };
    const float nose = vulture ? .62f : .70f;
    lay({L * .28f, -B * .06f, 0}, B, {-L * .42f, B * .12f, 0}, B * .58f, 1.f, swift ? Pale : Coat, B * .6f), lay({-L * .40f, B * .12f, 0}, B * .56f, {-L * .82f, B * .16f, 0}, B * .20f, 1.1f, Coat, B * .5f);
    lay({L * .30f, B * .22f, 0}, B * .72f, {L * nose, B * (vulture ? .05f : .28f), 0}, B * (vulture ? .30f : .56f), 1.f, Coat, B * .5f), lay({L * nose, B * (vulture ? .05f : .28f), 0}, B * (vulture ? .30f : .58f), {L * (nose + .10f), B * (vulture ? .02f : .24f), 0}, B * (vulture ? .29f : .50f), .95f, vulture ? Pale : Coat, B * .25f);
    if (vulture) lay({L * .40f, B * .10f, 0}, B * .74f, {L * .47f, B * .08f, 0}, B * .62f, 1.f, Pale, B * .2f); // the ruff
    const float step = B * (level == 0 ? .20f : level == 1 ? .34f : .60f);
    skin(a, step, out);
    const float bx = L * (nose + .10f) + B * (vulture ? .22f : .40f), by = B * (vulture ? .0f : .22f), bl = gull ? B * .85f : swift ? B * .35f : crow ? B * 1.0f : B * .75f, br = swift ? B * .14f : B * .19f;
    tube(out, {{{bx - B * .1f, by, 0}, br, br * .8f}, {{bx + bl * .6f, by - B * .02f, 0}, br * .75f, br * .5f}, {{bx + bl, by - B * (vulture || gull ? .20f : .08f), 0}, br * .1f, br * .1f}}, Trunk, crow || swift ? Dark : Beak, 6);
    if (level < 2) for (const float s : {-1.f, 1.f}) ball(out, {L * (nose + .12f), B * (vulture ? .10f : .36f), s * B * (vulture ? .26f : .44f)}, B * .09f, Trunk, Eye, 6);
    // The wing: a bend at the wrist, a rounded rear edge of single feathers, the outer ones as fingers.
    for (int k = 0; k < 2; ++k) {
        const float s = k ? 1.f : -1.f, wrist = f.span * .45f, y = B * .42f, x0 = L * .40f;
        out.joint[LegFL + k] = vec4(x0, y, s * B * .55f, 0), out.joint[ShinFL + k] = vec4(x0 + f.sweep * .5f, y, s * wrist, 0);
        const auto lead = [&](float u) { return x0 + f.sweep * (u < .45f ? .5f * u / .45f * (2.f - u / .45f) * 1.1f : .55f - 1.55f * pow((u - .45f) / .55f, 1.6f)); };
        const auto chord = [&](float u) { return u < .45f ? glm::mix(f.arm, f.arm * .94f, u / .45f) : glm::mix(f.arm * .94f, vulture ? f.hand * .80f : f.hand * .16f, pow((u - .45f) / .55f, vulture ? 1.6f : 1.15f)); };
        const int n = level == 0 ? 18 : level == 1 ? 10 : 5;
        for (int i = 0; i < n; ++i) {
            const float u0 = float(i) / n, u1 = float(i + 1) / n, z0 = B * .35f + (f.span - B * .35f) * u0, z1 = B * .35f + (f.span - B * .35f) * u1, um = (u0 + u1) * .5f;
            const float notch = level == 2 ? 0.f : (vulture ? .16f : .045f) * f.arm, camber = B * .22f * sin(min(1.f, um / .5f) * 3.14159f);
            const bool hand = um > .45f, end = um > (gull ? .82f : vulture ? .50f : 2.f);
            const int top = gull ? (end ? Tip : Horn) : vulture && um > .74f ? Dark : Coat, under = gull ? (end ? Tip : Coat) : top, bone = (hand ? ShinFL : LegFL) + k, second = hand ? LegFL + k : Trunk;
            const auto w = [&](float u) { return hand ? clamp((u - .45f) * 7.f, 0.f, 1.f) : clamp(u * 5.f, 0.f, 1.f); };
            // four rows from the front edge to the back: rounded in front, thin behind
            const auto edge = [&](float u, float z, float t, float up) { const float c = chord(u), th = B * (.20f * (1.f - u * .8f)); return vec3(lead(u) - c * t, y + camber * (1.f - t) + up * th * sqrt(max(0.f, t)) * (1.f - t) * 1.9f - f.span * .02f * u * u, s * z); };
            for (const float up : {1.f, -1.f}) for (int q = 0; q < 3; ++q) {
                const float t0[4] = {0.f, .18f, .55f, 1.f}, ta = t0[q], tb = t0[q + 1];
                vec3 c[4] = {edge(u0, z0, ta, up), edge(u0, z0, tb, up), edge(u1, z1, tb, up), edge(u1, z1, ta, up)};
                if (q == 2) c[1].x += notch * .9f, c[2].x -= notch * .2f, c[1].x = min(c[1].x, c[0].x - .002f);
                const vec3 m = normalize(vec3(q == 0 ? .7f : -.10f, up, 0));
                leaf(out, c, m, bone, second, {w(u0), w(u0), w(u1), w(u1)}, q == 2 && gull && hand && !end ? Coat : q == 2 && vulture ? Dark : up > 0.f ? top : under);
            }
        }
        if (vulture || crow) for (int q = 0; q < (level == 2 ? 3 : 6); ++q) { // the fingers
            const float t = q / 6.f, long_ = f.span * (vulture ? .24f : .20f) * (1.f - .45f * t), x = lead(1.f) - chord(1.f) * t * 1.15f, z = f.span * .97f, w = f.arm * .085f, back = long_ * (.05f + .75f * t);
            for (const float up : {1.f, -1.f}) { const vec3 c[4] = {{x, y - f.span * .02f + up * .002f, s * z}, {x - w, y - f.span * .02f, s * z}, {x - w * .75f - back, y - f.span * .005f, s * (z + long_ * .96f)}, {x - w * .25f - back, y - f.span * .005f + up * .001f, s * (z + long_)}}; leaf(out, c, {0, up, 0}, ShinFL + k, LegFL + k, {1.f, 1.f, 1.f, 1.f}, vulture ? Dark : Coat); }
        }
    }
    // The tail is a fan; the swallow's is a fork.
    out.joint[Tail] = vec4(-L * .75f, B * .15f, 0, 0), out.joint[Trunk] = vec4(f.length, B, f.span, 0), out.joint[Head] = vec4(L * nose, B * .25f, 0, B);
    const int fan = level == 2 ? 2 : 6;
    for (int i = 0; i < fan; ++i) {
        const float u0 = float(i) / fan * 2.f - 1.f, u1 = float(i + 1) / fan * 2.f - 1.f;
        const auto tip = [&](float u) { const float l = f.tail * (1.f - f.fork * (1.f - abs(u))) ; return vec3(-L * .78f - l * cos(u * .42f), B * .15f, l * sin(u * (swift ? .30f : .46f)) + u * B * .2f); };
        for (const float up : {1.f, -1.f}) { const vec3 c[4] = {{-L * .74f, B * .17f + up * .002f, u0 * B * .30f}, tip(u0), tip(u1), {-L * .74f, B * .17f + up * .002f, u1 * B * .30f}}; leaf(out, c, {0, up, 0}, Tail, Trunk, {.5f, 1.f, 1.f, .5f}, Coat); }
    }
    return out;
}
} // namespace
Body body(int species, int level) { return species < Fauna::Hen ? beast(species, level) : species == Fauna::Hen ? hen(level) : bird(species, level); }
} // namespace coast::flesh
