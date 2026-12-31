#include "imprint.h"
#include <algorithm>
#include <cmath>
namespace coast {
using namespace std;
static double mix(double a, double b, double t) { return a + (b - a) * t; }
static int down(int a, int b) { return a >= 0 ? a / b : -((b - 1 - a) / b); }
static double ease(double a, double b, double v) {
    v = clamp((v - a) / (b - a), 0., 1.);
    return v * v * (3. - 2. * v);
}
void Imprint::clear() {
    snowy.clear(), store.clear(), order.clear(), seen.clear();
    for (auto& v : views) v = {};
}
Imprint::Tile& Imprint::open(int64_t k) {
    auto& t = store[k];
    if (!t) {
        t = make_unique<Tile>();
        order.push_back(k);
        // The oldest marks of a long drive are forgotten.
        if (int(order.size()) > most) {
            const auto old = order.front();
            order.pop_front();
            if (old != k) snowy.erase(old), store.erase(old);
        }
        return *store[k];
    }
    return *t;
}
// Snow is a displacement over the original bed. Quantise only the thaw,
// so the two eyes repaint their dirty tiles without per-frame uploads.
void Imprint::thaw(double pack, double snowLine) {
    for (auto it = snowy.begin(); it != snowy.end();) {
        auto& tile_ = *it->second;
        const double local = max(pack, ease(snowLine - 110., snowLine + 170., tile_.altitude));
        const int left = int(32. * ease(.08, .66, local) + .5);
        if (left < tile_.cover) {
            tile_.cover = left;
            ++tile_.version;
        }
        if (!left) {
            tile_.snow.reset();
            it = snowy.erase(it);
        } else ++it;
    }
}
Imprint::Texel Imprint::Tile::sample(size_t k) const {
    Texel out = t[k];
    if (!snow) return out;
    const auto& ice = snow->t[k];
    if (!ice.press && ice.height == 64) return out;
    const int push = (int(ice.height) - 64) * cover;
    out.height = uint8_t(clamp(int(out.height) + (push + (push < 0 ? -16 : 16)) / 32, 0, 255));
    out.press = max(out.press, uint8_t((int(ice.press) * cover + 16) / 32));
    if (ice.press) out.way = ice.way;
    return out;
}
void Imprint::Tile::resolve(Layer& out) const {
    for (size_t k = 0; k < t.size(); ++k) {
        out.t[k] = sample(k);
        out.tread[k] = tread[k];
        if (snow && snow->t[k].press > 10) {
            auto& foot = out.tread[k];
            foot = snow->tread[k];
            const int bite = ((foot.grip >> 2) * cover + 16) / 32;
            foot.grip = uint8_t((bite << 2) | (foot.grip & 3));
        }
    }
}
Imprint::Texel Imprint::at(int i, int j) const {
    const int a = down(i, tile), b = down(j, tile);
    const auto* t = find(key(a, b));
    return t ? t->sample(size_t(j - b * tile) * tile + (i - a * tile)) : Texel{};
}
double Imprint::depth(double x, double z) const {
    if (store.empty()) return 0.;
    const double u = x / texel - .5, v = z / texel - .5;
    const int i = int(floor(u)), j = int(floor(v));
    const double a = u - i, b = v - j;
    const double h = (at(i, j).height * (1. - a) + at(i + 1, j).height * a) * (1. - b) + (at(i, j + 1).height * (1. - a) + at(i + 1, j + 1).height * a) * b;
    return (h - level) * unit;
}
double Imprint::churned(double x, double z) const { return store.empty() ? 0. : at(int(floor(x / texel)), int(floor(z / texel))).stir / 255.; }
void Imprint::roll(glm::dvec2 from, glm::dvec2 to, double half, double deep, double stir, double press,
                   double arc, double grip, double snowY) {
    const auto run = to - from;
    const double l = length(run), capped = clamp(deep, 0., .145);
    const double shoulder = .085 + capped * .42, rim = .14 + capped * 1.10, wide = half + shoulder + rim;
    if (l > 4. || !isfinite(l)) return;
    const auto d = l > 1e-6 ? run / l : glm::dvec2(1., 0.);
    const int i0 = int(floor((min(from.x, to.x) - wide) / texel)), i1 = int(ceil((max(from.x, to.x) + wide) / texel));
    const int j0 = int(floor((min(from.y, to.y) - wide) / texel)), j1 = int(ceil((max(from.y, to.y) + wide) / texel));
    const double sunk = level + capped / unit, risen = level - min(.046, capped * .24) / unit;
    double turn = atan2(d.y, d.x) / 3.141592653589793;
    const auto heading = uint8_t(int(round(turn * 128.)) & 255);
    const auto width = int(clamp(round((half - .115) / .014), 0., 3.));
    const auto bite = uint8_t(clamp(grip, 0., 1.) * 255. + .5);
    if (turn < 0.) turn += 1.;
    const auto way = uint8_t(clamp(turn, 0., 1.) * 255.);
    for (int b = down(j0, tile); b <= down(j1, tile); ++b)
        for (int a = down(i0, tile); a <= down(i1, tile); ++a) {
            const auto id = key(a, b);
            auto& t = open(id);
            Layer* layer = &t;
            if (snowY > -1.e5) {
                if (!t.snow) {
                    t.snow = make_unique<Layer>();
                    t.altitude = snowY, t.cover = 32;
                    snowy[id] = &t;
                }
                layer = t.snow.get();
            }
            for (int j = max(j0, b * tile); j <= min(j1, b * tile + tile - 1); ++j)
                for (int i = max(i0, a * tile); i <= min(i1, a * tile + tile - 1); ++i) {
                    const glm::dvec2 p((i + .5) * texel - from.x, (j + .5) * texel - from.y);
                    const double along = dot(p, d), off = l > 1e-6 && along >= 0. && along <= l ? abs(p.x * d.y - p.y * d.x) : min(length(p), length(p - run));
                    if (off > wide) continue;
                    const auto k = size_t(j - b * tile) * tile + (i - a * tile);
                    auto& q = layer->t[k];
                    if (off < half + shoulder) {
                        const double in = 1. - ease(half * .34, half + shoulder, off);
                        const double target = mix(level, sunk, in);
                        const double blended = target > q.height ? mix(double(q.height), target, .58 + .42 * in) : mix(double(q.height), target, .35 * in);
                        q.height = uint8_t(clamp(blended, 0., 255.) + .5);
                        q.stir = uint8_t(max(double(q.stir), 255. * stir * in));
                        q.press = uint8_t(max(double(q.press), 255. * press * in));
                        // Extend phase into the rounded cap. A following segment replaces
                        // the cap with its own local tangent, never with an angle at rest.
                        if (l > .001 && off < half + .018 && along > -.036 && along < l + .050) {
                            q.way = way;
                            const auto phase = uint8_t(int64_t(round((arc + along) * (256. / period))) & 255);
                            const double lateral = d.x * p.y - d.y * p.x;
                            const auto across = uint8_t(clamp(128. + lateral * 640., 0., 255.) + .5);
                            layer->tread[k] = {phase, across, heading, uint8_t((bite & 252) | width)};
                        }
                    } else if (capped > .012) {
                        const double u = clamp((off - (half + shoulder)) / rim, 0., 1.);
                        const double up = sin(3.14159 * u) * (1. - .35 * u);
                        if (q.height <= level + 8) {
                            const double berm = mix(double(q.height), mix(level, risen, up), .48 * up);
                            q.height = uint8_t(clamp(min(double(q.height), berm), 0., 255.) + .5);
                        }
                        q.stir = uint8_t(max(double(q.stir), 175. * stir * up));
                    }
                }
            ++t.version;
        }
}
void Imprint::visit(double x, double z) {
    if (seen.size() != pits.size()) seen.assign(pits.size(), 0);
    for (size_t n = 0; n < pits.size(); ++n) {
        const auto& p = pits[n];
        if (seen[n] || abs(p.x - x) > 75. || abs(p.z - z) > 75.) continue;
        seen[n] = 1;
        unsigned dice = unsigned(p.seed * 1e4) * 2654435761u + unsigned(n);
        const auto rnd = [&] { dice = dice * 1664525u + 1013904223u; return double(dice >> 8) / 16777216.; };
        const double c = cos(p.yaw), s = sin(p.yaw), long_ = p.a * 1.35;
        const int cars = 2 + int(rnd() * 2.);
        for (int k = 0; k < cars; ++k) {
            // Everyone took a slightly different line, and some slid about in it.
            const double at_ = (rnd() - .5) * p.b * 1.05, slant = (rnd() - .5) * .42, wave = rnd() * 6.28, swing = .14 + .42 * rnd(), track = .72 + .14 * rnd(), deep = .038 + .056 * rnd();
            for (int side_ : {-1, 1}) {
                glm::dvec2 last(0.);
                double arc = wave + .73 * side_;
                bool on = false;
                for (double u = -long_; u <= long_; u += .16) {
                    const double v = at_ + slant * u + swing * sin(u * .33 + wave) + side_ * track;
                    const glm::dvec2 q(p.x + c * u - s * v, p.z + s * u + c * v);
                    const double m = mire ? mire(land, q.x, q.y) : 0., here = deep * ease(.12, .42, m) * (.78 + .22 * sin(u * 1.5 + wave * 3.));
                    if (here < .008) { on = false; continue; }
                    if (on) {
                        roll(last, q, .155, here, .52, 1., arc, .46 + .17 * sin(wave + u * .74));
                        arc += length(q - last);
                    }
                    last = q, on = true;
                }
            }
        }
    }
}
} // namespace coast
