// What the tyres and the bumper know of the mountains: ground, water, soil, plants.
#include "wild_parts.h"
#include "road_shelves.h"
#include "bridge_contact.h"
#include "hedge_survey.h"
namespace coast {
MappedFile::MappedFile(const std::filesystem::path& path) {
    file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    if (file == INVALID_HANDLE_VALUE) throw runtime_error("Missing " + path.string());
    LARGE_INTEGER n{};
    GetFileSizeEx(file, &n);
    size = size_t(n.QuadPart);
    view = CreateFileMappingW(file, nullptr, PAGE_READONLY, 0, 0, nullptr);
    if (view) data = static_cast<const char*>(MapViewOfFile(view, FILE_MAP_READ, 0, 0, 0));
    if (!data) throw runtime_error("Unable to read " + path.string());
}
MappedFile::~MappedFile() {
    if (data) UnmapViewOfFile(data);
    if (view) CloseHandle(view);
    if (file != INVALID_HANDLE_VALUE) CloseHandle(file);
}
double WildGround::height(double x, double z) const {
    const double u = (x - x0) / step, v = (z - z0) / step;
    const int i = clamp(int(floor(u)), 0, w - 2), j = clamp(int(floor(v)), 0, h - 2);
    const double a = u - i, b = v - j;
    // The renderer splits every cell along the same diagonal.
    double y = a + b < 1. ? at(i, j) * (1. - a - b) + at(i + 1, j) * a + at(i, j + 1) * b
                          : at(i + 1, j + 1) * (a + b - 1.) + at(i + 1, j) * (1. - b) + at(i, j + 1) * (1. - a);
    for (const auto& shelf : shelves) y = shelf.ground(x, z, y);
    return y;
}

void WildSurvey::load() {
    auto part = openPart("land");
    const auto& l = part.db.at("land");
    auto& g = ground;
    g.x0 = l.at("x0");
    g.z0 = l.at("z0");
    g.step = l.at("step");
    g.w = l.at("w");
    g.h = l.at("h");
    g.left = l.at("rect")[0];
    g.right = l.at("rect")[1];
    g.north = l.at("rect")[2];
    g.heights = part.at<uint16_t>(l.at("heights"));
    g.ranges = part.at<float>(l.at("ranges"));
    file = move(part.file);
    db = move(part.db);
    for (const auto& v : db.at("lakes"))
        lakes.push_back({v.at("name"), v.at("x"), v.at("z"), v.at("a"), v.at("b"), v.at("yaw"), v.at("level")});

    for (const auto& way : db.value("links", Json::array())) {
        auto& to = links.emplace_back();
        for (const auto& p : way) to.emplace_back(p.at(0).get<double>(), p.at(2).get<double>());
    }

    auto chart = openPart("maps");
    const auto& s = chart.db.at("drive");
    soilW = s.at("w");
    soilH = s.at("h");
    soils = chart.at<uint8_t>(s.at("data"));
    if (chart.db.contains("give")) gives = chart.at<uint8_t>(chart.db.at("give").at("data"));
    for (const auto& p : chart.db.value("pits", Json::array())) pits.push_back({p[0], p[1], p[2], p[3], p[4], p[5], p[6]});
    maps = move(chart.file);

    const auto places = openPart("sites");
    gardens.clear();
    if (places.db.contains("gardens"))
        for (const auto& g : places.db.at("gardens"))
            gardens.push_back({g[0].get<std::string>(),{g[1],g[2],g[3]},g[4]});
    moorings.clear();
    if (places.db.contains("marina"))
        for (const auto& b : places.db.at("marina").at("hulls"))
            moorings.push_back({{b[0], b[1], b[2]}, b[3], b[4], b[5], b[6]});
    auto deck = std::make_shared<BridgeContact>();
    deck->read(places);
    surveyHedges(places,*this);
    bridges = move(deck);
    const auto* walls = places.at<Box>(places.db.at("boxes"));
    boxes.assign(walls, walls + places.db.at("boxCount").get<size_t>());
    if (places.db.contains("weak")) {
        const auto* w = places.at<uint32_t>(places.db.at("weak"));
        for (size_t k = 0; k < places.db.at("weakCount").get<size_t>(); ++k) weak[int(w[2 * k])] = int(w[2 * k + 1]);
    }
    const auto* run = places.at<Reach>(places.db.at("streams"));
    reaches.assign(run, run + places.db.at("streamCount").get<size_t>());
    for (int k = 0; k < int(reaches.size()); ++k)
        brooks[int(floor((reaches[k].z - ground.z0) / cell)) * 4096 + int(floor((reaches[k].x - ground.x0) / cell))].push_back(k);
    for (const auto& f : places.db.value("falls", Json::array())) cascades.push_back({f.at("centre")[0], f.at("centre")[1], f.at("centre")[2]});
    for (const auto& v : places.db.value("lamps", Json::array())) lights.push_back({v.at(0), v.at(1), v.at(2)});
    if (const auto o = places.db.value("organ", Json::array()); o.size() == 4) organ = {o[0], o[1], o[2]}, organYaw = o[3];
    for (const auto& v : places.db.value("stands", Json::array())) carParks.push_back({{v[0], v[1], v[2]}, v[3], v[4]});
    for (const auto& v : places.db.value("services", Json::array())) services.push_back({v.at("kind"), v.value("zone", 0), {v.at("at")[0], v.at("at")[1], v.at("at")[2]}, v.at("yaw")});
    if (places.db.contains("spots")) {
        const auto* e = places.at<Errand>(places.db.at("spots"));
        errands.assign(e, e + places.db.at("spotCount").get<size_t>());
    }
    for (const auto& f : places.db.at("finds")) finds.push_back({f.at("name"), f.at("note"), f.at("x"), f.at("z"), f.at("r")});

    // Trunk thickness at bumper height and the box of every boulder, read off the models themselves.
    const auto models = openPart("plants");
    struct Vertex {
        glm::vec3 p;
        glm::vec2 uv;
        int8_t n[4];
        uint8_t d[4];
    };
    static_assert(sizeof(Vertex) == 28);
    const auto* vertices = models.at<Vertex>(models.db.at("vertices"));
    const auto* indices = models.at<uint32_t>(models.db.at("indices"));
    for (const auto& m : models.db.at("models")) {
        if (m.at("image").get<int>() == -2) break; // flowers never stop a car
        Body b;
        b.name = m.at("name");
        b.scale = m.at("scale");
        b.height = m.at("height");
        b.spread = m.at("radius");
        const auto& l = m.at("lods")[0];
        const auto* tri = indices + l[0].get<size_t>();
        const auto* v = vertices + l[2].get<size_t>();
        const size_t n = l[1].get<size_t>();
        b.low = glm::dvec3(1e6);
        b.high = glm::dvec3(-1e6);
        vector<glm::dvec2> ring;
        const double cut = .8 / b.scale;
        for (size_t i = 0; i < n; i += 3) {
            const Vertex* c[] = {v + tri[i], v + tri[i + 1], v + tri[i + 2]};
            for (auto* q : c) b.low = glm::min(b.low, glm::dvec3(q->p)), b.high = glm::max(b.high, glm::dvec3(q->p));
            if (c[0]->n[3] > 60) continue; // leaves
            for (int k = 0; k < 3; ++k) {
                const auto a = c[k]->p, d = c[(k + 1) % 3]->p;
                if ((a.y - cut) * (d.y - cut) < 0.) {
                    const auto q = glm::mix(a, d, (float(cut) - a.y) / (d.y - a.y));
                    ring.push_back({q.x, q.z});
                }
            }
        }
        if (ring.size() > 3) {
            glm::dvec2 mid{0};
            for (auto q : ring) mid += q / double(ring.size());
            vector<double> r;
            for (auto q : ring) r.push_back(length(q - mid));
            nth_element(r.begin(), r.begin() + r.size() / 2, r.end());
            b.trunk = r[r.size() / 2];
        } else b.trunk = b.height * .016;
        bodies.push_back(b);
    }
    auto wood = openPart("woods");
    cellsX = int(ceil(ground.w * ground.step / cell));
    cellsZ = int(ceil(ground.h * ground.step / cell));
    const char* names[] = {"trees", "shrubs", "rocks"};
    for (int k = 0; k < 3; ++k) {
        auto& stand = stands[k];
        const auto& list = wood.db.at(names[k]);
        stand.count = list.at("count");
        const auto* packed = wood.at<Plant>(list.at("data"));
        stand.data.assign(packed, packed + stand.count);
        if (k == Shrubs || k == Trees) {
            // Append before spatial sorting so contact, snow and damage
            // keep the same identifiers for all of the original plants.
            const auto patch = openPart("pastures");
            if (patch.db.at("textures").at("pastures").at("layers") != 3)
                throw runtime_error("Rebuild pasture data with tools/karta/pastures.py");
            const auto& region = patch.db.at(names[k]);
            const size_t bytes = region.at(1);
            if (stand.count >= block || bytes % sizeof(Plant) || bytes / sizeof(Plant) >= block - stand.count)
                throw runtime_error("Invalid pasture plant count");
            const auto* extra = patch.at<Plant>(region);
            stand.data.insert(stand.data.end(), extra, extra + bytes / sizeof(Plant));
            stand.count = stand.data.size();
        }
        // Outcrops, forest floor and wood edges of tools/karta/sastav.py. They come last, so every older plant keeps its number.
        if (hasPart("sastav")) {
            const auto patch = openPart("sastav");
            const auto& region = patch.db.at(names[k]);
            const size_t bytes = region.at(1);
            if (stand.count >= block || bytes % sizeof(Plant) || bytes / sizeof(Plant) >= block - stand.count)
                throw runtime_error("Invalid composed plant count. Rebuild tools/karta/sastav.py");
            const auto* extra = patch.at<Plant>(region);
            stand.data.insert(stand.data.end(), extra, extra + bytes / sizeof(Plant));
            stand.count = stand.data.size();
        }
        if (stand.count >= block) throw runtime_error("Too many plants");
        auto place = [&](size_t i) {
            const auto& p = stand.data[i].p;
            return clamp(int((p.z - ground.z0) / cell), 0, cellsZ - 1) * cellsX + clamp(int((p.x - ground.x0) / cell), 0, cellsX - 1);
        };
        stand.start.assign(size_t(cellsX) * cellsZ + 1, 0);
        for (size_t i = 0; i < stand.count; ++i) ++stand.start[place(i) + 1];
        for (size_t i = 1; i < stand.start.size(); ++i) stand.start[i] += stand.start[i - 1];
        auto cursor = stand.start;
        stand.order.resize(stand.count);
        for (size_t i = 0; i < stand.count; ++i) stand.order[cursor[place(i)]++] = uint32_t(i);
    }
    // Keep a small, deterministic sample of the actual foliage triangles
    // per model. A snapped trunk sheds snow where it had branches, not
    // from a cylinder centred on the collision proxy.
    vector<bool> loaded(bodies.size());
    for (const auto& tree : stands[Trees].data) {
        const auto k=tree.kind();
        if (loaded[k]) continue;
        loaded[k]=true;
        auto& body=bodies[k];
        const auto& lod=models.db.at("models")[k].at("lods")[0];
        const auto* tri=indices+lod[0].get<size_t>();
        const auto* v=vertices+lod[2].get<size_t>();
        const size_t n=lod[1].get<size_t>();
        vector<glm::vec3> points;
        for (size_t i=0; i+2<n; i+=3) {
            if (v[tri[i]].n[3]<=60) continue;
            const auto p=(v[tri[i]].p+v[tri[i+1]].p+v[tri[i+2]].p)/3.f;
            if (p.y>body.height*.26) points.push_back(p);
        }
        const size_t count=min<size_t>(points.size(),128);
        for (size_t i=0; i<count; ++i) body.skin.push_back(points[i*points.size()/count]);
    }
    for (const auto& rock : stands[Rocks].data) {
        auto& b = bodies.at(rock.kind());
        if (!b.skin.empty()) continue;
        const auto& l = models.db.at("models")[rock.kind()].at("lods")[1];
        const auto* tri = indices + l[0].get<size_t>();
        const auto* v = vertices + l[2].get<size_t>();
        for (size_t i = 0; i < l[1].get<size_t>(); ++i) b.skin.push_back(v[tri[i]].p);
    }
}
WildSurvey::Soil WildSurvey::soil(double x, double z) const {
    const double u = clamp((x - ground.x0) / 4., 0., soilW - 1.001), v = clamp((z - ground.z0) / 4., 0., soilH - 1.001);
    const int i = int(u), j = int(v);
    const double a = u - i, b = v - j;
    double q[4];
    for (int k = 0; k < 4; ++k) {
        auto at = [&](int x, int y) { return double(soils[4 * (size_t(y) * soilW + x) + k]) / 255.; };
        q[k] = (at(i, j) * (1. - a) + at(i + 1, j) * a) * (1. - b) + (at(i, j + 1) * (1. - a) + at(i + 1, j + 1) * a) * b;
    }
    return {q[0], q[1], q[2], q[3]};
}
double WildSurvey::mire(double x, double z, double* beach) const {
    if (!gives) return 0.;
    const double u = clamp((x - ground.x0) / 4. - .25, 0., soilW - 1.001), v = clamp((z - ground.z0) / 4. - .25, 0., soilH - 1.001); // where the picture reads it
    const int i = int(u), j = int(v);
    const double a = u - i, b = v - j;
    const auto at = [&](int k) {
        const auto q = [&](int x, int y) { return double(gives[4 * (size_t(y) * soilW + x) + k]) / 255.; };
        return (q(i, j) * (1. - a) + q(i + 1, j) * a) * (1. - b) + (q(i, j + 1) * (1. - a) + q(i + 1, j + 1) * a) * b;
    };
    if (beach) *beach = at(1);
    return at(0);
}
double WildSurvey::canopy(double x, double z) const {
    const auto& t = stands[Trees];
    if (t.start.empty()) return 0.;
    const double u = (x - ground.x0) / cell - .5, v = (z - ground.z0) / cell - .5;
    const int i = int(floor(u)), j = int(floor(v));
    auto count = [&](int a, int b) {
        if (a < 0 || b < 0 || a >= cellsX || b >= cellsZ) return 0.;
        const size_t k = size_t(b) * cellsX + a;
        return min(12., double(t.start[k + 1] - t.start[k]));
    };
    const double a = u - i, b = v - j;
    const double stems = (count(i, j) * (1. - a) + count(i + 1, j) * a) * (1. - b) + (count(i, j + 1) * (1. - a) + count(i + 1, j + 1) * a) * b;
    const double t01 = clamp((stems - 1.5) / 5.5, 0., 1.);
    return t01 * t01 * (3. - 2. * t01);
}
double WildSurvey::level(double x, double z) const {
    for (const auto& l : lakes) {
        const double dx = x - l.x, dz = z - l.z, r = max(l.a, l.b) * 1.6;
        if (dx * dx + dz * dz > r * r) continue;
        const double c = cos(l.yaw), s = sin(l.yaw), u = (c * dx + s * dz) / l.a, v = (c * dz - s * dx) / l.b;
        if (u * u + v * v < 2.1) return l.level;
    }
    return -1e6;
}
double WildSurvey::brook(double x, double z) const {
    const double u = (x - ground.x0) / cell, v = (z - ground.z0) / cell;
    double level = -1e6, best = 1e9;
    for (int j = int(floor(v - .2)); j <= int(floor(v + .2)); ++j)
        for (int i = int(floor(u - .2)); i <= int(floor(u + .2)); ++i) {
            const auto it = brooks.find(j * 4096 + i);
            if (it == brooks.end()) continue;
            for (int k : it->second) {
                const auto& r = reaches[k];
                const double a = x - r.x, b = z - r.z, d = a * a + b * b, w = max(1.1, double(r.half));
                if (d < best && d < w * w) best = d, level = r.level;
            }
        }
    return level;
}

double WildSurvey::stream(double x, double z, glm::dvec3* at) const {
    const int i0 = int(floor((x - ground.x0) / cell)), j0 = int(floor((z - ground.z0) / cell));
    double best = 1e3;
    for (int j = j0 - 3; j <= j0 + 3; ++j) for (int i = i0 - 3; i <= i0 + 3; ++i) {
        const auto it = brooks.find(j * 4096 + i);
        if (it == brooks.end()) continue;
        for (int k : it->second) {
            const auto& r = reaches[k];
            const double d = max(0., hypot(x - r.x, z - r.z) - r.half);
            if (d < best) { best = d; if (at) *at = glm::dvec3(r.x, r.level, r.z); }
        }
    }
    return best;
}
} // namespace coast
