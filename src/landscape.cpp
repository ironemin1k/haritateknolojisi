// The ground and what stands on it.
#include "world_parts.h"
namespace coast {

namespace {
// Normal impact work to release a section, in joules. Loose furniture can
// also topple under sustained pressure from a bumper.
double toughness(const string& kind, V half) {
    if (kind == "scooter")
        return 3250.;
    if (kind == "parasol")
        return 980;
    if (kind == "lounger" || kind == "chair")
        return 420;
    if (kind == "net")
        return 230;
    if (kind == "stall")
        return 4350.;
    if (kind == "stake")
        return 8250.;
    if (kind == "vinepost")
        return 1350. * clip(half.x / .04, .85, 1.6);
    if (kind == "fence")
        return 2450. * clip(half.x / 1.5, .7, 1.5);
    if (kind == "slab")
        return 142000. * clip(half.x * half.y, .67, 1.8);
    if (kind == "lemon")
        return 4300.;
    if (kind == "bistro")
        return 820.;
    if (kind == "gravel")
        return 15;
    if (kind == "bollard")
        return 86000;
    if (kind == "coping")
        return 15200. * clip(half.x / .575, .37, 1.) * (half.y / .155);
    if (kind == "pot")
        return 1100;
    if (kind == "marker")
        return 720.;
    if (kind == "sign")
        return 5400.;
    if (kind == "barrel")
        return 3300.;
    if (kind == "creel")
        return 1040.;
    if (kind == "fishbox")
        return 680.;
    if (kind == "rail")
        return 57400;
    if (kind == "implement")
        return 1e12; // Chocked equipment. Keep the chassis at its working site.
    if (kind == "bale")
        return 17900.;
    if (kind == "hut")
        return 71600;
    if (kind == "shutter")
        return 64000.; // a leaf of a door, held by the house behind it
    if (kind == "lamp")
        return 75300;
    if (kind == "wall")
        return 157000 * clip(half.x / 1.28, .72, 1.38);
    if (kind == "lining")
        return 594000. * clip(half.x / .8, .83, 1.43);
    if (kind == "masonry")
        return 490000 * clip(half.x / 1.33, .8, 1.38);
    if (kind == "tower")
        return 2500000;
    if (kind == "upper" || kind == "finish")
        return 1650000 * clip(half.x * half.z / 16., .8, 2.);
    if (kind == "stone")
        return 272000;
    if (kind == "rim")
        return 82000. * clip(half.z / .26, .82, 1.24);
    if (kind == "pool" || kind == "driftwood")
        return 0.;
    if (kind == "pile")
        return 32600.;
    if (kind == "deck")
        return 10400.;
    if (kind == "rope")
        return 35.;
    if (kind == "tree" || kind == "garden")
        return 265000 * clip(half.x * half.x / .05, .19, 4.);
    if (kind == "rock")
        return 423000 * clip(half.x * half.y, .1, 6.);
    throw runtime_error("Unknown world material " + kind);
}

} // namespace
void Road::Landscape::load(const Assets&) {
    wild.load();
    lamps.clear();
    for (const auto& v : wild.lights) lamps.push_back({-1, V(v)});
    wild.settle([&](double x, double z) { return height(x, z); });
    const auto& g = wild.ground;
    for (size_t k = 0; k < wild.boxes.size(); ++k)
        blocks[int(floor((wild.boxes[k].x - g.x0) / WildSurvey::cell)) + 4096 * int(floor((wild.boxes[k].z - g.z0) / WildSurvey::cell))].push_back(int(k));
}
double Road::Landscape::height(double x, double z) const { if (Road::proving) return Road::plain;  return wild.surface(x, z); }

void Road::Landscape::grow(double x, double z) const {
    const auto& g = wild.ground;
    if (!g) return;
    constexpr double cell = WildSurvey::cell;
    const int i0 = int(floor((x - g.x0) / cell)), j0 = int(floor((z - g.z0) / cell));
    auto* self = const_cast<Landscape*>(this);
    for (int j = max(0, j0 - 2); j <= min(wild.cellsZ - 1, j0 + 2); ++j)
        for (int i = max(0, i0 - 2); i <= min(wild.cellsX - 1, i0 + 2); ++i) {
            const int at = j * wild.cellsX + i;
            if (!self->grown.insert(at).second) continue;
            // Masonry stands for good.
            const auto built = blocks.find(i + 4096 * j);
            for (size_t n = 0; built != blocks.end() && n < built->second.size(); ++n) {
                const int k = built->second[n];
                if (const int w = wild.weakness(k); w >= 1 && w <= 5) continue; // lom.cpp stands them up
                const auto& b = wild.boxes[k];
                Object o{};
                o.cosine = cos(b.yaw);
                o.sine = sin(b.yaw);
                o.kind = "rock";
                o.buffer = WildSurvey::buffer;
                o.first = 3 * WildSurvey::block + int(k);
                o.count = 1;
                o.building = -1;
                o.half = V(b.hx, b.hy, b.hz);
                o.centre = V(b.x, b.y, b.z);
                o.energy = 1e12;
                auto& matrix = self->stems.emplace_back();
                const glm::mat4 packed(glm::translate(M(1.), o.centre) * glm::rotate(M(1.), double(b.yaw), up));
                memcpy(matrix.data(), glm::value_ptr(packed), sizeof matrix);
                o.source = matrix.data();
                const int id = int(objects.size());
                self->objects.push_back(o);
                const double reach = 3.45 + hypot(o.half.x, o.half.z);
                for (int c = int(floor((o.centre.z - reach) / 12.)); c <= int(floor((o.centre.z + reach) / 12.)); ++c)
                    for (int d = int(floor((o.centre.x - reach) / 12.)); d <= int(floor((o.centre.x + reach) / 12.)); ++d)
                        self->cells[d + 4096 * c].push_back(id);
            }
            for (int list = 0; list < 3; ++list) {
                const auto& stand = wild.stands[list];
                for (uint32_t k = stand.start[at]; k < stand.start[at + 1]; ++k) {
                    const auto index = stand.order[k];
                    const auto& plant = stand.data[index];
                    const auto& body = wild.bodies.at(plant.kind());
                    const double size = plant.scale() * body.scale, yaw = plant.yaw();
                    const V root(plant.p);
                    const M frame = glm::translate(M(1.), root) * glm::rotate(M(1.), yaw, up) * glm::scale(M(1.), V(size));
                    const int instance = list * WildSurvey::block + int(index);
                    if (list == WildSurvey::Rocks) {
                        V half = (body.high - body.low) * .5 * size, middle = V(frame * glm::dvec4((body.low + body.high) * .5, 1.));
                        half *= V(.86, .94, .86);
                        // A tyre climbs what stays under the sill.
                        if (middle.y + half.y < height(middle.x, middle.z) + .24) {
                            if (half.y < .06) continue;
                            auto& matrix = self->stems.emplace_back();
                            const glm::mat4 packed(frame);
                            memcpy(matrix.data(), glm::value_ptr(packed), sizeof matrix);
                            const int cx = int(floor(middle.x / 12.)), cz = int(floor(middle.z / 12.));
                            self->pebbles[cx + 4096 * cz].push_back({instance, middle, half, yaw, matrix.data()});
                            continue;
                        }
                    }
                    auto& matrix = self->stems.emplace_back();
                    const glm::mat4 packed(frame);
                    memcpy(matrix.data(), glm::value_ptr(packed), sizeof matrix);
                    if (list == WildSurvey::Shrubs) {
                        self->vegetation[key(root.x, root.z)].push_back(int(plants.size()));
                        self->plants.push_back({WildSurvey::buffer, instance, matrix.data(), float(clip(body.spread * size * .56, .1, 1.9)),
                                                float(body.height * size), false});
                        continue;
                    }
                    Object o{};
                    o.cosine = cos(yaw);
                    o.sine = sin(yaw);
                    o.buffer = WildSurvey::buffer;
                    o.first = instance;
                    o.count = 1;
                    o.building = -1;
                    o.source = matrix.data();
                    if (list == WildSurvey::Trees) {
                        const double radius = clip(body.trunk * size, .055, .7), half = body.height * size * .5;
                        o.kind = "tree";
                        o.cosine = 1.;
                        o.sine = 0.;
                        o.half = V(radius, half, radius);
                        o.centre = root + up * half;
                        o.energy = toughness(o.kind, o.half);
                        o.tipRadius = float(radius * .3);
                    } else {
                        o.kind = "rock";
                        o.half = (body.high - body.low) * .5 * size * V(.86, .94, .86);
                        o.centre = V(frame * glm::dvec4((body.low + body.high) * .5, 1.));
                        o.energy = 1e12;
                    }
                    const int id = int(objects.size());
                    self->objects.push_back(o);
                    const double reach = 3.45 + hypot(o.half.x, o.half.z);
                    for (int c = int(floor((o.centre.z - reach) / 12.)); c <= int(floor((o.centre.z + reach) / 12.)); ++c)
                        for (int d = int(floor((o.centre.x - reach) / 12.)); d <= int(floor((o.centre.x + reach) / 12.)); ++d)
                            self->cells[d + 4096 * c].push_back(id);
                }
            }
        }
}

double Road::Landscape::pebble(double x, double z, double y) const {
    double top = y;
    for (int cz = int(floor((z - 1.) / 12.)); cz <= int(floor((z + 1.) / 12.)); ++cz)
        for (int cx = int(floor((x - 1.) / 12.)); cx <= int(floor((x + 1.) / 12.)); ++cx) {
            const auto it = pebbles.find(cx + 4096 * cz);
            if (it == pebbles.end()) continue;
            for (const auto& p : it->second) {
                // The spatial hash is two-dimensional. A stone on the
                // mountainside must not lift a tyre in the tunnel below.
                if (p.away || p.centre.y - p.half.y > y + .30 || p.centre.y + p.half.y <= y) continue;
                const double dx = x - p.centre.x, dz = z - p.centre.z, c = cos(p.yaw), s = sin(p.yaw), u = (c * dx - s * dz) / p.half.x, v = (s * dx + c * dz) / p.half.z, d = u * u + v * v;
                if (d < 1.) top = max(top, min(y + .30, p.centre.y + p.half.y * sqrt(1. - d) * .94));
            }
        }
    return top;
}
double Farm::trunkLift(double x, double z, double ground) const {
    auto cell = fallen.find(road.world.key(x, z));
    if (cell == fallen.end())
        return 0.;
    double lift = 0.;
    for (const auto& seg : cell->second) {
        double dx = x - seg.start.x, dz = z - seg.start.z;
        double t = clip((dx * seg.span.x + dz * seg.span.z) * seg.invLength2);
        double radius = mix(seg.rootRadius, seg.tipRadius, t);
        double d = hypot(dx - seg.span.x * t, dz - seg.span.z * t);
        if (d >= radius + .33)
            continue;
        double top = seg.start.y + seg.span.y * t + radius - ground;
        // Rooted stumps are vertical from the soil to the fracture.
        // Only a fallen shaft can be high enough to drive underneath.
        const bool stump = seg.invLength2 == 0.;
        if (top > 0. && (stump || top < 2. * radius + .46))
            lift = max(lift, min(.35, top) * smooth(radius + .33, 0., d));
    }
    return lift;
}

// The seabed remains in the terrain field. A wheel or a loose object
// approaching a plank from below must not be lifted through it.
int Farm::deckAt(double x, double z, double bottom, double& height) const {
    const auto& w = road.world;
    if (x < w.pierMin.x || x > w.pierMax.x || z < w.pierMin.z || z > w.pierMax.z)
        return -1;
    auto cell = w.deckCells.find(w.key(x, z));
    if (cell == w.deckCells.end())
        return -1;
    for (int id : cell->second) {
        const auto& o = w.objects[id];
        double dx = x - o.centre.x, dz = z - o.centre.z;
        if (abs(dx) > o.half.x || dz < -o.half.z || dz >= o.half.z)
            continue;
        double y = o.centre.y + o.half.y + dz * o.lean;
        auto b = impacts.find(id);
        if (b != impacts.end()) {
            if (b->second.broken())
                continue;
            y += b->second.lift + b->second.tilt * dx;
        }
        if (bottom < y - .48)
            continue;
        height = y;
        return id;
    }
    return -1;
}

double Farm::debrisFloor(V pos) const {
    // The stone quay is a mesh over the terrain. The coarse ground
    // raster slopes down before the vertical face at the water's edge.
    if (onQuay(pos)) {
        double level = 2.66;
        if (pos.z > 35.)
            copingAt(pos.x, pos.z, .19, level);
        return level;
    }
    double y;
    if (deckAt(pos.x, pos.z, pos.y, y) >= 0)
        return y;
    auto n = road.nearest(pos.x, pos.z, pos.y);
    if (road.bridge(n.s) && pos.y < road.at(n.s).y - 1.2)
        return road.world.height(pos.x, pos.z);
    return road.ground(pos.x, pos.z, n);
}

void Farm::planks(Car& car, Road::Footprint& tyres, double rain) {
    const auto& w = road.world;
    if (car.x < w.pierMin.x - 3. || car.x > w.pierMax.x + 3. || car.z < w.pierMin.z - 3. ||
        car.z > w.pierMax.z + 3.) {
        for (auto& patch : car.patch)
            patch.deck = -1;
        return;
    }
    const double c = cos(car.h), s = sin(car.h);
    for (int i = 0; i < 4; ++i) {
        auto& patch = car.patch[i];
        int previous = patch.deck;
        double a = car.axle(i), t = car.trackOffset(i);
        double x = car.x + c * a - s * t, z = car.z + s * a + c * t;
        const auto& r = car.ride;
        double y = r.active ? r.y + a * r.pitch + t * r.bank : 1e5;
        patch.deck = deckAt(x, z, y, patch.deckY);
        if (patch.deck < 0)
            continue;
        const auto& o = w.objects[patch.deck];
        if (!r.active || y < patch.deckY + .24) {
            auto& b = impacts[patch.deck];
            if (!b.moving)
                wake(patch.deck, b);
            double load = clip(r.support[i], 0., 3.) * car.impactMass * .0024525;
            double edge = clip((x - o.centre.x) * b.unsupported / o.half.x);
            b.pressure += load * (1. + edge * 1.4);
            b.delay = .6;
            double drop = r.active ? max(0., (car.v * s + car.vy * c) * o.lean - r.vy - r.dp * a - r.db * t) : 0.;
            if ((previous != patch.deck || r.airborne()) && y <= patch.deckY + .09 && drop > 2.1 &&
                b.contactDelay <= 0.) {
                b.damage += .125 * car.impactMass * drop * drop / o.energy;
                b.contactDelay = .29;
            }
            if (edge > .25)
                b.damage += edge * load * stepTime * .32;
            if (b.broken()) {
                fracture(patch.deck, V(c, 0, s), V(x, patch.deckY, z), max(2., drop));
                patch.deck = -1;
                continue;
            }
            if (previous != patch.deck && i % 2 == 0 && load > .35 && abs(car.v) > 1.) {
                source = V(x, patch.deckY, z);
                knock = max(knock, clip(.026 * load + .006 * abs(car.v), .04, .27));
            }
        }
    }
    for (int i = 0; i < 4; ++i) {
        auto& patch = car.patch[i];
        if (patch.deck < 0)
            continue;
        auto state = impacts.find(patch.deck);
        if (state != impacts.end() && state->second.broken()) {
            patch.deck = -1;
            continue;
        }
        tyres.dirt -= tyres.soil[i] * .25;
        tyres.turf -= tyres.grass[i] * .25;
        tyres.grass[i] = tyres.soil[i] = tyres.sand[i] = tyres.depth[i] = 0.;
        tyres.wet[i] = clip(rain);
        tyres.film[i] = 0.; // water below the timber does not sit on its deck
    }
}

} // namespace coast
