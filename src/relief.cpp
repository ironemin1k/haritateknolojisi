// See relief.h and shaders/relief.wgsl. The maps stay packed as the graphics card reads them; single blocks are opened on demand.
#include "relief.h"
#include "blocks.h"
#include "wild_parts.h"
namespace coast {
namespace {
using glm::vec2, glm::vec3, glm::vec4;
using blocks::open4, blocks::open7;
float smoothf(float a, float b, float x) { const float t = clamp((x - a) / (b - a), 0.f, 1.f); return t * t * (3.f - 2.f * t); }
float fractf(float x) { return x - floor(x); }
struct Block { uint8_t c[16][4]; };
} // namespace
struct Relief::Impl {
    using dvec2 = glm::dvec2;
    const WildGround ground;
    const std::shared_ptr<MappedFile> held; // what the heights lie in
    struct Sheet { // one level of a picture, block by block
        const uint8_t* data = nullptr;
        int w = 0, h = 0, kind = 0; // 4, 5, 7, 8: plain
        bool wrap = false;
        uint32_t id = 0;
    };
    Part maps, scans, land;
    Sheet eco, eco2, dress, mire, way, normal;
    vector<Sheet> noise, stone[20];
    static Sheet sheet(const Part& p, const char* name, int layer, int level, bool wrap) {
        static uint32_t ids = 0;
        const auto& t = p.db.at("textures").at(name);
        const string format = t.at("format");
        const auto& l = t.at("levels")[layer][level];
        Sheet s;
        s.w = max(1, t.at("w").get<int>() >> level), s.h = max(1, t.at("h").get<int>() >> level), s.wrap = wrap, s.id = ++ids;
        s.kind = format.starts_with("bc7") ? 7 : format.starts_with("bc5") ? 5 : format.starts_with("bc4") ? 4 : 8;
        s.data = p.at<uint8_t>(l);
        return s;
    }
    Impl(const WildSurvey& w) : ground(w.ground), held(w.file), maps(openPart("maps")), scans(openPart("scans")), land(openPart("land")) {
        normal = sheet(land, "normal", 0, 0, false);
        eco = sheet(maps, "eco", 0, 0, false), eco2 = sheet(maps, "eco2", 0, 0, false), dress = sheet(maps, "dress", 0, 0, false);
        mire = sheet(maps, "mire", 0, 0, false), way = sheet(maps, "road", 0, 0, false);
        for (int k = 0; k < 9; ++k) noise.push_back(sheet(maps, "noise", 0, k, true));
        for (int layer : {6, 10, 16, 17, 18}) for (int k = 0; k < 12; ++k) stone[layer].push_back(sheet(scans, "ground", layer, k, true));
    }
    vec4 texel(const Sheet& s, int x, int y) const {
        if (s.wrap) x = (x % s.w + s.w) % s.w, y = (y % s.h + s.h) % s.h;
        else x = clamp(x, 0, s.w - 1), y = clamp(y, 0, s.h - 1);
        if (s.kind == 8) { const auto* p = s.data + (size_t(y) * s.w + x) * 4; return vec4(p[0], p[1], p[2], p[3]) / 255.f; }
        // Neighbouring questions fall into the same few blocks.
        struct Slot { uint64_t key = 0; Block b; };
        static thread_local array<Slot, 512> kept;
        const int wide = (s.w + 3) / 4;
        const uint32_t at = uint32_t(y / 4) * wide + x / 4;
        const uint64_t key = uint64_t(s.id) << 32 | at;
        auto& q = kept[(at * 2654435761u ^ s.id * 40503u) >> 7 & 511];
        if (q.key != key) {
            q.key = key;
            if (s.kind == 7) open7(s.data + size_t(at) * 16, q.b.c);
            else if (s.kind == 5) open4(s.data + size_t(at) * 16, q.b.c, 0), open4(s.data + size_t(at) * 16 + 8, q.b.c, 1);
            else open4(s.data + size_t(at) * 8, q.b.c, 0);
        }
        const auto* c = q.b.c[(y & 3) * 4 + (x & 3)];
        return vec4(c[0], c[1], c[2], c[3]) / 255.f;
    }
    vec4 read(const Sheet& s, dvec2 uv) const {
        const double x = uv.x * s.w - .5, y = uv.y * s.h - .5, fx = floor(x), fy = floor(y);
        const float a = float(x - fx), b = float(y - fy);
        const int i = int(fx), j = int(fy);
        return glm::mix(glm::mix(texel(s, i, j), texel(s, i + 1, j), a), glm::mix(texel(s, i, j + 1), texel(s, i + 1, j + 1), a), b);
    }
    vec4 read(const vector<Sheet>& all, dvec2 uv, float level) const {
        level = clamp(level, 0.f, float(all.size() - 1));
        const int k = min(int(level), int(all.size()) - 2);
        const float f = level - k;
        if (f < .001f) return read(all[k], uv);
        if (f > .999f) return read(all[k + 1], uv);
        return glm::mix(read(all[k], uv), read(all[k + 1], uv), f);
    }
    static constexpr double span[20] = {2.6, 15., 2.4, 2.4, 1.25, 2.3, 3.6, 2.7, 2.5, 13., 5.75, 3., 34., 3., 2.4, 2.2, 46., 52., 14.4, 4.};
    float scan(int layer, dvec2 uv, float texel_) const { return read(stone[layer], uv, max(0.f, log2(texel_ * 2048.f))).w; }
    float wallHeight(int layer, const glm::dvec3& p, vec2 k, double scale, float step) const {
        const double size = span[layer] * scale, s = 1. / size;
        const dvec2 q(p.x * .8 + p.z * .6, p.y * 1.3);
        const float pick = (read(noise, q / (size * 7.3), 3.5f).x + read(noise, dvec2(q.y, q.x) / (size * 11.9) + .37, 3.5f).y) * 10.f, i = floor(pick);
        const auto toss = [](float n) { return vec3(fractf(sin(n * 12.99f) * 43758.5f), fractf(sin(n * 78.23f) * 43758.5f), fractf(sin(n * 39.35f) * 43758.5f)); };
        const vec3 u = toss(i), v = toss(i + 1.f);
        const float lean = layer == 18 ? .30f : 1.15f, ta = (u.z - .5f) * 2.f * lean, tb = (v.z - .5f) * 2.f * lean, f = smoothf(.28f, .72f, pick - i);
        const auto slant = [](dvec2 a, float t) { const double c = cos(t), n = sin(t); return dvec2(c * a.x - n * a.y, n * a.x + c * a.y); };
        float h = 0.f;
        for (int side = 0; side < 2; ++side) {
            if (k[side] <= .04f) continue;
            const dvec2 uv = side == 0 ? dvec2(p.z, -p.y) * s : dvec2(p.x, -p.y) * s + .37;
            float x = 0.f, y = 0.f;
            if (f < .99f) x = scan(layer, slant(uv, ta) + dvec2(u.x, u.y), float(step * s)), y = x;
            if (f > .01f) { y = scan(layer, slant(uv, tb) + dvec2(v.x, v.y), float(step * s)); if (f >= .99f) x = y; }
            h += glm::mix(x, y, smoothf(.15f, .85f, f + (y - x) * .8f)) * k[side];
        }
        return h;
    }
    // bonesAt and boned of shaders/relief.wgsl: the scanned hillsides that come through the turf.
    vec4 bones(dvec2 p, double texel_) const {
        const vec4 n = read(noise, p / 690., 3.f);
        const float pick = (n.x + n.z) * 10.f, first = floor(pick), f = smoothf(.40f, .60f, pick - first);
        vec4 found[2]{};
        for (int k = 0; k < 2; ++k) {
            if (k == 0 ? f >= 1.f : f <= 0.f) continue;
            const float i = first + k, a = .55f + (fractf(i * .618034f + .13f) - .5f) * 1.1f;
            const int layer = 16 + (int(i) & 1);
            const double c = cos(a), n_ = sin(a), toss = double(i + 3.f) * (i + 6.f);
            const dvec2 off(fractf(float(.75487767 * toss)), fractf(float(.5698403 * toss)));
            found[k] = read(stone[layer], dvec2(c * p.x - n_ * p.y, n_ * p.x + c * p.y) / span[layer] + off, max(0.f, log2(float(texel_ / span[layer] * 2048.))));
            const float v = found[k].x; // the picture is packed as colour, the distance to the seam lies in its red
            found[k].x = v <= .04045f ? v / 12.92f : pow((v + .055f) / 1.055f, 2.4f);
        }
        return glm::mix(found[0], found[1], f);
    }
    static float boned(float field, float stony, float soft) { return smoothf(.5f - soft, .5f + soft, field + (stony - .60f) * .85f) * smoothf(.02f, .14f, stony); }
    glm::dvec3 move(const glm::dvec3& w) const {
        const auto& g = ground;
        glm::dvec3 o = w;
        if (w.y < -1.) return o;
        const dvec2 at((w.x - g.x0 + g.step * .5) / (g.w * g.step), (w.z - g.z0 + g.step * .5) / (g.h * g.step)), p(w.x, w.z);
        const float off = (1.f - read(way, at).x) * 8.f - 2.7f;
        if (off < .2f) return o;
        const vec4 dressed = read(dress, at);
        const float tame = max(smoothf(.2f, .5f, dressed.x), dressed.y >= .06f ? 1.f : 0.f);
        const vec2 t = vec2(read(normal, at)) * 2.f - 1.f;
        const float up = sqrt(max(.004f, 1.f - dot(t, t)));
        const float slope = length(t) / max(.05f, up) * 1.12f, step = .12f;
        // Same compact filter as raised() at wheel distance.
        const float edge=smoothf(.74f,2.36f,off)*(1.f-smoothf(4.5f,5.29f,off))*(1.f-tame)
                         *smoothf(.22f,.68f,slope)*smoothf(1.4f,4.8f,float(w.y));
        if(edge>.001f){
            const dvec2 a(.74,.22), b(-.22,.74);
            const auto atHeight=[&](dvec2 q){return g.height(q.x,q.y);};
            const double avg=.25*(atHeight(p+a)+atHeight(p-a)+atHeight(p+b)+atHeight(p-b));
            const dvec2 grain=dvec2(read(noise,p/6.35,1.f))-.5;
            const float debris=read(noise,(p+grain*.36)/2.7,1.4f).z-.5f;
            o.y+=edge*(.83*clamp(avg-w.y,-.245,.245)+.16*grain.x+.111*debris);
        }
        const float crag = smoothf(.62f, 1.25f, slope) * smoothf(.5f, 4.6f, off) * (1.f - dressed.x) * smoothf(-1.f, 1.5f, float(w.y));
        if (crag > .01f) {
            const vec3 out = normalize(vec3(t.x + 1e-5f, 0.f, t.y));
            const vec2 q(pow(abs(out.x), 9.f), pow(abs(out.z), 9.f)), k = q / (q.x + q.y + 1e-5f);
            const float gap = step * max(1.f, slope) * .95f;
            const vec4 n2 = read(noise, p / 247., 0.f);
            const float big = wallHeight(18, w, k, 1.15, gap), mid = wallHeight(10, w, k, 1.25, gap);
            const double l = (w.y + .055 * w.x + .035 * w.z + 5. * n2.y) / 27.;
            const vec4 a = read(noise, dvec2(l, (w.x - w.z) * .0021), max(0.f, log2(gap * 512.f / 27.f)));
            const float bed = smoothf(.30f, .62f, a.x * .6f + a.y * .4f);
            const auto channel = [&](double u) { return read(noise, dvec2(u / 38., (w.y + u * .6) / 190.), 2.f); };
            const vec4 gully = glm::mix(channel(w.x), channel(w.z), k.x);
            const float deep = glm::mix(.7f, 1.9f, smoothf(1.2f, 3.f, slope));
            const float h = .40f * big + .26f * mid + .20f * bed + .14f * smoothf(.02f, .30f, abs(gully.x - .5f) * 1.5f + abs(gully.y - .5f) * .8f);
            o += glm::dvec3(out * .95f + vec3(0.f, .18f, 0.f)) * double(clamp((h - .22f) * 1.5f, 0.f, 1.f) * deep * crag);
        }
        const float near_ = smoothf(.25f, 2.4f, off), blocks = smoothf(1.5f, 5.5f, off), soft = (1.f - crag) * (1.f - tame) * smoothf(-.4f, .6f, float(w.y));
        if (soft * max(near_, blocks) > .01f) {
            const vec4 n1 = read(noise, p / 1730., 0.f), n2 = read(noise, p / 247., 0.f), n3 = read(noise, p / 31., 0.f), e = read(eco, at), e2 = read(eco2, at);
            const float lush = clamp(e2.z + (n2.x - .5f) * .5f, 0.f, 1.f), forest = smoothf(.34f, .70f, e.z + (n3.x - .5f) * .42f);
            const float stony = karst(n1, n2, n3, slope, e.x, float(w.y), lush, forest);
            if (stony > .03f) {
                const vec4 b = bones(p, step);
                o.y += b.w * .85f * boned(b.x, stony, .16f) * blocks * soft * smoothf(1.2f, 3.2f, float(w.y)); // BONES
            }
            const float stone_ = scan(6, p / span[6], float(step / span[6]));
            const float lump = read(noise, p / 2.7, 1.f).x - .5f, swell = read(noise, p / 9.3 + .3, 1.f).y - .5f;
            o.y += ((stone_ - .42f) * .14f * stony + lump * .11f * (1.f - stony * .6f) + swell * .12f) * near_ * soft;
        }
        return o;
    }
    // karst in shaders/frame.wgsl
    static float karst(vec4 n1, vec4 n2, vec4 n3, float slope, float soil, float y, float lush, float forest) {
        const float bare = smoothf(.42f, .62f, n2.x * .38f + n3.y * .40f + n1.x * .22f + .13f * smoothf(150.f, 1000.f, y) + .16f * smoothf(.12f, .5f, slope) - .12f * smoothf(.45f, .9f, soil) - .14f * lush);
        const float litter = .88f * clamp(forest * 1.35f, 0.f, 1.f) * (1.f - smoothf(.66f, 1.02f, slope + (n3.y - .5f) * .3f));
        return (1.f - litter) * clamp(smoothf(.36f, .70f, slope + (n3.x - .5f) * .34f + (n2.w - .5f) * .02f) * (.45f + .55f * smoothf(.02f, .5f, soil)) + bare * .90f - forest * .62f -
                                          smoothf(.55f, .95f, lush) * .40f * (1.f - smoothf(.5f, .75f, slope)), 0.f, 1.f);
    }
};
Relief::Relief(const WildSurvey& survey) : impl(make_unique<Impl>(survey)) {}
Relief::~Relief() = default;
double Relief::wood(double x, double z) const {
    const auto& g = impl->ground;
    return impl->read(impl->eco, {(x - g.x0 + g.step * .5) / (g.w * g.step), (z - g.z0 + g.step * .5) / (g.h * g.step)}).z;
}
glm::dvec3 Relief::raised(const glm::dvec3& w) const { return impl->move(w); }
double Relief::exact(double x, double z) const {
    const auto& g = impl->ground;
    const double plain = g.height(x, z);
    // Rock also moves sideways: look for the point that ends up here.
    double u = x, v = z, y = plain;
    for (int k = 0; k < 4; ++k) {
        const auto o = impl->move({u, g.height(u, v), v});
        y = o.y;
        const double ex = x - o.x, ez = z - o.z;
        if (ex * ex + ez * ez < .0004) break;
        u += ex, v += ez;
    }
    return y - plain;
}
double Relief::rise(double x, double z) const {
    // The net of the picture has a corner every eighth of a metre. Each is worked out when a wheel first comes near it.
    constexpr int T = 32;
    constexpr double fine = .125;
    struct Tile { array<float, T * T> y; };
    static thread_local unordered_map<uint64_t, Tile> kept;
    const double u = x / fine, v = z / fine, fu = floor(u), fv = floor(v);
    const auto corner = [&](int64_t i, int64_t j) {
        const int64_t a = i >> 5, b = j >> 5;
        const uint64_t key = uint64_t(uint32_t(int32_t(a))) << 32 | uint32_t(int32_t(b));
        auto it = kept.find(key);
        if (it == kept.end()) {
            if (kept.size() > 1500) kept.clear();
            it = kept.emplace(key, Tile{}).first;
            it->second.y.fill(1e9f);
        }
        float& y = it->second.y[size_t(j & 31) * T + size_t(i & 31)];
        if (y > 1e8f) y = float(exact(i * fine, j * fine));
        return double(y);
    };
    const int64_t i = int64_t(fu), j = int64_t(fv);
    const double a = u - fu, b = v - fv;
    return glm::mix(glm::mix(corner(i, j), corner(i + 1, j), a), glm::mix(corner(i, j + 1), corner(i + 1, j + 1), a), b);
}
} // namespace coast
