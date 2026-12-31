// The road network: where a point lies on it, its surface, water and routes.
#include "game.h"
#include "relief.h"
#include "stream.h"
#include "surface.h"
#include "wild.h"
#include "bridge_contact.h"
#include "paving.h"
#include <queue>
namespace coast {

namespace {
// Collision boxes for rail sections extend beyond their ends. Fit only the intruding
// end or face against the swept road edge, leaving the rest of the barrier solid.
void fitVerge(Road& road) {
    auto& wild = road.world.wild;
    int fitted = 0;
    const auto& g = wild.ground;
    // Check all approaches, including a road passing under another road.
    // Use the existing spatial index. Centre dividers belong on motorways.
    for (const auto& way : road.ways) {
        for (double d = way.base + .5; d < way.end(); d += .5) {
            if (road.stretch(d)) continue;
            const auto p = road.at(d);
            const int col = int(floor((p.x-g.x0)/WildSurvey::cell)), row = int(floor((p.z-g.z0)/WildSurvey::cell));
            for (int j = row-1; j <= row+1; ++j) for (int i = col-1; i <= col+1; ++i) {
                auto cell = road.world.blocks.find(i + j*4096);
                if (cell == road.world.blocks.end()) continue;
                for (int id : cell->second) {
                    auto& b = wild.boxes[id];
                    const double dx=b.x-p.x, dz=b.z-p.z, reach=p.hw+b.hx+b.hz;
                    if (abs(dx)>reach || abs(dz)>reach || b.y+b.hy<p.y-1. || b.y-b.hy>p.y+3.) continue;
                    const double u=dx*(-p.hz)+dz*p.hx;
                    if (way.kind == Road::Motorway && abs(u)<1. || abs(dx*p.hx+dz*p.hz)>b.hx+b.hz) continue;
                    const int type = wild.weakness(id);
                    if (type > 0 && type < 6) continue;
                    const double c=cos(b.yaw), s=sin(b.yaw);
                    // Intersect the full cross-section with both local slabs. A single
                    // projection of the centre misses the tips of thin, angled rails.
                    double lo=-.91*p.hw, hi=.91*p.hw;
                    auto slab = [&](double origin, double axis, double half) {
                        if (abs(axis)<1e-7) return abs(origin)<half;
                        const double a=(-half-origin)/axis, b=(half-origin)/axis;
                        lo=max(lo,min(a,b)), hi=min(hi,max(a,b));
                        return lo<hi;
                    };
                    if (!slab(-c*dx+s*dz, -c*p.hz-s*p.hx, b.hx) ||
                        !slab(-s*dx-c*dz, -s*p.hz+c*p.hx, b.hz)) continue;
                    const double across=clip(u, lo+.001*(hi-lo), hi-.001*(hi-lo));
                    const double top=p.y+road.surface(d,across,p.bank);
                    if (b.y+b.hy<=top+.28 || b.y-b.hy>=top+1.6) continue;
                    const double rx=-dx-across*p.hz, rz=-dz+across*p.hx;
                    const double x=c*rx-s*rz, z=s*rx+c*rz;
                    const double mx=b.hx-abs(x), mz=b.hz-abs(z);
                    if (mx<=0. || mz<=0.) continue;
                    // Keep footings under the deck. Otherwise shorten the overlapping end.
                    if (b.hy>3. && b.y<top && b.y+b.hy<top+1.5) {
                        const float cut = float((b.y+b.hy-top+.05)*.5);
                        b.hy-=cut, b.y-=cut;
                    } else {
                        const bool along=mx/b.hx<mz/b.hz;
                        const double axis = along ? -c*p.hz-s*p.hx : -s*p.hz+c*p.hx;
                        const double end = (along?x:z)*axis > 0. ? lo : hi;
                        const double intrusion = (along?mx:mz) + abs(axis*(end-across));
                        const double cut=.5*(intrusion+.04);
                        if (cut > (along?b.hx:b.hz)-.05) {
                            // A feeder passing above a central divider must keep its own surface.
                            if (b.y < top && b.y+b.hy < top+.8 && b.y-b.hy < top-.12) {
                                const float trim = float((b.y+b.hy-top+.04)*.5);
                                b.hy -= trim, b.y -= trim;
                            }
                            continue;
                        }
                        const double shift=(along?x:z)<0. ? cut : -cut;
                        if (along) b.hx-=float(cut), b.x+=float(c*shift), b.z-=float(s*shift);
                        else b.hz-=float(cut), b.x+=float(s*shift), b.z+=float(c*shift);
                    }
                    ++fitted;
                    if (GetEnvironmentVariableA("COAST_TRACE",nullptr,0))
                        cerr << "Verge " << way.name << " " << id << " offsets " << u << " size " << b.hx << " " << b.hy << " " << b.hz << endl;
                }
            }
        }
    }
    cerr << "Roadside collision boxes fitted: " << fitted << endl;
}
}
Road::Road(const Assets& a) {
    if (a.db.value("mapVersion", 0) != mapVersion) throw runtime_error("The map data belong to another version. Run setup.ps1");
    for (int i = 0; i < 512; i++) perm[i] = a.db["perm"][i];
    for (int i = 0; i < 256; i++) val[i] = a.db["val"][i];
    ifstream f("data/wild/roads.json", ios::binary);
    if (!f) throw runtime_error("Missing data/wild/roads.json");
    const auto db = Json::parse(f);
    store = make_shared<MappedFile>("data/wild/roads.bin");
    const auto& line = db.at("line");
    const size_t total = line.at(1).get<size_t>() / sizeof(Mark);
    if (line.at(0).get<size_t>() + line.at(1).get<size_t>() > store->size) throw runtime_error("Incomplete roads.bin");
    marks = reinterpret_cast<const Mark*>(store->data + line.at(0).get<size_t>());
    unordered_map<string, int> names;
    for (const auto& r : db.at("roads")) {
        Way w;
        w.name = r.at("name");
        const string label = r.at("label");
        w.label.resize(MultiByteToWideChar(CP_UTF8, 0, label.data(), int(label.size()), nullptr, 0));
        MultiByteToWideChar(CP_UTF8, 0, label.data(), int(label.size()), w.label.data(), int(w.label.size()));
        w.kind = Kind(r.at("kind").get<int>());
        w.old = r.at("old");
        w.first = r.at("first"), w.count = r.at("count");
        w.base = ways.size() * span, w.length = (w.count - 1) * step;
        if (w.first + w.count > int(total) || w.count < 3 || w.length >= span) throw runtime_error("Invalid road " + w.name);
        for (const auto& k : r.at("spans")) w.spans.push_back({k[0].get<int>() == 1, w.base + k[1].get<double>() * step, w.base + k[2].get<double>() * step});
        if (r.contains("accesses")) for (const auto& entry : r.at("accesses")) {
            const double from = entry.at(0), to = entry.at(1);
            const int side = entry.at(2);
            if (!(from >= 0. && from < to && to <= w.length && (side == -1 || side == 1)))
                throw runtime_error("Invalid access on " + w.name);
            w.accesses.push_back({w.base + from, w.base + to, side});
        }
        names[w.name] = int(ways.size());
        ways.push_back(move(w));
    }
    meetingsOf.resize(ways.size());
    auto meet = [&](double p, double q) {
        const int a = indexOf(p), b = indexOf(q);
        if (a == b) return;
        for (int k : meetingsOf[a])
            if (abs(meetings[k].a - p) + abs(meetings[k].b - q) < 30. || abs(meetings[k].b - p) + abs(meetings[k].a - q) < 30.) return;
        meetingsOf[a].push_back(int(meetings.size()));
        meetingsOf[b].push_back(int(meetings.size()));
        meetings.push_back({p, q});
    };
    int k = 0;
    for (const auto& r : db.at("roads")) {
        const auto& w = ways[k++];
        for (int e = 0; e < 2; ++e)
            if (const auto& j = r.at("joins")[e]; !j.is_null()) meet(e ? w.end() : w.base, ways[names.at(j[0])].base + j[1].get<double>() * step);
        for (const auto& m : r.at("meets")) meet(w.base + m[0].get<double>() * step, ways[names.at(m[1])].base + m[2].get<double>() * step);
    }
    owner.resize(total);
    for (int w = 0; w < int(ways.size()); ++w)
        for (int i = 0; i < ways[w].count; ++i) {
            const auto& m = marks[ways[w].first + i];
            owner[ways[w].first + i] = w;
            grid[key(m.x, m.z)].push_back(uint32_t(ways[w].first + i));
        }
    // Ends that touch without a word in the plan, such as two roads that part in a square.
    for (int w = 0; w < int(ways.size()); ++w)
        for (int e = 0; e < 2; ++e) {
            const double s = e ? ways[w].end() : ways[w].base;
            const auto p = at(s);
            for (int o = 0; o < int(ways.size()); ++o) {
                if (o == w) continue;
                double best = 14., to = 0.;
                for (int j = -1; j <= 1; ++j)
                    for (int i = -1; i <= 1; ++i)
                        if (auto it = grid.find(key(p.x + i * cell, p.z + j * cell)); it != grid.end())
                            for (auto n : it->second)
                                if (owner[n] == o && abs(marks[n].y - p.y) < 2.5)
                                    if (const double d = hypot(marks[n].x - p.x, marks[n].z - p.z); d < best) best = d, to = ways[o].base + (int(n) - ways[o].first) * step;
                if (best < 14.) meet(s, to);
            }
        }
    home = on("obala", 200.);
    show = on("d8b", -70.);
    world.load(a);
    fitVerge(*this);
    indexSight();
    if (!GetEnvironmentVariableW(L"COAST_PLAIN", nullptr, 0)) {
        relief = make_shared<Relief>(world.wild);
        const auto began = chrono::steady_clock::now();
        world.wild.seat([&](double x, double z) { return relief->exact(x, z); });
        cerr << "Stones seated in " << chrono::duration<double, milli>(chrono::steady_clock::now() - began).count() << " ms" << endl;
    }
    cerr << "Roads " << ways.size() << ", " << total * step / 1000. << " km, " << meetings.size() << " junctions" << endl;
}

Point Road::at(double s) const {
    const auto& w = way(s);
    const double f = clip((s - w.base) / step, 0., w.count - 1.);
    const int i = min(int(f), w.count - 2);
    const double t = f - i;
    const auto *p = marks + w.first + i, *q = p + 1;
    const double hx = mix(p->hx, q->hx, t), hz = mix(p->hz, q->hz, t), l = max(1e-6, hypot(hx, hz));
    const auto *b = marks + w.first + max(0, i - 1), *c = marks + w.first + min(w.count - 1, i + 2);
    const double run = (min(w.count - 1, i + 2) - max(0, i - 1)) * step;
    return {mix(p->x, q->x, t), mix(p->y, q->y, t), mix(p->z, q->z, t), hx / l, hz / l, mix(p->hw, q->hw, t), mix(p->k, q->k, t), mix(p->bank, q->bank, t), (c->y - b->y) / run};
}

Spot Road::nearest(double x, double z, double y) const {
    if (proving) return {home, 0., 0.};
    const Mark* best = nullptr;
    double least = 1e18, d2 = 1e18;
    int index = 0;
    // Rings of cells outwards until nothing closer can follow.
    for (int r = 0; r < 700; ++r) {
        if (best && (r - 1) * cell > sqrt(d2) + 26.) break;
        const int cx = int(floor(x / cell)), cz = int(floor(z / cell));
        for (int j = -r; j <= r; ++j)
            for (int i = -r; i <= r; i += (abs(j) == r || !r) ? 1 : 2 * r) {
                const auto it = grid.find(cx + i + 4096 * (cz + j));
                if (it == grid.end()) continue;
                for (auto n : it->second) {
                    const auto& m = marks[n];
                    const double dx = x - m.x, dz = z - m.z, d = dx * dx + dz * dz;
                    // On two roads at once the wider one counts; one far above or below hardly does.
                    double cost = sqrt(d) - (ways[owner[n]].kind <= Expressway ? min(9.4, double(m.hw)) : m.hw);
                    if (y < 1e8) cost += 3. * max(0., abs(m.y - y) - 2.2);
                    if (cost < least) least = cost, best = &m, d2 = d, index = int(n);
                }
            }
    }
    if (!best) return {0., 1e5, 1e5};
    const auto& w = ways[owner[index]];
    const double dx = x - best->x, dz = z - best->z, along = dx * best->hx + dz * best->hz, u = -dx * best->hz + dz * best->hx;
    const double s = clip((index - w.first) * step + along, 0., w.length);
    const bool past = (s <= 0. && along < 0.) || (s >= w.length && along > 0.);
    return {w.base + s, u, past || abs(along) > step ? max(abs(u), sqrt(dx * dx + dz * dz)) : abs(u)};
}

Road::Stretch Road::nearestTunnel(double s) const {
    Stretch out{true, -1e6, -1e6};
    double best = 1e9;
    for (const auto& k : way(s).spans)
        if (k.tunnel)
            if (const double d = max({k.from - s, s - k.to, 0.}); d < best) best = d, out = k;
    return out;
}

// Shortest way over the junctions.
Road::Route Road::route(double from, double to) const {
    Route out;
    const int a = indexOf(from), b = indexOf(to);
    struct Node {
        double cost = 1e18;
        int via = -1;
        bool done = false;
    };
    // Two nodes for every meeting, one on each road.
    vector<Node> nodes(meetings.size() * 2);
    auto station = [&](int n) { return n & 1 ? meetings[n / 2].b : meetings[n / 2].a; };
    priority_queue<pair<double, int>, vector<pair<double, int>>, greater<>> open;
    auto push = [&](int n, double c, int via) {
        if (c < nodes[n].cost) nodes[n].cost = c, nodes[n].via = via, open.push({c, n});
    };
    auto sides = [&](int w, auto&& f) {
        for (int k : meetingsOf[w]) {
            if (indexOf(meetings[k].a) == w) f(2 * k);
            if (indexOf(meetings[k].b) == w) f(2 * k + 1);
        }
    };
    sides(a, [&](int n) { push(n, abs(station(n) - from), -1); });
    double best = a == b ? abs(to - from) : 1e18;
    int last = -1;
    while (!open.empty()) {
        const auto [c, n] = open.top();
        open.pop();
        if (nodes[n].done || c >= best) continue;
        nodes[n].done = true;
        const int w = indexOf(station(n));
        if (w == b && c + abs(to - station(n)) < best) best = c + abs(to - station(n)), last = n;
        push(n ^ 1, c + .5, n);
        // Gravel is the slower way and narrow mountain roads are too.
        const double pace = ways[w].kind == Gravel ? 1.7 : ways[w].kind == Mountain ? 1.25 : ways[w].kind == Motorway ? .72 : 1.;
        sides(w, [&](int m) { push(m, c + abs(station(m) - station(n)) * pace, n); });
    }
    if (last < 0) {
        out.add(from, a == b ? to : from);
        if (a != b) out.distance = 1e12;
        return out;
    }
    vector<double> chain{to};
    vector<int> path;
    for (int n = last; n >= 0; n = nodes[n].via) path.push_back(n);
    double at_ = from;
    for (auto it = path.rbegin(); it != path.rend(); ++it) {
        const double s = station(*it);
        if (indexOf(s) == indexOf(at_)) {
            if (abs(s - at_) > .01) out.add(at_, s);
            at_ = s;
        } else at_ = s;
    }
    if (abs(to - at_) > .01 || !out.count) out.add(at_, to);
    return out;
}

double Road::noise(double x, double y) const {
    int i = int(floor(x)), j = int(floor(y));
    double u = x - i, v = y - j;
    u = u * u * (3 - 2 * u);
    v = v * v * (3 - 2 * v);
    int a = perm[i & 255] + (j & 255), b = perm[(i & 255) + 1] + (j & 255);
    return mix(mix(val[perm[a]], val[perm[b]], u), mix(val[perm[a + 1]], val[perm[b + 1]], u), v);
}

// The road shader samples this same drainage profile in metres on every road.
double Road::surfaceWater(double s, double u, double water) const {
    if (water <= 0) return 0;
    double w = water * (1. - tunnel(s, 7.));
    return w * (.68 + .32 * surface::roadBasin(s, u, at(s), w));
}
double Road::loose(double s, double u) const {
    if (gravel(s)) return .62;
    const double hw = at(s).hw;
    return smooth(hw, hw + .75, abs(u));
}
// Height over the middle of the road, as the land itself was shaped.
double Road::surface(double s, double u, double bank) const {
    const double hw = at(s).hw;
    return -clip(u, -hw, hw) * bank - .015 * max(0., abs(u) - hw);
}
bool Road::deck(double x, double z, double y, double& height, Spot* spot) const {
    // Project directly onto the indexed road triangles, including the
    // stitched landing. A tangent at a nearby station is only a fallback
    // for the shoulders and unprocessed map packs.
    BridgeContact::Hit hit{};
    if (world.wild.bridges && world.wild.bridges->query(x,z,y,hit) && hit.road < int(ways.size())) {
        const auto& w = ways[hit.road];
        height = hit.y;
        if (spot) *spot = {w.base + clip(hit.s,0.,w.length), hit.u, abs(hit.u)};
        return true;
    }
    bool found = false;
    double best = 1e9;
    for (int j = -1; j <= 1; ++j)
        for (int i = -1; i <= 1; ++i) {
            const auto it = grid.find(key(x, z) + i + 4096 * j);
            if (it == grid.end()) continue;
            for (auto n : it->second) {
                const auto& m = marks[n];
                const double dx = x - m.x, dz = z - m.z;
                if (dx * dx + dz * dz > (m.hw + 3.) * (m.hw + 3.)) continue;
                const auto& w = ways[owner[n]];
                const double along = dx * m.hx + dz * m.hz, u = -dx * m.hz + dz * m.hx, s = w.base + (int(n) - w.first) * step + along;
                if (abs(along) > step * .6) continue;
                // A fitted bore ends at the portal. Outside, the tyres
                // immediately follow the terrain instead of an invisible lip.
                const auto* k = stretch(s);
                if (!k) {
                    for (double reach : {-2.4, 2.4}) {
                        if (const auto* nearby = stretch(bounded(s + reach))) {
                            if (nearby->tunnel && world.wild.bridges && world.wild.bridges->fittedTunnels) continue;
                            if (nearby->tunnel || (s >= nearby->from-step && s <= nearby->to+step)) {
                                k = nearby;
                                break;
                            }
                        }
                    }
                }
                if (!k || abs(u) > m.hw + (k->tunnel ? 1.05 : .8)) continue;
                const auto p = at(s);
                double top = p.y + surface(s, u, p.bank);
                if (k->tunnel) {
                    // The raised maintenance walk begins at the edge of the
                    // floor. Round the 16 cm kerb over a tyre contact patch.
                    top=p.y-clip(u,-p.hw,p.hw)*p.bank+.02+.16*smooth(0.,.19,abs(u)-p.hw);
                } else {
                    // The mesh starts one two-metre station before the span.
                    // The first six metres share the camber of the landing.
                    const double seam = s < (k->from+k->to)*.5 ? k->from-step : k->to+step;
                    const double reach = abs(s-seam);
                    if (reach < 6.) {
                        const auto foot = at(seam);
                        const double across = clip(u, -foot.hw, foot.hw);
                        const double land = world.height(foot.x-foot.hz*across, foot.z+foot.hx*across);
                        const double rise = land-(foot.y-foot.bank*across);
                        top += clip(rise, -.85, .85)*smooth(6., 0., reach);
                    }
                }
                // From below a slab is a ceiling, and the hill over a tunnel is only the hill.
                if (k->tunnel ? y > top + 6. : y < top - 1.4) continue;
                if (const double gap = abs(y - top); gap < best) {
                    best = gap, height = top, found = true;
                    if (spot) *spot = {s, u, abs(u)};
                }
            }
        }
    return found;
}
Road::Stream Road::water(double x, double z) const {
    Stream s;
    const double bottom = world.height(x, z);
    s.level = max(world.wild.water(x, z), bottom < .4 ? .055 : -1e6);
    s.depth = max(0., s.level - bottom);
    s.gravel = .74;
    return s;
}
double Road::ground(double x, double z) const {
    double y;
    if (deck(x, z, 1e8, y)) return max(y, world.height(x, z)); // from above: a bridge carries, a tunnel lies deep
    return world.height(x, z);
}
double Road::level(double x, double z, double y) const {
    double top;
    return deck(x, z, y + .6, top) ? top : world.height(x, z);
}
double Road::ground(double x, double z, Spot n) const {
    if (stretch(n.s) && n.d < at(n.s).hw + 1.05) {
        const auto p = at(n.s);
        return p.y + surface(n.s, n.u, p.bank);
    }
    return world.height(x, z);
}
// While the chassis is in the bore, a bumper or tyre normal can probe
// through the liner before the side collision is resolved. The heightmap
// there is the mountain roof, sometimes hundreds of metres overhead.
// Limit this fallback to a body-sized neighbourhood of the occupied bore.
bool Road::boreSupport(double x, double z, double height, double station, double across, double& y) const {
    const auto* bore=stretch(station);
    if (!bore || !bore->tunnel) return false;
    const auto p=at(station);
    if (abs(across)>p.hw+1.4 || height>p.y+5.8 || height<p.y-1.5) return false;
    const double dx=x-p.x, dz=z-p.z;
    double u=dz*p.hx-dx*p.hz;
    if (abs(u-across)>3.8) return false;
    double along=(dx*p.hx+dz*p.hz)/max(.45,1.-p.k*u);
    if (abs(along)>4. || station+along<bore->from || station+along>bore->to) return false;
    const auto q=at(station+along);
    u=(z-q.z)*q.hx-(x-q.x)*q.hz;
    const double edge=abs(u)-q.hw;
    y=q.y-clip(u,-q.hw,q.hw)*q.bank+.02+.16*smooth(0.,.19,edge);
    return true;
}
double Road::contactHeight(double x, double z, const Car& c) const {
    if (proving) return plain;
    double y;
    const double height=c.ride.active ? c.ride.y : at(c.s).y;
    if (deck(x,z,height,y) || boreSupport(x,z,height,c.s,c.u,y)) return y;
    return world.height(x, z) + (relief ? relief->rise(x, z) : 0.);
}
double Road::skin(double x, double z) const { return world.height(x, z) + (relief ? relief->rise(x, z) : 0.); }
double Road::skin(double x, double z, double round) const {
    double y = skin(x, z);
    for (int k = 0; k < 6; ++k) y = max(y, skin(x + round * cos(k * 1.0472), z + round * sin(k * 1.0472)));
    return y;
}
double Road::wheelHeight(double x, double z, double hx, double hz, double radius, const Car& c) const {
    const double under = contactHeight(x, z, c);
    if (!relief || proving) return under;
    const auto at_ = [&](double u, double v) { const double g = contactHeight(u, v, c); return world.pebbles.empty() ? g : world.pebble(u, v, g); };
    double y = at_(x, z);
    for (double k : {-.80, -.50, .50, .80}) {
        const double d = k * radius;
        y = max(y, at_(x + hx * d, z + hz * d) + sqrt(radius * radius - d * d) - radius);
    }
    // The tread is as wide as a hand and a half: a pebble under one shoulder lifts it too.
    for (double k : {-.09, .09}) y = max(y, contactHeight(x - hz * k, z + hx * k, c) - .012);
    return y;
}

// What lies between the points of the survey: tussocks, stones and ruts as a tyre rounds them off. Only the wheels
// feel it, the picture shows it as lumps of the same size. On a dirt road traffic has beaten a washboard into it.
double Road::bumps(double x, double z, double rough, double grit) {
    const auto dice = [](int i, int j) { unsigned n = unsigned(i) * 374761393u + unsigned(j) * 668265263u; n = (n ^ (n >> 13)) * 1274126177u; return double((n ^ (n >> 16)) & 0xffff) / 32768. - 1.; };
    const auto noise = [&](double u, double v) {
        const int i = int(floor(u)), j = int(floor(v));
        double a = u - i, b = v - j;
        a = a * a * (3. - 2. * a), b = b * b * (3. - 2. * b);
        return (dice(i, j) * (1. - a) + dice(i + 1, j) * a) * (1. - b) + (dice(i, j + 1) * (1. - a) + dice(i + 1, j + 1) * a) * b;
    };
    double y = .0035 * noise(x / 3.7, z / 3.7); // even asphalt is laid by people
    if (rough > .01) y += rough * (.034 * noise(x / 2.3 + 7., z / 2.3) + .017 * noise(x / 1.05, z / 1.05 + 3.));
    if (grit > .01) y += grit * (.010 * noise(x / 1.9, z / 1.9 + 11.) + .007 * noise(x / .8 + 5., z / .8));
    return y;
}

// A tyre may already be on the through road while the vehicle centre is
// still on the approach. Project onto connected roads only, never an overpass.
// The eased union matches the fillet drawn by roadAt() in road.wgsl.
static double joiningTar(const Road& road, double lane, double x, double z, double y, double edge) {
    const int home = road.indexOf(lane);
    double best = edge;
    for (int k : road.meetingsOf[home]) {
        auto [from, to] = road.meetings[k];
        if (road.indexOf(from) != home) swap(from, to);
        if (abs(lane - from) > 32. || road.gravel(to)) continue;
        const auto& w = road.way(to);
        double s = to;
        for (int i = 0; i < 2; ++i) {
            const auto p = road.at(s);
            s = clip(s + (x - p.x) * p.hx + (z - p.z) * p.hz, w.base, w.end());
        }
        const auto p = road.at(s);
        if (abs(p.y - y) > 2.4 || abs(s - to) > 32.) continue;
        const double other = hypot(x - p.x, z - p.z) - p.hw;
        const double h = max(0., 1. - abs(other - edge) / 5.6);
        best = min(best, min(edge, other) - 1.4 * h * h * smooth(2.8, 1.4, max(edge, other)));
    }
    return best;
}

Road::Footprint Road::footprint(double s, double u, double h, bool sferza, bool wide, double water,
                                const Car* vehicle, double, const WeatherField* field) const {
    Footprint out;
    if (proving) {
        if (proving == 2) out.soil.fill(.44), out.rough.fill(proven), out.dirt = .44;
        return out;
    }
    const auto p = at(s);
    const bool over = stretch(s) && !(vehicle && below(*vehicle));
    const double ca = cos(h), sa = sin(h), cx = vehicle ? vehicle->x : p.x - p.hz * u, cz = vehicle ? vehicle->z : p.z + p.hx * u;
    const auto& wild = world.wild;
    for (int i = 0; i < 4; ++i) {
        double x = i < 2 ? 1.36 : -1.29, z = (i % 2 ? 1. : -1.) * (i < 2 ? .824 : .812);
        if (sferza) {
            x = i < 2 ? 1.34 : -1.34;
            z = (i % 2 ? 1. : -1.) * (wide ? (i < 2 ? .885 : .870) : (i < 2 ? .845 : .825));
        }
        if (vehicle && vehicle->stance.on) x = vehicle->axle(i), z = vehicle->trackOffset(i);
        const double X = cx + ca * x - sa * z, Z = cz + sa * x + ca * z;
        if (field && field->active) water = field->at(X, Z)[1];
        // Metres to the edge of the paving under this wheel, by the road the car follows.
        const double dx = X - p.x, dz = Z - p.z, l = s + (dx * p.hx + dz * p.hz) / max(.52, 1. - p.k * u), w = -dx * p.hz + dz * p.hx, off = abs(w) - p.hw;
        const bool dirt = gravel(s);
        const auto& track = way(s);
        double edge = dirt ? 1e3 : off;
        if (!dirt && (l < track.base || l > track.end()))
            edge = hypot(w, l - clip(l, track.base, track.end())) - p.hw;
        if (!over && edge > -.05 && !meetingsOf[indexOf(s)].empty())
            edge = joiningTar(*this, s, X, Z, p.y, edge);
        const double asphalt=over?1.:smooth(.55,-.05,edge);
        const double slabs=(asphalt>.999 || (dirt && off<.4))?0.:hardGround(wild,X,Z);
        const double paved=max(asphalt,slabs);
        const double storage = water > 0. && paved > 0. ? water * (1. - tunnel(l,7.)) : 0.;
        const double basin = storage > .24 ? surface::roadBasin(l,w,at(l),storage) : 0.;
        const double binder = storage * (.68 + .32 * basin);
        out.film[i] = paved * surface::filmDepth(storage,basin);
        if (paved > .999) {
            out.wet[i] = binder;
            continue;
        }
        if (wild.onIce(X, Z)) {
            out.ice[i] = 1.;
            out.snow[i] = .5;
            continue;
        }
        const auto bed = wild.soil(X, Z);
        const double worn = max(bed.track, dirt ? smooth(.5, -.3, off) : 0.), rough = 1. - paved;
        out.snow[i] = bed.snow * rough;
        out.rough[i] = rough * (1. - bed.snow * .6) * (.62 + .30 * bed.grass + 1.15 * bed.stones) * (1. - .62 * worn);
        out.loose[i] = rough * worn * (1. - bed.snow);
        out.soil[i] = (1. - .56 * worn) * rough;
        out.grass[i] = bed.grass * (1. - worn) * rough;
        out.wet[i] = mix(max(surface::soilWater(X, Z, water), .42 * bed.snow), binder, paved);
        double beach = 0.;
        const double mire = wild.mire(X, Z, &beach) * rough;
        out.mire[i] = mire;
        out.sand[i] = .75 * beach * rough;
        out.sandDrag += .25 * (.17 * bed.snow + .11 * bed.stones) * (1. - worn) * rough;
        auto& pool = out.stream[i];
        const double bottom = world.height(X, Z);
        pool.level = max(wild.water(X, Z), bottom < .4 ? .055 : -1e6);
        const double sx = (world.height(X + 2., Z) - world.height(X - 2., Z)) * .25;
        const double sz = (world.height(X, Z + 2.) - world.height(X, Z - 2.)) * .25;
        if (const double water = wild.puddle(mire) * (1. - smooth(.045, .102, hypot(sx, sz))); water > .004)
            pool.level = max(pool.level, bottom + water);
        if (mire > .1) out.wet[i] = max(out.wet[i], smooth(.10, .36, mire)), out.grass[i] *= smooth(.34, .14, mire), out.rough[i] *= smooth(.5, .2, mire);
        pool.depth = out.depth[i] = max(0., pool.level - bottom);
        pool.gravel = .74;
        if (out.depth[i] > 0.) out.wet[i] = max(out.wet[i], smooth(0., .07, out.depth[i]));
        out.dirt += out.soil[i] * .25;
        out.turf += out.grass[i] * .25;
    }
    return out;
}

M Road::stand(double x, double z, double h, double s) const {
    const auto here = at(s);
    auto height = [&](double X, double Z) {
        double y;
        return deck(X, Z, here.y + .5, y) ? y : world.height(X, Z);
    };
    double c = cos(h), b = sin(h), hf = height(x + c * 1.3, z + b * 1.3), hb = height(x - c * 1.3, z - b * 1.3),
           hr = height(x - b * .8, z + c * .8), hl = height(x + b * .8, z - c * .8);
    V X = normalize(V(2.6 * c, hf - hb, 2.6 * b)), Z = normalize(V(-b * 1.6, hr - hl, c * 1.6)), Y = normalize(cross(Z, X));
    return M(glm::dvec4(X, 0), glm::dvec4(Y, 0), glm::dvec4(cross(X, Y), 0), glm::dvec4(x, (hf + hb + hr + hl) / 4, z, 1));
}

void Road::finish(Car& c) const {
    auto tyres = footprint(c.s, c.u, c.h, c.sferza, c.wide(), 0., &c);
    c.wheelDirt = tyres.soil;
    c.dirt = tyres.dirt;
    const auto& r = c.ride;
    if (r.active && r.oriented) {
        c.frame = glm::mat4_cast(r.orientation);
        c.frame[3] = glm::dvec4(V(c.x, r.y + .395, c.z) - V(c.frame[1]) * .395, 1.);
    } else if (r.active) {
        V x = normalize(V(cos(c.h), r.pitch, sin(c.h)));
        V up = normalize(cross(V(-sin(c.h), r.bank, cos(c.h)), x));
        c.frame = M(glm::dvec4(x, 0), glm::dvec4(up, 0), glm::dvec4(cross(x, up), 0), glm::dvec4(c.x, r.y, c.z, 1));
    } else
        c.frame = stand(c.x, c.z, c.h, c.s);
    c.body = c.frame * rz(c.pitch) * rx(c.roll) * trans(0, c.heave, 0);
    c.pos = c.frame[3];
}

bool Road::carries(Spot a, double height) const {
    const auto p = at(a.s);
    // Keep a saved position on the mountain above its tunnel. Unspecified
    // heights still request the road, as they do on open ground.
    if (height<1e8 && height>p.y+6.4 && bored(a.s)) return false;
    return a.d <= max(4., p.hw + .5) && height > p.y - 3.;
}
} // namespace coast
