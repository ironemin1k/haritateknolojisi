#include "scene.h"
#include "paving.h"
#include "wake.h"
#include "wreck.h"

namespace coast {
// A tread pumps a small amount of water even with the car stuck. Translation
// sweeps a much larger volume. Use a soft knee so fast entries stay distinct.
double Wake::spray(double depth, double speed, double tread, double drop) {
    if (depth <= .0001) return 0.;
    const double roll = max(0., speed + .42 * max(0., tread - speed) - .16);
    const double film = .36 * smooth(.0001, .009, depth) * (1. - exp(-roll / 12.));
    const double mass = 1. - exp(-max(0., depth - .003) * 10.);
    const double throw_ = 1. - exp(-roll / 13.);
    const double entry = smooth(.6, 8., drop) * smooth(.005, .25, depth);
    return 1. - (1. - film) * (1. - mass * sqrt(throw_)) * (1. - entry);
}

Wake::Row Wake::contacts(const Frame& f, const Road& road) {
    Row row{};
    const auto& c = f.car;
    const V along(cos(c.h), 0., sin(c.h)), side(-along.z, 0., along.x);
    const double sense = c.v < 0. ? -1. : 1.;
    for (int i = 0; i < sources; ++i) {
        const bool bow = i >= 4;
        const double hand = i % 2 ? 1. : -1.;
        const double x = bow ? (sense > 0. ? c.nose() : -c.tail()) * .976 : c.axle(i);
        const double z = bow ? c.width() * hand * .47 : c.trackOffset(i);
        const V velocity = along * (c.v - c.r * z) + side * (c.vy + c.r * x);
        const double speed = length(velocity);
        const V axis = speed > .2 ? velocity / speed : along * sense;
        const V normal = side * hand;
        const double fall = max(0., -(c.ride.vy + x * c.ride.dp + z * c.ride.db));
        V pos = V(c.frame * glm::dvec4(x, 0., z, 1.));
        double depth, liquid, sediment, fling = 0.;
        if (bow) {
            // Sample ahead of the axle. A dry bank between a wheel and the
            // bumper must not throw water. Exclude bridges and buried decks.
            if (speed < .3 && fall < .6) continue;
            const auto& map = road.world.wild;
            const double mire = exposedMire(map, pos.x, pos.z);
            if (mire <= map.brim && pos.y > 1. && c.patch[0].water <= .001 && c.patch[1].water <= .001 &&
                c.patch[2].water <= .001 && c.patch[3].water <= .001 && map.level(pos.x, pos.z) < -1e5 &&
                map.brook(pos.x, pos.z) < -1e5) continue;
            auto water = road.water(pos.x, pos.z);
            const double sx = (road.world.height(pos.x + 2., pos.z) - road.world.height(pos.x - 2., pos.z)) * .25;
            const double sz = (road.world.height(pos.x, pos.z + 2.) - road.world.height(pos.x, pos.z - 2.)) * .25;
            const double pool = map.puddle(mire) * (1. - smooth(.045, .102, hypot(sx, sz)));
            if (pool > water.depth) {
                water.level = road.world.height(pos.x, pos.z) + pool;
                water.depth = pool;
            }
            const double clearance = clip(.125 + (c.stance.on ? .12 * (c.stance.height - 1.42) : 0.), .09, .26);
            depth = min(water.depth, water.level - pos.y - clearance);
            if (depth < .001 || water.level - pos.y > 1.5) continue;
            pos.y = water.level;
            sediment = smooth(.22, .87, mire);
            liquid = spray(depth, speed, 0., fall);
        } else {
            const auto& w = c.patch[i];
            if (w.water < .003 || w.deck >= 0 || w.spray <= .001 || (f.wreck && f.wreck->lost[i])) continue;
            depth = w.water;
            liquid = w.spray;
            pos.y = w.waterY;
            sediment = smooth(.2, .94, w.mire);
            fling = min(14., max(0., abs(c.drive[i].speed) - speed));
            pos += normal * .11 + axis * min(.22, sqrt(.4 * depth));
        }
        if (liquid < .001) continue;
        const double load = sqrt(1. - exp(-depth * (bow ? 14. : 10.)));
        const double rush = 35. * tanh((speed + .53 * fling) / 35.);
        const double lift = ((bow ? .37 : .44) * rush + .69 * min(10., fall)) * load;
        auto& jet = row[i];
        jet.point = glm::vec4(pos, min(.6, depth));
        jet.flow = glm::vec4(axis.x, axis.z, speed, lift);
        jet.face = glm::vec4(normal.x, normal.z, liquid, sediment);
    }
    return row;
}

namespace {
bool wetRow(const Wake::Row& row) {
    return any_of(row.begin(), row.end(), [](const auto& s) { return s.face.z > .001f; });
}
Wake::Jet between(const Wake::Jet& a, const Wake::Jet& b, float t) {
    // At the shoreline, ramp from zero at the first wet contact. Never
    // interpolate a missing sample's world position from the origin.
    if (a.face.z <= .001f || b.face.z <= .001f) {
        auto s = a.face.z > .001f ? a : b;
        s.face.z *= a.face.z > .001f ? 1.f - t : t;
        return s;
    }
    if (glm::dot(glm::vec2(a.flow), glm::vec2(b.flow)) < .25f) return t < .5f ? a : b;
    return {glm::mix(a.point,b.point,t), glm::mix(a.flow,b.flow,t), glm::mix(a.face,b.face,t)};
}
}
void Wake::advance(const Frame& f, const Road& road) {
    steps.clear();
    sheets.clear();
    const auto& c = f.car;
    const int64_t now = int64_t(floor(f.t * rate + 1e-6));
    const bool reset = !f.live || last < 0. || f.t < last || now - tick > limit ||
                       placement != c.placement || length(c.pos - centre) > 10.;
    if (reset) {
        history.clear();
        area = {};
        until = -1.;
        valid = false;
        previous = {};
        tick = now - 1;
    }
    if (!f.live) { last = -1.; return; }
    const Row current = contacts(f,road);
    if (wetRow(current)) until = f.t + 4.5;
    if (f.t <= until) {
        // Only follow while injecting. Once the vehicle leaves the pool the
        // solver stays with the water, including in a stationary track camera.
        const auto origin = glm::floor(glm::vec2(c.pos.x,c.pos.z) / cell) * cell - .5f * N * cell;
        for (auto k = tick + 1; k <= now; ++k) {
            const double at = double(k) / rate;
            const float t = reset || f.t <= last ? 1.f : float(clip((at - last) / (f.t - last)));
            Row row;
            for (int i = 0; i < sources; ++i) row[i] = between(previous[i],current[i],t);
            const bool active = wetRow(row);
            if (!valid && !active) continue;
            const auto start = active && wetRow(current) ? origin : glm::vec2(area);
            auto& s = steps.emplace_back();
            const auto delta = (start - glm::vec2(area)) / cell;
            s.grid = glm::vec4(start, valid ? delta : glm::vec2(0.f));
            area = {start, 1.f / (N * cell), 1.f};
            if (active) {
                const auto& j = *max_element(row.begin(),row.end(),[](const Jet& a,const Jet& b) {
                    return a.point.w * a.face.z < b.point.w * b.face.z;
                });
                level = j.point.y;
                pit = j.face.w > .35f ? 1.f : 0.f;
            }
            s.water = glm::vec4(valid ? 0.f : 1.f, level, pit, 1.f / rate);
            s.jets = row;
            valid = true;
            history.push_back({row, at, float(c.width())});
            if (history.size() > life) history.pop_front();
        }
        area.w = float(smooth(0., 1.2, until - f.t));
        // Back to front in time. Interpolate adjacent cross sections, then
        // let the GPU break their thin edges into individual droplets.
        for (size_t j = 1; j < history.size(); ++j) {
            const auto& a = history[j-1];
            const auto& b = history[j];
            const double age = f.t - a.time;
            for (int i = 0; i < sources; ++i) {
                const auto& u = a.jets[i];
                const auto& v = b.jets[i];
                if (max(u.face.z, v.face.z) < .015f || age > .10 + .24 * max(u.flow.w,v.flow.w)) continue;
                if (u.face.z > .001f && v.face.z > .001f &&
                    (length(glm::vec3(u.point-v.point)) > 1.4f || glm::dot(glm::vec2(u.flow),glm::vec2(v.flow)) < .25f)) continue;
                sheets.push_back({between(u,v,0.f),between(u,v,1.f),
                                  {float(age),float(fmod(a.time,256.)),float(i),a.span}});
            }
        }
    } else if (valid) {
        history.clear();
        area = {};
        valid = false;
    }
    centre = c.pos;
    placement = c.placement;
    last = f.t;
    tick = now;
    previous = current;
}
} // namespace coast
