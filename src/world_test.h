#pragma once
#include "bridge_contact_test.h"
#include "tunnel_test.h"
#include "turn_test.h"
#include "incident_test.h"
#include "roll_test.h"
#include "deform_test.h"
#include "damage_test.h"
#include "part_test.h"
#include "soil_test.h"
#include "yard_test.h"
#include "hedge_test.h"
// Every road of the country, checked without a card:
//   Maestral.exe --world-test [drive [way | part parts [paved]] | links way [model] | exit way [model] | flow | turns | parking | incident | roll | deform | damage | parts | soil | yards | hedge | decks | tunnels | walls | recovery | bores | vault]
// The plain run looks for land above the carriageway, air under it, steps and buildings on the road.
// With drive a car of the game follows each road at the pace its bends allow.
// The everyday traffic, watched from sixty places on the map: does anybody drive through anybody?
static void watchTraffic(Player& p) {
    const auto& road = p.road;
    auto& flow = p.traffic;
    flow.quiet = false;
    double shared = 0., watched = 0., deepest = 0.;
    int leaps = 0, vanished = 0, joined = 0;
    map<string, double> where;
    unsigned seed = 99;
    auto chance = [&] { return (seed = seed * 1664525u + 1013904223u) / 4294967296.; };
    for (int place = 0; place < 60; ++place) {
        double s = 0.;
        do s = road.ways[size_t(chance() * road.ways.size()) % road.ways.size()].base + chance() * 4000.;
        while (road.gravel(road.bounded(s)));
        s = road.bounded(s, 40.);
        const auto at = road.at(s);
        p.stand(at.x - at.hz * 40., at.z + at.hx * 40., 0.);
        Car c = p.driver.q;
        c.s = s, c.u = 40., c.x = at.x, c.z = at.z, c.v = 0.;
        flow.spread(s);
        vector<V> was(flow.cars.size());
        vector<char> had(flow.cars.size(), 0);
        for (int k = 0; k < 45 * 30; ++k) {
            flow.update(1. / 30., k / 30., c, true);
            for (size_t i = 0; i < flow.cars.size(); ++i) {
                const auto& a = flow.cars[i];
                if (a.racer || !a.visible) {
                    if (had[i] && !a.parked && hypot(was[i].x-c.x,was[i].z-c.z)<250.) ++vanished;
                    had[i] = 0;
                    continue;
                }
                watched += 1. / 30.;
                const V now(a.m[3]);
                if (had[i] && a.turn.in != 0. && a.turn.progress < abs(a.speed)/30.) ++joined;
                if (had[i] && length(now - was[i]) > abs(a.speed) / 30. * 1.6 + .35 && length(now - was[i]) < 60.) { // farther is a new place out of sight
                    ++leaps;
                    if (leaps < 12) cerr << "  leap of " << length(now - was[i]) << " m on " << road.way(a.s).name << " " << a.s - road.way(a.s).base << " at " << a.speed << " m/s, by " << (now - was[i]).x << " " << (now - was[i]).y << " " << (now - was[i]).z << ", turn " << a.turn.from << " " << a.turn.to << " " << a.turn.in << " " << a.turn.out << " " << a.turn.progress << endl;
                }
                was[i] = now, had[i] = 1;
                for (size_t j = i + 1; j < flow.cars.size(); ++j) {
                    const auto& b = flow.cars[j];
                    if (b.racer || !b.visible) continue;
                    const double d = Traffic::overlap(a, b);
                    if (d < .12) continue;
                    if (d>deepest || k%10==0) {
                        auto logCar = [&](size_t id, const Vehicle& o) {
                            cerr << " #" << id << " " << road.way(o.s).name << " at " << o.s-road.way(o.s).base
                                 << " offset " << o.u << " speed " << o.speed << " turn " << o.turn.in << " " << o.turn.progress;
                        };
                        cerr << "Overlap " << d << " place " << place << " tick " << k;
                        logCar(i,a), logCar(j,b);
                        cerr << endl;
                    }
                    shared += 1. / 30., deepest = max(deepest, d);
                    where[road.way(a.s).name + " " + to_string(int((a.s - road.way(a.s).base) / 10.) * 10) + " with " + road.way(b.s).name] += 1. / 30.;
                }
            }
        }
    }
    vector<pair<double, string>> worst;
    for (auto& [n, t] : where) worst.push_back({t, n});
    sort(worst.rbegin(), worst.rend());
    for (size_t i = 0; i < min<size_t>(12, worst.size()); ++i) cerr << "  " << worst[i].first << " s at " << worst[i].second << endl;
    cerr << "Traffic: " << watched / 60. << " car minutes, inside each other " << shared << " s, deepest " << deepest << " m, leaps " << leaps << endl;
    cerr << "Completed lane transfers " << joined << ", vanished within 250 m " << vanished << endl;
}
static void testWorld(Player& p, const vector<string>& args) {
    if (!args.empty() && args[0]=="parts") {
        checkPartContacts(p);
        return;
    }
    if (!args.empty() && args[0]=="damage") {
        checkRunningGear(p);
        return;
    }
    if (!args.empty() && args[0]=="soil") {
        checkImprints();
        checkPanelDirt(p);
        return;
    }
    if (!args.empty() && args[0]=="deform") {
        checkDeformation(p);
        checkImpactMotion(p);
        return;
    }
    if (!args.empty() && args[0]=="hedge") {
        checkHedge(p);
        return;
    }
    if (!args.empty() && args[0]=="yards") {
        checkParkedMass(p);
        checkYards(p);
        return;
    }
    if (!args.empty() && args[0] == "roll") {
        checkRolled(p);
        checkSinjPair(p);
        return;
    }
    if (!args.empty() && args[0] == "incident") {
        checkIncidents(p);
        return;
    }
    if (!args.empty() && args[0] == "parking") {
        checkParking(p);
        return;
    }
    if (!args.empty() && args[0] == "turns") {
        checkMerges(p);
        return;
    }
    if (!args.empty() && args[0]=="bores") {
        driveBores(p);
        return;
    }
    if (!args.empty() && args[0]=="vault") {
        checkBoreCameras(p);
        return;
    }
    if (!args.empty() && args[0]=="recovery") {
        checkBoreRecovery(p);
        return;
    }
    if (!args.empty() && args[0] == "walls") {
        driveTunnelWalls(p);
        return;
    }
    if (!args.empty() && args[0] == "tunnels") {
        checkTunnels(p.road);
        return;
    }
    if (!args.empty() && args[0] == "decks") {
        checkBridgeContact(p.road);
        return;
    }
    if (!args.empty() && args[0] == "flow") {
        watchTraffic(p);
        return;
    }
    const Road& road = p.road;
    int buried = 0, floating = 0, steps = 0, blocked = 0, rough = 0; // the last on asphalt alone
    double total = 0.;
    for (const auto& w : road.ways) {
        int under = 0, over = 0, jolts = 0, walls = 0;
        double worst = 0., deepest = 0., last = 1e9, where = 0., hollow = 0.;
        for (double s = w.base + 1.; s < w.end() - 1.; s += 2.) {
            const auto n = road.at(s);
            if (last < 1e8 && abs(n.y - last) > .62) ++jolts;
            last = n.y;
            if (road.stretch(s)) continue;
            for (double u : {-n.hw * .9, -n.hw * .45, 0., n.hw * .45, n.hw * .9}) {
                const double x = n.x - n.hz * u, z = n.z + n.hx * u, top = n.y + road.surface(s, u, n.bank);
                const double gap = road.world.height(x, z) - top;
                if (gap > .22) ++over;
                if (gap < -.35) ++under;
                if (gap > worst) worst = gap, where = s;
                if (gap < deepest) deepest = gap, hollow = s;
                if (w.kind == Road::Motorway && u == 0.) continue; // the barrier
                road.world.grow(x, z);
                if (const auto cell = road.world.cells.find(road.world.key(x, z)); cell != road.world.cells.end())
                    for (int id : cell->second) {
                        const auto& o = road.world.objects[id];
                        const double dx = x - o.centre.x, dz = z - o.centre.z;
                        if (abs(o.cosine * dx - o.sine * dz) < o.half.x && abs(o.sine * dx + o.cosine * dz) < o.half.z && o.centre.y + o.half.y > top + .3 && o.centre.y - o.half.y < top + 1.6) {
                            if (++walls < 3) cerr << "  " << o.kind << " on " << w.name << " " << s - w.base << " at " << x << " " << z
                                << " id " << o.first << " centre " << o.centre.x << " " << o.centre.z << " half " << o.half.x << " " << o.half.z << endl;
                            break;
                        }
                    }
            }
        }
        total += w.length;
        if (over || under || jolts || walls)
            cerr << w.name << ": land over " << over << " (" << worst << " m at " << where - w.base << "), air under " << under << " (" << deepest << " m at " << hollow - w.base << "), steps " << jolts << ", blocked " << walls << endl;
        buried += over, floating += under, steps += jolts, blocked += walls;
        if (w.kind != Road::Gravel) rough += over + jolts;
    }
    cerr << "Roads " << total / 1000. << " km, land over " << buried << ", air under " << floating << ", steps " << steps << ", blocked " << blocked << endl;
    const bool tail = !args.empty() && args[0] == "exit";
    const bool links = tail || (!args.empty() && args[0] == "links");
    if (links) require(args.size() == 2 || args.size() == 3, "Specify the connecting road and optionally a model");
    if (!links && (args.empty() || args[0] != "drive")) {
        cerr << "On asphalt " << rough << endl;
        require(total > 300000., "The country has its roads");
        require(rough < 160 && buried < 900 && floating < 1500, "The land carries the roads");
        require(blocked == 0, "Nothing stands on the roads");
        cerr << "World test passed" << endl;
        return;
    }
    // drive [part parts] or drive way: the race pilot takes each road from end to end and back.
    // links way additionally includes both turns with three different cars.
    const bool paved = args.size() == 4 && args[3] == "paved";
    const string only = links || args.size() == 2 ? args[1] : "";
    const int modelFilter = links && args.size() == 3 ? stoi(args[2]) : -1;
    require(modelFilter == -1 || modelFilter == 4 || modelFilter == 6 || modelFilter == 14, "Expected model 4, 6 or 14");
    const int part = !links && args.size() > 2 ? stoi(args[1]) : 0, parts = !links && args.size() > 2 ? stoi(args[2]) : 1;
    require(parts > 0 && part >= 0 && part < parts && (args.size() < 4 || paved), "Invalid road test partition");
    int checked = 0;
    p.trip.saveFile = "tests/world" + to_string(part) + ".json";
    p.action(Take);
    p.trip.prefs.muted = p.trip.prefs.steering = p.trip.prefs.traction = true;
    p.traffic.quiet = true;
    for (auto& o : p.traffic.cars) o.visible = false;
    Foundry foundry("data/valtorre.vkit", 2);
    foundry.order(0, {14, {}, false}, false), foundry.order(1, {4, {}, false}, false);
    if (links) foundry.order(2, {6, {}, false}, false);
    foundry.wait();
    map<int, shared_ptr<Casting>> cast;
    uint32_t id;
    for (shared_ptr<Casting> ready; foundry.take(id, ready);) cast[int(id)] = ready;
    auto& d = p.driver;
    int bad = 0;
    for (int n = 0; n < int(road.ways.size()); ++n) {
        const auto& w = road.ways[n];
        if (only.empty() ? n % parts != part : w.name != only) continue;
        if (paved && w.kind == Road::Gravel) continue;
        ++checked;
        // Normal drives start and stop short of both ends. For a connecting
        // road, enter from each available arm and continue past the far turn.
        using Leg = Road::Route::Leg;
        auto approaches = [&](double end) {
            vector<Leg> result;
            for (int k : road.meetingsOf[n]) {
                auto [own, other] = road.meetings[k];
                if (road.indexOf(own) != n) swap(own, other);
                if (abs(own - end) > .01) continue;
                const auto& parent = road.way(other);
                for (double station : {max(parent.base, other - 56.), min(parent.end(), other + 56.)})
                    if (abs(station - other) >= 32.) result.push_back({station, other});
            }
            require(!result.empty(), "Missing approach at the end of a connecting road");
            return result;
        };
        const double a = w.base + (links ? 0. : 6.), b = w.end() - (links ? 0. : 6.);
        vector<vector<Leg>> paths;
        if (tail) {
            // Include the approach to the last junction at speed, both
            // branches, and the return routes through the same geometry.
            for (auto out : approaches(b))
                paths.push_back({{max(a, b - 2100.), b}, {out.to, out.from}});
        } else if (links) {
            for (auto in : approaches(a))
                for (auto out : approaches(b))
                    paths.push_back({in, {a, b}, {out.to, out.from}});
        } else paths.push_back({{a, b}});
        for (int trial = 0; trial < (links ? 3 : 1); ++trial)
        for (const auto& path : paths) for (bool back : {false, true}) {
            const bool dirt = w.kind == Road::Gravel;
            const int slot = trial == 2 ? 2 : ((dirt ? 0 : 1) ^ trial);
            const int model = array<int, 3>{14, 4, 6}[slot];
            if (modelFilter >= 0 && model != modelFilter) continue;
            auto legs = path;
            if (back) {
                reverse(legs.begin(), legs.end());
                for (auto& leg : legs) swap(leg.from, leg.to);
            }
            if (links) cerr << "Link " << int(legs.front().from) << " via " << w.name << " to " << int(legs.back().to) << endl;
            const auto course = roadCourse(road, legs, false);
            p.mount(factory(model), *cast[slot]);
            const auto nature_ = nature(factory(model));
            const auto from = course.at(4.);
            p.stand(from.x, from.z, atan2(from.hz, from.hx), 0., from.y);
            Pilot hand;
            d.hit = 0.;
            double t = 0., top = 0., astray = 0., slow = 0., gone = 0., flown = 0.;
            double peak = 0., square = 0., peakAt = 0., peakU = 0.;
            int samples = 0, unloaded = 0;
            int hits = 0, thrown = 0, said = 0;
            const auto where = [&](double dist) { return links ? int(dist) : int(back ? b - dist - w.base : a + dist - w.base); };
            while (t < 30. + course.length / 6. && gone < course.length - 12. && thrown < 5) {
                const auto wish = hand.drive(course, d.q, .5 * (nature_.grip[0] + nature_.grip[1]), nature_.loose, .92, 1. / 60.);
                d.hit = 0.;
                const double lastVy = d.q.ride.vy;
                d.update(1. / 60., wish);
                if (links && t >= 1.) {
                    const double g = abs(d.q.ride.vy - lastVy) * 60. / 9.81;
                    if (g > peak) peak = g, peakAt = d.q.s, peakU = d.q.u;
                    square += g * g;
                    ++samples;
                    for (double force : d.q.ride.load) unloaded += force < .01;
                }
                t += 1. / 60.;
                const auto here = course.locate(d.q.x, d.q.z, hand.fix.node);
                gone = max(gone, here.dist), top = max(top, d.q.v), astray = max(astray, abs(here.off) - course.nodes[here.node].half);
                flown += d.q.ride.airborne() ? 1. / 60. : 0.;
                if (d.hit > .2 && said < 3)
                    for (size_t i = 0; i < road.world.objects.size(); ++i)
                        if (const auto& o = road.world.objects[i]; hypot(o.centre.x - d.q.x, o.centre.z - d.q.z) < max(o.half.x, o.half.z) + 3.)
                            cerr << "    near " << o.kind << " " << o.centre.x - d.q.x << " " << o.centre.y - course.at(here.dist).y << " " << o.centre.z - d.q.z << " half " << o.half.x << " " << o.half.y << " " << o.half.z << endl;
                if (d.hit > .2 && ++hits && ++said < 4) cerr << "  hit " << w.name << (back ? " back " : " ") << where(here.dist) << " off " << here.off << " v " << d.q.v << " y " << d.q.ride.y << " road " << course.at(here.dist).y << endl;
                if (GetEnvironmentVariableA("COAST_TRACE", nullptr, 0) && int(t * 60.) % 12 == 0)
                    cerr << "  t " << where(here.dist) << " y " << d.q.ride.y << " over " << d.q.ride.y - road.contactHeight(d.q.x, d.q.z, d.q) << " road " << course.at(here.dist).y << " vy^ " << d.q.ride.vy << " off " << here.off << " v " << d.q.v << " vy " << d.q.vy << " pace " << course.at(here.dist).pace << " steer " << wish.steer << " gas " << wish.gas << " brake " << wish.brake << " y " << d.q.ride.y << " road " << course.at(here.dist).y << " air " << d.q.ride.airborne() << " s " << d.q.s - w.base << " u " << d.q.u << endl;
                slow = d.q.v < 2. ? slow + 1. / 60. : 0.;
                if (slow > 6. || abs(here.off) > 25. || !d.sane()) {
                    const auto again = course.at(min(course.length - 6., here.dist + 12.));
                    cerr << "  lost " << w.name << (back ? " back " : " ") << where(here.dist) << " off " << here.off << " v " << d.q.v << " y " << d.q.ride.y << " road " << course.at(here.dist).y << endl;
                    p.stand(again.x, again.z, atan2(again.hz, again.hx), 0., again.y);
                    ++thrown, slow = 0.;
                }
            }
            const bool ok = !thrown && gone >= course.length - 13. && (!links || (!hits && astray < .5));
            if (links) cerr << "  model " << model << " wheelbase " << d.q.axle(0) - d.q.axle(2)
                            << " m, vertical g peak " << peak << " rms " << sqrt(square / max(1, samples))
                            << ", wheels below 1% load " << unloaded << "/" << samples * 4
                            << ", peak on " << road.way(peakAt).name << " at " << peakAt - road.way(peakAt).base << " u " << peakU << endl;
            bad += !ok;
            char line[260];
            snprintf(line, sizeof line, "Drive %-12s %s %5.0f m %4.0f s top %3.0f off %5.1f hits %3d lost %d air %4.1f s%s", w.name.c_str(), back ? "back" : "    ", gone, t, top * 3.6, astray, hits, thrown, flown, ok ? "" : "  <<<");
            cerr << line << endl;
        }
    }
    cerr << "Roads that cannot be driven: " << bad << endl;
    require(checked > 0, "No matching road to drive");
    require(bad == 0, "Every selected road is driveable");
}
